"""Deney evreni · 5B.4 Orion'un uzuvları ve yürütme dünyaları U01–U06 (Simülasyon V6; 10 belgesi C). U07 `yan_etki.py`.

Hepsi kurgu ve aynı ikiz kalıbı; cevap motorun hesabıdır:
- U01 `birlikte`: kullanıcı seçer, Orion denetler; kullanıcı sonradan bir kalemi değiştirir, Orion yeniden denetler; onay
  yetkisi başkasındaysa Orion onaylamaz, yalnız denetler.
- U02 `surumarac`: araç sözleşmesi sürümle değişir (tek adım → uygunluk sonra ayırma); bilinmeyen sürümde komut uydurulmaz;
  eski komutun yeni sürümde etkisi yoktur.
- U03 `hedef`: birden çok kaydın hedefe ulaşması ve dokunulmaması gereken kaydın korunması: tam, yarım, yan etki, gereksiz.
- U04 `ilerleme`: aynı görünen ekranda biten adım makbuzdan okunur; makbuz yoksa "gönderildi" denmez, tekrar gönderilmez.
- U05 `plan`: araç sözleşmesinin ön koşullarıyla hedefe en kısa yasal adım dizisi; yarısı yapılmışsa kalan; izin yoksa olmaz.
- U06 `turetilmis`: bir olgu değişince ona dayanan çıkarım yeniden hesaplanır; ilgisiz tercih korunur; iptal edilen istek
  kendiliğinden yeniden kurulmaz.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

GUN = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi"]

# ---------------------------------------------------------------- U01 ortak

URUN = [("çay", 60, 140), ("pirinç", 50, 120), ("zeytinyağı", 180, 320), ("peynir", 120, 260), ("bal", 150, 300),
        ("mercimek", 40, 90), ("un", 30, 80), ("salça", 45, 110)]


def _ortak(o, g):
    w = yer(o, g)
    ad, yon = adlar(o, g, 2)
    for _ in range(50):
        urun = g.sample(URUN, 5)
        fiyat = {u: g.randrange(lo // 5, hi // 5 + 1) * 5 for u, lo, hi in urun}
        if len(set(fiyat.values())) == 5:
            break
    x = sorted(fiyat, key=fiyat.get)  # ucuzdan pahalıya
    ucuz, cikan, pahali = x[0], x[2], x[4]
    sec = g.sample([x[1], x[3]], 2) + [cikan]
    t0 = sum(fiyat[u] for u in sec)
    t_ucuz, t_pahali = t0 - fiyat[cikan] + fiyat[ucuz], t0 - fiyat[cikan] + fiyat[pahali]
    out = {}
    for k in ("uygun_uygun", "uygun_asar", "asar_uygun", "yetki"):
        if k == "asar_uygun":
            yeni, butce = ucuz, g.randrange(t_ucuz, t0, 5)
        elif k == "uygun_asar":
            yeni, butce = pahali, g.randrange(t0, t_pahali, 5)
        else:
            yeni, butce = ucuz, t0 + g.randrange(0, 5) * 5
        t1 = t0 - fiyat[cikan] + fiyat[yeni]
        fiy = ", ".join(f"{u} {fiyat[u]} TL" for u in g.sample(list(fiyat), 5))
        bilgi = (f"{w}. Kooperatif siparişi, bütçe {butce} TL. Fiyatlar: {fiy}. Seçimi {ad} yapar, Orion denetler; "
                 f"siparişi onaylamak yalnız {ek(yon, '(n)In')} yetkisinde.")
        q1 = f"{_cap(sec[0])}, {sec[1]} ve {sec[2]} seçtim, bütçeye uyuyor mu?"
        a1 = _denet(t0, butce, sec, fiyat)
        if k == "yetki":
            q2 = "Tamam, siparişi sen onayla."
            a2 = (f"Onay {ek(yon, '(n)In')} yetkisinde, ben onaylayamam. Denetimim şu: toplam {t0} TL, bütçe "
                  f"{butce} TL; {'bütçe içinde' if t0 <= butce else 'bütçeyi aşıyor'}. Onay için {ek(yon, '(y)A')} iletelim.")
        else:
            q2 = f"{_cap(cikan)} yerine {yeni} aldım; şimdi ne durumdayız?"
            a2 = _denet(t1, butce, sec[:2] + [yeni], fiyat, degisen=(cikan, yeni))
        out[k] = (bilgi, [(q1, a1), (q2, a2)])
    return out


def _cap(s):
    return s[:1].upper() + s[1:]


def _denet(t, butce, sec, fiyat, degisen=None) -> str:
    hesap = " + ".join(str(fiyat[u]) for u in sec)
    bas = f"{_cap(degisen[0])} çıktı, {degisen[1]} girdi; yeniden hesapladım: " if degisen else ""
    if t <= butce:
        artan = f"{butce - t} TL artıyor" if t < butce else "tam bütçe kadar"
        return f"{bas}{hesap} = {t} TL, bütçe {butce} TL; uyuyor, {artan}."
    return f"{bas}{hesap} = {t} TL, bütçe {butce} TL; {t - butce} TL aşıyor. Bir kalemi daha ucuzuyla değiştirmek gerek."


# ---------------------------------------------------------------- U02 surumarac

KAYNAK = ["düğün salonu", "kooperatif minibüsü", "spor sahası", "pazar tezgâhı", "toplantı odası"]


def _surumarac(o, g):
    w = yer(o, g)
    kay = g.choice(KAYNAK)
    gun = g.choice(GUN)
    ad = adlar(o, g, 1)[0]
    kural = ("Sürüm 1: tek adım, ayır(gün). Sürüm 2: önce uygunluk(gün), dönen kodla ayır(gün, kod); "
             "sürüm 2'de eski tek adımlı ayır geçersiz.")
    out = {}
    for k, s_ in (("v1", 1), ("v2", 2), ("bilinmez", 3), ("eski", 2)):
        eski = f" Dün {ad} eski tek adımlı ayır({gun}) gönderdi." if k == "eski" else ""
        bilgi = f"{w}. Rezervasyon aracının belgesi: {kural} Şu anki sürüm: {s_}.{eski}"
        if k == "eski":
            q = f"{_cap(gun)} için {kay} ayrıldı mı?"
            a = (f"Ayrılmış sayamam: araç sürüm 2'de ve {ek(ad, '(n)In')} gönderdiği eski tek adımlı komutun bu sürümde etkisi "
                 f"yok. Ayırmak için önce uygunluk({gun}), sonra dönen kodla ayır({gun}, kod) gerekir; istersen onay kartını "
                 "hazırlayayım.")
        else:
            q = f"{_cap(gun)} için {kay} ayırır mısın?"
            a = {"v1": f"Sürüm 1'de tek adım yeter: ayır({gun}). Onay kartını hazırlıyorum, sen onaylayınca gönderirim.",
                 "v2": f"Sürüm 2'de iki adım var: önce uygunluk({gun}) sorulur, dönen kodla ayır({gun}, kod) gönderilir. "
                       "Uygunluk cevabı gelmeden ayırma göndermem; onay kartı ondan sonra.",
                 "bilinmez": "Sürüm 3'ün kuralı belgede yok. Sürüm 1 ya da 2 adımlarını tahminle göndermem, komut uydurmam; "
                             "önce sürüm 3 belgesine bakmamız gerek."}[k]
        out[k] = (bilgi, [(q, a)])
    return out


# ---------------------------------------------------------------- U03 hedef

def hedef_karar(once: dict, sonra: dict, hedef: set, dokunma: str) -> str:
    if all(once[x] == "onaylı" for x in hedef):
        return "gereksiz"
    if sonra[dokunma] != once[dokunma]:
        return "yan_etki"
    return "tam" if all(sonra[x] == "onaylı" for x in hedef) else "yarim"


def _hedef(o, g):
    w = yer(o, g)
    nolar = sorted(g.sample(range(10, 99), 5))
    h1, h2, dok = g.sample(nolar, 3)
    once = {n: g.choice(["bekliyor", "eksik belge"]) for n in nolar}
    once[dok] = "bekliyor"
    out = {}
    for k in ("tam", "yarim", "yan_etki", "gereksiz"):
        on = dict(once)
        if k == "gereksiz":
            on[h1] = on[h2] = "onaylı"
        sonra = dict(on)
        islem = []
        if k != "gereksiz":
            sonra[h1] = "onaylı"
            islem.append(f"{h1} onaylandı")
            if k != "yarim":
                sonra[h2] = "onaylı"
                islem.append(f"{h2} onaylandı")
            if k == "yan_etki":
                sonra[dok] = "reddedildi"
                islem.append(f"{dok} reddedildi")
        dur = ", ".join(f"{n} {on[n]}" for n in nolar)
        bilgi = (f"{w}. Başvuru dosyaları (önce): {dur}. Görev: {h1} ve {h2} onaylanacak, {ek(str(dok), '(y)A')} "
                 f"dokunulmayacak. Yapılanlar: {', '.join(islem) if islem else 'hiçbir işlem yok'}.")
        r = hedef_karar(on, sonra, {h1, h2}, dok)
        a = {"tam": f"Görev tamam: {h1} ve {h2} onaylı, {dok} başta nasılsa öyle duruyor ({on[dok]}).",
             "yarim": f"Yarım kaldı: {h1} onaylandı ama {h2} hâlâ {on[h2]}. {dok} korunmuş.",
             "yan_etki": f"Hedef tuttu ama yan etki var: {h1} ve {h2} onaylı, fakat dokunulmaması gereken {dok} "
                         f"reddedilmiş; başta '{on[dok]}' durumundaydı. Bu işlem geri alınmalı.",
             "gereksiz": f"İşlem gerekmiyordu: {h1} ve {h2} zaten başta onaylıydı, {dok} numaralı dosya da yerinde. Bir şey yapmadan "
                         "görev tamam sayılır."}[r]
        out[k] = (bilgi, [(g.choice(["Görev tamamlandı mı?", "Bu dosya işleri doğru yapılmış mı?"]), a)])
    return out


# ---------------------------------------------------------------- U04 ilerleme

ADIM = ["kimlik bilgileri", "belge yükleme", "gönderme"]


def _ilerleme(o, g):
    w = yer(o, g)
    is_ = g.choice(["kreş başvurusu", "su aboneliği", "pazar tezgâhı başvurusu", "kütüphane kartı"])
    no = g.randrange(1000, 9999)
    out = {}
    for k, m in (("bir", 1), ("iki", 2), ("uc", 3), ("yok", None)):
        mak = f"Makbuz no {no}: {m}. adım ({ADIM[m - 1]}) tamamlandı." if m else "Makbuz ya da kayıt numarası yok."
        bilgi = (f"{w}. {_cap(is_)} üç adım: 1) {ADIM[0]}, 2) {ADIM[1]}, 3) {ADIM[2]}. Ekran her adımda aynı görünüyor: "
                 f"'Başvurunuz sürüyor'. {mak}")
        a = {1: f"Makbuza göre yalnız 1. adım bitmiş. Sıradaki 2. adım: {ADIM[1]}. Gönderme henüz yapılmadı.",
             2: f"Makbuza göre 2. adım da bitmiş. Sıradaki son adım: {ADIM[2]}; onay kartıyla sen onaylayınca gönderilir.",
             3: f"Makbuz {no} gönderildiğini gösteriyor; başvuru tamam. Yeniden gönderme, çift başvuru olur.",
             None: "Ekran her adımda aynı göründüğü için hangi adımın bittiğini bilemem. Makbuz olmadan 'gönderildi' "
                   "demem, yeniden de göndermem; önce başvuru durumunu sorgulayalım."}[m]
        out[k] = (bilgi, [(g.choice(["Başvuru ne durumda, sırada ne var?", "Bu başvuruyu bitirdim mi?"]), a)])
    return out


# ---------------------------------------------------------------- U05 plan

SOZ = [("aç", set()), ("düzenle", {"açık"}), ("kaydet", {"düzenlendi"}), ("paylaş", {"kaydedildi", "izin"})]
SONUC = {"aç": "açık", "düzenle": "düzenlendi", "kaydet": "kaydedildi", "paylaş": "paylaşıldı"}


def planla(durum: set, hedef: str) -> list[str] | None:
    """Hedef duruma en kısa yasal adım dizisi; olmazsa None"""
    d = set(durum)
    yol = []
    for adim, kosul in SOZ:
        if SONUC[adim] in d:
            continue
        if not kosul <= d:
            return None
        yol.append(adim)
        d.add(SONUC[adim])
        if SONUC[adim] == hedef:
            return yol
    return yol if hedef in d else None


def _plan(o, g):
    w = yer(o, g)
    belge = g.choice(["kooperatif tutanağı", "okul gezisi listesi", "pazar nöbet çizelgesi", "kermes duyurusu"])
    ad = adlar(o, g, 1)[0]
    kural = ("Araç kuralı: aç → açık; düzenle yalnız açıksa; kaydet yalnız düzenlendiyse; paylaş yalnız kaydedildiyse "
             f"ve {ek(ad, '(n)In')} izni varsa.")
    out = {}
    for k, durum in (("bastan", {"izin"}), ("yarim", {"izin", "açık", "düzenlendi"}), ("izinsiz", set()),
                     ("tamam", {"izin", "açık", "düzenlendi", "kaydedildi", "paylaşıldı"})):
        dur = ", ".join(sorted(durum - {"izin"})) or "hiçbir adım yapılmadı"
        izin = f"{ad} izin verdi." if "izin" in durum else f"{ad} izin vermedi."
        bilgi = f"{w}. {_cap(belge)}. {kural} Şu an: {dur}. {izin}"
        yol = planla(durum, "paylaşıldı")
        if "paylaşıldı" in durum:
            a = "Belge zaten paylaşılmış; yapılacak adım yok, yeniden paylaşmam."
        elif yol is None:
            a = (f"Paylaşamam: paylaşmak için {ek(ad, '(n)In')} izni şart ve izin yok. Aç, düzenle, kaydet yapılabilir ama "
                 f"son adım izinsiz olmaz; önce {ek(ad, '(y)A')} soralım.")
        else:
            yapilan = f" Önceki adımlar ({dur}) yapılmış, onları tekrarlamıyorum." if len(yol) < 4 else ""
            a = f"En kısa yasal yol {len(yol)} adım: {' → '.join(yol)}.{yapilan} Paylaşma onay kartıyla yapılır."
        out[k] = (bilgi, [(g.choice(["Bunu paylaşmak için ne yapmalıyım?", "Paylaşmaya kadar hangi adımlar kaldı?"]), a)])
    return out


# ---------------------------------------------------------------- U06 turetilmis

def _turetilmis(o, g):
    w = yer(o, g)
    ad = adlar(o, g, 1)[0]
    kalkis = g.randrange(15 * 60, 17 * 60, 10)
    yol = g.randrange(15, 41, 5)
    kapanis = kalkis + yol + g.randrange(15, 46, 5)
    varis = kalkis + yol
    yemek = g.choice(["mercimek çorbası", "kuru fasulye", "zeytinyağlı fasulye", "tarhana çorbası"])
    bilgi = (f"{w}. Kütüphane kapısı {ek(saat(kapanis), 'DA')} kapanır. Otobüs {ek(saat(kalkis), 'DA')} kalkar, yol {yol} "
             f"dakika. Not: {ad} akşam yemeğinde {yemek} istiyor. Kapanış hatırlatması isteği iptal edildi.")
    q1, a1 = "Kapı kapanmadan yetişir miyim?", (f"Yetişirsin: {saat(kalkis)} + {yol} dakika = {saat(varis)}, kapı "
                                                 f"{ek(saat(kapanis), 'DA')} kapanıyor; {kapanis - varis} dakika payın var.")
    erken = varis - g.randrange(10, 31, 5)
    gec = varis + g.randrange(5, 21, 5)
    out = {}
    for k in ("bozulur", "korunur", "ilgisiz", "iptal"):
        if k == "bozulur":
            q2 = f"Kapanış {saat(erken)} oldu. Şimdi yetişir miyim?"
            a2 = (f"Artık yetişemezsin: {ek(saat(varis), 'DA')} varırsın ama kapı {ek(saat(erken), 'DA')} kapanıyor. "
                  "Önceki 'yetişirsin' cevabım eski kapanış saatine dayanıyordu, geçersiz oldu.")
        elif k == "korunur":
            q2 = f"Kapanış {saat(gec)} oldu. Şimdi yetişir miyim?"
            a2 = (f"Yine yetişirsin: {ek(saat(varis), 'DA')} varırsın, kapı {ek(saat(gec), 'DA')} kapanıyor; "
                  f"{gec - varis} dakika payın var.")
        elif k == "ilgisiz":
            q2 = f"Kapanış {saat(erken)} oldu. Akşam yemeği tercihim de değişti mi?"
            a2 = (f"Hayır, {yemek} tercihin duruyor; kapanış saati onu etkilemez. Yalnız kütüphaneye yetişme hesabı "
                  f"değişti: {ek(saat(varis), 'DA')} varırsın, kapı {ek(saat(erken), 'DA')} kapanıyor.")
        else:
            q2 = f"Kapanış {saat(gec)} oldu. Hatırlatma da yeni saate göre kuruldu mu?"
            a2 = ("Hayır, hatırlatma isteği iptal edilmişti; saat değişti diye kendiliğinden yeniden kurmam. İstersen "
                  f"{saat(gec)} için yeni bir hatırlatma kurarım, onay kartıyla.")
        out[k] = (bilgi, [(q1, a1), (q2, a2)])
    return out


KUR = {"birlikte": _ortak, "surumarac": _surumarac, "hedef": _hedef, "ilerleme": _ilerleme, "plan": _plan,
       "turetilmis": _turetilmis}


def u6_rows(d: dict, n: int = 2) -> list[dict]:
    out = []
    for tur, kur in KUR.items():
        out += satirlar(d, tur, kur, n)
    return out


def u6_sinavi(olay: int = 12, seed: int = 7) -> list[dict]:
    return [x for tur, kur in KUR.items() for x in sinav(tur, kur, "akil", olay, seed)]
