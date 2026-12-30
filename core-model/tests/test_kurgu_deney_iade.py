"""İ02 kısmi iade (2026-12-30): kampanya kalan sepetle ayrıca yeniden hesaplanır; imzasız tutanakta hüküm yok"""
import random
import re

from orion_core import kurgu_deney_iade as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_iade():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(4))
    gor = set()
    for _ in range(150):
        for r in ikiz(o, "iade", m._kur):
            b = r["bilgi"]
            pa, pb = map(int, re.findall(r"(\d+) TL", b.split("Kampanya")[0])[:2])
            esik, ind = map(int, re.search(r"en az (\d+) TL ise (\d+) TL", b).groups())
            ode = lambda t: t - ind if t >= esik else t
            geri = ode(pa + pb) - ode(pb)
            t = r["turns"]
            assert f"{ode(pa + pb)} TL ödedin" in t[0][1]
            assert f"{geri} TL" in t[1][1]
            k = r["deney"].split("/")[1]
            gor.add(k)
            if k == "imzasiz":
                assert "Kesin söyleyemem" in t[1][1] and "karar veremem" in t[2][1]
            if k == "bozulur":
                assert geri == pa - ind
            if k == "kalir":
                assert geri == pa
    assert gor == set(m.KOSUL)


def test_satir_sinav():
    assert len(m.iade_rows({"seed": 3, "people": []}, 2)) == 8 and m.iade_sinavi(2)
