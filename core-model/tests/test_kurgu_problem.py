"""Problem çözme aileleri ve bölümlü ajan sınavı (2026-12-11)."""
import json
import re
import random
from collections import Counter
from pathlib import Path

from orion_core import kurgu_problem as K
from orion_core import oz_sinav as O
from orion_core import sinav_salonu as S
from orion_core.kopru import cagri
from orion_core.veri_denetim import kusur

DATA = Path(__file__).parent / "data/ilce-yeni-ornek.json"
TYPES = ("plan", "eksik", "tamamla", "karar", "hata", "sonuc")


def _rows(n=6):
    d = json.loads(DATA.read_text(encoding="utf-8"))
    return K.problem_rows(d[0] if isinstance(d, list) else d, n=n)


def test_every_agent_gets_every_problem_type_in_its_own_motor():
    rows = _rows()
    kinds = Counter(r["kind"] for r in rows)
    for ag in K.AGENTS:
        for t in TYPES:
            assert kinds[f"problem-{ag}-{t}"] > 0, (ag, t)
    for r in rows:
        if r["kind"].startswith("problem-"):
            ag = r["kind"].split("-")[1]
            assert K.MOTOR[ag] in r["turns"][-1][1]  # cevap ajanın kendi motoruyla
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"


def test_problem_rows_pass_the_data_audit_and_arithmetic_is_explicit():
    rows = _rows()
    assert all(kusur(r) is None for r in rows)


def test_missing_info_is_asked_not_invented():
    for r in _rows():
        if r["kind"].endswith("-eksik"):
            a = r["turns"][0][1]
            assert "gerekiyor" in a and "Uydurmam" in a
            # sayı uydurmaz: cevaptaki her sayı Bilgi'de yazılı (2026-12-28: bilinen sayıyı anabilir)
            assert all(n in r["bilgi"] for n in re.findall(r"\d+", a.replace(".", ""))), a
        if r["kind"].endswith("-tamamla"):
            assert len(r["turns"]) == 2 and "=" in r["turns"][1][1]


def test_decision_never_picks_an_option_over_the_limit():
    for r in _rows():
        if r["kind"].endswith("-karar"):
            a = r["turns"][0][1]
            chosen = a.split("Seçim ")[1].split(";")[0]
            assert f"{chosen} " in a and "elenir" in a
            assert not any(p.startswith(chosen + " ") and "elenir" in p for p in a.split("; "))


def test_error_hunt_points_to_the_wrong_step():
    for r in _rows():
        if r["kind"].endswith("-hata"):
            a = r["turns"][0][1]
            assert "adım yanlış" in a and "Doğru sonuç" in a


def test_joint_problems_chain_two_agents_through_the_bridge():
    rows = [r for r in _rows() if r["kind"].startswith("ortak-")]
    assert {r["kind"] for r in rows} == {f.__name__.replace("_ortak_", "ortak-").replace("_", "-") for f in K.ORTAK}
    for r in rows:
        ags = K.ortak_ajanlar(r["kind"])
        assert len(ags) >= 2
        assert r["bilgi"].split(". ", 1)[1].startswith("Sonuç: ")  # ilk ajanın sonucu köprü satırıyla gelir
        assert cagri(r["turns"][0][1]) is None  # zincir sohbet cevabıdır; iş satırı yok


def test_exam_is_split_per_agent_into_own_bridge_and_joint():
    rows = _rows(n=20)
    items = S.build(rows, 20, random.Random(7))
    assert {i["alan"] for i in items} >= {f"problem-{a}" for a in K.AGENTS} | {"ortak"}
    kop = O.kopru_items([json.loads(x) for x in (Path(__file__).resolve().parents[2] /
                         "shared/core-model/ajan-motor-sinavi.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()])
    ex = O.ajan_sinavi(items, kop)
    per = Counter(x["ajan"] for x in ex)
    assert set(per) == set(O.AJANLAR) and min(per.values()) >= O.PER_AGENT
    for x in ex:
        b = O.bolum_of(x)
        assert x["ajan"] in O.ajanlari(x) if b == "ortak" else O.ALAN_AJAN[x["alan"]] == x["ajan"]
    for ag in O.AJANLAR:  # her ajan üç bölümden de soru alır
        assert {O.bolum_of(x) for x in ex if x["ajan"] == ag} == {"kendi", "kopru", "ortak"}
    res = O.sonuc(ex, [x["altin"] for x in ex], len(ex), [])
    assert all(res["bolum"][ag][b]["puan"] == 1.0 for ag in O.AJANLAR for b in ("kendi", "kopru", "ortak"))
    empty = O.sonuc(ex, [""] * len(ex), len(ex), [])
    assert all(v["puan"] == 0.0 for ag in O.AJANLAR for v in empty["bolum"][ag].values())
    # ortak soru katılan her ajanın karnesine sayılır
    joint = [x for x in ex if x["alan"] == "ortak"]
    assert sum(res["bolum"][ag]["ortak"]["n"] for ag in O.AJANLAR) == sum(len(O.ajanlari(x)) for x in joint)


def test_missing_info_question_rewards_asking_not_numbers():
    rows = [r for r in _rows() if r["kind"].endswith("-eksik")]
    it = S.item_of(rows[0])
    assert it and S.score(it, it["altin"]) == 1.0
    assert S.score(it, "Sonuç 42.") == 0.0
