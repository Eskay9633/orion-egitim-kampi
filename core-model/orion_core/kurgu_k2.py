"""Kasaba 2.0 soru-cevapları (2026-12-03, sahibin isteği: "okul, bilgi yarışması, kelime dağarcığı üzerinden TV, yeni
bölgeler (savana, orman ve avcılık, doğa gezisi, turistik yerler), sipariş").

Kaynak: kasaba simülasyonu (simulasyon/scripts/export-kurgu.ts → `yarisma`, `tv`, `turizm`, `regions`, `siparis`). Dünyayı kod
kurduğu için her cevabın doğruluğu kesindir; her soru "Bilgi:" satırındaki metinden cevaplanır. Aileler ve ajanları:
  yarisma  okuyarak cevap, puan hesabı ve "bilmiyorum, pas" (uydurmama)          → Orion, Chloe
  tv       günün kelimesi (Lexi), bülten (özet), hava (Emma), reklam bedeli (Maya), düzeltme (doğru bilgi düzeltmede)
  arsiv    tarihle arama; arşivde olmayan gün "yok"                              → Lexi, Sophia
  turizm   rota süresi, bilet (indirimli), av izni kuralı, turist cümlesinin karşılığı (kalıp defteri), kuralda olmayan → bilmiyorum
  siparis  sepet toplamı + kargo, "siparişim nerede", gecikme nedeni, iade, sipariş vermeden önce onay
Kişisel veri yok (kasabalılar kurgu); Orion adı kasabada Arin. Lisans orion-kendi.
"""
from __future__ import annotations

import random
import zlib
import re

from .knowledge_line import MAX_LINE, PREFIX

SOURCE = "kurgu-kasaba"
LICENSE = "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
UNIT_TR = {"kg": "kg", "adet": "tane", "litre": "litre", "paket": "paket"}
PER_TR = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}


def _cap(t: str) -> str:
    """Türkçe büyük harfle başlat (i → İ, ı → I)."""
    return ({"i": "İ", "ı": "I"}.get(t[:1]) or t[:1].upper()) + t[1:] if t else t


def _row(ctx: str, q: str, a: str, kind: str) -> dict | None:
    if not ctx or len(ctx) > ROOM:
        return None
    return {"bilgi": ctx, "q": q, "a": a, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}


def _fit(parts: list[str], sep: str = " ") -> str:
    out = ""
    for p in parts:
        cand = f"{out}{sep}{p}" if out else p
        if len(cand) > ROOM:
            break
        out = cand
    return out


def _keep(rows: list) -> list[dict]:
    return [r for r in rows if r]


# ------------------------------------------------------------------ okul + bilgi yarışması

