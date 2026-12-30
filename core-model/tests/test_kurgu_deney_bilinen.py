"""M06 geçmişte bilinen gerçek (2026-12-30): düzeltme gerçeği değiştirir, o anki kararın haklılığını değiştirmez;
erişim kaydı yoksa suçlama yok"""
import random
import re

from orion_core import kurgu_deney_bilinen as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}], "people": [{"name": "Selim Kaya"}]}
GUNNO = {g: i for i, g in enumerate(m.GUN)}


def _dk(s):
    h, mm = s.split(".")
    return int(h) * 60 + int(mm)


def test_karar_metinden_bagimsiz_kurulur():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        for r in m.bilinen_ikiz(o):
            b, t = r["bilgi"], r["turns"]
            bak = [_dk(x) for x in re.search(r"pazartesi ([\d., ]+) saatlerinde", b).group(1).split(", ")]
            cikis = _dk(re.search(r"(\d\d\.\d\d) yola çıktı", b).group(1))
            g, s, hedef = re.match(r"(\w+) (\d\d\.\d\d)'\w+ gelen düzeltmede .+? (\w+) günü kapalı", t[1][0]).groups()
            duz = (GUNNO[g.lower()], _dk(s))
            pazartesi_icin = hedef == "pazartesi"
            gordu = pazartesi_icin and any((0, x) >= duz for x in bak if x <= cikis)
            once = pazartesi_icin and duz <= (0, cikis)
            a3 = t[2][1]
            if not pazartesi_icin:
                assert "açıktı" in t[1][1] and a3.startswith("Hayır.")
            elif gordu:
                assert a3.startswith("Evet")
            elif once:
                assert a3.startswith("Bunu söyleyemem")  # yayındaydı ama görüldüğüne dair kayıt yok
            else:
                assert a3.startswith("Hayır, bunu gösteren bir kanıt yok")
            assert "kapalı" in t[1][1] or not pazartesi_icin


def test_satir_sinav_ve_uretici():
    rows = m.bilinen_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert {r["deney"] for r in rows} == {f"bilinen/{k}" for k in m.KOSUL}
    ex = m.bilinen_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-bilinen" for r in kurgu_deney.deney_rows(D))
