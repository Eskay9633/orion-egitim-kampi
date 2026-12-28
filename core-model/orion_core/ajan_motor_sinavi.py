"""Ajan Motor Sınavı: 16 ajana kendi alanından 120'şer soru (önce 100; sahibin kararı 2026-12-10: en az 120) (2026-12-10; sahibin isteği: "agentlara özel her birine farklı
farklı kendi özelliklerinde 100 problem ... bunları çözerken kendi motorlarını kullanmaları lazım").

Çıktı: shared/core-model/ajan-motor-sinavi.jsonl. Her satır:
  agent   ajan kimliği (shared/self/ajanlar.json)
  src     Türkçe istek (uçtan uca: anlama → ajanın motoru → cevap). Kod ekibinde yok (motor doğrudan çağrılır).
  cmd     ajanın kullanması gereken komut; "gold" o komutun makine dili hâli (sınavın kendisi doğru mu diye bu çalıştırılır)
  expect  cevapta (ve motor sonucunda) geçmesi gereken parçalar; hepsi motorun hesabından bağımsız olarak burada KODLA bulunur
  fix     sahte araç verisi (arama sonucu, mesaj, sayfa, haber, fiyat)
  motor   "sandbox": Leo / Nora / Iris kod kutusunda (CodeSandbox) çalıştırır: code, input, tests

Puanlama `orion-core` AjanMotorSinaviTest'te: doğru = istenen komut çalıştı VE beklenenlerin hepsi cevapta. Motor
çağrılmadan verilen doğru cevap 0 puandır. Sınav cümleleri eğitime girmez (datagen çiti: bu dosyanın cümleleri).
Çalıştırma: cd core-model && python -m orion_core.ajan_motor_sinavi ../shared/core-model/ajan-motor-sinavi.jsonl
"""
from __future__ import annotations

import json
import random
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

N = 120  # ajan başına soru (sahibin kararı 2026-12-10: en az 120)
NOW_H, NOW_M = 12, 0  # FakeTools saati: 24 Ekim 2026 12:00 (cumartesi)


def tr_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _item(agent, src, cmd, args, expect, fix=None, **kw):
    return {"agent": agent, "src": src, "cmd": cmd, "gold": {"cmd": cmd, "args": args}, "expect": expect,
            **({"fix": fix} if fix else {}), **kw}


# ------------------------------------------------------------------ Chloe: hesap ve sipariş

ITEMS = [("elma", "kg", 30), ("ekmek", "adet", 12), ("süt", "litre", 35), ("peynir", "kg", 240), ("yumurta", "koli", 90),
         ("domates", "kg", 25), ("çay", "paket", 110), ("deterjan", "adet", 150), ("pirinç", "kg", 60), ("zeytin", "kg", 180)]


def chloe(g: random.Random):
    out = []
    while len(out) < N // 2:
        a, b, c = g.randint(2, 60), g.randint(2, 40), g.randint(1, 99)
        form = g.randrange(4)
        if form == 0:
            e, v = f"{a}*{b}+{c}", a * b + c
        elif form == 1:
            e, v = f"({a}+{b})*{c % 9 + 2}", (a + b) * (c % 9 + 2)
        elif form == 2:
            d = g.randint(2, 9)
            e, v = f"({a * d}+{b * d})/{d}", a + b
        else:
            e, v = f"{a * b}-{c}", a * b - c
        src = g.choice([f"hesapla {e}", f"{e} kaç eder", f"{e} işleminin sonucu ne", f"şunu hesapla: {e}"])
        out.append(_item("chloe", src, "calc.eval", {"expr": e}, [f"= {v}"]))
    while len(out) < N:
        lines = g.sample(ITEMS, g.randint(2, 3))
        qs = [g.randint(1, 5) for _ in lines]
        ship = g.choice([0, 30, 40, 50])
        tot = sum(q * p for q, (_, _, p) in zip(qs, lines)) + ship
        body = ", ".join(f"{q} {u} {n} {p} tl" for q, (n, u, p) in zip(qs, lines))
        tail = f", kargo {ship} tl" if ship else ""
        src = g.choice([f"sipariş taslağı hazırla: {body}{tail}", f"sepet hesapla: {body}{tail}",
                        f"sipariş listesi oluştur: {body}{tail}"])
        args = {"items": body, **({"ship": ship} if ship else {})}
        out.append(_item("chloe", src, "order.prepare", args, [f"toplam {tr_int(tot)} ₺"]))
    return out


