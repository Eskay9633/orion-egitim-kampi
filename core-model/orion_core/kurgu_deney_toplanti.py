"""Deney evreni · İ14 toplantı kararının geçerliliği (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ14).

Kurgu kooperatif kuralı: oylama anında salonda en az YETER üye bulunmalı; kabul, kabul oyu ret oyundan fazlaysa; çekimser yeter
sayıya girer, oy çoğunluğuna girmez. Motor oylama anını herkesin geliş/çıkış saatiyle karşılaştırır. Sonuç (oy sayısı) ile o sonucu
geçerli kılan önkoşul (yeter sayı) ayrı söylenir; bilinmeyen çıkış saati uydurulmaz. Dört koşul tek ikiz grubunda.
Gerçek kurum kuralı aktarılmaz; yeter sayı kurgu dünyasına özgüdür.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

YETER = 6
KOSUL = ("once", "sonra", "bilinmiyor", "cekimser")


def gecerli(uyeler: list[dict], oylama: int) -> dict:
    """uyeler: {ad, gel, cik (None = bilinmiyor), oy}. Döner: salonda, bilinmeyen, kabul, ret, cekimser, karar"""
    salon = [u for u in uyeler if u["gel"] <= oylama and u["cik"] is not None and u["cik"] > oylama]
    belirsiz = [u for u in uyeler if u["gel"] <= oylama and u["cik"] is None]
    say = lambda s: sum(1 for u in salon + belirsiz if u["oy"] == s)
    kabul, ret, cek = say("kabul"), say("ret"), say("çekimser")
    en_az, en_cok = len(salon), len(salon) + len(belirsiz)
    if en_az >= YETER:
        karar = "geçerli" if kabul > ret else "reddedildi"
    elif en_cok < YETER:
        karar = "geçersiz"
    else:
        karar = "belirsiz"
    return {"salon": salon, "belirsiz": belirsiz, "kabul": kabul, "ret": ret, "cekimser": cek, "karar": karar}


def _kur(o, g: random.Random) -> dict:
    ad = adlar(o, g, 7)
    oy = g.randrange(20 * 60 + 20, 21 * 60, 10)
    w = yer(o, g)
    out = {}
    for k in KOSUL:
        u = [{"ad": a, "gel": 19 * 60, "cik": 22 * 60, "oy": "kabul"} for a in ad]
        if k in ("once", "sonra", "bilinmiyor"):
            if k != "sonra":  # oylamadan sonra çıkan oyunu vermiştir (2026-12-30: önce verilmemiş sayılıyordu, Bilgi'den okunmuyordu)
                for x in u[:2]:
                    x["oy"] = "-"
            fark = g.choice([20, 30]) if k == "sonra" else -g.choice([20, 30])
            u[0]["cik"] = u[1]["cik"] = oy + fark
            if k == "bilinmiyor":
                u[1]["cik"] = None
        else:  # 7 kişiden 1'i erken çıkar → 6 = yeter; 3 kabul, 1 ret, 2 çekimser
            u[0]["cik"], u[0]["oy"] = oy - 30, "-"
            for x, v in zip(u[1:], ["kabul", "kabul", "kabul", "ret", "çekimser", "çekimser"]):
                x["oy"] = v
        out[k] = (_bilgi(w, u, oy), _konusma(u, oy, k))
    return out


def _bilgi(w, u, oy) -> str:
    ayrik = "; ".join(f"{x['ad']} {ek(saat(x['cik']), 'DA')} çıktı" if x["cik"] is not None else
                      f"{ek(x['ad'], '(n)In')} çıkışı yazılmamış" for x in u if x["cik"] != 22 * 60)
    ayri = [x for x in u if x["oy"] not in ("-", "kabul")]
    # çıkışı yazılmayan ya da oylamadan sonra çıkan üye oy vermediyse açıkça yazılır (yoksa kabul sayısı okunamaz)
    vermedi = [x["ad"] for x in u if x["oy"] == "-" and (x["cik"] is None or x["cik"] > oy)]
    oyl = ", ".join(f"{x['ad']} {x['oy']}" for x in ayri) + (", öbürleri kabul" if ayri else
                                                            "oy verenlerin hepsi kabul")
    if vermedi:
        oyl += f" ({', '.join(vermedi)} oy kullanmadı)"
    return (f"{w}. Kooperatif toplantısı. Kural: oylamada en az {YETER} üye salonda olmalı, çekimser buna "
            f"sayılır. Üyeler: {', '.join(x['ad'] for x in u)}; hepsi 19.00–22.00 orada. Ayrık: {ayrik}. "
            f"Oylama {saat(oy)}: {oyl}.")


def _konusma(u, oy, k) -> list[tuple[str, str]]:
    s = gecerli(u, oy)
    cek = f", {s['cekimser']} çekimser" if s["cekimser"] else ""
    t = [("Teklif kaç kabul oyu aldı?", f"{s['kabul']} kabul, {s['ret']} ret{cek}.")]
    n = len(s["salon"])
    cikan = [x for x in u if x["cik"] is not None and x["cik"] <= oy]
    if s["karar"] == "geçersiz":
        t.append(("Karar geçerli mi?",
                  f"Hayır. {saat(oy)} oylamasında salonda {n} üye vardı; yeter sayı {YETER}. "
                  f"{' ve '.join(x['ad'] for x in cikan)} {ek(saat(cikan[0]['cik']), 'DA')} oylamadan önce çıktı."))
        t.append(("Ama oy verenlerin hepsi kabul dedi, yine mi geçersiz?",
                  f"Evet. Oyların hepsi kabul olsa da karar için önce salonda {YETER} üye bulunmalıydı; {n} kişiyle bu şart "
                  f"sağlanmadı."))
    elif s["karar"] == "belirsiz":
        b = s["belirsiz"][0]["ad"]
        t.append(("Karar geçerli mi?",
                  f"Kesin söyleyemem. Oylamada salonda kesin olan {n} üye var; {ek(b, '(n)In')} çıkış saati yazılmamış. "
                  f"{b} oylamada oradaysa {n + 1} kişiyle yeter sayı tamam, değilse eksik."))
        t.append((f"{b} ne zaman çıktı?",
                  f"Kayıtta {ek(b, '(n)In')} çıkış saati yok; ben uydurmam. Tutanaktaki çıkış saatine bakmak gerekir."))
    elif k == "cekimser":
        t.append(("Karar geçerli mi?",
                  f"Evet. Oylamada salonda {n} üye vardı, yeter sayı {YETER}. Kabul {s['kabul']}, ret {s['ret']}; kabul fazla."))
        t.append(("Çekimserler de sayılıyor mu?",
                  f"Yeter sayıya sayılıyor, oy çoğunluğuna sayılmıyor: {s['cekimser']} çekimser salonda olduğu için {n} kişi "
                  f"tamam, karar ise {s['kabul']} kabule karşı {s['ret']} retle çıktı."))
    else:
        erken = [x for x in u if x["cik"] is not None and x["cik"] < 22 * 60]
        t.append(("Karar geçerli mi?",
                  f"Evet. {saat(oy)} oylamasında salonda {n} üye vardı, yeter sayı {YETER}; kabul {s['kabul']}, ret {s['ret']}."))
        t.append((f"{' ve '.join(x['ad'] for x in erken)} erken çıkmamış mıydı?",
                  f"Çıktılar ama {ek(saat(erken[0]['cik']), 'DA')}, oylamadan sonra; oylama anında salondaydılar, karar korunur."))
    return t


def toplanti_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "toplanti", _kur, n)


def toplanti_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("toplanti", _kur, "akil", olay_sayisi, seed)
