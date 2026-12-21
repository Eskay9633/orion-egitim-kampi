from __future__ import annotations

from analysis.indicators import (
    atr,
    ema,
    macd,
    rsi,
    support_resistance,
    volume_ratio,
)


def percentage_change(
    current: float,
    previous: float,
) -> float:
    if previous == 0:
        return 0.0

    return (current - previous) / previous * 100


def recent_change(
    closes: list[float],
    candle_count: int,
) -> float:
    if len(closes) <= candle_count:
        return 0.0

    return percentage_change(
        closes[-1],
        closes[-1 - candle_count],
    )


def determine_trend(
    price: float,
    ema20: float,
    ema50: float,
    ema200: float,
) -> tuple[str, str]:
    if price > ema20 > ema50 > ema200:
        return "YÜKSELİŞ", "GÜÇLÜ"

    if price > ema20 > ema50:
        return "YÜKSELİŞ", "ORTA"

    if price < ema20 < ema50 < ema200:
        return "DÜŞÜŞ", "GÜÇLÜ"

    if price < ema20 < ema50:
        return "DÜŞÜŞ", "ORTA"

    return "YATAY", "KARIŞIK"


def classify_action(
    *,
    score: int,
    trend: str,
    trend_strength: str,
    rsi_value: float,
    volume_strength: float,
    change_24h: float,
    short_change: float,
    price: float,
    ema20: float,
    ema50: float,
    ema200: float,
) -> dict:
    if change_24h >= 18:
        return {
            "action": "BEKLE",
            "label": "AŞIRI YÜKSELMİŞ — KOVALAMA",
            "tone": "danger",
            "summary": (
                "24 saatlik hareket aşırı genişlemiş. "
                "Yeni giriş için geri çekilme beklenmeli."
            ),
        }

    if (
        change_24h > 2
        and ema50 > ema200
        and short_change < -0.4
    ):
        return {
            "action": "BEKLE",
            "label": "YÜKSELİŞ SÜRÜYOR — DÜZELTME",
            "tone": "warning",
            "summary": (
                "Ana yapı pozitif fakat kısa vadede "
                "geri çekilme yaşanıyor. Dönüş onayı beklenmeli."
            ),
        }

    if (
        trend == "YÜKSELİŞ"
        and score >= 68
        and 45 <= rsi_value <= 68
        and volume_strength >= 0.9
    ):
        return {
            "action": "ALIM İZLENEBİLİR",
            "label": "KOŞULLAR OLUMLU",
            "tone": "positive",
            "summary": (
                "Trend, momentum ve hacim aynı yönde. "
                "Giriş bölgesi ve risk seviyesi kontrol edilmeli."
            ),
        }

    if (
        ema50 > ema200
        and price < ema20
        and short_change < 0
    ):
        return {
            "action": "BEKLE",
            "label": "GERİ ÇEKİLME İZLENİYOR",
            "tone": "warning",
            "summary": (
                "Ana trend pozitif kalmasına rağmen kısa vade zayıf. "
                "Fiyatın yeniden EMA20 üzerine çıkması beklenmeli."
            ),
        }

    if trend == "DÜŞÜŞ" and rsi_value <= 30:
        return {
            "action": "BEKLE",
            "label": "TEPKİ İHTİMALİ VAR",
            "tone": "warning",
            "summary": (
                "Ana yön düşüş fakat piyasa aşırı satımda. "
                "Dönüş onayı olmadan giriş yapılmamalı."
            ),
        }

    if trend == "DÜŞÜŞ" and score <= 35:
        return {
            "action": "UZAK DUR",
            "label": "DÜŞÜŞ DEVAM EDİYOR",
            "tone": "danger",
            "summary": (
                "Trend ve momentum negatif. "
                "Dip tahmini yapmak riskli."
            ),
        }

    if volume_strength < 0.60:
        return {
            "action": "BEKLE",
            "label": "HACİM ONAYI YOK",
            "tone": "neutral",
            "summary": (
                "Fiyat hareketi yeterli hacimle desteklenmiyor."
            ),
        }

    return {
        "action": "BEKLE",
        "label": "NET SİNYAL YOK",
        "tone": "neutral",
        "summary": (
            "Göstergeler aynı yönde yeterli onay üretmiyor."
        ),
    }


def build_trade_plan(
    *,
    price: float,
    atr_value: float,
    support: float,
    resistance: float,
    trend: str,
    score: int,
) -> dict:
    safe_atr = max(atr_value, price * 0.002)

    entry_low = max(
        support,
        price - safe_atr * 0.35,
    )

    entry_high = price + safe_atr * 0.10

    stop = max(
        0.0,
        min(support, entry_low) - safe_atr * 0.40,
    )

    risk = max(
        entry_high - stop,
        safe_atr * 0.50,
    )

    tp1 = max(
        resistance,
        entry_high + risk * 1.50,
    )

    tp2 = max(
        tp1 + safe_atr * 0.60,
        entry_high + risk * 2.40,
    )

    take_profit_low = max(
        tp1 - safe_atr * 0.15,
        entry_high,
    )

    take_profit_high = tp2

    reward = tp1 - entry_high
    risk_reward = reward / risk if risk else 0.0

    active = (
        trend == "YÜKSELİŞ"
        and score >= 58
        and price <= resistance
    )

    if active:
        status = "GİRİŞ PLANI AKTİF"
        note = (
            "Fiyat giriş bölgesine geldiğinde momentum "
            "ve hacim onayı tekrar kontrol edilmeli."
        )
    else:
        status = "PLAN HAZIR — GİRİŞ AKTİF DEĞİL"
        note = (
            "Teknik koşullar henüz yeterli değil. "
            "Bölgeler yalnızca izleme amacıyla gösteriliyor."
        )

    return {
        "active": active,
        "status": status,
        "note": note,
        "entry_low": entry_low,
        "entry_high": entry_high,
        "stop": stop,
        "tp1": tp1,
        "tp2": tp2,
        "take_profit_low": take_profit_low,
        "take_profit_high": take_profit_high,
        "risk_reward": risk_reward,
    }


