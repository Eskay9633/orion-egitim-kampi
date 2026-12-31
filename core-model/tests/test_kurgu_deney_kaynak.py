"""D01 eşzamanlı kaynak: Bilgi'deki plan bağımsız yeniden çakıştırılır (usta, alet, gün sonu); dört kol tek ikiz grubunda."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_kaynak import _kur, kaynak_rows, kaynak_sinavi


def _dk(s):
    return int(s[:2]) * 60 + int(s[3:])


def _bagimsiz(b):
    ustalar = dict(re.findall(r"(\w+) \((marangoz|boya)\)", b))
    isler = [(ad, u, al, _dk(x), _dk(y)) for ad, u, al, x, y in
             re.findall(r"([a-zçğıöşü ]+): (\w+), ([a-zçğıöşü ]+), (\d\d\.\d\d)–(\d\d\.\d\d)", b.split("Plan: ")[1])]
    (a1, u1, al1, s1, e1), (a2, u2, al2, s2, e2) = isler
    ortus = s1 < e2 and s2 < e1
    if not ortus or (u1 != u2 and al1 != al2):
        return "uygun", max(e1, e2)
    if u1 == u2 and al1 != al2:
        bos = [u for u, k in ustalar.items() if k == ustalar[u1] and u != u1]
        return "usta", bos[0]
    return ("alet", e1) if e1 + (e2 - s2) <= 18 * 60 else ("sigmaz", e1)


def test_bagimsiz_cakistirma():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    gorulen = set()
    for _ in range(200):
        rs = ikiz(o, "kaynak", _kur)
        assert len(rs) == 4
        for r in rs:
            (q, a), = r["turns"]
            tur, x = _bagimsiz(r["bilgi"])
            gorulen.add(tur)
            if tur == "uygun":
                assert a.startswith("Evet") and x and f"{x // 60:02d}.{x % 60:02d}" in a
            elif tur == "usta":
                assert "yürümez" in a and x in a
            elif tur == "alet":
                assert "yürümez" in a and f"{x // 60:02d}.{x % 60:02d}" in a
            else:
                assert a.startswith("Bugün olmaz") and f"{x // 60:02d}.{x % 60:02d}" in a
    assert gorulen == {"uygun", "usta", "alet", "sigmaz"}


def test_satir_ve_sinav():
    rows = kaynak_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert kaynak_sinavi()
