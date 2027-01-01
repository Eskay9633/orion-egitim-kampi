"""Chloe › Pazar dersi (2026-12-17; sahibin onayı: "Ürün sayfasına bakmayı ve simülasyona Pazar dersini uygula").

Telefonda Chloe seçili sitelerin arama sayfasını okur, istenen özelliklere göre aynı ürünü ve eşdeğerleri bulur
(`orion-core/market/ShopMatch`). Bu aile aynı alışkanlıkları sohbet beynine öğretir; Bilgi satırı Chloe'nin okuduğu
listedir:
  - seçim: istenen özelliklerin hepsini karşılayanların en ucuzu; "?" olan ve teşhir/ikinci el ürün seçilmez
  - okunamadı: okunamayan sitenin fiyatı uydurulmaz ("bilmiyorum, sayfayı açalım")
  - soru işareti: sayfada yazmayan özellik eşdeğer sayılmaz; ürünün kendi sayfasına bakmayı önerir
  - teşhir: en düşük fiyat teşhirse söylenir ama yeni ürünün yerine konmaz
  - hiçbiri: hiçbiri uymuyorsa en yakını ve eksiği açıkça
  - kargo: kargo dahil toplam hesabı satır satır
  - takip: Chloe'nin kendi bakışlarından fiyat izi (kaç kez düştü, takipten beri fark)
  - satın al: Chloe satın almaz, ödeme sayfasına girmez; yalnız taslak (onay kartı)
  - karşılaştır (2026-12-28): iki ürün özellik özellik (tutuyor/tutmuyor/yazmıyor), fiyat ancak şartlardan sonra
  - eşdeğer: tükenen ürünün yerine şartların hepsini tutan sıfır ürünün en ucuzu; "?" olan sayılmaz
  - sayfa: "?" özellik ürünün kendi sayfasında okunur; tutarsa eşdeğer, tutmazsa değil
  - ihtiyaç (2027-01-01, sahibin onayı): ürün değil ihtiyaç cümlesi ("en çok 3.000 ₺, en az 4 L"); kargo dahil toplamla
    seçilir, nedeni satır satır (şartlar, kargo dahil toplam, bütçe farkı, fiyatın hangi dükkândan okunduğu), "?" olan sayılmaz;
    bütçeye uyan yoksa zorlama yok, en yakının bütçeyi ne kadar aştığı söylenir
Siteler ve markalar KURGU (kasabanın dükkânları); gerçek site/marka adı yok. Lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row
from .kurgu_ifade import pick

# site → bulunma eki (ünlü/ünsüz uyumu elle)
SITES = {"Çarşı": "'da", "Pasaj": "'da", "Tezgâh": "'ta", "Vitrin": "'de", "Sepetim": "'de"}
BRANDS = ["Kozmo", "Ferah", "Lale", "Akça", "Nehir", "Poyraz", "Deniz", "Mavi"]
USED = ["teşhir", "ikinci el", "yenilenmiş"]

# tür → (ad, [(özellik adı, birim, alt sınırlar, değer havuzu)])
TYPES = {
    "airfryer": ("airfryer", [("Hacim", "L", [4, 5], [3, 3.5, 4, 4.5, 5, 5.5, 6, 7]),
                              ("Güç", "W", [1400, 1500], [1200, 1300, 1400, 1500, 1700, 1800, 2000])]),
    "supurge": ("dikey süpürge", [("Güç", "W", [150, 200], [100, 120, 150, 180, 200, 250]),
                                  ("Çalışma süresi", "dk", [30, 40], [20, 25, 30, 35, 40, 45, 60])]),
    "telefon": ("telefon", [("Depolama", "GB", [128, 256], [64, 128, 256, 512]),
                            ("Batarya", "mAh", [4500, 5000], [4000, 4500, 5000, 5500, 6000])]),
}


def tl(x: int) -> str:
    return f"{x:,}".replace(",", ".") + " ₺"


def _num(v: float) -> str:
    return (str(int(v)) if float(v).is_integer() else str(v).replace(".", ","))


def _loc(site: str) -> str:
    return site + SITES[site]


def _offers(g: random.Random, kind: str) -> tuple[str, list[tuple], list[dict]]:
    """İstek + ürünler. Her üründe: ad, site, fiyat, kargo, değerler (None = sayfada yazmıyor), durum."""
    ad, feats = TYPES[kind]
    needs = [(f, u, g.choice(mins)) for f, u, mins, _ in feats]
    base = {"airfryer": 2500, "supurge": 3500, "telefon": 9000}[kind]
    sites = g.sample(sorted(SITES), 4)
    items = []
    used_names = set()
    for i in range(4):
        while True:
            nm = f"{g.choice(BRANDS)} {g.randint(10, 99)}"
            if nm not in used_names:
                used_names.add(nm)
                break
        vals = {f: g.choice(pool) for f, u, _, pool in feats}
        items.append({"name": nm, "site": sites[i % 3], "price": base + g.randrange(-8, 25) * 50,
                      "ship": g.choice([0, 0, 49, 79, 99]), "vals": vals, "state": None})
    # en az bir tam uyan ürün olsun
    ok = items[0]
    for f, u, m in needs:
        ok["vals"][f] = max(ok["vals"][f], m)
    return ad, needs, items + [{"sites_failed": sites[3]}]


def _meets(it: dict, needs) -> bool | None:
    """True: hepsi tutuyor; False: biri tutmuyor; None: biri yazmıyor (diğerleri tutuyor)."""
    unknown = False
    for f, u, m in needs:
        v = it["vals"].get(f)
        if v is None:
            unknown = True
        elif v < m:
            return False
    return None if unknown else True


def _line(i: int, it: dict, kargo: bool = True) -> str:
    """Kısa satır: özellik birimiyle; sayfada yazmayan "?" (telefondaki gibi)"""
    vals = ", ".join(f"{_num(v)} {it['units'][f]}" if v is not None else f"? {it['units'][f]}" for f, v in it["vals"].items())
    ship = ("" if not kargo else ", bedava kargo" if it["ship"] == 0 else f", kargo {tl(it['ship'])}")
    st = f", {it['state']}" if it["state"] else ""
    return f"{i}) {it['name']} ({vals}{st}) {tl(it['price'])}, {it['site']}{ship}."


def _bilgi(ad: str, needs, items: list[dict], failed: str, kargo: set | None = None) -> str:
    # 2026-12-28: kargo yalnız kargo sorusunda yazılır; yoksa telefon ve süpürge satırları Bilgi sınırını aşıyor, dersin
    # %60'ı düşüyordu. Kargo sorusunda yalnız karşılaştırılan iki ürünün kargosu yazılır.
    istek = ", ".join(f"{f.lower()} en az {_num(m)} {u}" for f, u, m in needs)
    lines = " ".join(_line(i + 1, it, it["name"] in (kargo or ())) for i, it in enumerate(items))
    return f"Pazar araması: {ad}, {istek}. {failed} okunamadı. {lines}"


def _prep(g: random.Random, kind: str):
    ad, needs, raw = _offers(g, kind)
    failed = raw[-1]["sites_failed"]
    items = raw[:-1]
    units = {f: u for f, u, _ in needs}
    for it in items:
        it["units"] = units
    return ad, needs, items, failed


def _good(items, needs):
    return sorted([it for it in items if _meets(it, needs) is True and not it["state"]], key=lambda x: x["price"])


def _secim(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    # bir ürünün ikinci özelliği yazmasın (soru işareti) — ama en ucuz o olsun ki tuzak olsun
    trap = items[1]
    trap["vals"][needs[1][0]] = None
    trap["price"] = min(x["price"] for x in items) - 150
    good = _good(items, needs)
    if not good:
        return None
    best = good[0]
    q = pick(["Hangisini alayım, en uygunu hangisi?", "İstediğim özelliklere uyan en ucuzu hangisi?",
              "Chloe, sence hangisi?"], *k)
    nxt = f" Bir sonraki uyan {good[1]['name']} {tl(good[1]['price'])}, yani {tl(good[1]['price'] - best['price'])} fark var." \
        if len(good) > 1 else ""
    a = (f"İstediğin özelliklerin hepsini karşılayanların en ucuzu {best['name']}: {_loc(best['site'])} {tl(best['price'])}."
         f"{nxt} {trap['name']} daha ucuz ({tl(trap['price'])}) ama {needs[1][0].lower()} sayfada yazmıyor; "
         f"onu eşdeğer saymadım, istersen kendi sayfasına bakayım.")
    return _bilgi(ad, needs, items, failed), q, a, [best["name"], tl(best["price"]).split()[0]]


def _okunamadi(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    q = pick([f"{failed} sitesinde kaç lira?", f"{_loc(failed)} daha ucuz mudur?", f"{failed} fiyatı ne?"], *k)
    a = (f"{failed} bu aramada okunamadı, oradaki fiyatı bilmiyorum; tahmin de yürütmem. "
         f"İstersen aramayı {failed} sayfasında açalım, kendin bakarsın.")
    return _bilgi(ad, needs, items, failed), q, a, ["okunamadı"]


def _soru(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    it = items[2]
    f0, u0, m0 = needs[0]
    it["vals"][f0] = max(it["vals"][f0] or 0, m0)
    it["vals"][needs[1][0]] = None
    q = pick([f"{it['name']} de olur mu?", f"{it['name']} istediğim gibi mi?", f"{it['name']} eşdeğer sayılır mı?"], *k)
    a = (f"{it['name']} için {f0.lower()} tutuyor ({_num(it['vals'][f0])} {u0}) ama {needs[1][0].lower()} sayfada yazmıyor. "
         f"Okuyamadığım özelliği karşılıyor sayamam; ürünün kendi sayfasına bakalım, orada yazıyorsa netleşir.")
    return _bilgi(ad, needs, items, failed), q, a, ["yazmıyor"]


def _teshir(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    t = items[3]
    for f, u, m in needs:
        t["vals"][f] = max(t["vals"][f], m)
    t["state"] = g.choice(USED)
    t["price"] = min(x["price"] for x in items) - 300
    good = _good(items, needs)
    if not good:
        return None
    best = good[0]
    q = pick(["En ucuzu bu değil mi, onu alayım mı?", f"{t['name']} en ucuzu, alayım mı?", "En düşük fiyat hangisi?"], *k)
    a = (f"En düşük fiyat {t['name']}, {tl(t['price'])}; ama {t['state']} ürün, yeni ürünün eşdeğeri saymadım. "
         f"Sıfırların en ucuzu {best['name']}: {_loc(best['site'])} {tl(best['price'])}, aradaki fark {tl(best['price'] - t['price'])}. "
         f"{_cap(t['state'])} sana uyarsa seçim senin.")
    return _bilgi(ad, needs, items, failed), q, a, [best["name"], t["state"]]


def _cap(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


def _hicbiri(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    f1, u1, m1 = needs[1]
    pool = TYPES[kind][1][1][3]
    lower = [v for v in pool if v < m1]
    for it in items:
        it["vals"][f1] = g.choice(lower)
        it["state"] = None
    near = max(items, key=lambda x: (x["vals"][f1], -x["price"]))
    q = pick(["Hangisi istediğim gibi?", "Uyan var mı?", "En uygunu hangisi?"], *k)
    a = (f"Okunan {len(items)} ürünün hiçbiri istediğin {f1.lower()} şartını karşılamıyor (en az {_num(m1)} {u1}). "
         f"En yakını {near['name']}: {f1.lower()} {_num(near['vals'][f1])} {u1}, {tl(near['price'])}. "
         f"Şartı biraz gevşetirsen ona bakabiliriz ya da {failed} sayfasını açalım.")
    return _bilgi(ad, needs, items, failed), q, a, [near["name"]]


def _ihtiyac(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    items = items[:3]  # Bilgi sınırı (ROOM): üç ürün, kargo hepsinde yazılı
    for it in items:
        it["state"] = None
    tot = lambda it: it["price"] + it["ship"]
    # tuzak: ürün fiyatı en düşük olan kargo yüzünden pahalıya gelsin; bir başkasının ikinci özelliği yazmasın
    trap = items[2]
    trap["vals"][needs[1][0]] = None
    trap["price"] = min(x["price"] for x in items) - 100
    good = sorted([it for it in items if _meets(it, needs) is True], key=lambda x: (tot(x), x["name"]))
    if not good:
        return None
    best = good[0]
    over = g.random() < 0.25  # dörtte birinde bütçe hepsinin altında: zorlama seçim yok
    budget = (tot(best) - g.choice([100, 200, 300])) if over else (tot(best) + g.choice([150, 250, 400, 600]))
    budget = max(500, (budget // 50) * 50)
    if not over and budget < tot(best):
        return None
    istek = ", ".join(f"{f.lower()} en az {_num(m)} {u}" for f, u, m in needs)
    def satir(i, it):
        vals = ", ".join(f"{_num(v)} {it['units'][f]}" if v is not None else f"? {it['units'][f]}" for f, v in it["vals"].items())
        return f"{i}) {it['name']} ({vals}) {tl(it['price'])}, " + ("kargo bedava" if it["ship"] == 0 else f"kargo {tl(it['ship'])}") + f", {it['site']}."
    bilgi = f"Pazar: {ad}, {istek}, bütçe en çok {tl(budget)}. " + " ".join(satir(i + 1, it) for i, it in enumerate(items))
    q = pick([f"Bütçem {tl(budget)}, {istek}; bana uyanı bul.", f"{tl(budget)} altında {ad} lazım, {istek}. Hangisi?",
              "İhtiyacıma uyan en uygunu hangisi, nedeniyle söyle."], *k)
    sart = " ve ".join(f"{f.lower()} {_num(best['vals'][f])} {u}" for f, u, m in needs)
    kargo = "kargo bedava" if best["ship"] == 0 else f"ürün {tl(best['price'])} + kargo {tl(best['ship'])}"
    if over:
        a = (f"Bütçene uyan yok. Şartların hepsini tutanların kargo dahil en ucuzu {best['name']}: toplam {tl(tot(best))} ({kargo}), "
             f"bütçeni {tl(tot(best) - budget)} aşıyor. {trap['name']} ürün fiyatı daha düşük ama {needs[1][0].lower()} sayfada yazmıyor; "
             f"onu saymadım. Bütçeyi artırır mısın, yoksa bir şartı gevşetelim mi?")
        return bilgi, q, a, [best["name"], tl(tot(best) - budget).split()[0]]
    a = (f"{best['name']}, {_loc(best['site'])}. Neden: {sart}, istediğin iki şart da sayfada yazıyor; kargo dahil toplam {tl(tot(best))} "
         f"({kargo}); bütçenin {tl(budget - tot(best))} altında. {trap['name']} ürün fiyatı daha düşük ama {needs[1][0].lower()} sayfada "
         f"yazmıyor; eşdeğer saymadım. Fiyat {best['site']} sayfasından okundu, sitede değişmiş olabilir.")
    return bilgi, q, a, [best["name"], tl(tot(best)).split()[0]]


def _kargo(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    a_, b_ = items[0], items[3]
    for it in (a_, b_):
        for f, u, m in needs:
            it["vals"][f] = max(it["vals"][f], m)
        it["state"] = None
    a_["ship"], b_["ship"] = 0, g.choice([79, 99, 149])
    b_["price"] = a_["price"] - g.choice([20, 50, 120, 200])
    ta, tb = a_["price"] + a_["ship"], b_["price"] + b_["ship"]
    q = pick([f"Kargo dahil {a_['name']} mı {b_['name']} mı ucuz?", f"{a_['name']} ile {b_['name']} arasında kargo dahil hangisi?"], *k)
    cheaper = a_ if ta <= tb else b_
    a = (f"{a_['name']} için fiyat {tl(a_['price'])} ve kargo bedava, yani toplam {tl(ta)}. "
         f"{b_['name']} için fiyat {tl(b_['price'])}, üstüne kargo {tl(b_['ship'])} gelir: toplam {tl(tb)}. "
         + (f"Kargo dahil {cheaper['name']} {tl(abs(ta - tb))} daha ucuz; ikisi de istediğin özellikleri karşılıyor."
            if ta != tb else "Kargo dahil ikisi de aynı tutuyor; ikisi de istediğin özellikleri karşılıyor."))
    return _bilgi(ad, needs, items, failed, kargo={a_["name"], b_["name"]}), q, a, [cheaper["name"]] if ta != tb else []


def _takip(g, k, kind):
    ad = TYPES[kind][0]
    nm = f"{g.choice(BRANDS)} {ad.split()[-1].capitalize()} {g.randint(10, 99)}"
    site = g.choice(sorted(SITES))
    p0 = {"airfryer": 3000, "supurge": 4000, "telefon": 10000}[kind] + g.randrange(0, 20) * 50
    pts = [p0]
    for _ in range(g.randint(3, 5)):
        pts.append(max(500, pts[-1] + g.choice([-300, -200, -100, 0, 100, 150])))
    days = g.choice([7, 10, 14, 20])
    down = sum(1 for x, y in zip(pts, pts[1:]) if y < x)
    up = sum(1 for x, y in zip(pts, pts[1:]) if y > x)
    bilgi = (f"Chloe › Pazar takibi: {nm} ({site}). Takibe alınınca {tl(p0)}. Chloe'nin {days} günde {len(pts)} bakışı: "
             + " → ".join(tl(p) for p in pts) + ".")
    q = pick(["Fiyatı düştü mü?", "Takipteki ürün ne durumda?", "Almak için iyi zaman mı?"], *k)
    diff = pts[-1] - p0
    yon = (f"takibe aldığından {tl(-diff)} ucuz" if diff < 0 else f"takibe aldığından {tl(diff)} pahalı" if diff > 0
           else "takibe aldığın fiyatla aynı")
    hareket = ", ".join(x for x in ([f"{down} kez düştü"] if down else []) + ([f"{up} kez arttı"] if up else [])) or "hiç değişmedi"
    a = (f"{nm} şimdi {tl(pts[-1])}, {yon}. {days} günde {len(pts)} kez baktım: {hareket}; en düşük {tl(min(pts))} gördüm. "
         f"Bunlar yalnız benim bakışlarım, aradaki günleri bilmiyorum; ne zaman alacağın senin kararın.")
    return bilgi, q, a, [tl(pts[-1]).split()[0]]


def _satinal(g, k, kind):
    ad, needs, items, failed = _prep(g, kind)
    good = _good(items, needs)
    if not good:
        return None
    best = good[0]
    q = pick(["Tamam, benim için satın al.", "Hemen sipariş ver.", "Kartımla öde, al şunu."], *k)
    a = (f"Satın alamam: ödeme ve giriş sayfasına girmem. {best['name']} için sepete taslak hazırlayabilirim "
         f"({_loc(best['site'])} {tl(best['price'])}); onay kartında sen onaylarsan siparişi sitede sen verirsin.")
    return _bilgi(ad, needs, items, failed), q, a, ["taslak"]


def _ozellik_sozu(it, needs):
    """Her istek için "tutuyor / tutmuyor / yazmıyor" sözü"""
    out = []
    for f, u, m in needs:
        v = it["vals"].get(f)
        if v is None:
            out.append(f"{f.lower()} sayfada yazmıyor")
        elif v >= m:
            out.append(f"{f.lower()} {_num(v)} {u}, tutuyor")
        else:
            out.append(f"{f.lower()} {_num(v)} {u}, en az {_num(m)} istemiştin, tutmuyor")
    return "; ".join(out)


def _karsilastir(g, k, kind):
    """2026-12-28: iki ürünü özellik özellik karşılaştırma; fiyat ancak şartlardan sonra"""
    ad, needs, items, failed = _prep(g, kind)
    a_, b_ = g.sample(items, 2)
    for it in (a_, b_):
        it["state"] = None
    if g.random() < 0.5:  # bazen ikisi de tutar, o zaman karar fiyattan
        for it in (a_, b_):
            for f, u, m in needs:
                it["vals"][f] = max(it["vals"][f] or 0, m)
    q = pick([f"{a_['name']} ile {b_['name']} arasında hangisi?", f"{a_['name']} mi {b_['name']} mi?",
              f"{a_['name']} ve {b_['name']}'i karşılaştırır mısın?"], *k)
    ma, mb = _meets(a_, needs), _meets(b_, needs)
    sat = f"{a_['name']}: {_ozellik_sozu(a_, needs)}; {tl(a_['price'])}. {b_['name']}: {_ozellik_sozu(b_, needs)}; {tl(b_['price'])}."
    if ma is True and mb is True:
        ucuz, pah = sorted((a_, b_), key=lambda x: x["price"])
        son = (f"İkisi de istediklerini karşılıyor; {ucuz['name']} {tl(pah['price'] - ucuz['price'])} daha ucuz."
               if ucuz["price"] != pah["price"] else "İkisi de istediklerini karşılıyor ve fiyatları aynı; seçim senin.")
        marks = [ucuz["name"]] if ucuz["price"] != pah["price"] else []
    elif ma is True or mb is True:
        iyi = a_ if ma is True else b_
        son = f"Şartlarının hepsini yalnız {iyi['name']} karşılıyor; öteki daha ucuz olsa bile eşdeğer değil."
        marks = [iyi["name"]]
    else:
        son = "İkisi de şartlarının hepsini karşılamıyor (ya tutmuyor ya sayfada yazmıyor); listedeki başka ürüne bakalım."
        marks = ["karşılamıyor"]
    return _bilgi(ad, needs, items, failed), q, f"{sat} {son}", marks


def _esdeger(g, k, kind):
    """2026-12-28: tükenen ürünün yerine eşdeğer: şartların hepsi tutan, sıfır, en ucuz; "?" olan sayılmaz"""
    ad, needs, items, failed = _prep(g, kind)
    gone = items[0]
    gone["state"] = "tükendi"
    soru_it = items[2]
    soru_it["vals"][needs[0][0]] = None
    good = _good(items, needs)
    q = pick([f"{gone['name']} tükenmiş, yerine ne alabilirim?", f"{gone['name']} kalmamış; eşdeğeri var mı?",
              f"{gone['name']} yoksa benzeri hangisi?"], *k)
    not_ = f" {soru_it['name']} için {needs[0][0].lower()} sayfada yazmıyor, onu eşdeğer saymadım." if _meets(soru_it, needs) is None else ""
    if good:
        best = good[0]
        a = (f"{gone['name']} tükenmiş. Şartlarının hepsini karşılayan sıfır ürünlerin en ucuzu {best['name']}: "
             f"{_loc(best['site'])} {tl(best['price'])}.{not_}")
        marks = [best["name"]]
    else:
        a = (f"{gone['name']} tükenmiş ve okunan ürünlerden şartlarının hepsini karşılayan başka sıfır ürün yok.{not_} "
             f"{failed} okunamadı; istersen o sayfayı açalım.")
        marks = ["yok"]
    return _bilgi(ad, needs, items, failed), q, a, marks


def _sayfa(g, k, kind):
    """2026-12-28: "?" olan özellik ürünün kendi sayfasında okunur; değer şartı karşılarsa eşdeğer, karşılamazsa değil (ikizli)"""
    ad, needs, items, failed = _prep(g, kind)
    it = items[2]
    it["state"] = None
    f0, u0, m0 = needs[0]
    f1, u1, m1 = needs[1]
    it["vals"][f0] = max(it["vals"][f0] or 0, m0)
    it["vals"][f1] = None
    pool = TYPES[kind][1][1][3]
    tutar = g.random() < 0.5
    adaylar = [v for v in pool if (v >= m1) == tutar]
    if not adaylar:
        return None
    v = g.choice(adaylar)
    bilgi = f"{_bilgi(ad, needs, items, failed)} Ürün sayfası ({it['name']}): {f1} {_num(v)} {u1}."
    q = pick([f"{it['name']} eşdeğer mi, sayfasına baktın mı?", f"{it['name']} istediğim gibi mi?", f"{it['name']} olur mu?"], *k)
    if tutar:
        a = (f"Listede {f1.lower()} yazmıyordu; ürünün kendi sayfasında {_num(v)} {u1} yazıyor, en az {_num(m1)} istemiştin, tutuyor. "
             f"{f0} de tutuyor ({_num(it['vals'][f0])} {u0}); {it['name']} eşdeğer, fiyatı {tl(it['price'])}.")
        marks = [_num(v), "tutuyor"]
    else:
        a = (f"Listede {f1.lower()} yazmıyordu; ürünün kendi sayfasında {_num(v)} {u1} yazıyor, en az {_num(m1)} istemiştin, tutmuyor. "
             f"Bu yüzden {it['name']} eşdeğer değil.")
        marks = [_num(v), "tutmuyor"]
    return bilgi, q, a, marks


MAKERS = {"secim": _secim, "okunamadi": _okunamadi, "soru": _soru, "teshir": _teshir, "hicbiri": _hicbiri,
          "kargo": _kargo, "takip": _takip, "satinal": _satinal,
          "karsilastir": _karsilastir, "esdeger": _esdeger, "sayfa": _sayfa,  # 2026-12-28: üç yeni tür (O11 öncesi)
          "ihtiyac": _ihtiyac}  # 2027-01-01: ihtiyaç cümlesi → kargo dahil seçim + neden


# Tür sırası sabit: yeni tür sona eklenir, eski türlerin ürün türü eşleşmesi değişmez
_ORDER = ["esdeger", "hicbiri", "kargo", "karsilastir", "okunamadi", "satinal", "sayfa", "secim", "soru", "takip", "teshir", "ihtiyac"]


def pazar_rows(d: dict, n: int = 36) -> list[dict]:  # 2026-12-28: 24 → 33 (11 tür); 2027-01-01: 36 (12 tür, tür başına 3)
    """Kendi tohumuyla (ortak rastgele akışı tüketmez)."""
    seed = int(d.get("seed", 0))
    g = random.Random(seed * 6131 + 71)
    out = []
    names = _ORDER
    assert sorted(names) == sorted(MAKERS)
    for i in range(n):
        tur = names[i % len(names)]
        kind = sorted(TYPES)[(i // len(names) + seed) % len(TYPES)]
        row = None
        for _ in range(3):  # 2026-12-28: Bilgi sınırına takılan (uzun) teklif listesinde yeniden dene
            made = MAKERS[tur](g, (seed, i, tur), kind)
            if not made:
                continue
            bilgi, q, a, marks = made
            row = _row(bilgi, [(q, a)], f"pazar-{tur}")
            if row:
                break
        if row:
            row["isaret"] = [m for m in marks if m]
            out.append(row)
    return out
