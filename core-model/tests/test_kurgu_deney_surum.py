"""D02 kısmi sürüm: Bilgi'deki duyuru ve düzeltmeler bağımsız yeniden yürütülür; eski sürüm yeniyi ezmez, kaçan sürümün
alanları kesin söylenmez, koşullu değişiklik hava kaydına göre uygulanır."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_surum import _kur, surum_rows, surum_sinavi

AD = {"saat": "saat", "yer": "yer", "giriş": "ucret"}


def _bagimsiz(b):
    m = re.search(r"1\. sürüm: saat (\S+), yer (.+?), giriş (\d+) TL", b)
    d = {"saat": m.group(1), "yer": m.group(2), "ucret": m.group(3)}
    yag = "yağmur var" in b
    son, kesin = 1, set(d)
    for no, onc, alan, deger, kos in re.findall(r"(\d)\. sürüm \((\d)\. sürümün üstüne\): (saat|yer|giriş) (.+?)( \(yağmur yağarsa\))?(?=;|\.\s|\.$)", b):
        no, onc, alan = int(no), int(onc), AD[alan]
        if no <= son:
            continue
        if onc != son:
            kesin = {alan}
        if not (kos and not yag):
            d[alan] = deger.removesuffix(" TL")
            kesin.add(alan)
        son = no
    return d, kesin


def test_bagimsiz_surum_yurutme():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(8))
    for _ in range(200):
        rs = ikiz(o, "surum", _kur)
        assert len(rs) == 4
        for r in rs:
            (q, a), = r["turns"]
            d, kesin = _bagimsiz(r["bilgi"])
            for alan in kesin:
                ad = {"ucret": "giriş"}.get(alan, alan)
                assert f"{ad} {d[alan]}" in a, (r["bilgi"], a)
            if len(kesin) < 3:
                assert a.startswith("Kesin olan") and "söyleyemem" in a
            else:
                assert "son hâli şu" in a
            if r["deney"].endswith("tekrar"):
                assert "yeniden uygulamadım" in a


def test_satir_ve_sinav():
    rows = surum_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert surum_sinavi()
