"""Sayfa okuma dersleri (kurgu_sayfa.py): ikiz sayfalar, doğru bölüm, sınav ayrı işlerle; araç seçicinin Python yüzü."""
import json
import random
from pathlib import Path

import pytest

from orion_core import arac_secici as A
from orion_core import kurgu_sayfa as K
from orion_core.kurgu_ters import okuma_karnesi, okuma_sinavi
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import kusur

ROWS = [r for s in range(12) for r in K.sayfa_rows({"seed": s})]
SHARED = Path(__file__).resolve().parents[2] / "shared" / "core-model"


def _item(r):
    return {"beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", [])}


def test_clean_and_scored():
    assert {r["kind"] for r in ROWS} == set(K.URETEN)
    for r in ROWS:
        assert len(r["bilgi"]) <= K.ROOM and kusur(r) is None and score(_item(r), r["turns"][0][1]) == 1.0, r


def test_twin_pages_need_the_page():
    for a, b in zip(ROWS[::2], ROWS[1::2]):
        assert a["turns"][0][0] == b["turns"][0][0] and a["bilgi"] != b["bilgi"]
        assert score(_item(b), a["turns"][0][1]) < 1.0 and score(_item(a), b["turns"][0][1]) < 1.0, (a, b)


def test_exam_is_separate():
    assert build(ROWS, 8, random.Random(1)) == []
    items = [x for x in okuma_sinavi(65, 5) if x["tur"].startswith("sayfa-")]
    assert len(items) >= 40 and okuma_karnesi(items, [x["altin"] for x in items])["cift"] == 1.0
    ders = " ".join(r["bilgi"] + r["turns"][0][0] for r in ROWS)
    assert not any(w in ders for w in K.S_IS + K.S_OLAY)


def test_tool_chooser_file_matches_reader():
    if not (SHARED / "arac-secici.bin").exists():
        pytest.skip("araç seçici dosyası yalnız uygulama deposunda")
    m = A.Secici((SHARED / "arac-secici.bin").read_bytes())
    for r in json.loads((SHARED / "arac-secici-ornek.json").read_text(encoding="utf-8")):
        cmd, p = m.sec(r["q"])
        assert cmd == r["cmd"] and abs(p - r["prob"]) < 0.002 and [t[2] for t in A.tokens(r["q"])] == r["tok"]
