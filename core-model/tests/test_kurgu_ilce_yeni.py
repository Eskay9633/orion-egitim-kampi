"""İlçenin yeni aileleri (2026-12-04): hava ve yol, ilçe ligi, iş ilanı, kooperatif kredisi."""
import re
import json
import random
from collections import Counter
from pathlib import Path

from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_ilce import hava_rows, is_rows, kredi_rows, lig_rows, yol_rows
from orion_core.kurgu_k2 import ROOM

D = json.loads((Path(__file__).parent / "data" / "ilce-yeni-ornek.json").read_text(encoding="utf-8"))
LOG = D["log"]
R = random.Random(4)
ROWS = hava_rows(D, R, 30) + yol_rows(D, R, 20) + lig_rows(D, R, 20) + is_rows(D, R, 20) + kredi_rows(D, R, 12)


def test_rows_well_formed_and_families_capped():
    kinds = Counter(r["kind"] for r in ROWS)
    assert {"hava-gun", "hava-yol", "ilce-yolkapali", "lig-mac", "lig-puan", "lig-lider", "is-ilan", "is-saat",
            "kredi-faiz", "kredi-taksit"} <= set(kinds), kinds
    for r in ROWS:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert 0 < len(r["bilgi"]) <= ROOM and r["q"] and r["a"]
    for fam in ("hava", "lig", "is", "kredi"):
        assert 0 < FAMILY_SHARE[fam] <= 0.05


def test_weather_is_sane_and_roads_follow_rule():
    road = D["road"]
    km = {t["name"]: t["km"] for t in D["towns"]}
    for x in (h for h in LOG if h["type"] == "hava"):
        for t in x["towns"]:
            assert t["min"] < t["max"] and -25 < t["min"] and t["max"] < 45
            assert (t["amount"] == 0) == (t["sky"] in ("güneşli", "bulutlu"))
            if t["sky"] == "karlı":
                assert t["min"] <= 0
    for y in (x for x in LOG if x["type"] == "yol"):
        assert km[y["town"]] >= road["minKm"]
        assert y["amount"] >= (road["snowCm"] if y["cause"] == "kar" else road["floodMm"])
    for b in (x for x in LOG if x["type"] == "otobus" and x.get("closed")):
        assert b["legs"] is None and b["closed"] in (b["from"], b["to"])
        assert any(y["day"] == b["day"] and y["town"] == b["closed"] for y in LOG if y["type"] == "yol")


def test_league_points_and_order():
    L = D["league"]
    order = [t["name"] for t in D["towns"]]
    weeks = [x for x in LOG if x["type"] == "lig"]
    assert any(x["final"] for x in weeks)
    for x in weeks:
        assert len(x["matches"]) == len(order) // 2
        for r in x["table"]:
            assert r["o"] == r["g"] + r["b"] + r["m"] == x["round"]
            assert r["p"] == r["g"] * L["win"] + r["b"] * L["draw"]
        key = [(-r["p"], -(r["ag"] - r["yg"]), -r["ag"], order.index(r["town"])) for r in x["table"]]
        assert key == sorted(key)
        assert sum(r["ag"] for r in x["table"]) == sum(r["yg"] for r in x["table"])
    # Her sezon her takım diğer her takımla bir içeride, bir dışarıda
    for s in {x["season"] for x in weeks}:
        pairs = Counter((m["home"], m["away"]) for x in weeks if x["season"] == s for m in x["matches"])
        if sum(1 for x in weeks if x["season"] == s) == L["rounds"]:
            assert len(pairs) == len(order) * (len(order) - 1) and set(pairs.values()) == {1}


def test_loans_are_simple_interest():
    for x in (k for k in LOG if k["type"] == "kredi"):
        assert x["interest"] == round(x["amount"] * x["rate"] / 100 * x["months"])
        assert x["total"] == x["amount"] + x["interest"]
        assert abs(x["installment"] * x["months"] - x["total"]) < x["months"] * 0.01
    for r in (r for r in ROWS if r["kind"].startswith("kredi")):
        assert "faiz" in r["a"]


def test_job_answers_match_record():
    for r in (r for r in ROWS if r["kind"] == "is-ilan" and "kaç kişi" in r["q"]):
        n = int(re.search(r"(\d+) (?:kişi|başvuru)", r["a"]).group(1))
        names = r["bilgi"].split("Başvuranlar: ")[1].split(". İşe")[0].split(", ")
        assert n == len(names)
    for r in (r for r in ROWS if r["kind"] in ("is-yok", "lig-yok")):
        assert "uydurmam" in r["a"]
