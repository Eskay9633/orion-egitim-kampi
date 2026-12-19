

def test_ek_is_rows_fill_weak_agents_without_exam_phrasing():
    """2026-12-18 O6 karnesi: Zoe/Vera/David köprüde 0; ek söyleyişler sınavdakilerle aynı olamaz"""
    import random as _r
    from orion_core import kopru as _k
    from orion_core.kurgu_kopru import EK, _sinav_srcs, ek_is_rows
    rows = []
    for s in range(20):
        rows += ek_is_rows(_r.Random(s))
    exam = _sinav_srcs()
    assert exam and {r["kind"] for r in rows} == {f"kopru-is-{a}" for a in EK}
    for r in rows:
        (q, a), = r["turns"]
        assert q not in exam and a.startswith(_k.IS) and r["training_allowed"] is True


def test_ek_is_rows_give_weak_bridges_more_share():
    """2026-12-18 O7 karnesi: David köprüsü 0,03 (öz sorular kimlik cevabına kayıyor); David payı diğerlerinin ~3 katı"""
    import collections
    import random as _r
    from orion_core.kurgu_kopru import ek_is_rows
    c = collections.Counter()
    for s in range(30):
        c.update(r["kind"] for r in ek_is_rows(_r.Random(s)))
    # 2026-12-19 O8 karnesi: köprüde geride kalan David, Zoe, Lexi ×4; Mike ×3; diğerleri ×1
    for a in ("david", "zoe", "lexi"):
        assert c[f"kopru-is-{a}"] >= 2 * c["kopru-is-vera"]
    assert c["kopru-is-mike"] > c["kopru-is-vera"]
    assert {r["turns"][0][1].split("\"cmd\":\"")[1].split("\"")[0] for s in range(10) for r in ek_is_rows(_r.Random(s))
            if r["kind"] == "kopru-is-david"} == {"self.advise", "self.status"}


def test_ek_is_rows_lexi_both_directions_and_folded_typing_keeps_args():
    """O8 karnesi: Lexi Türkçeye çeviriyi de ister ("to": "tr"); Türkçe harfsiz yazım argümanı söyleyişten kopyalanan
    işlere uygulanmaz (metin argümanı söyleyişle aynı kalır)"""
    import json
    import random as _r
    from orion_core.kurgu_kopru import ek_is_rows
    rows = [r for s in range(40) for r in ek_is_rows(_r.Random(s))]
    tos = {json.loads(r["turns"][0][1].split("\n")[0].split(": ", 1)[1])["args"].get("to") for r in rows
           if r["kind"] == "kopru-is-lexi"}
    assert {"en", "tr"} <= tos
    for r in rows:
        args = json.loads(r["turns"][0][1].split("\n")[0].split(": ", 1)[1])["args"]
        for k in ("text", "query"):
            if k in args:
                assert args[k][1:] in r["turns"][0][0]  # (ilk harf büyüyebilir) yazım katlaması argümanı söyleyişten koparmaz
    assert any(r["turns"][0][0] == r["turns"][0][0].lower() and "ozet" in r["turns"][0][0] for r in rows)
