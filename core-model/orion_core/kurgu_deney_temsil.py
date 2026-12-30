"""Deney evreni · G04 eşdeğer temsil (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §6).

Bir olayın TEK doğrulanmış durum kaydı vardır (kapasite, kesin kayıt, bekleyen başvuru, tarih ve saat). Aynı kayıt beş
biçimde yazılır: tablo, kurum duyurusu, iki kişinin konuşması (sayılar sözle), kayıt hareketleri günlüğü (toplamı
okuyucu bulur) ve düz açıklama. Hangi biçim gelirse gelsin cevaplar aynı kayıttan hesaplanır, aynıdır.

- Dört görünüm aynı olayın görünümüdür, ayrı olay sayılmaz: hepsi tek `temsil_olay` kimliği ve tek ikiz grubu taşır,
  seçimde birlikte girer ya da birlikte çıkar; eğitimle sınav aynı olayı paylaşamaz (sınav adları ve tohumları ayrı).
- Kontrol görünümü (`kontrol: True`, tür aynı): bir biçimden bekleyen sayısı çıkarılır; o soruda cevap "bilgide yok"tur, öteki sorular aynı kalır.
- Kaynak yalnız Orion'un kendi kurgusu; dış metin ya da dış veri yok.
"""
from __future__ import annotations

import random
import re

