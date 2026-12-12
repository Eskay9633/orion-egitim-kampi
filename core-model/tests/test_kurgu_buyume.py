"""Şehir büyüyor: Yenimahalle (2026-12-11)."""
import json
from collections import Counter
from pathlib import Path

from orion_core import kurgu_buyume as K
from orion_core import oz_sinav as O
from orion_core import sinav_salonu as S
from orion_core.veri_denetim import kusur

DATA = Path(__file__).parent / "data/ilce-yeni-ornek.json"


def _rows(n=20):
    d = json.loads(DATA.read_text(encoding="utf-8"))
    return K.buyume_rows(d[0] if isinstance(d, list) else d, n=n)


def test_growth_rows_are_clean_scoreable_and_owned_by_an_agent():
    rows = _rows()
    kinds = Counter(r["kind"] for r in rows)
    assert len(kinds) == len(K.MAKERS) and min(kinds.values()) >= 10
    for r in rows:
        assert kusur(r) is None
        it = S.item_of(r)
        assert it and S.score(it, r["turns"][-1][1]) == 1.0
        fam = S._family(r["kind"])
        assert fam == "ortak" or O.ALAN_AJAN[fam] in r["kind"]


def test_priority_never_exceeds_budget_and_forecast_says_it_is_a_forecast():
    for r in _rows():
        a = r["turns"][-1][1]
        if r["kind"] == "buyume-mike-oncelik":
            bud = int(r["bilgi"].split("bütçe ")[1].split(" ")[0])
            best = a.split("En çok kişiye dokunan: ")[1].split(" (")[0]
            costs = dict(x.split(": ")[0:2] for x in r["bilgi"].split(". ", 1)[1].rstrip(".").split("; "))
            assert sum(int(costs[b].split(" ")[0]) for b in best.split(" + ")) <= bud
        if r["kind"] == "buyume-chloe-egilim":
            assert "tahmin" in a
