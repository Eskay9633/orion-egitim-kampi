"""Madde okuma (kurgu_madde.py): yoğun sayfada ilişkiyle seçmek; ikizler sayfasız çözülemez; sınav ve Vikipedi sınavı ayrı."""
import random
import re

from orion_core import kurgu_madde as K
from orion_core.kurgu_ters import okuma_karnesi, okuma_sinavi
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import kusur
from orion_core.vikipedi_sinavi import BASKENT, DOGUM, ULKE, YAZAR

ROWS = [r for s in range(10) for r in K.madde_rows({"seed": s})]


def _item(r):
    return {"beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", [])}


def test_clean_and_scored():
    assert {r["kind"] for r in ROWS} == set(K.URETEN)
    for r in ROWS:
        q, a = r["turns"][0]
        assert r["training_allowed"] and len(r["bilgi"]) <= K.ROOM and kusur(r) is None, r
        assert score(_item(r), a) == 1.0 and not any(y in a for y in r.get("yasakli", [])), r


def test_twins_need_the_page():
    for a, b in zip(ROWS[::2], ROWS[1::2]):
        assert a["turns"][0][0] == b["turns"][0][0] and a["bilgi"] != b["bilgi"]
        assert score(_item(b), a["turns"][0][1]) < 1.0 and score(_item(a), b["turns"][0][1]) < 1.0, (a, b)


def test_role_swap_birth_year_is_death_year_on_twin():
    """Doğum ikizinde ilk sayfanın doğum yılı ikinci sayfada yasaktır (ölüm yılı)"""
    yil = [(a, b) for a, b in zip(ROWS[::2], ROWS[1::2]) if a["kind"] == "madde-dogum" and a["isaret"][0].isdigit()]
    assert yil and all(a["isaret"][0] in b["yasakli"] for a, b in yil)


def test_years_real_and_life_plausible():
    for r in ROWS:
        for y in re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", r["bilgi"]):
            assert int(y) <= 2020, r


def test_exam_separate_and_no_wikipedia_subjects():
    assert build(ROWS, 8, random.Random(1)) == []
    items = [x for x in okuma_sinavi(95, 5) if x["tur"].startswith("madde-")]
    assert len(items) >= 50 and okuma_karnesi(items, [x["altin"] for x in items])["cift"] == 1.0
    ders_q = {r["turns"][0][0] for r in ROWS}
    assert not ders_q & {x["soru"] for x in items}
    ders = " ".join(r["bilgi"] + r["turns"][0][0] for r in ROWS)
    assert not any(w in ders for w in K.G_ULKE[-3:] + K.G_SEHIR[-3:] + K.S_ISIM)
    konu = [t for t, _ in BASKENT + ULKE] + [t for t, _ in DOGUM] + [t.split(" (")[0] for t, _ in YAZAR]
    assert not any(q.startswith(t + "'") or q.startswith(t + " ") for q in ders_q for t in konu)
