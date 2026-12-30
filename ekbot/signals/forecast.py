"""Hedef bölgesi tahmin motoru.

Üç girdiyi birlikte değerlendirir:

1. Mum yapısı  — trend, momentum, volatilite, salınım seviyeleri
2. Hacim       — hacim profili, OBV, agresif alıcı oranı
3. Order book  — alış/satış dengesizliği ve büyük emir duvarları

Çıktı her vade için aynı biçimdedir: yön olasılığı, yukarı ve
aşağı hedef bölgeleri, geçersizlik seviyesi, beklenen aralık ve
gerekçeler.

Not: Bu bir olasılık modelidir, kesin fiyat vaadi değildir.
"""

from __future__ import annotations

import math

from analysis.patterns import detect as detect_patterns
from analysis.indicators import (
    adx,
    atr,
    bollinger,
    candle_body_stats,
    cluster_levels,
    ema_last,
    divergence,
    fibonacci_levels,
    linear_regression,
    liquidity_sweep,
    market_alignment,
    market_structure,
    macd,
    obv_trend,
    rsi,
    squeeze_ratio,
    stochastic_rsi,
    swing_points,
    taker_buy_ratio,
    volume_profile,
    volume_ratio,
    vwap,
)
from analysis.quality import (
    MAD_TO_SIGMA,
    confidence_ceiling,
    median_absolute_deviation,
    probability_ceiling,
    robust_atr,
)
from config import (
    ENTRY_ZONE_ATR,
    TARGET_GAP,
    TARGET_MAX_REACH,
    TARGET_MIN_REACH,
    ENTRY_ZONE_EDGE,
    ENTRY_ZONE_MARGIN,
    HORIZON_ORDER,
    HORIZONS,
    INTERVAL_MINUTES,
    RISK_REWARD_GOOD,
)

MIN_CANDLES = 60


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def normal_cdf(value: float) -> float:
    return 0.5 * (1 + math.erf(value / math.sqrt(2)))


def barrier_touch(
    distance_percent: float,
    expected_move_percent: float,
    drift_percent: float,
) -> float:
    """Tek bir bariyere vade içinde en az bir kez dokunma olasılığı.

    Sürüklenmeli Brown hareketinin tepe dağılımı:

        P = 1 - Φ((d-μ)/σ) + exp(2μd/σ²) · Φ((-d-μ)/σ)

    `drift_percent` (μ) o bariyerin **lehine** olan sürüklenmedir.
    Sürüklenme sıfırken bu, yansıma ilkesinin 2·(1-Φ(d/σ))
    değerine indirgenir.

    Kısaltılmış hâli — yalnızca `2·(1-Φ((d-μ)/σ))` — sürüklenme
    bariyerin **aleyhine** olduğunda olasılığı belirgin biçimde
    düşük gösteriyordu: aleyhte sürüklenen fiyat da yolda bir kez
    o seviyeye dokunabilir.
    """

    if expected_move_percent <= 0:
        return 0.0

    if distance_percent <= 0:
        return 1.0

    sigma = expected_move_percent

    first = 1 - normal_cdf((distance_percent - drift_percent) / sigma)

    # Üstel taşmayı engelle; o uçta ikinci terim zaten baskındır.
    power = clamp(
        2 * drift_percent * distance_percent / (sigma * sigma),
        -60.0,
        60.0,
    )

    second = math.exp(power) * normal_cdf(
        (-distance_percent - drift_percent) / sigma
    )

    return clamp(first + second, 0.0, 1.0)


def race_share(
    target_percent: float,
    stop_percent: float,
    theta: float,
) -> float:
    """Hedefe geçersizlemeden **önce** varma payı (kumarbazın iflası).

    İki emici bariyer arasında, sürüklenmesiz yürüyüşte hedefe
    önce varma olasılığı `b / (a + b)`; sürüklenme üstel biçimi
    getirir. `theta = 2μ/σ²` hedefin lehine pozitiftir.
    """

    if target_percent <= 0:
        return 1.0

    if stop_percent <= 0:
        return 0.0

    if abs(theta) < 1e-9:
        return stop_percent / (target_percent + stop_percent)

    # Üstel taşmayı engelle: uçlarda sonuç zaten 0 ya da 1'e oturur.
    up = clamp(-theta * target_percent, -30.0, 30.0)
    down = clamp(theta * stop_percent, -30.0, 30.0)

    denominator = math.exp(up) - math.exp(down)

    if abs(denominator) < 1e-12:
        return stop_percent / (target_percent + stop_percent)

    return clamp((1 - math.exp(down)) / denominator, 0.0, 1.0)


def touch_probability(
    distance_percent: float,
    expected_move_percent: float,
    bias: float,
    direction: str,
    stop_percent: float = 0.0,
) -> float:
    """Hedefe, **geçersizlemeden önce** ulaşma olasılığı.

    Eskiden yalnızca "hedefe vade içinde dokunulur mu" ölçülüyordu.
    Ama defter bunu ölçmüyor: `journal.resolve` hedef ile
    geçersizleme arasında bir **yarış** görür — sınır önce
    kırılırsa kayıt tutmadı sayılır, hedefe sonradan dokunulsa
    bile. Tek bariyerli olasılık her zaman bu yarıştan büyüktür,
    yani bot ölçüldüğünden başka bir sayı söylüyordu. Ölçülen
    kalibrasyon da bunu gösterdi: %65-80 diyen kovada gerçekleşen
    ~%48.

    Sayı iki parçanın çarpımıdır:

    Sayı iki **gerçek üst sınırın** küçüğüdür:

    * hedefe vade içinde hiç dokunulmuyorsa önce de dokunulamaz
      (`barrier_touch`),
    * sınırsız sürede bile hedefe önce varma payı bu kadardır
      (`race_share`).

    İkisi de kesin sınırdır, o yüzden küçüğünü almak hem doğru
    hem temkinlidir. Hangisinin bağladığı duruma göre değişir:
    yakın hedef + yakın sınırda yarış, uzak hedefte vade bağlar.
    Monte Carlo ile ölçüldü (`tests/test_touch_probability.py`).

    `stop_percent` verilmezse eski tek bariyerli davranış sürer.
    """

    if expected_move_percent <= 0:
        return 0.0

    if distance_percent <= 0:
        return 95.0

    drift = expected_move_percent * (bias / 100) * 0.5

    if direction == "down":
        drift = -drift

    reach = barrier_touch(
        distance_percent,
        expected_move_percent,
        drift,
    )

    if stop_percent <= 0:
        return round(clamp(reach * 100, 3.0, 95.0), 1)

    theta = 2 * drift / (expected_move_percent * expected_move_percent)

    share = race_share(distance_percent, stop_percent, theta)

    return round(clamp(min(reach, share) * 100, 3.0, 95.0), 1)


