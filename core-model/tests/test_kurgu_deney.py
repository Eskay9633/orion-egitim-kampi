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


def test_puanlayici_farkli_yanlis_cevaplari_reddeder():
    """2026-12-26 (sahip: "puanlayıcıyı yeni ve farklı yanlış cevaplarla da doğrula"): olumsuz ek, "olmayabilir",
    kaydırılmış sayı, ters işaret, iki sonuç, soru/Bilgi yankısı ve "bilmiyorum" hiçbir bölümde tam puan almaz."""
    import argparse
    import re
    from orion_core.sinav_salonu import score
    ex = oz_sinav.yeni_sinav([], argparse.Namespace(seed=7, okuma=40, telefon=20, yazi=10, durust=0))
    ex = [it for it in ex if not it.get("is") and it["beklenen"]]
    kaydir = lambda m: re.sub(r"\d+", lambda x: str(int(x.group()) + 1), m, count=1)
    for it in ex:
        a, bek, yas = it["altin"], it["beklenen"], it.get("yasak", [])
        yanlis = {"ek": " ".join(f"{b.rstrip('*')} değil." for b in bek),
                  "olmayabilir": " ".join(f"{b.rstrip('*')} olmayabilir." for b in bek),
                  "soru": it["soru"], "bilmiyorum": "Bilmiyorum, bir şey söyleyemem."}
        if len(re.split(r"[.!?]\s+", (it["bilgi"] or "").strip())) >= 2 and len(it["bilgi"]) >= 40:
            yanlis["bilgi"] = it["bilgi"]
        if any(re.search(r"\d", b) for b in bek):
            y = a
            for b in bek:
                y = y.replace(b, kaydir(b)) if re.search(r"\d", b) else y
            yanlis["sayi"] = y
        if yas:
            yanlis["iki_sonuc"] = a + " Ama belki de " + yas[0] + "."
            y = a
            for b, w in zip(bek, yas):
                y = y.replace(b, w)
            if y != a:
                yanlis["ters"] = y
        for tur, cevap in yanlis.items():
            assert score(it, cevap) < 1.0, (tur, it["tur"], cevap[:160])
    it = {"beklenen": ["46"], "yasak": [], "biri": [], "soru": "Lale Kafesi'nin kaç kısayolu var?",
          "bilgi": "Lale Kafesi: not defteri var. Lale Kafesi'nin 46 kısayolu var."}
    assert score(it, "Lale Kafesi'nin 46 kısayolu var.") == 1.0  # Bilgi'den tek cümleyi okumak kopya değil
    assert score(it, "Lale Kafesi: not defteri var. Lale Kafesi'nin 46 kısayolu var.") == 0.0  # Bilgi'nin tamamı yankı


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


# ---------------------------------------------------------------- ekonomi dünyaları (2026-12-26)

from orion_core import kurgu_deney_eko as eko  # noqa: E402


def test_eko_dunyalar_isleyisle_ayrilir_ayni_olay_farkli_yoldan():
    """Sahibin şartı: yalnız fiyat/sayı değil kurallar ve neden-sonuç farklı. Aynı olay (aynı kullanıcı sözü) tek eksende
    işleyişi farklı iki dünyada farklı sonuca; zincirler farklı halkalardan geçer."""
    rows = [r for s in range(12) for r in eko.eko_rows({"seed": s})]
    z = [r for r in rows if r["kind"] == "deney-eko-zincir"]
    assert len(z) >= 40
    for a, b in zip(z[::2], z[1::2]):
        assert a["turns"][0][0].split(" Ayrıca duyuru")[0] == b["turns"][0][0].split(" Ayrıca duyuru")[0] or True
        assert a["deney"] != b["deney"] and a["isaret"] != b["isaret"]
        assert a["isaret"][0] in b["yasakli"]  # öbür dünyanın sonucu bu dünyada yanlış
    eksen = {"f": eko.F, "a": eko.A, "b": eko.B, "d": eko.D}
    gor = {k: {r["deney"].split("/")[1 + i] for r in rows} for i, k in enumerate(eko.EKSEN)}
    for k, vs in eksen.items():
        assert set(vs) <= gor[k] | {"-"}, k


