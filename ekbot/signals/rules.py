"""Sinyal kuralları.

Tahmin motoru "ne olabilir" sorusunu yanıtlar. Kural motoru ise
"bu koşullarda sinyal üretilir mi" sorusunu yanıtlar.

Her kural adlandırılmıştır, tek bir şeye bakar ve sonucu
gerekçesiyle döner. Bazı kurallar engelleyicidir: sağlanmazsa
coin için sinyal üretilmez, ne kadar iyi görünürse görünsün.

Eşikler config.py üzerinden değiştirilebilir.
"""

from __future__ import annotations

from config import (
    RULE_MAX_GAPS,
    RULE_MAX_RSI,
    RULE_MAX_SPREAD_PERCENT,
    RULE_MIN_ADX,
    RULE_DATA_TRUST_PASS,
    RULE_MIN_CLOSED_CANDLES,
    RULE_MIN_CONFIDENCE,
    RULE_MIN_IMBALANCE,
    RULE_MIN_QUOTE_VOLUME,
    RULE_MIN_RISK_REWARD,
    RULE_MIN_RSI,
    RULE_MIN_VOLUME_RATIO,
    RULE_OVEREXTENDED_PERCENT,
    RULE_SIGNAL_SCORE,
    QUOTE_SPREAD_ALERT,
    QUOTE_SPREAD_WARN,
)

PASS = "pass"
FAIL = "fail"
BLOCK = "block"
INFO = "info"


def rule(
    code: str,
    title: str,
    status: str,
    detail: str,
    weight: float = 0.0,
) -> dict:
    return {
        "code": code,
        "title": title,
        "status": status,
        "detail": detail,
        "weight": weight,
    }


def compact_money(value: float) -> str:
    for size, suffix in ((1e9, "Mr"), (1e6, "M"), (1e3, "B")):
        if abs(value) >= size:
            return f"{value / size:.1f}{suffix}"

    return f"{value:.0f}"


# --------------------------------------------------------------
# Tekil kurallar
# --------------------------------------------------------------


def rule_data_quality(quality_reports: list[dict]) -> dict:
    """K1 — Veri kalitesi. Eski ya da delikli veriyle sinyal üretilmez."""

    if not quality_reports:
        return rule(
            "K1",
            "Veri kalitesi",
            BLOCK,
            "Mum verisi alınamadı.",
        )

    stale = [
        report["interval"]
        for report in quality_reports
        if report.get("stale")
    ]

    thin = [
        report["interval"]
        for report in quality_reports
        if report.get("closed_count", 0) < RULE_MIN_CLOSED_CANDLES
    ]

    gapped = [
        report["interval"]
        for report in quality_reports
        if report.get("gaps", 0) > RULE_MAX_GAPS
    ]

    if stale:
        return rule(
            "K1",
            "Veri kalitesi",
            BLOCK,
            f"Veri güncel değil: {', '.join(stale)}.",
        )

    if thin:
        return rule(
            "K1",
            "Veri kalitesi",
            BLOCK,
            f"Yeterli kapanmış mum yok: {', '.join(thin)}.",
        )

    if gapped:
        return rule(
            "K1",
            "Veri kalitesi",
            FAIL,
            f"Mum serisinde boşluk var: {', '.join(gapped)}.",
            weight=6,
        )

    return rule(
        "K1",
        "Veri kalitesi",
        PASS,
        "Tüm vadelerde mum verisi güncel ve kesintisiz.",
        weight=6,
    )


def rule_liquidity(ticker: dict, order_book: dict | None) -> dict:
    """K2 — Likidite. İnce piyasada hedef hesabı güvenilir değildir."""

    volume = float(ticker.get("quote_volume", 0.0))

    if volume < RULE_MIN_QUOTE_VOLUME:
        return rule(
            "K2",
            "Likidite",
            BLOCK,
            (
                f"24 saatlik hacim {compact_money(volume)} $ — "
                f"eşik {compact_money(RULE_MIN_QUOTE_VOLUME)} $."
            ),
        )

    spread = float((order_book or {}).get("spread_percent", 0.0))

    if spread > RULE_MAX_SPREAD_PERCENT:
        return rule(
            "K2",
            "Likidite",
            BLOCK,
            f"Alış-satış makası %{spread:.2f} — çok geniş.",
        )

    return rule(
        "K2",
        "Likidite",
        PASS,
        (
            f"Hacim {compact_money(volume)} $, "
            f"makas %{spread:.3f}."
        ),
        weight=8,
    )


