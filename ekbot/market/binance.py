"""Binance Global public REST istemcisi.

API anahtarı gerekmez; yalnızca herkese açık piyasa verisi
okunur.

Hız için üç şey yapılır:

1. Bağlantılar havuzda tutulur (keep-alive), böylece her istekte
   yeniden TLS el sıkışması yapılmaz.
2. Yanıtlar gzip ile sıkıştırılmış istenir; mum listeleri mobil
   bağlantıda birkaç kat küçülür.
3. Bir adres yanıt vermezse sıradaki adres denenir ve son
   başarılı adres hatırlanır.
"""

from __future__ import annotations

import gzip
import http.client
import math
import json
import threading
import time
import urllib.parse
import zlib
from concurrent.futures import ThreadPoolExecutor

from analysis.quality import true_range_outliers
from market import clock
from config import (
    BINANCE_BASE_URLS,
    FUTURES_BASE_URL,
    CANDLE_LIMIT,
    EXCHANGE_CACHE_SECONDS,
    EXCLUDED_BASE_ASSETS,
    EXCLUDED_SUFFIXES,
    CLOCK_SYNC_SECONDS,
    INTERVAL_MINUTES,
    OUTLIER_FACTOR,
    REQUEST_RETRIES,
    REQUEST_TIMEOUT,
)


class MarketDataError(RuntimeError):
    """Binance verisi alınamadığında yükseltilir."""


_exchange_cache: dict = {
    "expires_at": 0.0,
    "symbols": [],
    "meta": {},
}

_exchange_lock = threading.Lock()

# Son başarılı adres. Bir sonraki istek doğrudan oradan başlar.
_preferred_base = {
    "url": BINANCE_BASE_URLS[0] if BINANCE_BASE_URLS else "",
}

_status = {
    "last_error": "",
    "last_success_at": 0.0,
    "failures": 0,
    "requests": 0,
    "last_latency_ms": 0.0,
}


# --------------------------------------------------------------
# Borsa saati
# --------------------------------------------------------------
#
# Saatin kendisi `market/clock.py` içindedir; burada yalnızca
# ölçüm yapılır. Zaman damgası üreten her yer clock modülünden
# okur, bu dosyadan değil.


def sync_clock(force: bool = False) -> dict:
    """Borsa saatiyle cihaz saati arasındaki sapmayı ölçer.

    Ölçüm önbelleklidir: `CLOCK_SYNC_SECONDS` dolmadan yeniden
    istek yapılmaz, bu yüzden sıcak yolda çağrılması ücretsizdir.

    Ölçüm başarısızsa sapma korunur ve analiz durmaz; yalnızca
    veri güveni düşer.
    """

    if not force and not clock.needs_sync(CLOCK_SYNC_SECONDS):
        return clock.status()

    try:
        started = clock.device_now_ms()
        data = request_json("/api/v3/time", {})
        finished = clock.device_now_ms()

        return clock.apply(data["serverTime"], started, finished)

    except Exception as error:
        return clock.mark_failure(error)


def clock_status() -> dict:
    return clock.status()


def exchange_now_ms() -> int:
    """Borsa saatine göre şimdiki zaman (ms)."""

    return clock.now_ms()


def connection_status() -> dict:
    return {
        "base_url": _preferred_base["url"],
        "last_error": _status["last_error"],
        "last_success_at": int(_status["last_success_at"] * 1000),
        "failures": _status["failures"],
        "requests": _status["requests"],
        "last_latency_ms": _status["last_latency_ms"],
    }


def _ordered_bases() -> list[str]:
    preferred = _preferred_base["url"]

    bases = [
        base
        for base in BINANCE_BASE_URLS
        if base != preferred
    ]

    return ([preferred] + bases) if preferred else bases


