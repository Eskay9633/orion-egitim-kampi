"""Dört grup (2026-12-24): telefon hayatı, okuma, sohbet ve yazı, kasaba; telefon ve yazı dersleri, ayrı sınavları."""
import json
import random
import re
from collections import Counter
from pathlib import Path

import pytest

from orion_core import kurgu_isler as I
from orion_core import kurgu_yazi as Y
from orion_core import oz_sinav
from orion_core.kopru import cagri
from orion_core.kurgu import FAMILY_SHARE, GRUP, GRUP_AILE, GRUP_PAY, SEYREK, grup_paylari, select
from orion_core.protocol import load_schema
from orion_core.sinav_salonu import build, score
from orion_core.veri_denetim import ayikla, kusur

ISLER = [r for s in range(25) for r in I.isler_rows({"seed": s})]
YAZI = [r for s in range(25) for r in Y.yazi_rows({"seed": s})]


def test_every_family_has_exactly_one_group():
    assert abs(sum(GRUP_PAY.values()) - 1) < 1e-9 and set(GRUP_PAY) == set(GRUP_AILE)
    adlar = [f for v in GRUP_AILE.values() for f in v.split()]
    assert len(adlar) == len(set(adlar))
    assert set(FAMILY_SHARE) <= set(GRUP), set(FAMILY_SHARE) - set(GRUP)


def _yapay(n: int) -> list[dict]:
    return [{"kind": f"{f}-{k}", "turns": [[f"{f} {k} {i}", "a"]]} for f in GRUP for k in range(6) for i in range(n)]


def test_group_shares_are_kept_when_there_is_enough_data():
    _, _, fam = select(_yapay(200), 10000, random.Random(1))
    p = grup_paylari(fam)
    assert sum(fam.values()) == 10000
    for g, hedef in GRUP_PAY.items():
        assert abs(p[g] - hedef) < 0.01, p


def test_short_group_leaves_its_room_to_others():
    rows = [r for r in _yapay(200) if GRUP[r["kind"].split("-")[0]] != "telefon"] + [r for r in _yapay(1) if GRUP[r["kind"].split("-")[0]] == "telefon"]
    kept, _, _ = select(rows, 10000, random.Random(1))
    assert len(kept) == 10000


def test_all_commands_are_taught_with_valid_calls():
    assert I.eksik_komutlar() == set()
    gorulen = Counter()
    for r in ISLER:
        c = cagri(r["turns"][-1][1])
        if r["kind"].startswith(("telefon-degil", "telefon-eksik")):
            assert c is None and "İş:" not in r["turns"][-1][1], r
            continue
        assert c and I.gecerli(*c), r
        assert r["kind"].endswith("-" + c[0].replace(".", "_"))
        gorulen[c[0]] += 1
    assert set(gorulen) == set(load_schema().commands) - {"ask"}
    assert min(gorulen.values()) >= 60, gorulen.most_common()[-5:]


def test_call_copies_what_the_user_said():
    for r in ISLER:
        q, a = r["turns"][-1]
        c = cagri(a)
        if not c:
            continue
        for k in ("text", "contact", "say", "query", "topic", "url", "repo", "coin", "prompt", "title", "subject", "to"):
            v = c[1].get(k)
            if isinstance(v, str) and not (c[0] in ("text.translate", "reminder.change") and k == "to"):  # dil ve zaman kodu
                assert I._norm(v) in I._norm(q), (q, c)  # aksansız yazım serbest


@pytest.mark.parametrize("rows", [ISLER, YAZI])
def test_rows_are_clean_and_licensed(rows):
    for r in rows:
        assert r["license"] == "orion-kendi" and r["training_allowed"] is True
        assert kusur(r) is None, r
        metin = " ".join(x for t in r["turns"] for x in t if "İş:" not in x)
        assert "{" not in metin and "  " not in metin, r
    temiz, rapor = ayikla(rows)
    assert len(temiz) == len(rows), rapor


def test_variety_not_memorised():
    sorular = [r["turns"][-1][0] for r in ISLER]
    assert len(set(sorular)) > 0.9 * len(sorular)
    # iş olmayan cevaplarda tek cevap yığılması yok
    d = Counter(r["turns"][-1][1] for r in ISLER if r["kind"].startswith("telefon-degil"))
    assert d.most_common(1)[0][1] < 0.03 * sum(d.values())
    assert set(SEYREK) <= {"-".join(r["kind"].split("-")[:2]) for r in ISLER + YAZI}