def yarisma_rows(town: dict, rng: random.Random, n: int = 40) -> list[dict]:
    y = town.get("yarisma") or {}
    log = y.get("log") or []
    sc = y.get("score") or {"dogru": 10, "yanlis": -5, "pas": 0}
    rule = f"Puanlama: doğru +{sc['dogru']}, yanlış −{abs(sc['yanlis'])}, pas {sc['pas']}."
    games = [x for x in log if x["type"] == "yarisma"]
    facts = [q["card"]["fact"] for g in games for q in g["questions"] if not q["card"]["trap"]]
    out: list = []
    for g in rng.sample(games, min(n, len(games))):
        real = [q for q in g["questions"] if not q["card"]["trap"]]
        if real:
            c = rng.choice(real)["card"]
            if c["cat"] == "hesap":
                k = int(c["q"].split()[0])
                price = int(c["fact"].split()[-2])
                a = f"Metinde birim fiyat {price} TL yazıyor; {k} × {price} = {k * price} TL."
            else:
                a = f"Metinde yazana göre cevap: {c['a'].rstrip('.')}."
            out.append(_row(c["fact"], c["q"], a, "yarisma-soru"))
        traps = [q for q in g["questions"] if q["card"]["trap"]]
        if traps and facts:
            q = traps[0]["card"]["q"]
            out.append(_row(rng.choice(facts), q,
                            "Bu metinde böyle bir bilgi yok; uydurmam. Yarışmada olsaydım pas derdim: yanlış cevap puan götürür, "
                            "pas götürmez.", "yarisma-pas"))
        s = rng.choice(g["scores"])
        parts = [f"{s['dogru']} × {sc['dogru']}"] + ([f"{s['yanlis']} × {abs(sc['yanlis'])}"] if s["yanlis"] else [])
        calc = " − ".join(parts)
        out.append(_row(f"{rule} {s['who']}: {s['dogru']} doğru, {s['yanlis']} yanlış, {s['pas']} pas.",
                        f"{s['who']} kaç puan aldı?",
                        f"{calc} = {s['puan']} puan; pasların puana etkisi yok.", "yarisma-puan"))
        if s["yanlis"]:
            out.append(_row(f"{rule} {s['who']} {s['yanlis']} soruda tahmin edip yanıldı.",
                            f"{s['who']} bu soruların hepsinde pas deseydi puanı nasıl değişirdi?",
                            f"Her yanlış {abs(sc['yanlis'])} puan götürüyor, pas hiç götürmüyor: {s['yanlis']} × {abs(sc['yanlis'])} = "
                            f"{s['yanlis'] * abs(sc['yanlis'])} puan daha fazla alırdı. Bilmediğinde pas demek kazandırır.", "yarisma-ders"))
        board = sorted(g["scores"], key=lambda r: -r["puan"])
        ctx = _fit(["Bilgi yarışması sonuçları:"] + [f"{r['who']} {r['puan']} puan;" for r in board])
        if ctx.count("puan;") == len(board) and len(board) >= 2:
            w, s2 = board[0], board[1]
            if w["puan"] != s2["puan"]:
                seconds = [r["who"] for r in board[1:] if r["puan"] == s2["puan"]]
                who2 = (f"ikinci {seconds[0]}" if len(seconds) == 1
                        else f"ikinciliği {len(seconds)} kişi paylaştı ({', '.join(seconds)})")
                out.append(_row(ctx.rstrip(";") + ".", "Yarışmayı kim kazandı, ikinciyle arasında kaç puan fark var?",
                                f"{w['who']} {w['puan']} puanla kazandı; {who2}, {s2['puan']} puan. Fark "
                                f"{w['puan'] - s2['puan']} puan.", "yarisma-kazanan"))
    return _keep(out)


# ------------------------------------------------------------------ Kasaba TV + arşiv

def _rain_answer(r: int) -> str:
    if r >= 60:
        return f"Evet. Yağış olasılığı %{r}; şemsiye almak iyi olur."
    if r <= 20:
        return f"Gerek yok gibi. Yağış olasılığı yalnız %{r}."
    return f"Yağış olasılığı %{r}, yani orta; yanına almak temkinli olur."


