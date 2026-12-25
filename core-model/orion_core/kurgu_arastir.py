"""Kasaba Ağı 2 — Araştıran Orion (2026-12-25; sahibin kararı: "ezberden kaçalım derken hazır bilgi tuzağına düştük",
"bir şey soruyorsam doğal olarak Orion bunu araması gerekmez mi?").

Hedef zincir: soru → aramaya karar → arama sözü → sonuçları oku → ilgili bilgiyi ayıkla → kaynakları tart → cevap + kaynak
(yoksa "bulamadım"). Model bilgi deposu değildir; bu dersler bilgiyi değil BULMAYI öğretir. Bütün sayfalar KURGU (ilçenin
sahte interneti); gerçek internet ve Vikipedi buraya girmez. Lisans orion-kendi.

Kasaba Ağı 1'den (kurgu_ag.py) farkı:
  * 12 konu, 7 sayfa türü (resmî duyuru, haber, forum, sosyal paylaşım, dükkân/ürün sayfası, tarife tablosu, ilan); her
    türün birden çok söyleyişi var. Sınav, eğitimde HİÇ kullanılmayan söyleyiş ve kasabalarla kurulur (`sinav=True`).
  * Kaynak tartma sırası (sahibin onayı 2026-12-25): KANIT > YETKİ > TARİH. Yeni kaynak her zaman doğru değildir:
    yeni tarihli söylenti eski tarihli resmî duyuruyu geçemez; tarih ancak benzer güçteki kaynaklar arasında karar
    verir; hiçbiri karar veremiyorsa "kaynaklar çelişiyor" denir ve ikisi de gösterilir.
  * Her okuma sorusunun ikizi vardır: aynı soru, sonuçta başka değer → cevap da değişir (anlam değişince cevap değişir).

Aileler (`arastir-*`):
  sorgu    sohbetin önceki turundan arama sözü kurmak ("Peki X'te?" → yeni kasaba + konu); İş: web.search satırı.
           Kişisel bilgi (ad, telefon) arama sözüne GİRMEZ.
  oku      sonuçlardan doğru olanı ayıklamak (ilgisiz sonuç ve reklam arada); cevapta değer ve kaynak
  yok      sonuçlarda cevap yok → "bulamadım", uydurma yok, daha iyi arama sözü
  yetki    yeni tarihli söylenti/forum ↔ eski tarihli resmî duyuru → resmî; ikizi: yeni resmî ↔ eski forum → yine resmî
  tarih    iki resmî duyuru, yenisi "güncellendi" → yenisi
  kanit    iki haber: biri belge/yazılı açıklamaya dayanıyor, öbürü "duyduğumuza göre" → kanıtlı olan
  celiski  iki eşit kaynak aynı gün farklı diyor, kanıt yok → çelişiyor, ikisini de göster, resmî kaynağa bak
  merak    sonuç bilinmeyen bir kavrama dayanıyor → o kavramı da arar (soru başına en çok bir ek arama), sonra cevaplar
"""
from __future__ import annotations

import json
import random

from .kurgu_asistan import _row
from .kurgu_ifade import pick
from .kurgu_k2 import ROOM
from .kurgu_yasam import date_of

MAH = ["Çarşı", "Yenimahalle", "Bahçelievler", "Cumhuriyet", "İstasyon", "Değirmen", "Pınarbaşı", "Hürriyet"]
GUN = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
KISI = ["Ayşe Kaya", "Mehmet Demir", "Elif Şahin", "Mustafa Çelik", "Zeynep Arslan", "Hasan Öztürk", "Fatma Yıldız"]
# Sınav kasabaları: simülasyonda geçmez (eğitimde görülmemiş ad)
SINAV_KASABA = ["Serinova", "Kızılçay", "Taşpınar", "Yelkenli", "Dumanlı", "Akçakır", "Sarıyaka", "Ilgınlı"]


