"""İ17 deney tasarımı (2026-12-30): ilk (karışık) deneyden hüküm yok; çapraz düzenin sonucu soru metnindeki sayılardan
ayrıca okunur; dört koşulun ilk görünümü aynı, karar farklı"""
import random
import re

from orion_core import kurgu_deney_tasarim as m
from orion_core.kurgu_deney import Ortam

D = {"seed": 4, "people": []}


def test_bagimsiz_karar_ve_ayni_ilk_gorunum():
    o = Ortam(D, False, random.Random(5))
    for _ in range(150):
        rs = m.tasarim_ikiz(o)
        assert len({r["bilgi"] for r in rs}) == 1  # ilk deney görünümü ikizde aynı
        kararlar = set()
        for r in rs:
            t = r["turns"]
            assert t[0][1].startswith("Bu deneyden söyleyemem")
            sayi = [int(x) for x in re.findall(r"(\d+) cm", t[2][0])]
            d1, d2 = sayi[0] - sayi[1], sayi[2] - sayi[3]
            esik = int(re.search(r"en az (\d+) cm", r["bilgi"]).group(1))
            if d1 >= esik and d2 >= esik:
                k = "A"; assert "A en az" in t[2][1]
            elif d1 <= -esik and d2 <= -esik:
                k = "B"; assert "B daha uzun" in t[2][1]
            elif abs(d1) < esik and abs(d2) < esik:
                k = "yok"; assert "belirgin fark yok" in t[2][1]
            else:
                k = "?"; assert "karar veremem" in t[2][1]
            kararlar.add(k)
            assert t[3][1].startswith("Hayır")
        assert kararlar == {"A", "B", "yok", "?"}


def test_ikiz_ve_sinav():
    rows = m.tasarim_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert m.tasarim_sinavi(2)