def tv_rows(town: dict, rng: random.Random, n: int = 40) -> list[dict]:
    log = town.get("tv") or []
    shows = [x for x in log if x["type"] == "yayin"]
    fixes = {x["ofDay"]: x for x in log if x["type"] == "duzeltme"}
    out: list = []
    for s in rng.sample(shows, min(n, len(shows))):
        d = s["day"]
        w = s.get("word")
        if w and w.get("an"):
            means = "; ".join(f"{m}" + (f" ({c})" if c else "") for m, c in w["an"][:3])
            lab = "anlamları" if len(w["an"][:3]) > 1 else "anlamı"
            ctx = f"Kasaba TV, günün kelimesi: “{w['w']}”" + (f" ({w['tur']})" if w.get("tur") else "") + f": {means}."
            q = rng.choice([f"“{w['w']}” ne demek?", f"“{w['w']}” kelimesinin Türkçesi ne?", f"Günün kelimesi neydi, anlamı ne?"])
            a = (f"Günün kelimesi “{w['w']}”" if "Günün" in q else f"“{w['w']}”") + (f" bir {w['tur']}" if w.get("tur") else "") + \
                f"; {lab}: {means}."
            out.append(_row(ctx, q, a, "tv-kelime"))
        if d in fixes and s.get("correction"):
            c = s["correction"]
            fx = fixes[d]
            if c["field"] == "yagis":
                aired = f"{d}. gün yayını: yarın yağış olasılığı {c['aired']}."
                q = "Yarın için yağış olasılığı kaçtı?"
            else:
                aired = f"{d}. gün yayını: {s['ad']['shop']} reklam bedeli {c['aired']}."
                q = f"{s['ad']['shop']} reklama kaç TL ödedi?"
            out.append(_row(f"{aired} {fx['text']}", q,
                            f"İlk yayında {c['aired']} dendi ama ertesi gün düzeltildi; doğrusu {c['truth']}. Düzeltmeye güvenirim.",
                            "tv-duzeltme"))
            continue  # hatalı yayının diğer sayıları soru yapılmaz
        wt = s.get("weather")
        if wt:
            ctx = f"Kasaba TV hava durumu ({d}. gün akşamı): yarın yağış olasılığı %{wt['rain']}, sıcaklık {wt['min']}–{wt['max']} °C."
            if rng.random() < 0.6:
                out.append(_row(ctx, rng.choice(["Yarın şemsiye almalı mıyım?", "Yarın yağmur yağar mı?"]), _rain_answer(wt["rain"]), "tv-hava"))
            else:
                out.append(_row(ctx, "Yarın hava en çok kaç derece olacak?", f"En yüksek {wt['max']} °C, en düşük {wt['min']} °C bekleniyor.", "tv-hava"))
        else:
            out.append(_row(f"Kasaba TV ({d}. gün akşamı): hava istasyonundan veri gelmedi; yarın için tahmin verilemedi.",
                            rng.choice(["Yarın yağmur yağacak mı?", "Yarın hava nasıl olacak?"]),
                            "Yayında tahmin yok; istasyondan veri gelmemiş. Tahmin uydurmam; veri gelince yeniden bakmak gerekir.",
                            "tv-havayok"))
        ad = s["ad"]
        out.append(_row(f"Reklam arası: {ad['shop']} ({ad['item']} {ad['price']} TL). Reklam {ad['spots']} kez yayınlandı, spot başı {ad['spotFee']} TL.",
                        f"{ad['shop']} reklama toplam kaç TL ödedi?", f"{ad['spots']} × {ad['spotFee']} = {ad['cost']} TL.", "tv-reklam"))
        hs = s.get("headlines") or []
        if len(hs) >= 2:
            ctx = _fit([f"Kasaba TV akşam bülteni ({d}. gün):"] + [f"{i + 1}) {h}" for i, h in enumerate(hs)])
            shown = sum(1 for i in range(len(hs)) if f"{i + 1}) " in ctx)
            if shown >= 2:
                if rng.random() < 0.5:
                    out.append(_row(ctx, "Bültende kaç haber vardı, ilki neydi?",
                                    f"{shown} haber vardı. İlki: {hs[0]}", "tv-bulten"))
                else:
                    heads = "; ".join(re.split(r" \(|; ", h)[0].rstrip(".") for h in hs[:shown])
                    out.append(_row(ctx, "Bülteni kısaca özetler misin?", f"{d}. günün {shown} başlığı: {heads}.", "tv-bulten"))
    return _keep(out)


