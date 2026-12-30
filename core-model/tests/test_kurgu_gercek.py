"""Kasaba gerçeklik paketi (2026-12-18): dağınık konuşma, kendi oranlarımız (2026-12-30; TÜİK/MGM yerine), Derlem cümleleri"""
import json
import random
import re
from decimal import Decimal
from collections import Counter

from orion_core import cesitlilik, kurgu_gercek as k, veri_denetim as vd


TOWNS = ["Çamlıca", "Yeşilköy", "Akpınar"]
ITEMS = [("domates", "kg"), ("süt", "litre"), ("ekmek", "adet"), ("peynir", "kg"), ("elma", "kg"), ("bal", "kavanoz")]


def _ilce(s):
    """İlçenin kendi pazar ve hava kayıtları (motor biçimi)"""
    g = random.Random(s)
    log = []
    for day in range(1, 61):
        log.append({"type": "hava", "day": day, "towns": [
            {"town": t, "min": g.randint(-5, 10), "max": g.randint(5, 30), "amount": g.choice([0, 0, 3])} for t in TOWNS]})
        if day % 7 == 2:
            for item, unit in ITEMS:
                log.append({"type": "pazar", "day": day, "item": item, "unit": unit,
                            "prices": [{"town": t, "price": g.randint(10, 90)} for t in TOWNS]})
    return {"seed": s, "ilce": "Ova İlçesi", "towns": [{"name": t} for t in TOWNS], "log": log}


def _rows(n=30):
    out = []
    for s in range(n):
        d = _ilce(s)
        out += k.daginik_rows(d) + k.kendi_oran_rows(d)
    return out


def test_all_kinds_appear_with_clean_arithmetic_and_many_patterns():
    rows = _rows()
    kinds = Counter(r["kind"] for r in rows)
    for kind in ("daginik-araya", "daginik-yanlis", "daginik-sor", "daginik-belirsiz", "daginik-iki", "daginik-don",
                 "daginik-yarim", "oran-artis", "oran-kira", "oran-maas", "oran-mevsim"):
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


def test_own_rates_come_from_the_districts_own_records():
    """2026-12-30: her sayı ilçenin kendi kaydından; dış istatistik (TÜİK, MGM) yok, hesap Bilgi'den doğrulanır"""
    rows = [r for r in _rows(10) if r["kind"].startswith("oran-")]
    assert rows and all(r.get("kayit_izi") for r in rows)
    for r in rows:
        text = r["bilgi"] + " ".join(q + a for q, a in r["turns"])
        assert not re.search(r"TÜİK|TÜFE|MGM|enflasyon", text), text
        if r["kind"] in ("oran-artis", "oran-kira", "oran-maas"):
            p0, p1 = map(int, re.findall(r"(\d+) lira", r["bilgi"])[:2])
            pct = (Decimal(p1) - p0) * 100 / p0
            assert k._tr(pct, 1) in r["turns"][0][1]
        else:
            vals = list(map(int, r["bilgi"].split("sıcaklıkları: ")[1].split(" derece")[0].split(", ")))
            assert len(vals) == 7 and k._tr(Decimal(sum(vals)) / 7, 1) in r["turns"][0][1]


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
