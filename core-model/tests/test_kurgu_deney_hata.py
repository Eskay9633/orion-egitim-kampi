"""Hedefi olan ve hata yapan kasabalılar (2026-12-28, sahibin onayı): Orion yanlış kararı fark eder, hatanın adımını ve
nedenini söyler, doğru günü verir; doğru kararda hata uydurmaz."""
import random
import re
from collections import Counter

from orion_core import kurgu_deney_hata as H
from orion_core import kurgu_deney_saglik as S
from orion_core.kurgu_deney import Ortam
from orion_core.sinav_salonu import score


def test_yanlis_karar_motorla_yanlis_dogru_karar_motorla_dogru():
    o = Ortam(None, False, random.Random(5))
    ks = [x["_k"] for _ in range(200) for x in H.hata_cift(o)]
    sayi = Counter(k["tur"] for k in ks)
    assert set(H.HATA) <= set(sayi) and sayi["dogru"] * 2 == len(ks)  # her hata türü var; ikizlerin yarısı doğru karar
    for k in ks:
        q, a = k["turns"][0]
        assert "None" not in a and "{" not in a
        if k["tur"] == "dogru":
            assert a.startswith("Karar: tutuyor.") and "Hata:" not in a
        else:
            assert a.startswith("Karar: tutmuyor. " + H.HATA[k["tur"]])
            assert sum(h in a for h in H.HATA.values()) == 1  # tek hata, uydurma ikincisi yok
        assert ("Hedef: yetişiyor" in a) != ("Hedef: yetişmiyor" in a)


def test_hata_nedeni_gercek_olgudan():
    """Kasabalının seçtiği gün motorda gerçekten uygun değil; doğru hesapta o gün 'dolu' ya da 'yetmiyor' yazar"""
    o = Ortam(None, False, random.Random(9))
    for _ in range(120):
        for r in H.hata_cift(o):
            k = r["_k"]
            if k["tur"] == "dogru":
                continue
            a = k["turns"][0][1]
            gun = k["isaret"][2].split("Sonuç: ")[1].split(". gün")[0]
            hesap = a.split("gün gün: ", 1)[1]
            satir = re.search(rf"(?:^| ){gun}\. gün: ([^.]*(?:\.\d[^.]*)*)", hesap).group(1)
            assert ("dolu" if k["hedef"] == "klinik" else "yetmiyor") in satir, (satir, a)


def test_sinav_ayrik_ve_puanlayici_kandirilmaz():
    ex = [i for s in (7, 8) for i in H.hata_sinavi(16, s)]
    assert len(ex) >= 60 and all(score(i, i["altin"]) == 1 for i in ex)
    assert all(tuple(i["deney"].split("/")[1:]) in S.AYRIK for i in ex)
    egitim = {r["bilgi"].split(".")[0] for r in H.hata_rows({"seed": 3})}
    assert not egitim & {i["bilgi"].split(".")[0] for i in ex}
    for i in ex:
        a = i["altin"]
        ters = a.replace("Karar: tutmuyor.", "XX").replace("Karar: tutuyor.", "Karar: tutmuyor.").replace("XX", "Karar: tutuyor.")
        assert score(i, ters) < 1
        if i["hata"] != "dogru":  # yanlış hatayı söyleyen tam almaz
            baska = next(h for t, h in H.HATA.items() if t != i["hata"])
            assert score(i, a.replace(H.HATA[i["hata"]], baska)) < 1
        else:  # doğru karara hata uyduran tam almaz
            assert score(i, a + " " + H.HATA["yol"]) < 1


def test_ilce_satirlari():
    from orion_core import kurgu_deney
    rows = H.hata_rows({"seed": 11})
    assert len(rows) >= 16 and all(r["kind"] == "deney-hata" and r["training_allowed"] for r in rows)
    assert "kurgu_deney_hata" in open(kurgu_deney.__file__).read()