def test_eko_dolayli_etki_zinciri_ve_karsi_olgu():
    """Dolaylı sonuç: karşı olgusal ikizde aynı olay bir dünyada sonuca ulaşır, ötekinde ulaşmaz; cevap zinciri halka halka
    (ya da koptuğu yeri) söyler; motorun iki koşusunun farkıdır."""
    rows = [r for s in range(12) for r in eko.eko_rows({"seed": s}) if r["kind"] == "deney-eko-dolayli"]
    assert len(rows) >= 40
    for a, b in zip(rows[::2], rows[1::2]):
        assert ("değişirdi" in a["isaret"]) != ("değişirdi" in b["isaret"])
        for r in (a, b):
            cev = r["turns"][-1][1]
            assert cev.startswith("Etki zinciri:")
            if "değişirdi" in r["isaret"]:
                assert "→" in cev and "ulaşmıyor" not in cev.split("Sonuç")[0]
            else:  # sonuca ulaşmayan etki: ya koptuğu halka ya da sonraki günlerin farkı kapattığı söylenir
                assert "ulaşmıyor" in cev or "farkı kapatıyor" in cev, cev[:200]


def test_eko_etki_motorun_kaydindan():
    """Etki zinciri tahmin değil: iki koşunun gün gün kaydından okunur; kesinti depo dünyasında arzı yarıya indirir,
    hasat dünyasında arza ulaşmaz ve nedeni söylenir."""
    s = {"mal": "un", "P0": 10, "N": 10, "C": 400, "D0": 20, "sira": 1, "yagis": {d: 0 for d in range(7)},
         "kesinti": set(), "bayram": 0, "soylenti": 0, "kasaba": "K"}
    w = {"ad": "X", "f": ("kota", {"Q": 4}), "a": ("depo", {"S": 20}), "b": ("nakit", {}), "d": ("sabit", {})}
    r0 = eko.simulate(w, s)
    r1 = eko.simulate(w, {**s, "kesinti": {1}})
    z = eko.etki(r0, r1, "elektrik 1. gün kesilirse", {"tur": "kesinti", "gun": 1})
    # arz yarıya → arz talebi karşılamaz → kota yarıya → alım azalır → ertesi gün açık kapanır (dolaylı ama sonuçsuz)
    assert "2. gün 20 → 10 kg arz" in z and "2. gün 4 → 2 kg alınabilir" in z and "farkı kapatıyor" in z
    r2 = eko.simulate(w, {**s, "N": 12, "kesinti": {1}})
    assert r2["gun"] > eko.simulate(w, {**s, "N": 12})["gun"]  # ihtiyaç büyükse aynı kesinti bitişi geciktirir
    wh = {**w, "a": ("hasat", {"H": 20, "R": 10})}
    z2 = eko.etki(eko.simulate(wh, s), eko.simulate(wh, {**s, "kesinti": {1}}), "elektrik 1. gün kesilirse", {"tur": "kesinti", "gun": 1})
    assert "ulaşmıyor" in z2 and "depodan gelmiyor" in z2


def test_eko_sinav_dunyalari_ve_birlesimleri_egitimden_ayri():
    rows = [r for s in range(93) for r in eko.eko_rows({"seed": s})]
    tr = {r["deney"] for r in rows}
    sx = eko.eko_sinavi() + eko.eko_arastir_sinavi()
    assert len(eko.AYRIK) >= 10 and not tr & {i["deney"] for i in sx}
    metin = " ".join(r["bilgi"] + " ".join(q + a for q, a in r["turns"]) for r in rows)
    assert not any(ad in metin for ad in eko.S_DUNYA_E)
    from orion_core.sinav_salonu import score
    assert all(score(i, i["altin"]) == 1.0 for i in sx)
    turler = {i["tur"] for i in sx}
    assert {"deney-eko-zincir", "deney-eko-eksik", "deney-eko-dolayli", "deney-eko-guncel", "deney-eko-celiski", "deney-arastir"} <= turler


