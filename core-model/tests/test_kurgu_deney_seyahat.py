"""İ01 seyahat (2026-12-30): aktarma, dolu sefer, değişim hakkı ve erteleme Bilgi metninden ayrıca hesaplanır"""
import random
import re

from orion_core import kurgu_deney_seyahat as m
from orion_core.kurgu_deney import Ortam

D = {"seed": 5, "towns": [{"name": "Çamlıca"}, {"name": "Karaağaç"}],
     "people": [{"name": n} for n in ("Selim Kaya", "Ayşe Demir", "Nur Ak")]}
dk = lambda s: int(s[:2]) * 60 + int(s[3:])
s_ = lambda x: f"{x // 60:02d}.{x % 60:02d}"


def _oku(b):
    bin1, yol1 = re.search(r"(\d\d\.\d\d) otobüsü, merkeze (\d+) dk", b).groups()
    seferler = [dk(x) for x in re.search(r"seferleri ([\d., ]+), yol", b).group(1).split(", ")]
    yol2 = int(re.search(r"yol (\d+) dk\.", b).group(1))
    dolu = {dk(x) for x in re.findall(r"(\d\d\.\d\d) seferi dolu", b)}
    akt = int(re.search(r"Aktarma en az (\d+)", b).group(1))
    tek = "tek bilet (" in b
    top, yuru = re.search(r"Toplantı (\d\d\.\d\d), duraktan (\d+) dk", b).groups()
    return dk(bin1), int(yol1), seferler, yol2, dolu, akt, tek, dk(top), int(yuru)


def test_bagimsiz_hesap():
    o = Ortam(D, False, random.Random(8))
    for _ in range(120):
        for r in m.seyahat_ikiz(o):
            bin1, yol1, sf, yol2, dolu, akt, tek, top, yuru = _oku(r["bilgi"])
            t = r["turns"]
            gec = int(re.search(r"(\d+) dakika gecikti", t[0][0]).group(1))
            hazir = bin1 + yol1 + gec + akt
            if hazir <= sf[0]:
                assert t[0][1].startswith("Yetişirsin")
                assert f"= {s_(sf[0] + yol2 + yuru)}" in t[-1][1] and t[-1][1].startswith("Evet")
                continue
            assert t[0][1].startswith("Yetişemezsin")
            assert ("ücretsiz" in t[1][1]) == tek and ("değişim hakkı yok" in t[1][1]) == (not tek)
            sefer = next(x for x in sf if x >= hazir and x not in dolu)
            var = sefer + yol2 + yuru
            assert f"= {s_(var)}" in t[2][1] and t[2][1].startswith("Hayır" if var > top else "Evet")
            if var > top:
                ert = int(re.search(r"Toplantı (\d+) dakika ertelendi", t[3][0]).group(1))
                assert ("Şimdi yetişirsin" in t[3][1]) == (var <= top + ert)


def test_ikiz_ve_sinav():
    rows = m.seyahat_rows(D, 3)
    assert len(rows) == 12 and len({r["ikiz_id"] for r in rows}) == 3
    assert {r["deney"].split("/")[1] for r in rows} == set(m.KOSUL)
    assert m.seyahat_sinavi(2)