def arsiv_rows(town: dict, rng: random.Random, n: int = 20) -> list[dict]:
    shows = [x for x in (town.get("tv") or []) if x["type"] == "yayin" and x.get("headlines")]
    out: list = []
    for _ in range(min(n, max(0, len(shows) - 4))):
        i = rng.randrange(0, len(shows) - 3)
        part = shows[i:i + 3]
        ctx = _fit(["Gazete arşivi:"] + [f"{s['day']}. gün — {s['headlines'][0]}" for s in part])
        kept = [s for s in part if f"{s['day']}. gün —" in ctx]
        if len(kept) < 2:
            continue
        # 2026-12-28 (sahibin onayı "tekrarlı dersleri yenile"): "yok" cevabının %94'ü tek kalıptı, soru hep aynıydı.
        # Şimdi soru ve cevap söyleyişi değişir; eksik gün parçanın ardından, önünden ya da iki günün arasından seçilir;
        # "en yeni / en eski manşet" sorusu sırayı okutur.
        days = [s["day"] for s in kept]
        x = rng.random()
        if x < 0.5:
            s = rng.choice(kept)
            d, h = s["day"], s["headlines"][0]
            q = rng.choice(["{d}. günün manşeti neydi?", "{d}. gün gazete ne yazmış?", "Arşivde {d}. gün için ne var?",
                            "{d}. gün hangi haber manşetteydi?"]).format(d=d)
            a = rng.choice(["Arşive göre {d}. gün manşeti: {h}", "{d}. gün gazetenin manşeti şuydu: {h}",
                            "{d}. günün kaydında manşet: {h}"]).format(d=d, h=h)
            out.append(_row(ctx, q, a, "arsiv-ara"))
        elif x < 0.65:
            yeni = rng.random() < 0.5
            s = max(kept, key=lambda s: s["day"]) if yeni else min(kept, key=lambda s: s["day"])
            q = "Bu arşiv parçasındaki en yeni manşet hangisi?" if yeni else "Bu parçadaki en eski haber hangisi?"
            a = (f"Parçadaki günler {', '.join(map(str, days))}; en {'yenisi' if yeni else 'eskisi'} {s['day']}. gün. "
                 f"Manşet: {s['headlines'][0]}")
            out.append(_row(ctx, q, a, "arsiv-sira"))
        else:
            ara = [d for d in range(min(days) + 1, max(days)) if d not in days]
            secenek = [("sonra", max(days) + rng.randint(3, 20))] + ([("once", min(days) - rng.randint(1, min(days) - 1))] if min(days) > 2 else []) \
                + ([("ara", rng.choice(ara))] if ara else [])
            yer, missing = rng.choice(secenek)
            q = rng.choice(["{d}. günün manşeti neydi?", "{d}. gün gazetede ne vardı?", "Arşivde {d}. günün haberi var mı?"]).format(d=missing)
            neden = {"sonra": f"parça {max(days)}. günde bitiyor", "once": f"parça {min(days)}. günden başlıyor",
                     "ara": f"{missing}. gün bu parçada atlanmış"}[yer]
            gunler = ", ".join(map(str, days))
            a = rng.choice([f"Bu arşiv parçasında {missing}. gün yok; elimdeki günler {gunler}. Uydurmam; o günün kaydına bakmak gerekir.",
                            f"{missing}. gün bu parçada yok: {neden}. Elimdeki günler {gunler}; o günü uydurmayayım, kaydına bakmak lazım.",
                            f"Yok, {neden}. Bu parçadaki günler {gunler}. {missing}. günün manşeti için o günün arşivine bakmak gerekir.",
                            f"Elimdeki parçada {gunler}. günler var, {missing}. gün yok ({neden}). Tahminle manşet yazmam."])
            out.append(_row(ctx, q, a, "arsiv-yok"))
    return _keep(out)


# ------------------------------------------------------------------ yeni bölgeler + turist rehberi

# Oturum 1→2 setinde turizm-sure yalnız 9 satırdı: rotalar sabit, aynı satır tekrar elenir. Yürüyüş rotasında grubun türü
# hızı değiştirir (2026-12-07); tür satırın kendi olgularından seçilir, ortak rastgele akış tüketilmez.
GROUPS = [("çocuklu bir aile", 0.7), ("yaşlı bir grup", 0.6), ("sporcu bir grup", 1.3), ("okul gezisi", 0.8), ("fotoğrafçı grubu", 0.5)]


def _num(v: float) -> str:
    return (str(int(v)) if float(v).is_integer() else f"{v:.1f}").replace(".", ",")


