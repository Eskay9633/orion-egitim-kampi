"""Oturum 5 düzeltmesi (2026-12-12, O4 karnesi): köprüde iş satırı önde, Zoe karşıt ikizi, öz düzeltmede önce hesap."""
import random

from orion_core import kopru, kurgu_kopru, kurgu_olaylar, kurgu_zoe, motor_hakem


def test_kopru_is_satiri_once():
    src = motor_hakem.sample(random.Random(5), 120)
    rows = [r for r in (kurgu_kopru.is_row(x) for x in src) if r]
    assert rows
    for r in rows:
        a = r["turns"][0][1]
        assert a.startswith(kopru.IS) and kopru.cagri(a) is not None


def test_zoe_ikiz_yalniz_o_saati_degistirir():
    rec = {"contact": {"first": "Ayla"}, "day": 3, "busy": {"0": [{"hm": "18:00", "what": "spor"}], "1": []},
           "items": [{"from": "kisi", "k": "davet", "v": {"off": 1, "hm": "19:00", "place": "çarşı", "act": "çay"}}]}
    tw = kurgu_zoe._twin(rec)
    assert [b["hm"] for b in tw["busy"]["1"]] == ["19:00"] and tw["busy"]["0"] == rec["busy"]["0"]
    back = kurgu_zoe._twin(tw)
    assert back["busy"]["1"] == []
    assert "uygunum" in kurgu_zoe.availability("Yarın", "19:00", back["busy"]["1"])
    assert "doluyum" in kurgu_zoe.availability("Yarın", "19:00", tw["busy"]["1"])


def test_ozduzelt_once_hesap(monkeypatch):
    d = {"seed": 1}
    monkeypatch.setattr(kurgu_olaylar, "_prices", lambda d: [{"item": "elma", "unit": "kg", "day": 10,
                                                               "prices": [{"town": "Kocabaş", "price": 25}]}])
    seen = set()
    for s in range(40):
        r = kurgu_olaylar.ozduzelt_one(d, random.Random(s))
        if not r:
            continue
        a = r["turns"][0][1]
        assert " × 25 = " in a.split(".")[0]
        seen.add(r["kind"])
    assert seen == {"ozduzelt-hata", "ozduzelt-dogru"}
