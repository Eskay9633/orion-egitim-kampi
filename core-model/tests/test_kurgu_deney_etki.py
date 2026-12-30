"""G07 birleşik etkiler (2026-12-30): dört kol motordan, tür aritmetikten, bağımsız yeniden hesapla doğrulanır"""
import random
from collections import Counter

from orion_core import kurgu_deney_etki as k
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import S_DUNYA_E, DUNYA_E

D = {"seed": 41, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}], "people": []}


def _bagimsiz(v, acik):
    """Motoru çağırmadan tek günün eksiği (bağımsız doğrulayıcı)"""
    w, s, p = v["w"], v["s"], v["p"]
    S = w["a"][1]["S"] + (p["T"] if "kamyon" in acik else 0)
    A = S // 2 if "kesinti" in acik else S
    Dm = s["D0"] + (p["k"] if "talep" in acik else 0)
    kasa = s["C"] + (p["E"] if "maas" in acik else 0)
    if w["f"][0] == "talep":
        if not A:
            return s["N"]
        fiyat, izin = max(s["P0"], min(3 * s["P0"], round(s["P0"] * Dm / A))), A
    else:
        Q = w["f"][1]["Q"]
        fiyat, izin = s["P0"], min(A, Q if A >= Dm else Q // 2)
    return s["N"] - min(s["N"], izin, kasa // fiyat)


def _vakalar(sinav=False, adet=6):
    o = Ortam(None if sinav else D, sinav, random.Random(5))
    for cls in k.SINIF:
        for _ in range(adet):
            v = k.etki_vaka(o, cls, deneme=1500)
            if v:
                yield o, v


def test_dort_kol_bagimsiz_hesapla_ayni_ve_tur_dogru():
    seen = Counter()
    for _, v in _vakalar():
        a, b = v["a"], v["b"]
        e = tuple(_bagimsiz(v, set(x)) for x in [(), (a,), (b,), (a, b)])
        assert e == v["e"]
        assert k.sinif(*e) == v["sinif"]
        seen[v["sinif"]] += 1
    assert set(seen) == set(k.SINIF)  # yedi türün hepsi eğitim dünyalarında gerçekten oluşuyor


def test_tur_tanimlari():
    assert k.sinif(0, 0, 0, 3) == "birlikte-zarar"
    assert k.sinif(4, 2, 1, 0) == "birlikte-gerekli"
    assert k.sinif(3, 0, 0, 0) == "alternatif"
    assert k.sinif(1, 3, 2, 4) == "bagimsiz"
    assert k.sinif(1, 3, 2, 3) == "maskeleme"
    assert k.sinif(0, 1, 1, 4) == "guclendirme"
    assert k.sinif(0, 3, 0, 1) == "azaltma"
    assert k.sinif(2, 2, 2, 2) is None  # hiçbir olay etkisiz: tür uydurulmaz


def test_konusma_kollari_ve_son_soru():
    for o, v in _vakalar(adet=2):
        r = k.konusma(v, o.g)
        assert r and len(r["turns"]) == 5 and r["kind"] == "deney-etki-" + v["sinif"]
        for (q, a), e in zip(r["turns"][:4], v["e"]):
            assert (f"{e} kg eksik kalır." in a) if e else a.endswith("İhtiyaç tamam.")
        son = r["turns"][4][1]
        assert son.split(".")[0] in ("Hayır", "Büyütüyor", "Hafifletiyor") or "örtülüyor" in son
        assert r["license"] == "orion-kendi" and r["source"] == "kurgu-kasaba" and len(r["bilgi"]) <= 313


def test_sinav_ayrik_ve_satirlar_hatta():
    ex = k.etki_sinavi(21)
    assert len(ex) >= 12 and len({x["tur"] for x in ex}) >= 4
    assert all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    egitim = {(v["w"]["f"][0], (v["a"], v["b"])) for _, v in _vakalar(adet=3)}
    assert not egitim & k.AYRIK_ETKI  # sınav birleşimi eğitimde yok
    assert all((x["etki"]["olaylar"][0], x["etki"]["olaylar"][1]) in {p for _, p in k.AYRIK_ETKI} for x in ex)
    rows = k.etki_rows(D, 7)
    assert rows and all(r["bilgi"].split(".")[0] in DUNYA_E for r in rows)
    from orion_core import kurgu_deney
    assert any(r["kind"].startswith("deney-etki-") for r in kurgu_deney.deney_rows(D))
