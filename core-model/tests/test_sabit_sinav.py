"""Sabit sınav (2026-12-20): simülasyon dışı, eğitime girmeyen, her oturumda aynı sorular"""
import re
from pathlib import Path

from orion_core.sabit_sinav import GRUPLAR, item_of, karne, yukle
from orion_core.sinav_salonu import score

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "shared/core-model/sabit-sinav.jsonl"


def test_every_group_is_present_and_ids_unique():
    rows = yukle(F)
    assert len(rows) >= 100
    assert {r["grup"] for r in rows} == set(GRUPLAR)
    assert len({r["id"] for r in rows}) == len(rows)
    assert len({(r["soru"], r.get("bilgi")) for r in rows}) == len(rows)


def test_gold_answers_score_full_and_empty_answers_score_zero():
    for r in yukle(F):
        it = item_of(r)
        assert score(it, r["altin"]) == 1.0, r["id"]
        assert score(it, "") == 0.0, r["id"]


def test_exam_file_is_never_read_by_training_code():
    """sınava çalıştırmamak için: yalnız sabit_sinav.py ve testler bu dosyanın adını bilir"""
    for p in (ROOT / "core-model/orion_core").glob("*.py"):
        if p.name != "sabit_sinav.py":
            assert "sabit-sinav" not in p.read_text(encoding="utf-8"), p.name
    for p in (ROOT / "tools/gelisim/.github/workflows").glob("*.yml"):
        t = p.read_text(encoding="utf-8")
        if "sabit-sinav" in t:
            assert p.name == "oz-sinav.yml" and "carpan" not in re.findall(r"sabit[^\n]*", t)[0]


def test_karne_counts_groups():
    rows = yukle(F)[:12]
    items = [item_of(r) for r in rows]
    res = karne(items, [r["altin"] for r in rows])
    assert res["genel"] == 1.0 and res["soru"] == 12