class ConnectionPool:
    """Adres başına açık bağlantıları saklar.

    Aynı bağlantının tekrar kullanılması, her istekte yaşanan
    TLS el sıkışmasını ortadan kaldırır. Bu, telefon bağlantısında
    tek bir coin analizinde saniyeler kazandırır.
    """

    # Havuz, tam analizin aynı anda açtığı bağlantı sayısından
    # dar olmamalı: dar havuz her turda birkaç bağlantıyı kapatır
    # ve bir sonraki tur onları TLS el sıkışmasıyla yeniden kurar.
    # Bekleyen isteğin en pahalı bölümü budur.
    def __init__(self, max_idle: int = 12) -> None:
        self.max_idle = max_idle
        self._idle: dict[str, list] = {}
        self._lock = threading.Lock()

    def acquire(self, base_url: str, timeout: float):
        with self._lock:
            connections = self._idle.get(base_url) or []

            while connections:
                connection = connections.pop()

                # Karşı taraf bağlantıyı kapatmış olabilir.
                if getattr(connection, "sock", None) is not None:
                    connection.timeout = timeout
                    return connection

        parsed = urllib.parse.urlparse(base_url)

        if parsed.scheme == "http":
            return http.client.HTTPConnection(
                parsed.netloc,
                timeout=timeout,
            )

        return http.client.HTTPSConnection(
            parsed.netloc,
            timeout=timeout,
        )

    def release(self, base_url: str, connection) -> None:
        with self._lock:
            connections = self._idle.setdefault(base_url, [])

            if len(connections) >= self.max_idle:
                close_quietly(connection)
                return

            connections.append(connection)

    def discard(self, connection) -> None:
        close_quietly(connection)

    def clear(self) -> None:
        with self._lock:
            for connections in self._idle.values():
                for connection in connections:
                    close_quietly(connection)

            self._idle.clear()


def close_quietly(connection) -> None:
    try:
        connection.close()
    except Exception:
        pass


_pool = ConnectionPool()


def decode_body(response, payload: bytes) -> bytes:
    encoding = (response.getheader("Content-Encoding") or "").lower()

    if "gzip" in encoding:
        return gzip.decompress(payload)

    if "deflate" in encoding:
        return zlib.decompress(payload, -zlib.MAX_WBITS)

    return payload


def request_json(
    path: str,
    params: dict | None = None,
    timeout: float = REQUEST_TIMEOUT,
) -> object:
    query = urllib.parse.urlencode(params or {})
    target = f"{path}?{query}" if query else path

    last_error: Exception | None = None

    for base_url in _ordered_bases():
        for attempt in range(REQUEST_RETRIES + 1):
            started = time.perf_counter()
            connection = _pool.acquire(base_url, timeout)

            try:
                connection.request(
                    "GET",
                    target,
                    headers={
                        "User-Agent": "SignalBot/3.1",
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                        "Connection": "keep-alive",
                    },
                )

                response = connection.getresponse()
                body = decode_body(response, response.read())
                status = response.status

                if status == 200:
                    payload = json.loads(body.decode("utf-8"))

                    _pool.release(base_url, connection)

                    elapsed = (time.perf_counter() - started) * 1000

                    _preferred_base["url"] = base_url
                    _status["last_success_at"] = time.time()
                    _status["last_error"] = ""
                    _status["last_latency_ms"] = round(elapsed, 1)
                    _status["requests"] += 1

                    return payload

                _pool.discard(connection)

                message = body.decode("utf-8", "replace")[:200]
                last_error = MarketDataError(
                    f"HTTP {status}: {message}"
                )

                # Hız sınırı: bekleyip başka adrese geç.
                if status in (418, 429):
                    time.sleep(1.0 * (attempt + 1))
                    break

                # Diğer 4xx isteğin kendisiyle ilgilidir.
                if 400 <= status < 500:
                    raise MarketDataError(
                        f"Binance isteği reddetti ({status}): {path}"
                    )

                time.sleep(0.3 * (attempt + 1))

            except MarketDataError:
                raise

            except Exception as error:  # ağ / zaman aşımı
                _pool.discard(connection)
                last_error = error
                time.sleep(0.25 * (attempt + 1))

    _status["failures"] += 1
    _status["last_error"] = str(last_error) if last_error else "bilinmiyor"

    raise MarketDataError(
        f"Binance verisine ulaşılamadı: {path} ({_status['last_error']})"
    )


def valid_spot_symbol(item: dict) -> bool:
    symbol = str(item.get("symbol", ""))
    base_asset = str(item.get("baseAsset", ""))
    quote_asset = str(item.get("quoteAsset", ""))

    if item.get("status") != "TRADING":
        return False

    if not item.get("isSpotTradingAllowed", True):
        return False

    if quote_asset != "USDT":
        return False

    if base_asset in EXCLUDED_BASE_ASSETS:
        return False

    if any(
        base_asset.endswith(suffix)
        for suffix in EXCLUDED_SUFFIXES
    ):
        return False

    if not symbol.endswith("USDT"):
        return False

    return True


