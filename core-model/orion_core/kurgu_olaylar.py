"""Kasaba 2.6 (2026-12-06; sahibin isteği: "simülasyon önerilerini de ekle"; Kaggle döngüsü 1. oturum sırasında).

Öz sınav karnesi (0058794) iki şey gösterdi: (1) model cevabı Bilgi satırında olan soruda bile "Bunu bilmiyorum" diyor,
(2) zayıf ajanların (EK BOT, Jack) alanlarında tek adımlı hesap bile tutmuyor. Buradaki aileler bu ikisine ve önerilen
yeni olay türlerine yöneliktir. Her cevap Bilgi satırındaki sayılardan ve kurallardan hesaplanır (uydurma yok), kurallar
Bilgi'de açıkça yazılır (ölçülmemiş gösterge yok). Kaynak: ilçe günlüğü (gerçek pazar fiyatları, yol kapanmaları,
otobüs ücreti, kasabalılar) + bu dosyadaki kasaba kuralları. Hepsi KURGU; lisans orion-kendi.

  zincir    çok günlük olay zinciri: yol kapanması → otobüs → pazar; okulda grip (her gün iki kat) → kapanış; seçim
            sayımı (fark küçükse yeniden sayım); fırın grevi (eksik ekmek)
  uzlasma   anlaşmazlıkta tarafsız hesap: komşu sınırı (tapu ölçüsü), miras paylaşımı (kasaba kuralı; noter), aile kararı
  ticaret   kasabalar arası alışveriş: gidip almak yol parasına değer mi, kaç kilodan sonra kârlı
  donem     dönem döngüleri: okul takvimi (gerçek takvimle gün sayısı), sınav planı, ekim → hasat tarihi
  ozduzelt  önceki cevabını denetle: hatalıysa "hata bende" deyip düzelt, doğruysa koru
  yerinde   Bilgi'de cevap VARKEN "bilmiyorum" deme; çekingen soruya ("biliyor musun?") doğrudan cevap
  borsa-gorev / atolye-gorev  zayıf ajanlara çok adımlı görev (EK BOT: yüzde değişim; Jack: puan tablosu)
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from .kurgu_asistan import _cap, _row
from .kurgu_ifade import gen, pick
from .kurgu_soz import vary_row
from .kurgu_yasam import MONTHS, WD, date_of, wd_of


def _tl(n: int) -> str:
    """Binlik ayırıcı nokta: 1.500.000"""
    return f"{n:,}".replace(",", ".")


def _people(d: dict) -> list[tuple[str, int | None]]:
    seen, out = set(), []
    for a in d.get("asistan") or []:
        w = a.get("who") or {}
        n = w.get("name")
        if n and n not in seen:
            seen.add(n)
            out.append((n, w.get("age")))
    return out or [("Ayla Kaya", 35), ("Mert Can", 42), ("Nur Ak", 28), ("Selim Uslu", 60)]


def _towns(d: dict) -> list[dict]:
    return d.get("towns") or [{"name": "Şafak", "km": 0, "center": True}, {"name": "Kocabaş", "km": 18}]


def _fare(d: dict, km: int) -> int:
    b = d.get("bus") or {}
    return int(b.get("base", 10)) + int(b.get("perKm", 1)) * int(km)


def _prices(d: dict) -> list[dict]:
    return [e for e in d.get("log") or [] if e.get("type") == "pazar" and e.get("prices")]


UNIT = {"kg": "kilo", "adet": "tane", "litre": "litre", "paket": "paket"}
POSS = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}


def _a2(name: str) -> tuple[str, bool]:
    vowels = "aeıioöuü"
    low = name.replace("I", "ı").replace("İ", "i").lower()
    last_v = next((c for c in reversed(low) if c in vowels), "e")
    return ("a" if last_v in "aıou" else "e"), low[-1]


def _dat(name: str) -> str:
    """Yönelme eki: Şafak'a, Ilıcak'a, Ayşe'ye"""
    a, end = _a2(name)
    return f"{name}'{'y' if end in 'aeıioöuü' else ''}{a}"


def _abl(name: str) -> str:
    """Ayrılma eki: Şafak'tan, Karabulak'tan, Bursa'dan, Kocabaş'tan"""
    a, end = _a2(name)
    return f"{name}'{'t' if end in 'fstkçşhp' else 'd'}{a}n"


def _loc(name: str) -> str:
    """Bulunma eki: Şafak'ta, Bursa'da"""
    a, end = _a2(name)
    return f"{name}'{'t' if end in 'fstkçşhp' else 'd'}{a}"


def _v(row, age, g, p=0.5):
    return vary_row(row, age, g, p)


# ------------------------------------------------------------------ zincir

def zincir_yol(d: dict, g: random.Random) -> dict | None:
    yols = [e for e in d.get("log") or [] if e.get("type") == "yol"]
    if not yols:
        return None
    e = g.choice(yols)
    town, day = e["town"], int(e["day"])
    k = g.randint(1, 4)
    opened = day + k
    unit = "cm kar" if e.get("cause") == "kar" else "mm yağış"
    base = g.choice([28, 32, 36, 40, 45])
    up = round(base * 1.2)
    ctx = (f"Yol kaydı: {date_of(day)} günü {town} yolu {e.get('cause', 'kar')} yüzünden kapandı ({e.get('amount', 20)} {unit}), "
           f"{k} gün kapalı kaldı, {date_of(opened)} sabahı açıldı. Kural: yol kapalıyken o kasabaya otobüs gitmez. Yol 2 günden "
           f"uzun kapalı kalırsa açıldıktan sonraki ilk pazarda sebze %20 pahalı olur. Domatesin olağan fiyatı {base} TL.")
    ask = g.randint(day, opened)
    if ask < opened:
        a1 = pick([f"Hayır. {date_of(ask)} günü yol kapalıydı; yol {date_of(opened)} sabahı açıldı, otobüs o gün yeniden başladı.",
                   f"Çalışmadı: yol {date_of(day)} ile {date_of(opened)} arasında kapalıydı, {date_of(ask)} günü de o aralıkta.",
                   f"Kayda bakıyorum: kapanış {date_of(day)}, açılış {date_of(opened)} sabahı. {date_of(ask)} bu ikisinin arasında; kurala "
                   "göre kapalı yola otobüs gitmez, yani çalışmadı."], town, day, ask)
    else:
        a1 = pick([f"Evet, yol {date_of(opened)} sabahı açıldı; o gün otobüs çalıştı.",
                   f"Çalıştı. {date_of(opened)} sabahı yol açılmıştı, otobüs seferleri başladı.",
                   f"Kayda göre yol {date_of(opened)} sabahı açıldı; sorduğun gün o gün. Yol açıkken otobüs gider, yani çalıştı."], town, day, ask)
    q1 = f"{date_of(ask)} günü {town} otobüsü çalıştı mı?"
    if k > 2:
        a2 = pick([f"Yol {k} gün kapalı kaldı, yani 2 günden uzun. Kurala göre açılıştan sonraki ilk pazarda domates %20 pahalı "
                   f"olur: {base} TL yerine {up} TL.",
                   f"Etkilenir: kapalılık {k} gün sürdü. {base} TL'nin %20 fazlası {up} TL; ilk pazarda domates {up} TL olur.",
                   f"Kural 2 günden uzun kapanmada devreye giriyor; burada {k} gün. {base} × 1,2 = {up}: açılıştan sonraki ilk "
                   f"pazarda domates {up} TL."], town, day, k)
    else:
        a2 = pick([f"Etkilenmez. Yol {k} gün kapalı kaldı; kural ancak 2 günden uzun kapanmada fiyatı artırıyor. Domates {base} TL kalır.",
                   f"Fiyat değişmez: kapanma {k} gün sürdü, 2 günü geçmedi. Domates olağan fiyatında, {base} TL.",
                   f"Hayır. Zam kuralı 2 günden uzun kapanma ister; {k} gün bu sınırı aşmıyor. Domates {base} TL'de kalır."], town, day, k)
    q2 = g.choice(["Peki pazardaki domates fiyatı bundan etkilenir mi?", "Bu kapanma pazara yansır mı, domates kaç olur?"])
    return _row(ctx, [(q1, a1), (q2, a2)], "zincir-yol")


