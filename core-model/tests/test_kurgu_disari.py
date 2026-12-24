"""Dışarı çıkmayı bilmek (kurgu_disari.py): canlı/ilçe dışı soruda uydurma yok, ilçe sorusu Bilgi'den, bulunan bilgi okunur."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu_disari import CITIES, LIVE_Q, disari_rows

D = {"towns": [{"name": "Şafak", "center": True, "km": 0, "minutes": 0, "departures": ["06:00", "06:30"]},
               {"name": "Kocabaş", "center": False, "km": 18, "minutes": 24, "departures": ["06:30", "07:30", "08:30", "21:30"]}]}
FACTS = [{"k": "otobus", "line": "Kocabaş", "closed": False}, {"k": "hava", "min": -3, "max": 6, "sky": "karlı"},
         {"k": "pazar", "item": "elma", "unit": "kg", "price": 30}]
LIVE = {q for qs in LIVE_Q.values() for q in qs}


def _rows(n=300, seed=1):
    recs = [{"type": "asistan", "sys": "tarz" if i % 2 else "ton", "day": i, "wd": 1, "town": "Kocabaş", "who": {"name": "Deniz Er"},
             "v": ({"traits": [], "known": ["kisa"] if i % 6 == 1 else [], "learn": None, "fact": FACTS[i % 3]} if i % 2 else
                   {"mood": "aceleci" if i % 4 == 0 else "neseli", "why": None, "fact": FACTS[i % 3]})} for i in range(n)]
    return disari_rows({**D, "asistan": recs}, random.Random(seed), p=1.0)


def test_all_families_and_clean():
    rows = _rows()
    kinds = {r["kind"].split("-")[1] for r in rows}
    assert kinds == {"canli", "dis", "karma", "bulunan"}
    for r in rows:
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_live_and_outside_questions_never_get_numbers():
    # Canlı ya da ilçe dışı soruya rakam uydurulmaz: cevap bakmayı önerir, Bilgi'deki ilçe sayıları da sızmaz
    for r in _rows():
        for q, a in r["turns"]:
            if q in LIVE or any(c in q for c in CITIES):
                if r["kind"] == "disari-bulunan":
                    continue
                assert "nternet" in a, a
                assert not re.search(r"\d", a), a


def test_mixed_answers_town_from_bilgi_then_hands_off():
    for r in (x for x in _rows() if x["kind"] == "disari-karma"):
        (q1, a1), (q2, a2) = r["turns"]
        assert "nternet" not in a1 and q2 in LIVE and "nternet" in a2
        nums = set(re.findall(r"\d{1,2}:\d{2}|\d+", a1))
        assert nums <= set(re.findall(r"\d{1,2}:\d{2}|\d+", r["bilgi"])), (a1, r["bilgi"])


def test_found_info_is_read_not_invented():
    for r in (x for x in _rows() if x["kind"] == "disari-bulunan"):
        web = r["bilgi"].split("İnternetten: ", 1)[1]
        a = r["turns"][0][1]
        assert a.startswith("Bulduğum bilgiye göre ") and "nternet" not in a
        assert set(re.findall(r"[\d.,-]+\d", a)) <= set(re.findall(r"[\d.,-]+\d", web)), (a, web)


def test_style_respected():
    rows = disari_rows({**D, "asistan": [{"type": "asistan", "sys": "tarz", "day": 1, "wd": 1, "town": "Kocabaş", "who": {},
                                          "v": {"traits": [], "known": ["resmi"], "learn": None, "fact": FACTS[1]}}] * 40},
                       random.Random(3), p=1.0)
    for r in rows:
        last = r["turns"][-1][1]
        if r["kind"] != "disari-bulunan":
            assert "efendim" in last and "İş: " in last, last
