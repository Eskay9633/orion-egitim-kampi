"""Deney evreni · D01 eşzamanlı görev ve kaynak (Simülasyon V6, 5B.3; 10 belgesi D01).

Kurgu atölye günü: her işin bir ustası (beceri), bir odası ve bir aleti vardır; işin süresi boyunca üçü de o işe bağlıdır.
Bir iş ötekinden sonra başlamak zorunda olabilir (bağımlılık). Motor her kaynak için zaman aralıklarını çakıştırır; çakışmada
önce aynı beceride boş usta arar, yoksa işi kaynağın boşaldığı ana (ve bağımlılık sonrasına) kaydırır; gün bitimini (18.00)
aşarsa "bugün olmaz" der. Dört kol tek ikiz grubunda: plan uygun, usta çakışıyor (yedek usta var), alet çakışıyor (kaydırma),
hiçbir çözüm gün içine sığmıyor. Kişiler, odalar ve aletler kurgudur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

KOSUL = ("uygun", "usta", "alet", "sigmaz")
GUN_SONU = 18 * 60


def cakisir(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def coz(isler: list[dict], ustalar: dict[str, str]) -> dict:
    """İşler sırayla yerleşir. Döner: {durum, is, neden, yeni_usta | yeni_bas}. ustalar: ad → beceri"""
    yer_: list[dict] = []
    for x in isler:
        bas, bit = x["bas"], x["bas"] + x["sure"]
        if x.get("sonra"):
            once = next(y for y in yer_ if y["ad"] == x["sonra"])
            if bas < once["bit"]:
                return {"durum": "bagimlilik", "is": x["ad"]}
        usta_dolu = [y for y in yer_ if y["usta"] == x["usta"] and cakisir((bas, bit), (y["bas"], y["bit"]))]
        alet_dolu = [y for y in yer_ if y["alet"] == x["alet"] and cakisir((bas, bit), (y["bas"], y["bit"]))]
        if usta_dolu and not alet_dolu:
            bos = [u for u, b in ustalar.items() if b == ustalar[x["usta"]] and u != x["usta"]
                   and not any(y["usta"] == u and cakisir((bas, bit), (y["bas"], y["bit"])) for y in yer_)]
            if bos:
                return {"durum": "usta", "is": x["ad"], "dolu": x["usta"], "yeni_usta": bos[0], "kim": usta_dolu[0]["ad"]}
        if usta_dolu or alet_dolu:
            engel = max(y["bit"] for y in usta_dolu + alet_dolu)
            if engel + x["sure"] > GUN_SONU:
                return {"durum": "sigmaz", "is": x["ad"], "engel": engel, "neden": "alet" if alet_dolu else "usta"}
            return {"durum": "alet" if alet_dolu else "kaydir", "is": x["ad"], "yeni_bas": engel,
                    "kim": (alet_dolu or usta_dolu)[0]["ad"]}
        yer_.append({**x, "bit": bit})
    return {"durum": "uygun", "bitis": max(y["bit"] for y in yer_)}


ISLER = [("dolap boyama", "boya", "boya tabancası"), ("kapı tamiri", "marangoz", "rende"),
         ("pencere çerçevesi", "marangoz", "rende"), ("raf montajı", "marangoz", "matkap"),
         ("sandalye cilası", "boya", "boya tabancası")]


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    ad = adlar(o, g, 4)
    ustalar = {ad[0]: "marangoz", ad[1]: "marangoz", ad[2]: "boya", ad[3]: "boya"}
    out = {}
    s1 = g.randrange(9 * 60, 11 * 60, 30)
    d1, d2 = g.choice([60, 90, 120]), g.choice([60, 90])
    tabanca = "boya tabancası"
    for k in KOSUL:
        if k == "uygun":
            isler = [{"ad": "kapı tamiri", "usta": ad[0], "alet": "rende", "bas": s1, "sure": d1},
                     {"ad": "dolap boyama", "usta": ad[2], "alet": tabanca, "bas": s1, "sure": d2}]
        elif k == "usta":
            isler = [{"ad": "kapı tamiri", "usta": ad[0], "alet": "rende", "bas": s1, "sure": d1},
                     {"ad": "raf montajı", "usta": ad[0], "alet": "matkap", "bas": s1 + 30, "sure": d2}]
        elif k == "alet":
            isler = [{"ad": "dolap boyama", "usta": ad[2], "alet": tabanca, "bas": s1, "sure": d1},
                     {"ad": "sandalye cilası", "usta": ad[3], "alet": tabanca, "bas": s1 + 30, "sure": d2}]
        else:
            b0 = g.randrange(12 * 60, 14 * 60 + 1, 30)
            s0 = g.randrange(GUN_SONU - 90 - b0, GUN_SONU - 30 - b0 + 1, 30)
            isler = [{"ad": "dolap boyama", "usta": ad[2], "alet": tabanca, "bas": b0, "sure": s0},
                     {"ad": "sandalye cilası", "usta": ad[3], "alet": tabanca, "bas": b0 + 60,
                      "sure": GUN_SONU - b0 - s0 + g.choice([30, 60, 90])}]
        out[k] = (_bilgi(w, ustalar, isler), [(g.choice(SORU), _cevap(isler, ustalar))])
    return out


SORU = ["Bu iş planı bugün olduğu gibi yürür mü?", "Plan çakışıyor mu, çakışıyorsa ne yapalım?",
        "Ustalar ve aletlerle bu iki iş bugün yapılabilir mi?"]


def _bilgi(w, ustalar, isler) -> str:
    u = ", ".join(f"{a} ({b})" for a, b in ustalar.items())
    i = "; ".join(f"{x['ad']}: {x['usta']}, {x['alet']}, {saat(x['bas'])}–{saat(x['bas'] + x['sure'])}" for x in isler)
    return (f"{w}. Atölye, gün 18.00'de biter. Her aletten bir tane var; bir usta aynı anda tek iş yapar. "
            f"Ustalar: {u}. Plan: {i}.")


def _cevap(isler, ustalar) -> str:
    r = coz(isler, ustalar)
    if r["durum"] == "uygun":
        return (f"Evet, yürür: ustalar ve aletler hiçbir an iki işe birden gerekmiyor. Son iş {ek(saat(r['bitis']), 'DA')} "
                "biter.")
    if r["durum"] == "usta":
        return (f"Olduğu gibi yürümez: {r['dolu']} aynı saatte iki işte birden görünüyor, {r['kim']} ile {r['is']}. "
                f"Aynı becerideki {r['yeni_usta']} o saatte boş; ikinci işi {ek(r['yeni_usta'], '(y)A')} verirsek plan "
                "saat değişmeden yürür.")
    if r["durum"] in ("alet", "kaydir"):
        return (f"Olduğu gibi yürümez: tek {'boya tabancası' if r['durum'] == 'alet' else 'usta'} o saatte {r['kim']} "
                f"işinde. {_cap(r['is'])} {ek(saat(r['yeni_bas']), 'DA')} başlarsa ikisi de gün içinde biter; başka "
                "çözüm için ikinci alet gerekir.")
    return (f"Bugün olmaz: {r['is']} için gereken {'alet' if r['neden'] == 'alet' else 'usta'} "
            f"{ek(saat(r['engel']), 'DA')} boşalıyor, iş o saatte başlasa 18.00'i geçer. Ya ertesi güne kalır ya da ikinci "
            "alet bulunmalı.")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def kaynak_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "kaynak", _kur, n)


def kaynak_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("kaynak", _kur, "akil", olay, seed)
