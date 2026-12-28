import json, random
import pytest
from orion_core import kurgu, kurgu_gercek


def test_iz(tmp_path, monkeypatch):
    def forbidden(*args):
        pytest.fail("dış kaynağa erişim")
    for module, fn in [(kurgu, "load_texts"), (kurgu_gercek, "derlem_rows"), (kurgu_gercek, "oran_rows")]:
        monkeypatch.setattr(module, fn, forbidden)
    src = tmp_path / "empty"
    src.touch()
    monkeypatch.setenv("ORION_DERLEM_SORU", "1")
    kurgu.build(src, None, texts_path=tmp_path/"ignored")
    d = dict(ilce="Ova", seed=1011, log=[
        dict(type="pazar", item="elma", unit="kg", day=3,
             prices=[dict(town="Ada", price=11), dict(town="Koy", price=14)]),
        dict(type="hava", day=1, towns=[dict(town="Ada", amount=0), dict(town="Koy", amount=2)])])
    r, rain = kurgu._ilce_metinleri(d)
    assert "9 lira" in r["a"] and "1/2" in rain["a"]
    r["uretim"] = "orion-simulasyon-r7"
    r["sim_iz"] = kurgu._iz(r)
    kurgu._dogrula(r)
    for tag in ("kurgu-kutuphane", "orion-derlemi", "massive", "clinc"):
        f = dict(r, source=tag)
        f["sim_iz"] = kurgu._iz(f)
        with pytest.raises(ValueError):
            kurgu._dogrula(f)
    for bad in [dict(r, bilgi="değişti"), dict(r, sim_iz=""), dict(r, kind="oran-enflasyon-dayan")]:
        file = tmp_path / "pool"
        file.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            kurgu.build(src, tmp_path/"out", rows_in=[file])


def test_katalog_yarisma_ve_dayan_oncesi(tmp_path, monkeypatch):
    src = tmp_path / "town"
    quiz = {"scores": [{"who": "Ada", "dogru": 2, "pas": 1}],
            "questions": [{"card": {"cat": key, "fact": "HARICI", "q": "HARICI"}}
                          for key in ("edebiyat", "tuzak")]}
    src.write_text(json.dumps(dict(seed=1011, town="Ova", scenes=[], yarisma=dict(log=[quiz]),
                                   school=["HARICI"], library=["HARICI"])))
    def check(town, rng, texts):
        assert not texts and "HARICI" not in str(town)
        return []
    monkeypatch.setattr(kurgu, "town_rows", check)
    assert not kurgu.generate(src, random.Random(0), {"kitap": "HARICI"})


def test_kaynak_dayan():
    for kind in ("oran-kira-dayan", "ders-ozet-dayan", "clinc-dayan", "massive-dayan"):
        r = kurgu._row("Sınama", "Bu nedir?", "Bir sınama.", kind)
        r.update(uretim="orion-simulasyon-r7")
        r["sim_iz"] = kurgu._iz(r)
        with pytest.raises(ValueError):
            kurgu._dogrula(r)


def test_hazirlamada_karisik_dosya(tmp_path):
    from orion_core import chat
    r = kurgu._row("Gün salı.", "Hangi gün?", "Salı.", "ilce-pazar")
    r["uretim"] = "orion-simulasyon-r7"
    r["sim_iz"] = kurgu._iz(r)
    foreign = kurgu._row("Gün salı.", "Hangi gün?", "Salı.", "ilce-pazar")
    foreign["source"] = "orion-derlemi"
    path = tmp_path/"mixed"
    for records in [[r, foreign], [foreign, r], [dict(r, a="Pazar.")]]:
        path.write_text("".join(json.dumps(x)+"\n" for x in records))
        with pytest.raises(ValueError):
            chat.extra_dialogues(str(path), tmp_path)


def test_nedensel_yol_fiyat_degil():
    def trace(k, p):
        return dict(deney="zincir/kota", turns=[["q","a"],
            ["q", f"Okul açık; Gün: üretim/yük (kW) 1: {k}/100."],
            ["q", f"Kesinti yok. Ertesi gün. Gün: arz/alım (kg) 1: 20/2. Toplam {p} lira."]])
    assert kurgu._zincir_yolu(trace(101, 10)) == kurgu._zincir_yolu(trace(120, 12))
    assert kurgu._zincir_yolu(trace(90, 10)) != kurgu._zincir_yolu(trace(120, 10))
