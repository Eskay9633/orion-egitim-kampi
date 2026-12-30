"""İ13 dolaylı erişim (2026-12-30): yetki Bilgi'deki yollardan ayrıca hesaplanır; paylaşma hiçbir yolla gelmez;
doğrudan izin kaldırmak erişimi bitirmek ya da dosyayı silmek değildir"""
import random
import re

from orion_core import kurgu_deney_erisim as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def _yetki(b, x):
    bugun = int(re.search(r"Bugün (\d+) Mart", b).group(1))
    yol = []
    kl = re.search(r"Ekip klasörü üyeleri: (.*?)\.", b).group(1)
    yol += [r for a, r in re.findall(r"(\w+) \((\w+)\)", kl) if a == x]
    for uye, r in re.findall(r"grubu \((.*?)\) klasörde (\w+)", b):
        if x in uye.split(", "):
            yol.append(r)
    for k, r, son in re.findall(r"(\w+) için (\w+) bağlantısı, son gün (\d+) Mart", b):
        if k == x and int(son) >= bugun:
            yol.append(r)
    return "düzenleme" if "düzenleme" in yol else ("okuma" if yol else "yok")


def test_bagimsiz_yetki():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(9))
    for _ in range(150):
        for r in ikiz(o, "erisim", m._kur):
            x = re.search(r"Bugün \d+ Mart\. (\w+)'", r["bilgi"]).group(1)
            y = _yetki(r["bilgi"], x)
            t = r["turns"]
            assert t[0][1].startswith("Evet" if y == "yok" else "Hayır")
            assert t[1][1].startswith("Evet" if y == "düzenleme" else "Hayır")
            assert t[2][1].startswith("Hayır") and "yalnız sahip" in t[2][1]
            if y == "yok":
                assert "silinmedi" in t[0][1]


def test_satir_sinav():
    assert len(m.erisim_rows({"seed": 3, "people": []}, 2)) == 8 and m.erisim_sinavi(2)
