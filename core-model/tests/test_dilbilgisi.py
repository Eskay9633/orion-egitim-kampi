"""Türkçe dilbilgisi motoru: elle denetlenmiş doğru çekimlerle karşılaştırılır (yanlış öğretmemek için)."""
import random

from orion_core import dilbilgisi as D

# Elle denetlenmiş doğru biçimler (Türk Dil Kurumu yazım kuralları; kesme işareti özel adlarda)
KNOWN = {
    ("ev", "belirtme", False): "evi", ("ev", "yönelme", False): "eve", ("ev", "bulunma", False): "evde",
    ("ev", "ayrılma", False): "evden", ("okul", "belirtme", False): "okulu", ("okul", "yönelme", False): "okula",
    ("araba", "belirtme", False): "arabayı", ("araba", "yönelme", False): "arabaya", ("araba", "bulunma", False): "arabada",
    ("süt", "ayrılma", False): "sütten", ("çorba", "belirtme", False): "çorbayı", ("göl", "bulunma", False): "gölde",
    ("Burak", "belirtme", True): "Burak'ı", ("Burak", "ayrılma", True): "Burak'tan", ("Mehmet", "yönelme", True): "Mehmet'e",
    ("Mehmet", "bulunma", True): "Mehmet'te", ("Melis", "belirtme", True): "Melis'i", ("Zerrin", "ayrılma", True): "Zerrin'den",
    ("Üsküdar", "belirtme", True): "Üsküdar'ı", ("Kadıköy", "ayrılma", True): "Kadıköy'den", ("Ayşe", "belirtme", True): "Ayşe'yi",
    ("Ayşe", "yönelme", True): "Ayşe'ye", ("Ankara", "bulunma", True): "Ankara'da", ("Bodrum", "ayrılma", True): "Bodrum'dan",
}


def test_known_forms():
    for (w, case, proper), want in KNOWN.items():
        assert D.inflect(w, case, proper) == want, (w, case)


def test_softening_and_exception_words_are_excluded():
    assert not D.ok_word("kitap", False) and not D.ok_word("ağaç", False) and not D.ok_word("saat", False)
    assert D.ok_word("Burak", True)  # özel ad yumuşamaz
    assert all(D.ok_word(w, False) for w in ["ev", "okul", "araba"])
    assert "kitap" not in [w for w in D.COMMON if D.ok_word(w, False)]


def test_wrong_harmony_detects_classic_error():
    assert D.wrong_harmony("Melis'i", "Melis", True) == "Melis'ı"
    assert D.wrong_harmony("evden", "ev", False) == "evdan"


def test_rows_are_consistent():
    rs = D.rows(random.Random(1), 800)
    assert len(rs) > 500
    for r in rs:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        if r["kind"] == "dil-duzeltme" and r["a"].startswith("Hayır"):
            right = r["a"].split("«")[1].split("»")[0]
            wrong = r["q"].split("«")[1].split("»")[0]
            assert right != wrong