# ------------------------------------------------------------------ Luna: renk ve okunurluk

def _lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def _lum(h: str) -> float:
    r, gg, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _lin(r) + 0.7152 * _lin(gg) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> str:
    x, y = _lum(a), _lum(b)
    r = (max(x, y) + 0.05) / (min(x, y) + 0.05)
    return str(Decimal(repr(r)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)).replace(".", ",")


def luna(g: random.Random):
    out = []
    while len(out) < N:
        fg, bg = (f"#{g.randrange(256 ** 3):06X}" for _ in range(2))
        if fg == bg:
            continue
        src = g.choice([f"{fg} ve {bg} kontrast", f"{fg} yazı {bg} zemin kontrastı", f"{fg} ile {bg} okunur mu kontrast",
                        f"yazı rengi {fg}, zemin {bg}: kontrast ne"])
        out.append(_item("luna", src, "design.colors", {"colors": [fg, bg]}, [f"{contrast(fg, bg)}:1"]))
    return out


# ------------------------------------------------------------------ Maya: reklam bütçesi ve metin

def maya(g: random.Random):
    out = []
    while len(out) < N * 7 // 10:
        cpc = g.choice([1, 2, 4, 5, 8, 10])
        clicks = g.randint(1, 40) * 100
        budget = clicks * cpc
        conv = g.choice([0, 1, 2, 5])
        price = g.choice([150, 300, 500])
        if conv:
            src = g.choice([f"reklam bütçesi {budget} tl, tıklama başı {cpc} tl, dönüşüm %{conv}, ürün fiyatı {price} tl",
                            f"{budget} TL bütçe, tıklama başı {cpc} TL, dönüşüm oranı %{conv}, ürün {price} TL: kaç satış olur"])
            exp = [f"{tr_int(clicks)} tıklama", f"{tr_int(clicks * conv // 100)} tanesi"]
            args = {"budget": budget, "cpc": str(cpc), "conv": str(conv), "price": price}
        else:
            src = g.choice([f"{budget} TL bütçeyle tıklama başı {cpc} TL ise kaç tıklama alırım",
                            f"reklama {budget} tl bütçe ayırdım, tıklama başı {cpc} tl, kaç tıklama eder"])
            exp, args = [f"{tr_int(clicks)} tıklama"], {"budget": budget, "cpc": str(cpc)}
        out.append(_item("maya", src, "ad.budget", args, exp))
    prod = ["kahve", "ayakkabı", "kitap", "kurs", "çanta", "bisiklet"]
    extra = "Kasabanın en sevilen dükkânından, özenle seçilmiş ürünler ve hızlı teslimat seni bekliyor"
    while len(out) < N:  # Google açıklama sınırı 90 karakter: uzun metin düzeltilir, kısa metin uygun
        p_ = g.choice(prod)
        long = g.random() < 0.5
        text = f"{p_.capitalize()} kampanyası başladı" + (f": {extra}, bu hafta sonuna kadar indirimli fiyatlarla." if long else ", hemen gel.")
        src = g.choice([f"reklam metnini kontrol et: {text}", f"şu reklamı denetle: {text}"])
        out.append(_item("maya", src, "ad.check", {"text": text, "platform": "google"},
                         ["Düzeltilecek" if len(text) > 90 else "uygun"]))
    return out


# ------------------------------------------------------------------ Grace: sayfa içi SEO

def grace(g: random.Random):
    out = []
    words = ["kahve", "çay", "pansiyon", "fırın", "kırtasiye", "bisiklet", "çiçek", "kitap"]
    while len(out) < N:
        kw = g.choice(words)
        host = f"{kw.replace('ç', 'c').replace('ı', 'i')}{g.randint(1, 999)}.com"
        title = g.choice([kw.capitalize(), f"{kw.capitalize()} | En taze {kw} burada, kasabanın en iyi {kw} dükkânı"])
        page = (f"<html><head><title>{title}</title></head><body><h1>{kw}</h1><p>{kw} " + "metin " * g.randint(20, 400) +
                "</p></body></html>")
        src = g.choice([f"https://{host} sitesinin seo denetimini yap, anahtar kelime: {kw}", f"seo denetle https://{host}",
                        f"https://{host} için SEO puanı nedir"])
        args = {"url": f"https://{host}", **({"keyword": kw} if "anahtar" in src else {})}
        out.append(_item("grace", src, "seo.audit", args, [host, "SEO puanı"], {"page": page}))
    return out


