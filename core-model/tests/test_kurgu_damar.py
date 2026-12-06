"""Kasabanın görünmeyen damarları: zincir sırası, gecikme, karşı olgu iki koşunun farkı, söylenti abartısı."""
import random
import re

from orion_core import dialogs
from orion_core import kurgu_damar as K


def _year(seed=3, dry_from=120, dry_to=250):
    g = random.Random(seed)
    rain = [0 if dry_from <= i < dry_to else (g.choice([0, 0, 0, 4, 12]) if g.random() < 0.5 else 0) for i in range(360)]
    seasons = ["kış"] * 60 + ["ilkbahar"] * 90 + ["yaz"] * 90 + ["sonbahar"] * 90 + ["kış"] * 30
    return rain, seasons


def test_chain_order_and_lags():
    rain, seasons = _year()
    r = K.simulate(rain, seasons, 25, random.Random(1))
    ev = {k: d for d, k, _ in reversed(r.events)}
    assert ev["derin"] < ev["kuru"]  # önce derinleştirme, sonra ilk kuruma
    kuru = [(d, t) for d, k, t in r.events if k == "kuru"]
    assert "Dere Mahallesi" in kuru[0][1]  # sığ kuyu önce kurur
    if "vaka" in ev:
        assert ev["vaka"] - ev["kirli"] >= K.CASE_LAG
    if "fiyat" in ev:
        i = ev["fiyat"] - 1
        assert r.level[i - K.PRICE_LAG] < 40


def test_counterfactual_is_difference_of_two_runs():
    rain, seasons = _year()
    for kind in K.DECISIONS:
        base = K.simulate(rain, seasons, 25, random.Random(1), allow_decision=False)
        d0 = next(d for d in range(15, 361, 15) if any(base.dry[m][d - 4:d - 1] and all(base.dry[m][d - 4:d - 1]) for m in K.MAH))
        withd = K.simulate(rain, seasons, 25, random.Random(1), forced=(d0, kind))
        assert withd.decision == (d0, kind)
        assert K.dry_days(withd, "Dere Mahallesi", d0) <= K.dry_days(base, "Dere Mahallesi", d0)
        assert withd.level[:d0] == base.level[:d0]  # karardan önce iki dünya aynı


def test_rows_from_district():
    hv = []
    rain, seasons = _year(5)
    for i in range(360):
        hv.append({"type": "hava", "day": i + 1, "season": seasons[i], "towns": [{"town": "Şafak", "amount": rain[i]}]})
    pz = [{"type": "pazar", "day": 10, "item": "domates", "unit": "kg", "prices": [{"town": "Şafak", "price": 25}]}]
    asis = [{"town": "Şafak", "who": {"name": f"Kişi{i} Ak", "age": 30 + i}} for i in range(6)]
    rows = K.damar_rows({"seed": 1, "log": hv + pz, "asistan": asis}, random.Random(0))
    kinds = {r["kind"] for r in rows}
    assert {"damar-neden", "damar-karsiolgu", "damar-sira"} <= kinds
    for r in rows:
        assert len(r["bilgi"]) <= 313 and all(dialogs.clean_pair(q, a) for q, a in r["turns"])
        a = r["turns"][0][1]
        if r["kind"] == "damar-karsiolgu":
            m = re.search(r"kararla .*?(\d+) gün susuz.*?kararsız (\d+) gün susuz", r["bilgi"])
            assert m and m.group(1) in a and m.group(2) in a
        if r["kind"] == "damar-soylenti":
            n = int(re.search(r"Dere Mahallesi'nden (\d+) aile", r["bilgi"]).group(1))
            assert n * 4 <= K.FAMILIES and re.search(rf"\b{n} aile", a) and "Doğru değil" in a
        if r["kind"] == "damar-fiyat":
            assert "domates" in r["turns"][0][0]
