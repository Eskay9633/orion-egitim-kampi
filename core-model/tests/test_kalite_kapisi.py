"""Yayın öncesi kalite kapısı: bozuk söz, ezberlenen sayı, aşırı tekrar durdurur; sağlam set geçer."""
from orion_core import kalite_kapisi as K
from orion_core.kurgu import GRUP_AILE, GRUP_PAY


def _set(n=400):
    rows = []
    for g, pay in GRUP_PAY.items():
        f = GRUP_AILE[g].split()[0]
        for i in range(int(n * pay)):
            rows.append({"kind": f"{f}-deneme", "bilgi": f"Rafta {i} elma var.", "q": f"Rafta kaç elma var, {i}?",
                         "a": f"Rafta tam {i} tane elma duruyor, saydım."})
    return rows


def test_saglam_set_gecer():
    r = K.denetle(_set())
    assert r["gecti"], r["durdurur"]


def test_bozuk_soz_durdurur():
    for kotu in ("Fiyat 169 → None lira oldu, dikkat et.", "Merhaba {kisi}, siparişin hazır görünüyor.", ""):
        rows = _set()
        rows[0]["a"] = kotu
        assert "bozuk" in K.denetle(rows)["durdurur"], kotu
    rows = _set()
    rows[0]["a"] = 'İş: {"cmd":"help","args":{}}\\nYapabildiklerimi gösteriyorum.'
    assert K.denetle(rows)["gecti"]


def test_ezber_ve_tekrar_durdurur():
    rows = _set()
    f = rows[0]["kind"]
    rows += [{"kind": f, "bilgi": f"Teslim {i}. gün.", "q": "İade süresi kaç gün?", "a": "İade süresi 14 gündür, kaçırma."} for i in range(40)]
    d = K.denetle(rows)["durdurur"]
    assert "ezber" in d and "tekrar" in d


def test_grup_kaymasi_durdurur():
    g = next(iter(GRUP_PAY))
    f = GRUP_AILE[g].split()[0]
    rows = [r for r in _set() if r["kind"].startswith(f + "-")]
    assert "grup" in K.denetle(rows)["durdurur"]
