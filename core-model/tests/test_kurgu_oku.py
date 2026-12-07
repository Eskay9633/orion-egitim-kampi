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
