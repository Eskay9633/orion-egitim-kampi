"""Zoe'nin kasaba WhatsApp'ı (kurgu_zoe.py): sahibin kuralları satırlara doğru yansıyor mu."""
import random

from orion_core import dialogs
from orion_core.kurgu_zoe import AWAY, availability, decide, zoe_rows


def _rec(kind, v=None, listed=True, group=False, ago=None, busy=None, extra=0, ozet=False):
    items = []
    if ago is not None:
        items.append({"from": "sahip", "k": "sahip", "v": {"ago": ago}, "min": -ago})
    for i in range(1 + extra):
        items.append({"from": "kisi", "k": kind, "v": {**(v or {}), "part": i}, "min": i})
    if ozet:
        items.append({"from": "kisi", "k": "ozet", "v": {"n": 1 + extra}, "min": 1 + extra})
    return {"type": "mesaj", "day": 3, "wd": 2, "town": "Şafak", "owner": {"first": "Deniz", "age": 34, "job": "Öğretmen"},
            "contact": {"first": "Kerem", "rel": "arkadas", "listed": listed, "group": group},
            "busy": busy or {"0": [], "1": []}, "items": items}


def _rows(*recs, seed=1):
    return zoe_rows({"mesaj": list(recs)}, random.Random(seed))


def test_only_listed_people_and_never_groups():
    assert decide(_rec("selam", listed=False)) == ("birak", "listede değil")
    assert decide(_rec("selam", group=True)) == ("birak", "grup")
    assert _rows(_rec("selam", listed=False), _rec("selam", group=True)) == []
    assert len(_rows(_rec("selam"))) == 1


def test_sensitive_topics_stay_with_owner():
    for k, v in [("para", {"tl": 300}), ("saglik", {"what": "ateşim var"}), ("rica", {"item": "ekmek"})]:
        assert decide(_rec(k, v))[0] == "birak"
        assert _rows(_rec(k, v)) == []


def test_no_away_while_owner_is_chatting():
    q = {"what": "otobus", "to": "Ilıcak"}
    for seed in range(20):
        active = _rows(_rec("bilgi-soru", q, ago=15), seed=seed)[0]
        assert active["turns"][0][1] != AWAY and "müsait" not in active["turns"][0][1]
        assert "15 dakika önce yazıştı" in active["bilgi"]
    idle = _rows(_rec("bilgi-soru", q), seed=3)[0]
    assert idle["turns"][0][1] == AWAY


def test_summary_line_never_in_reply_and_reply_is_short():
    for seed in range(30):
        r = _rows(_rec("anlatim", {"what": "balkona raf yaptım", "parts": 3}, extra=2, ozet=True), seed=seed)[0]
        q, a = r["turns"][0]
        assert "yeni mesaj" not in a
        assert len(a) <= 80
        assert dialogs.clean_pair(q, a)


def test_invitation_answered_from_calendar():
    assert availability("Yarın", "19:00", []) == "Yarın 19:00 gibi uygunum."
    assert availability("Yarın", "19:00", [{"hm": "19:00", "what": "iş toplantısı"}]) == "Yarın 19:00 gibi doluyum, 20:30 sonrası olur."
    busy = {"0": [], "1": [{"hm": "19:00", "what": "iş toplantısı"}]}
    r = _rows(_rec("davet", {"act": "maça", "place": "meydan", "off": 1, "hm": "19:00"}, busy=busy))[0]
    assert "doluyum" in r["turns"][0][1] and "19:00 iş toplantısı" in r["bilgi"]


def test_rows_are_own_license_and_fit():
    r = _rows(_rec("medya", {"media": "fotoğraf"}))[0]
    assert r["license"] == "orion-kendi" and r["training_allowed"] is True and r["kind"] == "zoe-medya"
    assert r["turns"][0] == ["📷 Fotoğraf", "Fotoğrafı gördüm, birazdan bakacağım."]


def test_bilgi_line_matches_phone_format():
    # orion-core ZoeTeam.bilgiLine ile aynı biçim (ZoeTeamTest.bilgiLineMatchesSimulationFormat)
    from orion_core.kurgu_zoe import bilgi
    rec = _rec("selam", ago=15, busy={"0": [{"hm": "19:00", "what": "iş toplantısı"}], "1": []})
    line = bilgi(rec)
    assert line.endswith("yazdı. Sahip bu kişiyle 15 dakika önce yazıştı. Takvim: bugün 19:00 iş toplantısı; yarın boş.")
    assert line.startswith("Zoe › WhatsApp: ")
