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


def test_kaynak_atfi_denetimi():
    """Uydurma ya da yanlış tarihli atıf yakalanır; ikinci aramada yeniden başlayan numara doğru okunur."""
    from orion_core.bagimsiz_denetim import kaynak_denetim
    iyi = {"kind": "deney-arastir", "bilgi": "", "turns": [
        ["ara", "Arama «x»: [1] a.bel.tr (3 Nisan): eski. [2] b.org (4 Nisan): söylenti."],
        ["yine", "Arama «y»: [1] c.bel.tr (5 Nisan): resmî. Kaynak: [1] c.bel.tr (5 Nisan)."]]}
    assert kaynak_denetim([iyi]) == {"atif": 1, "hata": 0, "ornek": []}
    for bozuk in ("Kaynak: [1] a.bel.tr (5 Nisan).", "Kaynak: [3] c.bel.tr (5 Nisan).", "Kaynak: [1] c.bel.tr (6 Nisan)."):
        r = {**iyi, "turns": [iyi["turns"][0], ["yine", "Arama «y»: [1] c.bel.tr (5 Nisan): resmî. " + bozuk]]}
        assert kaynak_denetim([r])["hata"] == 1, bozuk
