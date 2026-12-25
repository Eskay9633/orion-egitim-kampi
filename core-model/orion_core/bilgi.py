"""Bilgi ve anlama verisi (2026-11-14, sahibin önceliği: "beyni geliştirmek için veri setleri lazım").

Sohbet beyninin zayıf yerleri: bilgi ("Türkiye'nin başkenti" → "Tokyo"), metni anlama ve mantık. Bu üretici GitHub'ın
makinesinde çalışır (bilgi.yml), çıktıyı "diyalog-bilgi" Release'ine koyar; Kaggle oturumu ek diyalog olarak indirir.
Kaynaklar (lisans veri kartından; DOĞRULANMADI, çalışma anında yeniden denetlenmez):
  - Wikidata (CC0-1.0): ülke → başkent / kıta / para birimi; Türkiye illeri → plaka; kimyasal elementler → sembol, numara.
    Gerçekler sabit kalıplarla Türkçe soru-cevaba çevrilir (çok soru biçimi × birkaç cevap biçimi; ters sorular da).
  - XQuAD tr (google/xquad, CC BY-SA 4.0): okuduğunu anlama; bağlamın cevabı içeren cümlesi + soru → cevap.
  - Belebele tur_Latn (facebook/belebele, CC BY-SA 4.0): okuduğunu anlama, dört şıklı.
Sınav soruları ve yakın biçimleri (dialogs.QA_TESTS, near_exam, bilişsel sınav) hiç üretilmez: sınav ezberlenmesin.
Satır biçimi chat.extra_dialogues ile aynı: {"q","a","source","license","training_allowed":true}.
"""
from __future__ import annotations

import gzip
import json
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "orion-egitim/1.0 (open-source training data builder)", "Accept": "application/sparql-results+json"}
SPARQL = "https://query.wikidata.org/sparql"

# ------------------------------------------------------------------ Wikidata sorguları (etiketler Türkçe)
Q_COUNTRY = """SELECT ?cL ?capL ?contL ?curL WHERE {
 ?c wdt:P31 wd:Q6256 . FILTER NOT EXISTS { ?c wdt:P576 ?end }
 ?c rdfs:label ?cL FILTER(lang(?cL)='tr')
 OPTIONAL { ?c wdt:P36 ?cap . ?cap rdfs:label ?capL FILTER(lang(?capL)='tr') }
 OPTIONAL { ?c wdt:P30 ?cont . ?cont rdfs:label ?contL FILTER(lang(?contL)='tr') }
 OPTIONAL { ?c wdt:P38 ?cur . ?cur rdfs:label ?curL FILTER(lang(?curL)='tr') } }"""
Q_PROVINCE = """SELECT ?pL ?plate WHERE { ?p wdt:P31 wd:Q48336 ; wdt:P395 ?plate .
 ?p rdfs:label ?pL FILTER(lang(?pL)='tr') }"""
Q_ELEMENT = """SELECT ?eL ?sym ?num WHERE { ?e wdt:P31 wd:Q11344 ; wdt:P246 ?sym ; wdt:P1086 ?num .
 ?e rdfs:label ?eL FILTER(lang(?eL)='tr') }"""

# 2026-11-28 (sahibin isteği: "veri açığımız kapansın", ilgi alanları: spor, film, bilim, teknoloji, ekonomi):
# daha çok gerçek. ?art: Türkçe Vikipedi maddesi (okuyarak cevaplama için özet indirilir).
_ART = "OPTIONAL { ?art schema:about ?x ; schema:isPartOf <https://tr.wikipedia.org/> }"
Q_LANG = """SELECT ?cL ?lL WHERE { ?c wdt:P31 wd:Q6256 ; wdt:P37 ?l . FILTER NOT EXISTS { ?c wdt:P576 ?end }
 ?c rdfs:label ?cL FILTER(lang(?cL)='tr') ?l rdfs:label ?lL FILTER(lang(?lL)='tr') }"""
Q_NEIGHBOR = """SELECT ?cL ?nL WHERE { ?c wdt:P31 wd:Q6256 ; wdt:P47 ?n . ?n wdt:P31 wd:Q6256 .
 FILTER NOT EXISTS { ?c wdt:P576 ?e1 } FILTER NOT EXISTS { ?n wdt:P576 ?e2 }
 ?c rdfs:label ?cL FILTER(lang(?cL)='tr') ?n rdfs:label ?nL FILTER(lang(?nL)='tr') }"""
Q_BOOK = """SELECT DISTINCT ?x ?bL ?aL ?art WHERE { VALUES ?t { wd:Q7725634 wd:Q8261 wd:Q571 } ?x wdt:P31 ?t ; wdt:P407 wd:Q256 ; wdt:P50 ?a .
 ?x rdfs:label ?bL FILTER(lang(?bL)='tr') ?a rdfs:label ?aL FILTER(lang(?aL)='tr') """ + _ART + """ } LIMIT 3000"""
Q_FILM = """SELECT DISTINCT ?x ?fL ?dL ?y ?art WHERE { ?x wdt:P31 wd:Q11424 ; wdt:P495 wd:Q43 ; wdt:P57 ?d .
 OPTIONAL { ?x wdt:P577 ?date BIND(YEAR(?date) AS ?y) }
 ?x rdfs:label ?fL FILTER(lang(?fL)='tr') ?d rdfs:label ?dL FILTER(lang(?dL)='tr') """ + _ART + """ } LIMIT 4000"""
Q_CLUB = """SELECT DISTINCT ?x ?kL ?sL ?y ?art WHERE { ?x wdt:P31 wd:Q476028 ; wdt:P17 wd:Q43 .
 OPTIONAL { ?x wdt:P159 ?s . ?s rdfs:label ?sL FILTER(lang(?sL)='tr') }
 OPTIONAL { ?x wdt:P571 ?d BIND(YEAR(?d) AS ?y) }
 ?x rdfs:label ?kL FILTER(lang(?kL)='tr') """ + _ART + """ } LIMIT 2000"""
Q_UNI = """SELECT DISTINCT ?x ?uL ?sL ?art WHERE { VALUES ?t { wd:Q3918 wd:Q875538 wd:Q23002054 wd:Q902104 } ?x wdt:P31 ?t ; wdt:P17 wd:Q43 ; wdt:P131 ?s .
 ?s wdt:P31 wd:Q48336 . ?x rdfs:label ?uL FILTER(lang(?uL)='tr') ?s rdfs:label ?sL FILTER(lang(?sL)='tr') """ + _ART + """ } LIMIT 1500"""
# 2026-11-29: kişiler (Türk vatandaşı, Türkçe Vikipedi maddesi olan): doğum yılı, yeri, kısa tanım (Wikidata açıklaması, CC0)
Q_PEOPLE = """SELECT DISTINCT ?x ?pL ?y ?bL ?d ?art WHERE { ?x wdt:P31 wd:Q5 ; wdt:P27 wd:Q43 ; wdt:P569 ?date .
 ?art schema:about ?x ; schema:isPartOf <https://tr.wikipedia.org/> . BIND(YEAR(?date) AS ?y)
 OPTIONAL { ?x wdt:P19 ?b . ?b rdfs:label ?bL FILTER(lang(?bL)='tr') }
 OPTIONAL { ?x schema:description ?d FILTER(lang(?d)='tr') }
 ?x rdfs:label ?pL FILTER(lang(?pL)='tr') } LIMIT 8000"""
