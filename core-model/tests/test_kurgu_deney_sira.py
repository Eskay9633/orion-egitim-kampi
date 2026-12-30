"""M01 sırası bozulmuş olaylar (2026-12-30): geçerli durum sürüm numarasından; nihai durum teslim sırasından bağımsız"""
import random

from orion_core import kurgu_deney_sira as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def test_nihai_durum_siradan_bagimsiz_ve_eski_mesaj_degistirmez():
    o = Ortam(D, False, random.Random(4))
    eski_iptal = 0
    for _ in range(300):
        w = m.dunya(o)
        nihai = m.durum_yazi(w["kayit"][-1])
        for gr in ("sirali", "karisik", "gecikmeli"):
            t = m.konusma(w, gr)
            assert t[-1][1].endswith(f"{nihai}.") or f"Geçerli: {nihai}." in t[-1][1] or f": {nihai}." in t[-1][1]
            g = random.Random(f"{w['tohum']}-{gr}")
            order = [w["kayit"][i] for i in m.sira(g, len(w["kayit"]), gr)]
            top = 0
            for e, (q, a) in zip(order, t):
                if e["v"] < top:
                    assert "durumu değiştirmiyor" in a
                    eski_iptal += e["iptal"]
                top = max(top, e["v"])
                gecerli = next(x for x in w["kayit"] if x["v"] == top)
                assert m.durum_yazi(gecerli) in a  # bağımsız: en büyük sürüm
        c = m.konusma(w, "celiski")
        assert "teyit etmek gerekir" in c[-1][1] and "Geçerli" not in c[-1][1]
    assert eski_iptal > 10  # içinde "iptal" yazan eski mesaj da durumu değiştirmedi


def test_satir_sinav_ve_uretici():
    rows = m.sira_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.sira_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-sira" for r in kurgu_deney.deney_rows(D))
