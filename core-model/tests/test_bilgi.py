"""Bilgi/anlama verisi: gerçek → Türkçe soru-cevap, ekler doğru, sınav sızmaz, biçim chat.extra_dialogues ile uyumlu."""
import gzip
import json
import random

from orion_core import bilgi, chat, dialogs


def test_suffixes():
    assert bilgi.gen("Fransa") == "Fransa'nın" and bilgi.gen("Mısır") == "Mısır'ın" and bilgi.gen("Peru") == "Peru'nun"
    assert bilgi.gen("Türkiye") == "Türkiye'nin" and bilgi.gen("Japonya") == "Japonya'nın"
    assert bilgi.loc("Asya") == "Asya'da" and bilgi.loc("Avrupa") == "Avrupa'da"


def test_country_facts_and_no_exam_leak():
    rows = bilgi.country_dialogs([
        {"cL": "Japonya", "capL": "Tokyo", "contL": "Asya", "curL": "Japon yeni"},
        {"cL": "Türkiye", "capL": "Ankara", "contL": "Asya"},
    ], random.Random(1))
    qs = [r["q"] for r in rows]
    assert "Japonya'nın başkenti neresi?" in qs and "Tokyo hangi ülkenin başkenti?" in qs
    assert any(r["a"] == "Japonya, Asya'da yer alır." for r in rows)
    assert all(not dialogs.is_exam_question(q) and not dialogs.near_exam(q) for q in qs), "sınav sorusu sızdı"
    assert all(r["license"] == "cc0-1.0" and r["training_allowed"] for r in rows)


def test_provinces_elements_reading():
    p = bilgi.province_dialogs([{"pL": "Mersin ili", "plate": "33"}])
    assert ("Mersin'in plaka kodu kaç?", "Mersin ilinin plaka numarası 33.") in [(r["q"], r["a"]) for r in p]
    e = bilgi.element_dialogs([{"eL": "demir", "sym": "Fe", "num": "26"}])
    assert any(r["a"] == "demir elementinin atom numarası 26." for r in e)
    x = bilgi.xquad_dialogs([{"context": "İstanbul büyük bir şehirdir. Boğaziçi Köprüsü 1973'te açıldı. Köprü uzundur.",
                              "question": "Boğaziçi Köprüsü ne zaman açıldı?", "answers": {"text": ["1973"]}}])
    assert x and "1973'te açıldı" in x[0]["q"] and x[0]["a"] == "Metne göre cevap: 1973."
    b = bilgi.belebele_dialogs([{"flores_passage": "Ali sabah erkenden okula gitti.", "question": "Ali nereye gitti?",
                                 "mc_answer1": "Eve", "mc_answer2": "Okula", "mc_answer3": "Pazara", "mc_answer4": "Parka",
                                 "correct_answer_num": "2"}])
    assert b and b[0]["a"] == "Doğru cevap B: Okula."


def test_rows_pass_extra_dialogues_loader(tmp_path):
    rows = bilgi.country_dialogs([{"cL": "Japonya", "capL": "Tokyo", "contL": "Asya", "curL": "Japon yeni"}], random.Random(1))
    rows += bilgi.province_dialogs([{"pL": "Mersin ili", "plate": "33"}])
    f = tmp_path / "bilgi.jsonl.gz"
    with gzip.open(f, "wt", encoding="utf-8") as g:
        for r in rows:
            g.write(json.dumps(r, ensure_ascii=False) + "\n")
    texts, st = chat.extra_dialogues(str(f), tmp_path / "c")
    assert len(texts) == len(rows) and not st["atilan"], st


def test_xcopa_dialogs():
    from orion_core import bilgi
    rows = [{"premise": "Adam musluğu açtı.", "choice1": "Tuvalet su ile dolu.", "choice2": "Musluktan su aktı.",
             "question": "effect", "label": 1},
            {"premise": "Bozuk", "choice1": "a", "choice2": "b", "question": "x", "label": 0}]
    out = bilgi.xcopa_dialogs(rows)
    assert len(out) == 1 and out[0]["a"] == "Daha olası sonucu: Musluktan su aktı."
    assert "sonucu hangisi" in out[0]["q"] and out[0]["license"] in __import__("orion_core.chat", fromlist=["x"]).EXTRA_LICENSES


