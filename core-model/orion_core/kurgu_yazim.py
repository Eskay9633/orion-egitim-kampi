"""Gerçek kullanıcı yazımı (2026-12-10; sahibin isteği "bunun dışında kalan her şeyi yap", simülasyon fikri 3).

Telefonda insanlar kurgu kasabalıları gibi düzgün yazmaz: "slm", "nbr", "tmm", "yrn", Türkçe harfsiz klavye
("nasilsin"), bitişik soru eki ("yaparmısın"), "geliyo", harf kayması ("hesapal"), noktalama ve büyük harf yok.
Bu modül kurgu satırlarının bir kısmında YALNIZ KULLANICI turlarını böyle yazar; cevap (Orion) aynen kalır —
model bozuk yazıyı anlayıp düzgün cevap vermeyi öğrenir.

Korunan (dokunulmaz) sözcükler: rakam içeren her şey (saat, tutar, tarih), büyük harfle başlayan sözcük (ad, yer),
harf dışı işaret içeren belirteç (#renk, adres, e-posta, "İş:" satırı). Bilgi satırı ve cevap değişmez.
Satıra "yazim": true yazılır; Sınav Salonu bu satırları sınava almaz (karne oturumlar arası karşılaştırılabilir kalsın).
Pay ORION_YAZIM_FRAC (varsayılan 0,06); kendi tohumuyla, ortak rastgele akışı tüketmez.
"""
from __future__ import annotations

import os
import random
import re

from .dialogs import clean_pair

YAZIM_FRAC = float(os.environ.get("ORION_YAZIM_FRAC", "0.06") or 0)

# Sözcük/öbek kısaltmaları (gerçek mesajlaşma dili); önce uzun öbekler
ABBR = [("teşekkür ederim", "tşk ederim"), ("ne haber", "nbr"), ("bir şey", "bişey"), ("ne yapıyorsun", "napıyosun"),
        ("merhaba", "mrb"), ("selam", "slm"), ("tamam", "tmm"), ("yarın", "yrn"), ("teşekkürler", "tşk"),
        ("lütfen", "ltf"), ("değil", "diil"), ("şimdi", "şmdi"), ("geliyor", "geliyo"), ("gidiyor", "gidiyo"),
        ("yapıyor", "yapıyo"), ("biliyor", "biliyo"), ("istiyorum", "istiyom"), ("bilmiyorum", "bilmiyom"),
        ("bir", "bi"), ("nasılsın", "nslsn"), ("görüşürüz", "grşz")]
FOLD = str.maketrans("şçğıöü", "scgiou")
QPART = re.compile(r"\b([a-zçğıöşü]+) (mısın|misin|musun|müsün|mı|mi|mu|mü)\b")
WORD = re.compile(r"^[a-zçğıöşüâîû]+[?!.,]*$")


def _plain(w: str) -> bool:
    """Bozulabilir sözcük: küçük harfle başlar, yalnız harf (sonda noktalama olabilir), rakam yok"""
    return bool(WORD.match(w))


def _typo(w: str, rng: random.Random) -> str:
    core = w.rstrip("?!.,")
    tail = w[len(core):]
    if len(core) < 4:
        return w
    i = rng.randrange(1, len(core) - 1)
    op = rng.random()
    if op < 0.4:  # komşu iki harf yer değiştirir
        core = core[:i] + core[i + 1] + core[i] + core[i + 2:]
    elif op < 0.75:  # harf düşer
        core = core[:i] + core[i + 1:]
    else:  # harf iki kez basılır
        core = core[:i] + core[i] + core[i:]
    return core + tail


def yazim(q: str, rng: random.Random) -> str:
    """Kullanıcı cümlesinin telefon yazımı; korunan sözcükler aynen kalır"""
    words = q.split()
    if not words:
        return q
    s = " ".join(words)
    # Türkçe küçültme: "I" → "ı", "İ" → "i" (Python'un lower()'ı "Ilgaz"ı "ilgaz" yapıp adı başka ada çeviriyordu)
    bas = {"I": "ı", "İ": "i"}.get(s[:1], s[:1].lower())
    low = bas + s[1:] if s[:1].isalpha() and not _name_start(words) else s
    out = []
    fold = rng.random() < 0.35  # Türkçe harfsiz klavye: bütün mesajda
    for i, w in enumerate(low.split()):
        if _plain(w):
            # büyük harfle başlayan ilk sözcük (çoğu kez ad) küçülebilir ama harfi bozulmaz: "Defne" → "defe" başka kişiyi anlatırdı
            if rng.random() < 0.07 and not (i == 0 and words[0][:1].isupper()):
                w = _typo(w, rng)
            if fold:
                w = w.translate(FOLD)
        out.append(w)
    t = " ".join(out)
    for a, b in ABBR:
        if rng.random() < 0.6:
            t = re.sub(rf"(?<![\w]){re.escape(a)}(?![\w])", b, t)
            if fold:
                t = re.sub(rf"(?<![\w]){re.escape(a.translate(FOLD))}(?![\w])", b.translate(FOLD), t)
    if rng.random() < 0.4:
        t = QPART.sub(lambda m: m.group(1) + m.group(2), t)
    if rng.random() < 0.6:
        t = re.sub(r"[.!]+$", "", t)
    if rng.random() < 0.3:
        t = t.replace("?", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t or q


def _name_start(words: list[str]) -> bool:
    """Cümle bir adla başlıyorsa (ikinci harften sonra da büyük harf yok ama sözcük özel ad gibi) büyük harf korunur.
    Basit kural: ilk sözcük kesme işaretli ("Ayşe'ye") ya da yalnız harf ve ikinci sözcük de büyük harfle başlıyorsa."""
    w = words[0]
    return "'" in w or "’" in w or (len(words) > 1 and words[1][:1].isupper())


def _protected_ok(q: str, t: str) -> bool:
    """Korunan belirteçler (rakamlı, büyük harfli, işaretli) aynen geçmiş olmalı"""
    keep = [w for w in q.split()[1:] if not _plain(w.lower()) or w[:1].isupper() or any(c.isdigit() for c in w)]
    return all(k.rstrip("?!.,") in t for k in keep)


def uygula(rows: list[dict], seed: str, frac: float | None = None) -> list[dict]:
    """Satırların frac kadarında kullanıcı turlarını telefon yazımıyla değiştirir (yeni liste; girdi değişmez)"""
    frac = YAZIM_FRAC if frac is None else frac
    if frac <= 0:
        return rows
    g = random.Random(f"{seed}-yazim")
    out = []
    for r in rows:
        if g.random() >= frac or not r.get("turns") or r.get("kind", "").startswith(("kopru", "acil", "telefon", "yazi")):
            # telefon/yazi kendi yazım bozulmasını kendisi yapar (iş argümanı ve alıntı metin aynen kalmalı)
            out.append(r)  # köprü ("İş:" çağrısının kaynağı) ve acil satırları düzgün kalır
            continue
        turns = []
        for q, a in r["turns"]:
            t = yazim(q, g)
            # Kavanozda ilk istekten sonraki kullanıcı metni puanlanan yanıttır.
            if (turns and r.get("kind", "").startswith("kavanoz-")) or t == q or not _protected_ok(q, t) or clean_pair(t, a) is None:
                t = q
            turns.append([t, a])
        out.append({**r, "turns": turns, "yazim": True} if turns != r["turns"] else r)
    return out