def _iz(t: str) -> str:
    """Şablonun sabit sözleri (içerik yerleri boş)"""
    return I._norm(re.sub(r"\{[^}]*\}", " ", t))


def test_exam_forms_never_in_lessons():
    egitim = {_iz(t) for v in I.IS.values() for x in v for t in x[2]} | {_iz(x[0]) for v in I.DEGIL_E.values() for x in v} | {_iz(x[0]) for x in I.EKSIK_E}
    sinav = {_iz(t) for v in I.IS.values() for x in v for t in x[3]} | {_iz(q) for q, _ in I.DEGIL_S + I.EKSIK_S}
    assert not egitim & sinav
    ders = {I._norm(q) for r in ISLER + YAZI for q, _ in r["turns"]}
    items = I.isler_sinavi(150, 3) + Y.yazi_sinavi(40, 3)
    assert not {I._norm(it["soru"]) for it in items} & ders
    assert not ders & I.sinav_cumleleri()
    # açılış ve içerikler de ayrı
    assert not set(I.ACILIS_E) & set(I.ACILIS_S)
    assert not any(I._norm(x) in q for x in I._bol(I.NOT, True) for q in ders)


def test_exam_scores():
    items = I.isler_sinavi(60, 5)
    assert len({it["soru"] for it in items}) == len(items) == 90
    altin = [it["altin"] if it.get("is") else "Anladım, geçmiş olsun." for it in items]
    k = I.isler_karnesi(items, altin)
    assert k["komut"] == k["is"] == k["yok"] == 1.0
    # her şeye iş diyen beyin "yok" bölümünde, hiç iş yazmayan beyin "is" bölümünde sıfır alır
    assert I.isler_karnesi(items, [items[0]["altin"]] * 90)["yok"] == 0.0
    assert I.isler_karnesi(items, ["Tamam."] * 90)["is"] == 0.0
    for it in Y.yazi_sinavi(40, 5):
        assert score(it, it["altin"]) == 1.0, it
        assert score(it, "Bilmiyorum.") == 0.0


def test_message_never_invents_a_name_or_sends():
    for r in YAZI:
        if r["kind"] != "yazi-mesaj":
            continue
        q, a = r["turns"][0]
        assert "gönderdim" not in a
        for ad in I.ADLAR:
            assert ad not in a or ad in q, r


def test_old_exam_is_unchanged_and_new_parts_are_separate():
    rows = ISLER[:200] + YAZI[:200]
    assert build(rows, 5, random.Random(1)) == []
    eski = [{"alan": "hesap", "tur": "hesap-x", "bilgi": None, "gecmis": [], "soru": f"s{i}", "altin": "5", "beklenen": ["5"], "biri": [], "yasak": [], "ajan": "chloe", "bakis": "capa"} for i in range(6)]
    yeni = I.isler_sinavi(10, 1) + Y.yazi_sinavi(5, 1)
    a = oz_sinav.sonuc(eski, ["5"] * 6, 6, [])
    b = oz_sinav.sonuc(eski + yeni, ["5"] * 6 + ["Tamam."] * len(yeni), 6, [])
    assert b["alan"] == a["alan"] and b["ajan"] == a["ajan"]
    assert b["telefon"]["is"] == 0.0 and b["yazi"]["puan"] == 0.0 and b["carpan"]["telefon"] > 1


def test_islem_sinavi_egitime_citli():
    """İşlem sınavının cümleleri hem komut hem kurgu üreticisinde dışlanır."""
    from orion_core import datagen, kurgu_isler, leakcheck
    p = Path(__file__).resolve().parents[2] / "shared/core-model/islem-sinavi.jsonl"
    src = [json.loads(x)["src"] for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(src) >= 90
    assert all(datagen._fenced(s) for s in src)
    assert all(kurgu_isler._norm(s) in kurgu_isler.sinav_cumleleri() for s in src)
    assert len(leakcheck.eval_sets(None)["islem-sinavi"]) == len(src)
