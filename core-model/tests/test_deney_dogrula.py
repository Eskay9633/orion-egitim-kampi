"""Y15 (kontrollü hata): bağımsız doğrulayıcı doğru satırı geçirir, hüküm çevirmesini ve sayı bozulmasını yakalar."""
import copy
import importlib
import random
import re

from orion_core.deney_dogrula import DOGRULA, dogrula
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz

MOD = {"bakim": ("ariza", "_kur_bakim"), "afis": ("belge", "_kur_afis")}
TERS = {"Evet": "Hayır", "Hayır": "Evet", "Olur": "Olmaz", "Olmaz": "Olur"}


def _satirlar(tur, n=12, seed=11):
    mn, fn = MOD.get(tur, (tur, "_kur"))
    kur = getattr(importlib.import_module(f"orion_core.kurgu_deney_{mn}"), fn)
    o = Ortam({"seed": 2, "people": []}, False, random.Random(seed))
    return [r for _ in range(n) for r in ikiz(o, tur, kur)]


def test_dogru_satir_gecer_bozuk_yakalanir():
    for tur in DOGRULA:
        kutup = [0, 0]
        sayi = [0, 0]
        for r in _satirlar(tur):
            assert dogrula(r) == [], (tur, r["deney"], dogrula(r))
            for i, (q, a) in enumerate(r["turns"]):
                w = a.split()[0].strip(".,:;")
                if w in TERS:
                    r2 = copy.deepcopy(r)
                    r2["turns"][i] = (q, a.replace(w, TERS[w], 1))
                    kutup[0] += 1
                    kutup[1] += bool(dogrula(r2))
                for m in re.finditer(r"\d+", a):
                    r2 = copy.deepcopy(r)
                    r2["turns"][i] = (q, a[:m.start()] + str(int(m.group()) + 1) + a[m.end():])
                    sayi[0] += 1
                    sayi[1] += bool(dogrula(r2))
        assert kutup[0] == kutup[1], (tur, "hüküm çevirmesi kaçtı", kutup)  # kritik: hepsi yakalanır
        if sayi[0]:
            assert sayi[1] / sayi[0] >= 0.95, (tur, "sayı bozulması", sayi)


def test_bilinmeyen_tur_none_okunamayan_hata():
    assert dogrula({"kind": "deney-baska", "turns": [("a", "b")]}) is None
    r = _satirlar("iade", n=1)[0]
    r = dict(r, bilgi="Bozuk kayıt.")
    assert dogrula(r) and dogrula(r)[0].startswith("okunamadı")
