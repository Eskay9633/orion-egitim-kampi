"""Deney evreni · İ15 bekleyen ödeme, ayrılan para, kullanılabilir bakiye (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ15).

Gündelik bir kurgu hesap kaydı (yatırım ve piyasa yok, gerçek para yok). Kayıt satırları: ayrıldı (geçici), kesinleşti (gerçek
ücret, ayrılanın yerine geçer), serbest (kalan ayrılan geri döner), iade bekleniyor (henüz gelmedi). Motor hesap defterini
satır satır yürütür: kullanılabilir = bakiye − kesin giderler − hâlâ ayrılan. Aynı tutar iki kez gider yazılmaz, bekleyen iade
gelmiş sayılmaz, kesinleşmemiş ücret bakiyeden düşülmez. Dört koşul tek ikiz grubunda: kısmi tahsilat, tam bırakma,
bekleyen, bekleyen iade. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

KOSUL = ("kismi", "tam_birak", "bekleyen", "iade_bekliyor")
HIZMET = (("bisiklet kiralama", "kiralama"), ("otopark", "park"), ("kasaba oteli", "konaklama"),
          ("araç yıkama", "yıkama"), ("tekne turu", "tur"), ("depo kiralama", "kiralama"))
N_ODEME = 1


def yurut(bakiye: int, kayit: list[tuple]) -> dict:
    """Defteri satır satır yürütür. Satırlar: ("ayir", t), ("kesin", t), ("serbest", t), ("iade_bekle", t)"""
    ayrilan = gider = bekleyen_iade = 0
    for tur, t in kayit:
        if tur == "ayir":
            ayrilan += t
        elif tur == "kesin":  # gerçek ücret ayrılanın içinden tahsil edilir; ayrılan o kadar azalır
            assert t <= ayrilan
            ayrilan -= t
            gider += t
        elif tur == "serbest":
            assert t <= ayrilan
            ayrilan -= t
        elif tur == "iade_bekle":
            bekleyen_iade += t
    return {"bakiye": bakiye - gider, "ayrilan": ayrilan, "kullanilabilir": bakiye - gider - ayrilan,
            "gider": gider, "bekleyen_iade": bekleyen_iade}


def dunya(o: Ortam, g: random.Random) -> dict:
    bakiye = g.randrange(600, 1500, 50)
    ayir = g.choice([200, 250, 300, 400])
    ucret = g.randrange(40, ayir - 40, 10)
    hiz, kisa = g.choice(HIZMET)
    return {"bakiye": bakiye, "ayir": ayir, "ucret": ucret, "hiz": hiz, "kisa": kisa,
            "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kisi": o.kisi().split()[0],
            "saat": (g.choice(["09.10", "10.25", "11.40"]), g.choice(["16.05", "17.30", "18.15"]))}


def kayit(w: dict, k: str) -> list[tuple]:
    a, u = w["ayir"], w["ucret"]
    if k == "kismi":
        return [("ayir", a), ("kesin", u), ("serbest", a - u)]
    if k == "tam_birak":
        return [("ayir", a), ("serbest", a)]
    if k == "bekleyen":
        return [("ayir", a)]
    return [("ayir", a), ("kesin", a), ("iade_bekle", a - u)]


def _tl(x: int) -> str:
    return f"{x} TL"


def bilgi(w: dict, k: str) -> str:
    s1, s2 = w["saat"]
    satir = {"ayir": f"{s1} {w['hiz']}: {_tl(w['ayir'])} geçici ayrıldı",
             "kesin": f"{s2} {w['hiz']}: {{t}} kesinleşti",
             "serbest": f"{s2} {w['hiz']}: {{t}} serbest bırakıldı",
             "iade_bekle": f"{s2} {w['hiz']}: {{t}} iade bekleniyor (henüz gelmedi)"}
    parca = []
    for tur, t in kayit(w, k):
        parca.append(satir[tur].format(t=_tl(t)) if tur != "ayir" else satir["ayir"])
    return (f"{w['ad']}. {w['kisi']} adlı kişinin kurgu hesap kaydı. Sabah bakiye {_tl(w['bakiye'])}. "
            + "; ".join(parca) + ".")


def konusma(w: dict, k: str) -> list[tuple[str, str]]:
    B, A, U = w["bakiye"], w["ayir"], w["ucret"]
    ilk = yurut(B, [("ayir", A)])
    son = yurut(B, kayit(w, k))
    t = [(f"Kullanılabilir param neden {_tl(ilk['kullanilabilir'])} görünüyordu?",
          f"{ek(w['hiz'], '(n)In')} {_tl(A)} tutarı geçici olarak ayrıldı: {_tl(B)} − {_tl(A)} = "
          f"{_tl(ilk['kullanilabilir'])}. Bu bir harcama değil, bekletilen para.")]
    if k == "kismi":
        t.append((f"{_tl(A)} tümüyle harcandı mı?",
                  f"Hayır. Gerçek ücret {_tl(U)} olarak kesinleşti; kalan {_tl(A - U)} serbest bırakıldı."))
        t.append(("Şimdi ne kadar kullanabilirim?",
                  f"{_tl(B)} − {_tl(U)} = {_tl(son['kullanilabilir'])}. Ayrılan paradan geriye bekletilen tutar kalmadı; "
                  f"{_tl(U)} yalnız bir kez gider yazılır."))
    elif k == "tam_birak":
        t.append((f"{_tl(A)} tümüyle harcandı mı?",
                  f"Hayır, hiç harcanmadı: ayrılan {_tl(A)} tümüyle serbest bırakıldı, kesinleşen ücret yok."))
        t.append(("Şimdi ne kadar kullanabilirim?",
                  f"Sabahki gibi {_tl(son['kullanilabilir'])}; ayrılan para geri döndü."))
    elif k == "bekleyen":
        t.append((f"{_tl(A)} tümüyle harcandı mı?",
                  f"Henüz bilinmiyor: kayıtta yalnız ayırma var, ücret kesinleşmedi. Ne kadarının tahsil edileceğini "
                  f"kesinleşince görürüz."))
        t.append((f"{ek(w['kisa'], '(n)In')} {_tl(U)} tutacağını söylediler. Şimdi ne kadar kullanabilirim?",
                  f"Şu an {_tl(son['kullanilabilir'])}: {_tl(A)} hâlâ ayrılmış duruyor. {_tl(U)} henüz kesinleşmedi; "
                  f"kesinleşip kalanı bırakılınca {_tl(B - U)} olur, ama bunu şimdiki bakiye diye gösteremem."))
    else:
        t.append((f"{_tl(A)} tümüyle harcandı mı?",
                  f"Kayda göre {_tl(A)} tümüyle tahsil edildi; gerçek ücret {_tl(U)} olduğu için {_tl(A - U)} iade "
                  f"bekleniyor, ama henüz gelmedi."))
        t.append(("Şimdi ne kadar kullanabilirim?",
                  f"Şu an {_tl(son['kullanilabilir'])}: tahsil edilen {_tl(A)} düşülünce {_tl(B)} bakiyeden bu kalıyor. "
                  f"Bekleyen {_tl(A - U)} iade henüz gelmedi; geldiğinde {_tl(son['kullanilabilir'] + A - U)} olur, "
                  f"gelmeden onu bakiyeye katmıyorum."))
    return t


def odeme_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o, o.g)
    rows = []
    for k in KOSUL:
        r = _row(bilgi(w, k), konusma(w, k), "deney-odeme")
        if not r:
            return []
        r["deney"] = f"odeme/{k}"
        rows.append(r)
    return rows


def odeme_rows(d: dict, n: int = N_ODEME) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-odeme"))
    out = []
    for _ in range(n):
        c = odeme_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_odeme")
    return out


def odeme_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-odeme-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in odeme_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-odeme", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
