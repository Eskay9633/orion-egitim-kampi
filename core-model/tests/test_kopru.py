"""Köprü (2026-12-10): komut beyni ↔ sohbet beyni ortak dili; motor hakemi, telefon yazımı, uzun hayat, müfredat"""
import json
import random
import re
from pathlib import Path

from orion_core import kopru
from orion_core.dialogs import clean_pair
from orion_core.kurgu_hayat import hayat_rows
from orion_core.kurgu_kopru import kopru_rows
from orion_core.kurgu_yazim import uygula, yazim
from orion_core.sinav_salonu import item_of, score

ROOT = Path(__file__).resolve().parents[2]


def test_shared_vectors_match_kotlin_spec():
    spec = json.loads((ROOT / "shared/protocol/v1/kopru.json").read_text(encoding="utf-8"))
    assert spec["sonuc_onek"] == kopru.SONUC and spec["is_onek"] == kopru.IS and spec["max"] == kopru.MAX
    for v in spec["sonuc"]:
        assert kopru.sonuc(v["agent"], v["cmd"], v["reply"]) == v["line"]
    for v in spec["cagri"]:
        c = kopru.cagri(v["text"])
        assert (None if c is None else {"cmd": c[0], "args": c[1]}) == v["call"], v
        assert kopru.temiz(v["text"]) == v["temiz"]
    for v in spec["takip"]:
        assert kopru.takip(v["q"]) == v["takip"], v
    for v in spec["satir"]:
        assert kopru.satir(v["cmd"], v["args"]) == v["line"]


def test_kopru_rows_are_clean_and_use_bridge_format():
    rows = [r for s in range(1000001, 1000006) for r in kopru_rows({"seed": s})]
    kinds = {r["kind"].split("-")[0] for r in rows}
    assert kinds == {"motor", "kopru"}
    for r in rows:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert all(clean_pair(q, a) is not None for q, a in r["turns"])
        if r["kind"].startswith("kopru-is-"):  # iş motora verilir; tek satır, yasak komut yok, Bilgi yok
            c = kopru.cagri(r["turns"][0][1])
            assert c and c[0] not in kopru.YASAK and "bilgi" not in r
        else:
            assert r["bilgi"].startswith(kopru.SONUC)
    # aynı tohum aynı satırlar (ortak akış tüketilmez)
    assert kopru_rows({"seed": 1000003}) == kopru_rows({"seed": 1000003})


def test_kopru_takip_arithmetic_is_right():
    for s in range(1000001, 1000011):
        for r in kopru_rows({"seed": s}):
            if r["kind"] in ("kopru-takip-yari", "kopru-takip-kat"):
                x = float(re.search(r"= (-?\d+(?:,\d+)?)", r["bilgi"]).group(1).replace(",", "."))
                m = re.match(r"(-?[\d,]+) ([÷×]) 2 = (-?[\d,]+)\.", r["turns"][0][1])
                assert m, r
                y = float(m.group(3).replace(",", "."))
                assert abs(y - (x / 2 if m.group(2) == "÷" else x * 2)) < 0.01


def test_yazim_keeps_numbers_names_and_answer():
    g = random.Random(1)
    q = "Ayşe Hanım yarın saat 14:30'da 250 lira getirecek mi?"
    for _ in range(50):
        t = yazim(q, g)
        assert "Ayşe" in t and "14:30'da" in t and "250" in t
    rows = [{"kind": "hesap-sepet", "turns": [["Merhaba, 3 ekmek kaç lira eder?", "3 × 12 = 36 lira."]], "x": i}
            for i in range(400)]
    out = uygula(rows, "t", 0.5)
    changed = [r for r in out if r.get("yazim")]
    assert 120 < len(changed) < 280
    assert all(r["turns"][0][1] == "3 × 12 = 36 lira." and "3" in r["turns"][0][0] for r in changed)
    assert uygula(rows, "t", 0) == rows


def test_hayat_latest_note_wins_and_sure_is_computed():
    from datetime import date
    from orion_core.kurgu_takvim import AY
    rows = hayat_rows({"seed": 1000007})
    assert {r["kind"] for r in rows} == {"hayat-simdi", "hayat-eskidi", "hayat-sure", "hayat-yok"}
    mon = {m: i + 1 for i, m in enumerate(AY)}

    def dt(s):
        d, m, y = s.split()
        return date(int(y), mon[m], int(d))
    for r in rows:
        it = item_of(r)
        assert it and score(it, it["altin"]) == 1.0, r
        if r["kind"] == "hayat-sure":
            a = r["turns"][0][1]
            d1, d2 = re.findall(r"(\d{1,2} \w+ \d{4})", a)[:2]
            n = int(re.search(r"arası (\d+) gün", a).group(1))
            assert (dt(d2) - dt(d1)).days == n


def test_mufredat_is_off_by_default_and_steps_up_when_on(tmp_path, monkeypatch):
    import numpy as np
    from orion_core import chat
    np.arange(1000, dtype=np.uint16).tofile(tmp_path / "train.bin")
    np.arange(1000, dtype=np.uint16).tofile(tmp_path / "dialog.bin")
    (tmp_path / "mufredat.json").write_text(json.dumps({"bounds": [200, 500, 1000]}))
    monkeypatch.delenv("ORION_MUFREDAT", raising=False)
    w = chat.Windows(tmp_path, 16, 1, 1.0)
    assert w.bounds is None and w._dialog_end() == 1000
    monkeypatch.setenv("ORION_MUFREDAT", "1")
    w = chat.Windows(tmp_path, 16, 1, 1.0)
    p = {"v": 0.0}
    w.progress = lambda: p["v"]
    assert w._dialog_end() == 200
    x, _, _ = w.batch_mask(64)
    assert int(x.max()) < 200
    p["v"] = 0.5
    assert w._dialog_end() == 500
    p["v"] = 0.9
    assert w._dialog_end() == 1000
    assert chat.zorluk({"turns": [["a", "b"]]}) == 1
    assert chat.zorluk({"bilgi": "x", "kind": "hesap-sepet", "turns": [["a", "b"], ["c", "d"]]}) == 3


def test_kopru_is_ajan_basina_tur_ve_pay():
    """O5 karnesi: iş satırı ajan başına ayrı tür, payı en büyük; Leo'nun kutu işi code.run satırıyla verilir;
    sınavın "kopru-is" tür çarpanı bu türlere ön ekle uyar"""
    from collections import Counter
    from orion_core.kurgu import _kind_weight
    rows = [r for s in range(1000001, 1000011) for r in kopru_rows({"seed": s})]
    c = Counter(r["kind"].split("-")[0] + ("-is" if r["kind"].startswith("kopru-is-") else "") for r in rows)
    assert c["kopru-is"] > c["motor"] and c["kopru-is"] > 0.4 * len(rows)
    ajanlar = {r["kind"][len("kopru-is-"):] for r in rows if r["kind"].startswith("kopru-is-")}
    assert len(ajanlar) >= 12 and "leo" in ajanlar
    leo = [r for r in rows if r["kind"] == "kopru-is-leo"]
    assert all(kopru.cagri(r["turns"][0][1])[0] == "code.run" and "kutuda çalıştır" in r["turns"][0][0] for r in leo)
    assert _kind_weight({"kopru-is": 1.5}, "kopru-is-chloe") == 1.5
    assert _kind_weight({"kopru-is": 1.5, "kopru-is-leo": 0.8}, "kopru-is-leo") == 0.8
    assert _kind_weight({"kopru-is": 1.5}, "kopru-takip-kim") == 1.0
    assert _kind_weight({"kopru-is": 1.5}, "kopru") == 1.0
