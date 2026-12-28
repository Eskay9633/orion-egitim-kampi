"""Veri denetimi + hesap denetçisi (2026-12-10): kanıtlı kirli satır eğitime girmez, hesap açık yazılır."""
import json
import random
from pathlib import Path

from orion_core.hesap_denetci import duzelt
from orion_core.kurgu_ilce import ilce_rows, kredi_rows
from orion_core.kurgu_k2 import k2_rows
from orion_core.kurgu_sohbet import sohbet_rows
from orion_core.veri_denetim import ayikla, kusur, ortuk

DATA = Path(__file__).parent / "data"
ILCE = json.loads((DATA / "ilce-ornek.json").read_text(encoding="utf-8"))
ILCE2 = json.loads((DATA / "ilce-yeni-ornek.json").read_text(encoding="utf-8"))
TOWN = json.loads((DATA / "kasaba2-ornek.json").read_text(encoding="utf-8"))


def test_duzelt_matches_phone_vectors():
    # HesapDenetciTest.kt ile aynı örnekler: iki taraf aynı kuralı uygular
    assert duzelt("287 − 284 = 1: 1 kişi arttı.", "Şafak 284 ... toplam 1") == "287 − 284 = 3: 3 kişi arttı."
    assert duzelt("Toplam 292 + 42 + 294 = 650. Cevap: 650 TL.") == "Toplam 292 + 42 + 294 = 628. Cevap: 628 TL."
    assert duzelt("18 ÷ 12 = 1 saat yol.") == "18 ÷ 12 = 1,5 saat yol."
    assert duzelt("Ara toplam 2 x 280 + 1 x 32 = 992 TL") == "Ara toplam 2 x 280 + 1 x 32 = 592 TL"
    assert (duzelt("30.000 × 2 ÷ 100 × 18 = 8.400 TL faiz; 30.000 + 8.400 = 38.400 TL.")
            == "30.000 × 2 ÷ 100 × 18 = 10.800 TL faiz; 30.000 + 10.800 = 40.800 TL.")
    assert duzelt("4 + 4 = 9. Hat 9 numara.", "Hat 9") == "4 + 4 = 8. Hat 9 numara."
    for same in ["2 × 146 = 292; 3 × 14 = 42.", "Olasılık 3/6 = 1/2, yaklaşık %50.", "Saat 14:30, sonra 10:40 otobüsü.",
                 "12.916,67 ÷ 29.500 × 100 ≈ %43,8", "10 ÷ 3 = 3 parça, 1 artar.", "5 − 8 = 3 fark var.",
                 "Bölüm 1 / 2 = sayfa", "56 ÷ 50 = 1,1: yol parası için 2 kilo.", "44 ÷ 16 = 2,8; en az 3 kilo.",
                 "24.500 ÷ 180 = 136,11 TL.", "1 / 4 = 0.25 kat.", "7008 / 32296 = 0.217 dengesizlik.",
                 "3770 / 2225 = 1.69 katı."]:
        assert duzelt(same) == same, same


def _row(a, q="Kaç TL?", bilgi="Fiyat 25 TL.", kind="hesap-sepet"):
    return {"bilgi": bilgi, "q": q, "a": a, "kind": kind}


def test_ayikla_drops_only_proven_faults():
    rows = [_row("6 × 25 = 150 TL."), _row("6 × 25 = 250 TL."), _row(""), _row("Merhaba {ad}."),
            _row("Toplam 300 TL.", q="Iki?", bilgi="X"), _row("Toplam 400 TL.", q="Iki?", bilgi="X"),
            _row("Toplam 300 TL, kargo 30 TL.", q="Uc?", bilgi="Y"), _row("Toplam 300 TL.", q="Uc?", bilgi="Y")]
    out, rap = ayikla(rows)
    assert rap["atilan"] == {"hesap": 1, "bos": 1, "sablon": 1, "celiski": 2}
    assert [r["a"] for r in out] == ["6 × 25 = 150 TL.", "Toplam 300 TL, kargo 30 TL.", "Toplam 300 TL."]
    assert ayikla([_row("6 × 25 = 150 TL.")])[0] == [_row("6 × 25 = 150 TL.")]