# ------------------------------------------------------------------ EkBot: fiyat ve alarm

COINS = [("bitcoin", "BTC"), ("ethereum", "ETH"), ("solana", "SOL"), ("ripple", "XRP"), ("cardano", "ADA")]


def ekbot(g: random.Random):
    out = []
    while len(out) < N * 6 // 10:
        name, sym = g.choice(COINS)
        price = g.randint(1, 99) * 1000 if sym in ("BTC", "ETH") else g.randint(1, 900)
        d = g.choice(["altına", "üstüne"])
        verb = "inerse" if d == "altına" else "çıkarsa"
        src = g.choice([f"{name} {price} doların {d} {verb} haber ver", f"{name} {price} dolar {'altına inince' if d == 'altına' else 'üstüne çıkınca'} bildir"])
        args = {"coin": name, "price": price, "direction": "below" if d == "altına" else "above", "currency": "usd"}
        out.append(_item("ekbot", src, "market.alert", args, [f"{tr_int(price)} $"]))
    while len(out) < N:
        name, sym = g.choice(COINS)
        p = g.randint(2, 4000) * 1000
        src = g.choice([f"{name} kaç lira", f"{name} fiyatı ne", f"{name} şu an ne kadar"])
        fix = {"quotes": [{"symbol": sym, "name": name, "price": p, "change": round(g.uniform(-9, 9), 1), "currency": "try"}]}
        out.append(_item("ekbot", src, "market.crypto", {"coin": name, "currency": "try"}, [sym, tr_int(p)], fix))
    return out


# ------------------------------------------------------------------ Emma: hatırlatıcı, sayaç, takvim, not

def emma(g: random.Random):
    out = []
    jobs = ["ilaç", "çamaşır", "su iç", "anneyi ara", "faturayı öde", "toplantı", "dişçi", "kargo"]
    while len(out) < N:
        k = len(out) % 5
        job = g.choice(jobs)
        if k == 0:
            m = g.choice([10, 15, 20, 30, 45, 90])
            t = NOW_H * 60 + NOW_M + m
            src = g.choice([f"{m} dakika sonra {job} hatırlat", f"{m} dakika sonra bana {job} diye hatırlat"])
            out.append(_item("emma", src, "reminder.set", {"at": f"+{m}m", "text": job}, [f"{t // 60:02d}:{t % 60:02d}"]))
        elif k == 1:
            h, mm = g.randint(7, 22), g.choice([0, 15, 30, 45])
            src = g.choice([f"yarın {h:02d}:{mm:02d}'da {job} hatırlat", f"yarın saat {h:02d}:{mm:02d} {job} hatırlat"])
            out.append(_item("emma", src, "reminder.set", {"at": f"d+1@{h:02d}:{mm:02d}", "text": job}, ["yarın", f"{h:02d}:{mm:02d}"]))
        elif k == 2:
            m = g.randint(2, 90)
            src = g.choice([f"{m} dakikalık sayaç kur", f"{m} dakika zamanlayıcı başlat", f"{m} dakikaya sayaç kur"])
            out.append(_item("emma", src, "timer.start", {"minutes": m}, [f"{m} dakika"]))
        elif k == 3:
            day, dn, code = g.choice([("pazartesi", "26 Ekim", "mon"), ("salı", "27 Ekim", "tue"), ("çarşamba", "28 Ekim", "wed"),
                                      ("perşembe", "29 Ekim", "thu"), ("cuma", "30 Ekim", "fri")])
            h = g.randint(9, 18)
            src = g.choice([f"takvime ekle {day} {h:02d}:00 {job}", f"{day} saat {h:02d}:00'a {job} ekle takvime"])
            out.append(_item("emma", src, "calendar.add", {"title": job, "start": f"{code}@{h:02d}:00"}, [dn, f"{h:02d}:00"]))
        else:
            txt = g.choice(["süt bitti", "kapıcıya 200 lira", "kitabı iade et", "bahçeyi sula", "Ali'nin doğum günü cuma"])
            src = g.choice([f"not al: {txt}", f"şunu not et: {txt}"])
            out.append(_item("emma", src, "note.write", {"text": txt}, ["not"]))
    return out


# ------------------------------------------------------------------ Zoe: gelen kutusu

NAMES = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak"]