def _tick_precision(item: dict) -> int:
    """tickSize değerinden ondalık hane sayısını üretir."""

    for filter_item in item.get("filters", []):
        if filter_item.get("filterType") != "PRICE_FILTER":
            continue

        tick_size = str(filter_item.get("tickSize", "")).rstrip("0")

        if "." in tick_size:
            return len(tick_size.split(".", 1)[1])

        return 0

    return int(item.get("quotePrecision", 8) or 8)


def fetch_exchange_info() -> dict:
    """Sembol listesini olabildiğince küçük indirir.

    Tam `exchangeInfo` yanıtı 8 MB'ı aşmış durumda ve boyutun
    çoğunu bizim hiç okumadığımız izin kümeleri kaplıyor.
    `showPermissionSets=false` bu bloğu kaldırır,
    `permissions=SPOT` spot dışı pariteleri eler.

    Bu parametreler borsa tarafında değişirse istek 400 döner;
    o durumda sade istekle yeniden denenir. Yani küçültme bir
    hızlandırmadır, bağımlılık değildir.
    """

    try:
        data = request_json(
            "/api/v3/exchangeInfo",
            {
                "permissions": "SPOT",
                "showPermissionSets": "false",
            },
        )

        if data.get("symbols"):
            return data

    except Exception:
        # Parametreler kabul edilmedi ya da istek düştü.
        pass

    return request_json("/api/v3/exchangeInfo")


def _refresh_exchange_info() -> None:
    data = fetch_exchange_info()

    symbols: list[str] = []
    meta: dict[str, dict] = {}

    for item in data.get("symbols", []):
        if not valid_spot_symbol(item):
            continue

        symbol = item["symbol"]
        symbols.append(symbol)

        meta[symbol] = {
            "symbol": symbol,
            "base_asset": item["baseAsset"],
            "quote_asset": item["quoteAsset"],
            "price_precision": _tick_precision(item),
        }

    _exchange_cache["symbols"] = sorted(symbols)
    _exchange_cache["meta"] = meta
    _exchange_cache["expires_at"] = time.time() + EXCHANGE_CACHE_SECONDS


def get_spot_symbols(force_refresh: bool = False) -> list[str]:
    now = time.time()

    with _exchange_lock:
        if (
            force_refresh
            or not _exchange_cache["symbols"]
            or now >= _exchange_cache["expires_at"]
        ):
            try:
                _refresh_exchange_info()
            except MarketDataError:
                # Elde eski liste varsa onunla devam et.
                if not _exchange_cache["symbols"]:
                    raise

        return list(_exchange_cache["symbols"])


def get_symbol_meta(symbol: str) -> dict:
    get_spot_symbols()

    return _exchange_cache["meta"].get(
        symbol.upper(),
        {
            "symbol": symbol.upper(),
            "base_asset": symbol.upper().removesuffix("USDT"),
            "quote_asset": "USDT",
            "price_precision": 6,
        },
    )


def is_supported(symbol: str) -> bool:
    return symbol.upper() in set(get_spot_symbols())


def get_all_tickers() -> list[dict]:
    rows = request_json("/api/v3/ticker/24hr")

    allowed = set(get_spot_symbols())
    meta = _exchange_cache["meta"]
    tickers: list[dict] = []

    for row in rows:
        symbol = str(row.get("symbol", ""))

        if symbol not in allowed:
            continue

        try:
            last_price = float(row["lastPrice"])
            change_percent = float(row["priceChangePercent"])
            quote_volume = float(row["quoteVolume"])
            high_price = float(row["highPrice"])
            low_price = float(row["lowPrice"])
            open_price = float(row["openPrice"])
            trade_count = int(row.get("count", 0))
        except (KeyError, TypeError, ValueError):
            continue

        if last_price <= 0:
            continue

        symbol_meta = meta.get(symbol, {})

        # Fiyatın 24 saatlik aralık içindeki konumu (0 dip, 1 tepe).
        span = high_price - low_price
        range_position = (
            (last_price - low_price) / span
            if span > 0
            else 0.5
        )

        tickers.append({
            "symbol": symbol,
            "base_asset": symbol_meta.get(
                "base_asset",
                symbol.removesuffix("USDT"),
            ),
            "price": last_price,
            "change_percent": change_percent,
            "quote_volume": quote_volume,
            "open": open_price,
            "high": high_price,
            "low": low_price,
            "range_position": range_position,
            "trade_count": trade_count,
            "price_precision": symbol_meta.get("price_precision", 6),
        })

    if not tickers:
        raise MarketDataError("Binance ticker listesi boş döndü.")

    return tickers


