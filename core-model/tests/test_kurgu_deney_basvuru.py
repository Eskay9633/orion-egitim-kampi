"""İ04 başvuru (2026-12-30): bekleme sırası Bilgi metninden ayrıca yürütülür; eksik belge atlanır ama sıra kaybolmaz,
geçici hakla alınan yer "kesin" denmez, çekilme yer açmaz"""
import random
import re

from orion_core import kurgu_deney_basvuru as m
from orion_core.kurgu_deney import Ortam

D = {"seed": 3, "towns": [{"name": "Çamlıca"}], "people": []}


def _yurut(b):
    liste = re.search(r"sırayla: (.*?)\. Sen", b).group(1).split(", ")
    sen = re.search(r"Sen (\w+)\.", b).group(1)
    eks = set((re.search(r"Belgesi eksik: (.*?)\.", b) or [None, ""])[1].split(", ")) - {""}
    sira, yer = list(liste), []
    for x, tur in re.findall(r"(\d+) (kişi ayrılacak|ek kontenjan)", b):
        for _ in range(int(x)):
            uygun = [k for k in sira if k not in eks]
            if uygun:
                sira.remove(uygun[0])
                yer.append(uygun[0])
    return liste, sen, yer, sira


def test_bagimsiz_sira():
    o = Ortam(D, False, random.Random(6))
    for _ in range(150):
        for r in m.basvuru_ikiz(o):
            liste, sen, yer, sira = _yurut(r["bilgi"])
            t = r["turns"]
            assert t[0][1].startswith(f"Şu an listede {liste.index(sen) + 1}. kişisin")
            if sen in yer:
                assert "sana" in t[1][1]
                gecici = "Geçici belge hakkı: " + sen in r["bilgi"]
                assert ("kesinleşmiş sayılmaz" in t[2][1]) == gecici and ("kesinleşti" in t[2][1]) == (not gecici)
            else:
                assert f"Sen listede {sira.index(sen) + 1}. kişi oluyorsun" in t[1][1]
                if "çekilecek" in r["bilgi"]:
                    cek = re.search(r"(\w+) listeden çekilecek", r["bilgi"]).group(1)
                    assert f"{[k for k in sira if k != cek].index(sen) + 1}. kişi olursun" in t[2][1]
                    assert "yer açmaz" in t[2][1]
                else:
                    atlanan = re.search(r"(\w+) belgesi eksik olduğu için", t[1][1]).group(1)
                    assert t[2][1].startswith(atlanan)  # tamamlayınca yer yine önündekine


def test_ikiz_ve_sinav():
    rows = m.basvuru_rows(D, 2)
    assert len(rows) == 8 and len({r["ikiz_id"] for r in rows}) == 2
    assert m.basvuru_sinavi(2)
