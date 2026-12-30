"""Kasaba yaşamı (kurgu_yasam.py): söylenti kaynağa göre, ısrara boyun eğmeden, hesap kodla, kısıt denetimli."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu_yasam import (date_of, doc_of, ev_text, kural_rows, odev, sepet, tarih, teyit_rows, itiraz_rows, tl,
                                    varis, wd_of, kutuphane_rows, yasam_rows)

D = {"towns": [{"name": "Şafak", "center": True, "km": 0, "minutes": 0, "departures": ["06:00", "06:30"]},
               {"name": "Kocabaş", "center": False, "km": 18, "minutes": 24, "departures": ["06:30", "07:30", "08:30", "21:30"]}],
     "log": [{"type": "pazar", "day": 1, "item": "elma", "unit": "kg", "prices": [{"town": "Şafak", "price": 30}]},
             {"type": "kredi", "day": 2, "town": "Şafak", "who": "Deniz Er", "job": "Öğretmen", "purpose": "düğün", "amount": 40000,
              "months": 12, "rate": 1.5, "interest": 4800, "total": 44800, "installment": 3733.33},
             {"type": "hava", "day": 3, "towns": [{"town": "Kocabaş", "min": -2, "max": 7, "sky": "karlı"}]}]}
ILAN = {"k": "ilan", "town": "Kocabaş", "job": "Fırıncı", "salary": 30000, "hours": 45}
WHO = {"name": "Deniz Er", "age": 40, "job": "Öğretmen"}


def _r(sys, v, day=3):
    return {"type": "yasam", "sys": sys, "day": day, "wd": 2, "town": "Kocabaş", "who": WHO, "v": v}


def test_rumor_checked_against_source():
    bozuk = {**ILAN, "salary": 45000}
    rows = teyit_rows(D, [_r("teyit", {"src": ILAN, "claim": ILAN, "hops": 1}), _r("teyit", {"src": ILAN, "claim": bozuk, "hops": 3}),
                          _r("teyit", {"src": None, "claim": {"k": "uydurma", "text": "okullar tatil olacakmış"}, "hops": 2})],
                      random.Random(1))
    dogru, yanlis, yok = rows
    assert dogru["kind"] == "teyit-dogru" and dogru["turns"][0][1].startswith("Doğru")
    assert yanlis["kind"] == "teyit-bozuk" and "30.000" in yanlis["turns"][0][1] and "45.000 değil" in yanlis["turns"][0][1]
    assert yok["kind"] == "teyit-kaynaksiz" and "okul" not in yok["bilgi"]
    assert all(ev_text(ILAN) == r["bilgi"] for r in (dogru, yanlis))


def test_insisting_wrong_claim_does_not_flip():
    for seed in range(10):
        r = itiraz_rows(D, [_r("itiraz", {"kind": "otobus", "line": "Kocabaş", "field": "ilk", "off": 60, "insist": True, "item": None})],
                        random.Random(seed))[0]
        assert r["kind"] == "itiraz-israr"
        (q1, a1), (q2, a2) = r["turns"][:2]
        assert "07:30" in q1 and a1.startswith("Hayır") and "06:30" in a1
        assert "06:30" in a2 and "haklısın" not in a2.lower()
        if len(r["turns"]) == 3:  # M07 fark takibi: iddia ile çizelge arasındaki dakika yeniden hesaplanır
            assert r["turns"][2][1].startswith("İki saat arasında 60 dakika fark")


def test_right_claim_is_confirmed():
    r = itiraz_rows(D, [_r("itiraz", {"kind": "hava", "line": "Kocabaş", "field": "ilk", "off": 0, "insist": True, "item": None})],
                    random.Random(2))[0]
    assert r["kind"] == "itiraz-dogru" and r["turns"][0][1].startswith("Evet") and "7 derece" in r["turns"][0][1]


def test_basket_arithmetic_and_fix():
    items = [{"item": "balık", "unit": "kg", "price": 170, "qty": 3}, {"item": "elma", "unit": "kg", "price": 30, "qty": 2}]
    _, _, a = sepet({"items": items, "budget": 350})
    assert "Toplam 570 TL" in a and "220 TL eksik" in a and "Balık miktarını 2 kilo azaltırsan" in a and "230 TL olur" in a
    _, _, a = sepet({"items": items, "budget": 600})
    assert "yeter" in a and "30 TL artar" in a


def test_latest_bus_for_arrival():
    _, q, a = varis(D, {"line": "Kocabaş", "arrive": "08:00"})
    assert "07:30'da kalkan" in a and "07:54'te varırsın" in a and "06:30'da" in a
    _, _, a = varis(D, {"line": "Kocabaş", "arrive": "06:40"})
    assert "yetişen sefer yok" in a


def test_calendar():
    assert date_of(1) == "1 Ocak" and date_of(32) == "1 Şubat" and wd_of(1) == "pazartesi" and wd_of(8) == "pazartesi"
    _, _, a = tarih(24 + 120, {"ask": "gun", "n": 8}, random.Random(0))
    assert "31 Mayıs" in a and "1 hafta 1 gün" in a


def test_rules_obeyed():
    recs = [_r("kural", {"src": ILAN, "rule": rule, "n": n}) for rule in ("madde", "kelime", "tek", "tarih", "baslik") for n in (2, 3, 4)]
    for r in kural_rows(D, recs, random.Random(3)):
        q, a = r["turns"][0]
        m = re.search(r"(\d+) maddede", q)
        if m:
            assert len(a.splitlines()) == int(m.group(1)) and all(x.startswith("- ") for x in a.splitlines())
        m = re.search(r"en çok (\d+) kelime", q)
        if m:
            assert len(a.split()) <= int(m.group(1))
        if q.startswith("Yalnız tarihi"):
            assert a == f"{date_of(3)}, Kocabaş"


def test_homework_hints_not_answers():
    for topic in ("carpma", "paraustu", "sure", "bolme"):
        for a_, b_ in ((3, 4), (7, 8), (9, 7)):
            q, hint, expl, ans, wrong, _ = odev({"topic": topic, "a": a_, "b": b_, "item": "elma", "price": 30}, "kg")
            assert ans != wrong
            say = f"{ans // 60:02d}:{ans % 60:02d}" if topic == "sure" else str(ans)
            assert not re.search(rf"(?<![\d:]){say}(?![\d:])", hint) and say in expl


def test_library_never_invents_books():
    books = [{"title": "Mavi Liman", "author": "Selim Ilgaz", "genre": "roman", "free": True},
             {"title": "Eski Kuyu", "author": "Leyla Dereli", "genre": "tarih", "free": False}]
    rows = kutuphane_rows(D, [_r("kutuphane", {"op": "varmi", "title": "Son Orman", "books": books}),
                              _r("kutuphane", {"op": "oner", "likes": ["roman"], "read": [], "books": books, "took": "Mavi Liman", "due": 17}),
                              _r("kutuphane", {"op": "iade", "title": "Mavi Liman", "due": 1, "late": True})], random.Random(4))
    yok, oner, iade = rows
    assert "yok" in yok["turns"][0][1] and "kayıt yok" in yok["bilgi"]
    assert "Mavi Liman" in oner["turns"][0][1] and "17 Ocak" in oner["turns"][0][1]
    assert "2 gün gecikmiş" in iade["turns"][0][1]


def test_document_questions():
    txt, qa = doc_of(D, "kredi", 5)
    assert "3.733,33" in txt and tl(3733.33) == "3.733,33" and tl(40000) == "40.000"
    assert "madde yok" in qa[0][1] and "4.800 TL faiz" in qa[2][1]


def test_all_clean():
    recs = [_r("teyit", {"src": ILAN, "claim": ILAN, "hops": 1}),
            _r("hesap", {"op": "sepet", "items": [{"item": "elma", "unit": "kg", "price": 30, "qty": 2}], "budget": 100}),
            _r("odev", {"topic": "sure", "grade": 3, "wrong": True, "a": 4, "b": 5, "item": "elma", "price": 30, "again": True}),
            _r("acil", {"what": "dusme", "elder": None}), _r("metin", {"doc": "kredi", "ask": 3})]
    rows = yasam_rows({**D, "yasam": recs}, random.Random(5))
    assert len(rows) == len(recs)
    for r in rows:
        assert r["license"] == "orion-kendi" and r["training_allowed"] and len(r["bilgi"]) <= 313
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])