def get_ticker(symbol: str) -> dict:
    data = request_json(
        "/api/v3/ticker/24hr",
        {"symbol": symbol.upper()},
    )

    meta = get_symbol_meta(symbol)

    high = float(data["highPrice"])
    low = float(data["lowPrice"])
    price = float(data["lastPrice"])
    span = high - low

    return {
        "symbol": data["symbol"],
        "base_asset": meta["base_asset"],
        "price": price,
        "change_percent": float(data["priceChangePercent"]),
        "price_change": float(data["priceChange"]),
        "open": float(data["openPrice"]),
        "high": high,
        "low": low,
        "range_position": (
            (price - low) / span if span > 0 else 0.5
        ),
        "volume": float(data["volume"]),
        "quote_volume": float(data["quoteVolume"]),
        "trade_count": int(data.get("count", 0)),
        "price_precision": meta["price_precision"],
    }


def parse_kline(row: list) -> dict:
    return {
        "open_time": int(row[0]),
        "open": float(row[1]),
        "high": float(row[2]),
        "low": float(row[3]),
        "close": float(row[4]),
        "volume": float(row[5]),
        "close_time": int(row[6]),
        "quote_volume": float(row[7]),
        "trade_count": int(row[8]),
        "taker_buy_base": float(row[9]),
        "taker_buy_quote": float(row[10]),
    }


# Agresif alım hacmi toplam hacmi aşamaz. Ondalık yuvarlamadan
# gelen minik taşmalar için küçük bir pay bırakılır.
TAKER_TOLERANCE = 1.001


class SanitizedCandles(list):
    """Temizlenmiş mum listesi.

    Her yerde sıradan bir liste gibi davranır; ek olarak kaç
    satırın atıldığını taşır. Atılan satır sessiz kalmamalı:
    veri güveni bunu okur ve puanı düşürür.
    """

    dropped = 0


def finite(value: float) -> bool:
    """Sayı gerçekten bir sayı mı?

    `float("nan")` her karşılaştırmada False döndürür: `nan <= 0`
    da, `nan < 0` da yanlıştır. Bu yüzden sıradan bir eşik
    denetimi NaN'ı yakalayamaz ve bozuk mum sessizce göstergelere
    kadar gider.
    """

    return isinstance(value, (int, float)) and math.isfinite(value)


def valid_candle(candle: dict) -> bool:
    """Mum kendi içinde tutarlı mı?

    Fiyatın pozitif olması yetmez. Gövdenin fitilin dışına taşması
    (`close > high` gibi) imkânsızdır ama bozuk bir satırda
    görülür; geçerse `shape()` negatif fitil üretir ve formasyon
    okuması anlamsızlaşır.
    """

    prices = (
        candle["open"],
        candle["high"],
        candle["low"],
        candle["close"],
    )

    if not all(finite(value) for value in prices):
        return False

    if min(prices) <= 0:
        return False

    if candle["high"] < candle["low"]:
        return False

    # Gövde fitilin içinde kalmalı.
    if candle["high"] < max(candle["open"], candle["close"]):
        return False

    if candle["low"] > min(candle["open"], candle["close"]):
        return False

    for key in ("volume", "quote_volume", "taker_buy_base", "taker_buy_quote"):
        value = candle.get(key, 0.0)

        if not finite(value) or value < 0:
            return False

    # Agresif alım toplam hacmi aşamaz.
    if candle.get("taker_buy_quote", 0.0) > candle.get(
        "quote_volume",
        0.0,
    ) * TAKER_TOLERANCE:
        return False

    return True


def sanitize_klines(
    rows: list,
    interval: str,
) -> list[dict]:
    """Ham mum listesini okunabilir ve güvenilir hale getirir.

    Bozuk satırlar atılır, tekrar eden zaman damgaları teke
    indirilir ve liste zamana göre sıralanır. Böylece göstergeler
    hatalı veriyle çalışmaz.
    """

    candles = SanitizedCandles()
    seen: set[int] = set()

    for row in rows:
        try:
            candle = parse_kline(row)
        except (KeyError, IndexError, TypeError, ValueError):
            candles.dropped += 1
            continue

        if candle["open_time"] in seen:
            # Tekrar eden zaman damgası bozukluk değildir;
            # aynı mumun iki kez gelmesi sayıma girmez.
            continue

        if not valid_candle(candle):
            candles.dropped += 1
            continue

        seen.add(candle["open_time"])
        candles.append(candle)

    candles.sort(key=lambda item: item["open_time"])

    return candles


