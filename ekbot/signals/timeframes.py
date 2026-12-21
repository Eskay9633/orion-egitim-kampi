"""Zaman dilimi uyumu — üst dilim alt dilimi doğruluyor mu?

15 dakikalık grafikte alım işareti çıkabilir; ama günlük grafikte
düşüş trendi sürüyorsa o işaret çoğu zaman sadece bir tepki
yükselişidir. Bu dosya her zaman diliminin **trend yapısını**
ayrı ayrı okur ve hepsinin aynı yöne bakıp bakmadığını söyler.

K3'ten farkı: K3 üç vadenin *tahminlerini* karşılaştırır, burası
ise mumların *gerçek trendini* karşılaştırır. Biri modelin ne
dediğini, diğeri piyasanın ne yaptığını ölçer.

Ağırlık: üst zaman dilimi daha ağır basar; günlük trend on beş
dakikalıktan daha çok şey anlatır.
"""

from __future__ import annotations

from analysis.indicators import ema_last

# Trend sayılması için EMA'lar arasında en az bu kadar açıklık
# gerekir; altı "yatay" kabul edilir (yüzde).
MIN_SEPARATION_PERCENT = 0.15

# Bir dilimin okunabilmesi için gereken en az kapanmış mum.
MIN_CANDLES = 55

# Üst dilim daha ağır basar.
INTERVAL_WEIGHTS = {
    "1m": 0.4,
    "3m": 0.5,
    "5m": 0.6,
    "15m": 0.8,
    "30m": 0.9,
    "1h": 1.0,
    "2h": 1.1,
    "4h": 1.3,
    "6h": 1.4,
    "12h": 1.5,
    "1d": 1.8,
}

DEFAULT_WEIGHT = 1.0


def unavailable(reason: str) -> dict:
    return {
        "available": False,
        "frames": [],
        "dominant": "neutral",
        "score": 0.0,
        "aligned": 0,
        "total": 0,
        "label": "OKUNAMADI",
        "reason": reason,
        "notes": [],
    }


def weight_of(interval: str) -> float:
    return INTERVAL_WEIGHTS.get(interval, DEFAULT_WEIGHT)


def read_frame(interval: str, candles: list[dict]) -> dict | None:
    """Tek bir zaman diliminin trendini okur."""

    if not candles or len(candles) < MIN_CANDLES:
        return None

    closes = [float(candle["close"]) for candle in candles]

    fast = ema_last(closes, 20)
    slow = ema_last(closes, 50)

    if slow <= 0:
        return None

    separation = (fast - slow) / slow * 100

    if separation >= MIN_SEPARATION_PERCENT:
        direction = "up"
    elif separation <= -MIN_SEPARATION_PERCENT:
        direction = "down"
    else:
        direction = "neutral"

    # Açıklık büyüdükçe güven artar ama %2'den sonra doymuş sayılır.
    strength = min(abs(separation) / 2.0, 1.0)

    return {
        "interval": interval,
        "direction": direction,
        "separation_percent": separation,
        "strength": strength,
        "weight": weight_of(interval),
    }


def build(candles_by_interval: dict, order: list[str] | None = None) -> dict:
    """Tüm zaman dilimlerini okur ve tek bir uyum notu üretir."""

    keys = order or sorted(
        candles_by_interval.keys(),
        key=weight_of,
    )

    frames = []

    for interval in keys:
        frame = read_frame(interval, candles_by_interval.get(interval, []))

        if frame:
            frames.append(frame)

    if len(frames) < 2:
        return unavailable(
            "Karşılaştırma için yeterli zaman dilimi okunamadı."
        )

    score = 0.0
    total_weight = 0.0

    for frame in frames:
        total_weight += frame["weight"]

        if frame["direction"] == "up":
            score += frame["weight"] * frame["strength"]
        elif frame["direction"] == "down":
            score -= frame["weight"] * frame["strength"]

    score = score / total_weight if total_weight > 0 else 0.0

    if score >= 0.12:
        dominant = "up"
    elif score <= -0.12:
        dominant = "down"
    else:
        dominant = "neutral"

    aligned = sum(
        1 for frame in frames if frame["direction"] == dominant
    )

    against = sum(
        1
        for frame in frames
        if frame["direction"] not in (dominant, "neutral")
    )

    notes = []

    highest = max(frames, key=lambda frame: frame["weight"])

    if dominant == "neutral":
        label = "YÖN YOK"
        notes.append(
            "Zaman dilimleri ortak bir yön göstermiyor; piyasa yatay."
        )
    elif against == 0 and aligned == len(frames):
        label = "TAM UYUM"
        notes.append(
            "Bütün zaman dilimleri aynı yöne bakıyor."
        )
    elif aligned > against:
        label = "ÇOĞUNLUK UYUMLU"
        notes.append(
            f"{aligned} dilim aynı yönde, {against} dilim ters."
        )
    else:
        label = "KARIŞIK"
        notes.append(
            f"Zaman dilimleri çelişiyor: {against} dilim ters yönde."
        )

    if highest["direction"] not in (dominant, "neutral"):
        notes.append(
            f"En üst dilim ({highest['interval']}) ters yönde — "
            "alt dilimdeki hareket tepki olabilir."
        )

    return {
        "available": True,
        "frames": frames,
        "dominant": dominant,
        "score": score,
        "aligned": aligned,
        "total": len(frames),
        "label": label,
        "reason": "",
        "notes": notes,
    }
