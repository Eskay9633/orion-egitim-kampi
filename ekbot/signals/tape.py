"""Emir akışı okuması — görünen ile gerçeğin ayrıldığı yer.

Emir defteri manipüle edilebilir. Sık görülen üç kalıp:

1. Emilim (absorption)
   Agresif alımlar art arda geliyor ama fiyat yerinde sayıyor.
   Demek ki karşıda pasif bir satıcı var ve alımları emiyor:
   "alıyor gibi görünen" piyasada aslında dağıtım yapılıyor.
   Tersi de geçerlidir: agresif satışlar fiyatı düşürmüyorsa
   biri sessizce topluyordur.

2. Sahte duvar (spoofing)
   Büyük emir defterde görünür, fiyat yaklaşınca işlem görmeden
   kaybolur. Amaç karşı tarafı ürkütmektir. Gerçek duvar ise
   işlemle yenir.

3. Buzdağı (iceberg)
   Aynı fiyat seviyesi defalarca yeniden dolar: görünen miktar
   küçük, arkadaki emir büyüktür.

Burada yalnızca *yorum* yapılır; ölçüm uygulamada canlı akıştan
toplanır. Böylece aynı sayılar iki motorda da aynı sonucu verir.
"""

from __future__ import annotations

# Eşikler — hepsi ölçülen değerlere göre ayarlanabilir.
MIN_SAMPLES = 12            # duvar/buzdağı için derinlik görüntüsü
MIN_TRADES = 40             # emilim okuması için işlem sayısı
ABSORPTION_CVD = 15.0       # % — agresif taraf baskın sayılır
FLAT_PRICE = 0.05           # % — fiyat "yerinde sayıyor"
PASSIVE_DOMINANT = 60.0     # % — pasif taraf baskın
PULL_RATIO = 0.6            # çekilen duvar oranı
ICEBERG_MIN = 2             # yenilenen seviye sayısı


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def empty(reason: str = "") -> dict:
    return {
        "available": False,
        "reason": reason or "Akış verisi henüz toplanmadı.",
        "score": 0.0,
        "code": "unknown",
        "label": "AKIŞ BEKLENİYOR",
        "tone": "neutral",
        "notes": [],
    }


def interpret(metrics: dict | None) -> dict:
    """Toplanan akış ölçümlerini okunabilir bir yargıya çevirir."""

    if not metrics:
        return empty()

    samples = int(metrics.get("samples", 0))
    trade_count = int(metrics.get("trade_count", 0))

    # İki okuma ayrı hızda olgunlaşır:
    #   emilim  — gerçekleşen işlem yeterse hemen okunur
    #   duvar   — defterin zaman içindeki değişimi gerekir
    flow_ready = trade_count >= MIN_TRADES and samples >= 1
    book_ready = samples >= MIN_SAMPLES

    if not flow_ready and not book_ready:
        return empty(
            f"Akış toplanıyor ({trade_count}/{MIN_TRADES} işlem, "
            f"{samples}/{MIN_SAMPLES} defter görüntüsü)."
        )

    cvd = float(metrics.get("cvd_percent", 0.0))
    move = float(metrics.get("price_change_percent", 0.0))
    passive_buy = float(metrics.get("passive_buy_percent", 50.0))

    bid_pull = float(metrics.get("bid_pull_ratio", 0.0))
    ask_pull = float(metrics.get("ask_pull_ratio", 0.0))
    wall_samples = int(metrics.get("wall_samples", 0))

    bid_iceberg = int(metrics.get("bid_iceberg", 0))
    ask_iceberg = int(metrics.get("ask_iceberg", 0))

    score = 0.0
    notes: list[str] = []

    # 1. Emilim
    if cvd >= ABSORPTION_CVD and move <= FLAT_PRICE:
        score -= 0.4
        notes.append(
            f"Agresif alım baskın (%{cvd:.0f}) ama fiyat %{move:.2f} "
            "kıpırdadı: alımlar emiliyor, karşıda satan var."
        )
    elif cvd <= -ABSORPTION_CVD and move >= -FLAT_PRICE:
        score += 0.4
        notes.append(
            f"Agresif satış baskın (%{abs(cvd):.0f}) ama fiyat "
            f"%{move:.2f} düşmedi: satışlar emiliyor, karşıda alan var."
        )

    # 2. Pasif taraf
    if passive_buy >= PASSIVE_DOMINANT and move <= FLAT_PRICE:
        score += 0.2
        notes.append(
            f"Likiditenin %{passive_buy:.0f}'i alış tarafından "
            "veriliyor: sessiz toplama."
        )
    elif passive_buy <= 100 - PASSIVE_DOMINANT and move >= -FLAT_PRICE:
        score -= 0.2
        notes.append(
            f"Likiditenin %{100 - passive_buy:.0f}'i satış tarafından "
            "veriliyor: sessiz dağıtım."
        )

    # 3. Sahte duvarlar (defter geçmişi gerektirir)
    if book_ready and wall_samples >= 3:
        if ask_pull >= PULL_RATIO:
            score += 0.2
            notes.append(
                f"Satış duvarlarının %{ask_pull * 100:.0f}'i işlem "
                "görmeden çekildi: direnç sahte."
            )

        if bid_pull >= PULL_RATIO:
            score -= 0.2
            notes.append(
                f"Alış duvarlarının %{bid_pull * 100:.0f}'i işlem "
                "görmeden çekildi: destek sahte."
            )

    # 4. Buzdağı (defter geçmişi gerektirir)
    if book_ready and bid_iceberg >= ICEBERG_MIN:
        score += 0.25
        notes.append(
            f"{bid_iceberg} alış seviyesi tekrar tekrar dolduruldu: "
            "gizli alıcı."
        )

    if book_ready and ask_iceberg >= ICEBERG_MIN:
        score -= 0.25
        notes.append(
            f"{ask_iceberg} satış seviyesi tekrar tekrar dolduruldu: "
            "gizli satıcı."
        )

    score = clamp(score, -1.0, 1.0)

    if score >= 0.35:
        code, label, tone = "accumulation", "GİZLİ ALIM", "positive"
    elif score <= -0.35:
        code, label, tone = "distribution", "GİZLİ SATIŞ", "danger"
    elif book_ready and ask_pull >= PULL_RATIO and wall_samples >= 3:
        code, label, tone = "fake_resistance", "SAHTE DİRENÇ", "warning"
    elif book_ready and bid_pull >= PULL_RATIO and wall_samples >= 3:
        code, label, tone = "fake_support", "SAHTE DESTEK", "warning"
    else:
        code, label, tone = "normal", "AKIŞ NORMAL", "neutral"

    if not notes:
        notes.append(
            "Görünen defter ile gerçekleşen işlemler uyumlu; "
            "belirgin bir oyun yok."
        )

    return {
        "available": True,
        "score": score,
        "code": code,
        "label": label,
        "tone": tone,
        "notes": notes,
        "samples": samples,
        "trade_count": trade_count,
        "book_ready": book_ready,
        "cvd_percent": cvd,
        "price_change_percent": move,
        "passive_buy_percent": passive_buy,
    }
