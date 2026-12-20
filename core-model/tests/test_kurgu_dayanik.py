"""O8 karnesi düzeltmesi (2026-12-19): ağız/dağınık kopyalar, EK BOT anlık okuma, borsa önce oku"""
import json
import random
import re
from pathlib import Path

from orion_core import yeni_bakis
from orion_core.kurgu_borsa import NOTE, _ctx_q, _row, anlik_rows
from orion_core.kurgu_dayanik import AGIZ_ON, AGIZ_SON, agiz_row, dayanik_rows, daginik_row
from orion_core.kurgu_oku import _borsa

FX = json.loads((Path(__file__).parent / "fixtures_borsa.json").read_text(encoding="utf-8"))


def test_agiz_phrasings_are_not_exam_phrasings():
    """sınavın yeni bakış kalıpları eğitimde geçmez; ağızlar ondan ayrı yazıldı"""
    stems = {k.replace("{q}", "").strip(" ,;:").lower() for k in yeni_bakis.KALIPLAR}
    for f in AGIZ_ON + AGIZ_SON:
        assert f.replace("{q}", "").strip(" ,;:").lower() not in stems
        assert not any(s and s in f.lower() for s in stems)


def test_copies_keep_answer_and_are_kept_out_of_exam():
    r = {"bilgi": "Fırın 07:00'de açılır, ekmek 12 TL.", "q": "Ekmek kaç lira?", "a": "Ekmek 12 TL.",
         "kind": "hesap-fiyat", "source": "kurgu-kasaba", "license": "orion-kendi", "training_allowed": True}
    a = agiz_row(r)
    assert a["kind"] == "hesap-fiyat-dayan" and a["turns"][0][1] == "Ekmek 12 TL." and a["turns"][0][0] != r["q"]
    d = daginik_row(r, ["Kütüphane cumartesi kapalıdır.", "Otobüs 12 dakikada bir geçer."])
    assert d["turns"][0][1] == "Ekmek 12 TL." and "Kütüphane" in d["bilgi"]  # 12'li cümle seçilmez
    assert all(x["training_allowed"] is True for x in (a, d))


def test_dayanik_rows_only_add_copies_and_skip_bridge_and_read_rows():
    rows = []
    for i in range(300):
        rows.append({"bilgi": f"Satır {i}: depo {i % 7} ton, kuyu {i % 5} metre, yol açık durumda.", "q": "Depoda kaç ton var?",
                     "a": f"{i % 7} ton.", "kind": ["buyume-david-su", "evren-kul-devam", "hesap-sepet", "kopru-is-zoe"][i % 4],
                     "training_allowed": True})
    out = dayanik_rows(rows)
    assert out and all(r["kind"].endswith("-dayan") for r in out)
    assert not any(r["kind"].startswith("kopru") for r in out)
    assert any(r["kind"].startswith("buyume-david") for r in out)  # zayıf ajan (David) ağız kopyası alır


def test_anlik_rows_answer_from_latest_reading_and_never_invent_numbers():
    rows = anlik_rows({"borsa": FX, "name": "t"}, random.Random(1), n=20)
    assert rows and all(r["kind"] == "borsa-anlik-oku" for r in rows)
    for r in rows:
        assert "sürekli değişir" in r["a"] and r["a"].endswith(NOTE)
        nums = set(re.findall(r"\d+\.\d+", r["a"]))
        assert nums <= set(re.findall(r"\d+\.\d+", r["bilgi"]))  # cevaptaki her ondalık sayı okumada var
        if "Okuma saati" in r["bilgi"]:
            assert "taze okuma" in r["a"] and "uydurmam" in r["a"]
        else:
            last = r["bilgi"].split("okuması: ")[-1]
            assert "Son okuma" in r["a"] and "artık geçerli değil" in r["a"]
            assert set(re.findall(r"\d+\.\d+", r["a"])) <= set(re.findall(r"\d+\.\d+", last))


def test_borsa_read_turn_copies_numbers_verbatim():
    n = 0
    for it in FX:
        for q in it.get("questions", []):
            if q["topic"] not in ("supurme", "formasyon", "defter", "hacim"):
                continue
            c, qq, a = _ctx_q(q)
            if not c:
                continue
            x = _borsa(_row(c, qq, a, f"borsa-{q['topic']}"), random.Random(0))
            assert x and x["kind"] == "borsa-oku"
            read = x["turns"][0][1]
            # 1. turdaki her okuma sayısı Bilgi'de aynen geçer (hesap sonuçları hariç: gövde, boy, oran)
            src = read.split(" Gövde")[0]
            assert set(re.findall(r"\d+\.\d+", src)) <= set(re.findall(r"\d+\.\d+", c))
            assert x["turns"][1] == [qq, a]
            n += 1
    assert n >= 4


def test_select_gives_dayan_copies_a_small_share():
    """O9 öncesi uzun koşu: kopya türü aslıyla eşit sayılınca dolu ailenin yarısını aldı; pay ~%20 olmalı"""
    from orion_core.kurgu import FAMILY_SHARE, select
    fam = next(f for f, s in FAMILY_SHARE.items() if s <= 0.05)
    rows = [{"kind": f"{fam}-x", "q": f"s{i}", "a": "c"} for i in range(4000)]
    rows += [{"kind": f"{fam}-x-dayan", "q": f"d{i}", "a": "c"} for i in range(4000)]
    rows += [{"kind": f"zz{j}-y", "q": f"z{j}-{i}", "a": "c"} for j in range(40) for i in range(400)]
    kept, per, _ = select(rows, 10000, random.Random(3))
    asil, kopya = per[f"{fam}-x"], per[f"{fam}-x-dayan"]
    assert asil > 0 and kopya / (asil + kopya) <= 0.25
