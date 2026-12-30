"""Deney evreni · M04 iç içe nesneler ve fiziksel devamlılık (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M04).

Motor her nesnenin bir "içinde/üstünde" olduğu yeri tutar (ebeveyn). Kap taşınınca içindekiler birlikte gider; kaptan başka bir
şey alınması ötekileri etkilemez; bir nesne aynı anda iki yerde olamaz, kap kendi içine konamaz. Belirsiz işlemde (boşaltılmış
olabilir, aynı görünen iki kutudan biri gitti) Orion son kesin bilgiyi ve belirsizliği ayırır; görünmeyen nesne yok sayılmaz.
Aynı dünya dört işlem geçmişiyle dört konuşma verir (tek ikiz grubu). Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek_yaz
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

# Ünsüz yumuşaması ve iyelikli birleşik ad içermeyen sözcükler (ek kuralı düz uygulanır)
ESYA = ("anahtar", "kolye", "fener", "bilet", "telsiz")
KUCUK = ("küçük kutu", "kese", "torba")
BUYUK = ("valiz", "çanta", "bavul")
YER = ("araba", "masa", "raf", "sehpa", "balkon")
OTEKI = ("şemsiye", "defter", "havlu")
GECMIS = ("cikar", "basit", "ikiz", "gorunmez")
N_NESNE = 1


def e(s: str, kalip: str) -> str:
    """Cins isim eki (kesmesiz): e("kutu", "DA") → "kutuda\""""
    return s + ek_yaz(s, kalip)


class Dunya:
    def __init__(self):
        self.ebeveyn: dict[str, str] = {}

    def koy(self, x: str, y: str):
        z = y
        while z in self.ebeveyn:  # kap kendi içine (ya da içindekinin içine) konamaz
            assert z != x, "kap kendi içine konamaz"
            z = self.ebeveyn[z]
        assert z != x
        self.ebeveyn[x] = y  # tek ebeveyn: aynı anda iki yerde olamaz

    def zincir(self, x: str) -> list[str]:
        out = []
        while x in self.ebeveyn:
            x = self.ebeveyn[x]
            out.append(x)
        return out


def _yol(es: str, nes: list[str]) -> str:
    """("fener", ["kese", "çanta", "araba"]) → "Fener şu an arabada: kesenin içinde, kese çantanın içinde, çanta da arabada"."""
    ic = [f"{e(nes[0], '(n)In')} içinde"] + [f"{nes[i]} {e(nes[i + 1], '(n)In')} içinde" for i in range(len(nes) - 2)]
    return f"{es.capitalize()} şu an {e(nes[-1], 'DA')}: " + ", ".join(ic) + f", {nes[-2]} da {e(nes[-1], 'DA')}"


