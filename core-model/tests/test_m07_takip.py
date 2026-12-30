"""M07 ikinci turları (2026-12-30): ton, hafıza ve Zoe takip cevapları olgudan bağımsız yeniden hesaplanır; Zoe ekleri doğru."""
import re

from orion_core import kurgu_asistan as A
from orion_core import kurgu_zoe as Z
from orion_core.ek import denetle


def test_ton_takip_hesap():
    gordu = 0
    for i in range(80):
        for f in ({"k": "hava", "min": i % 10 - 3, "max": i % 10 + 8, "sky": "güneşli"},
                  {"k": "pazar", "item": "elma", "price": 20 + i, "unit": "kg"}):
            t = A._takip({}, f, f"ctx{i}", i % 2 == 0)
            if not t:
                continue
            gordu += 1
            q, a = t
            if f["k"] == "hava":
                assert a.startswith(f"{f['max'] - f['min']} derece")
            else:
                n = int(q.split()[0])
                assert f"{n * f['price']} lira" in a
    assert 40 < gordu < 120


def test_zoe_ekler_ve_vakit():
    for p in Z._DA | {"sahil": 0, "kahve": 0, "meydan": 0}:
        assert not re.search(r"\b(sahilda|kahveda|bahçesida|salonuda|bahçeside|salonude)\b", Z._yerde(p)), Z._yerde(p)
    assert Z._yerde("sahil") == "sahilde" and Z._yerde("çay bahçesi") == "çay bahçesinde"
    assert Z._vakit(0, "10:30") == "bugün" and Z._vakit(0, "19:00") == "bu akşam" and Z._vakit(1, "10:30") == "yarın"
    for hm in ("09:00", "12:00", "20:00", "21:30"):
        assert not denetle(f"bugün {Z.ek(hm, 'DA')} buluşalım")


def test_zoe_yarin_turu_takvimden():
    busy = {"0": [{"hm": "19:00", "what": "doktor"}], "1": [{"hm": "19:00", "what": "toplantı"}]}
    assert Z.availability("Yarın", "19:00", busy["1"]).startswith("Yarın 19:00 gibi doluyum")
    assert Z.availability("Yarın", "12:00", busy["1"]) == "Yarın 12:00 gibi uygunum."


def test_itiraz_ve_kutuphane_takip_bagimsiz():
    """Yeni takip turları Bilgi'den bağımsız yeniden hesaplanır (üretici çağrılmaz)."""
    import random as _r
    from orion_core import kurgu_yasam as Y
    from orion_core.kurgu_yasam import date_of
    ay = {a: i for i, a in enumerate(["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül",
                                      "Ekim", "Kasım", "Aralık"], 1)}
    gordu = 0
    for day in range(30, 330, 3):
        for due in (day - 3, day, day + 2, day + 6):
            v = {"op": "iade", "due": due, "title": "Eski Köprü"}
            for r in Y.kutuphane_rows({}, [{"v": v, "day": day}], _r.Random(day)):
                if len(r["turns"]) < 2:
                    continue
                gordu += 1
                q, a = r["turns"][1]
                x = int(q.split()[0])
                assert a.startswith(date_of(day + x) + " olur")
                if day + x > due:
                    assert a.endswith(f"{day + x - due} gün gecikir.") or "gecikir" in a
                elif day + x == due:
                    assert "gecikme olmaz" in a
                else:
                    assert "erken" in a
    assert gordu > 100
