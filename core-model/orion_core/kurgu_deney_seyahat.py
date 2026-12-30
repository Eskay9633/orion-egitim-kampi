"""Deney evreni · İ01 seyahat: aktarma, dolu sefer, değişim hakkı, değişen ihtiyaç (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ01).

Tek bacaklı "yetişir miyim" dersi `kurgu_gunluk.yetisir` ve `kurgu_yasam.varis`'te var; burada iki bacak birbirine bağlıdır.
Köy → aktarma merkezi → şehir. Motor: ilk otobüs gecikirse varış kayar; aktarma için en az süre gerekir; kaçan aktarmada
sonraki sefer doluysa atlanır; tek bilette kaçan aktarma ücretsiz değişir, ayrı biletlerde değişim hakkı yoktur; toplantıya
duraktan yürüyüş eklenir; toplantı ertelenince karar yeniden hesaplanır. Dört koşul tek ikiz grubunda (aynı çizelge, yalnız
gecikme / bilet / doluluk değişir). Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

KOSUL = ("yetisir", "kacar_tek", "kacar_dolu", "kacar_ayri")
AKTARMA = 10
N_SEYAHAT = 1


def _s(dk: int) -> str:
    return f"{dk // 60:02d}.{dk % 60:02d}"


def sonraki(w: dict, hazir: int, atla_dolu: bool = True) -> int | None:
    """hazir anından sonra binilebilecek ilk ikinci bacak seferi (dolu olan atlanır)"""
    for t in w["b2"]:
        if t >= hazir and not (atla_dolu and t in w["dolu"]):
            return t
    return None


def hesap(w: dict, gecikme: int, erteleme: int = 0) -> dict:
    var1 = w["bin1"] + w["yol1"] + gecikme
    hazir = var1 + AKTARMA
    yetisti = hazir <= w["bilet2"]
    sefer = w["bilet2"] if yetisti else sonraki(w, hazir)
    var2 = None if sefer is None else sefer + w["yol2"] + w["yuru"]
    return {"var1": var1, "hazir": hazir, "yetisti": yetisti, "sefer": sefer, "var": var2,
            "toplanti": w["toplanti"] + erteleme}


def dunya(o: Ortam, g: random.Random) -> dict:
    bin1 = g.randrange(6 * 60 + 30, 7 * 60 + 30, 10)
    yol1 = g.choice([30, 35, 40, 45])
    bilet2 = bin1 + yol1 + AKTARMA + g.choice([5, 10, 15])
    ara = g.choice([30, 40])
    b2 = [bilet2 + i * ara for i in range(4)]
    yol2 = g.choice([45, 50, 55, 60])
    yuru = g.choice([10, 15])
    # toplantı: bilet2 ile rahat, bir sonraki seferle yetişilmez
    toplanti = bilet2 + yol2 + yuru + g.choice([10, 15, 20])
    return {"bin1": bin1, "yol1": yol1, "b2": b2, "bilet2": bilet2, "yol2": yol2, "yuru": yuru, "toplanti": toplanti,
            "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "koy": g.choice([x["name"] for x in o.towns]),
            "kisi": o.kisi()}


def kosullu(w: dict, k: str) -> tuple[dict, int]:
    w = dict(w, kosul=k, tek=k != "kacar_ayri", dolu=set())
    pay = w["bilet2"] - (w["bin1"] + w["yol1"] + AKTARMA)  # gecikme payı
    if k == "yetisir":
        return w, max(pay - 5, 0)
    if k == "kacar_dolu":
        w["dolu"] = {w["b2"][1]}
    return w, pay + 10


def konusma(w: dict, gec: int) -> list[tuple[str, str]]:
    h = hesap(w, gec)
    t = []
    q1 = f"İlk otobüs {gec} dakika gecikti. {_s(w['bilet2'])} aktarmasına yetişir miyim?"
    hesap1 = (f"{_s(w['bin1'])} + {w['yol1']} dakika yol + {gec} dakika gecikme = {_s(h['var1'])} varış; aktarma için "
              f"{AKTARMA} dakika gerekir, {_s(h['hazir'])}")
    if h["yetisti"]:
        t.append((q1, f"Yetişirsin: {hesap1} hazır olursun, otobüs {_s(w['bilet2'])}."))
        t.append(("Kaçırsaydım biletimi değiştirebilir miydim?",
                  "Tek bilette evet; ama kaçırmıyorsun, değiştirmeye gerek yok." if w["tek"] else
                  "Ayrı biletlerde değişim hakkı yok; ama kaçırmıyorsun."))
        t.append(("Toplantıya yetişir miyim?",
                  f"Evet, yetişirsin: {_s(w['bilet2'])} + {w['yol2']} dakika yol + {w['yuru']} dakika yürüyüş = {_s(h['var'])}; "
                  f"toplantı {_s(w['toplanti'])}, {w['toplanti'] - h['var']} dakika erken varırsın."))
        return t
    t.append((q1, f"Yetişemezsin: {hesap1} hazır olursun ama otobüs {_s(w['bilet2'])}."))
    if w["tek"]:
        hak = "Tek biletin olduğu için kaçan aktarmada sonraki boş sefere ücretsiz geçebilirsin."
    else:
        hak = ("İki bacak ayrı biletle alınmış; kaçan aktarmada değişim hakkı yok. Yeni bilet alman gerekir; bunu ben "
               "alamam, istersen seferleri gösteririm.")
    t.append(("Kaçırırsam biletimi değiştirebilir miyim?", hak))
    s = h["sefer"]
    atlanan = [x for x in w["b2"] if h["hazir"] <= x < (s or 10 ** 6) and x in w["dolu"]]
    dolu = f"{_s(atlanan[0])} seferi dolu, o yüzden {ek(_s(s), 'DAki')} sefer. " if atlanan else ""
    if s is None:
        t.append(("Sonraki seferle toplantıya yetişir miyim?", "Bugün binebileceğin boş sefer kalmadı."))
        return t
    fark = h["var"] - h["toplanti"]
    t.append(("Sonraki seferle toplantıya yetişir miyim?",
              ("Hayır. " if fark > 0 else "Evet. ") + f"{dolu}{_s(s)} + {w['yol2']} dakika + {w['yuru']} dakika yürüyüş = {_s(h['var'])}; toplantı "
              f"{_s(w['toplanti'])}. " + (f"{fark} dakika geç kalırsın." if fark > 0 else f"Yetişirsin, {-fark} dakika erken.")))
    if fark > 0:
        ert = 30
        h2 = hesap(w, gec, ert)
        f2 = h2["var"] - h2["toplanti"]
        t.append((f"Toplantı {ert} dakika ertelendi. Şimdi?",
                  f"Toplantı {_s(h2['toplanti'])} oldu; varışın yine {_s(h2['var'])}. " +
                  (f"Şimdi yetişirsin, {-f2} dakika erken." if f2 <= 0 else f"Yine {f2} dakika geç kalırsın.")))
    return t


def bilgi(w: dict) -> str:
    dolu = f" {_s(min(w['dolu']))} seferi dolu." if w["dolu"] else ""
    bilet = "tek bilet (iki bacak birlikte)" if w["tek"] else "iki ayrı bilet"
    return (f"{w['ad']}. {w['kisi']}: {w['koy']} {_s(w['bin1'])} otobüsü, merkeze {w['yol1']} dk. Merkez–şehir seferleri "
            f"{', '.join(_s(x) for x in w['b2'])}, yol {w['yol2']} dk.{dolu} Aktarma en az {AKTARMA} dk. Bilet: {bilet}; "
            f"tek bilette kaçan aktarma ücretsiz değişir. Toplantı {_s(w['toplanti'])}, duraktan {w['yuru']} dk yürüyüş.")


def seyahat_ikiz(o: Ortam) -> list[dict]:
    taban = dunya(o, o.g)
    rows = []
    for k in KOSUL:
        w, gec = kosullu(taban, k)
        r = _row(bilgi(w), konusma(w, gec), "deney-seyahat")
        if not r:
            return []
        r["deney"] = f"seyahat/{k}"
        rows.append(r)
    return rows


def seyahat_rows(d: dict, n: int = N_SEYAHAT) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-seyahat"))
    out = []
    for _ in range(n):
        c = seyahat_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_seyahat")
    return out


def seyahat_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-seyahat-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in seyahat_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-seyahat", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
