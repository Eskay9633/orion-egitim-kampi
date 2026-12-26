"""Oyunlar (kurgu_oyun.py): her bulmacanın cevabı ipuçlarından kaba kuvvetle doğrulanır; tek çözüm şart."""
import itertools
import random
import re

from orion_core import dialogs
from orion_core.kurgu_oyun import ALL, VOWELS, WORDS, _abl, _gen, anagram, harf, kategori, mantik, oyun_rows, sira, zincir

PLAYERS = ["Murat Kaya", "Ayşe Demir", "Kerem Can", "Gül Er", "Ufuk Tan"]


def test_suffixes():
    assert [_gen(x) for x in ("Murat", "Ayşe", "Ufuk", "Gül")] == ["Murat'ın", "Ayşe'nin", "Ufuk'un", "Gül'ün"]
    assert [_abl(x) for x in ("Murat", "Ayşe")] == ["Murat'tan", "Ayşe'den"]


def test_anagram_letters_and_unique():
    for s in range(200):
        got = anagram(random.Random(s))
        if not got:
            continue
        q = got[1][0][0]
        mixed = re.search(r"harfler var: (\S+)\.", q).group(1)
        w = re.search(r"([A-ZÇĞİÖŞÜ]{4,})\.", got[1][-1][1]).group(1)
        assert sorted(mixed) == sorted(w)
        cands = [x for x in ALL if sorted(x.replace("i", "İ").upper()) == sorted(mixed)]
        assert len(cands) == 1


def test_harf_counts():
    for s in range(200):
        ctx, ((q, a),) = harf(random.Random(s))
        w = ctx.split("tahtada: ")[1].rstrip(".") if "tahtada: " in ctx else q.split()[0]
        assert f"{len(w)} harf" in a and f"{sum(c in VOWELS for c in w)} tanesi" in a


def test_zincir_follows_rule():
    for s in range(100):
        got = zincir(random.Random(s))
        if not got:
            continue
        q, a = got[1][0]
        w1 = q.split(": ")[1].rstrip(".")
        m = re.search(r"kelimem (\w+)", a)
        assert m and m.group(1)[0] == w1[-1]


def test_kategori_words_fit():
    for s in range(100):
        got = kategori(random.Random(s))
        (q, a), = got[1]
        for cat, w in re.findall(r"(Meyve|hayvan|eşya): (\w+)", a):
            assert w in WORDS[cat.lower()] and w[0] == a.split(" ile başlıyor")[0][-1].lower().replace("i̇", "i")


def _brute(names, vals, clues):
    sols = []
    for perm in itertools.permutations(vals):
        sol = dict(zip(names, perm))
        if all((sol[p] == v) == (t == "eq") for t, p, v in clues):
            sols.append(sol)
    return sols


def test_mantik_answer_is_the_unique_solution():
    n = 0
    for s in range(300):
        got = mantik(random.Random(s), PLAYERS)
        if not got:
            continue
        n += 1
        (q, a), = got[1]
        names = q.split(": ", 1)[1].split(". ", 1)[0].split(", ")
        ev = "evde oturuyor" in q or "evde oturmuyor" in q
        clues = []
        for t in re.findall(r"\d\) ([^.]+)\.", q):
            w = t.split()
            neg = w[-1] in ("değil", "oturmuyor")
            clues.append(("ne" if neg else "eq", w[0], w[1]))
        res = a.split("Sonuç: ")[1].rstrip(".").split(", ")
        sol = {r.split()[0]: r.split()[1] for r in res}
        vals = sorted(set(sol.values()))
        sols = _brute(names, vals, clues)
        assert sols == [sol], (q, a)
        assert ev == ("evde" in res[0])
    assert n > 100


def test_sira_unique_order():
    for s in range(200):
        got = sira(random.Random(s), PLAYERS)
        (q, a), = got[1]
        names = q.split("yarışında ")[1].split(" yarıştı")[0].split(", ")
        pairs = re.findall(r"(\w+), (\w+)'(?:dan|den|tan|ten) önce geldi", q)
        ok = [p for p in itertools.permutations(names) if all(p.index(x) < p.index(y) for x, y in pairs)]
        assert len(ok) == 1
        assert a.endswith(", ".join(f"{i + 1}. {p}" for i, p in enumerate(ok[0])) + ".")


def test_rows_from_records_pass_quality():
    d = {"yasam": [{"type": "yasam", "day": d_, "town": "Şafak", "who": {"name": "X Y", "age": 30, "job": "a"}, "sys": "oyun",
                    "v": {"kind": k, "seed": d_ * 7 + i, "players": PLAYERS[:4]}}
                   for i, k in enumerate(["anagram", "harf", "zincir", "kategori", "mantik", "sira"]) for d_ in range(1, 30)]}
    rows = oyun_rows(d, random.Random(1))
    assert len(rows) > 120 and {r["kind"] for r in rows} == {f"oyun-{k}" for k in ["anagram", "harf", "zincir", "kategori", "mantik", "sira"]}
    assert all(dialogs.clean_pair(q, a) for r in rows for q, a in r["turns"])
    assert all(r["training_allowed"] and r["license"] == "orion-kendi" for r in rows)