def analyze(
    symbol: str,
    interval: str,
    candles: list[dict],
    order_book: dict | None = None,
    change_24h: float = 0.0,
) -> dict:
    if len(candles) < 60:
        raise ValueError(
            "Teknik analiz için yeterli mum bulunamadı."
        )

    closes = [
        candle["close"]
        for candle in candles
    ]

    price = closes[-1]

    ema20 = ema(closes, 20)[-1]
    ema50 = ema(closes, 50)[-1]
    # Geçmiş kısa ise EMA200 anlamsızlaşır; dönemi veriye uyarla.
    long_period = min(200, max(50, len(closes) // 2))
    ema200 = ema(closes, long_period)[-1]

    rsi_value = rsi(closes)
    macd_values = macd(closes)
    atr_value = atr(candles)
    levels = support_resistance(candles)
    volume_strength = volume_ratio(candles)

    imbalance = (
        float(order_book.get("imbalance", 0.0))
        if order_book
        else 0.0
    )

    trend, trend_strength = determine_trend(
        price,
        ema20,
        ema50,
        ema200,
    )

    short_change = recent_change(closes, 3)
    medium_change = recent_change(closes, 12)

    score = 50
    reasons: list[str] = []
    warnings: list[str] = []

    if price > ema20:
        score += 7
        reasons.append("Fiyat EMA20 üzerinde.")
    else:
        score -= 7
        reasons.append("Fiyat EMA20 altında.")

    if ema20 > ema50:
        score += 10
        reasons.append("Kısa vadeli trend pozitif.")
    else:
        score -= 10
        reasons.append("Kısa vadeli trend negatif.")

    if ema50 > ema200:
        score += 12
        reasons.append("Ana trend pozitif.")
    else:
        score -= 12
        reasons.append("Ana trend negatif.")

    if macd_values["histogram"] > 0:
        score += 10
        reasons.append("MACD momentumu pozitif.")
    else:
        score -= 10
        reasons.append("MACD momentumu negatif.")

    if 48 <= rsi_value <= 68:
        score += 9
        reasons.append(
            "RSI sağlıklı momentum bölgesinde."
        )
    elif rsi_value >= 75:
        score -= 12
        warnings.append(
            "RSI aşırı alım bölgesinde."
        )
    elif rsi_value <= 30:
        warnings.append(
            "RSI aşırı satım bölgesinde."
        )

    if volume_strength >= 1.50:
        score += 9
        reasons.append(
            "Hacim ortalamanın belirgin üzerinde."
        )
    elif volume_strength >= 1.0:
        score += 4
        reasons.append("Hacim hareketi destekliyor.")
    elif volume_strength < 0.60:
        score -= 7
        warnings.append("Hacim zayıf.")

    if imbalance >= 0.12:
        score += 5
        reasons.append(
            "Order book alış tarafını destekliyor."
        )
    elif imbalance <= -0.12:
        score -= 5
        reasons.append(
            "Order book satış tarafını destekliyor."
        )

    score = max(0, min(100, score))

    decision = classify_action(
        score=score,
        trend=trend,
        trend_strength=trend_strength,
        rsi_value=rsi_value,
        volume_strength=volume_strength,
        change_24h=change_24h,
        short_change=short_change,
        price=price,
        ema20=ema20,
        ema50=ema50,
        ema200=ema200,
    )

    plan = build_trade_plan(
        price=price,
        atr_value=atr_value,
        support=levels["support"],
        resistance=levels["resistance"],
        trend=trend,
        score=score,
    )

    atr_percent = (
        atr_value / price * 100
        if price
        else 0.0
    )

    return {
        "symbol": symbol,
        "interval": interval,
        "price": price,
        "score": score,
        "trend": trend,
        "trend_strength": trend_strength,
        "action": decision["action"],
        "label": decision["label"],
        "tone": decision["tone"],
        "summary": decision["summary"],
        "changes": {
            "short": short_change,
            "medium": medium_change,
            "24h": change_24h,
        },
        "indicators": {
            "ema20": ema20,
            "ema50": ema50,
            "ema200": ema200,
            "rsi": rsi_value,
            "macd": macd_values["macd"],
            "macd_signal": macd_values["signal"],
            "macd_histogram": macd_values["histogram"],
            "atr": atr_value,
            "atr_percent": atr_percent,
            "volume_ratio": volume_strength,
            "orderbook_imbalance": imbalance,
        },
        "levels": levels,
        "plan": plan,
        "reasons": reasons,
        "warnings": warnings,
    }
