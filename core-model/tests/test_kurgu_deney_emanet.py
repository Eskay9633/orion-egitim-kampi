"""İ05 emanet (2026-12-30): çantaların yeri olay olay ayrıca yürütülür; numarasız teslimde kesinlik yok"""
import random
import re

from orion_core import kurgu_deney_emanet as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_yer():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(5))
    for _ in range(150):
        for r in ikiz(o, "emanet", m._kur):
            b = r["bilgi"]
            (a, n1), (bb, n2) = re.findall(r"(\w+) (?:\w+ )+?bıraktı, fiş (\d+)", b)
            elde = None
            for kim, no in re.findall(r"görevli (\w+) adlı kişiye (\d+) numarayı verdi", b):
                elde = no
            numarasiz = "numara yazılmadı" in b
            t = r["turns"]
            if numarasiz:
                assert t[0][1].startswith("Kesin bilemiyorum") and t[1][1].startswith("Bilinmiyor")
            elif elde == n1:
                assert t[0][1].startswith("Kendisinde") and n2 in t[2][1]
            else:
                assert t[0][1].startswith("Hâlâ emanet") and t[1][1].startswith(bb)


def test_satir_sinav():
    assert len(m.emanet_rows({"seed": 3, "people": []}, 2)) == 8 and m.emanet_sinavi(2)
