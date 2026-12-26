"""Kurgu kasaba diyalogları (2026-11-30): biçim, Bilgi satırı sınırı, cevabın metinden çıktığı, uydurmama."""
import gzip
import json
import random

from orion_core import kurgu
from orion_core.knowledge_line import MAX_LINE, PREFIX


def _town():
    acts = [
        {"who": "Ali Kaya", "to": "Ece Demir", "act": "suçluyor", "kind": "Accuse", "said": "Bu işin arkasında sen varsın.", "intent": "neutral"},
        {"who": "Ece Demir", "to": "Ali Kaya", "act": "karşı çıkıyor", "kind": "Disagree", "said": "Katılmıyorum.", "intent": "truthful"},
    ]
    scenes = [{"day": d, "phase": "sabah", "type": "çatışma", "place": "Liman", "people": ["Ali Kaya", "Ece Demir"], "acts": acts}
              for d in range(1, 30)]
    return {"town": "T", "seed": 0, "phases": 120,
            "districts_start": [], "districts_end": [{"name": "Liman", "prosperity": 0.6, "unrest": 0.3},
                                                   {"name": "Sanayi Mah.", "prosperity": 0.5, "unrest": 0.4}],
            "agents": [{"name": "Ali Kaya", "job": "Liman İşçisi", "story": "Limanda çalışır.", "goal": "Limanı büyütmek",
                        "secret_goal": "Rakibini işten attırmak", "alive": True},
                       {"name": "Ece Demir", "job": "Gazeteci", "story": "Yerel gazetede yazar.", "goal": "Gerçeği yazmak",
                        "secret_goal": "Belediyeyi ele geçirmek", "alive": True}],
            "scenes": scenes,
            "rels": [{"from": "Ece Demir", "to": "Ali Kaya", "type": "Enemy", "trust": -0.6, "affinity": -0.6}],
            "events": [{"phase": 9, "day": 3, "kind": "birth-occurred", "text": "Yeni bir vatandaş doğdu: Ada Kaya"}]}


def test_rows_are_well_formed_and_fit_knowledge_line():
    rows = kurgu.town_rows(_town(), random.Random(1))
    assert rows
    for r in rows:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert len(PREFIX + r["bilgi"]) <= MAX_LINE
        assert r["q"] and r["a"]


def test_secret_goal_never_in_context_or_answer():
    for r in kurgu.town_rows(_town(), random.Random(2)):
        for secret in ("Rakibini işten attırmak", "Belediyeyi ele geçirmek"):
            assert secret not in r["bilgi"] and secret not in r["a"]


def test_who_answers_come_from_context():
    for r in kurgu.town_rows(_town(), random.Random(3)):
        if r["kind"] == "sahne-kim":
            quoted = r["a"].split("«", 1)[1].split("»", 1)[0]
            assert quoted in r["bilgi"]


def test_relation_reason_lists_hostile_acts():
    rows = [r for r in kurgu.relation_rows(_town(), random.Random(4)) if r["kind"] == "iliski-neden"]
    assert rows and "neden kötü" in rows[0]["q"] and "suçluyor" in rows[0]["a"]


def test_build_writes_gz_and_respects_limit(tmp_path):
    src = tmp_path / "k.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(_town(), ensure_ascii=False) + "\n")
    st = kurgu.build(src, tmp_path / "out.jsonl.gz", limit=20)
    assert 0 < st["toplam"] <= 20


# 2026-12-01: proje ekipleri (yönetim). Örnek kayıt AgentTownLab dışa aktarımından (tohum 1, 600 faz) alındı.
def _projects():
    from pathlib import Path
    return json.loads((Path(__file__).parent / "fixtures_projeler.json").read_text(encoding="utf-8"))


def test_project_rows_names_in_answer_come_from_context():
    town = {"projects": _projects()}
    rows = kurgu.project_rows(town, random.Random(5), 6)
    kinds = {r["kind"] for r in rows}
    assert {"yonetim-atama", "yonetim-sira", "yonetim-engel", "yonetim-teslim"} <= kinds
    for r in rows:
        assert len(PREFIX + r["bilgi"]) <= MAX_LINE and r["training_allowed"]
        if r["kind"] == "yonetim-atama":
            assert r["a"].split(" alır")[0] in r["bilgi"]


def test_project_order_respects_dependencies_and_marks_parallel():
    town = {"projects": _projects()}
    for r in kurgu.project_rows(town, random.Random(6), 6):
        if r["kind"] != "yonetim-sira":
            continue
        plan = next(p for p in town["projects"] if p["type"] == "plan" and p["title"] in r["bilgi"])
        steps = r["a"].split("Sıra: ")[1]
        for t in plan["tasks"]:
            for a in t["after"]:
                assert steps.index(a) < steps.index(t["task"])


