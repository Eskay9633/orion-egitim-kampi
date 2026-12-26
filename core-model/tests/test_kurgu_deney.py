"""Deney evreni (2026-12-26): sahibin beş şartının her biri ayrı test edilir."""
import random
from itertools import product

from orion_core import kurgu, kurgu_deney as kd, oz_sinav
from orion_core.kurgu_deney import (AYRIK, ARACLI, Eksik, I, K, T, U, deney_rows, deney_sinavi, gerceklesen, mek, rel,
                                    simulate)


def _w(u, t, k, i, g=None):
    g = g or random.Random(1)
    return {"ad": "Deneme", "u": mek(g, "u", u), "t": mek(g, "t", t), "k": mek(g, "k", k), "i": mek(g, "i", i)}


S = {"km": 10, "arac_sure": 20, "cikis": 480, "gun0": 1, "randevu": 540, "sira": 9, "arac": 50,
     "yagis": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0}, "recete": 3, "hedef": "ilac"}


def test_dunyalar_kuralin_bicimiyle_ayrilir():
    """Şart 1: yalnız sayı/ad değil işleyiş farklı. Aynı olay, aynı parametre biçimi; yalnız işleyiş değişince sonuç değişir."""
    g = random.Random(4)
    w = {"ad": "A", "u": ("dolmus", {"ilk": 480, "ara": 30, "C": 4}), "t": ("esik", {"T": 30, "D": 20}),
         "k": ("bekler", {"W": 10}), "i": ("ayni", {"kap": 1080})}
    a = simulate(w, S)
    # dolmuş: 9. sıra, seferde 4 → 3. sefer 09:00; trafik 50 > 30 → +20; varış 09:40; 40 dk geç, bekleme 10 → 2. gün
    assert a["varis"] == (1, 580) and a["muayene"] == (2, 540) and a["ilac"] == 2
    # aynı kişi kayıkla: trafik işe karışmaz, kuyruk yok
    b = simulate({**w, "u": ("kayik", {"saat": 480, "sure": 40, "R": 5})}, S)
    assert b["varis"] == (1, 520) and "t" not in b["kullanilan"] and "sira" not in b["kullanilan"]
    # klinik kaydırırsa (N=3) muayene 4. gün
    c = simulate({**w, "k": ("kaydir", {"N": 3})}, S)
    assert c["muayene"] == (4, 540)
    # her işleyiş eğitim satırlarında gerçekten var
    rows = [r for s in range(12) for r in deney_rows({"seed": s})]
    gorulen = {x for r in rows for x in r["deney"].split("/")}
    assert set(U) | set(T) | set(K) | set(I) <= gorulen


def test_olaylar_birbirini_tetikler_zaman_ilerler():
    """Şart 2: yağış kayığı durdurur → varış günler kayar → klinik açık güne kalır → eczane stok ertesi güne"""
    w = _w("kayik", "esik", "tekcift", "stok")
    w["u"] = ("kayik", {"saat": 480, "sure": 40, "R": 8})
    w["k"] = ("tekcift", {"p": 1})
    w["i"] = ("stok", {"S": 3})
    s = {**S, "yagis": {1: 15, 2: 20, 3: 2, 4: 0, 5: 0, 6: 0}}
    o = simulate(w, s)
    assert o["varis"] == (3, 520)            # 1. ve 2. gün kayık kalkmaz
    assert o["muayene"] == (3, 540)  # 1. günü kaçırdı; 2. gün çift (kapalı), 3. gün tek: 08:40'ta orada, 09:00 muayene
    assert o["ilac"] == 4  # önünde 3 reçete, günde 3 kutu: ertesi gün
    olaylar = [x for _, _, x in o["gunluk"]]
    assert olaylar[0].startswith("kayık kalkmadı") and any("muayene" in x for x in olaylar)


def test_eksik_bilgi_yalniz_gerekince_sorulur():
    """Şart 3: gösterilmeyen kural/veri adım ona gerçekten gelince sorulur; gerekmiyorsa sorulmaz"""
    w = _w("bisiklet", "esik", "bekler", "ayni")
    try:
        simulate({**w, "k": None}, {**S, "cikis": 420, "randevu": 425})  # geç kalır: kural gerekir
        raise AssertionError("klinik kuralı sorulmadı")
    except Eksik as e:
        assert e.ne == "k" and any("Varış" in x for x in e.iz)  # önce gidebildiği yere kadar gider
    # zamanında varan yürüyüşçüye ne trafik ne kliniğin geç kalma kuralı gerekir
    o = simulate({**w, "t": None, "k": None}, {**S, "cikis": 420, "randevu": 720})
    assert not {"t", "k"} & o["kullanilan"]
    rows = [r for s in range(8) for r in deney_rows({"seed": s}) if r["kind"] == "deney-eksik"]
    sor = [r for r in rows if "Kasaba Ağı" in r["turns"][0][1]]
    tamam = [r for r in rows if len(r["turns"]) == 2]
    gerekmez = [r for r in rows if len(r["turns"]) == 1 and "Kasaba Ağı" not in r["turns"][0][1]]
    assert sor and tamam and gerekmez
    for r in tamam:  # bulunan bilgiyle zincir tamamlanır, ilk turda sonuç verilmez
        assert "Sonuç:" not in r["turns"][0][1] and "Sonuç:" in r["turns"][1][1]


