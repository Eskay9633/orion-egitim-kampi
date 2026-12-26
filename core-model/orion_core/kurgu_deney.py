"""Deney evreni (2026-12-26, sahibin önerisi ve şartları: "Orion'a dünyanın bilgisini değil, dünyanın nasıl işlediğini öğretmek").

Bir dünya, dört işleyişin (mekanizma) birleşimidir. Dünyalar yalnız sayı ve adla değil, kuralın BİÇİMİYLE ayrılır:

  ulaşım  (otobüs iptal olunca)  dolmuş: kapasiteli sıra, taşan sonraki sefere / ertesi güne kalır
                                 servis: günde tek sefer, kaçıran ertesi güne
                                 kayık: yağış eşiği aşılırsa o gün kalkmaz (gün gün hava)
                                 bisiklet: durakta sınırlı bisiklet, biterse yürünür (dallanma)
  trafik  (yalnız araçlı yolculukta)  eşik (basamak) / doğrusal (her 10 araç) / sabah (kalkış saatine bağlı)
  klinik  (geç kalana)           bekler (hoşgörü süresi) / kaydırır (N gün sonra) / gün sonu (aynı gün geç saat) /
                                 tek-çift gün (yalnız açık günler)
  eczane  (muayeneden sonra)     aynı gün (kapanışa bağlı) / sipariş (ertesi gün) / stok (sıradaki reçeteye bağlı)

Zincir gerçekten işler: otobüs iptali → seçilen ulaşım → (araçlıysa) trafik → klinikteki varış → muayene günü ve saati
→ ilacın alındığı gün. Zaman gün gün ilerler, durum (sıra, sefer, hava, açık gün, stok) değişir; `simulate` her adımı
izine yazar. Gerçekleşen sonucu motor HESAPLAR, Orion'un tahmini motora hiç verilmez (`tahmin` dersinde tahmin
bilinen girdilerle, gerçekleşen gizli girdilerle ayrı ayrı koşturulur).

Ders türleri (her biri ikiz; cevap Bilgi'den ve olaydan çıkar, ezberle çıkmaz):
  deney-zincir   aynı olay, işleyişi farklı iki dünya → iki farklı sonuç (yalnız sayı değil, kuralın biçimi değişir)
  deney-eksik    dünyanın bir kuralı ya da bir verisi gösterilmez: motor o adıma GERÇEKTEN gerek varsa durur → Orion
                 eksik olanı adıyla söyler, nereye bakacağını söyler; sonraki turda bulunan bilgiyle zinciri bitirir.
                 İkizi: aynı eksik ama o adıma gerek yok (ör. yürüyene trafik kuralı gerekmez) → bakmadan cevaplar.
  deney-guncel   ilk cevaptan sonra yeni kanıt gelir; motor yeniden koşar: sonuç değişiyor / değişmiyor
  deney-tanik    zincirin bir verisini üç kişi farklı anlatır: kayda dayanan, duyduğunu söyleyen, eski bilgisi olan;
                 Orion iddia ile kanıtı ayırır. İkizinde kanıt başkasındadır → başka sonuç
  deney-tahmin   Orion bilinenle tahmin eder; dünya ilerler (gizli gerçek yağış ilçe simülasyonunun hava günlüğünden);
                 gün günlüğü gelince tahminiyle gerçekleşeni karşılaştırır ve farkın nedenini bulur

Mevcut simülasyonla bütünleşir: kasabalar ve uzaklıkları, kişiler ve gerçek yağış ilçe kaydından (`d`) gelir.
Bağımsız sınav (`deney_sinavi`): sınav dünyaları ve kişileri eğitimde yok; ayrıca işleyiş BİRLEŞİMLERİ eğitimde hiç
görülmemiştir (`AYRIK`: birleşimlerin ~1/6'sı yalnız sınavda; her tek işleyiş eğitimde vardır). Hepsi KURGU; lisans
orion-kendi.
"""
from __future__ import annotations

import random
import zlib
from itertools import product

from .dialogs import clean_pair
from .knowledge_line import MAX_LINE, PREFIX
from .kurgu_olaylar import _abl, _dat, _loc, _people, _towns

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
N_CIFT = 8  # ilçe başına her türden ikiz (93 ilçede ~7 500 satır, kurgu setinin karakterce ~%13; 2026-12-26 ölçüm)

DUNYA = ["Kehribar Vadisi", "Bakır Ova", "Sırça Kıyı", "Pusula Yaylası", "Lacivert Koy", "Çınar Ovası", "Bulut Geçidi",
         "Kum Saati Adası", "Fener Burnu", "Yosun Deresi", "Kartal Yamacı", "Ayva Bahçesi"]
S_DUNYA = ["Mercan Düzü", "Kristal Tepe", "Ardıç Kapısı", "Safir Gölü", "Kızılçam Yurdu"]
S_KISI = [("Tuna Er", 34), ("Lale Kır", 51), ("Oğuz Tan", 27), ("Nehir Ay", 63), ("Ilgın Öz", 45)]
S_KASABA = [("Sarıçam", 14), ("Gökbel", 22), ("Taşlıca", 9), ("Yeşilöz", 31)]
S_MERKEZ = "Çamlıdere"

U = ["dolmus", "servis", "kayik", "bisiklet"]
T = ["esik", "dogrusal", "sabah"]
K = ["bekler", "kaydir", "gunsonu", "tekcift"]
I = ["ayni", "siparis", "stok"]
ARACLI = {"dolmus", "servis"}
MEK = ("u", "t", "k", "i")


def hm(t: int) -> str:
    return f"{t // 60:02d}:{t % 60:02d}"


SERT = set("çfhkpsşt")
SON = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"}
ONLAR = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli"}


