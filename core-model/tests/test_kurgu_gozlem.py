"""Gözlem denetimi. Altınları motoru çağırmadan, yalnız görünen veriden hesapla."""
import re
from collections import Counter, defaultdict

import pytest

from orion_core import dialogs, kurgu_deney_eko as e
from orion_core.sinav_salonu import score


def nums(s):
    return list(map(int, re.findall(r"\d+", s)))


def check(r):
    b = r["bilgi"]
    q, a = zip(*r["turns"])
    tag = r["bakis_turu"]
    if tag == "tanik":
        day, h, _, pack, child, h2, _, shop, h3, _, weighed = nums(b)
        assert day >= 2 and h < h2 < h3 < nums(q[1])[0]
        assert 0 < pack == weighed <= min(child, shop) and child != shop
        assert nums(a[0]) == [pack, child, shop] and "yetersiz" in a[0]
        net = nums(q[1])[-1]
        assert net in (child, shop) and nums(a[1]) == [net]
        yes, no = ("çocuk", "esnaf") if net == child else ("esnaf", "çocuk")
        assert f"Desteklenen tahmin: {yes}." in a[1] and f"Çelişen tahmin: {no}." in a[1]
    elif tag == "vade":
        end, need, stock, quota = nums(b)
        demand, cut = nums(q[0])[0], nums(q[1])[0]
        assert 28 <= end <= 56 and need == quota*end and cut > 7
        cap = quota if stock//2 >= demand else quota//2
        total = (end-1)*quota+cap
        assert nums(a[0]) == [quota*7, end]
        assert nums(a[1]) == [cut+1, stock//2, cap, cut*quota+cap]
        assert nums(a[2]) == [end-cut-1, quota, total, need-total]
        assert ("değişir" if total < need else "değişmez") in a[2]
    elif tag == "hipotez":
        stock, threshold, low, full, high, half = nums(b)
        assert low <= threshold < high and [full, half] == [stock, stock//2]
        assert "yetersiz" in a[0] and nums(a[0]) == [half, full]
        rain, seen = nums(q[1])
        depot = half if "kesinti var" in q[1] else full
        harvest = half if rain > threshold else full
        assert depot != harvest and seen in (depot, harvest)
        rule = "depo" if seen == depot else "hasat"
        assert nums(a[1]) == [depot, harvest] and f"Geçerli kural: {rule}." in a[1]
        assert ("doğrulandı" if f"Varsayımım {rule}." in q[1] else "çürütüldü") in a[1]
        assert r["deney"].split("/")[2] == rule
    elif tag == "hedef":
        days, need, price, quota, loan = nums(b)
        assert nums(a[0]) == [need*price] and "Bilgi eksik" in a[0]
        lo, hi = sorted(nums(q[1]))
        assert lo+loan < need*price <= hi+loan and quota*days == need
        assert nums(a[1]) == [lo, (lo+loan)//price, hi, need] and "belirsiz" in a[1]
        cash, = nums(q[2])
        possible = cash+loan >= need*price
        assert nums(a[2]) == [cash+loan, min(need, (cash+loan)//price)]
        assert ("Hedef mümkün" if possible else "bütçe nedeniyle imkânsız") in a[2]
        early, = nums(q[3])
        assert early < days and nums(a[3]) == [early*quota, need-early*quota]
        assert "Süre nedeniyle imkânsız" in a[3]
    else:
        pytest.fail(tag)


@pytest.mark.parametrize("seed", [7, 1011, 2031])
def test_formula_and_fences(seed):
    bpe = dialogs.sohbet_bpe()
    prompts = []
    for exam in [False, True]:
        pairs = list(e._gozlemler(None if exam else {"seed": seed}, 4, exam, seed))
        assert len(pairs) == 16
        prompts.append(set())
        for pair in pairs:
            x, y = pair
            assert x["bilgi"] == y["bilgi"]
            assert any(a[1] != b[1] for a, b in zip(x["turns"], y["turns"]))
            for r in pair:
                check(r)
                assert (tuple(r["deney"].split("/")[1:]) in e.AYRIK) == exam
                assert any(r["bilgi"].startswith(n) for n in (e.S_DUNYA_E if exam else e.DUNYA_E))
                prompts[-1].update(re.sub(r"\d+", "#", q) for q, _ in r["turns"])
                text, why, n = dialogs.zincir(r, bpe, Counter())
                assert text and not why and n <= 1024
    assert not prompts[0] & prompts[1]


def test_ters_sans_ve_celiski():
    items = e.gozlem_sinavi(4)
    assert len(items) == len({x["no"] for x in items}) == 72
    twins = defaultdict(list)
    for x in items:
        a = x["altin"]
        assert a != x["esdeger"]
        assert score(x, a) == score(x, x["esdeger"]) == score(x, a.replace(" kg", " kilogram")) == 1
        for bad in ("", x["soru"], x["bilgi"], x["beklenen"][-1], a + " değil.",
                    "Yanlış cevap: " + a, re.sub(r"\d+", "9999", a, count=1)):
            assert score(x, bad) == 0, (x, bad)
        if "cift" in x:
            twins[x["cift"]].append(x)
    assert twins
    for x, y in twins.values():
        for j, k in ((x, y), (y, x)):
            assert score(j, k["altin"]) == score(j, j["altin"]+" "+k["altin"]) == 0


def test_sakli_gercek_ve_ortak_gecmis():
    pairs = list(e._gozlemler({"seed": 18}, 3, seed=18))
    for x, y in pairs:
        n = {"tanik": 1, "hipotez": 1, "hedef": 2, "vade": 0}[x["bakis_turu"]]
        assert x["turns"][:n] == y["turns"][:n]
        assert x["turns"][n][0] != y["turns"][n][0]
        assert not set(x) & {"kayit", "w", "s", "altin"}
    with pytest.raises(ValueError):
        e.simulate({}, {}, gun_sayisi=0)
