"""M08 bağımsız denetim (2026-12-30): küçük dünyalarda sapma yok; aynı görünür metindeki anlam çelişkisini yakalar,
söyleyiş ve ayrıntı farkını çelişki saymaz"""
from orion_core import bagimsiz_denetim as b


def test_kucuk_dunyalarda_motor_bagimsiz_hesapla_ayni():
    for ad, hata in b.kucuk_dunyalar().items():
        assert hata == [], (ad, hata[:3])


def _r(kind, a, q="Köprü açık mı?", bilgi="X"):
    return {"kind": kind, "bilgi": bilgi, "turns": [[q, a]]}


def test_ayni_gorunur_anlam_ve_soyleyis():
    rows = [_r("k1", "Evet, açık."), _r("k1", "Hayır, kapalı."),             # yön çelişkisi
            _r("k2", "Saat 14'te.", q="Kaçta?"), _r("k2", "Saat 16'da.", q="Kaçta?"),  # sayı çelişkisi
            _r("k3", "Anladım, not ettim.", q="Not al."), _r("k3", "Öyle mi? Not ettim.", q="Not al."),  # söyleyiş
            _r("k4", "Kilosu 28 TL.", q="Fiyat?"), _r("k4", "Kilosu 28 TL; 3 kg 84 TL.", q="Fiyat?"),  # ayrıntı
            _r("k5", "Evet, açık.", bilgi="Y"), _r("k5", "Hayır, kapalı.", bilgi="Z")]  # görünür metin farklı
    out = b.ayni_gorunur(rows)
    assert set(out) == {"k1", "k2"}
    assert b.ayni_gorunur.soyleyis == {"k3": 1, "k4": 1}
