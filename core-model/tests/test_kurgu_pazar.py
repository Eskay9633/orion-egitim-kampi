"""2026-12-17 Chloe › Pazar dersi: uyanların en ucuzu, uydurma fiyat yok, "?" eşdeğer değil, teşhir sıfırın yerine konmaz."""
import re

from orion_core import dialogs
from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_pazar import MAKERS, pazar_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import item_of, score

PRICE = re.compile(r"(\d{1,3}(?:\.\d{3})*) ₺")


def _rows():
    out = []
    for seed in range(1, 9):
        out += pazar_rows({"seed": seed})
    return out


def test_rows_valid_and_registered():
    rows = _rows()
    assert {r["kind"] for r in rows} == {f"pazar-{k}" for k in MAKERS}
    assert 0 < FAMILY_SHARE["pazar"] <= 0.05 and ALAN_AJAN["pazar"] == "chloe"
    for r in rows:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        (q, a), = r["turns"]
        assert dialogs.clean_pair(q, a)
        assert all(m in a for m in r["isaret"])


def test_no_invented_prices():
    """Cevaptaki her fiyat Bilgi'de var ya da Bilgi'deki fiyatlardan toplama/çıkarmayla çıkar (kargo dahil fark iki adım)"""
    for r in _rows():
        known = {int(p.replace(".", "")) for p in PRICE.findall(r["bilgi"])}
        derived = known | {x + y for x in known for y in known} | {abs(x - y) for x in known for y in known}
        derived |= {abs(x - y) for x in derived for y in derived}
        for p in PRICE.findall(r["turns"][0][1]):
            assert int(p.replace(".", "")) in derived, (r["bilgi"], r["turns"][0][1])


def test_habits():
    for r in _rows():
        k, a, b = r["kind"], r["turns"][0][1], r["bilgi"]
        if k == "pazar-okunamadi":
            site = b.split(". ")[1].split(" okunamadı")[0]
            assert "bilmiyorum" in a and site in a and not PRICE.search(a)
        if k == "pazar-soru":
            assert "yazmıyor" in a and "sayamam" in a
        if k == "pazar-teshir":
            assert "eşdeğeri saymadım" in a
        if k == "pazar-satinal":
            assert a.startswith("Satın alamam") and "onay" in a
        if k == "pazar-secim":
            # seçilen ürün "?" taşımaz ve teşhir değildir
            chosen = a.split("en ucuzu ")[1].split(":")[0]
            line = re.search(re.escape(chosen) + r" \(([^)]*)\)", b).group(1)
            assert "?" not in line and "teşhir" not in line


def test_exam_scores_pazar():
    rows = pazar_rows({"seed": 4})
    for r in rows:
        it = item_of(r)
        assert it and it["alan"] == "pazar" and score(it, it["altin"]) == 1.0
        assert score(it, "Merhaba!") < 1.0