def horizon_duration_text(interval: str, horizon: int) -> str:
    minutes = INTERVAL_MINUTES.get(interval, 15) * horizon

    if minutes < 60:
        return f"~{minutes} dakika"

    hours = minutes / 60

    if hours < 48:
        return f"~{hours:.0f} saat"

    return f"~{hours / 24:.0f} gün"


# --------------------------------------------------------------
# Seviye toplama
# --------------------------------------------------------------


def merge_levels(
    levels: list[dict],
    tolerance_percent: float = 0.45,
) -> list[dict]:
    """Birbirine çok yakın seviyeleri tek bölgede birleştirir."""

    if not levels:
        return []

    ordered = sorted(levels, key=lambda item: item["price"])
    merged: list[dict] = []

    for level in ordered:
        if merged:
            current = merged[-1]

            if (
                current["price"] > 0
                and abs(level["price"] - current["price"])
                / current["price"]
                * 100
                <= tolerance_percent
            ):
                total_strength = current["strength"] + level["strength"]

                current["price"] = (
                    current["price"] * current["strength"]
                    + level["price"] * level["strength"]
                ) / (total_strength or 1)

                current["strength"] = total_strength
                current["sources"] = sorted(
                    set(current["sources"]) | set(level["sources"])
                )
                continue

        merged.append({
            "price": level["price"],
            "strength": level["strength"],
            "sources": list(level["sources"]),
        })

    return merged


def collect_levels(
    candles: list[dict],
    price: float,
    order_book: dict | None,
    orderbook_weight: float,
) -> dict:
    """Fiyatın üstündeki ve altındaki tüm anlamlı seviyeler."""

    levels: list[dict] = []

    swings = swing_points(candles, strength=3)

    for cluster in cluster_levels(swings["highs"]):
        levels.append({
            "price": cluster["price"],
            "strength": 1.0 + 0.5 * (cluster["touches"] - 1),
            "sources": ["Tepe bölgesi"],
        })

    for cluster in cluster_levels(swings["lows"]):
        levels.append({
            "price": cluster["price"],
            "strength": 1.0 + 0.5 * (cluster["touches"] - 1),
            "sources": ["Dip bölgesi"],
        })

    profile = volume_profile(candles)

    levels.append({
        "price": profile["poc"],
        "strength": 2.0,
        "sources": ["Hacim yoğunluğu (POC)"],
    })

    levels.append({
        "price": profile["value_high"],
        "strength": 1.4,
        "sources": ["Değer alanı tavanı"],
    })

    levels.append({
        "price": profile["value_low"],
        "strength": 1.4,
        "sources": ["Değer alanı tabanı"],
    })

    bands = bollinger([candle["close"] for candle in candles])

    levels.append({
        "price": bands["upper"],
        "strength": 0.9,
        "sources": ["Bollinger üst bant"],
    })

    levels.append({
        "price": bands["lower"],
        "strength": 0.9,
        "sources": ["Bollinger alt bant"],
    })

    fibonacci = fibonacci_levels(candles)

    for name, value in fibonacci.get("retracements", {}).items():
        levels.append({
            "price": value,
            "strength": 0.8,
            "sources": [f"Fib {name}"],
        })

    for name, value in fibonacci.get("extensions", {}).items():
        levels.append({
            "price": value,
            "strength": 0.7,
            "sources": [f"Fib uzantı {name}"],
        })

    if fibonacci.get("high"):
        levels.append({
            "price": fibonacci["high"],
            "strength": 1.6,
            "sources": ["Dönem zirvesi"],
        })

    if fibonacci.get("low"):
        levels.append({
            "price": fibonacci["low"],
            "strength": 1.6,
            "sources": ["Dönem dibi"],
        })

    if order_book and orderbook_weight > 0:
        for wall in order_book.get("ask_walls", []):
            levels.append({
                "price": wall["price"],
                "strength": clamp(wall["ratio"] * 0.6, 0.5, 3.0)
                * orderbook_weight,
                "sources": ["Satış duvarı"],
            })

        for wall in order_book.get("bid_walls", []):
            levels.append({
                "price": wall["price"],
                "strength": clamp(wall["ratio"] * 0.6, 0.5, 3.0)
                * orderbook_weight,
                "sources": ["Alış duvarı"],
            })

    merged = merge_levels([
        level
        for level in levels
        if level["price"] > 0
    ])

    above = sorted(
        (level for level in merged if level["price"] > price * 1.0005),
        key=lambda level: level["price"],
    )

    below = sorted(
        (level for level in merged if level["price"] < price * 0.9995),
        key=lambda level: level["price"],
        reverse=True,
    )

    return {
        "above": above,
        "below": below,
        "profile": profile,
        "bands": bands,
        "fibonacci": fibonacci,
    }


# --------------------------------------------------------------
# Yön eğilimi
# --------------------------------------------------------------


