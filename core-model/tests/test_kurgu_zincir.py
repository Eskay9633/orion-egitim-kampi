import json
import random
from collections import Counter

from orion_core import cesitlilik, chat, dialogs, kurgu


def test_filtre_ve_pencere(tmp_path):
    pair = ["Pazar hangi gün kuruluyor?", "Salı günü."]
    base = dict(source="kurgu-kasaba", training_allowed=True, license="orion-kendi", kind="ilce-pazar")
    rows = [dict(base, turns=ts) for ts in ([pair, ["?", ""], pair], [pair]*120, [pair, pair])]
    path = tmp_path / "x.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    levels = []
    texts, stats = chat.extra_dialogues(str(path), tmp_path, levels)
    assert len(texts) == len(levels) == 1 and texts[0].count("Orion:") == 2
    assert stats["zincir"]["filtre_2"] == stats["zincir"]["pencere"] == 1
    assert stats["zincir"]["kayip_tur"] == 123
    assert stats["tur_kayip_orani"] == round(123/125, 6)
    bpe = dialogs.sohbet_bpe()
    assert dialogs.zincir(dict(rows[-1], bilgi="a"*400), bpe, Counter())[1] == "eksik_bilgi"


def test_ara_tur_ve_celiski():
    rows = [dict(kind="x", bilgi=b, turns=[["Ne oldu?", b], ["Peki?", "Olmaz."],
                                          ["Kaç kez?", "Tam 3 kez."]]) for b in ("Yağmur", "Güneş")]
    out = cesitlilik.baglam(rows, 2, 2)
    assert out["sabit_metin_incele"] and not out["ezber_suphesi"]
    assert out["ayni_soru_farkli_yanit"] == 1
    assert cesitlilik.report(rows)["x"]["n"] == 6
    rows.append(dict(rows[0], turns=[["Ne oldu?", "Kar"]]))
    assert cesitlilik.baglam(rows)["ayni_girdi_farkli_ifade"] == 1
    for i, r in enumerate(rows[:2]):
        r["bilgi"] = str(i)
    assert any("| 3 |" in k for k in cesitlilik.baglam(rows[:2], 2, 2)["ezber_suphesi"])


