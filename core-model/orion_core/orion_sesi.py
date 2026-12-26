"""Tek ses: cevapta yalnız Orion konuşur (sahibin kararı 2026-12-24: uzman adları ve masa/motor sözü cevaptan kalktı;
2026-12-25: "kasaba kalıplarını da ayıkla").

Kural geneldir, konuya özel cümle yazılmaz:
- Cevaptaki "Ad › Rol: " etiketi düşer (araç içeride çalışır, sahibe Orion söyler). Bilgi satırı DEĞİŞMEZ: telefonun
  köprü biçimi ("Sonuç: Chloe › calc.eval: …", "Asistan › Hafıza: …") aynen kalır, beyin onu okumayı öğrenir.
- Kasabanın para birimi "kese" sayının yanında gerçek birime ("lira") döner; ek ünlü uyumuyla çevrilir. Kurgu evrenleri
  (aile `evren`) kendi dünyasının parasını kullanır, dokunulmaz.
- Okuma ikizlerinde ve Lumo sözlerinde ad VERİDİR (kim hazırlıyor sorusu, Vera dergisi): o aileler atlanır.
"""
from __future__ import annotations

import re

AJANLAR = ["Emma", "Zoe", "Sophia", "Lexi", "Vera", "Chloe", "EK BOT", "Leo", "Nora", "Iris", "Jack", "David", "Luna", "Maya",
           "Grace", "Mike"]
_AD = "|".join(re.escape(a) for a in AJANLAR)
_ETIKET = re.compile(rf"\b(?:{_AD}) › [^:.;|\n›]{{1,32}}?: ")
_SONUC = re.compile(rf"\b(?:{_AD}) › [^:.;|\n›]{{1,32}}? sonucunu")
_KESE = re.compile(r"(\d)(\s+)kese(\w*)")
_KISI = "|".join(re.escape(a) for a in AJANLAR if a != "EK BOT")  # EK BOT görünen uygulamadır, adı kalır
_EKLI = re.compile(rf"\b({_KISI})'(nın|nin|ın|in|un|ün|nun|nün|ya|ye|a|e|dan|den|tan|ten|yı|yi|ı|i|yu|yü|u|ü)\b")
_YALIN = re.compile(rf"(?<![›\w'])({_KISI})(?![\w'›])(?! ›)")
_EK = {"nın": "ın", "nin": "ın", "ın": "ın", "in": "ın", "un": "ın", "ün": "ın", "nun": "ın", "nün": "ın", "ya": "a", "ye": "a",
       "a": "a", "e": "a", "dan": "tan", "den": "tan", "tan": "tan", "ten": "tan", "yı": "ı", "yi": "ı", "ı": "ı", "i": "ı",
       "yu": "ı", "yü": "ı", "u": "ı", "ü": "ı"}
_ADLI = re.compile(rf"(?<![›\w])(?:{_AD})(?!\w| ›)")
_UYUM = str.maketrans("eiöü", "aıou")
# ad VERİ olan aileler (soru "kim" diye sorar ya da görünen bölüm adıdır)
ATLA = ("ters", "sayfa", "madde", "lumo", "evren")


def _buyut(s: str) -> str:
    return s[:1].upper() + s[1:]


def cevap(a: str) -> str:
    a = _SONUC.sub("Aracın sonucunu", a)
    out, i = [], 0
    for m in _ETIKET.finditer(a):
        out.append(a[i:m.start()])
        i = m.end()
        bas = not "".join(out).strip() or "".join(out).rstrip()[-1:] in ".!?:|\n"
        if bas and i < len(a):
            a = a[:i] + _buyut(a[i:])
    out.append(a[i:])
    return _arac("".join(out))


def _arac(a: str) -> str:
    """Etiket dışında kalan uzman adı: işi yapan Orion'un aracıdır ("Chloe hesapladı" → "aracım hesapladı")"""
    def ek(m):
        e = _EK[m.group(2)]
        return {"ın": "aracımın", "a": "aracıma", "tan": "aracımdan", "ı": "aracımı"}[e]
    a = _EKLI.sub(ek, a)
    a = _YALIN.sub("aracım", a)
    a = re.sub(r"\b([Aa]racım)(ın)? motoru(nun|na|yla)?\b", lambda m: m.group(1) + {None: "", "nun": "ın", "na": "a", "yla": "la"}[m.group(3)], a)
    return re.sub(r"(^|[.!?:]\s+|\|\|\s+|\n)(aracım)", lambda m: m.group(1) + "Aracım", a)


def para(s: str) -> str:
    return _KESE.sub(lambda m: f"{m.group(1)}{m.group(2)}lira{m.group(3).translate(_UYUM)}", s)


def uygula(rows: list[dict]) -> list[dict]:
    for r in rows:
        fam = r["kind"].split("-")[0]
        if fam in ATLA:
            continue
        if r.get("bilgi"):
            r["bilgi"] = para(r["bilgi"])
        if "turns" in r:
            r["turns"] = [[para(q), cevap(para(a))] for q, a in r["turns"]]
        else:  # tek turlu eski biçim (q/a)
            r["q"], r["a"] = para(r.get("q") or ""), cevap(para(r.get("a") or ""))
    return rows


def adli(a: str) -> list[str]:
    """Cevapta etiket dışında kalan uzman adları (ölçüm için)"""
    return [x for x in _ADLI.findall(a) if x != "EK BOT"]  # EK BOT görünen uygulamanın adıdır
