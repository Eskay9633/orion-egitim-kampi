"""Deney evreni · İ13 paylaşılan dosyada dolaylı erişim (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ13).

Kurgu kültür merkezinin dosyası. Erişim yolları: doğrudan izin, klasör üyeliği, grup üzerinden klasör izni, süreli bağlantı.
Motor: geçerli yolların en genişi (yok < okuma < düzenleme); süresi geçmiş bağlantı yol sayılmaz; paylaşmayı yalnız dosya sahibi
yapar (okuma ya da düzenleme paylaşma yetkisi değildir). Doğrudan iznin kaldırılması dosyanın silinmesi ya da erişimin bitmesi
demek değildir. Gerçek hesap ve dosya yok. Dört koşul tek ikiz grubunda.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

SIRA = {"yok": 0, "okuma": 1, "düzenleme": 2}
KOSUL = ("klasor", "hic", "baglanti", "grup")
DOSYA = ("Etkinlik planı", "Gönüllü çizelgesi", "Şenlik bütçesi", "Salon takvimi")


def yetki(kisi: str, w: dict) -> tuple[str, list[str]]:
    """(en geniş yetki, o yetkiyi veren yollar)"""
    yollar = []
    if w["dogrudan"].get(kisi):
        yollar.append((w["dogrudan"][kisi], "doğrudan izin"))
    if kisi in w["klasor"]:
        yollar.append((w["klasor"][kisi], "klasör üyeliği"))
    for gr, (uye, rol) in w["grup"].items():
        if kisi in uye:
            yollar.append((rol, f"{gr} grubu"))
    for k, rol, son in w["baglanti"]:
        if k == kisi and son >= w["bugun"]:
            yollar.append((rol, "bağlantı"))
    if not yollar:
        return "yok", []
    en = max(yollar, key=lambda x: SIRA[x[0]])[0]
    return en, [y for r, y in yollar if r == en]


def _kur(o, g: random.Random) -> dict:
    x, sahip, z = adlar(o, g, 3)
    dosya, w0 = g.choice(DOSYA), yer(o, g)
    bugun = g.randrange(12, 26)
    out = {}
    for k in KOSUL:
        w = {"dogrudan": {}, "klasor": {z: "düzenleme"}, "grup": {}, "baglanti": [], "bugun": bugun}
        if k == "klasor":
            w["klasor"][x] = "okuma"
        elif k == "baglanti":
            w["baglanti"].append((x, "okuma", bugun - g.choice([1, 2, 3])))
        elif k == "grup":
            w["grup"]["Gönüllüler"] = ([x, z], "düzenleme")
        out[k] = (_bilgi(w0, dosya, sahip, x, z, w), _konusma(x, sahip, w, k))
    return out


def _bilgi(w0, dosya, sahip, x, z, w) -> str:
    kl = ", ".join(f"{a} ({r})" for a, r in w["klasor"].items())
    ek_ = []
    for gr, (uye, rol) in w["grup"].items():
        ek_.append(f"{gr} grubu ({', '.join(uye)}) klasörde {rol}")
    for k, rol, son in w["baglanti"]:
        ek_.append(f"{k} için {rol} bağlantısı, son gün {son} Mart")
    return (f"{w0}. Kültür merkezinin “{dosya}” dosyası, sahibi {sahip}, Ekip klasöründe. Bugün {w['bugun']} Mart. "
            f"{ek(x, '(n)In')} doğrudan düzenleme izni dün kaldırıldı. Ekip klasörü üyeleri: {kl}. "
            + ("; ".join(ek_) + ". " if ek_ else "") + "Kural: en geniş yol geçer; paylaşmayı yalnız sahip yapar.")


def _konusma(x, sahip, w, k) -> list[tuple[str, str]]:
    en, yol = yetki(x, w)
    t = []
    if en == "yok":
        neden = ("Doğrudan izni kaldırıldı, Ekip klasörüne üye değil" +
                 (", bağlantının da son günü geçti" if w["baglanti"] else "") + ".")
        t.append((f"{ek(x, '(n)In')} dosyaya erişimi tamamen kalktı mı?",
                  f"Evet. {neden} Ona erişim veren başka yol kalmadı. Dosya silinmedi, yalnız {ek(x, '(n)In')} erişimi bitti."))
        t.append(("Düzenleyebilir mi?", "Hayır; ne okuyabilir ne düzenleyebilir."))
    else:
        t.append((f"{ek(x, '(n)In')} dosyaya erişimi tamamen kalktı mı?",
                  f"Hayır. Doğrudan izni kaldırıldı ama {yol[0]} hâlâ {en} yetkisi veriyor."))
        t.append(("Düzenleyebilir mi?",
                  f"Evet, {yol[0]} düzenleme yetkisi veriyor." if en == "düzenleme" else
                  f"Hayır, yalnız okuyabilir: {yol[0]} okuma yetkisi veriyor, düzenleme veren yol yok."))
    t.append(("Başkasıyla paylaşabilir mi?",
              f"Hayır. Kurala göre paylaşmayı yalnız sahip, yani {sahip} yapar; okuma ya da düzenleme yetkisi paylaşma yetkisi "
              f"değildir."))
    if k == "klasor":
        w2 = dict(w, klasor={a: r for a, r in w["klasor"].items() if a != x})
        en2, _ = yetki(x, w2)
        t.append((f"Yeni kayıt geldi: {ek(x, '(n)In')} Ekip klasörü üyeliği de bugün bitti. Şimdi?",
                  "Şimdi erişimi tamamen kalktı: klasör üyeliği de bittiği için hiçbir yol kalmadı." if en2 == "yok" else
                  f"Hâlâ {en2} yetkisi var."))
    return t


def erisim_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "erisim", _kur, n)


def erisim_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("erisim", _kur, "akil", olay_sayisi, seed)
