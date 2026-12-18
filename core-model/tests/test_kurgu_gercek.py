"""Kasaba gerçeklik paketi (2026-12-18): dağınık konuşma, gerçek oranlar, Derlem cümleleri"""
import json
from collections import Counter

from orion_core import cesitlilik, kurgu_gercek as k, veri_denetim as vd


def _rows(n=30):
    out = []
    for s in range(n):
        d = {"seed": s, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}]}
        out += k.daginik_rows(d) + k.oran_rows(d)
    return out


def test_all_kinds_appear_with_clean_arithmetic_and_many_patterns():
    rows = _rows()
    kinds = Counter(r["kind"] for r in rows)
    for kind in ("daginik-araya", "daginik-yanlis", "daginik-sor", "daginik-belirsiz", "daginik-iki", "daginik-don",
                 "daginik-yarim", "oran-enflasyon", "oran-kira", "oran-maas", "oran-mevsim"):
        assert kinds[kind] > 0, kind
    assert all(vd.kusur(r) is None for r in rows)
    rep = cesitlilik.report(rows)
    assert rep["daginik"]["kalip"] >= 40 and rep["daginik"]["en_sik_pay"] < 0.25
    assert rep["oran"]["kalip"] >= 12 and rep["oran"]["en_sik_pay"] < 0.30
    assert all(r["training_allowed"] is True and r["license"] == "orion-kendi" for r in rows)


def test_messy_talk_remembers_and_corrects():
    rows = _rows(10)
    for r in rows:
        if r["kind"] == "daginik-araya":
            assert len(r["turns"]) == 2 and "soruyordun" in r["turns"][1][1]
        if r["kind"] == "daginik-sor":  # iki fırın varken tahmin yok, ikisi de söylenir
            a = r["turns"][0][1]
            assert sum(f in a for f in k.FIRIN) == 2
        if r["kind"] == "daginik-yanlis" and "Eczane" in r["bilgi"] and "eczane" in r["turns"][0][0].lower():
            ecz = r["bilgi"].split("Nöbetçi eczane: ")[1].split(" Eczanesi")[0]
            assert ecz in r["turns"][0][1]
        if r["kind"] == "daginik-don":
            last = r["bilgi"].split("Merkeze otobüs: ")[1].split(".")[0].split(", ")[-1]
            assert last in r["turns"][2][1]


def test_real_rates_are_read_from_bilgi():
    import re
    for r in _rows(10):
        if r["kind"] in ("oran-enflasyon", "oran-kira", "oran-maas"):
            rate = re.search(r"%(\d+,\d+)", r["bilgi"]).group(1)
            assert rate in k.TUFE.values()
            if r["kind"] != "oran-maas":
                assert rate in r["turns"][0][1]


def test_derlem_is_off_by_default_and_fenced(tmp_path, monkeypatch):
    rows = [
        {"src": "Kişi1'e akşam uğrarım diye mesaj at", "tgt": json.dumps({"cmd": "msg.reply", "args": {"contact": "Kişi1",
                                                                          "text": "akşam uğrarım"}}), "training_allowed": True},
        {"src": "izinsiz cümle beni hatırlat", "tgt": json.dumps({"cmd": "reminder.set", "args": {}}),
         "training_allowed": False},
    ]
    (tmp_path / "2026-12-18.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                               encoding="utf-8")
    monkeypatch.delenv("ORION_DERLEM_SORU", raising=False)
    assert k.derlem_rows(tmp_path) == []
    monkeypatch.setenv("ORION_DERLEM_SORU", "1")
    got = k.derlem_rows(tmp_path)
    assert len(got) == 1
    assert all(r["source"] == "orion-derlemi" and r["license"] == "cc-by-4.0" for r in got)
    assert all("izinsiz" not in r["turns"][0][0] for r in got)
    assert all(r["turns"][0][1].startswith("İş: ") for r in got)
