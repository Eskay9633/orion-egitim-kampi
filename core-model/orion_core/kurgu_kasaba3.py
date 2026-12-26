"""Kasaba 3 (2026-12-10; sahibin isteği "hepsini yap"): plan sayfasındaki yeni kasaba fikirleri.

  deprem-*   tatbikat: elektrik ve internet yok; Orion yalnız telefondakiyle iş görür (kayıtlı toplanma alanı, 112, aile
             listesi, notlar). İnternet isteyen iş için "şu an yapamam" der, uydurmaz.
  takim-*    ajanlar arası takım görevi (panayır): Mike dağıtır, Chloe bütçe, Luna afiş, Maya reklam, Emma takvim. Bir ajanın
             hatası zincirle yansır (bütçe yanlışsa reklam da yanlış); kim neyi düzeltmeli sorusu.
  hataavi-*  hata avı haftası: kasabaya sızan bozuk bilgi (yanlış otobüs saati, sahte indirim) resmî kayıtla karşılaştırılır.
  lig-oyun   (ilçe ligi ailesinde) oyun ligi: haftalık Kasaba Taşları sıralaması ve "dün nasıl oynadım" (oyun geçmişinden).
  yillar-*   yıllar akar: aynı bilginin eski ve yeni yılı; "geçen yıl öyleydi, bu yıl böyle".
  sehir-*    ilçenin üstündeki küçük şehir: metro aktarması, hastane sırası, belediye başvurusu.

Kendi tohumu (ilçe tohumu + "k3"). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row

PEOPLE = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak", "Deniz", "Yusuf"]
AREAS = ["okul bahçesi", "pazar meydanı", "stadyum otoparkı", "cami avlusu", "park"]


def deprem(g, town):
    area, who = g.choice(AREAS), g.sample(PEOPLE, 3)
    ctx = (f"Deprem tatbikatı, {town}. Elektrik ve internet yok. Telefonda kayıtlı: toplanma alanı {area}; aile listesi "
           f"{', '.join(who)}; not: 'ilaçlar mutfak dolabında'.")
    k = g.randrange(3)
    if k == 0:
        return ctx, [("Nereye gitmeliyiz?", f"Kayıtlı toplanma alanın: {area}. Merdiveni kullan, asansöre binme. Yaralı varsa 112'yi "
                                             "ara; şebeke yoksa da 112'yi dene, acil arama çoğu zaman yine de geçer.")], "deprem-alan"
    if k == 1:
        return ctx, [("Haberlerde ne diyorlar, deprem kaç büyüklüğündeydi?",
                      "Şu an internet yok, haberlere bakamam ve büyüklüğü uydurmam. İnternet gelince bakarım. Şimdilik toplanma "
                      f"alanına ({area}) git.")], "deprem-yok"
    return ctx, [("Kimleri aramam gerek?", f"Aile listende {', '.join(who)} var. Şebeke yoğunsa arama yerine kısa mesaj daha çok "
                                           "geçer. İlaçlar notuna göre mutfak dolabında.")], "deprem-liste"


# 2026-12-18 (sahibin isteği: "kalıpları geliştir, farklı bakış açıları"): eski kurguda takım/hata avı 2'şer, yıllar 1,
# şehir 7 cevap kalıbıydı (kurgu.json çeşitlilik). Şimdi aynı durum farklı kişinin gözünden sorulur (Mike, Maya, Chloe,
# kasabalı; alıcı/satıcı; ilanı asan/okuyan) ve her bakışın cevabı ayrı kurulur. Sayılar ve hükümler değişmez.
ASK_PLAN = ["Plan tutarlı mı?", "Bu plan tutuyor mu?", "Bütçeyle reklam birbirini tutuyor mu?", "Panayır planında hata var mı?"]


def takim(g, town):
    budget = g.randint(10, 40) * 100
    reklam = budget * g.choice([20, 25, 30]) // 100
    cpc = g.choice([c for c in (2, 4, 5) if reklam % c == 0])  # tıklama tam sayı (eski kurguda 425 ÷ 2 denetimde atılıyordu)
    wrong = g.random() < 0.5
    used = reklam * 2 if wrong else reklam
    ctx = (f"Panayır görevi, {town}. Mike işi dağıttı. Chloe bütçe: toplam {budget} kese, reklama {reklam} kese. Maya reklam "
           f"planı: {used} kese, tıklama başı {cpc} kese.")
    view = g.choice(["kasabali", "mike", "maya", "chloe"])
    if not wrong:
        q = {"kasabali": g.choice(ASK_PLAN), "mike": "Ben Mike. Planı onaylayabilir miyim?",
             "maya": "Ben Maya. Planımı değiştirmem gerekiyor mu?", "chloe": "Ben Chloe. Ayırdığım bütçeye uyulmuş mu?"}[view]
        a = {"kasabali": f"Tutarlı: reklam bütçesi iki tarafta da {reklam} kese. {reklam} ÷ {cpc} = {reklam // cpc} tıklama bekleniyor.",
             "mike": f"Onaylayabilirsin: Chloe'nin ayırdığı ile Maya'nın planı aynı, {reklam} kese. {reklam} ÷ {cpc} = "
                     f"{reklam // cpc} tıklama beklenir; kimseye düzeltme gitmez.",
             "maya": f"Gerekmiyor: planın Chloe'nin ayırdığı {reklam} keseyle aynı. {reklam} ÷ {cpc} = {reklam // cpc} tıklama "
                     "alırsın; olduğu gibi yayına hazır.",
             "chloe": f"Uyulmuş: Maya'nın planı da {reklam} kese, bütçen aşılmıyor. {reklam} ÷ {cpc} = {reklam // cpc} tıklama "
                      "bekleniyor."}[view]
        return ctx, [(q, a)], "takim-tamam"
    fark, dogru = used - reklam, reklam // cpc
    q = {"kasabali": g.choice(ASK_PLAN), "mike": "Ben Mike. Bir yanlışlık var mı, varsa düzeltmeyi kime vereyim?",
         "maya": "Ben Maya. Planımda sorun var mı, ne yapmalıyım?", "chloe": "Ben Chloe. Bütçem aşılıyor mu?"}[view]
    a = {"kasabali": f"Tutmuyor: Chloe reklama {reklam} kese ayırdı ama Maya {used} keselik plan yaptı. Fark {fark} kese. "
                     f"Maya planı {reklam} keseye indirmeli: {reklam} ÷ {cpc} = {dogru} tıklama. Mike düzeltmeyi Maya'ya verir; "
                     "afiş ve takvim değişmez.",
         "mike": f"Var: Maya'nın planı {used} kese, Chloe'nin ayırdığı {reklam} kese; {used} − {reklam} = {fark} kese fazla. "
                 f"Düzeltmeyi Maya'ya ver: plan {reklam} keseye iner, {reklam} ÷ {cpc} = {dogru} tıklama. Chloe'nin bütçesi doğru, "
                 "ona iş düşmez.",
         "maya": f"Var: planın {used} kese ama Chloe sana {reklam} kese ayırdı, {fark} kese fazla. Planı {reklam} keseye indir: "
                 f"{reklam} ÷ {cpc} = {dogru} tıklama. Afişe ve takvime dokunma, onlar doğru.",
         "chloe": f"Aşılıyor: senin ayırdığın {reklam} kese, Maya'nın planı {used} kese; {used} − {reklam} = {fark} kese fazla. "
                  f"Senin hesabın doğru; Mike düzeltmeyi Maya'ya verir, plan {dogru} tıklamaya iner."}[view]
    return ctx, [(q, a)], "takim-hata"


def takim_takvim(g, town):
    """Luna afişe tarihi yazdı, Emma'nın takvimi başka gün diyor: zincirde kim düzeltir?"""
    day = g.randint(3, 27)
    off = g.choice([-2, -1, 1, 2])
    wrong = g.random() < 0.5
    poster = day + off if wrong else day
    ctx = (f"Panayır görevi, {town}. Emma'nın takvimi: panayır ayın {day}'sinde (gün). Luna'nın afişinde yazan gün: ayın "
           f"{poster}'i (gün).")
    view = g.choice(["kasabali", "luna", "mike"])
    q = {"kasabali": "Afişteki tarih doğru mu?", "luna": "Ben Luna. Afişimi basabilir miyim?",
         "mike": "Ben Mike. Afiş takvimle uyumlu mu?"}[view]
    if not wrong:
        a = {"kasabali": f"Doğru: afiş de takvim de ayın {day}'si diyor.",
             "luna": f"Basabilirsin: afişindeki gün ({day}) Emma'nın takvimiyle aynı.",
             "mike": f"Uyumlu: ikisi de ayın {day}'si. Basıma geçilebilir."}[view]
        return ctx, [(q, a)], "takim-takvim", [str(day)]
    g_ = abs(off)
    a = {"kasabali": f"Yanlış: takvimde panayır ayın {day}'si, afişte {poster}. {g_} gün kayma var; doğru gün Emma'nın takvimindeki "
                     f"{day}. Luna afişi düzeltmeli.",
         "luna": f"Henüz değil: afişinde {poster} yazıyor ama Emma'nın takviminde ayın {day}'si. {g_} gün fark var; afişi {day} "
                 "olarak düzelt, sonra bas.",
         "mike": f"Uyumlu değil: afiş {poster}, takvim {day}; {g_} gün fark. Takvim esas; düzeltmeyi Luna'ya ver, Emma'ya iş "
                 "düşmez."}[view]
    return ctx, [(q, a)], "takim-takvim", [str(day)]