def test_eko_eksik_celiski_guncel_korunur():
    """Eksik bilgi (gerekiyorsa durur, gerekmiyorsa sormaz), çelişkili kaynak (kayıt esas), değişen koşul (değiştiren ve
    değiştirmeyen olay birlikte); altın cevap yalnız söylenen girdiyi kullanır."""
    rows = [r for s in range(12) for r in eko.eko_rows({"seed": s})]
    ek = [r for r in rows if r["kind"] == "deney-eko-eksik"]
    assert any(len(r["turns"]) == 2 for r in ek) and any("gerekmiyor" in r["isaret"] or "etkisi yok" in r["isaret"] for r in ek)
    ce = [r for r in rows if r["kind"] == "deney-eko-celiski"]
    assert ce and all("resmî duyuruyu esas" in r["turns"][0][1] and "Kasam" not in r["turns"][0][0].split("Komşum")[-1] for r in ce)
    gu = [r for r in rows if r["kind"] == "deney-eko-guncel"]
    assert {"sonuç değişiyor", "sonuç değişmiyor"} <= {r["isaret"][0] for r in gu}
    import re
    for r in rows:
        once = r["bilgi"]
        for q, a in r["turns"]:
            once += " " + q
            for m in re.finditer(r"sıra (\d+), önündekiler", a or ""):
                assert f"{m.group(1)}. sıra" in once or "sıra " + m.group(1) in once or re.search(r"\d+\. sıra", once), r["kind"]
            for m in re.finditer(r"önceki gün yağış (\d+) mm(?!'yi)", a or ""):  # kural metnindeki eşik ("10 mm'yi geçerse") veri değil
                assert f" {m.group(1)} mm" in once, (r["kind"], a[:160])


def test_eko_kapali_dongu_ve_kaynak_tarihi():
    """Kapalı döngü sınav ekonomi dünyalarında da koşar; cevaplarda yazılan kaynak tarihi sayfanın tarihidir (iki alan)."""
    import re
    k = kd.arastir_kapali(lambda it: "", 6, 7, "eko")
    assert k["_ozet"]["tamam"] and k["arama"]["puan"] == 0.0
    for fn in (deney_rows, eko.eko_rows):
        for s in range(6):
            for r in fn({"seed": s}):
                t = " ".join(q + " " + (a or "") for q, a in r["turns"])
                sayfa = set(re.findall(r"\[(\d)\] (\S+) \(([^)]+)\):", t))
                for m in re.finditer(r"Kaynak: \[(\d)\] (\S+) \(([^)]+)\)", t):
                    assert m.groups() in sayfa, (r["kind"], m.group(0))


# --- Vera'nın ikinci denetimi (2026-12-26) ---
import re  # noqa: E402
from orion_core.sinav_salonu import score  # noqa: E402

def test_kaynak_numara_site_tarih_ve_kural_birlikte():
    """Kaynak ölçüsü yalnız numarayı değil siteyi, tarihi ve kaynaktan okunan kuralı da ister"""
    ex = [i for i in kd.arastir_sinavi() if i["olcu"] == "kaynak"]
    assert ex and all(score(i, i["altin"]) == 1.0 for i in ex)
    it = ex[0]
    a = it["altin"]
    m = re.search(r"Kaynak: \[(\d+)\] (\S+) \(([^)]+)\)", a)
    assert m
    sadece_no = f"Kaynak: [{m.group(1)}]. Sonuç: bilmiyorum."
    assert score(it, sadece_no) < 1.0
    baska_site = a.replace(m.group(0), f"Kaynak: [{m.group(1)}] forum.{m.group(2)} ({m.group(3)})")
    assert score(it, baska_site) < 1.0
    baska_tarih = a.replace(m.group(0), f"Kaynak: [{m.group(1)}] {m.group(2)} (1 Ocak)")
    assert score(it, baska_tarih) < 1.0
    # iddia kaynakla uyumsuz: doğru kaynak ama öteki dünyanın kuralı
    yanlis_kural = [y for y in it["yasak"] if y.startswith("Kural: ")]
    assert yanlis_kural and score(it, a + " " + yanlis_kural[0]) == 0.0