def rule_horizon_agreement(consensus: dict, horizons: dict) -> dict:
    """K3 — Vade uyumu. Vadeler çelişiyorsa sinyal zayıftır."""

    usable = [
        horizon
        for horizon in horizons.values()
        if "error" not in horizon
    ]

    if len(usable) < 2:
        return rule(
            "K3",
            "Vade uyumu",
            FAIL,
            "Yeterli vade hesaplanamadı.",
            weight=18,
        )

    agreement = consensus.get("agreement", 0)
    count = consensus.get("horizon_count", len(usable))

    if agreement == count and count >= 3:
        return rule(
            "K3",
            "Vade uyumu",
            PASS,
            "Kısa, orta ve uzun vade aynı yönü gösteriyor.",
            weight=18,
        )

    if agreement >= 2:
        return rule(
            "K3",
            "Vade uyumu",
            PASS,
            "Vadelerin çoğunluğu aynı yönde.",
            weight=12,
        )

    return rule(
        "K3",
        "Vade uyumu",
        FAIL,
        "Vadeler farklı yönleri gösteriyor.",
        weight=18,
    )


def rule_trend_strength(horizon: dict) -> dict:
    """K4 — Trend gücü. ADX düşükken yön sinyali güvenilmezdir."""

    adx = float(horizon["indicators"]["adx"])

    if adx >= RULE_MIN_ADX:
        return rule(
            "K4",
            "Trend gücü",
            PASS,
            f"ADX {adx:.1f} — yönlü hareket var.",
            weight=12,
        )

    return rule(
        "K4",
        "Trend gücü",
        FAIL,
        f"ADX {adx:.1f} — piyasa yönsüz, bant içi hareket olası.",
        weight=12,
    )


def rule_volume_confirmation(horizon: dict, direction: str) -> dict:
    """K5 — Hacim onayı. Hareket hacimle desteklenmeli."""

    indicators = horizon["indicators"]
    ratio = float(indicators["volume_ratio"])
    taker = float(indicators["taker_buy_ratio"])

    aligned = (
        taker >= 0.5
        if direction == "up"
        else taker <= 0.5
    )

    if ratio >= RULE_MIN_VOLUME_RATIO and aligned:
        return rule(
            "K5",
            "Hacim onayı",
            PASS,
            (
                f"Hacim ortalamanın {ratio:.2f} katı, "
                f"agresif alıcı %{taker * 100:.0f}."
            ),
            weight=14,
        )

    if ratio < RULE_MIN_VOLUME_RATIO:
        return rule(
            "K5",
            "Hacim onayı",
            FAIL,
            f"Hacim zayıf ({ratio:.2f}x).",
            weight=14,
        )

    return rule(
        "K5",
        "Hacim onayı",
        FAIL,
        (
            f"İşlem yönü tahminle uyuşmuyor "
            f"(agresif alıcı %{taker * 100:.0f})."
        ),
        weight=14,
    )


def rule_order_book(
    order_book: dict | None,
    direction: str,
    price: float,
) -> dict:
    """K6 — Emir defteri onayı ve önümüzdeki duvar kontrolü."""

    if not order_book:
        return rule(
            "K6",
            "Emir defteri",
            FAIL,
            "Emir defteri okunamadı.",
            weight=10,
        )

    imbalance = float(order_book.get("imbalance", 0.0))
    signed = imbalance if direction == "up" else -imbalance

    walls = (
        order_book.get("ask_walls", [])
        if direction == "up"
        else order_book.get("bid_walls", [])
    )

    blocking = [
        wall
        for wall in walls
        if price > 0
        and abs(wall["price"] - price) / price * 100 <= 0.5
    ]

    if blocking:
        return rule(
            "K6",
            "Emir defteri",
            FAIL,
            (
                "Fiyatın hemen önünde büyük emir duvarı var "
                f"({blocking[0]['price']:.6g})."
            ),
            weight=10,
        )

    if signed >= RULE_MIN_IMBALANCE:
        return rule(
            "K6",
            "Emir defteri",
            PASS,
            f"Derinlik dengesi tahmin yönünde (%{signed * 100:.0f}).",
            weight=10,
        )

    return rule(
        "K6",
        "Emir defteri",
        FAIL,
        f"Derinlik dengesi tahmini desteklemiyor (%{signed * 100:.0f}).",
        weight=10,
    )


