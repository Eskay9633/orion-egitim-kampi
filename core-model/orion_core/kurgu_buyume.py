"""Şehir büyüyor (2026-12-11; sahibin isteği: "şehir büyüyebilir" + "simülasyon eğitimine devam").

İlçe merkezinin yanında Yenimahalle kuruluyor; her ay aileler taşınıyor. Büyümenin doğurduğu işleri ajanlar kendi
motorlarıyla, açık işlemle çözer:

  buyume-chloe-nufus   ayda k aile × m kişi × t ay: nüfus nereye varır
  buyume-chloe-su      kişi başı litre × nüfus = günlük ihtiyaç; depo kaç gün yeter
  buyume-chloe-egilim  yıllara göre nüfus kaydı → ortalama yıllık artış → gelecek yıl tahmini (tahmin olduğunu söyler)
  buyume-david-okul    okul çağı payı → öğrenci; sınıf kapasitesiyle gereken sınıf, eksik sınıf
  buyume-emma-otobus   günlük yolcu ÷ otobüs kapasitesi = sefer; mevcut seferle fark
  buyume-mike-oncelik  meclis bütçesi: üç projenin bütçeye sığan her birleşimi tek tek, en çok kişiye dokunanı seç
  ortak-david-chloe-buyume  David'in okul planı (sınıf × sınıf bedeli) → Chloe'nin yıllık ödenekle kaç yılda biteceği

Kendi tohumu (ilçe tohumu + "buyume"); ortak akışı tüketmez. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import itertools
import random

from . import kopru
from .ajan_motor_sinavi import tr_int
from .kurgu_asistan import _row

MAH = "Yenimahalle"


def _ceil_txt(a: int, b: int, unit: str) -> tuple[int, str]:
    """a ÷ b yukarı yuvarlanmış; açık yazılışı"""
    n = -(-a // b)
    if a % b == 0:
        return n, f"{a} ÷ {b} = {n} {unit}"
    q = f"{a / b:.1f}".replace(".", ",")
    if f"{a / b:.1f}" == f"{a / b:.2f}".rstrip("0"):
        return n, f"{a} ÷ {b} = {q}, yukarı yuvarlanınca {n} {unit}"
    return n, f"{a} ÷ {b} ≈ {q}, yukarı yuvarlanınca {n} {unit}"


def nufus(g, town):
    n0 = g.randint(3, 40) * 10
    k, m, t = g.randint(2, 12), g.choice([2, 3, 4, 5]), g.choice([3, 6, 9, 12])
    add = k * m * t
    ctx = f"{MAH}, {town} ilçe merkezinin yanında. Bugün {n0} kişi yaşıyor; her ay ortalama {k} aile taşınıyor, aile ortalama {m} kişi."
    a = (f"Chloe › Para motoru: ayda {k} × {m} = {k * m} kişi; {t} ayda {k * m} × {t} = {add} kişi. Nüfus {n0} + {add} = "
         f"{n0 + add} olur. Taşınma hızı aynı kalırsa geçerli; hız değişirse hesap da değişir.")
    return _row(ctx, [(f"{t} ay sonra {MAH} kaç kişi olur?", a)], "buyume-chloe-nufus")


def su(g, town):
    n = g.randint(10, 80) * 10
    lt = g.choice([100, 120, 150])
    need = n * lt
    days = g.randint(2, 9)
    cap = need * days + g.randint(0, need - 1) // 1000 * 1000
    ctx = (f"{MAH}, {town}. Nüfus {n}; kişi başı günde {lt} litre su. Mahalle deposu {tr_int(cap)} litre ve şu an dolu; "
           "kuraklıkta yeniden dolmuyor.")
    q_, txt = cap // need, f"{tr_int(cap)} ÷ {tr_int(need)}"
    exact = cap % need == 0
    a = (f"Chloe › Para motoru: günlük ihtiyaç {n} × {lt} = {tr_int(need)} litre. Depo {txt} "
         + (f"= {q_} gün yeter." if exact else f"≈ {q_} tam gün yeter; {q_ + 1}. gün eksik kalır.")
         + " Kuraklık uzarsa tasarruf ya da ek depo gerekir.")
    return _row(ctx, [("Depo kuraklıkta kaç gün yeter?", a)], "buyume-chloe-su")


def egilim(g, town):
    y0 = g.choice([2021, 2022, 2023])
    n0 = g.randint(10, 60) * 10
    d = g.randint(2, 15) * 10
    jit = g.choice([-10, 0, 10])
    n1, n2 = n0 + d + jit, n0 + 2 * d
    ctx = f"{MAH} nüfus kaydı, {town}: {y0} yılında {n0}, {y0 + 1} yılında {n1}, {y0 + 2} yılında {n2} kişi."
    a = (f"Chloe › Para motoru: iki yılda artış {n2} − {n0} = {n2 - n0}; yılda ortalama {n2 - n0} ÷ 2 = {d}. Aynı hız "
         f"sürerse {y0 + 3} yılında {n2} + {d} = {n2 + d} kişi. Bu bir tahmin, kayıt değil; gerçek sayı yıl sonunda belli olur.")
    return _row(ctx, [(f"{y0 + 3} yılında kaç kişi bekleyelim?", a)], "buyume-chloe-egilim")


def okul(g, town):
    n = g.randint(20, 100) * 20  # öğrenci sayısı tam çıksın
    p = g.choice([10, 15, 20])
    st = n * p // 100
    c = g.choice([20, 25, 30])
    have = g.randint(2, 10)
    need, txt = _ceil_txt(st, c, "sınıf")
    ctx = f"{MAH}, {town}. Nüfus {n}; her 100 kişiden {p} tanesi okul çağında. Sınıf en çok {c} öğrenci; mahalle okulunda {have} sınıf var."
    gap = (f"{need} − {have} = {need - have} sınıf eksik; ek bina planlamak gerekir." if need > have else
           f"{have} ≥ {need}, şu anki sınıflar yeter; şimdilik ek binaya gerek yok.")
    a = f"David › Plan: öğrenci {n} × {p} ÷ 100 = {st}. Gereken {txt}. {gap}"
    return _row(ctx, [("Okul yeter mi?", a)], "buyume-david-okul")


def otobus(g, town):
    yol = g.randint(10, 90) * 10
    cap = g.choice([40, 50, 60])
    have = g.randint(4, 15)
    need, txt = _ceil_txt(yol, cap, "sefer")
    ctx = (f"{MAH} – {town} merkez hattı. Günde {yol} kişi yolculuk ediyor, otobüs {cap} kişilik. Şu an günde {have} sefer var.")
    gap = (f"{need} − {have} = {need - have} sefer eklenmeli; yoksa duraklarda insanlar kalır." if need > have else
           f"{have} ≥ {need}, şu anki seferler yeter; şimdilik ek sefere gerek yok.")
    a = f"Emma › Takvim: gereken {txt}. {gap}"
    return _row(ctx, [("Sefer sayısı yeter mi?", a)], "buyume-emma-otobus")


def oncelik(g, town):
    names = ["okul ek binası", "su deposu", "yeni otobüs"]
    for _ in range(50):
        cost = [g.randint(2, 12) * 1000 for _ in range(3)]
        ppl = [g.randint(5, 60) * 10 for _ in range(3)]
        bud = g.randint(4, 20) * 1000
        combos = [c for r in (1, 2, 3) for c in itertools.combinations(range(3), r) if sum(cost[i] for i in c) <= bud]
        if not combos or sum(cost) <= bud:
            continue
        best = max(combos, key=lambda c: sum(ppl[i] for i in c))
        if sum(sum(ppl[i] for i in c) == sum(ppl[i] for i in best) for c in combos) > 1:
            continue
        break
    else:
        return None
    ctx = (f"İlçe Meclisi, {town}: {MAH} için bütçe {bud} kese. " +
           "; ".join(f"{n}: {c} kese, {p} kişiye dokunur" for n, c, p in zip(names, cost, ppl)) + ".")
    parts = []
    for r in (2, 1):
        for c in itertools.combinations(range(3), r):
            s = sum(cost[i] for i in c)
            lab = " + ".join(names[i] for i in c)
            if s <= bud:
                parts.append(f"{lab}: " + (" + ".join(str(cost[i]) for i in c) + f" = {s}" if r > 1 else f"{s}") +
                             f" kese, sığar, " + (" + ".join(str(ppl[i]) for i in c) + f" = {sum(ppl[i] for i in c)}" if r > 1 else f"{ppl[c[0]]}") + " kişi")
            elif r > 1:
                parts.append(f"{lab}: " + " + ".join(str(cost[i]) for i in c) + f" = {s} kese, bütçeyi aşar")
    b = " + ".join(names[i] for i in best)
    a = (f"Mike › Yönetim motoru: üçü birden {' + '.join(str(x) for x in cost)} = {sum(cost)} kese, bütçeyi aşar. "
         + "; ".join(parts) + f". En çok kişiye dokunan: {b} ({sum(ppl[i] for i in best)} kişi). Karar meclisin; ben hesabı veriyorum.")
    return _row(ctx, [("Bütçeyle hangi projeleri yapalım?", a)], "buyume-mike-oncelik")


def ortak(g, town):
    sinif = g.randint(2, 8)
    bedel = g.randint(5, 20) * 1000
    tot = sinif * bedel
    yil = g.randint(max(3, tot // 6000), max(4, tot // 1000)) * 1000  # en çok ~6 yıl
    n, txt = _ceil_txt(tot, yil, "yıl")
    bil = f"{MAH}, {town}. " + kopru.sonuc("david", "self.status", f"{sinif} ek sınıf, sınıf başı {tr_int(bedel)} kese")
    a = (f"David'in planı {sinif} sınıf. Chloe › Para motoru: toplam {sinif} × {tr_int(bedel)} = {tr_int(tot)} kese; yıllık "
         f"ödenekle {txt.replace(str(tot), tr_int(tot), 1).replace(str(yil), tr_int(yil), 1)}. Planı David, parayı Chloe hesapladı.")
    return _row(bil, [(f"Meclis yılda {tr_int(yil)} kese ayırabiliyor. Sınıflar kaç yılda biter?", a)], "ortak-david-chloe-buyume")


MAKERS = (nufus, su, egilim, okul, otobus, oncelik, ortak)


def buyume_rows(d: dict, n: int = 10) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-buyume")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for make in MAKERS:
        for _ in range(n):
            r = make(g, g.choice(towns))
            if r:
                out.append(r)
    return out