def konusma(w: dict, gecmis: str) -> list[tuple[str, str]]:
    es, k, b, y1, y2, ot = w["esya"], w["kucuk"], w["buyuk"], w["yer1"], w["yer2"], w["oteki"]
    d = Dunya()
    d.koy(es, k)
    d.koy(k, b)
    d.koy(ot, b)
    t = [(f"{e(es, '(y)I').capitalize()} {e(k, '(y)A')} koydum, {k} da {e(b, '(y)A')} girdi. Sonra {b} {e(y1, '(y)A')} gitti. "
          f"{es.capitalize()} nerede?", None)]
    d.koy(b, y1)
    t[0] = (t[0][0], f"{_yol(es, [k, b, y1])}. {es.capitalize()} {e(k, '(y)lA')} birlikte taşındı.")
    if gecmis == "cikar":
        d.koy(k, y2)
        t.append((f"{e(k, '(y)I').capitalize()} {e(b, 'DAn')} çıkarıp {e(y2, '(y)A')} koymuşlar.",
                  f"O zaman {es} {e(y2, 'DA')}, {e(k, '(n)In')} içinde. {b.capitalize()} {e(y1, 'DA')} kaldı ama {es} artık "
                  f"onun içinde değil."))
        t.append((f"{b.capitalize()} hâlâ {e(y1, 'DA')}ysa {es} de {e(y1, 'DA')} mı?",
                  f"Hayır. {es.capitalize()} {e(k, '(n)In')} içinde, {k} da {e(y2, 'DA')}; {e(b, '(n)In')} yeri onu değiştirmez."))
        t.append((f"{e(k, '(n)In').capitalize()} boşaltılıp boşaltılmadığını bilmiyoruz.",
                  f"Son kesin bilgi: {es} {e(k, '(n)In')} içinde, {k} {e(y2, 'DA')}. Boşaltıldıysa {e(es, '(n)In')} nereye "
                  f"konduğu kayıtta yok; kendiliğinden kaybolmuş da sayılmaz."))
    elif gecmis == "basit":
        d.koy(ot, "el")
        t.append((f"{e(b, 'DAn').capitalize()} yalnız {ot} alındı. {es.capitalize()} etkilendi mi?",
                  f"Hayır. Alınan yalnız {ot}; {es} hâlâ {e(k, 'DA')}, {k} {e(b, 'DA')}, {b} {e(y1, 'DA')}."))
        t.append((f"{b.capitalize()} {e(y1, 'DAn')} alınıp {e(y2, '(y)A')} taşındı. Şimdi?",
                  f"{_yol(es, [k, b, y2])}. Kap taşınınca içindekiler de onunla gider."))
        d.koy(b, y2)
    elif gecmis == "ikiz":
        t.append((f"Aynı görünen iki {k} varmış. Biri {e(y2, '(y)A')} kondu, hangisi bilmiyorum. {es.capitalize()} nerede?",
                  f"Belli değil. {es.capitalize()} hangi {e(k, 'DA')}ysa onunla gider: ya {e(y2, 'DA')} ya da {e(b, '(n)In')} "
                  f"içinde, {e(y1, 'DA')}."))
        d.koy(k, y2)
        t.append((f"{e(y2, 'DAki').capitalize()} {e(k, '(n)In')} altında kırmızı bant var; {es} bantlı olandaydı.",
                  f"O zaman {es} {e(y2, 'DA')}, bantlı {e(k, '(n)In')} içinde. Öteki {k} {e(b, 'DA')} kaldı."))
    else:  # görünmez
        t.append((f"{e(y1, '(n)In').capitalize()} fotoğrafında {b} görünüyor ama {k} görünmüyor.",
                  f"{k.capitalize()} {e(b, '(n)In')} içinde olduğu için fotoğrafta görünmemesi doğal; görünmemesi yok "
                  f"olduğunu göstermez. Son kesin kayıt: {es} {e(k, 'DA')}, {k} {e(b, 'DA')}, {b} {e(y1, 'DA')}."))
        t.append(("Peki fotoğrafta görünmeyen bir şey için 'kayboldu' diyebilir miyiz?",
                  "Hayır. Kayboldu demek için ya kaptan çıkarıldığını gösteren bir kayıt ya da kabın açılıp boş "
                  "bulunması gerekir; ikisi de yok."))
    w.setdefault("son", {})[gecmis] = d.zincir(es)
    return t


def dunya(o: Ortam) -> dict:
    g = o.g
    y1, y2 = g.sample(YER, 2)
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kisi": o.kisi(), "esya": g.choice(ESYA),
            "kucuk": g.choice(KUCUK), "buyuk": g.choice(BUYUK), "yer1": y1, "yer2": y2, "oteki": g.choice(OTEKI)}


def bilgi(w: dict) -> str:
    return (f"{w['ad']}. {w['kisi']} eşyalarını taşıyor. Bir kabın içindeki, kap nereye giderse oradadır; kaptan alınan "
            f"başka şey içindekini değiştirmez. Konuşmada söylenen işlemler sırayla olmuştur.")


def nesne_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for gc in GECMIS:
        r = _row(bilgi(w), konusma(w, gc), "deney-nesne")
        if not r:
            return []
        r["deney"] = f"nesne/{gc}"
        rows.append(r)
    return rows


def nesne_rows(d: dict, n: int = N_NESNE) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-nesne"))
    out = []
    for _ in range(n):
        c = nesne_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_nesne")
    return out


def nesne_sinavi(dunya_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-nesne-sinavi-{seed}"))
    out = []
    for _ in range(dunya_sayisi):
        for r in nesne_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-nesne", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
