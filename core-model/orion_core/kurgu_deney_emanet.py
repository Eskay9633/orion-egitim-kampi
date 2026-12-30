"""Deney evreni · İ05 kayıp eşya: iki benzer çantada sahip, son teslim alan ve gerçek yer ayrı (ETKİN DEVİR 3. adım,
2026-12-30; 02 belgesi İ05).

Kurgu emanet dolabı. İki aynı renk çanta, fiş numarasıyla bırakılır. Motor olay olay yürür: her çantanın sahibi değişmez,
yeri ve elinde tuttuğu kişi değişir; görevli yanlış numarayı verebilir; numarası yazılmayan teslimde hangi çantanın gittiği
bilinemez (Orion uydurmaz, iki ihtimali söyler). Dört koşul tek ikiz grubunda. Yalnız kurgu.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

RENK = ("mavi", "siyah", "yeşil", "gri", "kırmızı")
ESYA = ("sırt çantası", "spor çantası", "bez çanta", "valiz")
KOSUL = ("dogru", "yanlis", "numarasiz", "duzeltildi")


def yurut(olaylar: list[tuple]) -> dict:
    """olaylar: ("birak", no, sahip) | ("ver", no|None, kisi) | ("geri", no, kisi). Döner: no → yer ('emanet' | kişi | '?')"""
    yerler, belirsiz = {}, []
    for o in olaylar:
        if o[0] == "birak":
            yerler[o[1]] = "emanet"
        elif o[0] == "ver":
            if o[1] is None:
                adaylar = [n for n, y in yerler.items() if y == "emanet"]
                belirsiz.append((o[2], adaylar))
                for n in adaylar:
                    yerler[n] = "?"
            else:
                yerler[o[1]] = o[2]
        elif o[0] == "geri":
            yerler[o[1]] = "emanet"
    return {"yer": yerler, "belirsiz": belirsiz}


def _kur(o, g: random.Random) -> dict:
    a, b = adlar(o, g, 2)
    renk, esya = g.choice(RENK), g.choice(ESYA)
    w = yer(o, g)
    n1, n2 = g.sample(range(11, 60), 2)
    out = {}
    for k in KOSUL:
        ol = [("birak", n1, a), ("birak", n2, b)]
        if k == "dogru":
            ol.append(("ver", n1, a))
        elif k == "yanlis":
            ol.append(("ver", n2, a))
        elif k == "numarasiz":
            ol.append(("ver", None, a))
        else:
            ol += [("ver", n2, a), ("geri", n2, a), ("ver", n1, a)]
        out[k] = (_bilgi(w, a, b, renk, esya, n1, n2, ol), _konusma(a, b, n1, n2, ol))
    return out


def _bilgi(w, a, b, renk, esya, n1, n2, ol) -> str:
    s = []
    for o in ol[2:]:
        if o[0] == "ver":
            s.append(f"görevli {o[2]} adlı kişiye {o[1]} numarayı verdi" if o[1] else
                     f"görevli {o[2]} adlı kişiye bir {renk} {esya} verdi, numara yazılmadı")
        else:
            s.append(f"{o[2]} {o[1]} numarayı geri getirdi")
    return (f"{w}. Emanet defteri: {a} {renk} {esya} bıraktı, fiş {n1}; {b} aynı renk {esya} bıraktı, fiş {n2}. "
            f"Sonra: {'; '.join(s)}. {b} henüz gelmedi.")


def _konusma(a, b, n1, n2, ol) -> list[tuple[str, str]]:
    s = yurut(ol)
    y = s["yer"]
    q1 = f"{ek(a, '(n)In')} çantası şu an nerede?"
    q2 = f"{ek(a, '(n)In')} elindeki çanta kimin?"
    q3 = f"{b} gelirse ne alır?"
    if s["belirsiz"]:
        return [(q1, f"Kesin bilemiyorum. Görevli {ek(a, '(y)A')} bir çanta verdi ama numarası yazılmadı; {n1} numara da olabilir, "
                     f"{n2} numara da. Biri {ek(a, '(n)DA')}, öbürü dolapta."),
                (q2, f"Bilinmiyor: elindeki çantanın numarasına bakması gerekir. Numara {n1} ise kendisinin, {n2} ise "
                     f"{ek(b, '(n)In')}."),
                (q3, f"Dolapta kalan tek çantayı alır; o çanta ancak {a} elindeki çantanın numarasına bakınca belli olur.")]
    if y[n1] == a:
        return [(q1, f"Kendisinde: görevli {n1} numaralı çantayı, yani {ek(a, '(n)In')} kendi çantasını verdi."
                 + (" Önce yanlışlıkla verilen {0} numara geri getirildi.".format(n2) if len(ol) > 3 else "")),
                (q2, f"Kendisinin: {n1} numaralı fiş onun."),
                (q3, f"Kendi çantasını alır: {n2} numara hâlâ dolapta.")]
    return [(q1, f"Hâlâ emanet dolabında: {n1} numara verilmedi. Görevli {ek(a, '(y)A')} {n2} numarayı verdi."),
            (q2, f"{ek(b, '(n)In')}: {n2} numaralı fiş {ek(b, '(n)In')}. Çantalar aynı renk olduğu için karışmış."),
            (q3, f"Dolapta {ek(b, '(n)In')} çantası yok, {ek(a, '(n)In')} çantası duruyor. {n2} numarayı {a} geri "
                 f"getirmeden {b} kendi çantasını alamaz.")]


def emanet_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "emanet", _kur, n)


def emanet_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("emanet", _kur, "akil", olay_sayisi, seed)
