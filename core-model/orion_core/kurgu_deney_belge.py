"""Deney evreni · İ11 belge değişikliği + İ11-B afiş (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ11).

İ11: kurgu kurs duyurusu. Değişiklik notu yalnız yazdığı gruba uygulanır (öğrencilere uzatma çalışanın son gününü değiştirmez);
geri alınan değişiklik eski tarihi geri getirir. Motor: kişi grubuna göre geçerli son gün, bugünle karşılaştırma.
İ11-B: kurgu etkinlik afişi. İptal yalnız kırmızı renkle gösteriliyorsa siyah-beyaz baskıda kaybolur; metin ya da işaret
eklenmeli. Yer değişince yalnız o satır güncellenir, öbür satırlara dokunulmaz. Her biri kendi ikiz grubunda.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

KURS = ("seramik", "bilgisayar", "dikiş", "arıcılık", "fotoğraf")
# Y01 (2026-12-30): kritik kanıt kaldırma ikizi. "grup_yok": uzatma yalnız öğrencilere, kişinin grubu yazmıyor → kesin söylenmez;
# "herkes_grupsuz" kontrol ikizi: aynı cümle silinir ama uzatma herkese olduğu için cevap değişmez.
KOSUL = ("ogrenci", "calisan", "herkes", "geri_alindi", "grup_yok", "herkes_grupsuz")


def son_gun(taban: int, notlar: list[tuple[str, int | None]], grup: str) -> int:
    """notlar: (kimin için | 'herkes', yeni gün | None=geri alındı) sırayla"""
    g = taban
    for kim, yeni in notlar:
        if yeni is None:
            g = taban
        elif kim in ("herkes", grup):
            g = yeni
    return g


def _kur(o, g: random.Random) -> dict:
    w, kurs = yer(o, g), g.choice(KURS)
    a, = adlar(o, g, 1)
    taban = g.randrange(8, 15)
    uz = taban + g.choice([5, 7, 10])
    bugun = g.randrange(taban + 1, uz)
    out = {}
    for k in KOSUL:
        grup = "çalışan" if k == "calisan" else (None if k in ("grup_yok", "herkes_grupsuz") else "öğrenci")
        hepsi = k in ("herkes", "herkes_grupsuz")
        notlar = [("herkes" if hepsi else "öğrenci", uz)]
        if k == "geri_alindi":
            notlar.append(("öğrenci", None))
        ntxt = (f"Değişiklik: son gün {'herkes' if hepsi else 'yalnız öğrenciler'} için {uz} Mart'a uzatıldı."
                + (" Sonraki not: bu uzatma geri alındı." if k == "geri_alindi" else ""))
        b = (f"{w}. {kurs.capitalize()} kursu duyurusu: başvuru son günü {taban} Mart. {ntxt} Bugün {bugun} Mart."
             + (f" {a} {grup}." if grup else ""))
        out[k] = (b, _konusma(a, grup, taban, notlar, bugun))
    return out


def _konusma(a, grup, taban, notlar, bugun) -> list[tuple[str, str]]:
    if grup is None and notlar[0][0] != "herkes":
        uz = notlar[0][1]
        gen = ek(a, "(n)In")
        return [(f"{a} için son gün ne?",
                 f"Kesin söyleyemem: uzatma yalnız öğrenciler için, kayıtta {gen} öğrenci olup olmadığı yazmıyor. "
                 f"Öğrenciyse {uz} Mart, değilse {taban} Mart."),
                ("Bugün başvurabilir mi?",
                 f"Öğrenciyse evet, {uz} Mart'a kadar süresi var; değilse hayır, {taban} Mart geçti. Önce {ek(a, '(y)A')} "
                 "öğrenci olup olmadığını sormak gerekir.")]
    sg = son_gun(taban, notlar, grup or "öğrenci")
    t = [(f"{a} için son gün ne?",
          f"{sg} Mart. " + ("Uzatma yalnız öğrenciler için; " + a + " çalışan olduğu için eski tarih geçerli."
                            if sg == taban and grup == "çalışan" else
                            "Uzatma geri alındığı için duyurudaki ilk tarih geçerli." if sg == taban else
                            "Uzatma onu da kapsıyor."))]
    if bugun > sg:
        t.append(("Bugün başvurabilir mi?", f"Hayır, son gün {sg} Mart'tı; bugün {bugun} Mart, süre geçti."))
    else:
        t.append(("Bugün başvurabilir mi?", f"Evet, son gün {sg} Mart; bugün {bugun} Mart, {sg - bugun} gün daha var."))
    return t


ETK = ("Konser", "Sergi", "Söyleşi", "Film gecesi", "Atölye")
YER = ("Kültür Evi", "Okul bahçesi", "Kütüphane", "Halk Evi", "Meydan")
AFIS = ("renk", "metin", "yer", "ikisi")


def _kur_afis(o, g: random.Random) -> dict:
    w = yer(o, g)
    e = g.sample(ETK, 3)
    y = g.sample(YER, 3)
    gun = ("cuma", "cumartesi", "pazar")
    iptal = g.randrange(0, 3)
    tasi = (iptal + 1) % 3
    yeni = next(x for x in YER if x not in y)
    out = {}
    for k in AFIS:
        sat = []
        for i in range(3):
            s = f"{gun[i]} {e[i]}, {y[i]}"
            if i == iptal:
                s += " (kırmızı renkle basılı" + (", yanında “İPTAL” yazılı)" if k in ("metin", "yer") else ")")
            sat.append(s)
        b = (f"{w}. Afiş satırları: {'; '.join(sat)}. Kural: kırmızı satır iptal. Afiş siyah-beyaz fotokopiyle de "
             f"dağıtılacak." + (f" Yeni haber: {gun[tasi]} {e[tasi]} için yeni yer {yeni}." if k in ("yer", "ikisi") else ""))
        out[k] = (b, _konusma_afis(k, e, y, gun, iptal, tasi, yeni))
    return out


def _konusma_afis(k, e, y, gun, iptal, tasi, yeni) -> list[tuple[str, str]]:
    t = []
    if k in ("metin", "yer"):
        t.append(("Fotokopide iptal belli olur mu?",
                  f"Olur: {gun[iptal]} {e[iptal]} satırının yanında “İPTAL” yazısı var; renk kaybolsa da yazı kalır."))
    else:
        t.append(("Fotokopide iptal belli olur mu?",
                  f"Olmaz. {gun[iptal].capitalize()} {e[iptal]} iptali yalnız kırmızı renkle gösteriliyor; siyah-beyaz "
                  f"baskıda öbür satırlardan ayrılmaz. Satıra “İPTAL” yazısı ya da üstü çizili bir işaret eklenmeli."))
    if k in ("yer", "ikisi"):
        t.append(("Afişte neyi değiştirmeliyim?",
                  f"Yalnız {gun[tasi]} satırını: “{gun[tasi]} {e[tasi]}, {yeni}”. Öbür satırlar aynı kalır"
                  + ("." if k == "yer" else f"; iptal satırına da “İPTAL” yazısı eklenmeli.")))
    else:
        t.append(("Yer değişikliği var mı?", "Hayır, elimdeki afişte yer değişikliği yok; satırlar olduğu gibi kalır."))
    return t


def belge_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "belge", _kur, n) + satirlar(d, "afis", _kur_afis, n)


def belge_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("belge", _kur, "akil", olay_sayisi, seed) + sinav("afis", _kur_afis, "akil", olay_sayisi, seed)
