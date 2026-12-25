"""Günlük akıl (2026-12-25; sahibin onayı: "mantığı yalnız araştırmaya hapsetme, günlük hayatın her alanında lazım").

Bulmaca değil, gündelik akıl yürütme. Her soru ikizlidir: aynı soru, Bilgi'de tek olgu değişir → cevap da değişir.
Hesap cevabın içinde açık yazılır (sayılar Bilgi'den aynen okunur). Hepsi KURGU; lisans orion-kendi. Aileler (`gunluk-*`):
  cakisma  iki randevu çakışıyor mu (başlangıç + süre)
  yetisir  çıkış saati + yol süresi → başlangıca yetişir mi
  kosul    "yağmur yağarsa maç ertelenir": yağdıysa ertelenir; yağmadıysa BİLİNEMEZ (başka nedenle de ertelenebilir)
  butce    para yeter mi (fiyatlar toplanır)
  doz      "8 saatte bir, ilk doz 07:00" → sonraki dozlar
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row
from .kurgu_arastir import saat_ek
from .kurgu_ifade import pick

KISI = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Can"]
ISLER = ["diş randevusu", "veli toplantısı", "banka randevusu", "kuaför", "doktor kontrolü", "toplantı"]


def _s(dk: int) -> str:
    return f"{dk // 60:02d}:{dk % 60:02d}"


def cakisma(g: random.Random, ters: bool) -> tuple[str, str, str, str]:
    a, b = g.sample(ISLER, 2)
    s1, sure = g.choice(range(9 * 60, 15 * 60, 15)), g.choice([30, 45, 60, 90])
    bit = s1 + sure
    s2 = bit - g.choice([15, 30]) if not ters else bit + g.choice([0, 15, 30])
    bilgi = f"Takvim: {a} {_s(s1)}, {sure} dakika sürer; {b} {_s(s2)}."
    q = pick([f"{a.capitalize()} ile {b} çakışıyor mu?", f"{a.capitalize()} bitince {b} için vakit kalıyor mu?", "Bu ikisi üst üste biniyor mu?"], a, b)
    if s2 < bit:
        cev = f"Çakışıyor: {a} {_s(s1)} + {sure} dakika = {saat_ek(_s(bit), 'e')} kadar sürüyor, {b} ise {saat_ek(_s(s2))}; {bit - s2} dakika üst üste biniyor."
    else:
        cev = f"Çakışmıyor: {a} {_s(s1)} + {sure} dakika = {saat_ek(_s(bit))} bitiyor, {b} {saat_ek(_s(s2))}; arada {s2 - bit} dakika var."
    return bilgi, q, cev, "cakisma"


def yetisir(g: random.Random, ters: bool) -> tuple[str, str, str, str]:
    is_ = g.choice(ISLER)
    bas = g.choice(range(9 * 60, 18 * 60, 15))
    yol = g.choice([20, 25, 35, 40, 50])
    cik = bas - yol - g.choice([5, 10, 15]) if not ters else bas - yol + g.choice([5, 10, 20])
    bilgi = f"{is_.capitalize()} saat {_s(bas)}. Evden oraya yol {yol} dakika. Çıkış: {_s(cik)}."
    q = pick(["Bu saatte çıkarsam yetişir miyim?", "Yetişir miyim?", "Geç kalır mıyım?"], is_, bas, cik)
    var = cik + yol
    if var <= bas:
        cev = f"Yetişirsin: {_s(cik)} + {yol} dakika = {_s(var)}; {is_} {saat_ek(_s(bas))}, {bas - var} dakika erken varırsın."
    else:
        cev = f"Yetişemezsin: {_s(cik)} + {yol} dakika = {_s(var)}; {is_} {saat_ek(_s(bas))}, {var - bas} dakika geç kalırsın."
    return bilgi, q, cev, "yetisir"


KOSUL = [("yağmur yağarsa maç ertelenir", "Bugün yağmur yağdı.", "Bugün yağmur yağmadı.", "Maç ertelendi mi?",
          "maç ertelenir", "maçın ertelenip ertelenmediği"),
         ("kar yağarsa okullar tatil olur", "Bu sabah kar yağdı.", "Bu sabah kar yağmadı.", "Okullar tatil mi?",
          "okullar tatil olur", "okulların tatil olup olmadığı"),
         ("elektrik kesilirse asansör çalışmaz", "Elektrik kesildi.", "Elektrik kesilmedi.", "Asansör çalışıyor mu?",
          "asansör çalışmaz", "asansörün çalışıp çalışmadığı"),
         ("otobüs geç kalırsa servis kaçar", "Otobüs geç kaldı.", "Otobüs zamanında geldi.", "Servis kaçtı mı?",
          "servis kaçar", "servisin kaçıp kaçmadığı")]


def kosul(g: random.Random, ters: bool) -> tuple[str, str, str, str]:
    kural, evet, hayir, q, sonuc, konu = g.choice(KOSUL)
    bilgi = f"Kural: {kural}. {hayir if ters else evet}"
    if not ters:
        cev = f"Evet, {sonuc}: kural «{kural}» diyor ve koşul gerçekleşti."
    else:
        cev = (f"Bilinemez: kural yalnız koşul olursa ne olacağını söylüyor. Koşul gerçekleşmedi ama {konu} başka bir nedene de "
               "bağlı olabilir; bunun için ayrıca bakmak lazım.")
    return bilgi, q, cev, "kosul"


URUN = [("ekmek", 10), ("süt", 35), ("yumurta", 60), ("peynir", 140), ("domates", 30), ("makarna", 25), ("çay", 90)]


def butce(g: random.Random, ters: bool) -> tuple[str, str, str, str]:
    sec = g.sample(URUN, 3)
    top = sum(p for _, p in sec)
    para = top + g.choice([5, 10, 20, 40]) if not ters else top - g.choice([5, 10, 20])
    bilgi = "Fiyatlar: " + ", ".join(f"{u} {p} lira" for u, p in sec) + f". Cüzdanda {para} lira var."
    q = pick([f"{', '.join(u for u, _ in sec).capitalize()} alsam param yeter mi?", "Hepsini almaya param yeter mi?"], top, para)
    hesap = " + ".join(f"{u} {p}" for u, p in sec) + f" = {top} lira"
    cev = (f"Evet, yeter. Toplam şöyle: {hesap}. Cüzdanında {para} lira var, alışverişten sonra {para - top} lira kalır."
           if para >= top else
           f"Hayır, yetmez. Toplam şöyle: {hesap}. Cüzdanında {para} lira var, {top - para} lira eksik kalıyor; birini çıkarman gerekir.")
    return bilgi, q, cev, "butce"


def doz(g: random.Random, ters: bool) -> tuple[str, str, str, str]:
    ara = g.choice([6, 8, 12])
    if ters:  # ikiz: başka aralık → başka saatler
        ara = g.choice([x for x in (4, 6, 8, 12) if x != ara])
    ilk = g.choice(range(6 * 60, 10 * 60, 30))
    bilgi = f"Reçete notu: ilaç {ara} saatte bir, ilk doz {_s(ilk)}."
    q = pick(["Bugün başka ne zaman içmem lazım?", "Sonraki dozlar kaçta?"], ara, ilk)
    saatler = [_s(ilk + ara * 60 * i) for i in range(1, 24 // ara) if ilk + ara * 60 * i < 24 * 60]
    cev = (f"İlaç {ara} saatte bir alınıyor ve ilk doz {_s(ilk)} olduğuna göre bugün sıradaki dozlar şunlar: "
           + ", ".join(saatler[:-1]) + " ve " + saatler[-1] + "." if len(saatler) > 1 else
           f"İlaç {ara} saatte bir alınıyor ve ilk doz {_s(ilk)} olduğuna göre bugün bir doz daha var: {saatler[0]}." if saatler
           else "Bugün başka doz kalmadı; sıradaki doz yarın.")
    return bilgi, q, cev, "doz"


TURLER = [cakisma, yetisir, kosul, butce, doz]


def gunluk_rows(d: dict, rng: random.Random | None = None, n: int = 40) -> list[dict]:
    """İkizli: her turda aynı soru iki kez, Bilgi'de tek olgu farklı. Tohum ilçeden (ortak akış tüketilmez)."""
    g = random.Random(f"{d.get('seed', 0)}-gunluk")
    out = []
    for _ in range(n):
        f = g.choice(TURLER)
        h = g.random()
        for ters in (False, True):
            bilgi, q, cev, k = f(random.Random(h), ters)
            r = _row(bilgi, [(q, cev)], f"gunluk-{k}")
            if r:
                out.append(r)
    return out