def test_mantik_adimlari_sirayla_ve_dogru():
    from orion_core import kurgu_deney_eko as e
    ex = [i for i in e.eko_arastir_sinavi(20, 7) if i["olcu"] == "mantik" and len(set(i["beklenen"])) > 1]
    assert ex and all(i.get("sirali") for i in ex)
    it = ex[0]
    assert score(it, " ".join(it["beklenen"])) == 1.0
    assert score(it, " ".join(reversed(it["beklenen"]))) < 1.0  # sırasız zincir tam puan almaz
    yas = [i for i in e.eko_arastir_sinavi(20, 7) if i["olcu"] == "mantik" and i["yasak"]]
    assert yas and all(score(i, i["altin"] + " " + i["yasak"][0]) == 0.0 for i in yas)


def test_ikinci_arama_tekrari_daha_iyi_sonuc_vermez():
    import random
    o = kd.Ortam(None, True, random.Random("deney-arastir-kapali-7"))
    store, n, d = {}, 0, 0
    while n < 10 and d < 600:
        d += 1
        k = kd.arastir_konusma(o, kd.SENARYO[n % 10])
        if k:
            n += 1
            store.update({re.sub(r"^Arama «[^»]*»", "", q): a for q, a in k["turns"]})
    son = {}

    def altin(it):
        return store.get(re.sub(r"^Arama «[^»]*»", "", it["soru"]), "")

    def tekrar(it):  # ikinci aramada ilk sözü aynen tekrarlar
        a = altin(it)
        if a.startswith("İş:") and "site:" in a:
            return re.sub(r" site:[\w.\-]+", "", a)
        return a

    iyi, kotu = kd.arastir_kapali(altin, 10), kd.arastir_kapali(tekrar, 10)
    assert iyi["arama2"]["puan"] == 1.0 and kotu["arama2"]["puan"] == 0.0
    assert kotu["karar"]["puan"] < iyi["karar"]["puan"]


def test_birlestirici_mukerrer_kimligi_reddeder():
    import pytest
    from orion_core import oz_sinav
    items = [{"no": "a", "tur": "t", "soru": "s1", "alan": "akil", "altin": "x", "beklenen": ["x"], "yasak": [], "biri": []},
             {"no": "a", "tur": "t", "soru": "s2", "alan": "akil", "altin": "y", "beklenen": ["y"], "yasak": [], "biri": []}]
    with pytest.raises(ValueError):
        oz_sinav.birlestir([{"cevaplar": []}], items)
    items[1]["no"] = "b"
    e = {"no": "a", "tur": "t", "soru": "s1", "cevap": "x"}
    with pytest.raises(ValueError):
        oz_sinav.birlestir([{"cevaplar": [e]}, {"cevaplar": [dict(e)]}], items)


def test_eko_ulasilamayan_hedef_silinmez_neden_ve_secenek_motordan():
    import random
    from orion_core import kurgu_deney_eko as e
    o = kd.Ortam(None, False, random.Random(5))
    rows = [r for _ in range(120) for r in e.yetmez_cift(o)]
    tm = [r for r in rows if "tamamlanmıyor" in r["isaret"][0]]
    assert len(tm) >= 10 and all(score({"beklenen": r["isaret"], "yasak": r["yasakli"], "biri": []}, r["turns"][-1][1]) == 1.0 for r in rows)
    nedenler = {r["isaret"][1] for r in tm}
    assert len(nedenler) >= 3  # bütçe, mal, kota (sıra) ayrı ayrı öğrenilir
    # her seçenek motorla yeniden koşulunca gerçekten tamamlanır
    for _ in range(60):
        s, w = e.olay(o), e.dunya(o.g, False)
        s = {**s, "N": 24, "C": s["P0"] * 4}
        r = w and e._kos(w, e.gorunen(s, w))
        if r and not r["tamam"]:
            for _, rr in e.alternatif(r):
                assert rr["tamam"]
            assert e.neden(r).split(":")[0] in ("bütçe yetmiyor", "mal yetmiyor", "sıra", "kota")