def test_generators_write_no_wrong_arithmetic():
    rows = (ilce_rows(ILCE, random.Random(2)) + k2_rows(TOWN, random.Random(1)) + sohbet_rows(ILCE2, random.Random(3))
            + kredi_rows(ILCE2, random.Random(4), 40))
    bad = [(r["kind"], r.get("a") or r.get("turns")) for r in rows if kusur(r)]
    assert not bad, bad[:3]


def test_derived_totals_are_explicit():
    # kredi toplamı, taksit, indirim ve kargolu toplam işlemiyle yazılır (telefondaki denetçi denetleyebilsin)
    rows = kredi_rows(ILCE2, random.Random(4), 40) + k2_rows(TOWN, random.Random(1))
    for fam in ("kredi-", "turizm-bilet", "siparis-toplam"):
        rs = [r for r in rows if r["kind"].startswith(fam)]
        assert rs, fam
        n = k = 0
        for r in rs:
            a, b = ortuk(r)
            n, k = n + a, k + b
        assert k / n < 0.2, (fam, k, n)


def test_takvim_day_count_is_explicit_and_right():
    from datetime import date, timedelta

    from orion_core.kurgu_takvim import gun_sayimi
    from orion_core.veri_denetim import kusur as k
    g = random.Random(7)
    for _ in range(400):
        a = date(2026, 1, 1) + timedelta(days=g.randrange(1100))
        b = a + timedelta(days=g.randrange(1, 400))
        s = gun_sayimi(a, b)
        assert s.endswith(f"= {(b - a).days} gün"), s
        assert duzelt(s) == s, s
    assert gun_sayimi(date(2027, 5, 29), date(2027, 7, 15)) == (
        "Mayıs sonuna 2 gün, Haziran 30 gün, Temmuz içinde 15 gün: 2 + 30 + 15 = 47 gün")
    assert not k({"bilgi": "", "q": "?", "a": gun_sayimi(date(2028, 2, 20), date(2028, 3, 5))})  # artık yıl


def test_borsa_answers_show_their_arithmetic():
    from orion_core import kurgu_borsa as kb
    from orion_core.kurgu_olaylar import borsa_gorev
    fx = json.loads((Path(__file__).parent / "fixtures_borsa.json").read_text(encoding="utf-8"))
    rows = [r for s in range(20) for r in kb.lesson_rows({"borsa": fx}, random.Random(s))]
    g = random.Random(1)
    rows += [r for r in (borsa_gorev({}, g) for _ in range(500)) if r]
    assert not [r for r in rows if kusur(r)]
    for fam in ("borsa-defter", "borsa-supurme", "borsa-gorev"):
        n = k = 0
        for r in (x for x in rows if x["kind"] == fam):
            a, b = ortuk(r)
            n, k = n + a, k + b
        assert n and k / n < 0.2, (fam, k, n)
    assert any("Hesap: alış" in r["a"] for r in rows if r["kind"] == "borsa-defter")


def test_acik_carpim_zinciri_kusur_sayilmaz():
    """2026-12-28: "4 × 68 = 4 × 60 + 4 × 8 = 240 + 32 = 272" doğru olduğu halde kusur sayılıyor, satır eleniyordu."""
    from orion_core.hesap_denetci import duzelt
    from orion_core.kurgu_basamak import basamak_rows
    from orion_core.veri_denetim import kusur
    dogru = "4 × 68 = 4 × 60 + 4 × 8 = 240 + 32 = 272"
    assert duzelt(dogru) == dogru
    assert duzelt("240 + 32 = 282") == "240 + 32 = 272"
    assert not [r for r in basamak_rows({"seed": 5}) if kusur(r)]
