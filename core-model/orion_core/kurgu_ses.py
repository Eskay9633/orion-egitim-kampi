"""Sesli komut gürültüsü (2026-12-05; sahibin isteği: "İkisini de yap", fikir 5).

Telefonda komutların bir kısmı konuşma tanımadan (STT) gelir: noktalama yoktur, harfler küçüktür, "ııı", "şey" gibi
dolgu sözleri, takılan (tekrarlanan) kelimeler, bitişik yazılmış soru ekleri ("eklermisin"), "bi", "deil" gibi
söyleyiş biçimleri araya girer. Bu modül komut cümlesine bu gürültüyü ekler; ETİKET DEĞİŞMEZ: argüman değerleri
(not metni, başlık, aranan şey, liste adı) korunur, gürültü yalnız onların dışına düşer. Korunan değer bozulursa cümle
özgün hâliyle döner.

Komut beyni eğitimi şimdilik duraklatıldı (sahibin kararı); pay ORION_SES_FRAC ile açılır, varsayılan 0 (akış aynen kalır).
"""
from __future__ import annotations

import os
import random
import re

SES_FRAC = float(os.environ.get("ORION_SES_FRAC", "0") or 0)
FILLERS = ["ııı", "şey", "hani", "yani", "eee", "ıı şey"]
SAY = {"bir": "bi", "değil": "deil", "geliyor": "geliyo", "yapıyor": "yapıyo", "gidiyor": "gidiyo"}
QPART = re.compile(r"\b(\w+) (mısın|misin|musun|müsün|mı|mi|mu|mü)\b")
PUNCT = re.compile(r"[?!.,;:]+")


def _lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _values(args) -> list[str]:
    if isinstance(args, str):
        return [args] if args.strip() else []
    if isinstance(args, dict):
        return [v for x in args.values() for v in _values(x)]
    if isinstance(args, list):
        return [v for x in args for v in _values(x)]
    return []


def noisy(tr: str, args: dict, rng: random.Random) -> str:
    """Konuşma tanıma gürültülü söyleyiş; argüman değerleri aynen kalır"""
    keep = [v for v in _values({k: v for k, v in args.items() if k != "question"}) if v in tr]
    spans = [(m.start(), m.end()) for v in keep for m in re.finditer(re.escape(v), tr)]

    def free(i: int, j: int) -> bool:
        return not any(i < e and s < j for s, e in spans)

    # 1) noktalama ve büyük harf: korunan yerlerin dışında
    out, i = [], 0
    for s, e in sorted(spans) + [(len(tr), len(tr))]:
        if s < i:
            continue
        seg = tr[i:s]
        seg = PUNCT.sub("", seg) if rng.random() < 0.9 else seg
        seg = _lower(seg) if rng.random() < 0.9 else seg
        out.append(seg)
        out.append(tr[s:e])
        i = e
    s2 = "".join(out)
    words = s2.split()
    if not words:
        return tr
    # korunan sözcükler (yeniden hesap: yazım değişti, değerler aynı)
    prot = set()
    pos = 0
    for wi, w in enumerate(words):
        st = s2.index(w, pos)
        en = st + len(w)
        pos = en
        sp = [(m.start(), m.end()) for v in keep for m in re.finditer(re.escape(v), s2)]
        if any(st < e and s < en for s, e in sp):
            prot.add(wi)
    new = []
    for wi, w in enumerate(words):
        if wi not in prot and rng.random() < 0.12:
            new.append(rng.choice(FILLERS))
        if wi not in prot and w in SAY and rng.random() < 0.5:
            w = SAY[w]
        new.append(w)
        if wi not in prot and rng.random() < 0.06:
            new.append(w)  # takılma
    s3 = " ".join(new)
    if rng.random() < 0.4:
        s3 = QPART.sub(lambda m: m.group(1) + m.group(2) if all(m.group(0) not in v for v in keep) else m.group(0), s3)
    if rng.random() < 0.2:
        s3 = rng.choice(FILLERS) + " " + s3
    s3 = re.sub(r"\s+", " ", s3).strip()
    if any(v not in s3 for v in keep) or not s3:
        return tr
    return s3


def ses_example(cmd: str, tr: str, args: dict, rng: random.Random) -> tuple[str, str, dict]:
    """(komut, gürültülü cümle, argümanlar); ask'ta soru gürültülü cümlenin kendisidir"""
    s = noisy(tr, args, rng)
    if cmd == "ask" and "question" in args:
        args = dict(args, question=s)
    return cmd, s, args
