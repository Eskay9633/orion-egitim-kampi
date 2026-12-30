"""İ15 bekleyen ödeme (2026-12-30): Bilgi'deki defter satırları ayrıca yürütülür; çift gider, gelmemiş iade,
kesinleşmemiş ücret bakiyeye girmez"""
import random
import re

from orion_core import kurgu_deney_odeme as m
from orion_core.kurgu_deney import Ortam

D = {"seed": 9, "towns": [{"name": "Çamlıca"}], "people": [{"name": n} for n in ("Selim Kaya", "Ayşe Demir")]}


def _kullanilabilir(b):
    bak = int(re.search(r"Sabah bakiye (\d+) TL", b).group(1))
    ayr = gid = 0
    for t, tur in re.findall(r"(\d+) TL (geçici ayrıldı|kesinleşti|serbest bırakıldı|iade bekleniyor)", b):
        t = int(t)
        if tur == "geçici ayrıldı":
            ayr += t
        elif tur == "kesinleşti":
            ayr, gid = ayr - t, gid + t
        elif tur == "serbest bırakıldı":
            ayr -= t
        # iade bekleniyor: gelmedi, hiçbir şey değişmez
    assert ayr >= 0
    return bak - gid - ayr


def test_son_bakiye_defterden_ayrica():
    o = Ortam(D, False, random.Random(2))
    gor = set()
    for _ in range(150):
        for r in m.odeme_ikiz(o):
            k = r["deney"].split("/")[1]
            gor.add(k)
            son = r["turns"][-1][1]
            beklenen = _kullanilabilir(r["bilgi"])
            m_ = re.search(r"= (\d+) TL", son) or re.search(r"(\d+) TL", son)
            assert int(m_.group(1)) == beklenen, (k, son, beklenen)
            if k in ("bekleyen", "iade_bekliyor"):
                assert "gösteremem" in son or "katmıyorum" in son
    assert gor == set(m.KOSUL)


def test_ikiz_ve_sinav():
    rows = m.odeme_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert m.odeme_sinavi(2)
