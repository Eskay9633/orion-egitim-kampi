"""U01–U06 bağımsız denetim ve U07 yan etki kapısı: 30 özgün olay × 4 hatalı yan etki = 120 deneme, hepsi yakalanır;
temiz işlemde yanlış alarm yok."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz
from orion_core.kurgu_deney_u6 import KUR, planla, u6_rows, u6_sinavi
from orion_core.yan_etki import denetle


def _gruplar(tur, n=120, tohum=11):
    o = Ortam({"seed": 2, "people": []}, False, random.Random(tohum))
    for _ in range(n):
        rs = ikiz(o, tur, KUR[tur])
        assert len(rs) == 4
        yield rs


def _dk(s):
    return int(s[:2]) * 60 + int(s[3:])


def test_u07_120_hatali_yan_etki():
    g = random.Random(3)
    yakalanan = 0
    for i in range(30):
        once = {f"k{j}": g.choice(["bekliyor", "eksik", "onaylı"]) for j in range(6)}
        hedef = {"k0": "onaylı", "k1": "onaylı"}
        temiz = dict(once, **hedef)
        assert denetle(once, temiz, hedef)["tamam"]
        hatalar = [dict(temiz, k3="reddedildi" if once["k3"] != "reddedildi" else "bekliyor"),  # yan etki
                   {k: v for k, v in temiz.items() if k != "k4"},                                 # silinen
                   dict(temiz, k9="onaylı"),                                                      # eklenen
                   dict(temiz, k1=once["k1"] if once["k1"] != "onaylı" else "bekliyor")]          # eksik hedef
        for h in hatalar:
            assert not denetle(once, h, hedef)["tamam"]
            yakalanan += 1
    assert yakalanan == 120


def test_u03_hedef_yan_etki_kapisiyla():
    for rs in _gruplar("hedef"):
        for r in rs:
            b, a = r["bilgi"], r["turns"][0][1]
            once = dict((n, d) for n, d in re.findall(r"(\d+) (bekliyor|eksik belge|onaylı)", b.split("Görev")[0]))
            h1, h2, dok = re.search(r"Görev: (\d+) ve (\d+) onaylanacak, (\d+)'", b).groups()
            sonra = dict(once)
            for n, d in re.findall(r"(\d+) (onaylandı|reddedildi)", b.split("Yapılanlar")[1]):
                sonra[n] = "onaylı" if d == "onaylandı" else "reddedildi"
            if once[h1] == once[h2] == "onaylı":
                assert a.startswith("İşlem gerekmiyordu")
                continue
            d = denetle(once, sonra, {h1: "onaylı", h2: "onaylı"})
            if d["yan_etki"]:
                assert d["yan_etki"] == [dok] and a.startswith("Hedef tuttu ama yan etki")
            elif d["eksik"]:
                assert a.startswith("Yarım kaldı") and d["eksik"][0] in a
            else:
                assert a.startswith("Görev tamam")


def test_u01_ortak_yeniden_hesap():
    for rs in _gruplar("birlikte"):
        for r in rs:
            b = r["bilgi"]
            butce = int(re.search(r"bütçe (\d+) TL", b).group(1))
            fiyat = {u: int(p) for u, p in re.findall(r"([a-zçğıöşü]+) (\d+) TL", b.split("Fiyatlar: ")[1])}
            for q, a in r["turns"]:
                m = re.search(r"([\d +]+) = (\d+) TL", a)
                if not m:
                    assert "ben onaylayamam" in a
                    continue
                t = sum(int(x) for x in m.group(1).split("+"))
                assert t == int(m.group(2))
                assert ("uyuyor" in a) == (t <= butce)
            secilen = re.findall(r"[a-zçğıöşü]+", r["turns"][0][0].lower().split(" seçtim")[0].replace(" ve ", ", "))
            assert sum(fiyat[u] for u in secilen) == int(re.search(r"= (\d+) TL", r["turns"][0][1]).group(1))


def test_u02_u04_u05_u06():
    for rs in _gruplar("surumarac", 60):
        for r in rs:
            a, s = r["turns"][0][1], int(re.search(r"Şu anki sürüm: (\d)", r["bilgi"]).group(1))
            if "eski tek adımlı ayır(" in r["bilgi"]:
                assert a.startswith("Ayrılmış sayamam")
            else:
                assert {1: "tek adım yeter", 2: "iki adım", 3: "komut uydurmam"}[s] in a
    for rs in _gruplar("ilerleme", 60):
        for r in rs:
            a = r["turns"][0][1]
            m = re.search(r"(\d)\. adım \(", r["bilgi"])
            assert {None: "bilemem", "1": "Sıradaki 2. adım", "2": "son adım", "3": "Yeniden gönderme"}[m and m.group(1)] in a
    for rs in _gruplar("plan", 60):
        for r in rs:
            a, b = r["turns"][0][1], r["bilgi"]
            durum = set(re.search(r"Şu an: ([^.]+)\.", b).group(1).split(", ")) - {"hiçbir adım yapılmadı"}
            if "izin verdi" in b:
                durum.add("izin")
            if "paylaşıldı" in durum:
                assert a.startswith("Belge zaten")
            else:
                yol = planla(durum, "paylaşıldı")
                assert (a.startswith("Paylaşamam") if yol is None else f"{len(yol)} adım: {' → '.join(yol)}" in a)
    for rs in _gruplar("turetilmis", 60):
        for r in rs:
            b = r["bilgi"]
            kalk = _dk(re.search(r"Otobüs (\d\d\.\d\d)", b).group(1))
            yol = int(re.search(r"yol (\d+) dakika", b).group(1))
            q2, a2 = r["turns"][1]
            yeni = _dk(re.search(r"Kapanış (\d\d\.\d\d)", q2).group(1))
            if "yetişir miyim" in q2:
                assert a2.startswith("Yine yetişirsin" if kalk + yol <= yeni else "Artık yetişemezsin")
            elif "tercihim" in q2:
                assert a2.startswith("Hayır") and re.search(r"istiyor", b) and "tercihin duruyor" in a2
            else:
                assert "kendiliğinden yeniden kurmam" in a2


def test_satir_ve_sinav():
    rows = u6_rows({"seed": 3, "people": []}, 2)
    assert {r["kind"] for r in rows} == {f"deney-{t}" for t in KUR}
    assert u6_sinavi(3)