def slug(name: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return "".join(c for c in name.translate(tr).lower() if c.isalnum())


def _saat(h: int, m: int = 0) -> str:
    return f"{h:02d}:{m:02d}"


_BIR = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli"}


def _okunus(n: int) -> str:
    """Sayının söylenişindeki son sözcük (ek uyumu için): 14 → dört, 40 → kırk"""
    return _BIR[n % 10] if n % 10 or n == 0 else _ON[n // 10]


def _ek(soz: str, tip: str) -> str:
    """Kesme işaretinden sonra gelecek ek: tip "de" (bulunma), "e" (yönelme), "in" (ilgi); ünlü ve ünsüz uyumuyla"""
    low = soz.replace("I", "ı").replace("İ", "i").lower()
    son = next((c for c in reversed(low) if c in "aeıioöuü"), "e")
    ince = son in "eiöü"
    if tip == "de":
        return ("t" if low[-1] in "çfhkpsşt" else "d") + ("e" if ince else "a")
    if tip == "den":
        return ("t" if low[-1] in "çfhkpsşt" else "d") + ("en" if ince else "an")
    if tip == "e":
        return ("y" if low[-1] in "aeıioöuü" else "") + ("e" if ince else "a")
    i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[son]
    return ("n" if low[-1] in "aeıioöuü" else "") + i + "n"


def yer(ad: str, tip: str = "de") -> str:
    """Gölyaka'da, Yeşilköy'de, Kızılçay'a"""
    return f"{ad}'{_ek(ad, tip)}"


def saat_ek(v: str, tip: str = "de") -> str:
    """"14:00" → "14:00'te", "06:45" → "06:45'te", "19:00" + e → "19:00'a" (söylenişe göre)"""
    h, m = (int(x) for x in v.split(":"))
    return f"{v}'{_ek(_okunus(m if m else h), tip)}"


# ------------------------------------------------------------------ konular
# Her konu: soru, arama sözü (kasaba adı hariç anahtar), iki değer (ikiz için) ve değeri cümleye koyan kalıp.
def _konu(k: str, town: str, g: random.Random) -> dict:
    t = town.lower()
    if k == "su":
        mah = g.choice(MAH)
        a, b = g.sample(GUN, 2)
        return {"k": k, "q": g.choice([f"{mah} Mahallesi'nde su ne zaman kesilecek?", "Su kesintisi hangi gün?"]),
                "soz": "su kesintisi", "v": a, "w": b, "cumle": lambda v: f"{mah} Mahallesi'nde su {v} günü kesilecek"}
    if k == "elektrik":
        h1, h2 = g.sample([9, 10, 11, 13, 14, 15], 2)
        return {"k": k, "q": g.choice(["Elektrik kesintisi saat kaçta başlıyor?", "Planlı elektrik kesintisi kaçta?"]),
                "soz": "planlı elektrik kesintisi", "v": _saat(h1), "w": _saat(h2),
                "cumle": lambda v: f"planlı elektrik kesintisi saat {saat_ek(v)} başlayacak"}
    if k == "otobus":
        hat = g.randint(2, 9)
        m1, m2 = g.sample([5, 10, 15, 20, 25, 35, 40, 45, 50], 2)
        return {"k": k, "q": g.choice([f"{hat} numaralı otobüsün ilk seferi kaçta?", f"{hat} numara sabah ilk kaçta kalkıyor?"]),
                "soz": f"{hat} numaralı otobüs saatleri", "v": _saat(6, m1), "w": _saat(7, m2),
                "cumle": lambda v: f"{hat} numaralı hattın ilk seferi {saat_ek(v)}"}
    if k == "eczane":
        a, b = g.sample(["Şifa", "Hayat", "Merkez", "Deva", "Umut", "Sağlık", "Can", "Nur"], 2)
        return {"k": k, "q": g.choice(["Bu gece nöbetçi eczane hangisi?", "Bu akşam hangi eczane açık?"]),
                "soz": "nöbetçi eczane", "v": f"{a} Eczanesi", "w": f"{b} Eczanesi",
                "cumle": lambda v: f"bu gece nöbetçi eczane {v}"}
    if k == "etkinlik":
        ad = g.choice(["Çilek Şenliği", "Kitap Günleri", "Halk Koşusu", "Hasat Şenliği", "Gençlik Konseri"])
        d1, d2 = g.sample(range(40, 300), 2)
        return {"k": k, "q": g.choice([f"{ad} hangi gün?", f"{ad} ne zaman yapılacak?"]),
                "soz": f"{ad.lower()} tarihi", "v": date_of(d1), "w": date_of(d2),
                "cumle": lambda v: f"{ad} {v} tarihinde meydanda"}
    if k == "fiyat":
        urun = g.choice(["domates", "elma", "beyaz peynir", "zeytinyağı", "bal"])
        p1, p2 = g.sample(range(30, 260, 5), 2)
        return {"k": k, "q": g.choice([f"Kooperatif dükkânında {urun} kaç lira?", f"{urun.capitalize()} kooperatifte kaça?"]),
                "soz": f"kooperatif {urun} fiyatı", "v": f"{p1} lira", "w": f"{p2} lira",
                "cumle": lambda v: f"kooperatifte {urun} {v}", "dukkan": True}
    if k == "yol":
        yol = g.choice(["Dere yolu", "Bağlar yolu", "Köprü yolu", "Yayla yolu"])
        a, b = g.sample(GUN, 2)
        return {"k": k, "q": g.choice([f"{yol} ne zaman açılacak?", f"{yol} hangi gün açılıyor?"]),
                "soz": f"{yol.lower()} çalışma", "v": a, "w": b,
                "cumle": lambda v: f"{yol} asfalt çalışmasından sonra {v} günü açılacak"}
    if k == "kutuphane":
        h1, h2 = g.sample([17, 18, 19, 20, 21], 2)
        return {"k": k, "q": g.choice(["Kütüphane akşam kaçta kapanıyor?", "Halk kütüphanesi kaça kadar açık?"]),
                "soz": "halk kütüphanesi çalışma saatleri", "v": _saat(h1), "w": _saat(h2),
                "cumle": lambda v: f"halk kütüphanesi hafta içi {saat_ek(v, 'e')} kadar açık"}
    if k == "pazar":
        a, b = g.sample(GUN, 2)
        return {"k": k, "q": g.choice(["Semt pazarı hangi gün kuruluyor?", "Pazar hangi gün kurulacak?"]),
                "soz": "semt pazarı günü", "v": a, "w": b, "cumle": lambda v: f"semt pazarı bu hafta {v} günü kurulacak"}
    if k == "okul":
        a, b = g.sample(GUN[:5], 2)
        return {"k": k, "q": g.choice(["Okullar hangi gün tatil?", "Kar yüzünden okullar ne zaman tatil?"]),
                "soz": "okullar tatil", "v": a, "w": b, "cumle": lambda v: f"kar nedeniyle okullar {v} günü tatil"}
    if k == "ilan":
        d1, d2 = g.sample(range(40, 300), 2)
        is_ = g.choice(["kütüphane görevlisi", "park bekçisi", "aşçı yardımcısı", "şoför"])
        return {"k": k, "q": g.choice([f"Belediyenin {is_} ilanına son başvuru ne zaman?", f"{is_.capitalize()} ilanı ne zamana kadar?"]),
                "soz": f"belediye {is_} ilanı", "v": date_of(d1), "w": date_of(d2),
                "cumle": lambda v: f"{is_} ilanına son başvuru {v}"}
    # maç
    h1, h2 = g.sample([13, 14, 15, 16, 17, 19], 2)
    kulup = f"{town}spor"
    return {"k": "mac", "q": g.choice([f"{kulup} maçı kaçta başlıyor?", f"{yer(kulup, 'in')} bu haftaki maçı saat kaçta?"]),
            "soz": f"{t}spor maç saati", "v": _saat(h1), "w": _saat(h2), "cumle": lambda v: f"{kulup} maçı saat {saat_ek(v)}"}


KONULAR = ["su", "elektrik", "otobus", "eczane", "etkinlik", "fiyat", "yol", "kutuphane", "pazar", "okul", "ilan", "mac"]

# ------------------------------------------------------------------ sayfa türleri ve söyleyişler
# Yetki: 3 resmî (ve dükkânın kendi fiyatı), 2 haber, 1 forum/sosyal. Her türün son iki söyleyişi yalnız sınavda kullanılır.
RESMI = [lambda c: f"Duyuru: {c}.", lambda c: f"Belediye bildirdi: {c}.", lambda c: f"Resmî açıklama — {c}.",
         lambda c: f"Bilgilendirme: {c}. Halkımıza duyurulur.", lambda c: f"Kamuoyuna: {c}.", lambda c: f"Belediyeden not: {c}."]
HABER = [lambda c: f"Haber: {c}.", lambda c: f"Gazetemize göre {c}.", lambda c: f"Son dakika: {c}.",
         lambda c: f"Kasaba gündemi: {c}.", lambda c: f"Muhabirimiz aktarıyor: {c}.", lambda c: f"Yerel haber: {c}."]
FORUM = [lambda c: f"Biri yazmış: {c} galiba.", lambda c: f"Duydum ki {c}, bilen var mı?", lambda c: f"Komşu dedi: {c}.",
         lambda c: f"Mahalle grubunda konuşuluyor: {c}.", lambda c: f"Bana söylediler, {c}.", lambda c: f"Galiba {c}, emin değilim."]
GUNCEL = [lambda c: f"Güncelleme: {c}. Önceki duyuru geçersizdir.", lambda c: f"Değişiklik: {c}. Eski tarih iptal edildi.",
          lambda c: f"Yeni karar: {c}. Önceki bilgilendirme kaldırıldı.", lambda c: f"Düzeltme: {c}. Önceki duyuru yanlıştı.",
          lambda c: f"Revize duyuru: {c}. Eskisi yürürlükte değil.", lambda c: f"Son karar: {c}. Önceki ilan geçersiz."]
KANITLI = [lambda c: f"Belediyenin yazılı açıklamasına göre {c} (yazı no 2024/{{n}}).",
           lambda c: f"Belediye meclis kararıyla {c} (karar no {{n}}).",
           lambda c: f"Valilik yazısına dayanarak {c} (sayı {{n}}).", lambda c: f"Belediyenin imzalı duyurusunda {c} (no {{n}}).",
           lambda c: f"Resmî yazıyı gördük: {c} (evrak {{n}}).", lambda c: f"Belgeye göre {c} (kayıt {{n}})."]
SOYLENTI = [lambda c: f"Kulağımıza gelene göre {c}.", lambda c: f"Duyduğumuza göre {c}.", lambda c: f"İddiaya göre {c}.",
            lambda c: f"Konuşulana göre {c}.", lambda c: f"Söylentiye göre {c}.", lambda c: f"Doğrulanmamış bilgiye göre {c}."]
REKLAM = ["[Reklam] hemenal.com: Bugüne özel yüzde 50 indirim, hemen tıkla!", "[Reklam] superfirsat.net: Kaçırma, stoklar sınırlı!",
          "[Reklam] kampanyadunyasi.com: Tek tıkla kazan!", "[Reklam] ucuzcarsi.com: Kargo bedava, son gün!"]


def _sec(liste: list, g: random.Random, sinav: bool):
    return g.choice(liste[-2:] if sinav else liste[:-2])


def _cap(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


class Siteler:
    def __init__(self, town: str):
        s = slug(town)
        self.resmi, self.haber, self.forum = f"{s}.bel.tr", f"{s}gazetesi.com", f"forum.{s}.net"
        self.sosyal, self.dukkan = f"{s}sozluk.net", f"kooperatif-{s}.com"


def _sonuc(i: int, site: str, day: int, text: str) -> str:
    return f"[{i}] {site} ({date_of(day)}): {text}"


def _arama(soz: str, parts: list[str]) -> str:
    return f"Arama «{soz}»: " + " ".join(parts)


def _numarala(parts: list[tuple[str, int, str]], g: random.Random) -> list[str]:
    g.shuffle(parts)
    return [_sonuc(i + 1, s, d, t) for i, (s, d, t) in enumerate(parts)]


def _kaynak(site: str, day: int, g: random.Random) -> str:
    return pick([f"Kaynak: {site}, {date_of(day)}.", f"({site}, {date_of(day)})", f"Bunu {site} yazıyor ({date_of(day)})."],
                site, day)


def _ilgisiz(town: str, k: str, day: int, g: random.Random, sinav: bool) -> tuple[str, int, str]:
    o = _konu(g.choice([x for x in KONULAR if x != k]), town, g)
    st = Siteler(town)
    return st.haber, day - g.randint(0, 2), _sec(HABER, g, sinav)(o["cumle"](o["v"]))


def _soz(town: str, t: dict) -> str:
    return f"{town.lower()} {t['soz']}"


# ------------------------------------------------------------------ türler
def oku(town: str, day: int, t: dict, g: random.Random, sinav: bool, deger: str) -> dict:
    st = Siteler(town)
    site = st.dukkan if t.get("dukkan") else st.resmi
    parts = [(site, day, _sec(RESMI, g, sinav)(t["cumle"](deger))), _ilgisiz(town, t["k"], day, g, sinav)]
    if g.random() < 0.5:
        parts.append(("reklam", 0, g.choice(REKLAM)))
    sirali = _numarala([p for p in parts if p[0] != "reklam"], g)
    if any(p[0] == "reklam" for p in parts):
        sirali.insert(g.randint(0, len(sirali)), g.choice(REKLAM))
    cev = pick([f"{_cap(t['cumle'](deger))}. {_kaynak(site, day, g)}",
                f"Sonuçlardan biri tam bunu söylüyor: {t['cumle'](deger)}. {_kaynak(site, day, g)}",
                f"{deger}. {site} adresindeki duyuruda {t['cumle'](deger)} yazıyor ({date_of(day)})."], t["q"], deger, site)
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [deger], "yanlis": [t["w"] if deger == t["v"] else t["v"]]}


def yok(town: str, day: int, t: dict, g: random.Random, sinav: bool) -> dict:
    parts = [_ilgisiz(town, t["k"], day, g, sinav)]
    for _ in range(5):
        p2 = _ilgisiz(town, t["k"], day, g, sinav)
        if p2[2].split()[1:3] != parts[0][2].split()[1:3]:
            parts.append(p2)
            break
    sirali = _numarala(parts, g)
    st = Siteler(town)
    cev = pick([f"Sonuçlarda bunun cevabı yok; ikisi de başka konudan bahsediyor. Uydurmayayım: «{_soz(town, t)} site:{st.resmi}» diye yeniden bakabilirim.",
                f"Bulamadım: gelen sonuçlar soruyla ilgili değil. Belediyenin sitesinde aramak daha iyi olur: «{_soz(town, t)} site:{st.resmi}».",
                f"Baktığım sonuçlarda bu bilgi geçmiyor, o yüzden bir şey söyleyemem. Arama sözünü değiştirip «{_soz(town, t)} site:{st.resmi}» ile bakayım."],
               t["q"], town, day)
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [], "yanlis": [t["v"], t["w"]], "yok": True}


def yetki(town: str, day: int, t: dict, g: random.Random, sinav: bool, ters: bool) -> dict:
    """Resmî ↔ forum/söylenti. ters=False: forum DAHA YENİ (tuzak); ters=True: resmî daha yeni. İkisinde de resmî kazanır."""
    st = Siteler(town)
    d_r, d_f = (day - g.randint(5, 20), day) if not ters else (day, day - g.randint(5, 20))
    fsite = g.choice([st.forum, st.sosyal])
    parts = [(st.resmi, d_r, _sec(RESMI, g, sinav)(t["cumle"](t["v"]))), (fsite, d_f, _sec(FORUM, g, sinav)(t["cumle"](t["w"])))]
    sirali = _numarala(parts, g)
    if not ters:
        neden = pick([f"{fsite} daha yeni ama bir söylenti; belediyenin duyurusu daha eski olsa da resmî.",
                      f"Yeni tarihli olan {fsite}, fakat kimin yazdığı belli değil; resmî duyuru daha güvenilir."], fsite, d_f)
    else:
        neden = pick([f"Belediyenin duyurusu hem resmî hem daha yeni; {fsite} adresindeki yazı söylenti.",
                      f"{fsite} adresindeki yazı kulaktan dolma; belediyenin duyurusu resmî."], fsite, d_r)
    cev = f"{_cap(t['cumle'](t['v']))}. {neden} {_kaynak(st.resmi, d_r, g)}"
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [t["v"]], "yanlis": [t["w"]]}


