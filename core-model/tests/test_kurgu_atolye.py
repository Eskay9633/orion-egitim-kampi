"""Kasaba 2.5 Oyun Atölyesi (kurgu_atolye.py): her cevap hesabın kendisi; bağımsız hesapla denetlenir."""
import itertools
import math
import random
import re
from fractions import Fraction

from orion_core import dialogs
from orion_core.kurgu_atolye import atolye_row, deneme, denge, labirent, puan, wilson, zar


def test_dice_by_enumeration():
    for s in range(200):
        q, a = zar(random.Random(s), "Oyun")
        if "Toplamın tam" in q:
            t = int(re.search(r"tam (\d+)", q).group(1))
            n = sum(1 for x, y in itertools.product(range(1, 7), repeat=2) if x + y == t)
            assert f"{n}/36" in a
        elif "en az birinin 6" in q:
            k = int(q.split()[0])
            f = Fraction(sum(1 for r in itertools.product(range(1, 7), repeat=k) if 6 in r), 6 ** k)
            assert f"{f.numerator}/{f.denominator}" in a
        else:
            t = int(re.search(r"en az (\d)", q).group(1))
            assert f"{7 - t}/6" in a


def test_duel_and_dominance():
    us = [{"name": "okçu", "atk": 3, "hp": 10, "cost": 2}, {"name": "şövalye", "atk": 5, "hp": 12, "cost": 4},
          {"name": "izci", "atk": 2, "hp": 6, "cost": 1}]
    ctx, turns = denge({"units": us, "a": "okçu", "b": "şövalye"})
    (q1, a1), (q2, a2) = turns[:2]
    assert "4 vuruşta" in a1 and "2 vuruşta" in a1 and "şövalye kazanır" in a1  # 12/3=4, 10/5=2
    assert "En yükseği izci" in a2 and "1 yerine 2" in a2  # izci 12, okçu 7,5, şövalye 3,75
    _, t = denge({"units": us, "a": "okçu", "b": "okçu"})
    assert len(t) in (1, 2)


def test_denge_ikinci_tur_bagimsiz_hesap():
    """M07: önerilen maliyetle yeni değer ve yeni sıralama, cevaptan bağımsız yeniden hesaplanır."""
    import random
    g, gordu = random.Random(5), 0
    for _ in range(200):
        us = [{"name": n, "atk": g.randint(2, 7), "hp": g.randint(6, 15), "cost": g.randint(1, 6)}
              for n in ("okçu", "muhafız", "izci")]
        _, t = denge({"units": us, "a": "okçu", "b": "okçu"})
        if len(t) < 2:
            continue
        gordu += 1
        best = max(us, key=lambda u: u["atk"] * u["hp"] / u["cost"] ** 2)
        c = best["cost"] + 1
        w = best["atk"] * best["hp"] / c ** 2
        assert f"maliyetini {c} yaparsam" in t[1][0]
        assert f"= {w:.2f}".replace(".", ",") in t[1][1]
        others = max(u["atk"] * u["hp"] / u["cost"] ** 2 for u in us if u is not best)
        assert ("yine en yüksek" in t[1][1]) == (w >= others)
    assert 60 < gordu < 140  # yarısında


def _bfs(grid):
    n = len(grid)
    seen, fr = {(0, 0): 0}, [(0, 0)]
    for r, c in fr:
        for x, y in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= x < n and 0 <= y < n and grid[x][y] != "#" and (x, y) not in seen:
                seen[(x, y)] = seen[(r, c)] + 1
                fr.append((x, y))
    return seen.get((n - 1, n - 1))


def test_maze_matches_independent_search():
    yok = 0
    for s in range(200):
        q, a = labirent(random.Random(s))
        grid = q.split(": ", 1)[1].split(". G giriş")[0].split(" / ")
        d = _bfs(grid)
        if d is None:
            yok += 1
            assert "yol yok" in a
        else:
            assert f"en az {d} adımda" in a
    assert 0 < yok < 200


def test_wilson_and_verdict():
    lo, hi = wilson(8, 10)
    assert abs(lo - 0.490) < 0.002 and abs(hi - 0.943) < 0.002
    assert "henüz erken" in deneme({"n": 10, "w": 8, "side": "mavi"})[1]
    assert "gerçekten avantajlı" in deneme({"n": 80, "w": 60, "side": "kırmızı"})[1]
    assert "dezavantajlı" in deneme({"n": 80, "w": 20, "side": "mavi"})[1]


def test_score_sums():
    for s in range(100):
        q, a = puan(random.Random(s), ["Ada", "Can"])
        for who, expr, tot in re.findall(r"(\w+) için ([\d çarpıartı]+) = (\d+) puan", a):
            terms = [t.split(" çarpı ") for t in expr.split(" artı ")]
            assert sum(int(x) * int(y) for x, y in terms) == int(tot)


def test_rows_clean():
    who = {"name": "Ada Kaya", "age": 30, "job": "x"}
    us = [{"name": "okçu", "atk": 3, "hp": 10, "cost": 2}, {"name": "atlı", "atk": 5, "hp": 12, "cost": 4}, {"name": "izci", "atk": 2, "hp": 6, "cost": 1}]
    recs = [{"type": "atolye", "day": 1, "town": "Şafak", "who": who, "game": "Kale Yarışı", "version": 2, "kind": k, "v": v}
            for k, v in [("zar", {"seed": 1}), ("denge", {"units": us, "a": "okçu", "b": "atlı"}), ("labirent", {"seed": 3}),
                         ("deneme", {"n": 20, "w": 15, "side": "mavi"}), ("puan", {"seed": 4}), ("surum", {"log": ["okçu maliyeti 2→3"]}),
                         ("surum", {"log": []})]]
    rows = [atolye_row(r, random.Random(i)) for i, r in enumerate(recs)]
    assert all(rows) and all(dialogs.clean_pair(q, a) for r in rows for q, a in r["turns"])
    assert "2. sürümde okçu maliyeti 2→3" in rows[5]["turns"][0][1] and "ilk sürümünde" in rows[6]["turns"][0][1]