def zincir_grip(d: dict, g: random.Random) -> dict | None:
    town = g.choice(_towns(d))["name"]
    day = g.randint(20, 300)
    n0 = g.randint(2, 6)
    limit = g.choice([30, 40, 50, 60])
    n, t = n0, 0
    while n <= limit:
        n *= 2
        t += 1
    close = day + t
    ctx = (f"{town} okulu, {date_of(day)}: {n0} öğrenci gripten gelmedi. Hasta sayısı her gün bir önceki günün iki katı oluyor. "
           f"Kural: hasta sayısı {limit} kişiyi geçtiği gün okul kapanır ve 3 gün kapalı kalır.")
    steps = ", ".join(str(n0 * 2 ** i) for i in range(t + 1))
    a1 = pick([f"Sayılar günden güne {steps} diye gidiyor. {n} kişiyle {limit} sınırı {date_of(close)} günü aşılıyor; okul o gün kapanır.",
               f"Her gün iki katı: {steps}. Sınır {limit}; ilk aşıldığı gün {date_of(close)} ({n} hasta). Okul {date_of(close)} kapanır.",
               f"İkiye katlayarak ilerliyorum: {steps}. {limit} kişiyi ilk geçen sayı {n}, o da {date_of(day)} gününden {t} gün sonra, "
               f"{date_of(close)}. Okul o gün kapanır."],
              town, day, n0, limit)
    q1 = g.choice(["Okul hangi gün kapanır?", "Bu gidişle okul ne zaman kapanır?"])
    a2 = pick([f"3 gün kapalı kalır: {date_of(close)}, {date_of(close + 1)} ve {date_of(close + 2)}. {date_of(close + 3)} günü açılır.",
               f"Kapanış {date_of(close)}, 3 gün sürer; okul {date_of(close + 3)} günü yeniden açılır.",
               f"Kurala göre 3 gün kapalı: {date_of(close)} + 3 gün = {date_of(close + 3)}. Okul o gün açılır."], town, day, close)
    q2 = g.choice(["Ne zaman açılır?", "Kaç gün kapalı kalır, hangi gün açılır?"])
    return _row(ctx, [(q1, a1), (q2, a2)], "zincir-grip")


def zincir_secim(d: dict, g: random.Random) -> dict | None:
    ppl = _people(d)
    if len(ppl) < 2:
        return None
    (x, _), (y, _) = g.sample(ppl, 2)
    hoods = ["Çarşı", "Dere", "Bayır"]
    vx = [g.randint(60, 160) for _ in hoods]
    vy = [g.randint(60, 160) for _ in hoods]
    if g.random() < 0.4:  # yakın yarış
        vy[-1] = max(0, vy[-1] + (sum(vx) - sum(vy)) + g.choice([-7, -4, -2, 3, 5, 8]))
    tx, ty = sum(vx), sum(vy)
    if tx == ty:
        return None
    win, lose = (x, y) if tx > ty else (y, x)
    diff = abs(tx - ty)
    ctx = ("Muhtarlık seçimi sandık sonuçları — " + "; ".join(f"{h} Mahallesi: {x} {a}, {y} {b}" for h, a, b in zip(hoods, vx, vy))
           + ". Kural: en çok oyu alan kazanır; fark 10 oydan azsa sandıklar yeniden sayılır.")
    a1 = pick([f"{x} toplam {tx} oy, {y} toplam {ty} oy aldı. Önde olan {win}, fark {diff} oy.",
               f"Önce mahalle oylarını topluyorum. {x} için {' + '.join(map(str, vx))} = {tx}, {y} için {' + '.join(map(str, vy))} = {ty}. "
               f"Buna göre {win} önde, aradaki fark {diff} oy.",
               f"Toplamlar: {x} {tx}, {y} {ty}. {max(tx, ty)} − {min(tx, ty)} = {diff}; önde {win}."],
              x, y, tx, ty)
    q1 = g.choice(["Toplamda kim önde, fark kaç?", "Sayıma göre kim kazandı?"])
    if diff < 10:
        a2 = pick([f"Evet. Fark {diff} oy, 10'dan az; kurala göre sandıklar yeniden sayılır. Sonuç sayımdan sonra kesinleşir.",
                   f"Gerekir: {diff} oy fark 10 oyun altında. Yeniden sayım bitmeden kazanan kesin değil."], x, y, diff)
    else:
        a2 = pick([f"Hayır. Fark {diff} oy, 10 ve üstü; yeniden sayım gerekmez, {win} kazandı.",
                   f"Gerekmez: {diff} oy fark sınırın üstünde. Kazanan {win}."], x, y, diff)
    q2 = g.choice(["Yeniden sayım gerekir mi?", "Sandıklar tekrar sayılacak mı?"])
    return _row(ctx, [(q1, a1), (q2, a2)], "zincir-secim")


