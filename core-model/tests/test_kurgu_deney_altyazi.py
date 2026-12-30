"""İ16 altyazı (2026-12-30): sahne başlangıçları Bilgi'den ayrıca hesaplanır; kırpılan parçaya düşen zorunlu altyazı
taşınır; bilgi değişince yalnız o altyazı değişir"""
import random
import re

from orion_core import kurgu_deney_altyazi as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def test_bagimsiz_zaman():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "altyazi", m._kur):
            b, t = r["bilgi"], r["turns"]
            sure = [int(x) for x in re.findall(r"Sahne \d (\d+) sn", b)]
            kis = re.search(r"sahne 1'i (\d+) saniye kısalt", b)
            k = int(kis.group(1)) if kis else 0
            s1 = sure[0] - k
            if "Yeni bilgi" in b:
                assert t[0][1].startswith("Yalnız sahne 2")
                continue
            assert f"{s1 + sure[1]}. saniyede" in t[0][1] and f"{sum(sure) - k} saniye" in t[0][1]
            if k:
                sn = int(re.search(r"“Giriş ücretsiz” sahne 1, (\d+)\. saniye", b).group(1))
                assert t[1][1].startswith("Yerinde kalır") == (sn < s1)


def test_satir_sinav():
    assert len(m.altyazi_rows({"seed": 3, "people": []}, 2)) == 8 and m.altyazi_sinavi(2)
