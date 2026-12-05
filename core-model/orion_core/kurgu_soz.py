"""Söyleyiş çeşitliliği (2026-12-05; sahibin isteği: "hepsini yap" — ezber riskine karşı).

Kurgu ailelerinin soru kalıpları sınırlıdır; model aynı cümleleri ezberleyebilir. Burada kullanıcının sözü (yalnız
kullanıcı turu; asistanın cevabı ve Bilgi satırı DEĞİŞMEZ) kişinin yaşına göre farklı söylenir:

  - genç (<25): "ya", "abi bi şey sorucam", küçük harf, noktasız, "bir" → "bi", kısaltmalar
  - orta yaş: "Merhaba Orion,", "Bir sorum olacak:", "kusura bakma,", "lütfen"
  - yaşlı (≥65): "Evladım,", "Orion kızım/oğlum" yerine cinsiyetsiz "yavrum", "söyler misin acaba", "bir bakıver"
  - herkes: bazen yazım hatası (komut_v2.roughen: sayı, saat ve özel adlar korunur), Türkçe harfsiz yazım

Kural: sayılar, saatler, büyük harfle başlayan adlar ve tırnak içi metin aynen kalır (cevapla tutarlılık bozulmaz).
Değiştirilmiş soru kalite süzgecinden geçmezse özgün soru kalır.
"""
from __future__ import annotations

import random
import re

from .dialogs import clean_pair
from .komut_v2 import _typo

OPEN = {
    "genc": ["ya ", "abi bi şey sorucam, ", "bak şimdi, ", "hey orion ", "şey, ", "acil: ", ""],
    "orta": ["Merhaba Orion, ", "Bir sorum olacak: ", "Kusura bakma, ", "Orion, ", "Selam, ", "Pardon, ", ""],
    "yasli": ["Evladım, ", "Yavrum, ", "Orion yavrum, ", "Hayırlı günler, ", "Bana bir yardım et, ", ""],
}
CLOSE = {
    "genc": ["", "", " ya", " bi bakar mısın", " :)", " hadi"],
    "orta": ["", "", " Teşekkürler.", " Lütfen.", " Şimdiden sağ ol."],
    "yasli": ["", " Söyler misin acaba?", " Bir bakıver.", " Allah razı olsun.", " Gözüm iyi görmüyor da."],
}
# Cümle başında olup özel ad olmayan sözcükler (açılış eklenince küçük harfe iner)
STARTERS = {"bugün", "yarın", "bu", "şu", "bir", "ben", "benim", "kaç", "ne", "neden", "nasıl", "hangi", "pazarda", "merkezde",
            "kütüphanede", "kütüphaneden", "duydum", "komşum", "ödevimde", "evde", "mutfakta", "elektrikler", "sokağa", "sel",
            "otobüs", "okuyacak", "canım", "kitabı", "dolar", "euro", "sterlin", "gram", "çeyrek", "altın", "bitcoin",
            "ethereum", "kripto", "dün", "ligde", "milli", "son", "yeni", "şu", "yapay", "bilim", "en", "peki", "oradan",
            "hava", "gaz", "ocaktaki", "annem", "babam", "dedem", "toplantıya", "gecikme", "tutanağı", "ilanı", "kaç",
            "yan", "yıllık", "toplam", "alışveriş", "başlığı", "tek", "yalnız", "katalogda", "sevdiğin", "evet", "hayır",
            "emin", "ama", "yanılıyorsun", "o", "her", "tamam", "ilk", "pazarda", "sel", "kasabanın",
            "bulmaca", "oyun", "kelime", "harfleri", "karışık", "merkeze", "merkezdeyken", "oradaki", "puan", "seviye", "tek", "iki", "üç", "dört", "dış", "haydi", "dünkü", "bugünlük",
            "biraz", "oyun", "oyunu", "hangi", "durumumu", "çantamda", "dur", "bana",
            "sana", "hangisini", "geçenlerde", "duyuruyu", "şu", "bence", "yanlış", "çok", "o", "bayram", "yılbaşı"}
# Cümle başında da büyük kalan bilinen özel adlar (ilçe kasabaları, şehirler); satırın kendi adları vary_row'dan gelir
PROPER = {"Şafak", "Karabulak", "Kocabaş", "Akyamaç", "Ilıcak", "Yassıtaş", "Orion", "Türkiye", "İstanbul", "Ankara", "İzmir",
          "Bursa", "Antalya", "Trabzon", "Erzurum", "Konya", "Eskişehir", "Gaziantep", "Adana", "Samsun", "Kayseri", "Mersin",
          "Kapı"}
_BIGRAM = re.compile(r"(?=\b([A-ZÇĞİÖŞÜ][\wçğıöşüâ]* [A-ZÇĞİÖŞÜ][\wçğıöşüâ]*))")
_CAP = re.compile(r"(?<=[\w,;:] )[A-ZÇĞİÖŞÜ][\wçğıöşüâ]*")
FOLD = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
KEEP = re.compile(r"\d|'|\"")