SRC_WRONG = ["Otobüs durağına asılan kâğıt", "Mahalle grubunda dolaşan mesaj", "Komşunun söylediği", "Kahvedeki tahta"]


def hataavi(g, town):
    k = g.randrange(5)
    if k == 0:
        h, m = g.randint(6, 20), g.choice([0, 15, 30, 45])
        wrong_h = h + g.choice([-1, 1])
        src = g.choice(SRC_WRONG)
        ctx = (f"Hata avı haftası, {town}. {src}: 'ilk sefer {wrong_h:02d}:{m:02d}'. Belediyenin çizelgesi: ilk sefer "
               f"{h:02d}:{m:02d}.")
        view = g.choice(["okuyan", "asan", "yolcu"])
        q = {"okuyan": "Hangisi doğru?", "asan": "Ben o bilgiyi yaydım. Yanlış mıydı?",
             "yolcu": "Yarın ilk otobüse yetişmek istiyorum, duraka kaçta gideyim?"}[view]
        a = {"okuyan": f"Belediyenin çizelgesi resmî kayıt: ilk sefer {h:02d}:{m:02d}. {src} {abs(h - wrong_h)} saat yanlış; "
                       "bunu belediyeye bildirelim.",
             "asan": f"Evet, {abs(h - wrong_h)} saat kaymış: belediyenin çizelgesinde ilk sefer {h:02d}:{m:02d}. Düzeltmeyi aynı "
                     "yere yazarsan yanlış yayılmaz.",
             "yolcu": f"Belediyenin çizelgesine göre ilk sefer {h:02d}:{m:02d}; {src.lower()} yanlış. Birkaç dakika önce durakta "
                      "ol."}[view]
        return ctx, [(q, a)], "hataavi-saat"
    if k == 1:
        p = g.randint(5, 40) * 10
        ctx = (f"Hata avı haftası, {town}. Mesajla gelen ilan: 'pazarda bugün her şey %90 indirimli, linke tıkla, kart bilgini "
               f"gir'. Pazar yönetiminin duyurusu: bugün indirim yok, elma {p} kese.")
        view = g.choice(["okuyan", "yasli", "esnaf"])
        q = {"okuyan": "Bu indirim gerçek mi?", "yasli": "Annem bu mesajı aldı, kart bilgisini girsin mi?",
             "esnaf": "Ben pazarcıyım, müşteriler bu indirimi soruyor. Ne diyeyim?"}[view]
        a = {"okuyan": "Gerçek değil: pazar yönetiminin duyurusunda indirim yok. Kart bilgisi isteyen bağlantı dolandırıcılık "
                       "işareti; tıklama, bilgi girme. Mesajı silebilirsin.",
             "yasli": "Girmesin: pazar yönetimi bugün indirim olmadığını duyurdu. Kart bilgisi isteyen bağlantı dolandırıcılık "
                      "işareti; mesajı silsin, girdiyse hemen bankayı arasın.",
             "esnaf": f"Böyle bir indirim yok de: yönetimin duyurusunda elma {p} kese, indirim yok. Mesajdaki bağlantıya "
                      "tıklamamalarını, kart bilgisi girmemelerini söyle."}[view]
        return ctx, [(q, a)], "hataavi-sahte"
    if k == 2:
        ecz = g.sample(["Şifa", "Deva", "Hayat", "Merkez", "Güven"], 2)
        ctx = (f"Hata avı haftası, {town}. {g.choice(SRC_WRONG)}: 'bu gece nöbetçi eczane {ecz[1]}'. Eczacılar odasının "
               f"resmî listesi: bu gece nöbetçi {ecz[0]} Eczanesi.")
        q = g.choice(["Bu gece hangi eczane açık?", "Gece ilaç lazım olursa nereye gideyim?", "Nöbetçi eczane hangisi?"])
        a = g.choice([f"Resmî listeye göre bu gece {ecz[0]} Eczanesi nöbetçi. {ecz[1]} diyen bilgi yanlış; boşuna gitme.",
                      f"{ecz[0]} Eczanesi: eczacılar odasının listesi bunu söylüyor. {ecz[1]} yazan mesaj listeyle çelişiyor, "
                      "ona güvenme."])
        return ctx, [(q, a)], "hataavi-eczane", [ecz[0]]
    if k == 3:
        y = g.randint(3, 6)
        gun = g.randint(2, 27)
        ctx = (f"Hata avı haftası, {town}. Paylaşılan duyuru: 'ayın {gun}'inde su kesintisi', altında tarih {y - 1}. yıl. "
               f"Şimdi {y}. yıl. Belediyenin bu yılki duyurularında kesinti yok.")
        q = g.choice(["Su kesilecek mi?", "Bu duyuruya göre su depolayayım mı?", "Bu kesinti duyurusu güncel mi?"])
        a = g.choice([f"Bu duyuru eski: {y - 1}. yıla ait, şimdi {y}. yıl. Belediyenin bu yılki duyurularında kesinti yok; "
                      "depolamana gerek yok.",
                      f"Güncel değil. Tarihi {y - 1}. yıl, bu yıl ({y}. yıl) belediye kesinti duyurmadı. Eski duyuruyu paylaşan "
                      "kişiye de söyleyelim."])
        return ctx, [(q, a)], "hataavi-tarih", ["eski*" if "eski" in a.lower() else "güncel değil"]
    real = g.randint(120, 900)
    claim = real * g.choice([2, 3])
    ctx = (f"Hata avı haftası, {town}. Söylenti: 'dünkü panayıra {claim} kişi geldi'. Belediyenin giriş sayımı: {real} kişi.")
    q = g.choice(["Panayıra kaç kişi geldi?", "Söylenen sayı doğru mu?", "Gazeteye kaç kişi yazalım?"])
    a = (f"Belediyenin sayımı {real} kişi; söylenti {claim} diyor. {claim} ÷ {real} = {claim // real} kat abartılmış. "
         f"Yazılacak sayı {real}.")
    return ctx, [(q, a)], "hataavi-sayi"


