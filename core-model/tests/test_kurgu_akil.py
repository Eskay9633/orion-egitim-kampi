"""Kayıt ve akıl dersleri (kurgu_akil.py): cevap yalnız Bilgi'den ya da önermeden çıkar; soruya bakan ezber 0 alır."""
import random
from pathlib import Path

from orion_core import kurgu_akil as K
from orion_core import kurgu_dayanik, oz_sinav
from orion_core.kurgu import FAMILY_SHARE, GRUP, select
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import kusur

ROWS = [r for s in range(10) for r in K.akil_rows({"seed": s})]


def _item(r):
    q, a = r["turns"][-1]
    return {"beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []), "soru": q, "altin": a}


def _gruplar(rows):
    """Ardışık satırlar: aynı tür ve aynı son soru (akil-hepsi/eger/sira 3, ötekiler 2)"""
    out, cur = [], []
    for r in rows:
        if cur and (r["kind"] != cur[0]["kind"] or r["turns"][-1][0] != cur[0]["turns"][-1][0]) and not r["kind"].startswith("akil-"):
            out.append(cur)
            cur = []
        cur.append(r)
    return out


def test_every_kind_clean_and_self_consistent():
    assert {r["kind"] for r in ROWS} == set(K.URETEN)
    for r in ROWS:
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert len(r.get("bilgi") or "") <= K.ROOM
        assert kusur(r) is None, r
        assert score(_item(r), r["turns"][-1][1]) == 1.0, r


def test_phone_memory_format():
    # Telefon hafıza notlarını bu biçimde verir (ChatBrain.NOTLAR + "; " + ".")
    kt = Path(__file__).resolve().parents[2] / "orion-core/src/main/kotlin/dev/orion/core/model/ChatBrain.kt"
    if kt.exists():  # açık eğitim deposunda Kotlin kodu yok
        assert f'NOTLAR = "{K.NOTLAR}"' in kt.read_text(encoding="utf-8")
    for r in ROWS:
        if r["kind"] in ("kayit-oku", "kayit-yok"):
            assert r["bilgi"].startswith(K.NOTLAR + " ") and r["bilgi"].endswith(".")


def test_twins_answer_differs_and_cross_scores_low():
    # kayit-*: ardışık iki satır ikizdir (aynı son soru); birinin cevabı ötekinde tam puan almaz
    kay = [r for r in ROWS if r["kind"].startswith("kayit-")]
    for a, b in zip(kay[::2], kay[1::2]):
        assert a["kind"] == b["kind"] and a["turns"][-1][0] == b["turns"][-1][0]
        assert a["turns"][-1][1] != b["turns"][-1][1]
        assert score(_item(b), a["turns"][-1][1]) < 1.0 and score(_item(a), b["turns"][-1][1]) < 1.0, (a, b)


def test_no_record_means_no_guess():
    yok = [r for r in ROWS if r["kind"] == "kayit-yok" and "söyle" in r["turns"][-1][1]]
    assert len(yok) > 30
    for r in yok:
        assert not any(w in r["turns"][-1][1] for w in r["yasakli"])


def test_logic_answers_follow_premise():
    for r in ROWS:
        if not r["kind"].startswith("akil-"):
            continue
        q, a = r["turns"][-1]
        if "bazı kişiler" in q or ("Kural:" in q and "mı?" in q and "madı." in q.split("?")[0][-30:] and a.startswith("Bilinemez")):
            assert a.startswith(("Bilinemez", "Bu bilgiyle bilinemez"))
        if " herkes " in q:
            assert a.startswith("Evet")
        if "hiç kimse" in q:
            assert a.startswith("Hayır")


def test_exam_uses_unseen_words_and_pairs():
    items = K.akil_sinavi(21, 5)
    egitim = " ".join(f"{r.get('bilgi')} {r['turns']}" for r in ROWS)
    for w in K.S_ADLAR + [x[1] for x in K.S_GRUP] + [x[0] for x in K.S_OZ] + [x[0] for x in K.S_EGER]:
        assert w not in egitim, w
    assert all(any(w in f"{x['bilgi']} {x['soru']} {x['gecmis']}" for w in K.S_ADLAR + [o[0] for o in K.S_SEHIR] + K.S_RENK + K.S_YEMEK
                   + K.S_ALERJI + K.S_TARIH + K.S_MESLEK) or x["tur"] in ("akil-eger",) for x in items)
    from orion_core.kurgu_ters import okuma_karnesi
    tam = okuma_karnesi(items, [x["altin"] for x in items])
    assert tam["cift"] == 1.0 and tam["cift_n"] == 21
    ilk = {}
    for x in items:
        ilk.setdefault(x["cift"], x["altin"])
    assert okuma_karnesi(items, [ilk[x["cift"]] for x in items])["cift"] == 0.0


def test_exam_section_separate_and_family_wiring():
    assert build(ROWS, 8, random.Random(1)) == []
    assert GRUP["kayit"] == "okuma" and GRUP["akil"] == "okuma" and 0 < FAMILY_SHARE["akil"] <= 0.08
    assert oz_sinav.ALAN_AJAN["kayit"] == "emma" and oz_sinav.ALAN_AJAN["akil"] == "sophia"
    base = [{"alan": "hava", "tur": "hava-x", "bilgi": None, "gecmis": [], "soru": f"s{i}", "altin": "5", "beklenen": ["5"], "biri": [],
             "yasak": [], "ajan": "chloe"} for i in range(10)]
    ak = K.akil_sinavi(7, 1)
    tek = oz_sinav.sonuc(base, ["5"] * 10, 10, [])
    res = oz_sinav.sonuc(base + ak, ["5"] * 10 + [""] * len(ak), 10 + len(ak), [])
    assert res["ajan"] == tek["ajan"] and res["alan"] == tek["alan"]
    assert res["akil"]["cift"] == 0.0 and res["carpan"]["akil"] == 1.5 and "okuma" not in res
    kept, _, fam = select(ROWS, 1000, random.Random(2))
    assert fam["akil"] <= 70 and fam["kayit"] <= 50
    assert kurgu_dayanik.dayanik_rows(ROWS) == []


def test_last_sentence_not_cut_after_ordinal():
    rows = [{"bilgi": "3. gün: Yeni bir vatandaş doğdu: Elif Koç. Bugün pazarda elma kilosu 30 TL oldu.", "kind": "olay-x", "turns": [["a", "b"]]},
            {"bilgi": "Puan 12. gün sonunda açıklanacak ve herkes bekliyor.", "kind": "olay-y", "turns": [["a", "b"]]}]
    s = kurgu_dayanik._sentences(rows)
    assert s["olay"] == ["Bugün pazarda elma kilosu 30 TL oldu.", "Puan 12. gün sonunda açıklanacak ve herkes bekliyor."]
