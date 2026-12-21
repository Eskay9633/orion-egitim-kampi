"""Mum formasyonları.

Formasyon tek başına sinyal değildir; nerede oluştuğu önemlidir.
Bu yüzden her formasyonun gücü, öncesindeki eğilime göre
ayarlanır: düşüş sonrası çekiç, yükseliş ortasındaki çekiçten
daha anlamlıdır.

Yalnızca kapanmış mumlarla çalışır.
"""

from __future__ import annotations

# Son üç mum incelenir; en yenisi en ağırlıklıdır.
RECENCY_WEIGHTS = (1.0, 0.6, 0.35)

DOJI_BODY = 0.1
WICK_RATIO = 2.0
SMALL_WICK = 0.5
STRONG_BODY = 0.5

# Eğilim eşiği: mumun kendi tipik hareketinin kaç katı.
#
# Sabit bir yüzde kullanılamaz. On beş dakikalık mumda %0,6'lık
# bir hareket gerçek bir eğilimdir; günlük mumda gürültüdür.
# Sabit eşikle günlük seride "yatay" neredeyse hiç çıkmaz ve
# her formasyon eğilim içinde oluşmuş sayılıp güçlü ağırlık
# alır — oysa formasyonun anlamı tam da nerede oluştuğudur.
TREND_NOISE_FACTOR = 1.5

# Eşiğin inebileceği en düşük değer (%). Ölü bir piyasada
# gürültü ölçüsü sıfıra yaklaşır; her kıpırtı eğilim sayılmasın.
TREND_MIN_PERCENT = 0.15

# Gürültü ölçüsü kaç mumdan okunur.
TREND_SAMPLE = 30


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def median(values: list[float]) -> float:
    if not values:
        return 0.0

    ordered = sorted(values)
    middle = len(ordered) // 2

    if len(ordered) % 2:
        return ordered[middle]

    return (ordered[middle - 1] + ordered[middle]) / 2


def shape(candle: dict) -> dict:
    """Bir mumun gövde ve fitil ölçüleri."""

    high = candle["high"]
    low = candle["low"]
    open_price = candle["open"]
    close = candle["close"]

    span = high - low
    body = abs(close - open_price)

    body_high = max(open_price, close)
    body_low = min(open_price, close)

    return {
        "span": span,
        "body": body,
        "upper": high - body_high,
        "lower": body_low - low,
        "bullish": close >= open_price,
        "body_ratio": body / span if span > 0 else 0.0,
        "open": open_price,
        "close": close,
        "high": high,
        "low": low,
    }


def trend_threshold(candles: list[dict], index: int) -> float:
    """Eğilim sayılması için gereken en küçük hareket (%).

    Ölçü mumun kendi gürültüsüdür: son mumların tipik (medyan)
    yüzde hareketi. Böylece aynı kural on beş dakikalık mumda da
    günlük mumda da aynı **anlamı** taşır.
    """

    start = max(1, index - TREND_SAMPLE)
    sample = candles[start:index]

    moves = [
        abs(candles[position]["close"] - candles[position - 1]["close"])
        / candles[position - 1]["close"]
        * 100
        for position in range(start, index)
        if candles[position - 1]["close"] > 0
    ]

    if not moves:
        return TREND_MIN_PERCENT

    return max(
        TREND_MIN_PERCENT,
        median(moves) * TREND_NOISE_FACTOR,
    )


def prior_trend(candles: list[dict], index: int, window: int = 5) -> str:
    """Formasyondan önceki kısa eğilim.

    Eşik sabit değildir; mumun kendi gürültüsüne göre ölçeklenir.
    """

    start = max(0, index - window)
    sample = candles[start:index]

    if len(sample) < 2:
        return "flat"

    first = sample[0]["close"]
    last = sample[-1]["close"]

    if first <= 0:
        return "flat"

    change = (last - first) / first * 100
    threshold = trend_threshold(candles, index)

    if change >= threshold:
        return "up"

    if change <= -threshold:
        return "down"

    return "flat"