def rule_overextension(
    change_24h: float,
    horizon: dict,
    direction: str,
) -> dict:
    """K7 — Aşırı uzama. Tepe kovalanmaz, düşen bıçak tutulmaz."""

    rsi_value = float(horizon["indicators"]["rsi"])

    if direction == "up":
        if change_24h >= RULE_OVEREXTENDED_PERCENT:
            return rule(
                "K7",
                "Aşırı uzama",
                BLOCK,
                (
                    f"24 saatte %{change_24h:.1f} yükselmiş; "
                    "kovalama yapılmaz."
                ),
            )

        if rsi_value >= RULE_MAX_RSI:
            return rule(
                "K7",
                "Aşırı uzama",
                BLOCK,
                f"RSI {rsi_value:.0f} — aşırı alım bölgesinde.",
            )

    else:
        if change_24h <= -RULE_OVEREXTENDED_PERCENT:
            return rule(
                "K7",
                "Aşırı uzama",
                BLOCK,
                (
                    f"24 saatte %{change_24h:.1f} düşmüş; "
                    "tepki riski yüksek."
                ),
            )

        if rsi_value <= RULE_MIN_RSI:
            return rule(
                "K7",
                "Aşırı uzama",
                BLOCK,
                f"RSI {rsi_value:.0f} — aşırı satım bölgesinde.",
            )

    return rule(
        "K7",
        "Aşırı uzama",
        PASS,
        f"24 saatlik hareket (%{change_24h:.1f}) makul sınırda.",
        weight=10,
    )


def rule_risk_reward(horizon: dict, direction: str) -> dict:
    """K8 — Risk/ödül. İlk hedefe mesafe, senaryo sınırından uzak olmalı."""

    targets = (
        horizon["up_targets"]
        if direction == "up"
        else horizon["down_targets"]
    )

    if not targets:
        return rule(
            "K8",
            "Risk / ödül",
            FAIL,
            "Hesaplanabilir hedef bulunamadı.",
            weight=14,
        )

    price = float(horizon["price"])
    reward = abs(targets[0]["price"] - price)
    risk = abs(horizon["invalidation"]["price"] - price)

    if risk <= 0:
        return rule(
            "K8",
            "Risk / ödül",
            FAIL,
            "Senaryo sınırı hesaplanamadı.",
            weight=14,
        )

    ratio = reward / risk

    if ratio >= RULE_MIN_RISK_REWARD:
        return rule(
            "K8",
            "Risk / ödül",
            PASS,
            f"İlk hedefe oran {ratio:.2f}R.",
            weight=14,
        )

    return rule(
        "K8",
        "Risk / ödül",
        FAIL,
        (
            f"Oran {ratio:.2f}R — "
            f"eşik {RULE_MIN_RISK_REWARD:.2f}R."
        ),
        weight=14,
    )


def rule_confidence(horizon: dict) -> dict:
    """K9 — Güven eşiği."""

    confidence = float(horizon["confidence"])

    if confidence >= RULE_MIN_CONFIDENCE:
        return rule(
            "K9",
            "Güven eşiği",
            PASS,
            f"Tahmin güveni {confidence:.0f}.",
            weight=8,
        )

    return rule(
        "K9",
        "Güven eşiği",
        FAIL,
        f"Tahmin güveni {confidence:.0f} — eşik {RULE_MIN_CONFIDENCE:.0f}.",
        weight=8,
    )


