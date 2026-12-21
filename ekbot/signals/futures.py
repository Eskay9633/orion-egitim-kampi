"""Vadeli piyasa bağlamı.

Spot fiyatı çoğu zaman vadeli tarafta belirlenir: kaldıraçlı
pozisyonların yönü, fonlama maliyeti ve açık pozisyon değişimi
spot hareketten önce sinyal verir.

Burada vadeli işlem *yapılmaz*; yalnızca herkese açık veri okunur
ve spot tahmini için bağlam üretilir.

Yorum kuralları (kalabalığın konumlanması):

    fonlama yüksek pozitif  -> long tarafı kalabalık, uzama riski
    fonlama negatif         -> short tarafı kalabalık, sıkışma yakıtı
    açık pozisyon + fiyat ↑ -> yeni para giriyor, trend teyitli
    açık pozisyon ↑ fiyat ↓ -> yeni short'lar, baskı sürüyor
    açık pozisyon ↓ fiyat ↑ -> short kapanışı, yükseliş zayıf
    açık pozisyon ↓ fiyat ↓ -> long tasfiyesi bitiyor, dip yakın
"""

from __future__ import annotations

# Fonlama oranı 8 saatte bir ödenir; yıllık karşılığı 3 * 365'tir.
FUNDING_PERIODS_PER_YEAR = 3 * 365

HIGH_FUNDING = 0.0005      # %0.05 — long tarafı pahalı
LOW_FUNDING = -0.0005      # %-0.05 — short tarafı pahalı

CROWDED_LONG_RATIO = 2.5
CROWDED_SHORT_RATIO = 0.7

OPEN_INTEREST_MOVE = 1.5   # yüzde


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def unavailable(reason: str = "") -> dict:
    return {
        "available": False,
        "reason": reason or "Bu parite için vadeli veri yok.",
        "bias": 0.0,
        "notes": [],
    }


def build_context(
    *,
    premium: dict | None,
    open_interest_history: list[dict] | None,
    long_short: dict | None,
    change_24h: float = 0.0,
) -> dict:
    """Ham vadeli verisini spot için okunabilir bağlama çevirir."""

    if not premium:
        return unavailable()

    try:
        funding_rate = float(premium.get("lastFundingRate", 0.0))
        mark_price = float(premium.get("markPrice", 0.0))
        index_price = float(premium.get("indexPrice", 0.0) or mark_price)
    except (TypeError, ValueError):
        return unavailable("Vadeli veri okunamadı.")

    notes: list[str] = []
    bias = 0.0

    funding_percent = funding_rate * 100
    funding_annual = funding_rate * FUNDING_PERIODS_PER_YEAR * 100

    if funding_rate >= HIGH_FUNDING:
        bias -= 0.35
        notes.append(
            f"Fonlama %{funding_percent:.3f} — long tarafı kalabalık "
            "ve pahalı."
        )
    elif funding_rate <= LOW_FUNDING:
        bias += 0.35
        notes.append(
            f"Fonlama %{funding_percent:.3f} — short tarafı kalabalık, "
            "sıkışma yakıtı var."
        )
    else:
        notes.append(
            f"Fonlama %{funding_percent:.3f} — dengeli."
        )

    # Vadeli fiyatın spot endeksine primi
    premium_percent = (
        (mark_price - index_price) / index_price * 100
        if index_price
        else 0.0
    )

    if premium_percent >= 0.15:
        bias -= 0.1
        notes.append(
            f"Vadeli fiyat spota %{premium_percent:.2f} primli."
        )
    elif premium_percent <= -0.15:
        bias += 0.1
        notes.append(
            f"Vadeli fiyat spota %{abs(premium_percent):.2f} iskontolu."
        )

    open_interest = 0.0
    oi_change = 0.0

    history = open_interest_history or []

    if len(history) >= 2:
        try:
            first = float(history[0].get("sumOpenInterest", 0.0))
            last = float(history[-1].get("sumOpenInterest", 0.0))
        except (TypeError, ValueError):
            first = last = 0.0

        open_interest = last

        if first > 0:
            oi_change = (last - first) / first * 100

    if abs(oi_change) >= OPEN_INTEREST_MOVE:
        rising_price = change_24h >= 0
        rising_oi = oi_change > 0

        if rising_oi and rising_price:
            bias += 0.3
            notes.append(
                f"Açık pozisyon %{oi_change:.1f} arttı, fiyat da "
                "yükseliyor: yeni para giriyor."
            )
        elif rising_oi and not rising_price:
            bias -= 0.3
            notes.append(
                f"Açık pozisyon %{oi_change:.1f} arttı, fiyat düşüyor: "
                "yeni satış pozisyonları açılıyor."
            )
        elif not rising_oi and rising_price:
            bias -= 0.15
            notes.append(
                f"Açık pozisyon %{abs(oi_change):.1f} azaldı, yükseliş "
                "kapanışlarla besleniyor."
            )
        else:
            bias += 0.15
            notes.append(
                f"Açık pozisyon %{abs(oi_change):.1f} azaldı, düşüşte "
                "tasfiye bitiyor olabilir."
            )

    ratio = 0.0

    if long_short:
        try:
            ratio = float(long_short.get("longShortRatio", 0.0))
        except (TypeError, ValueError):
            ratio = 0.0

    if ratio >= CROWDED_LONG_RATIO:
        bias -= 0.2
        notes.append(
            f"Hesapların long/short oranı {ratio:.2f} — tek yön kalabalık."
        )
    elif 0 < ratio <= CROWDED_SHORT_RATIO:
        bias += 0.2
        notes.append(
            f"Hesapların long/short oranı {ratio:.2f} — short tarafı yoğun."
        )

    bias = clamp(bias, -1.0, 1.0)

    if bias >= 0.25:
        label, tone = "VADELİ TARAF YUKARI", "positive"
    elif bias <= -0.25:
        label, tone = "VADELİ TARAF AŞAĞI", "danger"
    else:
        label, tone = "VADELİ TARAF DENGELİ", "neutral"

    return {
        "available": True,
        "funding_rate": funding_rate,
        "funding_percent": funding_percent,
        "funding_annual_percent": funding_annual,
        "mark_price": mark_price,
        "index_price": index_price,
        "premium_percent": premium_percent,
        "open_interest": open_interest,
        "open_interest_change_percent": oi_change,
        "long_short_ratio": ratio,
        "bias": bias,
        "label": label,
        "tone": tone,
        "notes": notes,
    }