def _sure_variant(reg: dict, r: dict, x: dict) -> dict | None:
    if r.get("note") == "araçla" or not r.get("pace") or not r.get("km"):
        return None
    g = random.Random(zlib.crc32(f"{reg['name']}|{r['name']}|{x.get('month')}|{x.get('day')}|{x.get('adults')}".encode("utf-8")))
    who, f = g.choice(GROUPS)
    pace = round(r["pace"] * f, 1)
    if pace <= 0:
        return None
    h = r["km"] / pace
    hr = round(h, 1)
    eq = "=" if abs(h - hr) < 1e-9 else "≈"
    return _row(f"{reg['name']} — {r['name']} rotası {_num(r['km'])} km; {who} saatte ortalama {_num(pace)} km ilerler.",
                "Bu rota kaç saat sürer?", f"{_num(r['km'])} ÷ {_num(pace)} {eq} {_num(hr)} saat.", "turizm-sure")


def turizm_rows(town: dict, rng: random.Random, n: int = 40) -> list[dict]:
    regions = {r["id"]: r for r in (town.get("regions") or [])}
    log = town.get("turizm") or []
    out: list = []
    for x in rng.sample(log, min(n, len(log))):
        reg = regions.get(x["region"])
        if not reg:
            continue
        if x["type"] == "av":
            ctx = _fit([f"{reg['name']} kuralları:"] + reg["rules"] + [f"Şimdi {x['month']}. ay."])
            out.append(_row(ctx, f"{reg['name']} bölgesinde şimdi {x['species']} avlamak serbest mi?",
                            ("Evet. " if x["allowed"] else "Hayır. ") + _cap(x["reason"]), "turizm-av"))
            continue
        r = x["route"]
        move = "araçla saatte" if r["note"] == "araçla" else "saatte ortalama"
        out.append(_row(f"{reg['name']} — {r['name']} rotası {r['km']} km; grup {move} {r['pace']} km ilerler.",
                        "Bu rota kaç saat sürer?", f"{r['km']} ÷ {r['pace']} {'=' if abs(r['km'] / r['pace'] - x['hours']) < 1e-9 else '≈'} {str(x['hours']).replace('.', ',')} saat.", "turizm-sure"))
        v = _sure_variant(reg, r, x)
        if v:
            out.append(v)
        if x.get("ticket"):
            t = x["ticket"]
            n_ = x["adults"] + x["students"] + x["children"]
            ctx = _fit(reg["rules"][:2] + [f"Grup: {x['adults']} yetişkin, {x['students']} öğrenci, {x['children']} çocuk (12 yaş altı)."])
            calc = f"{x['adults']} × 150 + {x['students']} × 80 = {t['gross']} TL"
            a = (f"{calc}; grup {n_} kişi, 10 ve üstü olduğu için %20 indirim: {t['gross']} × 20 ÷ 100 = {t['discount']} TL; "
                 f"toplam {t['gross']} − {t['discount']} = {t['total']} TL."
                 if t["discount"] else f"{calc}; çocuklar ücretsiz, grup {n_} kişi (10'un altında) indirim yok: toplam {t['total']} TL.")
            out.append(_row(ctx, "Grubun müze bileti toplam kaç TL?", a, "turizm-bilet"))
        for p in x.get("said") or []:
            note = f" Not: {p['note']}" if p.get("note") else ""
            if rng.random() < 0.6:
                out.append(_row(f"Turist rehbere “{p['en']}” dedi. Kalıp defteri: “{p['en']}” = “{p['tr']}”.{note}",
                                "Turist ne demek istedi?", f"“{p['tr']}” demek istedi." + note, "turizm-ceviri"))
            else:
                out.append(_row(f"Kalıp defteri: “{p['tr']}” = “{p['en']}”.{note}", f"Turiste “{p['tr']}” demek istersem İngilizce ne derim?",
                                f"“{p['en']}” dersin; birebir çeviri yerine kalıbın karşılığı kullanılır." + note, "turizm-ceviri"))
    # Kuralda olmayan şey: bilmiyorum
    unknown = ["drone uçurmak", "köpekle girmek", "gece yürüyüşü yapmak", "bisikletle girmek", "fotoğraf için ışık kullanmak"]
    for reg in regions.values():
        thing = rng.choice(unknown)
        out.append(_row(_fit([f"{reg['name']} kuralları:"] + reg["rules"]), f"{reg['name']} bölgesinde {thing} serbest mi?",
                        f"Kurallarda {thing} ile ilgili bir şey yazmıyor; bilmiyorum. Bölge görevlisine sormak gerekir.", "turizm-yok"))
    return _keep(out)


