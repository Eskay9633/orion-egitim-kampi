"""Kasabalının asistanı (kurgu_asistan.py): üslup, hafıza, netleştirme, ton, kavanoz kuralları satırlara doğru yansıyor mu."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu_asistan import (ACK, BOXES, EVERY, TRAIT_ORDER, Jar, answer, asistan_rows, kavanoz_rows, uslup_line,
                                      words)

D = {"towns": [{"name": "Şafak", "center": True, "km": 0, "minutes": 0, "departures": ["06:00", "06:30"]},
               {"name": "Kocabaş", "center": False, "km": 18, "minutes": 24, "departures": ["06:30", "07:30", "08:30", "21:30"]},
               {"name": "Ilıcak", "center": False, "km": 9, "minutes": 12, "departures": ["06:10", "06:40", "21:40"]}]}
BUS = {"k": "otobus", "line": "Kocabaş", "closed": False}
HAVA = {"k": "hava", "min": -3, "max": 6, "sky": "karlı"}
PAZAR = {"k": "pazar", "item": "elma", "unit": "kg", "price": 30}
WHO = {"name": "Deniz Er", "age": 40, "job": "Öğretmen"}


def _rec(sys, v, day=3, town="Kocabaş"):
    return {"type": "asistan", "sys": sys, "day": day, "wd": 2, "town": town, "who": WHO, "v": v}


def _nums(s):
    return sorted(set(re.findall(r"\d{1,2}:\d{2}|-?\d+", s)) - {"3", "5"})


def test_uslup_line_order_and_words():
    assert uslup_line([]) == ""
    assert uslup_line(["resmi", "kisa"]) == "Üslup: kısa, resmî."
    assert uslup_line(["sade", "esprili", "ayrintili"]) == "Üslup: ayrıntılı, esprili, sade."


def test_same_facts_in_every_style():
    # Üslup bilgiyi değiştirmez: varsayılan cevabın bütün saat/sayıları her üslupta da var
    for f in (BUS, HAVA, PAZAR):
        base = _nums(answer(D, f, [], random.Random(1)))
        for t in TRAIT_ORDER:
            for seed in range(5):
                a = answer(D, f, [t], random.Random(seed))
                key = [n for n in base if n not in ("24",)] if t == "kisa" else base
                assert set(key) <= set(_nums(a)) | {"24"}, (t, a)
                assert dialogs.clean_pair("soru nedir?", a), a


def test_learning_a_style_and_using_it_later():
    rows = asistan_rows({**D, "asistan": [_rec("tarz", {"traits": ["kisa"], "known": [], "learn": "kisa", "fact": BUS}),
                                           _rec("tarz", {"traits": ["kisa"], "known": ["kisa"], "learn": None, "fact": BUS}, day=9)]},
                        random.Random(2))
    learn, known = rows
    assert learn["kind"] == "tarz-ogren-kisa" and "Üslup" not in learn["bilgi"]
    assert len(learn["turns"]) == 2 and learn["turns"][1][1].startswith(ACK["kisa"])
    assert len(learn["turns"][1][1]) - len(ACK["kisa"]) < len(learn["turns"][0][1])
    assert known["kind"] == "tarz-bilinen" and known["bilgi"].endswith("Üslup: kısa.") and len(known["turns"]) == 1


def test_sad_and_formal_have_no_jokes():
    jokes = ["ayakkabını", "çay her havaya", "gülümsemek", "çay keyfi", "şoförü"]
    for seed in range(20):
        a = answer(D, BUS, ["resmi", "esprili"], random.Random(seed))
        assert not any(j in a for j in jokes)
    rows = asistan_rows({**D, "asistan": [_rec("ton", {"mood": "uzgun", "why": None, "fact": BUS}) for _ in range(10)]}, random.Random(3))
    assert rows and all(not any(j in r["turns"][0][1] for j in jokes) for r in rows)


def test_hurried_gets_short_angry_gets_empathy_same_facts():
    rows = asistan_rows({**D, "asistan": [_rec("ton", {"mood": "aceleci", "why": None, "fact": BUS}),
                                           _rec("ton", {"mood": "kizgin", "why": "kar", "fact": BUS})]}, random.Random(4))
    acele, kizgin = rows
    assert acele["turns"][0][1] == answer(D, BUS, ["kisa"], random.Random(0))
    assert kizgin["turns"][0][1].split(". ", 1)[0] in ("Haklısın, gerçekten sinir bozucu", "Anlıyorum, can sıkıcı bir durum")
    assert "06:30" in kizgin["turns"][0][1] and "21:30" in kizgin["turns"][0][1]


def test_memory_asks_later_and_forgets_on_request():
    recs = [_rec("hafiza", {"op": "anlat", "what": "babamın ameliyatı var"}),
            _rec("hafiza", {"op": "sor", "what": "babamın ameliyatı var", "ago": 4, "good": True}, day=7),
            _rec("hafiza", {"op": "unut", "what": "kızım okula başladı"}),
            _rec("hafiza", {"op": "hatirla", "what": "kızım okula başladı", "ago": 2, "forgotten": True}, day=5)]
    anlat, sor, unut, silinmis = asistan_rows({**D, "asistan": recs}, random.Random(5))
    a0 = anlat["turns"][0][1]  # 2026-12-28: söyleyiş değişir, notun alındığı ve ne olduğu söylenir
    assert ("not aldım" in a0.lower() or "not ettim" in a0 or "aklımda" in a0) and "ameliyat" in a0
    assert "4 gün önce" in sor["bilgi"] and "babanın ameliyatı" in sor["turns"][0][1]
    assert "sildim" in unut["turns"][1][1]
    # Silinen not hatırlanmaz: ne bilgide ne cevapta içeriği geçer
    assert "okul" not in silinmis["bilgi"] and "okul" not in silinmis["turns"][0][1] and "sildim" in silinmis["turns"][0][1]


def test_namesakes_are_asked_not_guessed():
    cands = [{"name": "Merve Soylu", "town": "Kocabaş", "job": "Öğretmen", "age": 30},
             {"name": "Merve Kılınç", "town": "Ilıcak", "job": "Hemşire", "age": 41}]
    for seed in range(10):
        r = asistan_rows({**D, "asistan": [_rec("netlestir", {"op": "adas", "first": "Merve", "cands": cands, "ask": "town", "pick": 1})]},
                         random.Random(seed))
        if not r:
            continue  # sınav benzeri soru: süzgeç atar
        (q1, a1), (_, a2) = r[0]["turns"]
        assert "Hangisini" in a1 and "Merve Soylu" in a1 and "Merve Kılınç" in a1
        assert "Ilıcak" not in a1 and a2 == "Merve Kılınç Ilıcak kasabasında oturuyor."


def test_correction_answers_the_new_question():
    for seed in range(10):
        r = asistan_rows({**D, "asistan": [_rec("netlestir", {"op": "duzelt", "a": "Kocabaş", "b": "Ilıcak"})]}, random.Random(seed))[0]
        assert "Kocabaş" in r["turns"][0][1] and "Ilıcak" in r["turns"][1][1] and "21:40" in r["turns"][1][1]


def test_leitner_boxes():
    j = Jar("en", 1)
    first = j.session(1, 3)
    assert len(first) == 3 and all(j.box[i] == 1 for i in first)
    i = first[0]
    assert j.mark(i, 1, True) == 2 and j.mark(i, 2, False) == 1
    j.box[i], j.last[i] = BOXES, 1
    assert j.mark(i, 1 + EVERY[BOXES], True) == 0 and i in j.learned and i not in j.box
    k = first[1]
    j.mark(k, 1, True)  # 2. kutu: 2 günde bir
    assert k not in j.due(2) and k in j.due(3)


def test_jar_rows_follow_dictionary_and_filter():
    ws = dict(words()["en"])
    recs = [_rec("kavanoz", {"lang": "en", "n": 4}, day=d) for d in range(1, 30)]
    rows = kavanoz_rows(recs, random.Random(6))
    assert rows
    for r in rows:
        for q, a in r["turns"]:
            assert dialogs.clean_pair(q, a)
            m = re.match(r"Olmadı: '([^']+)', '([^']+)' demek", a)
            if m:
                assert ws[m.group(1)][0] == m.group(2)
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True


def test_all_rows_clean():
    recs = [_rec("tarz", {"traits": t, "known": [], "learn": t[0] if t else None, "fact": f})
            for t in (["kisa"], ["ayrintili", "esprili"], ["resmi"], ["sade"], []) for f in (BUS, HAVA, PAZAR)]
    rows = asistan_rows({**D, "asistan": recs}, random.Random(7))
    assert len(rows) == len(recs)
    assert all(len(r["bilgi"]) <= 313 for r in rows)