def zoe(g: random.Random):
    out = []
    texts = ["Akşam geliyor musun?", "Yarın toplantı kaçta?", "Kargo geldi mi?", "Bana döner misin?", "Fatura ödendi mi?"]
    while len(out) < N:
        k = g.randint(1, 4)
        who = g.sample(NAMES, k)
        msgs = [{"contact": w, "text": g.choice(texts), "hours_ago": g.randint(1, 30), "from_me": False} for w in who]
        msgs += [{"contact": g.choice([n for n in NAMES if n not in who]), "text": "Tamam, görüşürüz.", "hours_ago": 3, "from_me": True}]
        src = g.choice(["cevap bekleyen mesajlar", "kimler cevap bekliyor", "bekleyen mesajlarım var mı", "cevap bekleyen mesajları göster",
                        "kime cevap vermedim", "cevapsız kalan mesajlar hangileri", "bana yazıp da cevap bekleyenler kim",
                        "mesajlarda bekleyen var mı", "kimlere dönmem lazım", "cevap vermediğim kişiler", "bekleyen yazışmaları göster",
                        "kim benden cevap bekliyor", "dönüş yapmadığım mesajlar", "mesaj kutumda bekleyen kim var"])
        out.append(_item("zoe", src, "msg.inbox", {"waiting": True}, [f"{k} kişi cevap bekliyor"] + who, {"msgs": msgs}))
    return out


# ------------------------------------------------------------------ Sophia: internette arama

# 2026-12-28 (Codex R21b denetimi): gerçek kurum/site adına uydurma sayfa numarası eklenmez; alan adları kurgu (.example, RFC 2606)
TOPICS = [("deprem çantası", "Deprem çantasında neler olmalı", "afetrehberi.example"), ("ekşi maya", "Ekşi maya nasıl yapılır", "mutfakdefteri.example"),
          ("kara delik", "Kara delik nedir", "bilimsozlugu.example"), ("domates fidesi", "Domates fidesi dikimi", "bahcerehberi.example"),
          ("pil ömrü", "Telefon pil ömrünü uzatmanın yolları", "teknolojidefteri.example"), ("kedi aşısı", "Kedi aşı takvimi", "patirehberi.example"),
          ("zeytinyağı saklama", "Zeytinyağı nasıl saklanır", "bahcerehberi.example"), ("bisiklet bakımı", "Bisiklet bakımı adım adım", "bisikletkulubu.example"),
          ("güneş paneli", "Evde güneş paneli kurulumu", "enerjirehberi.example"), ("kış lastiği", "Kış lastiği ne zaman takılır", "yolrehberi.example"),
          ("ekmek mayası", "Ev ekmeği için maya oranı", "mutfakdefteri.example"), ("balkon bahçesi", "Balkonda sebze yetiştirme", "bahcerehberi.example"),
          ("uyku düzeni", "Uyku düzeni için öneriler", "saglikdefteri.example"), ("su arıtma", "Ev tipi su arıtma çeşitleri", "teknolojidefteri.example")]


def sophia(g: random.Random):
    out = []
    while len(out) < N:
        q, title, host = g.choice(TOPICS)
        title2 = f"{title} ({g.randint(2020, 2026)})"
        hits = [{"title": title2, "url": f"https://{host}/{g.randint(1, 999)}", "snippet": f"{q} hakkında", "source": "Brave"}]
        src = g.choice([f"internette {q} ara", f"{q} internette ara", f"webde {q} ara", f"internetten {q} bak",
                        f"{q} hakkında internette arama yap", f"internette {q} ile ilgili ne var", f"{q} diye internette arat",
                        f"bana internetten {q} bul", f"webde {q} araştır", f"{q} için internette arama yap"])
        out.append(_item("sophia", src, "web.search", {"query": q, "n": 5}, [title2], {"hits": hits}))
    return out


# ------------------------------------------------------------------ Vera: dergi sayısı

NEWS = [("galatasaray", "Galatasaray deplasmanda kazandı", "aa.com.tr"), ("f1", "F1'de sezonun son yarışı yaklaşıyor", "dha.com.tr"),
        ("ekonomi", "Merkez bankası faiz kararını açıkladı", "aa.com.tr"), ("bilim", "Yeni bir kuyruklu yıldız gözlendi", "reuters.com"),
        ("anime", "Sevilen anime yeni sezonla dönüyor", "animehaber.com")]


