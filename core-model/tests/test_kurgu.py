"""Kurgu kasaba diyalogları (2026-11-30): biçim, Bilgi satırı sınırı, cevabın metinden çıktığı, uydurmama."""
import gzip
import json
import random

from orion_core import kurgu
from orion_core.knowledge_line import MAX_LINE, PREFIX


def _town():
    acts = [
        {"who": "Ali Kaya", "to": "Ece Demir", "act": "suçluyor", "kind": "Accuse", "said": "Bu işin arkasında sen varsın.", "intent": "neutral"},
        {"who": "Ece Demir", "to": "Ali Kaya", "act": "karşı çıkıyor", "kind": "Disagree", "said": "Katılmıyorum.", "intent": "truthful"},
    ]
    scenes = [{"day": d, "phase": "sabah", "type": "çatışma", "place": "Liman", "people": ["Ali Kaya", "Ece Demir"], "acts": acts}
              for d in range(1, 30)]
    return {"town": "T", "seed": 0, "phases": 120,
            "districts_start": [], "districts_end": [{"name": "Liman", "prosperity": 0.6, "unrest": 0.3},
                                                   {"name": "Sanayi Mah.", "prosperity": 0.5, "unrest": 0.4}],
            "agents": [{"name": "Ali Kaya", "job": "Liman İşçisi", "story": "Limanda çalışır.", "goal": "Limanı büyütmek",
                        "secret_goal": "Rakibini işten attırmak", "alive": True},
                       {"name": "Ece Demir", "job": "Gazeteci", "story": "Yerel gazetede yazar.", "goal": "Gerçeği yazmak",
                        "secret_goal": "Belediyeyi ele geçirmek", "alive": True}],
            "scenes": scenes,
            "rels": [{"from": "Ece Demir", "to": "Ali Kaya", "type": "Enemy", "trust": -0.6, "affinity": -0.6}],
            "events": [{"phase": 9, "day": 3, "kind": "birth-occurred", "text": "Yeni bir vatandaş doğdu: Ada Kaya"}]}


def test_rows_are_well_formed_and_fit_knowledge_line():
    rows = kurgu.town_rows(_town(), random.Random(1))
    assert rows
    for r in rows:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert len(PREFIX + r["bilgi"]) <= MAX_LINE
        assert r["q"] and r["a"]


def test_secret_goal_never_in_context_or_answer():
    for r in kurgu.town_rows(_town(), random.Random(2)):
        for secret in ("Rakibini işten attırmak", "Belediyeyi ele geçirmek"):
            assert secret not in r["bilgi"] and secret not in r["a"]


def test_who_answers_come_from_context():
    for r in kurgu.town_rows(_town(), random.Random(3)):
        if r["kind"] == "sahne-kim":
            quoted = r["a"].split("«", 1)[1].split("»", 1)[0]
            assert quoted in r["bilgi"]


def test_relation_reason_lists_hostile_acts():
    rows = [r for r in kurgu.relation_rows(_town(), random.Random(4)) if r["kind"] == "iliski-neden"]
    assert rows and "neden kötü" in rows[0]["q"] and "suçluyor" in rows[0]["a"]


def test_build_writes_gz_and_respects_limit(tmp_path):
    src = tmp_path / "k.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_town(), ensure_ascii=False) + "\n")
    st = kurgu.build(src, tmp_path / "out.jsonl.gz", limit=20)
    assert 0 < st["toplam"] <= 20