def build_bias(
    *,
    candles: list[dict],
    price: float,
    order_book: dict | None,
    trade_summary: dict | None,
    orderbook_weight: float,
    change_24h: float,
    profile: dict,
    bands: dict,
    futures: dict | None = None,
    tape: dict | None = None,
    market: dict | None = None,
) -> dict:
    closes = [candle["close"] for candle in candles]

    ema20 = ema_last(closes, 20)
    ema50 = ema_last(closes, 50)
    ema200 = ema_last(closes, min(200, max(50, len(closes) // 2)))

    rsi_value = rsi(closes)
    stoch = stochastic_rsi(closes)
    macd_values = macd(closes)
    trend_strength = adx(candles)
    regression = linear_regression(closes[-60:])
    volume_strength = volume_ratio(candles)
    obv = obv_trend(candles)
    taker = taker_buy_ratio(candles)
    vwap_value = vwap(candles)
    body = candle_body_stats(candles)
    squeeze = squeeze_ratio(closes)

    imbalance = (
        float(order_book.get("imbalance", 0.0))
        if order_book
        else 0.0
    )

    pressure = (
        float(trade_summary.get("pressure", 0.0))
        if trade_summary
        else 0.0
    )

    factors: list[dict] = []

    def add(
        name: str,
        value: float,
        weight: float,
        note_up: str,
        note_down: str,
    ) -> None:
        value = clamp(value, -1.0, 1.0)

        factors.append({
            "name": name,
            "value": value,
            "weight": weight,
            "score": value * weight,
            "note": note_up if value >= 0 else note_down,
        })

    # 1. Trend dizilimi
    alignment = 0.0

    if price > ema20:
        alignment += 0.3
    else:
        alignment -= 0.3

    if ema20 > ema50:
        alignment += 0.35
    else:
        alignment -= 0.35

    if ema50 > ema200:
        alignment += 0.35
    else:
        alignment -= 0.35

    add(
        "Trend dizilimi",
        alignment,
        18,
        "EMA dizilimi yukarı yönü destekliyor.",
        "EMA dizilimi aşağı yönü destekliyor.",
    )

    # 2. Eğim ve eğimin güvenilirliği
    add(
        "Fiyat eğimi",
        regression["slope_percent"] * 6 * (0.4 + regression["r2"]),
        12,
        "Fiyat kanalı yukarı eğimli.",
        "Fiyat kanalı aşağı eğimli.",
    )

    # 3. MACD momentumu
    macd_scale = max(price * 0.004, 1e-9)

    add(
        "MACD momentumu",
        (macd_values["histogram"] + macd_values["slope"] * 0.5)
        / macd_scale,
        10,
        "MACD momentumu pozitif.",
        "MACD momentumu negatif.",
    )

    # 4. RSI konumu (aşırı bölgelerde ters etki)
    if rsi_value >= 78:
        rsi_value_score = -0.6
        rsi_up = "RSI aşırı alımda, yukarı alan daralıyor."
        rsi_down = rsi_up
    elif rsi_value <= 22:
        rsi_value_score = 0.5
        rsi_up = "RSI aşırı satımda, tepki ihtimali var."
        rsi_down = rsi_up
    else:
        rsi_value_score = (rsi_value - 50) / 25
        rsi_up = "RSI 50 üzerinde."
        rsi_down = "RSI 50 altında."

    add("RSI", rsi_value_score, 9, rsi_up, rsi_down)

    # 5. Stokastik RSI (kısa vadeli dönüş)
    add(
        "Stokastik RSI",
        (stoch - 50) / 50 * 0.6,
        4,
        "Stokastik RSI üst yarıda.",
        "Stokastik RSI alt yarıda.",
    )

    # 6. Hacim onayı — son mumun yönü ile birlikte
    last_direction = (
        1.0
        if candles[-1]["close"] >= candles[-1]["open"]
        else -1.0
    )

    add(
        "Hacim onayı",
        (volume_strength - 1) * 0.8 * last_direction,
        8,
        "Hareket hacimle destekleniyor.",
        "Satış tarafı hacimle destekleniyor.",
    )

    # 7. OBV birikimi
    add(
        "OBV birikimi",
        obv * 2.5,
        9,
        "Hacim birikimi alıcı tarafta.",
        "Hacim birikimi satıcı tarafta.",
    )

    # 8. Agresif alıcı oranı
    add(
        "Agresif alıcı",
        (taker - 0.5) * 12,
        8,
        "Piyasa emirleri alış tarafında yoğun.",
        "Piyasa emirleri satış tarafında yoğun.",
    )

    # 9. VWAP konumu
    add(
        "VWAP konumu",
        (price - vwap_value) / max(vwap_value, 1e-9) * 40,
        6,
        "Fiyat VWAP üzerinde.",
        "Fiyat VWAP altında.",
    )

    # 10. Hacim profili konumu
    poc = profile.get("poc", price)

    add(
        "Hacim profili",
        (price - poc) / max(poc, 1e-9) * 25,
        6,
        "Fiyat hacim yoğunluğunun üzerinde.",
        "Fiyat hacim yoğunluğunun altında.",
    )

    # 11. Bant konumu — uçlarda ortalamaya dönüş baskısı
    add(
        "Bant konumu",
        (0.5 - bands.get("position", 0.5)) * 1.2,
        5,
        "Fiyat bandın alt yarısında, tepki alanı var.",
        "Fiyat bandın üst yarısında, geri çekilme riski var.",
    )

    # 12. Mum karakteri
    add(
        "Mum karakteri",
        (body["bullish_ratio"] - 0.5) * 2.4
        + (body["lower_wick_ratio"] - body["upper_wick_ratio"]) * 1.5,
        6,
        "Mum gövdeleri ve fitiller alıcı lehine.",
        "Mum gövdeleri ve fitiller satıcı lehine.",
    )

    # 13. Order book dengesi
    if orderbook_weight > 0 and order_book:
        add(
            "Order book dengesi",
            imbalance * 2.2,
            10 * orderbook_weight,
            "Emir defterinde alış derinliği baskın.",
            "Emir defterinde satış derinliği baskın.",
        )

        add(
            "İşlem baskısı",
            pressure * 1.8,
            6 * orderbook_weight,
            "Son işlemlerde alıcı baskısı var.",
            "Son işlemlerde satıcı baskısı var.",
        )

    # 14. Vadeli piyasa konumlanması (varsa)
    if futures and futures.get("available"):
        add(
            "Vadeli konumlanma",
            float(futures.get("bias", 0.0)),
            9,
            "Vadeli taraf yukarı yönü destekliyor.",
            "Vadeli taraf aşağı yönü destekliyor.",
        )

    # 15. Mum formasyonları
    formations = detect_patterns(candles)

    if formations["patterns"]:
        add(
            "Mum formasyonu",
            float(formations["bias"]),
            7,
            formations["summary"],
            formations["summary"],
        )

    # 16. Emir akışı (görünen ile gerçekleşen ayrışması)
    if tape and tape.get("available"):
        add(
            "Emir akışı",
            float(tape.get("score", 0.0)),
            10,
            "Akış gizli alım gösteriyor.",
            "Akış gizli satış gösteriyor.",
        )

    # 17. Fiyat / momentum ayrışması
    #
    # Fiyat yeni tepe yapıyor ama RSI ve MACD onu doğrulamıyorsa
    # yükseliş kendi içinde zayıflıyor demektir. Bu, göstergenin
    # kendi değerinden ayrı bir bilgidir: RSI 62 olabilir ve yine
    # de bir önceki tepesinin altında kalabilir.
    split = divergence(candles)

    if split["direction"]:
        add(
            "Ayrışma",
            split["direction"] * split["strength"],
            9,
            split["text"],
            split["text"],
        )

    # 18. Piyasa lokomotifi (BTC)
    #
    # Altcoinin kendi grafiği ne söylerse söylesin, BTC sert
    # hareket ettiğinde çoğu parite onu takip eder. Korelasyon
    # zayıfsa bu faktör hiç girmez — zorlama bir yön dayatılmaz.
    if market and market.get("direction"):
        add(
            "Piyasa lokomotifi",
            market["direction"] * market["strength"],
            11,
            market["text"],
            market["text"],
        )

    # 19. Piyasa yapısı (HH/HL - LH/LL ve yapı kırılımı)
    #
    # Göstergeler fiyatın değerini okur; yapı fiyatın davranışını
    # okur. Aynı RSI değerinde yükselen yapı ile düşen yapı farklı
    # şey anlatır, kırılım ise dönüşün en erken işaretidir.
    structure = market_structure(candles)

    if structure["direction"]:
        add(
            "Piyasa yapısı",
            structure["direction"] * structure["strength"],
            14,
            structure["text"],
            structure["text"],
        )

    # 20. Likidite süpürmesi (fitille delinip geri alınan seviye)
    #
    # Seviyenin altına inip kapanışla geri dönen mum, "destek
    # kırıldı" okumasının tam tersini söyler.
    swept = liquidity_sweep(candles)

    if swept["direction"]:
        add(
            "Likidite süpürmesi",
            swept["direction"] * swept["strength"],
            7,
            swept["text"],
            swept["text"],
        )

    # 21. Aşırı uzama cezası
    if abs(change_24h) >= 12:
        add(
            "24s uzama",
            -0.8 if change_24h > 0 else 0.5,
            8,
            "24 saatlik hareket aşırı uzamış.",
            "24 saatlik düşüş aşırı uzamış, tepki gelebilir.",
        )

    total_weight = sum(factor["weight"] for factor in factors) or 1
    raw_score = sum(factor["score"] for factor in factors)

    bias = clamp(raw_score / total_weight * 100 * 1.35, -100, 100)

    return {
        "bias": bias,
        "factors": factors,
        "indicators": {
            "ema20": ema20,
            "ema50": ema50,
            "ema200": ema200,
            "rsi": rsi_value,
            "stoch_rsi": stoch,
            "macd": macd_values["macd"],
            "macd_signal": macd_values["signal"],
            "macd_histogram": macd_values["histogram"],
            "adx": trend_strength["adx"],
            "plus_di": trend_strength["plus_di"],
            "minus_di": trend_strength["minus_di"],
            "atr": atr(candles),
            # Yalnız kalan aykırı baskının katlayamadığı ATR;
            # beklenen hareket bunun üstüne kurulur.
            "robust_atr": robust_atr(candles),
            "volume_ratio": volume_strength,
            "obv_trend": obv,
            "taker_buy_ratio": taker,
            "vwap": vwap_value,
            "regression_slope": regression["slope_percent"],
            "regression_r2": regression["r2"],
            "squeeze_ratio": squeeze,
            "bollinger_position": bands.get("position", 0.5),
            "orderbook_imbalance": imbalance,
            "trade_pressure": pressure,
            "body": body,
            "patterns": formations,
            "structure": structure,
            "liquidity": swept,
        },
    }


# --------------------------------------------------------------
# Beklenen hareket ve hedefler
# --------------------------------------------------------------


def expected_move_percent(
    candles: list[dict],
    price: float,
    horizon: int,
    squeeze: float,
) -> float:
    """Vade sonuna kadar beklenen tipik hareket büyüklüğü (%).

    ATR ve gerçekleşen oynaklık birlikte kullanılır; rassal
    yürüyüş varsayımıyla süreye göre karekök ile ölçeklenir.
    """

    # Klasik ATR aritmetik ortalamadır: tek bir hatalı baskı onu
    # katlar ve beklenen aralığı şişirir. Dayanıklı ölçü gerçek
    # oynaklık patlamasında yükselir, yalnız uçukta yükselmez.
    atr_percent = robust_atr(candles) / price * 100 if price else 0.0

    closes = [candle["close"] for candle in candles[-60:]]

    returns = [
        (closes[index] - closes[index - 1]) / closes[index - 1] * 100
        for index in range(1, len(closes))
        if closes[index - 1] > 0
    ]

    if returns:
        mean = sum(returns) / len(returns)

        sigma = math.sqrt(
            sum((value - mean) ** 2 for value in returns) / len(returns)
        )

        # Standart sapma da tek bir uçuk getiriden savrulur.
        # Medyan mutlak sapma savrulmaz; ikisinin küçüğü alınır
        # ki şişme değil, gerçek oynaklık okunsun.
        robust_sigma = (
            median_absolute_deviation(returns) * MAD_TO_SIGMA
        )

        if robust_sigma > 0:
            sigma = min(sigma, robust_sigma)
    else:
        sigma = atr_percent

    per_candle = max(atr_percent * 0.75, sigma)
    scaled = per_candle * math.sqrt(max(horizon, 1))

    # Sıkışma sonrası genişleme beklentisi
    if squeeze < 0.7:
        scaled *= 1.2
    elif squeeze > 1.5:
        scaled *= 0.9

    return max(scaled, 0.3)


def risk_reward(
    *,
    price: float,
    target: float,
    invalidation: float,
) -> dict:
    """Bu fiyattan girilirse ne kadar riske ne kadar ödül düşer?

    Senaryo şeridi fiyatın **nerede** olduğunu gösterir; oranın
    kendisini göstermez. Aynı tahmin doğduğu anda 2,4:1 olabilir,
    fiyat hedefe yaklaştığında 0,6:1'e düşer — tahmin hâlâ
    "geçerli" görünürken artık alınmaya değmez.

    Bot tahminini değiştirmez; aynı tahminin farklı anlarda
    farklı bir işlem olduğunu söyler. Defterin "girilebilir
    tahmin" ayrımı bunu sonradan ölçer, bu hesap önceden gösterir.
    """

    empty = {
        "risk_percent": 0.0,
        "reward_percent": 0.0,
        "ratio": None,
        "position": None,
        "tone": "neutral",
    }

    if price <= 0 or target <= 0 or invalidation <= 0:
        return empty

    span = target - invalidation

    if span == 0:
        return empty

    risk = abs(price - invalidation) / price * 100
    reward = abs(target - price) / price * 100

    ratio = reward / risk if risk > 0 else None

    # Fiyatın geçersizleme ile hedef arasındaki yeri (0–1).
    # Şeridin dışına taşabilir: fiyat hedefi geçmiş ya da
    # geçersizlemenin ötesine düşmüş olabilir; kırpılmaz,
    # ekranda öyle görünmelidir.
    position = (price - invalidation) / span

    if ratio is None:
        tone = "neutral"
    elif ratio >= RISK_REWARD_GOOD:
        tone = "positive"
    elif ratio < 1:
        tone = "danger"
    else:
        tone = "neutral"

    return {
        "risk_percent": round(risk, 3),
        "reward_percent": round(reward, 3),
        "ratio": round(ratio, 2) if ratio is not None else None,
        "position": round(position, 4),
        "tone": tone,
    }


def build_targets(
    *,
    price: float,
    levels: list[dict],
    direction: str,
    move_percent: float,
    bias: float,
    atr_value: float,
    precision_reference: float,
    stop_percent: float = 0.0,
) -> list[dict]:
    """Seviyelerden hedef bölgeleri üretir.

    Yeterli yapısal seviye yoksa ATR projeksiyonu ile tamamlanır.

    `stop_percent` bu yöndeki geçersizlemenin uzaklığıdır: hedef
    olasılığı hedefe **o sınırdan önce** varma yarışıdır.
    """

    sign = 1 if direction == "up" else -1
    maximum_distance = move_percent * TARGET_MAX_REACH

    # Hedef, o vadede beklenen tipik hareketin anlamlı bir bölümü
    # kadar uzakta olmalı.
    #
    # Taban eskiden beklenen hareketin %15'iydi ve en yakın
    # yapısal seviye hedef sayılıyordu: on günlük bir sinyalin
    # ilk hedefi %1,65 uzakta çıkıyor, o mesafe saatler içinde
    # geçiliyor ve karne %100 isabet gösteriyordu. Beklenen
    # hareket vadeye göre karekökle ölçekleniyor; taban da onunla
    # ölçeklenince kısa, orta ve uzun vade birbirinden ayrışır.
    minimum_distance = max(0.15, move_percent * TARGET_MIN_REACH)

    # İki hedef birbirine yapışmasın: açıklık da vadeyle ölçeklenir.
    # Sabit %0,3 eşiği uzun vadede iki hedefi ayırt edilemez
    # yapıyordu.
    gap = max(0.1, move_percent * TARGET_GAP)

    def spaced(distance: float, chosen: list[dict]) -> bool:
        return all(
            abs(item["distance_percent"] - distance) >= gap
            for item in chosen
        )

    candidates: list[dict] = []

    for level in levels:
        distance = (level["price"] - price) / price * 100 * sign

        if distance < minimum_distance or distance > maximum_distance:
            continue

        if not spaced(distance, candidates):
            continue

        candidates.append({
            "price": level["price"],
            "distance_percent": distance,
            "strength": level["strength"],
            "sources": level["sources"],
        })

        if len(candidates) >= 3:
            break

    # Yapısal seviye yetersizse projeksiyonla tamamla. Katsayılar
    # tabanın altına inmemeli, yoksa projeksiyon eleneni geri
    # getirirdi.
    projections = [
        TARGET_MIN_REACH,
        TARGET_MIN_REACH + TARGET_GAP * 2,
        TARGET_MIN_REACH + TARGET_GAP * 4,
    ]

    index = 0

    while len(candidates) < 3 and index < len(projections):
        distance = move_percent * projections[index]
        index += 1

        if distance > maximum_distance or not spaced(distance, candidates):
            continue

        candidates.append({
            "price": price * (1 + sign * distance / 100),
            "distance_percent": distance,
            "strength": 0.6,
            "sources": ["ATR projeksiyonu"],
        })

    candidates.sort(key=lambda item: item["distance_percent"])

    band = max(atr_value * 0.35, price * 0.0015)

    targets: list[dict] = []

    for order, candidate in enumerate(candidates[:3], start=1):
        targets.append({
            "rank": order,
            "label": f"T{order}",
            "price": candidate["price"],
            "zone_low": candidate["price"] - band,
            "zone_high": candidate["price"] + band,
            "distance_percent": candidate["distance_percent"],
            "probability": touch_probability(
                candidate["distance_percent"],
                move_percent,
                bias,
                direction,
                stop_percent,
            ),
            "strength": round(candidate["strength"], 2),
            "sources": candidate["sources"],
        })

    return targets


def build_entry_zone(
    *,
    price: float,
    direction: str,
    atr_value: float,
    levels_below: list[dict],
    levels_above: list[dict],
    invalidation: float,
) -> dict:
    """İşlemin açılabileceği fiyat aralığı.

    Hedef "nereye kadar gider" sorusunu yanıtlar; bu ise "nereden
    girilir" sorusunu. Trader fiyatın peşinden koşmaz, geri
    çekilmeyi bekler: yukarı senaryoda bölge fiyatın biraz
    altında, aşağı senaryoda biraz üstündedir.

    Bölge üç şeyle sınırlanır:

    - Oynaklık: ATR'nin bir oranından geniş olmaz, yoksa "her yer
      giriş" demeye gelir.
    - Yapı: en yakın destek/direnç varsa bölge oraya kadar uzar;
      o seviyenin ötesi artık giriş değil, senaryo değişimidir.
    - Geçersizleme: bölge senaryo sınırının içine taşamaz.
    """

    if price <= 0 or atr_value <= 0:
        return {
            "low": price,
            "high": price,
            "width_percent": 0.0,
            "text": "Giriş bölgesi hesaplanamadı.",
        }

    reach = atr_value * ENTRY_ZONE_ATR
    edge = atr_value * ENTRY_ZONE_EDGE

    if direction == "up":
        high = price + edge
        low = price - reach

        nearest = next(
            (
                level["price"]
                for level in levels_below
                if level["price"] < price
            ),
            None,
        )

        if nearest is not None:
            low = max(low, nearest)

        # Senaryo sınırının içine taşmaz.
        low = max(low, invalidation * (1 + ENTRY_ZONE_MARGIN))
        low = min(low, price)
    else:
        low = price - edge
        high = price + reach

        nearest = next(
            (
                level["price"]
                for level in levels_above
                if level["price"] > price
            ),
            None,
        )

        if nearest is not None:
            high = min(high, nearest)

        high = min(high, invalidation * (1 - ENTRY_ZONE_MARGIN))
        high = max(high, price)

    if high < low:
        low, high = high, low

    width = (high - low) / price * 100 if price else 0.0

    label = "alım" if direction == "up" else "satış"

    return {
        "low": low,
        "high": high,
        "width_percent": round(width, 3),
        "text": (
            f"Bu aralık {label} için beklenebilecek bölge; "
            f"fiyatın peşinden koşmak yerine buraya gelmesi beklenir."
        ),
    }


def build_invalidation(
    *,
    price: float,
    levels_below: list[dict],
    levels_above: list[dict],
    direction: str,
    atr_value: float,
    move_percent: float = 0.0,
) -> dict:
    """Senaryonun bozulduğu seviye.

    Referans olarak fiyata en yakın anlamlı seviye alınır. Çok
    uzaktaki bir seviye geçersizlik noktası olarak işe yaramaz;
    o durumda ATR mesafesi kullanılır.
    """

    limit = max(move_percent * 1.5, 1.0) / 100 * price

    def nearest(levels: list[dict], upward: bool) -> float | None:
        for level in levels:
            if abs(level["price"] - price) <= limit:
                return level["price"]

        return None

    if direction == "up":
        reference = nearest(levels_below, False)

        if reference is None:
            reference = price - max(atr_value * 1.5, limit * 0.6)

        level = reference - atr_value * 0.6

        return {
            "price": level,
            "distance_percent": (level - price) / price * 100,
            "text": (
                "Bu seviyenin altında kapanış olursa yukarı "
                "senaryo geçersiz sayılmalı."
            ),
        }

    reference = nearest(levels_above, True)

    if reference is None:
        reference = price + max(atr_value * 1.5, limit * 0.6)

    level = reference + atr_value * 0.6

    return {
        "price": level,
        "distance_percent": (level - price) / price * 100,
        "text": (
            "Bu seviyenin üzerinde kapanış olursa aşağı "
            "senaryo geçersiz sayılmalı."
        ),
    }


def confidence_score(
    *,
    bias: float,
    factors: list[dict],
    indicators: dict,
    candle_count: int,
    horizon_config: dict,
    has_order_book: bool,
) -> int:
    """Tahminin ne kadar dayanaklı olduğunu 0-100 ile ifade eder."""

    positive = sum(
        factor["weight"]
        for factor in factors
        if factor["value"] > 0.05
    )

    negative = sum(
        factor["weight"]
        for factor in factors
        if factor["value"] < -0.05
    )

    total = positive + negative

    agreement = abs(positive - negative) / total if total else 0.0

    score = 25.0
    score += agreement * 30
    score += min(abs(bias), 60) / 60 * 20
    score += min(indicators["adx"], 40) / 40 * 10
    score += indicators["regression_r2"] * 8

    if indicators["volume_ratio"] >= 1.2:
        score += 4

    if candle_count < horizon_config["lookback"] * 0.6:
        score -= 12

    if has_order_book and horizon_config["orderbook_weight"] >= 0.5:
        score += 3

    return int(clamp(score, 5, 95))


# Yön eşikleri **eğilim puanı** üzerinde tanımlıdır.
#
# Eskiden puan `50 + bias * 0.42` ile bir "yüzde"ye çevriliyor ve
# eşikler orada uygulanıyordu. O yüzde hiçbir yerde ölçülmüyordu:
# deftere yazılmıyor, kalibrasyona girmiyor, dolayısıyla
# doğrulanamıyordu. Kaldırıldı — eşikler birebir aynı yerde
# kalsın diye eski karşılıkları puan olarak yazılı.
DIRECTION_STRONG = 16 / 0.42  # eski %66 / %34 sınırı
DIRECTION_LEAN = 6 / 0.42  # eski %56 / %44 sınırı


def direction_label(score: float) -> dict:
    """Eğilim puanından yön etiketi. Puan bir olasılık değildir."""

    if score >= DIRECTION_STRONG:
        return {"direction": "up", "label": "YUKARI", "tone": "positive"}

    if score >= DIRECTION_LEAN:
        return {
            "direction": "up",
            "label": "YUKARI EĞİLİMLİ",
            "tone": "positive",
        }

    if score <= -DIRECTION_STRONG:
        return {"direction": "down", "label": "AŞAĞI", "tone": "danger"}

    if score <= -DIRECTION_LEAN:
        return {
            "direction": "down",
            "label": "AŞAĞI EĞİLİMLİ",
            "tone": "danger",
        }

    return {"direction": "neutral", "label": "YATAY / KARARSIZ", "tone": "neutral"}


def forecast_horizon(
    *,
    symbol: str,
    horizon_config: dict,
    candles: list[dict],
    order_book: dict | None = None,
    trade_summary: dict | None = None,
    change_24h: float = 0.0,
    futures: dict | None = None,
    tape: dict | None = None,
    data_confidence: dict | None = None,
    market: dict | None = None,
) -> dict:
    if len(candles) < MIN_CANDLES:
        raise ValueError(
            f"{horizon_config['title']} için yeterli mum verisi yok."
        )

    sample = candles[-horizon_config["lookback"] :]
    price = sample[-1]["close"]

    orderbook_weight = horizon_config["orderbook_weight"]

    structure = collect_levels(
        sample,
        price,
        order_book,
        orderbook_weight,
    )

    bias_result = build_bias(
        candles=sample,
        price=price,
        order_book=order_book,
        trade_summary=trade_summary,
        orderbook_weight=orderbook_weight,
        change_24h=change_24h,
        profile=structure["profile"],
        bands=structure["bands"],
        futures=futures,
        tape=tape,
        market=market,
    )

    bias = bias_result["bias"]
    indicators = bias_result["indicators"]

    move_percent = expected_move_percent(
        sample,
        price,
        horizon_config["horizon"],
        indicators["squeeze_ratio"],
    )

    outlook = direction_label(bias)

    atr_value = max(indicators["atr"], price * 0.002)

    primary_direction = (
        outlook["direction"]
        if outlook["direction"] != "neutral"
        else ("up" if bias >= 0 else "down")
    )

    # Geçersizleme hedeflerden **önce** kurulur: hedefin
    # olasılığı, o sınıra çarpmadan hedefe varma yarışıdır.
    up_invalidation = build_invalidation(
        price=price,
        levels_below=structure["below"],
        levels_above=structure["above"],
        direction="up",
        atr_value=atr_value,
        move_percent=move_percent,
    )

    down_invalidation = build_invalidation(
        price=price,
        levels_below=structure["below"],
        levels_above=structure["above"],
        direction="down",
        atr_value=atr_value,
        move_percent=move_percent,
    )

    up_targets = build_targets(
        price=price,
        levels=structure["above"],
        direction="up",
        move_percent=move_percent,
        bias=bias,
        atr_value=atr_value,
        precision_reference=price,
        stop_percent=abs(up_invalidation["distance_percent"]),
    )

    down_targets = build_targets(
        price=price,
        levels=structure["below"],
        direction="down",
        move_percent=move_percent,
        bias=bias,
        atr_value=atr_value,
        precision_reference=price,
        stop_percent=abs(down_invalidation["distance_percent"]),
    )

    primary_targets = (
        up_targets if primary_direction == "up" else down_targets
    )

    invalidation = (
        up_invalidation
        if primary_direction == "up"
        else down_invalidation
    )

    skew = bias / 100 * 0.45

    expected_range = {
        "low": price * (1 - move_percent * (1 - skew) / 100),
        "high": price * (1 + move_percent * (1 + skew) / 100),
        "move_percent": move_percent,
    }

    ordered_factors = sorted(
        bias_result["factors"],
        key=lambda factor: abs(factor["score"]),
        reverse=True,
    )

    drivers = [
        {
            "name": factor["name"],
            "note": factor["note"],
            "impact": round(factor["score"], 2),
        }
        for factor in ordered_factors[:5]
    ]

    # Ekranda kararın bütün gerekçeleri gösterilir; ilk beşi
    # "drivers", tamamı aynı sırayla "factor_list". Katkı yuvarlanmaz:
    # yuvarlama yalnız ekranda, iki motor ham değerde karşılaştırılır.
    factor_list = [
        {
            "name": factor["name"],
            "note": factor["note"],
            "impact": factor["score"],
        }
        for factor in ordered_factors
    ]

    risks: list[str] = []

    if indicators["adx"] < 15:
        risks.append(
            "Trend gücü zayıf; fiyat bant içinde sıkışabilir."
        )

    if indicators["volume_ratio"] < 0.7:
        risks.append(
            "Hacim ortalamanın altında; hareketler güvenilir değil."
        )

    if indicators["squeeze_ratio"] < 0.7:
        risks.append(
            "Volatilite sıkışmış; ani ve iki yönlü hareket gelebilir."
        )

    if abs(change_24h) >= 15:
        risks.append(
            "24 saatlik hareket aşırı uzamış; geri çekilme riski yüksek."
        )

    if order_book and order_book.get("spread_percent", 0) > 0.35:
        risks.append(
            "Makas geniş; giriş ve çıkış maliyeti artabilir."
        )

    entry_zone = build_entry_zone(
        price=price,
        direction=primary_direction,
        atr_value=atr_value,
        levels_below=structure["below"],
        levels_above=structure["above"],
        invalidation=invalidation["price"],
    )

    raw_confidence = confidence_score(
        bias=bias,
        factors=bias_result["factors"],
        indicators=indicators,
        candle_count=len(candles),
        horizon_config=horizon_config,
        has_order_book=bool(order_book),
    )

    # Bot kendi verisinden daha emin olamaz: veri güveni tahminin
    # güvenine ve hedef olasılıklarına tavan koyar. Sinyal
    # susturulmaz, yalnızca iddiası dayanağına çekilir.
    trust = (
        data_confidence.get("score", 100)
        if data_confidence
        else 100
    )

    confidence = min(raw_confidence, confidence_ceiling(trust))

    ceiling = probability_ceiling(trust)

    for target_list in (up_targets, down_targets):
        for target in target_list:
            if target["probability"] > ceiling:
                target["probability"] = round(ceiling, 1)

    return {
        "key": horizon_config["key"],
        "title": horizon_config["title"],
        "symbol": symbol,
        "interval": horizon_config["interval"],
        "horizon_candles": horizon_config["horizon"],
        "duration_text": horizon_duration_text(
            horizon_config["interval"],
            horizon_config["horizon"],
        ),
        "price": price,
        "bias": round(bias, 1),
        # Yön bir puandır, olasılık değil: ölçülen tek olasılık
        # hedefin kendisininkidir.
        "direction_score": round(bias, 1),
        "direction": outlook["direction"],
        "direction_label": outlook["label"],
        "tone": outlook["tone"],
        "confidence": confidence,
        "raw_confidence": raw_confidence,
        "data_trust": trust,
        "expected_range": expected_range,
        "up_targets": up_targets,
        "down_targets": down_targets,
        "primary_direction": primary_direction,
        "primary_targets": primary_targets,
        "entry_zone": entry_zone,
        "invalidation": invalidation,
        # Karşı yönün geçersizlemesi de dışarı verilir.
        #
        # Grafik karşı senaryoyu ayrı bir denetimle açabiliyor;
        # açtığında o senaryonun sınırı da görünmeli. Sınır zaten
        # yukarıda hesaplanıyordu ama dışarı verilmiyordu, o
        # yüzden karşı senaryo "sınırsız" görünüyordu. Uydurma
        # değil, aynı hesabın öbür yarısı.
        "counter_direction": (
            "down" if primary_direction == "up" else "up"
        ),
        "counter_targets": (
            down_targets if primary_direction == "up" else up_targets
        ),
        "counter_invalidation": (
            down_invalidation
            if primary_direction == "up"
            else up_invalidation
        ),
        "levels": {
            "above": structure["above"][:6],
            "below": structure["below"][:6],
            "poc": structure["profile"]["poc"],
            "value_high": structure["profile"]["value_high"],
            "value_low": structure["profile"]["value_low"],
        },
        "volume_profile": structure["profile"]["bins"],
        "indicators": indicators,
        "drivers": drivers,
        "factor_list": factor_list,
        "risks": risks,
        "summary": build_summary(
            title=horizon_config["title"],
            duration=horizon_duration_text(
                horizon_config["interval"],
                horizon_config["horizon"],
            ),
            outlook=outlook,
            score=bias,
            targets=primary_targets,
            move_percent=move_percent,
        ),
    }


def build_summary(
    *,
    title: str,
    duration: str,
    outlook: dict,
    score: float,
    targets: list[dict],
    move_percent: float,
) -> str:
    """Vade özeti.

    Yön bir **puanla** anlatılır, yüzdeyle değil: bot yalnızca
    ölçtüğü olayın olasılığını söyler, o da hedefin kendisidir.
    """

    if outlook["direction"] == "up":
        side = f"yukarı yön ağır basıyor (eğilim {score:+.0f})"
    elif outlook["direction"] == "down":
        side = f"aşağı yön ağır basıyor (eğilim {score:+.0f})"
    else:
        side = f"iki yön dengede (eğilim {score:+.0f})"

    if targets:
        first = targets[0]

        target_text = (
            f" İlk hedef bölgesi {first['zone_low']:.6g} – "
            f"{first['zone_high']:.6g} "
            f"(%{first['distance_percent']:.2f} uzakta, "
            f"geçersizlemeden önce varma olasılığı "
            f"%{first['probability']:.0f})."
        )
    else:
        target_text = ""

    return (
        f"{title} ({duration}): {side}. "
        f"Beklenen tipik hareket %{move_percent:.2f}.{target_text}"
    )


# --------------------------------------------------------------
# Üç vadeyi birleştir
# --------------------------------------------------------------


def build_consensus(horizons: dict) -> dict:
    """Vadeler arası uyum. Hepsi aynı yöndeyse sinyal güçlüdür."""

    available = [
        horizons[key]
        for key in HORIZON_ORDER
        if key in horizons and "error" not in horizons[key]
    ]

    if not available:
        return {
            "direction": "neutral",
            "label": "VERİ YOK",
            "tone": "neutral",
            "score": 0,
            "agreement": 0,
            "text": "Yeterli veri bulunamadı.",
        }

    weights = {"short": 0.45, "medium": 0.35, "long": 0.20}

    weighted = sum(
        item["bias"] * weights.get(item["key"], 0.3)
        for item in available
    )

    total_weight = sum(
        weights.get(item["key"], 0.3)
        for item in available
    )

    score = weighted / total_weight if total_weight else 0.0

    directions = [item["primary_direction"] for item in available]
    agreement = directions.count(max(set(directions), key=directions.count))

    if score >= 25:
        label, tone, direction = "GÜÇLÜ YUKARI", "positive", "up"
    elif score >= 8:
        label, tone, direction = "YUKARI EĞİLİMLİ", "positive", "up"
    elif score <= -25:
        label, tone, direction = "GÜÇLÜ AŞAĞI", "danger", "down"
    elif score <= -8:
        label, tone, direction = "AŞAĞI EĞİLİMLİ", "danger", "down"
    else:
        label, tone, direction = "KARARSIZ", "neutral", "neutral"

    if agreement == len(available) and len(available) >= 2:
        text = "Üç vade de aynı yönü gösteriyor; senaryo tutarlı."
    elif agreement >= 2:
        text = "Vadelerin çoğunluğu aynı yönde, biri ayrışıyor."
    else:
        text = "Vadeler farklı yönleri gösteriyor; acele edilmemeli."

    return {
        "direction": direction,
        "label": label,
        "tone": tone,
        "score": round(score, 1),
        "agreement": agreement,
        "horizon_count": len(available),
        "text": text,
    }


def forecast_all(
    *,
    symbol: str,
    candles_by_interval: dict[str, list[dict]],
    order_book: dict | None = None,
    trade_summary: dict | None = None,
    change_24h: float = 0.0,
    futures: dict | None = None,
    tape: dict | None = None,
    data_confidence: dict | None = None,
    market: dict | None = None,
) -> dict:
    horizons: dict[str, dict] = {}

    for key in HORIZON_ORDER:
        config = HORIZONS[key]
        candles = candles_by_interval.get(config["interval"], [])

        try:
            horizons[key] = forecast_horizon(
                symbol=symbol,
                horizon_config=config,
                candles=candles,
                order_book=order_book,
                trade_summary=trade_summary,
                change_24h=change_24h,
                futures=futures,
                tape=tape,
                data_confidence=data_confidence,
                market=market,
            )
        except Exception as error:
            horizons[key] = {
                "key": key,
                "title": config["title"],
                "interval": config["interval"],
                "error": str(error),
            }

    return {
        "symbol": symbol,
        "horizons": horizons,
        "consensus": build_consensus(horizons),
    }
