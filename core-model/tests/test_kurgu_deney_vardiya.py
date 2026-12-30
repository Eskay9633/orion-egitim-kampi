"""İ07 vardiya (2026-12-30): her parça Bilgi'deki boş ve yetkili kişiden ayrıca atanır; yetkisize iş verilmez"""
import random
import re

from orion_core import kurgu_deney_vardiya as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_atama():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "vardiya", m._kur):
            kisi = re.findall(r"(\w+): (boş|izinli), yetkisi ([\w, ]+?)(?:;|\.$)", r["bilgi"])
            bos = set()
            for _, d, y in kisi:
                if d == "boş":
                    bos |= set(y.split(", "))
            tam = {"aşı", "dolap", "kayıt"} <= bos
            a = r["turns"][0][1]
            assert a.startswith("Evet") if tam else a.startswith("Tamamı değil")
            if not tam:
                assert "veremem" in r["turns"][1][1]


def test_satir_sinav():
    assert len(m.vardiya_rows({"seed": 3, "people": []}, 2)) == 8 and m.vardiya_sinavi(2)
