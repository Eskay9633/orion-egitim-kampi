"""Uygulama servis katmanı.

HTTP katmanı ile veri/analiz katmanı arasındaki tek köprü.
Önbellek, eşzamanlılık sınırı ve veri birleştirme burada yapılır.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from config import (
    MARKET_CANDLES,
    MARKET_ENABLED,
    MARKET_INTERVAL,
    MARKET_REFERENCE,
    ALLOWED_INTERVALS,
    FUTURES_ENABLED,
    QUOTES_ENABLED,
    ANALYSIS_BUDGET_SECONDS,
    CANDLE_LIMIT,
    DATA_MIN_CANDLES,
    DEFAULT_INTERVAL,
    FORECAST_CACHE_SECONDS,
    FULL_ANALYSIS_CACHE_SECONDS,
    HORIZONS,
    HORIZON_ORDER,
    MARKET_CACHE_SECONDS,
    MAX_HEAVY_REQUESTS,
    AGG_TRADE_LIMIT,
    RULE_MIN_QUOTE_VOLUME,
    SCAN_MIN_QUOTE_VOLUME,
    SPARK_CACHE_SECONDS,
    SPARK_MAX_SYMBOLS,
    TOP_LIMIT,
)
from market.binance import (
    INTERVAL_MINUTES,
    MarketDataError,
    candle_quality,
    clock_status,
    connection_status,
    exchange_now_ms,
    sync_clock,
    get_agg_trades,
    get_all_tickers,
    get_futures_inputs,
    get_klines,
    get_order_book,
    get_recent_trades,
    get_spot_symbols,
    get_symbol_meta,
    get_ticker,
    split_klines,
    summarize_trades,
)
from news.feed import get_coin_news, get_news, sentiment_summary
from news.links import external_links
from analysis.indicators import market_alignment
from analysis.quality import (
    contiguous_tail,
    data_confidence,
    repair_candles,
)
from signals import futures as futures_module
from signals import journal as journal_module
from signals import picks as picks_module
from market.exchanges import collect as collect_exchange_prices
from signals import rules
from signals.quotes import build as build_quotes
from signals.timeframes import build as build_timeframes
from signals.engine import analyze
from signals.forecast import forecast_all

# Aynı anda çalışacak ağır istek sayısı sınırlıdır; telefonda
# aşırı yük ve Binance hız sınırı bu şekilde önlenir.
_heavy_semaphore = threading.BoundedSemaphore(MAX_HEAVY_REQUESTS)


class TTLCache:
    def __init__(self, ttl_seconds: float) -> None:
        self.ttl = ttl_seconds
        self._data: dict[str, tuple[float, object]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> object | None:
        with self._lock:
            entry = self._data.get(key)

            if not entry:
                return None

            created_at, value = entry

            if time.time() - created_at >= self.ttl:
                return None

            return value

    def set(self, key: str, value: object) -> None:
        with self._lock:
            self._data[key] = (time.time(), value)

    def stale(self, key: str) -> object | None:
        """Süresi geçmiş olsa bile son değeri döndürür.

        Binance'e ulaşılamadığında ekranın boş kalmaması için.
        """

        with self._lock:
            entry = self._data.get(key)
            return entry[1] if entry else None


_market_cache = TTLCache(MARKET_CACHE_SECONDS)
_detail_cache = TTLCache(FULL_ANALYSIS_CACHE_SECONDS)
_forecast_cache = TTLCache(FORECAST_CACHE_SECONDS)


class Stopwatch:
    """Aşama sürelerini ölçer; yanıtla birlikte döner."""

    def __init__(self, budget: float = ANALYSIS_BUDGET_SECONDS) -> None:
        self.started = time.perf_counter()
        self.budget = budget
        self.stages: dict[str, float] = {}
        self._marker = self.started

    def mark(self, name: str) -> None:
        now = time.perf_counter()
        self.stages[name] = round((now - self._marker) * 1000, 1)
        self._marker = now

    def elapsed(self) -> float:
        return time.perf_counter() - self.started

    def remaining(self) -> float:
        return max(0.0, self.budget - self.elapsed())

    def report(self) -> dict:
        total = self.elapsed()

        return {
            "stages_ms": self.stages,
            "total_ms": round(total * 1000, 1),
            "budget_ms": round(self.budget * 1000, 1),
            "within_budget": total <= self.budget,
        }


def chart_candles(candles: list[dict], limit: int = 180) -> list[dict]:
    """Grafik için sadeleştirilmiş mum listesi.

    Yalnızca çizim için gereken alanlar gönderilir; mobil
    bağlantıda yanıt boyutu yarıdan fazla küçülür.
    """

    return [
        {
            "t": candle["open_time"],
            "o": candle["open"],
            "h": candle["high"],
            "l": candle["low"],
            "c": candle["close"],
            "v": candle["volume"],
            "e": candle["close_time"],
        }
        for candle in candles[-limit:]
    ]


def candle_limit_for(interval: str) -> int:
    """Vade için gereken en az mum sayısı.

    Gereksiz büyük istek yapmamak hızın en ucuz kaynağıdır.
    """

    needed = CANDLE_LIMIT

    for config in HORIZONS.values():
        if config["interval"] == interval:
            needed = min(needed, config["lookback"] + 45)

    return max(120, min(needed, 1000))


def normalize_interval(interval: str | None) -> str:
    if interval and interval in ALLOWED_INTERVALS:
        return interval

    return DEFAULT_INTERVAL


def movement_label(change_percent: float) -> dict:
    if change_percent >= 15:
        return {"label": "AŞIRI YÜKSELİŞ", "tone": "danger"}

    if change_percent >= 5:
        return {"label": "GÜÇLÜ YÜKSELİŞ", "tone": "positive"}

    if change_percent >= 1:
        return {"label": "YÜKSELİŞTE", "tone": "positive"}

    if change_percent <= -8:
        return {"label": "SERT DÜŞÜŞ", "tone": "danger"}

    if change_percent <= -2:
        return {"label": "DÜŞÜŞTE", "tone": "danger"}

    return {"label": "YATAY", "tone": "neutral"}


# --------------------------------------------------------------
# Piyasa listesi
# --------------------------------------------------------------


# Bir önceki turun tavsiyesi. Sıralama her turda sıfırdan
# yapılınca öneri titriyordu; mevcut aday belirgin bir farkla
# geçilmedikçe yerinde kalır.
_last_picks: dict = {}


def remembered_picks(tickers: list[dict]) -> dict:
    """Tavsiyeyi geçmişini hatırlayarak üretir."""

    global _last_picks

    _last_picks = picks_module.build_picks(
        tickers,
        previous=_last_picks,
    )

    return _last_picks


def market_candles(interval: str) -> list[dict]:
    """Lokomotifin (BTC) mumları; önbellekli.

    Yanıt vermezse boş döner — lokomotif faktörü o analizde hiç
    girmez, analiz durmaz.
    """

    key = f"{MARKET_REFERENCE}:{interval}"

    cached = _market_cache_candles.get(key)

    if cached is not None:
        return cached

    try:
        candles = get_klines(MARKET_REFERENCE, interval, MARKET_CANDLES)
    except Exception:
        stale = _market_cache_candles.stale(key)

        return stale if stale is not None else []

    _market_cache_candles.set(key, candles)

    return candles


def build_market_snapshot(
    include_tickers: bool = False,
    watchlist: list[str] | set[str] | None = None,
) -> dict:
    """İlk 20 yükselen ve ilk 20 düşen coin + piyasa nabzı."""

    # Saat borsadan okunur. Ölçüm önbelleklidir: beş dakikada bir
    # gerçek istek çıkar, kalan çağrılar ücretsizdir.
    sync_clock()

    cached = _market_cache.get("snapshot")

    if cached is None:
        try:
            everything = get_all_tickers()

            tickers = [
                ticker
                for ticker in everything
                if ticker["quote_volume"] >= SCAN_MIN_QUOTE_VOLUME
            ]

            cached = compose_market(tickers)

            # Hacim eşiği piyasa **listeleri** içindir: ilk 20
            # yükselen, düşen, hacim. Favori ise kullanıcının
            # seçimidir — ince piyasadaki bir coin yıldızlanmışsa
            # listede görünmeli, "ince" diye işaretlenmeli ve
            # sinyali K2 tarafından engellenmelidir; sessizce yok
            # olmamalı. Bu yüzden süzülmemiş küme de saklanır.
            cached["all_tickers"] = everything

            _market_cache.set("snapshot", cached)

        except MarketDataError:
            cached = _market_cache.stale("snapshot")

            if cached is None:
                raise

            cached = {**cached, "stale": True}

    # Favoriler önbelleğin dışında, okuma anında süzülür:
    # yıldıza dokununca liste bir sonraki turu beklemesin.
    cached = {
        **cached,
        "favorites": [
            enrich_ticker(item)
            for item in favorite_tickers(
                cached.get("all_tickers", cached.get("tickers", [])),
                watchlist,
            )
        ],
    }

    if include_tickers:
        return {
            key: value
            for key, value in cached.items()
            if key != "all_tickers"
        }

    return {
        key: value
        for key, value in cached.items()
        if key not in ("tickers", "all_tickers")
    }


def enrich_ticker(item: dict) -> dict:
    """Listede görünen ama sinyal eşiğinin altında kalan coin
    işaretlenir: kullanıcı neden hedef üretilmediğini dokunmadan
    önce görsün."""

    return {
        **item,
        **movement_label(item["change_percent"]),
        "thin": item["quote_volume"] < RULE_MIN_QUOTE_VOLUME,
    }


def favorite_tickers(
    tickers: list[dict],
    watchlist: list[str] | set[str] | None,
) -> list[dict]:
    """Favori listesi **tüm** künyelerden süzülür.

    İlk 20 yükselen / düşen / hacim listelerinin kesişiminden
    süzmek, o üç listeye girmeyen bir coini favoriye eklemeyi
    sessizce etkisiz bırakır: aramadan bulunan sakin bir coin
    yıldızlanır ama listede hiç görünmez. Favori kullanıcının
    seçimidir, piyasanın sıralamasının artığı değil.
    """

    wanted = {
        str(symbol).upper()
        for symbol in (watchlist or [])
        if symbol
    }

    return sorted(
        (item for item in tickers if item["symbol"] in wanted),
        key=lambda item: item["change_percent"],
        reverse=True,
    )


def compose_market(tickers: list[dict]) -> dict:
    gainers = sorted(
        tickers,
        key=lambda item: item["change_percent"],
        reverse=True,
    )[:TOP_LIMIT]

    losers = sorted(
        tickers,
        key=lambda item: item["change_percent"],
    )[:TOP_LIMIT]

    volume_leaders = sorted(
        tickers,
        key=lambda item: item["quote_volume"],
        reverse=True,
    )[:TOP_LIMIT]

    rising = sum(
        1
        for ticker in tickers
        if ticker["change_percent"] > 0
    )

    total_volume = sum(ticker["quote_volume"] for ticker in tickers)

    average_change = (
        sum(ticker["change_percent"] for ticker in tickers) / len(tickers)
        if tickers
        else 0.0
    )

    bitcoin = next(
        (
            ticker
            for ticker in tickers
            if ticker["symbol"] == "BTCUSDT"
        ),
        None,
    )

    breadth = rising / len(tickers) * 100 if tickers else 50.0

    if breadth >= 65:
        pulse = {"label": "PİYASA GENİŞ ÇAPLI YÜKSELİŞTE", "tone": "positive"}
    elif breadth >= 52:
        pulse = {"label": "PİYASA POZİTİF EĞİLİMLİ", "tone": "positive"}
    elif breadth <= 35:
        pulse = {"label": "PİYASA GENİŞ ÇAPLI DÜŞÜŞTE", "tone": "danger"}
    elif breadth <= 48:
        pulse = {"label": "PİYASA NEGATİF EĞİLİMLİ", "tone": "danger"}
    else:
        pulse = {"label": "PİYASA KARARSIZ", "tone": "neutral"}

    return {
        "updated_at": exchange_now_ms(),
        "symbol_count": len(tickers),
        "money_flow": picks_module.money_flow(tickers),
        "picks": remembered_picks(tickers),
        "gainers": [enrich_ticker(item) for item in gainers],
        "losers": [enrich_ticker(item) for item in losers],
        "volume_leaders": [
            enrich_ticker(item) for item in volume_leaders
        ],
        "tickers": tickers,
        "market": {
            "rising": rising,
            "falling": len(tickers) - rising,
            "breadth_percent": breadth,
            "average_change": average_change,
            "total_volume": total_volume,
            "btc_price": bitcoin["price"] if bitcoin else 0.0,
            "btc_change": bitcoin["change_percent"] if bitcoin else 0.0,
            "pulse_label": pulse["label"],
            "pulse_tone": pulse["tone"],
        },
        "stale": False,
    }


# Sunucu modunun sinyal defteri. Uygulamada bu işi telefonun
# kendi deposu yapar; karar veren kod ikisinde de aynıdır.
journal = journal_module.Journal()


def journal_stats() -> dict:
    """Ölçülen isabet karnesi."""

    return journal.stats()


def journal_clear() -> dict:
    journal.clear()

    return {"cleared": True}


def journal_candles(symbol: str, interval: str, limit: int):
    """Defterin ölçüm turu için kapanmış mumlar.

    Ölçüm yalnızca kapanmış mumla yapılır; oluşmakta olan mumun
    yükseği ve düşüğü daha değişebilir.
    """

    closed, _forming = split_klines(
        get_klines(symbol, interval, limit),
        exchange_now_ms(),
    )

    return closed


def scanner_snapshot() -> dict:
    """Tarayıcının kullandığı ham anlık görüntü."""

    return build_market_snapshot(include_tickers=True)


def search_symbols(query: str, limit: int = 25) -> list[dict]:
    query = (query or "").strip().upper()

    symbols = get_spot_symbols()

    if not query:
        selected = symbols[:limit]
    else:
        starts = [
            symbol
            for symbol in symbols
            if symbol.startswith(query)
        ]

        contains = [
            symbol
            for symbol in symbols
            if query in symbol and symbol not in starts
        ]

        selected = (starts + contains)[:limit]

    return [
        {
            "symbol": symbol,
            "base_asset": get_symbol_meta(symbol)["base_asset"],
        }
        for symbol in selected
    ]


# --------------------------------------------------------------
# Coin detayı
# --------------------------------------------------------------


def forecast_intervals() -> list[str]:
    seen: list[str] = []

    for key in HORIZON_ORDER:
        interval = HORIZONS[key]["interval"]

        if interval not in seen:
            seen.append(interval)

    return seen


def build_coin_detail(
    symbol: str,
    interval: str | None = None,
    include_news: bool = True,
    fast: bool = False,
) -> dict:
    """Bir coin için tam odak paketi.

    Grafik mumları, emir defteri, son işlemler, teknik analiz,
    üç vadeli hedef tahmini, kural değerlendirmesi, veri kalitesi
    raporu, haber ve dış bağlantılar.

    Analiz yalnızca kapanmış mumlarla yapılır; oluşmakta olan mum
    sadece grafikte ve canlı fiyatta kullanılır.
    """

    symbol = symbol.upper()
    interval = normalize_interval(interval)

    cache_key = f"{symbol}:{interval}:{int(include_news)}:{int(fast)}"
    cached = _detail_cache.get(cache_key)

    if cached is not None:
        return {**cached, "cached": True}

    watch = Stopwatch()

    with _heavy_semaphore:
        # Kilidi beklerken başka bir istek aynı işi bitirmiş olabilir.
        cached = _detail_cache.get(cache_key)

        if cached is not None:
            return {**cached, "cached": True}

        watch.mark("kuyruk")

        meta = get_symbol_meta(symbol)

        intervals = forecast_intervals()

        if interval not in intervals:
            intervals = [interval] + intervals

        # İşçi sayısı isteğe göre ölçülür.

        # Sabit altı işçiyle, dört mum dilimi + fiyat + defter +
        # işlemler + vadeli + borsalar dokuz iş demekti: üçü boş
        # işçi bekliyor, yani ağ isteği sırayla gidiyordu. Paralel
        # sanılan bölüm aslında iki dalgaydı; ölçülen gecikmenin
        # kaynağı hesap değil bu kuyruktu.
        wants_market = (
            MARKET_ENABLED and symbol != MARKET_REFERENCE
        )

        task_count = (
            2
            + len(intervals)
            + (1 if wants_market else 0)
            + (0 if fast else 1)
            + (1 if FUTURES_ENABLED and not fast else 0)
            + (1 if QUOTES_ENABLED and not fast else 0)
        )

        with ThreadPoolExecutor(max_workers=task_count) as executor:
            ticker_future = executor.submit(get_ticker, symbol)
            book_future = executor.submit(get_order_book, symbol, 100)

            trades_future = (
                None
                if fast
                else executor.submit(get_agg_trades, symbol, AGG_TRADE_LIMIT)
            )

            futures_future = (
                executor.submit(get_futures_inputs, symbol)
                if FUTURES_ENABLED and not fast
                else None
            )

            # Yan veri: diğer borsaların fiyatı. Analizi bloklamaz,
            # yanıt vermezse boş geçilir.
            quotes_future = (
                executor.submit(collect_exchange_prices, symbol)
                if QUOTES_ENABLED and not fast
                else None
            )

            kline_futures = {
                candle_interval: executor.submit(
                    get_klines,
                    symbol,
                    candle_interval,
                    candle_limit_for(candle_interval),
                )
                for candle_interval in intervals
            }

            # Lokomotif mumları ana dalgada gider: ayrı beklenirse
            # her analize bir gidiş-dönüş daha eklenirdi. Sonuç
            # önbelleklidir, coinler arasında paylaşılır.
            market_future = (
                executor.submit(market_candles, MARKET_INTERVAL)
                if wants_market
                else None
            )

            ticker = ticker_future.result()
            order_book = book_future.result()

            trades = (
                trades_future.result()
                if trades_future is not None
                else []
            )

            candles_by_interval = {
                candle_interval: future.result()
                for candle_interval, future in kline_futures.items()
            }

            exchange_rows = (
                quotes_future.result()
                if quotes_future is not None
                else []
            )

            market_series = (
                market_future.result()
                if market_future is not None
                else []
            )

            futures_context = None

            if futures_future is not None:
                try:
                    futures_context = futures_module.build_context(
                        change_24h=ticker["change_percent"],
                        **futures_future.result(),
                    )
                except Exception:
                    futures_context = futures_module.unavailable(
                        "Vadeli veri alınamadı."
                    )

        watch.mark("veri")

        # Mumun kapanıp kapanmadığına cihazın saatiyle değil,
        # borsanın saatiyle karar verilir. Ölçüm önbelleklidir.
        now_ms = exchange_now_ms()

        # Oluşmakta olan mum göstergeleri bozar: yarım hacim,
        # yarım gövde. Analiz kapanmış mumlarla yapılır.
        closed_by_interval: dict[str, list[dict]] = {}
        quality_reports: list[dict] = []
        repair_reports: list[dict] = []
        gap_reports: list[dict] = []

        for candle_interval, candles in candles_by_interval.items():
            closed, _forming = split_klines(candles, now_ms)

            # Delik ölçülmekle kalmaz, artık analizden de
            # çıkarılır: göstergeler deliğin iki yakasını yan yana
            # okuyup olmamış bir sıçramayı gerçek sanmasın.
            # Kesintisiz son parça yetmiyorsa tam seri kalır ve
            # kararı veri güveni verir.
            closed, gap_cut = contiguous_tail(
                closed,
                INTERVAL_MINUTES.get(candle_interval, 15) * 60_000,
                DATA_MIN_CANDLES,
            )

            if gap_cut["applied"]:
                gap_reports.append({
                    "interval": candle_interval,
                    **gap_cut,
                })

            # Yalnız kalan aykırı baskının fitili komşularından
            # çıkan eşiğe çekilir; açılış ve kapanış el değmeden
            # kalır. Grafik ham seriyi göstermeye devam eder.
            repaired, repair = repair_candles(closed)

            closed_by_interval[candle_interval] = repaired

            if repair["count"]:
                repair_reports.append({
                    "interval": candle_interval,
                    **repair,
                })

            quality_reports.append(
                candle_quality(candles, candle_interval, now_ms)
            )

        trade_summary = summarize_trades(trades)
        display_candles = candles_by_interval[interval]
        closed_display = closed_by_interval[interval]

        try:
            analysis = analyze(
                symbol=symbol,
                interval=interval,
                candles=closed_display,
                order_book=order_book,
                change_24h=ticker["change_percent"],
            )
        except ValueError as error:
            analysis = {"error": str(error)}

        # Binance her zaman referans: kendi fiyatı listeye baştan
        # eklenir, diğerleri onun sağlamasını yapar.
        quotes_report = build_quotes(
            [
                {
                    "exchange": "binance",
                    "name": "Binance Global",
                    "short": "Binance",
                    "price": ticker["price"],
                    "color": "#f0b90b",
                    "mark": "B",
                }
            ]
            + [
                row
                for row in exchange_rows
                if row["exchange"] != "binance"
            ]
        )

        # Bot kendi verisinden daha emin olamaz: tazelik, delik,
        # aykırı baskı, mum kapsamı, saat sapması ve **borsalar
        # arası fiyat ayrışması** tek bir güven puanına indirgenir;
        # tahminin güveni bunu aşamaz.
        #
        # Ayrışma ölçülüyordu ama puana hiç girmiyordu: diğer
        # borsaları sağlama için çekip sonucunu kullanmamak, tek
        # kaynağa güvenmekle aynı şeydi.
        trust = data_confidence(
            quality_reports,
            quotes=quotes_report,
            clock=clock_status(),
            order_book=order_book,
        )

        # Lokomotif okuması: coinin kendi grafiği ne derse desin,
        # BTC sert hareket ettiğinde çoğu parite onu takip eder.
        # Kendisi lokomotif olan pariteye uygulanmaz.
        market_link = (
            market_alignment(
                closed_by_interval.get(MARKET_INTERVAL)
                or next(iter(closed_by_interval.values()), []),
                split_klines(market_series)[0],
            )
            if market_series
            else None
        )

        forecast = forecast_all(
            symbol=symbol,
            candles_by_interval=closed_by_interval,
            order_book=order_book,
            trade_summary=trade_summary,
            change_24h=ticker["change_percent"],
            futures=futures_context,
            data_confidence=trust,
            market=market_link,
        )

        timeframe_report = build_timeframes(
            closed_by_interval,
            [
                candle_interval
                for candle_interval in intervals
                if candle_interval in closed_by_interval
            ],
        )

        rule_report = rules.evaluate(
            ticker=ticker,
            forecast=forecast,
            order_book=order_book,
            quality_reports=quality_reports,
            futures=futures_context,
            quotes=quotes_report,
            timeframes=timeframe_report,
            data_confidence=trust,
        )

        watch.mark("analiz")

        news_block: dict = {}

        if include_news:
            try:
                # Haber ağ beklemesi yaratmamalı: elde ne varsa o
                # verilir, tazeleme arka planda sürer.
                coin_news = get_coin_news(
                    meta["base_asset"],
                    blocking=False,
                )

                news_block = {
                    **coin_news,
                    "sentiment": sentiment_summary(
                        coin_news["items"] or coin_news["general"]
                    ),
                }
            except Exception as error:
                news_block = {
                    "items": [],
                    "general": [],
                    "errors": [str(error)],
                    "sentiment": sentiment_summary([]),
                }

            watch.mark("haber")

        result = {
            "symbol": symbol,
            "base_asset": meta["base_asset"],
            "price_precision": meta["price_precision"],
            "interval": interval,
            "ticker": ticker,
            "analysis": analysis,
            "forecast": forecast,
            "rules": rule_report,
            "candles": chart_candles(display_candles),
            "order_book": order_book,
            "trades": trades[:25],
            "trade_summary": trade_summary,
            "futures": futures_context,
            "quotes": quotes_report,
            "market_link": market_link,
            "timeframes": timeframe_report,
            "news": news_block,
            "links": external_links(symbol, meta["base_asset"]),
            "data_quality": {
                "reports": quality_reports,
                "closed_candles": len(closed_display),
                "analysis_uses_closed_candles": True,
                "confidence": trust,
                "repairs": repair_reports,
                "gap_cuts": gap_reports,
                "clock": clock_status(),
            },
            "timing": watch.report(),
            "cached": False,
            "server_time": exchange_now_ms(),
        }

        _detail_cache.set(cache_key, result)
        _forecast_cache.set(symbol, forecast)

        # Üretilen her tahmin deftere yazılır; sonucu sonradan
        # gerçekleşen fiyatla ölçülür.
        journal.record(result, result["server_time"])

        return result


def build_forecast(symbol: str) -> dict:
    """Yalnızca tahmin bloğu (grafik ve haber olmadan)."""

    symbol = symbol.upper()

    cached = _forecast_cache.get(symbol)

    if cached is not None:
        return cached

    with _heavy_semaphore:
        cached = _forecast_cache.get(symbol)

        if cached is not None:
            return cached

        intervals = forecast_intervals()

        with ThreadPoolExecutor(max_workers=3 + len(intervals)) as executor:
            ticker_future = executor.submit(get_ticker, symbol)
            book_future = executor.submit(get_order_book, symbol, 100)
            trades_future = executor.submit(get_recent_trades, symbol, 50)

            futures = {
                candle_interval: executor.submit(
                    get_klines,
                    symbol,
                    candle_interval,
                    candle_limit_for(candle_interval),
                )
                for candle_interval in intervals
            }

            ticker = ticker_future.result()
            order_book = book_future.result()
            trades = trades_future.result()

            candles_by_interval = {
                key: future.result()
                for key, future in futures.items()
            }

        # Mumun kapanıp kapanmadığına borsa saatiyle karar
        # verilir; cihaz saati kaymış olabilir.
        now_ms = exchange_now_ms()

        closed_by_interval = {
            key: contiguous_tail(
                split_klines(value, now_ms)[0],
                INTERVAL_MINUTES.get(key, 15) * 60_000,
                DATA_MIN_CANDLES,
            )[0]
            for key, value in candles_by_interval.items()
        }

        forecast = forecast_all(
            symbol=symbol,
            candles_by_interval=closed_by_interval,
            order_book=order_book,
            trade_summary=summarize_trades(trades),
            change_24h=ticker["change_percent"],
        )

        _forecast_cache.set(symbol, forecast)

        return forecast


def build_live_update(symbol: str, interval: str | None = None) -> dict:
    """Odak ekranı için hafif canlı güncelleme."""

    symbol = symbol.upper()
    interval = normalize_interval(interval)

    with _heavy_semaphore:
        with ThreadPoolExecutor(max_workers=4) as executor:
            ticker_future = executor.submit(get_ticker, symbol)
            book_future = executor.submit(get_order_book, symbol, 50)
            trades_future = executor.submit(get_recent_trades, symbol, 25)
            candles_future = executor.submit(get_klines, symbol, interval, 3)

            ticker = ticker_future.result()
            order_book = book_future.result()
            trades = trades_future.result()
            candles = candles_future.result()

    return {
        "symbol": symbol,
        "interval": interval,
        "ticker": ticker,
        "order_book": order_book,
        "trades": trades[:25],
        "trade_summary": summarize_trades(trades),
        "candles": chart_candles(candles, 3),
        "server_time": exchange_now_ms(),
    }


def build_book_update(symbol: str) -> dict:
    """Yalnızca emir defteri — saniyelik yenileme için en hafif yol.

    Akış (WebSocket) kapalıyken defterin canlı kalması gerekir.
    Tam canlı güncelleme dört istek atar; bu iki istekle döner.
    """

    symbol = symbol.upper()

    with ThreadPoolExecutor(max_workers=2) as executor:
        book_future = executor.submit(get_order_book, symbol, 50)
        trades_future = executor.submit(get_recent_trades, symbol, 25)

        order_book = book_future.result()
        trades = trades_future.result()

    return {
        "symbol": symbol,
        "order_book": order_book,
        "trades": trades[:25],
        "trade_summary": summarize_trades(trades),
        "server_time": exchange_now_ms(),
    }


def build_candles(
    symbol: str,
    interval: str | None = None,
    limit: int = 180,
) -> dict:
    symbol = symbol.upper()
    interval = normalize_interval(interval)

    candles = get_klines(symbol, interval, min(max(limit, 30), 500))

    return {
        "symbol": symbol,
        "interval": interval,
        "candles": chart_candles(candles, limit),
        "server_time": exchange_now_ms(),
    }


# Liste satırındaki mini grafik: 24 saatlik seyir.
SPARK_INTERVAL = "1h"
SPARK_POINTS = 24

_spark_cache = TTLCache(SPARK_CACHE_SECONDS)

# Lokomotif mumları. Her coin analizinde yeniden indirilmesin:
# BTC herkes için aynıdır ve bir mum boyunca değişmez.
_market_cache_candles = TTLCache(FORECAST_CACHE_SECONDS)


def build_spark(symbols: list[str]) -> dict:
    """Liste satırları için 24 saatlik kapanış dizisi.

    Yüzde rozeti aynı %9'u düz bir tırmanış ile sıçrayıp geri
    dönmüş bir hareket için aynı gösteriyor; mini grafik bu farkı
    tek bakışta veriyor.

    Bu veri **analizi bekletmez**: liste çizildikten sonra ayrıca
    istenir. Yine de ucuz tutulur — sembol başına 24 saatlik mum,
    ve sonuç önbelleğe alınır; liste her tazelendiğinde yeniden
    indirilmez.
    """

    wanted = []

    for symbol in symbols:
        symbol = (symbol or "").upper()

        if symbol and symbol not in wanted:
            wanted.append(symbol)

        if len(wanted) >= SPARK_MAX_SYMBOLS:
            break

    series: dict[str, list[float]] = {}
    missing = []

    for symbol in wanted:
        cached = _spark_cache.get(symbol)

        if cached is not None:
            series[symbol] = cached
        else:
            missing.append(symbol)

    def load(symbol: str) -> tuple[str, list[float]]:
        try:
            candles = get_klines(symbol, SPARK_INTERVAL, SPARK_POINTS)
        except MarketDataError:
            return symbol, []

        return symbol, [
            round(float(candle["close"]), 10) for candle in candles
        ]

    if missing:
        # Tek dalga: işçi sayısı iş sayısına göre ölçülür.
        with ThreadPoolExecutor(max_workers=len(missing)) as executor:
            for symbol, closes in executor.map(load, missing):
                if closes:
                    _spark_cache.set(symbol, closes)

                series[symbol] = closes

    return {
        "interval": SPARK_INTERVAL,
        "series": series,
        "server_time": exchange_now_ms(),
    }


def build_signals() -> dict:
    """Listede gösterilecek açık tahminler.

    Bot hangi coinlerde açık tahmini olduğunu yalnızca İsabet
    sekmesinde söylüyordu; listeye bakarken "bunun sinyali var mı"
    sorusunun yanıtı yoktu. Defter zaten cihazda, ağ isteği yok.
    """

    return {
        "signals": journal.open_signals(),
        "server_time": exchange_now_ms(),
    }


def build_news(
    symbol: str | None = None,
    blocking: bool = False,
) -> dict:
    if symbol:
        meta = get_symbol_meta(symbol)
        data = get_coin_news(meta["base_asset"], blocking=blocking)

        return {
            **data,
            "symbol": symbol.upper(),
            "sentiment": sentiment_summary(
                data["items"] or data["general"]
            ),
        }

    data = get_news(blocking=blocking)

    return {
        **data,
        "sentiment": sentiment_summary(data["items"]),
        "ready": bool(data["items"]),
    }


def health(scanner=None) -> dict:
    payload = {
        "status": "ok",
        "server_time": exchange_now_ms(),
        # Saat borsayla senkron; arayüz yaşları bununla hesaplar.
        "clock": clock_status(),
        "binance": connection_status(),
        "horizons": {
            key: {
                "title": HORIZONS[key]["title"],
                "interval": HORIZONS[key]["interval"],
                "horizon": HORIZONS[key]["horizon"],
            }
            for key in HORIZON_ORDER
        },
    }

    if scanner is not None:
        payload["scanner"] = scanner.status()

    return payload
