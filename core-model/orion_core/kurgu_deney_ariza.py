"""Deney evreni · İ03 ev ve arıza + İ03-B bakım ve hizmet sürekliliği (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi).

İ03: köy evinin su deposu. Motor denkliği: son seviye = ilk seviye + giriş sayacı − kullanım sayacı − kayıp. Pompanın çalışması
suyun girdiğini kanıtlamaz (giriş sayacı 0 ise vana/boru); giriş − kullanım seviyedeki değişimi karşılıyorsa kayıp yok, kullanım
artmıştır; karşılamıyorsa fark (TOLERANS'ı aşan) kayıptır; kullanım sayacı yoksa kullanım ile kaçak ayrılamaz.
İ03-B: bakım talebi, parça, yedek cihaz. Hizmetin geri gelmesi asıl cihazın onarıldığını tek başına kanıtlamaz.
Her biri kendi ikiz grubunda dört / üç koşul. Yalnız kurgu.
"""
from __future__ import annotations

import random

from .kurgu_deney_alan import adlar, satirlar, sinav, yer

TOLERANS = 20
KOSUL = ("vana", "kullanim", "kacak", "sayac_yok")
BAKIM = ("yedek", "onarildi", "yedeksiz")


def neden(ilk: int, son: int, giris: int, kullanim: int | None) -> tuple[str, int | None]:
    if giris == 0:
        return "giris_yok", None
    if kullanim is None:
        return "ayrilamaz", None
    kayip = ilk + giris - kullanim - son
    return ("kayip", kayip) if kayip > TOLERANS else ("kullanim", kayip)


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    ilk = g.randrange(400, 700, 10)
    out = {}
    for k in KOSUL:
        giris = 0 if k == "vana" else g.randrange(300, 500, 10)
        if k == "vana":
            kullanim = g.randrange(150, 300, 10)
            kayip = 0
        elif k == "kullanim":
            kullanim = giris + g.randrange(0, 60, 10)
            kayip = g.randrange(0, TOLERANS + 1, 10)
        else:
            kullanim = g.randrange(120, giris - 80, 10)
            kayip = g.randrange(80, 200, 10)
        son = ilk + giris - kullanim - kayip
        ku = None if k == "sayac_yok" else kullanim
        sayac = f"kullanım sayacı {ku} L" if ku is not None else "kullanım sayacı bozuk, okunmadı"
        b = (f"{w}. Köy evi deposu, dün 18.00 → bugün 18.00. Pompa motoru bütün gün çalıştı. Depo {ilk} L → {son} L. "
             f"Giriş sayacı {giris} L, {sayac}. Kural: sayaçlarla seviye arasında {TOLERANS} L'ye kadar fark ölçüm payıdır.")
        out[k] = (b, _konusma(ilk, son, giris, ku))
    return out


def _konusma(ilk, son, giris, ku) -> list[tuple[str, str]]:
    n, kayip = neden(ilk, son, giris, ku)
    q1 = "Pompa çalışıyor ama depo dolmuyor. Neden?"
    if n == "giris_yok":
        return [(q1, f"Pompanın çalışması suyun girdiğini göstermiyor: giriş sayacı 0 L. Depoya hiç su girmemiş; seviye "
                     f"{ilk} L'den {son} L'ye yalnız kullanımla düşmüş. Vana ya da boruya bakmak gerekir."),
                ("Kaçak mı var?", f"Bu kayıtla kaçak görünmüyor: düşüş {ilk - son} L, kullanım sayacıyla aynı. Asıl sorun "
                                  f"suyun girmemesi.")]
    if n == "ayrilamaz":
        return [(q1, f"Su giriyor ({giris} L) ama depo {ilk} L'den {son} L'ye geldi. Kullanım sayacı okunmadığı için bu farkın "
                     f"kullanımdan mı kaçaktan mı olduğunu ayıramam."),
                ("Kaçak mı var?", "Kesin söyleyemem. Kullanım sayacı düzelince ya da bir gece musluklar kapalıyken seviyeye "
                                  "bakınca ayrılır.")]
    hesap = f"{ilk} + {giris} − {ku} = {ilk + giris - ku} L olmalıydı, depo {son} L"
    if n == "kullanim":
        return [(q1, f"Su giriyor, depo da sağlam görünüyor: {hesap}; fark ölçüm payı içinde. Depo dolmuyor çünkü kullanım "
                     f"({ku} L) girişe yakın ya da fazla."),
                ("Kaçak mı var?", f"Hayır, kayıp {TOLERANS} L ölçüm payını aşmıyor; su kullanılmış.")]
    return [(q1, f"Su giriyor ama hesap tutmuyor: {hesap}. Aradaki {kayip} L ne kullanımda ne depoda; ölçüm payı "
                 f"{TOLERANS} L'yi aşıyor."),
            ("Kaçak mı var?", f"Evet, kayıtlara göre günde yaklaşık {kayip} L kayıp var; depo ya da boru hattında kaçak "
                              f"aranmalı.")]