def is_closed(candle: dict, now_ms: int | None = None) -> bool:
    """Mum tamamlandı mı?

    Binance listenin sonunda oluşmakta olan mumu da döndürür.
    Yarım mum ile hesaplanan RSI, ATR ve hacim oranı yanıltıcıdır;
    bu yüzden analizde yalnızca kapanmış mumlar kullanılır.
    """

    reference = now_ms if now_ms is not None else exchange_now_ms()

    return candle["close_time"] <= reference


def split_klines(
    candles: list[dict],
    now_ms: int | None = None,
) -> tuple[list[dict], dict | None]:
    if not candles:
        return [], None

    if is_closed(candles[-1], now_ms):
        return candles, None

    return candles[:-1], candles[-1]


def candle_quality(
    candles: list[dict],
    interval: str,
    now_ms: int | None = None,
) -> dict:
    """Veri kalitesi raporu.

    Kural motoru, veri eski ya da eksikse sinyal üretilmesini
    engellemek için bu raporu kullanır.
    """

    reference = now_ms if now_ms is not None else exchange_now_ms()
    step_ms = INTERVAL_MINUTES.get(interval, 15) * 60_000

    closed, forming = split_klines(candles, reference)

    gaps = 0

    for index in range(1, len(closed)):
        distance = closed[index]["open_time"] - closed[index - 1]["open_time"]

        if distance > step_ms * 1.5:
            gaps += 1

    last_close_age = (
        (reference - closed[-1]["close_time"]) / 1000
        if closed
        else None
    )

    forming_progress = 0.0

    if forming and step_ms:
        elapsed = reference - forming["open_time"]
        forming_progress = max(0.0, min(1.0, elapsed / step_ms))

    # Kapanmış son mum bir periyottan fazla gerideyse veri eskimiştir.
    stale = (
        last_close_age is None
        or last_close_age > (step_ms / 1000) * 2
    )

    # Yalnız kalan aykırı baskı: tek bir hatalı tik ortalamaya
    # dayalı ölçüleri savurur. Mum silinmez, işaretlenir.
    outliers = true_range_outliers(closed, OUTLIER_FACTOR)

    return {
        "interval": interval,
        "closed_count": len(closed),
        "has_forming_candle": forming is not None,
        "forming_progress": round(forming_progress, 3),
        "gaps": gaps,
        "last_close_age_seconds": (
            round(last_close_age, 1) if last_close_age is not None else None
        ),
        "stale": bool(stale),
        "outliers": {
            "count": outliers["count"],
            "max_ratio": outliers["max_ratio"],
            "share": outliers["share"],
        },
        # Temizlikte atılan bozuk satır sayısı; veri güveni okur.
        "dropped": getattr(candles, "dropped", 0),
    }


def get_klines(
    symbol: str,
    interval: str,
    limit: int = CANDLE_LIMIT,
) -> list[dict]:
    rows = request_json(
        "/api/v3/klines",
        {
            "symbol": symbol.upper(),
            "interval": interval,
            "limit": max(1, min(int(limit), 1000)),
        },
    )

    return sanitize_klines(rows, interval)


def get_order_book(symbol: str, limit: int = 100) -> dict:
    data = request_json(
        "/api/v3/depth",
        {
            "symbol": symbol.upper(),
            "limit": limit,
        },
    )

    bids = [
        {
            "price": float(price),
            "quantity": float(quantity),
            "value": float(price) * float(quantity),
        }
        for price, quantity in data["bids"]
    ]

    asks = [
        {
            "price": float(price),
            "quantity": float(quantity),
            "value": float(price) * float(quantity),
        }
        for price, quantity in data["asks"]
    ]

    return summarize_order_book(bids, asks)


