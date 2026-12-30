"""M05 eksik arama sonucu (2026-12-30): erken vazgeçme yok, tekrar bir kez sayılır, açılmayan sayfa kesinlik vermez"""
import random
import re

from orion_core import kurgu_deney_arama as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}], "people": [{"name": "Selim Kaya"}]}


def _oku(metin):
    """Kullanıcının yapıştırdığı sayfa metninden kayıtları ayrıca okur"""
    return re.findall(r"No (\d+) ([^,]+), (ücretsiz|ücretli), kayıt (\d+) Ocak", metin)


def test_cevaplar_sayfa_metninden_bagimsiz_sayimla_ayni():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        w = m.dunya(o)
        for du in m.DURUM:
            t = m.konusma(w, du)
            # son sayfa görülmeden hiçbir turda "yok" kesinliği yok
            for q, a in t[:2]:
                assert "diyemem" in a
            gorulen = [x for q, _ in t if "sayfa" in q for x in _oku(q)]
            uc = sorted({int(n) for n, _, u, _ in gorulen if u == "ücretsiz"})
            assert t[-1][1].startswith(f"{len(uc)} farklı ücretsiz kurs")
            tekrar = len(gorulen) - len({n for n, *_ in gorulen})
            assert ("bir kez saydım" in t[-1][1]) == (tekrar > 0)
            hedef = [x for x in gorulen if x[1] == w["aranan"]]
            if du == "erisilemedi":
                assert not hedef and t[2][1].startswith("Hayır, bunu söyleyemem")
            elif du == "yok":
                assert not hedef and "katalogda yok" in t[2][1]
            else:
                acik = int(hedef[0][3]) >= w["bugun"]
                assert t[3][1].startswith("Evet" if acik else "Hayır") and acik == (du == "bulundu")


def test_satir_sinav_ve_uretici():
    rows = m.arama_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.arama_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-arama" for r in kurgu_deney.deney_rows(D))
