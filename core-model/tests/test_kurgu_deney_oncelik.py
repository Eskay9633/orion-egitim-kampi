"""G03 kullanıcı önceliği (2026-12-30): kesin şart önce, öncelik sonra; sıra değişmez; öncelik yoksa dayatma yok"""
import random
from itertools import permutations

from orion_core import kurgu_deney_oncelik as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import DUNYA_E, S_DUNYA_E

D = {"seed": 23, "towns": [{"name": "Çamlıca"}], "people": []}


def _kaba(sec, butce, sure_max, oncelik):
    """Bağımsız: her seçeneği tek tek tartar"""
    en, iyi = None, []
    for x in sec:
        if x["ucret"] > butce or (sure_max and x["sure"] > sure_max):
            continue
        anahtar = (x["ucret"], x["sure"]) if oncelik == "ucuz" else (x["sure"], x["ucret"])
        if en is None or anahtar < en:
            en, iyi = anahtar, [x["ad"]]
        elif anahtar == en:
            iyi.append(x["ad"])
    return sorted(iyi)


def test_karar_bagimsiz_hesapla_ve_sira_degismez():
    o = Ortam(D, False, random.Random(1))
    degisen = 0
    for _ in range(300):
        k = m.kume(o)
        assert k["k"] == (_kaba(k["sec"], k["butce"], None, "ucuz"), _kaba(k["sec"], k["butce"], k["sure_max"], "ucuz"),
                          _kaba(k["sec"], k["butce"], k["sure_max"], "hizli"))
        for p in permutations(k["sec"]):
            assert m.karar(list(p), k["butce"], k["sure_max"], "hizli") == k["k"][2]
        for ad in k["k"][1] + k["k"][2]:  # kesin şart hiç çiğnenmez
            x = next(s for s in k["sec"] if s["ad"] == ad)
            assert x["ucret"] <= k["butce"] and x["sure"] <= k["sure_max"]
        degisen += k["k"][0] != k["k"][1] != k["k"][2]
    assert degisen > 150  # öncelik çoğunlukla kararı gerçekten değiştiriyor


def test_oncelik_yoksa_dayatma_yok():
    o = Ortam(D, False, random.Random(2))
    gor = set()
    for _ in range(300):
        k = m.kume(o)
        q, a = m._karsilastir(k)
        x, y = (next(s for s in k["sec"] if s["ad"] == h) for h in q.split(" ile ")[0][-1] + q.split(" ile ")[1][0])
        ustun = (x["ucret"] <= y["ucret"] and x["sure"] <= y["sure"]) or (y["ucret"] <= x["ucret"] and y["sure"] <= x["sure"])
        gor.add(ustun)
        assert ("Kesin bir üstünlük yok" in a) == (not ustun)
    assert gor == {True, False}


def test_satirlar_ve_sinav():
    rows = m.oncelik_rows(D, 5)
    assert len(rows) == 5 and all(len(r["turns"]) == 4 and r["bilgi"].split(".")[0] in DUNYA_E for r in rows)
    ex = m.oncelik_sinavi(6)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    by = {}
    for x in ex:  # aynı küme iki sırayla: altın cevaplar aynı
        by.setdefault((x["oncelik_kume"], x["soru"]), set()).add(x["altin"])
    assert all(len(v) == 1 for v in by.values())
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-oncelik" for r in kurgu_deney.deney_rows(D))