def sanitize_levels(levels: list[dict], descending: bool) -> tuple:
    """Derinlik kademelerini temizler ve sıralar.

    Mum listesi temizleniyordu, emir defteri temizlenmiyordu.
    Oysa buradaki bozukluk daha sinsidir: sırasız gelen bir
    kademe "en iyi alış"ı yanlış okutur, negatif miktar
    dengesizliği matematiksel olarak imkânsız bir yere taşır.
    """

    clean = []
    dropped = 0

    for item in levels or []:
        price = item.get("price", 0.0)
        quantity = item.get("quantity", 0.0)

        if not finite(price) or not finite(quantity):
            dropped += 1
            continue

        if price <= 0 or quantity <= 0:
            dropped += 1
            continue

        clean.append({
            "price": price,
            "quantity": quantity,
            "value": price * quantity,
        })

    # Sıra borsadan gelir ama garanti edilmez; en iyi fiyat
    # yanlış okunursa makas da yanlış olur.
    clean.sort(key=lambda item: item["price"], reverse=descending)

    return clean, dropped


def summarize_order_book(
    bids: list[dict],
    asks: list[dict],
) -> dict:
    """Ham derinlik kayıtlarını özetler.

    Ağdan bağımsız olduğu için test edilebilir; tahmin motoru
    duvar (wall) bilgisini buradan alır.
    """

    bids, bid_dropped = sanitize_levels(bids, True)
    asks, ask_dropped = sanitize_levels(asks, False)

    bid_value = sum(item["value"] for item in bids)
    ask_value = sum(item["value"] for item in asks)
    total_value = bid_value + ask_value

    imbalance = (
        0.0
        if total_value == 0
        else (bid_value - ask_value) / total_value
    )

    best_bid = bids[0]["price"] if bids else 0.0
    best_ask = asks[0]["price"] if asks else 0.0

    # Çapraz defter: en iyi alış en iyi satıştan yüksek olamaz.
    #
    # Eskiden makas sıfıra kırpılıyordu; bayat ya da bozuk bir
    # anlık görüntü ekranda **kusursuz likidite** gibi görünüyordu.
    # Bozuk verinin en tehlikeli hâli budur: yanlış olduğu değil,
    # ideal olduğu izlenimi verir.
    crossed = bool(best_bid and best_ask and best_bid >= best_ask)

    # Çaprazlık bir "sıfır makas" değil, ölçülemeyen bir makastır.
    # Sayı yine de bir sayı kalır — `None` döndürmek kuralları ve
    # arayüzü çökertirdi — ama **kötü** yöne yazılır: çapraşmanın
    # büyüklüğü makas gibi okunur, böylece bu defteri okuyan her
    # kod onu likit değil, güvenilmez sayar.
    spread = abs(best_ask - best_bid)

    midpoint = (
        (best_ask + best_bid) / 2
        if best_ask and best_bid
        else 0.0
    )

    spread_percent = spread / midpoint * 100 if midpoint else 0.0

    return {
        "bids": bids[:20],
        "asks": asks[:20],
        "bid_value": bid_value,
        "ask_value": ask_value,
        "bid_percent": (
            bid_value / total_value * 100 if total_value else 50.0
        ),
        "ask_percent": (
            ask_value / total_value * 100 if total_value else 50.0
        ),
        "imbalance": imbalance,
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": spread,
        "spread_percent": spread_percent,
        "crossed": crossed,
        "dropped_levels": bid_dropped + ask_dropped,
        "largest_bid": max(
            bids,
            key=lambda item: item["value"],
            default=None,
        ),
        "largest_ask": max(
            asks,
            key=lambda item: item["value"],
            default=None,
        ),
        "bid_walls": detect_walls(bids, "bid"),
        "ask_walls": detect_walls(asks, "ask"),
    }


def detect_walls(
    levels: list[dict],
    side: str,
    threshold: float = 2.5,
    limit: int = 4,
) -> list[dict]:
    """Ortalamanın belirgin üzerindeki emir yığınlarını bulur.

    Bu seviyeler fiyat için mıknatıs ya da bariyer görevi görür;
    hedef bölgesi hesabında kullanılır.
    """

    if not levels:
        return []

    average = sum(item["value"] for item in levels) / len(levels)

    if average <= 0:
        return []

    walls = [
        {
            "price": item["price"],
            "value": item["value"],
            "quantity": item["quantity"],
            "ratio": item["value"] / average,
            "side": side,
        }
        for item in levels
        if item["value"] >= average * threshold
    ]

    walls.sort(key=lambda item: item["value"], reverse=True)

    return walls[:limit]


