"""Kasaba komutları (2026-12-01): simülasyon işlerinden doğal istek → protokol komutu."""
import random

from orion_core import datagen, kasaba_komut as kk
from orion_core.protocol import validate_request


def test_examples_validate_and_cover_commands():
    rng = random.Random(1)
    seen = set()
    for _ in range(600):
        cmd, tr, args = kk.kasaba_example(rng, datagen._dat)
        validate_request({"v": 1, "id": "t", "cmd": cmd, "args": args})
        seen.add(cmd)
        assert "Arin" not in tr and "Orion" not in tr
        if cmd == "calc.eval":
            a, b = args["expr"].split("*")
            assert a in tr and b in tr
        if cmd in ("calendar.add", "reminder.set"):
            when = args.get("start") or args["at"]
            day = when.split("@")[0]
            assert any(code == day and w in tr.lower() for w, code in kk.DAYS)
        if cmd == "msg.reply":
            assert tr.split(args["contact"])[0] in ("", "Zoe, ") and args["say"] in tr
    assert seen == {"calendar.add", "reminder.set", "msg.reply", "note.write", "research.start", "calc.eval"}


def test_default_off_does_not_touch_stream():
    assert datagen.KASABA_FRAC == 0.0  # açmak sahibin kararı (yeni tur)


def test_on_produces_kasaba_rows_outside_exam_fence():
    old = datagen.KASABA_FRAC
    try:
        datagen.KASABA_FRAC = 1.0
        rng = random.Random(4)
        rows = [datagen.t2c_example(rng, "train")["src"] for _ in range(50)]
        assert sum(1 for t in rows if "toplantı" in t or "teslimi" in t or "liradan" in t or "cevap" in t or "not" in t or "araştır" in t) >= 40
        assert not any(datagen._fenced(t) for t in rows)
        # sınav kümelerine hiç girmez
        rng = random.Random(4)
        tests = [datagen.t2c_example(rng, "test_iid")["src"] for _ in range(200)]
        assert not any("liradan kaç eder" in t for t in tests)
    finally:
        datagen.KASABA_FRAC = old