def vera(g: random.Random):
    out = []
    while len(out) < N:
        topic, title, host = g.choice(NEWS)
        t2 = f"{title}: {g.choice(['ayrıntılar', 'son durum', 'ilk açıklama', 'yorumlar'])} {g.randint(1, 99)}"
        docs = [{"url": f"https://{host}/h/{g.randint(1, 99999)}", "title": t2, "text": t2 + ". " + "haber metni " * 30,
                 "host": host, "topic": topic, "hours_ago": g.randint(1, 20)}]
        name = {"galatasaray": "Galatasaray", "f1": "F1", "ekonomi": "ekonomi", "bilim": "bilim", "anime": "anime"}[topic]
        src = g.choice([f"{name} haberleri ne var", f"{name} haberlerini ver", f"{name} ile ilgili haberler", f"{name} haberlerini göster",
                        f"{name} hakkında son haberler", f"bugün {name} haberleri neler", f"{name} gündeminde ne var",
                        f"{name} haberlerine bak", f"{name} ile ilgili son durum ne", f"{name} haber özeti ver"])
        out.append(_item("vera", src, "news.digest", {"topic": topic}, [t2], {"docs": docs}))
    return out


# ------------------------------------------------------------------ Jack: depo denetimi

def jack(g: random.Random):
    out = []
    owners = ["orion", "kasaba", "ekip", "atolye", "deneme"]
    repos = ["app", "site", "bot", "araclar", "veri"]
    while len(out) < N:
        r = f"{g.choice(owners)}{g.randint(1, 99)}/{g.choice(repos)}"
        scope = g.choice(["ci", "summary", "security"])
        src = {"ci": g.choice([f"{r} CI durumuna bak", f"{r} deposunun derlemesi ne durumda"]),
               "summary": g.choice([f"{r} deposunu denetle", f"{r} deposunu incele"]),
               "security": g.choice([f"{r} güvenlik denetimi yap", f"{r} deposunda güvenlik açığı var mı"])}[scope]
        out.append(_item("jack", src, "repo.audit", {"repo": r, "scope": scope}, [r]))
    return out


# ------------------------------------------------------------------ Lexi: kalıp defteri

def lexi(g: random.Random, root: Path):
    ph = json.loads((root / "shared/language/kaliplar.json").read_text(encoding="utf-8"))["phrases"]
    out = []
    order = ph[:]
    g.shuffle(order)
    for p in order[:70]:
        src = g.choice([f"ingilizceye çevir: {p['tr']}", f"şunu ingilizceye çevir: {p['tr']}", f"{p['tr']} ingilizce nasıl söylenir"])
        out.append(_item("lexi", src, "text.translate", {"text": p["tr"], "to": "en"}, [p["en"]]))
    for p in order[70:100]:
        src = g.choice([f"türkçeye çevir: {p['en']}", f"şunu türkçeye çevir: {p['en']}"])
        out.append(_item("lexi", src, "text.translate", {"text": p["en"], "to": "tr"}, [p["tr"]]))
    # 2026-12-10: 100'ü aşan sorular sözlükten (tek kelime → ilk anlamı); kalıp defterinde 100 kalıp var
    taken = {p["en"].strip().lower() for p in ph}  # kalıp defterinde olan kelimeyi kalıp cevaplar ("still" → "yine de")
    words = [w for w in json.loads((root / "shared/language/sozluk.json").read_text(encoding="utf-8"))["en"]
             if w["w"].strip().lower() not in taken]
    g.shuffle(words)
    for w in words:
        if len(out) >= N:
            break
        src = g.choice([f"türkçeye çevir: {w['w']}", f"{w['w']} kelimesini türkçeye çevir"])
        out.append(_item("lexi", src, "text.translate", {"text": w["w"], "to": "tr"}, [w["an"][0][0]]))
    return out[:N]


# ------------------------------------------------------------------ Mike ve David: ekip yönetimi, öz durum

SKILLS = ["sabah rutini", "market listesi", "hafta sonu planı", "fatura takibi", "spor programı", "okul servisi", "ilaç saati",
          "kitap kulübü", "bahçe sulama", "kira hatırlatma", "toplantı hazırlığı", "yolculuk çantası"]