def detect_at(candles: list[dict], index: int) -> list[dict]:
    """Belirli bir mumda biten formasyonlar."""

    found: list[dict] = []

    current = shape(candles[index])

    if current["span"] <= 0:
        return found

    trend = prior_trend(candles, index)

    previous = shape(candles[index - 1]) if index >= 1 else None
    older = shape(candles[index - 2]) if index >= 2 else None

    # --- tek mum ---

    if current["body_ratio"] <= DOJI_BODY:
        found.append({
            "code": "doji",
            "name": "Doji",
            "direction": "neutral",
            "strength": 0.3,
            "note": "Alıcı ve satıcı dengede; kararsızlık.",
        })

    if (
        current["body"] > 0
        and current["lower"] >= current["body"] * WICK_RATIO
        and current["upper"] <= current["body"] * SMALL_WICK
    ):
        found.append({
            "code": "hammer",
            "name": "Çekiç",
            "direction": "up",
            "strength": 0.8 if trend == "down" else 0.4,
            "note": (
                "Uzun alt fitil: satıcılar aşağıda karşılık buldu."
            ),
        })

    if (
        current["body"] > 0
        and current["upper"] >= current["body"] * WICK_RATIO
        and current["lower"] <= current["body"] * SMALL_WICK
    ):
        found.append({
            "code": "shooting_star",
            "name": "Kayan yıldız",
            "direction": "down",
            "strength": 0.8 if trend == "up" else 0.4,
            "note": "Uzun üst fitil: yukarıda satış karşıladı.",
        })

    # --- iki mum ---

    if previous:
        if (
            current["bullish"]
            and not previous["bullish"]
            and current["close"] >= previous["open"]
            and current["open"] <= previous["close"]
            and current["body"] > previous["body"]
        ):
            found.append({
                "code": "bullish_engulfing",
                "name": "Yutan boğa",
                "direction": "up",
                "strength": 0.8 if trend == "down" else 0.55,
                "note": "Alıcı mum önceki satıcı mumu tamamen yuttu.",
            })

        if (
            not current["bullish"]
            and previous["bullish"]
            and current["close"] <= previous["open"]
            and current["open"] >= previous["close"]
            and current["body"] > previous["body"]
        ):
            found.append({
                "code": "bearish_engulfing",
                "name": "Yutan ayı",
                "direction": "down",
                "strength": 0.8 if trend == "up" else 0.55,
                "note": "Satıcı mum önceki alıcı mumu tamamen yuttu.",
            })

        if (
            current["high"] <= previous["high"]
            and current["low"] >= previous["low"]
        ):
            found.append({
                "code": "inside_bar",
                "name": "İç mum",
                "direction": "neutral",
                "strength": 0.3,
                "note": "Sıkışma; yön kırılımla belli olur.",
            })

    # --- üç mum ---

    if previous and older:
        middle_small = (
            previous["body"] <= older["body"] * 0.4
            and previous["body"] <= current["body"] * 0.6
        )

        older_mid = (older["open"] + older["close"]) / 2

        if (
            not older["bullish"]
            and middle_small
            and current["bullish"]
            and current["close"] >= older_mid
        ):
            found.append({
                "code": "morning_star",
                "name": "Sabah yıldızı",
                "direction": "up",
                "strength": 0.85,
                "note": "Düşüş, kararsızlık, dönüş: dip formasyonu.",
            })

        if (
            older["bullish"]
            and middle_small
            and not current["bullish"]
            and current["close"] <= older_mid
        ):
            found.append({
                "code": "evening_star",
                "name": "Akşam yıldızı",
                "direction": "down",
                "strength": 0.85,
                "note": "Yükseliş, kararsızlık, dönüş: tepe formasyonu.",
            })

        strong_bodies = (
            older["body_ratio"] >= STRONG_BODY
            and previous["body_ratio"] >= STRONG_BODY
            and current["body_ratio"] >= STRONG_BODY
        )

        if (
            strong_bodies
            and older["bullish"]
            and previous["bullish"]
            and current["bullish"]
            and previous["close"] > older["close"]
            and current["close"] > previous["close"]
        ):
            found.append({
                "code": "three_soldiers",
                "name": "Üç beyaz asker",
                "direction": "up",
                "strength": 0.8,
                "note": "Üst üste üç güçlü alıcı mum.",
            })

        if (
            strong_bodies
            and not older["bullish"]
            and not previous["bullish"]
            and not current["bullish"]
            and previous["close"] < older["close"]
            and current["close"] < previous["close"]
        ):
            found.append({
                "code": "three_crows",
                "name": "Üç siyah karga",
                "direction": "down",
                "strength": 0.8,
                "note": "Üst üste üç güçlü satıcı mum.",
            })

    for item in found:
        item["index"] = index
        item["trend"] = trend

    return found


def detect(candles: list[dict], lookback: int = 3) -> dict:
    """Son mumlardaki formasyonlar ve toplam eğilim."""

    if len(candles) < 3:
        return {"patterns": [], "bias": 0.0, "summary": ""}

    patterns: list[dict] = []
    bias = 0.0

    for offset in range(min(lookback, len(RECENCY_WEIGHTS))):
        index = len(candles) - 1 - offset

        if index < 2:
            break

        weight = RECENCY_WEIGHTS[offset]

        for item in detect_at(candles, index):
            item["age"] = offset
            item["weight"] = weight
            patterns.append(item)

            if item["direction"] == "up":
                bias += item["strength"] * weight
            elif item["direction"] == "down":
                bias -= item["strength"] * weight

    bias = clamp(bias, -1.0, 1.0)

    if patterns:
        names = ", ".join(
            item["name"]
            for item in patterns[:3]
        )

        summary = f"Son mumlarda: {names}."
    else:
        summary = "Son mumlarda belirgin formasyon yok."

    return {
        "patterns": patterns,
        "bias": bias,
        "summary": summary,
    }