def test_ikiz_yarim_kalmaz():
    rows = [dict(kind="dunya-dal", q="Sonuç nedir?", a=str(i), ikiz_id=str(i//2)) for i in range(13)]
    a = kurgu.select(rows, 150, random.Random(7))[0]
    assert a == kurgu.select(rows, 150, random.Random(7))[0]
    assert len(a) == 6 and set(Counter(r["ikiz_id"] for r in a).values()) == {2}


def test_nadir_zincir():
    rows = [dict(kind="x", q=f"Fiyat {i} mi?", a="Evet.") for i in range(100)]
    rare = dict(kind="x", turns=[["Pazar açık mı?", "Hayır."], ["Neden?", "Yol kapalı."]])
    assert rare in kurgu.select(rows + [rare], 20, random.Random(9))[0]


def test_pazar_altini_bagimsiz():
    from pathlib import Path
    from orion_core.kurgu_ilce import pazar_rows
    d = json.loads((Path(__file__).parent / "data/ilce-ornek.json").read_text())
    markets = {r["day"]: r for r in d["log"] if r["type"] == "pazar"}
    rows = [r for r in pazar_rows(d, random.Random(7)) if r["kind"] == "ilce-pazar"]
    assert rows
    for r in rows:
        day = int(r["olaylar"][0].split(":")[-1])
        prices = markets[day]["prices"]
        ordered = sorted(prices, key=lambda x: x["price"])
        value = ordered[0]["price"]
        names = " ve ".join(x["town"] for x in ordered if x["price"] == value)
        assert r["a"] == f"{names}: {value} TL."


def test_gercek_pencere_siniri():
    bpe = dialogs.sohbet_bpe()
    pair = ["Pazar hangi gün kuruluyor?", "Salı günü."]
    ts = [pair]
    while dialogs.zincir({"turns": ts}, bpe, Counter())[0]:
        ts.append(pair)
    assert dialogs.zincir({"turns": ts}, bpe, Counter())[2] > 1024
    assert dialogs.zincir({"turns": ts[:-1]}, bpe, Counter())[2] <= 1024


def test_ayni_karar_farkli_ifade():
    rows = [dict(kind="x", bilgi=b, q="Yol açık mı?", a=a) for b, a in
            [("Kar", "Hayır, kapalı."), ("Sel", "Hayır. Geçiş yok.")]]
    result = cesitlilik.baglam(rows, 2, 2)
    assert result["sabit_karar_incele"] and not result["sabit_metin_incele"]
    assert not result["ezber_suphesi"]


def test_diger_kaynak_eski_davranis(tmp_path, monkeypatch):
    # Etiketler ve metinler yapay. Hiçbir ağ kaynağı kullanılmaz.
    from orion_core.knowledge_line import knowledge_line
    pair = ["Pazar hangi gün kuruluyor?", "Salı günü."]
    base = dict(training_allowed=True, license="mit", source="yerel-deneme", kind="ilce-pazar")
    bilgi = "Pazar açık. " * 50
    rows = [dict(base, turns=[pair, ["?", ""], pair], bilgi=bilgi),
            dict(base, turns=[pair]*120), dict(base, turns=[["?", ""], pair]),
            dict(base, turns=[pair], training_allowed=False), dict(base, turns=[pair], license="yasak")]
    path = tmp_path / "kurgu-kasaba.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(dialogs, "sohbet_bpe", lambda: (_ for _ in ()).throw(AssertionError()))
    levels = []
    texts, st = chat.extra_dialogues(str(path), tmp_path, levels)
    expected = dialogs.format_dialog(*pair)
    assert texts == [knowledge_line(bilgi) + "\n" + expected, "\n".join([expected]*120)]
    assert levels == [chat.zorluk(r) for r in rows[:2]]
    assert st == {"ceviri_cift": 2, "kaynaklar": {"yerel-deneme": 2}, "dosya": str(path), "sim_paket": False,
                  "atilan": {"suzgec_ya_da_sinav": 1, "egitim_izni_yok": 1, "lisans": 1}}


def test_kurgu_etiketi_tek_basina_yetmez(tmp_path):
    r = dict(source="kurgu-kasaba", license="orion-kendi", training_allowed=True,
             kind="ilce-pazar", q="Pazar hangi gün kuruluyor?", a="Salı günü.")
    rows = [r, dict(r, license="mit"), dict(r, kind=""), dict(r, model_generated=True),
            dict(r, training_allowed=False), dict(r, ai_generated=True)]
    path = tmp_path / "x.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in rows))
    texts, st = chat.extra_dialogues(str(path), tmp_path)
    assert len(texts) == 1 and st["atilan"] == {"kurgu_kaynak_veya_izin": 4, "egitim_izni_yok": 1}
    assert kurgu._hazir(rows + [dict(r, source="deneme")], dialogs.sohbet_bpe())[0] == [r]


def test_nadir_tur_avansi_sinir_ve_ikiz():
    rows = [dict(kind=f"x-{i}", q=f"Soru {j}?", a="Evet.") for i in range(20) for j in range(12)]
    rare = [dict(kind=f"x-{i}-dayan", q="Başka soru?", a="Hayır.") for i in range(10)]
    pair = [dict(kind="x-cift", q=f"Hangi gün {i}?", a="Salı.", ikiz_id="a") for i in range(2)]
    half = [dict(pair[0], ikiz_id="yarim", kind="x-eksik")]
    kept, per, _ = kurgu.select(rows + rare + pair + half, 100, random.Random(7))
    assert len(kept) == 100 and all(r in kept for r in rare + pair) and not per["x-eksik"]


def test_prepare_karisik_kaynak(tmp_path, monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(chat, "persona_dialogues", lambda *args, **kw: [])
    pair = ["Pazar hangi gün kuruluyor?", "Salı günü."]
    paths = []
    for source in ["yerel-deneme", "kurgu-kasaba", "yerel-deneme-2"]:
        path = tmp_path / source
        paths.append(str(path))
        base = dict(source=source, training_allowed=True, license="orion-kendi", kind="ilce-pazar")
        path.write_text("".join(json.dumps(dict(base, turns=ts)) + "\n"
                                for ts in [[pair], [pair, ["?", ""], pair]]))
    data = tmp_path / "data"
    st = chat.prepare(data, 10000, vocab=8192, texts=["Pazar salı günü kuruluyor."]*10,
                      open_data=False, extra_dialogs=paths,
                      tokenizer=Path(__file__).resolve().parents[2] / "shared/core-model/sohbet-tokenizer.json")
    assert st["ceviri"]["kaynaklar"] == {"yerel-deneme": 2, "kurgu-kasaba": 1, "yerel-deneme-2": 2}
    assert st["ceviri"]["zincir"]["satir"] == 2
    assert st["dialog_tokens"] == 5 * (2 + len(dialogs.sohbet_bpe().encode(dialogs.format_dialog(*pair))))