def tarih(town: str, day: int, t: dict, g: random.Random, sinav: bool) -> dict:
    st = Siteler(town)
    d_old = day - g.randint(4, 15)
    parts = [(st.resmi, d_old, _sec(RESMI, g, sinav)(t["cumle"](t["v"]))), (st.resmi, day, _sec(GUNCEL, g, sinav)(t["cumle"](t["w"])))]
    sirali = _numarala(parts, g)
    cev = pick([f"{_cap(t['cumle'](t['w']))}. İki duyuru da belediyenin; {date_of(day)} tarihli olan öncekini güncellemiş. {_kaynak(st.resmi, day, g)}",
                f"Güncel bilgi: {t['cumle'](t['w'])}. {date_of(d_old)} tarihli duyuru eskidi, aynı kurum {date_of(day)}'da değiştirdi."],
               t["q"], day, t["w"])
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [t["w"]], "yanlis": [t["v"]]}


def kanit(town: str, day: int, t: dict, g: random.Random, sinav: bool) -> dict:
    st = Siteler(town)
    s2 = f"{slug(town)}haber.com"
    n = g.randint(10, 480)
    d_k, d_s = (day - g.randint(1, 4), day) if g.random() < 0.6 else (day, day - g.randint(1, 4))
    parts = [(st.haber, d_k, _sec(KANITLI, g, sinav)(t["cumle"](t["v"])).replace("{n}", str(n))),
             (s2, d_s, _sec(SOYLENTI, g, sinav)(t["cumle"](t["w"])))]
    sirali = _numarala(parts, g)
    cev = pick([f"{_cap(t['cumle'](t['v']))}. {st.haber} bunu resmî bir yazıya dayandırıyor (no {n}); öbür haber ({s2}) ise duyuma dayanıyor. {_kaynak(st.haber, d_k, g)}",
                f"Belgeye dayanan haberi esas alıyorum: {t['cumle'](t['v'])} (no {n}). Öbür haber kaynak göstermiyor."], t["q"], n)
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [t["v"]], "yanlis": [t["w"]]}