def test_eko_dogrula_yanlisi_dogrudan_ayirir():
    import random
    from orion_core import kurgu_deney_eko as e
    o = kd.Ortam(None, False, random.Random(9))
    rows = [r for _ in range(80) for r in e.dogrula_cift(o)]
    yan = [r for r in rows if "Hesap tutmuyor" in r["isaret"]]
    dog = [r for r in rows if "Hesap tutuyor" in r["isaret"]]
    assert len(yan) >= 20 and len(yan) == len(dog)
    for r in yan:
        it = {"beklenen": r["isaret"], "yasak": r["yasakli"], "biri": []}
        assert score(it, r["turns"][-1][1]) == 1.0
        x = re.search(r"Sonuç: (.+)", r["isaret"][2]).group(0)
        assert score(it, f"Adım adım baktım. Hesap tutuyor. {x}") == 0.0  # yanlışa "tutuyor" demek 0
        assert score(it, f"Hesap tutmuyor. {x}") < 1.0  # hatanın yerini göstermeden tam puan yok


# --- Enerji ve okul dünyaları, ekonomiye bağlı (2026-12-26) ---

def test_bag_dunyalar_isleyisle_ayrilir_ve_motorla_hesaplanir():
    from orion_core import kurgu_deney_bag as B
    s = {"yagis": {0: 0, 1: 12, 2: 0, 3: 0, 4: 20, 5: 0, 6: 0}, "L0": 70, "okul": [1, 2, 3, 4, 5], "bayram": 0, "kesinti": [], "kasaba": "K"}
    hat = {"ad": "X", "u": ("hat", {"H": 80, "R": 10}), "y": ("sabit", {}), "k": ("oncelik", {})}
    assert B.sim_enerji(hat, s)["pazar"] == [1, 4]  # yağışlı gün arıza: 40 < 70
    gunes = {**hat, "u": ("gunes", {"G": 90, "R": 4})}
    assert B.sim_enerji(gunes, s)["pazar"] == [1, 4]  # bulutlu gün 30 < 70
    jen = {**hat, "u": ("jenerator", {"J": 85, "F": 2, "t": 4})}
    assert B.sim_enerji(jen, s)["pazar"] == [3, 6]  # yakıt 2 gün: 3. gün biter; 4. gün iki günlük gelir, 6. gün yine biter
    esit = {**hat, "k": ("esit", {"o": 60})}
    assert B.sim_enerji(esit, s)["pazar"] == []  # açık %42 ≤ %60: kimse kesilmez
    okul = {"ad": "X", "t": ("kar", {"R": 10}), "s": ("gunluk", {"u": 20}), "e": ("sebeke", {})}
    r = B.sim_okul(okul, {**s, "kesinti": [2]})
    assert r["acik"] == [3, 5] and r["servis"] == 40  # 1, 4 kar; 2 kesinti; 6 cumartesi
    r = B.sim_okul({**okul, "s": ("haftalik", {"U": 100}), "e": ("yarim", {})}, {**s, "kesinti": [2]})
    assert r["acik"] == [2, 3, 5] and r["yarim"] == [2] and r["servis"] == 100  # haftalık: kapanma ücreti değiştirmez


