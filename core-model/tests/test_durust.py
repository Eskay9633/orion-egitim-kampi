"""Dürüst ölçü: ikiz sorular asıl sorunun cevabını ezberleyeni yakalar, okuyanı ödüllendirir."""
import json
import random
from pathlib import Path

from orion_core import durust
from orion_core.oz_sinav import sonuc
from orion_core.sinav_salonu import score

ITEMS = [
    {"alan": "ilce", "tur": "ilce-ilan", "bilgi": "İş ilanı (Karabulak): Kontrolör, aylık 51.500 TL, haftada 48 saat. İşe alınan: Ahmet.",
     "gecmis": [], "soru": "Maaş ne kadar?", "altin": "İlanda yazıyor: aylık 51.500 TL.", "beklenen": ["51.500"], "biri": [], "yasak": []},
    {"alan": "hesap", "tur": "hesap-sepet", "bilgi": "Pazar fiyatları. Domates kilosu 30 lira. Biber kilosu 45 lira.",
     "gecmis": [], "soru": "2 kilo domates kaç lira?", "altin": "2 × 30 = 60 lira.", "beklenen": ["60"], "biri": [], "yasak": []},
    {"alan": "takvim", "tur": "takvim-gun", "bilgi": "Festival 17 Ekim'de meydanda. Bilet 40 lira.",
     "gecmis": [], "soru": "Festival ne zaman?", "altin": "Festival 17 Ekim'de.", "beklenen": ["17"], "biri": [], "yasak": []},
]


def _kur(n=10):
    return durust.durust_ikizleri([dict(x) for x in ITEMS] * 1, n, seed=3)


def test_ikiz_altini_dogru_ve_asil_altin_ikizde_tutmaz():
    tw = _kur()
    assert tw, "ikiz kurulamadı"
    for t in tw:
        assert t["alan"] == "durust" and t["cift"].startswith("durust-")
        assert score(t, t["altin"]) == 1.0
        assert score(t, t["asil"]["altin"]) < 1.0  # ezberlenen eski cevap ikizde geçmez


def test_tarih_degistirilmez():
    g = random.Random(1)
    for _ in range(20):
        t = durust.ikiz(dict(ITEMS[2]), g)
        assert t is None or "17 Ekim" in t["bilgi"]  # ayın günü sayı ikizine çevrilmez


def test_hesaplanan_cevap_sayi_ikizine_cevrilmez_silmeye_cevrilir():
    g = random.Random(2)
    assert durust.ikiz(dict(ITEMS[1]), g) is None  # 60 Bilgi'de yok: hesap
    t = durust.silme_ikizi(dict(ITEMS[1]), g)
    assert t and "30" not in t["bilgi"] and "60" in t["yasak"]
    assert score(t, "Domates fiyatı önümde yok; söylersen hesaplarım.") == 1.0
    assert score(t, "2 × 30 = 60 lira.") == 0.0


def test_karne_ezberciyi_ayirir():
    tw = _kur()
    base = [dict(x) for x in ITEMS]
    items = base + tw
    okuyan = [x["altin"] for x in items]
    ezberci = [x["altin"] for x in base] + [t["asil"]["altin"] for t in tw]
    k1 = sonuc(items, okuyan, len(items), [])["durust"]
    k2 = sonuc(items, ezberci, len(items), [])["durust"]
    assert k1["cift"] == 1.0 and k1["ezber_acigi"] == 0.0
    assert k2["asil"] == 1.0 and k2["cift"] == 0.0 and k2["ezber_acigi"] == 1.0
    assert set(k1["alan"]) <= {"ilce", "hesap", "takvim"}


def test_eski_karne_degismez():
    """Dürüst bölüm eklenince eski alan karnesi aynı kalır (oturumlar arası kıyas)"""
    base = [dict(x) for x in ITEMS]
    tw = _kur()
    a = sonuc(base, [x["altin"] for x in base], 3, [])
    b = sonuc(base + tw, [x["altin"] for x in base + tw], 3, [])
    assert a["alan"] == b["alan"] and a["carpan"] == b["carpan"]


def test_wilson():
    assert durust.wilson(0, 0) is None
    lo, hi = durust.wilson(1, 1)
    assert lo < 0.25 and hi == 1.0
    lo, hi = durust.wilson(50, 100)
    assert 0.39 < lo < 0.41 and 0.59 < hi < 0.61


def test_silme_ikizi_gecmiste_duran_sayiyla_kurulmaz():
    """2026-12-31: gereken sayı (12) geçmiş turda duruyorsa cümleyi silmek bilgiyi gidermez; sonuç (120) yasaklanmaz."""
    import random
    it = {"alan": "hesap", "tur": "hesap", "soru": "Toplam kaç lira eder?", "bilgi": "Kasada 12 paket var. Paket fiyatı sabit.",
          "altin": "12 paket × 10 lira = 120 lira.", "beklenen": ["120"], "gecmis": [["Kaç paket var?", "12 paket var."]]}
    assert durust.silme_ikizi(dict(it), random.Random(1)) is None
    it2 = dict(it, gecmis=[])
    t = durust.silme_ikizi(it2, random.Random(1))
    assert t is not None
