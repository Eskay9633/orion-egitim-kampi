"""Paralel evrenler (2026-12-25, F): cevabı yalnız Bilgi'deki Dünya satırı belirler."""
from orion_core import kurgu, oz_sinav
from orion_core.kurgu_dunya import S_DUNYA, S_KISI, URETEN, dunya_rows, dunya_sinavi, _de, _dir
from orion_core.sinav_salonu import score


def test_ikizler_ayni_soru_farkli_cevap():
    rows = dunya_rows({"seed": 3})
    assert {r["kind"] for r in rows} == set(URETEN)
    for a, b in zip(rows[0::2], rows[1::2]):
        assert a["kind"] == b["kind"] and a["turns"][0][1] != b["turns"][0][1]
        if a["kind"] == "dunya-dal":  # aynı olan, farklı dal
            assert a["bilgi"] == b["bilgi"] and a["turns"][0][0] != b["turns"][0][0]
        else:  # aynı soru, farklı dünya
            assert a["turns"][0][0] == b["turns"][0][0] and a["bilgi"] != b["bilgi"]
        assert all(r["training_allowed"] and r["license"] == "orion-kendi" for r in (a, b))


def test_gercek_ikizi_dunya_satiri_yoksa_gercek_kural():
    g = __import__("random").Random(1)
    for _ in range(20):
        a, b = URETEN["dunya-gercek"](g)
        assert a["bilgi"].startswith("Dünya:") and "Dünya:" not in b["bilgi"]
        assert "gerçek dünyanın kuralı" in b["turns"][0][1]


def test_sinav_dunyalari_egitimde_yok():
    tr = " ".join(r["bilgi"] + r["turns"][0][0] for s in range(30) for r in dunya_rows({"seed": s}))
    assert not any(x in tr for x in S_DUNYA + S_KISI)
    ex = dunya_sinavi(24, 7)
    assert len(ex) == 48 and all(score(i, i["altin"]) == 1.0 for i in ex)
    # ikizin cevabı eşine puan almaz (ezber 0 alır)
    by = {}
    for i in ex:
        by.setdefault(i["cift"], []).append(i)
    assert all(score(x, y["altin"]) < 1.0 for x, y in by.values())


def test_dil():
    assert [_de(x) for x in ["08:35", "07:50", "09:00", "08:40", "08:06"]] == ["08:35'te", "07:50'de", "09:00'da", "08:40'ta", "08:06'da"]
    assert [_dir(w) for w in ["gün", "saat", "dakika", "ay"]] == ["gündür", "saattir", "dakikadır", "aydır"]


def test_baglantilar():
    assert "dunya" in kurgu.FAMILY_SHARE and "dunya" in oz_sinav.ALAN_AJAN
    assert kurgu.GRUP.get("dunya") == "okuma"


def test_oz_sinav_dunya_karnesi():
    ex = dunya_sinavi(12, 7)
    res = oz_sinav.sonuc(ex, [i["altin"] for i in ex], len(ex), [])
    assert res["dunya"]["cift"] == 1.0 and res["carpan"]["dunya"] == oz_sinav.LO
