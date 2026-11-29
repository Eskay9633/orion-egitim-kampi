"""Tur 27 (2026-11-30): a537836 ölçümünün açıkları — coin/yol genellemesi, hatırlatıcı mastarı, yeni söyleyiş ailesi."""
import json
import random
import re

from orion_core import datagen, grammar
from orion_core.protocol import validate_request


def test_acc_to_inf_inverts_inf_accusative():
    for inf in ["su içmek", "annemi aramak", "çöpü çıkarmak", "haftalık raporu göndermek"]:
        assert grammar.acc_to_inf(grammar.inf_accusative(inf)) == inf
    assert grammar.acc_to_inf("vitamin almayi") == "vitamin almak"
    assert grammar.acc_to_inf("toplantı") == "toplantı"


def test_reminder_targets_are_infinitive_not_accusative():
    # Önceden kaynağında "-meyi" geçen hatırlatıcıların ~%21'inde hedef de "-meyi" kalıyordu (aileler çelişiyordu)
    rng = random.Random(3)
    acc_src = bad = 0
    for _ in range(12000):
        e = datagen.t2c_example(rng, "train")
        t = json.loads(e["tgt"])
        if t.get("cmd") != "reminder.set" or not re.search(r"m[ae]y[ıi]\b", e["src"]):
            continue
        acc_src += 1
        if re.search(r"m[ae]y[ıi]$", t["args"].get("text", "")):
            bad += 1
    assert acc_src > 100
    assert bad / acc_src < 0.03


def test_coin_names_generalize_but_heldout_stay_heldout():
    rng = random.Random(9)
    seen = set()
    for _ in range(4000):
        tr, args = datagen.g_alert(rng, "train", False, False) if rng.random() < 0.5 else datagen.g_crypto(rng, "train", False, False)
        if "coin" in args:
            seen.add(args["coin"])
    assert len(seen) > 40
    held = set(datagen._split(datagen.COINS, "test_iid"))
    assert not (seen & held), "test_iid'nin ayrılmış coinleri eğitime sızmamalı"


def test_repo_paths_generalize():
    rng = random.Random(4)
    paths = {datagen.g_code_repo(rng, "train", False, False)[1].get("path") for _ in range(600)} - {None}
    assert len(paths) > 30


def test_tur27_family_valid_and_fenced():
    rng = random.Random(27)
    cmds = set()
    for _ in range(1500):
        cmd, tr, args = datagen._gap_tur27(rng)
        validate_request({"v": 1, "id": "g", "cmd": cmd, "args": args})
        cmds.add(cmd)
        if cmd == "note.search":
            assert args["query"] in tr
        if cmd == "web.read":
            assert args["url"] in tr and " " not in args["url"]
    assert {"app.list", "self.advise", "calendar.list", "note.search", "image.analyze", "app.open", "mail.check",
            "web.search", "web.read", "provider.discover"} <= cmds
