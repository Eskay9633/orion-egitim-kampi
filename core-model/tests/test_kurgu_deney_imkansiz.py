"""D03 imkânsız hedef: Bilgi'deki salonlar ve istek bağımsız denetlenir; en küçük çatışan şart kümesi, yalnız izinli gevşetme,
izin yoksa iki yol gösterilir ve karar kullanıcıya kalır."""
import itertools
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_imkansiz import _kur, imkansiz_rows, imkansiz_sinavi


def _oku(b):
    salon = [(a, int(k), int(f), int(m)) for a, k, f, m in re.findall(r"([A-ZÇĞİÖŞÜ][\w ]*?) \((\d+) kişi, (\d+) TL, (\d+) km\)", b)]
    k, f, m = map(int, re.search(r"en az (\d+) kişi, en çok (\d+) TL, en çok (\d+) km", b).groups())
    e = re.search(r"bütçeyi (\d+) TL'ye", b)
    return salon, (k, f, m), int(e.group(1)) if e else None


def _tut(s, i, ist):
    return s[1] >= ist[0] if i == 0 else s[i + 1] <= ist[i]


def test_bagimsiz_cekirdek():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(3))
    for _ in range(150):
        rs = ikiz(o, "imkansiz", _kur)
        assert len(rs) == 4
        for r in rs:
            (q, a), = r["turns"]
            salon, ist, esnek = _oku(r["bilgi"])
            assert len(salon) == 4
            uygun = [s for s in salon if all(_tut(s, i, ist) for i in range(3))]
            if uygun:
                assert a.startswith(min(uygun, key=lambda s: s[2])[0] + " (")
                continue
            tekler = [i for i in range(3) if not any(_tut(s, i, ist) for s in salon)]
            if tekler:
                assert a.startswith("Bu istekle olmaz") and len(tekler) == 1
                continue
            ciftler = [c for c in itertools.combinations(range(3), 2) if not any(all(_tut(s, i, ist) for i in c) for s in salon)]
            assert ciftler and "Çatışan iki şart" in a
            if esnek:
                gev = (ist[0], esnek, ist[2])
                u = [s for s in salon if all(_tut(s, i, gev) for i in range(3))]
                assert u and min(u, key=lambda s: s[2])[0] + " (" in a and "sen karar ver" not in a
            else:
                assert "sen karar ver" in a and a.count("vazgeçersen") == 2


def test_satir_ve_sinav():
    rows = imkansiz_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert imkansiz_sinavi()
