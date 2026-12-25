"""Zorluk basamakları: her basamak ayrı tür, ikizler birbirinin cevabıyla puan almaz, karne basamak başına ayrı."""
from collections import Counter, defaultdict

from orion_core import kurgu_basamak as kb
from orion_core.oz_sinav import sonuc
from orion_core.sinav_salonu import score


def test_her_basamak_uretilir():
    c = Counter(r["kind"] for r in kb.basamak_rows({"seed": 5}))
    assert set(c) == set(kb.URETEN) and min(c.values()) >= 10
    assert all(r["training_allowed"] for r in kb.basamak_rows({"seed": 5}))


def test_ikizler_soruya_bakarak_cozulmez():
    ex = kb.basamak_sinavi(seed=3)
    by = defaultdict(list)
    for x in ex:
        by[x["cift"]].append(x)
    for a, b in by.values():
        if "hesap" in a["tur"]:
            assert a["soru"] == b["soru"] and a["bilgi"] != b["bilgi"]  # aynı soru, farklı Bilgi
        assert score(a, a["altin"]) == 1 and score(b, b["altin"]) == 1
        assert score(a, b["altin"]) < 1 and score(b, a["altin"]) < 1


def test_sinav_adlari_egitimde_yok():
    tr = " ".join(str(r["turns"]) + (r.get("bilgi") or "") for r in kb.basamak_rows({"seed": 1}))
    for u, _ in kb.S_URUN:
        assert u not in tr
    for ad in kb.S_ADLAR:
        assert ad not in tr


def test_hesap_adimlari_acik():
    r = next(r for r in kb.basamak_rows({"seed": 2}) if r["kind"] == "basamak-hesap-3")
    a = r["turns"][0][1]
    assert "Toplam" in a or "topluyorum" in a
    assert "koşula" in a and ("indirim var" in a or "indirim yok" in a)
    assert kb._carp(3, 47) == "3 × 47 = 3 × 40 + 3 × 7 = 120 + 21 = 141"


def test_karne_basamak_basina_ve_carpan():
    ex = kb.basamak_sinavi(seed=4)
    # 1. basamak doğru, 3. basamak hep yanlış: 3. basamağın tür çarpanı daha büyük
    cev = [x["altin"] if not x["tur"].endswith("-3") else "bilmiyorum" for x in ex]
    res = sonuc(ex, cev, len(ex), [])
    assert res["tur"]["basamak-hesap-1"]["puan"] == 1.0 and res["tur"]["basamak-hesap-3"]["puan"] == 0.0
    tc = res["tur_carpan"]
    assert tc["basamak-hesap-3"] > tc["basamak-hesap-1"]