def rule_volatility(horizon: dict) -> dict:
    """K10 — Oynaklık uyarısı. Engellemez, pozisyon boyutunu etkiler."""

    indicators = horizon["indicators"]
    squeeze = float(indicators["squeeze_ratio"])
    atr_percent = (
        indicators["atr"] / horizon["price"] * 100
        if horizon["price"]
        else 0.0
    )

    if squeeze < 0.7:
        return rule(
            "K10",
            "Oynaklık",
            INFO,
            "Volatilite sıkışmış; ani ve iki yönlü hareket gelebilir.",
        )

    if atr_percent > 3.0:
        return rule(
            "K10",
            "Oynaklık",
            INFO,
            (
                f"Mum başına ortalama hareket %{atr_percent:.2f}; "
                "pozisyon küçük tutulmalı."
            ),
        )

    return rule(
        "K10",
        "Oynaklık",
        INFO,
        f"Oynaklık normal (%{atr_percent:.2f} ATR).",
    )


def rule_futures(futures: dict | None, direction: str) -> dict:
    """K11 — Vadeli konumlanma tahminle aynı yönde mi?

    Engelleyici değildir: vadeli veri her parite için yoktur ve
    spot kararı tek başına belirlemez.
    """

    if not futures or not futures.get("available"):
        return rule(
            "K11",
            "Vadeli konumlanma",
            INFO,
            "Bu parite için vadeli veri yok.",
        )

    bias = float(futures.get("bias", 0.0))
    signed = bias if direction == "up" else -bias

    detail = "; ".join(futures.get("notes", [])[:2]) or (
        futures.get("label", "")
    )

    if signed >= 0.2:
        return rule(
            "K11",
            "Vadeli konumlanma",
            PASS,
            detail,
            8,
        )

    if signed <= -0.2:
        return rule(
            "K11",
            "Vadeli konumlanma",
            FAIL,
            detail,
            8,
        )

    return rule(
        "K11",
        "Vadeli konumlanma",
        INFO,
        detail,
    )


def rule_tape(tape: dict | None, direction: str) -> dict:
    """K12 — Görünen defter ile gerçekleşen işlem uyuşuyor mu?

    Emir defteri manipüle edilebilir; akış edilemez. Akış tahminin
    tam tersini güçlü biçimde gösteriyorsa sinyal üretilmez.
    """

    if not tape or not tape.get("available"):
        return rule(
            "K12",
            "Emir akışı",
            INFO,
            tape.get("reason", "Akış verisi yok.")
            if tape
            else "Akış verisi yok.",
        )

    score = float(tape.get("score", 0.0))
    signed = score if direction == "up" else -score

    detail = "; ".join(tape.get("notes", [])[:2])

    if signed <= -0.6:
        return rule(
            "K12",
            "Emir akışı",
            BLOCK,
            f"Akış tahminin tersini gösteriyor. {detail}",
        )

    if signed >= 0.25:
        return rule("K12", "Emir akışı", PASS, detail, 10)

    if signed <= -0.25:
        return rule("K12", "Emir akışı", FAIL, detail, 10)

    return rule("K12", "Emir akışı", INFO, detail)


def rule_exchange_spread(quotes: dict | None, direction: str) -> dict:
    """K13 — Fiyat piyasa geneli mi, tek borsaya mı özgü?

    Tek borsada oluşan sapma o borsanın likidite sorunudur ya da
    orada yürüyen bir oyundur. Hareket birkaç borsada birden
    görülüyorsa gerçektir. Engelleyici değildir: karşılaştırma her
    parite için yapılamayabilir.
    """

    if not quotes or not quotes.get("available"):
        return rule(
            "K13",
            "Borsa uyumu",
            INFO,
            quotes.get("reason", "Borsa karşılaştırması yapılamadı.")
            if quotes
            else "Borsa karşılaştırması yapılamadı.",
        )

    spread = float(quotes.get("spread_percent", 0.0))
    premium = float(quotes.get("premium_percent", 0.0))
    sources = int(quotes.get("sources", 0))

    detail = f"{sources} borsa okundu, fark %{spread:.2f}."

    if spread >= QUOTE_SPREAD_ALERT:
        return rule(
            "K13",
            "Borsa uyumu",
            FAIL,
            detail + " Fiyat borsalar arasında ayrışıyor.",
            6,
        )

    # Hareket yalnızca Binance'te ise diğerleri henüz takip etmemiş.
    signed = premium if direction == "up" else -premium

    if spread >= QUOTE_SPREAD_WARN and signed >= QUOTE_SPREAD_WARN:
        return rule(
            "K13",
            "Borsa uyumu",
            FAIL,
            detail + " Hareket ağırlıkla Binance'te, diğerleri takip "
            "etmemiş.",
            6,
        )

    if spread >= QUOTE_SPREAD_WARN:
        return rule("K13", "Borsa uyumu", INFO, detail)

    return rule(
        "K13",
        "Borsa uyumu",
        PASS,
        detail + " Fiyat piyasa geneliyle uyumlu.",
        6,
    )


