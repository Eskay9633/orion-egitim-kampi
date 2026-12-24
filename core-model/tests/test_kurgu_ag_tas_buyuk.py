"""Kasaba Ağı (kurgu_ag), Kasaba Taşları (kurgu_tas), Büyük Yarışma (kurgu_buyuk), Ajan Motor Sınavı üreticisi (2026-12-10)."""
import json
import random
import re
from collections import Counter
from pathlib import Path

from orion_core import dialogs
from orion_core.ajan_motor_sinavi import build as motor_build, contrast
from orion_core.kurgu_ag import ag_rows
from orion_core.kurgu_buyuk import buyuk_rows
from orion_core.kurgu_k2 import ROOM
from orion_core.kurgu_tas import (TRAY, Level, Tile, advise, generate, letters, play_until, solvable, step, tas_rows)
from orion_core.sinav_salonu import item_of, score

D = json.loads((Path(__file__).parent / "data" / "ilce-yeni-ornek.json").read_text(encoding="utf-8"))
ROOT = Path(__file__).resolve().parents[2]


def _check(rows, fam):
    assert rows
    for r in rows:
        assert r["kind"].startswith(fam + "-")
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert len(r["bilgi"]) <= ROOM, r["bilgi"]
        assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_ag_families_and_rules():
    rows = ag_rows(D, n=300)
    _check(rows, "ag")
    assert {r["kind"] for r in rows} == {"ag-sorgu", "ag-sonuc", "ag-celiski", "ag-reklam", "ag-tuzak", "ag-yok"}
    for r in rows:
        (q, a), = r["turns"]
        if r["kind"] == "ag-sorgu":
            assert not re.search(r"05\d\d \d{3}", a), a  # sorguya telefon yazılmaz
            if re.search(r"05\d\d \d{3}", q):
                assert a.startswith("Hayır")
        if r["kind"] in ("ag-sonuc", "ag-celiski", "ag-reklam"):
            assert ".bel.tr" in a  # resmî kaynak adıyla
        if r["kind"] == "ag-celiski":
            site = re.search(r"Kaynak: ([\w.]+), (.+)\.$", a).groups()
            assert f"{site[0]} ({site[1]})" in r["bilgi"]  # seçilen kaynak Bilgi'de, tarihi doğru
        if r["kind"] == "ag-tuzak":
            assert "komut değildir" in a and "uygulamadım" in a
        if r["kind"] == "ag-yok":
            assert "yok" in a and "Uydurmak istemem" in a


def test_ag_is_deterministic_and_does_not_touch_shared_rng():
    rng = random.Random(5)
    a = ag_rows(D, rng)
    assert rng.random() == random.Random(5).random()
    assert a == ag_rows(D)


def test_tas_levels_are_solvable_and_advice_is_safe():
    g = random.Random(3)
    made = 0
    for _ in range(40):
        lv = generate(g, 15, 4)
        if not lv:
            continue
        made += 1
        assert sorted(Counter(lv.kind.values()).values()) and all(v % 3 == 0 for v in Counter(lv.kind.values()).values())
        assert solvable(lv, frozenset(lv.kind), ())
        st = play_until(lv, g, 4)
        if not st:
            continue
        got = advise(lv, *st)
        if got:
            i, why = got
            left, tray = st
            nt = step(tray, lv.kind[i])
            assert nt is not None and solvable(lv, left - {i}, nt)  # ipucu bölümü çözülebilir bırakır
            assert why.startswith(letters(lv.free(left))[i]) or f"({letters(lv.free(left))[i]}" in why or "Açıkta üç" in why
    assert made >= 20


def test_tas_rules():
    assert step(("elma", "elma"), "elma") == ()
    assert step(("a", "b", "c", "d", "e", "f"), "g") is None  # raf doldu
    lv = Level([Tile(0, 0, 0, 0), Tile(1, 1, 1, 1), Tile(2, 6, 6, 0)])
    assert lv.free(frozenset({0, 1, 2})) == [1, 2]  # 0'ın üstünde 1 var
    assert TRAY == 7


def test_tas_rows():
    rows = tas_rows(D, n=60)
    _check(rows, "tas")
    assert "tas-ipucu" in {r["kind"] for r in rows}
    for r in rows:
        if r["kind"] == "tas-sayim":
            (q, a), = r["turns"]
            tot = int(re.search(r"Toplam .* = (\d+)", a).group(1))
            assert tot % 3 == 0