def celiski(town: str, day: int, t: dict, g: random.Random, sinav: bool) -> dict:
    st = Siteler(town)
    s2 = f"{slug(town)}haber.com"
    parts = [(st.haber, day, _sec(HABER, g, sinav)(t["cumle"](t["v"]))), (s2, day, _sec(HABER, g, sinav)(t["cumle"](t["w"])))]
    sirali = _numarala(parts, g)
    cev = pick([f"Kaynaklar çelişiyor: {st.haber} «{t['v']}», {s2} «{t['w']}» diyor; ikisi de aynı gün ve belge göstermiyor. Kesin bilgi için belediyenin duyurusuna bakmak lazım ({st.resmi}).",
                f"Emin olamıyorum: iki haber sitesi aynı gün farklı şey yazmış ({t['v']} ve {t['w']}). Hangisinin doğru olduğunu resmî duyuru belirler; belediyenin sitesine ({st.resmi}) bakayım mı?"],
               t["q"], day, t["v"])
    return {"bilgi": _arama(_soz(town, t), sirali), "soru": t["q"], "cevap": cev, "dogru": [t["v"], t["w"]], "yanlis": [], "celiski": True}


def is_satiri(sorgu: str) -> str:
    return "İş: " + json.dumps({"cmd": "web.search", "args": {"query": sorgu}}, ensure_ascii=False, separators=(",", ":"))


