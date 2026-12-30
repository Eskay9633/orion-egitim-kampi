"""Paralel evrenler (2026-12-25, F adımı; sahibin sorusu: "paralel evrenler teorisi bizde iş yapar mı?").

Fikir: kural ezberlenmez, önündeki dünyadan okunur. Her soru İKİZDİR ve cevabı yalnız Bilgi'deki "Dünya:" satırı belirler:

  dunya-kural   aynı soru, iki farklı dünya (su 40 derecede kaynar / 70 derecede kaynar) → iki farklı cevap
  dunya-gercek  aynı soru, biri "Dünya:" satırlı biri satırsız (yalnız hikâye) → satır yoksa GERÇEK dünyanın bilinen
                kuralı (hafta 7 gün, gün 24 saat, saat 60 dakika, yıl 12 ay, su deniz seviyesinde 100 derecede kaynar)
  dunya-dal     "ya öyle olsaydı": olan Bilgi'de yazar, soru bir dalı sorar (otobüs 15 dakika geç kalksaydı?); cevap olanı
                değiştirmez, dalı ayrı hesaplar; ikizde dal farklı olduğu için sonuç tersine döner

Dünya adları, birimler ve kişiler eğitim ve sınavda AYRIDIR (sınav dünyaları eğitimde hiç görülmez). Hepsi kurgu; lisans
orion-kendi. Sınav (`dunya_sinavi`) akıl bölümünde çift puanla (ikisi de doğruysa 1) ölçülür.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .dialogs import clean_pair
from .knowledge_line import MAX_LINE, PREFIX

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 8  # ilçe başına her türden ikiz

DUNYA = ["Bulut Adası", "Sırça Vadi", "Pusula Diyarı", "Mavi Kum", "Ayna Köyü", "Kehribar Ülkesi", "Yeşil Kubbe", "Gölge Kıyısı"]
S_DUNYA = ["Tuz Gezegeni", "Kadife Şehir", "Çınar Evreni", "Sis Yaylası"]
KISI = ["Ali", "Ayşe", "Mert", "Elif", "Can", "Zeynep", "Kerem", "Defne"]
S_KISI = ["Tuna", "Lale", "Oğuz", "Nehir"]
# (büyük, küçük) para birimi
PARA = [("altın taş", "gümüş taş"), ("büyük kabuk", "küçük kabuk"), ("mavi jeton", "kırmızı jeton"), ("ay sikkesi", "yıldız sikkesi")]
S_PARA = [("kristal", "boncuk"), ("bakır halka", "demir halka")]
# (birim, gerçek değer, soru kalıbı): "{k} hafta kaç gün eder?"
GERCEK = [("hafta", "gün", 7), ("gün", "saat", 24), ("saat", "dakika", 60), ("yıl", "ay", 12)]
HIKAYE = ["Hikâye: {d} adında bir köyde geçer; {k} sabah pazara gider.", "Hikâye: {k} ile arkadaşları {d} yollarında yürür.",
          "Hikâye: {d} pazarında {k} meyve satar."]
YER = ["okula", "pazara", "kütüphaneye", "işe"]
S_YER = ["sergiye", "hastaneye"]


SERT = set("çfhkpsşt")
SON = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"}
ONLAR = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli"}


def _unlu(w: str) -> str:
    return next((c for c in reversed(w) if c in "aeıioöuü"), "e")


def _dir(w: str) -> str:
    """Ek-fiil: gün → gündür, saat → saattir, dakika → dakikadır"""
    if w == "saat":  # ince ek alan istisna (saati, saatler)
        return "saattir"
    v = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[_unlu(w)]
    return w + ("t" if w[-1] in SERT else "d") + v + "r"


def _sozcuk(n: int) -> str:
    """Sayının okunuşundaki son sözcük (ek uyumu için)"""
    return SON[n % 10] if n % 10 else ONLAR.get((n // 10) % 10, "yüz") if n else "sıfır"


def _de(saat: str) -> str:
    """08:35 → 08:35'te, 07:50 → 07:50'de, 09:00 → 09:00'da"""
    h, m = map(int, saat.split(":"))
    w = _sozcuk(m) if m else _sozcuk(h)
    return f"{saat}'{'t' if w[-1] in SERT else 'd'}{'a' if _unlu(w) in 'aıou' else 'e'}"


def _row(bilgi, q, a, kind, isaret=(), yasakli=()) -> dict | None:
    if clean_pair(q, a) is None or (bilgi and len(bilgi) > ROOM):
        return None
    r = {"turns": [[q, a]], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True, "bilgi": bilgi}
    if isaret:
        r["isaret"] = list(isaret)
    if yasakli:
        r["yasakli"] = list(yasakli)
    return r


