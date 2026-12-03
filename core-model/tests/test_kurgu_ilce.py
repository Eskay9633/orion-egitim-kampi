"""İlçe veri ailesi (otobüs, ücret, göç, nüfus, bütçe, oy, pazar, gazete, eczane, hastane) ve havuz seçimi."""
import json
import random
import re
from collections import Counter
from pathlib import Path

from orion_core.kurgu import select
from orion_core.kurgu_ilce import _m, _sfx, ilce_rows
from orion_core.kurgu_k2 import ROOM

D = json.loads((Path(__file__).parent / "data" / "ilce-ornek.json").read_text(encoding="utf-8"))
ROWS = ilce_rows(D, random.Random(2))
TOWN = {t["name"]: t for t in D["towns"]}


def _of(kind):
    rows = [r for r in ROWS if r["kind"] == kind]
    assert rows, kind
    return rows


def test_rows_well_formed():
    kinds = Counter(r["kind"] for r in ROWS)
    assert len(kinds) >= 11
    for r in ROWS:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert 0 < len(r["bilgi"]) <= ROOM and r["q"] and r["a"]


def test_record_trips_follow_timetable():
    """Kaydedilen her yolculuk çizelgeden yeniden hesaplanır: ilk uygun sefer, süre, aktarma payı"""
    bus = D["bus"]
    for x in (t for t in D["log"] if t["type"] == "otobus" and t["legs"]):
        now = _m(x["want"])
        for leg in x["legs"]:
            line = TOWN[leg["to"]] if TOWN[leg["from"]]["center"] else TOWN[leg["from"]]
            deps = [_m(s) for s in line["departures"]]
            assert _m(leg["dep"]) == min(d for d in deps if d >= now)
            assert _m(leg["arr"]) - _m(leg["dep"]) == line["minutes"]
            now = _m(leg["arr"]) + bus["transferMin"]


def test_bus_answers_use_record_times():
    for r in _of("ilce-otobus"):
        for t in re.findall(r"\b\d\d:\d\d\b", r["a"]):
            assert t in r["bilgi"] or any(abs(_m(t) - _m(s)) <= 60 for s in re.findall(r"\b\d\d:\d\d\b", r["bilgi"]))
    for r in _of("ilce-sefer-yok"):
        assert "son sefer" in r["bilgi"] and "yarın" in r["a"]


def test_fares_add_up():
    for r in _of("ilce-ucret"):
        total = float(re.search(r"toplam ([\d,]+) TL", r["a"]).group(1).replace(",", "."))
        f = sum(10 + int(k) for k in re.findall(r"(\d+) km", r["bilgi"]))
        assert total == (f / 2 if "öğrenci" in r["q"] else f)


def test_pharmacy_rotation():
    names = [t["name"] for t in D["towns"]]
    for r in _of("ilce-eczane"):
        day = int(re.match(r"(\d+)\. gün", r["q"]).group(1))
        assert r["a"].endswith(names[(day - 1) % len(names)] + ".")


def test_budget_shares_are_exact():
    for m in (x for x in D["log"] if x["type"] == "meclis"):
        for s in m["shares"]:
            assert s["popPart"] == 450_000 * s["pop"] // m["totalPop"]
            assert s["total"] == s["popPart"] + s["equalPart"] + s["projectPart"]
        assert sum(s["total"] for s in m["shares"]) + m["remainder"] == m["budget"]
        assert sum(1 for s in m["shares"] if s["projectPart"]) == 1


def test_tie_goes_to_larger_town():
    ties = [m for m in D["log"] if m["type"] == "meclis" and m["tie"]]
    assert ties
    for m in ties:
        tally = Counter(v["vote"] for v in m["votes"])
        top = max(tally.values())
        tied = [t for t, c in tally.items() if c == top]
        pop = {s["town"]: s["pop"] for s in m["shares"]}
        assert m["winner"] in tied and pop[m["winner"]] == max(pop[t] for t in tied)


def test_missing_things_are_not_invented():
    for r in _of("ilce-yok"):
        assert "uydurmam" in r["a"]


def test_time_suffixes():
    assert [_sfx(t, "loc") for t in ("10:45", "10:30", "11:00", "10:40", "13:00", "22:09")] == \
        ["10:45'te", "10:30'da", "11:00'de", "10:40'ta", "13:00'te", "22:09'da"]


def test_select_gives_small_kinds_a_share():
    big = [{"bilgi": f"b{i}", "q": "q", "a": "a", "kind": "sahne-x"} for i in range(5000)]
    small = [{"bilgi": f"s{i}", "q": "q", "a": "a", "kind": "ilce-x"} for i in range(50)]
    kept, per, _ = select(big + small + small, 1000, random.Random(1))
    assert per["ilce-x"] == 50  # tekrar edenler bir kez, hepsi alınır
    assert len(kept) == 170  # sahne-x tür payıyla (%12) sınırlı
