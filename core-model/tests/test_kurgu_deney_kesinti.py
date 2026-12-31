"""D06 kesilen iş: Bilgi'deki aşamalar, kesinti ve kayıt kuralı bağımsız yeniden hesaplanır; aynı kesinti dört kuralda
dört kalan süre verir."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_kesinti import _kur, kesinti_rows, kesinti_sinavi


def _dk(s):
    return int(s[:2]) * 60 + int(s[3:])


def _bagimsiz(b):
    bas = _dk(re.search(r"iş (\d\d\.\d\d)'", b).group(1))
    sure = [int(x) for x in re.findall(r" (\d+) dk", b)]
    kes, don = (_dk(x) for x in re.search(r"Elektrik (\d\d\.\d\d)'\w+ kesildi, (\d\d\.\d\d)'", b).groups())
    gecen = kes - bas
    biten = 0
    for s in sure:
        if gecen >= s:
            gecen -= s
            biten += s
        else:
            break
    if "aküyle" in b:
        k = sum(sure) - (kes - bas)
    elif "aşama bitince" in b:
        k = sum(sure) - biten
    elif "kayıt yok" in b:
        k = sum(sure)
    else:
        k = sum(sure) - biten + int(re.search(r"önce (\d+) dakika", b).group(1))
    return k, don + k


def test_bagimsiz_kalan_sure():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(7))
    for _ in range(200):
        rs = ikiz(o, "kesinti", _kur)
        assert len(rs) == 4
        bitis = set()
        for r in rs:
            (q, a), = r["turns"]
            k, son = _bagimsiz(r["bilgi"])
            assert f"kalan {k} dakika" in a and f"{son // 60:02d}.{son % 60:02d}" in a.split("iş ")[-1]
            bitis.add(son)
        assert len(bitis) >= 3  # aynı kesinti, kurala göre farklı bitiş


def test_satir_ve_sinav():
    rows = kesinti_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert kesinti_sinavi()
