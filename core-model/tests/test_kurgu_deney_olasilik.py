"""G06 olasılıklı dünyalar (2026-12-30): dağılım önce, gerçekleşme bağımsız; sıklık beklenenle istatistikle karşılaştırılır"""
import math
import random
from collections import defaultdict

from orion_core import kurgu_deney_olasilik as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def test_gerceklesme_sikligi_beklenenle_uyumlu():
    o = Ortam(D, False, random.Random(4))
    tek, tekrar = defaultdict(list), defaultdict(list)
    for i in range(3000):
        w = m.dunya(o, i, "olasilik-testi")
        tek[w["p"]].append(w["yagdi"])
        tekrar[w["p"]].append(w["tekrar"])
    for p, xs in tek.items():
        n, q = len(xs), p / 100
        assert abs(sum(xs) / n - q) < 4 * math.sqrt(q * (1 - q) / n) + 1e-9, p  # tek gerçekleşme
        t = tekrar[p]
        assert abs(sum(t) / (len(t) * m.TEKRAR) - q) < 4 * math.sqrt(q * (1 - q) / (len(t) * m.TEKRAR)), p


def test_gerceklesme_konusmadan_ve_istenen_sonuctan_bagimsiz():
    # aynı dünya sırası ve tohum: öteki rastgele akış ne olursa olsun yağış kaydı aynı çekilişten gelir
    a = m.dunya(Ortam(D, False, random.Random(1)), 5, "t")
    b = m.dunya(Ortam(D, False, random.Random(99)), 5, "t")
    r = random.Random("t-gerceklesme-5").random()
    assert a["yagdi"] == (r < a["p"] / 100) and b["yagdi"] == (r < b["p"] / 100)
    # olasılık sonuçtan sonra değişmez: konuşmanın her turu aynı p'yi söyler
    o = Ortam(D, False, random.Random(7))
    gor = set()
    for i in range(300):
        w = m.dunya(o, i, "k")
        t = m.konusma(w)
        assert all(f"yüzde {w['p']}" in x for x in (t[0][1], t[3][1]))
        assert t[2][1].startswith("Tek bir gün bunu kanıtlamaz")
        ea, ek_ = m.beklenen(w)
        assert ("karar makuldü" in t[2][1]) == (ea <= ek_)  # kararın niteliği sonuçtan değil hesaptan
        gor.add((w["yagdi"], ea <= ek_))
    assert len(gor) == 4  # iyi karar + kötü sonuç ve kötü karar + iyi sonuç ikisi de var


def test_satir_sinav_ve_uretici():
    rows = m.olasilik_rows(D, 4)
    assert len(rows) == 4 and all(r["kind"] == "deney-olasilik" and "olasilik" in r for r in rows)
    ex = m.olasilik_sinavi(5)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-olasilik" for r in kurgu_deney.deney_rows(D))
