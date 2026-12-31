"""K02 gerekli tur bağımlılığı: bağımsız yeniden hesap (motor çağrılmaz). Koşul söylenince cevap ona göre; tur çıkarılınca
cevap değişir ya da koşul kararı değiştirmiyorsa aynı kalır; ilgisiz tur cevabı değiştirmez."""
import random
import re

from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_turbag import TURLER, _kur, turbag_rows, turbag_sinavi

def _d():
    return {"seed": 2, "people": []}


def _sayilar(s):
    return [int(x) for x in re.findall(r"\d+", s)]


def _dk(x):
    h, m = x.split(".")
    return int(h) * 60 + int(m)


def _bagimsiz(tur, b, kosul, soru, cevap_bagli, cevap_yok):
    """Bilgi + koşul + sorudan beklenen bağlı cevabın ana sayısını ve koşulun kararı değiştirip değiştirmediğini bulur"""
    if tur == "bilet":
        taban, km = _sayilar(b.split("Otobüs bileti")[1])[0], _sayilar(b.split("–")[-1])[0]
        assert f"= {(taban + km) / 2:g}".replace(".", ",") in cevap_bagli
        assert f"{taban} + {km} = {taban + km} TL" in cevap_yok
        return True
    if tur == "gubre":
        sinir, kucuk, sinir2, buyuk = _sayilar(b.split("Gübre kutusunda:")[1])[:4]
        cap = _sayilar(kosul)[0]
        adet = _sayilar(soru)[0]
        g = buyuk if cap >= sinir else kucuk
        assert f"{adet} × {g} = {adet * g} g" in cevap_bagli
        return True
    if tur == "kargo":
        ucret, esik = _sayilar(b.split("köylere")[1])[0], _sayilar(b.split("TL'yi geçen")[0])[-1]
        sepet = _sayilar(soru)[0]
        if sepet > esik:
            assert "ücretsiz" in cevap_bagli and cevap_bagli == cevap_yok
            return False
        assert f"toplam {sepet + ucret} TL" in cevap_bagli
        return True
    if tur == "randevu":
        bos = [_dk(x) for x in re.findall(r"\d\d\.\d\d", b)]
        ogle = [s for s in bos if s >= 12 * 60]
        ilk = f"{ogle[0] // 60:02d}.{ogle[0] % 60:02d}"
        assert ilk in cevap_bagli and all(f"{s // 60:02d}.{s % 60:02d}" not in cevap_bagli for s in bos if s < 12 * 60)
        return True
    if tur == "tarif":
        t, pir, su = _sayilar(b.split("Pilav tarifi")[1])[:3]
        k = _sayilar(kosul)[0]
        assert f"= {pir * k / t:g}".replace(".", ",") in cevap_bagli and f"= {su * k / t:g}".replace(".", ",") in cevap_bagli
        return True
    if tur == "iade":
        sure, gun = _sayilar(b.split("açılmamış ürün")[1])[0], _sayilar(soru)[0]
        if gun > sure:
            assert cevap_bagli.startswith("Hayır") and cevap_bagli == cevap_yok
            return False
        assert cevap_bagli.startswith("Evet")
        return True
    if tur == "yol":
        yuru, bis = _sayilar(b.split("yürüyerek")[1])[:2]
        cik = _dk(re.search(r"\d\d\.\d\d", soru).group())
        v = cik + bis
        assert f"{v // 60:02d}.{v % 60:02d}" in cevap_bagli
        w = cik + yuru
        assert f"{w // 60:02d}.{w % 60:02d}" in cevap_yok
        return True
    fiyat, para = _sayilar(b)[-1], _sayilar(kosul)[0]
    assert f"{para // fiyat} defter" in cevap_bagli and f"{para % fiyat} TL" in cevap_bagli
    return True


def test_uc_dal_bagimsiz_hesap():
    o = Ortam(_d(), False, random.Random(3))
    gorulen = set()
    for i in range(400):
        tur = TURLER[i % len(TURLER)]
        c = _kur(o, o.g, tur)
        assert set(c) == {"bagli", "yok", "ilgisiz"}
        b = c["bagli"][0]
        assert c["yok"][0] == b == c["ilgisiz"][0]
        (kosul, _), (soru, cb) = c["bagli"][1]
        (soru_y, cy), = c["yok"][1]
        (_, _), (soru_i, ci) = c["ilgisiz"][1]
        assert soru == soru_y == soru_i
        assert cy == ci, "ilgisiz tur cevabı değiştirmemeli"
        degistirir = _bagimsiz(tur, b, kosul, soru, cb, cy)
        if degistirir:
            assert cb != cy, "koşul kararı değiştiriyorsa tur çıkarılınca cevap değişmeli"
            gorulen.add((tur, "degisir"))
        else:
            gorulen.add((tur, "sabit"))
    assert {t for t, _ in gorulen} == set(TURLER)
    assert ("kargo", "sabit") in gorulen and ("iade", "sabit") in gorulen


def test_satir_ve_sinav():
    rows = turbag_rows(_d(), 12)
    assert rows and all(r["ikiz_adet"] == 3 for r in rows) and len(rows) % 3 == 0
    assert all(r["training_allowed"] and r["kind"] == "deney-turbag" for r in rows)
    s = turbag_sinavi()
    assert s and all(x["alan"] == "akil" for x in s)
