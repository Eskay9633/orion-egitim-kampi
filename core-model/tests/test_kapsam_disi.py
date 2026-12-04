"""Kapsam dışı istekler + gündelik söyleyiş (2026-12-04, sahibin küçültülmüş planı) ve hata tablosu."""
import json
import re
import random
from collections import Counter

from orion_core import datagen, massive
from orion_core.kapsam_disi import _abl, kapsam_example
from orion_core.protocol import validate_request

EX = [kapsam_example(random.Random(s)) for s in range(1500)]


def test_examples_valid_and_only_known_targets():
    c = Counter(cmd for cmd, _, _ in EX)
    # Yeni komut ya da alan yok: kapsam dışı → ask; gündelik söyleyiş yalnız Orion'un kendi işleri
    assert set(c) == {"ask", "mail.check", "reminder.list", "note.write", "note.search", "calc.eval", "calendar.add",
                      "reminder.set"}, c
    assert 0.5 < c["ask"] / len(EX) < 0.7
    for cmd, tr, args in EX:
        validate_request({"v": 1, "id": "t", "cmd": cmd, "args": args})
        assert tr.strip() == tr and tr
        if cmd == "ask":
            assert args == {"question": tr}
        # kopyalanan argümanlar cümlede aynen geçer (yazım hatası argümana dokunmaz)
        for k in ("query", "text", "title"):
            if k in args:
                # hatırlatıcı metni mastar ("ilaç almak"), cümlede belirtme hâliyle geçer ("ilaç almayı")
                want = args[k][:-1] if cmd == "reminder.set" else args[k]
                assert want in tr, (args, tr)
        for t in args.get("tags", []):
            assert t in tr, (args, tr)


def test_calc_words_match_expression():
    from orion_core.kapsam_disi import num_words
    assert num_words(125) == "yüz yirmi beş" and num_words(200) == "iki yüz" and num_words(17) == "on yedi"
    for cmd, tr, args in EX:
        if cmd == "calc.eval":
            a, b = (int(x) for x in re.split(r"[-+*/]", args["expr"]))
            assert all(str(x) in tr or num_words(x) in tr for x in (a, b)), (tr, args)


def test_default_off_keeps_stream_unchanged():
    # Pay 0 iken rng hiç çağrılmaz: süren eğitimlerin veri akışı aynı kalır
    assert datagen.KAPSAM_FRAC == 0
    a = [datagen.t2c_example(random.Random(7))["src"] for _ in range(1)]
    b = [datagen.t2c_example(random.Random(7))["src"] for _ in range(1)]
    assert a == b


def test_pick_respects_fences():
    rng = random.Random(5)
    for _ in range(200):
        got = datagen.kapsam_pick(rng)
        assert got is not None
        assert not datagen._fenced(got[1])


def test_ablative_suffix():
    assert _abl("Ayşe") == "Ayşe'den" and _abl("Murat") == "Murat'tan" and _abl("Oya") == "Oya'dan"
    assert _abl("Kerem") == "Kerem'den" and _abl("Burak") == "Burak'tan"


def test_wrong_table_counts_by_domain():
    norm = lambda o: o  # noqa: E731
    rows = [{"intent": "iot_hue_lightup"}, {"intent": "iot_cleaning"}, {"intent": "weather/find"}, {"intent": "qa_factoid"}]
    outs = ['{"args":{},"cmd":"app.open"}', '{"args":{},"cmd":"app.open"}', '{"args":{},"cmd":"market.crypto"}', "x"]
    tab = massive.wrong_table(rows, outs, [True, True, True, False], norm)
    assert list(tab) == ["iot", "weather"] and tab["iot"] == {"toplam": 2, "komut": {"app.open": 2}}
    line = massive.format_wrong_table("massive_tr", tab)
    assert line.startswith("hata tablosu massive_tr: iot 2 (app.open 2)")
    json.dumps(tab)