def get_recent_trades(symbol: str, limit: int = 50) -> list[dict]:
    rows = request_json(
        "/api/v3/trades",
        {
            "symbol": symbol.upper(),
            "limit": limit,
        },
    )

    return [
        {
            "id": row["id"],
            "price": float(row["price"]),
            "quantity": float(row["qty"]),
            "quote_value": float(row["price"]) * float(row["qty"]),
            "time": int(row["time"]),
            "buyer_is_maker": bool(row["isBuyerMaker"]),
            "side": "sell" if row["isBuyerMaker"] else "buy",
        }
        for row in reversed(rows)
    ]


def get_agg_trades(symbol: str, limit: int = 500) -> list[dict]:
    """Toplulaştırılmış işlemler.

    /trades yalnızca son birkaç işlemi verir; aggTrades aynı
    fiyattan gerçekleşenleri birleştirdiği için aynı istek
    boyutunda çok daha geniş bir pencere taşır.
    """

    rows = request_json(
        "/api/v3/aggTrades",
        {
            "symbol": symbol.upper(),
            "limit": max(1, min(limit, 1000)),
        },
    )

    return [
        {
            "id": row["a"],
            "price": float(row["p"]),
            "quantity": float(row["q"]),
            "quote_value": float(row["p"]) * float(row["q"]),
            "time": int(row["T"]),
            "buyer_is_maker": bool(row["m"]),
            "side": "sell" if row["m"] else "buy",
        }
        for row in reversed(rows)
    ]


def futures_request_json(
    path: str,
    params: dict | None = None,
    timeout: float = REQUEST_TIMEOUT,
) -> object:
    """Vadeli uç noktaları ayrı bir adreste yaşar."""

    query = urllib.parse.urlencode(params or {})
    target = f"{path}?{query}" if query else path

    connection = _pool.acquire(FUTURES_BASE_URL, timeout)

    try:
        connection.request(
            "GET",
            target,
            headers={
                "User-Agent": "SignalBot/4.2",
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "Connection": "keep-alive",
            },
        )

        response = connection.getresponse()
        body = decode_body(response, response.read())
        status = response.status

        if status != 200:
            _pool.discard(connection)
            raise MarketDataError(f"Vadeli veri yanıtı: {status}")

        payload = json.loads(body.decode("utf-8"))
        _pool.release(FUTURES_BASE_URL, connection)

        return payload

    except MarketDataError:
        raise

    except Exception as error:
        _pool.discard(connection)
        raise MarketDataError(f"Vadeli veri alınamadı: {error}") from error


def get_futures_inputs(symbol: str) -> dict:
    """Vadeli bağlam için gereken ham veriler.

    Üç uç nokta aynı anda çağrılır; sıralı çekilirse tek başına
    analiz bütçesinin üçte birini yerdi.
    """

    symbol = symbol.upper()

    def safe(path: str, params: dict, fallback):
        try:
            return futures_request_json(path, params)
        except MarketDataError:
            return fallback

    with ThreadPoolExecutor(max_workers=3) as executor:
        premium_future = executor.submit(
            safe,
            "/fapi/v1/premiumIndex",
            {"symbol": symbol},
            None,
        )

        history_future = executor.submit(
            safe,
            "/futures/data/openInterestHist",
            {"symbol": symbol, "period": "5m", "limit": 12},
            [],
        )

        ratio_future = executor.submit(
            safe,
            "/futures/data/globalLongShortAccountRatio",
            {"symbol": symbol, "period": "5m", "limit": 1},
            [],
        )

        premium = premium_future.result()
        history = history_future.result()
        ratios = ratio_future.result()

    return {
        "premium": premium if isinstance(premium, dict) else None,
        "open_interest_history": history if isinstance(history, list) else [],
        "long_short": ratios[-1] if isinstance(ratios, list) and ratios else None,
    }


def summarize_trades(trades: list[dict]) -> dict:
    """Son işlemlerden alıcı/satıcı baskısını çıkarır."""

    if not trades:
        return {
            "buy_value": 0.0,
            "sell_value": 0.0,
            "buy_percent": 50.0,
            "pressure": 0.0,
            "count": 0,
        }

    buy_value = sum(
        trade["quote_value"]
        for trade in trades
        if trade["side"] == "buy"
    )

    sell_value = sum(
        trade["quote_value"]
        for trade in trades
        if trade["side"] == "sell"
    )

    total = buy_value + sell_value

    return {
        "buy_value": buy_value,
        "sell_value": sell_value,
        "buy_percent": (
            buy_value / total * 100 if total else 50.0
        ),
        "pressure": (
            (buy_value - sell_value) / total if total else 0.0
        ),
        "count": len(trades),
    }
