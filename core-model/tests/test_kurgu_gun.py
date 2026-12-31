"""Bağlı gün konuşmaları (kurgu_gun.py): her cevap Bilgi'den; yarın ve listede olmayan ürün uydurulmaz."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu_gun import gun_row, gun_rows

D = {"towns": [{"name": "Şafak", "center": True, "km": 0, "minutes": 0, "departures": ["06:00"]},
               {"name": "Kocabaş", "center": False, "km": 18, "minutes": 24, "departures": ["06:30", "08:30", "12:30", "21:30"]}],
     "log": [{"type": "pazar", "day": 1, "item": "elma", "unit": "kg", "prices": [{"town": "Şafak", "price": 30}]},
             {"type": "hava", "day": 3, "towns": [{"town": "Kocabaş", "min": -2, "max": 7, "sky": "karlı"},
                                                  {"town": "Şafak", "min": 10, "max": 20, "sky": "güneşli"}]}]}


def _r(town, age=40, day=3):
    return {"type": "yasam", "sys": "hesap", "day": day, "wd": 2, "town": town, "who": {"name": "A B", "age": age, "job": "x"}, "v": {}}


def test_bus_weather_market_chain():
    for s in range(40):
        r = gun_row(D, _r("Kocabaş"), random.Random(s))
        assert r["kind"] == "gun-gidis" and len(r["bilgi"]) <= 313
        assert "ilk 06:30, son 21:30" in r["bilgi"] and "yol 24 dk" in r["bilgi"] and "karlı" in r["bilgi"] and "elma 30 TL/kg" in r["bilgi"]
        t = dict(r["turns"])
        a = " ".join(t.values())
        assert "şemsiyeni al" in a  # karlı → şemsiye
        m = re.search(r"(\d+) çarpı 30, toplam (\d+) TL", a)
        assert m and int(m.group(1)) * 30 == int(m.group(2))
        v = re.search(r"(\d\d:\d\d)'?\w* binersen yolculuk 24 dakika sürer; böylece (\d\d):(\d\d)", a) \
            or re.search(r"(\d\d:\d\d) \+ 24 dakika = (\d\d):(\d\d)", a)
        if v:
            h, mm = map(int, v.group(1).split(":"))
            assert (h * 60 + mm + 24) == int(v.group(2)) * 60 + int(v.group(3))
        else:
            assert "otobüsle yetişemezsin" in a
        for q, ans in r["turns"]:
            if "Yarın" in q or "yarın" in q:
                assert "bilmiyorum" in ans
            if "kaç lira" in q or "ne kadar?" in q and "elma" not in q:
                assert "uydurmayayım" in ans and "TL" not in ans.split(";")[1]
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_center_resident_and_sunny():
    for s in range(30):
        r = gun_row(D, _r("Şafak"), random.Random(s))
        assert r["kind"] == "gun-merkez" and "Kocabaş" in r["turns"][0][0]
        assert any("gerek yok" in a for _, a in r["turns"])


def _dk(x):
    h, m = x.split(":")
    return int(h) * 60 + int(m)


def test_yetisme_en_gec_sefer_ve_donus_belirsizligi():
    """K01/E03: en geç sefer bağımsız hesapla; işin süresi kararı değiştirmiyorsa soru yok, değiştiriyorsa iki dal"""
    goruldu = set()
    for s in range(300):
        r = gun_row(D, _r("Kocabaş"), random.Random(s))
        deps = ["06:30", "08:30", "12:30", "21:30"]
        for q, a in r["turns"]:
            m = re.search(r"(\d\d:\d\d)'\w+ (?:merkezde|Kocabaş'ta) (?:işim var|olmam lazım)", q)
            if m:
                need = _dk(m.group(1))
                ok = [d for d in deps if _dk(d) + 24 <= need]
                if ok:
                    assert a.startswith(f"En geç {ok[-1]}") and f"{ok[-1]} + 24 dakika" in a
                    goruldu.add("yetis")
                else:
                    assert "yetişemezsin" in a
            m = re.search(r"Akşam (\d\d:\d\d)'\w+ bir toplantım var, (\d+) ile (\d+) dakika", q)
            if m:
                bas, a1, a2 = _dk(m.group(1)), int(m.group(2)), int(m.group(3))
                if bas + a2 <= _dk("21:30"):
                    assert a.startswith("Yetişirsin") and "değiştirmiyor" in a
                    goruldu.add("evet")
                elif bas + a1 > _dk("21:30"):
                    assert a.startswith("Yetişemezsin")
                    goruldu.add("hayir")
                else:
                    assert a.startswith("Kesin söyleyemem") and "21:30" in a
                    goruldu.add("belirsiz")
    assert goruldu == {"yetis", "evet", "hayir", "belirsiz"}


def test_missing_data_no_row():
    assert gun_row(D, _r("Kocabaş", day=9), random.Random(1)) is None  # o gün hava yok
    assert gun_rows({**D, "yasam": [_r("Kocabaş")] * 50}, random.Random(1), p=1.0)