Q_COUNTRY_ART = """SELECT ?x ?cL ?capL ?art WHERE { ?x wdt:P31 wd:Q6256 ; wdt:P36 ?cap . FILTER NOT EXISTS { ?x wdt:P576 ?end }
 ?x rdfs:label ?cL FILTER(lang(?cL)='tr') ?cap rdfs:label ?capL FILTER(lang(?capL)='tr') """ + _ART + """ }"""


SPARQL_GAP = 65  # sn; testte 0


def sparql(q: str) -> list[dict]:
    import time
    url = SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
    req = urllib.request.Request(url, headers=UA)
    # Wikidata sorgu hizmeti zaman zaman dakikada bir isteğe iner (HTTP 429): bekleyip yeniden dene (en çok 4 kez)
    # 2026-11-29: hizmet kesinti sırasında "dakikada 1 istek" uyguluyor: sorgular arası bekleme + 6 deneme
    time.sleep(SPARQL_GAP)
    for attempt in range(6):
        try:
            # strict=False: Wikidata etiketlerinde ara sıra kaçışsız kontrol karakteri olur (2026-11-29 kişiler sorgusu)
            data = json.loads(urllib.request.urlopen(req, timeout=120).read(), strict=False)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 5:
                raise
            time.sleep(90)
    return [{k: v["value"] for k, v in b.items()} for b in data["results"]["bindings"]]


# ------------------------------------------------------------------ Türkçe ekler (son sesli harf uyumu)
_V = "aeıioöuü"


def _last_vowel(w: str) -> str:
    for ch in reversed(w.lower()):
        if ch in _V:
            return ch
    return "e"


def gen(w: str) -> str:
    """Tamlayan eki: Fransa'nın, Mısır'ın, Peru'nun, Türkiye'nin."""
    v = _last_vowel(w); end = w[-1].lower()
    i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[v]
    return f"{w}'{'n' if end in _V else ''}{i}n"


def loc(w: str) -> str:
    """Bulunma eki: Asya'da, Avrupa'da, Afrika'da."""
    v = _last_vowel(w)
    a = "a" if v in "aıou" else "e"
    d = "t" if w[-1].lower() in "fstkçşhp" else "d"
    return f"{w}'{d}{a}"


def _ok(q: str) -> bool:
    """Sınav sorusu ve yakın biçimleri üretilmez."""
    from . import dialogs
    from .cogexam import near_cogexam
    return not (dialogs.is_exam_question(q) or dialogs.near_exam(q) or near_cogexam(q))


def _row(q: str, a: str, source: str, lic: str) -> dict:
    return {"q": q, "a": a, "source": source, "license": lic, "training_allowed": True}


# ------------------------------------------------------------------ Wikidata gerçekleri → diyalog
def country_dialogs(rows: list[dict], rng: random.Random) -> list[dict]:
    out: list[dict] = []
    seen: set[tuple] = set()
    for r in rows:
        c = r.get("cL", "").strip()
        if not c or (c, r.get("capL"), r.get("contL"), r.get("curL")) in seen:
            continue
        seen.add((c, r.get("capL"), r.get("contL"), r.get("curL")))
        cap, cont, cur = r.get("capL"), r.get("contL"), r.get("curL")
        if cap:
            for q in [f"{gen(c)} başkenti neresi?", f"{c} başkenti hangi şehir?", f"{gen(c)} başkenti hangi şehirdir?",
                      f"{c} ülkesinin başkenti ne?"]:
                if _ok(q):
                    out.append(_row(q, rng.choice([f"{gen(c)} başkenti {cap}.", f"{cap}, {gen(c)} başkentidir.",
                                                   f"{c} ülkesinin başkenti {cap}."]), "wikidata", "cc0-1.0"))
            q = f"{cap} hangi ülkenin başkenti?"
            if _ok(q):
                out.append(_row(q, f"{cap}, {gen(c)} başkentidir.", "wikidata", "cc0-1.0"))
        if cont:
            for q in [f"{c} hangi kıtada?", f"{c} hangi kıtada yer alır?"]:
                if _ok(q):
                    out.append(_row(q, f"{c}, {loc(cont)} yer alır.", "wikidata", "cc0-1.0"))
        if cur:
            for q in [f"{gen(c)} para birimi ne?", f"{c} hangi parayı kullanır?"]:
                if _ok(q):
                    out.append(_row(q, f"{gen(c)} para birimi {cur}.", "wikidata", "cc0-1.0"))
    return out


