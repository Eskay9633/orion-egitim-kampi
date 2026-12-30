"""G05 parça-bütün (2026-12-30): kesinlik kaba kuvvetle, iki kez sayma kümeyle doğrulanır"""
import itertools
import random

from orion_core import kurgu_deney_parca as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def _kaba(n, k, rapor, m_, hedef):
    """Bütün 2^n atamayı dener: görünen sayılarla uyumlu dünyalarda hedef ev hep aynı mı?"""
    gor = set()
    for a in itertools.product((0, 1), repeat=n):
        if sum(a) != k or (rapor is not None and sum(a[i] for i in rapor) != m_):
            continue
        gor.add(a[hedef])
    return gor.pop() == 1 if len(gor) == 1 else None


def test_belirli_kaba_kuvvetle_ayni():
    g = random.Random(2)
    for _ in range(600):
        n = g.randrange(3, 11)
        r = g.randrange(1, n)
        rapor = list(range(r))
        a = [g.random() < g.choice([0.2, 0.5, 0.9, 1.0]) for _ in range(n)]
        k, m_ = sum(a), sum(a[:r])
        hedef = g.randrange(n)
        assert m.belirli(False, n, k, None, None) == _kaba(n, k, None, None, hedef)
        assert m.belirli(hedef < r, n, k, r, m_) == _kaba(n, k, rapor, m_, hedef)


def test_kapsamlar_ve_gercek_dunya():
    o = Ortam(D, False, random.Random(4))
    tur = set()
    for _ in range(150):
        w = m.dunya(o)
        s = m.sayilar(w)
        u = len({e["id"] for e in w["evler"] if e["bagli"] and (e["sokak"] or e["koop"])})
        assert s["u"] == u == s["a"] + s["b"] - s["c"]
        for kp in m.KAPSAM:
            b, t = m.konusma(w, kp)
            a1 = t[0][1]
            if kp == "genel":
                tur.add(("genel", a1.split(".")[0]))
            if kp in ("sokak", "yeni"):
                tur.add((kp, a1.split(".")[0]))
                idx = w["eski"] if kp == "sokak" else w["yeni"]
                v = w["evler"][idx]["bagli"]
                if a1.startswith("Evet"):
                    assert v  # kesin "evet" gerçek dünyayla çelişemez
                if a1.startswith("Hayır"):
                    assert not v
            if kp == "ortak" and not w["ortak_var"]:
                assert a1.startswith("Kesin değil") and str(s["u"]) not in a1.split(":")[0]
    assert {("genel", "Kesin değil"), ("sokak", "Evet"), ("sokak", "Hayır"), ("sokak", "Kesin değil"),
            ("yeni", "Kesin değil")} <= tur


def test_satir_sinav_ve_uretici():
    rows = m.parca_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert {r["deney"] for r in rows} == {f"parca/{k}" for k in m.KAPSAM}
    ex = m.parca_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-parca" for r in kurgu_deney.deney_rows(D))