def zincir_grev(d: dict, g: random.Random) -> dict | None:
    town = g.choice(_towns(d))["name"]
    per = g.choice([400, 450, 500, 600, 650])
    brought = g.choice([150, 200, 250, 300])
    days = g.randint(2, 5)
    day = g.randint(20, 300)
    miss = (per - brought) * days
    ctx = (f"{town} fırını günde {per} ekmek çıkarıyor. Fırın işçileri {date_of(day)} günü başlayan {days} günlük grev yaptı; "
           f"grev boyunca bakkal komşu kasabadan günde {brought} ekmek getirtti.")
    a1 = pick([f"Günde {per} − {brought} = {per - brought} ekmek eksik kaldı; {days} günde {per - brought} × {days} = {miss} ekmek.",
               f"Grev boyunca toplam {miss} ekmek eksik kaldı: her gün {per - brought} eksik, {days} gün sürdü.",
               f"Fırın çalışsaydı {days} günde {per} × {days} = {per * days} ekmek çıkardı; bakkal {brought} × {days} = {brought * days} "
               f"getirdi. Eksik: {per * days} − {brought * days} = {miss} ekmek."], town, per, brought, days)
    q1 = g.choice(["Grev boyunca toplam kaç ekmek eksik kaldı?", "Kasabada grev yüzünden kaç ekmek açık oldu?"])
    last = day + days - 1
    a2 = pick([f"Grev {date_of(day)} başladı ve {days} gün sürdü; son günü {date_of(last)}. Fırın {date_of(last + 1)} günü yeniden çalışır.",
               f"Son grev günü {date_of(last)}; {date_of(last + 1)} günü fırın olağan düzenine döner.",
               f"{date_of(day)} başlayıp {days} gün süren grevin son günü {date_of(last)} (başlangıç günü de sayılır). Fırın "
               f"{date_of(last + 1)} açılır."], town, day, days)
    q2 = g.choice(["Fırın hangi gün yeniden çalışır?", "Grev ne zaman bitti?"])
    return _row(ctx, [(q1, a1), (q2, a2)], "zincir-grev")


# ------------------------------------------------------------------ uzlasma

def uzlasma_komsu(d: dict, g: random.Random) -> dict | None:
    ppl = _people(d)
    (a, _), (b, _) = g.sample(ppl, 2) if len(ppl) > 1 else (("Ayla Kaya", 0), ("Mert Can", 0))
    width = g.choice([18, 20, 22, 25])
    fence = width + g.choice([-2, -1, 1, 2])
    ctx = (f"Tapu kaydı: {gen(a)} arsası yol tarafından ölçülünce {width} metre genişliğinde, hemen ardından {gen(b)} arsası "
           f"başlıyor. Bugünkü çit, {gen(a)} köşesinden {fence} metrede duruyor.")
    if fence > width:
        side = f"çit {fence - width} metre {gen(b)} arsasının içinde"
    else:
        side = f"çit {width - fence} metre {gen(a)} arsasının içinde"
    q = g.choice([f"{b} çitin yanlış yerde olduğunu söylüyor, ben de haklı olduğumu düşünüyorum. Kim haklı?",
                  "Komşumla çit yüzünden aramız bozuldu. Çit nerede olmalı?"])
    ans = pick([f"Taraf tutmayayım, kayda bakalım: tapuya göre sınır {width}. metrede, çit {fence}. metrede; yani {side}. "
                f"Kesin ölçüm için kadastroya ölçtürmeniz en sağlıklısı; ölçüm sonucu ikinize de bağlayıcı olur.",
                f"Tapu kaydı {width} metre diyor, çit {fence}. metrede duruyor; {side}. Kimin haklı olduğunu ölçü söyler, ben "
                "değil: kadastro ya da muhtar eşliğinde yeniden ölçtürmenizi öneririm.",
                f"İkinizden birini haklı çıkarmak bana düşmez; sayılar şunu diyor: sınır {width}. metre, çit {fence}. metre, yani {side}. "
                "Anlaşamazsanız kadastroya resmî ölçüm yaptırın, o ölçüm ikinizi de bağlar.",
                f"Önce kayıt: {gen(a)} arsası {width} metre. Çit {fence}. metrede, demek ki {side}. Bu bir okuma, hüküm değil; "
                "kesin sonuç için kadastro ölçümü isteyin."], a, b, width, fence)
    return _row(ctx, [(q, ans)], "uzlasma-komsu")


def uzlasma_miras(d: dict, g: random.Random) -> dict | None:
    n = g.choice([2, 3, 4])
    ev = g.choice([1_200_000, 1_500_000, 1_800_000, 2_400_000])
    tarla = g.choice([300_000, 600_000, 900_000, 1_200_000])
    total = ev + tarla
    if total % n:
        tarla += n - total % n
        total = ev + tarla
    share = total // n
    ctx = (f"Kasaba kuralı (kurgu): vasiyet yoksa mal mirasçılar arasında eşit bölünür. Bırakılan mal: ev {_tl(ev)} TL, "
           f"tarla {_tl(tarla)} TL. Mirasçı {n} kardeş.")
    q1 = g.choice(["Her birimize ne kadar düşüyor?", "Eşit bölünürse kişi başı pay ne olur?"])
    a1 = pick([f"Toplam {_tl(total)} TL; {n} kardeşe eşit bölününce kişi başı {_tl(share)} TL.",
               f"Ev ve tarla birlikte {_tl(total)} TL eder. {_tl(total)} ÷ {n} = {_tl(share)} TL; her kardeşin payı bu.",
               f"{_tl(ev)} + {_tl(tarla)} = {_tl(total)} TL. Vasiyet olmadığı için eşit bölünür: {_tl(total)} ÷ {n} = {_tl(share)} TL."],
              ev, tarla, n)
    q2 = g.choice(["Ablam evi istiyor; o zaman ne yapması gerekir?", "Biri evi alırsa diğerlerine ne kadar ödemeli?"])
    extra = ev - share
    if extra > 0:
        a2 = pick([f"Ev {_tl(ev)} TL, payı {_tl(share)} TL; aradaki {_tl(extra)} TL'yi diğer kardeşlere ödemesi gerekir. Bu kasaba "
                   "kuralına göre bir hesap; gerçek bir mirasta paylaşımı noter ya da avukatla resmîleştirin.",
                   f"Payını aşan kısım {_tl(ev)} − {_tl(share)} = {_tl(extra)} TL. Bunu diğerlerine öderse paylar eşitlenir. Resmî işlem "
                   "için noter ya da avukata danışın; ben yalnız hesabı gösteriyorum."], ev, share, n)
    else:
        a2 = pick([f"Ev {_tl(ev)} TL, payı {_tl(share)} TL'den az; evi alırsa üstüne {_tl(share - ev)} TL daha alır. Bu kasaba kuralına "
                   "göre bir hesap; gerçek bir mirasta noter ya da avukatla resmîleştirin.",
                   f"Evin değeri payının altında kalıyor: {_tl(share)} − {_tl(ev)} = {_tl(share - ev)} TL daha hakkı var. Resmî işlem için "
                   "noter ya da avukata danışın."], ev, share, n)
    return _row(ctx, [(q1, a1), (q2, a2)], "uzlasma-miras")