from .cesitlilik import ikiz_ekle
from .ek import ek_yaz
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
BIR = ("", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz")
ON = ("", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan")
# (iş, yer, birim) — aynı yapı: kapasite, kesin kayıt, bekleyen başvuru
ISLER = [("toplantı", "salon", "kişilik"), ("dikiş kursu", "atölye", "kişilik"), ("gezi", "otobüs", "koltuklu"),
         ("aşı günü", "sağlık odası", "kişilik"), ("satranç turnuvası", "kulüp salonu", "masalık"),
         ("bağ bozumu imecesi", "kamyonet seferi", "kişilik")]
BIRIM_AD = {"kişilik": "kişi", "koltuklu": "koltuk", "masalık": "masa"}
BICIM = ("tablo", "duyuru", "konusma", "gunluk", "duz")
N_TEMSIL = 2  # ilçe başına olay (her biri dört görünüm + bir kontrol görünümü)


def sozle(n: int) -> str:
    if n == 0:
        return "sıfır"
    if n >= 100:
        raise ValueError(n)
    return (ON[n // 10] + " " + BIR[n % 10]).strip()


def buyuk(x: str) -> str:
    return ("İ" + x[1:]) if x[:1] == "i" else x[:1].upper() + x[1:]


def saat_ek(s: dict, kalip: str) -> str:
    """14.30 + 'DA' → "14.30'da" (okunuşun son sözüne göre: otuz → da, on dört → te)"""
    return f"{s['saat']:02d}.{s['dk']:02d}'" + ek_yaz(str(s["dk"] or s["saat"]), kalip)


DILIM = (("sabah", range(0, 12)), ("öğlen", range(12, 13)), ("öğleden sonra", range(13, 18)), ("akşam", range(18, 24)))


def saat_soz(s: dict) -> str:
    """Konuşma dili: öğleden sonra iki buçukta, sabah dokuzu çeyrek geçe, akşam altıda"""
    h = s["saat"]
    dilim = next(a for a, r in DILIM if h in r)
    h12 = h if h <= 12 else h - 12
    soz = sozle(h12)
    if s["dk"] == 30:
        return f"{dilim} {soz} buçukta"
    if s["dk"] == 15:
        return f"{dilim} {soz}{ek_yaz(str(h12), '(y)I')} çeyrek geçe"
    return f"{dilim} {soz}{ek_yaz(str(h12), 'DA')}"


def kayit(o: Ortam) -> dict:
    """Doğrulanmış durum kaydı (tek gerçek)"""
    g = o.g
    is_, yer, birim = g.choice(ISLER)
    C = g.choice([12, 16, 20, 24, 30, 36, 40, 45, 50])
    K = g.randint(C // 2, C - 1)
    W = g.randint(1, max(1, C // 5))
    ek = g.randint(1, 6)
    return {"is": is_, "yer": yer, "birim": birim, "C": C, "K": K, "W": W, "ek": ek,
            "gun": g.randint(1, 28), "ay": g.randrange(12), "saat": g.choice([9, 10, 11, 13, 14, 15, 16, 18]),
            "dk": g.choice([0, 0, 30, 15]), "kurum": g.choice(["Muhtarlık", "Kooperatif", "Belediye", "Halk evi"]),
            "gorevli": (gk := o.kisi()), "soran": next((k for k in (o.kisi() for _ in range(20)) if k != gk), "Komşu"), "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E)}


def _hareketler(s: dict, g: random.Random) -> list[int]:
    """Kesin kayıt toplamı K olan artı/eksi hareketler (en az bir iptal)"""
    iptal = g.randint(1, 3)
    toplam = s["K"] + iptal
    parca = sorted(g.sample(range(1, toplam), 2))
    return [parca[0], parca[1] - parca[0], -iptal, toplam - parca[1]]


def yaz(s: dict, bicim: str, g: random.Random, eksik: bool = False) -> str:
    """Kayıttan bir biçim. eksik=True: bekleyen sayısı yazılmaz (kontrol görünümü)."""
    C, K, W = s["C"], s["K"], s["W"]
    ay, gun = AYLAR[s["ay"]], s["gun"]
    bas = f"{s['ad']}. {buyuk(s['is'])}, {s['yer']}."
    if bicim == "tablo":
        ust = "kapasite | kesin | " + ("" if eksik else "bekleyen | ") + "tarih"
        alt = f"{C} | {K} | " + ("" if eksik else f"{W} | ") + f"{gun:02d}.{s['ay'] + 1:02d} {s['saat']:02d}:{s['dk']:02d}"
        return f"{bas} Kayıt tablosu ({ust}): {alt}."
    if bicim == "duyuru":
        bek = "" if eksik else f", {W} başvuru onay bekliyor"
        return (f"{bas} {s['kurum']} duyurusu: {gun} {ay} saat {saat_ek(s, 'DAki')} {s['is']} için {C} {s['birim']} "
                f"{s['yer']} ayrıldı. Şu an {K} kesin kayıt var{bek}.")
    if bicim == "konusma":
        bek = "" if eksik else f" {buyuk(sozle(W))} kişi de sırada bekliyor."
        return (f"{bas} {s['soran']}: Kaç {BIRIM_AD[s['birim']]}? {s['gorevli']}: {buyuk(sozle(C))}. {s['soran']}: "
                f"Kesinleşen? {s['gorevli']}: {buyuk(sozle(K))}.{bek} {s['soran']}: Ne zaman? {s['gorevli']}: "
                f"{gun} {ay}, {saat_soz(s)}.")
    if bicim == "gunluk":
        h = _hareketler(s, g)
        satir = [f"+{h[0]} kesin", f"+{h[1]} kesin", f"{-h[2]} kesin kayıt iptal", f"+{h[3]} kesin"]
        if not eksik:
            satir.append(f"{W} başvuru beklemeye alındı")
        return (f"{bas} {C} {s['birim']}, {gun}/{s['ay'] + 1} saat {s['saat']:02d}.{s['dk']:02d}. Kayıt hareketleri: "
                + "; ".join(satir) + ".")
    bek = "" if eksik else f", {W} kişinin başvurusu henüz onaylanmadı"
    return (f"{bas} {buyuk(s['yer'])} {C} kişi alıyor. {buyuk(s['is'])} {gun} {ay} {saat_ek(s, 'DA')}; "
            f"kaydı kesinleşen {K} kişi var{bek}.")


def _kalan(s: dict) -> str:
    r = s["C"] - s["K"] - s["W"]
    if r > 0:
        return f"{s['C']} − {s['K']} − {s['W']} = {r} yer kalır."
    if r == 0:
        return f"{s['C']} − {s['K']} − {s['W']} = 0. Boş yer kalmıyor, tam doluyor."
    return f"{s['K']} + {s['W']} = {s['K'] + s['W']}, kapasite {s['C']}: yer yetmez, {-r} kişi açıkta kalır."


def _doldu(s: dict) -> str:
    n = s["K"] + s["ek"]
    if n < s["C"]:
        return f"Hayır. {s['K']} + {s['ek']} = {n} kesin kayıt, {s['C']} yerin {s['C'] - n} tanesi boş."
    if n == s["C"]:
        return f"Evet. {s['K']} + {s['ek']} = {n}; kapasite {s['C']}, hiç boş yer kalmadı."
    return f"Evet, aştı bile. {s['K']} + {s['ek']} = {n}, kapasite {s['C']}: {n - s['C']} kişi fazla."


def sorular(s: dict, eksik: bool = False) -> list[tuple[str, str]]:
    """Cevaplar YALNIZ kayıttan; biçimden bağımsız"""
    ikinci = ("Bekleyen başvuru sayısı bilgide yok. Bilinmeden kaç yer kalacağı hesaplanamaz."
              if eksik else _kalan(s))
    return [("Kaç kesin kayıt var?", f"{s['K']} kesin kayıt var."),
            ("Bekleyenlerin hepsi kabul edilirse kaç yer kalır?", ikinci),
            (f"Görevli {s['ek']} yeni kesin kayıt daha ekledi. Doldu mu?", _doldu(s)),
            (f"{buyuk(s['is'])} ne zaman?", f"{s['gun']} {AYLAR[s['ay']]} günü, saat {saat_ek(s, 'DA')} başlıyor.")]


def oku(metin: str, bicim: str) -> dict:
    """Bağımsız okuyucu: yazılmış biçimden kaydı geri çıkarır (test denetimi; cevap üreticisi bunu kullanmaz)"""
    sayi = {sozle(i): i for i in range(100)}
    if bicim == "tablo":
        m = re.search(r"\): (\d+) \| (\d+) \| (?:(\d+) \| )?(\d+)\.(\d+) (\d+):(\d+)\.$", metin)
        return {"C": int(m[1]), "K": int(m[2]), "W": m[3] and int(m[3]), "gun": int(m[4]), "ay": int(m[5]) - 1,
                "saat": int(m[6]), "dk": int(m[7])}
    if bicim == "gunluk":
        m = re.search(r"\. (\d+) \w+, (\d+)/(\d+) saat (\d+)\.(\d+)\. Kayıt hareketleri: (.*)\.$", metin)
        K = sum(int(x) for x in re.findall(r"\+(\d+) kesin", m[6])) - sum(
            int(x) for x in re.findall(r"(\d+) kesin kayıt iptal", m[6]))
        w = re.search(r"(\d+) başvuru beklemeye", m[6])
        return {"C": int(m[1]), "K": K, "W": w and int(w[1]), "gun": int(m[2]), "ay": int(m[3]) - 1,
                "saat": int(m[4]), "dk": int(m[5])}
    ay = next(i for i, a in enumerate(AYLAR) if f" {a}" in metin)
    gun = int(re.search(r"(\d+) " + AYLAR[ay], metin)[1])
    if bicim == "konusma":
        C = sayi[re.search(r"Kaç \w+\? \w+: (\w+(?: \w+)?)\.", metin)[1].lower().replace("İ", "i")]
        K = sayi[re.search(r"Kesinleşen\? \w+: (\w+(?: \w+)?)\.", metin)[1].replace("İ", "i").lower()]
        w = re.search(r"\. (\w+(?: \w+)?) kişi de sırada", metin)
        sm = re.search(r", (sabah|öğlen|öğleden sonra|akşam) (\w+(?: \w+)??)( buçukta| çeyrek geçe|)\.$", metin)
        h12 = next(i for i in range(12, 0, -1) if sm[2].startswith(sozle(i)))
        dilim = dict(DILIM)[sm[1]]
        saat = next(h for h in dilim if (h if h <= 12 else h - 12) == h12)
        return {"C": C, "K": K, "W": w and sayi[w[1].replace("İ", "i").lower()], "gun": gun, "ay": ay, "saat": saat,
                "dk": 30 if sm[3] == " buçukta" else 15 if sm[3] else 0}
    m = re.search(r"(\d+)\.(\d+)'d?t?[ae]", metin)
    c = re.search(r"(\d+) (?:kişilik|koltuklu|masalık)|(\d+) kişi alıyor", metin)
    k = re.search(r"(\d+) kesin kayıt|kesinleşen (\d+)", metin)
    C, K = int(c[1] or c[2]), int(k[1] or k[2])
    w = re.search(r"(\d+) başvuru onay|(\d+) kişinin başvurusu", metin)
    return {"C": C, "K": K, "W": w and int(w[1] or w[2]), "gun": gun, "ay": ay, "saat": int(m[1]), "dk": int(m[2])}


def olay_gorunumleri(o: Ortam, kontrol: bool = True) -> list[dict]:
    """Bir olay → dört eşdeğer görünüm (+ bir kontrol görünümü). Hepsi aynı kayıttan, aynı cevaplarla."""
    s = kayit(o)
    g = o.g
    bicimler = g.sample(BICIM, 4)
    oid = f"temsil-{s['ad']}-{s['is']}-{s['C']}-{s['K']}-{s['W']}-{s['gun']}-{s['ay']}-{g.random():.6f}"
    out = []
    for b in bicimler:
        r = _row(yaz(s, b, g), sorular(s), "deney-temsil")
        if not r:
            return []
        r.update(temsil_olay=oid, bicim=b, deney=f"temsil/{b}", kayit={k: s[k] for k in ("C", "K", "W", "ek", "gun", "ay", "saat", "dk")})
        out.append(r)
    if kontrol:
        b = g.choice(bicimler)
        r = _row(yaz(s, b, g, eksik=True), sorular(s, eksik=True), "deney-temsil")  # tür aynı: ikiz grubu tek türdür (seçim)
        if r:
            r.update(temsil_olay=oid, bicim=b, kontrol=True, deney=f"temsil/{b}/eksik")
            out.append(r)
    return out


def temsil_rows(d: dict, n: int = N_TEMSIL) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-temsil"))
    out = []
    for _ in range(n):
        c = olay_gorunumleri(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_temsil")
    return out


def temsil_sinavi(olay: int = 20, seed: int = 7) -> list[dict]:
    """Temsiller arası tutarlılık sınavı: aynı olayın dört görünümünde aynı soru, aynı altın cevap (grup `temsil_olay`)"""
    o = Ortam(None, True, random.Random(f"deney-temsil-sinavi-{seed}"))
    out = []
    for _ in range(olay):
        for r in olay_gorunumleri(o):
            for t, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": r["kind"], "bilgi": r["bilgi"], "gecmis": r["turns"][:t], "soru": q,
                            "altin": a, "temsil_olay": r["temsil_olay"], "bicim": r["bicim"]})
    return out