GUN = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi")
CIHAZ = ("pompa", "hidrofor", "su motoru")
PARCA = ("salmastra", "kondansatör", "basınç şalteri", "rulman")


def _kur_bakim(o, g: random.Random) -> dict:
    w = yer(o, g)
    usta, = adlar(o, g, 1)
    c, p = g.choice(CIHAZ), g.choice(PARCA)
    i = g.randrange(0, 3)
    d0, d1, d2 = GUN[i], GUN[i + 1], GUN[i + 2 + g.randrange(0, 2)]
    out = {}
    for k in BAKIM:
        kay = [f"{d0} köyün {c} arızalandı, bakım talebi açıldı", f"{d1} {usta} geldi, {p} değişmeli dedi"]
        if k == "onarildi":
            kay += [f"{d1} {p} takıldı, asıl {c} çalıştırıldı", f"{d2} su geliyor"]
        elif k == "yedek":
            kay += [f"{p} yok, sipariş edildi", f"{d1} yedek {c} bağlandı", f"{d2} su geliyor"]
        else:
            kay += [f"{p} yok, sipariş edildi", f"yedek {c} yok", f"{d2} su gelmiyor"]
        b = f"{w}. Bakım defteri: " + "; ".join(kay) + "."
        out[k] = (b, _konusma_bakim(k, usta, c, p, d1))
    return out


def _konusma_bakim(k, usta, c, p, d1) -> list[tuple[str, str]]:
    if k == "onarildi":
        return [("Su geliyor. Arıza giderildi mi?", f"Evet. {d1.capitalize()} {p} takıldı ve asıl {c} çalıştırıldı; su o "
                                                  f"cihazla geliyor."),
                ("Bakım talebi kapanabilir mi?", f"Kayda göre evet: asıl {c} onarıldı, hizmet de sürüyor.")]
    if k == "yedek":
        return [("Su geliyor. Arıza giderildi mi?", f"Hayır. Su geliyor ama yedek {c} ile; asıl cihazın {p} parçası hâlâ "
                                                  f"bekleniyor. Hizmetin gelmesi onarıldığını göstermez."),
                ("Bakım talebi kapanabilir mi?", f"Kapanmamalı: {p} gelip asıl {c} çalışana kadar talep açık kalmalı.")]
    return [("Su gelmiyor. Arıza giderildi mi?", f"Hayır. {usta} geldi ama {p} yok, yedek {c} de yok; ne onarım var ne "
                                               f"hizmet."),
            ("Bakım talebi kapanabilir mi?", f"Hayır, {p} bekleniyor; talep açık kalmalı.")]


def ariza_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "ariza", _kur, n) + satirlar(d, "bakim", _kur_bakim, n)


def ariza_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("ariza", _kur, "akil", olay_sayisi, seed) + sinav("bakim", _kur_bakim, "akil", olay_sayisi, seed)
