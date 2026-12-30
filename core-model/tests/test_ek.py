"""Türkçe ek yardımcısı (2026-12-29 denetimi: "13'da", "Ağustos'da", "ayın 6'sinde" gibi ekler sette vardı)."""
import random

from orion_core import kurgu_buyuk
from orion_core.ek import denetle, ek, onar, onar_satir


def test_ek_okunusa_uyar():
    assert [ek(8, "DA"), ek(13, "DA"), ek(6, "DA"), ek(40, "DAn")] == ["8'de", "13'te", "6'da", "40'tan"]
    assert [ek(4, "(y)I"), ek(6, "(y)I"), ek(36, "(y)A"), ek(10, "(y)A")] == ["4'ü", "6'yı", "36'ya", "10'a"]
    assert [ek(6, "(s)InDA"), ek(9, "(s)InDA"), ek(24, "(s)InDA")] == ["6'sında", "9'unda", "24'ünde"]
    assert [ek("Ağustos", "DA"), ek("Ekim", "DA"), ek("Eylül", "DA"), ek("Aralık", "DA")] == \
        ["Ağustos'ta", "Ekim'de", "Eylül'de", "Aralık'ta"]
    assert [ek("06:21", "DA"), ek("09:15", "DA"), ek("10:00", "DA"), ek("%10", "(s)I")] == \
        ["06:21'de", "09:15'te", "10:00'da", "%10'u"]
    # "14.00" noktalı saattir (on dört → te); binlik ayraç hep üç hanedir (15.000 → bin → den)
    assert [ek("14.00", "DA"), ek("11.00", "DAki"), ek("14.30", "DA"), ek("15.000", "DAn")] == \
        ["14.00'te", "11.00'deki", "14.30'da", "15.000'den"]
    assert [ek("1.000", "(y)A"), ek(300, "(y)A"), ek("2.000.000", "DA")] == ["1.000'e", "300'e", "2.000.000'da"]


def test_denetle_dogruya_dokunmaz_yanlisi_bulur():
    dogru = "8'de 13'te 30'u 40'ı 3'ü 2.500'e 21:00'de 16:00'yı %20'si Mart'ta ayın 6'sında 13'teki"
    assert denetle(dogru) == []
    assert onar(dogru) == dogru
    yanlis = "akşam 11'da, ayın 6'sinde, ayın 4'i, 9'inde, 36'e, 21:00'daki, %20'i, 186'e, Ağustos'da, 06:21'da, 8'nın"
    assert len(denetle(yanlis)) == 11
    o = onar(yanlis)
    assert denetle(o) == []
    for x in ("11'de", "ayın 6'sında", "ayın 4'ü", "9'unda", "36'ya", "21:00'deki", "%20'si", "186'ya", "Ağustos'ta",
              "06:21'de", "8'in"):
        assert x in o, x


def test_onar_satir_kimlige_dokunmaz():
    r = {"kind": "x-13'da", "ikiz_id": "sayi:13'da", "bilgi": "Toplantı 13'da.", "turns": [["Kaçta?", "13'da."]],
         "isaret": ["13'da"]}
    onar_satir(r)
    assert r["kind"] == "x-13'da" and r["ikiz_id"] == "sayi:13'da"
    assert r["bilgi"] == "Toplantı 13'te." and r["turns"] == [["Kaçta?", "13'te."]] and r["isaret"] == ["13'te"]


def test_para_ustu_eksi_olmaz():
    g = random.Random(5)
    for _ in range(3000):
        q, a = kurgu_buyuk.q_hesap(g)
        assert "= -" not in a and "−" in a
