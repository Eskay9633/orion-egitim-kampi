"""Dayanıklılık dersleri (2026-12-19, O8 öz sınav karnesi; sahibin onayı: "dört düzeltmeyi uygula").

O8'de sınavın %60'ı ilk kez yeni bakıştı (aynı olgu, eğitimde olmayan biçim). Çapa 0,83, yeni bakış 0,75; fark beş
ajanda büyük: David 0,90/0,59, Lexi 0,83/0,60, Maya 0,87/0,68, Leo 0,94/0,78, Luna 0,92/0,76 (kalıp ezberi). Soru
tiplerinde en zayıfı "dağıtıcı" (Bilgi'ye ilgisiz cümle) 0,69. Bu modül iki dönüşümle aynı satırların kopyasını kurar;
cevap DEĞİŞMEZ, yalnız soruluş ve Bilgi değişir:

  ağız       soru başka bir kasabalının ağzından ya da ek bir istekle sorulur. Ağızlar burada yazılır ve sınavın yeni bakış
             kalıplarıyla (yeni_bakis.KALIPLAR) çakışmaz; çakışmayı test bağlar (çakışırsa sınav ölçtüğünü ezberletir).
  dağınık    Bilgi'ye başka aileden, cevaptaki hiçbir sayıyı içermeyen bir cümle eklenir: doğru olguyu seçmek.

Tür adı "<tür>-dayan": aile payı ve ajan karnesi aynı aileye gider; Sınav Salonu bu türleri sınava koymaz (karne
oturumdan oturuma karşılaştırılabilir kalsın). Tohum satırın kendi metninden: ortak rastgele akış tüketilmez.
"""
from __future__ import annotations

import random
import re
import zlib

# O8 karnesinde çapa − yeni bakış farkı ≥ 0,15 olan ajanlar
AGIZ_AJAN = ("david", "lexi", "maya", "leo", "luna")
AGIZ_FRAC = 0.35   # bu ajanların satırlarından ağız kopyası
DAGINIK_FRAC = 0.08  # bütün Bilgi'li satırlardan dağınık kopya
MAX_BILGI = 320 - len("Bilgi: ")
# 2026-12-20: seçimde "-dayan" türü aslının kredisinin bu katını alır. Pay yokken (O9 öncesi uzun koşu) kopya türü
# aslıyla eşit sayıldı ve dolu ailelerin yarısını aldı (200 000'in 72 827'si): olgu çeşitliliği yarıya iniyordu.
# 0,25 → dolu ailede kopya ≈ %20; olgular aslından gelir, kopya yalnız soruluşu çeşitlendirir.
DAYAN_PAY = 0.25

# Kasabalının ağzı: kim soruyor. (yeni_bakis.SORAN/CERCEVE/DOLAYLI ile aynı söz YOK; test bağlar.)
AGIZ_ON = ["Bakkal Hüsnü merak etmiş, {q}", "Muhtarlıktan arıyorlar: {q}", "Kızım ödevi için öğrenmek istiyor; {q}",
           "Kahvede konu açıldı, {q}", "Kooperatiften Nazmiye Hanım sordu: {q}", "Pazarcı Recep'in sorusu: {q}",
           "Okul müdürü öğrenmek istedi; {q}", "Belediyeden not düştüler: {q}", "Dedem sürekli soruyor, {q}",
           "Yeni taşınan komşumuz merak ediyor: {q}", "Minibüs şoförü sordu, {q}", "Eczacı Nurten Hanım'ın sorusu: {q}"]
AGIZ_SON = ["{q} Kısa cevap yeter.", "{q} Hesabı da yaz.", "{q} Neye dayandığını da ekle.", "{q} Önce sonucu söyle.",
            "{q} Sade anlat.", "{q} Sayıları atlamadan."]


def _seed(r: dict, tag: str) -> random.Random:
    return random.Random(zlib.crc32((tag + (r.get("bilgi") or "") + r["kind"]).encode("utf-8")))


def _agent_of(kind: str) -> str | None:
    from .oz_sinav import ALAN_AJAN  # geç içe aktarma: oz_sinav kurgu'yu içe aktarmaz ama döngü riski olmasın
    parts = kind.split("-")
    for i in range(len(parts), 0, -1):
        a = ALAN_AJAN.get("-".join(parts[:i]))
        if a:
            return a
    return None


