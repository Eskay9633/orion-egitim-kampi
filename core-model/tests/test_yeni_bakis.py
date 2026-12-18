"""Öz sınavda çapa ve yeni bakış (2026-12-18, sahibin kararı)."""
import json
import random
from collections import Counter
from pathlib import Path

from orion_core import oz_sinav as O
from orion_core import yeni_bakis as Y
from orion_core import kurgu_problem as K
from orion_core import sinav_salonu as S

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).parent / "data/ilce-yeni-ornek.json"


def _items():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    rows = K.problem_rows(d[0] if isinstance(d, list) else d)
    salon = S.build(rows, 20, random.Random(7))
    motor = [json.loads(x) for x in (ROOT / "shared/core-model/ajan-motor-sinavi.jsonl").read_text(encoding="utf-8").splitlines()]
    return O.ajan_sinavi(salon, O.kopru_items(motor), 120, 7)


def test_split_is_about_forty_sixty_per_agent_and_gold_is_untouched():
    base = _items()
    new = Y.uygula(base, seed=9000123)
    assert len(new) == len(base)
    for ag in {x["ajan"] for x in base}:
        mine = [x for x in new if x["ajan"] == ag]
        share = sum(x["bakis"] != "capa" for x in mine) / len(mine)
        assert 0.55 <= share <= 0.65, (ag, share)
    for a, b in zip(base, new):
        assert a["altin"] == b["altin"] and a["beklenen"] == b["beklenen"] and a.get("is") == b.get("is")
        if b["bakis"] == "capa":
            assert a["soru"] == b["soru"] and a.get("bilgi") == b.get("bilgi")
        else:
            assert (a["soru"], a.get("bilgi")) != (b["soru"], b.get("bilgi"))
        if b["bakis"] == "yeni-dagitici":
            assert a["bilgi"] in b["bilgi"] and not any(n in b["bilgi"].replace(a["bilgi"], "") for n in a["beklenen"])
    tips = Counter(x["bakis"] for x in new)
    assert {"capa", "yeni-soran", "yeni-dolayli", "yeni-yazim", "yeni-cerceve", "yeni-dagitici"} <= set(tips), tips
    assert Y.uygula(base, seed=9000123) == new  # aynı tohum aynı sınav; farklı koşu farklı soru
    assert Y.uygula(base, seed=9000124) != new


def test_gold_still_scores_full_and_report_splits_anchor_and_new():
    new = Y.uygula(_items(), seed=5)
    golds = [x["altin"] for x in new]
    rep = Y.karne(new, golds)
    assert rep["genel"]["capa"]["puan"] == 1.0 and rep["genel"]["yeni"]["puan"] == 1.0
    res = O.sonuc(new, ["" for _ in new], len(new), [])
    assert res["bakis"]["genel"]["yeni"]["puan"] == 0.0 and set(res["bakis"]["ajan"]) >= {"david", "mike"}


def test_new_view_phrasings_never_appear_in_training_generators():
    """Yeni bakış kalıpları eğitim kodunda geçerse sınav ölçtüğünü ezberletir"""
    src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "core-model/orion_core").glob("*.py")
                    if p.name != "yeni_bakis.py")
    for k in Y.KALIPLAR:
        core = k.replace("{q}", "").strip(" :;,").strip()
        assert core and core not in src, core
