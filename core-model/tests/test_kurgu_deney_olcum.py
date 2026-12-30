"""G02 kusurlu ölçüm (2026-12-30): gerçek değer motorda, karar yalnız görünen aralıktan; kopya ve arızalı ölçüm daraltmaz"""
import random

from orion_core import kurgu_deney_olcum as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def _bagimsiz(w, olcumler):
    """Aralığın her onda bir noktasını tek tek dener: kural hepsinde aynı mı?"""
    noktalar = [x for x in range(0, 1000) if all(a - h <= x <= a + h for a, h in olcumler)]
    tetik = {(x < w["t"]) if w["yon"] == "alt" else (x > w["t"]) for x in noktalar}
    return tetik.pop() if len(tetik) == 1 else None


def test_gercek_aralikta_ve_karar_bagimsiz_hesapla_ayni():
    o = Ortam(D, False, random.Random(4))
    sinif = set()
    for _ in range(400):
        w = m.dunya(o)
        for olc in ([w["o1"]], [w["o1"], w["o2"]], [w["o1"], w["o2"], w["o3"]]):
            lo, hi = m.aralik(olc)
            assert lo <= w["gercek"] <= hi
            k = m.karar(lo, hi, w["t"], w["yon"])
            assert k == _bagimsiz(w, olc)
            if k is not None:
                assert k == ((w["gercek"] < w["t"]) if w["yon"] == "alt" else (w["gercek"] > w["t"]))
            sinif.add((len(olc), k))
        a, h = w["bozuk"]
        assert not (a - h <= w["gercek"] <= a + h)  # arızalı cihaz gerçeği kaçırıyor: hesaba girerse yanıltır
    assert {(1, None), (1, True), (1, False), (3, True), (3, False)} <= sinif


def test_konusma_kurallari():
    o = Ortam(D, False, random.Random(6))
    for _ in range(200):
        w = m.dunya(o)
        lo, hi = w["o1"][0] - w["o1"][1], w["o1"][0] + w["o1"][1]
        kesin = m.karar(lo, hi, w["t"], w["yon"]) is not None
        for du in m.DURUM:
            b, t = m.konusma(w, du)
            if du == "kopya":
                assert t[1][1].startswith("Hayır") and m._ara(w, lo, hi) in t[1][1]
            if du == "arizali":
                assert t[1][1].startswith("Hayır") and m._ara(w, lo, hi) in t[1][1]
            if du in ("tek", "kopya", "arizali"):
                assert t[-1][1].startswith("Gerek yok" if kesin else "Evet")  # gereksiz ölçüm önerilmez
            if not kesin:
                assert "kesin karar verilemez" in t[0][1]


def test_satir_sinav_ve_uretici():
    rows = m.olcum_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.olcum_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-olcum" for r in kurgu_deney.deney_rows(D))
