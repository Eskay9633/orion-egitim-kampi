"""Ajan ofisleri (2026-12-10; sahibin isteği: "agentlar kendi motorlarıyla bir şeyler yapabilsin").

Her ajanın kasabada bir ofisi var; kasabalılar gerçek iş getirir. Ajan işi KENDİ motoruyla yapar: cevap önce hangi motoru
çalıştırdığını söyler ("Chloe › Para motoru"), sonra motorun hesabını açık yazar. Hesap burada KODLA yapılır (telefondaki
motorların kuralıyla: kontrast WCAG, bütçe = bütçe ÷ tık başı, takvim boşluğu, kritik yol...). İkinci tur işin kasabadaki
sonucudur: iş doğruysa işe yarar; yanlış iş ("kontrol etmeden gönderdim") yoktur, ajan kendi işini doğrulamadan teslim etmez.

Aile "ofis"; tür `ofis-<ajan>` (karne ajanı türden okunur: oz_sinav.alan_of). Kendi tohumu (ilçe tohumu + "ofis").
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .ajan_motor_sinavi import contrast, tr_int
from .kurgu_asistan import _row

PEOPLE = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak", "Deniz", "Yusuf"]
JOBS = {"bakkal": "Bakkal", "pansiyon": "Pansiyoncu", "okul": "Okul müdürü", "firin": "Fırıncı", "kafe": "Kafeci",
        "belediye": "Belediye memuru", "kooperatif": "Kooperatif başkanı"}


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def chloe(g, town):
    days = g.choice([10, 12, 15])
    daily = g.randint(3, 20) * 10
    tot = daily * days
    a = g.randint(1, tot // 30) * 10
    b = g.randint(1, (tot - a) // 20) * 10
    names = g.sample(["kira", "elektrik", "mal alımı", "kargo", "su", "personel"], 3)
    items = dict(zip(names, [a, b, tot - a - b]))
    big = max(items, key=items.get)
    ctx = f"Chloe'nin ofisi, {town}. Bakkalın defteri, ayın ilk {days} günü giderler: " + ", ".join(f"{k} {v} kese" for k, v in items.items()) + "."
    q = "Ay sonunda giderim ne kadar olur, en çok neye harcıyorum?"
    a = (f"Chloe › Para motoru: toplam " + " + ".join(str(v) for v in items.values()) + f" = {tot} kese. {days} günde {tot} kese, "
         f"günde {tot} ÷ {days} = {daily} kese. Aynı hızla 30 günde {daily} × 30 = {daily * 30} kese olur. En büyük kalem {big} "
         f"({items[big]} kese).")
    return ctx, [(q, a), ("Bu hesap ne işe yarar?", f"Ay sonu için {daily * 30} kese ayırırsan sıkışmazsın; {big} kalemini "
                                                     "düşürmek en çok fark yaratır.")]


def luna(g, town):
    fg, bg = (f"#{g.randrange(256 ** 3):06X}" for _ in range(2))
    c = contrast(fg, bg)
    v = float(c.replace(",", "."))
    verdict = "her metin için çok iyi (AAA)" if v >= 7 else "normal metin için yeterli (AA)" if v >= 4.5 else \
        "yalnız büyük başlıkta kullanılır" if v >= 3 else "okunmaz, başka renk seçmeliyiz"
    ctx = f"Luna'nın ofisi, {town}. Pazar afişi: yazı rengi {fg}, zemin {bg}."
    return ctx, [("Afiş okunur mu?", f"Luna › Renk motoru: kontrast oranı {c}. Ölçü: normal metin 4,5, büyük başlık 3, en iyisi 7. "
                                     f"Sonuç: {verdict}.")]


def maya(g, town):
    cpc = g.choice([2, 4, 5, 8])
    clicks = g.randint(2, 40) * 100
    conv = g.choice([1, 2, 5])
    budget = clicks * cpc
    sales = clicks * conv // 100
    ctx = f"Maya'nın ofisi, {town}. Kafeci reklam bütçesi soruyor: {budget} kese, tıklama başı {cpc} kese, her 100 tıklamadan {conv} tanesi alışverişe dönüyor."
    return ctx, [("Bu bütçeyle kaç müşteri gelir?",
                  f"Maya › Bütçe motoru: {budget} ÷ {cpc} = {clicks} tıklama. Alışveriş: {clicks} × {conv} ÷ 100 = {sales}. "
                  "Bu, verdiğin oranların hesabıdır; tahmin değil, ilk haftanın gerçek sayısıyla düzeltiriz.")]


def grace(g, town):
    kw = g.choice(["pansiyon", "kahve", "fırın", "kitap"])
    title = g.choice([kw.capitalize(), f"{town} {kw} | Sıcak ve temiz {kw}, kasabanın merkezinde, hemen yerini ayırt", f"{town} {kw}"])
    n = len(title)
    has = kw in title.lower()
    note = "kısa, arama sonucunda neredeyse hiçbir şey anlatmıyor" if n < 30 else "uzun, sonu kesilir" if n > 60 else "uygun uzunlukta"
    ctx = f"Grace'in ofisi, {town}. Pansiyoncunun sayfa başlığı: «{title}». Anahtar kelime: {kw}."
    return ctx, [("Başlığım iyi mi?", f"Grace › SEO denetimi: başlık {n} karakter, {note} (30–60 arası iyi). Anahtar kelime "
                                      f"«{kw}» başlıkta {'var' if has else 'yok'}. Sıralama ve arama hacmi ölçülmedi.")]


def emma(g, town):
    busy = sorted(g.sample(range(9, 17), 3))
    need = g.choice([1, 2])
    free = None
    for h in range(9, 18 - need + 1):
        if all(x not in busy for x in range(h, h + need)):
            free = h
            break
    if free is None:
        return None
    ctx = f"Emma'nın ofisi, {town}. Doktorun perşembe takvimi: " + ", ".join(f"{h:02d}:00–{h + 1:02d}:00 dolu" for h in busy) + ". Mesai 09:00–17:00."
    return ctx, [(f"{need} saatlik bir muayeneyi en erken kaçta koyarız?",
                  f"Emma › Takvim: dolu saatler {', '.join(f'{h:02d}' for h in busy)}. {need} saat art arda boş olan ilk aralık "
                  f"{free:02d}:00–{free + need:02d}:00. Oraya koyup bir saat önceden hatırlatıyorum.")]


def david(g, town):
    a, b, c, d = (g.randint(1, 5) for _ in range(4))
    tot = max(a + b, a + c) + d
    crit = "duvar" if b >= c else "elektrik"
    ctx = (f"David'in ofisi, {town}. Okul tadilatı: söküm {a} gün; sonra duvar {b} gün ve elektrik {c} gün (ikisi aynı anda "
           f"yapılabilir); ikisi bitince boya {d} gün.")
    return ctx, [("Tadilat en kısa kaç günde biter?",
                  f"David › Plan: söküm {a}. Duvar ile elektrik paralel; uzun olan belirler: en çok({b}, {c}) = {max(b, c)}. "
                  f"Sonra boya {d}. Toplam {a} + {max(b, c)} + {d} = {tot} gün. Gecikirse işi uzatan {crit} olur.")]


def mike(g, town):
    ppl = g.sample(PEOPLE, 2)
    jobs = sorted(g.sample(range(1, 9), 3), reverse=True)
    loads = {ppl[0]: 0, ppl[1]: 0}
    plan = []
    for j in jobs:  # en uzun iş önce, en boş kişiye
        p = min(loads, key=lambda k: (loads[k], k))
        loads[p] += j
        plan.append(f"{j} saatlik iş → {p}")
    end = max(loads.values())
    ctx = f"Mike'ın ofisi, {town}. Kooperatifte üç iş: {jobs[0]}, {jobs[1]} ve {jobs[2]} saat. Çalışan: {ppl[0]} ve {ppl[1]}."
    return ctx, [("İşleri nasıl dağıtalım ki en erken bitsin?",
                  f"Mike › Yönetim motoru: en uzun işten başla, her işi o an en boş kişiye ver. " + "; ".join(plan) +
                  f". {ppl[0]} {loads[ppl[0]]} saat, {ppl[1]} {loads[ppl[1]]} saat çalışır; iş {end} saatte biter.")]


def leo(g, town):
    n = g.randint(5, 40)
    ctx = f"Leo'nun ofisi, {town}. Okul, 1'den N'e kadar sıra numaralarının toplamını hesaplayan kod istiyor. Bu dönem N = {n}."
    return ctx, [("Kodu yazıp çalıştırır mısın?",
                  f"Leo › Kod kutusu: döngüyle 1'den {n}'e topladım ve kutuda çalıştırdım: sonuç {n * (n + 1) // 2}. "
                  f"Sağlaması: {n} × {n + 1} ÷ 2 = {n * (n + 1) // 2}. Nora testleri, Iris kodu inceleyince teslim ediyorum.")]


def nora(g, town):
    cases = [(x, x * 2) for x in g.sample(range(1, 30), 3)]
    bug_at = g.randrange(3)
    got = [(x, y + (1 if i == bug_at else 0)) for i, (x, y) in enumerate(cases)]
    ctx = (f"Nora'nın ofisi, {town}. Fırının 'iki katı' fonksiyonu için çıktılar: " +
           ", ".join(f"{x} → {y}" for x, y in got) + ".")
    x, y = got[bug_at]
    return ctx, [("Testler geçiyor mu?",
                  f"Nora › Test koşucusu: 3 durumdan 2'si geçti. Düşen: {x} için {x * 2} bekleniyordu, {y} çıktı. Fonksiyon "
                  "bu girdide bir fazla veriyor; düzeltilmeden teslim edilmez.")]


def iris(g, town):
    lim = g.randint(10, 50)
    ctx = (f"Iris'in ofisi, {town}. Belediyenin indirim kodu iki sürüm: A) 'yaş > {lim} ise indirim', B) 'yaş >= {lim} ise "
           f"indirim'. Kural: {lim} yaş ve üstü indirim alır.")
    return ctx, [("Hangi sürüm doğru?",
                  f"Iris › İnceleme: kural «{lim} ve üstü» diyor; tam {lim} yaşındaki kişiyi dene. A ({lim} > {lim}) yanlış "
                  f"döner, indirim vermez. B ({lim} >= {lim}) doğru döner. Doğru olan B.")]


def jack(g, town):
    steps = ["kodu indir", "bağımlılıkları kur", "derle", "testleri koş", "paketle"]
    k = g.randrange(1, 5)
    log = [f"{s}: tamam" for s in steps[:k]] + [f"{steps[k]}: HATA"] + [f"{s}: atlandı" for s in steps[k + 1:]]
    ctx = f"Jack'in ofisi, {town}. Belediye sitesinin derleme günlüğü: " + "; ".join(log) + "."
    return ctx, [("Derleme nerede kırıldı?",
                  f"Jack › Depo ve CI okuyucu: ilk HATA «{steps[k]}» adımında. Ondan önceki {k} adım tamam, sonrakiler hiç "
                  f"çalışmadı (atlandı). Önce {steps[k]} adımını düzeltmek gerekir.")]


def zoe(g, town):
    who = g.choice(PEOPLE)
    kind = g.choice(["soru", "para", "bilgi"])
    msg = {"soru": "Yarın pazara gidiyor musun?", "para": "Bana 500 kese gönderir misin, acil!", "bilgi": "Kargon kapıya bırakıldı."}[kind]
    ctx = f"Zoe'nin ofisi, {town}. {who} yazdı: «{msg}»"
    a = {"soru": "Zoe › Mesaj ekibi: bu bir soru, cevap bekliyor. Kısa bir taslak hazırladım, onaylarsan gönderirim.",
         "para": "Zoe › Mesaj ekibi: para istiyor ve acele ettiriyor. Para konusunda kendim cevap vermem; sana bırakıyorum, "
                 "önce kişiyi telefonla aramanı öneririm.",
         "bilgi": "Zoe › Mesaj ekibi: bilgi veren bir mesaj, cevap gerekmiyor. Okundu olarak işaretledim."}[kind]
    return ctx, [("Bu mesajı ne yapalım?", a)]


def vera(g, town):
    stories = [("Köprü ihalesi", g.randint(1, 3)), ("Okul bahçesi açıldı", g.randint(1, 3)), ("Pazar yeri taşınıyor", g.randint(1, 3))]
    ctx = f"Vera'nın ofisi, {town}. Bugünkü haberler ve kaynak sayısı: " + ", ".join(f"{s} ({n} kaynak)" for s, n in stories) + "."
    single = [s for s, n in stories if n == 1]
    lead = max(stories, key=lambda x: (x[1], x[0]))
    a = (f"Vera › Editör masası: manşet en çok kaynağı olan «{lead[0]}» ({lead[1]} kaynak). " +
         (f"Tek kaynaklı: {', '.join(single)}; bunları «doğrulanmadı» notuyla veririm." if single else "Tek kaynaklı haber yok."))
    return ctx, [("Bugünün manşeti ne olsun?", a)]


def lexi(g, town):
    pairs = [("Hoş geldiniz", "Welcome"), ("Kolay gelsin", "Keep up the good work"), ("Geçmiş olsun", "Get well soon"),
             ("Afiyet olsun", "Enjoy your meal")]
    tr, en = g.choice(pairs)
    ctx = f"Lexi'nin ofisi, {town}. Pansiyon turistler için kapıya «{tr}» yazısının İngilizcesini istiyor. Kalıp defterinde: {tr} = {en}."
    return ctx, [("Kapıya ne yazalım?", f"Lexi › Kalıp defteri: «{en}». Birebir çeviri değil, bu durumda söylenen kalıp bu.")]


def ekbot(g, town):
    p0 = g.randint(20, 200) * 10
    pct = g.choice([-10, -5, 5, 10, 20])
    p1 = p0 + p0 * pct // 100
    ctx = f"EkBot'un ofisi, {town}. Kasaba borsasında un kooperatifi payı dün {p0} kese, bugün {p1} kese."
    return ctx, [("Ne kadar değişti?", f"EkBot › Borsa motoru: fark {p1} − {p0} = {p1 - p0} kese; {p1 - p0} ÷ {p0} × 100 = %{pct}. "
                                       "Bu geçmişin ölçüsü, yarının tahmini değil; yatırım tavsiyesi vermem.")]


def sophia(g, town):
    a, b = g.randint(1, 28), g.randint(1, 28)
    if a == b:
        return None
    new, old = max(a, b), min(a, b)
    ctx = (f"Sophia'nın ofisi, {town}. Kütüphaneci iki kaynak buldu: belediye sitesi ({new} Mart): 'kütüphane cumartesi 10:00'da "
           f"açılır'; bir blog ({old} Mart): 'cumartesi kapalı'.")
    return ctx, [("Kütüphane cumartesi açık mı?", f"Sophia › Araştırma: iki kaynak çelişiyor. Belediye resmî ve daha yeni ({new} Mart): "
                                                  f"cumartesi 10:00'da açılır. Blog {old} Mart tarihli, eski kalmış.")]


AGENTS = {"chloe": chloe, "luna": luna, "maya": maya, "grace": grace, "emma": emma, "david": david, "mike": mike, "leo": leo,
          "nora": nora, "iris": iris, "jack": jack, "zoe": zoe, "vera": vera, "lexi": lexi, "ekbot": ekbot, "sophia": sophia}


def ofis_rows(d: dict, rng: random.Random | None = None, n: int = 64) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-ofis")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    names = sorted(AGENTS)
    for i in range(n):
        ag = names[i % len(names)]
        got = AGENTS[ag](g, g.choice(towns))
        if not got:
            continue
        r = _row(got[0], got[1], f"ofis-{ag}")
        if r:
            out.append(r)
    return out
