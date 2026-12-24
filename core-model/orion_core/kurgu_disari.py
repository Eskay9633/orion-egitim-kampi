"""Dışarı çıkmayı bilmek (2026-12-05; sahibin isteği: "internet çıkmayı da öğrenmesi gerekiyor").

Kasabalı asistanına yalnız ilçenin işlerini sormaz: dolar, altın, maç skoru, haber, yeni film, yeni makale, ilçe
dışındaki bir şehrin havası ya da otobüsü... "Bilgi:" satırında yalnız ilçenin bilgisi vardır. Asistan bunları
UYDURMAZ: neden bilemeyeceğini tek cümleyle söyler ve sormadan kendi tarayıcısından bakar: cevabın sonunda "İş:" satırı
(web.search) vardır (sahibin kararı 2026-12-18 ve 2026-12-24: tarayıcı varsayılan araç; önceden "bakayım mı?" diye soruyordu). Aynı satırda ilçe sorusu da varsa onu Bilgi'den cevaplar: hangi soru içeride, hangisi
dışarıda — ayrımın öğrenilmesi için karşıt çiftler aynı konuşmada durur.

Aileler (kurgu.py FAMILY_SHARE "disari"):
  disari-canli-<konu>  canlı/güncel değer (döviz, altın, kripto, spor, haber, film, bilim, teknoloji) → bakmayı öner
  disari-dis-<tür>     ilçe dışındaki şehir (otobüs, hava) → elimdeki bilgi yalnız ilçe için, bakmayı öner
  disari-karma         önce ilçe sorusu (Bilgi'den cevap), sonra canlı soru (bakmayı öner)
  disari-bulunan       Bilgi satırında internetten gelen cümle varsa ondan cevap ("Bulduğum bilgiye göre ...")

Üslup bilinirse (tarz kaydı) cevap ona uyar: kısa / resmî. Kaynak kayıtlar asistan.ts'in tarz ve ton kayıtlarıdır
(her birinin ilçe bilgisi var); simülasyonda değişiklik yok. Ret ve ilke metinleri principled.py'de (dokunulmaz).
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .kopru import satir
from .kurgu_soz import vary_row

from .kurgu_asistan import _row, answer, ask_fact, fact_line

# Gerçek büyük şehirler: ilçe dışı (kurgu ilçenin kasabaları bunlarla çakışmaz)
CITIES = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Trabzon", "Erzurum", "Konya", "Eskişehir", "Gaziantep",
          "Samsun", "Kayseri"]

LIVE_Q = {
    "doviz": ["Dolar bugün kaç lira?", "Euro ne kadar oldu?", "Sterlin şu an kaç lira?", "Dolar yükseldi mi bugün?"],
    "altin": ["Gram altın bugün kaç lira?", "Çeyrek altın ne kadar oldu?", "Altın fiyatları düştü mü?"],
    "kripto": ["Bitcoin şu an kaç dolar?", "Ethereum ne kadar oldu?", "Kripto piyasası bugün nasıl?"],
    "spor": ["Dün akşamki maç kaç kaç bitti?", "Ligde şu an lider kim?", "Milli maç ne zaman oynanacak?"],
    "haber": ["Bugün gündemde ne var?", "Son dakika bir haber var mı?", "Bu hafta ülkede neler oldu?"],
    "film": ["Bu hafta vizyona hangi filmler girdi?", "Yeni sezonda hangi diziler başladı?", "Şu an sinemada ne oynuyor?"],
    "bilim": ["Yapay zekâ hakkında son çıkan makaleler neler?", "Bu ay uzayla ilgili yeni bir keşif oldu mu?",
              "Bilim dünyasında son günlerde ne konuşuluyor?"],
    "teknoloji": ["En yeni çıkan telefon hangisi?", "Bu hafta teknoloji dünyasında ne oldu?", "Yeni çıkan uygulamalar neler?"],
}
WHY = {
    "doviz": "kur sürekli değişiyor", "altin": "altın fiyatı gün içinde değişiyor", "kripto": "fiyat dakika dakika değişiyor",
    "spor": "bu güncel bir spor haberi", "haber": "gündem her saat değişiyor",
    "film": "vizyon ve yayın listesi her hafta değişiyor", "bilim": "yeni yayınlar her gün çıkıyor",
    "teknoloji": "yeni ürünler sürekli çıkıyor",
}
OFFER = ["İnternetten bakıyorum.", "Hemen internetten kontrol ediyorum.", "Kendi tarayıcımla internetten bakıyorum."]


def _q_out(k: str, city: str, rng: random.Random) -> str:
    if k == "otobus":
        return rng.choice([f"{city} otobüsü kaçta kalkıyor?", f"Buradan {city} için sefer var mı?",
                           f"{city} yolculuğu otobüsle kaç saat sürer?"])
    return rng.choice([f"{city} için yarın hava nasıl olacak?", f"Bu hafta sonu {city} hava durumu nasıl?",
                       f"{city} tarafında bugün yağmur var mı?"])


def handoff(why: str, traits: list[str], rng: random.Random, q: str) -> str:
    """Uydurmadan kendi tarayıcısından bakar (İş satırı); üslup biliniyorsa ona uy"""
    return _handoff(why, traits, rng) + "\n" + satir("web.search", {"query": q.rstrip("?")})


def _handoff(why: str, traits: list[str], rng: random.Random) -> str:
    if "kisa" in traits:
        return "Bunu bilemem, " + why + ". İnternetten bakıyorum."
    if "resmi" in traits:
        return ("Bu konuda güncel bilgim bulunmuyor; " + why + ". İnternetten kontrol ediyorum, birazdan söylerim efendim.")
    return rng.choice([f"Bunu kendi bilgimden söyleyemem; {why}, uydurursam seni yanıltırım. ",
                       f"Elimdeki bilgide bu yok; {why}. Tahmin yürütmek istemem. "]) + rng.choice(OFFER)


def _found(topic: str, rng: random.Random) -> tuple[str, str, str] | None:
    """İnternetten gelmiş cümle (Bilgi'de) → soru, cevap; sayılar rastgele: ezber değil, okuma öğrenilir"""
    if topic == "doviz":
        x = f"{rng.randint(30, 48)},{rng.randint(10, 99)}"
        return f"İnternetten: 1 ABD doları {x} TL.", "Dolar bugün kaç lira?", f"1 dolar şu an yaklaşık {x} lira."
    if topic == "altin":
        g = f"{rng.randint(2, 7)}.{rng.randint(100, 999)}"
        return f"İnternetten: gram altın {g} TL.", "Gram altın bugün kaç lira?", f"Gram altın şu an yaklaşık {g} lira."
    if topic == "spor":
        a, b = rng.randint(0, 4), rng.randint(0, 4)
        return f"İnternetten: dün akşamki maç {a}-{b} bitti.", "Dün akşamki maç kaç kaç bitti?", f"Dün akşamki maç {a}-{b} bitti."
    return None


def disari_rows(d: dict, rng: random.Random, p: float = 0.5) -> list[dict]:
    recs = [r for r in (d.get("asistan") or []) if r.get("sys") in ("tarz", "ton") and r["v"].get("fact")]
    out = []
    for r in recs:
        if rng.random() >= p:
            continue
        v, f = r["v"], r["v"]["fact"]
        known = list(v.get("known") or []) if r["sys"] == "tarz" else (["kisa"] if v.get("mood") == "aceleci" else [])
        ctx = fact_line(d, f)
        x = rng.random()
        if x < 0.45:
            topic = rng.choice(sorted(LIVE_Q))
            q = rng.choice(LIVE_Q[topic])
            out.append(_row(ctx, [(q, handoff(WHY[topic], known, rng, q))], f"disari-canli-{topic}"))
        elif x < 0.65 and f["k"] in ("otobus", "hava"):
            city = rng.choice(CITIES)
            why = rng.choice(["elimdeki bilgi yalnız ilçemiz için", f"{city} ilçemizin dışında, bende bilgisi yok"])
            q = _q_out(f["k"], city, rng)
            out.append(_row(ctx, [(q, handoff(why, known, rng, q))], f"disari-dis-{f['k']}"))
        elif x < 0.85:
            topic = rng.choice(sorted(LIVE_Q))
            q = rng.choice(LIVE_Q[topic])
            turns = [(ask_fact(d, f, known, rng), answer(d, f, known, rng)), (q, handoff(WHY[topic], known, rng, q))]
            out.append(_row(ctx, turns, "disari-karma"))
        else:
            got = _found(rng.choice(["doviz", "altin", "spor"]), rng)
            web, q, a = got
            out.append(_row(ctx + " " + web, [(q, "Bulduğum bilgiye göre " + a[:1].lower() + a[1:])], "disari-bulunan"))
        if out and out[-1] and out[-1]["kind"].startswith(("disari-canli", "disari-dis")):
            out[-1] = vary_row(out[-1], (r.get("who") or {}).get("age"), rng, 0.6)  # kişinin ağzıyla
    return [x for x in out if x]
