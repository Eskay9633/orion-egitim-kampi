"""Bot tavsiyesi ve piyasa para akışı.

İki soruya yanıt verir:

1. Piyasaya para giriyor mu çıkıyor mu?
   Yükselen coinlerin hacmi ile düşenlerin hacmi karşılaştırılır.
   Para yükselenlerde toplanıyorsa risk iştahı var demektir.

2. Favorilerim dışında neye bakmalıyım?
   İki aday çıkarılır:
     momentum — hacmi güçlü, hareketi henüz uzamamış coin
     riskli   — oynaklığı yüksek, kazancı da kaybı da büyük coin

   Seçim yalnızca herkese açık 24 saatlik veriyle yapılır;
   ayrıntılı analiz coine girildiğinde çalışır.
"""

from __future__ import annotations

import math

# Momentum adayı için sınırlar
# Mevcut tavsiye ancak bu oranda daha iyi bir adayla değişir.
#
# Sıfır olsaydı sıralama her turda sıfırdan yapılır ve tavsiye
# titrerdi: en iyi iki skor arasındaki fark çoğu zaman binde
# birkaçtır.
PICK_SWITCH_MARGIN = 0.08

MOMENTUM_MIN_VOLUME = 20_000_000
MOMENTUM_MIN_CHANGE = 1.0
MOMENTUM_MAX_CHANGE = 15.0
MOMENTUM_MAX_POSITION = 0.92

# Riskli aday için sınırlar
RISKY_MIN_VOLUME = 3_000_000
RISKY_MAX_VOLUME = 120_000_000
RISKY_MIN_CHANGE = 3.0
RISKY_MAX_CHANGE = 40.0
RISKY_MIN_RANGE = 6.0


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def volume_score(quote_volume: float) -> float:
    """Hacim büyüdükçe artan ama doyuma giden puan."""

    if quote_volume <= 0:
        return 0.0

    return clamp(math.log10(quote_volume) / 9, 0.0, 1.0)


def daily_range_percent(ticker: dict) -> float:
    low = float(ticker.get("low", 0.0))
    high = float(ticker.get("high", 0.0))

    if low <= 0:
        return 0.0

    return (high - low) / low * 100


def money_flow(tickers: list[dict]) -> dict:
    """Piyasaya para giriyor mu, çıkıyor mu."""

    inflow = 0.0
    outflow = 0.0
    btc_volume = 0.0

    for ticker in tickers:
        volume = float(ticker.get("quote_volume", 0.0))
        change = float(ticker.get("change_percent", 0.0))

        if ticker.get("symbol") == "BTCUSDT":
            btc_volume = volume

        if change > 0:
            inflow += volume
        elif change < 0:
            outflow += volume

    total = inflow + outflow

    net = (inflow - outflow) / total * 100 if total else 0.0

    if net >= 20:
        label, tone = "PARA GİRİŞİ", "positive"
    elif net <= -20:
        label, tone = "PARA ÇIKIŞI", "danger"
    else:
        label, tone = "PARA DENGEDE", "neutral"

    rising = sorted(
        (
            ticker
            for ticker in tickers
            if float(ticker.get("change_percent", 0.0)) > 0
        ),
        key=lambda item: float(item.get("quote_volume", 0.0)),
        reverse=True,
    )

    falling = sorted(
        (
            ticker
            for ticker in tickers
            if float(ticker.get("change_percent", 0.0)) < 0
        ),
        key=lambda item: float(item.get("quote_volume", 0.0)),
        reverse=True,
    )

    def brief(items: list[dict]) -> list[dict]:
        return [
            {
                "symbol": item["symbol"],
                "base_asset": item.get("base_asset", ""),
                "quote_volume": float(item.get("quote_volume", 0.0)),
                "change_percent": float(item.get("change_percent", 0.0)),
            }
            for item in items[:3]
        ]

    return {
        "inflow": inflow,
        "outflow": outflow,
        "net_percent": net,
        "btc_share_percent": (
            btc_volume / total * 100 if total else 0.0
        ),
        "label": label,
        "tone": tone,
        "leaders": brief(rising),
        "bleeders": brief(falling),
    }


def momentum_score(ticker: dict) -> float:
    change = float(ticker.get("change_percent", 0.0))
    position = float(ticker.get("range_position", 0.5))

    # Hareket iyi ama tepeye yapışmamış olmalı.
    change_part = clamp(change / MOMENTUM_MAX_CHANGE, 0.0, 1.0)
    room_part = clamp(1 - abs(position - 0.7) / 0.7, 0.0, 1.0)

    trades = float(ticker.get("trade_count", 0.0))
    activity = clamp(math.log10(trades + 10) / 6, 0.0, 1.0)

    return (
        change_part * 0.4
        + room_part * 0.25
        + volume_score(float(ticker.get("quote_volume", 0.0))) * 0.25
        + activity * 0.1
    )


def risk_score(ticker: dict) -> float:
    change = float(ticker.get("change_percent", 0.0))
    span = daily_range_percent(ticker)

    span_part = clamp(span / 25, 0.0, 1.0)
    change_part = clamp(change / RISKY_MAX_CHANGE, 0.0, 1.0)

    # Orta boy hacim: hareket edebilecek kadar likit,
    # sert hareket edecek kadar küçük.
    volume = float(ticker.get("quote_volume", 0.0))
    volume_part = clamp(volume / RISKY_MAX_VOLUME, 0.0, 1.0)

    return span_part * 0.45 + change_part * 0.35 + volume_part * 0.2