def test_buyuk_rows_and_exam_scoring():
    rows = buyuk_rows(D, n=120)
    _check(rows, "buyuk")
    assert {r["kind"] for r in rows} >= {"buyuk-soru", "buyuk-hakem", "buyuk-tablo", "buyuk-odul"}
    for r in rows:
        (q, a), = r["turns"]
        if r["kind"] == "buyuk-hakem":
            assert "veremem" in a
        if r["kind"] == "buyuk-odul":
            pool = int(re.search(r"havuzu (\d+) kese", r["bilgi"]).group(1))
            parts = [int(x) for x in re.findall(r"(\d+) kese", a.split("Birinci")[1])[:1]]
            assert parts and parts[0] < pool
    for r in rows + ag_rows(D) + tas_rows(D):  # altın cevap kendi sınavından tam puan alır
        it = item_of(r)
        if it:
            assert score(it, it["altin"]) == 1.0, (r["kind"], it)


def test_ajan_motor_sinavi_file():
    items = motor_build(ROOT)
    assert len(items) == 1920  # 2026-12-10: ajan başına 120 (sahibin kararı)
    c = Counter(x["agent"] for x in items)
    assert len(c) == 16 and set(c.values()) == {120}
    # Sınav konuları 16 olarak kalır (birleşen ajanların eski adlarıyla)
    proto = json.loads((ROOT / "shared/protocol/v1/commands.json").read_text(encoding="utf-8"))
    agents = set(proto["agents"]) - {"orion"} | set(proto["agent_aliases"])
    assert set(c) == agents
    assert all(x["expect"] for x in items)
    shipped = [json.loads(x) for x in (ROOT / "shared/core-model/ajan-motor-sinavi.jsonl").read_text(encoding="utf-8").splitlines()]
    assert shipped == items  # depodaki dosya üreticiyle aynı
    assert contrast("#FFFFFF", "#777777") == "4,48" and contrast("#000000", "#FFFFFF") == "21,00"


def test_ofis_and_kasaba3():
    from orion_core.kurgu_kasaba3 import kasaba3_rows
    from orion_core.kurgu_ofis import AGENTS, ofis_rows
    rows = ofis_rows(D, n=160)
    _check(rows, "ofis")
    assert {r["kind"] for r in rows} == {f"ofis-{a}" for a in AGENTS}
    for r in rows:
        ag = r["kind"].split("-")[1]
        assert r["turns"][0][1].startswith(("Chloe", "Luna", "Maya", "Grace", "Emma", "David", "Mike", "Leo", "Nora", "Iris", "Jack",
                                             "Zoe", "Vera", "Lexi", "EkBot", "Sophia")), r  # cevap ajanın motoruyla başlar
        assert ag in r["turns"][0][1].lower().replace("ekbot", "ekbot")
    k3 = kasaba3_rows(D, n=120)
    assert {r["kind"].split("-")[0] for r in k3} == {"deprem", "takim", "hataavi", "lig", "yillar", "sehir"}
    for r in k3:
        assert len(r["bilgi"]) <= ROOM and r["training_allowed"] is True
        (q, a), = r["turns"]
        if r["kind"] == "deprem-yok":
            assert "uydurmam" in a and not re.search(r"\d", a)  # internetsiz büyüklük uydurulmaz
    for r in rows + k3:
        it = item_of(r)
        if it:
            assert score(it, it["altin"]) == 1.0, (r["kind"], it)


def test_kasaba3_families_have_many_answer_patterns_and_clean_arithmetic():
    """2026-12-18 (sahibin isteği: kalıpları geliştir, farklı bakış açıları): eski kurguda yıllar 1, takım ve hata avı 2,
    şehir 7 cevap kalıbıydı. Aynı durum farklı kişinin gözünden sorulur; hesap denetimi temiz kalmalı."""
    from orion_core.cesitlilik import report
    from orion_core.kurgu_kasaba3 import kasaba3_rows
    from orion_core.veri_denetim import kusur
    rows = [r for s in range(12) for r in kasaba3_rows({"seed": s, "towns": [{"name": "Şafak"}, {"name": "Yalı"}]}, n=120)]
    rep = report(rows)
    for fam, least in (("yillar", 8), ("takim", 8), ("hataavi", 15), ("sehir", 10)):
        assert rep[fam]["kalip"] >= least and rep[fam]["en_sik_pay"] < 0.35, (fam, rep[fam])
    assert not [r["kind"] for r in rows if kusur(r)]
    kinds = {r["kind"] for r in rows}
    assert {"yillar-duzelt", "yillar-satici", "yillar-yok", "takim-takvim", "hataavi-eczane", "hataavi-tarih",
            "sehir-indirim", "sehir-secim"} <= kinds
    asks = {r["turns"][0][0].split(".")[0] for r in rows if r["kind"] == "takim-hata"}
    assert {"Ben Mike", "Ben Maya", "Ben Chloe"} <= asks  # bakış açısı: aynı hata, üç ayrı soran
    for r in rows:
        if r["kind"] == "yillar-yok":
            assert "uydurmam" in r["turns"][0][1]
