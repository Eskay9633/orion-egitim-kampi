"""Sağlık ve ulaşım zinciri (2026-12-28, sahibin onayı: "sağlık ve ulaşımı zincire bağla: yol kapanır, ilaç gecikir,
klinik dolar").

Üç halka tek konuşmada, her tur öncekinin sonucunu taşır (tür `deney-saglik`, zincir3'ün kalıbı):

  1. yol      yağış → köy yolunun kapalı günleri
              esik: o günün yağışı R mm'yi geçerse kapanır
              birikim: o gün ile önceki günün yağışı toplamı R2 mm'yi geçerse kapanır (zemin doyar)
              onarim: yağış R mm'yi geçerse kapanır; ayrıca duyurulan onarım günü kapalı
  2. ilaç     yolun kapalı günleri → eczanede ilacın yetmediği günler (stok gün gün)
              gunluk: kamyon her gün Q kutu getirir; yol kapalıysa gelmez
              haftalik: kamyon yalnız X. gün 3Q kutu getirir; yol o gün kapalıysa ilk açık güne kalır
              yedek: kamyon her gün Q kutu; yol kapalıysa yedek depodan yarısı gelir
  3. klinik   ilacın yetmediği günler → hastanın klinikte ilk yer bulduğu gün
              sira: günde C hasta; ilaç yetmeyen gün E kişi reçete için gelir; taşan ertesi güne kalır
              red: aynı, ama taşan geri çevrilir (ertesi güne kalmaz)
              koy: sira gibi; ayrıca yol kapalı gün köyden gelen V hasta gelemez, yolun açıldığı ilk gün gelir
                   (yoldan kliniğe doğrudan bir yol: ilaç halkasından geçmeyen etki)

Karşı olgu turu zincirin her halkasından başlayabilir: yağış (yol), eczanenin başlangıç stoğu (ilaç), kliniğin kapasitesi
ya da hastanın gideceği gün (yalnız son halka). Orion zinciri baştan izler, her halkada değişip değişmediğini sırayla
söyler, etkinin durduğu yeri ve kestirme yolu yazar. Gerçekleşeni motor hesaplar. Sınav `saglik_sinavi`: sınav adları ve
eğitimde hiç görülmemiş işleyiş birleşimleri (`AYRIK`, ~1/6). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
import re
import zlib
from itertools import product

from .kurgu_deney import ROOM, Ortam, gun
from .kurgu_deney_bag import _duyuru_ekle, _gunler, _row

GUN = 6
N_SAGLIK = 10  # ilçe başına ikiz
Y, E, K = ["esik", "birikim", "onarim"], ["gunluk", "haftalik", "yedek"], ["sira", "red", "koy"]
AYRIK = {c for c in product(Y, E, K) if zlib.crc32("|".join(c).encode()) % 6 == 0}
HALKA = [["yol"], ["ilaç", "ilac", "eczane"], ["klini"]]  # puanlayıcı için halkaların sözcük kökleri
ACILIS = ["Merhaba, ben {k}.", "{k} ben.", "Selam, {k} yazıyor.", ""]


def dunya(g: random.Random, sinav: bool, adlar: list[str]) -> dict | None:
    for _ in range(40):
        c = (g.choice(Y), g.choice(E), g.choice(K))
        if (c in AYRIK) == sinav:
            break
    else:
        return None
    y, e, k = c
    return {"ad": g.choice(adlar), "y": (y, {"R": g.choice([10, 12, 15, 20]), "R2": g.choice([20, 25, 30]),
                                              "onarim": g.randint(1, GUN)}),
            "e": (e, {"Q": g.choice([4, 5, 6, 8]), "X": g.randint(1, 3)}),
            "k": (k, {"C": g.choice([12, 15, 18, 20]), "E": g.choice([3, 4, 5, 6]), "V": g.choice([3, 4, 5])})}


def rel(w: dict) -> tuple:
    return (w["y"][0], w["e"][0], w["k"][0])


def kural(w: dict) -> list[str]:
    (y, py), (e, pe), (k, pk) = w["y"], w["e"], w["k"]
    ky = {"esik": f"Köy yolu, yağış {py['R']} mm'yi geçen gün kapanır.",
          "birikim": f"Köy yolu, o günle önceki günün yağışı toplamı {py['R2']} mm'yi geçerse kapanır (zemin doyar).",
          "onarim": f"Köy yolu yağış {py['R']} mm'yi geçen gün kapanır; ayrıca {gun(py['onarim'])} onarım için kapalı."}[y]
    ke = {"gunluk": f"İlaç kamyonu her gün {pe['Q']} kutu getirir; yol kapalıysa gelmez.",
          "haftalik": f"İlaç kamyonu yalnız {gun(pe['X'])} {3 * pe['Q']} kutu getirir; yol o gün kapalıysa ilk açık güne kalır.",
          "yedek": f"İlaç kamyonu her gün {pe['Q']} kutu getirir; yol kapalıysa yedek depodan {pe['Q'] // 2} kutu gelir."}[e]
    kk = {"sira": f"Klinik günde {pk['C']} hasta bakar; ilaç yetmeyen gün {pk['E']} kişi reçete için gelir; taşan ertesi güne kalır.",
          "red": f"Klinik günde {pk['C']} hasta bakar; ilaç yetmeyen gün {pk['E']} kişi reçete için gelir; taşan geri çevrilir.",
          "koy": f"Klinik günde {pk['C']} hasta bakar; ilaç yetmeyen gün {pk['E']} kişi reçete için gelir; taşan ertesi güne "
                 f"kalır; yol kapalı gün köyden {pk['V']} hasta gelemez, yolun açıldığı ilk gün gelir."}[k]
    return [ky, ke, kk]


# ---------------------------------------------------------------- motor: üç halka, gün gün

def kos_yol(w: dict, s: dict) -> dict:
    y, p = w["y"]
    kapali, iz = [], []
    for d in range(1, GUN + 1):
        mm = s["yagis"][d]
        if y == "birikim":
            top = mm + s["yagis"][d - 1]
            kap = top > p["R2"]
            neden = f"yağış {s['yagis'][d - 1]} + {mm} = {top} mm {'>' if kap else '≤'} {p['R2']}"
        else:
            kap = mm > p["R"]
            neden = f"yağış {mm} mm {'>' if kap else '≤'} {p['R']}"
            if y == "onarim" and d == p["onarim"]:
                kap, neden = True, "onarım"
        if kap:
            kapali.append(d)
        iz.append(f"{gun(d)}: {neden}, yol {'kapalı' if kap else 'açık'}.")
    return {"kapali": kapali, "iz": iz}


def kos_ilac(w: dict, s: dict, kapali: list[int]) -> dict:
    e, p = w["e"]
    stok, yok, iz = s["S0"], [], []
    gelecek = p["X"]  # haftalık kamyonun günü (yol kapalıysa kayar)
    for d in range(1, GUN + 1):
        acik = d not in kapali
        if e == "gunluk":
            gel = p["Q"] if acik else 0
            soz = f"kamyon +{gel}" if acik else "yol kapalı, kamyon yok"
        elif e == "yedek":
            gel = p["Q"] if acik else p["Q"] // 2
            soz = f"kamyon +{gel}" if acik else f"yol kapalı, yedek depodan +{gel}"
        else:
            gel = 0
            soz = "kamyon günü değil"
            if d == gelecek:
                if acik:
                    gel, soz = 3 * p["Q"], f"kamyon +{3 * p['Q']}"
                else:
                    gelecek, soz = d + 1, "kamyon günü ama yol kapalı, kamyon ertesi güne kaldı"
        stok += gel
        if stok < s["c"]:
            yok.append(d)
            iz.append(f"{gun(d)}: {soz}, stok {stok} kutu, {s['c']} kutuya yetmiyor; kalan 0.")
            stok = 0
        else:
            stok -= s["c"]
            iz.append(f"{gun(d)}: {soz}, satış {s['c']}, kalan {stok}.")
    return {"yok": yok, "iz": iz}


def kos_klinik(w: dict, s: dict, kapali: list[int], yok: list[int], esit_bos: bool = False) -> dict:
    """esit_bos: sınırı yanlış okuyan kasabalının hesabı (C hasta gelince de yer var sanar; `kurgu_deney_hata`)"""
    k, p = w["k"]
    devir, bekleyen, iz, ilk = 0, 0, [], None
    for d in range(1, GUN + 1):
        parca, yuk = [f"{s['D0']} hasta"], s["D0"]
        if d in yok:
            parca.append(f"{p['E']} reçete")
            yuk += p["E"]
        if devir:
            parca.append(f"{devir} dünden kalan")
            yuk += devir
        if k == "koy":
            if d in kapali:
                parca.append(f"köyden {p['V']} kişi gelemedi")
                yuk -= p["V"]
                bekleyen += p["V"]
            elif bekleyen:
                parca.append(f"köyden {bekleyen} kişi geldi")
                yuk += bekleyen
                bekleyen = 0
        hesap = parca[0] + "".join((" − " if "gelemedi" in x else " + ") + x for x in parca[1:])
        if len(parca) > 1:
            hesap += f" = {yuk}"
        bos = yuk <= p["C"] if esit_bos else yuk < p["C"]
        if d >= s["A"] and bos and ilk is None:
            ilk = d
            iz.append(f"{gun(d)}: {hesap} {'≤' if esit_bos else '<'} {p['C']}, yer var.")
            break
        devir = max(0, yuk - p["C"]) if k != "red" else 0
        if bos:
            iz.append(f"{gun(d)}: {hesap} < {p['C']}" + (", yer var ama gitmiyorum." if d < s["A"] else "."))
        else:
            iz.append(f"{gun(d)}: {hesap} ≥ {p['C']}, dolu" + (f", {devir} kişi ertesi güne kalıyor." if devir else
                                                                      (", taşan geri çevriliyor." if k == "red" and yuk > p["C"] else ".")))
    return {"ilk": ilk, "iz": iz}


def kos(w: dict, s: dict) -> tuple[dict, dict, dict]:
    yo = kos_yol(w, s)
    il = kos_ilac(w, s, yo["kapali"])
    kl = kos_klinik(w, s, yo["kapali"], il["yok"])
    return yo, il, kl


def sonuc_yol(o: dict) -> str:
    return f"yol {_gunler(o['kapali'])} kapalı" if o["kapali"] else "yol bu hafta hiç kapanmıyor"


def sonuc_ilac(o: dict) -> str:
    return f"ilaç {_gunler(o['yok'])} yetmiyor" if o["yok"] else "ilaç her gün yetiyor"


def sonuc_klinik(o: dict) -> str:
    return f"klinikte ilk yer {gun(o['ilk'])}" if o["ilk"] else "bu hafta klinikte yer yok"


# ---------------------------------------------------------------- konuşma

def olay(o: Ortam, w: dict) -> dict:
    g = o.g
    t = g.choice(o.towns)
    rain = (o.rain or {}).get(t["name"]) if isinstance(o.rain, dict) else None
    y0 = 0
    if rain:  # ilçe kaydından bir hafta; çoğu kez yağışlı haftalardan biri (kuru hafta zincir öğretmez)
        bas = [g.randrange(0, max(1, len(rain) - GUN - 1)) for _ in range(8)]
        yagisli = [b for b in bas if max(rain[b:b + GUN + 1] or [0]) > 10]
        y0 = g.choice(yagisli) if yagisli and g.random() < 0.85 else bas[0]
    yag = {d: (rain[y0 + d] if rain and y0 + d < len(rain) else g.choice([0, 0, 2, 5, 9, 13, 17, 24])) for d in range(GUN + 1)}
    return {"yagis": yag, "S0": g.choice([4, 6, 8, 10, 12]), "c": g.choice([3, 4, 5, 6]), "D0": w["k"][1]["C"] - g.choice([1, 2, 2, 3, 5]),  # ilaç yetmeyen gün kliniği doldurabilsin
            "A": g.randint(1, 4), "kasaba": t["name"]}


def _yagis(y: dict) -> str:
    return "Yağış: " + ", ".join(("dün" if d == 0 else gun(d)) + f" {v} mm" for d, v in sorted(y.items())) + "."


def _karsi(g: random.Random, s: dict, w: dict) -> list[tuple[str, dict, str]]:
    out = []
    d, mm = g.randint(1, GUN), g.choice([0, 3, 14, 22, 30])
    if s["yagis"][d] != mm:
        out.append((f"{gun(d)} yağış {s['yagis'][d]} değil {mm} mm olsaydı", {**s, "yagis": {**s["yagis"], d: mm}}, "yagis"))
    s0 = g.choice([v for v in (2, 4, 6, 10, 14, 20) if v != s["S0"]])
    out.append((f"eczanede başta {s['S0']} değil {s0} kutu olsaydı", {**s, "S0": s0}, "stok"))
    a = g.choice([v for v in range(1, 5) if v != s["A"]])
    out.append((f"kliniğe {gun(s['A'])} değil {gun(a)} gitseydim", {**s, "A": a}, "gun"))
    g.shuffle(out)
    return out


def _cap(w: dict, c: int) -> dict:
    k, p = w["k"]
    return {**w, "k": (k, {**p, "C": c})}


def konusma(o: Ortam, hedef: bool | None = None) -> dict | None:
    g, sinav = o.g, o.sinav
    w = dunya(g, sinav, o.adlar)
    if not w:
        return None
    s = olay(o, w)
    yo, il, kl = kos(w, s)
    if not yo["kapali"] and g.random() < 0.7:
        return None  # yolu hiç kapanmayan hafta zinciri öğretmez; azı kalsın
    if not il["yok"] and g.random() < 0.5:
        return None
    if not any("dolu" in x for x in kl["iz"]) and g.random() < 0.6:
        return None  # klinik halkası hep boş geçerse zincirin son halkası öğrenilmez
    kisi = o.kisi()
    acilis = g.choice(ACILIS).format(k=kisi)
    q1 = " ".join(x for x in [acilis, f"{s['kasaba']} köyünde oturuyorum, köy yolu ilçe merkezine çıkıyor.", _yagis(s["yagis"]),
                              g.choice(["Bu hafta yol hangi günler kapalı olur?", "Köy yolu bu hafta hangi günler kapanır?"])] if x)
    a1 = g.choice(["Gün gün bakıyorum. ", "Yol kuralını her güne uyguluyorum. ", f"{s['kasaba']} yolu için gün gün: "]) \
        + " ".join(yo["iz"]) + f" Sonuç: {sonuc_yol(yo)}."
    q2 = (f"Eczanede ilacımdan başta {s['S0']} kutu var, günde {s['c']} kutu satılıyor. "
          + g.choice(["Bu yol durumuyla ilaç hangi günler yetmez?", "Yol kapanınca ilaç hangi günler bulunmaz?"]))
    a2 = f"Önceki hesaptan {sonuc_yol(yo)}. " + " ".join(il["iz"]) + f" Sonuç: {sonuc_ilac(il)}."
    q3 = (f"Kliniğe her gün {s['D0']} hasta geliyor. Ben {gun(s['A'])} ve sonrasında gidebilirim. "
          + g.choice(["Klinikte ilk hangi gün yer bulurum?", "İlk hangi gün muayene olabilirim?"]))
    a3 = f"Önceki hesaptan: {sonuc_ilac(il)}." + (f" {sonuc_yol(yo).capitalize()}." if w["k"][0] == "koy" else "") \
        + " " + " ".join(kl["iz"]) + f" Sonuç: {sonuc_klinik(kl)}."
    turns = [[q1, a1], [q2, a2], [q3, a3]]
    isaret = [[f"Sonuç: {sonuc_yol(yo)}"], [f"Sonuç: {sonuc_ilac(il)}"], [f"Sonuç: {sonuc_klinik(kl)}"]]
    yasak = [[], [], []]
    zincir = None
    if hedef is not None:
        secenek = _karsi(g, s, w)
        c2 = g.choice([v for v in (10, 12, 15, 18, 20, 24) if v != w["k"][1]["C"]])
        secenek.append((f"klinik günde {w['k'][1]['C']} değil {c2} hasta baksaydı", None, "kapasite"))
        g.shuffle(secenek)
        for soz, s3, tur in secenek:
            w3 = _cap(w, c2) if tur == "kapasite" else w
            s3 = s3 or s
            yo3, il3, kl3 = kos(w3, s3)
            ulasir = sonuc_klinik(kl3) != sonuc_klinik(kl)
            if ulasir != hedef:
                continue
            dg = [yo3["kapali"] != yo["kapali"], il3["yok"] != il["yok"], ulasir]
            if dg[2] and not dg[1] and tur in ("gun", "kapasite") and g.random() < 0.5:
                continue  # yalnız son halkaya giren değişiklik çoğunluk olmasın: uzun zincir öğrenilsin
            if not any(dg) and g.random() < 0.6:
                continue
            halka = [("Yol", "değişiyor, " + sonuc_yol(yo3) if dg[0] else "değişmiyor"),
                     ("İlaç", "değişiyor, " + sonuc_ilac(il3) if dg[1] else "değişmiyor"),
                     ("Klinik", "değişiyor" if dg[2] else "değişmiyor")]
            if dg[2]:
                son = "Etki kliniğe kadar ulaşıyor."
            elif dg[1]:
                son = "Etki ilaçta kalıyor, kliniğe ulaşmıyor."
            elif dg[0]:
                son = "Etki yolda kalıyor, ilaca ulaşmıyor."
            else:
                son = "Etki hiçbir halkaya ulaşmıyor."
            yol = []
            if dg[1] and not dg[0]:
                son += " Yol aynı kaldı; değişiklik zincire ilaç halkasından, eczanenin stoğundan giriyor."
                yol.append([["stok", "eczane"]])
            if dg[2] and not dg[1]:
                if tur == "yagis":
                    son += " İlaç aynı kaldı; yol kapanınca köyden gelemeyenler kliniğe doğrudan etki ediyor."
                    yol.append([["yol"], ["köy"]])
                else:
                    son += (" Yol ve ilaç aynı kaldı; değişiklik yalnız son halkaya giriyor, "
                            + ("kliniğin kapasitesine." if tur == "kapasite" else "gideceğin güne."))
                    yol.append([["kapasite"]] if tur == "kapasite" else [["gün"]])
            zincir = {"halka": HALKA, "durak": max([i for i, x in enumerate(dg, 1) if x], default=0), "yol": yol}
            q4 = g.choice(["Peki {o}, sonuç ne olurdu?", "Bir de şunu düşün: {o}, kliniğe gidişim değişir miydi?"]).format(o=soz)
            a4 = ("Zinciri baştan izliyorum. " + " ".join(f"{h}: {d}." for h, d in halka) + " " + son
                  + f" Sonuç: {sonuc_klinik(kl3)}.")
            turns.append([q4, a4])
            isaret.append([f"{h}: {d}." for h, d in halka] + [f"Sonuç: {sonuc_klinik(kl3)}"])
            yasak.append([f"{h}: {'değişmiyor' if d.startswith('değişiyor') else 'değişiyor'}" for h, d in halka]
                         + ([f"Sonuç: {sonuc_klinik(kl)}"] if ulasir else []))
            break
        else:
            return None
    b = f"Dünya: {w['ad']}."
    kalan_hepsi = []
    for i, k in enumerate(kural(w)):
        if not kalan_hepsi and len(b + " " + k) <= ROOM:
            b += " " + k
        else:
            kalan_hepsi.append(k)
            turns[i][0] = _duyuru_ekle(turns[i][0], [k])
    return {"bilgi": b, "turns": turns, "isaret": isaret, "yasak": yasak, "deney": "saglik/" + "/".join(rel(w)),
            "zincir": zincir}


def saglik_cift(o: Ortam) -> list:
    """İki konuşma: biri karşı olgu turu etkiyi kliniğe ulaştırır, öteki ulaştırmaz (ya da üç turlu düz zincir)"""
    out = []
    for hedef in ((True, False) if o.g.random() < 0.7 else (None,)):
        for _ in range(20):
            k = konusma(o, hedef)
            if k:
                break
        else:
            return []
        r = _row(k["bilgi"], k["turns"], "deney-saglik", k["isaret"][-1], k["yasak"][-1], k["deney"])
        if not r:
            return []
        r["_k"] = k
        out.append(r)
    return out


def saglik_rows(d: dict, n: int = N_SAGLIK) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez); kişiler, kasabalar, yağış ilçe kaydından"""
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-saglik"))
    out, k = [], 0
    for _ in range(n * 12):
        c = saglik_cift(o)
        if c:
            for r in c:
                r.pop("_k", None)
            out += c
            k += 1
            if k >= n:
                break
    return out