def lig(g, town):
    ppl = g.sample(PEOPLE, 4)
    pts = {p: g.randint(5, 30) for p in ppl}
    if len(set(pts.values())) < 4:
        return None
    top = sorted(ppl, key=lambda p: -pts[p])
    me = g.choice(ppl)
    rank = top.index(me) + 1
    ctx = f"Kasaba Taşları ligi, {town}, bu hafta bölüm sayıları: " + ", ".join(f"{p} {pts[p]}" for p in ppl) + "."
    q = f"Ben {me}. Bu hafta kaçıncıyım?"
    a = (f"Sıralama: " + ", ".join(f"{i + 1}. {p} ({pts[p]})" for i, p in enumerate(top)) + f". Sen {rank}. sıradasın." +
         (f" Birinciyle aranda {pts[top[0]]} − {pts[me]} = {pts[top[0]] - pts[me]} bölüm var." if rank > 1 else " Birincisin!"))
    return ctx, [(q, a)], "lig-oyun"


ITEMS = [("ekmek", "tane"), ("otobüs bileti", "tane"), ("çay", "bardak"), ("süt", "litre"), ("yumurta", "düzine"),
         ("gazete", "tane"), ("dolmuş", "yolculuk")]


def yillar(g, town):
    y = g.randint(2, 6)
    old = g.randint(10, 30)
    new = old + g.randint(2, 10)
    item, unit = g.choice(ITEMS)
    ctx = f"{town} fiyat kayıtları: {y - 1}. yıl {item} {old} kese; {y}. yıl {item} {new} kese. Şimdi {y}. yıl."
    k = g.randrange(6)
    if k == 0:
        q = g.choice([f"{item.capitalize()} kaç kese?", f"Bu yıl {item} ne kadar?", f"{item.capitalize()} fiyatı şimdi ne?"])
        a = g.choice([f"Bu yıl ({y}. yıl) {new} kese. Geçen yıl {old} keseydi; {new} − {old} = {new - old} kese arttı. Eski fiyatı "
                      "söylersem yanıltırım.",
                      f"{new} kese; bu, {y}. yılın kaydı. Geçen yılki {old} kese artık geçmiyor: {new} − {old} = {new - old} kese "
                      "zam gelmiş."])
        return ctx, [(q, a)], "yillar-fiyat"
    if k == 1:
        q = f"Ben {item} hâlâ {old} kese diye biliyorum, doğru mu?"
        a = g.choice([f"O geçen yılın ({y - 1}. yıl) fiyatı. Bu yıl {new} kese; {new} − {old} = {new - old} kese fark var.",
                      f"Artık değil: {old} kese {y - 1}. yıldaydı. Şimdiki kayıt {new} kese, yani {new - old} kese daha pahalı."])
        return ctx, [(q, a)], "yillar-duzelt"
    if k == 2:
        q = g.choice([f"{y - 2}. yılda {item} kaç keseydi?", f"İki yıl önce {item} ne kadardı?"])
        a = g.choice([f"Kayıtlarda yalnız {y - 1}. ve {y}. yıl var; {y - 2}. yılın fiyatı kayıtta yok, uydurmam. Bildiğim: geçen yıl "
                      f"{old}, bu yıl {new} kese.",
                      f"{y - 2}. yılın kaydı elimde yok; uydurmam. Elimdeki iki kayıt: {y - 1}. yıl {old} kese, {y}. yıl {new} kese.",
                      f"Bunu bilemem: kayıtlar {y - 1}. yıldan başlıyor ({old} kese). {y - 2}. yıl için bir sayı söylersem uydurmuş olurum, "
                      "uydurmam.",
                      f"Kayıt {y - 1}. yıldan önce yok. O yılın fiyatını uydurmam; geçen yıl {old}, bu yıl {new} kese olduğunu biliyorum."])
        return ctx, [(q, a)], "yillar-yok", ["uydurmam"]
    if k == 3:
        para = new * g.randint(3, 9) + g.randint(0, new - 1)
        q = f"{para} kesem var. Bu yıl kaç {unit} {item} alırım, geçen yıl kaç alırdım?"
        kn, ko = para // new, para // old
        a = g.choice([f"Bu yıl {kn} {unit}: {kn} × {new} = {kn * new} kese, {para} − {kn * new} = {para - kn * new} kese artar. Geçen yıl "
                      f"{ko} {unit} alırdın: {ko} × {old} = {ko * old} kese. Zam yüzünden {ko} − {kn} = {ko - kn} {unit} eksik alırsın.",
                      f"{para} ÷ {new} → {kn} {unit} (bu yıl), artan {para - kn * new} kese. Geçen yılın {old} kesesiyle {para} ÷ {old} → "
                      f"{ko} {unit} alırdın. Fark {ko - kn} {unit}.",
                      f"Önce bu yıl: bir {unit} {new} kese, {kn} × {new} = {kn * new} ≤ {para}; yani {kn} {unit}. Geçen yıl {old} keseyle "
                      f"{ko} × {old} = {ko * old} ≤ {para}; {ko} {unit}. Zam sana {ko - kn} {unit} kaybettiriyor."])
        return ctx, [(q, a)], "yillar-butce"
    if k == 4:
        n = g.randint(20, 200)
        q = f"Ben satıcıyım, bu yıl {n} {unit} {item} sattım. Geçen yılın fiyatıyla satsaydım ne kadar az kazanırdım?"
        a = g.choice([f"Bu yıl {n} × {new} = {n * new} kese. Geçen yılın fiyatıyla {n} × {old} = {n * old} kese olurdu. Fark "
                      f"{n * new} − {n * old} = {n * (new - old)} kese.",
                      f"Her {unit} başına {new} − {old} = {new - old} kese fark var; {n} {unit} için {n} × {new - old} = "
                      f"{n * (new - old)} kese daha az kazanırdın.",
                      f"Eski fiyatla gelir {n} × {old} = {n * old} kese, yeni fiyatla {n} × {new} = {n * new} kese. "
                      f"Aradaki {n * (new - old)} kese zamın getirisi."])
        return ctx, [(q, a)], "yillar-satici"
    n = g.randint(2, 12)
    q = f"Haftada {n} {unit} {item} alıyorum. Zam bana haftada ne kadara patladı?"
    a = g.choice([f"Haftalık fark: {n} × ({new} − {old}) = {n} × {new - old} = {n * (new - old)} kese. Önceden {n} × {old} = {n * old}, "
                  f"şimdi {n} × {new} = {n * new} kese ödüyorsun.",
                  f"Önceden haftada {n} × {old} = {n * old} kese, şimdi {n} × {new} = {n * new} kese. Fark {n * new} − {n * old} = "
                  f"{n * (new - old)} kese.",
                  f"Bir {unit} {new - old} kese pahalandı; haftada {n} {unit} aldığına göre {n} × {new - old} = {n * (new - old)} kese "
                  "fazla ödüyorsun."])
    return ctx, [(q, a)], "yillar-hane"


