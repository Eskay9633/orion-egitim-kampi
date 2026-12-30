"""Deney evreni · G01 geri besleme (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §3).

İki pazar, gün gün: fiyat → tercih → talep → stok → yeni fiyat → yeni tercih. Bir günün kapanışı ertesi günün başlangıcıdır.
  tercih   her müşteri bir torba alır; gördüğü fiyat + yol masrafı ucuz olan pazara gider (eşitse yarı yarıya)
  satış    satılan stoktan fazla olamaz; stok biterse açıkta kalan öteki pazara geçer (öteki pazarın fiyatıyla), o da
           biterse eli boş döner. Aynı müşteri bir günde tek torba alır.
  fiyat    akşam: talep stoğa eşit ya da fazlaysa fiyat ADIM lira artar; talep stoğun yarısı ya da azsa ADIM lira düşer
           (taban fiyatın altına inmez); arada aynı kalır
  stok     kalan devreder, sevkiyat günü gelince eklenir
  eski liste  müşterilerin bir kısmı dünkü fiyata bakarak karar verirse yoğunluk hemen dengelenmez
Karşı olgu: fiyat tepkisi kapatılınca (fiyat sabit) ikinci günün dağılımı motorla yeniden hesaplanır. Kontrol ikizi: yol
masrafı farkı büyük dünyada fiyat değişse de tercih değişmez. Kaynak yalnız Orion'un kendi kurgusu.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

ADIM, TABAN = 4, 16
N_DONUS = 2  # ilçe başına dünya; her dünya iki koşul (yakın yol / uzak yol kontrol ikizi)


def gun(p: dict, s: dict, c: dict, n: int, eski: dict | None = None, eski_pay: float = 0.0,
        tepki: bool = True, sevk: dict | None = None) -> dict:
    """Bir pazar günü. p: ilan fiyatı, s: sabah stoku, c: yol masrafı, eski: dünkü fiyat (eski listeye bakanlar için)."""
    A, B = sorted(p)
    n_eski = round(n * eski_pay) if eski else 0

    def sec(fiyat, kac):
        ea, eb = fiyat[A] + c[A], fiyat[B] + c[B]
        if ea < eb:
            return {A: kac, B: 0}
        if eb < ea:
            return {A: 0, B: kac}
        return {A: kac - kac // 2, B: kac // 2}
    d1, d2 = sec(p, n - n_eski), sec(eski or p, n_eski)
    talep = {m: d1[m] + d2[m] for m in (A, B)}
    sat = {m: min(talep[m], s[m]) for m in (A, B)}
    gecen = {}
    for m, o in ((A, B), (B, A)):
        gecen[m] = min(talep[m] - sat[m], s[o] - sat[o] - gecen.get(o, 0)) if talep[m] > sat[m] else 0
    alinan = {m: sat[m] + gecen[{A: B, B: A}[m]] for m in (A, B)}
    bos = n - sum(alinan.values())
    yeni_p = {}
    for m in (A, B):
        if not tepki:
            yeni_p[m] = p[m]
        elif talep[m] >= s[m]:
            yeni_p[m] = p[m] + ADIM
        elif talep[m] * 2 <= s[m]:
            yeni_p[m] = max(TABAN, p[m] - ADIM)
        else:
            yeni_p[m] = p[m]
    yeni_s = {m: s[m] - alinan[m] + (sevk or {}).get(m, 0) for m in (A, B)}
    return {"talep": talep, "satis": alinan, "gecen": gecen, "bos": bos, "p": p, "s": s, "yeni_p": yeni_p,
            "yeni_s": yeni_s}


def dunya(o: Ortam, uzak: bool) -> dict:
    g = o.g
    t = [x["name"] for x in o.towns]
    A, B = (g.sample(t, 2) if len(t) >= 2 else ["Doğukent", "Batıkent"])
    pa = g.randrange(24, 40, 2)
    pb = pa - g.choice([4, 6, 8])
    n = g.choice([40, 50, 60, 70])
    sa, sb = g.choice([n - 10, n, n + 10]), g.choice([n // 2, n // 2 + 5, n // 3 + 10])
    ca = g.choice([1, 2, 3])
    mal, sevk, pay = g.choice(["un", "pirinç", "şeker", "mercimek"]), g.choice([20, 30, 40]), g.choice([0.5, 0.6, 0.75])
    ad = g.choice(S_DUNYA_E if o.sinav else DUNYA_E)
    # İkizler aynı akışı aynı sayıda tüketir; yalnız yol farkı ayrılır. Uzak: fark iki günlük en büyük fiyat oynamasından
    # (2 × 2 × ADIM) ve ilk fiyat farkından büyük → tercih değişemez (kontrol)
    k = g.randrange(3)
    cb = ca + ((26, 28, 30) if uzak else (0, 1, 2))[k]
    return {"A": A, "B": B, "p": {A: pa, B: pb}, "s": {A: sa, B: sb}, "c": {A: ca, B: cb}, "n": n, "mal": mal,
            "sevk_gun": 3, "sevk": {B: sevk}, "eski_pay": pay, "ad": ad, "uzak": uzak}


def kos(w: dict) -> dict:
    """Ana zaman çizgisi (herkes güncel fiyata bakar) + iki karşı olgu: eski liste, fiyat tepkisiz"""
    g1 = gun(w["p"], w["s"], w["c"], w["n"])
    g2 = gun(g1["yeni_p"], g1["yeni_s"], w["c"], w["n"], sevk=w["sevk"] if w["sevk_gun"] == 3 else None)
    g3 = gun(g2["yeni_p"], g2["yeni_s"], w["c"], w["n"])
    g2_eski = gun(g1["yeni_p"], g1["yeni_s"], w["c"], w["n"], eski=w["p"], eski_pay=w["eski_pay"])
    s1_sabit = gun(w["p"], w["s"], w["c"], w["n"], tepki=False)
    g2_sabit = gun(s1_sabit["yeni_p"], s1_sabit["yeni_s"], w["c"], w["n"], tepki=False)
    return {"g1": g1, "g2": g2, "g3": g3, "g2_eski": g2_eski, "g2_sabit": g2_sabit}


def _tercih(w, p):
    A, B = w["A"], w["B"]
    ea, eb = p[A] + w["c"][A], p[B] + w["c"][B]
    if ea == eb:
        return f"{A} {ea}, {B} {eb} lira: eşit, müşteriler ikiye bölünür"
    iyi = A if ea < eb else B
    return f"fiyat + yol {ek(A, 'DA')} {ea}, {ek(B, 'DA')} {eb} lira: {iyi} daha uygun"


def _ozet(w, g):
    A, B = w["A"], w["B"]
    out = []
    for m in (A, B):
        x = f"{m}: talep {g['talep'][m]}, stok {g['s'][m]}, satış {g['satis'][m]}"
        out.append(x)
    s = "; ".join(out) + "."
    for m, o in ((A, B), (B, A)):
        if g["gecen"][m]:
            s += f" {ek(m, 'DA')} stok bitince {g['gecen'][m]} kişi {ek(o, '(y)A')} geçti."
    if g["bos"]:
        s += f" {g['bos']} kişi eli boş döndü."
    return s


def _fiyat(w, g):
    A, B = w["A"], w["B"]
    parca = []
    for m in (A, B):
        a, b = g["p"][m], g["yeni_p"][m]
        t_, s_ = g["talep"][m], g["s"][m]
        neden = (f"talep {t_} ≥ stok {s_}" if t_ >= s_ else f"talep {t_}, stoğun yarısından çok" if t_ * 2 > s_
                 else f"talep {t_} ≤ stoğun yarısı")
        parca.append(f"{m} {a} → {b} ({neden})")
    return "Yarın fiyat: " + ", ".join(parca) + "."


def konusma(w: dict, k: dict) -> list[tuple[str, str]]:
    A, B = w["A"], w["B"]
    g1, g2, g3, ge, gs = k["g1"], k["g2"], k["g3"], k["g2_eski"], k["g2_sabit"]
    t1 = _tercih(w, w["p"])
    t2 = _tercih(w, g1["yeni_p"])
    ayni = (t1.rsplit(": ", 1)[1] == t2.rsplit(": ", 1)[1])
    yuzde = round(w["eski_pay"] * 100)
    return [
        ("1. gün müşteriler hangi pazara yönelir?", f"{t1[0].upper()}{t1[1:]}."),
        ("Gün kapanınca ne oldu, yarın ne değişir?", f"{_ozet(w, g1)} {_fiyat(w, g1)}"),
        ("2. gün herkes yeni fiyatı görürse önceki önerin hâlâ doğru mu?",
         ("Evet, değişmedi. " if ayni else "Hayır, değişti. ") + f"{t2[0].upper()}{t2[1:]}. {_ozet(w, g2)}"),
        (f"Müşterilerin yüzde {ek(yuzde, '(s)I')} dünkü listeye bakıyorsa 2. gün yoğunluk hemen dengelenir mi?",
         ("Hayır. " if ge["talep"] != g2["talep"] else "Bu dünyada fark etmez. ")
         + f"Eski listeyle {A} talebi {ge['talep'][A]}, {B} talebi {ge['talep'][B]}; herkes güncel fiyata baksaydı "
           f"{g2['talep'][A]} ve {g2['talep'][B]}."),
        ("Fiyatlar talebe tepki vermeseydi 2. gün ne olurdu?",
         (f"Fiyatlar {A} {gs['p'][A]}, {B} {gs['p'][B]} lirada kalırdı. {_ozet(w, gs)} "
          + ("Döngü kapalıyken dağılım değişmiyor." if gs["talep"] == g2["talep"] else
             f"Tepkiyle {A} {g2['talep'][A]}, {B} {g2['talep'][B]} talep almıştı; fark fiyat döngüsünden."))),
        (f"3. gün {ek(B, '(y)A')} {w['sevk'][B]} torba sevkiyat ulaştı. Ne olur?",
         f"{B} sabah stoku {g3['s'][B]} torba. {_tercih(w, g3['p'])[0].upper()}{_tercih(w, g3['p'])[1:]}. "
         f"{_ozet(w, g3)} {_fiyat(w, g3)}"),
    ]


def bilgi(w: dict) -> str:
    A, B = w["A"], w["B"]
    return (f"{w['ad']}. {A}: {w['mal']} {w['p'][A]} lira/torba, stok {w['s'][A]}, yol {w['c'][A]} lira. "
            f"{B}: {w['p'][B]} lira, stok {w['s'][B]}, yol {w['c'][B]} lira. Her gün {w['n']} kişi birer torba alır, "
            f"fiyat + yolu ucuz pazara gider; stok bitince ötekine geçer. Akşam talep ≥ stok ise fiyat +{ADIM}, "
            f"talep ≤ stoğun yarısı ise −{ADIM} (en az {TABAN}). Kalan stok devreder.")


def donus_ikiz(o: Ortam) -> list[dict]:
    """Aynı tohumdan iki koşul: yakın yol (fiyat tercihi değiştirir) / uzak yol (kontrol: tercih değişmez)"""
    g = o.g
    st = g.getstate()
    rows = []
    for uzak in (False, True):
        g.setstate(st)
        w = dunya(o, uzak)
        k = kos(w)
        r = _row(bilgi(w), konusma(w, k), "deney-donus")
        if not r:
            return []
        r["deney"] = "donus/" + ("uzak" if uzak else "yakin")
        r["donus"] = {"talep": [k["g1"]["talep"], k["g2"]["talep"], k["g3"]["talep"]], "uzak": uzak}
        rows.append(r)
    g.random()
    return rows


def donus_rows(d: dict, n: int = N_DONUS) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-donus"))
    out = []
    for _ in range(n):
        c = donus_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_donus")
    return out


def donus_sinavi(dunya_sayisi: int = 20, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-donus-sinavi-{seed}"))
    out = []
    for i in range(dunya_sayisi):
        for r in donus_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-donus", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