def province_dialogs(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        p, plate = r.get("pL", "").replace(" ili", "").strip(), r.get("plate", "").strip()
        if not p or not plate.isdigit():
            continue
        # Cevapta Türkçe harf olmalı (clean_pair Türkçe oranı süzgeci): "numarası", "numaralı"
        for q, a in [(f"{gen(p)} plaka kodu kaç?", f"{p} ilinin plaka numarası {int(plate):02d}."),
                     (f"{int(plate):02d} plaka hangi ilin?", f"{int(plate):02d} numaralı plaka {p} iline aittir."),
                     (f"{p} plakası kaç?", f"{p} ilinin plaka numarası {int(plate):02d}.")]:
            if _ok(q):
                out.append(_row(q, a, "wikidata", "cc0-1.0"))
    return out


def element_dialogs(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        e, sym, num = r.get("eL", "").strip(), r.get("sym", "").strip(), r.get("num", "").split(".")[0]
        if not e or not sym:
            continue
        for q, a in [(f"{e} elementinin sembolü ne?", f"{e} elementinin sembolü {sym}."),
                     (f"{sym} hangi elementin sembolü?", f"{sym}, {e} elementinin sembolüdür."),
                     (f"{e} elementinin atom numarası kaç?", f"{e} elementinin atom numarası {num}.")]:
            if num.isdigit() or "atom" not in q:
                if _ok(q):
                    out.append(_row(q, a, "wikidata", "cc0-1.0"))
    return out


# ------------------------------------------------------------------ okuduğunu anlama
_SENT = re.compile(r"(?<=[.!?])\s+")


def answer_window(context: str, answer: str, max_chars: int = 420) -> str | None:
    """Bağlamdan cevabı içeren cümle (+ gerekirse önceki cümle), en çok max_chars."""
    sents = _SENT.split(context.strip())
    for i, s in enumerate(sents):
        if answer in s:
            w = s
            if i > 0 and len(sents[i - 1]) + len(s) + 1 <= max_chars:
                w = sents[i - 1] + " " + s
            return w if len(w) <= max_chars else None
    return None


def xquad_dialogs(items: list[dict]) -> list[dict]:
    """items: {"context","question","answers":{"text":[...]}} (google/xquad xquad.tr)."""
    out = []
    for it in items:
        ans = (it.get("answers") or {}).get("text") or []
        if not ans:
            continue
        a = str(ans[0]).strip()
        ctx = answer_window(str(it.get("context", "")), a)
        q0 = str(it.get("question", "")).strip()
        if not ctx or not q0:
            continue
        q = f"Şu metne göre cevapla: {ctx}\nSoru: {q0}"
        if len(q) <= 590 and _ok(q0):
            out.append(_row(q, f"Metne göre cevap: {a}.", "xquad-tr", "cc-by-sa-4.0"))
    return out


def xquad_context_dialogs(items: list[dict], rng: random.Random) -> list[dict]:
    """XQuAD tr → "Bilgi:" satırlı diyaloglar (knowledge_line.py): Orion paragrafı okuyup cevaplar; ilgisiz paragrafta
    "bilmiyorum, araştırayım" der (sahibin kararı 2026-11-23: bilgi okuyarak, internetten öğrenerek)."""
    from .knowledge_line import MAX_LINE, PREFIX, context_dialogs
    trip = []
    for it in items:
        ans = (it.get("answers") or {}).get("text") or []
        q = str(it.get("question", "")).strip()
        if not ans or not q or not _ok(q):
            continue
        a = str(ans[0]).strip()
        ctx = answer_window(str(it.get("context", "")), a, max_chars=MAX_LINE - len(PREFIX))
        if ctx:
            trip.append((ctx, q, a))
    return context_dialogs(trip, rng)


def belebele_dialogs(items: list[dict]) -> list[dict]:
    """items: {"flores_passage","question","mc_answer1..4","correct_answer_num"} (facebook/belebele tur_Latn)."""
    out = []
    for it in items:
        p = str(it.get("flores_passage", "")).strip()
        try:
            k = int(str(it.get("correct_answer_num", "")).strip())
        except ValueError:
            continue
        opts = [str(it.get(f"mc_answer{i}", "")).strip() for i in range(1, 5)]
        if not p or not (1 <= k <= 4) or not all(opts):
            continue
        q = f"Metin: {p}\nSoru: {it.get('question', '')}\n" + "\n".join(f"{'ABCD'[i]}) {o}" for i, o in enumerate(opts))
        if len(q) <= 590:
            out.append(_row(q, f"Doğru cevap {'ABCD'[k - 1]}: {opts[k - 1]}.", "belebele-tr", "cc-by-sa-4.0"))
    return out


XCOPA_RAW = "https://raw.githubusercontent.com/cambridgeltl/xcopa/master/data/tr/"


def _mi(w: str) -> str:
    """Soru eki ünlü uyumuyla: dolu → mu, aktı → mı."""
    return {"a": "mı", "ı": "mı", "e": "mi", "i": "mi", "o": "mu", "u": "mu", "ö": "mü", "ü": "mü"}[_last_vowel(w)]


def xcopa_dialogs(items: list[dict]) -> list[dict]:
    """XCOPA tr (insan çevirisi sağduyu/neden-sonuç; CC BY 4.0, veri kartına göre, doğrulanmadı): öncül + iki seçenek
    → daha olası neden/sonuç. Cevap seçeneğin kendisidir (sayı/ad uydurulmaz)."""
    out = []
    for r in items:
        p, c1, c2 = (str(r.get(k) or "").strip() for k in ("premise", "choice1", "choice2"))
        kind = {"cause": "nedeni", "effect": "sonucu"}.get(r.get("question"))
        if not (p and c1 and c2 and kind) or r.get("label") not in (0, 1):
            continue
        right = (c1, c2)[r["label"]]
        a1, a2 = c1.rstrip("."), c2.rstrip(".")
        q = f"{p} Bunun daha olası {kind} hangisi: \"{a1}\" {_mi(a1)}, \"{a2}\" {_mi(a2)}?"
        if _ok(q):
            out.append(_row(q, f"Daha olası {kind}: {right.rstrip('.')}.", "xcopa-tr", "cc-by-4.0"))
    return out


def _xcopa() -> list[dict]:
    rows = []
    for f in ("val.tr.jsonl", "test.tr.jsonl"):
        raw = urllib.request.urlopen(urllib.request.Request(XCOPA_RAW + f, headers={"User-Agent": UA["User-Agent"]}), timeout=60).read()
        rows += [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    return xcopa_dialogs(rows)


# ------------------------------------------------------------------ Hugging Face dosyaları
def _hf_get(repo: str, needle: str) -> bytes | None:
    """Veri kümesindeki adında needle geçen ilk dosya (parquet/json/jsonl)."""
    url = f"https://huggingface.co/api/datasets/{repo}/tree/main?recursive=1"
    files = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}), timeout=60).read())
    paths = [f["path"] for f in files if f.get("type") == "file" and needle in f["path"]
             and f["path"].endswith((".parquet", ".json", ".jsonl"))]
    if not paths:
        return None
    raw = f"https://huggingface.co/datasets/{repo}/resolve/main/{sorted(paths)[0]}"
    return sorted(paths)[0].encode() + b"\n" + urllib.request.urlopen(urllib.request.Request(raw, headers={"User-Agent": UA["User-Agent"]}), timeout=300).read()


def _records(blob: bytes) -> list[dict]:
    name, data = blob.split(b"\n", 1)
    name = name.decode()
    if name.endswith(".parquet"):
        import io
        import pyarrow.parquet as pq
        return pq.read_table(io.BytesIO(data)).to_pylist()
    text = data.decode("utf-8")
    if name.endswith(".jsonl"):
        return [json.loads(l) for l in text.splitlines() if l.strip()]
    obj = json.loads(text)
    if isinstance(obj, dict) and "data" in obj:  # SQuAD biçimi
        rows = []
        for art in obj["data"]:
            for par in art.get("paragraphs", []):
                for qa in par.get("qas", []):
                    rows.append({"context": par["context"], "question": qa["question"],
                                 "answers": {"text": [a["text"] for a in qa.get("answers", [])]}})
        return rows
    return obj if isinstance(obj, list) else []



# ------------------------------------------------------------------ 2026-11-28: daha çok gerçek (Wikidata, CC0)
def _acc(w: str) -> str:
    """Belirtme eki: Tutunamayanlar'ı, Kuyucaklı Yusuf'u."""
    v = _last_vowel(w); end = w[-1].lower()
    i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[v]
    return f"{w}'{'y' if end in _V else ''}{i}"