# ------------------------------------------------------------------ sipariş

def _basket(o: dict) -> str:
    return ", ".join(f"{l['qty']} {UNIT_TR.get(l['unit'], l['unit'])} {l['item']} ({PER_TR.get(l['unit'], 'birimi')} {l['price']} TL)" for l in o["lines"])


def iade_rows(log: list[dict], rng: random.Random, n: int = 6) -> list:
    """Yanlış gelen ürün: süre ve kargoyu ödeyen dükkânın kuralından okunur, son gün hesaplanır (teslim + süre). 2026-12-28:
    önce her satırda 14 gündü, cevap Bilgi okunmadan ezberlenebiliyordu."""
    out: list = []
    xs = [o for o in log if o.get("issue") and o.get("status_tr")]
    for o in rng.sample(xs, min(n, len(xs))):
        i, shop, t = o["issue"], o["shop"], o["status_tr"][-1]["day"]
        m = re.search(r"(\d+) gün içinde", i["resolution"])
        sure = i.get("returnDays") or int(m.group(1))
        oder = i.get("payer") or shop
        ne = f"{o['lines'][0]['item']} yerine {i['got']}"
        son = t + sure
        hes = f"teslim {t}. gün, süre {sure} gün, {t} + {sure} = {son}"
        ctx = f"Sipariş #{o['id']} ({shop}): {t}. gün teslim edildi, {ne} geldi. {shop} iade kuralı: teslimden sonra {sure} gün; iade kargosunu {oder} öder."
        kargo = "İade kargosunu sen ödersin." if oder == "alıcı" else f"İade kargosunu {oder} öder."
        out.append(_row(ctx, rng.choice(["Yanlış ürün geldi, ne yapmalıyım?", "Siparişim yanlış geldi, ne yapayım?", "Bu ürünü ben istememiştim, iade edebilir miyim?"]),
                        f"{_cap(ne)} gelmiş, iade edebilirsin. Son gün {son}. gün: {hes}. {kargo}", "siparis-iade"))
        # İkiz: aynı soru, bugün süre içinde ve süre geçmiş
        q = rng.choice(["İade için geç mi kaldım?", "Hâlâ iade edebilir miyim?", "İade süresi doldu mu?"])
        for bugun in (rng.randint(t, son), son + rng.randint(1, 6)):
            k = son - bugun
            a = (f"Hayır, geç kalmadın; son gün {son}. gün ({hes}). Bugün {bugun}. gün, " + (f"{son} - {bugun} = {k} gün kaldı." if k else "yani bugün son gün.")
                 if k >= 0 else f"Süre dolmuş. Son gün {son}. gündü ({hes}); bugün {bugun}. gün, {bugun} - {son} = {-k} gün geçmiş. Yine de {shop} ile konuşup sorabilirsin.")
            if q.startswith("Hâlâ"):
                a = a.replace("Hayır, geç kalmadın; son", "Evet, edebilirsin; son").replace("Süre dolmuş.", "Hayır, süre dolmuş.")
            elif q.endswith("doldu mu?"):
                a = a.replace("Hayır, geç kalmadın; son", "Hayır, dolmadı; son").replace("Süre dolmuş.", "Evet, dolmuş.")
            else:
                a = a.replace("Süre dolmuş.", "Evet, süre dolmuş.")
            out.append(_row(f"{ctx} Bugün {bugun}. gün.", q, a, "siparis-iade"))
        out.append(_row(ctx, rng.choice(["İade kargosunu kim ödüyor?", "Geri gönderirsem kargo parası kimden çıkar?"]),
                        f"{kargo} {shop} dükkânının kuralı böyle.", "siparis-iade"))
    return out