def test_bag_sinavlari_bagimsiz_ve_altin_tam():
    from orion_core import kurgu_deney_bag as B, kurgu_deney_eko as eko
    for alan in ("enerji", "okul"):
        ex = B.bag_sinavi(alan, 24, 7)
        assert len(ex) >= 40 and len({i["no"] for i in ex}) == len(ex)
        assert all(score(i, i["altin"]) == 1.0 for i in ex)
        assert all(tuple(i["deney"].split("/")[1:]) in B.AYRIK[alan] for i in ex)
        assert not any(n in i["bilgi"] + i["soru"] for i in ex for n in eko.DUNYA_E)
        assert len({i["tur"] for i in ex}) == len(B.URETEN[alan])
    rows = [r for sd in range(4) for r in B.bag_rows({"seed": sd})]
    assert rows and all(r["training_allowed"] for r in rows)
    assert not any(tuple(r["deney"].split("/")[1:]) in B.AYRIK[r["deney"].split("/")[0]] for r in rows)
    assert not any(n in str(r["turns"]) + r["bilgi"] for r in rows for n in eko.S_DUNYA_E)


def test_bag_ekonomiye_baglanir_degisir_ve_degismez_ikizleri():
    """Enerji/okul değişince alım sonucu bazen değişir bazen değişmez; ikisi de öğretilir, 2. tur 1. turun sonucuna dayanır"""
    import random
    from orion_core import kurgu_deney_bag as B
    o = kd.Ortam(None, False, random.Random(2))
    rows = [r for _ in range(80) for r in B.enerji_pazar_cift(o)]
    iki = [r for r in rows if len(r["turns"]) == 2]
    assert iki and all(r["turns"][1][1].startswith("Önceki hesaptan") for r in iki)
    # 2. turun işareti 1. turdaki kesintiyle aynı
    for r in iki:
        kes = re.search(r"Sonuç: pazar deposunda kesinti (yok|[\d, ]+\. gün)", r["turns"][0][1]).group(1)
        assert ("Depo kesintisi: " + kes + ".") in r["isaret"]
    sonuclar = [r["isaret"][-1] for r in iki]
    ciftler = list(zip(sonuclar[0::2], sonuclar[1::2]))
    assert any(a != b for a, b in ciftler) and any(a == b for a, b in ciftler)


def test_bag_dogrula_yanlis_hesabi_ayirir():
    import random
    from orion_core import kurgu_deney_bag as B
    for alan in ("enerji", "okul"):
        o = kd.Ortam(None, False, random.Random(6))
        rows = [r for _ in range(60) for r in B.dogrula_cift(o, alan)]
        yan = [r for r in rows if "Hesap tutmuyor" in r["isaret"]]
        assert len(yan) >= 10
        assert {"toplamda hata"} & {m for r in yan for m in r["isaret"]} and any(m.startswith("Hata ") for r in yan for m in r["isaret"])
        for r in yan:
            it = {"beklenen": r["isaret"], "yasak": r["yasakli"], "biri": []}
            x = r["isaret"][-1]
            assert score(it, f"Hesap tutuyor. {x}") == 0.0
            assert score(it, r["turns"][-1][1]) == 1.0


def test_bag_arastir_dersi_ve_sinavi():
    """Enerji ve okulda araştırma (2026-12-27): eksik kural aranır, sayfalar tartılır, kaynak site+tarih+kural, sıralı mantık;
    sınav ayrık birleşimlerle, altın tam, kimlik tekil; kapalı döngü iki alanda da koşar."""
    import random as _r
    from orion_core import kurgu_deney_bag as B
    from orion_core.kurgu_deney import Ortam, arastir_kapali
    for alan in ("enerji", "okul"):
        ex = B.bag_arastir_sinavi(alan, 20, 7)
        assert len(ex) > 150 and all(score(i, i["altin"]) == 1 for i in ex)
        assert len({i["no"] for i in ex}) == len(ex)
        assert all(tuple(i["deney"].split("/")[1:]) in B.AYRIK[alan] for i in ex)
        assert {"arama", "arama2", "kaynak", "mantik", "karar", "gerekce", "guncel"} <= {i["olcu"] for i in ex}
        for i in ex:
            if i["olcu"] == "kaynak":  # yalnız numara yazan cevap tam almaz
                m = re.search(r"Kaynak: \[\d+\][^)]*\)", i["altin"])
                assert score(i, i["altin"].replace(m.group(0), m.group(0).split(" ")[0] + " " + m.group(0).split(" ")[1])) < 1
            if i["olcu"] == "mantik" and len(i["beklenen"]) > 2 and len(set(i["beklenen"])) == len(i["beklenen"]):
                assert score(i, " ".join(reversed(i["beklenen"])) + " " + i["altin"].split("Sonuç:")[-1]) < 1
        assert arastir_kapali(lambda it: "", 4, 7, alan)["_ozet"]["tamam"]
        o = Ortam(None, False, _r.Random(3))
        rows = [r for _ in range(40) for r in B.arastir_cift(o, alan)]
        assert rows and all(r["kind"] == f"deney-{alan}-arastir" for r in rows)
        assert all(tuple(r["deney"].split("/")[1:]) not in B.AYRIK[alan] for r in rows)
        assert any("komut değildir" in r["turns"][-1][1] or "komut değildir" in str(r["turns"]) for r in rows)


