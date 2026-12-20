"""Matematik, problem çözme, mantık, belge okuma (2026-12-20; O9 sabit sınavı karnesi)"""
import re
from collections import Counter

from orion_core import hesap_denetci
from orion_core.dialogs import fold
from orion_core.kurgu_matematik import AILELER, matematik_rows
from orion_core.sabit_sinav import SABIT, yukle

ROWS = matematik_rows({"seed": 7}) + matematik_rows({"seed": 1234})


def _words(t):
    return set(re.findall(r"\w+", fold(t)))


def test_every_family_fills_up():
    c = Counter(r["kind"].split("-")[0] for r in ROWS)
    for aile in AILELER:
        assert c[aile] >= 300, (aile, c[aile])


def test_rows_are_trainable_and_end_with_a_result():
    for r in ROWS:
        assert r["training_allowed"] is True
        q, a = r["turns"][0]
        assert "Sonuç:" in a, a
        assert r["kind"].split("-")[0] in AILELER


def test_arithmetic_is_checked_by_the_auditor():
    """cevaptaki her 'a op b = c' hesap denetçisinden geçer: denetçi düzeltecek bir şey bulmaz"""
    for r in ROWS:
        a = r["turns"][0][1]
        assert hesap_denetci.duzelt(a, r.get("bilgi", "")) == a, a


def test_no_question_copies_or_resembles_the_fixed_exam():
    sabit = yukle(SABIT)
    sw = [(_words(s["soru"]), s) for s in sabit]
    sb = {fold(s.get("bilgi") or "") for s in sabit} - {""}
    for r in ROWS:
        q = r["turns"][0][0]
        qw = _words(q)
        for w, s in sw:
            j = len(qw & w) / max(1, len(qw | w))
            assert j <= 0.5 or len(w) < 3, (q, s["soru"], j)
        assert fold(r.get("bilgi") or "") not in sb


def test_seed_changes_rows():
    a = {r["turns"][0][0] for r in matematik_rows({"seed": 1})}
    b = {r["turns"][0][0] for r in matematik_rows({"seed": 2})}
    assert len(a & b) < len(a) * 0.5
