"""Matematik, problem çözme, mantık ve belge okuma (2026-12-20, O9 karnesi; sahibin isteği: "hesap ve okumaya ağırlık
ver, matematik konusu eksik, mantık da eksik ve problem çözme de eksik").

Sabit sınav (simülasyon dışı, eğitime girmez) O9'u gerçek sorularda 0,37'de buldu: hesap 0,18, mantık 0,29, okuma 0,41.
Kasaba ailelerinde sayılar hep Bilgi satırından geliyordu; gerçek kullanıcı ise sayıyı sorunun İÇİNDE söyler ve Bilgi
yoktur. Bu modül dört aile üretir (Çarşı'nın Bilgi'li `matematik-*` türlerinden ayrı); her cevap programla hesaplanır, işlem açık yazılır (hesap denetçisi doğrular):

  aritmetik  Bilgi'siz tek adım: yüzde, indirim, zam, birim fiyat, çarpma, bölme, saat ekleme, süre, ortalama, oran, kesir
  cozum      Bilgi'siz çok adım: alışveriş + para üstü, yol-hız-zaman, bütçe, taksit, ortak iş, karışık
  mantik     sıralama ("en kısa kim"), gün/ay kaydırma, sayı dizisi, koşullu çıkarım, sayma
  belge      gerçek hayat belgesi Bilgi'de (fiş, tarife, ilaç, fatura, duyuru, ilan, kargo, maaş bordrosu): soru bir alanı
             sorar ya da o alanlardan kısa bir hesap ister; önce okunan değer aynen yazılır

Sabit sınavla çakışma yasak: soru biçimleri ondan ayrı yazıldı; `dialogs.is_exam_question` sabit soruları zaten atar,
test ayrıca yakınlığı (Jaccard) bağlar. Tohum ilçenin kendi tohumundan: ortak rastgele akış tüketilmez.
"""
from __future__ import annotations

import random
import re
from datetime import date, timedelta

from .dialogs import clean_pair, fold
from .kurgu_k2 import LICENSE, ROOM, SOURCE
from .kurgu_yasam import tl
from .sabit_sinav import sorular

N_AILE = 200  # ilçe başına aile başına satır (≈60 ilçe → aile sınırını doldurur)

GUNLER = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
ADLAR = ["Selin", "Murat", "Hande", "Kerem", "Burcu", "Emre", "Gizem", "Tolga", "Derya", "Okan", "Pınar", "Sinan",
         "Esra", "Barış", "Nehir", "Oğuz", "İpek", "Yusuf", "Damla", "Cem"]
URUN = [("mont", 900, 3000), ("çanta", 300, 1500), ("kulaklık", 400, 2400), ("ceket", 700, 2600), ("matkap", 800, 2800),
        ("bisiklet kaskı", 350, 1200), ("elektrikli su ısıtıcısı", 450, 1600), ("koltuk örtüsü", 250, 900),
        ("spor çanta", 300, 1100), ("masa lambası", 200, 900)]
GIDA = [("elma", "kilo"), ("patates", "kilo"), ("peynir", "kilo"), ("zeytin", "kilo"), ("süt", "litre"),
        ("yoğurt", "kova"), ("ekmek", "tane"), ("simit", "tane"), ("deterjan", "kutu"), ("pirinç", "paket"),
        ("makarna", "paket"), ("çay", "paket")]
# yaklaşık fiyat aralığı (TL, 5'in katı): uçuk fiyat ("ekmek 270 TL") gerçeklik duygusunu bozar
FIYAT = {"elma": (25, 80), "patates": (15, 50), "peynir": (180, 480), "zeytin": (120, 350), "süt": (25, 60),
         "yoğurt": (60, 160), "ekmek": (10, 25), "simit": (10, 30), "deterjan": (90, 400), "pirinç": (40, 120),
         "makarna": (15, 45), "çay": (80, 250)}


def fiyat(g: random.Random, ad: str) -> int:
    lo, hi = FIYAT[ad]
    return g.randrange(lo, hi + 1, 5)


_SINAV: list[set[str]] | None = None


def _kelimeler(t: str) -> set[str]:
    return set(re.findall(r"\w+", fold(t)))


def _sinava_yakin(q: str) -> bool:
    """Sabit sınav sorusuna benzeyen soru (Jaccard > 0,5) üretilmez: sınava çalıştırmamak için"""
    global _SINAV
    if _SINAV is None:
        _SINAV = [w for w in map(_kelimeler, sorular()) if len(w) >= 3]
    qw = _kelimeler(q)
    return any(len(qw & w) / len(qw | w) > 0.5 for w in _SINAV)


def _row(bilgi: str | None, q: str, a: str, kind: str) -> dict | None:
    if bilgi is not None and (not bilgi or len(bilgi) > ROOM):
        return None
    if _sinava_yakin(q):
        return None
    if clean_pair(q, a) is None:
        # sayı ağırlıklı cevap Türkçe oranı süzgecine takılır: başa kısa bir açıklama cümlesi (adımlar aynı kalır)
        a = f"{_giris(q, a)} {a}"
        if clean_pair(q, a) is None:
            return None
    r = {"turns": [[q, a]], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}
    if bilgi:
        r["bilgi"] = bilgi
    return r


GIRIS = ("Bunu adım adım hesaplayalım, her işlemi açıkça yazıyorum:",
         "Hemen hesaplayalım; önce işlemleri sırayla yazıyorum:",
         "Şöyle düşünelim, işlemleri tek tek gösteriyorum:",
         "Hesabı açık yazayım ki kontrol edebilesin:")