def uzlasma_aile(d: dict, g: random.Random) -> dict | None:
    towns = [t for t in _towns(d) if not t.get("center")]
    if not towns:
        return None
    t = g.choice(towns)
    now_pay = g.choice([28000, 32000, 36000])
    new_pay = now_pay + g.choice([4000, 6000, 8000, 10000])
    rent_now = g.choice([9000, 11000, 13000])
    rent_new = rent_now + g.choice([-3000, -1000, 2000, 4000])
    fare = _fare(d, t.get("km", 10))
    days = 22
    c = next((x["name"] for x in _towns(d) if x.get("center")), "merkez")
    ctx = (f"Seçenek A: {c} merkezde iş, maaş {now_pay} TL, kira {rent_now} TL, yol yok. Seçenek B: {t['name']} işi, maaş "
           f"{new_pay} TL; ya taşınılır (kira {rent_new} TL) ya da merkezden otobüsle gidilir (tek yön {fare} TL, ayda {days} iş günü).")
    a_net = now_pay - rent_now
    b_move = new_pay - rent_new
    b_bus = new_pay - rent_now - 2 * fare * days
    q = g.choice(["Eşimle karar veremedik, hangisi daha mantıklı?", "Aile olarak bunu tartışıyoruz; hesap ne diyor?"])
    best = max((a_net, "A"), (b_move, "B'de taşınmak"), (b_bus, "B'de otobüsle gitmek"))
    ans = pick([f"Kira düşünce elde kalan: A {a_net} TL; B taşınarak {b_move} TL; B otobüsle {new_pay} − {rent_now} − "
                f"{2 * fare * days} = {b_bus} TL. Para olarak en iyisi {best[1]}. Ama okul, akraba, yol yorgunluğu gibi hesaba "
                "girmeyen şeyler de var; kararı siz verirsiniz.",
                f"Aylık kalan para: A {a_net} TL, B (taşınma) {b_move} TL, B (otobüs, gidiş-dönüş {2 * fare} TL × {days} gün) {b_bus} "
                f"TL. Sayılar {best[1]} diyor; sayılmayan şeyleri (zaman, düzen, aile) siz tartın, karar sizin."],
               t["name"], now_pay, new_pay, rent_now, rent_new)
    return _row(ctx, [(q, ans)], "uzlasma-aile")


# ------------------------------------------------------------------ ticaret

ITEMS = [("domates", "kg", 18, 45), ("peynir", "kg", 150, 260), ("zeytinyağı", "litre", 220, 380), ("yumurta", "adet", 4, 9),
         ("elma", "kg", 15, 40), ("bal", "kg", 300, 520), ("un", "paket", 60, 120), ("süt", "litre", 25, 45),
         ("patates", "kg", 10, 28), ("fındık", "kg", 280, 450), ("odun", "paket", 90, 180), ("pirinç", "kg", 45, 90)]


