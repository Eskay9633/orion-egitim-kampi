"""İ14 toplantı (2026-12-30): oylama anındaki üye sayısı Bilgi'den ayrıca hesaplanır; oy sonucu ile geçerlilik ayrı;
bilinmeyen çıkış saati uydurulmaz"""
import random
import re

from orion_core import kurgu_deney_toplanti as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz

dk = lambda s: int(s[:2]) * 60 + int(s[3:])


def test_bagimsiz_gecerlilik():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(1))
    for _ in range(150):
        rs = ikiz(o, "toplanti", m._kur)
        assert len({r["bilgi"].split(".")[0] for r in rs}) == 1
        for r in rs:
            b = r["bilgi"]
            yeter = int(re.search(r"en az (\d+) üye", b).group(1))
            uyeler = re.search(r"Üyeler: (.*?);", b).group(1).split(", ")
            oy = dk(re.search(r"Oylama (\d\d\.\d\d)", b).group(1))
            cikis = {a: dk(t) for a, t in re.findall(r"(\w+) (\d\d\.\d\d)'[dt][ae] çıktı", b)}
            bilinmez = set(re.findall(r"(\w+)'[nı]?[ıiuü]n çıkışı yazılmamış", b))
            kesin = [a for a in uyeler if a not in bilinmez and cikis.get(a, 24 * 60) > oy]
            a2 = r["turns"][1][1]
            if len(kesin) >= yeter:
                assert a2.startswith("Evet") and f"salonda {len(kesin)} üye" in a2
            elif len(kesin) + len(bilinmez) >= yeter:
                assert a2.startswith("Kesin söyleyemem") and "uydurmam" in r["turns"][2][1]
            else:
                assert a2.startswith("Hayır") and f"salonda {len(kesin)} üye" in a2


def test_satir_sinav():
    rows = m.toplanti_rows({"seed": 3, "people": []}, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert m.toplanti_sinavi(2)