def rule_timeframe_agreement(
    timeframes: dict | None,
    direction: str,
) -> dict:
    """K14 — Üst zaman dilimi bu yönü destekliyor mu?

    Alt dilimdeki işaret, üst dilimin trendine ters ise çoğu zaman
    tepki hareketidir. K3 vadelerin *tahminini*, bu kural mumların
    *gerçek trendini* karşılaştırır.
    """

    if not timeframes or not timeframes.get("available"):
        return rule(
            "K14",
            "Zaman dilimi uyumu",
            INFO,
            timeframes.get("reason", "Zaman dilimleri okunamadı.")
            if timeframes
            else "Zaman dilimleri okunamadı.",
        )

    score = float(timeframes.get("score", 0.0))
    signed = score if direction == "up" else -score

    detail = "; ".join(timeframes.get("notes", [])[:2]) or (
        timeframes.get("label", "")
    )

    if signed >= 0.15:
        return rule("K14", "Zaman dilimi uyumu", PASS, detail, 12)

    if signed <= -0.15:
        return rule("K14", "Zaman dilimi uyumu", FAIL, detail, 12)

    return rule("K14", "Zaman dilimi uyumu", INFO, detail)


# --------------------------------------------------------------
# Değerlendirme
# --------------------------------------------------------------


def rule_data_trust(data_confidence: dict | None) -> dict:
    """K15 — Veri güveni. Bot kendi verisinden emin olamıyorsa
    iddiası da o kadar olmalı.

    K1 veriyi geçer/geçmez diye eler; bu kural ne kadar
    güvenilebileceğini ölçer ve düşükse notu kırar. Sinyali
    susturmaz: karar kullanıcıda kalır, ama abartılı bir güven
    gösterilmez.
    """

    if not data_confidence:
        return rule(
            "K15",
            "Veri güveni",
            INFO,
            "Veri güveni ölçülmedi.",
        )

    score = data_confidence.get("score", 0)
    level = data_confidence.get("level", "?")

    reasons = "; ".join(
        item["text"] for item in data_confidence.get("reasons", [])[:2]
    )

    if score >= RULE_DATA_TRUST_PASS:
        return rule(
            "K15",
            "Veri güveni",
            PASS,
            f"Veri güveni {level} (%{score}); ölçüler dayanaklı.",
            8,
        )

    return rule(
        "K15",
        "Veri güveni",
        FAIL,
        f"Veri güveni {level} (%{score}). {reasons}".strip(),
        8,
    )


def evaluate(
    *,
    ticker: dict,
    forecast: dict,
    order_book: dict | None,
    quality_reports: list[dict],
    reference_horizon: str = "short",
    futures: dict | None = None,
    tape: dict | None = None,
    quotes: dict | None = None,
    timeframes: dict | None = None,
    data_confidence: dict | None = None,
) -> dict:
    """Tüm kuralları çalıştırır ve tek bir karar üretir."""

    horizons = forecast.get("horizons", {})
    consensus = forecast.get("consensus", {})

    horizon = horizons.get(reference_horizon)

    if not horizon or "error" in horizon:
        horizon = next(
            (
                item
                for item in horizons.values()
                if "error" not in item
            ),
            None,
        )

    change_24h = float(ticker.get("change_percent", 0.0))
    price = float(ticker.get("price", 0.0))

    checks = [
        rule_data_quality(quality_reports),
        rule_liquidity(ticker, order_book),
    ]

    if horizon is None:
        checks.append(
            rule(
                "K3",
                "Vade uyumu",
                BLOCK,
                "Hiçbir vade için tahmin üretilemedi.",
            )
        )

        return summarize(checks, direction="neutral", consensus=consensus)

    direction = consensus.get("direction") or horizon["primary_direction"]

    if direction == "neutral":
        direction = horizon["primary_direction"]

    checks.extend([
        rule_horizon_agreement(consensus, horizons),
        rule_trend_strength(horizon),
        rule_volume_confirmation(horizon, direction),
        rule_order_book(order_book, direction, price),
        rule_overextension(change_24h, horizon, direction),
        rule_risk_reward(horizon, direction),
        rule_confidence(horizon),
        rule_volatility(horizon),
        rule_futures(futures, direction),
        rule_tape(tape, direction),
        rule_exchange_spread(quotes, direction),
        rule_timeframe_agreement(timeframes, direction),
        rule_data_trust(data_confidence),
    ])

    return summarize(checks, direction=direction, consensus=consensus)


