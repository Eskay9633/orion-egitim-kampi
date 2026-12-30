"""İ12 çok cihazlı dosya (2026-12-30): bağımsız değişiklik kaybolmaz, gerçek çakışma çözülmüş gösterilmez,
ortak başlangıç yoksa kesin hüküm yok"""
import random
import re

from orion_core import kurgu_deney_dosya as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}],
     "people": [{"name": n} for n in ("Selim Kaya", "Ayşe Demir", "Nur Ak", "Cem Er", "Ece Tan", "Mert Su")]}


def _liste(s):
    return dict(x.split(": ", 1) for x in s.split(", ")) if s else {}


def _oku(bilgi):
    """Bilgi metninden üç listeyi ayrıca okur"""
    g = lambda p: _liste(re.search(p + r"[^:]*\): (.*?)\.(?: Bilgisayar|$)", bilgi).group(1))
    t = re.search(r"ortak liste: (.*?)\. Telefon", bilgi)
    return (_liste(t.group(1)) if t else None), g("Telefon"), g("Bilgisayar")


def _beklenen(t, a, b):
    """Bağımsız hesap: her cihazın değişiklik kümesi; aynı yolcuya farklı değişiklik = çakışma"""
    da = {k: a.get(k) for k in set(t) | set(a) if t.get(k) != a.get(k)}
    db = {k: b.get(k) for k in set(t) | set(b) if t.get(k) != b.get(k)}
    cak = {k for k in da.keys() & db.keys() if da[k] != db[k]}
    son = dict(t)
    for k, v in list(da.items()) + list(db.items()):
        if k in cak:
            continue
        if v is None:
            son.pop(k, None)
        else:
            son[k] = v
    for k in cak:
        son.pop(k, None)
    return son, cak


def test_birlesim_bilgi_metninden_bagimsiz_hesapla_ayni():
    o = Ortam(D, False, random.Random(4))
    gorulen = set()
    for _ in range(150):
        for r in m.dosya_ikiz(o):
            t, a, b = _oku(r["bilgi"])
            son_cevap = r["turns"][-1][1]
            k = r["deney"].split("/")[1]
            gorulen.add(k)
            if t is None:
                assert k == "baslangic_yok" and "bilemem" in son_cevap and "Birleşik" not in son_cevap
                assert "söyleyemem" in r["turns"][1][1]
                continue
            son, cak = _beklenen(t, a, b)
            if cak:
                assert "gerçek bir çakışma" in son_cevap and "seçemem" in son_cevap
                kalan = _liste(re.search(r"çakışmasız: (.*)\.$", son_cevap).group(1).replace("başka kayıt yok", ""))
                assert kalan == son
            else:
                assert _liste(re.search(r"Birleşik liste: (.*)\.$", son_cevap).group(1)) == son
                # en yeni dosya (bilgisayar) tek başına telefondaki değişikliği kaybediyorsa bu söylenir
                assert (son != b) == ("kaybolur" in son_cevap)
    assert gorulen == set(m.KOSUL)


def test_satir_sinav_ve_uretici():
    rows = m.dosya_rows(D, 2)
    assert len(rows) == 10 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.dosya_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-dosya" for r in kurgu_deney.deney_rows(D))