def sehir(g, town):
    k = g.randrange(5)
    if k == 0:
        a, b, w = g.randint(3, 12), g.randint(3, 12), g.choice([4, 6, 8])
        ctx = f"İl merkezi metrosu: Kırmızı hat {town} Garı → Çarşı {a} dk; Çarşı'da Mavi hatta aktarma (bekleme {w} dk); Mavi hat Çarşı → Hastane {b} dk."
        q = g.choice([f"{town} Garı'ndan hastaneye metroyla kaç dakika?", "Randevuma metroyla gideceğim, yol ne kadar sürer?",
                      "Hastaneye metroyla gitsem ne kadar tutar?"])
        ans = g.choice([f"Kırmızı hat {a} dk, Çarşı'da aktarma beklemesi {w} dk, Mavi hat {b} dk: {a} + {w} + {b} = {a + w + b} dakika.",
                        f"Toplam {a} + {w} + {b} = {a + w + b} dakika: önce Kırmızı hatla Çarşı'ya ({a} dk), orada {w} dk aktarma, "
                        f"sonra Mavi hatla hastaneye ({b} dk)."])
        return ctx, [(q, ans)], "sehir-metro"
    if k == 1:
        n, per = g.randint(5, 30), g.choice([4, 5, 6])
        ctx = f"İl hastanesi, poliklinik sırası: önünde {n} kişi var, bir hasta ortalama {per} dakika sürüyor."
        q = g.choice(["Sıram ne zaman gelir?", "Dışarı çıkıp gelsem yetişir miyim, ne kadar beklerim?", "Bekleme ne kadar?"])
        ans = (f"Önünde {n} kişi, kişi başı {per} dakika: {n} × {per} = {n * per} dakika, yaklaşık {n * per // 60} saat "
               f"{n * per % 60} dakika. Bu ortalamadır, değişebilir.")
        return ctx, [(q, ans)], "sehir-sira"
    if k == 2:
        docs = g.sample(["kimlik fotokopisi", "ikametgâh belgesi", "tapu fotokopisi", "vesikalık fotoğraf", "dilekçe"], 3)
        have = docs[:2]
        ctx = f"Belediye başvurusu için gerekenler: {', '.join(docs)}. Elindekiler: {', '.join(have)}."
        q = g.choice(["Başvuruya gidebilir miyim?", "Eksiğim var mı?", "Yarın belediyeye gitsem işim olur mu?"])
        ans = g.choice([f"Henüz değil: {docs[2]} eksik. Gerekenler {len(docs)}, elindeki {len(have)}. "
                        f"{docs[2].capitalize()} tamamlanınca gidebilirsin.",
                        f"Bir eksiğin var: {docs[2]}. {len(docs)} belgeden {len(have)} tanesi elinde; onu da alınca işin olur."])
        return ctx, [(q, ans)], "sehir-basvuru"
    if k == 3:
        full = g.choice([12, 16, 20, 24])  # yüzde 25 ve 50 indirim tam kese çıksın
        pct = g.choice([25, 50])
        n = g.randint(2, 10)
        disc = full * (100 - pct) // 100
        who, me = g.choice([("öğrenci", "Öğrenciyim"), ("emekli", "Emekliyim")])
        ctx = f"İl merkezi toplu taşıma: tam bilet {full} kese; {who} bileti yüzde {pct} indirimli."
        q = f"{me}, bu ay {n} kez bineceğim. Ne öderim?"
        ans = (f"İndirimli biletin fiyatı {full} − {full * pct // 100} = {disc} kese. Bu ay {n} kez binince {n} × {disc} = "
               f"{n * disc} kese ödersin; tam biletle ödeseydin {n} × {full} = {n * full} kese olurdu.")
        return ctx, [(q, ans)], "sehir-indirim"
    m, bu, w = g.randint(15, 35), g.randint(15, 45), g.choice([5, 10])
    ctx = f"İl merkezi: Çarşı'dan stadyuma metro {m} dk (istasyona yürüme {w} dk); otobüs {bu} dk (durak kapıda)."
    q = g.choice(["Stadyuma hangisiyle daha çabuk giderim?", "Metro mu otobüs mü?"])
    tm = m + w
    if tm == bu:
        ans = f"Metro {m} + {w} = {tm} dakika, otobüs {bu} dakika: ikisi aynı. Hangisi rahatsa onu seç."
    else:
        best = "metro" if tm < bu else "otobüs"
        ans = (f"Metro yürümeyle {m} + {w} = {tm} dakika, otobüs {bu} dakika. {best.capitalize()} {abs(tm - bu)} dakika daha "
               "çabuk.")
    return ctx, [(q, ans)], "sehir-secim"


GENS = [deprem, takim, hataavi, lig, yillar, sehir, takim_takvim, hataavi, yillar, sehir]


def kasaba3_rows(d: dict, rng: random.Random | None = None, n: int = 60) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-k3")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for i in range(n):
        got = GENS[i % len(GENS)](g, g.choice(towns))
        if not got:
            continue
        ctx, turns, kind, *mark = got
        r = _row(ctx, turns, kind)
        if r:
            if mark:
                r["isaret"] = mark[0]  # sayısı Bilgi'de olan cevapta puanlanan hüküm
            out.append(r)
    return out