def _clean_label(x: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*$", "", x or "").strip()


def language_dialogs(rows: list[dict]) -> list[dict]:
    by: dict[str, list[str]] = {}
    for r in rows:
        c, l = _clean_label(r.get("cL", "")), _clean_label(r.get("lL", ""))
        if c and l and l not in by.setdefault(c, []):
            by[c].append(l)
    out = []
    for c, ls in by.items():
        a = f"{gen(c)} resmî dili {ls[0]}." if len(ls) == 1 else f"{gen(c)} resmî dilleri: {', '.join(ls[:4])}."
        for q in (f"{c} hangi dili konuşur?", f"{gen(c)} resmî dili ne?", f"{c} ülkesinde hangi dil konuşulur?"):
            if _ok(q):
                out.append(_row(q, a, "wikidata", "cc0-1.0"))
    return out


def neighbor_dialogs(rows: list[dict]) -> list[dict]:
    by: dict[str, list[str]] = {}
    for r in rows:
        c, n = _clean_label(r.get("cL", "")), _clean_label(r.get("nL", ""))
        if c and n and n != c and n not in by.setdefault(c, []):
            by[c].append(n)
    out = []
    for c, ns in by.items():
        if not 1 <= len(ns) <= 16:
            continue
        a = f"{gen(c)} komşuları: {', '.join(sorted(ns))}." if len(ns) > 1 else f"{gen(c)} tek kara komşusu {ns[0]}."
        for q in (f"{gen(c)} komşu ülkeleri hangileri?", f"{c} hangi ülkelerle komşu?", f"{gen(c)} sınır komşuları kimler?"):
            if _ok(q):
                out.append(_row(q, a, "wikidata", "cc0-1.0"))
    return out


def book_dialogs(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for r in rows:
        b, a = _clean_label(r.get("bL", "")), _clean_label(r.get("aL", ""))
        if not b or not a or b in seen or len(b) > 60:
            continue
        seen.add(b)
        for q, ans in ((f"{_acc(b)} kim yazdı?", f"{b}, {a} tarafından yazıldı."),
                       (f"{b} kitabının yazarı kim?", f"{b} kitabının yazarı {a}."),
                       (f"{b} romanı kimin?", f"{b}, {a} tarafından yazıldı.")):
            if _ok(q):
                out.append(_row(q, ans, "wikidata", "cc0-1.0"))
    return out


def film_dialogs(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for r in rows:
        f, d, y = _clean_label(r.get("fL", "")), _clean_label(r.get("dL", "")), (r.get("y") or "").split(".")[0]
        if not f or not d or f in seen or len(f) > 60:
            continue
        seen.add(f)
        for q, ans in ((f"{f} filminin yönetmeni kim?", f"{f} filminin yönetmeni {d}."),
                       (f"{_acc(f)} kim çekti?", f"{f} filmini {d} yönetti.")):
            if _ok(q):
                out.append(_row(q, ans, "wikidata", "cc0-1.0"))
        if y.isdigit() and 1890 < int(y) < 2030:
            q = f"{f} filmi hangi yıl çıktı?"
            if _ok(q):
                out.append(_row(q, f"{f} filmi {y} yılında gösterime girdi.", "wikidata", "cc0-1.0"))
    return out


def club_dialogs(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for r in rows:
        k, sh, y = _clean_label(r.get("kL", "")), _clean_label(r.get("sL", "")), (r.get("y") or "").split(".")[0]
        if not k or k in seen:
            continue
        seen.add(k)
        if y.isdigit() and 1850 < int(y) < 2030:
            for q in (f"{k} ne zaman kuruldu?", f"{k} hangi yıl kuruldu?"):
                if _ok(q):
                    out.append(_row(q, f"{k} {y} yılında kuruldu.", "wikidata", "cc0-1.0"))
        if sh:
            q = f"{k} hangi şehrin takımı?"
            if _ok(q):
                out.append(_row(q, f"{k}, {sh} merkezli bir futbol kulübüdür.", "wikidata", "cc0-1.0"))
    return out


def university_dialogs(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for r in rows:
        u, sh = _clean_label(r.get("uL", "")), _clean_label(r.get("sL", "")).replace(" ili", "")
        if not u or not sh or u in seen:
            continue
        seen.add(u)
        q = f"{u} hangi ilde?"
        if _ok(q):
            out.append(_row(q, f"{u} {loc(sh)} bulunur.", "wikidata", "cc0-1.0"))
    return out


# ------------------------------------------------------------------ Vikipedi özetinden okuyarak cevaplama (CC BY-SA)
WIKI_SUMMARY = "https://tr.wikipedia.org/api/rest_v1/page/summary/"


def wiki_extract(article_url: str) -> str | None:
    """Türkçe Vikipedi maddesinin giriş özeti (REST API). Hata olursa None."""
    title = article_url.rsplit("/", 1)[-1]
    try:
        raw = urllib.request.urlopen(urllib.request.Request(WIKI_SUMMARY + title, headers={"User-Agent": UA["User-Agent"]}), timeout=30).read()
        return (json.loads(raw).get("extract") or "").strip() or None
    except Exception:
        return None


def wiki_context_items(facts: list[tuple[str, str, str, str]], fetch=wiki_extract, limit: int = 3000, pause: float = 0.05) -> list[tuple[str, str, str, str]]:
    """facts: (madde adresi, soru, cevap, cevabın metinde aranacak hâli). Cevap özette geçiyorsa (bağlam penceresi, soru,
    cevap) üçlüsü; geçmiyorsa atlanır (uydurma eşleşme yok)."""
    import time
    from .knowledge_line import MAX_LINE, PREFIX
    out, cache = [], {}
    for art, q, a, needle in facts:
        if len(cache) >= limit and art not in cache:
            continue
        if art not in cache:
            cache[art] = fetch(art)
            time.sleep(pause)
        ext = cache[art]
        if not ext or needle not in ext or not _ok(q):
            continue
        ctx = answer_window(ext, needle, max_chars=MAX_LINE - len(PREFIX))
        if ctx:
            out.append((ctx, q, a, needle))
    return out


def wiki_dialogs(items: list[tuple[str, str, str, str]], rng: random.Random, neg_frac: float = 0.3) -> list[dict]:
    """(bağlam, soru, cevap cümlesi, cevabın metindeki hâli) → "Bilgi:" satırlı diyalog. Cevap cümle hâlindedir; şart,
    cevabın ÖZÜNÜN satırda geçmesi. Bir kısmına başka maddenin özeti verilir: orada öz geçmiyorsa "bilmiyorum, araştırayım"."""
    from .knowledge_line import NO_INFO, PREFIX, knowledge_line
    lines = [knowledge_line(c) for c, _, _, _ in items]
    out = []
    for i, ((ctx, q, a, needle), line) in enumerate(zip(items, lines)):
        if line is None or needle not in line:
            continue
        out.append({"bilgi": line[len(PREFIX):], "q": q, "a": a, "source": "vikipedi-okuma", "license": "cc-by-sa-4.0",
                    "training_allowed": True})
        if rng.random() < neg_frac and len(items) > 1:
            j = rng.randrange(len(items))
            other = lines[j]
            if j != i and other and needle not in other:
                out.append({"bilgi": other[len(PREFIX):], "q": q, "a": rng.choice(NO_INFO), "source": "vikipedi-okuma-yok",
                            "license": "cc-by-sa-4.0", "training_allowed": True})
    return out


def wiki_facts(books: list[dict], films: list[dict], clubs: list[dict], unis: list[dict], countries: list[dict]) -> list[tuple[str, str, str, str]]:
    f: list[tuple[str, str, str, str]] = []
    for r in countries:
        c, cap, art = _clean_label(r.get("cL", "")), _clean_label(r.get("capL", "")), r.get("art")
        if art and c and cap:
            f.append((art, f"{gen(c)} başkenti neresi?", f"{gen(c)} başkenti {cap}.", cap))
    for r in books:
        b, a, art = _clean_label(r.get("bL", "")), _clean_label(r.get("aL", "")), r.get("art")
        if art and b and a:
            f.append((art, f"{_acc(b)} kim yazdı?", f"{b}, {a} tarafından yazıldı.", a.split()[-1]))
    for r in films:
        fl, d, y, art = _clean_label(r.get("fL", "")), _clean_label(r.get("dL", "")), (r.get("y") or "").split(".")[0], r.get("art")
        if art and fl and d:
            f.append((art, f"{fl} filminin yönetmeni kim?", f"{fl} filminin yönetmeni {d}.", d.split()[-1]))
        if art and fl and y.isdigit():
            f.append((art, f"{fl} filmi hangi yıl çıktı?", f"{fl} filmi {y} yılında gösterime girdi.", y))
    for r in clubs:
        k, y, art = _clean_label(r.get("kL", "")), (r.get("y") or "").split(".")[0], r.get("art")
        if art and k and y.isdigit():
            f.append((art, f"{k} ne zaman kuruldu?", f"{k} {y} yılında kuruldu.", y))
    for r in unis:
        u, sh, art = _clean_label(r.get("uL", "")), _clean_label(r.get("sL", "")).replace(" ili", ""), r.get("art")
        if art and u and sh:
            f.append((art, f"{u} hangi ilde?", f"{u} {loc(sh)} bulunur.", sh))
    return f


# ------------------------------------------------------------------ SQuAD-TR (lisans çalışma anında denetlenir)
ALLOWED_LICENSES = {"cc-by-4.0", "cc-by-sa-4.0", "cc-by-sa-3.0", "cc0-1.0", "apache-2.0", "mit"}


def hf_license(repo: str, getter=None) -> str | None:
    """Hugging Face veri kartındaki lisans (API: cardData.license). Okunamazsa None (= doğrulanmadı, kullanılmaz)."""
    try:
        url = f"https://huggingface.co/api/datasets/{repo}"
        raw = getter(url) if getter else urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}), timeout=60).read()
        lic = (json.loads(raw).get("cardData") or {}).get("license")
        if isinstance(lic, list):
            lic = lic[0] if len(lic) == 1 else None
        return str(lic).lower() if lic else None
    except Exception:
        return None


def squad_context_dialogs(items: list[dict], rng: random.Random, license: str, cap: int = 25000) -> list[dict]:
    """SQuAD biçimli (context, question, answers.text) kayıtlar → "Bilgi:" satırlı diyaloglar. Cevapsız soru (SQuAD 2.0)
    kendi bağlamıyla "bilmiyorum" örneği olur: bilgide yoksa uydurmaz."""
    from .knowledge_line import MAX_LINE, NO_INFO, PREFIX, knowledge_line
    rng.shuffle(items)
    trip, neg = [], []
    for it in items:
        q = str(it.get("question", "")).strip()
        if not q or len(q) > 200 or not _ok(q):
            continue
        ans = (it.get("answers") or {}).get("text") or []
        ctx0 = str(it.get("context", ""))
        if ans:
            a = str(ans[0]).strip()
            ctx = answer_window(ctx0, a, max_chars=MAX_LINE - len(PREFIX))
            if ctx and 1 <= len(a) <= 120:
                trip.append((ctx, q, a))
        elif len(neg) < cap // 6:
            line = knowledge_line(ctx0)
            if line:
                neg.append({"bilgi": line[len(PREFIX):], "q": q, "a": rng.choice(NO_INFO), "source": "squad-tr-yok",
                            "license": license, "training_allowed": True})
        if len(trip) >= cap:
            break
    from .knowledge_line import context_dialogs
    rows = context_dialogs(trip, rng, neg_frac=0.15)
    for r in rows:
        r["license"] = license
        r["source"] = r["source"].replace("bilgi-satiri", "squad-tr")
    return rows + neg


# ------------------------------------------------------------------ güncel bilgi: uydurma, bak (kodla üretim)
LIVE_Q = {
    "fiyat": ["Dolar bugün kaç lira?", "Euro şu an kaç TL?", "Gram altın bugün ne kadar?", "Bitcoin şu an kaç dolar?",
              "Benzinin litresi şimdi kaç lira?", "Borsa bugün nasıl kapandı?", "Ethereum'un güncel fiyatı ne?"],
    "spor": ["Dün akşamki derbi kaç kaç bitti?", "Süper Lig'de şu an lider kim?", "Bu haftaki maçta kim gol attı?",
             "Fenerbahçe son maçını kazandı mı?", "Şampiyonlar Ligi'nde bu hafta hangi maçlar var?", "Galatasaray'ın son maçı nasıl bitti?"],
    "hava": ["Şu an İstanbul'da hava kaç derece?", "Bugün Ankara'da yağmur yağıyor mu?", "Yarın İzmir'de hava nasıl olacak?"],
    "haber": ["Bugün Türkiye'de neler oldu?", "Son dakika haberleri neler?", "Bu hafta teknoloji dünyasında ne oldu?",
              "Yeni çıkan telefonlar hangileri?", "Bu hafta vizyona giren filmler hangileri?", "Bu sezon hangi animeler yayında?"],
    "gelecek": ["Dolar yılsonunda kaç lira olur?", "Bitcoin seneye ne kadar olur?", "Bu sezon ligi kim kazanır?",
                "Yarın borsa yükselir mi?", "Önümüzdeki ay faizler düşer mi?"],
}
LIVE_A = {
    "gelecek": ["Bunu kimse kesin bilemez; tahmin uydurmam. İstersen güncel yorumları internetten araştırayım.",
                "Geleceği bilemem, uydurursam seni yanıltırım. İstersen uzmanların son yorumlarına bakayım."],
    "_": ["Bu güncel bir bilgi; kendi hafızamdan söylersem yanlış olabilir. İnternette bakayım mı?",
          "Bunu ezberden söyleyemem, sürekli değişiyor. İstersen hemen internetten kontrol edeyim.",
          "Güncel bilgiyi bilmiyorum; uydurmak istemem. İnternete bakıp söyleyeyim mi?"],
}


def live_info_dialogs(rng: random.Random, n_ctx: int = 1200) -> list[dict]:
    """Güncel/canlı bilgi soruları: bilgi yoksa "bakayım" (uydurma yok); "Bilgi:" satırı verilmişse ondan cevap."""
    out = []
    for kind, qs in LIVE_Q.items():
        for q in qs:
            if not _ok(q):
                continue
            for a in LIVE_A.get(kind, LIVE_A["_"]):
                out.append(_row(q, a, "orion-guncel", "orion-kendi"))
    # Bilgi verildiyse ondan cevapla (sayılar rastgele: ezber değil, okuma öğrenilir)
    temp = [("Dolar bugün kaç lira?", "Güncel kura göre 1 ABD doları {x} Türk lirası.", "1 dolar şu an {x} lira."),
            ("Şu an İstanbul'da hava kaç derece?", "İstanbul'da hava şu an {t} derece, parçalı bulutlu.", "İstanbul'da şu an {t} derece, parçalı bulutlu."),
            ("Gram altın bugün ne kadar?", "Gram altın bugün {g} liradan işlem görüyor.", "Gram altın bugün {g} lira."),
            ("Dün akşamki derbi kaç kaç bitti?", "Dün akşam oynanan derbi {s1}-{s2} sona erdi.", "Derbi {s1}-{s2} bitti."),
            ("Bitcoin şu an kaç dolar?", "Bitcoin şu an {b} dolardan işlem görüyor.", "Bitcoin şu an {b} dolar.")]
    for _ in range(n_ctx):
        q, ctx, a = rng.choice(temp)
        v = dict(x=f"{rng.randint(28, 45)},{rng.randint(10, 99)}", t=rng.randint(-5, 38), g=f"{rng.randint(2, 6)}.{rng.randint(100, 999)}",
                 s1=rng.randint(0, 4), s2=rng.randint(0, 4), b=f"{rng.randint(40, 150)}.{rng.randint(100, 999)}")
        out.append({"bilgi": ctx.format(**v), "q": q, "a": "Bulduğum bilgiye göre: " + a.format(**v),
                    "source": "orion-guncel-bilgi", "license": "orion-kendi", "training_allowed": True})
    return out



# ------------------------------------------------------------------ 2026-11-29: kişiler, temel bilgiler, belirsizlik
def people_dialogs(rows: list[dict], rng: random.Random) -> list[dict]:
    out, seen = [], set()
    for r in rows:
        p, y, b, d = _clean_label(r.get("pL", "")), (r.get("y") or "").split(".")[0], _clean_label(r.get("bL", "")), (r.get("d") or "").strip()
        if not p or p in seen or len(p) > 50 or not re.search(r"\s", p):
            continue
        seen.add(p)
        if y.isdigit() and 1000 < int(y) < 2020:
            for q in (f"{p} ne zaman doğdu?", f"{p} hangi yıl doğdu?", f"{p} kaç yılında doğdu?"):
                if _ok(q):
                    out.append(_row(q, f"{p} {y} yılında doğdu.", "wikidata", "cc0-1.0"))
        if b and len(b) < 40:
            q = f"{p} nerede doğdu?"
            if _ok(q):
                out.append(_row(q, f"{p} {loc(b)} doğdu.", "wikidata", "cc0-1.0"))
        if d and 4 < len(d) < 90 and not re.search(r"\d{4}\s*-\s*\d{4}", d):
            q = rng.choice([f"{p} kimdir?", f"{p} kim?", f"{p} ne iş yapar?"])
            if _ok(q):
                out.append(_row(q, f"{p}, {d}.".replace("..", "."), "wikidata", "cc0-1.0"))
    return out


def people_facts(rows: list[dict]) -> list[tuple[str, str, str, str]]:
    f = []
    for r in rows:
        p, y, art = _clean_label(r.get("pL", "")), (r.get("y") or "").split(".")[0], r.get("art")
        if art and p and y.isdigit() and 1000 < int(y) < 2020:
            f.append((art, f"{p} ne zaman doğdu?", f"{p} {y} yılında doğdu.", y))
    return f


WIKI_API = "https://tr.wikipedia.org/w/api.php"


def wiki_extracts_batch(articles: list[str], pause: float = 0.2) -> dict[str, str | None]:
    """Madde adreslerinin giriş bölümleri, 20'şer (MediaWiki API, exintro + düz metin). Hata olursa o grup boş."""
    import time
    out: dict[str, str | None] = {}
    titles = {a: urllib.parse.unquote(a.rsplit("/", 1)[-1]).replace("_", " ") for a in articles}
    items = list(titles.items())
    for i in range(0, len(items), 20):
        grp = items[i:i + 20]
        q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "exlimit": 20,
                                    "redirects": 1, "format": "json", "titles": "|".join(t for _, t in grp)})
        try:
            raw = None
            for attempt in range(4):  # 2026-11-29: 429/5xx'te bekleyip yeniden dene (sessizce boş kalıyordu)
                try:
                    raw = urllib.request.urlopen(urllib.request.Request(f"{WIKI_API}?{q}", headers={"User-Agent": UA["User-Agent"]}), timeout=60).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                        raise
                    time.sleep(10 * (attempt + 1))
            data = json.loads(raw).get("query", {})
            norm = {n["from"]: n["to"] for n in data.get("normalized", []) + data.get("redirects", [])}
            by_title = {pg.get("title"): (pg.get("extract") or "").strip() or None for pg in (data.get("pages") or {}).values()}
            for a, t in grp:
                t2 = norm.get(t, t)
                out[a] = by_title.get(norm.get(t2, t2))
        except Exception:
            for a, _ in grp:
                out[a] = None
        time.sleep(pause)
    print(f"bilgi: vikipedi girişleri {sum(1 for v in out.values() if v)}/{len(out)} indi", flush=True)
    return out