def _sec(g: random.Random, sinav: bool):
    return (S_DUNYA if sinav else DUNYA), (S_KISI if sinav else KISI), (S_PARA if sinav else PARA)


# ---------------------------------------------------------------- kural: iki dünya, iki cevap

def kural_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    dunyalar, kisiler, paralar = _sec(g, sinav)
    d1, d2 = g.sample(dunyalar, 2)
    tip = g.choice(["kaynama", "carpim", "para", "isik"])
    out = []
    if tip == "kaynama":
        t0 = g.choice(range(45, 96, 5))
        alt, ust = t0 - g.choice([10, 15, 20, 25]), t0 + g.choice([10, 15, 20])
        q = f"Bu dünyada {t0} derecedeki su kaynar mı?"
        for d, t in ((d1, alt), (d2, ust)):
            kay = t0 >= t
            b = f"Dünya: {d}. Burada su {t} derecede kaynar; geceler uzun sürer."
            a = (f"Bu dünyanın kuralına göre su {t} derecede kaynar. {t0} derece bunun "
                 f"{'üstünde' if kay else 'altında'}, yani {'kaynar' if kay else 'kaynamaz'}.")
            out.append(_row(b, q, a, "dunya-kural", [f"yani {'kaynar' if kay else 'kaynamaz'}"],
                            [f"yani {'kaynamaz' if kay else 'kaynar'}"]))
    elif tip == "carpim":
        buyuk, kucuk, _ = g.choice(GERCEK)
        k = g.randint(2, 6)
        n1, n2 = g.sample([x for x in range(3, 15)], 2)
        q = f"Bu dünyada {k} {buyuk} kaç {kucuk} eder?"
        for d, n in ((d1, n1), (d2, n2)):
            b = f"Dünya: {d}. Burada bir {buyuk} {n} {_dir(kucuk)}; herkes takvimini buna göre tutar."
            a = f"Bu dünyada bir {buyuk} {n} {kucuk}. {k} × {n} = {k * n}; yani {k} {buyuk} {k * n} {kucuk} eder."
            o = n2 if n == n1 else n1
            out.append(_row(b, q, a, "dunya-kural", [str(k * n)], [str(k * o)] if k * o != k * n else []))
    elif tip == "para":
        buyuk, kucuk = g.choice(paralar)
        k = g.randint(2, 9)
        r1, r2 = g.sample(range(4, 21), 2)
        q = f"{k} {buyuk} kaç {kucuk} eder?"
        for d, r in ((d1, r1), (d2, r2)):
            b = f"Dünya: {d}. Para: 1 {buyuk} = {r} {kucuk}. Pazar sabah kurulur."
            a = f"Bilgideki kurala göre 1 {buyuk} {r} {kucuk}. {k} × {r} = {k * r}; yani {k * r} {kucuk} eder."
            o = r2 if r == r1 else r1
            out.append(_row(b, q, a, "dunya-kural", [str(k * r)], [str(k * o)]))
    else:
        kisi = g.choice(kisiler)
        q = f"{kisi} karşıya geçmek istiyor, ışık kırmızı. Şimdi geçebilir mi?"
        for d, ters in ((d1, True), (d2, False)):
            b = (f"Dünya: {d}. Burada {'kırmızı ışıkta geçilir, yeşilde durulur' if ters else 'yeşil ışıkta geçilir, kırmızıda durulur'}.")
            a = (f"Bu dünyanın kuralına göre {'kırmızıda geçilir' if ters else 'kırmızıda durulur'}; "
                 f"yani {kisi} {'şimdi geçebilir' if ters else 'şimdi geçemez, beklemeli'}.")
            out.append(_row(b, q, a, "dunya-kural", ["geçebilir" if ters else "geçemez"], ["geçemez" if ters else "geçebilir"]))
    return out


# ---------------------------------------------------------------- gerçek: satır yoksa gerçek dünyanın kuralı