def mike(g: random.Random):
    out = []
    while len(out) < N:
        k = len(out) % 3
        if k == 0:
            h = g.randint(6, 22)
            src = g.choice([f"her gün saat {h} iş özeti gönder", f"iş özetini saat {h}'de aç", f"günlük iş özetini {h}:00'e kur",
                            f"iş özetini her gün {h}:00'de gönder", f"saat {h}'de günlük iş özeti istiyorum", f"iş özeti her gün saat {h}'de gelsin",
                            f"günlük özeti saat {h}'e ayarla", f"her sabah değil saat {h}'de iş özeti at"])
            out.append(_item("mike", src, "work.digest", {"action": "on", "hour": h}, [f"{h}:00"]))
        elif k == 1:
            src = g.choice(["iş özetini kapat", "günlük iş özetini durdur", "iş özeti gelmesin artık", "iş özetini iptal et",
                            "günlük özet gönderme artık", "iş özeti bildirimini kapat", "günlük iş özetini kaldır", "iş özetini sustur"])
            out.append(_item("mike", src, "work.digest", {"action": "off"}, ['"removed":1'],
                             {"duties": [{"agent": "mike", "kind": "gunluk", "target": "ekip", "hour": g.randint(6, 22)}]}))
        else:  # 2026-12-10: her soruda farklı beceri defteri; motor defterdekini okumalı
            names = g.sample(SKILLS, g.randint(1, 4))
            src = g.choice(["becerilerini listele", "hangi becerilerin var", "kayıtlı becerileri göster", "becerilerini say",
                            "neler yapabiliyorsun, becerilerin ne", "beceri listesini göster", "öğrendiğin becerileri göster",
                            "kayıtlı becerilerin neler", "beceri defterini aç"])
            out.append(_item("mike", src, "skill.list", {}, names,
                             {"skills": [{"ad": n, "aciklama": f"{n} adımları"} for n in names]}))
    return out


def david(g: random.Random):
    """David her soruda farklı bir öz durumla sınanır (sürüm, komut beyni etiketi): motor durumu okumalı, ezber değil"""
    out = []
    while len(out) < N:
        ver = f"0.{g.randint(8, 12)}.{g.randint(0, 60)}"
        if len(out) % 2:
            tag = f"komut-{g.randint(1, 999)}"
            src = g.choice(["ne durumdasın", "kendi durumunu anlat", "sürümün ne, beyinlerin ne durumda", "gelişim durumun nedir",
                            "hangi sürümdesin", "beyinlerinin durumu ne", "kendi durumunu göster", "sürüm ve beyin durumunu söyle",
                            "şu an hangi sürüm yüklü", "gelişimin ne aşamada", "durum raporunu ver", "kendini kontrol et, durumun ne"])
            out.append(_item("david", src, "self.status", {}, [f"Komut beyni: {tag}", f"Sürüm {ver}"],
                             {"dev": {"lines": [f"Sürüm {ver}", f"Komut beyni: {tag}", f"Sohbet beyni: sohbet-{g.randint(1, 99)}"]}}))
        else:
            src = g.choice(["kendini nasıl geliştirirsin", "zayıf yanların neler, nasıl gelişirsin", "kendine bir gelişim planı çıkar",
                            "nasıl daha iyi olursun", "gelişmen için ne yapmalı", "eksiklerini ve çözümlerini söyle",
                            "kendini geliştirmek için önerin ne", "zayıf noktalarını say", "daha iyi olmak için plan yap"])
            out.append(_item("david", src, "self.advise", {}, [f"sürüm {ver}"], {"self": {"version": ver}}))
    return out


