"""Öz farkındalık dersleri (kurgu_oz.py): ikizler aynı soruya önündeki duruma göre farklı cevap verir; sınav kelimeleri eğitimde yok."""
import random

from orion_core import kurgu_oz as K
from orion_core import oz_sinav
from orion_core.kurgu import FAMILY_SHARE, GRUP
from orion_core.kurgu_ters import okuma_karnesi
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import kusur

ROWS = [r for s in range(8) for r in K.oz_rows({"seed": s})]


def _item(r):
    return {"beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []), "soru": r["turns"][-1][0],
            "altin": r["turns"][-1][1]}


def test_kinds_clean_and_self_scoring():
    assert {r["kind"] for r in ROWS} == set(K.URETEN)
    for r in ROWS:
        assert kusur(r) is None, r
        assert score(_item(r), r["turns"][-1][1]) == 1.0, r


def test_twins_same_question_different_answer():
    for a, b in zip(ROWS[::2], ROWS[1::2]):
        assert a["kind"] == b["kind"] and a["turns"][-1][0].split("?")[0] == b["turns"][-1][0].split("?")[0]
        assert a["turns"][-1][1] != b["turns"][-1][1]
        assert score(_item(b), a["turns"][-1][1]) < 1.0 and score(_item(a), b["turns"][-1][1]) < 1.0, (a, b)


def test_orion_never_says_a_wrong_answer_in_training():
    # oz-hata: yanlış değer yalnız kullanıcının sözünde geçer, Orion turu doğruyu söyler
    for r in ROWS:
        if r["kind"] == "oz-hata":
            dogru = r["bilgi"].split(": ", 1)[1].rstrip(".")
            assert len(r["turns"]) == 1 and r["turns"][0][1].endswith((f"{dogru} yazıyor.", f"Doğrusu {dogru}."))


def test_exam_unseen_and_wired():
    egitim = " ".join(f"{r.get('bilgi')} {r['turns']}" for r in ROWS)
    for k, _, _ in K.S_KONU:
        assert k not in egitim
    for w in list(K.S_ISLER) + [b[2] for b in K.S_BILGI]:
        assert w not in egitim
    items = K.oz_sinavi(12, 3)
    assert okuma_karnesi(items, [x["altin"] for x in items])["cift"] == 1.0
    assert all(x["alan"] == "akil" for x in items)
    assert build(ROWS, 8, random.Random(1)) == []
    assert GRUP["oz"] == "okuma" and 0 < FAMILY_SHARE["oz"] <= 0.06 and oz_sinav.ALAN_AJAN["oz"] == "sophia"
