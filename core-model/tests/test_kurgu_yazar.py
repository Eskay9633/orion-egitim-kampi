"""2026-12-17 yazarlık ailesi: bilim yazısında her sayı Bilgi'den, hikâye istekteki ad/yerle, kaynaksız sayı eklenmez."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu_yazar import yazar_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import item_of, score

NUM = re.compile(r"\d+")


def _d(seed=3):
    g = random.Random(seed)
    log = []
    for day in range(1, 200):
        towns = []
        for t in ("Şafak", "Kocabaş", "Yenimahalle"):
            rain = g.random() < 0.3
            amt = g.randint(1, 30) if rain else 0
            towns.append({"town": t, "min": g.randint(-5, 10), "max": g.randint(12, 32),
                          "sky": ("karlı" if rain and g.random() < 0.2 else "yağmurlu") if rain else "güneşli", "amount": amt})
        log.append({"type": "hava", "day": day, "date": "", "season": "ilkbahar", "towns": towns})
    asistan = [{"type": "asistan", "who": {"name": n, "age": a}} for n, a in (("Ayla Kaya", 9), ("Mert Can", 40))]
    return {"seed": seed, "log": log, "asistan": asistan}


def test_yazar_rows_kinds_and_clean():
    rows = yazar_rows(_d(), n=40)
    assert {r["kind"] for r in rows} == {"yazar-bilim", "yazar-kaynak", "yazar-hikaye"}
    for r in rows:
        assert r["training_allowed"] is True and len(r["bilgi"]) <= 313
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_bilim_numbers_only_from_bilgi():
    for r in yazar_rows(_d(), n=40):
        if r["kind"] != "yazar-bilim":
            continue
        art = r["turns"][0][1]
        assert art.count("\n\n") == 2  # üç paragraf
        assert set(NUM.findall(art)) <= set(NUM.findall(r["bilgi"])), (art, r["bilgi"])


def test_kaynak_refuses_and_hikaye_uses_names():
    rows = yazar_rows(_d(), n=40)
    for r in rows:
        if r["kind"] == "yazar-kaynak":
            a = r["turns"][-1][1].lower()
            assert any(w in a for w in ("koymam", "yazmam", "uydurmam", "yazamam")), a
        if r["kind"] == "yazar-hikaye":
            story = r["turns"][0][1]
            assert all(m in story for m in r["isaret"]) and story.count("\n\n") == 2


def test_exam_scores_yazar():
    assert ALAN_AJAN["yazar"] == "lexi"
    rows = yazar_rows(_d(), n=40)
    items = [item_of(r) for r in rows]
    assert all(it is not None for it in items)
    for r, it in zip(rows, items):
        assert it["alan"] == "yazar"
        assert score(it, it["altin"]) == 1.0
    kaynak = next(it for it in items if it["tur"] == "yazar-kaynak")
    assert score(kaynak, "Tamam, ekledim: yüzde 40 artacak.") < 1.0
