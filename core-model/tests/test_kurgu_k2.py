"""Kasaba 2.0 veri aileleri (yarışma, TV, arşiv, turizm, sipariş): biçim, sığma, kesin cevaplar."""
import json
import random
import re
from collections import Counter
from pathlib import Path

from orion_core.kurgu_k2 import ROOM, k2_rows

TOWN = json.loads((Path(__file__).parent / "data" / "kasaba2-ornek.json").read_text(encoding="utf-8"))


def _rows(seed=1):
    return k2_rows(TOWN, random.Random(seed))


def test_rows_are_well_formed_and_fit():
    rows = _rows()
    assert len(rows) > 100
    for r in rows:
        assert set(r) == {"bilgi", "q", "a", "source", "kind", "license", "training_allowed"}
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert 0 < len(r["bilgi"]) <= ROOM
        assert r["q"].strip() and r["a"].strip()


def test_all_five_families_present():
    fams = Counter(r["kind"].split("-")[0] for r in _rows())
    assert {"yarisma", "tv", "arsiv", "turizm", "siparis"} <= set(fams)


def test_deterministic():
    assert _rows(7) == _rows(7)


def test_trap_questions_answer_pass():
    for r in (x for x in _rows() if x["kind"] == "yarisma-pas"):
        assert "pas" in r["a"].lower() and "uydurmam" in r["a"].lower()


def test_correction_uses_truth():
    rows = [x for x in _rows() if x["kind"] == "tv-duzeltme"]
    assert rows
    for r in rows:
        truth = re.search(r"doğrusu “([^”]+)”", r["bilgi"]).group(1)
        assert truth in r["a"] and "düzelt" in r["a"].lower()


def test_order_totals_are_arithmetic():
    rows = [x for x in _rows() if x["kind"] == "siparis-toplam"]
    assert rows
    for r in rows:
        sub = sum(int(q) * int(p) for q, p in re.findall(r"(\d+) [^,(]+?\((?:kilosu|tanesi|litresi|paketi) (\d+) TL\)", r["bilgi"]))
        ship = 0 if sub >= 300 else 30
        tail = f"toplam {sub} + {ship} = {sub + ship} TL." if ship else f"toplam {sub} TL."
        assert r["a"].endswith(tail), (r["bilgi"], r["a"])


def test_archive_missing_day_is_not_invented():
    for r in (x for x in _rows() if x["kind"] == "arsiv-yok"):
        day = re.match(r"(\d+)\. gün", r["q"]).group(1)
        assert f"{day}. gün —" not in r["bilgi"]
        assert "yok" in r["a"]


def test_hunt_answers_follow_rules():
    for r in (x for x in _rows() if x["kind"] == "turizm-av"):
        if "Savana" in r["bilgi"] or "koruma altında" in r["a"]:
            assert r["a"].startswith("Hayır")
