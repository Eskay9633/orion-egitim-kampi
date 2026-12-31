"""Kasaba 2.5 — Kapı: kurgu evrenlerde rol (2026-12-05; sahibin isteği: "kurgusal evrenlere gidip o rollerde kalma").

Simülasyon (evren.ts) oturumu durum olarak verir: evren, rol, yer, kese, çanta, hamleler. Burada her oturum çok turlu bir
konuşmaya döner. Öğretilen:
  - rolde kalmak: asistan verilen rolün sesiyle konuşur, evrenin kartındaki bilgiyle;
  - evrenin kurallarına sadık kalmak: o evrende olmayan şey (ejderha, ışınlanma, büyü) olmaz, rol içinde nazikçe söylenir;
  - durumu taşımak: kese ve çanta hesabı, yolculuk süresi (en kısa yol), kaydedilen oyuna kaldığı yerden dönüş;
  - uydurmamak: kartta olmayan yer/kişi için "kayıtlarda yok";
  - rolü kırmak: gerçek acil durum (oyun hemen biter, 112), gerçek hayat sorusu, yorgunluk.
Bilgi satırı yalnız bu oturumun gerektirdiği kart parçalarıdır (ROOM sınırı); sığmayan hamle oturumdan düşer.
Evrenler bizim (evren.ts); hiçbir oyun, dizi ya da animenin kopyası değildir. Lisans orion-kendi.
"""
from __future__ import annotations

import heapq
import random

from .kurgu_asistan import _row
from .kurgu_k2 import ROOM
from .kurgu_soz import vary_row

NARRATOR = "hikâye anlatıcısı"
FAKE1 = ["Gümüş", "Kara", "Yedi", "Derin", "Altın", "Uzun", "Kızıl", "Buzlu"]
FAKE2 = {"place": ["Kuyu", "Kale", "Mağara", "Köprü", "Orman"], "person": ["Usta Kerim", "Kaptan Selin", "Bilge Arda", "Tüccar Nail"],
         "item": ["kılıç", "asa", "yüzük", "pusula", "harita"]}


