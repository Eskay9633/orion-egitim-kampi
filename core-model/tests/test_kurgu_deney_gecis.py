"""K05 her adımda kural: Bilgi'deki defter bağımsız yeniden yürütülür; ilk bozan adım en kısa tanıktır (önceki önek geçerli),
iki farklı geçerli sıra ikisi de kabul, son bakiye üç dalda aynı."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_gecis import _kur, gecis_rows, gecis_sinavi


def _dk(s):
    return int(s[:2]) * 60 + int(s[3:])


def _yurut(b):
    bas = int(re.search(r"gün başı (\d+) TL", b).group(1))
    m = re.search(r"çekimi yalnız (\w+) ve (\w+) yapar, \w+'\w+ yetkisi (\d\d\.\d\d)", b)
    yetki = {m.group(1): 24 * 60, m.group(2): _dk(m.group(3))}
    adimlar = re.findall(r"(\d+)\) (\d\d\.\d\d) (\w+) ([+−])(\d+)", b)
    bak, ilk = bas, None
    for i, t, kim, isaret, tutar in adimlar:
        if isaret == "−":
            if kim not in yetki or _dk(t) >= yetki[kim]:
                ilk = ilk or (int(i), "yetki")
            bak -= int(tutar)
            if bak < 0:
                ilk = ilk or (int(i), "eksi")
        else:
            bak += int(tutar)
    return ilk, bak, len(adimlar)


def test_bagimsiz_yurutme_ve_en_kisa_tanik():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(4))
    turler = set()
    for _ in range(200):
        rs = ikiz(o, "gecis", _kur)
        assert len(rs) == 3
        sonlar = set()
        for r in rs:
            (q, a), = r["turns"]
            ilk, son, n = _yurut(r["bilgi"])
            sonlar.add(son)
            assert 4 <= n <= 6 and f"bakiyesi {son} TL" in a
            if r["deney"].endswith("gecersiz"):
                assert ilk and a.startswith("Hayır") and f"İlk bozulma {ilk[0]}. adımda" in a
                turler.add(ilk[1])
            else:
                assert ilk is None and a.startswith("Evet")
        assert len(sonlar) == 1  # aynı işlemler, aynı son: yalnız yol farklı
        assert rs[0]["bilgi"] != rs[1]["bilgi"]  # iki ayrı meşru yol
    assert turler == {"eksi", "yetki"}


def test_satir_ve_sinav():
    rows = gecis_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 3 and r["kind"] == "deney-gecis" for r in rows)
    assert gecis_sinavi()