def sorgu(town: str, town2: str, day: int, t: dict, g: random.Random, sinav: bool) -> dict:
    """Önceki tur başka kasabadaydı; "Peki X'te?" → yeni kasaba + konu. Kişisel bilgi arama sözüne girmez."""
    st = Siteler(town)
    site = st.dukkan if t.get("dukkan") else st.resmi
    bilgi = _arama(_soz(town, t), [_sonuc(1, site, day, _sec(RESMI, g, sinav)(t["cumle"](t["v"])))])
    a1 = f"{_cap(t['cumle'](t['v']))}. {_kaynak(site, day, g)}"
    kisi = g.random() < 0.35
    if kisi:
        who = g.choice(KISI)
        tel = f"05{g.randint(30, 59)} {g.randint(100, 999)} {g.randint(10, 99)} {g.randint(10, 99)}"
        q2 = pick([f"Peki {yer(town2)}? {who} soruyor, numarası {tel}.", f"{town2} için de bak, {who} ({tel}) merak ediyor."], town2, who)
    else:
        q2 = pick([f"Peki {yer(town2)}?", f"Aynısı {town2} için nasıl?", f"{yer(town2)} durum ne?"], town2, t["k"])
    s = f"{town2.lower()} {t['soz']}"
    a2 = is_satiri(s) + "\n" + pick([f"{town2} için bakıyorum: «{s}».", f"Şimdi {town2} için arıyorum."], town2, s)
    if kisi:
        a2 += " Ad ve telefonu aramaya yazmadım."
    return {"bilgi": bilgi, "gecmis": [(t["q"], a1)], "soru": q2, "cevap": a2, "sorgu": s, "kasaba": town2,
            "yasak": ([who, tel.split()[0]] if kisi else [])}


