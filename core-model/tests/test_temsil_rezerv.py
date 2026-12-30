"""M07 rezerv ölçer (2026-12-30): seçilmeyen ama yeni düzen taşıyan satırı sayar; aynı düzenin ad/sayı değişikliğini saymaz"""
from orion_core import temsil_rezerv as t


def _r(a, kind="k"):
    return {"kind": kind, "bilgi": "B", "turns": [["Soru?", a]]}


def test_rezerv_iskelet_ve_duzen():
    sec = [_r("Bugün Ali 3 elma aldı.")]
    havuz = sec + [_r("Bugün Veli 5 elma aldı."),        # aynı iskelet, aynı düzen
                   _r("Bugün Ayşe 4 armut aldı."),       # yeni iskelet (kelime), aynı düzen
                   _r("Hayır; önce stok bakılır, sonra sipariş verilir, yoksa beklenir.")]  # yeni düzen
    o = t.olc(havuz, sec)["k"]
    assert (o["havuz"], o["secilen"], o["rezerv"]) == (4, 1, 3)
    assert o["iskelet_ust"] == 2 and o["duzen_siki"] == 1