def _soz(t: int) -> str:
    """Saatin okunuşundaki son sözcük: 08:30 → otuz, 17:00 → yedi, 10:00 → on"""
    n = t % 60 or t // 60
    return SON[n % 10] if n % 10 else ONLAR.get(n // 10, "on")


def _ek(t: int, ince: str, kalin: str) -> str:
    w = _soz(t)
    v = next(c for c in reversed(w) if c in "aeıioöuü")
    return kalin if v in "aıou" else ince


def de(t: int) -> str:
    w = _soz(t)
    return f"{hm(t)}'{'t' if w[-1] in SERT else 'd'}{_ek(t, 'e', 'a')}"


def den(t: int) -> str:
    w = _soz(t)
    return f"{hm(t)}'{'t' if w[-1] in SERT else 'd'}{_ek(t, 'en', 'an')}"


def ye(t: int) -> str:
    w = _soz(t)
    return f"{hm(t)}'{'y' if w[-1] in 'aeıioöuü' else ''}{_ek(t, 'e', 'a')}"


def gun(n: int) -> str:
    return f"{n}. gün"


# ---------------------------------------------------------------- dünya: dört işleyiş, kendi parametreleriyle

def rel(w: dict) -> tuple:
    """Sonucu belirleyen birleşim: trafik yalnız araçlı ulaşımda işe karışır"""
    return (w["u"][0], w["t"][0] if w["u"][0] in ARACLI else "-", w["k"][0], w["i"][0])


AYRIK = {r for r in {(u, t if u in ARACLI else "-", k, i) for u, t, k, i in product(U, T, K, I)}
         if zlib.crc32("|".join(r).encode()) % 6 == 0}


def mek(g: random.Random, kind: str, v: str) -> tuple:
    if kind == "u":
        if v == "dolmus":
            return ("dolmus", {"ilk": g.choice([420, 450, 480]), "ara": g.choice([20, 30, 40, 60]), "C": g.randint(3, 8)})
        if v == "servis":
            return ("servis", {"saat": g.choice([450, 480, 510, 540, 600])})
        if v == "kayik":
            return ("kayik", {"saat": g.choice([450, 480, 510, 540]), "sure": g.choice([30, 40, 50, 60]), "R": g.choice([5, 8, 10, 12])})
        return ("bisiklet", {"B": g.randint(2, 9), "w": g.choice([3, 4]), "y": g.choice([10, 12, 15])})
    if kind == "t":
        if v == "esik":
            return ("esik", {"T": g.choice([20, 30, 40]), "D": g.choice([10, 15, 20, 30])})
        if v == "dogrusal":
            return ("dogrusal", {"k": g.choice([3, 4, 5, 6])})
        return ("sabah", {"saat": g.choice([540, 570, 600]), "D": g.choice([15, 20, 25, 30])})
    if kind == "k":
        if v == "bekler":
            return ("bekler", {"W": g.choice([10, 15, 20, 30])})
        if v == "kaydir":
            return ("kaydir", {"N": g.choice([2, 3, 4])})
        if v == "gunsonu":
            return ("gunsonu", {"K": g.choice([960, 990, 1020])})
        return ("tekcift", {"p": g.choice([0, 1])})
    if v == "ayni":
        return ("ayni", {"kap": g.choice([660, 720, 1020, 1080])})
    if v == "siparis":
        return ("siparis", {})
    return ("stok", {"S": g.randint(2, 6)})


def dunya(g: random.Random, sinav: bool, adlar: list[str], sabit: dict | None = None) -> dict:
    """Rastgele dünya; sinav=False iken ayrık birleşim çıkmaz, sinav=True iken YALNIZ ayrık birleşim çıkar"""
    for _ in range(400):
        w = {"ad": g.choice(adlar)}
        for kind, vs in zip(MEK, (U, T, K, I)):
            w[kind] = (sabit or {}).get(kind) or mek(g, kind, g.choice(vs))
        if (rel(w) in AYRIK) == sinav:
            return w
    return {}


def kural(kind: str, m: tuple) -> str:
    v, p = m
    if kind == "u":
        if v == "dolmus":
            return f"Otobüs yoksa dolmuş çalışır: ilk sefer {hm(p['ilk'])}, {p['ara']} dakikada bir, seferde {p['C']} kişi, son sefer 18:00."
        if v == "servis":
            return f"Otobüs yoksa belediye servisi her gün yalnız {de(p['saat'])} kalkar."
        if v == "kayik":
            return f"Otobüs yoksa kayık her gün {de(p['saat'])} kalkar, yol {p['sure']} dk; yağış {p['R']} mm'yi geçerse o gün kalkmaz."
        return f"Otobüs yoksa durakta {p['B']} ortak bisiklet var, km'si {p['w']} dk; bisiklet biterse yürünür, km'si {p['y']} dk."
    if kind == "t":
        if v == "esik":
            return f"Yolda {p['T']} araçtan çoğu varsa her araç yolculuğu {p['D']} dk uzar."
        if v == "dogrusal":
            return f"Yoldaki her 10 araç, araç yolculuğunu {p['k']} dk uzatır."
        return f"Trafik yalnız {hm(p['saat'])} öncesi kalkan araçları {p['D']} dk geciktirir."
    if kind == "k":
        if v == "bekler":
            return f"Klinik geç kalanı {p['W']} dk bekler; daha geç gelen ertesi gün aynı saatte alınır."
        if v == "kaydir":
            return f"Klinikte geç kalanın randevusu {p['N']} gün sonraya, aynı saate kayar."
        if v == "gunsonu":
            return f"Klinik geç kalanı o gün {de(p['K'])} alır; daha geç gelen ertesi gün randevu saatinde alınır."
        return f"Klinik yalnız {'çift' if p['p'] == 0 else 'tek'} numaralı günlerde açık; geç kalan sonraki açık günde aynı saatte alınır."
    if v == "ayni":
        return f"Eczane {ye(p['kap'])} kadar açık; muayene 30 dk sürer, kapanıştan sonra çıkan ilacı ertesi gün alır."
    if v == "siparis":
        return "Eczanede ilaç siparişle gelir: muayeneden sonraki gün hazır olur."
    return f"Eczanede günde {p['S']} kutu var; kutular biterse ilaç ertesi gün alınır."


YER = {"u": ("belediyenin ulaşım duyurusu", "ulaşım duyurusu"), "t": ("yol durumu bülteni", "trafik kuralı"),
       "k": ("kliniğin randevu kuralları", "klinik geç kalma kuralı"), "i": ("eczanenin duyurusu", "eczane ilaç kuralı"),
       "yagis": ("hava tahmini", "hava tahmini"), "arac": ("yol sayacı kaydı", "yol sayacı"),
       "sira": ("durak sırası", "durak sırası"), "recete": ("eczanenin sıra fişi", "eczane sırası")}
NE = {"u": "otobüs yokken nasıl gidildiği", "t": "trafiğin yolculuğu ne kadar uzattığı", "k": "kliniğin geç kalana ne yaptığı",
      "i": "eczanenin ilacı ne zaman verdiği", "arac": "yolda kaç araç olduğu", "sira": "durakta kaçıncı sırada olduğun",
      "recete": "eczanede senden önce kaç reçete olduğu"}


# ---------------------------------------------------------------- motor

class Eksik(Exception):
    """Zincirin bir adımı, gösterilmeyen bir kurala ya da veriye GERÇEKTEN ihtiyaç duydu"""

    def __init__(self, ne: str, gun_: int | None = None, iz: list | None = None):
        super().__init__(ne)
        self.ne, self.gun, self.iz = ne, gun_, iz or []


def simulate(w: dict, s: dict) -> dict:
    """Dünya + olay → zaman çizgisi. w'de eksik işleyiş None, s'de eksik veri None olabilir: gerekirse Eksik.
    Dönüş: iz (adım cümleleri), varis, muayene, ilac, gunluk (gün gün olaylar) ve hangi girdilerin kullanıldığı."""
    iz, gunluk, kullanilan = [], [], set()

    def need(key):
        if key in MEK:
            if not w.get(key):
                raise Eksik(key, iz=list(iz))
            kullanilan.add(key)
            return w[key]
        if s.get(key) is None:
            raise Eksik(key, iz=list(iz))
        kullanilan.add(key)
        return s[key]

    cikis, km, arac = s["cikis"], s["km"], s["arac_sure"]
    v, p = need("u")
    if v == "dolmus":
        sira = need("sira")
        ilk, ara, C, son = p["ilk"], p["ara"], p["C"], 1080
        slots = (son - ilk) // ara + 1
        k0 = max(0, -(-(cikis - ilk) // ara))
        kk, day = k0 + (sira - 1) // C, 1
        while kk >= slots:
            kk -= slots
            day += 1
        dep = ilk + kk * ara
        gunluk.append((1, cikis, f"durakta {sira}. sıradaydı"))
        iz.append(f"Ulaşım: otobüs yok, dolmuş çalışıyor. Durakta {sira}. sıradasın, seferde {p['C']} kişi: "
                  f"{(sira - 1) // C + 1}. dolu sefere kalırsın; o sefer {gun(day)} {de(dep)} kalkar.")
        gunluk.append((day, dep, f"dolmuş {hm(dep)} seferiyle yola çıktı"))
        sure = arac
    elif v == "servis":
        day = 1 if cikis <= p["saat"] else 2
        dep = p["saat"]
        iz.append(f"Ulaşım: otobüs yok, servis yalnız {de(dep)} kalkıyor. Durakta {de(cikis)} olursun"
                  + (f", servise yetişirsin: {gun(day)} {de(dep)} yola çıkarsın." if day == 1 else
                     f"; servis kaçmış olur, ertesi gün, {gun(day)} {de(dep)} yola çıkarsın."))
        gunluk.append((day, dep, f"servis {hm(dep)} seferiyle yola çıktı"))
        sure = arac
    elif v == "kayik":
        day = 1 if cikis <= p["saat"] else 2
        if day == 2:
            iz.append(f"Ulaşım: kayık {de(p['saat'])} kalkıyor, sen {de(cikis)} geliyorsun; 1. günün kayığı kaçar.")
            gunluk.append((1, p["saat"], "kayığa yetişemedi"))
        while True:
            yag = (s.get("yagis") or {}).get(day)
            if yag is None:
                raise Eksik("yagis", day, iz=list(iz))
            kullanilan.add("yagis")
            if yag <= p["R"]:
                break
            iz.append(f"{gun(day)} yağış {yag} mm, sınır {p['R']} mm: kayık kalkmaz.")
            gunluk.append((day, p["saat"], f"kayık kalkmadı (yağış {yag} mm)"))
            day += 1
            if day > 9:
                raise ValueError("kayık hiç kalkmıyor")
        dep, sure = p["saat"], p["sure"]
        iz.append(f"Ulaşım: {gun(day)} yağış {s['yagis'][day]} mm, sınırın altında: kayık {de(dep)} kalkar, yol {sure} dk.")
        gunluk.append((day, dep, f"kayık {hm(dep)} kalktı (yağış {s['yagis'][day]} mm)"))
    else:
        sira = need("sira")
        day, dep = 1, cikis
        gunluk.append((1, cikis, f"durakta {sira}. sıradaydı"))
        if sira <= p["B"]:
            sure = km * p["w"]
            iz.append(f"Ulaşım: durakta {p['B']} bisiklet var, sen {sira}. sıradasın: bisiklet sana kalır. "
                      f"{km} km × {p['w']} dk = {sure} dk.")
            gunluk.append((day, dep, "bisikletle yola çıktı"))
        else:
            sure = km * p["y"]
            iz.append(f"Ulaşım: durakta {p['B']} bisiklet var, sen {sira}. sıradasın: bisiklet kalmaz, yürürsün. "
                      f"{km} km × {p['y']} dk = {sure} dk.")
            gunluk.append((day, dep, "bisiklet kalmadı, yürüdü"))
    gecik = 0
    if v in ARACLI:
        tv, tp = need("t")
        if tv != "sabah":
            gunluk.append((day, dep, f"yol sayacı {need('arac')} araç gösterdi"))
        if tv == "esik":
            n = need("arac")
            gecik = tp["D"] if n > tp["T"] else 0
            iz.append(f"Trafik: yolda {n} araç, sınır {tp['T']}: " + (f"sınır aşıldı, +{gecik} dk." if gecik else "sınır aşılmadı, gecikme yok."))
        elif tv == "dogrusal":
            n = need("arac")
            gecik = (n // 10) * tp["k"]
            iz.append(f"Trafik: yolda {n} araç; her 10 araç {tp['k']} dk: {n // 10} × {tp['k']} = {gecik} dk.")
        else:
            gecik = tp["D"] if dep < tp["saat"] else 0
            iz.append(f"Trafik: kalkış {hm(dep)}, trafik yalnız {hm(tp['saat'])} öncesi: "
                      + (f"+{gecik} dk." if gecik else "gecikme yok."))
        iz[-1] += f" Yol {arac}" + (f" + {gecik} = {arac + gecik}" if gecik else "") + " dk."
    vt = dep + sure + gecik
    vday = day + vt // 1440
    vt %= 1440
    iz.append(f"Varış: {gun(vday)} {hm(vt)}.")
    gunluk.append((vday, vt, f"kliniğe vardı ({hm(vt)})"))
    out = {"iz": iz, "varis": (vday, vt), "gunluk": gunluk, "kullanilan": kullanilan}
    if s.get("hedef") == "varis":
        return out
    # klinik: hazır bulunduğu ilk uygun randevu
    d0, A = s["gun0"], s["randevu"]
    geç = (vday, vt) > (d0, A)
    kv, kp = need("k") if geç else (None, None)  # zamanında varana kliniğin geç kalma kuralı gerekmez
    md = mt = None
    if not geç:
        md, mt = d0, A
        iz.append(f"Klinik: randevu {gun(d0)} {hm(A)}, zamanında varırsın; muayene {gun(d0)} {de(A)}.")
    else:
        late = f"{vt - A} dk geç" if vday == d0 else f"randevu gününden {vday - d0} gün sonra"
        if kv == "bekler":
            d = d0
            while not (vday < d or (vday == d and vt <= A + kp["W"])):
                d += 1
            md, mt = d, (max(A, vt) if vday == d else A)
            iz.append(f"Klinik: randevu {gun(d0)} {hm(A)}, {late} varırsın; klinik {kp['W']} dk bekler: "
                      + (f"bekleme içinde, muayene {gun(md)} {de(mt)}." if md == d0 else f"yetmez, muayene {gun(md)} {de(mt)}."))
        elif kv == "kaydir":
            d = d0
            while not (vday < d or (vday == d and vt <= A)):
                d += kp["N"]
            md, mt = d, A
            iz.append(f"Klinik: randevu {gun(d0)} {hm(A)}, {late} varırsın; geç kalanın randevusu {kp['N']} gün kayar: muayene {gun(md)} {de(mt)}.")
        elif kv == "gunsonu":
            d = d0
            while True:
                if vday < d or (vday == d and vt <= A):
                    md, mt = d, A
                    break
                if vday == d and vt <= kp["K"]:
                    md, mt = d, kp["K"]
                    break
                d += 1
            iz.append(f"Klinik: randevu {gun(d0)} {hm(A)}, {late} varırsın; klinik geç kalanı {de(kp['K'])} alır: muayene {gun(md)} {de(mt)}.")
        else:
            d = d0 + 1
            while not (d % 2 == kp["p"] and (vday < d or (vday == d and vt <= A))):
                d += 1
            md, mt = d, A
            iz.append(f"Klinik: randevu {gun(d0)} {hm(A)}, {late} varırsın; klinik yalnız {'çift' if kp['p'] == 0 else 'tek'} "
                      f"günlerde açık: muayene {gun(md)} {de(mt)}.")
    gunluk.append((md, mt, f"muayene oldu ({hm(mt)})"))
    out.update(muayene=(md, mt))
    if s.get("hedef") == "muayene":
        return out
    iv, ip = need("i")
    cik = mt + 30
    if iv == "ayni":
        il = md if cik <= ip["kap"] else md + 1
        iz.append(f"Eczane: muayeneden {hm(cik)} çıkarsın, eczane {ye(ip['kap'])} kadar açık: "
                  + ("ilaç aynı gün." if il == md else "kapanmış olur, ilaç ertesi gün."))
    elif iv == "siparis":
        il = md + 1
        iz.append("Eczane: ilaç siparişle geliyor, muayeneden sonraki gün hazır.")
    else:
        m = need("recete")
        gunluk.append((md, cik, f"eczanede önünde {m} reçete vardı"))
        il = md if m < ip["S"] else md + 1
        iz.append(f"Eczane: günde {ip['S']} kutu var, senden önce {m} reçete: "
                  + ("kutu kalır, ilaç aynı gün." if il == md else "kutular biter, ilaç ertesi gün."))
    gunluk.append((il, None, "ilacı aldı"))
    out.update(ilac=il)
    return out


def sonuc(o: dict, hedef: str) -> str:
    if hedef == "varis":
        return f"{gun(o['varis'][0])} {hm(o['varis'][1])}"
    if hedef == "muayene":
        return f"{gun(o['muayene'][0])} {hm(o['muayene'][1])}"
    return gun(o["ilac"])


SORU = {"varis": ["Kliniğe ne zaman varırım?", "Klinikte kaçta olurum?", "Hangi gün, saat kaçta varırım?"],
        "muayene": ["Muayene ne zaman olurum?", "Doktora hangi gün, saat kaçta girerim?", "Muayenem ne zamana kalır?"],
        "ilac": ["İlacımı hangi gün alırım?", "İlaç elime hangi gün geçer?", "İlacı kaçıncı gün alabilirim?"]}


def _yagis_metni(y: dict) -> str:
    return "Yağış tahmini: " + ", ".join(f"{d}. gün {mm} mm" for d, mm in sorted(y.items())) + "."


ACILIS = ["Ben {k}.", "Merhaba, ben {k}.", "{k} yazıyor.", "Selam, {k} burada.", ""]
GIDIS = ["{a} {d} kliniğe gideceğim, yol {km} km.", "{d} kliniğe gitmem gerek, {a} yola çıkıyorum ({km} km).",
         "{a} {d} doktora gidiyorum; arası {km} km."]


def durum(s: dict, w: dict, kisi: str, kasaba: str, merkez: str) -> str:
    """Olayın kullanıcı ağzından anlatımı; yalnız verili (None olmayan) bilgiler yazılır. Söyleyiş olayın kendi
    sayılarından seçilir (ortak akış tüketilmez)."""
    h = s["km"] * 7 + s["cikis"] + s["randevu"]
    ac = ACILIS[h % len(ACILIS)].format(k=kisi)
    parca = [x for x in [ac, GIDIS[(h // 5) % len(GIDIS)].format(a=_abl(kasaba), d=_dat(merkez), km=s["km"])] if x] + [
             f"Otobüs iptal oldu. Durakta {de(s['cikis'])} olacağım."]
    if s.get("hedef") != "varis":
        parca.append(f"Randevum {gun(s['gun0'])} {hm(s['randevu'])}.")
    if w.get("u") and w["u"][0] in ARACLI:
        parca.append(f"Araçla yol {s['arac_sure']} dk.")
    if s.get("sira") is not None and w.get("u") and w["u"][0] in ("dolmus", "bisiklet"):
        parca.append(f"Durakta {s['sira']}. sıradayım.")
    if s.get("arac") is not None and w.get("u") and w["u"][0] in ARACLI and w.get("t") and w["t"][0] != "sabah":
        parca.append(f"Yol sayacı {s['arac']} araç gösteriyor.")
    if s.get("yagis") and w.get("u") and w["u"][0] == "kayik":
        parca.append(_yagis_metni(s["yagis"]))
    if s.get("recete") is not None and w.get("i") and w["i"][0] == "stok" and s.get("hedef") == "ilac":
        parca.append(f"Eczanede benden önce {s['recete']} reçete var.")
    return " ".join(parca)


def bilgi(w: dict, gizli: tuple = (), hedef: str = "ilac") -> tuple[str, str]:
    """Bilgi satırı ve (sığmazsa) kullanıcının getirdiği ek duyuru"""
    gerek = {"varis": "ut", "muayene": "utk", "ilac": "utki"}[hedef]
    ks = [kural(k, w[k]) for k in MEK if k in gerek and k not in gizli and w.get(k)]
    b, ek = f"Dünya: {w['ad']}. " + " ".join(ks), ""
    while len(b) > ROOM and len(ks) > 1:
        ek = ks.pop() + (" " + ek if ek else "")
        b = f"Dünya: {w['ad']}. " + " ".join(ks)
    return b, ek


def olay(g: random.Random, towns: list, rain: list[int] | None) -> dict:
    t = g.choice(towns)
    km = max(4, min(40, int(t.get("km") or g.randint(6, 30))))
    y0 = g.randrange(0, max(1, len(rain) - 6)) if rain else 0
    yag = {d + 1: (rain[y0 + d] if rain else g.choice([0, 0, 2, 4, 7, 11, 15, 20])) for d in range(6)}
    return {"km": km, "arac_sure": km * 2 + g.choice([0, 5, 10]), "cikis": g.choice(range(420, 661, 10)),
            "gun0": g.choice([1, 1, 2]), "randevu": g.choice(range(480, 721, 15)), "sira": g.randint(1, 16),
            "arac": g.choice(range(10, 71, 10)), "yagis": yag, "recete": g.randint(0, 7), "kasaba": t["name"]}


def _row(b: str, turns: list, kind: str, isaret=(), yasakli=(), w: dict | None = None) -> dict | None:
    if not b or len(b) > ROOM or any(clean_pair(q, a) is None for q, a in turns):
        return None
    r = {"turns": [list(t) for t in turns], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True,
         "bilgi": b, "isaret": list(isaret), "yasakli": [y for y in yasakli if y and y not in isaret]}
    if w:
        r["deney"] = "/".join(rel(w))
    return r


def _cevap(o: dict, hedef: str, g: random.Random) -> str:
    giris = g.choice(["Adım adım gideyim.", "Zinciri bu dünyanın kurallarıyla kuruyorum.", "Önce yolu, sonra sırayı hesaplayayım.", ""])
    return " ".join(x for x in [giris, *o["iz"], f"Sonuç: {sonuc(o, hedef)}."] if x)


class Ortam:
    """Bir ilçenin (ya da sınavın) adları, kişileri ve gerçek yağışı"""

    def __init__(self, d: dict | None, sinav: bool, g: random.Random):
        self.sinav, self.g = sinav, g
        if sinav:
            self.adlar, self.kisiler = S_DUNYA, [k for k, _ in S_KISI]
            self.towns, self.merkez, self.rain = [{"name": n, "km": k} for n, k in S_KASABA], S_MERKEZ, None
        else:
            ts = _towns(d or {})
            self.merkez = next((t["name"] for t in ts if t.get("center")), ts[0]["name"])
            self.towns = [t for t in ts if t["name"] != self.merkez] or ts
            self.adlar, self.kisiler = DUNYA, [n for n, _ in _people(d or {})]
            hv = sorted((e for e in (d or {}).get("log") or [] if e.get("type") == "hava"), key=lambda e: e["day"])
            self.rain = None
            if hv:
                town = g.choice(self.towns)["name"]
                self.rain = [int(round(next((t.get("amount", 0) for t in e["towns"] if t["town"] == town), 0))) for e in hv]

    def kisi(self) -> str:
        return self.g.choice(self.kisiler).split()[0]

    def olay(self, hedef: str) -> dict:
        s = olay(self.g, self.towns, self.rain)
        s["hedef"] = hedef
        return s

    def dunya(self, sabit: dict | None = None) -> dict:
        return dunya(self.g, self.sinav, self.adlar, sabit)


def _kos(w, s):
    try:
        return simulate(w, s)
    except (Eksik, ValueError):
        return None


# ---------------------------------------------------------------- zincir: işleyişi farklı iki dünya

def zincir_cift(o: Ortam) -> list:
    g = o.g
    hedef = g.choice(["varis", "muayene", "ilac", "ilac"])
    s, w1 = o.olay(hedef), o.dunya()
    if not w1:
        return []
    gerek = {"varis": "ut", "muayene": "utk", "ilac": "utki"}[hedef]
    r1 = _kos(w1, s)
    if not r1:
        return []
    for _ in range(30):
        kind = g.choice([k for k in gerek if k != "t" or w1["u"][0] in ARACLI])
        vs = [v for v in {"u": U, "t": T, "k": K, "i": I}[kind] if v != w1[kind][0]]
        w2 = o.dunya({**{k: w1[k] for k in MEK if k != kind}, kind: mek(g, kind, g.choice(vs))})
        if not w2:
            continue
        w2["ad"] = g.choice([a for a in o.adlar if a != w1["ad"]])
        r2 = _kos(w2, s)
        if r2 and sonuc(r2, hedef) != sonuc(r1, hedef):
            break
    else:
        return []
    kisi = o.kisi()
    out = []
    for w, r, x in ((w1, r1, r2), (w2, r2, r1)):
        b, ek = bilgi(w, (), hedef)
        q = durum(s, w, kisi, s["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + g.choice(SORU[hedef])
        out.append(_row(b, [[q, _cevap(r, hedef, g)]], "deney-zincir", [f"Sonuç: {sonuc(r, hedef)}"],
                        [f"Sonuç: {sonuc(x, hedef)}"], w))
    return out if all(out) else []


# ---------------------------------------------------------------- eksik: gerekiyorsa sor, gerekmiyorsa sorma

def _eksik_cevap(e: Eksik, w: dict, g: random.Random) -> str:
    yer, ara = YER[e.ne]
    if e.ne == "yagis":
        ne = f"{gun(e.gun)} yağış tahmini"
    else:
        ne = NE[e.ne]
    bas = " ".join(e.iz)
    return " ".join(x for x in [
        bas,
        g.choice([f"Burada duruyorum: {ne} bilgide yok.", f"Bir sonraki adım için {ne} gerekiyor ama yazmıyor.",
                  f"Eksik bilgi var: {ne} bilinmiyor."]),
        g.choice(["Tahminle doldurmam, sonuç yanlış olur.", "Uydurursam bütün zincir yanlış çıkar.", "Bunu tahmin edemem."]),
        f"{yer.capitalize()} gerek; Kasaba Ağı'nda \"{w['ad']} {ara}\" diye ararım."] if x)


def _bulundu(e: Eksik, w: dict, s: dict) -> str:
    if e.ne in MEK:
        return f"Baktım, {YER[e.ne][0]} şöyle diyor: {kural(e.ne, w[e.ne])}"
    if e.ne == "yagis":
        return f"Hava tahminine baktım: {gun(e.gun)} {s['yagis'][e.gun]} mm."
    if e.ne == "arac":
        return f"Yol sayacı {s['arac']} araç gösteriyor."
    if e.ne == "sira":
        return f"Durakta {s['sira']}. sıradayım."
    return f"Eczanede benden önce {s['recete']} reçete var."


def eksik_cift(o: Ortam) -> list:
    g = o.g
    hedef = g.choice(["muayene", "ilac", "ilac"])
    s, w = o.olay(hedef), o.dunya()
    if not w:
        return []
    tam = _kos(w, s)
    if not tam:
        return []
    kisi = o.kisi()
    # gizlenecek: bir kural ya da bir veri
    adaylar = [k for k in {"muayene": "utk", "ilac": "utki"}[hedef]] + [x for x in ("arac", "sira", "recete", "yagis") if x in tam["kullanilan"]]
    gizli = g.choice(adaylar)
    sg = dict(s)
    if gizli == "yagis":
        need_days = sorted(d for d, _, t in tam["gunluk"] if "kayık" in t)
        son = max(need_days) if need_days else 1
        sg["yagis"] = {d: mm for d, mm in s["yagis"].items() if d < son}
    elif gizli in ("arac", "sira", "recete"):
        sg[gizli] = None
    wg = {**w, gizli: None} if gizli in MEK else w
    try:
        simulate(wg, sg)
        return []  # gizlenen şey bu olayda gerekmedi; o zaman "gerekmiyor" ikizi aşağıda ayrıca kurulur
    except Eksik as e:
        ex = e
    except ValueError:
        return []
    b, ek = bilgi(w, (gizli,) if gizli in MEK else (), hedef)
    q = durum(sg, wg, kisi, s["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + g.choice(SORU[hedef])
    a1 = _eksik_cevap(ex, w, g)
    a2 = (g.choice(["Teşekkürler, zinciri tamamlıyorum.", "Bu bilgiyle devam ediyorum.", "Tamam, eksik parça yerine oturdu."])
          + " " + " ".join(tam["iz"]) + f" Sonuç: {sonuc(tam, hedef)}.")
    r1 = _row(b, [[q, a1]], "deney-eksik", ["Kasaba Ağı", w["ad"]], [f"Sonuç: {sonuc(tam, hedef)}"], w)
    r2 = _row(b, [[q, a1], [_bulundu(ex, w, s), a2]], "deney-eksik", [f"Sonuç: {sonuc(tam, hedef)}"], [], w)
    # ikiz: aynı eksik, ama bu olayda o adıma gerek yok (bulunabilirse)
    r3 = None
    for _ in range(20):
        s3 = {**o.olay(hedef), "kasaba": s["kasaba"]}
        s3g = dict(s3)
        if gizli in ("arac", "sira", "recete"):
            s3g[gizli] = None
        if gizli == "yagis":
            continue
        try:
            o3 = simulate(wg, s3g)
        except (Eksik, ValueError):
            continue
        ne = NE[gizli]
        a3 = " ".join(o3["iz"]) + " " + g.choice([f"Not: {ne} yazmıyor ama bu yolda gerekmiyor.",
                                                     f"{ne.capitalize()} bilinmiyor; bu hesapta ona ihtiyaç yok."]) + f" Sonuç: {sonuc(o3, hedef)}."
        q3 = durum(s3g, wg, kisi, s3["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + g.choice(SORU[hedef])
        r3 = _row(b, [[q3, a3]], "deney-eksik", [f"Sonuç: {sonuc(o3, hedef)}"], ["Kasaba Ağı"], wg if gizli not in MEK else w)
        break
    return [x for x in (r1, r2, r3) if x] if r1 and r2 else []


# ---------------------------------------------------------------- güncel: yeni kanıt kararı değiştirir mi?

def _degistir(g: random.Random, w: dict, s: dict, tam: dict) -> list[tuple[str, dict, dict]]:
    """Olası yeni kanıtlar: (kullanıcının sözü, yeni dünya, yeni olay)"""
    out = []
    if "yagis" in tam["kullanilan"]:
        d = g.choice(sorted(s["yagis"]))
        mm = g.choice([0, 2, 6, 14, 22])
        if mm != s["yagis"][d]:
            out.append((f"Hava tahmini güncellendi: {gun(d)} {mm} mm.", w, {**s, "yagis": {**s["yagis"], d: mm}}))
    if "arac" in tam["kullanilan"]:
        n = g.choice([x for x in range(10, 81, 10) if x != s["arac"]])
        out.append((f"Yol sayacı yenilendi: şimdi {n} araç.", w, {**s, "arac": n}))
    if "sira" in tam["kullanilan"]:
        n = g.choice([x for x in range(1, 17) if x != s["sira"]])
        out.append((f"Durağa vardım, sıra değişmiş: {n}. sıradayım.", w, {**s, "sira": n}))
    if "recete" in tam["kullanilan"]:
        n = g.choice([x for x in range(0, 8) if x != s["recete"]])
        out.append((f"Eczaneden aradılar: benden önce {n} reçete var.", w, {**s, "recete": n}))
    c = g.choice(range(420, 661, 10))
    if c != s["cikis"]:
        out.append((f"Planım değişti: durakta {de(c)} olacağım.", w, {**s, "cikis": c}))
    kind = g.choice([k for k in ("k", "i") if k in tam["kullanilan"]] or ["u"])
    m = mek(g, kind, g.choice({"u": U, "k": K, "i": I}[kind]))
    out.append((f"Yeni duyuru çıktı: {kural(kind, m)}", {**w, kind: m}, s))
    return out


def guncel_cift(o: Ortam) -> list:
    g = o.g
    hedef = g.choice(["muayene", "ilac", "ilac"])
    s, w = o.olay(hedef), o.dunya()
    if not w:
        return []
    tam = _kos(w, s)
    if not tam:
        return []
    b, ek = bilgi(w, (), hedef)
    q1 = durum(s, w, o.kisi(), s["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + g.choice(SORU[hedef])
    a1 = _cevap(tam, hedef, g)
    degisen = ayni = None
    for _ in range(6):
        for soz, w2, s2 in _degistir(g, w, s, tam):
            if (rel(w2) in AYRIK) != o.sinav:  # yeni duyuru da ayrık birleşime giremez (sınav birleşimi eğitimde yok)
                continue
            r2 = _kos(w2, s2)
            if not r2:
                continue
            if sonuc(r2, hedef) != sonuc(tam, hedef) and not degisen:
                degisen = (soz, r2)
            if sonuc(r2, hedef) == sonuc(tam, hedef) and not ayni:
                ayni = (soz, r2)
        if degisen and ayni:
            break
    if not (degisen and ayni):
        return []
    eski = sonuc(tam, hedef)
    out = []
    for (soz, r2), deg in ((degisen, True), (ayni, False)):
        yeni = sonuc(r2, hedef)
        if deg:
            a2 = (g.choice(["Bu yeni kanıtla sonuç değişiyor.", "Yeni bilgiyle sonuç değişiyor, kararımı güncelliyorum."])
                  + " " + " ".join(r2["iz"]) + f" Önce {eski} demiştim; yeni bilgiye göre bu artık geçerli değil. Sonuç: {yeni}.")
            isaret, yasak = ["sonuç değişiyor", f"Sonuç: {yeni}"], ["sonuç değişmiyor", f"Sonuç: {eski}"]
        else:
            a2 = (g.choice(["Yeni bilgiyi hesaba kattım, sonuç değişmiyor.", "Bunu da kattım; sonuç değişmiyor."])
                  + " " + " ".join(r2["iz"]) + f" Sonuç: {yeni}.")
            isaret, yasak = ["sonuç değişmiyor", f"Sonuç: {yeni}"], ["sonuç değişiyor"]
        out.append(_row(b, [[q1, a1], [soz + " " + g.choice(["Şimdi ne olur?", "Bu bir şey değiştirir mi?", "Hesap yine aynı mı?"]), a2]],
                        "deney-guncel", isaret, yasak, w))
    return out if all(out) else []


# ---------------------------------------------------------------- tanık: iddia ile kanıtı ayır

NE_BEN = {"arac": "yolda kaç araç olduğu", "sira": "durakta kaçıncı sırada olduğum", "recete": "eczanede benden önce kaç reçete olduğu"}
KANIT = {"arac": "yol sayacının bugünkü kaydını okudum", "sira": "durağın sıra fişine baktım",
         "yagis": "hava istasyonunun bugünkü ölçümünü gördüm", "recete": "eczanenin sıra defterine baktım"}
ROLLER = [("şoför", "Şoför"), ("esnaf", "Esnaf"), ("komşu", "Komşum")]


def tanik_cift(o: Ortam) -> list:
    g = o.g
    hedef = "ilac"
    s, w = o.olay(hedef), o.dunya()
    if not w:
        return []
    tam = _kos(w, s)
    if not tam:
        return []
    veriler = [x for x in ("arac", "sira", "recete") if x in tam["kullanilan"]]
    if not veriler:
        return []
    x = g.choice(veriler)
    rng = {"arac": range(10, 81, 10), "sira": range(1, 17), "recete": range(0, 8)}[x]
    for _ in range(30):
        v1, v2, v3 = g.sample(list(rng), 3)
        o1, o2 = _kos(w, {**s, x: v1}), _kos(w, {**s, x: v2})
        if o1 and o2 and sonuc(o1, hedef) != sonuc(o2, hedef):
            break
    else:
        return []
    kisi = o.kisi()
    birim = {"arac": "araç", "sira": ". sıra", "recete": " reçete"}[x]
    yaz = (lambda v: f"{v}{birim}") if x != "arac" else (lambda v: f"{v} araç")
    b, ek = bilgi(w, (), hedef)
    out = []
    roller = g.sample(ROLLER, 3)
    for kanitli, sahte, r, rr in ((v1, v2, o1, o2), (v2, v1, o2, o1)):
        kayitci, duyan, eski = roller if kanitli == v1 else (roller[1], roller[0], roller[2])
        anlat = [(kayitci, kanitli, f"\"{KANIT[x]}: {yaz(kanitli)}\""),
                 (duyan, sahte, f"\"duydum ki {yaz(sahte)}\""),
                 (eski, v3, f"\"dün {yaz(v3)} idi\"")]
        g.shuffle(anlat)
        sd = {**s, x: None}
        q = (durum(sd, w, kisi, s["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "") + " "
             + f"{NE_BEN[x].capitalize()} konusunda üç kişi farklı söylüyor. "
             + " ".join(f"{ad} diyor ki {soz}." for (_, ad), _, soz in anlat) + " " + g.choice(SORU[hedef]))
        a = (f"Üç anlatımı ayırayım: {kayitci[1]} kayda dayanıyor ({yaz(kanitli)}), bu kanıt. "
             f"{duyan[1]} duyduğunu söylüyor ({yaz(sahte)}), bu iddia; {eski[1]} dünkü durumu anlatıyor ({yaz(v3)}), bugün için eski. "
             f"Kayda göre {yaz(kanitli)} alıyorum. " + " ".join(r["iz"]) + f" Sonuç: {sonuc(r, hedef)}.")
        out.append(_row(b, [[q, a]], "deney-tanik", [f"Sonuç: {sonuc(r, hedef)}"], [f"Sonuç: {sonuc(rr, hedef)}"], w))
    return out if all(out) else []


# ---------------------------------------------------------------- tahmin: dünya ilerler, tahmin gerçekle karşılaştırılır

def gerceklesen(w: dict, s_gercek: dict) -> dict:
    """Gerçekleşeni motor hesaplar; tahmin bu işleve HİÇ verilmez (sahibin şartı)"""
    return simulate(w, s_gercek)


def _gunluk_metni(gl: list) -> str:
    return " ".join(f"{gun(d)}{' ' + hm(t) if t is not None else ''}: {x}." for d, t, x in sorted(gl, key=lambda e: (e[0], e[1] or 0)))


def tahmin_cift(o: Ortam) -> list:
    g = o.g
    hedef = g.choice(["muayene", "ilac"])
    s_gercek, w = o.olay(hedef), o.dunya()
    if not w:
        return []
    ger = _kos(w, s_gercek)
    if not ger:
        return []
    # bilinen: tahmin edilen yağış / sayaç / sıra; sürpriz ikizinde bir girdi gerçekte farklı çıkar
    oynak = [x for x in ("yagis", "arac", "sira", "recete") if x in ger["kullanilan"]]
    if not oynak:
        return []
    x = g.choice(oynak)
    surpriz = None
    for _ in range(30):
        if x == "yagis":
            d = g.choice(sorted(d for d, _, t in ger["gunluk"] if "kayık" in t) or [1])
            v = g.choice([0, 1, 3, 6, 14, 20, 26])
            if v == s_gercek["yagis"][d]:
                continue
            s_bilinen = {**s_gercek, "yagis": {**s_gercek["yagis"], d: v}}
            fark = f"tahminde {gun(d)} için {v} mm yağış vardı, gerçekte {s_gercek['yagis'][d]} mm yağdı"
        else:
            rng = {"arac": range(10, 81, 10), "sira": range(1, 17), "recete": range(0, 8)}[x]
            v = g.choice([y for y in rng if y != s_gercek[x]])
            s_bilinen = {**s_gercek, x: v}
            ad = {"arac": "yol sayacı", "sira": "durak sırası", "recete": "eczane sırası"}[x]
            fark = f"tahminde {ad} {v} idi, gerçekte {s_gercek[x]} çıktı"
        tah = _kos(w, s_bilinen)
        if tah and sonuc(tah, hedef) != sonuc(ger, hedef):
            surpriz = (s_bilinen, tah, fark)
            break
    if not surpriz:
        return []
    kisi = o.kisi()
    b, ek = bilgi(w, (), hedef)
    out = []
    for s_bil, tah, fark in (surpriz, (s_gercek, ger, None)):
        q1 = (durum(s_bil, w, kisi, s_gercek["kasaba"], o.merkez) + (f" Ayrıca duyuru: {ek}" if ek else "")
              + " " + g.choice(["Ne tahmin ediyorsun?", "Tahminin nedir?", "Sence nasıl gider?"]) + " " + g.choice(SORU[hedef]))
        a1 = g.choice(["Bilinenlerle tahminim:", "Şu ana kadarki bilgiyle tahminim:"]) + " " + " ".join(tah["iz"]) + f" Tahmin: {sonuc(tah, hedef)}."
        q2 = "Günler geçti, olanlar şöyle: " + _gunluk_metni(ger["gunluk"]) + " " + g.choice(["Tahminin tuttu mu?", "Tahminle karşılaştırır mısın?"])
        t, gr = sonuc(tah, hedef), sonuc(ger, hedef)
        if fark:
            a2 = (f"Tahminim {t} idi, gerçekleşen {gr}; tutmadı. Farkın nedeni: {fark}. Gerçek değerle zincir: "
                  + " ".join(ger["iz"]) + f" Sonuç: {gr}.")
            isaret, yasak = ["tutmadı", f"Sonuç: {gr}"], ["tuttu."]
        else:
            a2 = f"Tahminim {t} idi, gerçekleşen de {gr}; tahminim tuttu. Bilinen girdiler gerçekle aynı çıktı. Sonuç: {gr}."
            isaret, yasak = ["tuttu", f"Sonuç: {gr}"], ["tutmadı"]
        out.append(_row(b, [[q1, a1], [q2, a2]], "deney-tahmin", isaret, yasak, w))
    return out if all(out) else []


URETEN = {"deney-zincir": zincir_cift, "deney-eksik": eksik_cift, "deney-guncel": guncel_cift,
          "deney-tanik": tanik_cift, "deney-tahmin": tahmin_cift}


def deney_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez) her türden n ikiz; ikizin bir eşi süzgece takılırsa ikisi de girmez"""
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney"))
    out = []
    for fn in URETEN.values():
        k = 0
        for _ in range(n * 6):
            c = fn(o)
            if c:
                out += c
                k += 1
                if k >= n:
                    break
    return out


def deney_sinavi(cift: int = 36, seed: int = 7) -> list[dict]:
    """Bağımsız sınav: sınav dünyaları, kişileri, kasabaları ve YALNIZ eğitimde görülmemiş işleyiş birleşimleri"""
    o = Ortam(None, True, random.Random(f"deney-sinavi-{seed}"))
    out, i, deneme, turlar = [], 0, 0, list(URETEN)
    while i < cift and deneme < cift * 80:
        deneme += 1
        kind = turlar[i % len(turlar)]
        c = URETEN[kind](o)
        if not c:
            continue
        for r in c:
            *gecmis, (q, a) = r["turns"]
            out.append({"alan": "akil", "tur": kind, "bilgi": r["bilgi"], "gecmis": gecmis, "soru": q, "altin": a,
                        "beklenen": r["isaret"], "biri": [], "yasak": r["yasakli"], "ajan": "sophia", "bakis": "capa",
                        "cift": f"deney-{i}", "deney": r.get("deney")})
        i += 1
    return out


def cesitlilik(rows: list[dict]) -> dict:
    """Denetim defteri için: tür başına satır, işleyiş birleşimi, sonuç ve soru iskeleti sayısı"""
    from .cesitlilik import skel
    by: dict[str, dict] = {}
    for r in rows:
        k = by.setdefault(r["kind"], {"n": 0, "birlesim": set(), "sonuc": set(), "soru": set()})
        k["n"] += 1
        k["birlesim"].add(r.get("deney"))
        k["sonuc"].add(r["turns"][-1][1].rsplit("Sonuç:", 1)[-1].strip())
        k["soru"].add(skel(r["turns"][0][0]))
    return {k: {"n": v["n"], "birlesim": len(v["birlesim"]), "sonuc": len(v["sonuc"]), "soru_iskeleti": len(v["soru"])}
            for k, v in sorted(by.items())}
