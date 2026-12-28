"""Problem çözme aileleri (2026-12-11; sahibin isteği: "problem çözme ailelerine başla ... her agent kendi motoruyla
cevaplasın ve onların ilgi alanına göre soru yöneltmek lazım ... bir de ortak problem de olmalı çünkü birlikte çalışma
yeteneği kazansınlar").

Her ajan, KENDİ alanındaki bir problemi KENDİ motoruyla çözer. Cevap önce motoru söyler ("Maya › Bütçe motoru"),
sonra adımları açık yazar (açık işlem ilkesi: telefondaki HesapDenetci sınayabilsin). Beş tür, ajan başına:

  problem-<ajan>-plan      bağımlı adımlar: sırayı kur, paralel olanı bul, toplam süre = ilk + en çok(paralel) + son
  problem-<ajan>-eksik     hesap için gereken bir bilgi yok: uydurmaz, eksik olanı sorar
  problem-<ajan>-tamamla   aynı konuşma, kullanıcı eksiği verince hesap (iki tur)
  problem-<ajan>-karar     kısıtlı seçim: bütçeyi aşanı ele, kalanların en iyisini seç, artanı yaz
  problem-<ajan>-hata      verilmiş çözümde hatalı adımı bul, doğrusunu ve sonraki adımları düzelt
  problem-<ajan>-sonuc     Bilgi'de ajanın motor sonucu ("Sonuç: ..." köprü satırı); sonucu kullanıcının hedefiyle tart

Ortak problemler (birlikte çalışma): ortak-<a>-<b>[-<c>]. İlk ajanın motor sonucu Bilgi'de köprü satırıyla gelir;
ikinci ajan o sayıyı DEĞİŞTİRMEDEN alır ve kendi motoruyla işi bitirir; cevap kimin neyi yaptığını söyler.

Kendi tohumu (ilçe tohumu + "problem"); ortak akışı tüketmez. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from . import kopru
from .ajan_motor_sinavi import contrast, tr_int
from .kurgu_asistan import _row

AGENTS = ("chloe", "luna", "maya", "grace", "emma", "david", "mike", "leo", "nora", "iris", "jack", "zoe", "vera", "lexi",
          "ekbot", "sophia")
MOTOR = {"chloe": "Chloe › Para motoru", "luna": "Luna › Tasarım masası", "maya": "Maya › Bütçe motoru",
         "grace": "Grace › SEO denetimi", "emma": "Emma › Takvim", "david": "David › Plan", "mike": "Mike › Yönetim motoru",
         "leo": "Leo › Kod kutusu", "nora": "Nora › Test koşucusu", "iris": "Iris › İnceleme", "jack": "Jack › Depo ve CI okuyucu",
         "zoe": "Zoe › Mesaj ekibi", "vera": "Vera › Editör masası", "lexi": "Lexi › Kalıp defteri", "ekbot": "EK BOT › Borsa motoru",
         "sophia": "Sophia › Araştırma"}
_GEN = {"Jack": "Jack'in", "Grace": "Grace'in", "Mike": "Mike'ın", "EK BOT": "EK BOT'un", "Chloe": "Chloe'nin",
        "Luna": "Luna'nın", "Maya": "Maya'nın", "Emma": "Emma'nın", "David": "David'in", "Leo": "Leo'nun", "Nora": "Nora'nın",
        "Iris": "Iris'in", "Zoe": "Zoe'nin", "Vera": "Vera'nın", "Lexi": "Lexi'nin", "Sophia": "Sophia'nın"}


def gen_ad(a: str) -> str:
    return _GEN[kopru.ad(a)]


# ------------------------------------------------------------------ alan bilgisi (ajanın ilgi alanı)
# plan: (iş, [ilk, paralel1, paralel2, son], birim)
PLAN = {
    "chloe": ("ay sonu kapanışı", ["faturaları topla", "satışları say", "stok say", "kâr hesabını çıkar"], "saat"),
    "luna": ("pazar afişi", ["metni yaz", "renkleri seç", "çizimi yap", "afişi bas"], "saat"),
    "maya": ("reklam kampanyası", ["hedef kitleyi seç", "görseli hazırla", "metni yaz", "yayına al"], "gün"),
    "grace": ("site denetimi", ["sayfaları tara", "başlıkları düzelt", "kırık bağları onar", "raporu yaz"], "saat"),
    "emma": ("düğün hazırlığı", ["tarihi kesinleştir", "salonu ayırt", "davetiyeleri bastır", "davetiyeleri dağıt"], "gün"),
    "david": ("okul tadilatı", ["söküm", "duvar", "elektrik", "boya"], "gün"),
    "mike": ("kooperatif hasadı", ["ekibi kur", "tarlayı biç", "çuvalları hazırla", "ürünü depoya taşı"], "gün"),
    "leo": ("yeni özellik", ["işi tarif et", "kodu yaz", "örnek girdileri hazırla", "kutuda çalıştır"], "saat"),
    "nora": ("sürüm sınaması", ["test listesini çıkar", "birim testleri koş", "elle deneme yap", "raporu yaz"], "saat"),
    "iris": ("kod incelemesi", ["değişikliği oku", "kuralı kontrol et", "testleri kontrol et", "kararı yaz"], "saat"),
    "jack": ("derleme onarımı", ["günlüğü oku", "bağımlılığı güncelle", "testi düzelt", "yeniden derle"], "saat"),
    "zoe": ("toplu davet", ["listeyi çıkar", "metni yaz", "saati takvimden doğrula", "onaya sun"], "saat"),
    "vera": ("sabah sayısı", ["haberleri topla", "kaynakları say", "fotoğrafları seç", "sayıyı yayına hazırla"], "saat"),
    "lexi": ("broşür çevirisi", ["metni oku", "terimleri çıkar", "kalıpları bul", "son okumayı yap"], "saat"),
    "ekbot": ("haftalık borsa notu", ["fiyatları topla", "değişimi hesapla", "hacmi oku", "notu yaz"], "saat"),
    "sophia": ("kütüphane araştırması", ["soruyu netleştir", "resmî kaynağı bul", "ikinci kaynağı bul", "kaynakları karşılaştır"], "saat"),
}

# eksik: (bilinen olgu {a}, soru, eksik olan, kullanıcının verişi {b}, sonuç adı, birim, işlem "×" | "÷")
EKSIK = {
    "chloe": ("Bakkalda elmanın kilosu {a} kese.", "Elmaya kaç kese vereceğim?", "kaç kilo alacağın", "{b} kilo alacağım.",
              "tutar", "kese", "×"),
    "luna": ("Afiş için bir sayfaya {a} çizim sığıyor.", "Kaç sayfa basmamız gerekir?", "toplam kaç çizim olacağı",
             "Toplam {b} çizim olacak.", "sayfa", "sayfa", "÷"),
    "maya": ("Reklamda tıklama başı {a} kese ödüyoruz.", "Bu kampanya bize kaça mal olur?", "kaç tıklama hedeflediğin",
             "{b} tıklama hedefliyorum.", "maliyet", "kese", "×"),
    "grace": ("Bir sayfanın başlığını düzeltmek {a} dakika sürüyor.", "Hepsini düzeltmek ne kadar sürer?",
              "kaç sayfanın başlığı bozuk olduğu", "{b} sayfanın başlığı bozuk.", "süre", "dakika", "×"),
    "emma": ("Arşivde günde {a} dosya işleniyor.", "Arşiv işi kaç gün sürer?", "toplam dosya sayısı", "Toplam {b} dosya var.",
             "süre", "gün", "÷"),
    "david": ("Duvarın bir metresini örmek {a} tuğla istiyor.", "Kaç tuğla almalıyız?", "duvarın kaç metre olduğu",
              "Duvar {b} metre.", "tuğla", "tuğla", "×"),
    "mike": ("Hasatta bir kişi günde {a} çuval dolduruyor.", "İş kaç günde biter?", "toplam kaç çuval doldurulacağı ve kaç kişi çalışacağı",
             "Bir kişi çalışacak, toplam {b} çuval.", "süre", "gün", "÷x"),
    "leo": ("Kod bir girdiyi {a} milisaniyede işliyor.", "Hepsi ne kadar sürer?", "kaç girdi olduğu", "{b} girdi var.",
            "süre", "milisaniye", "×"),
    "nora": ("Bir testin koşması {a} saniye sürüyor.", "Bütün testler ne kadar sürer?", "kaç test olduğu", "{b} test var.",
             "süre", "saniye", "×"),
    "iris": ("Bir dosyayı incelemek {a} dakika sürüyor.", "İnceleme ne zaman biter?", "kaç dosyanın değiştiği",
             "{b} dosya değişti.", "süre", "dakika", "×"),
    "jack": ("Derlemenin her adımı {a} saniye sürüyor.", "Derleme kaç saniye sürer?", "kaç adım olduğu", "{b} adım var.",
             "süre", "saniye", "×"),
    "zoe": ("Bir davet mesajı {a} kişiye gidiyor.", "Kaç mesaj göndermem gerekir?", "toplam kaç kişi davet edileceği",
            "{b} kişi davetli.", "mesaj", "mesaj", "÷"),
    "vera": ("Bir sayfaya {a} haber sığıyor.", "Sayı kaç sayfa olur?", "kaç haber gireceği", "{b} haber girecek.",
             "sayfa", "sayfa", "÷"),
    "lexi": ("Bir sayfada ortalama {a} kelime var.", "Broşürde kaç kelime çevireceğim?", "broşürün kaç sayfa olduğu",
             "Broşür {b} sayfa.", "kelime", "kelime", "×"),
    "ekbot": ("Un kooperatifinin payı bugün {a} kese.", "Elimdeki paylar kaç kese eder?", "kaç payın olduğu",
              "{b} payım var.", "değer", "kese", "×"),
    "sophia": ("Bir kaynağı okumak {a} dakika sürüyor.", "Araştırma kaç dakika sürer?", "kaç kaynağa bakacağımız",
               "{b} kaynağa bakacağız.", "süre", "dakika", "×"),
}

# karar: (durum, [3 seçenek], maliyet adı, kazanç adı, maliyet birimi, kazanç birimi, sınır adı)
KARAR = {
    "chloe": ("un tedarikçisi", ["Değirmen", "Toptancı", "Kooperatif"], "fiyat", "çuval", "kese", "çuval", "bütçe"),
    "luna": ("afiş boyutu", ["küçük", "orta", "büyük"], "baskı ücreti", "görünürlük puanı", "kese", "puan", "bütçe"),
    "maya": ("reklam kanalı", ["kasaba radyosu", "pazar panosu", "Kasaba Ağı"], "ücret", "tahmini tıklama", "kese", "tıklama", "bütçe"),
    "grace": ("düzeltilecek sayfa", ["ana sayfa", "menü sayfası", "iletişim sayfası"], "iş süresi", "ziyaret payı", "dakika", "puan",
              "zaman"),
    "emma": ("toplantı yeri", ["kafe", "kütüphane", "park"], "yol süresi", "uygunluk puanı", "dakika", "puan", "süre sınırı"),
    "david": ("çatı malzemesi", ["kiremit", "sac", "membran"], "maliyet", "dayanım yılı", "kese", "yıl", "bütçe"),
    "mike": ("bu haftanın işi", ["ambar onarımı", "sulama hattı", "yol temizliği"], "iş gücü", "fayda puanı", "saat", "puan",
             "iş gücü"),
    "leo": ("kod çözümü", ["döngü", "formül", "tablo"], "yazma süresi", "hız puanı", "dakika", "puan", "zaman"),
    "nora": ("koşulacak test grubu", ["hızlı testler", "uçtan uca testler", "elle deneme"], "süre", "yakalanan hata", "dakika",
             "hata", "zaman"),
    "iris": ("inceleme sırası", ["ödeme kodu", "menü kodu", "renk ayarları"], "inceleme süresi", "risk puanı", "dakika", "puan",
             "zaman"),
    "jack": ("onarım yolu", ["önbelleği temizle", "bağımlılığı sabitle", "betiği yeniden yaz"], "süre", "kalıcılık puanı",
             "dakika", "puan", "zaman"),
    "zoe": ("duyuru yolu", ["tek tek mesaj", "grup mesajı", "sesli mesaj"], "süre", "ulaşılan kişi", "dakika", "kişi", "zaman"),
    "vera": ("manşet adayı", ["köprü ihalesi", "okul bahçesi", "pazar yeri"], "sayfa yeri", "kaynak sayısı", "sütun", "kaynak",
             "yer"),
    "lexi": ("çeviri işi", ["menü", "tabela", "broşür"], "süre", "okuyucu sayısı", "dakika", "kişi", "zaman"),
    "ekbot": ("işlem yeri", ["kasaba borsası", "kooperatif gişesi", "pazar sarrafı"], "ücret", "işlem limiti", "kese", "pay",
              "ücret sınırı"),
    "sophia": ("kaynak", ["belediye arşivi", "kütüphane", "gazete arşivi"], "erişim süresi", "güven puanı", "dakika", "puan", "zaman"),
}

# hata: (konu, birim, a etiketi, b etiketi, c etiketi, d etiketi)
HATA = {
    "chloe": ("bakkal faturası", "kese", "kilo", "kilo fiyatı", "poşet", "indirim"),
    "luna": ("baskı faturası", "kese", "afiş", "afiş başı ücret", "tasarım ücreti", "indirim"),
    "maya": ("reklam bütçesi", "kese", "gün", "günlük bütçe", "görsel ücreti", "kupon"),
    "grace": ("denetim süresi", "dakika", "sayfa", "sayfa başı dakika", "rapor süresi", "otomatik tarama kazancı"),
    "emma": ("haftalık plan", "dakika", "gün", "günlük yürüyüş dakikası", "hafta sonu fazlası", "dinlenme günü"),
    "david": ("malzeme listesi", "kese", "metre", "metre başı fiyat", "nakliye", "iskonto"),
    "mike": ("vardiya çizelgesi", "saat", "kişi", "kişi başı saat", "nöbet", "izin"),
    "leo": ("çalışma süresi", "milisaniye", "girdi", "girdi başı süre", "açılış", "önbellek kazancı"),
    "nora": ("test süresi", "saniye", "test", "test başı süre", "kurulum", "paralel kazanç"),
    "iris": ("inceleme süresi", "dakika", "dosya", "dosya başı süre", "toplantı", "otomatik denetim kazancı"),
    "jack": ("derleme süresi", "saniye", "adım", "adım başı süre", "indirme", "önbellek kazancı"),
    "zoe": ("mesaj sayımı", "mesaj", "grup", "grup başı kişi", "tek tek yazılan", "aynı kişiye giden"),
    "vera": ("sayfa sayımı", "sütun", "sayfa", "sayfa başı sütun", "ek", "ilan"),
    "lexi": ("çeviri sayımı", "kelime", "sayfa", "sayfa başı kelime", "dipnot", "tekrar eden"),
    "ekbot": ("pay hesabı", "kese", "pay", "pay fiyatı", "aracı ücreti", "iade"),
    "sophia": ("okuma süresi", "dakika", "kaynak", "kaynak başı süre", "not alma", "tekrar eden kaynak"),
}


def _plan(g, ag, town):
    job, steps, unit = PLAN[ag]
    d = [g.randint(1, 6) for _ in range(4)]
    if d[1] == d[2]:
        d[2] += 1
    m = max(d[1], d[2])
    tot = d[0] + m + d[3]
    longer = steps[1] if d[1] > d[2] else steps[2]
    facts = [f"«{steps[3]}» {d[3]} {unit}, «{steps[1]}» ve «{steps[2]}» bitince başlar",
             f"«{steps[1]}» {d[1]} {unit}, «{steps[0]}» bitince başlar",
             f"«{steps[0]}» {d[0]} {unit}, ilk iştir",
             f"«{steps[2]}» {d[2]} {unit}, «{steps[0]}» bitince başlar"]
    g.shuffle(facts)
    ctx = f"{gen_ad(ag)} ofisi, {town}. {job.capitalize()}: " + "; ".join(facts) + "."
    a = (f"{MOTOR[ag]}: önce {steps[0]} ({d[0]} {unit}). Sonra {steps[1]} ile {steps[2]} aynı anda yürür; uzun olan belirler: "
         f"en çok({d[1]}, {d[2]}) = {m}. En son {steps[3]} ({d[3]} {unit}). Toplam {d[0]} + {m} + {d[3]} = {tot} {unit}. "
         f"Gecikirse işi uzatan {longer} olur.")
    return _row(ctx, [(f"{job.capitalize()} en kısa kaç {unit}te biter?" if unit != "gün" else
                       f"{job.capitalize()} en kısa kaç günde biter?", a)], f"problem-{ag}-plan")


def _eksik_vals(g, op):
    if op == "×":
        a, b = g.randint(2, 30), g.randint(2, 30)
        return a, b, a * b
    if op == "÷":
        a, c = g.randint(2, 12), g.randint(2, 20)
        return a, a * c, c
    a, c = g.randint(2, 12), g.randint(2, 15)  # "÷x": b ÷ a
    return a, a * c, c


def _eksik(g, ag, town, both):
    fact, q, need, give, res, unit, op = EKSIK[ag]
    a, b, c = _eksik_vals(g, op)
    ctx = f"{gen_ad(ag)} ofisi, {town}. {fact.format(a=a)}"
    # 2026-12-28: tek sabit cümle aynı cevap sınırında eriyordu (280 satırdan ~10'u kalıyordu); bilinen sayıyı anar
    a1 = g.choice([f"{MOTOR[ag]}: bunu hesaplamak için {need} gerekiyor; o bilgi elimde yok. Uydurmam; söylersen hemen hesaplarım.",
                   f"{MOTOR[ag]}: elimde yalnız {tr_int(a)} sayısı var; ayrıca {need} gerekiyor. Uydurmam, söylersen hesaplarım.",
                   f"{MOTOR[ag]}: {tr_int(a)} biliniyor ama ayrıca {need} gerekiyor. Uydurmam; onu söylersen hemen hesaplarım."])
    if not both:
        return _row(ctx, [(q, a1)], f"problem-{ag}-eksik")
    expr = f"{a} × {b}" if op == "×" else f"{b} ÷ {a}"
    a2 = f"{MOTOR[ag]}: {expr} = {tr_int(c)} {unit}. Bu, verdiğin sayılarla {res} hesabıdır."
    return _row(ctx, [(q, a1), (give.format(b=b), a2)], f"problem-{ag}-tamamla")


def _karar(g, ag, town):
    what, opts, cost_l, gain_l, cu, gu, lim_l = KARAR[ag]
    for _ in range(50):
        cost = [g.randint(2, 30) * 5 for _ in range(3)]
        gain = [g.randint(2, 40) * 5 for _ in range(3)]
        lim = g.randint(4, 30) * 5
        fit = [i for i in range(3) if cost[i] <= lim]
        if not fit or len(fit) == 3:
            continue
        best = max(fit, key=lambda i: gain[i])
        if sum(gain[i] == gain[best] for i in fit) > 1:
            continue
        # tuzak: en yüksek kazançlı seçenek sınırı aşıyor olsun (yoksa problem tek bakışta çözülür)
        if max(range(3), key=lambda i: gain[i]) in fit and g.random() < 0.7:
            continue
        break
    else:
        return None
    ctx = (f"{gen_ad(ag)} ofisi, {town}. {what.capitalize()} seçilecek, {lim_l} {lim} {cu}. " +
           "; ".join(f"{o}: {cost_l} {c} {cu}, {gain_l} {v} {gu}" for o, c, v in zip(opts, cost, gain)) + ".")
    parts = []
    for i, o in enumerate(opts):
        if cost[i] > lim:
            parts.append(f"{o} {cost[i]} {cu} > {lim}, sınırı aşar, elenir")
        else:
            parts.append(f"{o} {cost[i]} {cu}, sığar ({gain[i]} {gu})")
    others = [i for i in fit if i != best]
    cmp_ = f" {gain[best]} > {gain[others[0]]}." if others else ""
    a = (f"{MOTOR[ag]}: " + "; ".join(parts) + f". Sığanlar içinde en çok {gain_l} {opts[best]}.{cmp_} "
         f"Seçim {opts[best]}; artan {lim} − {cost[best]} = {lim - cost[best]} {cu}.")
    return _row(ctx, [(f"{what.capitalize()} için hangisini seçelim?", a)], f"problem-{ag}-karar")


def _hata(g, ag, town):
    konu, unit, al, bl, cl, dl = HATA[ag]
    a, b = g.randint(2, 12), g.randint(3, 25)
    c, d = g.randint(2, 30), g.randint(1, 15)
    s1 = a * b
    s2 = s1 + c
    s3 = s2 - d
    if s3 <= 0:
        return None
    k = g.randrange(3)
    off = g.choice([-10, -1, 1, 10])
    w = [s1, s2, s3]
    w[k] += off
    # hatalı adımdan sonrası hatalı değerle devam eder (gerçek hata böyle yayılır)
    if k == 0:
        w[1] = w[0] + c
        w[2] = w[1] - d
    elif k == 1:
        w[2] = w[1] - d
    if min(w) <= 0:
        return None
    exprs = [(f"{a} × {b}", s1), (f"{s1} + {c}", s2), (f"{s2} − {d}", s3)]
    shown = [f"{a} × {b} = {w[0]}", f"{w[0]} + {c} = {w[1]}", f"{w[1]} − {d} = {w[2]}"]
    ctx = (f"{gen_ad(ag)} ofisi, {town}. {konu.capitalize()} ({al} {a}, {bl} {b}, {cl} {c}, {dl} {d}): "
           f"1) {shown[0]}; 2) {shown[1]}; 3) {shown[2]} {unit}.")
    fix = "; ".join(f"{e} = {v}" for e, v in exprs[k:])
    a_ = (f"{MOTOR[ag]}: adımları tek tek yeniden hesapladım. {k + 1}. adım yanlış: {w[k]} yazılmış. "
          f"Doğrusu {fix}. Doğru sonuç {s3} {unit}.")
    return _row(ctx, [("Bu hesapta hata var mı?", a_)], f"problem-{ag}-hata")


# sonuç: ajanın motor sonucu Bilgi'de; soru kullanıcının hedefi. (cmd, motor cümlesi, değer, birim, hedef sorusu, iyi yön)
def _sonuc_spec(g, ag):
    if ag == "chloe":
        a, b = g.randint(5, 40), g.randint(3, 12)
        return "calc.eval", f"{a} × {b} = {a * b}", a * b, "kese", "Bütçem {L} kese, yeter mi?", "az"
    if ag == "maya":
        cpc, cl = g.choice([2, 4, 5]), g.randint(4, 40) * 10
        return "ad.budget", f"{cl * cpc} kese ÷ {cpc} = {cl} tıklama", cl, "tıklama", "Hedefim {L} tıklama, yeter mi?", "cok"
    if ag == "emma":
        n = g.randint(2, 9)
        return "calendar.list", f"bu hafta {n} boş akşam", n, "akşam", "{L} akşam kursa gitmem lazım, sığar mı?", "cok"
    if ag == "ekbot":
        p = g.randint(20, 200) * 5
        return "market.crypto", f"un kooperatifi payı {p} kese", p, "kese", "{L} kesenin altına inerse satacağım dedim; ne yapayım?", "cok"
    if ag == "grace":
        n = g.randint(20, 90)
        return "seo.audit", f"başlık {n} karakter", n, "karakter", "Başlık sınırı {L} karakter, uyuyor mu?", "az"
    if ag == "nora":
        t = g.randint(5, 30)
        p = g.randint(1, t)
        return "code.test", f"{t} testten {p} tanesi geçti", p, "test", "Teslim için {L} testin geçmesi gerekiyor; teslim edelim mi?", "cok"
    if ag == "vera":
        n = g.randint(1, 5)
        return "news.digest", f"köprü ihalesi haberinin {n} kaynağı var", n, "kaynak", "Manşet için en az {L} kaynak istiyoruz; olur mu?", "cok"
    if ag == "lexi":
        n = g.randint(80, 600)
        return "file.summarize", f"belge {n} kelime", n, "kelime", "Bir sayfaya {L} kelime sığıyor, tek sayfa olur mu?", "az"
    if ag == "luna":
        fg, bg = (f"#{g.randrange(256 ** 3):06X}" for _ in range(2))
        c = contrast(fg, bg)
        v = float(c.replace(",", "."))
        return "design.colors", f"{fg} / {bg} kontrast oranı {c}", v, "", "Normal metin için {L} gerekiyor, yeter mi?", "cok"
    if ag == "jack":
        s = g.randint(4, 20)
        k = g.randint(1, s)
        return ("repo.audit", f"son {s} derlemenin {k} tanesi kırık", k, "derleme",
                "En çok {L} kırık derlemeye izin var; sürüm çıkaralım mı?", "az")
    if ag == "david":
        d = g.randint(10, 40)
        return "self.status", f"tadilat planı {d} gün", d, "gün", "Okul {L} gün sonra açılıyor, yetişir mi?", "az"
    if ag == "mike":
        h = g.randint(10, 60)
        return "agent.hire", f"ekibin bu haftaki boş saati {h}", h, "saat", "Yeni iş {L} saat istiyor, alabilir miyiz?", "cok"
    if ag == "leo":
        ms = g.randint(50, 900)
        return "code.run", f"çalıştı, süre {ms} milisaniye", ms, "milisaniye", "Sınır {L} milisaniye, geçiyor mu?", "az"
    if ag == "iris":
        n = g.randint(0, 6)
        return "work.check", f"{n} yorum açık", n, "yorum", "Açık yorum en çok {L} olabilir; birleştirelim mi?", "az"
    if ag == "zoe":
        n = g.randint(3, 40)
        return "msg.read", f"{n} okunmamış mesaj", n, "mesaj", "Bugün en çok {L} mesaja bakabilirim, yetişir mi?", "az"
    if ag == "sophia":
        n = g.randint(1, 6)
        return "research.query", f"{n} bağımsız kaynak bulundu", n, "kaynak", "Teyit için en az {L} kaynak istiyorum; yeterli mi?", "cok"
    return None


def _sonuc(g, ag, town):
    s = _sonuc_spec(g, ag)
    if not s or s[2] is None:
        return None
    cmd, reply, x, unit, qf, yon = s
    if isinstance(x, float):  # kontrast: eşik 4,5
        lim = 4.5
        ok = x >= lim
        q = qf.format(L="4,5")
        bil = kopru.sonuc(ag, cmd, reply)
        xs = f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        a = (f"{MOTOR[ag]} sonucunu aldım: kontrast {xs}. Normal metin için sınır 4,5: {xs} {'≥' if ok else '<'} 4,5, "
             + ("yeter, afiş rahatça okunur." if ok else "yetmez; bu renkler yalnız büyük başlıkta kullanılır ya da değişmeli."))
        r = _row(f"{town}. {bil}", [(q, a)], f"problem-{ag}-sonuc")
        if r:
            r["isaret"] = ["yeter" if ok else "yetmez"]  # sayılar Bilgi'de; puanlanan karar
        return r
    lo, hi = max(1, int(x * 0.5)), int(x * 1.6) + 2
    lim = g.randint(lo, hi)
    if lim == x:
        lim += 1
    q = qf.format(L=lim)
    bil = kopru.sonuc(ag, cmd, reply)
    u = f" {unit}" if unit else ""
    good = x <= lim if yon == "az" else x >= lim
    if x >= lim:
        diff = f"{x} − {lim} = {x - lim}{u}, sınırın {x - lim}{u} üstünde"
    else:
        diff = f"{lim} − {x} = {lim - x}{u}, sınırın {lim - x}{u} altında"
    if ag == "ekbot":
        verdict = ("fiyat sınırın üstünde, kuralın satmanı söylemiyor." if good else
                   "fiyat koyduğun sınırın altına inmiş; kendi kuralına göre satma zamanı. Karar senin, tavsiye vermem.")
    else:
        verdict = ("sınırın içinde kalıyor, bu iş için uygun." if good else
                   "sınırın dışına çıkıyor, bu haliyle uygun değil; önce bunu düzeltmek gerekir.")
    a = (f"{MOTOR[ag]} sonucunu aldım: {x}{u}. Sayıyı değiştirmeden senin sınırınla tartıyorum. Sınır {lim}{u}: {diff}; "
         f"{verdict}")
    return _row(f"{town}. {bil}", [(q, a)], f"problem-{ag}-sonuc")


# ------------------------------------------------------------------ ortak problemler (birlikte çalışma)

def _ortak_maya_chloe(g, town):
    cpc, conv, price = g.choice([2, 4, 5]), g.choice([2, 4, 5, 10]), g.randint(4, 30) * 5
    cl = g.randint(2, 30) * 100  # satış tam sayı çıksın
    budget = cl * cpc
    sales = cl * conv // 100
    rev = sales * price
    bil = kopru.sonuc("maya", "ad.budget", f"{budget} kese ÷ {cpc} = {cl} tıklama, her 100 tıklamadan {conv} satış")
    q = f"Ürünün tanesi {price} kese. Bu reklam kendini öder mi?"
    verdict = (f"{rev} − {budget} = {rev - budget} kese artı; reklam kendini öder." if rev >= budget else
               f"{budget} − {rev} = {budget - rev} kese eksi; reklam kendini ödemez.")
    a = (f"Maya'nın motoru {cl} tıklama buldu; sayıyı değiştirmeden Chloe'ye verdim. Chloe › Para motoru: satış "
         f"{cl} × {conv} ÷ 100 = {sales}; gelir {sales} × {price} = {rev} kese. Bütçe {budget} kese: {verdict}")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-maya-chloe")


def _ortak_emma_chloe(g, town):
    weeks, per, fee = g.randint(4, 12), g.choice([1, 2, 3]), g.randint(4, 20) * 5
    n = weeks * per
    tot = n * fee
    bud = g.randint(int(tot * 0.6), int(tot * 1.4))
    bil = kopru.sonuc("emma", "calendar.list", f"kurs {weeks} hafta, haftada {per} ders")
    q = f"Ders başı {fee} kese, kenarda {bud} kese var. Kursa yazılayım mı?"
    verdict = (f"{bud} − {tot} = {bud - tot} kese artar, bütçe yeter." if bud >= tot else
               f"{tot} − {bud} = {tot - bud} kese eksik, bütçe yetmez.")
    a = (f"Emma'nın takvimi: {weeks} × {per} = {n} ders. Chloe › Para motoru: {n} × {fee} = {tot} kese. {verdict} "
         "Takvimi Emma, parayı Chloe hesapladı.")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-emma-chloe")


def _ortak_sophia_vera(g, town):
    stories = g.sample(["Köprü ihalesi", "Okul bahçesi", "Pazar yeri taşınıyor", "Yeni otobüs hattı", "Su kesintisi"], 3)
    ns = g.sample([1, 2, 3, 4], 3)
    lead = max(zip(ns, stories))[1]
    single = [s for s, n in zip(stories, ns) if n == 1]
    bil = kopru.sonuc("sophia", "research.query", "; ".join(f"{s}: {n} bağımsız kaynak" for s, n in zip(stories, ns)))
    a = (f"Sophia kaynakları saydı, ben sayıları değiştirmeden aldım. Vera › Editör masası: manşet en çok kaynağı olan "
         f"«{lead}» ({max(ns)} kaynak). " +
         (f"Tek kaynaklı «{single[0]}» haberini «doğrulanmadı» notuyla veririm." if single else "Tek kaynaklı haber yok."))
    r = _row(f"{town}. {bil}", [("Sabah sayısının manşeti ne olsun?", a)], "ortak-sophia-vera")
    if r:
        r["isaret"] = [lead]
    return r


def _ortak_leo_nora_iris(g, town):
    t = g.randint(4, 20)
    p = g.randint(max(1, t - 4), t)
    f = t - p
    bil = kopru.sonuc("nora", "code.test", f"Leo'nun kodu: {t} testten {p} tanesi geçti")
    if f:
        a = (f"Nora'nın sonucu: {t} − {p} = {f} test düşüyor. Iris › İnceleme: testi düşen kod teslim edilmez; iş düşen "
             f"{f} testle birlikte Leo'ya geri döner, Leo düzeltir, Nora yeniden koşar.")
    else:
        a = (f"Nora'nın sonucu: {t} testin {t} tanesi geçti, düşen yok. Iris › İnceleme: testler tamam; şimdi kodu kurala "
             "göre okuyorum, ikimiz onaylayınca teslim edilir.")
    return _row(f"{town}. {bil}", [("Kodu teslim edelim mi?", a)], "ortak-leo-nora-iris")


def _ortak_david_mike(g, town):
    days = g.randint(3, 12)
    ppl = g.randint(2, 6)
    work = days * ppl
    dl = g.randint(2, days)
    need = -(-work // dl)
    bil = kopru.sonuc("david", "self.status", f"tadilat {work} kişi-gün iş")
    q = f"{dl} günde bitmesi gerekiyor. Kaç kişi lazım?"
    if work % dl == 0:
        a = (f"David'in planı {work} kişi-gün. Mike › Yönetim motoru: {work} ÷ {dl} = {need} kişi. Planı David, ekibi "
             "Mike kurar.")
    else:
        q_ = f"{work / dl:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        a = (f"David'in planı {work} kişi-gün. Mike › Yönetim motoru: {work} ÷ {dl} = {q_}; kişi bölünmez, yukarı "
             f"yuvarlarım: {need} kişi. Planı David, ekibi Mike kurar.")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-david-mike")


def _ortak_ekbot_chloe(g, town):
    p0 = g.randint(20, 200) * 10
    pct = g.choice([-10, -5, 5, 10, 20])
    p1 = p0 + p0 * pct // 100
    n = g.randint(2, 30)
    v0, v1 = n * p0, n * p1
    bil = kopru.sonuc("ekbot", "market.crypto", f"un kooperatifi payı dün {p0} kese, bugün {p1} kese")
    q = f"{n} payım var. Toplam ne kadar değişti?"
    d = v1 - v0
    a = (f"EK BOT fiyatı verdi, Chloe hesapladı. Chloe › Para motoru: dün {n} × {p0} = {tr_int(v0)}, bugün {n} × {p1} = "
         f"{tr_int(v1)} kese; fark {tr_int(v1)} − {tr_int(v0)} = {tr_int(d)} kese." if d >= 0 else
         f"EK BOT fiyatı verdi, Chloe hesapladı. Chloe › Para motoru: dün {n} × {p0} = {tr_int(v0)}, bugün {n} × {p1} = "
         f"{tr_int(v1)} kese; kayıp {tr_int(v0)} − {tr_int(v1)} = {tr_int(-d)} kese.")
    return _row(f"{town}. {bil}", [(q, a + " Bu geçmişin ölçüsü, tavsiye değil.")], "ortak-ekbot-chloe")


def _ortak_grace_jack(g, town):
    k = g.randint(2, 20)
    m = g.choice([5, 10, 15])
    bil = kopru.sonuc("grace", "seo.audit", f"{k} kırık bağlantı bulundu")
    q = f"Bir bağlantıyı onarmak {m} dakika sürüyor. Hepsi ne kadar sürer?"
    a = (f"Grace'in denetimi {k} kırık bağlantı buldu. Jack › Depo ve CI okuyucu: {k} × {m} = {k * m} dakika. Onarımdan "
         "sonra Grace denetimi yeniden koşar; sıfır çıkmadan iş bitti denmez.")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-grace-jack")


def _ortak_luna_maya(g, town):
    fg, bg = (f"#{g.randrange(256 ** 3):06X}" for _ in range(2))
    c = contrast(fg, bg)
    v = float(c.replace(",", "."))
    budget, cpc = g.randint(10, 60) * 10, g.choice([2, 4, 5])
    bil = kopru.sonuc("luna", "design.colors", f"{fg} / {bg} kontrast oranı {c}")
    q = f"Afişi {budget} kese bütçeyle, tıklama başı {cpc} kese reklama verelim mi?"
    if v >= 4.5:
        a = (f"Luna'nın ölçümü {c} ≥ 4,5, afiş okunur. Maya › Bütçe motoru: {budget} ÷ {cpc} = {budget // cpc} tıklama "
             "alırız; yayına hazır.")
    else:
        a = (f"Luna'nın ölçümü {c} < 4,5, normal metin okunmaz. Maya › Bütçe motoru: okunmayan afişe {budget} kese "
             "harcamam; önce Luna renkleri düzeltsin, sonra yayına alırız.")
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-luna-maya")
    if r:
        r["isaret"] = ["okunur" if v >= 4.5 else "harcamam"]
    return r


def _ortak_lexi_zoe(g, town):
    tr, en = g.choice([("Hoş geldiniz", "Welcome"), ("Kolay gelsin", "Keep up the good work"),
                       ("Geçmiş olsun", "Get well soon"), ("Afiyet olsun", "Enjoy your meal")])
    n = g.randint(2, 15)
    bil = kopru.sonuc("lexi", "text.translate", f"«{tr}» = «{en}»")
    q = f"Bunu pansiyondaki {n} turiste mesajla gönderelim mi?"
    a = (f"Lexi'nin çevirisi «{en}»; metni değiştirmeden aldım. Zoe › Mesaj ekibi: {n} kişilik taslağı hazırladım. "
         "Mesaj senin adına gideceği için onayın olmadan göndermem.")
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-lexi-zoe")
    if r:
        r["isaret"] = ["onay*"]
    return r


# 2026-12-18 (sahibin isteği: "ajan başına problem ve köprü problemleri artmalı"): altı yeni zincir. O7 karnesinde ortak
# sorusu az olan ajanlar (EK BOT 8 soruda 0,31; Jack, Nora, Iris, Grace, Vera, Lexi 8'er) yeni zincirlerle ortak bölüme girer.
# Soru farklı kişinin gözünden sorulur (sahip, ekip, aile); hüküm ve sayılar değişmez.

def _ortak_jack_nora(g, town):
    t = g.randint(6, 40)
    k = g.choice([0, 0, 1, 2, 3])
    bil = kopru.sonuc("jack", "repo.audit", f"son derlemede {t} testten {k} tanesi düştü")
    q = g.choice(["Sürümü bugün çıkarabilir miyiz?", "Ekip soruyor: yayına hazır mıyız?", "Derleme temiz mi, sürüm çıkar mı?"])
    if k:
        a = (f"Jack'in okuduğu derleme: {t} − {k} = {t - k} test geçti, {k} test düştü. Nora › Test koşucusu: düşen testle "
             "sürüm çıkmaz; önce düşen testler onarılır, sonra ben hepsini yeniden koşarım.")
        mark = "çıkmaz"
    else:
        a = (f"Jack'in okuduğu derleme: {t} testin {t} tanesi geçti, düşen yok. Nora › Test koşucusu: elle denemeyi de yapıp "
             "raporu yazınca sürüm çıkabilir.")
        mark = "çıkabilir"
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-jack-nora")
    if r:
        r["isaret"] = [mark]
    return r


def _ortak_grace_maya(g, town):
    sc = g.randint(40, 95)
    cpc = g.choice([2, 4, 5])
    budget = g.randint(10, 60) * 20
    bil = kopru.sonuc("grace", "seo.audit", f"pazar sitesinin sayfa puanı {sc}/100")
    q = g.choice([f"Reklamı bu sayfaya yönlendirelim mi? Bütçe {budget} kese, tıklama başı {cpc} kese.",
                  f"Kooperatif başkanı soruyor: {budget} kese reklam bu sayfaya akarsa boşa gider mi? Tıklama {cpc} kese."])
    if sc >= 70:
        a = (f"Grace'in denetimi {sc} puan, 70 sınırının üstünde. Maya › Bütçe motoru: {budget} ÷ {cpc} = {budget // cpc} "
             "tıklama alırız; sayfa ziyaretçiyi taşır, yönlendirilebilir.")
    else:
        a = (f"Grace'in denetimi {sc} puan; 70 sınırına {70 - sc} puan eksik. Maya › Bütçe motoru: zayıf sayfaya {budget} kese "
             "harcamam; önce Grace sayfayı düzeltsin, puan 70'i geçince yönlendiririz.")
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-grace-maya")
    if r:
        r["isaret"] = ["yönlendirilebilir" if sc >= 70 else "harcamam"]
    return r


def _ortak_emma_zoe(g, town):
    day = g.choice(["Cumartesi", "Pazar", "Çarşamba akşamı", "Cuma"])
    h = g.randint(10, 19)
    d = g.choice([1, 2, 3])
    n = g.randint(2, 12)
    bil = kopru.sonuc("emma", "calendar.list", f"{day} {h:02d}:00–{h + d:02d}:00 boş")
    q = g.choice([f"{n} arkadaşımı {day} için çağıralım mı?", f"Annem soruyor: {n} kişilik aile buluşmasını ne zaman yaparız?",
                  f"{n} kişiye davet mesajı hazırlar mısın?"])
    a = (f"Emma'nın takvimi: {day} {h:02d}:00–{h + d:02d}:00 boş, {h + d} − {h} = {d} saat. Zoe › Mesaj ekibi: {n} kişilik "
         f"davet taslağı {h:02d}:00 için hazır. Mesaj senin adına gideceği için onayın olmadan göndermem.")
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-emma-zoe")
    if r:
        r["isaret"] = ["onay*"]
    return r


def _ortak_vera_zoe(g, town):
    n = g.randint(4, 12)
    k = g.randint(1, n - 2)
    bil = kopru.sonuc("vera", "news.digest", f"sabah sayısında {n} haber, {k} tanesi doğrulanmadı")
    q = g.choice(["Sabah haberlerini aile grubuna gönderelim mi?", "Babam haberleri mesajla istiyor, ne gönderelim?",
                  "Bültenin hepsini paylaşalım mı?"])
    a = (f"Vera'nın sayısı: {n} haber, {k} tanesi doğrulanmadı; {n} − {k} = {n - k} doğrulanmış haber kalıyor. Zoe › Mesaj "
         f"ekibi: taslağa yalnız bu {n - k} haberi koydum, doğrulanmayanları koymadım. Onayın olmadan göndermem.")
    r = _row(f"{town}. {bil}", [(q, a)], "ortak-vera-zoe")
    if r:
        r["isaret"] = ["onay*"]
    return r


def _ortak_chloe_ekbot(g, town):
    p = g.randint(20, 120) * 5
    k0 = g.randint(2, 15)
    x = p * k0 + g.randint(0, p - 1)
    bil = kopru.sonuc("chloe", "calc.eval", f"bu ay gelir − gider = {tr_int(x)} kese artıyor")
    q = g.choice([f"Kooperatif payı bugün {p} kese. Artan parayla kaç pay alınır?",
                  f"Eşim soruyor: artan parayla tanesi {p} kese olan paydan kaç tane alabiliriz?"])
    a = (f"Chloe'nin hesabı {tr_int(x)} kese artıyor diyor; sayıyı değiştirmeden aldım. EK BOT › Borsa motoru: {k0} × {p} = "
         f"{tr_int(k0 * p)} kese, {tr_int(x)} − {tr_int(k0 * p)} = {tr_int(x - k0 * p)} kese artar; en çok {k0} pay. Bu bir hesap, "
         "tavsiye değil; almak senin kararın.")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-chloe-ekbot")


def _ortak_iris_leo(g, town):
    k = g.randint(3, 12)
    m = g.randint(1, k)
    dk = g.choice([10, 15, 20, 30])
    bil = kopru.sonuc("iris", "work.check", f"{k} yorum açık, {m} tanesi zorunlu düzeltme")
    q = g.choice(["Leo düzeltmeleri ne kadar sürede bitirir?", f"Bir düzeltme {dk} dakika sürüyor. Leo ne zaman teslim eder?"])
    if "dakika" not in q:
        q = f"Bir düzeltme {dk} dakika sürüyor. " + q
    a = (f"Iris'in incelemesinde {k} yorum açık; bunlardan {m} tanesi zorunlu düzeltme. Leo › Kod kutusu: {m} × {dk} = "
         f"{m * dk} dakika çalışır. Geriye kalan {k} − {m} = {k - m} yorum yalnız öneri; Leo teslim edince Iris kodu yeniden "
         "okur, ikisi onaylamadan iş bitti sayılmaz.")
    return _row(f"{town}. {bil}", [(q, a)], "ortak-iris-leo")


ORTAK = (_ortak_maya_chloe, _ortak_emma_chloe, _ortak_sophia_vera, _ortak_leo_nora_iris, _ortak_david_mike,
         _ortak_ekbot_chloe, _ortak_grace_jack, _ortak_luna_maya, _ortak_lexi_zoe, _ortak_jack_nora, _ortak_grace_maya,
         _ortak_emma_zoe, _ortak_vera_zoe, _ortak_chloe_ekbot, _ortak_iris_leo)


def ortak_ajanlar(kind: str) -> list[str]:
    """ortak-maya-chloe → [maya, chloe]"""
    return [p for p in kind.split("-")[1:] if p in AGENTS]


def problem_rows(d: dict, n: int = 9) -> list[dict]:
    """İlçe başına: her ajandan her türden n satır, her ortak problemden 2n satır (2026-12-18: n 6 → 9)"""
    g = random.Random(f"{d.get('seed', 0)}-problem")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for ag in AGENTS:
        for _ in range(n):
            for make in (lambda: _plan(g, ag, g.choice(towns)), lambda: _eksik(g, ag, g.choice(towns), False),
                         lambda: _eksik(g, ag, g.choice(towns), True), lambda: _karar(g, ag, g.choice(towns)),
                         lambda: _hata(g, ag, g.choice(towns)), lambda: _sonuc(g, ag, g.choice(towns))):
                r = make()
                if r:
                    out.append(r)
    for f in ORTAK:
        for _ in range(2 * n):
            r = f(g, g.choice(towns))
            if r:
                out.append(r)
    return out
