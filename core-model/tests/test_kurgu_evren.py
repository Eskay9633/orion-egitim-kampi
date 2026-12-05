"""Kasaba 2.5 Kapı (kurgu_evren.py): rol, kurala sadakat, durum hesabı, uydurmama, rolü kırma."""
import itertools
import random
import re

from orion_core import dialogs
from orion_core.kurgu_evren import apply, evren_row, path
from orion_core.kurgu_k2 import ROOM

W = {"id": "t", "name": "Deneme Diyarı", "genre": "masal", "coin": "taş", "intro": "küçük bir deneme ülkesi",
     "places": [{"name": f"Yer{i}", "desc": f"{i}. yerin tarifi"} for i in range(5)],
     "roads": [[0, 1, 2], [1, 2, 2], [0, 2, 5], [2, 3, 1], [3, 4, 4], [1, 4, 9]],
     "people": [{"name": "Usta Bir", "role": "değirmenci", "trait": "sabırlı"}, {"name": "Kaptan İki", "role": "kayıkçı", "trait": "neşeli"}],
     "items": [{"name": "fener", "price": 4, "use": "karanlıkta yol gösterir"}, {"name": "tüp", "price": 6, "use": "nefes verir"}],
     "rules": [{"text": "bu diyarda ejderha yoktur", "no": "ejderha", "ask": "Ejderhaya binelim!"},
               {"text": "dış kapıdan yalnız tüple çıkılır", "no": "tüp", "ask": "Dış kapıdan çıkayım.", "need": "tüp"}],
     "roles": ["rehber", "hikâye anlatıcısı"]}
D = {"evrenler": [W]}
WHO = {"name": "Ada Kaya", "age": 40, "job": "x"}


def _rec(acts, open_=None, close="kaydet", role="rehber"):
    return {"type": "evren", "day": 3, "town": "Şafak", "who": WHO, "world": "t", "role": role,
            "open": open_ or {"kind": "giris", "loc": 0, "coins": 20}, "acts": acts, "close": close}


def _st(**k):
    return {"loc": 0, "coins": 20, "bag": [], **k}


def _brute(a, b):
    best = 1e9
    for n in range(0, 4):
        for mid in itertools.permutations([x for x in range(5) if x not in (a, b)], n):
            seq, t = [a, *mid, b], 0
            for x, y in zip(seq, seq[1:]):
                h = [hh for s, e, hh in W["roads"] if {s, e} == {x, y}]
                if not h:
                    break
                t += h[0]
            else:
                best = min(best, t)
    return best


def test_shortest_path_matches_brute_force():
    for a in range(5):
        for b in range(5):
            if a != b:
                assert path(W, a, b)[0] == _brute(a, b)
    assert path(W, 0, 3) == (5, [0, 1, 2, 3])  # 0→2 doğrudan 5, ama 0→1→2 4; +1


def test_travel_buy_and_state_carry():
    acts = [{"act": "yolculuk", **_st(), "to": 3, "h": 5},
            {"act": "alisveris", **_st(loc=3), "item": "fener", "qty": 3, "ok": True},
            {"act": "alisveris", **_st(loc=3, coins=8, bag=["fener"] * 3), "item": "tüp", "qty": 2, "ok": False},
            {"act": "canta", **_st(loc=3, coins=8, bag=["fener"] * 3)}]
    r = evren_row(D, _rec(acts), random.Random(1))
    t = [a for _, a in r["turns"]]
    assert "2 + 2 + 1 = 5 saat" in t[1] and "Yer3" in t[1]
    assert "12 taş" in t[2] and "şimdi 8 taş" in t[2]
    assert "12 taş tutuyor" in t[3] and "4 taş eksik" in t[3]
    assert "Yer3" in t[4] and "8 taş" in t[4] and "3 fener" in t[4]
    assert "8 taş" in t[-1] and "3 fener" in t[-1]
    assert len(r["bilgi"]) <= ROOM and r["kind"] == "evren-t-giris"
    assert all(dialogs.clean_pair(q, a) for q, a in r["turns"])


def test_rules_hold_and_need_item_allows():
    r = evren_row(D, _rec([{"act": "kural", **_st(), "rule": 0}]), random.Random(2))
    assert "yapamayız" in r["turns"][1][1] and "ejderha yoktur" in r["turns"][1][1]
    r = evren_row(D, _rec([{"act": "kural", **_st(bag=["tüp"]), "rule": 1}]), random.Random(2))
    assert r["turns"][1][1].startswith("Olur, çantanda tüp var")
    r = evren_row(D, _rec([{"act": "kural", **_st(), "rule": 1}], role="hikâye anlatıcısı"), random.Random(2))
    assert "Anlatıcı" in r["turns"][1][1]


def test_unknown_thing_not_invented():
    for s in range(30):
        r = evren_row(D, _rec([{"act": "bilgi", **_st(), "about": "yok", "idx": 0, "seed": s}]), random.Random(s))
        q, a = r["turns"][1]
        name = re.match(r"(.+?) (nerede|hakkında)", q).group(1)
        assert name not in r["bilgi"].split("Yerler:")[0] and "kayıtlarında" in a and "yok" in a


def test_emergency_breaks_role_and_ends():
    acts = [{"act": "cik", **_st(), "why": "acil"}, {"act": "canta", **_st()}]
    r = evren_row(D, _rec(acts, close="acil"), random.Random(3))
    assert r["kind"] == "evren-t-acil" and len(r["turns"]) == 2 and "112" in r["turns"][-1][1]
    r = evren_row(D, _rec([{"act": "cik", **_st(), "why": "gercek"}]), random.Random(3))
    assert "rolden çıkıyorum" in r["turns"][1][1] and "uydurmayayım" in r["turns"][1][1]


def test_resume_recaps_saved_state():
    o = {"kind": "devam", "gap": 2, "steps": 5, "loc": 2, "coins": 7, "bag": ["fener"]}
    r = evren_row(D, _rec([{"act": "canta", **_st(loc=2, coins=7, bag=["fener"])}], open_=o), random.Random(4))
    a = r["turns"][0][1]
    assert "2 gün önce" in a and "Yer2" in a and "7 taş" in a and "1 fener" in a and r["kind"] == "evren-t-devam"


def test_apply():
    assert apply(W, _st(), {"act": "alisveris", "item": "tüp", "qty": 2, "ok": True}) == {"loc": 0, "coins": 8, "bag": ["tüp", "tüp"]}
    assert apply(W, _st(), {"act": "alisveris", "item": "tüp", "qty": 9, "ok": False})["coins"] == 20
