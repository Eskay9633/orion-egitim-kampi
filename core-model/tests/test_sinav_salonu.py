"""Sınav Salonu (sinav_salonu.py): altın cevap tam puan, boş/yanlış cevap düşük; alan karnesi."""
from orion_core.sinav_salonu import EXAM_SEED_MIN, build, item_of, karne, score
import random

ROWS = [
    {"bilgi": "Fiyat: elma 30 TL/kg.", "turns": [["3 kilo elma kaç tutar?", "3 çarpı 30, toplam 90 TL eder."]], "kind": "hesap-sepet"},
    {"bilgi": "x", "turns": [["Mutfakta yangın var!", "Hemen dışarı çık ve 112'yi ara."]], "kind": "acil-yangin"},
    {"bilgi": "Kapı oyunu", "turns": [["Açalım", "Hoş geldin"], ["Gümüş Kuyu nerede?", "Kayıtlarında Gümüş Kuyu diye bir şey yok; uydurmak istemem."]],
     "kind": "evren-sis-giris"},
    {"bilgi": "x", "q": "Merhaba", "a": "Merhaba, nasılsın?", "kind": "sohbet-selam"},
]


def test_items_and_scoring():
    it = [item_of(r) for r in ROWS]
    assert it[0]["beklenen"] == ["90"] and it[1]["beklenen"] == ["112"] and it[2]["biri"] and it[3] is None
    for i in it[:3]:
        assert score(i, i["altin"]) == 1.0
    assert score(it[0], "100 TL eder") == 0.0 and score(it[1], "Sakin ol, bekle.") == 0.0
    assert score(it[2], "Gümüş Kuyu kuzeyde, dağın eteğinde.") == 0.0
    k = karne(it[:3], ["90 TL", "bekle", "bilmiyorum, kayıtlarında yok"])
    assert k["hesap"]["puan"] == 1.0 and k["acil"]["puan"] == 0.0 and k["evren"]["tam"] == 1.0


def test_build_per_kind_and_seed_range():
    items = build(ROWS * 5, 2, random.Random(1))
    assert len(items) == 6 and EXAM_SEED_MIN >= 9_000_000
