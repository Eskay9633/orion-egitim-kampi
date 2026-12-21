"""Saf teknik analiz fonksiyonları.

Hiçbiri ağa çıkmaz; hepsi listeler üzerinde çalışır. Bu sayede
tahmin motoru sentetik veriyle test edilebilir.
"""

from __future__ import annotations

import math

from config import (
    LIQUIDITY_DEPTH_FULL,
    LIQUIDITY_DEPTH_MIN,
    LIQUIDITY_LOOKBACK,
    LIQUIDITY_RECENT,
    MARKET_LINK_MIN,
    MARKET_MOVE_FULL,
    MARKET_MOVE_MIN,
    STRUCTURE_LOOKBACK,
    STRUCTURE_STRENGTH,
)


# --------------------------------------------------------------
# Temel ortalamalar
# --------------------------------------------------------------


def ema_series(values: list[float], period: int) -> list[float]:
    if not values:
        return []

    multiplier = 2 / (period + 1)
    result = [values[0]]

    for value in values[1:]:
        result.append(
            (value - result[-1]) * multiplier + result[-1]
        )

    return result


def ema(values: list[float], period: int) -> list[float]:
    """Geriye dönük uyumluluk için seri döndürür."""

    return ema_series(values, period)


def ema_last(values: list[float], period: int) -> float:
    series = ema_series(values, period)
    return series[-1] if series else 0.0


def sma(values: list[float], period: int) -> float:
    if not values:
        return 0.0

    sample = values[-period:]
    return sum(sample) / len(sample)


