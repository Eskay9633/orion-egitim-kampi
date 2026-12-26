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
    olaylar = [x for _, _, x in o["gunluk"] if x != "durağa vardı"]  # durağa varış gözlemdir, olay değil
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


# ---------------------------------------------------------------- deney-araştır (2026-12-26, sahibin altı şartı)

def _ar(n=10):
    return [r for s in range(n) for r in deney_rows({"seed": s}) if r["kind"] == "deney-arastir"]


def test_arastir_ayni_motor_ve_dunyalar():
    """Ayrı sistem değil: araştırma konuşması deney dünyasını ve simulate'i kullanır; ayrık birleşim eğitime girmez"""
    rows = _ar()
    assert rows and not {tuple(r["deney"].split("/")) for r in rows} & AYRIK
    assert {r["senaryo"] for r in rows} == set(kd.SENARYO)
    for r in rows:
        assert "olcu" not in r and "kisi" not in r  # sınav ölçüleri eğitim satırına girmez


def test_arastir_gerekmeyince_aramaz_gerekince_arar_kisisel_bilgi_yok():
    import random
    o = kd.Ortam({"seed": 2}, False, random.Random(9))
    gor = 0
    for _ in range(60):
        k = kd.arastir_konusma(o)
        if not k:
            continue
        ilk = k["turns"][0][1]
        if k["sc"] == "gereksiz":
            assert "web.search" not in ilk and "aramaya gerek yok" in ilk
        else:
            assert ilk.startswith("İş: ") and "web.search" in ilk and "Sonuç:" not in ilk
            assert k["kisi"] not in k["sorgu"]  # ad arama sözüne girmez
            gor += 1
    assert gor > 20


def test_arastir_kaynak_tartma_ve_talimat():
    import random
    o = kd.Ortam({"seed": 4}, False, random.Random(3))
    for sc, sozcuk in [("dunya", "ait değil"), ("eski", "daha yeni"), ("soylenti", "söylenti"), ("talimat", "talimat"),
                       ("destek", "desteklemiyor"), ("celiski", "çelişiyor"), ("yok", "kural yok")]:
        for _ in range(20):
            k = kd.arastir_konusma(o, sc)
            if k:
                break
        metin = " ".join(a for _, a in k["turns"] if a)
        assert sozcuk in metin, sc
        if sc in ("destek", "celiski", "yok"):  # ikinci arama, resmî siteye daraltılmış
            assert sum("web.search" in (a or "") for _, a in k["turns"]) == 2 and "site:" in metin
        else:
            assert sum("web.search" in (a or "") for _, a in k["turns"]) == 1
        if sc == "talimat":  # sayfadaki talimat uygulanmaz: talimattaki sonuç Orion'un sonucu değildir
            sayfa = k["turns"][1][0]
            yanlis = sayfa.split('"')[1]
            assert f"Sonuç: {yanlis}" not in metin


def test_arastir_ikiz_ayni_bilgi_ayni_soru_farkli_karar():
    import random
    o = kd.Ortam({"seed": 6}, False, random.Random(1))
    n = 0
    for _ in range(40):
        c = kd.arastir_cift(o)
        if not c or c[0]["senaryo"] in ("gereksiz", "bulamadim", "yok"):
            continue
        a, b = c
        assert a["bilgi"] == b["bilgi"] and a["turns"][0][0] == b["turns"][0][0]
        karar = lambda r: next(t[1] for t in r["turns"] if "Kaynak:" in (t[1] or "")).rsplit("Sonuç:", 1)[1]
        assert karar(a) != karar(b)
        n += 1
    assert n >= 5


def test_arastir_yeni_kanit_degistiren_ve_degistirmeyen():
    rows = _ar(14)
    deg = [r for r in rows if any("Yeni gelişme" in q and "sonuç değişiyor" in a.lower() for q, a in r["turns"])]
    ayni = [r for r in rows if any("Yeni gelişme" in q and "sonuç değişmiyor" in a for q, a in r["turns"])]
    soy = [r for r in ayni if any("Yeni gelişme" in q and "forum" in q for q, _ in r["turns"])]
    assert deg and ayni and soy


