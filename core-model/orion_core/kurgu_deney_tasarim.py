"""Deney evreni · İ17 deney tasarlama: kâğıt planör, karıştırıcı kişi etkisi (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ17).

Motor: uçuş mesafesi (cm) = taban + biçim etkisi + atan kişinin etkisi + küçük sapma (dünyanın kendi tohumundan). İlk deneyde
A biçimini yalnız bir kişi, B'yi yalnız öbürü atmıştır; fark biçimle kişiyi ayırmaz, Orion kesin sonuç çıkarmaz. Ayrıştırıcı
düzen: her kişi iki biçimi de, sırayı değiştirerek, aynı salonda atar. Yeni sonuçta kişi içi farklar okunur:
ikisi de aynı yönde ve en az ESIK cm ise o biçim daha uzun; ikisi de ESIK altında ise belirgin fark yok; yönler ayrışırsa belirsiz.
Sonuç yalnız bu iki kişi ve bu salon için geçerlidir. Dört koşul tek ikiz grubunda (aynı ilk deney görünümü, farklı gerçek).
Yalnız kendi kurgumuz; güvenli kâğıt planör.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

ESIK = 50
KATLAMA = (("sivri burunlu", "geniş kanatlı"), ("kısa kanatlı", "uzun kanatlı"), ("kuyruklu", "kuyruksuz"),
           ("çift katlı", "tek katlı"))
SALON = ("spor salonu", "okul koridoru", "kapalı pazar yeri", "kültür merkezi salonu")
# koşul → (biçim etkisi A−B, kişi etkisi P−Q, ikinci denemede kişi içi sapmalar)
KOSUL = ("bicim", "kisi", "ters", "belirsiz")
N_TASARIM = 1


def karar(d1: int, d2: int) -> str:
    if d1 >= ESIK and d2 >= ESIK:
        return "A"
    if d1 <= -ESIK and d2 <= -ESIK:
        return "B"
    if abs(d1) < ESIK and abs(d2) < ESIK:
        return "yok"
    return "belirsiz"


def dunya(o: Ortam, g: random.Random) -> dict:
    from .kurgu_deney_basvuru import farkli_adlar
    p, q = farkli_adlar(o, g, 2)
    a, b = g.choice(KATLAMA)
    taban = g.randrange(500, 700, 10)
    # ilk deney görünümü ikizde aynı: A (P) − B (Q) = gorunen
    gorunen = g.randrange(120, 220, 10)
    return {"p": p, "q": q, "a": a, "b": b, "taban": taban, "gorunen": gorunen, "salon": g.choice(SALON),
            "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "tohum": g.random()}


def gercek(w: dict, k: str) -> dict:
    """Koşulun gerçek etkileri; ilk deneydeki görünen fark = bicim + kisi (+ sapma) her koşulda aynı"""
    g = random.Random(f"{w['tohum']}-{k}")
    G = w["gorunen"]
    if k == "bicim":
        bicim = G - g.randrange(0, 40, 10)
    elif k == "kisi":
        bicim = g.choice([-20, -10, 0, 10, 20])
    elif k == "ters":
        bicim = -g.randrange(60, 110, 10)
    else:
        bicim = g.randrange(50, 90, 10)
    kisi = G - bicim
    return {"bicim": bicim, "kisi": kisi}


def ikinci(w: dict, k: str) -> dict:
    """Çapraz düzenin ölçümü: her kişi A ve B; d = A − B kişi içi"""
    e = gercek(w, k)
    g = random.Random(f"{w['tohum']}-{k}-ikinci")
    T, bP, bQ = w["taban"], e["kisi"], 0
    if k == "belirsiz":  # bir kişide biçim yararlı, öbüründe değil
        s1, s2 = 0, -e["bicim"] - g.randrange(60, 90, 10)
    else:
        s1, s2 = g.choice([-10, 0, 10]), g.choice([-10, 0, 10])
    pa, pb = T + bP + e["bicim"] + s1, T + bP
    qa, qb = T + bQ + e["bicim"] + s2, T + bQ
    return {"pa": pa, "pb": pb, "qa": qa, "qb": qb, "d1": pa - pb, "d2": qa - qb}


def bilgi(w: dict) -> str:
    T, G = w["taban"], w["gorunen"]
    return (f"{w['ad']}. Kâğıt planör denemesi, {w['salon']}. Biçim A: {w['a']}, biçim B: {w['b']}. İlk deneme: A'yı "
            f"yalnız {w['p']} attı, 5 uçuş ortalaması {T + G} cm; B'yi yalnız {w['q']} attı, ortalama {T} cm. "
            f"Kural: aynı yönde en az {ESIK} cm kişi içi fark anlamlı sayılır.")


def konusma(w: dict, k: str) -> list[tuple[str, str]]:
    p, q, G = w["p"], w["q"], w["gorunen"]
    s = ikinci(w, k)
    t = [("Hangi biçim daha uzağa uçuyor?",
          f"Bu deneyden söyleyemem. A'yı yalnız {p}, B'yi yalnız {q} attı; aradaki {G} cm fark biçimden de, iki kişinin "
          f"atışından da gelebilir. Biçim ile kişi birbirinden ayrılmıyor."),
         ("Nasıl denersek ayırabiliriz?",
          f"Her kişi iki biçimi de atsın: {p} önce A sonra B, {q} önce B sonra A; aynı salonda, aynı sayıda uçuş. "
          f"Sonra her kişinin kendi A−B farkına bakarız; kişi etkisi böylece düşer.")]
    yeni = (f"Yeni sonuçlar: {p} A {s['pa']} cm, B {s['pb']} cm; {q} A {s['qa']} cm, B {s['qb']} cm. Şimdi ne diyorsun?")
    f_ = lambda x: f"{x}".replace("-", "−")
    hesap = (f"Kişi içi farklar: {p} {s['pa']} − {s['pb']} = {f_(s['d1'])} cm, {q} {s['qa']} − {s['qb']} = {f_(s['d2'])} cm.")
    kr = karar(s["d1"], s["d2"])
    if kr == "A":
        son = f"İkisinde de A en az {ESIK} cm daha uzun; {w['a']} biçim daha uzağa uçuyor."
    elif kr == "B":
        son = (f"İkisinde de B daha uzun. İlk deneydeki fark kişiden geliyormuş; asıl {w['b']} biçim daha uzağa uçuyor.")
    elif kr == "yok":
        son = f"İki farkın ikisi de {ESIK} cm altında; biçimler arasında belirgin fark yok, ilk fark kişiden geliyordu."
    else:
        son = ("Farklar ters yönde: bir kişide A, öbüründe B daha iyi. Bu iki kişiyle karar veremem; daha çok kişiyle ya da "
               "daha çok uçuşla denemek gerekir.")
    t.append((yeni, f"{hesap} {son}"))
    sinir = ("Hayır, bunu söyleyemem. Sonuç yalnız bu iki kişi, bu " + w["salon"] + " ve bu iki biçim için geçerli; "
             "dışarıda ya da başka atıcılarla ayrıca denemek gerekir.")
    t.append(("Bu sonuç her yerde geçerli mi?", sinir))
    return t


def tasarim_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o, o.g)
    rows = []
    for k in KOSUL:
        r = _row(bilgi(w), konusma(w, k), "deney-tasarim")
        if not r:
            return []
        r["deney"] = f"tasarim/{k}"
        rows.append(r)
    return rows


def tasarim_rows(d: dict, n: int = N_TASARIM) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-tasarim"))
    out = []
    for _ in range(n):
        c = tasarim_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_tasarim")
    return out


def tasarim_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-tasarim-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in tasarim_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-tasarim", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