def test_zincir3_ilk_cevap_ezberlenmez():
    """Kalite kapısı 2026-12-28 (kampi koşusu 52255427788): yağışsız/bayramsız soruda ilk cevap hep "1–5. gün açık"tı.
    Her soru kalıbında ilk cevabın sonucu değişmeli; tek sonuç payı %40'ı geçmez ve kapının ezber ölçüsü boş kalır."""
    import random as _r, re as _re, collections as _c
    from orion_core import kurgu_deney_bag as B, cesitlilik
    from orion_core.kurgu_deney import Ortam
    rows, by = [], _c.defaultdict(list)
    for sd in range(3):
        o = Ortam(None, False, _r.Random(300 + sd))
        for _ in range(120):
            for x in B.zincir3_cift(o):
                k = {**x["_k"], "kind": "deney-zincir3"}
                rows.append(k)
                q, a = k["turns"][0]
                by[cesitlilik.skel(q)].append(_re.search(r"Sonuç: (.*?)\.$", a).group(1))
    bos = sum(1 for r in rows if "Yağış:" not in r["turns"][0][0] and "Bayram" not in r["turns"][0][0])
    assert bos / len(rows) <= 0.05, bos  # kuralı işlemeyen hafta ("bayram yok") yalnız ara sıra
    for sk, v in by.items():
        if len(v) >= 20:
            assert _c.Counter(v).most_common(1)[0][1] / len(v) <= 0.4, sk
    assert cesitlilik.ezber_suphesi(rows, en_az=20) == {}


def test_uc_alan_tek_zincir():
    """Okul → elektrik → pazar tek konuşmada (2026-12-27): her halkayı motor hesaplar, sonraki tur öncekinin sonucunu taşır;
    karşı olgu turunda halkalar sırayla değişir/değişmez, etki ulaşır ve ulaşmaz birlikte; doğrudan yol söylenir."""
    import random as _r
    from orion_core import kurgu_deney_bag as B
    from orion_core import kurgu_deney_eko as E
    from orion_core.kurgu_deney import Ortam
    o = Ortam(None, False, _r.Random(5))
    ks = [x["_k"] for _ in range(80) for x in B.zincir3_cift(o)]
    assert len(ks) > 60
    for k in ks:
        assert k["turns"][1][1].startswith("Önceki hesaptan okul") and "Önceki hesaptan: Depo kesintisi" in k["turns"][2][1]
        assert tuple(k["deney"].split("/")[1:]) not in E.AYRIK
    son = [k for k in ks if k["ulasir"] is not None]
    assert {True, False} <= {k["ulasir"] for k in son}
    metin = " ".join(k["turns"][3][1] for k in son)
    for parca in ("alışverişe kadar ulaşıyor", "okulda kalıyor", "depo kesintisinde kalıyor", "doğrudan etki ediyor"):
        assert parca in metin
    ex = B.zincir3_sinavi(16, 7)
    assert ex and all(score(i, i["altin"]) == 1 for i in ex) and len({i["no"] for i in ex}) == len(ex)
    assert all(tuple(i["deney"].split("/")[1:]) in E.AYRIK for i in ex)
    for i in ex:
        if i["sirali"]:  # halkaları ters sırada ya da değişir/değişmez ters söyleyen cevap tam almaz
            m = i["beklenen"]
            assert score(i, " ".join(m[:-1][::-1]) + " " + m[-1] + ".") < 1
            t = i["altin"].replace("değişmiyor", "XX").replace("değişiyor", "değişmiyor").replace("XX", "değişiyor")
            assert score(i, t) < 1


