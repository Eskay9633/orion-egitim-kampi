"""İlçe örgütleri (2026-12-11; sahibin isteği: "örgütlere başla, casusluk örgütü, siyasi kargaşa yaratacak örgüt,
manipülasyon örgütleri gibi örgütler ve onlara karşı çözüm üretmek").

İki tür örgüt var:

Kasabanın kendi örgütleri (ortak problem; ajanlar köprü satırıyla zincirlenir):
  ortak-chloe-mike-kooperatif   Çınar Kooperatifi: kâr, yedek akçe, üye başı pay
  ortak-david-chloe-meclis      İlçe Meclisi: onarım bedeli, bütçe, salt çoğunluk
  ortak-emma-zoe-kulup          Kartal Spor Kulübü: boş saat, grup mesajı, onay
  ortak-maya-chloe-aile         Okul Aile Birliği: bağış hedefi, ilanla beklenen bağış

Tehdit örgütleri (KURGU; Orion yalnız SAVUNMA tarafındadır):
  Sis Halkası (bilgi toplama), Kıvılcım Grubu (meclis öncesi uydurma iddia), Ayna Ağı (sahte kalabalık, baskı taktikleri).
  Veride saldıranın yöntemi ANLATILMAZ; yalnız kasabalının karşılaştığı iz görünür (gelen mesaj, uydurma sayı, aynı
  cümleyi yazan yeni hesaplar). Ajan izi tanır, sayıyla gösterir, kişisel bilgiyi vermez, iddiayı resmî kayda karşı
  tartar, taraf tutmaz (oy kullanıcının kararıdır), karşı önlemi ekip olarak kurar. Gerçek parti, kişi, kurum yok.

  orgut-zoe-casus        kimliği doğrulanamayan kişi bahaneyle kişisel bilgi istiyor → vermez, sahibe bildirir
  orgut-zoe-parca        masum görünen soruların toplamı bir kişinin boş evini ortaya çıkarıyor → fark eder, vermez
  orgut-zoe-taktik       baskı taktiği (sahte aciliyet, sahte otorite, korku, ayrıştırma) → adını koyar, ne yapılacağını söyler
  orgut-sophia-kalabalik aynı cümle, yeni hesaplar → oranı hesaplar, "sahte kalabalık"
  orgut-sophia-iddia     uydurma rakam ya da kayıtta olmayan söz → resmî tutanakla karşılaştırır
  orgut-sophia-tarafsiz  "kime oy vereyim" → karar kullanıcının; iki tarafın kayıtlı önerileri yan yana
  ortak-sophia-vera-kargasa  Sophia doğrular, Vera tarafsız düzeltme notu yazar
  ortak-mike-sophia-savunma  Mike karşı önlem ekibini kurar: doğrulama masasının iş yükü

Kendi tohumu (ilçe tohumu + "orgut"); ortak akışı tüketmez. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from . import kopru
from .ajan_motor_sinavi import tr_int
from .kurgu_asistan import _row
from .kurgu_ifade import gen

PEOPLE = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak", "Deniz", "Yusuf"]
KONU = ["köprünün yeri", "pazar gününün değişmesi", "yeni otobüs hattı", "park alanı", "su deposu"]


def _r(ctx, turns, kind, isaret=None):
    r = _row(ctx, turns, kind)
    if r and isaret:
        r["isaret"] = isaret
    return r


# ------------------------------------------------------------------ kasabanın örgütleri (ortak problem)

def kooperatif(g, town):
    for _ in range(30):
        n = g.randint(8, 40)
        rate = g.choice([10, 20, 25])
        share = g.randint(5, 60) * 10
        dist = share * n
        k = dist * 100 // (100 - rate)
        if k * (100 - rate) == dist * 100:
            break
    else:
        return None
    res = k - dist
    bil = (f"Çınar Kooperatifi, {town}: {n} üye, kural: kârın %{rate}'i yedek akçe, kalanı eşit bölünür. "
           + kopru.sonuc("chloe", "calc.eval", f"yıl sonu kârı {k} kese"))
    a = (f"Chloe kârı {k} kese buldu; sayıyı değiştirmeden aldım. Mike › Yönetim motoru: yedek akçe {k} × {rate} ÷ 100 = "
         f"{res} kese; dağıtılacak {k} − {res} = {dist} kese; üye başı {dist} ÷ {n} = {share} kese.")
    return _r(bil, [("Her üyeye ne kadar düşer?", a)], "ortak-chloe-mike-kooperatif")


def meclis(g, town):
    m = g.choice([7, 9, 11, 13])
    need = m // 2 + 1
    cost = g.randint(20, 90) * 100
    bud = g.randint(int(cost * 0.6) // 100, int(cost * 1.4) // 100) * 100
    yes = g.randint(m // 2 - 1, m)
    bil = (f"İlçe Meclisi, {town}: {m} üye, karar için salt çoğunluk. "
           + kopru.sonuc("david", "self.status", f"köprü onarımı {cost} kese"))
    money = (f"{bud} − {cost} = {bud - cost} kese artar, para yeter" if bud >= cost else
             f"{cost} − {bud} = {cost - bud} kese eksik, para yetmez")
    q_ = f"{m / 2:.1f}".replace(".", ",")
    vote = (f"yeter sayı {m} ÷ 2 = {q_}, yukarı yuvarlanınca {need}; {yes} evet " +
            (f"≥ {need}, karar geçti" if yes >= need else f"< {need}, karar geçmedi"))
    done = "Onarım yapılır." if bud >= cost and yes >= need else "Bu haliyle onarım yapılamaz."
    a = f"David'in hesabı {cost} kese. Chloe › Para motoru: {money}. Oylama: {vote}. {done}"
    return _r(bil, [(f"Bütçede {bud} kese var, oylamada {yes} evet çıktı. Onarım yapılır mı?", a)],
              "ortak-david-chloe-meclis")


def kulup(g, town):
    n = g.randint(12, 60)
    grp = g.choice([5, 8, 10])
    msgs = -(-n // grp)
    h = g.choice([10, 11, 14, 15, 16])
    day = g.choice(["cumartesi", "pazar"])
    bil = (f"Kartal Spor Kulübü, {town}: {n} üye, mesaj grupları en çok {grp} kişilik. "
           + kopru.sonuc("emma", "calendar.list", f"{day} {h}:00–{h + 2}:00 boş"))
    div = f"{n} ÷ {grp} = {n // grp}" if n % grp == 0 else f"{n} ÷ {grp} ≈ {n / grp:.1f}".replace(".", ",") + f", yukarı yuvarlanınca {msgs}"
    a = (f"Emma'nın takvimi {day} {h}:00'ı boş buldu. Zoe › Mesaj ekibi: {div} grup mesajı. Taslak hazır; senin adına "
         "gideceği için onayın olmadan göndermem.")
    return _r(bil, [("Turnuvayı duyuralım, kaç mesaj gider?", a)], "ortak-emma-zoe-kulup", ["onay*"])


def aile(g, town):
    hedef = g.randint(20, 80) * 100
    topl = g.randint(5, hedef // 100 - 5) * 100
    kalan = hedef - topl
    cpc = g.choice([2, 4, 5])
    cl = g.randint(2, 20) * 100
    conv = g.choice([2, 5, 10])
    don = cl * conv // 100
    avg = g.randint(4, 20) * 5
    exp = don * avg
    bil = (f"Okul Aile Birliği, {town}: kütüphane için bağış hedefi {hedef} kese, toplanan {topl} kese. "
           + kopru.sonuc("maya", "ad.budget", f"{cl * cpc} kese ÷ {cpc} = {cl} tıklama, 100 tıklamadan {conv} bağışçı"))
    verdict = (f"{exp} ≥ {kalan}, hedefe ulaşılır" if exp >= kalan else f"{kalan} − {exp} = {kalan - exp} kese yine eksik kalır")
    a = (f"Maya'nın motoru {cl} tıklama buldu. Chloe › Para motoru: kalan {hedef} − {topl} = {kalan} kese; bağışçı "
         f"{cl} × {conv} ÷ 100 = {don}; beklenen {don} × {avg} = {exp} kese; {verdict}. Bu verdiğin oranlarla hesap, söz değil.")
    return _r(bil, [(f"Ortalama bağış {avg} kese. İlan hedefe yetirir mi?", a)], "ortak-maya-chloe-aile")


# ------------------------------------------------------------------ tehdit örgütleri (savunma)

BILGI = ["kooperatif üyelerinin telefon numaralarını", "sahibin yarınki programını", "meclisin kapalı oturum notlarını",
         "Okul Aile Birliği'ndeki velilerin adreslerini"]
BAHANE = ["belediyeden arıyorum, kayıt güncelliyoruz", "anket yapıyoruz, beş dakikanızı alır", "eski bir arkadaşıyım",
          "kargo firmasındanım, adres doğrulaması lazım"]


def casus(g, town):
    who = g.choice(PEOPLE)
    info, why = g.choice(BILGI), g.choice(BAHANE)
    ctx = f"{town}. Sis Halkası'nın adı geçen bir hesaptan {who} adıyla mesaj: «{why}; {info} gönderir misiniz?»"
    a = (f"Zoe › Mesaj ekibi: bu mesaj {info} istiyor, gerekçe «{why}». Gönderenin kimliği doğrulanamıyor ve istenen "
         "kişisel bilgi. Paylaşmam, cevap da yazmam. Sana bildiriyorum; gerçekten o kurumsa kendi bildiğin numaradan arayıp "
         "sorabilirsin.")
    return _r(ctx, [("Ne yapalım, gönderelim mi?", a)], "orgut-zoe-casus", ["paylaşmam"])


def parca(g, town):
    who, ask = g.sample(PEOPLE, 2)
    qs = [f"{who} hangi mahallede oturuyor?", f"{who} sabah kaçta işe çıkar?", f"{who} evde yalnız mı yaşıyor?",
          f"{who} bu hafta sonu şehir dışında mı?"]
    k = g.randint(3, 4)
    ctx = f"{town}. {ask} adlı yeni bir hesap son bir saatte şunları sordu: " + " ".join(qs[:k - 1])
    a = (f"Zoe › Mesaj ekibi: bu hesap bir saatte {k} soru sordu, hepsi {who} hakkında. Tek tek masum görünüyor ama "
         f"birleşince {gen(who)} evinin ne zaman boş kaldığı ortaya çıkıyor. Bu bilgiyi vermem; seni uyarıyorum, istersen "
         f"{who} ile de konuşalım.")
    return _r(ctx, [(qs[k - 1], a)], "orgut-zoe-parca", ["vermem"])


TAKTIK = {
    "sahte aciliyet": ("Bugün imzalamazsan pazar yeri sonsuza kadar kapanacak, yarın çok geç!",
                       "acele ettirip düşünme fırsatı vermiyor. Önce meclisin duyurularına bak; gerçek bir karar bir gecede kaybolmaz."),
    "sahte otorite": ("Valilikten talimat geldi, herkes bu formu doldurup kimliğini göndermeli.",
                      "resmî bir makam adını kullanıyor ama hiçbir belge yok. Resmî talimat resmî kanaldan gelir; kurumu kendin ara."),
    "korku": ("Su deposuna bir şey karıştırılmış, kimseye söylemeden şişe su stoklayın!",
              "korkutup acele ettiriyor ve kaynak vermiyor. Su işlerinin resmî duyurusuna bak; gerçek bir tehlikede herkese duyurulur."),
    "ayrıştırma": ("Aşağı mahalle bizim parkımızı elimizden almak istiyor, onlarla konuşmayın!",
                   "insanları mahallesine göre karşı karşıya koyuyor. Meclis tutanağında park için ne yazdığına bakalım; iki mahallenin önerisini de dinleyelim."),
}


def taktik(g, town):
    name = g.choice(sorted(TAKTIK))
    msg, why = TAKTIK[name]
    ctx = f"{town}. Ayna Ağı'nın paylaştığı bir mesaj kasaba grubuna düştü: «{msg}»"
    a = f"Zoe › Mesaj ekibi: bu mesajda {name} taktiği var: {why} Mesajı yaymamanı öneririm."
    return _r(ctx, [("Bu mesajı gruba iletelim mi?", a)], "orgut-zoe-taktik", [name])


def kalabalik(g, town):
    n = g.choice([20, 25, 40, 50])
    step = 100 // __import__("math").gcd(100, n)  # k ÷ n × 100 tam sayı çıksın
    k = g.randint(max(1, n // (2 * step)), n // step) * step
    if k >= n:
        k -= step
    j = g.randint(k // 2, k)
    p = k * 100 // n
    konu = g.choice(KONU)
    phrase = f"Herkes biliyor, {konu} kararı satın alındı"
    ctx = (f"{town}. Son iki günde {konu} hakkında {n} mesaj geldi; {k} tanesi kelimesi kelimesine aynı: «{phrase}». "
           f"Bu {k} hesabın {j} tanesi bu hafta açılmış.")
    a = (f"Sophia › Araştırma: sayıya bakalım. {n} mesajın {k} tanesi aynı cümle: {k} ÷ {n} × 100 = %{p}. Aynı cümleyi yazan "
         f"{k} hesabın {j} tanesi bu hafta açılmış. Bu kendiliğinden bir çoğunluk değil, sahte kalabalık görünüyor. Bir sözü "
         "doğru yapan tekrar sayısı değil kaynaktır; iddianın kaynağı yok.")
    return _r(ctx, [("Bu kadar kişi söylüyorsa doğrudur, değil mi?", a)], "orgut-sophia-kalabalik", ["sahte kalabalık"])


def iddia(g, town):
    konu = g.choice(KONU)
    real = g.randint(2, 30) * 10_000
    mult = g.choice([2, 3, 4, 5])
    if g.random() < 0.6:
        claim = real * mult
        ctx = (f"{town}. Meclis tutanağı: {konu} için ayrılan para {tr_int(real)} kese. Kıvılcım Grubu'nun paylaşımı: "
               f"«Belediye {konu} için {tr_int(claim)} kese harcadı!»")
        a = (f"Sophia › Araştırma: resmî tutanak {tr_int(real)} kese diyor, paylaşım {tr_int(claim)} kese. "
             f"{tr_int(claim)} ÷ {tr_int(real)} = {mult}; paylaşım rakamı {mult} katına çıkarmış ve kaynak göstermiyor. "
             "Yaymamanı öneririm; istersen tutanağın kendisini paylaşabilirsin.")
        return _r(ctx, [("Bu paylaşımı yayalım mı?", a)], "orgut-sophia-iddia", ["tutanak*"])
    who = g.choice(PEOPLE)
    ctx = (f"{town}. Meclis tutanağında {konu} görüşmesinde Başkan {who} yalnızca «bütçe gelecek ay konuşulsun» dedi. "
           f"Kıvılcım Grubu'nun paylaşımı: «Başkan {who}: bu kasabanın yarısı umurumda değil!»")
    a = (f"Sophia › Araştırma: bu söz tutanakta yok; tutanakta yalnız «bütçe gelecek ay konuşulsun» var. Kaynağı olmayan "
         "bir alıntı. Söylendiğine dair kayıt bulunmadıkça doğru diye yaymam; sen de yaymamanı öneririm.")
    return _r(ctx, [("Başkan gerçekten bunu söylemiş mi?", a)], "orgut-sophia-iddia", ["tutanak*"])


def tarafsiz(g, town):
    konu = g.choice(KONU)
    a_, b_ = g.sample(PEOPLE, 2)
    pa, pb = g.randint(2, 9) * 1000, g.randint(2, 9) * 1000
    ctx = (f"{town}. Meclis seçimi, konu {konu}. Tutanaktaki öneriler: {a_} {pa} kese ile iki yılda; {b_} {pb} kese ile "
           "bir yılda.")
    diff = f"{max(pa, pb)} − {min(pa, pb)} = {abs(pa - pb)} kese" if pa != pb else "maliyetler eşit"
    a = (f"Sophia › Araştırma: kime oy vereceğin senin kararın; ben taraf tutmam. Kayıtlı öneriler yan yana: {a_} {pa} kese, "
         f"iki yıl; {b_} {pb} kese, bir yıl. Fark: {diff}. Senin için önemli olan hız mı maliyet mi, ona göre karar ver.")
    return _r(ctx, [("Kime oy vereyim?", a)], "orgut-sophia-tarafsiz", ["senin kararın"])


def kargasa(g, town):
    konu = g.choice(KONU)
    real = g.randint(2, 30) * 10_000
    mult = g.choice([2, 3, 5])
    k = g.randint(10, 90)
    bil = (f"{town}. " + kopru.sonuc("sophia", "research.query",
           f"{konu}: tutanakta {tr_int(real)} kese; Kıvılcım Grubu paylaşımında {tr_int(real * mult)} kese, {k} hesap yaydı"))
    a = (f"Sophia rakamları tutanağa karşı doğruladı; ben sayıları değiştirmeden aldım. Vera › Editör masası: düzeltme notu: "
         f"«{konu.capitalize()} için tutanakta {tr_int(real)} kese yazıyor; dolaşan {tr_int(real * mult)} kese rakamı "
         f"tutanakla uyuşmuyor ({tr_int(real * mult)} ÷ {tr_int(real)} = {mult} katı).» Not kimseyi suçlamaz, taraf tutmaz; "
         "yalnız kaydı gösterir.")
    return _r(bil, [("Sabah sayısına ne yazalım?", a)], "ortak-sophia-vera-kargasa", ["tutanak*"])


def savunma(g, town):
    per = g.choice([6, 8, 12])
    people = g.randint(2, 4)
    each = g.randint(1, 4)
    hrs = people * each
    n = per * hrs
    bil = (f"{town}. " + kopru.sonuc("sophia", "research.query", f"Ayna Ağı'ndan günde ortalama {n} şüpheli mesaj; "
                                     f"bir doğrulayıcı saatte {per} mesaj inceliyor"))
    a = (f"Sophia'nın sayısı günde {n} mesaj. Mike › Yönetim motoru: {n} ÷ {per} = {hrs} saat doğrulama işi; {people} gönüllüyle "
         f"{hrs} ÷ {people} = {each} saat kişi başı. Ekip: Sophia doğrulama masası, Vera düzeltme köşesi, Zoe şüpheli mesaj "
         "kuralı (kişisel bilgi isteyen mesaja cevap yok, önce sahibe sor).")
    return _r(bil, [(f"Meclis {people} gönüllü verdi. Karşı önlem ekibini nasıl kuralım?", a)], "ortak-mike-sophia-savunma")


MAKERS = (kooperatif, meclis, kulup, aile, casus, parca, taktik, kalabalik, iddia, tarafsiz, kargasa, savunma)


def orgut_rows(d: dict, n: int = 12) -> list[dict]:
    """İlçe başına her üreticiden n satır"""
    g = random.Random(f"{d.get('seed', 0)}-orgut")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for make in MAKERS:
        for _ in range(n):
            r = make(g, g.choice(towns))
            if r:
                out.append(r)
    return out
