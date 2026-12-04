"""Kasabalının telefon günü (2026-12-04): simülasyon istekleri → komut beyni örnekleri."""
import gzip
import json
import random
from collections import Counter

from orion_core import kurgu_telefon as T
from orion_core.protocol import validate_request

OWN = {"liste-ekle": "note.write", "liste-oku": "note.search", "takvim": "calendar.add", "hatirlat": "reminder.set",
       "hesap": "calc.eval", "eposta": "mail.check", "alarm-liste": "reminder.list"}
OTHER = {"calma-listesi", "muzik", "masa", "cihaz", "saat-soru", "film", "taksi", "hava-soru"}


def test_defter_exists_has_no_names_and_all_kinds():
    assert T.DEFTER.exists()
    rows = [json.loads(x) for x in gzip.open(T.DEFTER, "rt", encoding="utf-8")]
    assert len(rows) >= 10000
    kinds = Counter(r["req"]["k"] for r in rows)
    assert set(kinds) == set(OWN) | OTHER, kinds
    for r in rows[:2000]:
        assert set(r) == {"town", "req"}  # kişi adı yok


def test_every_request_realizes_to_valid_command_with_right_target():
    rng = random.Random(1)
    for r in T.defter()[:6000]:
        q = r["req"]
        cmd, tr, args = T.realize(q, rng, r["town"])
        validate_request({"v": 1, "id": "t", "cmd": cmd, "args": args})
        if q["k"] in OTHER:
            assert cmd == "ask" and args == {"question": tr}  # Orion'un işi değil: yeni komut yok, sohbete kalır
        else:
            assert cmd == OWN[q["k"]]


def test_contrast_pairs_share_words_but_not_command():
    rng = random.Random(4)
    own = T.realize({"k": "liste-ekle", "list": "alışveriş", "item": "süt"}, rng)
    song = T.realize({"k": "calma-listesi", "song": "Yayla Yolu", "list": "yolculuk"}, rng)
    assert own[0] == "note.write" and song[0] == "ask" and "liste" in own[1] and "liste" in song[1]
    cal = T.realize({"k": "takvim", "event": "veli toplantısı", "off": 1, "wd": 2, "hm": "18:30"}, random.Random(0))
    assert cal[0] == "calendar.add" and cal[2]["start"].endswith("@18:30")
    assert T.realize({"k": "masa", "venue": "Bağ Evi", "people": 4, "off": 1, "wd": 2, "hm": "19:00"}, rng)[0] == "ask"


def test_phrases_and_suffixes():
    assert T.clock_phrase("14:00") == "öğleden sonra 2'de" and T.clock_phrase("08:30") == "sabah 8:30'da"
    assert T.clock_phrase("16:00") == "öğleden sonra 4'te" and T.clock_phrase("19:00") == "akşam 7'de"
    assert T._case("Meydan Lokantası", "loc") == "Meydan Lokantası'nda" and T._case("Kocabaş Pide", "abl") == "Kocabaş Pide'den"
    assert T._case("Pınarbaşı Kebap", "loc") == "Pınarbaşı Kebap'ta"
    assert T._acc_inf("ilacını almak") == "ilacını almayı" and T._acc_inf("faturayı ödemek") == "faturayı ödemeyi"


def test_calc_expression_matches_sentence():
    rng = random.Random(9)
    for _ in range(200):
        q = {"k": "hesap", "qty": rng.randint(2, 5), "unit": "kg", "item": "domates", "price": rng.randint(10, 300)}
        cmd, tr, args = T.realize(q, rng)
        assert args["expr"] == f"{q['qty']}*{q['price']}"