def steady_choice(
    candidates: list[dict],
    score: "callable",
    previous: str,
) -> dict | None:
    """Aday listesinden seçer ama gereksiz yere fikir değiştirmez.

    Sıralama her turda sıfırdan yapılınca tavsiye titriyordu:
    ölçüldü, en iyi iki skor arasındaki fark binde yedi
    olabiliyor ve fiyatın normal oynaması sıralamayı değiştirmeye
    yetiyor. Kullanıcı altı saniyede bir başka coin görüyor,
    hiçbirine güvenemiyor.

    Kural basit: mevcut aday hâlâ geçerliyse, yerine geçecek olan
    onu **belirgin** bir farkla geçmeli. Geçemiyorsa mevcut kalır.
    Aday listeden tamamen düşerse (eşikleri artık karşılamıyorsa)
    beklemeden değişir — geçerliliğini yitirmiş bir öneriyi
    tutmanın anlamı yok.
    """

    if not candidates:
        return None

    best = max(candidates, key=score)

    if not previous:
        return best

    holder = next(
        (
            candidate
            for candidate in candidates
            if candidate["symbol"] == previous
        ),
        None,
    )

    # Eski aday artık eşikleri karşılamıyor: beklemeden değişir.
    if holder is None:
        return best

    if score(best) > score(holder) * (1 + PICK_SWITCH_MARGIN):
        return best

    return holder


def pick_momentum(
    tickers: list[dict],
    exclude: set[str],
    previous: str = "",
) -> dict | None:
    candidates = [
        ticker
        for ticker in tickers
        if ticker["symbol"] not in exclude
        and float(ticker.get("quote_volume", 0.0)) >= MOMENTUM_MIN_VOLUME
        and MOMENTUM_MIN_CHANGE
        <= float(ticker.get("change_percent", 0.0))
        <= MOMENTUM_MAX_CHANGE
        and float(ticker.get("range_position", 0.5))
        <= MOMENTUM_MAX_POSITION
    ]

    best = steady_choice(candidates, momentum_score, previous)

    if best is None:
        return None

    change = float(best.get("change_percent", 0.0))
    position = float(best.get("range_position", 0.5))

    return {
        "kind": "momentum",
        "title": "Yükselen aday",
        "symbol": best["symbol"],
        "base_asset": best.get("base_asset", ""),
        "price": float(best.get("price", 0.0)),
        "change_percent": change,
        "quote_volume": float(best.get("quote_volume", 0.0)),
        "score": momentum_score(best),
        "tone": "positive",
        "reasons": [
            f"24 saatte %{change:.2f} yükseldi, hareket henüz uzamadı.",
            (
                "Günlük aralığın "
                f"%{position * 100:.0f} seviyesinde: tepeye yapışmamış."
            ),
            f"Hacim {best.get('quote_volume', 0) / 1_000_000:.0f}M $ "
            "— giriş çıkış rahat.",
        ],
        "warning": (
            "Bu bir öneri değil, dikkat çeken bir adaydır; "
            "kendi analizinizi yapın."
        ),
    }


def pick_risky(
    tickers: list[dict],
    exclude: set[str],
    previous: str = "",
) -> dict | None:
    candidates = [
        ticker
        for ticker in tickers
        if ticker["symbol"] not in exclude
        and RISKY_MIN_VOLUME
        <= float(ticker.get("quote_volume", 0.0))
        <= RISKY_MAX_VOLUME
        and RISKY_MIN_CHANGE
        <= float(ticker.get("change_percent", 0.0))
        <= RISKY_MAX_CHANGE
        and daily_range_percent(ticker) >= RISKY_MIN_RANGE
    ]

    best = steady_choice(candidates, risk_score, previous)

    if best is None:
        return None

    change = float(best.get("change_percent", 0.0))
    span = daily_range_percent(best)

    return {
        "kind": "risky",
        "title": "Riskli aday",
        "symbol": best["symbol"],
        "base_asset": best.get("base_asset", ""),
        "price": float(best.get("price", 0.0)),
        "change_percent": change,
        "quote_volume": float(best.get("quote_volume", 0.0)),
        "score": risk_score(best),
        "tone": "warning",
        "reasons": [
            f"Gün içi salınım %{span:.1f} — hareket alanı geniş.",
            f"24 saatte %{change:.2f} değişim.",
            f"Hacim {best.get('quote_volume', 0) / 1_000_000:.0f}M $ "
            "— küçük hacim sert hareket demektir.",
        ],
        "warning": (
            "Yüksek risk: aynı hızla geri verebilir. "
            "Küçük pozisyon ve net senaryo sınırı şart."
        ),
    }


def build_picks(
    tickers: list[dict],
    exclude: list[str] | None = None,
    previous: dict | None = None,
) -> dict:
    """Favoriler dışından iki aday.

    `previous` bir önceki turun sonucudur; verilirse tavsiye
    gereksiz yere değişmez (bkz. `steady_choice`).
    """

    blocked = {symbol.upper() for symbol in (exclude or [])}

    held = previous or {}

    momentum = pick_momentum(
        tickers,
        blocked,
        (held.get("momentum") or {}).get("symbol", ""),
    )

    # İki aday aynı coin olmasın.
    if momentum:
        blocked = blocked | {momentum["symbol"]}

    risky = pick_risky(
        tickers,
        blocked,
        (held.get("risky") or {}).get("symbol", ""),
    )

    return {
        "momentum": momentum,
        "risky": risky,
        "excluded": sorted(symbol.upper() for symbol in (exclude or [])),
    }
