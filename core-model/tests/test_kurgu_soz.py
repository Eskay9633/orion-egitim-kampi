"""Söyleyiş çeşitliliği (kurgu_soz.py): yalnız kullanıcı sözü değişir; sayı, saat, ad ve cevap aynen kalır."""
import random
import re

from orion_core.kurgu_soz import persona, vary, vary_row

QS = ["Kocabaş otobüsünün son seferi kaçta?", "Bugün en yüksek 24 derece olacakmış, değil mi?",
      "Pazarda elma 30 lira, doğru mu?", "Kütüphanede Son Liman diye bir kitap var mı?",
      "Şafak merkezde 08:15'te olmam lazım. Kocabaş kasabasından kaçtaki otobüse binmeliyim?"]


def _caps(s):
    return {w for w in re.findall(r"\w+", s) if w[:1].isupper()} - {"Merhaba", "Orion", "Bir", "Kusura", "Selam", "Pardon",
                                                                     "Evladım", "Yavrum", "Hayırlı", "Bana", "Teşekkürler", "Lütfen",
                                                                     "Şimdiden", "Söyler", "Allah", "Gözüm", "Bugün", "Pazarda",
                                                                     "Kütüphanede", "İlk"}


def test_persona():
    assert (persona(18), persona(40), persona(70), persona(None)) == ("genc", "orta", "yasli", "orta")


def test_numbers_and_names_kept():
    changed = 0
    for s in range(400):
        q = QS[s % len(QS)]
        age = [17, 40, 72][s % 3]
        v = vary(q, age, random.Random(s))
        changed += v != q
        assert re.findall(r"\d+", v) == re.findall(r"\d+", q)
        low = v.lower()
        for name in _caps(q):
            assert name.lower() in low or name.lower().translate(str.maketrans("çğıöşü", "cgiosu")) in low, (q, v)
    assert changed > 200


def test_answers_untouched_and_quality_kept():
    row = {"bilgi": "x", "turns": [[q, "Cevap aynı kalır, bilgiye göre söylüyorum."] for q in QS], "kind": "k"}
    for s in range(50):
        out = vary_row(row, 70, random.Random(s))
        assert [a for _, a in out["turns"]] == [a for _, a in row["turns"]] and out["bilgi"] == "x"
    assert vary_row(None, 30, random.Random(1)) is None


def test_young_style_differs_from_old():
    young = [vary(QS[0], 17, random.Random(s), p=1.0) for s in range(100)]
    old = [vary(QS[0], 75, random.Random(s), p=1.0) for s in range(100)]
    assert any(y[:1].islower() for y in young) and not any(o[:1].islower() for o in old)