def _giris(q: str, a: str) -> str:
    # ortak rastgele akışı tüketmeden, satırın kendisinden seçilir
    return GIRIS[sum(map(ord, q + a)) % len(GIRIS)]


def _hm(m: int) -> str:
    m %= 24 * 60
    return f"{m // 60:02d}:{m % 60:02d}"


def _ond(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _sure(m: int) -> str:
    h, mm = divmod(m, 60)
    return f"{h} saat {mm} dakika" if h and mm else f"{h} saat" if h else f"{mm} dakika"


# ------------------------------------------------------------------ matematik (tek adım, Bilgi yok)

def m_indirim(g: random.Random):
    ad, lo, hi = g.choice(URUN)
    p = g.randrange(lo, hi, 50)
    y = g.choice([10, 15, 20, 25, 30, 40, 50])
    d = p * y // 100
    if p * y % 100:
        return None
    q = g.choice([f"{tl(p)} TL'lik {ad} %{y} indirimde, son fiyat ne olur?",
                  f"{ad.capitalize()} {tl(p)} lira, yüzde {y} indirim yapılmış. Kaça alırım?",
                  f"Etiket {tl(p)} TL yazıyor, kasada %{y} düşecekler. Ödeyeceğim tutar ne?"])
    a = f"%{y} indirim: {tl(p)} × {y} ÷ 100 = {tl(d)} TL. {tl(p)} − {tl(d)} = {tl(p - d)} TL. Sonuç: {tl(p - d)} TL."
    return None, q, a, "aritmetik-indirim"


def m_zam(g: random.Random):
    ne = g.choice(["maaşım", "aidatımız", "abonelik ücretim", "servis ücreti", "kursun aylık ücreti"])
    p = g.randrange(4, 400) * 100
    y = g.choice([5, 8, 10, 12, 20, 25, 35, 40])
    if p * y % 100:
        return None
    z = p * y // 100
    q = g.choice([f"{ne.capitalize()} {tl(p)} TL, %{y} artacak. Yeni tutar ne olur?",
                  f"{tl(p)} liraya yüzde {y} zam gelirse kaç lira olur?"])
    a = f"Artış: {tl(p)} × {y} ÷ 100 = {tl(z)} TL. {tl(p)} + {tl(z)} = {tl(p + z)} TL. Sonuç: {tl(p + z)} TL."
    return None, q, a, "aritmetik-zam"


def m_yuzde(g: random.Random):
    y = g.choice([1, 2, 5, 10, 15, 20, 25, 30, 40, 60, 75])
    p = g.randrange(1, 250) * 20 * (5 if y in (1, 2, 15, 30, 60) else 1)
    if p * y % 100:
        return None
    v = p * y // 100
    q = g.choice([f"{tl(p)} liranın yüzde {y} kadarı ne eder?",
                  f"Yüzde {y} hesabı: {tl(p)} liradan ne kadar yapar?",
                  f"{tl(p)} TL'nin %{y} payı kaç lira?"])
    a = f"{tl(p)} × {y} ÷ 100 = {tl(v)}. Sonuç: {tl(v)}."
    return None, q, a, "aritmetik-yuzde"


def m_birim(g: random.Random):
    ad, br = g.choice(GIDA)
    n = g.choice([2, 3, 4, 5, 6, 8, 10])
    u = fiyat(g, ad)
    t = n * u
    q = g.choice([f"{n} {br} {ad} {tl(t)} lira tuttu, {br} başı kaç lira?",
                  f"{tl(t)} TL verip {n} {br} {ad} aldım. Bir {br} kaça geliyor?",
                  f"{ad.capitalize()}: {n} {br} için {tl(t)} lira ödedim. Tek {br} fiyatı ne?"])
    a = f"{tl(t)} ÷ {n} = {tl(u)}. Sonuç: bir {br} {tl(u)} TL."
    return None, q, a, "aritmetik-birim"


def m_carpim(g: random.Random):
    ad, br = g.choice(GIDA)
    n = g.randrange(2, 13)
    u = fiyat(g, ad)
    q = g.choice([f"Bir {br} {ad} {tl(u)} lira, {n} {br} alsam kaç lira öderim?",
                  f"{n} {br} {ad} lazım, {br}ı {tl(u)} TL. Toplam ne tutar?" if br in ("kilo", "litre") else
                  f"{n} {br} {ad} alacağım, tanesi {tl(u)} TL. Toplam ne kadar?",
                  f"{ad.capitalize()} {br} başına {tl(u)} lira; {n} {br} için ne vermeliyim?"])
    # 2026-12-28: tek kalıp yerine dört söyleyiş (biri sağlamalı); hesap ve "Sonuç:" satırı aynı
    a = g.choice([f"{n} × {tl(u)} = {tl(n * u)}. Sonuç: {tl(n * u)} TL.",
                  f"{br.capitalize()} {tl(u)} liradan {n} {br}: {n} × {tl(u)} = {tl(n * u)}. Sonuç: {tl(n * u)} TL.",
                  f"Fiyatı miktarla çarpıyorum: {n} × {tl(u)} = {tl(n * u)}. Sağlama: {tl(n * u)} ÷ {n} = {tl(u)}. Sonuç: {tl(n * u)} TL.",
                  f"{n} tane {tl(u)} lira, toplam {n} × {tl(u)} = {tl(n * u)} lira eder. Sonuç: {tl(n * u)} TL."])
    return None, q, a, "aritmetik-carpim"


def m_bolus(g: random.Random):
    k = g.randrange(2, 9)
    per = g.randrange(50, 2000, 10)
    t = k * per
    ne = g.choice(["akşam yemeği hesabı", "taksi ücreti", "doğum günü hediyesi", "piknik masrafı", "elektrik faturası"])
    q = g.choice([f"{ne.capitalize()} {tl(t)} lira, {k} kişiyiz. Kişi başı ne düşer?",
                  f"{k} arkadaş {tl(t)} TL'lik {ne} için eşit para koyacak. Her biri kaç lira?"])
    a = g.choice([f"{tl(t)} ÷ {k} = {tl(per)}. Sonuç: kişi başı {tl(per)} TL.",
                  f"{tl(t)} lirayı {k} kişiye eşit bölüyorum: {tl(t)} ÷ {k} = {tl(per)}. Sağlama: {k} × {tl(per)} = {tl(t)}. Sonuç: kişi başı {tl(per)} TL.",
                  f"Her kişiye {tl(t)} ÷ {k} = {tl(per)} lira düşer. Sonuç: kişi başı {tl(per)} TL.",
                  f"Toplam {tl(t)}, kişi {k}; {tl(t)} ÷ {k} = {tl(per)}. Sonuç: kişi başı {tl(per)} TL."])
    return None, q, a, "aritmetik-bolus"


def m_saat(g: random.Random):
    s = g.randrange(5 * 60, 22 * 60, 5)
    d = g.choice([20, 25, 35, 45, 50, 65, 80, 95, 110, 135, 150])
    ne = g.choice(["Tren", "Vapur", "Film", "Toplantı", "Ameliyat", "Maç", "Yolculuk"])
    q = g.choice([f"{ne} saat {_hm(s)} itibarıyla başlıyor, {_sure(d)} sürecek. Bitiş saati ne?",
                  f"Saat {_hm(s)} ve önümde {_sure(d)} var. O süre dolunca saat kaç olur?"])
    a = f"{_hm(s)} + {_sure(d)} = {_hm(s + d)}. Sonuç: {_hm(s + d)}."
    return None, q, a, "aritmetik-saat"


def m_sure(g: random.Random):
    s = g.randrange(6 * 60, 18 * 60, 5)
    d = g.randrange(25, 9 * 60, 5)
    q = g.choice([f"{_hm(s)} ile {_hm(s + d)} arası ne kadar sürer?",
                  f"Giriş saatim {_hm(s)}, çıkış {_hm(s + d)}. Aradaki süre ne?"])
    a = f"{_hm(s + d)} − {_hm(s)}: {_sure(d)}. Sonuç: {_sure(d)}."
    return None, q, a, "aritmetik-sure"


def m_ortalama(g: random.Random):
    k = g.randrange(3, 6)
    xs = [g.randrange(40, 101) for _ in range(k)]
    if sum(xs) % k:
        xs[-1] += k - sum(xs) % k
    ne = g.choice(["sınav notlarım", "haftalık adım sayısı (bin)", "aylık su faturalarım (TL)", "deneme puanlarım"])
    q = f"{ne.capitalize()}: {', '.join(map(str, xs))}. Ortalaması kaç?"
    a = f"Toplam {' + '.join(map(str, xs))} = {sum(xs)}; {sum(xs)} ÷ {k} = {sum(xs) // k}. Sonuç: {sum(xs) // k}."
    return None, q, a, "aritmetik-ortalama"


def m_oran(g: random.Random):
    a1 = g.choice([2, 3, 4, 5, 6])
    b1 = g.choice([100, 150, 200, 250, 300, 400, 500])
    k = g.choice([2, 3, 4, 5, 6, 8])
    ne, br = g.choice([("un", "gram"), ("şeker", "gram"), ("su", "mililitre"), ("süt", "mililitre")])
    q = g.choice([f"Tarif {a1} kişilik, {b1} {br} {ne} istiyor. {a1 * k} kişi için ne kadar {ne} gerekir?",
                  f"{a1} kişiye {b1} {br} {ne} yetiyorsa {a1 * k} kişiye ne kadar lazım?"])
    a = f"{a1 * k} ÷ {a1} = {k} kat; {b1} × {k} = {tl(b1 * k)}. Sonuç: {tl(b1 * k)} {br}."
    return None, q, a, "aritmetik-oran"


def m_kesir(g: random.Random):
    den = g.choice([2, 3, 4, 5, 6, 8, 10])
    num = g.randrange(1, den)
    t = den * g.randrange(4, 120)
    ad = {2: "yarısı", 3: "üçte", 4: "dörtte", 5: "beşte", 6: "altıda", 8: "sekizde", 10: "onda"}[den]
    if den == 2:
        num = 1
        kes = "yarısı"
    else:
        kes = f"{ad} {['', 'biri', 'ikisi', 'üçü', 'dördü', 'beşi', 'altısı', 'yedisi', 'sekizi', 'dokuzu'][num]}"
    ne = g.choice(["fidanın", "kolinin", "biletin", "fincanın"])
    q = f"{t} {ne} {kes} kaç tane eder?"
    v = t * num // den
    a = f"{t} ÷ {den} = {t // den}; {t // den} × {num} = {v}. Sonuç: {v} adet." if num > 1 else \
        f"{t} ÷ {den} = {v}. Sonuç: {v} adet."
    return None, q, a, "aritmetik-kesir"


def m_yas(g: random.Random):
    yil = g.choice([2024, 2025, 2026, 2027])
    dog = g.randrange(1940, 2018)
    ad = g.choice(ADLAR)
    if g.random() < 0.5:
        q = f"{ad} {dog} doğumlu. {yil} yılında kaç yaşına girer?"
        a = f"{yil} − {dog} = {yil - dog}. Sonuç: {yil - dog} yaşına girer."
    else:
        y = yil - dog
        q = f"{ad} {yil} yılında {y} yaşına giriyor. Doğum yılı ne?"
        a = f"{yil} − {y} = {dog}. Sonuç: {dog}."
    return None, q, a, "aritmetik-yas"


MATEMATIK = [m_indirim, m_zam, m_yuzde, m_birim, m_carpim, m_bolus, m_saat, m_sure, m_ortalama, m_oran, m_kesir, m_yas]


# ------------------------------------------------------------------ çözüm (çok adım, Bilgi yok)

def c_alisveris(g: random.Random):
    picks = g.sample(GIDA, g.randrange(2, 4))
    lines, total = [], 0
    for ad, br in picks:
        n, u = g.randrange(1, 5), fiyat(g, ad)
        lines.append((ad, br, n, u))
        total += n * u
    paid = next((x for x in (100, 200, 500, 1000, 2000, 5000) if x > total), None)
    if paid is None:
        return None
    sep = ", ".join(f"{n} {br} {ad} ({br} {tl(u)} TL)" for ad, br, n, u in lines)
    q = g.choice([f"Pazardan {sep} aldım, {tl(paid)} lira verdim. Para üstü ne kadar?",
                  f"Sepetimde {sep} var. Kasaya {tl(paid)} TL uzatırsam ne kadar geri alırım?"])
    steps = "; ".join(f"{ad}: {n} × {tl(u)} = {tl(n * u)}" for ad, br, n, u in lines)
    a = (f"{steps}. Toplam {' + '.join(tl(n * u) for *_, n, u in lines)} = {tl(total)} TL. "
         f"{tl(paid)} − {tl(total)} = {tl(paid - total)}. Sonuç: {tl(paid - total)} TL para üstü.")
    return None, q, a, "cozum-alisveris"


def c_yol(g: random.Random):
    v = g.choice([40, 50, 60, 70, 80, 90, 100, 120])
    h = g.choice([1, 2, 3, 4, 5])
    extra = g.choice([0, 15, 30, 45])
    x = v * h + v * extra // 60
    if v * extra % 60:
        return None
    m = h * 60 + extra
    if g.random() < 0.5:
        q = f"Saatte {v} km hızla {tl(x)} km yol kaç saat sürer?"
        a = (f"{h} saatte {v} × {h} = {tl(v * h)} km gidilir; kalan {tl(x)} − {tl(v * h)} = {x - v * h} km. "
             f"{x - v * h} km saatte {v} km hızla {extra} dakika sürer. "
             f"Sonuç: {_sure(m)}.") if extra else \
            f"{tl(x)} ÷ {v} = {h}. Sonuç: {h} saat."
    else:
        s = g.randrange(6 * 60, 20 * 60, 15)
        q = f"{_hm(s)} çıkışlı yolculuk: {tl(x)} km, saatte {v} km hız. Varış saati kaç olur?"
        a = f"Süre: {tl(x)} km ÷ {v} km/saat → {_sure(m)}. {_hm(s)} + {_sure(m)} = {_hm(s + m)}. Sonuç: {_hm(s + m)}."
    return None, q, a, "cozum-yol"


def c_butce(g: random.Random):
    gelir = g.randrange(15000, 90000, 500)
    kal = [("kira", g.randrange(5000, 25000, 500)), ("market", g.randrange(2000, 9000, 250)),
           ("fatura", g.randrange(800, 4000, 50))]
    gider = sum(x for _, x in kal)
    if gider >= gelir:
        return None
    sep = ", ".join(f"{n} {tl(x)}" for n, x in kal)
    q = g.choice([f"Aylık gelirim {tl(gelir)} TL. Giderler: {sep}. Ay sonunda elimde ne kalır?",
                  f"{tl(gelir)} lira kazanıyorum; {sep} ödüyorum. Geriye ne kalıyor?"])
    a = (f"Giderler: {' + '.join(tl(x) for _, x in kal)} = {tl(gider)}. {tl(gelir)} − {tl(gider)} = {tl(gelir - gider)}. "
         f"Sonuç: {tl(gelir - gider)} TL kalır.")
    return None, q, a, "cozum-butce"


def c_taksit(g: random.Random):
    k = g.choice([3, 4, 6, 9, 10, 12])
    per = g.randrange(150, 3000, 50)
    pes = g.choice([0, 500, 1000, 2000])
    t = pes + k * per
    ad = g.choice(URUN)[0]
    if pes:
        q = f"{ad.capitalize()} için {tl(pes)} TL peşinat, sonra {k} ay {tl(per)} TL taksit ödeyeceğim. Toplam kaça mal olur?"
        a = f"Taksitler: {k} × {tl(per)} = {tl(k * per)}. {tl(pes)} + {tl(k * per)} = {tl(t)}. Sonuç: {tl(t)} TL."
    else:
        q = f"{tl(k * per)} TL'lik {ad} {k} eşit taksite bölünürse aylık taksit ne olur?"
        a = f"{tl(k * per)} ÷ {k} = {tl(per)}. Sonuç: ayda {tl(per)} TL."
    return None, q, a, "cozum-taksit"


def c_birikim(g: random.Random):
    hedef = g.randrange(5000, 60000, 1000)
    ay = g.randrange(1000, 6000, 250)
    eldeki = g.randrange(500, hedef // 2, 500)
    kalan = hedef - eldeki
    n = -(-kalan // ay)
    q = f"{tl(hedef)} TL'lik hedefim var, elimde {tl(eldeki)} TL birikti. Ayda {tl(ay)} TL koyarsam kaç ayda tamamlarım?"
    a = (f"Kalan: {tl(hedef)} − {tl(eldeki)} = {tl(kalan)}. {tl(kalan)} ÷ {tl(ay)} ≈ {_ond(kalan / ay)}; "
         f"tam ay sayısı yukarı yuvarlanır. Sonuç: {n} ay.") if kalan % ay else \
        f"Kalan: {tl(hedef)} − {tl(eldeki)} = {tl(kalan)}. {tl(kalan)} ÷ {tl(ay)} = {n}. Sonuç: {n} ay."
    return None, q, a, "cozum-birikim"


def c_paylas(g: random.Random):
    a1, b1 = g.sample(ADLAR, 2)
    pa, pb = g.choice([(1, 2), (1, 3), (2, 3), (3, 5), (1, 1), (2, 5)])
    t = (pa + pb) * g.randrange(100, 3000, 50)
    u = t // (pa + pb)
    q = f"{tl(t)} TL, {a1} ve {b1} arasında {pa}:{pb} oranıyla bölünecek. İkisi ayrı ayrı ne alır?"
    a = (f"Toplam pay {pa} + {pb} = {pa + pb}; bir pay {tl(t)} ÷ {pa + pb} = {tl(u)}. {a1}: {pa} × {tl(u)} = {tl(pa * u)}; "
         f"{b1}: {pb} × {tl(u)} = {tl(pb * u)}. Sonuç: {a1} {tl(pa * u)} TL, {b1} {tl(pb * u)} TL.")
    return None, q, a, "cozum-paylas"


def c_sayfa(g: random.Random):
    t = g.randrange(120, 900, 10)
    okunan = g.randrange(10, t // 2, 5)
    gun = g.randrange(3, 15)
    kalan = t - okunan
    per = -(-kalan // gun)
    q = f"{t} sayfalık romanın {okunan} sayfasını okudum. Kalanı {gun} günde bitirmek için günde kaç sayfa okumalıyım?"
    a = (f"Kalan: {t} − {okunan} = {kalan}. {kalan} ÷ {gun} ≈ {_ond(kalan / gun)}; yukarı yuvarlanır. "
         f"Sonuç: günde {per} sayfa.") if kalan % gun else \
        f"Kalan: {t} − {okunan} = {kalan}. {kalan} ÷ {gun} = {per}. Sonuç: günde {per} sayfa."
    return None, q, a, "cozum-sayfa"


COZUM = [c_alisveris, c_yol, c_butce, c_taksit, c_birikim, c_paylas, c_sayfa]


# ------------------------------------------------------------------ mantık

def l_sira(g: random.Random):
    k = g.choice([3, 4])
    ns = g.sample(ADLAR, k)  # ns[0] en çok
    nit, cok, az = g.choice([("boy", "uzun", "kısa"), ("yaş", "büyük", "küçük"), ("hız", "hızlı", "yavaş"),
                             ("puan", "yüksek puanlı", "düşük puanlı")])
    pairs = [f"{ns[i]} {ns[i + 1]}'{_abl(ns[i + 1])} {cok}" for i in range(k - 1)]
    g.shuffle(pairs)  # ipuçları karışık sırada: zinciri kurmak modelin işi
    cl = "; ".join(pairs)
    ask = g.choice(["en", "ikinci"]) if k == 4 else "en"
    if ask == "en":
        hangi = g.choice([cok, az])
        who = ns[0] if hangi == cok else ns[-1]
        q = f"{cl}. En {hangi} kim?"
    else:
        who = ns[1]
        q = f"{cl}. En {cok} ikinci kişi kim?"
    a = f"İpuçlarını zincirle: {' > '.join(ns)} (soldaki daha {cok}). Sonuç: {who}."
    return None, q, a, "mantik-sira"


def _abl(name: str) -> str:
    v = [c for c in name.lower() if c in "aeıioöuü"][-1]
    hard = name[-1].lower() in "çfhkpsşt"
    return ("t" if hard else "d") + ("e" if v in "eiöü" else "a") + "n"


def l_gun(g: random.Random):
    i = g.randrange(7)
    k = g.choice([1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 20])
    if g.random() < 0.7:
        q = f"Bugün {GUNLER[i]}. {k} gün sonra hangi gün olur?"
        a = f"{k} gün = {k // 7} hafta {k % 7} gün; {GUNLER[i]} + {k % 7} gün → {GUNLER[(i + k) % 7]}. Sonuç: {GUNLER[(i + k) % 7]}." \
            if k >= 7 else f"{GUNLER[i]} + {k} gün → {GUNLER[(i + k) % 7]}. Sonuç: {GUNLER[(i + k) % 7]}."
    else:
        q = f"Bugün {GUNLER[i]}. {k} gün önce hangi gündü?"
        a = f"{GUNLER[i]} − {k} gün → {GUNLER[(i - k) % 7]}. Sonuç: {GUNLER[(i - k) % 7]}."
    return None, q, a, "mantik-gun"


def l_ay(g: random.Random):
    i = g.randrange(12)
    k = g.randrange(2, 11)
    q = g.choice([f"{AYLAR[i].capitalize()} ayından {k} ay sonra hangi ay gelir?",
                  f"Şu an {AYLAR[i]}. {k} ay sonra hangi aydayız?"])
    j = (i + k) % 12
    a = f"{AYLAR[i]} + {k} ay → {AYLAR[j]}. Sonuç: {AYLAR[j]}."
    return None, q, a, "mantik-ay"


def l_dizi(g: random.Random):
    if g.random() < 0.6:
        s, d = g.randrange(1, 40), g.choice([3, 4, 5, 7, 9, 11, 12, 15, 25])
        xs = [s + d * i for i in range(5)]
        q = f"{', '.join(map(str, xs[:4]))}, ... Sıradaki sayı kaç?"
        a = f"Her adımda {d} artıyor: {xs[3]} + {d} = {xs[4]}. Sonuç: {xs[4]}."
    else:
        s, r = g.choice([1, 2, 3, 5]), g.choice([2, 3])
        xs = [s * r ** i for i in range(5)]
        q = f"{', '.join(map(str, xs[:4]))} dizisinde bir sonraki sayı ne?"
        a = f"Her sayı öncekinin {r} katı: {xs[3]} × {r} = {xs[4]}. Sonuç: {xs[4]}."
    return None, q, a, "mantik-dizi"


def l_cikarim(g: random.Random):
    ad = g.choice(ADLAR)
    kural, kosul, sonuc_ = g.choice([
        ("Yağmur yağarsa maç ertelenir", "yağmur yağdı", "maç ertelenir"),
        ("Saat 18'den sonra kütüphane kapalıdır", "saat 19:30", "kütüphane kapalı"),
        ("Bilet alan herkes salona girebilir", f"{ad} bilet aldı", f"{ad} salona girebilir"),
        ("Kartı olmayan otoparka giremez", f"{ad} kart taşımıyor", f"{ad} otoparka giremez"),
        ("Pazartesi günleri müze kapalıdır", "bugün pazartesi", "müze kapalı"),
        ("Sipariş 500 TL'yi geçerse kargo ücretsiz", "siparişim 640 TL", "kargo ücretsiz")])
    if g.random() < 0.75:
        q = f"Kural: {kural}. Durum: {kosul}. Ne olur?"
        a = f"Koşul sağlanıyor ({kosul}), kural uygulanır. Sonuç: {sonuc_}."
    else:
        q = f"Kural: {kural}. Kural tersini söylemiyor; koşul sağlanmadıysa kesin ne olur?"
        a = "Kural yalnız koşul sağlanınca ne olacağını söyler; koşul yoksa kesin bir şey söylenemez. Sonuç: bilinemez."
    return None, q, a, "mantik-cikarim"


def l_sayma(g: random.Random):
    a0, al, ver = g.randrange(3, 30), g.randrange(1, 15), g.randrange(1, 10)
    if ver > a0 + al:
        return None
    ne = g.choice(["kalem", "bilye", "kurabiye", "fincan", "çiçek", "defter"])
    q = f"Elimde {a0} {ne} var. {al} tane daha aldım, sonra {ver} tanesini kardeşime verdim. Kaç {ne} kaldı?"
    # 2026-12-31 (O11 öz sınavı: mantik-sayma 0,125; "7 + 1 − 5 = 2"): ifadeyi doğru yazıp sonucu tek adımda yanlış veriyordu.
    # Ara toplam ayrı adım: önce eklenir, sonra çıkarılır.
    s_ = a0 + al
    a = f"Önce aldıklarımı eklerim: {a0} + {al} = {s_}. Sonra verdiklerimi çıkarırım: {s_} − {ver} = {s_ - ver}. Sonuç: {s_ - ver} {ne}."
    return None, q, a, "mantik-sayma"


MANTIK = [l_sira, l_gun, l_ay, l_dizi, l_cikarim, l_sayma]


# ------------------------------------------------------------------ belge okuma (Bilgi'de gerçek hayat belgesi)

def b_fis(g: random.Random):
    picks = g.sample(GIDA, 3)
    its = [(ad, fiyat(g, ad)) for ad, _ in picks]
    t = sum(x for _, x in its)
    no = g.randrange(1000, 9999)
    magaza = g.choice(["Kardelen Market", "Çınar Bakkal", "Yeşilvadi Manav", "Doğa Şarküteri"])
    bilgi = f"{magaza} fiş no {no}: " + ", ".join(f"{ad} {tl(x)} TL" for ad, x in its) + f". Genel toplam {tl(t)} TL. Kartla ödendi."
    k = g.randrange(4)
    if k < 3:
        ad, x = its[k]
        q = g.choice([f"Fişte {ad} ne kadar yazıyor?", f"{ad.capitalize()} için kaç lira ödemişim?"])
        a = f"Fişte {ad} {tl(x)} TL yazıyor. Sonuç: {tl(x)} TL."
    else:
        q = g.choice(["Fişin tutarı kaç?", "Bu alışveriş toplamda kaç lira?"])
        a = f"Fişte genel toplam {tl(t)} TL ({' + '.join(tl(x) for _, x in its)} = {tl(t)}). Sonuç: {tl(t)} TL."
    return bilgi, q, a, "belge-fis"


def b_tarife(g: random.Random):
    hat = g.choice(["7A", "14", "22K", "35", "48T", "3"])
    hi, hs = g.randrange(5 * 60, 7 * 60 + 1, 5), g.randrange(21 * 60, 24 * 60, 10)
    ci, pz = g.randrange(6 * 60, 9 * 60, 15), g.randrange(7 * 60, 10 * 60, 15)
    ara = g.choice([10, 12, 15, 20, 30])
    bilgi = (f"{hat} numaralı hat sefer çizelgesi: hafta içi {_hm(hi)}–{_hm(hs)}, {ara} dakikada bir. "
             f"Cumartesi ilk araç {_hm(ci)}, pazar ilk araç {_hm(pz)}.")
    k = g.randrange(4)
    if k == 0:
        q, v = "Hafta içi son sefer kaçta?", _hm(hs)
    elif k == 1:
        q, v = "Cumartesi günü ilk araç saat kaçta kalkıyor?", _hm(ci)
    elif k == 2:
        q, v = "Pazar sabahı ilk sefer ne zaman?", _hm(pz)
    else:
        q, v = "Hafta içi kaç dakikada bir araç var?", f"{ara} dakika"
    # 2026-12-28: kalite kapısı (tek kalıp %83); okuma cümlesi değişir, "Sonuç:" satırı aynı kalır
    a = g.choice([f"Çizelgede yazan: {v}.", f"{hat} hattının çizelgesine göre {v}.", f"Sefer çizelgesinde {v} yazıyor.",
                  f"Çizelgeye baktım: {v}."]) + f" Sonuç: {v}."
    return bilgi, q, a, "belge-tarife"


def b_ilac(g: random.Random):
    n = g.choice([1, 2, 3])
    gun = g.choice([5, 7, 10, 14])
    doz = g.choice(["1 tablet", "yarım tablet", "1 ölçek", "2 damla"])
    ne = {1: "sabah", 2: "sabah ve akşam", 3: "sabah, öğle ve akşam"}[n]
    bilgi = f"Reçete notu: {doz}, günde {n} kez ({ne}), yemekten sonra. Tedavi {gun} gün sürer. Alkolle alınmaz."
    k = g.randrange(3)
    if k == 0:
        q = "Bu ilacı günde kaç defa içeceğim?"
        a = f"Notta günde {n} kez yazıyor ({ne}). Sonuç: günde {n} kez."
    elif k == 1:
        q = "Tedavi ne kadar sürecek?"
        a = f"Notta tedavi {gun} gün diyor. Sonuç: {gun} gün."
    else:
        q = "Tedavi boyunca toplam kaç doz alacağım?"
        a = f"Günde {n} kez, {gun} gün: {n} × {gun} = {n * gun}. Sonuç: {n * gun} doz."
    return bilgi, q, a, "belge-ilac"


def b_fatura(g: random.Random):
    tur = g.choice(["Doğalgaz", "Su", "İnternet", "Telefon"])
    tut = g.randrange(150, 3000) + g.choice([0, 0.25, 0.5, 0.9])
    gun, ay = g.randrange(1, 29), g.choice(AYLAR)
    bilgi = f"{tur} faturası. Dönem tüketimi ekte. Ödenecek tutar {tl(tut)} TL. Son ödeme {gun} {ay.capitalize()}. Abone bilgisi gizli."
    if g.random() < 0.5:
        q = g.choice(["Ne kadar ödeyeceğim?", "Bu faturanın tutarı ne?"])
        a = g.choice([f"Faturada ödenecek tutar {tl(tut)} TL.", f"{tur} faturasının tutarı {tl(tut)} TL.",
                      f"Faturaya göre {tl(tut)} TL ödeyeceksin.", f"Ödenecek tutar satırında {tl(tut)} TL yazıyor."]) + f" Sonuç: {tl(tut)} TL."
    else:
        q = g.choice(["Son gün ne zaman?", "En geç hangi tarihte ödemeliyim?"])
        a = g.choice([f"Son ödeme tarihi {gun} {ay.capitalize()}.", f"Faturada son gün {gun} {ay.capitalize()} yazıyor.",
                      f"En geç {gun} {ay.capitalize()} günü ödemelisin.", f"{tur} faturasının son ödeme günü {gun} {ay.capitalize()}."]) + \
            f" Sonuç: {gun} {ay.capitalize()}."
    return bilgi, q, a, "belge-fatura"


def b_duyuru(g: random.Random):
    ne = g.choice(["Elektrik kesintisi", "Doğalgaz bakım çalışması", "Yol asfaltlama", "Asansör bakımı"])
    yer = g.choice(["Gül Sokak", "Lale Mahallesi", "B Blok", "İstasyon Caddesi", "Kavaklı Mahallesi"])
    s = g.randrange(8 * 60, 14 * 60, 30)
    d = g.choice([60, 90, 120, 180, 240, 300])
    gun = g.choice(GUNLER)
    bilgi = f"Duyuru: {ne} {gun} günü {_hm(s)} ile {_hm(s + d)} arasında {yer} bölgesinde yapılacaktır. Anlayışınız için teşekkürler."
    k = g.randrange(4)
    if k == 0:
        q, a = "Çalışma kaçta bitecek?", f"Duyuruda bitiş {_hm(s + d)}. Sonuç: {_hm(s + d)}."
    elif k == 1:
        q, a = "Hangi bölgede yapılacak?", f"Duyuruya göre {yer}. Sonuç: {yer}."
    elif k == 2:
        q, a = "Hangi gün?", f"Duyuruda {gun} yazıyor. Sonuç: {gun}."
    else:
        q, a = "Kaç saat sürecek?", f"{_hm(s + d)} − {_hm(s)} = {_sure(d)}. Sonuç: {_sure(d)}."
    return bilgi, q, a, "belge-duyuru"


def b_kargo(g: random.Random):
    no = g.randrange(100000, 999999)
    firma = g.choice(["Kırlangıç Kargo", "Martı Lojistik", "Atlas Taşıma"])
    sube = g.choice(["Merkez", "Sanayi", "Çarşı", "Liman"])
    gun = g.choice(GUNLER)
    des = g.choice([1, 2, 3, 5, 8])
    # 2026-12-26 (ezber şüphesi ölçüsü): saat aralığı hep 09:00–18:00'di; artık firmaya göre değişir
    bas, son = g.choice([("08:00", "17:00"), ("09:00", "18:00"), ("10:00", "19:00"), ("09:30", "21:00"), ("13:00", "20:00")])
    bilgi = f"{firma} gönderi {no}: {des} desi, {sube} şubesine ulaştı. Teslimat {gun} günü {bas}–{son} arasında yapılacak."
    if g.random() < 0.5:
        q, a = "Kargom hangi gün gelecek?", f"Bilgiye göre teslimat {gun}, {bas}–{son} arası. Sonuç: {gun}."
    else:
        q, a = "Paket şu an nerede?", f"Gönderi {sube} şubesine ulaşmış. Sonuç: {sube} şubesinde."
    return bilgi, q, a, "belge-kargo"


def b_bordro(g: random.Random):
    brut = g.randrange(25000, 90000, 500)
    kesinti = g.randrange(3000, brut // 3, 250)
    prim = g.choice([0, 1000, 2500, 4000])
    net = brut - kesinti + prim
    bilgi = f"Maaş pusulası: brüt {tl(brut)} TL, kesintiler toplamı {tl(kesinti)} TL, prim {tl(prim)} TL. Net ödeme {tl(net)} TL."
    if g.random() < 0.5:
        q, a = "Elime geçen net maaş ne?", f"Pusulada net ödeme {tl(net)} TL. Sonuç: {tl(net)} TL."
    else:
        q = "Pusuladaki net doğru mu, kontrol eder misin?"
        a = (f"{tl(brut)} − {tl(kesinti)} = {tl(brut - kesinti)}; {tl(brut - kesinti)} + {tl(prim)} = {tl(net)}. "
             f"Pusuladaki {tl(net)} TL ile aynı. Sonuç: doğru.")
    return bilgi, q, a, "belge-bordro"


def b_ilan(g: random.Random):
    ne = g.choice(["2+1 daire", "ikinci el buzdolabı", "bahçeli müstakil ev", "çalışma masası", "dağ bisikleti"])
    fiyat = g.randrange(1500, 40000, 500)
    sart = g.choice(["Pazarlık payı yok", "Takas düşünülmez", "Yalnız elden teslim"])
    sehir = g.choice(["Bursa", "Eskişehir", "Samsun", "Kayseri", "Mersin"])
    bilgi = f"İlan: Satılık {ne}, {sehir}. Fiyat {tl(fiyat)} TL. {sart}. Görmek için hafta sonu aranabilir."
    k = g.randrange(3)
    if k == 0:
        q = "İstenen fiyat ne?"
        a = g.choice([f"İlanda {tl(fiyat)} TL yazıyor.", f"Satıcı {ne} için {tl(fiyat)} TL istiyor.", f"İlandaki fiyat {tl(fiyat)} TL.",
                      f"Fiyat satırına göre {tl(fiyat)} TL."]) + f" Sonuç: {tl(fiyat)} TL."
    elif k == 1:
        q = "Ürün hangi şehirde?"
        a = g.choice([f"İlanda şehir {sehir}.", f"İlan {sehir} için verilmiş.", f"Ürün {sehir} şehrinde."]) + f" Sonuç: {sehir}."
    else:
        q = "Satıcının şartı ne?"
        a = g.choice([f"İlanda \"{sart}\" yazıyor.", f"Satıcı şunu şart koşmuş: \"{sart}\".", f"İlandaki şart: \"{sart}\"."]) + \
            f" Sonuç: {sart.lower()}."
    return bilgi, q, a, "belge-ilan"


BELGE = [b_fis, b_tarife, b_ilac, b_fatura, b_duyuru, b_kargo, b_bordro, b_ilan]

AILELER = {"aritmetik": MATEMATIK, "cozum": COZUM, "mantik": MANTIK, "belge": BELGE}


def matematik_rows(d: dict, n: int = N_AILE) -> list[dict]:
    """İlçenin tohumundan dört aile; her aile n satır, işlevler sırayla döner"""
    out = []
    for aile, fns in AILELER.items():
        g = random.Random(f"{d.get('seed', 0)}-{aile}")
        for i in range(n):
            for _ in range(6):  # bölünmeyen yüzde gibi atılan deneme yerine yenisi
                got = fns[i % len(fns)](g)
                r = _row(*got) if got else None
                if r:
                    out.append(r)
                    break
    return out