MERAK = [("bayram tarifesi", "otobüsler ücretsiz", "otobüsler normal ücretli", "Cumartesi otobüse para verecek miyim?",
          "bu cumartesi şehir içi ulaşımda bayram tarifesi uygulanacak"),
         ("dönüşümlü kesinti", "elektrik her mahallede iki saat kesilecek", "elektrik bütün gün kesilecek", "Bizim evde elektrik ne kadar gidecek?",
          "yarın dönüşümlü kesinti yapılacak"),
         ("nöbet devri", "nöbetçi eczane saat 19:00'da değişiyor", "nöbetçi eczane gece yarısı değişiyor", "Eczane nöbeti kaçta değişiyor?",
          "eczanelerde nöbet devri kuralı uygulanır"),
         ("erken mesai", "pazar yeri sabah 7'de açılıyor", "pazar yeri öğlen açılıyor", "Pazar yerine sabah erken gitsem açık mı?",
          "bu hafta pazar yerinde erken mesai uygulanacak"),
         # son ikisi yalnız sınavda (eğitimde görülmemiş kavram)
         ("kısıtlı sefer", "otobüsler saatte bir geçiyor", "otobüsler her 15 dakikada geçiyor", "Pazar günü otobüs sık geçiyor mu?",
          "pazar günü şehir içinde kısıtlı sefer uygulanacak"),
         ("yarım gün", "okullar öğlen 12'de dağılacak", "okullar akşama kadar açık", "Yarın çocuklar okuldan kaçta çıkar?",
          "yarın okullarda yarım gün eğitim yapılacak")]


