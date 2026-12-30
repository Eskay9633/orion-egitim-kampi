import hashlib
import json
import random

import pytest

from orion_core import kurgu, kurgu_deney_bag as bag, kurgu_gercek
from orion_core.sinav_salonu import score


def test_sabit_zincir():
    old = bag.zincir3_sinavi(surum=1)
    assert hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest() == (
        "ec8bd8a635f960f4b8a6cd7230d8d2f15308b47083fcaa2b5037d2c6102a4698")
    items = bag.zincir3_sinavi()
    assert len({x["no"] for x in items}) == len(items) == 93
    assert sum(i["sirali"] for i in items) == 18
    for i, orig in zip(items, old):
        assert all(i[k] == orig[k] for k in orig if k != "beklenen")
        a = i["altin"]
        assert score(i, a) == 1
        if not i["sirali"]:
            continue
        evidence = i["beklenen"][-2]
        assert score(i, " ".join(i["beklenen"]).replace("kalıyor", "duruyor")) == 1
        for bad in ("Bu cevap yanlıştır: " + a, a.replace(evidence, ""), i["soru"] + a,
                    a + " Etki alışverişe ulaşmıyor.", a + " Etki alışverişe ulaşıyor.",
                    " ".join(reversed(i["beklenen"]))):
            assert score(i, bad) == 0
        if "doğrudan" in evidence:
            assert not score(i, a.replace(evidence, evidence.split(". ")[0] + "."))


def test_kapali_gecmis():
    def answer(b, turns, q):
        assert all(a == "kendi yanıtım" for _, a in turns)
        return "kendi yanıtım"
    results = bag.zincir3_kapali(answer, 3)
    assert results and all(x["olcum"] == "zincir3-v2-kapali" for x in results)


def test_iz(tmp_path, monkeypatch):
    def forbidden(*args):
        pytest.fail("dış kaynağa erişim")
    # 2026-12-30: dış kütüphane metni ve TÜİK/MGM oranları kodda da yok
    assert not hasattr(kurgu, "load_texts") and not hasattr(kurgu_gercek, "TUFE") and not hasattr(kurgu_gercek, "SICAK")
    monkeypatch.setattr(kurgu_gercek, "derlem_rows", forbidden)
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


def test_kural_citi():
    from orion_core import kurgu_deney_eko as e
    for seed in [1011, 1012]:
        o = bag.Ortam(None, False, random.Random(seed))
        for _ in range(10):
            for r in bag.zincir3_cift(o):
                assert tuple(r["deney"].split("/")[1:]) not in e.AYRIK
                assert "üretim/yük" in r["turns"][1][1]
                assert "arz/alım" in r["turns"][2][1]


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


def test_yarisma_tahtasi():
    from orion_core import kurgu_buyuk
    g = random.Random(33)
    seen = 0
    for _ in range(100):
        x = kurgu_buyuk.question({}, "kelime", g)
        if x and x[1].startswith("Tahtadaki kelime "):
            word = x[1].split()[2].rstrip(".")
            assert f"tahtada: {word}." in x[0]
            seen += 1
    assert seen


def test_yalniz_kendi_kapisi(tmp_path):
    """ETKİN DEVİR 0 (2026-12-30): hazırlamaya otomatik giren her dış yol reddedilir, izli simülasyon paketi geçer"""
    from orion_core import chat
    from orion_core.bpe import BPE
    tok = tmp_path / "tok.json"
    BPE.train(["Orion telefonda çalışır. Gün salı, pazar açık."] * 20, vocab_size=300).save(tok)
    sim = kurgu._row("Gün salı.", "Hangi gün?", "Salı.", "ilce-pazar")
    sim.update(uretim="orion-simulasyon-r7")
    sim["sim_iz"] = kurgu._iz(sim)
    paket = tmp_path / "paket.jsonl"
    paket.write_text(json.dumps(sim) + "\n")
    dis = tmp_path / "ceviri.jsonl"
    dis.write_text(json.dumps({"q": "Merhaba nasılsın?", "a": "İyiyim, teşekkür ederim.", "source": "oasst2",
                               "license": "apache-2.0", "training_allowed": True}) + "\n")
    kw = dict(max_chars=10**6, vocab=300, tokenizer=tok, yalniz_kendi=True)
    for bad in (dict(open_data=True), dict(open_data=False, mkqa_src="auto"), dict(open_data=False, corpus=["x"]),
                dict(open_data=False, tokenizer=None), dict(open_data=False, extra_dialogs=[str(dis)])):
        with pytest.raises(ValueError, match="yalnız kendi verimiz"):
            chat.prepare(tmp_path / "d", **{**kw, **bad})
    (tmp_path / "d2").mkdir()
    (tmp_path / "d2" / "raw.txt").write_text("Vikipedi kalıntısı\x00")  # önceki hazırlıktan kalan dış akış okunmaz
    st = chat.prepare(tmp_path / "d2", **{**kw, "open_data": False, "extra_dialogs": [str(paket)]})
    assert st["ceviri"]["sim_paket"] and set(st["ceviri"]["kaynaklar"]) <= {"kurgu-kasaba"}
    assert "mkqa" not in st and "derlem" not in st
    assert "Vikipedi kalıntısı" not in (tmp_path / "d2" / "raw.txt").read_text()