# ------------------------------------------------------------------ 2026-11-28: veri açığı
def test_new_wikidata_families():
    assert bilgi._acc("Tutunamayanlar") == "Tutunamayanlar'ı" and bilgi._acc("Kuyucaklı Yusuf") == "Kuyucaklı Yusuf'u"
    lang = bilgi.language_dialogs([{"cL": "Japonya", "lL": "Japonca"}, {"cL": "İsviçre", "lL": "Almanca"}, {"cL": "İsviçre", "lL": "Fransızca"}])
    assert any(r["a"] == "Japonya'nın resmî dili Japonca." for r in lang) and any("resmî dilleri: Almanca, Fransızca" in r["a"] for r in lang)
    nb = bilgi.neighbor_dialogs([{"cL": "Türkiye", "nL": "Yunanistan"}, {"cL": "Türkiye", "nL": "Gürcistan"}])
    assert any("Gürcistan, Yunanistan" in r["a"] for r in nb)
    bk = bilgi.book_dialogs([{"bL": "Tutunamayanlar", "aL": "Oğuz Atay"}])
    assert any(r["q"] == "Tutunamayanlar'ı kim yazdı?" and "Oğuz Atay" in r["a"] for r in bk)
    fl = bilgi.film_dialogs([{"fL": "Eşkıya", "dL": "Yavuz Turgul", "y": "1996"}])
    assert any("1996" in r["a"] for r in fl) and any("Yavuz Turgul" in r["a"] for r in fl)
    cl = bilgi.club_dialogs([{"kL": "Göztepe", "sL": "İzmir", "y": "1925"}])
    assert any(r["a"] == "Göztepe 1925 yılında kuruldu." for r in cl)
    un = bilgi.university_dialogs([{"uL": "Ege Üniversitesi", "sL": "İzmir ili"}])
    assert un[0]["a"] == "Ege Üniversitesi İzmir'de bulunur."
    for r in lang + nb + bk + fl + cl + un:
        assert r["license"] == "cc0-1.0" and r["training_allowed"] is True


def test_wiki_reading_only_when_answer_in_text():
    ext = {"https://tr.wikipedia.org/wiki/E%C5%9Fk%C4%B1ya": "Eşkıya, 1996 yapımı, Yavuz Turgul'un yönettiği bir Türk filmidir. Şener Şen oynar.",
           "https://tr.wikipedia.org/wiki/Bos": None}
    facts = bilgi.wiki_facts([], [{"fL": "Eşkıya", "dL": "Yavuz Turgul", "y": "1996", "art": "https://tr.wikipedia.org/wiki/E%C5%9Fk%C4%B1ya"},
                                  {"fL": "Boş", "dL": "Kimse", "y": "2000", "art": "https://tr.wikipedia.org/wiki/Bos"}], [], [], [])
    items = bilgi.wiki_context_items(facts, fetch=lambda a: ext.get(a), pause=0)
    assert {q for _, q, _, _ in items} == {"Eşkıya filminin yönetmeni kim?", "Eşkıya filmi hangi yıl çıktı?"}
    assert all("Eşkıya" in c for c, _, _, _ in items)
    # Diyaloğa dönüşür (2026-11-28 ilk üretimde 0 çıkmıştı: tam cümle cevap metinde aranıyordu)
    rows = bilgi.wiki_dialogs(items, random.Random(3), neg_frac=0)
    assert len(rows) == 2 and all(r["source"] == "vikipedi-okuma" and "Eşkıya" in r["bilgi"] for r in rows)
    assert {r["a"] for r in rows} == {"Eşkıya filminin yönetmeni Yavuz Turgul.", "Eşkıya filmi 1996 yılında gösterime girdi."}