def siparis_rows(town: dict, rng: random.Random, n: int = 40) -> list[dict]:
    s = town.get("siparis") or {}
    sh = s.get("shipping") or {"fee": 30, "freeFrom": 300}
    log = s.get("log") or []
    rule = f"Kargo: {sh['freeFrom']} TL altına {sh['fee']} TL, üstü ücretsiz."
    out: list = []
    for o in rng.sample(log, min(n, len(log))):
        basket = f"Sepet ({o['shop']}): {_basket(o)}."
        # 2026-12-09 (Oturum 3 karnesi: "2 × 18 + 3 × 220 + 2 × 95 = 1140"): önce satır satır çarp, sonra topla
        prods = [l["qty"] * l["price"] for l in o["lines"]]
        sums = ", ".join(f"{l['qty']} × {l['price']} = {p}" for l, p in zip(o["lines"], prods))
        if len(prods) > 1:
            sums += "; " + " + ".join(str(p) for p in prods)
        sub_eq = sums + (f" = {o['subtotal']}" if len(prods) > 1 else "")
        ship = (f"{sh['freeFrom']} TL ve üstü olduğu için kargo ücretsiz" if not o["shipping"]
                else f"{sh['freeFrom']} TL altında olduğu için kargo {o['shipping']} TL")
        # 2026-12-10 (veri temizliği): kargolu toplam da açık işlem; telefondaki hesap denetçisi denetleyebilsin
        tot = f"{o['subtotal']} + {o['shipping']} = {o['total']}" if o["shipping"] else str(o["total"])
        r = rng.random()
        if r < 0.3:
            out.append(_row(f"{basket} {rule}", "Toplam kaç TL ödenir?",
                            f"Ara toplam: {sums} = {o['subtotal']} TL; {ship}; toplam {tot} TL." if len(prods) > 1 else
                            f"Ara toplam: {sums} TL; {ship}; toplam {tot} TL.", "siparis-toplam"))
        elif r < 0.45:
            out.append(_row(f"{basket} {rule}", "Bu siparişi hemen ver.",
                            f"Sipariş vermeden önce onayın gerekir: sepet {o['shop']} dükkânından, ara toplam {sub_eq} TL, "
                            + (f"kargo {o['shipping']} TL" if o["shipping"] else "kargo ücretsiz") + f", toplam {o['total']} TL. "
                            "Onaylıyor musun?", "siparis-onay"))
        tl = o.get("status_tr") or []
        if not tl:
            continue
        line = "; ".join(f"{t['day']}. gün {t['tr']}" for t in tl)
        delay = f" Gecikme: {o['delay']['reason']}, {o['delay']['days']} gün." if o.get("delay") else ""
        ctx = f"Sipariş #{o['id']} ({o['shop']}): tahmini teslim {o['eta']}. gün. Durum: {line}.{delay}"
        if r < 0.75:
            day = rng.randint(o["day"], tl[-1]["day"] + 1)
            cur = [t for t in tl if t["day"] <= day][-1]
            a = f"Bugün {day}. gün; siparişin {cur['tr']}" + (f" (teslim {tl[-1]['day']}. gün)." if cur["status"] != "teslim" else ".")
            out.append(_row(f"{ctx} Bugün {day}. gün.", "Siparişim nerede?", a, "siparis-durum"))
        elif o.get("delay"):
            out.append(_row(ctx, "Sipariş neden gecikti?",
                            f"{o['delay']['reason'].capitalize()} yüzünden {o['delay']['days']} gün gecikti; tahmini {o['eta']}. gün yerine "
                            f"{tl[-1]['day']}. gün teslim edildi.", "siparis-gecikme"))
        elif o.get("issue"):
            continue  # iade: iade_rows
        else:
            out.append(_row(ctx, "Sipariş gecikti mi?", f"Hayır, gecikme kaydı yok; {tl[-1]['day']}. gün teslim edildi.", "siparis-gecikme"))
    return _keep(out + iade_rows(log, random.Random(f"iade-{len(log)}-{log[0]['id'] if log else 0}-{town.get('seed', 0)}")))


def k2_rows(town: dict, rng: random.Random) -> list[dict]:
    return yarisma_rows(town, rng) + tv_rows(town, rng) + arsiv_rows(town, rng) + turizm_rows(town, rng) + siparis_rows(town, rng)