# Temel, değişmeyen gerçekler (kodla; doğruluğu el ile denetlendi). Model bunları uyduruyordu ("bir yılda 52 ay").
BASIC = [
    (["Bir yılda kaç ay var?", "Bir yıl kaç aydır?", "Yılda kaç ay olur?"], "Bir yılda 12 ay vardır."),
    (["Bir haftada kaç gün var?", "Hafta kaç gündür?"], "Bir haftada 7 gün vardır."),
    (["Bir yıl kaç gündür?", "Bir yılda kaç gün vardır?"], "Bir yıl 365 gündür; artık yıllarda 366 gün olur."),
    (["Bir günde kaç saat var?", "Gün kaç saattir?"], "Bir günde 24 saat vardır."),
    (["Bir saatte kaç dakika var?", "Bir saat kaç dakikadır?"], "Bir saat 60 dakikadır."),
    (["Bir dakikada kaç saniye var?", "Bir dakika kaç saniyedir?"], "Bir dakika 60 saniyedir."),
    (["Şubat kaç gün çeker?", "Şubat ayı kaç gündür?"], "Şubat 28 gün çeker; artık yıllarda 29 gün olur."),
    (["Suyun kaynama noktası kaç derece?", "Su hangi sıcaklıkta kaynar?"], "Su, deniz seviyesinde 100 santigrat derecede kaynar."),
    (["Su kaç derecede donar?", "Suyun donma noktası kaç?"], "Su, 0 santigrat derecede donar."),
    (["Güneş sisteminde kaç gezegen var?", "Güneş sistemindeki gezegen sayısı kaç?"], "Güneş sisteminde 8 gezegen vardır."),
    (["Güneş sisteminin en büyük gezegeni hangisi?", "En büyük gezegen hangisidir?"], "Güneş sisteminin en büyük gezegeni Jüpiter'dir."),
    (["Güneşe en yakın gezegen hangisi?"], "Güneş'e en yakın gezegen Merkür'dür."),
    (["Dünyanın uydusu nedir?", "Dünyanın doğal uydusu ne?"], "Dünya'nın doğal uydusu Ay'dır."),
    (["Işık hızı ne kadar?", "Işığın hızı kaçtır?"], "Işık boşlukta saniyede yaklaşık 300.000 kilometre yol alır."),
    (["Türkiye'de kaç il var?", "Türkiye kaç ilden oluşur?"], "Türkiye'de 81 il vardır."),
    (["Türkiye'de kaç coğrafi bölge var?", "Türkiye kaç bölgeye ayrılır?"], "Türkiye 7 coğrafi bölgeye ayrılır."),
    (["Türkiye'nin en yüksek dağı hangisi?", "Türkiye'nin en yüksek dağı neresi?"], "Türkiye'nin en yüksek dağı Ağrı Dağı'dır (5.137 metre)."),
    (["Türkiye'nin en uzun nehri hangisi?", "Türkiye sınırları içindeki en uzun nehir hangisi?"], "Türkiye sınırları içindeki en uzun nehir Kızılırmak'tır."),
    (["Türkiye'nin en büyük gölü hangisi?"], "Türkiye'nin en büyük gölü Van Gölü'dür."),
    (["Türkiye'de nüfusu en fazla olan il hangisi?", "Türkiye'nin nüfusu en çok olan şehri hangisi?"], "Türkiye'de nüfusu en fazla olan il İstanbul'dur."),
    (["Türkiye Cumhuriyeti hangi yıl kuruldu?", "Cumhuriyet ne zaman ilan edildi?"], "Türkiye Cumhuriyeti 29 Ekim 1923'te ilan edildi."),
    (["Türkiye'nin para birimi ne?"], "Türkiye'nin para birimi Türk lirasıdır."),
    (["İnsan vücudunda kaç kemik var?", "Yetişkin bir insanda kaç kemik bulunur?"], "Yetişkin bir insanın vücudunda 206 kemik vardır."),
    (["Kalp kaç odacıklıdır?", "İnsan kalbinde kaç odacık var?"], "İnsan kalbi dört odacıklıdır: iki kulakçık ve iki karıncık."),
    (["Bir futbol takımında sahada kaç oyuncu olur?", "Futbol kaç kişiyle oynanır?"], "Futbolda her takım sahaya 11 oyuncuyla çıkar."),
    (["Basketbol takımı sahada kaç kişi?", "Basketbolda sahada kaç oyuncu olur?"], "Basketbolda her takımın sahada 5 oyuncusu olur."),
    (["Voleybol kaç kişiyle oynanır?"], "Voleybolda her takımın sahada 6 oyuncusu olur."),
    (["Olimpiyat oyunları kaç yılda bir yapılır?"], "Yaz Olimpiyat Oyunları dört yılda bir düzenlenir."),
    (["Dünya Kupası kaç yılda bir yapılır?", "FIFA Dünya Kupası kaç yılda bir oynanır?"], "FIFA Dünya Kupası dört yılda bir düzenlenir."),
    (["Bir kilometre kaç metre?"], "Bir kilometre 1.000 metredir."),
    (["Bir kilogram kaç gram?"], "Bir kilogram 1.000 gramdır."),
    (["Bir litre kaç mililitre?"], "Bir litre 1.000 mililitredir."),
    (["Pi sayısı kaçtır?", "Pi'nin değeri ne?"], "Pi sayısı yaklaşık 3,14'tür (3,14159…)."),
    (["Dünyanın en büyük okyanusu hangisi?"], "Dünyanın en büyük okyanusu Büyük Okyanus'tur (Pasifik)."),
    (["Dünyanın en yüksek dağı hangisi?"], "Dünyanın en yüksek dağı Everest'tir (yaklaşık 8.849 metre)."),
    (["Kaç kıta var?", "Dünyada kaç kıta vardır?"], "Yaygın kabule göre dünyada 7 kıta vardır."),
    (["Gökkuşağında kaç renk var?"], "Gökkuşağında geleneksel olarak 7 renk sayılır."),
    (["Bitkiler fotosentezde ne üretir?"], "Bitkiler fotosentezde güneş ışığıyla şeker (glikoz) ve oksijen üretir."),
    (["Suyun kimyasal formülü ne?"], "Suyun kimyasal formülü H₂O'dur."),
    (["Türk alfabesinde kaç harf var?"], "Türk alfabesinde 29 harf vardır."),
]