# 2026-12-01: kasaba borsası. Örnek kayıt AgentTownLab dışa aktarımından (tohum 3, 800 faz); cevapları simülasyon hesapladı.
def _borsa():
    from pathlib import Path
    return json.loads((Path(__file__).parent / "fixtures_borsa.json").read_text(encoding="utf-8"))


def test_borsa_rows_fit_cover_topics_and_carry_note():
    from orion_core import kurgu_borsa as kb
    rows = []
    for seed in range(12):
        rows += kb.borsa_rows({"borsa": _borsa()}, random.Random(seed))
    kinds = {r["kind"] for r in rows}
    for t in ["formasyon", "yapi", "supurme", "rsi", "ema", "hacim", "defter", "emir", "terim"]:
        assert f"borsa-{t}" in kinds, t
    for r in rows:
        assert len(PREFIX + r["bilgi"]) <= MAX_LINE and r["training_allowed"]
        if r["kind"] not in ("borsa-emir", "borsa-terim") and "Emir:" not in r["bilgi"]:  # emir mekaniği tavsiye değil
            assert "yatırım tavsiyesi değildir" in r["a"]
        assert "alıcı (taker)" not in r["a"]  # taker "alıcı" değil "fiyat alan": satış emri de taker olabilir


def test_borsa_order_answer_matches_simulation_status():
    from orion_core import kurgu_borsa as kb
    for x in _borsa():
        if x["type"] != "order":
            continue
        ctx, q, a = kb._order_row(x["coin"], x["order"], x["bids"], x["asks"], x["result"])
        assert ctx and kb.STATUS_TR[x["result"]["status"]] in a
        assert str(x["order"]["qty"]) in ctx


def test_borsa_denetim_says_wrong_and_gives_right_label_once():
    from orion_core import kurgu_borsa as kb
    rows = [r for s in range(20) for r in kb.borsa_rows({"borsa": _borsa()}, random.Random(s)) if r["kind"] == "borsa-denetim"]
    assert rows
    for r in rows:
        assert r["a"].startswith("Hayır, doğrusu: ")
        right = r["a"][len("Hayır, doğrusu: "):].split(". ")[0]
        assert f"{right}. {right.capitalize()}" not in r["a"]  # etiket iki kez yazılmaz


def test_build_family_share_caps(tmp_path):
    src = tmp_path / "k.jsonl.gz"
    town = {**_town(), "borsa": _borsa() * 30, "projects": _projects()}
    with gzip.open(src, "wt", encoding="utf-8") as f:
        f.write(json.dumps(town, ensure_ascii=False) + "\n")
    st = kurgu.build(src, tmp_path / "o.jsonl.gz", limit=300)
    assert st["aileler"].get("borsa", 0) <= 60 and st["aileler"].get("yonetim", 0) <= 24


def test_iliski_say_counts_the_lines_and_varies():
    """2026-12-26 paket ölçümü: "kaç kez geçiyor" 640 satırın hepsinde "3" diyordu (ezber). Cevap Bilgi'deki sayıma eşit olmalı."""
    import re
    town = _town()
    town["scenes"] += [{"day": 40 + d, "phase": "sabah", "type": "sohbet", "place": "Liman", "people": [],
                        "acts": [{"who": "Can Er", "to": "Su Ak", "act": "onaylıyor", "kind": "Agree"}]} for d in range(5)]
    sayilar = set()
    for seed in range(40):
        for r in kurgu.relation_rows(town, random.Random(seed)):
            if r["kind"] != "iliski-say":
                continue
            ad = re.search(r"Metinde (.+) adı kaç kez", r["q"]).group(1)
            n = int(r["a"].split("Cevap: ")[-1].rstrip("."))
            assert n == r["bilgi"].count(ad)
            sayilar.add(n)
    assert len(sayilar) >= 3


def test_ezber_suphesi_finds_constant_answer_numbers():
    """2026-12-26: yayın öncesi ölçü. Bilgi'nin sayıları değiştiği hâlde cevabın sayısı hiç değişmiyorsa şüphe."""
    from orion_core.cesitlilik import ezber_suphesi
    sabit = [{"kind": "x-say", "bilgi": f"{d}. gün Ali geldi. {d + 5}. gün Ali gitti.", "q": "Ali kaç kez geçiyor?",
              "a": "Cevap: 3."} for d in range(40)]
    degisen = [{"kind": "y-say", "bilgi": f"{d}. gün Ali geldi.", "q": "Hangi gün geldi?", "a": f"{d}. gün."} for d in range(40)]
    out = ezber_suphesi(sabit + degisen)
    assert any(k.startswith("x-say") for k in out) and not any(k.startswith("y-say") for k in out)