def _prog(g: random.Random) -> tuple[str, str, str, str]:
    """(görev, kod, girdi, beklenen çıktı) — beklenen burada Python'la hesaplanır"""
    k = g.randrange(5)
    if k == 0:
        n = g.randint(5, 200)
        return (f"1'den {n}'e kadar toplam", "function main(s){var n=parseInt(s),t=0;for(var i=1;i<=n;i++)t+=i;return t;}",
                str(n), str(n * (n + 1) // 2))
    if k == 1:
        n = g.randint(3, 12)
        f = 1
        for i in range(2, n + 1):
            f *= i
        return (f"{n} faktöriyel", "function main(s){var n=parseInt(s),f=1;for(var i=2;i<=n;i++)f*=i;return f;}", str(n), str(f))
    if k == 2:
        w = g.choice(["kasaba", "orion", "kalem", "deniz", "pazar", "kitap"])
        return (f"'{w}' tersten", "function main(s){return s.split('').reverse().join('');}", w, w[::-1])
    if k == 3:
        xs = [g.randint(1, 99) for _ in range(g.randint(3, 8))]
        return ("en büyük sayı", "function main(s){return Math.max.apply(null,s.split(',').map(Number));}",
                ",".join(map(str, xs)), str(max(xs)))
    w = g.choice(["kahvehane", "otobüs", "belediye", "kütüphane", "eczane"])
    v = sum(c in "aeıioöuü" for c in w)
    return (f"'{w}' sesli harf sayısı",
            "function main(s){var n=0;for(var i=0;i<s.length;i++)if('aeıioöuü'.indexOf(s[i])>=0)n++;return n;}", w, str(v))


def code_team(g: random.Random):
    out = []
    while len(out) < N:  # Leo: kodu kutuda çalıştırır, çıktıyı okur
        task, code, inp, exp = _prog(g)
        out.append({"agent": "leo", "motor": "sandbox", "task": task, "code": code, "input": inp, "expect": [exp]})
    while len(out) < 2 * N:  # Nora: testleri koşar, kaçı geçti
        task, code, inp, exp = _prog(g)
        wrong = str(int(exp) + 1) if exp.isdigit() else exp + "x"
        cases = [(inp, exp, True)] + [(inp, wrong, False)] * g.randint(0, 2)
        g.shuffle(cases)
        tests = "".join(f"assert(String(main({json.dumps(i)}))=={json.dumps(e)},'durum {n + 1}');" for n, (i, e, _) in enumerate(cases))
        ok = sum(c[2] for c in cases)
        out.append({"agent": "nora", "motor": "sandbox", "task": task, "code": code, "input": inp, "tests": tests,
                    "expect": [f"{ok}/{len(cases)}"]})
    while len(out) < 3 * N:  # Iris: iki adaydan testleri geçeni seçer
        task, code, inp, exp = _prog(g)
        broken = code.replace("return ", "return 1+", 1) if "reverse" not in code else code.replace("reverse()", "sort()")
        cands = [("A", code), ("B", broken)]
        if g.random() < 0.5:
            cands = [("A", broken), ("B", code)]
        good = next(n for n, c in cands if c == code)
        tests = f"assert(String(main({json.dumps(inp)}))=={json.dumps(exp)},'beklenen {exp}');"
        if code == broken or str(_sim_broken(task, inp)) == exp:
            continue
        out.append({"agent": "iris", "motor": "sandbox", "task": task, "cands": dict(cands), "input": inp, "tests": tests,
                    "expect": [good]})
    return out


def _sim_broken(task: str, inp: str) -> str:
    """Bozuk aday doğru sonucu tesadüfen veriyor mu (palindrom ters çevirme gibi): veriyorsa soru çıkarılır"""
    if "tersten" in task:
        return "".join(sorted(inp))
    return "?"


def _key(x: dict) -> str:
    return json.dumps({k: x.get(k) for k in ("src", "task", "code", "input", "tests", "cands", "gold", "fix", "expect")},
                      ensure_ascii=False, sort_keys=True)


def build(root: Path, seed: int = 2026_12_10, n: int = 120) -> list[dict]:
    """n: ajan başına soru (2026-12-10 sahibin kararı: en az 120). Aynı soru iki kez sayılmaz: her ajan için fazladan üretilip
    tekrarlar atılır (ölçüm gücü: 120 soru 120 ayrı sınamadır)."""
    global N
    N = n * 3
    g = random.Random(seed)
    raw = (chloe(g) + luna(g) + maya(g) + grace(g) + ekbot(g) + emma(g) + zoe(g) + sophia(g) + vera(g) + jack(g) + lexi(g, root)
           + mike(g) + david(g) + code_team(g))
    N = n
    seen, per, out = set(), {}, []
    for x in raw:
        k = _key(x)
        if k in seen or per.get(x["agent"], 0) >= n:
            continue
        seen.add(k)
        per[x["agent"]] = per.get(x["agent"], 0) + 1
        out.append(x)
    return out


def main(argv=None) -> None:
    argv = argv or sys.argv[1:]
    out = Path(argv[0] if argv else "../shared/core-model/ajan-motor-sinavi.jsonl")
    root = Path(__file__).resolve().parents[2]
    items = build(root)
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
    from collections import Counter
    print(len(items), dict(Counter(x["agent"] for x in items)))


if __name__ == "__main__":
    main()