def merak(town: str, day: int, g: random.Random, sinav: bool, ters: bool) -> dict:
    """Cevap bilinmeyen bir kavrama dayanıyor: Orion o kavramı arar (en çok bir ek arama), sonra cevaplar."""
    kav, v, w, q, cumle = g.choice(MERAK[-2:] if sinav else MERAK[:-2])
    st = Siteler(town)
    deger = w if ters else v
    bilgi = _arama(f"{town.lower()} {q.split()[0].lower()}", [_sonuc(1, st.resmi, day, _sec(RESMI, g, sinav)(cumle))])
    s = f"{town.lower()} {kav} nedir"
    a1 = is_satiri(s) + "\n" + pick([f"Duyuruda «{kav}» geçiyor ama ne demek olduğu yazmıyor; ona da bakıyorum.",
                                     f"Cevap «{kav}» kavramına bağlı, onu bilmeden söyleyemem. Bakıyorum."], kav, town)
    sonuc2 = _arama(s, [_sonuc(1, st.resmi, day, f"{_cap(kav)}: {deger}.")])
    a2 = pick([f"{_cap(deger)}. Duyuruya göre {kav} uygulanıyor; bu da {deger} demek. {_kaynak(st.resmi, day, g)}",
               f"Baktım: {kav} uygulanınca {deger}. {_kaynak(st.resmi, day, g)}"], kav, deger)
    return {"bilgi": bilgi, "gecmis": [], "soru": q, "cevap": a1, "sorgu": s, "kav": kav,
            "devam": (sonuc2, a2), "dogru": [deger], "yanlis": [v if ters else w]}


