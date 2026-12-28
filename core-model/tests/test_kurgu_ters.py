"""Ters okuma ve tarayıcı dersleri (kurgu_ters.py): cevap yalnız Bilgi'den çıkar, soruya bakan ezber 0 alır."""
import random
from collections import defaultdict

from orion_core import kurgu_ters as K
from orion_core import oz_sinav, yeni_bakis
from orion_core.kopru import cagri
from orion_core.kurgu import FAMILY_SHARE, select
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import kusur

ROWS = [r for s in range(12) for r in K.ters_rows({"seed": s})]


def _item(r):
    (q, a), = r["turns"]
    return {"beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []), "soru": q, "altin": a}


def test_every_kind_and_clean():
    assert {r["kind"] for r in ROWS} == set(K.URETEN)
    for r in ROWS:
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert len(r.get("bilgi") or "") <= K.ROOM
        assert kusur(r) is None, r
        assert score(_item(r), r["turns"][0][1]) == 1.0, r


def test_twins_same_question_opposite_answer():
    # Ardışık iki satır ikizdir: soru aynı, Bilgi ve cevap farklı; birinin cevabı ötekinde 0 puan
    for a, b in zip(ROWS[::2], ROWS[1::2]):
        assert a["kind"] == b["kind"] and a["turns"][0][0] == b["turns"][0][0]
        assert a.get("bilgi") != b.get("bilgi")
        assert score(_item(b), a["turns"][0][1]) < 1.0 and score(_item(a), b["turns"][0][1]) < 1.0, (a, b)


def test_question_alone_does_not_reveal_answer():
    # Orion'a sorulan var/yok sorularında iki cevap eşit sayıda: "Orion'un tarayıcısı var" ezberlenemez
    by = defaultdict(lambda: [0, 0])
    for r in ROWS:
        if r["kind"] in ("ters-var", "ters-izin", "ters-yapar"):
            by[r["turns"][0][0]][0 if "evet" in r["biri"] else 1] += 1
    assert all(x == y for x, y in by.values())


def test_browser_is_used_without_asking_and_never_when_offline_or_known():
    n = 0
    for r in ROWS:
        q, a = r["turns"][0]
        c = cagri(a)
        if c:
            n += 1
            assert r["kind"].startswith("arac-") and c == ("web.search", {"query": q.rstrip("?")})
            assert "bakayım mı" not in a and "ister misin" not in a
            assert "tarayıcı yok" not in (r.get("bilgi") or "") and "bağlantısı kapalı" not in (r.get("bilgi") or "")
    assert n > 100


def test_exam_uses_unseen_subjects_and_scores_pairs():
    items = K.okuma_sinavi(40, 5)
    assert len(items) == 80 and len({(x["soru"], x["bilgi"]) for x in items}) == 80
    egitim = " ".join(f"{r.get('bilgi')} {r['turns'][0][0]}" for r in ROWS)
    assert not any(o in egitim for o in K.S_OZNE) and not any(x[1] + " var mı" in egitim for x in K.S_VAR)
    tam = K.okuma_karnesi(items, [x["altin"] for x in items])
    assert tam["cift"] == 1.0 and tam["cift_n"] == 40
    # ezberci: soruyu gören ama Bilgi'yi görmeyen model (ikizin ilk cevabını hep söyler) çiftte 0 alır
    ilk = {}
    for x in items:
        ilk.setdefault(x["cift"], x["altin"])
    ezber = K.okuma_karnesi(items, [ilk[x["cift"]] for x in items])
    assert ezber["cift"] == 0.0 and ezber["tek"] == 0.5


def test_reading_section_is_separate_from_agent_scores():
    assert build(ROWS, 8, random.Random(1)) == []  # ajan karnesi oturumlar arası kıyaslanabilir kalır
    base = [{"alan": "hava", "tur": "hava-x", "bilgi": None, "gecmis": [], "soru": f"s{i}", "altin": "5", "beklenen": ["5"], "biri": [],
             "yasak": [], "ajan": "chloe"} for i in range(10)]
    oku = K.okuma_sinavi(8, 1)
    tek = oz_sinav.sonuc(base, ["5"] * 10, 10, [])
    res = oz_sinav.sonuc(base + oku, ["5"] * 10 + [""] * 16, 26, [])
    assert res["ajan"] == tek["ajan"] and res["alan"] == tek["alan"] and res["en_zayif"] == tek["en_zayif"]
    assert res["okuma"]["cift"] == 0.0 and res["carpan"]["ters"] == 1.5 and res["soru"] == 26


def test_share_and_selection():
    assert FAMILY_SHARE["ters"] == 0.10 and FAMILY_SHARE["arac"] == 0.04
    kept, _, fam = select(ROWS, 1000, random.Random(2))
    assert fam["ters"] <= 100 and fam["arac"] <= 40


def test_new_view_patterns_not_in_lessons():
    metin = [r["turns"][0][0] for r in ROWS]
    on = [k.split("{q}")[0] for k in yeni_bakis.KALIPLAR if k.split("{q}")[0]]
    assert not any(m.startswith(o) for m in metin for o in on)


def test_takas_ikizi_en_az_farkla():
    """2026-12-28: iki ikizin Bilgi'si aynı sözcüklerle, yalnız değerleri yer değiştirmiş; cevap sorulan varlığınki"""
    g = random.Random(11)
    tam = 0
    for _ in range(60):
        a, b = K.takas_cift(g)
        if not (a and b):  # süzgece takılan ikiz derse hiç girmez (ters_rows)
            continue
        tam += 1
        assert a["turns"][0][0] == b["turns"][0][0] and a["turns"][0][1] != b["turns"][0][1]
        wa, wb = a["bilgi"].split(), b["bilgi"].split()
        fark = [(x, y) for x, y in zip(wa, wb) if x != y]
        assert len(wa) == len(wb) and len(fark) == 2  # yalnız iki değer yer değiştirdi
    assert tam >= 45
    # sınavın eski maddeleri değişmez, yeni tür ayrı akışla eklenir
    eski, yeni = K.okuma_sinavi(40, 5), K.okuma_sinavi(40, 5, 6)
    assert yeni[:len(eski)] == eski and {x["tur"] for x in yeni[len(eski):]} == {"ters-takas"}