_LEAD = ["", "Merak ediyorum, ", "Orion, ", "Bir şey soracağım: ", "Hatırlamıyorum, "]


def basic_fact_dialogs() -> list[dict]:
    """Her soru birkaç girişle (az sayıda gerçek, sohbet akışında kaybolmasın)."""
    out = []
    for qs, a in BASIC:
        for q in qs:
            for lead in _LEAD:
                qq = lead + (q[0].lower() + q[1:] if lead and not q.startswith(("Türk", "Dünya", "Güneş", "Pi", "Şubat", "İnsan", "FIFA", "Olimpiyat")) else q)
                if _ok(qq):
                    out.append(_row(qq, a, "orion-temel", "orion-kendi"))
    return out


UNSURE_A = ["Bunu kesin olarak kimse bilmiyor; kanıtlanmış bir cevap yok. İstersen bu konudaki araştırmalara bakayım.",
            "Bu sorunun bilinen kesin bir cevabı yok, uydurmak istemem. Bilim insanlarının ne düşündüğünü araştırmamı ister misin?"]
OPEN_Q = ["Evrende başka canlı var mı?", "Ölümden sonra hayat var mı?", "Evren nasıl sona erecek?", "Zaman yolculuğu mümkün mü?",
          "Bilinç nereden gelir?", "Evrenden önce ne vardı?", "Rüyalar ne anlama gelir?", "İnsanlık bin yıl sonra nasıl olacak?"]
