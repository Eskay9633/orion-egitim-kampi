"""M02 ortak kaynak (2026-12-30): paylaşım kaba kuvvetle; kural yoksa kazanan uydurulmaz"""
import random

from orion_core import kurgu_deney_ortak as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def _kaba(c, ihtiyac, rez, kural, gelis):
    """Bütün geçerli dağıtımları sayar: kimse istediğinden fazla almaz, rezervasyon (kapasite yettiğince, geliş sırasıyla)
    korunur, kapasite yettiği sürece kimse boşuna eksik kalmaz; kural 'sira' ise önce gelen doyurulur."""
    A, B = list(ihtiyac)
    kalan, gar = c, {}
    for k in gelis:
        gar[k] = min(rez.get(k, 0), ihtiyac[k], kalan)
        kalan -= gar[k]
    sonuc = []
    for a in range(ihtiyac[A] + 1):
        for b in range(ihtiyac[B] + 1):
            if a + b > c or a < gar[A] or b < gar[B] or a + b < min(c, ihtiyac[A] + ihtiyac[B]):
                continue
            if kural == "sira":
                ilk = gelis[0]
                al = {A: a, B: b}
                if al[ilk] < min(ihtiyac[ilk], c - gar[gelis[1]]):
                    continue
            sonuc.append({A: a, B: b})
    return {k: (min(x[k] for x in sonuc), max(x[k] for x in sonuc)) for k in (A, B)}


def test_paylas_kaba_kuvvetle_ayni_ve_kuralsiz_kazanan_yok():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        w = m.dunya(o)
        for c in (w["c"], w["c2"]):
            for rez in ({}, {w["A"]: w["rez"]}):
                for kural in ("sira", None):
                    assert m.paylas(c, w["ihtiyac"], rez, kural, w["gelis"]) == _kaba(c, w["ihtiyac"], rez, kural, w["gelis"])
        t = m.konusma(w, None)
        if sum(w["ihtiyac"].values()) > w["c"]:
            assert "söyleyemem" in t[1][1] and "söyleyemem" not in m.konusma(w, "sira")[1][1]


def test_satir_sinav_ve_uretici():
    rows = m.ortak_rows(D, 3)
    assert len(rows) == 6 and len({r["ikiz_id"] for r in rows}) == 3
    ex = m.ortak_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-ortak" for r in kurgu_deney.deney_rows(D))
