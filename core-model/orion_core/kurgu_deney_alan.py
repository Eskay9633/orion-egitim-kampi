"""Deney evreni · içerik alanları için ortak kalıp (ETKİN DEVİR 3. adım, 2026-12-30).

Her alan modülü yalnız kendi motorunu ve `kur(o, g) -> {koşul: (bilgi, turns)}` işlevini yazar; satır, ikiz grubu ve sınav
burada kurulur. Bir koşul satıra dönüşmezse (Bilgi uzun, temizlik süzgeci) bütün grup atılır: yarım ikiz olmaz.
"""
from __future__ import annotations

import random
from typing import Callable

from .cesitlilik import ikiz_ekle
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

YEDEK = ("Defne", "Kaan", "Sevgi", "Umut", "Yaren", "Barış", "Ilgaz", "Mina")  # ilçede yeterli kişi yoksa


def adlar(o: Ortam, g: random.Random, n: int) -> list[str]:
    havuz = list(dict.fromkeys(k.split()[0] for k in o.kisiler))
    havuz += [y for y in YEDEK if y not in havuz]
    return g.sample(havuz, n)


def yer(o: Ortam, g: random.Random) -> str:
    return g.choice(S_DUNYA_E if o.sinav else DUNYA_E)


def saat(dk: int) -> str:
    return f"{dk // 60:02d}.{dk % 60:02d}"


Kur = Callable[[Ortam, random.Random], dict]


def ikiz(o: Ortam, tur: str, kur: Kur) -> list[dict]:
    rows = []
    for k, (b, t) in kur(o, o.g).items():
        r = _row(b, t, f"deney-{tur}")
        if not r:
            return []
        r["deney"] = f"{tur}/{k}"
        rows.append(r)
    return rows if len(rows) >= 2 else []


def satirlar(d: dict, tur: str, kur: Kur, n: int = 1) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-{tur}"))
    out = []
    for _ in range(n):
        c = ikiz(o, tur, kur)
        if c:
            ikiz_ekle(out, c, d, f"kurgu_deney_{tur}")
    return out


def sinav(tur: str, kur: Kur, alan: str = "akil", olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-{tur}-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in ikiz(o, tur, kur):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": alan, "tur": f"deney-{tur}", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
