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
    proto = json.loads((Path(__file__).resolve().parents[2] / "shared/protocol/v1/commands.json").read_text(encoding="utf-8"))
    ids = set(proto["agents"]) | set(proto["agent_aliases"])  # sınav konuları birleşmeden önceki adlarla kalır
    assert set(oz_sinav.ALAN_AJAN.values()) <= ids
    assert set(FAMILY_SHARE) <= set(oz_sinav.ALAN_AJAN) | {"arsiv", "tv", "yarisma", "turizm", "ofis", "motor", "kopru", "problem", "orgut", "buyume", "koy"}  # ofis: ofis-<ajan>; problem: problem-<ajan>; motor/kopru: kopru-<ajan> (sınav dosyasından); koy: koy-<ajan>


def test_select_weights_move_family_cap():
    rows = [{"kind": f"kabul-{i % 3}", "x": i} for i in range(3000)] + [{"kind": f"takvim-{i % 3}", "x": i} for i in range(3000)]
    _, _, f0 = select(rows, 20000, random.Random(1))
    _, _, f1 = select(rows, 20000, random.Random(1), {"kabul": 1.5, "takvim": 0.5})
    assert f1["kabul"] > f0["kabul"] and f1["takvim"] == int(20000 * FAMILY_SHARE["takvim"] * 0.75)


# ------------------------------------------------------------------ 2026-12-10: ajan başına 120 soru, köprü, kapalı döngü

def _motor_rows():
    import json
    from pathlib import Path
    p = Path(__file__).resolve().parents[2] / "shared/core-model/ajan-motor-sinavi.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_agent_exam_has_120_per_agent_own_domain_and_own_engine():
    kop = oz_sinav.kopru_items(_motor_rows())
    dom = [{**it, "alan": a} for it in _items() for a in ("hesap", "takvim")]  # Chloe ve Emma'nın alanı
    exam = oz_sinav.ajan_sinavi(dom, kop)
    per = Counter(x["ajan"] for x in exam)
    assert set(per) == set(oz_sinav.AJANLAR) and min(per.values()) >= oz_sinav.PER_AGENT
    for x in exam:  # her soru sorulan ajanın kendi alanından ya da kendi motorundan
        assert oz_sinav.ALAN_AJAN.get(x["alan"], oz_sinav.DEFAULT_AJAN) == x["ajan"]
    is_items = [x for x in exam if x.get("is")]
    assert is_items and all(x["altin"].startswith("İş: ") for x in is_items)
    # altın cevap tam puan, boş cevap sıfır
    from orion_core.sinav_salonu import score
    assert all(score(x, "Ona veriyorum.\n" + x["altin"]) == 1.0 for x in is_items)
    assert all(score(x, "Hesapladım, 42.") == 0.0 for x in is_items)
    relay = [x for x in exam if x["tur"].startswith("motor-")]
    assert relay and all(score(x, x["altin"]) == 1.0 and x["bilgi"].startswith("Sonuç: ") for x in relay)


def test_shards_cover_exam_once_and_merge_equals_whole():
    kop = oz_sinav.kopru_items(_motor_rows())[:200]
    parts = [oz_sinav.parca(kop, i, 4) for i in range(4)]
    assert sum(len(p) for p in parts) == len(kop)
    assert {id(x) for p in parts for x in p} == {id(x) for x in kop}
    ans = lambda p: ""  # noqa: E731
    res = [oz_sinav.run(p, ans, 5, ordered=True) for p in parts]
    whole = oz_sinav.birlestir(res, kop)
    assert whole["soru"] == len(kop) and whole["toplam"] == len(kop)
    assert all(r["hata"] for r in whole["tur"].values())  # boş cevap → hata türü "bos"


def test_kind_weights_give_weak_kind_more_rows_and_default_is_unchanged():
    rows = [{"kind": f"hesap-{i % 3}", "x": i} for i in range(3000)]
    a, _, _ = select(rows, 600, random.Random(5))
    b, _, _ = select(rows, 600, random.Random(5), kind_weights={})
    assert a == b
    _, per, _ = select(rows, 600, random.Random(5), kind_weights={"hesap-0": 1.5, "hesap-2": 0.75})
    assert per["hesap-0"] > per["hesap-1"] > per["hesap-2"]
    tc = oz_sinav.tur_carpanlari({"a": {"n": 10, "puan": 0.2}, "b": {"n": 10, "puan": 0.9}, "c": {"n": 2, "puan": 0.0}})
    assert tc["a"] > 1 > tc["b"] and "c" not in tc


def test_butce_altin_uzunluguna_gore():
    """O4 karnesi: sabit 70 parça uzun altın cevapları kesiyordu; sınır altın + pay, taban ve tavan korunur"""
    assert oz_sinav.butce(20) == 70
    assert oz_sinav.butce(120) == 144
    assert oz_sinav.butce(900) == 240
    assert oz_sinav.butce(40, tur="kopru-is") == 120
    assert oz_sinav.butce(40, tur="problem-luna") == 70


def test_run_iki_argumanli_cevaplayici():
    items = [{"tur": "acil-sel", "alan": "acil", "soru": "s", "bilgi": None, "gecmis": [], "altin": "a b c",
              "beklenen": [], "biri": [], "yasak": []}]
    seen = []
    oz_sinav.run(items, lambda p, it: seen.append(it["altin"]) or "a b c", minutes=1)
    assert seen == ["a b c"]


def test_kalan_kayitli_cevaplari_korur_eksikleri_tamamlar():
    """2026-12-31: yarıda kalan sınavda kayıtlı cevap yeniden sorulmaz; kalan maddeler cevaplanınca eski + yeni parça tek karne."""
    from orion_core.oz_sinav import birlestir, kalan, run
    items = [{"alan": a, "tur": "t", "soru": f"soru {i}", "bilgi": None, "altin": "x", "ajan": "emma",
              "gecmis": [], "beklenen": ["x"], "biri": [], "yasak": []}
             for i, a in enumerate(["hava", "lig"] * 6)]
    items.append(dict(items[0]))  # aynı soru iki maddede: sırayla dağıtılır
    eski = run(items[:5], lambda p: "x", 10, ordered=True)
    k = kalan([eski], items)
    assert len(k) == len(items) - 5 and all(it in items for it in k)
    assert kalan([eski, run(k, lambda p: "x", 10, ordered=True)], items) == []
    yeni = [run(k[i::3], lambda p: "x", 10, ordered=True) for i in range(3)]
    res = birlestir([eski] + yeni, items)
    assert res["soru"] == res["toplam"] == len(items)
    import pytest
    with pytest.raises(ValueError):  # aynı cevap iki kez sayılmaz
        birlestir([eski, eski], items)