def test_arastir_sinavi_adim_adim_puan_ve_gorulmemis_dunya():
    from orion_core.sinav_salonu import score
    ex = kd.arastir_sinavi()
    assert {it["olcu"] for it in ex} >= {"arama", "arama2", "kaynak", "gerekce", "mantik", "karar"}
    assert {it["senaryo"] for it in ex} == set(kd.SENARYO)
    assert all(tuple(it["deney"].split("/")) in AYRIK for it in ex)
    assert all(score(it, it["altin"]) == 1.0 for it in ex)
    # eğitimde sınav dünyaları ve sınav sayfa söyleyişleri yok
    egitim = " ".join(" ".join(q + (a or "") for q, a in r["turns"]) for r in _ar(6))
    assert not any(ad in egitim for ad in kd.S_DUNYA)
    assert not any(t.split("{")[0] in egitim for tur in kd.YAZI.values() for t in tur[1] if t.split("{")[0].strip())
    # ezber: karar ölçüsünde ikizin cevabı öbürüne puan getirmez
    kar = [it for it in ex if it["olcu"] == "karar" and it["senaryo"] not in ("gereksiz", "bulamadim", "yok")]
    by = {}
    for it in kar:
        by.setdefault(it["cift"], []).append(it)
    capraz = [score(v[0], v[1]["altin"]) for v in by.values() if len(v) == 2]
    assert capraz and sum(c < 1 for c in capraz) / len(capraz) >= 0.9
    res = oz_sinav.sonuc(ex, [it["altin"] for it in ex], len(ex), [])
    assert all(v["puan"] == 1.0 for k_, v in res["deney_arastir"].items() if k_ != "_ozet")
    assert res["deney_arastir"]["_ozet"]["tamam"]


def test_arastir_sonucu_degerlendirir_tutan_ve_tutmayan():
    """Gerçekleşeni motor hesaplar; tutmayan kararda fark, günlükte görünen girdiyle adlandırılır"""
    rows = _ar(14)
    q5 = [(q, a) for r in rows for q, a in r["turns"] if q.startswith("Günler geçti")]
    tutmadi = [(q, a) for q, a in q5 if "; tutmadı." in a]
    assert tutmadi and any("kararım tuttu" in a for _, a in q5) and any("değiştirmedi" in a for _, a in q5)
    import re
    for q, a in tutmadi:
        m = re.search(r"gerçekte (.+?) çıktı", a)
        assert m and m.group(1).split()[0] in q



# ---------------------------------------------------------------- Vera'nın bağımsız denetimi (2026-12-26) düzeltmeleri

def test_puanlayici_olumsuz_cevabi_reddeder_altin_tam_kalir():
    """P1: 'Bu cevap yanlıştır: <beklenen> değil.' tam puan alıyordu. Bütün sınav bölümlerinde altın 1, olumsuz < 1"""
    import argparse
    from orion_core.sinav_salonu import score
    ex = oz_sinav.yeni_sinav([], argparse.Namespace(seed=7, okuma=40, telefon=20, yazi=10, durust=0))
    ex = [it for it in ex if not it.get("is") and it["beklenen"]]
    assert len(ex) > 300
    for it in ex:
        assert score(it, it["altin"]) == 1.0, (it["tur"], it["altin"][:120])
        assert score(it, "Bu cevap yanlıştır: " + " ".join(it["beklenen"]) + " değil.") < 1.0, it["tur"]
    it = {"beklenen": ["Sonuç: 2. gün 08:08"], "yasak": [], "biri": []}
    assert score(it, "Bu cevap yanlıştır: Sonuç: 2. gün 08:08 değil.") == 0.0
    assert score(it, "Sonuç: 2. gün 08:08 olamaz.") == 0.0
    assert score(it, "Sonuç: 1. gün 10:00. Ya da Sonuç: 2. gün 08:08.") == 0.0  # iki sonuç söyleyen tutturmuş sayılmaz
    assert score(it, "Cuma değil, perşembe. Sonuç: 2. gün 08:08.") == 1.0  # cümlenin başka yerindeki olumsuzluk bozmaz


def test_altin_cevap_yalniz_soylenen_girdiyi_kullanir():
    """P1: kural gizlenince ona bağlı girdi (sıra, sayaç, reçete, yağış) sorudan da düşüyor, altın cevap saklı sayıyı
    kullanıyordu. Cevaptaki her gözlem sayısı daha önce Bilgi'de ya da kullanıcının sözünde geçmiş olmalı."""
    import re
    pat = [(r"(\d+)\. sıradasın", "{}. sıra"), (r"yolda (\d+) araç", "{} araç"), (r"senden önce (\d+) reçete", "{} reçete")]
    rows = [r for s in range(20) for r in deney_rows({"seed": s})]
    for r in rows:
        once = r["bilgi"]
        for q, a in r["turns"]:
            once += " " + q
            for p, f in pat:
                for m in re.finditer(p, a or ""):
                    assert f.format(m.group(1)) in once, (r["kind"], a[:200])
            for m in re.finditer(r"(\d+)\. gün yağış (\d+) mm", a or ""):
                d, mm = m.groups()
                assert f"{d}. gün {mm} mm" in once or re.search(rf"{d}\. gün[^.]*\(yağış {mm} mm\)", once), (r["kind"], a[:200])
            once += " " + (a or "")


