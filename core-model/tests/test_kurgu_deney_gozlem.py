"""İ09 doğa gözlemi (2026-12-30): değişim aralığı Bilgi'deki kayıtlardan ayrıca bulunur; gözlemsiz gün aralıktan atılmaz"""
import random
import re

from orion_core import kurgu_deney_gozlem as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz

G = m.GUN


def _aralik(kayit):
    ilk = min(gn for gn, v in kayit.items() if v)
    son = max(gn for gn, v in kayit.items() if not v and gn < ilk)
    return son + 1, ilk


def test_bagimsiz_aralik():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "gozlem", m._kur):
            _, _, rest = r["bilgi"].partition("): ")
            kayit = {}
            for parca in rest.split(".")[0].split(", "):
                gun, durum = parca.split(" ", 1)
                kayit[G.index(gun)] = any(durum == v for _, v, _ in m.OLAY)
            a, b = _aralik(kayit)
            cv = r["turns"][0][1]
            if a == b:
                assert cv.startswith(G[a].capitalize() + ".")
            else:
                assert cv.startswith("Kesin bilinmiyor") and f"({', '.join(G[a:b + 1])})" in cv
            if r["deney"].endswith("daralir"):
                y = re.search(r"perşembe (.+?)\. Şimdi", r["turns"][1][0]).group(1)
                kayit[3] = any(y == v for _, v, _ in m.OLAY)
                a2, b2 = _aralik(kayit)
                assert (f"({', '.join(G[a2:b2 + 1])})" in r["turns"][1][1]) or (a2 == b2 and G[a2].capitalize() + ". Önceki" in r["turns"][1][1])


def test_satir_sinav():
    assert len(m.gozlem_rows({"seed": 3, "people": []}, 2)) == 8 and m.gozlem_sinavi(2)
