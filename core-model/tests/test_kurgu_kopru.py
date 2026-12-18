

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


def test_ek_is_rows_give_david_more_share():
    """2026-12-18 O7 karnesi: David köprüsü 0,03 (öz sorular kimlik cevabına kayıyor); David payı diğerlerinin ~3 katı"""
    import collections
    import random as _r
    from orion_core.kurgu_kopru import ek_is_rows
    c = collections.Counter()
    for s in range(30):
        c.update(r["kind"] for r in ek_is_rows(_r.Random(s)))
    assert c["kopru-is-david"] >= 2 * c["kopru-is-zoe"] and c["kopru-is-mike"] > c["kopru-is-zoe"]
    assert {r["turns"][0][1].split("\"cmd\":\"")[1].split("\"")[0] for s in range(10) for r in ek_is_rows(_r.Random(s))
            if r["kind"] == "kopru-is-david"} == {"self.advise", "self.status"}
