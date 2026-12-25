"""Aynı cevap sınırı (2026-12-25): kelimesi kelimesine aynı cevap sette en çok AYNI_CEVAP_SINIR kez."""
import random
from collections import Counter

from orion_core import kurgu


def _row(i, a, kind):
    return {"bilgi": f"Bilgi {i}", "turns": [[f"soru {i}", a]], "kind": kind, "source": "kurgu",
            "license": "orion-kendi", "training_allowed": True}


def _havuz():
    sabit = "Metinde gecikme cezasıyla ilgili bir madde yok; bunu kooperatife sormak gerekir."
    kinds = ["metin-kredi", "teyit-kaynaksiz", "sahne-niyet", "hafiza-silinmis", "uzunhafiza-yok", "odev-sure"]
    rows = []
    for j, k in enumerate(kinds):
        rows += [_row(j * 1000 + i, sabit, k) for i in range(300)]
        rows += [_row(j * 1000 + 500 + i, f"{k}: vade {i} ay, taksit {i * 7 + j} TL; ceza maddesi yok.", k) for i in range(300)]
    return sabit, rows


def test_ayni_cevap_sinirlanir_yerine_farkli_cevap_girer(monkeypatch):
    sabit, rows = _havuz()
    monkeypatch.setattr(kurgu, "AYNI_CEVAP_SINIR", 0)
    once, _, _ = kurgu.select(rows, 3000, random.Random(3))
    monkeypatch.setattr(kurgu, "AYNI_CEVAP_SINIR", 20)
    sonra, _, _ = kurgu.select(rows, 3000, random.Random(3))
    c0 = Counter(r["turns"][0][1] for r in once)
    c1 = Counter(r["turns"][0][1] for r in sonra)
    assert c0[sabit] > 20 and c1[sabit] <= 20
    assert kurgu.select.ayni_cevap_atilan > 0
    assert len(c1) >= len(c0)  # farklı cevap kaybolmaz
    assert len(c1) / len(sonra) > len(c0) / len(once)  # sette farklı cevabın payı artar


def test_is_satiri_ve_kisa_cevap_sinira_girmez(monkeypatch):
    is_ = 'İş: {"cmd":"help","args":{}}\nYapabildiklerimi gösteriyorum.'
    rows = [_row(i, is_, "telefon-help") for i in range(300)] + [_row(1000 + i, "Evet.", "akil-x") for i in range(300)]
    monkeypatch.setattr(kurgu, "AYNI_CEVAP_SINIR", 0)
    once, _, _ = kurgu.select(rows, 400, random.Random(1))
    monkeypatch.setattr(kurgu, "AYNI_CEVAP_SINIR", 20)
    sonra, _, _ = kurgu.select(rows, 400, random.Random(1))
    assert Counter(r["turns"][0][1] for r in once) == Counter(r["turns"][0][1] for r in sonra)
    assert kurgu.select.ayni_cevap_atilan == 0


def test_satir_icinde_iki_kez_gecen_cevap_siniri_asmaz(monkeypatch):
    a = "Tamam, bunu not ettim; istersen sonra yeniden sorarsın."
    rows = [{"bilgi": f"B{i}", "turns": [[f"s{i}", a], [f"t{i}", a]], "kind": "hafiza-x", "source": "kurgu",
             "license": "orion-kendi", "training_allowed": True} for i in range(100)]
    monkeypatch.setattr(kurgu, "AYNI_CEVAP_SINIR", 5)
    kept, _, _ = kurgu.select(rows, 100, random.Random(2))
    assert sum(len(r["turns"]) for r in kept) <= 5
