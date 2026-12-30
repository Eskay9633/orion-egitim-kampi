"""Deney evreni · G05 parça, bütün ve toplu bilgi (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §7).

Motor kasabanın bütün evlerini tek tek bilir (sokak, raporda mı, kooperatif üyesi mi, bağlı mı). Konuşma ise yalnız görünen
toplu bilgiyle yürür ve tek bir ev için ancak görünen sayılarla UYUMLU HER dünyada aynı sonuç çıkıyorsa kesin konuşur.
Aynı dünya dört bilgi kapsamıyla dört konuşma verir (tek ikiz grubu):
  genel   yalnız kasaba toplamı: oran tek evi kesinleştirmez; çoğunluk herkes değildir
  sokak   sokak raporu (hepsi / hiçbiri / kısmi) ve ev rapordan eski: alt grubun durumu evi belirleyebilir, kasabaya yayılmaz
  yeni    aynı rapor ama ev rapordan sonra yapılmış: eski toplam sonradan gelene uygulanmaz
  ortak   iki liste (sokak, kooperatif): iki kez sayma; ortak sayı yoksa yalnız aralık
Kesinlik `belirli()` ile hücre sayımından çıkar; test küçük dünyalarda bütün atamaları tek tek dener. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

SOKAK = ("Çınar", "Ihlamur", "Değirmen", "Pınar", "Kavak", "Bağ", "Çeşme", "Okul", "Gül", "Fırın")
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
KAPSAM = ("genel", "sokak", "yeni", "ortak")
N_PARCA = 1  # ilçe başına dünya (× 4 kapsam)


def belirli(hedef_raporda: bool, n: int, k: int, r: int | None, m: int | None) -> bool | None:
    """Görünen bilgi: kasabada n evin k'si bağlı; (varsa) rapordaki r evin m'si bağlı. Hedef raporda mı?
    Bütün uyumlu dünyalarda hedef aynıysa o değer, değilse None. Hücreler: hedef, raporun kalanı, kasabanın kalanı."""
    olur = set()
    for t in (0, 1):
        if r is None:
            if 0 <= k - t <= n - 1:
                olur.add(t)
            continue
        if hedef_raporda:
            x = m - t  # raporun kalanı (r-1 ev)
            if 0 <= x <= r - 1 and 0 <= k - m <= n - r:
                olur.add(t)
        else:
            y = k - m - t  # rapor dışı kalan (n-r-1 ev)
            if 0 <= m <= r and 0 <= y <= n - r - 1:
                olur.add(t)
    return olur.pop() == 1 if len(olur) == 1 else None


def dunya(o: Ortam, n_ev: int | None = None) -> dict:
    g = o.g
    n = n_ev or g.randrange(40, 91)
    s_rap = min(g.randrange(8, 16), n - 6)
    s_yeni = g.choice([1, 2, 3])
    tur = g.choice(["hepsi", "hepsi", "hicbiri", "kismi"])
    evler = []
    for i in range(n):
        sokakta = i < s_rap + s_yeni
        raporda = i < s_rap
        evler.append({"id": i, "sokak": sokakta, "rapor": raporda, "koop": False, "bagli": False})
    m = {"hepsi": s_rap, "hicbiri": 0, "kismi": g.randrange(1, s_rap)}[tur]
    for e in g.sample(evler[:s_rap], m):
        e["bagli"] = True
    herkes = tur == "hepsi" and g.random() < 0.12
    for e in evler[s_rap:]:
        e["bagli"] = herkes or g.random() < g.choice([0.55, 0.7, 0.85])
    # kooperatif: sokaktan birkaç ev + dışarıdan
    koop = g.sample(range(s_rap + s_yeni), g.randrange(2, 6)) + g.sample(range(s_rap + s_yeni, n), g.randrange(5, 11))
    for i in koop:
        evler[i]["koop"] = True
    yil = g.randrange(2021, 2025)
    hedef_eski = g.randrange(s_rap)
    hedef_yeni = s_rap + g.randrange(s_yeni)
    kisiler = []
    while len(kisiler) < 2:
        x = o.kisi()
        if x not in kisiler:
            kisiler.append(x)
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([t["name"] for t in o.towns]),
            "sokak": g.choice(SOKAK) + " Sokağı", "evler": evler, "tur": tur, "m": m, "r": s_rap, "yil": yil,
            "ay": g.randrange(12), "eski": hedef_eski, "yeni": hedef_yeni, "kisi": kisiler[0], "komsu": kisiler[1],
            "ev_yili": (yil - g.randrange(3, 20), yil + 1 + (g.randrange(2) if yil < 2024 else 0)),
            "ortak_var": g.random() < 0.5}


def sayilar(w: dict) -> dict:
    ev = w["evler"]
    sok = [e for e in ev if e["sokak"]]
    koop = [e for e in ev if e["koop"]]
    return {"n": len(ev), "k": sum(e["bagli"] for e in ev), "a": sum(e["bagli"] for e in sok),
            "b": sum(e["bagli"] for e in koop), "c": sum(e["bagli"] for e in ev if e["sokak"] and e["koop"]),
            "u": sum(e["bagli"] for e in ev if e["sokak"] or e["koop"]), "ns": len(sok), "nk": len(koop)}


def _rapor_cumle(w):
    r, m = w["r"], w["m"]
    tarih = f"{AYLAR[w['ay']]} {w['yil']}"
    if w["tur"] == "hepsi":
        return f"{tarih} raporu: {ek(w['sokak'], '(n)DAki')} {r} evin hepsi bağlı."
    if w["tur"] == "hicbiri":
        return f"{tarih} raporu: {ek(w['sokak'], '(n)DAki')} {r} evin hiçbiri bağlı değil."
    return f"{tarih} raporu: {ek(w['sokak'], '(n)DAki')} {r} evin {ek(m, '(s)I')} bağlı."


def _evet(v: bool | None) -> str:
    return {True: "bağlı", False: "bağlı değil"}[v]


def _soru_ev(x):
    return f"{ek(x, '(n)In')} evinde internet var mı?"


def _gercek(w, idx, onceki: bool | None, x) -> tuple[str, str]:
    v = w["evler"][idx]["bagli"]
    q = f"Belediye kaydına göre {ek(x, '(n)In')} evi {_evet(v)}. Önceki cevabın tutuyor mu?"
    if onceki is None:
        a = f"Kesin konuşmamıştım; kayıt eksiği tamamladı: {ek(x, '(n)In')} evi {_evet(v)}."
    else:
        assert onceki == v
        a = f"Evet, tutuyor. Kayıt da {ek(x, '(n)In')} evinin {'bağlı olduğunu' if v else 'bağlı olmadığını'} gösteriyor."
    return q, a


def konusma(w: dict, kapsam: str) -> tuple[str, list[tuple[str, str]]]:
    s = sayilar(w)
    n, k = s["n"], s["k"]
    x, sok = w["kisi"], w["sokak"]
    temel = f"{w['ad']}. {w['kasaba']}: {n} evin {ek(k, '(s)I')} internete bağlı."
    if kapsam == "genel":
        v = belirli(False, n, k, None, None)
        b = f"{temel} {x} {ek(sok, '(n)DA')} oturuyor."
        if v is None:
            a1 = f"Kesin değil. Kasabada {n} evin {ek(k, '(s)I')} bağlı, {ek(n - k, '(s)I')} değil; genel oran tek bir evi göstermez."
        else:
            a1 = f"Evet. Kasabadaki {n} evin hepsi bağlı, {ek(x, '(n)In')} evi de." if v else \
                f"Hayır. Kasabada bağlı ev yok."
        if 0 < k < n and k * 2 > n:
            a2 = f"Hayır. Çoğunluk herkes demek değil: {n - k} ev bağlı değil."
        elif k == n:
            a2 = f"Bu kasabada gerçekten herkes bağlı: {n} evin {ek(n, '(s)I')} de."
        else:
            a2 = f"Burada çoğunluk bile bağlı değil: {n} evin yalnız {ek(k, '(s)I')} bağlı."
        turns = [(_soru_ev(x), a1), ("Evlerin çoğu bağlıysa herkes bağlı sayılmaz mı?", a2),
                 _gercek(w, w["eski"], v, x)]
        return b, turns
    if kapsam in ("sokak", "yeni"):
        idx = w["eski"] if kapsam == "sokak" else w["yeni"]
        ev_yili = w["ev_yili"][0 if kapsam == "sokak" else 1]
        raporda = kapsam == "sokak"
        v = belirli(raporda, n, k, w["r"], w["m"])
        b = f"{temel} {_rapor_cumle(w)} {ek(x, '(n)In')} evi {ek(sok, '(n)DA')}, {ek(ev_yili, 'DA')} yapıldı."
        if v is not None and raporda and w["tur"] != "kismi":
            a1 = (f"Evet. Rapora göre {ek(sok, '(n)DAki')} {w['r']} evin hepsi bağlı ve {ek(x, '(n)In')} evi rapordan önce yapılmış."
                  if v else f"Hayır. Rapora göre {ek(sok, '(n)DAki')} {w['r']} evin hiçbiri bağlı değil ve {ek(x, '(n)In')} evi "
                            f"rapordan önce yapılmış.")
        elif v is not None:
            a1 = f"Evet. Kasabadaki {n} evin hepsi bağlı; bu {ek(x, '(n)In')} evini de kapsar." if v else \
                "Hayır. Kasabada bağlı ev yok."
        elif raporda:
            a1 = f"Kesin değil. Raporda {w['r']} evin {ek(w['m'], '(s)I')} bağlı ama hangileri olduğu yazmıyor."
        else:
            a1 = (f"Kesin değil. {AYLAR[w['ay']]} {w['yil']} raporu yalnız o gün sokaktaki {w['r']} evi "
                  f"sayıyor; {ek(x, '(n)In')} evi {ek(ev_yili, 'DA')}, rapordan sonra yapıldı.")
        if raporda:
            q2 = "O zaman kasabadaki bütün evler de öyle mi?"
            if k == n:
                a2 = f"Kasabada gerçekten hepsi bağlı ({n} evin {ek(n, '(s)I')}), ama bunu sokak raporu değil kasaba sayısı söylüyor."
            elif k == 0:
                a2 = "Kasabada gerçekten hiçbir ev bağlı değil, ama bunu sokak raporu değil kasaba sayısı söylüyor."
            else:
                a2 = f"Hayır. Bir sokağın durumu bütün kasabaya yayılmaz: kasabada {n} evin {ek(k, '(s)I')} bağlı."
        else:
            q2 = "Rapor sokağın tamamını saymış, o zaman onunki de aynıdır, değil mi?"
            a2 = (f"Hayır. Rapordaki sayı yalnız saydığı {w['r']} ev için; sonradan yapılan eve uygulanmaz."
                  if v is None else f"Rapor yüzünden değil, kasaba sayısı yüzünden: {n} evin {ek(k, '(s)I')} bağlı.")
        return b, [(_soru_ev(x), a1), (q2, a2), _gercek(w, idx, v, x)]
    # ortak: iki liste, iki kez sayma
    a, bb, c, u = s["a"], s["b"], s["c"], s["u"]
    b = (f"{w['ad']}. {w['kasaba']}. {ek(sok, '(n)DA')} {a} bağlı ev var. Kooperatif üyelerinin evlerinden {bb} tanesi bağlı.")
    if w["ortak_var"]:
        b += f" İki listede de geçen {c} bağlı ev var." if c else " İki listede ortak bağlı ev yok."
        a1 = (f"{u} ev. {a} + {bb} − {c} = {u}; iki listede de geçen {c} ev bir kez sayılır." if c else
              f"{u} ev. Ortak ev olmadığı için {a} + {bb} = {u}.")
        a2 = (f"Hayır, {c} ev iki kez sayılmış olur; doğrusu {u}." if c else
              f"Bu sefer evet: iki listede ortak bağlı ev yok, {a} + {bb} = {u}.")
        q3, a3 = (f"{w['komsu']} hem {ek(sok, '(n)DA')} oturuyor hem kooperatif üyesi. Evi kaç kez sayılır?",
                  "Bir kez. Aynı ev iki listede geçse de tek evdir.")
    else:
        a1 = (f"Kesin değil: iki listede ortak ev olabilir. En az {max(a, bb)}, en çok {a + bb} ev; kesin sayı için iki "
              f"listede de geçen ev sayısı gerekir.")
        a2 = f"Ancak iki listede hiç ortak ev yoksa; bunu söyleyen bir kayıt yok."
        q3 = (f"Belediye yazdı: iki listede de geçen {c} bağlı ev var. Şimdi kaç?" if c else
              "Belediye yazdı: iki listede ortak bağlı ev yok. Şimdi kaç?")
        a3 = (f"Artık kesin: {u} ev. {a} + {bb} − {c} = {u}; ortak evler bir kez sayılır." if c else
              f"Artık kesin: {u} ev. Ortak ev olmadığı için iki sayı doğrudan toplanır, {a} + {bb} = {u}.")
    return b, [("İki listede toplam kaç bağlı ev var?", a1), (f"{a + bb} diyebilir miyiz?", a2), (q3, a3)]


def parca_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for kp in KAPSAM:
        b, turns = konusma(w, kp)
        r = _row(b, turns, "deney-parca")
        if not r:
            return []
        r["deney"] = f"parca/{kp}"
        r["parca"] = {"kapsam": kp, **sayilar(w)}
        rows.append(r)
    return rows


def parca_rows(d: dict, n: int = N_PARCA) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-parca"))
    out = []
    for _ in range(n):
        c = parca_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_parca")
    return out


def parca_sinavi(dunya_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-parca-sinavi-{seed}"))
    out = []
    for _ in range(dunya_sayisi):
        for r in parca_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-parca", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
