"""Öz sınav: alan → ajan karnesi, çarpan sınırları, en zayıf ajan; seçimde aile sınırı çarpanla değişir."""
import random
from collections import Counter

from orion_core import oz_sinav
from orion_core.kurgu import FAMILY_SHARE, select


def _items():
    out = []
    for alan, n in (("hesap", 8), ("kandirma", 8), ("takvim", 8), ("evren", 3)):
        for i in range(n):
            out.append({"alan": alan, "tur": f"{alan}-x", "bilgi": "Bugün: 1 Ocak.", "gecmis": [["a", "b"]] if i % 2 else [],
                        "soru": f"{alan} soru {i}", "altin": f"cevap {i * 7 + 3}", "beklenen": [str(i * 7 + 3)], "biri": [], "yasak": []})
    return out


def test_prompt_matches_training_format():
    it = _items()[1]
    p = oz_sinav.prompt_of(it)
    assert p.startswith("Bilgi: Bugün: 1 Ocak.\nKullanıcı: a\nOrion: b\nKullanıcı: hesap soru 1\nOrion:")


def test_weak_agent_gets_weight():
    items = _items()
    gold = {i["soru"] + i["alan"]: i["altin"] for i in items}

    def answer(p):  # kandırma (Zoe) hep yanlış, kalanlar doğru
        it = next(i for i in items if oz_sinav.prompt_of(i) == p)
        return "bilmem" if it["alan"] == "kandirma" else gold[it["soru"] + it["alan"]]
    res = oz_sinav.run(items, answer, minutes=5)
    assert res["soru"] == len(items)
    assert res["ajan"]["zoe"]["puan"] == 0.0 and res["ajan"]["chloe"]["puan"] == 1.0
    assert res["en_zayif"] == "zoe"
    c = res["carpan"]
    assert c["kandirma"] == 1.5 and c["hesap"] < 1.0 and c["evren"] == 1.0  # evren: az soru → değişmez
    assert all(0.75 <= v <= 1.5 for v in c.values())


def test_interleave_balances_areas():
    order = oz_sinav.interleave(_items(), random.Random(0))
    assert Counter(i["alan"] for i in order[:8]) == Counter({"hesap": 2, "kandirma": 2, "takvim": 2, "evren": 2})


def test_every_family_has_an_agent():
    import json
    from pathlib import Path
    ids = {a["id"] for a in json.loads((Path(__file__).resolve().parents[2] / "shared/self/ajanlar.json").read_text())["agents"]}
    assert set(oz_sinav.ALAN_AJAN.values()) <= ids
    assert set(FAMILY_SHARE) <= set(oz_sinav.ALAN_AJAN) | {"arsiv", "tv", "yarisma", "turizm", "ofis"}  # ofis: ofis-<ajan> ile ajan ajan eşlenir


def test_select_weights_move_family_cap():
    rows = [{"kind": f"kabul-{i % 3}", "x": i} for i in range(3000)] + [{"kind": f"takvim-{i % 3}", "x": i} for i in range(3000)]
    _, _, f0 = select(rows, 20000, random.Random(1))
    _, _, f1 = select(rows, 20000, random.Random(1), {"kabul": 1.5, "takvim": 0.5})
    assert f1["kabul"] > f0["kabul"] and f1["takvim"] == int(20000 * FAMILY_SHARE["takvim"] * 0.75)
