"""Deney evreni · D03 imkânsız hedefi açıklama (Simülasyon V6, 5B.3; 10 belgesi D03).

G03 (`kurgu_deney_oncelik`) uygun seçenek yoksa boş döner. Burada Orion NEDEN olmadığını söyler: şartların en küçük
çatışan kümesi (çekirdek) bulunur. Yalnız kullanıcının önceden izin verdiği gevşetme önerilir; izin yoksa karar kullanıcıya
bırakılır (hangi şarttan vazgeçerse ne olacağı motorla gösterilir, biri dayatılmaz). Dört kol tek ikiz grubunda:
uygun salon var; iki şart çatışıyor ve bütçe esnetmesi önceden izinli; iki şart çatışıyor, izin yok; tek şart kendi başına
imkânsız (gevşetmenin yararı yok). Salonlar kurgudur.
"""
from __future__ import annotations

import itertools
import random

from .kurgu_deney_alan import satirlar, sinav, yer

KOSUL = ("var", "izinli", "izinsiz", "tek")
SALON = ["Çınar", "Lale", "Ilgın", "Mavi Kapı", "Ekin", "Yelken", "Kuyu Başı", "Değirmen"]
SART = ("kisi", "fiyat", "km")
SART_AD = {"kisi": "kişi sayısı", "fiyat": "bütçe", "km": "uzaklık"}


def uyar(s: dict, sart: str, istek: dict) -> bool:
    return s["kisi"] >= istek["kisi"] if sart == "kisi" else s[sart] <= istek[sart]


def cekirdek(salonlar: list[dict], istek: dict) -> tuple[str, ...]:
    """Hiçbir salonun birlikte karşılayamadığı en küçük şart kümesi; hepsi karşılanıyorsa ()"""
    for n in (1, 2, 3):
        for kume in itertools.combinations(SART, n):
            if not any(all(uyar(s, x, istek) for x in kume) for s in salonlar):
                return kume
    return ()


def coz(salonlar: list[dict], istek: dict, esnek: int | None) -> dict:
    uygun = [s for s in salonlar if all(uyar(s, x, istek) for x in SART)]
    if uygun:
        return {"durum": "var", "salon": min(uygun, key=lambda s: s["fiyat"])}
    c = cekirdek(salonlar, istek)
    tekler = [x for x in SART if not any(uyar(s, x, istek) for s in salonlar)]
    if len(tekler) > 1:  # birden çok şart tek başına imkânsız: tek bir çekirdek yanıltır, bu derste kullanılmaz
        return {"durum": "coklu", "cekirdek": tuple(tekler)}
    if len(c) == 1:
        return {"durum": "tek", "sart": c[0], "en": max(salonlar, key=lambda s: s["kisi"]) if c[0] == "kisi"
                else min(salonlar, key=lambda s: s[c[0]])}
    if len(c) == 3:  # her ikili karşılanıyor, üçü birden değil: bu derste kullanılmaz
        return {"durum": "uc", "cekirdek": c}
    if esnek and "fiyat" in c:
        gevsek = dict(istek, fiyat=esnek)
        u = [s for s in salonlar if all(uyar(s, x, gevsek) for x in SART)]
        if u:
            return {"durum": "izinli", "cekirdek": c, "salon": min(u, key=lambda s: s["fiyat"])}
    yollar = {}
    for x in c:
        u = [s for s in salonlar if all(uyar(s, y, istek) for y in SART if y != x)]
        if u:
            yollar[x] = min(u, key=lambda s: abs(s[x] - istek[x]))
    return {"durum": "izinsiz", "cekirdek": c, "yollar": yollar}


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    for _ in range(400):
        ad = g.sample(SALON, 4)
        salonlar = [{"ad": a, "kisi": g.randrange(4, 21) * 10, "fiyat": g.randrange(10, 61) * 100,
                     "km": g.randrange(1, 16)} for a in ad]
        out = {}
        for k in KOSUL:
            for _ in range(200):
                istek = {"kisi": g.randrange(4, 23) * 10, "fiyat": g.randrange(10, 61) * 100, "km": g.randrange(2, 16)}
                esnek = istek["fiyat"] + g.randrange(5, 21) * 100 if k == "izinli" else None
                r = coz(salonlar, istek, esnek)
                if r["durum"] == k and (k != "izinsiz" or len(r["yollar"]) == 2):
                    out[k] = (_bilgi(w, salonlar, istek, esnek), [(g.choice(SORU), _cevap(r, istek, esnek))])
                    break
            else:
                break
        if len(out) == 4:
            return out
    return {}


SORU = ["Bu şartlarla hangi salonu tutalım?", "İsteğime uyan salon hangisi?", "Hangi salonu ayırtayım?"]


def _s(s: dict) -> str:
    return f"{s['ad']} ({s['kisi']} kişi, {s['fiyat']} TL, {s['km']} km)"


def _bilgi(w, salonlar, istek, esnek) -> str:
    e = f" Gerekirse bütçeyi {esnek} TL'ye çıkarabilirim, demişti." if esnek else ""
    return (f"{w}. Düğün salonları: " + "; ".join(_s(s) for s in salonlar) +
            f". İstek: en az {istek['kisi']} kişi, en çok {istek['fiyat']} TL, en çok {istek['km']} km.{e}")


def _sart_metni(x, istek) -> str:
    return {"kisi": f"en az {istek['kisi']} kişi", "fiyat": f"en çok {istek['fiyat']} TL",
            "km": f"en çok {istek['km']} km"}[x]


def _cevap(r, istek, esnek) -> str:
    if r["durum"] == "var":
        return f"{_s(r['salon'])} üç şartın üçünü de karşılıyor; uyanların en ucuzu bu."
    if r["durum"] == "tek":
        x, s = r["sart"], r["en"]
        return (f"Bu istekle olmaz: {_sart_metni(x, istek)} şartını tek başına hiçbir salon karşılamıyor, en yakını {_s(s)}. "
                f"Öteki şartları gevşetmek bunu çözmez; ancak {SART_AD[x]} değişirse seçenek çıkar.")
    a, b = r["cekirdek"]
    bas = (f"Üç şartı birden karşılayan salon yok. Çatışan iki şart: {_sart_metni(a, istek)} ve {_sart_metni(b, istek)}; "
           "ikisini birlikte karşılayan tek salon yok.")
    if r["durum"] == "izinli":
        return f"{bas} Bütçeyi {esnek} TL'ye çıkarabileceğini söylemiştin; o sınırla {_s(r['salon'])} uyuyor."
    yol = " ya da ".join(f"{SART_AD[x]} şartından vazgeçersen {_s(s)}" for x, s in r["yollar"].items())
    return f"{bas} Hangisinden vazgeçileceğine sen karar ver: {yol}."


def imkansiz_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "imkansiz", _kur, n)


def imkansiz_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("imkansiz", _kur, "akil", olay, seed)