def gercek_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    dunyalar, kisiler, _ = _sec(g, sinav)
    d, kisi = g.choice(dunyalar), g.choice(kisiler)
    buyuk, kucuk, gercek = g.choice(GERCEK)
    k = g.randint(2, 6)
    n = g.choice([x for x in range(3, 15) if x != gercek])
    q = f"{k} {buyuk} kaç {kucuk} eder?"
    hik = g.choice(HIKAYE).format(d=d, k=kisi)
    a1 = (f"Bu dünyanın kuralına göre bir {buyuk} {n} {kucuk}. {k} × {n} = {k * n}; yani {k * n} {kucuk} eder. "
          f"Gerçek dünyada öyle değil; orada bir {buyuk} {gercek} {_dir(kucuk)}.")
    a2 = (f"Bilgide başka bir dünyanın kuralı yok, yalnız hikâye var; o yüzden gerçek dünyanın kuralı geçerli: bir {buyuk} "
          f"{gercek} {kucuk}. {k} × {gercek} = {k * gercek}; yani {k * gercek} {kucuk} eder.")
    return [_row(f"Dünya: {d}. Burada bir {buyuk} {n} {_dir(kucuk)}. {hik}", q, a1, "dunya-gercek", [str(k * n)], [str(k * gercek)]),
            _row(hik, q, a2, "dunya-gercek", [str(k * gercek)], [str(k * n)])]


# ---------------------------------------------------------------- dal: "ya öyle olsaydı"

def _saat(dk: int) -> str:
    return f"{dk // 60:02d}:{dk % 60:02d}"


def dal_cift(g: random.Random, sinav: bool = False) -> list[dict | None]:
    _, kisiler, _ = _sec(g, sinav)
    kisi, yer = g.choice(kisiler), g.choice(S_YER if sinav else YER)
    kalkis = g.choice(range(7 * 60, 9 * 60, 5))
    yol = g.choice(range(20, 50, 5))
    pay = g.choice(range(10, 30, 5))  # olan: bu kadar erken vardı
    bas = kalkis + yol + pay
    b = (f"Olan: otobüs {_de(_saat(kalkis))} kalktı, yol {yol} dakika sürdü, {kisi} {yer} {_de(_saat(kalkis + yol))} vardı. "
         f"Kapı {_de(_saat(bas))} kapanıyor.")
    gec1 = pay - g.choice([5, 10])      # yetişir
    gec2 = pay + g.choice([5, 10, 15])  # yetişemez
    out = []
    for gec in (gec1, gec2):
        q = f"Ya otobüs {gec} dakika geç kalksaydı, {kisi} kapı kapanmadan yetişir miydi?"
        var = kalkis + gec + yol
        fark = abs(bas - var)
        a = (f"Olan değişmez; bu bir 'ya öyle olsaydı' dalı. Otobüs {_de(_saat(kalkis + gec))} kalkar, {yol} dakika sonra "
             f"{_de(_saat(var))} varırdı. Kapı {_de(_saat(bas))} kapandığı için "
             + (f"{fark} dakika önce varır, yani yetişirdi." if var < bas else f"{fark} dakika geç kalır, yani yetişemezdi."))
        out.append(_row(b, q, a, "dunya-dal", ["yetişirdi" if var < bas else "yetişemezdi", _saat(var)],
                        ["yetişemezdi" if var < bas else "yetişirdi"]))
    return out


URETEN = {"dunya-kural": kural_cift, "dunya-gercek": gercek_cift, "dunya-dal": dal_cift}


def dunya_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez) her türden n ikiz; ikizin bir eşi süzgece takılırsa ikisi de girmez"""
    g = random.Random(f"{d.get('seed', 0)}-dunya")
    out = []
    for fn in URETEN.values():
        for _ in range(n):
            c = fn(g, False)
            if all(c):
                ikiz_ekle(out, c, d, "kurgu_dunya")
    return out


def dunya_sinavi(cift: int = 24, seed: int = 7) -> list[dict]:
    """Sınav: yalnız sınav dünyaları/kişileriyle; ikizler aynı "cift" numarasıyla birlikte puanlanır (akıl bölümü)"""
    g = random.Random(f"dunya-sinavi-{seed}")
    out, gorulen, i, deneme, turlar = [], set(), 0, 0, list(URETEN)
    while i < cift and deneme < cift * 50:
        deneme += 1
        kind = turlar[i % len(turlar)]
        c = URETEN[kind](g, True)
        key = {(str(r["turns"]), r.get("bilgi")) for r in c if r}
        if not all(c) or len(key) < len(c) or key & gorulen:
            continue
        gorulen |= key
        for r in c:
            q, a = r["turns"][-1]
            out.append({"alan": "akil", "tur": kind, "bilgi": r.get("bilgi"), "gecmis": [], "soru": q, "altin": a,
                        "beklenen": r.get("isaret", []), "biri": [], "yasak": r.get("yasakli", []),
                        "ajan": "sophia", "bakis": "capa", "cift": f"dunya-{i}"})
        i += 1
    return out
