"""D05 kanıtla olasılık: cevaptaki oran Bilgi'deki doğru satırdan okunur (alâmet yok → genel; bir alâmet ya da aynı kökten
iki haber → alâmetli satır; iki bağımsız alâmet → birlikte satırı); sayılar birbirini tutar; motor kaydı tutarlıdır."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_kanit import _kur, kanit_rows, kanit_sinavi, kayit, say


def test_dogru_satir_ve_tutarlilik():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(2))
    for _ in range(200):
        rs = ikiz(o, "kanit", _kur)
        assert len(rs) == 4
        for r in rs:
            (q, a), = r["turns"]
            n, g, n1, g1, n0, g0, n12, g12 = (int(x) for p in re.findall(r"(\d+) işin (\d+)'", r["bilgi"]) for x in p)
            assert n1 + n0 == n and g1 + g0 == g and n12 <= n1 and g12 <= min(g1, n12)
            kos = r["deney"].split("/")[-1]
            beklenen = {"yok": (n, g), "isaret": (n1, g1), "ayni_kok": (n1, g1), "iki": (n12, g12)}[kos]
            ilk = re.search(r"(\d+) işin (\d+)'", a)
            assert (int(ilk.group(1)), int(ilk.group(2))) == beklenen
            assert f"%{round(100 * beklenen[1] / beklenen[0])}" in a
            assert ("bir kez sayıyorum" in a) == (kos == "ayni_kok")
            assert ("kaba" in a) == (beklenen[0] < 5)


def test_kayit_sayimi():
    k = kayit(random.Random(1), 40)
    assert say(k)[0] == 40 and say(k, True)[0] + say(k, False)[0] == 40


def test_satir_ve_sinav():
    rows = kanit_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert kanit_sinavi()
