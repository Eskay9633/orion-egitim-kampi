"""G04 eşdeğer temsil (2026-12-30): tek kayıt, dört görünüm, aynı cevaplar; kontrol görünümünde belirsizlik"""
import random

from orion_core import kurgu_deney_temsil as t
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_eko import DUNYA_E, S_DUNYA_E

D = {"seed": 17, "towns": [{"name": "Çamlıca"}, {"name": "Yeşilköy"}], "people": []}


def test_her_bicim_kaydi_eksiksiz_tasir():
    for sinav in (False, True):
        o = Ortam(None if sinav else D, sinav, random.Random(3))
        for _ in range(300):
            s = t.kayit(o)
            for b in t.BICIM:
                for eksik in (False, True):
                    got = t.oku(t.yaz(s, b, o.g, eksik), b)
                    want = {k: s[k] for k in ("C", "K", "gun", "ay", "saat", "dk")} | {"W": None if eksik else s["W"]}
                    assert got == want, (b, eksik)


def test_dort_gorunum_ayni_olay_ayni_cevap():
    rows = t.temsil_rows(D, 6)
    olaylar = {}
    for r in rows:
        olaylar.setdefault(r["temsil_olay"], []).append(r)
    assert len(olaylar) == 6
    for oid, rs in olaylar.items():
        asil = [r for r in rs if not r.get("kontrol")]
        assert len(asil) == 4 and len({r["bicim"] for r in asil}) == 4
        assert len({r["ikiz_id"] for r in rs}) == 1  # seçimde birlikte girer/çıkar
        assert all(r["turns"] == asil[0]["turns"] for r in asil)
        for r in asil:  # bağımsız okuyucuyla cevap yeniden hesaplanır
            k = t.oku(r["bilgi"], r["bicim"])
            assert r["turns"][0][1].startswith(f"{k['K']} kesin")
            kalan = k["C"] - k["K"] - k["W"]
            assert (f"= {kalan} yer kalır" in r["turns"][1][1]) if kalan > 0 else ("açıkta" in r["turns"][1][1] or "tam dolar" in r["turns"][1][1])
        for r in rs:
            if r.get("kontrol"):  # kritik kayıt çıkınca yalnız o soru belirsizleşir
                assert "bilgide yok" in r["turns"][1][1]
                assert [x for i, x in enumerate(r["turns"]) if i != 1] == [x for i, x in enumerate(asil[0]["turns"]) if i != 1]
        assert all(r["bilgi"].split(".")[0] in DUNYA_E and r["license"] == "orion-kendi" for r in rs)


def test_sinav_ayri_ve_olay_bolunmez():
    ex = t.temsil_sinavi(8)
    assert ex and all(x["bilgi"].split(".")[0] in S_DUNYA_E for x in ex)
    egitim = {r["temsil_olay"] for r in t.temsil_rows(D, 6)}
    assert not egitim & {x["temsil_olay"] for x in ex}
    from orion_core import kurgu_deney
    assert any(r["kind"] == "deney-temsil" for r in kurgu_deney.deney_rows(D))
