"""Tur 28 (2026-11-30): 770k modelinin gerçek cümle yanlış işleri — nadir sözcük/sohbet → ask, desteklenmeyen istek
→ ask, gönderen adı ekinden ayrılır, sözle sayı, metinsiz "N dakika sonra hatırlat" → sayaç."""
import random

from orion_core import datagen
from orion_core.protocol import validate_request


def test_number_words():
    assert datagen.tr_number_words(210) == "iki yüz on"
    assert datagen.tr_number_words(100) == "yüz"
    assert datagen.tr_number_words(7) == "yedi"
    assert datagen.tr_number_words(95) == "doksan beş"


def test_ablative_harmony_and_hardening():
    assert datagen.tr_ablative("zerrin") == "zerrin'den"
    assert datagen.tr_ablative("burak") == "burak'tan"
    assert datagen.tr_ablative("mehmet") == "mehmet'ten"
    assert datagen.tr_ablative("Ayşe") == "Ayşe'den"
    assert datagen.tr_ablative("oğuz") == "oğuz'dan"


def test_tur28_valid_fenced_and_consistent():
    rng = random.Random(28)
    cmds = set()
    for _ in range(2000):
        cmd, tr, args = datagen._gap_tur28(rng)
        validate_request({"v": 1, "id": "g", "cmd": cmd, "args": args})
        cmds.add(cmd)
        if cmd == "mail.check":
            assert args["query"] in tr and tr.split("'")[0].endswith(args["query"])
        if cmd == "ask":
            assert args["question"] in tr
        if cmd == "calc.eval":
            assert eval(args["expr"]) is not None  # noqa: S307 — yalnız rakam ve işleç
    assert cmds == {"ask", "mail.check", "calc.eval", "timer.start"}


def test_realgap_includes_tur28():
    rng = random.Random(1)
    seen = {datagen.realgap_example(rng)[1] for _ in range(3000)}
    assert any("tanımına bak" in s or "ne demek" in s for s in seen)