def _low(q: str) -> str:
    return q[:1].lower() + q[1:] if q[:1].isupper() and not q[1:2].isupper() else q


def _copy(r: dict, **kw) -> dict:
    # ikiz kimliği kopyalanmaz: kopya tek başına bir satırdır (yoksa ikizin seçim birimi 3 satır olur, hiç seçilmez)
    x = {k: v for k, v in r.items() if k not in ("turns", "q", "a", "ikiz_id", "ikiz_adet", "block19")}
    x.update(kw)
    x["kind"] = r["kind"] + "-dayan"
    x["training_allowed"] = True
    return x


def _ask(r: dict) -> tuple[list[list[str]], int] | None:
    """(turlar, ilk kullanıcı turunun sırası) — tek turlu satır da turlara çevrilir"""
    if "q" in r and "a" in r:
        return [[r["q"], r["a"]]], 0
    if r.get("turns"):
        return [list(t) for t in r["turns"]], 0
    return None


def agiz_row(r: dict) -> dict | None:
    t = _ask(r)
    if not t:
        return None
    turns, i = t
    g = _seed(r, "agiz")
    q = turns[i][0].strip()
    if not q or len(q) > 220:
        return None
    if g.random() < 0.6:
        f = g.choice(AGIZ_ON)
        q2 = f.format(q=_low(q) if (", {q}" in f or "; {q}" in f) else q)
    else:
        q2 = g.choice(AGIZ_SON).format(q=q if q.endswith(("?", ".", "!")) else q + "?")
    turns[i] = [q2, turns[i][1]]
    return _copy(r, turns=turns)


_CUMLE = re.compile(r"(?<=[^\d\s][.!?])\s+(?=[A-ZÇĞİÖŞÜ\d\"«])")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def daginik_row(r: dict, pool: list[str]) -> dict | None:
    b = (r.get("bilgi") or "").strip()
    t = _ask(r)
    if not b or not t or not pool:
        return None
    turns, _ = t
    nums = set(_NUM.findall(" ".join(a for _, a in turns)))
    g = _seed(r, "daginik")
    for _ in range(8):
        s = g.choice(pool)
        if s in b or set(_NUM.findall(s)) & nums:
            continue
        b2 = b if b.endswith((".", "!", "?")) else b + "."
        new = f"{b2} {s}" if g.random() < 0.5 else f"{s} {b2}"
        if len(new) <= MAX_BILGI:
            return _copy(r, bilgi=new, turns=turns)
    return None


def _sentences(rows: list[dict]) -> dict[str, list[str]]:
    """aile → o ailenin Bilgi'lerinden kısa, kendi içinde anlamlı son cümleler"""
    out: dict[str, list[str]] = {}
    for r in rows:
        b = r.get("bilgi") or ""
        # Son cümle: "3. gün" gibi sıra sayısından sonra bölünmez (önceden "gün: Yeni bir vatandaş doğdu" gibi kesik cümle çıkıyordu)
        s = _CUMLE.split(b.strip())[-1].strip().rstrip(".")
        if 20 <= len(s) <= 110 and s[:1].isupper():
            out.setdefault(r["kind"].split("-")[0], []).append(s + ".")
    return out


def dayanik_rows(rows: list[dict]) -> list[dict]:
    sents = _sentences(rows)
    fams = sorted(sents)
    out = []
    for r in rows:
        k = r.get("kind") or ""
        if k.endswith(("-oku", "-dayan")) or k.startswith(("motor-", "kopru", "telefon-", "yazi-", "kayit-", "akil-", "oz-", "basamak-", "dunya-", "deney-")) or r.get("yazim"):
            continue
        g = _seed(r, "secim")
        if _agent_of(k) in AGIZ_AJAN and g.random() < AGIZ_FRAC:
            x = agiz_row(r)
            if x:
                out.append(x)
        if r.get("bilgi") and g.random() < DAGINIK_FRAC:
            fam = k.split("-")[0]
            others = [f for f in fams if f != fam]
            if others:
                x = daginik_row(r, sents[g.choice(others)])
                if x:
                    out.append(x)
    return out
