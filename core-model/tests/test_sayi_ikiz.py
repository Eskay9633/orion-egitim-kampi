"""Sayı ikizi (2026-12-28): aynı soru, Bilgi'de tek sayı farklı → cevap da o sayıyla farklı; hesaplanan cevap ikize çevrilmez."""
import random

from orion_core import kurgu_matematik as km
from orion_core.kurgu_dayanik import _copy
from orion_core.kurgu_sayi_ikiz import ikiz_satiri, sayi_ikiz_rows


def _row(b, q, a, kind="belge-ilan"):
    return {"bilgi": b, "turns": [[q, a]], "kind": kind, "training_allowed": True, "isaret": [a.split()[-2]] if a else []}


def test_okunan_sayi_ikizlenir():
    r = _row("İlan: Satılık masa, Bursa. Fiyat 2.500 TL. Takas yok.", "İstenen fiyat ne?", "İlanda 2.500 TL yazıyor. Sonuç: 2.500 TL.")
    es = ikiz_satiri(r, random.Random(1))
    assert es is not None and es["turns"][0][0] == r["turns"][0][0]
    yeni = [x for x in es["bilgi"].split() if x[:1].isdigit()][0]
    assert yeni != "2.500" and yeni in es["turns"][0][1] and "2.500" not in es["turns"][0][1]
    assert "2.500" in es["yasakli"]
    # Bilgi'de yalnız o sayı değişti
    assert es["bilgi"].replace(yeni, "2.500") == r["bilgi"]


def test_hesaplanan_ve_tekrarlanan_sayi_ikizlenmez():
    hesap = _row("Elma 12 lira, armut 15 lira.", "İkisi kaç lira?", "12 + 15 = 27. Sonuç: 27 lira.")
    assert ikiz_satiri(hesap, random.Random(1)) is None  # 27 Bilgi'de yok
    iki_kez = _row("Otobüs 40 dakikada bir; dönüş de 40 dakikada bir.", "Kaç dakikada bir?", "40 dakikada bir.")
    assert ikiz_satiri(iki_kez, random.Random(1)) is None
    soruda = _row("7A hattında 15 dakikada bir sefer var.", "7A kaç dakikada bir?", "15 dakikada bir. Sonuç: 15.")
    es = ikiz_satiri(soruda, random.Random(1))
    assert es is None or "7A" in es["bilgi"]  # sorudaki sayı (7) değişmez
    is_ = _row("Saat 14 diye not.", "Kur", "Tamam.\nİş: reminder.add 14")
    assert ikiz_satiri(is_, random.Random(1)) is None


def test_ikiz_birlikte_secilir_ve_kopya_kimlik_tasimaz():
    g = random.Random(3)
    rows = []
    for _ in range(200):
        b, q, a, k = km.b_ilan(g)
        rows.append({"bilgi": b, "turns": [[q, a]], "kind": k, "training_allowed": True})
    es = sayi_ikiz_rows(rows, "deneme", pay=1.0)
    assert len(es) > 20
    ids = [r["ikiz_id"] for r in rows if "ikiz_id" in r]
    assert sorted(ids) == sorted(r["ikiz_id"] for r in es)
    for x in es:
        assert x["ikiz_adet"] == 2 and x["kind"] == "belge-ilan"
    assert "ikiz_id" not in _copy(es[0])


def test_ekli_sayi_ikizlenmez():
    # 2026-12-29 denetim: "8'de" → "12'da" gibi ek uyumsuzluğu çıkıyordu
    r = _row("Mesaj (Deniz): Akşam 8'de maça çıkalım mı?", "Deniz ne yazmış?", "Deniz akşam 8'de maça çıkmayı öneriyor.", kind="kandirma-temiz")
    assert ikiz_satiri(r, random.Random(1)) is None
    r2 = _row("Toplantı saat 10’da başlıyor.", "Saat kaçta?", "Toplantı 10’da başlıyor.", kind="kandirma-temiz")
    assert ikiz_satiri(r2, random.Random(1)) is None
