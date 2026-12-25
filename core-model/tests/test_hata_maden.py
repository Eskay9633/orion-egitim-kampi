"""Hata madenciliği (2026-12-25, E): yanlışlar biçimine göre sınıflanır, ders ailelerine çarpan verir."""
import json

from orion_core import hata_maden as h, kurgu


def _r(cevap, altin, bilgi="", soru="Soru?", puan=0.0, tur="pazar-fiyat"):
    return {"tur": tur, "soru": soru, "bilgi": bilgi, "cevap": cevap, "altin": altin, "puan": puan}


def test_bicimler():
    b = "Manav: pirinç kilosu 35 lira, süt 67 lira."
    assert h.sinifla(_r("İkisi 35 + 67 = 92 lira eder, böyle.", "İkisi 102 lira.", b)) == "hesap"
    assert h.sinifla(_r("Pirinç kilosu 53 lira yazıyor bence.", "Pirinç kilosu 35 lira.", b)) == "okuma"
    assert h.sinifla(_r("Bunu bilmiyorum, kusura bakma.", "Pirinç kilosu 35 lira.", b)) == "kacma"
    assert h.sinifla(_r("Yarın hava 24 derece olacak.", "Bu bilgi önümde yok; bakmam lazım.", b)) == "uydurma"
    assert h.sinifla(_r("Tabii, harika bir fikir bu!", 'İş: {"cmd":"help","args":{}}')) == "is-yok"
    assert h.sinifla(_r('İş: {"cmd":"note.add","args":{}} tamam', 'İş: {"cmd":"reminder.add","args":{}}')) == "is-yanlis"
    assert h.sinifla(_r("ok", "Pirinç 35 lira.")) == "bos"
    assert h.sinifla(_r("Doğru cevap bu.", "x", puan=1.0)) is None
    t = "Bunu adım adım yapıyorum hemen. " * 4
    assert h.sinifla(_r(t, "Pirinç 35 lira.")) == "tekrar"


def test_carpan_pay_kadar_ve_sinirli():
    log = [_r("Tabii, harika bir fikir bu!", 'İş: {"cmd":"help","args":{}}')] * 30 + \
          [_r("Pirinç kilosu 53 lira yazıyor.", "Pirinç kilosu 35 lira.", "pirinç kilosu 35 lira")] * 10
    k = h.karne(log)
    assert k["yanlis"] == 40 and k["bicim"]["is-yok"]["n"] == 30
    c = h.carpanlar(k)
    assert c["telefon"] > c["ters"] > 1.0 and max(c.values()) <= h.HI
    assert all(f in kurgu.FAMILY_SHARE for f in sum(h.DERS.values(), []))  # yalnız var olan ders aileleri
    assert h.birlestir({"telefon": 1.4}, {"telefon": 1.4})["telefon"] == h.HI


def test_kurgu_carpan_dosyasini_okur(tmp_path, monkeypatch):
    p = tmp_path / "carpan.json"
    p.write_text(json.dumps({"carpan": {"ters": 1.1}, "hata_carpan": {"ters": 1.2, "telefon": 1.3}}))
    seen = {}
    monkeypatch.setattr(kurgu, "build", lambda *a, **k: seen.setdefault("w", a[9]) and {"toplam": 0})
    kurgu.main(["x", "-", "--weights", str(p)])
    assert seen["w"] == {"ters": 1.32, "telefon": 1.3}
