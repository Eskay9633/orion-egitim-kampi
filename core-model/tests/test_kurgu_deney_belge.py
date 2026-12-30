"""İ11 belge değişikliği + İ11-B afiş (2026-12-30): son gün gruba göre ayrıca hesaplanır; yalnız renkle verilen iptal
fotokopide kaybolur; yer değişince yalnız o satır değişir"""
import random
import re

from orion_core import kurgu_deney_belge as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_son_gun():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "belge", m._kur):
            b = r["bilgi"]
            taban = int(re.search(r"son günü (\d+) Mart", b).group(1))
            uz = int(re.search(r"için (\d+) Mart'a uzatıldı", b).group(1))
            bugun = int(re.search(r"Bugün (\d+) Mart", b).group(1))
            ogr = b.rstrip(".").endswith("öğrenci")
            sg = taban if "geri alındı" in b else (uz if ("herkes için" in b or ogr) else taban)
            assert r["turns"][0][1].startswith(f"{sg} Mart.")
            assert r["turns"][1][1].startswith("Evet" if bugun <= sg else "Hayır")
        for r in ikiz(o, "afis", m._kur_afis):
            b, t = r["bilgi"], r["turns"]
            assert t[0][1].startswith("Olur" if "İPTAL” yazılı" in b else "Olmaz")
            yy = re.search(r"Yeni haber: (\w+) (.+?) için yeni yer (.+?)\.$", b)
            if yy:
                assert f"“{yy.group(1)} {yy.group(2)}, {yy.group(3)}”" in t[1][1] and "Öbür satırlar aynı kalır" in t[1][1]


def test_satir_sinav():
    rows = m.belge_rows({"seed": 3, "people": []}, 1)
    assert {r["kind"] for r in rows} == {"deney-belge", "deney-afis"} and m.belge_sinavi(2)