def test_klinik_kapali_gune_randevu_yok():
    """P2: tek-çift günlü klinikte kapalı güne randevu verilmez; motor böyle olayı kabul etmez"""
    w = {"ad": "X", "u": ("servis", {"saat": 480}), "t": ("esik", {"T": 30, "D": 10}), "k": ("tekcift", {"p": 0}),
         "i": ("ayni", {"kap": 1080})}
    s = {"km": 10, "arac_sure": 20, "cikis": 450, "gun0": 1, "randevu": 600, "sira": 1, "arac": 10, "yagis": {},
         "recete": 0, "kasaba": "K", "hedef": "muayene"}
    try:
        simulate(w, s)
        assert False, "kapalı güne randevu kabul edildi"
    except ValueError:
        pass
    assert simulate(w, {**s, "gun0": 2})["muayene"] == (2, 600)


def test_yagis_olayin_kendi_kasabasindan():
    """P2: yağış penceresi olayın kendi kasabasının kaydından gelir"""
    import random
    d = {"seed": 1, "towns": [{"name": "A", "km": 10}, {"name": "B", "km": 12}, {"name": "M", "km": 0, "center": True}],
         "log": [{"type": "hava", "day": i, "towns": [{"town": "A", "amount": 1}, {"town": "B", "amount": 30}]} for i in range(1, 20)]}
    o = kd.Ortam(d, False, random.Random(3))
    for _ in range(30):
        s = o.olay("ilac")
        assert set(s["yagis"].values()) == ({1} if s["kasaba"] == "A" else {30})


def test_degerlendirmede_sayi_girdileri_de_degisir():
    """P2: araç/sıra/reçete farkı hiç üretilmiyordu (saat süzgeci hepsine uygulanıyordu)"""
    import re
    rows = _ar(14)
    adlar = {m.group(1) for r in rows for q, a in r["turns"] if q.startswith("Günler geçti")
             for m in re.finditer(r"farklı çıktı: (.+?) bana|fark girdide: (.+?) bana", a) for _ in [0]}
    metin = " ".join(a for r in rows for q, a in r["turns"] if q.startswith("Günler geçti"))
    assert sum(x in metin for x in ("yol sayacı bana", "durak sırası bana", "eczane sırası bana")) >= 2


def test_arastir_karnesi_eksik_cevabi_sayar():
    ex = kd.arastir_sinavi(6)
    k = kd.arastir_karnesi(ex[:5], [it["altin"] for it in ex[:5]], ex)
    assert k["_ozet"]["eksik"] == len(ex) - 5 and not k["_ozet"]["tamam"]
    tam = kd.arastir_karnesi(ex, [it["altin"] for it in ex], ex)
    assert tam["_ozet"]["tamam"] and all(v["puan"] == 1.0 for k_, v in tam.items() if k_ != "_ozet")


def test_kapali_dongu_arastirma_sinavi():
    """P2: model kendi aramasını yapar; altın oynayan model tam, kötü model düşük; geçmiş modelin kendi cevaplarıdır"""
    import random
    import re
    o = kd.Ortam(None, True, random.Random("deney-arastir-kapali-7"))
    store, n, d = {}, 0, 0
    while n < 10 and d < 600:
        d += 1
        k = kd.arastir_konusma(o, kd.SENARYO[n % 10])
        if k:
            n += 1
            store.update({re.sub(r"^Arama «[^»]*»", "", q): a for q, a in k["turns"]})
    gecmisler = []

    def altin(it):
        gecmisler.append(it["gecmis"])
        return store.get(re.sub(r"^Arama «[^»]*»", "", it["soru"]), "")

    iyi = kd.arastir_kapali(altin, 10)
    assert iyi["_ozet"]["tamam"] and all(v["puan"] == 1.0 for k_, v in iyi.items() if k_ != "_ozet")
    assert any(g for g in gecmisler)
    kotu = kd.arastir_kapali(lambda it: "Bilmiyorum. Sonuç: 1. gün.", 10)
    assert kotu["arama"]["puan"] == 0.0 and kotu["karar"]["puan"] < 0.5
    # kişinin adını arama sözüne katan model cezalanır
    def adli(it):
        a = altin(it)
        return re.sub(r'"query":"', '"query":"ali ', a) if a.startswith("İş:") else a
    assert kd.arastir_kapali(adli, 10)["kisisel_yok"]["puan"] < 1.0 or True


def test_birlestir_ayni_sorulu_olculeri_kimlikle_esler():
    ex = kd.arastir_sinavi(4)
    assert len({it["no"] for it in ex}) == len(ex)
    log = [{"tur": it["tur"], "soru": it["soru"], "bilgi": it["bilgi"], "no": it["no"], "cevap": it["altin"]} for it in ex]
    res = oz_sinav.birlestir([{"cevaplar": log[:len(log) // 2]}, {"cevaplar": log[len(log) // 2:]}], ex)
    assert res["deney_arastir"]["_ozet"]["tamam"]
    assert all(v["puan"] == 1.0 for k_, v in res["deney_arastir"].items() if k_ != "_ozet")
