"""Deney evreni · M03 yarım takip soruları ve değişen konuşma kapsamı (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M03).

Köy ↔ pazar minibüs çizelgesi (hafta içi, cuma, cumartesi; pazar sefer yok). Konuşmanın etkin durumu: gün, yön, sıra (ilk, son
ya da kaçıncı). Her yarım soru durumun YALNIZ bir alanını değiştirir, ötekiler korunur: "Dönüşte?" yön, "Peki cuma?" gün,
"Sonuncusu?" sıra, "Ondan sonraki?" / "Daha erken olanı?" sırayı bir kaydırır. "Ya öbürü?" iki alana da gidebildiği için Orion
sorar; cevap gelince devam eder. Aynı açılıştan dört farklı takip dizisi dört konuşma verir (tek ikiz grubu): aynı "Peki cuma?"
önceki tura göre farklı seferi sorar. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

GUNLER = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar")
CIZELGE = {"hafta içi": (0, 1, 2, 3), "cuma": (4,), "cumartesi": (5,)}
DIZI = (("yon", "gun:cuma", "sira:son"), ("sira:son", "gun:cuma", "yon"), ("gun:cumartesi", "sonra", "gun:pazar"),
        ("yon", "obur", "secim:1"))
N_TAKIP = 1


def _saat(dk: int) -> str:
    return f"{dk // 60:02d}.{dk % 60:02d}"


def cizelge(g: random.Random) -> dict:
    out = {}
    for ad in CIZELGE:
        for yon, bas in (("gidis", 6 * 60 + 30), ("donus", 8 * 60)):
            n = g.choice([3, 4]) if ad != "cumartesi" else 3
            t, liste = bas + g.randrange(0, 50, 10), []
            for _ in range(n):
                liste.append(t)
                t += g.randrange(100, 220, 10)
            out[(ad, yon)] = liste
    return out


def blok(gun: str) -> str | None:
    i = GUNLER.index(gun)
    return next((ad for ad, gs in CIZELGE.items() if i in gs), None)


def coz(w: dict, d: dict) -> int | None:
    """Etkin durumdaki seferin dakikası; o gün sefer yoksa ya da sıra taşarsa None"""
    b = blok(d["gun"])
    if b is None:
        return None
    liste = w["cizelge"][(b, d["yon"])]
    i = {"ilk": 0, "son": len(liste) - 1}.get(d["sira"], d["sira"])
    return liste[i] if isinstance(i, int) and 0 <= i < len(liste) else None


def _sira_ad(w, d) -> str:
    b = blok(d["gun"])
    liste = w["cizelge"][(b, d["yon"])] if b else []
    s = d["sira"]
    if s == "ilk" or s == 0:
        return "ilk"
    if s == "son" or (isinstance(s, int) and s == len(liste) - 1):
        return "son"
    return f"{s + 1}."


def cevap(w: dict, d: dict) -> str:
    gun = d["gun"] if d["gun"] != w["yarin"] else "yarın"
    t = coz(w, d)
    yer = "pazara" if d["yon"] == "gidis" else "pazardan"
    ne = "otobüs" if d["yon"] == "gidis" else "dönüş"
    if blok(d["gun"]) is None:
        return f"{d['gun'].capitalize()} günü sefer yok; çizelgede yalnız hafta içi, cuma ve cumartesi var."
    if t is None:
        return f"{gun.capitalize()} {yer} ondan sonra sefer yok; o günün sonuncusu bir önceki seferdi."
    gun = gun if gun == "yarın" else f"{gun} günü"
    return f"{gun.capitalize()} {yer} {_sira_ad(w, d)} {ne} {ek(_saat(t), 'DA')} kalkıyor."


def konusma(w: dict, dizi: tuple) -> list[tuple[str, str]]:
    d = {"gun": w["yarin"], "yon": "gidis", "sira": "ilk"}
    turns = [("Yarın pazara ilk otobüs kaçta?", cevap(w, d))]
    for adim in dizi:
        if adim == "yon":
            d = dict(d, yon="donus" if d["yon"] == "gidis" else "gidis")
            q = "Dönüşte?" if d["yon"] == "donus" else "Gidişte?"
        elif adim.startswith("gun:"):
            d = dict(d, gun=adim[4:])
            q = f"Peki {adim[4:]}?"
        elif adim == "sira:son":
            d = dict(d, sira="son")
            q = "Sonuncusu?"
        elif adim == "sonra":
            b = blok(d["gun"])
            n = len(w["cizelge"][(b, d["yon"])])
            i = {"ilk": 0, "son": n - 1}.get(d["sira"], d["sira"])
            d = dict(d, sira=i + 1)
            q = "Ondan sonraki?"
        elif adim == "obur":
            turns.append(("Ya öbürü?", "\"Öbürü\" ile gidişi mi, yoksa ikinci dönüş seferini mi kastediyorsun?"))
            continue
        elif adim.startswith("secim:"):
            d = dict(d, sira=int(adim[6:]))
            q = "İkinci seferi."
        turns.append((q, cevap(w, d)))
    return turns


def bilgi(w: dict) -> str:
    cz = w["cizelge"]
    yaz = lambda b: f"gidiş {', '.join(map(_saat, cz[(b, 'gidis')]))}; dönüş {', '.join(map(_saat, cz[(b, 'donus')]))}"
    return (f"{w['ad']}. {w['koy']} ↔ pazar minibüsü. Bugün {w['bugun']}. Hafta içi {yaz('hafta içi')}. "
            f"Cuma {yaz('cuma')}. Cumartesi {yaz('cumartesi')}. Pazar sefer yok.")


def dunya(o: Ortam) -> dict:
    g = o.g
    i = g.randrange(0, 3)  # bugün pazartesi–çarşamba: yarın hafta içi
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "koy": g.choice([x["name"] for x in o.towns]),
            "bugun": GUNLER[i], "yarin": GUNLER[i + 1], "cizelge": cizelge(g)}


def takip_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for k, dz in enumerate(DIZI):
        r = _row(bilgi(w), konusma(w, dz), "deney-takip")
        if not r:
            return []
        r["deney"] = f"takip/{k}"
        rows.append(r)
    return rows


def takip_rows(d: dict, n: int = N_TAKIP) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-takip"))
    out = []
    for _ in range(n):
        c = takip_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_takip")
    return out


def takip_sinavi(dunya_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-takip-sinavi-{seed}"))
    out = []
    for _ in range(dunya_sayisi):
        for r in takip_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-takip", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