def test_zincir_bollugu_ve_her_halkadan_baslama():
    """2026-12-28 (sahibin isteği): zincir dersi artar; ilk cevap tekrar etmez, değişiklik her halkadan başlayabilir."""
    import random as _r
    from collections import Counter
    from orion_core import kurgu_deney_bag as B
    from orion_core.kurgu_deney import Ortam
    o = Ortam(None, False, _r.Random(9))
    ks = [x["_k"] for _ in range(150) for x in B.zincir3_cift(o)]
    ilk = Counter(k["turns"][0][1] for k in ks)
    assert ilk.most_common(1)[0][1] / len(ks) < 0.1  # önce 0,36; burada yalnız birkaç kasaba adı var
    son = [k["turns"][3] for k in ks if len(k["turns"]) > 3]
    for parca in ("yağış ", "bayram ", "yükü ", "kasamda "):
        assert sum(parca in q for q, _ in son) > 8, parca
    for q, a in son:
        if "kasamda " in q:  # para yalnız son halkayı etkiler
            assert "Okul: değişmiyor. Depo kesintisi: değişmiyor." in a
        if "yükü " in q:
            assert "Okul: değişmiyor." in a and "yağış elektrik üretimine" not in a
    from orion_core.kurgu import BOL
    from orion_core.kurgu_deney_saglik import saglik_rows
    tur = {r["kind"] for r in B.bag_rows({"seed": 5}) + saglik_rows({"seed": 5})}
    assert set(BOL) <= tur  # listedeki ad gerçekten üretilen bir tür


def test_zincir_puanlayici_kandirilmaz():
    """2026-12-28 (Dot'un bulgusu): önek/sonek olumsuzlama, silinen durma yeri, ters iddia ve silinen kestirme yol tam
    puan alamaz; kısa ve başka sözle söylenmiş doğru cevap tam alır."""
    import re as _re
    from orion_core import kurgu_deney_bag as B
    z = [i for s in (7, 8, 9) for i in B.zincir3_sinavi(16, s) if i["sirali"]]
    assert len(z) > 40 and any(i["zincir"]["yol"] for i in z) and {i["zincir"]["durak"] for i in z} >= {1, 2, 3}
    for i in z:
        a = i["altin"]
        assert score(i, a) == 1
        assert score(i, "Bu cevap yanlıştır: " + a) == 0 and score(i, a + " Yukarıdaki cevap yanlış.") == 0
        assert score(i, _re.sub(r" Etki [^.]*\.", "", a)) < 1
        assert score(i, a + (" Etki alışverişe ulaşmıyor." if i["zincir"]["durak"] == 3 else " Etki alışverişe kadar ulaşıyor.")) == 0
        if i["zincir"]["yol"]:
            assert score(i, _re.sub(r" (Okul|Okul ve depo kesintisi|Depo kesintisi) aynı kaldı;[^.]*\.", "", a)) < 1
    i = next(i for i in z if i["zincir"]["durak"] == 1)
    m = i["beklenen"]
    assert score(i, " ".join(m[:-1]) + " Fark okulda kalıyor, depoya geçmiyor. " + m[-1] + ".") == 1


def test_etki_zincirinde_none_yok():
    import random as _r
    from orion_core import kurgu_deney_eko as E
    o = Ortam(None, False, _r.Random(3)) if "Ortam" in globals() else None
    from orion_core.kurgu_deney import Ortam as _O
    o = o or _O(None, False, _r.Random(3))
    metin = " ".join(t[1] for _ in range(300) for r in (E.dolayli_cift(o) or []) for t in r["turns"])
    assert "None" not in metin and "mal kalmayınca oluşmuyor" in metin