def saglik_sinavi(cift: int = 16, seed: int = 7) -> list[dict]:
    """Her tur ayrı madde (geçmiş altın); karşı olgu turu sıralı ve zincir ölçüsüyle puanlanır. Sınav adları, ayrık birleşim"""
    o = Ortam(None, True, random.Random(f"deney-saglik-sinavi-{seed}"))
    out, i, deneme = [], 0, 0
    while i < cift and deneme < cift * 60:
        deneme += 1
        c = saglik_cift(o)
        if not c:
            continue
        for ki, r in enumerate(c):
            k = r["_k"]
            for j, (q, a) in enumerate(k["turns"]):
                out.append({"no": f"deney-saglik-{i}-{ki}-{j}", "alan": "akil", "tur": "deney-saglik", "bilgi": k["bilgi"],
                            "gecmis": [list(t) for t in k["turns"][:j]], "soru": q, "altin": a, "beklenen": k["isaret"][j],
                            "biri": [], "yasak": [y for y in k["yasak"][j] if y not in k["isaret"][j]], "sirali": j == 3,
                            **({"zincir": k["zincir"]} if j == 3 else {}),
                            "ajan": "sophia", "bakis": "capa", "cift": f"deney-saglik-{i}", "deney": k["deney"]})
        i += 1
    return out