def standard_deviation(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0

    mean = sum(values) / len(values)

    variance = sum(
        (value - mean) ** 2
        for value in values
    ) / len(values)

    return math.sqrt(variance)


# --------------------------------------------------------------
# Momentum
# --------------------------------------------------------------


def rsi_series(
    values: list[float],
    period: int = 14,
) -> list[float]:
    if len(values) <= period:
        return [50.0] * len(values)

    gains: list[float] = []
    losses: list[float] = []

    for index in range(1, len(values)):
        change = values[index] - values[index - 1]
        gains.append(max(change, 0.0))
        losses.append(abs(min(change, 0.0)))

    average_gain = sum(gains[:period]) / period
    average_loss = sum(losses[:period]) / period

    result = [50.0] * (period + 1)

    def to_rsi(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0

        return 100 - (100 / (1 + gain / loss))

    result.append(to_rsi(average_gain, average_loss))

    for index in range(period, len(gains)):
        average_gain = (
            average_gain * (period - 1) + gains[index]
        ) / period

        average_loss = (
            average_loss * (period - 1) + losses[index]
        ) / period

        result.append(to_rsi(average_gain, average_loss))

    return result[: len(values)]


def rsi(values: list[float], period: int = 14) -> float:
    series = rsi_series(values, period)
    return series[-1] if series else 50.0


def stochastic_rsi(
    values: list[float],
    period: int = 14,
) -> float:
    """0-100 arası; RSI'ın kendi aralığındaki konumu."""

    series = rsi_series(values, period)
    sample = series[-period:]

    if len(sample) < 2:
        return 50.0

    lowest = min(sample)
    highest = max(sample)

    if highest - lowest == 0:
        return 50.0

    return (sample[-1] - lowest) / (highest - lowest) * 100


def macd(values: list[float]) -> dict:
    fast = ema_series(values, 12)
    slow = ema_series(values, 26)

    macd_line = [
        fast_value - slow_value
        for fast_value, slow_value in zip(fast, slow)
    ]

    if not macd_line:
        return {"macd": 0.0, "signal": 0.0, "histogram": 0.0, "slope": 0.0}

    signal_line = ema_series(macd_line, 9)

    histogram = [
        macd_value - signal_value
        for macd_value, signal_value in zip(macd_line, signal_line)
    ]

    slope = (
        histogram[-1] - histogram[-4]
        if len(histogram) >= 4
        else 0.0
    )

    return {
        "macd": macd_line[-1],
        "signal": signal_line[-1],
        "histogram": histogram[-1],
        "slope": slope,
    }


# --------------------------------------------------------------
# Volatilite
# --------------------------------------------------------------


def true_ranges(candles: list[dict]) -> list[float]:
    ranges: list[float] = []

    for index in range(1, len(candles)):
        current = candles[index]
        previous = candles[index - 1]

        ranges.append(
            max(
                current["high"] - current["low"],
                abs(current["high"] - previous["close"]),
                abs(current["low"] - previous["close"]),
            )
        )

    return ranges


def atr(candles: list[dict], period: int = 14) -> float:
    if len(candles) < 2:
        return 0.0

    return sma(true_ranges(candles), period)


def bollinger(
    values: list[float],
    period: int = 20,
    deviations: float = 2.0,
) -> dict:
    sample = values[-period:]

    if not sample:
        return {
            "middle": 0.0,
            "upper": 0.0,
            "lower": 0.0,
            "width_percent": 0.0,
            "position": 0.5,
        }

    middle = sum(sample) / len(sample)
    spread = standard_deviation(sample) * deviations

    upper = middle + spread
    lower = middle - spread

    position = (
        (values[-1] - lower) / (upper - lower)
        if upper > lower
        else 0.5
    )

    return {
        "middle": middle,
        "upper": upper,
        "lower": lower,
        "width_percent": (
            (upper - lower) / middle * 100 if middle else 0.0
        ),
        "position": position,
    }


def squeeze_ratio(
    values: list[float],
    period: int = 20,
    lookback: int = 60,
) -> float:
    """Güncel bant genişliğinin son dönem ortalamasına oranı.

    1'in belirgin altı = sıkışma; genelde sert hareket öncesi.
    """

    if len(values) < period + lookback:
        return 1.0

    widths: list[float] = []

    for index in range(len(values) - lookback, len(values)):
        window = values[: index + 1]
        widths.append(bollinger(window, period)["width_percent"])

    average = sum(widths) / len(widths)

    if average <= 0:
        return 1.0

    return widths[-1] / average


# --------------------------------------------------------------
# Trend gücü
# --------------------------------------------------------------


def adx(candles: list[dict], period: int = 14) -> dict:
    """Basitleştirilmiş ADX / DI hesabı."""

    if len(candles) < period + 2:
        return {"adx": 0.0, "plus_di": 0.0, "minus_di": 0.0}

    plus_dm: list[float] = []
    minus_dm: list[float] = []

    for index in range(1, len(candles)):
        up_move = candles[index]["high"] - candles[index - 1]["high"]
        down_move = candles[index - 1]["low"] - candles[index]["low"]

        plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0.0)
        minus_dm.append(
            down_move if down_move > up_move and down_move > 0 else 0.0
        )

    ranges = true_ranges(candles)

    average_range = sma(ranges, period)

    if average_range == 0:
        return {"adx": 0.0, "plus_di": 0.0, "minus_di": 0.0}

    plus_di = sma(plus_dm, period) / average_range * 100
    minus_di = sma(minus_dm, period) / average_range * 100

    total = plus_di + minus_di

    directional_index = (
        abs(plus_di - minus_di) / total * 100 if total else 0.0
    )

    return {
        "adx": directional_index,
        "plus_di": plus_di,
        "minus_di": minus_di,
    }


def linear_regression(values: list[float]) -> dict:
    """Eğim ve uyum kalitesi (r²).

    slope_percent: mum başına yüzde değişim.
    """

    count = len(values)

    if count < 3:
        return {"slope": 0.0, "slope_percent": 0.0, "r2": 0.0, "forecast": 0.0}

    mean_x = (count - 1) / 2
    mean_y = sum(values) / count

    covariance = sum(
        (index - mean_x) * (value - mean_y)
        for index, value in enumerate(values)
    )

    variance_x = sum(
        (index - mean_x) ** 2
        for index in range(count)
    )

    slope = covariance / variance_x if variance_x else 0.0
    intercept = mean_y - slope * mean_x

    total_variance = sum(
        (value - mean_y) ** 2
        for value in values
    )

    residual = sum(
        (value - (slope * index + intercept)) ** 2
        for index, value in enumerate(values)
    )

    r2 = (
        1 - residual / total_variance
        if total_variance > 0
        else 0.0
    )

    return {
        "slope": slope,
        "slope_percent": (
            slope / mean_y * 100 if mean_y else 0.0
        ),
        "r2": max(0.0, min(1.0, r2)),
        "forecast": slope * (count - 1) + intercept,
    }


# --------------------------------------------------------------
# Hacim
# --------------------------------------------------------------


def volume_ratio(
    candles: list[dict],
    period: int = 20,
) -> float:
    volumes = [candle["volume"] for candle in candles]

    if len(volumes) < 2:
        return 1.0

    previous_average = sma(volumes[:-1], period)
    current_volume = volumes[-1]

    if previous_average == 0:
        return 1.0

    return current_volume / previous_average


def on_balance_volume(candles: list[dict]) -> list[float]:
    result = [0.0]

    for index in range(1, len(candles)):
        change = candles[index]["close"] - candles[index - 1]["close"]
        volume = candles[index]["volume"]

        if change > 0:
            result.append(result[-1] + volume)
        elif change < 0:
            result.append(result[-1] - volume)
        else:
            result.append(result[-1])

    return result


def obv_trend(candles: list[dict], window: int = 20) -> float:
    """OBV eğiminin toplam hacme oranı: -1 .. +1 civarı."""

    series = on_balance_volume(candles)

    if len(series) < window + 1:
        return 0.0

    change = series[-1] - series[-1 - window]

    total_volume = sum(
        candle["volume"]
        for candle in candles[-window:]
    )

    if total_volume == 0:
        return 0.0

    return max(-1.0, min(1.0, change / total_volume))


def taker_buy_ratio(candles: list[dict], window: int = 20) -> float:
    """Agresif alıcı oranı (0-1). 0.5 dengeli demektir."""

    sample = candles[-window:]

    total = sum(candle.get("quote_volume", 0.0) for candle in sample)

    if total <= 0:
        return 0.5

    taker_buy = sum(
        candle.get("taker_buy_quote", 0.0)
        for candle in sample
    )

    return max(0.0, min(1.0, taker_buy / total))


def vwap(candles: list[dict], window: int = 48) -> float:
    sample = candles[-window:]

    total_volume = sum(candle["volume"] for candle in sample)

    if total_volume <= 0:
        return sample[-1]["close"] if sample else 0.0

    weighted = sum(
        (candle["high"] + candle["low"] + candle["close"])
        / 3
        * candle["volume"]
        for candle in sample
    )

    return weighted / total_volume


def volume_profile(
    candles: list[dict],
    bins: int = 24,
    value_area: float = 0.68,
) -> dict:
    """Hacmin fiyata dağılımı: POC ve değer alanı.

    POC (en çok işlem gören fiyat) fiyat için mıknatıs,
    değer alanı sınırları ise destek/direnç olarak kullanılır.
    """

    if not candles:
        return {"poc": 0.0, "value_high": 0.0, "value_low": 0.0, "bins": []}

    lowest = min(candle["low"] for candle in candles)
    highest = max(candle["high"] for candle in candles)

    if highest <= lowest:
        return {
            "poc": highest,
            "value_high": highest,
            "value_low": lowest,
            "bins": [],
        }

    step = (highest - lowest) / bins
    buckets = [0.0] * bins

    for candle in candles:
        typical = (candle["high"] + candle["low"] + candle["close"]) / 3
        index = int((typical - lowest) / step)
        index = max(0, min(bins - 1, index))
        buckets[index] += candle["volume"]

    total_volume = sum(buckets)

    if total_volume <= 0:
        return {
            "poc": (highest + lowest) / 2,
            "value_high": highest,
            "value_low": lowest,
            "bins": [],
        }

    poc_index = buckets.index(max(buckets))

    # Değer alanı: POC'tan başlayıp iki yana genişleyerek hacmin
    # belirlenen oranını kapsayan bölge.
    covered = buckets[poc_index]
    low_index = poc_index
    high_index = poc_index

    while covered < total_volume * value_area:
        next_low = buckets[low_index - 1] if low_index > 0 else -1.0
        next_high = buckets[high_index + 1] if high_index < bins - 1 else -1.0

        if next_low < 0 and next_high < 0:
            break

        if next_high >= next_low:
            high_index += 1
            covered += max(next_high, 0.0)
        else:
            low_index -= 1
            covered += max(next_low, 0.0)

    def bin_price(index: int) -> float:
        return lowest + step * (index + 0.5)

    return {
        "poc": bin_price(poc_index),
        "value_high": lowest + step * (high_index + 1),
        "value_low": lowest + step * low_index,
        "bins": [
            {
                "price": bin_price(index),
                "volume": volume,
                "share": volume / total_volume,
            }
            for index, volume in enumerate(buckets)
        ],
    }


# --------------------------------------------------------------
# Yapı: destek / direnç
# --------------------------------------------------------------


def support_resistance(
    candles: list[dict],
    window: int = 40,
) -> dict:
    sample = candles[-window:] or candles

    return {
        "support": min(candle["low"] for candle in sample),
        "resistance": max(candle["high"] for candle in sample),
    }


def swing_points(
    candles: list[dict],
    strength: int = 3,
) -> dict:
    """Fraktal tepe ve dip noktaları."""

    highs: list[dict] = []
    lows: list[dict] = []

    for index in range(strength, len(candles) - strength):
        window = candles[index - strength : index + strength + 1]
        candle = candles[index]

        if candle["high"] >= max(item["high"] for item in window):
            highs.append({
                "price": candle["high"],
                "index": index,
                "time": candle["open_time"],
            })

        if candle["low"] <= min(item["low"] for item in window):
            lows.append({
                "price": candle["low"],
                "index": index,
                "time": candle["open_time"],
            })

    return {"highs": highs, "lows": lows}


def cluster_levels(
    points: list[dict],
    tolerance_percent: float = 0.6,
) -> list[dict]:
    """Yakın seviyeleri tek bir bölgede toplar.

    Aynı fiyata birden çok kez dokunulmuşsa o seviye daha
    güçlüdür; 'touches' bunu ifade eder.
    """

    if not points:
        return []

    ordered = sorted(points, key=lambda item: item["price"])
    clusters: list[dict] = []

    for point in ordered:
        if clusters:
            current = clusters[-1]
            reference = current["price"]

            if (
                reference > 0
                and abs(point["price"] - reference) / reference * 100
                <= tolerance_percent
            ):
                current["prices"].append(point["price"])
                current["price"] = sum(current["prices"]) / len(
                    current["prices"]
                )
                current["touches"] += 1
                current["last_index"] = max(
                    current["last_index"],
                    point.get("index", 0),
                )
                continue

        clusters.append({
            "price": point["price"],
            "prices": [point["price"]],
            "touches": 1,
            "last_index": point.get("index", 0),
        })

    for cluster in clusters:
        cluster.pop("prices", None)

    return clusters


def fibonacci_levels(
    candles: list[dict],
    window: int = 120,
) -> dict:
    """Son salınımın fibonacci geri çekilme ve uzantıları."""

    sample = candles[-window:] or candles

    if not sample:
        return {"retracements": {}, "extensions": {}}

    highest = max(candle["high"] for candle in sample)
    lowest = min(candle["low"] for candle in sample)
    span = highest - lowest

    if span <= 0:
        return {"retracements": {}, "extensions": {}}

    return {
        "high": highest,
        "low": lowest,
        "retracements": {
            "0.236": highest - span * 0.236,
            "0.382": highest - span * 0.382,
            "0.5": highest - span * 0.5,
            "0.618": highest - span * 0.618,
            "0.786": highest - span * 0.786,
        },
        "extensions": {
            "1.272": lowest + span * 1.272,
            "1.618": lowest + span * 1.618,
        },
    }


def divergence(
    candles: list[dict],
    strength: int = 3,
    lookback: int = 60,
) -> dict:
    """Fiyat ile momentum ayrışması.

    Fiyat yeni bir tepe yapıyor ama RSI ve MACD onu doğrulamıyorsa
    yükseliş kendi içinde zayıflıyor demektir; tersi de geçerli.
    Bu, göstergenin kendi değerinden farklı bir bilgidir: RSI 62
    olabilir ve yine de bir önceki tepesinin altında kalabilir.

    Yalnızca **son iki salınım** karşılaştırılır. Daha eskisine
    bakmak ayrışmayı "bir yerde mutlaka bulunur" hâline getirir.

    Dönüş: yön (-1 aşağı, +1 yukarı), güç (0-1) ve gerekçe.
    """

    empty = {
        "direction": 0,
        "strength": 0.0,
        "kind": "",
        "text": "",
        "sources": [],
    }

    if len(candles) < lookback:
        return empty

    window = candles[-lookback:]

    closes = [candle["close"] for candle in window]

    rsi_values = rsi_series(closes)

    fast = ema_series(closes, 12)
    slow = ema_series(closes, 26)

    macd_line = [
        fast_value - slow_value
        for fast_value, slow_value in zip(fast, slow)
    ]

    if len(rsi_values) != len(window) or len(macd_line) != len(window):
        return empty

    swings = swing_points(window, strength)

    def compare(points: list[dict], bearish: bool) -> list[str]:
        """Son iki salınımda gösterge fiyatı doğruluyor mu?"""

        if len(points) < 2:
            return []

        previous, last = points[-2], points[-1]

        # Aynı mumu iki kez okumak ayrışma değildir.
        if last["index"] <= previous["index"]:
            return []

        if bearish:
            # Fiyat daha yüksek tepe yaptı mı?
            if last["price"] <= previous["price"]:
                return []
        else:
            # Fiyat daha düşük dip yaptı mı?
            if last["price"] >= previous["price"]:
                return []

        found = []

        for name, series in (
            ("RSI", rsi_values),
            ("MACD", macd_line),
        ):
            before = series[previous["index"]]
            now = series[last["index"]]

            # Gösterge fiyatı doğrulamıyorsa ayrışma vardır.
            if bearish and now < before:
                found.append(name)
            elif not bearish and now > before:
                found.append(name)

        return found

    bearish = compare(swings["highs"], True)
    bullish = compare(swings["lows"], False)

    # İkisi aynı anda çıkarsa hiçbiri sayılmaz: piyasa kararsız,
    # ayrışma bir yön söylemiyor demektir.
    if bearish and bullish:
        return empty

    if bearish:
        return {
            "direction": -1,
            # Tek gösterge zayıf, iki gösterge birlikte güçlüdür.
            "strength": 0.55 if len(bearish) == 1 else 1.0,
            "kind": "ayi",
            "text": (
                "Fiyat yeni tepe yaptı ama "
                + " ve ".join(bearish)
                + " doğrulamadı."
            ),
            "sources": bearish,
        }

    if bullish:
        return {
            "direction": 1,
            "strength": 0.55 if len(bullish) == 1 else 1.0,
            "kind": "boga",
            "text": (
                "Fiyat yeni dip yaptı ama "
                + " ve ".join(bullish)
                + " doğrulamadı."
            ),
            "sources": bullish,
        }

    return empty


def returns(candles: list[dict]) -> list[float]:
    """Mumdan muma yüzde getiriler."""

    values = []

    for index in range(1, len(candles)):
        previous = candles[index - 1]["close"]

        if previous > 0:
            values.append(
                (candles[index]["close"] - previous) / previous * 100
            )

    return values


def correlation(left: list[float], right: list[float]) -> float:
    """İki getiri serisinin Pearson korelasyonu (-1 ile 1)."""

    size = min(len(left), len(right))

    if size < 10:
        return 0.0

    left = left[-size:]
    right = right[-size:]

    mean_left = sum(left) / size
    mean_right = sum(right) / size

    covariance = 0.0
    variance_left = 0.0
    variance_right = 0.0

    for index in range(size):
        a = left[index] - mean_left
        b = right[index] - mean_right

        covariance += a * b
        variance_left += a * a
        variance_right += b * b

    if variance_left <= 0 or variance_right <= 0:
        return 0.0

    return covariance / math.sqrt(variance_left * variance_right)


def market_alignment(
    candles: list[dict],
    reference: list[dict],
    window: int = 60,
) -> dict:
    """Coin, piyasanın lokomotifiyle (BTC) uyumlu mu?

    Bir altcoinin kendi grafiği ne söylerse söylesin, BTC sert
    hareket ettiğinde çoğu parite onu takip eder. Coinin kendi
    okumasına bakıp lokomotifi görmemek, en sık yapılan hatadır.

    Üç şey ölçülür: coin BTC ile ne kadar birlikte hareket ediyor
    (korelasyon), hareketin şiddeti kaç katı (beta) ve BTC şu anda
    hangi yöne gidiyor. Karar bu üçünün birleşimidir — düşük
    korelasyonlu bir coin için BTC'nin yönü bir şey söylemez.
    """

    empty = {
        "correlation": 0.0,
        "beta": 0.0,
        "reference_change": 0.0,
        "direction": 0,
        "strength": 0.0,
        "text": "",
    }

    if len(candles) < 20 or len(reference) < 20:
        return empty

    coin_returns = returns(candles[-window:])
    market_returns = returns(reference[-window:])

    size = min(len(coin_returns), len(market_returns))

    if size < 10:
        return empty

    coin_returns = coin_returns[-size:]
    market_returns = market_returns[-size:]

    link = correlation(coin_returns, market_returns)

    # Beta: BTC %1 oynadığında bu coin ortalama kaç oynuyor.
    market_variance = sum(value * value for value in market_returns) / size

    beta = 0.0

    if market_variance > 0:
        covariance = (
            sum(
                coin_returns[index] * market_returns[index]
                for index in range(size)
            )
            / size
        )

        beta = covariance / market_variance

    # BTC'nin aynı pencerede kendi hareketi.
    first = reference[-size - 1]["close"] if len(reference) > size else 0.0
    last = reference[-1]["close"]

    change = (last - first) / first * 100 if first > 0 else 0.0

    # Korelasyon zayıfsa lokomotifin yönü bu coin için bilgi
    # taşımaz; zorlama bir sinyal üretilmez.
    if abs(link) < MARKET_LINK_MIN:
        return {
            "correlation": round(link, 3),
            "beta": round(beta, 2),
            "reference_change": round(change, 3),
            "direction": 0,
            "strength": 0.0,
            "text": (
                f"BTC ile bağı zayıf (korelasyon {link:.2f}); "
                "kendi grafiğiyle hareket ediyor."
            ),
        }

    # Ters korelasyonlu coin BTC'nin tersine gider.
    signed = change * (1 if link >= 0 else -1)

    # Şiddet: BTC'nin hareketi ne kadar büyükse baskısı o kadar
    # güçlüdür; korelasyon ve beta bunu ölçekler.
    magnitude = min(abs(signed) / MARKET_MOVE_FULL, 1.0)

    strength = magnitude * abs(link) * min(max(abs(beta), 0.3), 1.5)

    direction = 0

    if strength > 0 and abs(signed) >= MARKET_MOVE_MIN:
        direction = 1 if signed > 0 else -1

    if direction == 0:
        text = (
            f"BTC yatay (%{change:+.2f}); lokomotif bir yön "
            "dayatmıyor."
        )
    else:
        yon = "yukarı" if direction > 0 else "aşağı"

        text = (
            f"BTC %{change:+.2f} hareket etti; korelasyon "
            f"{link:.2f}, beta {beta:.2f} — bu coini {yon} çekiyor."
        )

    return {
        "correlation": round(link, 3),
        "beta": round(beta, 2),
        "reference_change": round(change, 3),
        "direction": direction,
        "strength": round(min(strength, 1.0), 3),
        "text": text,
    }


def market_structure(
    candles: list[dict],
    strength: int = STRUCTURE_STRENGTH,
    lookback: int = STRUCTURE_LOOKBACK,
) -> dict:
    """Fiyatın **davranışı**: yükselen mi düşen mi yapı kuruyor?

    Göstergeler fiyatın değerini okur; yapı fiyatın nasıl
    ilerlediğini okur. Yükselen tepe / yükselen dip (HH/HL) dizisi
    ile düşen tepe / düşen dip (LH/LL) dizisi aynı RSI değerinde
    bile farklı şey anlatır: birinde her düşüş alınıyor, ötekinde
    her yükseliş satılıyor.

    İkinci bilgi **yapı kırılımıdır**: düşen bir yapıda fiyat son
    tepeyi kapanışla aşarsa satıcının kontrolü elden gitmiştir. Bu
    dönüşün en erken işaretidir ve hiçbir salınım göstergesi bunu
    söylemez.

    Sadece kapanış sayılır — fitille aşmak kırılım değildir; onu
    `liquidity_sweep` tersine okur.
    """

    empty = {
        "direction": 0,
        "strength": 0.0,
        "kind": "",
        "text": "",
        "broke": 0,
        "high": 0.0,
        "low": 0.0,
    }

    if len(candles) < lookback:
        return empty

    window = candles[-lookback:]
    swings = swing_points(window, strength)

    highs = swings["highs"]
    lows = swings["lows"]

    if len(highs) < 2 or len(lows) < 2:
        return empty

    last_high = highs[-1]["price"]
    last_low = lows[-1]["price"]

    higher_high = last_high > highs[-2]["price"]
    higher_low = last_low > lows[-2]["price"]
    lower_high = last_high < highs[-2]["price"]
    lower_low = last_low < lows[-2]["price"]

    shape = 0

    if higher_high and higher_low:
        shape = 1
    elif lower_high and lower_low:
        shape = -1

    close = window[-1]["close"]

    # Kırılım kapanışla ölçülür ve yalnızca son salınım sayılır.
    broke = 0

    if close > last_high:
        broke = 1
    elif close < last_low:
        broke = -1

    # Karşı yönde kurulmuş bir yapının kırılması dönüştür;
    # kendi yönünde kırılması sürüştür.
    if broke and shape and broke != shape:
        return {
            "direction": broke,
            "strength": 1.0,
            "kind": "kirilim",
            "text": (
                "Düşen yapı kırıldı: fiyat son tepeyi kapanışla "
                "aştı."
                if broke > 0
                else "Yükselen yapı kırıldı: fiyat son dibi "
                "kapanışla kaybetti."
            ),
            "broke": broke,
            "high": last_high,
            "low": last_low,
        }

    if broke and broke == shape:
        return {
            "direction": shape,
            "strength": 0.85,
            "kind": "surus",
            "text": (
                "Yükselen yapı sürüyor: yeni tepe kapanışla aşıldı."
                if shape > 0
                else "Düşen yapı sürüyor: yeni dip kapanışla "
                "kırıldı."
            ),
            "broke": broke,
            "high": last_high,
            "low": last_low,
        }

    if broke:
        # Yapı belirsizken kırılım tek başına zayıf bir bilgidir.
        return {
            "direction": broke,
            "strength": 0.5,
            "kind": "belirsiz",
            "text": (
                "Yapı belirsiz ama fiyat son tepeyi aştı."
                if broke > 0
                else "Yapı belirsiz ama fiyat son dibi kaybetti."
            ),
            "broke": broke,
            "high": last_high,
            "low": last_low,
        }

    if shape:
        return {
            "direction": shape,
            "strength": 0.6,
            "kind": "yapi",
            "text": (
                "Yapı yükselen: tepeler ve dipler yukarı taşınıyor."
                if shape > 0
                else "Yapı düşen: tepeler ve dipler aşağı "
                "taşınıyor."
            ),
            "broke": 0,
            "high": last_high,
            "low": last_low,
        }

    return {
        "direction": 0,
        "strength": 0.0,
        "kind": "belirsiz",
        "text": "Yapı belirsiz: tepe ve dipler bir yön kurmuyor.",
        "broke": 0,
        "high": last_high,
        "low": last_low,
    }


def liquidity_sweep(
    candles: list[dict],
    strength: int = STRUCTURE_STRENGTH,
    lookback: int = LIQUIDITY_LOOKBACK,
    recent: int = LIQUIDITY_RECENT,
) -> dict:
    """Fitille delinip kapanışla geri alınan seviye.

    Bir önceki dibin altında duran zararı-durdur emirleri
    likiditedir; fiyat oraya inip **kapanışla geri dönerse** o
    hareket satış değil, satıcının tasfiyesidir. Kırılım gibi
    görünen ama kırılım olmayan bu hareket, sıradan bir
    "destek kırıldı" okumasının tam tersini söyler.

    Ayırt edici ölçüt kapanıştır: seviyenin altında kapanan mum
    süpürme değil gerçek kırılımdır (`market_structure` onu
    okur). Sürtünme de süpürme sayılmaz — fitil seviyeyi
    `LIQUIDITY_DEPTH_MIN` (ATR katı) kadar delmelidir.
    """

    empty = {
        "direction": 0,
        "strength": 0.0,
        "kind": "",
        "text": "",
        "level": 0.0,
        "depth": 0.0,
        "age": 0,
    }

    if len(candles) < lookback:
        return empty

    window = candles[-lookback:]
    swings = swing_points(window, strength)

    span = atr(window)

    if span <= 0:
        return empty

    limit = min(recent, len(window))

    for age in range(limit):
        index = len(window) - 1 - age
        candle = window[index]

        lows_before = [
            point for point in swings["lows"] if point["index"] < index
        ]
        highs_before = [
            point for point in swings["highs"] if point["index"] < index
        ]

        down_level = lows_before[-1]["price"] if lows_before else 0.0
        up_level = highs_before[-1]["price"] if highs_before else 0.0

        swept_down = bool(
            lows_before
            and candle["low"] < down_level
            and candle["close"] > down_level
        )

        swept_up = bool(
            highs_before
            and candle["high"] > up_level
            and candle["close"] < up_level
        )

        # Aynı mum iki tarafı birden süpürdüyse bir yön söylemiyor.
        if swept_down and swept_up:
            continue

        if swept_down:
            depth = (down_level - candle["low"]) / span
            level = down_level
            direction = 1
        elif swept_up:
            depth = (candle["high"] - up_level) / span
            level = up_level
            direction = -1
        else:
            continue

        if depth < LIQUIDITY_DEPTH_MIN:
            continue

        # Tazelik: iki mum önceki süpürme bugünkü kadar bağlayıcı
        # değildir.
        freshness = 1.0 - age * 0.2

        power = min(depth / LIQUIDITY_DEPTH_FULL, 1.0) * freshness

        return {
            "direction": direction,
            "strength": round(power, 3),
            "kind": "boga" if direction > 0 else "ayi",
            "text": (
                "Son dip fitille delindi ama kapanış geri aldı: "
                "aşağıdaki emirler toplandı."
                if direction > 0
                else "Son tepe fitille delindi ama kapanış "
                "geri düştü: yukarıdaki emirler toplandı."
            ),
            "level": level,
            "depth": round(depth, 3),
            "age": age,
        }

    return empty


def candle_body_stats(candles: list[dict], window: int = 10) -> dict:
    """Son mumların gövde/fitil karakteri.

    Uzun alt fitiller alıcı savunmasını, uzun üst fitiller
    satıcı baskısını gösterir.
    """

    sample = candles[-window:]

    if not sample:
        return {
            "bullish_ratio": 0.5,
            "body_ratio": 0.0,
            "upper_wick_ratio": 0.0,
            "lower_wick_ratio": 0.0,
        }

    bullish = sum(
        1
        for candle in sample
        if candle["close"] >= candle["open"]
    )

    bodies = 0.0
    upper = 0.0
    lower = 0.0
    spans = 0.0

    for candle in sample:
        span = candle["high"] - candle["low"]

        if span <= 0:
            continue

        body_high = max(candle["open"], candle["close"])
        body_low = min(candle["open"], candle["close"])

        bodies += abs(candle["close"] - candle["open"])
        upper += candle["high"] - body_high
        lower += body_low - candle["low"]
        spans += span

    if spans <= 0:
        spans = 1.0

    return {
        "bullish_ratio": bullish / len(sample),
        "body_ratio": bodies / spans,
        "upper_wick_ratio": upper / spans,
        "lower_wick_ratio": lower / spans,
    }
