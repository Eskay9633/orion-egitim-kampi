"""D04 stok yaşı: Bilgi'deki lotlar bağımsız yeniden dağıtılır (son kullanma, karantina, ayrılmış mal, yakın tarih önce);
toplam korunur."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_stok import _kur, stok_rows, stok_sinavi


def _bagimsiz(b, talep):
    gun = int(re.search(r"bugün ayın (\d+)\.", b).group(1))
    lot = [(int(n), int(a), int(s)) for n, a, s in re.findall(r"(\d)\. lot (\d+) \w+, son kullanma ayın (\d+)\.", b)]
    rez = int((re.search(r"için (\d+) \w+ ayrılacak", b) or [0, 0])[1])
    kar = "1. lot bozulma" in b
    acik = sorted([[s, a, n] for n, a, s in lot if s >= gun and not (kar and n == 1)])
    satilamaz = sum(a for n, a, s in lot) - sum(x[1] for x in acik)
    for x in acik:
        al = min(rez, x[1]); x[1] -= al; rez -= al
    verilen = []
    for x in acik:
        al = min(talep, x[1]); x[1] -= al; talep -= al
        if al:
            verilen.append((x[2], al))
    return verilen, talep, satilamaz


def test_bagimsiz_dagitim_ve_korunum():
    o = Ortam({"seed": 2, "people": []}, False, random.Random(5))
    for _ in range(200):
        rs = ikiz(o, "stok", _kur)
        assert len(rs) == 4
        for r in rs:
            (q, a), = r["turns"]
            talep = int(re.search(r"(\d+) \w+ (?:satmak|istiyor)", q).group(1))
            verilen, eksik, satilamaz = _bagimsiz(r["bilgi"], talep)
            m = re.search(r"Depodaki (\d+) \w+: (\d+) satılamaz, (\d+) ayrılmış, kalan satılabilir (\d+)\.", a)
            T, sz, rz, kl = map(int, m.groups())
            assert sz == satilamaz and T == sz + rz + kl  # korunum
            if eksik:
                assert a.startswith("Hepsini veremezsin") and f"{eksik} eksik kalır" in a
            else:
                assert a.startswith("Evet") and " ve ".join(f"{n}. lottan {x}" for n, x in verilen) in a


def test_satir_ve_sinav():
    rows = stok_rows({"seed": 3, "people": []}, 4)
    assert rows and all(r["ikiz_adet"] == 4 for r in rows)
    assert stok_sinavi()
