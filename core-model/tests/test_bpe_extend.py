"""Tokenizer'ı sıfırlamadan genişletme (sahibin kararı 2026-12-13): eski parçalar aynı kalır, yeni parçalar sona eklenir."""
from pathlib import Path

from orion_core.bpe import BPE, FIRST_MERGE

TEXTS = ["Yarın sabah otobüs kaçta kalkıyor? Pazardan domates aldım, kiloyu 40 TL'ye verdiler."] * 20 + \
        ["Kütüphanedeki kitapları geri verdim. Belediyenin duyurusunu okudun mu?"] * 20


def test_extend_keeps_old_merges_and_shortens_text():
    old = BPE.train(TEXTS[:5], vocab_size=FIRST_MERGE + 30)
    new = old.extend(TEXTS, 60)
    assert new.merges[:len(old.merges)] == old.merges and new.pattern == old.pattern
    assert new.vocab_size == old.vocab_size + 60
    t = TEXTS[-1]
    assert new.decode(new.encode(t)) == t  # kayıpsız
    assert len(new.encode(t)) < len(old.encode(t))
    assert old.extend(TEXTS, 60).merges == new.merges  # deterministik


def test_shipped_chat_tokenizer_is_extended():
    p = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "sohbet-tokenizer.json"
    b = BPE.load(p)
    assert b.vocab_size == 17408  # 2026-12-28: sahibin onayıyla +1024 (eski 16 384'ün sırası korunur)
    t = "Yarın öğlen toplantıyı hatırlat, sonra Kocabaş'a giden otobüsün saatine bak."
    assert b.decode(b.encode(t)) == t
