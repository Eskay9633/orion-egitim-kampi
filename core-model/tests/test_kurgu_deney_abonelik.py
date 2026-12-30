"""İ06 abonelik (2026-12-30): devir ay ay Bilgi'deki kuraldan ayrıca hesaplanır; dondurmanın etkisi salonun kuralına bağlı"""
import random
import re

from orion_core import kurgu_deney_abonelik as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_devir():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "abonelik", m._kur):
            b = r["bilgi"]
            hak = int(re.search(r"her ay (\d+) ders", b).group(1))
            tav = int(re.search(r"en çok (\d+) geçer", b).group(1))
            u1 = int(re.search(r"Ocak'ta (\d+) ders", b).group(1))
            d1 = min(hak - u1, tav)
            assert f"{d1} hak devretti" in r["turns"][0][1] or f"{d1} hakkın hepsi devretti" in r["turns"][0][1]
            if "Şubat dondurulmuş" in b:
                mart = hak + (d1 if "hak korunur" in b else 0)
            else:
                u2 = int(re.search(r"Şubat'ta (\d+) ders", b).group(1))
                if r["deney"].endswith("tavan"):
                    assert f"toplamı {hak + d1} ders" in r["turns"][1][1]
                    continue
                mart = hak + min(hak + d1 - u2, tav)
            assert f"{mart} ders" in r["turns"][1][1]


def test_satir_sinav():
    assert len(m.abonelik_rows({"seed": 3, "people": []}, 2)) == 8 and m.abonelik_sinavi(2)
