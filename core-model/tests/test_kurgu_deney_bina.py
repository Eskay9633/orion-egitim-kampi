"""İ08 bina içi erişim (2026-12-30): yol Bilgi'deki geçitlerden ayrıca bulunur; bitişik oda geçit değildir"""
import random
import re
from collections import deque

from orion_core import kurgu_deney_bina as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz


def _uzaklik(b):
    gec = re.findall(r"(\w+)–(\w+) (kapı|merdiven|asansör|rampa)", b)
    kap = set()
    if "asansör arızalı" in b:
        kap.add("asansör")
    if "rampa kapalı" in b:
        kap.add("rampa")
    if "sandalye" in b:
        kap.add("merdiven")
    kom = {}
    for x, y, t in gec:
        if t not in kap:
            kom.setdefault(x, set()).add(y)
            kom.setdefault(y, set()).add(x)
    hedef = gec[2][1]
    d, q = {"Giriş": 0}, deque(["Giriş"])
    while q:
        x = q.popleft()
        for y in kom.get(x, ()):
            if y not in d:
                d[y] = d[x] + 1
                q.append(y)
    return d.get(hedef)


def test_bagimsiz_yol():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(6))
    for _ in range(150):
        for r in ikiz(o, "bina", m._kur):
            u = _uzaklik(r["bilgi"])
            a = r["turns"][0][1]
            if u is None:
                assert a.startswith("Bugün ulaşamaz") and "geçit demek değil" in r["turns"][1][1]
            else:
                assert f"Toplam {u} geçit" in a


def test_satir_sinav():
    assert len(m.bina_rows({"seed": 3, "people": []}, 2)) == 8 and m.bina_sinavi(2)
