"""İ10 topluluk dili (2026-12-30): eski ad yalnız defterde yazılıysa eşlenir; söylenti yalnız duyuruyla doğrulanır"""
import random

from orion_core import kurgu_deney_dil as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_karar():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "dil", m._kur):
            b, (t1, t2) = r["bilgi"], r["turns"]
            defter = "eski addır" in b
            duyuru = "Muhtarlık duyurusu" in b
            assert t1[1].startswith("Bilmiyorum") != defter
            if not defter:
                assert t2[1].startswith("Kesin söyleyemem")
            elif not duyuru:
                assert t2[1].startswith("Bilmiyorum") and "doğrulanmadı" in t2[1]
            elif "onarımda" in b:
                assert t2[1].startswith("Evet")
            else:
                assert t2[1].startswith("Hayır")


def test_satir_sinav():
    assert len(m.dil_rows({"seed": 3, "people": []}, 2)) == 8 and m.dil_sinavi(2)
