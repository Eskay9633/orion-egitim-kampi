"""Çoklu borsa fiyat karşılaştırması — yorum katmanı.

Tek borsaya bakmak yanıltır. Bir borsada oluşan sapma çoğu zaman o
borsanın likidite sorunudur ya da orada yürütülen bir oyundur;
piyasanın yönü değildir. Aynı anda birkaç borsanın fiyatı okunursa
hareketin piyasa geneli mi yoksa tek kasa mı olduğu ayrılır.

Referans her zaman **Binance Global**'dir: analiz onun mumlarıyla
yapılır, kullanıcı orada işlem yapar. Diğer borsalar yalnızca bu
fiyatın sağlamasını yapar; hiçbiri Binance'in yerine geçmez.

Ağ işi burada yapılmaz — bu dosya yalnızca gelen fiyatları yorumlar.
Böylece Python ve JavaScript motorları aynı sonucu üretir.
"""

from __future__ import annotations

from config import (
    QUOTE_MIN_SOURCES,
    QUOTE_SPREAD_ALERT,
    QUOTE_SPREAD_WARN,
)

REFERENCE = "binance"


def unavailable(reason: str) -> dict:
    return {
        "available": False,
        "reference": REFERENCE,
        "reference_price": 0.0,
        "quotes": [],
        "sources": 0,
        "spread_percent": 0.0,
        "premium_percent": 0.0,
        "label": "TEK KAYNAK",
        "tone": "neutral",
        "reason": reason,
        "notes": [],
    }


def clean_rows(rows: list[dict]) -> list[dict]:
    """Fiyatı okunamayan ya da sıfır dönen borsayı eler."""

    cleaned = []
    seen = set()

    for row in rows or []:
        key = str(row.get("exchange", "")).strip().lower()

        if not key or key in seen:
            continue

        try:
            price = float(row.get("price", 0.0))
        except (TypeError, ValueError):
            continue

        if price <= 0:
            continue

        seen.add(key)

        cleaned.append({
            "exchange": key,
            "name": str(row.get("name", key)),
            "price": price,
        })

    return cleaned


def build(rows: list[dict]) -> dict:
    """Borsa fiyatlarını karşılaştırır ve tek bir okuma üretir."""

    cleaned = clean_rows(rows)

    reference_row = next(
        (row for row in cleaned if row["exchange"] == REFERENCE),
        None,
    )

    if reference_row is None:
        return unavailable("Binance fiyatı okunamadı.")

    if len(cleaned) < max(QUOTE_MIN_SOURCES, 2):
        return unavailable(
            "Karşılaştırma için yeterli borsa yanıt vermedi."
        )

    reference_price = reference_row["price"]

    quotes = []

    for row in cleaned:
        diff = (row["price"] - reference_price) / reference_price * 100

        quotes.append({
            "exchange": row["exchange"],
            "name": row["name"],
            "price": row["price"],
            "diff_percent": diff,
            "is_reference": row["exchange"] == REFERENCE,
        })

    # Binance her zaman başta; gerisi fiyata göre yüksekten düşüğe.
    quotes.sort(
        key=lambda item: (
            0 if item["is_reference"] else 1,
            -item["price"],
        )
    )

    prices = [row["price"] for row in cleaned]
    lowest = min(prices)
    highest = max(prices)

    spread = (highest - lowest) / lowest * 100 if lowest > 0 else 0.0

    others = [
        row["price"]
        for row in cleaned
        if row["exchange"] != REFERENCE
    ]

    average_other = sum(others) / len(others)

    premium = (
        (reference_price - average_other) / average_other * 100
        if average_other > 0
        else 0.0
    )

    notes = []

    if spread >= QUOTE_SPREAD_ALERT:
        label = "AYRIŞMA VAR"
        tone = "danger"
        notes.append(
            f"Borsalar arası fark %{spread:.2f} — bu kadar açık fark "
            "tek borsada likidite sorunu ya da yürüyen bir oyun "
            "anlamına gelir."
        )
    elif spread >= QUOTE_SPREAD_WARN:
        label = "HAFİF AYRIŞMA"
        tone = "neutral"
        notes.append(
            f"Borsalar arası fark %{spread:.2f} — normalin üstünde, "
            "hareket henüz her yere yayılmamış."
        )
    else:
        label = "BORSALAR UYUMLU"
        tone = "positive"
        notes.append(
            f"Borsalar arası fark %{spread:.2f} — fiyat piyasa "
            "geneliyle uyumlu."
        )

    if abs(premium) >= QUOTE_SPREAD_WARN:
        direction = "üstünde" if premium > 0 else "altında"
        notes.append(
            f"Binance, diğer borsaların ortalamasının %"
            f"{abs(premium):.2f} {direction}."
        )

    return {
        "available": True,
        "reference": REFERENCE,
        "reference_price": reference_price,
        "quotes": quotes,
        "sources": len(cleaned),
        "spread_percent": spread,
        "premium_percent": premium,
        "label": label,
        "tone": tone,
        "reason": "",
        "notes": notes,
    }