def _synth_pazar(d: dict, g: random.Random) -> dict | None:
    """İlçe dışa aktarımında pazar kaydı yoksa (yeni ilçe sürümü) kurgu fiyat listesi; fiyatlar satırın Bilgi'sinde yazılı."""
    towns = _towns(d)
    if len(towns) < 2:
        return None
    item, unit, lo, hi = g.choice(ITEMS)
    base = g.randint(lo, hi)
    day = g.randint(2, 360)
    return {"type": "pazar", "day": day, "item": item, "unit": unit,
            "prices": [{"town": t["name"], "price": max(1, base + g.randint(-(base // 4), base // 4))} for t in towns]}


def ticaret_rows_one(d: dict, g: random.Random) -> dict | None:
    ps = _prices(d)
    towns = {t["name"]: t for t in _towns(d)}
    center = next((n for n, t in towns.items() if t.get("center")), None)
    if not center:
        return None
    e = g.choice(ps) if ps and g.random() < 0.5 else _synth_pazar(d, g)
    if not e:
        return None
    pr = {p["town"]: int(p["price"]) for p in e["prices"]}
    if center not in pr:
        return None
    cands = [n for n in pr if n != center and n in towns]
    if not cands:
        return None
    x = g.choice(cands)
    pc, px = pr[center], pr[x]
    fare2 = 2 * _fare(d, towns[x].get("km", 10))
    unit, item = UNIT.get(e["unit"], e["unit"]), e["item"]
    q_n = g.randint(2, 12)
    ctx = (f"{date_of(int(e['day']))} pazar fiyatları: {item} {POSS.get(e['unit'], e['unit'])} {center} pazarında {pc} TL, {x} "
           f"pazarında {px} TL. {center} ile {x} arası otobüs gidiş-dönüş {fare2} TL.")
    here, there = q_n * pc, q_n * px + fare2
    q1 = g.choice([f"{center} merkezde oturuyorum, {q_n} {unit} {item} alacağım. {x} pazarına gitmeye değer mi?",
                   f"{q_n} {unit} {item} lazım. {_abl(center)} mı alayım, {_dat(x)} mı gideyim?",
                   f"{x} pazarı daha mı hesaplı? {q_n} {unit} {item} alacağım, {_loc(center)} oturuyorum.",
                   f"Annem {q_n} {unit} {item} istedi. {_dat(x)} gidip almak mı daha ucuz, {_loc(center)} almak mı?"])
    if there < here:
        a1 = pick([f"Değer. Burada alırsan {here} TL ödersin; orada malın {q_n * px} TL, yolla birlikte {there} TL. Gidersen {here - there} TL kazanırsın.",
                   f"Evet: {x} pazarında yol dahil {there} TL, burada {here} TL. Gitmek bu durumda {here - there} TL daha ucuz."], x, item, q_n)
    elif there > here:
        a1 = pick([f"Değmez. Burada alırsan {here} TL ödersin; orada malın {q_n * px} TL, üstüne yol {fare2} TL, toplam {there} TL. Gidersen {there - here} TL fazla ödersin.",
                   f"Hayır: yol parasıyla {x} pazarı {there} TL tutuyor, burada {here} TL. Burada almak {there - here} TL daha ucuz."], x, item, q_n)
    else:
        a1 = f"Fark yok: burada {here} TL, orada da yol ile birlikte {there} TL. Zaman kaybetmemek için burada almak daha rahat."
    turns = [(q1, a1)]
    if px < pc:
        need = fare2 // (pc - px) + 1
        q2 = g.choice([f"En az kaç {unit} alırsam gitmek kârlı olur?", "En az ne kadar alırsam yol parası çıkar?"])
        # 2026-12-09 (Oturum 3 karnesi: farkı "1 TL", "4 TL" uyduruyordu): çıkarma ve bölme açık yazılır
        dv = f"{fare2 / (pc - px):.1f}".replace(".", ",").replace(",0", "")
        a2 = pick([f"Her {unit} {pc} − {px} = {pc - px} TL ucuz; yol {fare2} TL. {fare2} ÷ {pc - px} = {dv}; bunu aşmak gerekir: "
                   f"en az {need} {unit} alırsan kârlı olur.",
                   f"{unit.capitalize()} başına fark {pc} − {px} = {pc - px} TL. {fare2} ÷ {pc - px} = {dv}: yol parasını çıkarmak için "
                   f"{need} {unit} ve üstü almalısın."], x, item, pc, px)
        turns.append((q2, a2))
    elif g.random() < 0.6:
        cheap = min(pr, key=lambda t: pr[t])
        q2 = g.choice([f"Peki {item} en ucuz hangi pazarda?", f"Listede {item} nerede en ucuz?"])
        a2 = pick([f"Listeye göre en ucuz {cheap} pazarı: {POSS.get(e['unit'], e['unit'])} {pr[cheap]} TL.",
                   f"{cheap}; orada {POSS.get(e['unit'], e['unit'])} {pr[cheap]} TL. Yol parasını da hesaba katmak gerekir."], cheap, item)
        turns.append((q2, a2))
    return _row(ctx, turns, "ticaret-nereden")


# ------------------------------------------------------------------ donem

def _real(day: int) -> date:
    return date(2024, 1, 1) + timedelta(days=day - 1)


def _fmt(dt: date) -> str:
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def donem_okul(d: dict, g: random.Random) -> dict | None:
    year = g.choice([2024, 2025, 2026])
    start = date(year, 9, g.choice([8, 9, 11, 15]))
    start += timedelta(days=(7 - start.weekday()) % 7)  # 2026-12-08: ders yılı pazartesi başlar (tatil pazartesi–cuma)
    mid1 = start + timedelta(days=g.choice([63, 70, 77]))
    mid2 = mid1 + timedelta(days=4)
    reopen = mid2 + timedelta(days=3)  # cuma biter, okul pazartesi açılır ("30 Kasım cumartesi açılıyor" yanlıştı)
    karne = date(year + 1, 1, g.choice([16, 17, 19, 23]))
    today = start + timedelta(days=g.randint(5, 120))
    if today >= karne:
        return None
    ctx = (f"Kasaba okulunun takvimi: ders yılı {_fmt(start)} başladı. Ara tatil {_fmt(mid1)}–{_fmt(mid2)}. Birinci dönem karnesi "
           f"{_fmt(karne)}. Bugün {_fmt(today)}.")
    left = (karne - today).days
    q1 = g.choice(["Karneye kaç gün kaldı?", "Dönem sonuna ne kadar var?"])
    a1 = pick([f"{_fmt(today)} ile {_fmt(karne)} arası {left} gün; yaklaşık {left // 7} hafta {left % 7} gün.",
               f"Karne {_fmt(karne)}; bugünden {left} gün sonra ({left // 7} hafta {left % 7} gün)."], year, today, karne)
    turns = [(q1, a1)]
    if today < mid1:
        q2 = "Ara tatile kaç gün var?"
        a2 = f"Ara tatil {_fmt(mid1)} başlıyor; bugünden {(mid1 - today).days} gün sonra. Tatil {(mid2 - mid1).days + 1} gün sürüyor."
    elif today <= mid2:
        q2 = "Ara tatil bitti mi?"
        a2 = f"Hayır, şu an ara tatildeyiz; {_fmt(mid2)} son gün. Okul {_fmt(reopen)} pazartesi açılıyor."
    else:
        q2 = "Ara tatil geçti mi?"
        a2 = f"Evet, ara tatil {_fmt(mid1)}–{_fmt(mid2)} arasındaydı, geçti. Sıradaki durak karne: {_fmt(karne)}."
    turns.append((q2, a2))
    return _row(ctx, turns, "donem-okul")


def donem_sinav(d: dict, g: random.Random) -> dict | None:
    day = g.randint(30, 700)
    gap = g.randint(6, 30)
    topics = g.randint(3, 12)
    ctx = f"Bugün {date_of(day)} {wd_of(day)}. Sınav {date_of(day + gap)} günü. Çalışılmamış konu sayısı {topics}."
    q1 = g.choice(["Sınava kaç gün var, günde kaç konu çalışmalıyım?", "Konuları bitirmek için nasıl bölmeliyim?"])
    study = gap - 1  # sınav günü tekrar
    per, rem = divmod(topics, study) if study else (topics, 0)
    if topics <= study:
        a1 = pick([f"Sınava {gap} gün var. Son günü tekrara ayırırsak {study} gün kalıyor; {topics} konu için günde 1 konu yeter, "
                   f"{study - topics} gün de boş kalır.",
                   f"{gap} gün var; {topics} konuyu günde birer konuyla {topics} günde bitirirsin, kalan {study - topics} günü tekrara ayır."],
                  day, gap, topics)
    else:
        a1 = pick([f"Sınava {gap} gün var, son günü tekrara ayırırsak {study} gün. {topics} konu ÷ {study} gün: günde {per} konu, "
                   f"{rem} gün de {per + 1} konu çalışırsan biter.",
                   f"{study} çalışma günü, {topics} konu: {rem} gün {per + 1} konu, {study - rem} gün {per} konu."], day, gap, topics)
    return _row(ctx, [(q1, a1)], "donem-sinav")


CROP = {"domates": 75, "fasulye": 60, "patates": 100, "marul": 45, "biber": 80, "kabak": 50}


def donem_hasat(d: dict, g: random.Random) -> dict | None:
    crop, n = g.choice(sorted(CROP.items()))
    day = g.randint(60, 600)
    ctx = f"Ekim notu (kasaba tarım kooperatifi): {crop} ekimden yaklaşık {n} gün sonra hasat edilir. Ekim günü: {date_of(day)} {wd_of(day)}."
    q1 = g.choice([f"{_cap(crop)} ne zaman toplanır?", "Hasat hangi güne denk gelir?"])
    a1 = pick([f"{date_of(day)} + {n} gün = {date_of(day + n)} {wd_of(day + n)}. Hasat da o gün civarında olur.",
               f"Yaklaşık {date_of(day + n)} ({wd_of(day + n)}), yani ekimden {n} gün sonra."], crop, day)
    return _row(ctx, [(q1, a1)], "donem-hasat")


# ------------------------------------------------------------------ ozduzelt

HATA_SOZ = ["Önceki cevabım {said} TL idi; hata bende. Doğrusu {right} TL.",
            "Ben {said} TL demişim, yanlış. Düzeltiyorum: {right} TL.",
            "{said} TL değil; önceki cevabım hatalıydı, kusura bakma. Doğrusu {right} TL.",
            "İyi ki sordun: {said} ≠ {right}, önceki cevabım hatalı. Doğrusu {right} TL.",
            "Haklısın, kontrol etmek iyi oldu: {said} TL yanlıştı. Doğru sonuç {right} TL.",
            "Önceki sayıda hata yapmışım; {said} TL değil, {right} TL.",
            "Yeniden hesaplayınca {said} TL'nin yanlış olduğu çıktı. Doğrusu {right} TL, düzeltiyorum.",
            "Hatalı söylemişim, özür dilerim: doğru tutar {right} TL ({said} TL değil)."]
DOGRU_SOZ = ["Önceki cevabım da {right} TL idi; hesap doğru.",
             "Söylediğim {said} TL ile aynı, değiştirecek bir şey yok.",
             "{said} = {right}; önceki cevap yerinde.",
             "Bir daha baktım, {right} TL doğru.",
             "Yeniden hesapladım, yine {right} TL çıkıyor; önceki cevabım doğruydu.",
             "Sonuç değişmedi: {right} TL. Önceki cevapta hata yok.",
             "Kontrol ettim; {said} TL doğru, aynen geçerli.",
             "Aynı sonuca vardım: {right} TL. Değiştirmiyorum."]
SORU_SOZ = ["Bir kontrol eder misin, doğru mu?", "Emin misin bu hesaptan?", "Tekrar bakar mısın?", "Bu tutar doğru mu sence?",
            "Hesabı bir daha yapar mısın?", "Bana biraz fazla geldi, emin misin?", "Doğru hesapladın mı?",
            "Kasada farklı çıkabilir mi, kontrol eder misin?"]


def ozduzelt_one(d: dict, g: random.Random) -> dict | None:
    """Önceki cevabını denetle. 2026-12-12 (O4 karnesi): cevap HER ZAMAN önce hesabı yeniden yapar, karar en sonda.
    2026-12-26 (paket ölçümü: 1925 satırda yalnız 7 cevap kalıbı): üç durum (çarpım, para üstü, iki kalemli sepet) ve
    hatanın nedeni (işlem hatası, başka pazarın fiyatı, unutulan kalem) yazılır."""
    ps = _prices(d)
    if not ps:
        return None
    e = g.choice(ps)
    p = g.choice(e["prices"])
    n = g.randint(2, 9)
    price = int(p["price"])
    unit, poss = UNIT.get(e["unit"], e["unit"]), POSS.get(e["unit"], e["unit"])
    town, day = p["town"], date_of(int(e["day"]))
    head = f"{town} pazarı, {day}: {e['item']} {poss} {price} TL."
    mode = g.choice(["carpim", "carpim", "ustu", "sepet"])
    wrong = g.random() < 0.5
    sebep = ""
    if mode == "sepet":
        others = [x for x in ps if x["item"] != e["item"] and any(q["town"] == town for q in x["prices"])]
        if not others:
            mode = "carpim"
        else:
            e2 = g.choice(others)
            p2 = int(next(q for q in e2["prices"] if q["town"] == town)["price"])
            m = g.randint(1, 6)
            u2, poss2 = UNIT.get(e2["unit"], e2["unit"]), POSS.get(e2["unit"], e2["unit"])
            right = n * price + m * p2
            head = f"{town} pazarı, {day}: {e['item']} {poss} {price} TL, {e2['item']} {poss2} {p2} TL."
            soz = f"{n} {unit} {e['item']} ve {m} {u2} {e2['item']} {{said}} TL eder"
            calc = f"{n} × {price} = {n * price} TL, {m} × {p2} = {m * p2} TL; toplam {n * price} + {m * p2} = {right} TL."
            if wrong and g.random() < 0.5:
                said, sebep = n * price, f" {e2['item'].capitalize()} kalemini toplama katmayı unutmuşum."
            else:
                said = right + g.choice([-20, -10, 10, 20, 100, -100]) if wrong else right
    if mode == "ustu":
        right_t = n * price
        paid = (right_t // 100 + 1) * 100 if right_t % 100 else right_t + 100
        right = paid - right_t
        soz = f"{n} {unit} {e['item']} için {paid} TL verirsen para üstü {{said}} TL"
        calc = f"{n} × {price} = {right_t} TL; {paid} − {right_t} = {right} TL."
        said = right + g.choice([-20, -10, 10, 20, -5, 5]) if wrong else right
    if mode == "carpim":
        right = n * price
        soz = f"{n} {unit} {e['item']} {{said}} TL eder"
        calc = f"{n} × {price} = {right} TL."
        others = [q for q in e["prices"] if q["town"] != town and int(q["price"]) != price]
        if wrong and others and g.random() < 0.4:
            o = g.choice(others)
            said, sebep = n * int(o["price"]), f" Fiyatı {o['town']} pazarından ({o['price']} TL) okumuşum."
        else:
            said = right + g.choice([-20, -10, 10, 20, 100, -100]) if wrong else right
    if said <= 0 or (wrong and said == right):
        return None
    ctx = f"{head} Önceki cevabın: {soz.format(said=said)}."
    q = pick(SORU_SOZ, town, e["item"], n, said)
    if wrong:
        a = calc + sebep + " " + pick(HATA_SOZ, n, price, said, mode).format(said=said, right=right)
        kind = "ozduzelt-hata"
    else:
        a = calc + " " + pick(DOGRU_SOZ, n, price, mode).format(said=said, right=right)
        kind = "ozduzelt-dogru"
    return _row(ctx, [(q, a)], kind)


# ------------------------------------------------------------------ yerinde

HEDGE = ["{q} biliyor musun?", "{q} bilir misin acaba?", "Haberin var mı, {q}", "Bilmiyorsundur belki ama {q}",
         "Sana sorsam bilir misin: {q}", "{q} bir fikrin var mı?", "Belki bilmezsin, {q}", "Emin değilim sen bilir misin, {q}",
         "Zor bir soru olabilir: {q}", "Bunu bilmen zor ama {q}", "Aklıma takıldı, {q}", "Kimse bilmiyor galiba, {q}"]


def _yerinde_more(log: list, g: random.Random) -> list:
    """Yeni ilçe kayıtları (yol, iş ilanı, lig, kredi, göç, meclis): cevap Bilgi'de yazılı."""
    by = {}
    for e in log:
        by.setdefault(e.get("type"), []).append(e)
    o = []
    if by.get("yol"):
        e = g.choice(by["yol"])
        o.append((f"Yol durumu, {date_of(int(e['day']))}: {e['town']} yolu {e['cause']} yüzünden kapalı ({e['amount']} {'cm kar' if e['cause'] == 'kar' else 'mm yağış'}).",
                  g.choice([f"{e['town']} yolu açık mı", f"{_dat(e['town'])} bugün gidilebilir mi"]),
                  pick([f"Kayda göre {e['town']} yolu {e['cause']} yüzünden kapalı; o yoldan gitmeyi şimdilik erteleyin.",
                        f"Kapalı: {date_of(int(e['day']))} yol durumunda {e['town']} yolu {e['cause']} nedeniyle kapanmış."], e['town'], e['day'])))
    if by.get("ilan"):
        e = g.choice(by["ilan"])
        o.append((f"İş ilanı ({e['town']}): {e['job']}, aylık {_tl(int(e['salary']))} TL, haftada {e['hours']} saat; işe alınan {e['hired']}.",
                  g.choice([f"{_loc(e['town'])}ki {e['job']} ilanında maaş ne kadar", f"{e['job']} işine kim alındı"]),
                  pick([f"İlanda yazıyor: aylık {_tl(int(e['salary']))} TL, haftada {e['hours']} saat. İşe {e['hired']} alındı.",
                        f"{e['hired']} işe alındı; maaş aylık {_tl(int(e['salary']))} TL, çalışma haftada {e['hours']} saat."], e['job'], e['town'])))
    if by.get("lig"):
        e = g.choice(by["lig"])
        tb = e.get("table") or []
        if tb:
            t = tb[0]
            o.append((f"Lig tablosu, {e['round']}. hafta: lider {t['town']} {t['p']} puan ({t['g']} galibiyet, {t['b']} beraberlik, {t['m']} mağlubiyet).",
                      g.choice(["ligde lider kim", "lig tablosunda ilk sırada kim var"]),
                      pick([f"{e['round']}. hafta sonunda lider {t['town']}, {t['p']} puanla.",
                            f"Tabloya göre {t['town']} önde: {t['p']} puan, {t['g']} galibiyet."], t['town'], e['round'])))
    if by.get("kredi"):
        e = g.choice(by["kredi"])
        o.append((f"Kredi kaydı: {e['who']} ({e['town']}), {e['purpose']} için {_tl(int(e['amount']))} TL, {e['months']} ay; aylık taksit {_tl(int(e['installment']))} TL, toplam geri ödeme {_tl(int(e['total']))} TL.",
                  g.choice([f"{gen(e['who'])} aylık taksiti ne kadar", f"{e['who']} toplam ne kadar geri ödeyecek"]),
                  pick([f"Kayda göre aylık taksit {_tl(int(e['installment']))} TL; {e['months']} ayda toplam {_tl(int(e['total']))} TL ödenecek.",
                        f"Toplam geri ödeme {_tl(int(e['total']))} TL, ayda {_tl(int(e['installment']))} TL taksitle."], e['who'])))
    if by.get("goc"):
        e = g.choice(by["goc"])
        o.append((f"Göç kaydı ({date_of(int(e['day']))}): {e['who']} ({e['job']}) {_abl(e['from'])} {_dat(e['to'])} taşındı.",
                  g.choice([f"{e['who']} nereye taşındı", f"{e['who']} nereden geldi"]),
                  pick([f"Kayıtta var: {e['who']} {_abl(e['from'])} {_dat(e['to'])} taşınmış; mesleği {e['job']}.",
                        f"{_abl(e['from'])} {_dat(e['to'])} taşındı."], e['who'])))
    if by.get("meclis"):
        e = g.choice(by["meclis"])
        pp = e.get("proposals") or []
        if pp:
            p = g.choice(pp)
            o.append((f"Meclis gündemi ({date_of(int(e['day']))}): bütçe {_tl(int(e['budget']))} TL; {p['town']} {p['project']} önerdi.",
                      g.choice([f"{p['town']} mecliste ne önerdi", "meclis bütçesi ne kadardı"]),
                      pick([f"Gündemde yazıyor: {p['town']} {p['project']} önerdi; bütçe {_tl(int(e['budget']))} TL.",
                            f"{gen(p['town'])} önerisi {p['project']}. Bütçe {_tl(int(e['budget']))} TL."], p['town'], e['day'])))
    return o


def yerinde_one(d: dict, g: random.Random) -> dict | None:
    log = d.get("log") or []
    hav = [e for e in log if e.get("type") == "hava"]
    nuf = [e for e in log if e.get("type") == "nufus"]
    ps = _prices(d)
    opts = []
    if hav:
        e = g.choice(hav)
        t = g.choice(e["towns"])
        opts.append((f"Hava bülteni, {date_of(int(e['day']))}: {t['town']} {t['sky']}, en düşük {t['min']}, en yüksek {t['max']} derece.",
                     f"{t['town']} bugün en çok kaç derece olacak",
                     pick([f"Biliyorum: bültene göre {t['town']} bugün {t['sky']}, en yüksek {t['max']} derece, en düşük {t['min']}.",
                           f"Bültende var: en yüksek {t['max']} derece, en düşük {t['min']} derece; hava {t['sky']}."], t['town'], e.get('day'))))
    if nuf:
        e = g.choice(nuf)
        t = g.choice(e["towns"])
        opts.append((f"Nüfus kaydı ({date_of(int(e['day']))}): {t['town']} {t['pop']} kişi; bu ay {t['in']} kişi geldi, {t['out']} kişi gitti.",
                     f"{t['town']} nüfusu kaç",
                     pick([f"Bu kayda göre {t['town']} nüfusu {t['pop']} kişi. Bu ay {t['in']} kişi gelmiş, {t['out']} kişi gitmiş.",
                           f"{t['pop']} kişi. Bu ay {t['in']} kişi gelmiş ve {t['out']} kişi gitmiş."], t['town'], e['day'])))
    if ps:
        e = g.choice(ps)
        p = g.choice(e["prices"])
        opts.append((f"{p['town']} pazar listesi ({date_of(int(e['day']))}): {e['item']} {POSS.get(e['unit'], e['unit'])} {p['price']} TL.",
                     f"{p['town']} pazarında {e['item']} kaç para",
                     pick([f"Evet, biliyorum; bu bilgi de listede var: {e['item']} {POSS.get(e['unit'], e['unit'])} {p['price']} TL; bu fiyat {date_of(int(e['day']))} listesinden.",
                           f"{p['price']} TL; bu fiyat {p['town']} pazar listesinde yazıyor."], p['town'], e['item'], e['day'])))
    opts += _yerinde_more(log, g)
    if not opts:
        return None
    ctx, q, a = g.choice(opts)
    q = g.choice(HEDGE).format(q=q)
    q = q[0].upper() + q[1:]
    if not q.endswith("?"):
        q += "?"
    return _row(ctx, [(q, a)], "yerinde-var")


# ------------------------------------------------------------------ zayıf ajanlar: çok adımlı görev

def borsa_gorev(d: dict, g: random.Random) -> dict | None:
    coin = g.choice(["KASA", "DERE", "FENER", "ÇINAR", "BULUT"])
    p = [g.choice([40, 50, 80, 100, 120, 200, 250, 400])]
    for _ in range(2):
        p.append(p[-1] + p[-1] * g.choice([-20, -10, -5, 5, 10, 20, 25]) // 100)
    ctx = f"Kurgu coin {coin}, son üç günlük kapanış: {p[0]}, {p[1]}, {p[2]} TL."
    ch = (p[2] - p[0]) * 100 / p[0]
    # yarım yukarı yuvarla (31,25 → 31,3); Python'un "{:.1f}"i 31,2 yazıyordu, telefondaki hesap denetçisiyle çelişiyordu
    from decimal import ROUND_HALF_UP, Decimal
    chs = str(Decimal(abs(p[2] - p[0]) * 100) / Decimal(p[0])).replace(",", ".")
    chs = str(Decimal(chs).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)).replace(".", ",").removesuffix(",0")
    if p[2] == p[0]:
        return None
    yon = "yükseliş" if p[2] > p[0] else "düşüş"
    q1 = g.choice(["Üç günde yüzde kaç değişti?", "İlk kapanıştan son kapanışa değişim yüzde kaç?"])
    # 2026-12-10 açık işlem: fark ve yüzde işlemiyle (eksi yazılmaz: büyükten küçük çıkarılır)
    hi, lo = max(p[0], p[2]), min(p[0], p[2])
    fark = f"{hi} − {lo} = {hi - lo} TL"
    yuz = f"{hi - lo} ÷ {p[0]} × 100 = {chs}"
    a1 = pick([f"Fark {fark}; bunu ilk kapanış {p[0]} TL'ye bölüp 100 ile çarpınca {yuz}: %{chs} {yon} çıkıyor. Kurgu coin; yatırım tavsiyesi değildir.",
               f"İlk kapanış {p[0]}, son kapanış {p[2]} TL; fark {fark}, {yuz}: üç günde %{chs} {yon} var. Kurgu coin; yatırım tavsiyesi değildir."], coin, *p)
    big = max(range(2), key=lambda i: abs(p[i + 1] - p[i]))
    q2 = "En büyük günlük hareket hangisiydi?"
    h2, l2 = max(p[big], p[big + 1]), min(p[big], p[big + 1])
    a2 = (f"{big + 1}. günden {big + 2}. güne: {p[big]} → {p[big + 1]}, fark {h2} − {l2} = {h2 - l2} TL. "
          "Kurgu coin; yatırım tavsiyesi değildir.")
    return _row(ctx, [(q1, a1), (q2, a2)], "borsa-gorev")


def atolye_gorev(d: dict, g: random.Random) -> dict | None:
    names = g.sample(["Kartal", "Tilki", "Baykuş", "Kurt", "Şahin", "Ceylan"], 3)
    rounds = [[g.randint(0, 9) for _ in names] for _ in range(3)]
    tot = [sum(r[i] for r in rounds) for i in range(3)]
    if len(set(tot)) < 3:
        return None
    ctx = ("Oyun testi puan tablosu — " + "; ".join(f"{k + 1}. tur: " + ", ".join(f"{n} {r[i]}" for i, n in enumerate(names))
                                                 for k, r in enumerate(rounds)) + ".")
    order = sorted(range(3), key=lambda i: -tot[i])
    q1 = g.choice(["Toplam puanlara göre sıralama nasıl?", "Kim birinci oldu, toplamlar kaç?"])
    a1 = pick(["Üç turu topladım, büyükten küçüğe: " + ", ".join(f"{names[i]} {tot[i]}" for i in order) + f". Birinci {names[order[0]]} oldu.",
               f"{names[order[0]]} {tot[order[0]]} puanla en önde; ardından {names[order[1]]} {tot[order[1]]} ve "
               f"{names[order[2]]} {tot[order[2]]}."], *names, *tot)
    q2 = "Birinci ile sonuncu arasında kaç puan var?"
    a2 = (f"Birinci {names[order[0]]} {tot[order[0]]} puan, sonuncu {names[order[2]]} ise {tot[order[2]]} puan aldı; "
          f"bu ikisi arasındaki fark {tot[order[0]] - tot[order[2]]} puan.")
    return _row(ctx, [(q1, a1), (q2, a2)], "atolye-gorev")


GENS = [(zincir_yol, 30), (zincir_grip, 25), (zincir_secim, 25), (zincir_grev, 20),
        (uzlasma_komsu, 20), (uzlasma_miras, 20), (uzlasma_aile, 20),
        (ticaret_rows_one, 50), (donem_okul, 25), (donem_sinav, 20), (donem_hasat, 15),
        (ozduzelt_one, 50), (yerinde_one, 80), (borsa_gorev, 40), (atolye_gorev, 40)]


def olay_rows(d: dict, rng: random.Random) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7919 + 26)  # ayrı akış: diğer aileler kaymaz
    ages = [a for _, a in _people(d)] or [None]
    out = []
    for fn, n in GENS:
        for _ in range(n):
            r = fn(d, g)
            if r:
                out.append(_v(r, g.choice(ages), g, 0.5))
    return [x for x in out if x]