def test_squad_license_gate_and_negatives():
    assert bilgi.hf_license("x", getter=lambda u: b'{"cardData":{"license":"cc-by-sa-4.0"}}') == "cc-by-sa-4.0"
    assert bilgi.hf_license("x", getter=lambda u: b'{"cardData":{}}') is None
    assert bilgi.hf_license("x", getter=lambda u: (_ for _ in ()).throw(OSError())) is None
    items = [{"context": "Ankara, Türkiye'nin başkentidir. Şehir İç Anadolu'dadır.", "question": "Türkiye'nin başkenti hangi şehirdir ki?",
              "answers": {"text": ["Ankara"]}},
             {"context": "Kediler evcil hayvanlardır.", "question": "Kedilerin kaç bacağı var acaba?", "answers": {"text": []}}]
    rows = bilgi.squad_context_dialogs(items, random.Random(1), "cc-by-sa-4.0")
    pos = [r for r in rows if r["source"] == "squad-tr"]
    neg = [r for r in rows if r["source"] == "squad-tr-yok"]
    assert pos and pos[0]["a"] == "Ankara." and "Ankara" in pos[0]["bilgi"]
    assert neg and "araştır" in neg[0]["a"]
    assert all(r["license"] == "cc-by-sa-4.0" for r in rows)


def test_live_info_never_invents(tmp_path):
    rows = bilgi.live_info_dialogs(random.Random(2), n_ctx=50)
    plain = [r for r in rows if "bilgi" not in r]
    assert plain and all(any(w in r["a"] for w in ("bakayım", "kontrol edeyim", "araştırayım", "bakıp")) for r in plain)
    assert all(not any(ch.isdigit() for ch in r["a"]) for r in plain)  # bilgi yokken sayı söylenmez
    ctx = [r for r in rows if "bilgi" in r]
    assert all(r["a"].startswith("Bulduğum bilgiye göre") for r in ctx)
    # Ek diyalog yükleyicisinden geçer (lisans orion-kendi, training_allowed)
    f = tmp_path / "g.jsonl.gz"
    with gzip.open(f, "wt", encoding="utf-8") as g:
        for r in rows:
            g.write(json.dumps(r, ensure_ascii=False) + "\n")
    texts, st = chat.extra_dialogues(str(f), tmp_path / "c")
    assert len(texts) >= len(rows) * 0.9, st


def test_people_basic_unsure_capability():
    ppl = bilgi.people_dialogs([{"pL": "Oğuz Atay", "y": "1934", "bL": "İnebolu", "d": "Türk yazar"}], random.Random(1))
    assert any(r["a"] == "Oğuz Atay 1934 yılında doğdu." for r in ppl) and any(r["a"] == "Oğuz Atay İnebolu'da doğdu." for r in ppl)
    basic = bilgi.basic_fact_dialogs()
    assert len(basic) > 150 and any(r["a"].startswith("Bir yılda 12 ay") for r in basic)
    assert not any(dialogs.is_exam_question(r["q"]) for r in basic)  # sınav soruları birebir girmez
    uns = bilgi.unsure_dialogs(random.Random(2), n_noise=50)
    assert all(not any(c.isdigit() for c in r["a"]) for r in uns)  # geleceğe sayı uydurulmaz
    cap = bilgi.capability_dialogs()
    assert cap and all("hatırlat" in r["a"].lower() or "çevir" in r["a"].lower() or "internet" in r["a"].lower() or "adres" in r["a"].lower() or "kripto" in r["a"].lower() for r in cap)
    ext = bilgi.wiki_extracts_batch  # ağ gerektirir; burada yalnız var olduğu denetlenir
    assert callable(ext)


def test_wiki_extracts_batch_imports_ok(monkeypatch):
    # 2026-11-29: işlev içindeki geç "import urllib.error" UnboundLocalError veriyordu (ajan verisi 0)
    import json as _json
    import urllib.request as _ur
    from orion_core import bilgi as _b

    class _R:
        def read(self):
            return _json.dumps({"query": {"pages": {"1": {"title": "Kedi", "extract": "Kedi bir hayvandır."}}}}).encode()

    monkeypatch.setattr(_ur, "urlopen", lambda *a, **k: _R())
    out = _b.wiki_extracts_batch(["https://tr.wikipedia.org/wiki/Kedi"], pause=0)
    assert out["https://tr.wikipedia.org/wiki/Kedi"] == "Kedi bir hayvandır."
