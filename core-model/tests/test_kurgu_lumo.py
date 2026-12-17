"""2026-12-17 Lumo'nun sözü: her altın cevap telefondaki LumoFriend.polished denetiminden geçer; soru aynı."""
import random
import re
from pathlib import Path

import pytest

from orion_core import dialogs
from orion_core.kurgu_lumo import LUMO_Q, lumo_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import item_of, score

# Açık depoda (orion-egitim-kampi) telefon kodu yok: o yalnız Jarvis'te karşılaştırılır
KT_PATH = Path(__file__).parents[2] / "orion-core/src/main/kotlin/dev/orion/core/lumo/LumoFriend.kt"
KT = KT_PATH.read_text(encoding="utf-8") if KT_PATH.exists() else None
NUM = re.compile(r"\d+(?:[.,:]\d+)*")
WORD = re.compile(r"[^\W\d_][^\W\d_'’]*(?:['’][^\W\d_]+)?")
QUOTED = re.compile(r'"[^"]{1,120}"')
SENT = re.compile(r"(?<=[!?…])\s+|(?<=[^0-9]\.)\s+")


def polished_ok(template: str, g: str) -> bool:
    """LumoFriend.polished'ın Python eşi (ciddi konu denetimi hariç: ailede ciddi olay yok)"""
    sents = [s for s in SENT.split(g.strip()) if s.strip()]
    g2 = " ".join(sents[:2]).strip()
    if g2 != g.strip() or not 12 <= len(g2) <= 160:
        return False
    if not set(NUM.findall(g2)) <= set(NUM.findall(template)):
        return False
    if any(q not in g2 for q in QUOTED.findall(template)):
        return False
    known = {re.split("['’]", w)[0] for w in WORD.findall(template)} | {"Lumo", "Orion"}
    for s in sents[:2]:
        for i, w in enumerate(WORD.findall(s)):
            bare = re.split("['’]", w)[0]
            if w[0].isupper() and (i > 0 or bare != w) and bare not in known:
                return False
    return True


@pytest.mark.skipif(KT is None, reason="telefon kodu bu depoda yok")
def test_question_matches_phone():
    assert f'POLISH_Q = "{LUMO_Q}"' in KT


def test_rows_pass_phone_checker():
    rows = []
    for seed in range(1, 6):
        rows += lumo_rows({"seed": seed}, n=30)
    assert {r["kind"] for r in rows} == {f"lumo-soz-{k}" for k in ("oyun", "takvim", "hatirlatma", "kavanoz", "vera")}
    for r in rows:
        assert r["training_allowed"] is True and r["bilgi"].startswith("Olay: ")
        (q, a), = r["turns"]
        assert q == LUMO_Q and dialogs.clean_pair(q, a)
        tpl = r["bilgi"][len("Olay: "):]
        assert polished_ok(tpl, a), (tpl, a)
        assert a != tpl  # kalıbın kopyası değil, kendi sözü


def test_exam_scores_lumo():
    assert ALAN_AJAN["lumo"] == "emma"
    rows = lumo_rows({"seed": 3}, n=10)
    for r in rows:
        it = item_of(r)
        assert it and it["alan"] == "lumo" and score(it, it["altin"]) == 1.0
        assert score(it, "Merhaba!") < 1.0
