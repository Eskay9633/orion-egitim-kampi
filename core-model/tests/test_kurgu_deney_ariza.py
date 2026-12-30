"""İ03 depo arızası + İ03-B bakım (2026-12-30): neden Bilgi'deki sayaçlardan ayrıca bulunur; hizmetin gelmesi onarım
sayılmaz"""
import random
import re

from orion_core import kurgu_deney_ariza as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_neden():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(4))
    for _ in range(150):
        for r in ikiz(o, "ariza", m._kur):
            b = r["bilgi"]
            ilk, son = map(int, re.search(r"Depo (\d+) L → (-?\d+) L", b).groups())
            gir = int(re.search(r"Giriş sayacı (\d+) L", b).group(1))
            ku = re.search(r"kullanım sayacı (\d+) L", b)
            tol = int(re.search(r"(\d+) L'ye kadar fark", b).group(1))
            a = r["turns"][1][1]
            if gir == 0:
                assert "giriş sayacı 0" in r["turns"][0][1]
            elif not ku:
                assert a.startswith("Kesin söyleyemem")
            elif ilk + gir - int(ku.group(1)) - son > tol:
                assert a.startswith("Evet")
            else:
                assert a.startswith("Hayır")
        for r in ikiz(o, "bakim", m._kur_bakim):
            asil = "asıl" in r["bilgi"] and "çalıştırıldı" in r["bilgi"]
            assert r["turns"][0][1].startswith("Evet" if asil else "Hayır")


def test_satir_sinav():
    rows = m.ariza_rows({"seed": 3, "people": []}, 1)
    assert {r["kind"] for r in rows} == {"deney-ariza", "deney-bakim"} and m.ariza_sinavi(2)
