"""Görünen veriden hesap. Testte simulate ya da üreticinin karar yordamı kullanılmaz."""
import random
import re
from collections import Counter, defaultdict
from copy import deepcopy

from orion_core import dialogs, kurgu_deney as yol, kurgu_deney_eko as e
from orion_core.sinav_salonu import score


def nums(s):
    return list(map(int, re.findall(r"\d+", s)))


def test_defter():
    for exam in (False, True):
        o = e.Ortam(None, exam, random.Random(14))
        book = e._defter(o)
        original = deepcopy(book)
        assert len(list(e._sorular(book, random.Random(9), exam))) == 3
        assert book == original


def test_kayit():
    bpe = dialogs.sohbet_bpe()
    questions = []
    stats = Counter()
    for exam in (False, True):
        seen = set()
        questions.append(seen)
        groups = list(e._kayitlar(None, 50, exam, 1011))
        assert len(groups) == 150
        for rows in groups:
            assert len(rows) == 2
            for row in rows:
                b = row["bilgi"]
                q, a = zip(*row["turns"])
                seen.update(re.sub(r"\d+", "#", t) for t in q)
                assert (tuple(row["deney"].split("/")[1:]) in e.AYRIK) == exam
                text, _, size = dialogs.zincir(row, bpe, Counter())
                assert text and size <= 1024
                if row["kind"].endswith("izsur"):
                    assert rows[0]["turns"][:2] == rows[1]["turns"][:2]
                    S = int(re.search(r"(?:talep|istek) (\d+) kg", b)[1])
                    candidates = a[0].split("Bunlar ")[1].split(".")[0].split(" veya ")
                    assert set(candidates) == {x for x in ("yalnız ek talep", "yalnız kesinti", "iki etki birlikte") if x in b}
                    def value(name, field):
                        if field == "arz":
                            return S if name == "yalnız ek talep" else S//2
                        if field == "talep":
                            return S + (0 if name == "yalnız kesinti" else 6)
                        return 0
                    field = q[2].split()[0].lower()
                    options = q[1].split("Seçenekler ")[1].rstrip(".").split(" ve ")
                    assert [k for k in options if value(candidates[0], k) != value(candidates[1], k)] == [field]
                    values = [value(x, field) for x in candidates]
                    assert nums(a[1]) == values
                    assert a[2].endswith(candidates[values.index(nums(q[2])[0])] + ".")
                    stats["inverse"] += 1
                elif row["kind"].endswith("esle"):
                    assert (tuple(row["ulasim_kurali"]) in yol.AYRIK) == exam
                    if exam:
                        pos, stock, unit, cap = nums(b)
                    else:
                        cap, stock, unit, pos = nums(b)
                    qty = min(unit, max(0, stock - unit*(pos-1)))
                    assert nums(a[0]) == [stock, stock//unit]
                    assert nums(a[1]) == [qty] and ("sefer olur" in a[1]) == (pos <= cap)
                    same = (pos <= cap) == (qty == unit)
                    assert ("Sonuç aynı" in a[1]) == same
                    stats["same" if same else "counter"] += 1
                else:
                    assert rows[0]["turns"][:2] == rows[1]["turns"][:2]
                    if exam:
                        p, old, cash, loan, fee, goal, limit = nums(b)
                    else:
                        goal, cash, limit, old, p = nums(b)
                        loan = fee = 0
                    new = nums(q[2])[0]
                    assert nums(a[2])[0] == new
                    winners = []
                    for price, ans in [(old, a[1]), (new, a[2])]:
                        paths = []
                        for x in (p, price):
                            n = min(goal, limit, (cash+loan)//x)
                            paths.append((n, n*x + max(0, n*x-cash)*fee//100))
                        assert nums(ans)[-4:] == [v for pair in paths for v in pair]
                        ok = [(cost, k) for k, (n, cost) in zip("AB", paths) if n == goal]
                        win = min(ok)[1] if ok else "yok"
                        assert ans.endswith(win + ".")
                        winners.append(win)
                    qty, cost = min(paths, key=lambda pair: pair[1])
                    assert nums(a[3]) == [cost, qty, goal]
                    assert a[3].startswith("Evet" if qty == goal else "Hayır")
                    stats["switch" if winners[0] != winners[1] else "stable"] += 1
                    stats[winners[1]] += 1
                    stats["trap"] += qty < goal and winners[1] != "yok"
    print(stats)
    assert not questions[0] & questions[1]
    assert all(stats[k] for k in ("inverse", "same", "counter", "switch", "stable", "A", "B", "yok", "trap"))


def test_puan():
    pairs = defaultdict(list)
    items = e.kayit_sinavi(50, 77)
    for x in items:
        a = x["altin"]
        assert score(x, a) == 1
        for bad in (a + " Geçersiz.", "A", "B", a.split()[0], "Bilinmiyor."):
            assert not score(x, bad)
        if "cift" in x:
            pairs[x["cift"]].append(x)
    for left, right in pairs.values():
        assert not score(left, right["altin"]) and not score(right, left["altin"])
    print(len(items), len(pairs))
    assert pairs