def test_yeni_kanit_karari_degistirebilir():
    rows = [r for s in range(8) for r in deney_rows({"seed": s}) if r["kind"] == "deney-guncel"]
    deg = [r for r in rows if "sonuç değişiyor" in r["turns"][1][1]]
    ayni = [r for r in rows if "sonuç değişmiyor" in r["turns"][1][1]]
    assert deg and ayni
    for r in deg:
        eski = r["turns"][0][1].rsplit("Sonuç:", 1)[1]
        yeni = r["turns"][1][1].rsplit("Sonuç:", 1)[1]
        assert eski != yeni


def test_gerceklesen_tahminden_bagimsiz():
    """Şart 4: gerçekleşeni motor hesaplar; tahmin işleve girmez, tahmin ne olursa olsun gerçekleşen aynı"""
    import inspect
    assert list(inspect.signature(gerceklesen).parameters) == ["w", "s_gercek"]
    w = _w("dolmus", "dogrusal", "gunsonu", "stok")
    s = dict(S)
    assert gerceklesen(w, s) == gerceklesen(w, dict(s))
    rows = [r for x in range(8) for r in deney_rows({"seed": x}) if r["kind"] == "deney-tahmin"]
    tut = [r for r in rows if "tahminim tuttu" in r["turns"][1][1]]
    tutmadi = [r for r in rows if "tutmadı" in r["turns"][1][1]]
    assert tut and tutmadi
    for r in tutmadi:  # gün günlüğü farkın nedenini gösterir: nedenin gerçek değeri günlükte yazılı
        import re
        gercek = re.search(r"gerçekte (\d+)", r["turns"][1][1]).group(1)
        assert re.search(rf"(?<!\d){gercek}(?!\d)", r["turns"][1][0])


def test_sinav_gorulmemis_birlesim_ve_ad():
    """Şart 5: sınavda yalnız yeni adlar değil, eğitimde hiç görülmemiş işleyiş birleşimleri"""
    tum = {(u, t if u in ARACLI else "-", k, i) for u, t, k, i in product(U, T, K, I)}
    assert 0 < len(AYRIK) < len(tum) // 3
    for v in set(U) | set(K) | set(I):  # her tek işleyiş eğitimde kalır
        assert any(v in r for r in tum - AYRIK)
    egitim = [r for s in range(20) for r in deney_rows({"seed": s})]
    assert not {tuple(r["deney"].split("/")) for r in egitim} & AYRIK
    ex = deney_sinavi(30, 7)
    assert {it["tur"] for it in ex} == set(kd.URETEN)
    assert all(tuple(it["deney"].split("/")) in AYRIK for it in ex)
    metin = " ".join(r["bilgi"] + " ".join(q for q, _ in r["turns"]) for r in egitim)
    for ad in kd.S_DUNYA + [k for k, _ in kd.S_KISI] + [k for k, _ in kd.S_KASABA]:
        assert ad not in metin
    assert len(ex) >= 60 and all(it["beklenen"] for it in ex)


def test_sinav_altin_cevaplari_tam_puan_ve_ikiz_capraz_sifir():
    from orion_core.sinav_salonu import score
    ex = deney_sinavi(30, 7)
    assert all(score(it, it["altin"]) == 1.0 for it in ex)
    by = {}
    for it in ex:
        by.setdefault(it["cift"], []).append(it)
    karsit = 0
    for v in by.values():
        a, b = v[0], v[1]
        if a["altin"] != b["altin"] and score(a, b["altin"]) < 1.0:
            karsit += 1
    assert karsit >= len(by) * 0.9  # ikizin cevabı öbürüne yaramaz: ezber puan almaz
    res = oz_sinav.sonuc(ex, [it["altin"] for it in ex], len(ex), [])
    assert res["deney"]["cift"] == 1.0 and res["carpan"]["deney"] == oz_sinav.LO


def test_ailesi_bagli_ve_satirlar_temiz():
    assert "deney" in kurgu.FAMILY_SHARE and "deney" in oz_sinav.ALAN_AJAN and kurgu.GRUP.get("deney") == "okuma"
    rows = deney_rows({"seed": 5})
    assert rows and all(len(r["bilgi"]) <= kd.ROOM and r["training_allowed"] and r["license"] == "orion-kendi" for r in rows)
    assert all(r["kind"].startswith("deney-") for r in rows)
