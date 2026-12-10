"""Veri denetimi (2026-12-10): eğitim setine kanıtlı kirli satır girmesin.

Atılan (kanıtlı) kusurlar:
  - bos: boş ya da yalnız boşluk cevap
  - sablon: doldurulmamış şablon artığı ("{ad}", "None", "nan", "undefined", "[object")
  - hesap: altın cevabın kendi yazdığı "a op b = c" işlemi tutmuyor (hesap_denetci; telefondaki denetçiyle aynı kural)
  - celiski: aynı Bilgi + aynı soru (tek turlu), cevaplarda bağdaşmayan sayılar (biri ötekinin alt kümesi değil) —
    hangisi doğru bilinmez, hepsi atılır
Yalnız ölçülen: ortuk — cevapta işlemi gösterilmeden yazılmış türetilmiş sayı payı (aile başına). Model en çok burada
yanılıyor ve telefondaki denetçi işlemsiz sayıyı düzeltemez; üretici açık işleme çevrildikçe düşmeli.
Hiçbir satır atılmazsa seçim eskisiyle birebir aynıdır (rastgele akış tüketilmez).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from .hesap_denetci import duzelt

SABLON = re.compile(r"\{[a-z_]+\}|\bNone\b|\bnan\b|\bundefined\b|\[object")
SAYI = re.compile(r"\d+(?:[.,]\d+)*")
SONUC = re.compile(r"[=≈]\s*(\d+(?:[.,]\d+)*)")
ISLEM = re.compile(r"\d+(?:[.,]\d+)*(?:\s*[+\-−×*/÷]\s*\d+(?:[.,]\d+)*)+")


def _pairs(r: dict) -> list[tuple[str, str]]:
    if "turns" in r:
        return [(t[0], t[1]) for t in r["turns"]]
    return [(r.get("q", ""), r.get("a", ""))]


def _nums(s: str) -> set[str]:
    return {x.replace(".", "").rstrip(",") for x in SAYI.findall(s)}


def kusur(r: dict) -> str | None:
    """Satırın kanıtlı kusuru (yoksa None)"""
    ctx = r.get("bilgi", "") or ""
    for q, a in _pairs(r):
        if not a or not a.strip():
            return "bos"
        if SABLON.search(f"{ctx} {q} {a}"):
            return "sablon"
        if duzelt(a, f"{ctx} {q}") != a:
            return "hesap"
        ctx += f" {q} {a}"
    return None


def ortuk(r: dict) -> tuple[int, int]:
    """(cevaptaki büyük sayı adedi, bunlardan bağlamda da '= x' sonucunda da olmayanların adedi)"""
    ctx, n, k = r.get("bilgi", "") or "", 0, 0
    for q, a in _pairs(r):
        ctx += f" {q}"
        # açık sayılar: bağlamda geçen, "= x"/"≈ x" sonucu ya da yazılı bir işlemin terimi olan
        have = _nums(ctx) | {x.replace(".", "") for x in SONUC.findall(a)} | {y for m in ISLEM.findall(a) for y in _nums(m)}
        for x in _nums(a):
            if len(x.replace(",", "")) < 2:
                continue
            n += 1
            k += x not in have
        ctx += f" {a}"
    return n, k


def ayikla(rows: list[dict]) -> tuple[list[dict], dict]:
    """Kanıtlı kirli satırları atar; (temiz satırlar, rapor)"""
    atilan, ornek = Counter(), {}
    why_of = [kusur(r) for r in rows]
    # çelişki yalnız kusursuz satırlar arasında aranır (hesabı yanlış satır doğrusunu da götürmesin)
    tek: dict[tuple[str, str], set] = defaultdict(set)
    for r, w in zip(rows, why_of):
        if w:
            continue
        p = _pairs(r)
        if len(p) == 1:
            tek[(r.get("bilgi", "") or "", p[0][0])].add(frozenset(x for x in _nums(p[0][1]) if len(x) >= 2))
    # biri ötekinin alt kümesiyse çelişki değil, söyleyiş farkıdır (biri ambulans süresini de söylüyor)
    celiski = {k for k, v in tek.items() if any(not (x <= y or y <= x) for x in v for y in v)}
    out = []
    for r, why in zip(rows, why_of):
        if why is None and celiski:
            p = _pairs(r)
            if len(p) == 1 and (r.get("bilgi", "") or "", p[0][0]) in celiski:
                why = "celiski"
        if why:
            atilan[why] += 1
            ornek.setdefault(why, {"kind": r.get("kind"), "satir": _pairs(r)[-1][1][:200]})
            continue
        out.append(r)
    fam_n, fam_k = Counter(), Counter()
    for r in out:
        n, k = ortuk(r)
        f = str(r.get("kind", "?")).split("-")[0]
        fam_n[f] += n
        fam_k[f] += k
    pay = {f: round(fam_k[f] / fam_n[f], 3) for f in fam_n if fam_n[f]}
    rapor = {"girdi": len(rows), "atilan": dict(atilan), "ornek": ornek,
             "ortuk_sayi_payi": dict(sorted(pay.items(), key=lambda x: -x[1])[:15])}
    return out, rapor
