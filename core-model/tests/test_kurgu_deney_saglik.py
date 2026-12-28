"""Sağlık ve ulaşım zinciri (2026-12-28, sahibin onayı): yol kapanır → ilaç gecikir → klinik dolar."""
import random
import re
from collections import Counter

from orion_core import kurgu_deney_saglik as S
from orion_core.kurgu_deney import Ortam
from orion_core.sinav_salonu import score


def _w(y, e, k, **p):
    w = {"ad": "Deneme", "y": (y, {"R": 10, "R2": 20, "onarim": 3}), "e": (e, {"Q": 4, "X": 2}),
         "k": (k, {"C": 12, "E": 4, "V": 3})}
    for x, v in p.items():
        w[x[0]][1][x[2:]] = v
    return w


def _s(yag, S0=4, c=4, D0=10, A=1):
    return {"yagis": dict(enumerate(yag)), "S0": S0, "c": c, "D0": D0, "A": A}


def test_motor_halkalari_dogru_hesaplar():
    w, s = _w("esik", "gunluk", "sira"), _s([0, 0, 15, 0, 0, 0, 0])
    yo, il, kl = S.kos(w, s)
    assert yo["kapali"] == [2]
    # 1. gün 4+4=8 → 4 kalır; 2. gün kamyon yok 4 → 0; 3. gün +4 = 4 → 0 ... yetiyor; birikimde aynı yağış kapatmaz
    assert il["yok"] == []
    yo2, il2, _ = S.kos(_w("esik", "gunluk", "sira"), _s([0, 0, 15, 0, 0, 0, 0], S0=0))
    assert il2["yok"] == [2]
    assert S.kos_yol(_w("birikim", "gunluk", "sira"), _s([0, 12, 9, 0, 0, 0, 0]))["kapali"] == [2]  # 12 + 9 > 20
    assert S.kos_yol(_w("onarim", "gunluk", "sira"), _s([0] * 7))["kapali"] == [3]
    # haftalık kamyon 2. gün; yol kapalıysa ilk açık güne kalır
    _, il3, _ = S.kos(_w("esik", "haftalik", "sira"), _s([0, 0, 15, 15, 0, 0, 0], S0=4, c=4))
    assert il3["yok"] == [2, 3]
    # klinik: ilaç yetmeyen gün reçete taşar, sıra ertesi güne kalır; ret dünyasında kalmaz
    w4 = _w("esik", "gunluk", "sira")
    assert S.kos_klinik(w4, _s([0] * 7, D0=10, A=1), [], [1])["ilk"] == 3  # 14 ≥ 12 → 2 devir; 12 ≥ 12; 3. gün 10
    assert S.kos_klinik(_w("esik", "gunluk", "red"), _s([0] * 7, D0=10, A=1), [], [1])["ilk"] == 2
    # köy: yol kapalı gün köyden gelemeyenler açılan ilk gün gelir (ilaçtan geçmeyen yol)
    assert S.kos_klinik(_w("esik", "gunluk", "koy"), _s([0] * 7, D0=10, A=2), [1], [])["ilk"] == 3


def test_zincir_tasinir_ve_her_halkadan_baslar():
    o = Ortam(None, False, random.Random(5))
    ks = [x["_k"] for _ in range(150) for x in S.saglik_cift(o)]
    assert len(ks) > 100
    for k in ks:
        assert k["turns"][1][1].startswith("Önceki hesaptan yol") and k["turns"][2][1].startswith("Önceki hesaptan: ilaç")
        assert "None" not in str(k["turns"]) and "{" not in str(k["turns"])
        assert tuple(k["deney"].split("/")[1:]) not in S.AYRIK
    son = [k for k in ks if k["zincir"]]
    assert {0, 1, 2, 3} <= {k["zincir"]["durak"] for k in son}
    metin = " ".join(k["turns"][3][1] for k in son)
    for parca in ("kliniğe kadar ulaşıyor", "ilaçta kalıyor", "yolda kalıyor", "hiçbir halkaya", "doğrudan etki ediyor",
                  "eczanenin stoğundan", "kliniğin kapasitesine"):
        assert parca in metin, parca
    for q in ("yağış ", "kutu olsaydı", "hasta baksaydı", "gitseydim"):
        assert sum(q in k["turns"][3][0] for k in son) > 5, q
    ilk = Counter(k["turns"][0][1] for k in ks)
    assert ilk.most_common(1)[0][1] / len(ks) < 0.1
    assert sum("dolu" in k["turns"][2][1] for k in ks) / len(ks) > 0.3  # klinik halkası boş geçmez


def test_sinav_ayrik_ve_puanlayici_kandirilmaz():
    ex = [i for s in (7, 8) for i in S.saglik_sinavi(16, s)]
    assert ex and all(score(i, i["altin"]) == 1 for i in ex)
    assert all(tuple(i["deney"].split("/")[1:]) in S.AYRIK for i in ex)
    egitim = {r["bilgi"].split(".")[0] for r in S.saglik_rows({"seed": 3})}
    assert not egitim & {i["bilgi"].split(".")[0] for i in ex}  # sınav dünya adları eğitimde yok
    z = [i for i in ex if i["sirali"]]
    assert len(z) > 15 and {i["zincir"]["durak"] for i in z} >= {0, 3}
    for i in z:
        a = i["altin"]
        assert score(i, "Bu cevap yanlıştır: " + a) == 0
        assert score(i, re.sub(r" Etki [^.]*\.", "", a)) < 1
        ters = " Etki kliniğe ulaşmıyor." if i["zincir"]["durak"] == 3 else " Etki kliniğe kadar ulaşıyor."
        assert score(i, a + ters) == 0
        t = a.replace("değişmiyor", "XX").replace("değişiyor", "değişmiyor").replace("XX", "değişiyor")
        assert score(i, t) < 1
        if i["zincir"]["yol"]:
            assert score(i, re.sub(r" (Yol|İlaç|Yol ve ilaç) aynı kaldı;[^.]*\.", "", a)) < 1


def test_ilce_satirlari_derse_girer():
    from orion_core import kurgu_deney
    rows = S.saglik_rows({"seed": 11})
    assert len(rows) >= 2 * S.N_SAGLIK - 4 and all(r["kind"] == "deney-saglik" and r["training_allowed"] for r in rows)
    assert "kurgu_deney_saglik" in open(kurgu_deney.__file__).read()
