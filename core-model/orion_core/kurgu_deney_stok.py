"""Deney evreni · D04 stok yaşı ve ayrılmış mal (Simülasyon V6, 5B.3; 10 belgesi D04).

Ekonomi dünyası (`kurgu_deney_eko`) günlük arzı tek sayı tutar. Burada depo iki üretim lotudur; her lotun son kullanma günü
vardır. Kural: son kullanma günü geçmiş ve karantinadaki lot satılamaz; bekleyen sipariş için ayrılmış mal önce ayrılır;
kalan, son kullanma günü yakın olan lottan başlayarak verilir. Toplam her zaman korunur: satılabilir + ayrılmış + satılamaz
= depodaki mal. Dört kol tek ikiz grubunda: yeter, ayrılmış mal yüzünden eksik, karantina yüzünden eksik, son kullanma
günü geçtiği için eksik. Ürün ve kooperatif kurgudur.
"""
from __future__ import annotations

import random

from .kurgu_deney_alan import satirlar, sinav, yer

KOSUL = ("yeter", "rezerv", "karantina", "skt")
URUN = [("peynir", "kalıp"), ("bal", "kavanoz"), ("ayran", "şişe"), ("erişte", "paket"), ("domates", "kasa"),
        ("tereyağı", "kalıp"), ("yoğurt", "kova")]


def dagit(lotlar: list[dict], bugun: int, rezerv: int, karantina: set[str], talep: int) -> dict:
    """Döner: verilen [(lot, adet)], eksik, ayrılan [(lot, adet)], satılamaz {lot: (adet, neden)}, satılabilir kalan"""
    satilamaz = {}
    acik = []
    for l in sorted(lotlar, key=lambda l: l["skt"]):
        if l["ad"] in karantina:
            satilamaz[l["ad"]] = (l["adet"], "karantina")
        elif l["skt"] < bugun:
            satilamaz[l["ad"]] = (l["adet"], "skt")
        else:
            acik.append([l["ad"], l["adet"]])
    ayrilan, verilen = [], []
    for kume, istek in ((ayrilan, rezerv), (verilen, talep)):
        for x in acik:
            al = min(istek, x[1])
            if al:
                kume.append((x[0], al))
                x[1] -= al
                istek -= al
        if kume is verilen:
            eksik = istek
    return {"verilen": verilen, "eksik": eksik, "ayrilan": ayrilan, "satilamaz": satilamaz,
            "kalan": sum(x[1] for x in acik), "ayrilan_eksik": rezerv - sum(a for _, a in ayrilan)}


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    urun, birim = g.choice(URUN)
    bugun = g.randrange(8, 22)
    n1, n2 = g.randrange(10, 41), g.randrange(10, 41)
    lot = [{"ad": "1. lot", "adet": n1, "skt": bugun + g.randrange(1, 4)},
           {"ad": "2. lot", "adet": n2, "skt": bugun + g.randrange(5, 12)}]
    talep = g.randrange(n1 + 1, n1 + n2 - 4)
    out = {}
    for k in KOSUL:
        rezerv = g.randrange(n1 + n2 - talep + 1, n1 + n2 - 2) if k == "rezerv" else 0
        kar = {"1. lot"} if k == "karantina" else set()
        gun = lot[0]["skt"] + g.randrange(1, 3) if k == "skt" else bugun
        if k == "skt":
            lot_k = [dict(lot[0]), dict(lot[1], skt=max(lot[1]["skt"], gun + 2))]
        else:
            lot_k = lot
        bilgi = (f"{w}. Kooperatif deposu, bugün ayın {gun}. günü. {_cap(urun)}: 1. lot {lot_k[0]['adet']} {birim}, son "
                 f"kullanma ayın {lot_k[0]['skt']}. günü; 2. lot {lot_k[1]['adet']} {birim}, son kullanma ayın "
                 f"{lot_k[1]['skt']}. günü." + (f" Bekleyen sipariş için {rezerv} {birim} ayrılacak." if rezerv else "")
                 + (" 1. lot bozulma şüphesiyle karantinada." if kar else "")
                 + " Kural: son kullanma günü yakın olan önce çıkar, günü geçen ya da karantinadaki satılmaz.")
        soru = g.choice([f"Bugün {talep} {birim} satmak istiyorum, verebilir miyim?",
                         f"Bir müşteri {talep} {birim} istiyor; depodan çıkarabilir miyim, hangi lottan?"])
        out[k] = (bilgi, [(soru, _cevap(dagit(lot_k, gun, rezerv, kar, talep), birim, talep, rezerv, lot_k))])
    return out


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _cevap(r, birim, talep, rezerv, lot) -> str:
    toplam = sum(l["adet"] for l in lot)
    satilamaz = sum(a for a, _ in r["satilamaz"].values())
    parca = " ve ".join(f"{ad}tan {a}" for ad, a in r["verilen"])
    hesap = (f"Depodaki {toplam} {birim}: {satilamaz} satılamaz, {rezerv} ayrılmış, kalan satılabilir "
             f"{toplam - satilamaz - rezerv}.")
    if not r["eksik"]:
        return (f"Evet, {talep} {birim} verebilirsin: {parca}. Son kullanma günü yakın olan önce çıkıyor. {hesap}")
    neden = []
    for ad, (a, n) in r["satilamaz"].items():
        neden.append(f"{ad}taki {a} {birim} karantinada" if n == "karantina" else f"{ad}un son kullanma günü geçti, {a} {birim} satılamaz")
    if rezerv:
        neden.append(f"{rezerv} {birim} bekleyen sipariş için ayrılıyor")
    return (f"Hepsini veremezsin; {talep - r['eksik']} {birim} verebilirsin, {r['eksik']} eksik kalır. Nedeni: "
            f"{' ve '.join(neden)}. {hesap}")


def stok_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "stok", _kur, n)


def stok_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("stok", _kur, "akil", olay, seed)