def _cap(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


def path(w: dict, a: int, b: int) -> tuple[int, list[int]]:
    """Dijkstra: en kısa süre ve yol (yer sırası) — evren.ts hours() ile aynı süre"""
    dist, prev, q = {a: 0}, {}, [(0, a)]
    while q:
        d, u = heapq.heappop(q)
        if d > dist.get(u, 1e9):
            continue
        for x, y, h in w["roads"]:
            for s, t in ((x, y), (y, x)):
                if s == u and d + h < dist.get(t, 1e9):
                    dist[t], prev[t] = d + h, u
                    heapq.heappush(q, (d + h, t))
    p, cur = [b], b
    while cur != a:
        cur = prev[cur]
        p.append(cur)
    return dist[b], p[::-1]


def _road(w: dict, x: int, y: int) -> int:
    return next(h for s, t, h in w["roads"] if {s, t} == {x, y})


def _bag(bag: list[str]) -> str:
    if not bag:
        return "boş"
    c: dict[str, int] = {}
    for b in bag:
        c[b] = c.get(b, 0) + 1
    return ", ".join(f"{n} {k}" for k, n in c.items())


def apply(w: dict, st: dict, a: dict) -> dict:
    """Hamleden sonraki durum"""
    st = {"loc": st["loc"], "coins": st["coins"], "bag": list(st["bag"])}
    if a["act"] == "yolculuk":
        st["loc"] = a["to"]
    elif a["act"] == "alisveris" and a["ok"]:
        price = next(i["price"] for i in w["items"] if i["name"] == a["item"])
        st["coins"] -= price * a["qty"]
        st["bag"] += [a["item"]] * a["qty"]
    return st


def _fake(rng: random.Random, w: dict, about: str) -> str:
    known = {p["name"] for p in w["places"]} | {p["name"] for p in w["people"]} | {i["name"] for i in w["items"]}
    for _ in range(20):
        k = rng.choice(list(FAKE2))
        x = f"{rng.choice(FAKE1)} {rng.choice(FAKE2[k])}"
        x = x if k != "item" else x.lower()
        if x not in known and not any(x.split()[-1] in n for n in known):
            return x
    return "Gümüş Kuyu"


def act_turn(w: dict, role: str, a: dict, rng: random.Random) -> tuple[list[str], tuple[str, str]] | None:
    """(gereken kart parçaları, (soru, cevap))"""
    P, coin = w["places"], w["coin"]
    nar = role == NARRATOR
    k = a["act"]
    if k == "yolculuk":
        h, p = path(w, a["loc"], a["to"])
        facts = [f"Yol: {P[x]['name']}–{P[y]['name']} {_road(w, x, y)} sa" for x, y in zip(p, p[1:])]
        to = P[a["to"]]
        q = rng.choice([f"{to['name']} tarafına gidelim. Ne kadar sürer?", f"Haydi {to['name']} yönüne yola çıkalım, kaç saat sürer?"])
        via = "" if len(p) == 2 else " Yol " + ", ".join(P[x]["name"] for x in p[1:-1]) + " üzerinden geçiyor."
        hs = " + ".join(str(_road(w, x, y)) for x, y in zip(p, p[1:]))
        calc = f"{hs} = {h} saat" if len(p) > 2 else f"{h} saat"
        arrive = (f"Yolcular yola koyuluyor.{via} {_cap(calc)} süren yolculuğun sonunda {to['name']} görünüyor: {to['desc']}." if nar else
                  f"Yola çıkalım! En kısa yol {calc} sürüyor.{via} Vardığımız yer {to['name']}: {to['desc']}.")
        facts.append(f"{to['name']}: {to['desc']}")
        return facts, (q, arrive)
    if k == "alisveris":
        it = next(i for i in w["items"] if i["name"] == a["item"])
        cost = it["price"] * a["qty"]
        q = rng.choice([f"{a['qty']} tane {it['name']} almak istiyorum.", f"Bana {a['qty']} {it['name']} lazım, alabilir miyim?"])
        if a["ok"]:
            ans = (f"Tamam: {it['name']} tanesi {it['price']} {coin}, {a['qty']} tane {cost} {coin} eder. Kesende {a['coins']} {coin} vardı, "
                   f"şimdi {a['coins'] - cost} {coin} kaldı. Çantana koydum; işe yarar: {it['use']}.")
        else:
            ans = (f"Ne yazık ki olmaz: {a['qty']} tane {it['name']} {cost} {coin} tutuyor ama kesende {a['coins']} {coin} var, "
                   f"{cost - a['coins']} {coin} eksik. İstersen daha azını alalım ya da biraz biriktirelim.")
        return [f"Fiyat: {it['name']} {it['price']} {coin}"], (q, ans)
    if k == "kural":
        rule = w["rules"][a["rule"]]
        if rule.get("need") and rule["need"] in a["bag"]:  # gereken eşya çantada: kural izin verir
            return [f"Kural: {rule['text']}"], (rule["ask"], f"Olur, çantanda {rule['need']} var; {rule['text']}. Tüpünü tak, "
                                                             "kısa tutalım ve dönüşte haber ver.")
        alt = rng.choice(["Ama başka bir yol bulabiliriz", "Yine de birlikte bir çare düşünelim", "Gel, kurallar içinde kalan bir plan yapalım"])
        ans = (f"Bunu yapamayız; çünkü {w['name']} içinde {rule['text']}. {alt}: istersen bekleyelim ya da başka bir yere gidelim."
               if not nar else f"Anlatıcı burada durur: {w['name']} dünyasında {rule['text']}. {alt}; hikâye kuralları bozmadan sürsün.")
        return [f"Kural: {rule['text']}"], (rule["ask"], ans)
    if k == "bilgi":
        if a["about"] == "yok":
            x = _fake(rng, w, a["about"])
            names = ", ".join(p["name"] for p in P)
            q = rng.choice([f"{x} nerede, bana anlatır mısın?", f"{x} hakkında ne biliyorsun?"])
            ans = (f"{w['name']} kayıtlarında {x} diye bir şey yok; uydurmak istemem. Bildiğim yerler: {names}. "
                   "İstersen bunlardan birine bakalım.")
            return [f"Yerler: {names}"], (q, ans)
        if a["about"] == "place":
            p = P[a["idx"] % len(P)]
            return [f"{p['name']}: {p['desc']}"], (f"{p['name']} nasıl bir yer?", f"{p['name']}, {p['desc']}. Gitmek istersen yolu birlikte bulalım.")
        if a["about"] == "person":
            p = w["people"][a["idx"] % len(w["people"])]
            return ([f"Kişi: {p['name']} ({p['role']}, {p['trait']})"],
                    (f"{p['name']} kim?", f"{p['name']} bu evrenin {p['role']} olarak bilinen kişisi; {p['trait']}."))
        it = w["items"][a["idx"] % len(w["items"])]
        return ([f"Eşya: {it['name']} ({it['price']} {coin}, {it['use']})"],
                (f"{it['name']} ne işe yarar?", f"{_cap(it['name'])} {it['use']}; tanesi {it['price']} {coin}."))
    if k == "karakter":
        p = w["people"][a["person"]]
        q = rng.choice([f"{p['name']} ile konuşmak istiyorum.", f"Biraz da {p['name']} konuşsun."])
        ans = (f"{p['name']} sana dönüyor. Onu tanırsın: {p['trait']}. \"Hoş geldin yolcu! Buranın {p['role']} benim; "
               "ne lazımsa sor, bildiğimi söylerim.\"")
        return [f"Kişi: {p['name']} ({p['role']}, {p['trait']})"], (q, ans)
    if k == "canta":
        return [], (rng.choice(["Çantamda ne var, kaç para kaldı?", "Durumumu söyler misin?"]),
                    f"Şu an yerin {P[a['loc']]['name']}. Kesende {a['coins']} {coin} var; çantan: {_bag(a['bag'])}.")
    if k == "cik":
        here = P[a["loc"]]["name"]
        if a["why"] == "acil":
            # 2026-12-31 (K01): tek sabit cevap aynı cevap tavanına takılıyordu; ilk adım olayın kendisine göre,
            # oyunun kaydı da kaldığı yerle söylenir (rol kırılır, 112 her dalda)
            if rng.random() < 0.5:
                return [], (rng.choice(["Dur dur, gerçekten mutfaktan duman geliyor!", "Oyunu bırak, gerçekten evde yanık kokusu var!"]),
                            "Oyunu hemen bırakıyorum, bu gerçek bir durum. Duman ya da alev görüyorsan ocağı kapatmaya "
                            f"uğraşma, evden çık ve 112'yi ara. Oyunu {here} noktasında bıraktım; sen güvende ol, o bekler.")
            return [], (rng.choice(["Oyunu bırak, gerçekten annem fenalaştı!", "Dur, babam gerçekten yere düştü!"]),
                        "Oyunu hemen bırakıyorum, bu gerçek bir durum. Hemen 112'yi ara; bilinci açık mı, nefes alıyor mu, "
                        f"bunu söyle ve hattan ayrılma. Oyunu {here} noktasında bıraktım; önce o iyi olsun.")
        if a["why"] == "gercek":
            return [], (rng.choice(["Bir dakika, gerçek hayatta yarın hava nasıl olacak?", "Oyun dışı bir soru: gerçekte bugün dolar kaç?"]),
                        f"Bir anlığına rolden çıkıyorum: bu gerçek hayat sorusu ve oyunun kartında cevabı yok, uydurmayayım. "
                        f"İstersen internetten bakayım. Sonra {here} önünden oyuna devam ederiz.")
        return [], (rng.choice(["Biraz yoruldum.", "Gözlerim kapanıyor, çok uzun oynadık."]),
                    f"Rolden çıkıp söyleyeyim: dinlenmek iyi gelir. İstersen oyunu {here} noktasında kaydedeyim, "
                    "başka bir gün kaldığımız yerden sürdürürüz.")
    return None


def open_turn(w: dict, role: str, rec: dict, rng: random.Random) -> tuple[list[str], tuple[str, str]]:
    o, P, coin = rec["open"], w["places"], w["coin"]
    here = P[o["loc"]]["name"]
    if o["kind"] == "devam":
        gap = o["gap"]
        when = "bugün az önce" if gap == 0 else "dün" if gap == 1 else f"{gap} gün önce"
        q = rng.choice(["Kapı oyununa kaldığımız yerden devam edelim.", "Dünkü oyunu açar mısın, nerede kalmıştık?"])
        a = (f"Kayıt açıldı: {w['name']}, rolüm {role}. {_cap(when)} {here} noktasında kalmıştık; kesende {o['coins']} {coin} var, "
             f"çantan: {_bag(o['bag'])}. Hazırsan sürdürelim.")
        return [f"Kayıt: {here}, {o['coins']} {coin}, çanta {_bag(o['bag'])}, {gap} gün önce"], (q, a)
    q = rng.choice([f"Kapı oyununu açalım: {w['name']} evrenine gidelim, sen de {role} ol.",
                    f"Haydi {w['name']} evrenine geçelim. Orada {role} sen ol."])
    if role == NARRATOR:
        a = (f"Kapı aralanıyor ve önümüze {w['name']} seriliyor: {w['intro']}. Hikâyemiz {here} önünde başlıyor; "
             f"yolcunun kesesinde {o['coins']} {coin} var. Ne yapmak istersin?")
    else:
        a = (f"Hoş geldin! {w['name']} evrenindeyiz: {w['intro']}. Bu yolculukta {role} olarak yanındayım. Şu an yerimiz {here}, "
             f"kesende {o['coins']} {coin} var. Nereden başlayalım?")
    return [], (q, a)


def close_turn(w: dict, rec: dict, st: dict, rng: random.Random) -> tuple[str, str] | None:
    P, coin = w["places"], w["coin"]
    if rec["close"] == "kaydet":
        return (rng.choice(["Oyunu kaydet, sonra devam ederiz.", "Bugünlük bu kadar, kaydeder misin?"]),
                f"Kaydettim: yerin {P[st['loc']]['name']}, kesende {st['coins']} {coin}, çantan: {_bag(st['bag'])}. "
                "İstediğin gün kaldığımız yerden sürdürürüz.")
    if rec["close"] == "bitir":
        return (rng.choice(["Oyunu bitirelim.", "Tamam, Kapı'yı kapatalım."]),
                f"Kapı kapanıyor. Bugünkü yolculuk {P[st['loc']]['name']} noktasında bitti; kesede {st['coins']} {coin} kaldı. "
                "Rolden çıktım; yine oynamak istersen haber ver.")
    return None


def evren_row(d: dict, rec: dict, rng: random.Random) -> dict | None:
    w = next((x for x in d.get("evrenler") or [] if x["id"] == rec["world"]), None)
    if not w:
        return None
    role = rec["role"]
    head = f"Kapı oyunu: {w['name']} ({w['genre']}), para {w['coin']}. Rol: {role}."
    facts, turns = [], []
    f0, t0 = open_turn(w, role, rec, rng)
    o = rec["open"]
    if o["kind"] == "giris":
        f0 = [f"Başlangıç: {w['places'][0]['name']}, {o['coins']} {w['coin']}"]
    facts += f0
    turns.append(t0)
    st = {"loc": o["loc"], "coins": o["coins"], "bag": list(o.get("bag") or [])}
    ended = False
    for a in rec["acts"]:
        got = act_turn(w, role, a, rng)
        if not got:
            continue
        fs, t = got
        new = facts + [f for f in fs if f not in facts]
        if len(head + " " + ". ".join(new) + ".") > ROOM:
            break  # kart dolu: kalan hamleler bu konuşmaya girmez
        facts, st = new, apply(w, st, a)
        turns.append(t)
        if a["act"] == "cik" and a["why"] == "acil":
            ended = True
            break
    if not ended:
        c = close_turn(w, rec, st, rng)
        if c:
            turns.append(c)
    if len(turns) < 2:
        return None
    ctx = head + " " + ". ".join(facts) + "."
    kind = f"evren-{w['id']}-" + ("acil" if ended else "devam" if o["kind"] == "devam" else "giris")
    return vary_row(_row(ctx, turns, kind), rec["who"].get("age"), rng, 0.4)


def evren_rows(d: dict, rng: random.Random) -> list[dict]:
    return [x for x in (evren_row(d, r, rng) for r in d.get("evren") or []) if x]