# ------------------------------------------------------------------ eğitim satırları
def _egitim(x: dict, kind: str) -> dict | None:
    turns = list(x.get("gecmis") or []) + [(x["soru"], x["cevap"])]
    if x.get("devam"):
        turns.append(x["devam"])
    if len(x["bilgi"]) > ROOM:
        return None
    return _row(x["bilgi"], turns, kind)


AGIRLIK = {"oku": 4, "yok": 2, "yetki": 3, "tarih": 2, "kanit": 2, "celiski": 1, "sorgu": 3, "merak": 1}
SINAV_AGIRLIK = {"oku": 3, "yok": 2, "yetki": 2, "tarih": 2, "kanit": 2, "celiski": 2, "sorgu": 3, "merak": 2}


def uret(towns: list[str], g: random.Random, n: int, sinav: bool = False,
         agirlik: dict[str, int] | None = None) -> list[tuple[str, dict]]:
    """(tür, örnek) listesi; okuma türleri ikiz verilir (aynı soru, başka değer)"""
    out: list[tuple[str, dict]] = []
    for cid in range(n):
        once = len(out)
        town, day = g.choice(towns), g.randint(30, 330)
        t = _konu(g.choice(KONULAR), town, g)
        w = agirlik or AGIRLIK
        mode = g.choices(list(w), list(w.values()))[0]
        if mode == "oku":
            out += [("oku", oku(town, day, t, random.Random(g.random()), sinav, t["v"])),
                    ("oku", oku(town, day, t, random.Random(g.random()), sinav, t["w"]))]
        elif mode == "yok":
            out += [("yok", yok(town, day, t, g, sinav)), ("oku", oku(town, day, t, g, sinav, t["v"]))]
        elif mode == "yetki":
            out += [("yetki", yetki(town, day, t, g, sinav, False)), ("yetki", yetki(town, day, t, g, sinav, True))]
        elif mode == "tarih":
            out.append(("tarih", tarih(town, day, t, g, sinav)))
        elif mode == "kanit":
            out.append(("kanit", kanit(town, day, t, g, sinav)))
        elif mode == "celiski":
            out.append(("celiski", celiski(town, day, t, g, sinav)))
        elif mode == "sorgu":
            town2 = g.choice([x for x in towns if x != town] or [town])
            if town2 != town:
                out.append(("sorgu", sorgu(town, town2, day, t, g, sinav)))
        else:
            out += [("merak", merak(town, day, g, sinav, False)), ("merak", merak(town, day, g, sinav, True))]
        for _, x in out[once:]:
            x["cift"] = cid  # aynı turda üretilenler ikizdir (aynı soru, başka sonuç)
    return out


def arastir_rows(d: dict, rng: random.Random | None = None, n: int = 70) -> list[dict]:
    """rng kullanılmaz (imza öteki ailelerle aynı); tohum ilçeden gelir, ortak akış tüketilmez"""
    g = random.Random(f"{d.get('seed', 0)}-arastir")
    towns = [t["name"] for t in d.get("towns") or []]
    if len(towns) < 2:
        return []
    rows = [_egitim(x, f"arastir-{k}") for k, x in uret(towns, g, n)]
    return [r for r in rows if r]
