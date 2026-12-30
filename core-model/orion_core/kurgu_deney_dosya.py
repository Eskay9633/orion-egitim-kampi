"""Deney evreni · İ12 çok cihazlı dosya ve sürüm çakışması (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ12).

Kasabanın servis listesi (yolcu → biniş durağı) sabah iki cihazda aynıdır. Telefonda ve bilgisayarda ayrı düzenlenir. Motor
üç yollu birleştirir: bir alan yalnız bir cihazda değiştiyse o değişiklik alınır, ikisinde aynı değere değiştiyse çakışma yoktur,
ikisinde farklı değiştiyse (ya da biri sildi, öbürü düzenlediyse) gerçek çakışmadır ve Orion seçim yapmadan sorar.
En yeni tarihli dosya bütün doğru bilgiyi içermeyebilir. Ortak başlangıç bilinmiyorsa kimin neyi değiştirdiği söylenemez.
Beş koşul tek ikiz grubunda. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

DURAK = ("Çarşı", "Okul", "Cami", "Köprü", "Pazar", "Sağlık Ocağı", "Fırın", "Meydan")
KOSUL = ("bagimsiz", "cakisma", "ayni", "sil_duzen", "baslangic_yok")
SIL = None
N_DOSYA = 1


def birlestir(taban: dict, a: dict, b: dict) -> tuple[dict, list]:
    """Üç yollu birleştirme: (birleşik liste, çakışan yolcular)"""
    out, cak = {}, []
    for k in sorted(set(taban) | set(a) | set(b)):
        t, x, y = taban.get(k, SIL), a.get(k, SIL), b.get(k, SIL)
        if x == y:
            v = x
        elif x == t:
            v = y
        elif y == t:
            v = x
        else:
            cak.append(k)
            continue
        if v is not SIL:
            out[k] = v
    return out, cak


def fark(t: dict, x: dict) -> list[tuple[str, object, object]]:
    return [(k, t.get(k, SIL), x.get(k, SIL)) for k in sorted(set(t) | set(x)) if t.get(k, SIL) != x.get(k, SIL)]


def _fark_yazi(f: list, cihaz: str) -> str:
    if not f:
        return f"{cihaz.capitalize()} hiçbir şey değişmemiş."
    p = []
    for k, eski, yeni in f:
        if eski is SIL:
            p.append(f"listeye yeni bir yolcu eklenmiş: {k}, {ek(yeni, 'DAn')} binecek")
        elif yeni is SIL:
            p.append(f"{k} listeden çıkarılmış")
        else:
            p.append(f"{ek(k, '(n)In')} durağı {eski} iken {yeni} yapılmış")
    return f"{cihaz.capitalize()} " + "; ".join(p) + "."


def _liste(x: dict) -> str:
    return ", ".join(f"{k}: {v}" for k, v in sorted(x.items()))


def dunya(o: Ortam, taban_kisi: list[str], g: random.Random, kosul: str) -> dict:
    kisi = taban_kisi[:3]
    yeni = taban_kisi[3]
    taban = {k: g.choice(DURAK) for k in kisi}
    x = kisi[0]
    d1, d2 = g.sample([d for d in DURAK if d != taban[x]], 2)
    tel, pc = dict(taban), dict(taban)
    if kosul in ("bagimsiz", "baslangic_yok"):
        tel[x] = d1
        pc[yeni] = g.choice(DURAK)
    elif kosul == "cakisma":
        tel[x], pc[x] = d1, d2
    elif kosul == "ayni":
        tel[x] = pc[x] = d1
        pc[yeni] = g.choice(DURAK)
    else:  # telefonda silindi, bilgisayarda düzenlendi
        del tel[x]
        pc[x] = d1
    return {"taban": taban, "tel": tel, "pc": pc, "kosul": kosul, "x": x}


def konusma(w: dict) -> list[tuple[str, str]]:
    t, a, b, k = w["taban"], w["tel"], w["pc"], w["kosul"]
    dif = fark(a, b)
    ayr = "; ".join(f"{y}: telefonda {v1 or 'yok'}, bilgisayarda {v2 or 'yok'}" for y, v1, v2 in dif)
    out = [("Telefondaki servis listesiyle bilgisayardaki farklı görünüyor. Neden?",
            f"İki kopya ayrı ayrı düzenlenmiş. Farklı olanlar: {ayr}.")]
    if k == "baslangic_yok":
        bilemem = "Sabahki ortak liste elimde yok; hangi cihazda neyin değiştiğini kesin söyleyemem."
        out.append(("Telefonda ne değişmiş?", bilemem))
        out.append(("En yeni tarihli bilgisayardaki; onu tutayım mı?",
                    f"Tarih tek başına yetmez. Ortak başlangıç olmadan bir farkın eklenmiş mi, silinmiş mi olduğunu bilemem. "
                    f"Sabahki listeye bakarsak birleştirebilirim."))
        return out
    out.append(("Telefonda ne değişmiş?", _fark_yazi(fark(t, a), "telefonda")))
    out.append(("Bilgisayarda?", _fark_yazi(fark(t, b), "bilgisayarda")))
    son, cak = birlestir(t, a, b)
    if not cak:
        kayip = [y for y, _, v in fark(t, a) if b.get(y, SIL) != v]
        neden = (f"En yeni dosyayı tutarsak telefondaki değişiklik ({', '.join(kayip)}) kaybolur. " if kayip
                 else "İki cihaz aynı değişikliği yapmış, çakışma yok. ")
        out.append(("En yeni tarihli bilgisayardaki; onu tutayım mı?",
                    f"{neden}İki değişiklik birbirine dokunmuyor, ikisi de korunabilir. Birleşik liste: {_liste(son)}."))
    else:
        y = cak[0]
        v1, v2 = a.get(y, SIL), b.get(y, SIL)
        s1 = f"{y} listeden çıkarılmış" if v1 is SIL else f"{ek(y, '(n)In')} durağı {ek(v1, '(y)A')} çevrilmiş"
        s2 = f"{y} listeden çıkarılmış" if v2 is SIL else f"{ek(y, '(n)In')} durağı {ek(v2, '(y)A')} çevrilmiş"
        kalan = {k2: v for k2, v in son.items()}
        out.append(("En yeni tarihli bilgisayardaki; onu tutayım mı?",
                    f"Burada gerçek bir çakışma var: telefonda {s1}, bilgisayarda {s2}. Hangisinin doğru olduğunu ben "
                    f"seçemem; sana sormam gerekir. Geri kalanı çakışmasız: {_liste(kalan) or 'başka kayıt yok'}."))
    return out


def bilgi(w: dict, ad: str, saat: tuple[str, str]) -> str:
    bas = "" if w["kosul"] == "baslangic_yok" else f"Sabah 08.00 ortak liste: {_liste(w['taban'])}. "
    return (f"{ad}. Servis listesi iki cihazda. {bas}Telefon ({saat[0]}): {_liste(w['tel'])}. "
            f"Bilgisayar ({saat[1]}): {_liste(w['pc'])}.")


def dosya_ikiz(o: Ortam) -> list[dict]:
    g = o.g
    from .kurgu_deney_basvuru import farkli_adlar
    adlar = farkli_adlar(o, g, 4)
    ad = g.choice(S_DUNYA_E if o.sinav else DUNYA_E)
    tohum = g.random()
    saat = ("10.40", "11.15")
    rows = []
    for k in KOSUL:
        w = dunya(o, adlar, random.Random(f"{tohum}-{k}"), k)
        r = _row(bilgi(w, ad, saat), konusma(w), "deney-dosya")
        if not r:
            return []
        r["deney"] = f"dosya/{k}"
        rows.append(r)
    return rows


def dosya_rows(d: dict, n: int = N_DOSYA) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-dosya"))
    out = []
    for _ in range(n):
        c = dosya_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_dosya")
    return out


def dosya_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-dosya-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in dosya_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "okuma", "tur": "deney-dosya", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
