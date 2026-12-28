"""Kalıp başına sınır (2026-12-25, C adımı): tek cevap iskeleti aileyi dolduramaz."""
import random
from collections import Counter

from orion_core import kurgu
from orion_core.cesitlilik import skel


def _row(i, a):
    return {"kind": "iliski-say", "q": f"Soru {i}", "a": a}


def test_ayni_kalip_sinirlanir_farkli_kalip_gecer():
    tek = [_row(i, f"Satırları tek tek sayalım: {i} satırın hepsinde Ayşe var. Cevap: {i}.") for i in range(1000)]
    # 2026-12-28: seçim önce farklı kalıpları alır (_sirala); farklı satır az olsun ki tek kalıp sınıra dayansın
    farkli = [_row(f"Ç{i}", f"Bugün {i} kişi geldi, kural {'ab' * (i % 7 + 1)} diyor ve sonuç {'xy' * (i % 9 + 1)}.") for i in range(10)]
    kept, _, _ = kurgu.select(tek + farkli, 3000, random.Random(3))
    c = Counter(skel(r["a"]) for r in kept)
    en = c.most_common(1)[0][1]
    assert en <= max(kurgu.KALIP_EN_AZ, int(3000 * kurgu.KALIP_PAY))
    # aile sınırının kalanını çeşitli satırlar doldurur
    assert sum(1 for r in kept if r["q"].startswith("Soru Ç")) == len(kept) - en
    assert kurgu.select.kalip_atilan["iliski"] > 0


def test_alinti_cevap_kalip_sayilmaz():
    rows = [_row(i, f"«Duyuru {i}: pazar yarın kurulur»") for i in range(500)]
    kept, _, _ = kurgu.select(rows, 5000, random.Random(1))
    assert len(kept) > kurgu.KALIP_EN_AZ and not kurgu.select.kalip_atilan
