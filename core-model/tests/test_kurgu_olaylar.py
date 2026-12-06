"""Kasaba 2.6 (2026-12-06): olay zinciri, uzlaşma, ticaret, dönem, öz düzeltme, yerinde, zayıf ajan görevi."""
import random
import re

from orion_core import dialogs
from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_olaylar import GENS, olay_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import item_of, score


def _d(seed=3):
    g = random.Random(seed)
    towns = [{"name": "Şafak", "km": 0, "center": True}, {"name": "Kocabaş", "km": 18}, {"name": "Ilıcak", "km": 8}]
    log = []
    for day in range(3, 400, 9):
        log.append({"type": "pazar", "day": day, "item": "domates", "unit": "kg",
                    "prices": [{"town": t["name"], "price": g.randint(20, 40)} for t in towns]})
        log.append({"type": "hava", "day": day, "towns": [{"town": "Şafak", "min": 3, "max": 14, "sky": "bulutlu", "amount": 0}]})
    log.append({"type": "yol", "day": 40, "town": "Kocabaş", "cause": "kar", "amount": 19})
    log.append({"type": "nufus", "day": 30, "towns": [{"town": "Şafak", "pop": 273, "in": 2, "out": 0}]})
    asistan = [{"who": {"name": n, "age": 30 + i}} for i, n in enumerate(["Ayla Kaya", "Mert Can", "Nur Ak", "Selim Uslu"])]
    return {"seed": seed, "towns": towns, "bus": {"base": 10, "perKm": 1}, "log": log, "asistan": asistan}


def test_rows_clean_and_families_known():
    rows = olay_rows(_d(), random.Random(0))
    kinds = {r["kind"] for r in rows}
    assert {"zincir-yol", "zincir-grip", "zincir-secim", "zincir-grev", "uzlasma-komsu", "uzlasma-miras", "uzlasma-aile",
            "ticaret-nereden", "donem-okul", "donem-sinav", "donem-hasat", "yerinde-var", "borsa-gorev",
            "atolye-gorev"} <= kinds
    assert kinds & {"ozduzelt-hata", "ozduzelt-dogru"}
    for r in rows:
        assert r["training_allowed"] is True and len(r["bilgi"]) <= 313
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])
        fam = r["kind"].split("-")[0]
        assert fam in FAMILY_SHARE and fam in ALAN_AJAN
        assert not re.search(r"\bNone\b|\{|\}", r["bilgi"] + " ".join(a for _, a in r["turns"]))


def test_answers_follow_rules():
    rows = olay_rows(_d(5), random.Random(0))
    for r in rows:
        k, b, (q, a) = r["kind"], r["bilgi"], r["turns"][-1]
        if k == "yerinde-var":
            assert "bilmiyorum" not in a.lower() and "bilemem" not in a.lower()
        if k == "zincir-grev":
            per, br = map(int, re.search(r"günde (\d+) ekmek çıkarıyor.*?günde (\d+) ekmek", b).groups())
            days = int(re.search(r"(\d+) günlük grev", b).group(1))
            assert str((per - br) * days) in r["turns"][0][1]
        if k == "zincir-secim":
            nums = [int(x) for x in re.findall(r"\b(\d+)\b", b.split(" Kural")[0])]
            tx, ty = sum(nums[0::2]), sum(nums[1::2])
            assert str(abs(tx - ty)) in r["turns"][0][1]
            assert ("yeniden sayılır" in a or "Yeniden sayım" in a or "Gerekir" in a) == (abs(tx - ty) < 10)
        if k == "ozduzelt-hata":
            assert "hata" in a.lower() or "yanlış" in a.lower()
        if k == "uzlasma-miras":
            assert "noter" in a
        if k.startswith("borsa"):
            assert "yatırım tavsiyesi değildir" in a


def test_exam_scores_ban_unknown_when_answer_present():
    rows = [r for r in olay_rows(_d(7), random.Random(0)) if r["kind"] == "yerinde-var"]
    it = item_of(rows[0])
    assert it and score(it, "Bunu bilmiyorum. İstersen araştırıp öğrenebilirim.") == 0.0
    assert score(it, rows[0]["turns"][-1][1]) == 1.0


def test_generators_are_stable():
    # aynı ilçe aynı satırları verir (ayrı tohumlu akış; diğer aileler kaymaz)
    assert olay_rows(_d(9), random.Random(1)) == olay_rows(_d(9), random.Random(2))
    assert len(GENS) == 15
