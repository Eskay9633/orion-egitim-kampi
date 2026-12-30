"""M04 iç içe nesneler (2026-12-30): kap taşınınca içindeki gider; tek yer; kap kendi içine konamaz"""
import random

import pytest

from orion_core import kurgu_deney_nesne as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}], "people": [{"name": "Selim Kaya"}]}


def test_dunya_kurallari():
    d = m.Dunya()
    d.koy("anahtar", "kutu")
    d.koy("kutu", "çanta")
    d.koy("çanta", "araba")
    assert d.zincir("anahtar") == ["kutu", "çanta", "araba"]
    with pytest.raises(AssertionError):
        d.koy("çanta", "kutu")  # çanta kutunun içinde değil ama kutu çantanın içinde: döngü olur
    d.koy("kutu", "masa")
    assert d.zincir("anahtar") == ["kutu", "masa"] and d.zincir("çanta") == ["araba"]


def test_cevaplar_motorun_son_konumuyla_ayni():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        w = m.dunya(o)
        for gc in m.GECMIS:
            t = m.konusma(w, gc)
            yer = w["son"][gc][-1]
            if gc in ("cikar", "basit", "ikiz"):
                assert m.e(yer, "DA") in t[-2 if gc == "cikar" else -1][1]
            if gc == "ikiz":
                assert t[1][1].startswith("Belli değil")
            if gc == "cikar":
                assert t[2][1].startswith("Hayır") and "Son kesin bilgi" in t[3][1]
            if gc == "gorunmez":
                assert "yok olduğunu göstermez" in t[1][1]


def test_satir_sinav_ve_uretici():
    rows = m.nesne_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.nesne_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-nesne" for r in kurgu_deney.deney_rows(D))
