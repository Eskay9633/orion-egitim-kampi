"""M03 yarım takip (2026-12-30): her turda etkin gün/yön/sıra bağımsız izleyiciyle; ötekiler korunur"""
import random
import re

from orion_core import kurgu_deney_takip as m
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E

D = {"seed": 31, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}, {"name": "Karaağaç"}], "people": []}


def _izle(w, sorular):
    """Kullanıcının sözünü okuyarak durumu ayrıca kurar; çizelgeyi bilgi metninden okur"""
    b = m.bilgi(w)
    tablo = {}
    for ad, adg in (("hafta içi", "Hafta içi"), ("cuma", "Cuma"), ("cumartesi", "Cumartesi")):
        s = re.search(adg + r" gidiş ([\d., ]+); dönüş ([\d., ]+)\.", b)
        tablo[(ad, "gidis")] = s.group(1).split(", ")
        tablo[(ad, "donus")] = s.group(2).split(", ")
    gun, yon, sira, out = w["yarin"], "gidis", 0, []
    for q in sorular:
        if q in ("Dönüşte?", "Gidişte?"):
            yon = "donus" if q == "Dönüşte?" else "gidis"
        elif q.startswith("Peki "):
            gun = q[5:-1]
        elif q == "Sonuncusu?":
            sira = -1
        elif q == "Ondan sonraki?":
            sira = (sira if sira >= 0 else len(tablo[(m.blok(gun), yon)]) - 1) + 1
        elif q == "Ya öbürü?":
            out.append("SOR")
            continue
        elif q == "İkinci seferi.":
            sira = 1
        bl = m.blok(gun)
        if bl is None:
            out.append(None)
            continue
        liste = tablo[(bl, yon)]
        out.append(liste[sira] if -len(liste) <= sira < len(liste) else "YOK")
    return out


def test_bagimsiz_izleyiciyle_ayni():
    o = Ortam(D, False, random.Random(4))
    for _ in range(200):
        w = m.dunya(o)
        for dz in m.DIZI:
            t = m.konusma(w, dz)
            beklenen = _izle(w, [q for q, _ in t[1:]])
            for (q, a), b in zip(t[1:], beklenen):
                if b == "SOR":
                    assert a.endswith("kastediyorsun?")
                elif b is None:
                    assert "sefer yok" in a
                elif b == "YOK":
                    assert "ondan sonra sefer yok" in a
                else:
                    assert f"{b}'" in a, (q, a, b)


def test_ayni_soru_onceki_tura_gore_degisir():
    o = Ortam(D, False, random.Random(6))
    fark = 0
    for _ in range(100):
        w = m.dunya(o)
        a = dict(m.konusma(w, m.DIZI[0]))["Peki cuma?"]
        b = dict(m.konusma(w, m.DIZI[1]))["Peki cuma?"]
        fark += a != b
    assert fark == 100


def test_satir_sinav_ve_uretici():
    rows = m.takip_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    ex = m.takip_sinavi(3)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-takip" for r in kurgu_deney.deney_rows(D))
