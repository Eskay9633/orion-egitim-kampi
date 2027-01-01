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


def test_ihtiyac_kargo_dahil_ve_neden():
    """2027-01-01: ihtiyaç cümlesi → şartları tutanların kargo dahil en ucuzu, nedeni; "?" sayılmaz; bütçe aşılırsa zorlama yok"""
    line = re.compile(r"\d\) (\S+ \d+) \(([^)]*)\) ([\d.]+) ₺, (kargo bedava|kargo ([\d.]+) ₺)")
    seen = {"ic": 0, "asar": 0}
    for seed in range(1, 30):
        for r in pazar_rows({"seed": seed}):
            if r["kind"] != "pazar-ihtiyac":
                continue
            b, a = r["bilgi"], r["turns"][0][1]
            budget = int(re.search(r"bütçe en çok ([\d.]+) ₺", b).group(1).replace(".", ""))
            mins = [float(x.replace(",", ".")) for x in re.findall(r"en az ([\d,]+) ", b)]
            rows = []
            for m in line.finditer(b):
                vals = [None if v.startswith("?") else float(v.split()[0].replace(",", ".")) for v in m.group(2).split(", ")]
                tot = int(m.group(3).replace(".", "")) + (int(m.group(5).replace(".", "")) if m.group(5) else 0)
                rows.append((m.group(1), vals, tot))
            ok = [x for x in rows if all(v is not None and v >= lo for v, lo in zip(x[1], mins))]
            best = min(ok, key=lambda x: (x[2], x[0]))
            trap = next(x for x in rows if None in x[1])
            assert best[0] in a and trap[0] in a and "yazmıyor" in a
            if best[2] <= budget:
                seen["ic"] += 1
                assert a.startswith(best[0]) and "Neden:" in a and "kargo dahil toplam" in a and "sitede değişmiş olabilir" in a
                assert f"{budget - best[2]:,}".replace(",", ".") + " ₺ altında" in a
            else:
                seen["asar"] += 1
                assert a.startswith("Bütçene uyan yok") and f"{best[2] - budget:,}".replace(",", ".") + " ₺ aşıyor" in a
    assert seen["ic"] > 10 and seen["asar"] > 2, seen
