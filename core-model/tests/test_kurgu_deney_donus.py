"""G01 geri besleme (2026-12-30): fiyat → tercih → talep → stok → yeni fiyat; karşı olgu ve kontrol ikizi"""
import random

from orion_core import kurgu_deney_donus as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import DUNYA_E, S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def _musteri_musteri(p, s, c, n, eski=None, pay=0.0):
    """Bağımsız: müşterileri tek tek yürütür (motorun toplu hesabını kullanmaz)"""
    A, B = sorted(p)
    n_eski = round(n * pay) if eski else 0
    secim = []
    for i in range(n):
        f = eski if i >= n - n_eski else p
        ea, eb = f[A] + c[A], f[B] + c[B]
        grup = [j for j in range(n) if (j >= n - n_eski) == (i >= n - n_eski)]
        secim.append(A if ea < eb else B if eb < ea else (A if grup.index(i) < len(grup) - len(grup) // 2 else B))
    talep = {A: secim.count(A), B: secim.count(B)}
    kalan = dict(s)
    alan = {A: 0, B: 0}
    acikta = {A: 0, B: 0}
    for x in secim:
        if kalan[x]:
            kalan[x] -= 1
            alan[x] += 1
        else:
            acikta[x] += 1
    for x, o in ((A, B), (B, A)):
        gec = min(acikta[x], kalan[o])
        kalan[o] -= gec
        alan[o] += gec
    return talep, alan, n - sum(alan.values())


def test_gun_bagimsiz_hesapla_ve_korunum():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        w = m.dunya(o, o.g.random() < 0.5)
        k = m.kos(w)
        for g, eski, pay in ((k["g1"], None, 0), (k["g2_eski"], w["p"], w["eski_pay"])):
            talep, alan, bos = _musteri_musteri(g["p"], g["s"], w["c"], w["n"], eski, pay)
            assert (g["talep"], g["satis"], g["bos"]) == (talep, alan, bos)
        for g in (k["g1"], k["g2"], k["g3"], k["g2_eski"], k["g2_sabit"]):
            assert all(g["satis"][x] <= g["s"][x] for x in g["s"])  # stoktan fazla satılmaz
            assert sum(g["talep"].values()) == w["n"] and sum(g["satis"].values()) + g["bos"] == w["n"]
        assert k["g2"]["p"] == k["g1"]["yeni_p"] and k["g2"]["s"] == k["g1"]["yeni_s"]  # dün akşam = bugün sabah


def test_dongu_gercekten_degistiriyor_ve_kontrol_degistirmiyor():
    o = Ortam(D, False, random.Random(5))
    fark = 0
    for _ in range(100):
        yakin, uzak = m.donus_ikiz(o)
        assert yakin["turns"][2][1].startswith("Hayır") and uzak["turns"][2][1].startswith("Evet")
        assert yakin["bilgi"].split(":")[1] == uzak["bilgi"].split(":")[1]  # aynı başlangıç, yalnız yol farkı
        fark += yakin["donus"]["talep"][1] != yakin["donus"]["talep"][0]
    assert fark > 50  # tepki açıkken ikinci günün dağılımı birinci günden farklı


def test_satir_sinav_ve_uretici():
    rows = m.donus_rows(D, 3)
    assert len(rows) == 6 and len({r["ikiz_id"] for r in rows}) == 3
    assert all(r["bilgi"].split(".")[0] in DUNYA_E and len(r["turns"]) == 6 for r in rows)
    ex = m.donus_sinavi(4)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-donus" for r in kurgu_deney.deney_rows(D))