def persona(age: int | None) -> str:
    if age is None:
        return "orta"
    return "genc" if age < 25 else "yasli" if age >= 65 else "orta"


def _lower_tr(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _protected(q: str) -> dict:
    """roughen'in dokunmayacağı sözcükler: sayılar, adlar (büyük harf), tırnak içi"""
    names = [w for w in re.findall(r"\w+", q) if w[:1].isupper()]
    return {"_": " ".join(names + re.findall(r"'([^']+)'", q))}


def _typos(rng: random.Random, s: str, keep: set[str]) -> str:
    """1-2 yazım hatası; sayı, ad ve kısa sözcüğe dokunmaz"""
    toks = s.split(" ")
    cand = [i for i, t in enumerate(toks) if len(re.sub(r"\W", "", t)) >= 4 and not KEEP.search(t)
            and re.sub(r"\W", "", t) not in keep and not t[:1].isupper()]
    for i in rng.sample(cand, min(len(cand), rng.choice([1, 1, 2]))):
        m = re.match(r"^(\W*)(\w+)(\W*)$", toks[i])
        if m:
            toks[i] = m.group(1) + _typo(rng, m.group(2)) + m.group(3)
    return " ".join(toks)


def row_names(texts) -> set[str]:
    """Satırda cümle ortasında büyük harfle geçen sözcükler: bunlar özel addır, cümle başında da büyük kalır"""
    out = {m.group(0) for t in texts if t for m in _CAP.finditer(t)}
    return out | {m.group(1) for t in texts if t for m in _BIGRAM.finditer(t)}  # "Fener Adası", "Ramazan Bayramı"


def _is_proper(w: str, proper: set[str], nxt: str = "") -> bool:
    """Açılıştan sonra büyük kalmalı mı? Kesmeli (Erzurum'a), kısaltma (TL), bilinen ya da satırda ad olarak geçen;
    iki sözcüklü ad (Fener Adası) satırın başka yerinde aynen geçiyorsa"""
    bare = w.strip("?,.!:;\"")
    if nxt and f"{bare} {re.sub(r'[^\wçğıöşüâÇĞİÖŞÜ]+$', '', nxt).split(chr(39))[0]}" in proper:
        return True
    if "'" in bare or "’" in bare or (len(bare) > 1 and bare.isupper()):
        return True
    return bare in PROPER or bare in proper


def vary(q: str, age: int | None, rng: random.Random, p: float = 0.7, proper: set[str] | None = None) -> str:
    """Kullanıcı sözünün kişiye göre başka bir söyleyişi; anlam ve sayılar aynı"""
    if rng.random() >= p or len(q) < 4:
        return q
    who = persona(age)
    core = q.strip()
    keep = set(_protected(core)["_"].split())
    if rng.random() < 0.2:
        core = _typos(rng, core, keep)
    op, cl = rng.choice(OPEN[who]), rng.choice(CLOSE[who])
    first, nxt = (core.split(" ", 2) + ["", ""])[:2]
    pr = proper or set()
    two = bool(nxt) and f"{first} {re.sub(r'[^\wçğıöşüâÇĞİÖŞÜ]+$', '', nxt)}" in pr  # "Altın Kale": STARTERS'tan önce
    if op and not two and (_lower_tr(first).strip("?,.!:") in STARTERS or not _is_proper(first, pr, nxt)):
        core = _lower_tr(core[:1]) + core[1:]  # açılıştan sonra cümle başı küçülür; özel ad (Kocabaş...) kalır
    if cl.strip() and cl.strip()[:1].isupper() and not core.endswith(("?", ".", "!")):
        core += "."
    s = op + core + cl
    if who == "genc":
        if rng.random() < 0.6 and not KEEP.search(s):
            s = _lower_tr(s)
        if rng.random() < 0.5:
            s = s.rstrip("?.!")
        if rng.random() < 0.5:
            s = re.sub(r"\bbir\b", "bi", s)
    elif rng.random() < 0.06 and not KEEP.search(s):
        s = s.translate(FOLD)
    return s


def vary_row(row: dict | None, age: int | None, rng: random.Random, p: float = 0.7) -> dict | None:
    """Satırdaki kullanıcı turlarını değiştirir (ilk tur p, sonrakiler p/2); süzgeçten geçmeyen tur özgün kalır"""
    if not row:
        return row
    turns = []
    proper = row_names([row.get("bilgi", "")] + [x for t in row["turns"] for x in t[1:]] + [t[0] for t in row["turns"][1:]])
    for i, (q, a) in enumerate(row["turns"]):
        nq = vary(q, age, rng, p if i == 0 else p / 2, proper)
        turns.append([nq if clean_pair(nq, a) else q, a])
    return {**row, "turns": turns}
