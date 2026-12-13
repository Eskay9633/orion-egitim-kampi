"""Hayat paketi 1: beş köy (kurgu_koy.py)"""
import re
from collections import Counter

from orion_core import kopru
from orion_core.dialogs import clean_pair
from orion_core.kurgu_koy import MAKERS, koy_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import item_of

D = {"seed": 1000777, "towns": [{"name": "Şafak"}, {"name": "Akyamaç"}, {"name": "Dereboyu"}]}
ROWS = [r for s in range(1000700, 1000706) for r in koy_rows({**D, "seed": s})]


def _n(x: str) -> int:
    return int(x.replace(".", ""))


def test_her_tur_var_temiz_ve_kendi_tohumu():
    c = Counter(r["kind"] for r in ROWS)
    assert len(c) == len(MAKERS) and min(c.values()) >= 20
    for r in ROWS:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi" and r["bilgi"]
        assert all(clean_pair(q, a) is not None for q, a in r["turns"])
        assert " bir " in r["bilgi"] and "köyü" in r["bilgi"]
    assert koy_rows(D) == koy_rows(D)
    assert koy_rows({"seed": 1}) == []  # ilçesi olmayan kayıt


def test_hesaplar_dogru():
    for r in ROWS:
        a = r["turns"][0][1]
        if r["kind"] == "koy-chloe-hasat":
            m = re.search(r"ürün (\d+) × (\d+) = ([\d.]+) kilo.*gelir [\d.]+ × (\d+) = ([\d.]+) kese.* − ([\d.]+) = ([\d.]+) kese", a)
            don, ver, kg, f, gel, gid, net = m.groups()
            assert int(don) * int(ver) == _n(kg) and _n(kg) * int(f) == _n(gel) and _n(gel) - _n(gid) == _n(net)
        elif r["kind"] == "koy-chloe-balik":
            m = re.search(r"(\d+) gün; denize çıkılan gün \1 − (\d+) = (\d+)", a)
            assert int(m.group(1)) - int(m.group(2)) == int(m.group(3))
        elif r["kind"] == "koy-mike-imece":
            m = re.search(r"(\d+) ÷ (\d+)", a)
            gun = int(re.findall(r"(\d+) gün", a)[-1])
            assert gun == -(-int(m.group(1)) // int(m.group(2)))
        elif r["kind"] == "koy-emma-minibus":
            m = re.search(r"(\d\d):(\d\d) \+ (\d+) dk = (\d\d):(\d\d) ilçede; randevu (\d\d):(\d\d)", a)
            h, mi, yol, vh, vm, rh, rm = map(int, m.groups())
            assert h * 60 + mi + yol == vh * 60 + vm < rh * 60 + rm


def test_ilac_is_satiri_gecerli_komut():
    rows = [r for r in ROWS if r["kind"] == "koy-emma-is"]
    assert rows
    for r in rows:
        c = kopru.cagri(r["turns"][0][1])
        assert c[0] == "reminder.set" and c[1]["repeat"] == "daily" and re.fullmatch(r"d\+0@\d\d:\d\d", c[1]["at"])
        assert c[1]["at"][-5:] in r["turns"][0][0]


def test_turkce_ekler():
    txt = " ".join(r["bilgi"] + " " + " ".join(x for t in r["turns"] for x in t) for r in ROWS)
    for w in re.findall(r"(\w+)'n[iıuü]n\b", txt):  # "'nin/'nın" yalnız ünlüyle biten adlardan sonra
        assert w[-1] in "aeıioöuü", w
    for bad in ("kglık", "kilolık", "'de randevu", "30'de"):
        assert bad not in txt


def test_sinava_girer_ve_ajana_baglanir():
    items = [i for i in (item_of(r) for r in ROWS) if i]
    alanlar = Counter(i["alan"] for i in items)
    for a in ("koy-chloe", "koy-emma", "koy-jack", "koy-mike", "koy-sophia"):
        assert alanlar[a] > 0 and a in ALAN_AJAN
    yok = [i for i in items if i["tur"] == "koy-sophia-yok"]
    assert yok and all(i["biri"] for i in yok)