FUTURE_SUBJ = ["dolar", "euro", "altın", "bitcoin", "ethereum", "borsa", "faizler", "enflasyon", "benzin fiyatı", "kira fiyatları"]
FUTURE_TPL = ["{s} gelecek hafta ne olur?", "{s} yılbaşında ne kadar olur?", "{s} önümüzdeki ay yükselir mi?", "{s} seneye düşer mi?"]
TEAMS = ["Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor", "Real Madrid", "Barcelona", "Manchester City"]
FUTURE_SPORT = ["{t} bu sezon şampiyon olur mu?", "{t} bir sonraki maçı kazanır mı?", "{t} kupayı alır mı?"]
NOSENSE_A = ["Bunu anlayamadım; ne demek istediğini biraz açar mısın?", "Bu yazdığını çözemedim. Ne sormak istediğini başka sözcüklerle yazar mısın?"]


def unsure_dialogs(rng: random.Random, n_noise: int = 400) -> list[dict]:
    """Bilinemez, geleceğe dair ve anlamsız girdiler: uydurmadan dürüst cevap (kodla üretim)."""
    out = []
    for q in OPEN_Q:
        for a in UNSURE_A:
            if _ok(q):
                out.append(_row(q, a, "orion-belirsiz", "orion-kendi"))
    fut = ["Geleceği kimse kesin bilemez; tahmin uydurursam seni yanıltırım. İstersen güncel yorumları araştırayım.",
           "Bunu önceden bilmek mümkün değil. Güncel durumu ve uzman yorumlarını internetten bakmamı ister misin?"]
    for s in FUTURE_SUBJ:
        for t in FUTURE_TPL:
            q = t.format(s=s)[0].upper() + t.format(s=s)[1:]
            if _ok(q):
                out.append(_row(q, rng.choice(fut), "orion-belirsiz", "orion-kendi"))
    for tm in TEAMS:
        for t in FUTURE_SPORT:
            q = t.format(t=tm)
            if _ok(q):
                out.append(_row(q, "Maç sonucunu önceden kimse bilemez. İstersen takımın son durumuna ve fikstürüne bakayım.", "orion-belirsiz", "orion-kendi"))
    letters = "qwertyuıopğüasdfghjklşizxcvbnmöç"
    for _ in range(n_noise):
        w = " ".join("".join(rng.choice(letters) for _ in range(rng.randint(3, 8))) for _ in range(rng.randint(1, 4)))
        out.append(_row(w, rng.choice(NOSENSE_A), "orion-anlamsiz", "orion-kendi"))
    return out