# Alım kararının özet cümlesi yalnız gerçekten sağlanan onayları
# söyler. Not eşiği ağırlıklı toplamdır: hacim ya da emir defteri
# tutmadan da geçilebilir; o zaman "aynı yönde" demek yanlış olur.
CONFIRMATION_PARTS = (("K4", "trend"), ("K5", "hacim"), ("K6", "emir defteri"))


def join_tr(words: list[str]) -> str:
    if len(words) <= 1:
        return "".join(words)

    return ", ".join(words[:-1]) + " ve " + words[-1]


def confirmation_summary(checks: list[dict]) -> str:
    status = {check["code"]: check["status"] for check in checks}

    passed = [name for code, name in CONFIRMATION_PARTS if status.get(code) == PASS]
    failed = [name for code, name in CONFIRMATION_PARTS if status.get(code) == FAIL]
    unknown = [
        name
        for code, name in CONFIRMATION_PARTS
        if status.get(code) not in (PASS, FAIL)
    ]

    tail = "giriş bölgesi ve senaryo sınırı takip edilmeli."

    if len(passed) == len(CONFIRMATION_PARTS):
        return "Trend, hacim ve emir defteri aynı yönde; " + tail

    parts = []

    if passed:
        parts.append(f"onaylayan: {join_tr(passed)}")

    if failed:
        parts.append(f"onaylamayan: {join_tr(failed)}")

    if unknown:
        parts.append(f"ölçülemeyen: {join_tr(unknown)}")

    return "Kural notu eşiği geçti; " + "; ".join(parts) + ". " + tail[0].upper() + tail[1:]


def summarize(
    checks: list[dict],
    direction: str,
    consensus: dict,
) -> dict:
    blockers = [check for check in checks if check["status"] == BLOCK]

    scored = [
        check
        for check in checks
        if check["status"] in (PASS, FAIL) and check["weight"] > 0
    ]

    total_weight = sum(check["weight"] for check in scored) or 1

    earned = sum(
        check["weight"]
        for check in scored
        if check["status"] == PASS
    )

    score = earned / total_weight * 100

    passed = [check["code"] for check in checks if check["status"] == PASS]
    failed = [check["code"] for check in checks if check["status"] == FAIL]

    if blockers:
        verdict = {
            "action": "UZAK DUR",
            "label": "KURAL ENGELİ",
            "tone": "danger",
            "summary": blockers[0]["detail"],
        }

    elif score >= RULE_SIGNAL_SCORE and direction == "up":
        verdict = {
            "action": "ALIM İZLENEBİLİR",
            "label": "KURALLAR SAĞLANDI",
            "tone": "positive",
            "summary": confirmation_summary(checks),
        }

    elif score >= RULE_SIGNAL_SCORE and direction == "down":
        verdict = {
            "action": "SATIŞ BASKISI",
            "label": "KURALLAR SAĞLANDI",
            "tone": "danger",
            "summary": (
                "Aşağı senaryo kurallarla destekleniyor; "
                "yeni alım için uygun koşul yok."
            ),
        }

    else:
        verdict = {
            "action": "BEKLE",
            "label": "KURALLAR YETERSİZ",
            "tone": "neutral",
            "summary": (
                "Kuralların bir kısmı sağlanmıyor; "
                "onay gelene kadar beklenmeli."
            ),
        }

    return {
        "verdict": verdict,
        "direction": direction,
        "score": round(score, 1),
        "threshold": RULE_SIGNAL_SCORE,
        "blocked": bool(blockers),
        "passed": passed,
        "failed": failed,
        "rules": checks,
    }
