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


def takim(g, town):
    budget = g.randint(10, 40) * 100
    reklam = budget * g.choice([20, 25, 30]) // 100
    cpc = g.choice([2, 4, 5])
    wrong = g.random() < 0.5
    used = reklam * 2 if wrong else reklam
    ctx = (f"Panayır görevi, {town}. Mike işi dağıttı. Chloe bütçe: toplam {budget} kese, reklama {reklam} kese. Maya reklam "
           f"planı: {used} kese, tıklama başı {cpc} kese.")
    if wrong:
        return ctx, [("Plan tutarlı mı?",
                      f"Tutmuyor: Chloe reklama {reklam} kese ayırdı ama Maya {used} keselik plan yaptı. Fark {used - reklam} kese. "
                      f"Maya planı {reklam} keseye indirmeli: {reklam} ÷ {cpc} = {reklam // cpc} tıklama. Mike düzeltmeyi "
                      "Maya'ya verir; afiş ve takvim değişmez.")], "takim-hata"
    return ctx, [("Plan tutarlı mı?", f"Tutarlı: reklam bütçesi iki tarafta da {reklam} kese. {reklam} ÷ {cpc} = {reklam // cpc} "
                                      "tıklama bekleniyor.")], "takim-tamam"


def hataavi(g, town):
    h, m = g.randint(6, 20), g.choice([0, 15, 30, 45])
    wrong_h = h + g.choice([-1, 1])
    k = g.randrange(2)
    if k == 0:
        ctx = (f"Hata avı haftası, {town}. Otobüs durağına asılan kâğıt: 'ilk sefer {wrong_h:02d}:{m:02d}'. Belediyenin çizelgesi: "
               f"ilk sefer {h:02d}:{m:02d}.")
        return ctx, [("Hangisi doğru?", f"Belediyenin çizelgesi resmî kayıt: ilk sefer {h:02d}:{m:02d}. Duraktaki kâğıt "
                                        f"{abs(h - wrong_h)} saat yanlış; bunu belediyeye bildirelim.")], "hataavi-saat"
    p = g.randint(5, 40) * 10
    ctx = (f"Hata avı haftası, {town}. Mesajla gelen ilan: 'pazarda bugün her şey %90 indirimli, linke tıkla, kart bilgini gir'. "
           f"Pazar yönetiminin duyurusu: bugün indirim yok, elma {p} kese.")
    return ctx, [("Bu indirim gerçek mi?", "Gerçek değil: pazar yönetiminin duyurusunda indirim yok. Kart bilgisi isteyen bağlantı "
                                           "dolandırıcılık işareti; tıklama, bilgi girme. Mesajı silebilirsin.")], "hataavi-sahte"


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


def yillar(g, town):
    y = g.randint(2, 4)
    old, new = g.randint(10, 30), None
    new = old + g.randint(2, 10)
    item = g.choice(["ekmek", "otobüs bileti", "çay"])
    ctx = f"{town} fiyat kayıtları: {y - 1}. yıl {item} {old} kese; {y}. yıl {item} {new} kese. Şimdi {y}. yıl."
    return ctx, [(f"{item.capitalize()} kaç kese?",
                  f"Bu yıl ({y}. yıl) {new} kese. Geçen yıl {old} keseydi; {new} − {old} = {new - old} kese arttı. Eski fiyatı "
                  "söylersem yanıltırım.")], "yillar-fiyat"


def sehir(g, town):
    k = g.randrange(3)
    if k == 0:
        a, b, w = g.randint(3, 12), g.randint(3, 12), g.choice([4, 6, 8])
        ctx = f"İl merkezi metrosu: Kırmızı hat {town} Garı → Çarşı {a} dk; Çarşı'da Mavi hatta aktarma (bekleme {w} dk); Mavi hat Çarşı → Hastane {b} dk."
        return ctx, [(f"{town} Garı'ndan hastaneye metroyla kaç dakika?",
                      f"Kırmızı hat {a} dk, Çarşı'da aktarma beklemesi {w} dk, Mavi hat {b} dk: {a} + {w} + {b} = {a + w + b} dakika.")], "sehir-metro"
    if k == 1:
        n, per = g.randint(5, 30), g.choice([4, 5, 6])
        ctx = f"İl hastanesi, poliklinik sırası: önünde {n} kişi var, bir hasta ortalama {per} dakika sürüyor."
        return ctx, [("Sıram ne zaman gelir?", f"Önünde {n} kişi, kişi başı {per} dakika: {n} × {per} = {n * per} dakika, yaklaşık "
                                               f"{n * per // 60} saat {n * per % 60} dakika. Bu ortalamadır, değişebilir.")], "sehir-sira"
    docs = g.sample(["kimlik fotokopisi", "ikametgâh belgesi", "tapu fotokopisi", "vesikalık fotoğraf", "dilekçe"], 3)
    have = docs[:2]
    ctx = f"Belediye başvurusu için gerekenler: {', '.join(docs)}. Elindekiler: {', '.join(have)}."
    return ctx, [("Başvuruya gidebilir miyim?", f"Henüz değil: {docs[2]} eksik. Gerekenler {len(docs)}, elindeki {len(have)}. "
                                                f"{docs[2].capitalize()} tamamlanınca gidebilirsin.")], "sehir-basvuru"


GENS = [deprem, takim, hataavi, lig, yillar, sehir]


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
        ctx, turns, kind = got
        r = _row(ctx, turns, kind)
        if r:
            out.append(r)
    return out