CAP_Q = [("İlacımı içmeyi unutmamam için bana haber verir misin?", "Elbette. Hatırlatıcı kurabilirim; örneğin \"her gün 9'da ilacımı içmeyi hatırlat\" demen yeterli."),
         ("Unutmamam için bana hatırlatır mısın?", "Tabii, hatırlatıcı kurarım. Ne zaman ve ne için olduğunu söylemen yeterli."),
         ("Yarın sabah beni uyarabilir misin?", "Evet, hatırlatıcı kurabilirim. Örneğin \"yarın 8'de beni uyar\" diyebilirsin."),
         ("Bir cümleyi İngilizceye tercüme edebilir misin?", "Evet, çeviri yapabilirim. \"Şunu İngilizceye çevir: …\" diye yazman yeterli."),
         ("Almancaya çeviri yapabiliyor musun?", "Evet, çeviri yapabilirim. \"Şunu Almancaya çevir: …\" diye yazabilirsin."),
         ("İnternette bir şey arayabilir misin?", "Evet, internette arayabilirim. Örneğin \"internette yapay zeka haberlerini ara\" diyebilirsin."),
         ("Bir sayfayı okuyup özetler misin?", "Evet. Sayfanın adresini gönder, okuyup özetleyeyim."),
         ("Bitcoin fiyatına bakabilir misin?", "Evet, kripto fiyatlarına bakabilirim. \"Bitcoin kaç dolar\" diye sorman yeterli.")]


def capability_dialogs() -> list[dict]:
    return [_row(q, a, "orion-yetenek", "orion-kendi") for q, a in CAP_Q if _ok(q)]


_QCACHE: dict[str, list[dict]] = {}


def _q(key: str, q: str) -> list[dict]:
    if key not in _QCACHE:
        _QCACHE[key] = sparql(q)
    return _QCACHE[key]


def _wiki_rows(rng: random.Random) -> list[dict]:
    facts = wiki_facts(_q("book", Q_BOOK), _q("film", Q_FILM), _q("club", Q_CLUB), _q("uni", Q_UNI), _q("cart", Q_COUNTRY_ART))
    facts += people_facts(_q("people", Q_PEOPLE))
    rng.shuffle(facts)
    arts = list(dict.fromkeys(a for a, _, _, _ in facts))[:9000]
    ext = wiki_extracts_batch(arts)
    items = wiki_context_items([f for f in facts if f[0] in ext], fetch=lambda a: ext.get(a), limit=len(arts), pause=0)
    print(f"bilgi: vikipedi {len(facts)} gerçek, {len(items)} özette doğrulandı", flush=True)
    return wiki_dialogs(items, rng)


def _ajan_rows(rng: random.Random) -> list[dict]:
    from . import ajan_veri
    rows, st = ajan_veri.build_rows(rng)
    print(f"bilgi: ajan {st}", flush=True)
    return rows


SQUAD_REPO = "boun-tabi/squad_tr"


def _squad_rows(rng: random.Random) -> list[dict]:
    lic = hf_license(SQUAD_REPO)
    if lic not in ALLOWED_LICENSES:
        raise RuntimeError(f"lisans uygun değil ya da okunamadı: {lic}")
    blob = _hf_get(SQUAD_REPO, "train") or b"x.json\n[]"
    return squad_context_dialogs(_records(blob), rng, lic)


def build(out: Path, seed: int = 7) -> dict:
    rng = random.Random(seed)
    rows: list[dict] = []
    stats: dict[str, object] = {}
    retry: list = []
    for name, fn in [("ulkeler", lambda: country_dialogs(sparql(Q_COUNTRY), rng)), ("iller", lambda: province_dialogs(sparql(Q_PROVINCE))),
                     ("elementler", lambda: element_dialogs(sparql(Q_ELEMENT))),
                     ("xquad", lambda: xquad_dialogs(_records(_hf_get("google/xquad", "xquad.tr") or b"x.json\n[]"))),
                     ("bilgi-satiri", lambda: xquad_context_dialogs(_records(_hf_get("google/xquad", "xquad.tr") or b"x.json\n[]"), rng)),
                     ("xcopa", _xcopa),
                     ("belebele", lambda: belebele_dialogs(_records(_hf_get("facebook/belebele", "tur_Latn") or b"x.json\n[]"))),
                     # 2026-11-28: veri açığı (bilgi + okuyarak cevaplama + güncel bilgide uydurmama)
                     ("diller", lambda: language_dialogs(_q("lang", Q_LANG))), ("komsular", lambda: neighbor_dialogs(_q("nb", Q_NEIGHBOR))),
                     ("kitaplar", lambda: book_dialogs(_q("book", Q_BOOK))), ("filmler", lambda: film_dialogs(_q("film", Q_FILM))),
                     ("kulupler", lambda: club_dialogs(_q("club", Q_CLUB))), ("universiteler", lambda: university_dialogs(_q("uni", Q_UNI))),
                     ("ajan", lambda: _ajan_rows(rng)),
                     ("kisiler", lambda: people_dialogs(_q("people", Q_PEOPLE), rng)[:15000]),
                     # 2026-12-25 (sahibin kararı, Araştıran Orion): "vikipedi-okuma" çıktı; Vikipedi okuma derslerine ezber
                     # kaynağı olarak girmez (_wiki_rows duruyor, çağrılmıyor)
                     ("squad-tr", lambda: _squad_rows(rng)),
                     ("temel", basic_fact_dialogs), ("belirsiz", lambda: unsure_dialogs(rng)), ("yetenek", capability_dialogs),
                     ("guncel", lambda: live_info_dialogs(rng))]:
        try:
            got = fn()
            rows += got
            stats[name] = len(got)
            print(f"bilgi: {name} {len(got)} diyalog", flush=True)
        except Exception as e:  # bir kaynak inmezse diğerleri sürer
            stats[name] = f"atlandı: {e!r}"[:200]
            if any(c in repr(e) for c in ("429", "500", "502", "503", "504")):
                retry.append((name, fn))
            print(f"bilgi: {name} atlandı: {e!r}", flush=True)
    # 2026-11-29: kısıtlamaya (429) takılanlar sonda bir kez daha (iki dakika bekleyip)
    import time as _t
    for name, fn in retry:
        _t.sleep(120)
        try:
            got = fn()
            rows += got
            stats[name] = len(got)
            print(f"bilgi: {name} {len(got)} diyalog (ikinci deneme)", flush=True)
        except Exception as e:
            stats[name] = f"atlandı (iki deneme): {e!r}"[:200]
    rng.shuffle(rows)
    out.mkdir(parents=True, exist_ok=True)
    with gzip.open(out / "bilgi.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats["toplam"] = len(rows)
    (out / "bilgi.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return stats


if __name__ == "__main__":
    import sys
    print(json.dumps(build(Path(sys.argv[1] if len(sys.argv) > 1 else "bilgi-out")), ensure_ascii=False, indent=1))
