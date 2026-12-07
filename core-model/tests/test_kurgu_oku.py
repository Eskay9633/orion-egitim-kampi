"""Önce oku, sonra hesapla (2026-12-07): 1. tur Bilgi'deki sayıları aynen okur, 2. tur asıl soru; sınava girmez."""
import json
import random
import re
from pathlib import Path

from orion_core import kurgu_ilce, kurgu_k2
from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_oku import oku_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import build

DATA = Path(__file__).parent / "data"


def _rows():
    t = json.loads((DATA / "kasaba2-ornek.json").read_text())
    d = json.loads((DATA / "ilce-yeni-ornek.json").read_text())
    return kurgu_k2.k2_rows(t, random.Random(1)) + kurgu_ilce.ilce_rows(d, random.Random(2))


def test_oku_rows_read_numbers_from_bilgi():
    base = _rows()
    out = oku_rows(base)
    kinds = {r["kind"] for r in out}
    assert {"hava-oku", "lig-oku", "siparis-oku", "turizm-oku"} <= kinds
    orig = {(r["bilgi"], r["q"]): r["a"] for r in base if "q" in r}
    for r in out:
        fam = r["kind"].split("-")[0]
        assert fam in FAMILY_SHARE and fam in ALAN_AJAN and r["training_allowed"] is True
        (q1, a1), (q2, a2) = r["turns"]
        assert orig[(r["bilgi"], q2)] == a2  # asıl cevap değişmez
        for n in re.findall(r"-?\d+", a1):  # okunan her sayı Bilgi'de yazılı
            assert re.search(rf"(?<![\d-]){re.escape(n)}(?!\d)", r["bilgi"]), (n, r["bilgi"])


def test_oku_deterministic_and_not_in_exam():
    base = _rows()
    a, b = oku_rows(base), oku_rows(list(base))
    assert a == b
    items = build(base + a, 50, random.Random(0))
    assert not any(it["tur"].endswith("-oku") for it in items)


def test_turizm_sure_variants_differ_and_are_read():
    """Oturum 1→2 setinde turizm-sure 9 satırdı (rotalar sabit): grup türü hızı değiştirir, cevap hesapla tutar."""
    import random
    from orion_core import kurgu_k2
    from orion_core.kurgu_oku import oku_rows
    town = {"regions": [{"id": "r1", "name": "Kızılkaya", "rules": ["Av yasak."]}],
            "turizm": [{"region": "r1", "type": "tur", "month": m, "day": d, "adults": a, "students": 0, "children": 0,
                        "route": {"name": "Şelale yolu", "km": 12, "pace": 4, "note": "yürüyüş"}, "hours": 3}
                       for m, d, a in [(3, 1, 2), (4, 5, 3), (5, 9, 4), (6, 2, 5), (7, 7, 6), (8, 8, 7)]]}
    rows = [r for r in kurgu_k2.turizm_rows(town, random.Random(1)) if r["kind"] == "turizm-sure"]
    texts = {r["bilgi"] for r in rows}
    assert len(texts) >= 3, texts
    for r in rows:
        km, pace = re.search(r"rotası (\d+(?:,\d+)?) km; .*? (\d+(?:,\d+)?) km ilerler", r["bilgi"]).groups()
        h = float(km.replace(",", ".")) / float(pace.replace(",", "."))
        got = float(re.search(r"[=≈] (\d+(?:,\d+)?) saat", r["a"]).group(1).replace(",", "."))
        assert abs(h - got) <= 0.05, (r["bilgi"], r["a"])
    oku = [o for o in oku_rows([dict(r) for r in rows] * 4) if o["kind"] == "turizm-oku"]
    assert oku and all("km" in o["turns"][0][1] for o in oku)
