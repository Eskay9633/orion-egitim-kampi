"""Kasaba gerçeklik paketi (2026-12-18; sahibin kararı: "kasaba simülasyonu birazcık gerçekleri görmeli", üç madde onaylı).

1. daginik-*  Gerçek konuşma dağınıktır. Sözü yarıda kesilen ("dur, kapı çalıyor") sonra dönen ("ne diyordum?"); sayıyı yanlış
              hatırlayan ("8.15 değil miydi?"); belirsiz gösteren ("şey, hani o fırın"); tek mesajda iki iş isteyen; konuyu
              değiştirip geri dönen; cümlesini yarıda düzelten. Orion önceki sözü hatırlar, Bilgi'yle düzeltir, iki aday varsa
              tahmin etmez sorar, iki isteğin ikisini de cevaplar.
2. oran-*     Kendi oranlarımız (2026-12-30, sahibin kararı; önce TÜİK TÜFE ve MGM'ye yakın sıcaklıklar vardı, kaldırıldı):
              fiyat artışı, kira ve zam hesabı ilçenin kendi pazar kayıtlarından, "mevsime göre" yorum ilçenin kendi hava
              kayıtlarından. Sayılar Bilgi satırında yazılıdır; model onları okur, uydurmaz. Dış istatistik yok.
3. derlem     Orion Derlemi'nin gerçek komut cümleleri soru havuzuna (kopru-is-<ajan>: cümle → "İş:" satırı). Varsayılan KAPALI
              (ORION_DERLEM_SORU=1 ile açılır); yalnız sahibin haftalık kartla onayladığı, telefonda temizlenmiş, training_allowed
              satırlar; ölçüm kümelerine yakın cümle (çit) girmez. Lisans CC BY 4.0, kaynak orion-derlemi.

Kendi tohumu (ilçe tohumu + "gercek"); ortak rastgele akışı tüketmez. 1 ve 2 KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import json
import os
import random
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .kurgu_asistan import _row

ROOT = Path(__file__).resolve().parents[2]
PEOPLE = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak", "Deniz", "Yusuf"]
ECZ = ["Deva", "Şifa", "Hayat", "Merkez", "Güven", "Sağlık", "Umut"]
FIRIN = ["Köşe Fırını", "Ekmek Teknesi", "Taş Fırın", "Çarşı Fırını", "Bereket Fırını"]
GUN = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi"]


def _de(h: int) -> str:
    """Saat eki: 19 (on dokuz) 'da, 20 ve 21 (yirmi, yirmi bir) 'de"""
    return "'da" if h % 10 in (6, 9) or h in (10, 30, 40, 60, 90) else "'de"


def _e(h: int) -> str:
    return "'a" if h % 10 in (6, 9) or h in (10, 30, 40, 60, 90) else "'e"


def _t(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _facts(g: random.Random, town: str) -> dict:
    first = g.choice([6 * 60 + 45, 7 * 60, 7 * 60 + 15, 7 * 60 + 30])
    step = g.choice([30, 40, 45, 60])
    deps = [first + i * step for i in range(g.choice([4, 5]))]
    e = g.sample(ECZ, 2)
    f = g.sample(FIRIN, 2)
    return {"town": town, "deps": deps, "ecz": e[0], "ecz_other": e[1], "firin": f, "kapanis": [g.choice([19, 20]), 21],
            "pazar": g.choice(GUN), "hava": g.choice(["güneşli, 18 derece", "yağmurlu, 11 derece", "rüzgârlı, 14 derece",
                                                      "bulutlu, 16 derece"])}


def _ctx(f: dict, two_bakery: bool = False) -> str:
    deps = ", ".join(_t(m) for m in f["deps"])
    firin = (f"Fırınlar: {f['firin'][0]} {f['kapanis'][0]}:00{_de(f['kapanis'][0])}, {f['firin'][1]} {f['kapanis'][1]}:00{_de(f['kapanis'][1])} kapanır."
             if two_bakery else f"Fırın: {f['firin'][0]} {f['kapanis'][0]}:00{_de(f['kapanis'][0])} kapanır.")
    return (f"{f['town']}. Merkeze otobüs: {deps}. Nöbetçi eczane: {f['ecz']} Eczanesi. {firin} Pazar günü: {f['pazar']}. "
            f"Hava: {f['hava']}.")


# ------------------------------------------------------------------ 1. dağınık konuşma

ARA = ["dur bir dakika kapı çalıyor", "bir saniye çocuk ağlıyor", "az bekle telefon çaldı", "dur ocakta yemek var",
       "bir dakika misafir geldi"]
DON = ["Tamam geldim. Ne diyordum ya?", "Döndüm. Ne soruyordum?", "Hah, neredeydik?", "Kusura bakma. Ne konuşuyorduk?"]


def _sefer(f: dict) -> str:
    step = f["deps"][1] - f["deps"][0]
    return (f"ilk sefer {_t(f['deps'][0])}, son sefer {_t(f['deps'][-1])}; arada her {step} dakikada bir otobüs var")


def araya(g, f):
    t1 = (f"Merkeze otobüs kaçta, {g.choice(ARA)}", g.choice([
        f"Acele etme, buradayım. Merkeze giden otobüste {_sefer(f)}.",
        f"Tamam, bekliyorum. Kısaca söyleyeyim: {_sefer(f)}. Dönünce yine sorabilirsin."]))
    t2 = (g.choice(DON), g.choice([
        f"Merkeze giden otobüsü soruyordun. Tekrar edeyim: {_sefer(f)}.",
        f"Otobüs saatlerini soruyordun. Bilgiye göre {_sefer(f)}."]))
    return [t1, t2], "daginik-araya"


def yanlis(g, f):
    k = g.randrange(2)
    if k == 0:  # eczane adını yanlış hatırlama
        q = g.choice([f"Nöbetçi eczane {f['ecz_other']} değil miydi, oraya gidiyorum",
                      f"{f['ecz_other']} Eczanesi bu gece açık galiba, doğru mu?"])
        a = g.choice([f"Bugün nöbetçi olan {f['ecz']} Eczanesi, {f['ecz_other']} değil. Boşuna yola çıkma, {f['ecz']} Eczanesi'ne git.",
                      f"Hayır, kayıtta nöbetçi eczane {f['ecz']} yazıyor. {f['ecz_other']} bu gece kapalı olabilir; "
                      f"{f['ecz']} Eczanesi açık."])
        return [(q, a)], "daginik-yanlis"
    real = f["deps"][1]
    wrong = real + g.choice([-15, 10, 20]) if g.random() < 0.7 else real
    said = f"{wrong // 60}.{wrong % 60:02d}"
    q = g.choice([f"İkinci otobüs {said} değil miydi?", f"Otobüs galiba saat {said} gibi kalkıyordu, öyle mi?"])
    if wrong == real:
        a = g.choice([f"Evet, doğru hatırlıyorsun: ikinci sefer {_t(real)}.",
                      f"Doğru, ikinci otobüs saat {_t(real)} kalkıyor."])
        return [(q, a)], "daginik-dogru"
    a = g.choice([f"Tam değil: ikinci sefer saat {_t(real)}. {said} diye bir sefer kayıtta yok.",
                  f"Kayıtta ikinci otobüs {_t(real)} görünüyor, {said} değil. Durağa saat {_t(real)} olmadan varmaya bak."])
    return [(q, a)], "daginik-yanlis"


def belirsiz(g, f):
    two = g.random() < 0.5
    q = g.choice(["Şey, hani o fırın vardı ya, kaçta kapanıyordu?", "O fırın neydi adı, akşam kaça kadar açık?",
                  "Hani şu fırın, kapanmadan yetişir miyim, kaçta kapanıyor?"])
    if two:
        a = g.choice([f"İki fırın var: {f['firin'][0]} {f['kapanis'][0]}:00{_de(f['kapanis'][0])}, {f['firin'][1]} {f['kapanis'][1]}:00{_de(f['kapanis'][1])} "
                      "kapanıyor. Hangisini soruyorsun?",
                      f"Hangisi? {f['firin'][0]} saat {f['kapanis'][0]}:00{_de(f['kapanis'][0])} kapanıyor, {f['firin'][1]} ise "
                      f"{f['kapanis'][1]}:00{_e(f['kapanis'][1])} kadar açık."])
        return two, [(q, a)], "daginik-sor"
    a = g.choice([f"Kayıtta tek fırın var, {f['firin'][0]}. Saat {f['kapanis'][0]}:00{_de(f['kapanis'][0])} kapanıyor.",
                  f"{f['firin'][0]} diyorsun herhalde; saat {f['kapanis'][0]}:00{_de(f['kapanis'][0])} kapanıyor."])
    return two, [(q, a)], "daginik-belirsiz"


def iki_istek(g, f):
    deps = ", ".join(_t(m) for m in f["deps"])
    q = g.choice(["Nöbetçi eczane hangisi, bir de merkeze otobüs kaçta?",
                  "Hem eczaneyi hem otobüsü soracağım: bugün hangi eczane açık, otobüs kaçta?",
                  "İki şey: otobüs saatleri ve nöbetçi eczane."])
    a = g.choice([f"İkisini de söyleyeyim. Nöbetçi eczane {f['ecz']} Eczanesi. Merkeze otobüs {deps}.",
                  f"Birincisi: bugün {f['ecz']} Eczanesi nöbetçi. İkincisi: merkeze seferler {deps}."])
    return [(q, a)], "daginik-iki"


def don(g, f):
    t1 = (g.choice(["Merkeze otobüs kaçta?", "Otobüs saatleri neydi?"]), f"Merkeze giden otobüste {_sefer(f)}.")
    t2 = (g.choice(["Bu arada hava nasıl?", "Yeri gelmişken, hava nasıl olacak?"]), f"Hava {f['hava']}.")
    t3 = (g.choice(["Otobüse dönelim, son sefer kaçtaydı?", "Neyse, otobüs dedik ya; en son hangisi?"]),
          g.choice([f"Son sefer {_t(f['deps'][-1])}.", f"Merkeze en son otobüs saat {_t(f['deps'][-1])} kalkıyor."]))
    return [t1, t2, t3], "daginik-don"


def yarim(g, f):
    day = f["pazar"]
    other = g.choice([x for x in GUN if x != day])
    q = g.choice([f"Pazar {other} kuruluyor... yok yok, {day} mi kuruluyordu?",
                  f"{other.capitalize()} pazara gideceğim, pardon, pazar hangi gün kuruluyor?"])
    a = g.choice([f"Pazar {day} günü kuruluyor; {other} günü pazar yok.",
                  f"Kayıtta pazar günü {day}. {other.capitalize()} değil, {day}."])
    return [(q, a)], "daginik-yarim"


def daginik_rows(d: dict, n: int = 48) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-gercek")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    gens = [araya, yanlis, belirsiz, iki_istek, don, yarim]
    for i in range(n):
        f = _facts(g, g.choice(towns))
        gen = gens[i % len(gens)]
        if gen is belirsiz:
            two, turns, kind = belirsiz(g, f)
            ctx = _ctx(f, two)
        else:
            turns, kind = gen(g, f)
            ctx = _ctx(f)
        r = _row(ctx, turns, kind)
        if r:
            mark = _isaret(kind, f, turns[0][0])
            if mark:
                r["isaret"] = mark  # sınavda puanlanan hüküm (saat ve ad Bilgi'de olduğu için sayı sayılmaz)
            out.append(r)
    return out


def _isaret(kind: str, f: dict, q: str) -> list[str]:
    d = f["deps"]
    return {"daginik-araya": [_t(d[0]), _t(d[-1])], "daginik-don": [_t(d[-1])], "daginik-yarim": [f["pazar"]],
            "daginik-iki": [f["ecz"], _t(d[0])], "daginik-sor": list(f["firin"]),
            "daginik-belirsiz": [f"{f['kapanis'][0]}:00"], "daginik-dogru": [_t(d[1])],
            "daginik-yanlis": [f["ecz"]] if f["ecz_other"] in q else [_t(d[1])]}.get(kind, [])


# ------------------------------------------------------------------ 2. kendi oranlarımız

# 2026-12-30 (sahibin kararı: "TÜİK oranlarını çıkar, kendi sayılarımızı koy"): önceki sürüm TÜİK yıllık TÜFE'si ve
# MGM'ye yakın il sıcaklıklarıyla hesap yaptırıyordu (dış istatistik). Artık her sayı İLÇENİN KENDİ kaydından gelir:
# fiyat artışı ilçenin pazar kayıtlarından, mevsim ortalaması ilçenin hava kayıtlarından. Dış sayı yoktur.


def _d(s: str) -> Decimal:
    return Decimal(s.replace(".", "").replace(",", "."))


def _tr(v: Decimal, places: int = 2) -> str:
    """Türkçe yazım: binlik nokta, ondalık virgül; gereksiz sıfır yok"""
    q = v.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP).normalize()
    if q == q.to_integral():
        q = q.quantize(Decimal(1))
    ip, _, fr = format(q, "f").partition(".")
    ip = f"{int(ip):,}".replace(",", ".")
    return ip + ("," + fr if fr else "")


def _artislar(d: dict):
    """(ürün, birim, kasaba, ilk gün, ilk fiyat, son gün, son fiyat, kayıt sırası) — aynı kasabanın aynı ürünü, iki ayrı gün"""
    by: dict[str, list[tuple[int, dict]]] = {}
    for index, e in enumerate(d.get("log") or []):
        if e.get("type") == "pazar" and e.get("prices"):
            by.setdefault(e["item"], []).append((index, e))
    for item, evs in sorted(by.items()):
        for x in range(len(evs)):
            for y in range(x + 1, len(evs)):
                (i0, a), (i1, b) = evs[x], evs[y]
                old = {p["town"]: p["price"] for p in a["prices"]}
                for p in b["prices"]:
                    if p["town"] in old and old[p["town"]] > 0 and b["day"] > a["day"]:
                        yield item, a.get("unit", "birim"), p["town"], a["day"], old[p["town"]], b["day"], p["price"], (i0, i1)


def kendi_oran_rows(d: dict, n: int = 24) -> list[dict]:
    """İlçenin kendi pazar ve hava kayıtlarından oran hesabı (kayit_izi ile). Kendi tohumu."""
    g = random.Random(f"{d.get('seed', 0)}-kendi-oran")
    ilce = d.get("ilce", "İlçe")
    out: list[dict] = []
    arts = list(_artislar(d))
    arts = g.sample(arts, min(n, len(arts)))
    for k, (item, unit, town, d0, p0, d1, p1, iz) in enumerate(arts):
        pct = (Decimal(p1) - p0) * 100 / p0
        ctx = (f"{ilce} pazar kaydı. {town} pazarında bir {unit} {item} {d0}. gün {p0} lira, {d1}. gün {p1} lira.")
        kind = ("oran-artis", "oran-kira", "oran-maas")[k % 3]
        if kind == "oran-artis":
            q = g.choice([f"{item.capitalize()} fiyatı yüzde kaç değişti?", f"{item.capitalize()} ne kadar pahalandı ya da ucuzladı?"])
            yon = (f"yani fiyat yüzde {_tr(pct, 1)} arttı" if pct > 0 else f"yani fiyat yüzde {_tr(-pct, 1)} düştü"
                   if pct < 0 else "yani fiyat hiç değişmedi")
            a = (f"Önce iki fiyatın farkını bulalım: {p1} - {p0} = {p1 - p0} lira. Sonra farkı eski fiyata bölüp "
                 f"yüzle çarpalım: {p1 - p0} ÷ {p0} × 100 = {_tr(pct, 1)}; {yon}.")
        elif kind == "oran-kira":
            rent = g.randint(20, 120) * 100
            new = Decimal(rent) * (100 + pct) / 100
            ctx += f" Bir dükkânın kirası {_tr(Decimal(rent))} lira."
            q = g.choice([f"Kira {item} fiyatıyla aynı oranda değişse kaç lira olur?",
                          f"Kiraya {item} fiyatındaki değişim oranı uygulansa ne olur?"])
            a = (f"Önce {item} fiyatındaki değişimi bulalım: ({p1} - {p0}) ÷ {p0} × 100 = yüzde {_tr(pct, 1)}. "
                 f"Kiraya aynı oranı uygularsak {_tr(Decimal(rent))} × (100 + {_tr(pct, 1)}) ÷ 100 = {_tr(new)} lira olur. "
                 "Bu yalnız aynı oranla yapılan bir hesaptır; gerçek kira sözleşmeye bağlıdır.")
        else:
            raise_ = g.choice([5, 10, 15, 20, 25, 30, 40])
            ratio = Decimal(100 + raise_) / (100 + pct)
            who = g.choice(PEOPLE)
            ctx += f" {who} aynı dönemde yüzde {raise_} zam aldı."
            q = g.choice([f"Zam {item} fiyatındaki değişimi karşıladı mı?", f"{who} {item} almakta daha mı rahat?"])
            a = (f"{item.capitalize()} fiyatındaki değişim ({p1} - {p0}) ÷ {p0} × 100 = yüzde {_tr(pct, 1)}. "
                 f"Zam çarpanını fiyat çarpanına bölelim: {_tr(Decimal(100 + raise_) / 100)} ÷ {_tr((100 + pct) / 100, 4)} = {_tr(ratio)}. "
                 + ("Sonuç bir ya da birin üstünde, yani zam bu değişimi karşıladı." if ratio >= 1
                    else "Sonuç birin altında, yani zam bu değişimi karşılamadı."))
        r = _row(ctx, [(q, a)], kind)
        if r:
            r["kayit_izi"] = [d.get("seed"), *iz, item, town]
            out.append(r)
    # mevsim: bir kasabanın son yedi kaydının en yüksek sıcaklıkları, ilçenin kendi hava kaydından
    hava = [(i, e) for i, e in enumerate(d.get("log") or []) if e.get("type") == "hava" and e.get("towns")]
    for _ in range(min(n // 2, max(0, len(hava) - 8))):
        k = g.randrange(7, len(hava))
        week = hava[k - 7:k]
        town = g.choice([t["town"] for t in hava[k][1]["towns"]])
        vals = [next(t["max"] for t in e["towns"] if t["town"] == town) for _, e in week]
        today = next(t["max"] for t in hava[k][1]["towns"] if t["town"] == town)
        avg = Decimal(sum(vals)) / 7
        ctx = (f"{ilce} hava kaydı, {town}. Önceki yedi günün en yüksek sıcaklıkları: " + ", ".join(map(str, vals))
               + f" derece. Bugün ({hava[k][1]['day']}. gün) en yüksek {today} derece.")
        q = g.choice(["Bugün son yedi güne göre sıcak mı soğuk mu?", "Bugün haftanın ortalamasına göre nasıl?"])
        diff = Decimal(today) - avg
        fark = (f"bugün ortalamadan {_tr(diff, 1)} derece daha sıcak" if diff > 0 else
                f"bugün ortalamadan {_tr(-diff, 1)} derece daha soğuk" if diff < 0 else "bugün tam ortalamada")
        a = (f"Önce yedi günün ortalamasını bulalım: toplam {sum(vals)}, bunu yediye bölünce {_tr(avg, 1)} derece eder. "
             f"Bugünkü değer {today} derece, yani {fark}.")
        r = _row(ctx, [(q, a)], "oran-mevsim")
        if r:
            r["kayit_izi"] = [d.get("seed"), hava[k - 7][0], hava[k][0], town]
            out.append(r)
    return out


# ------------------------------------------------------------------ 3. Orion Derlemi cümleleri

DERLEM_DIR = ROOT / "orion-derlemi"


def _agents() -> dict[str, str]:
    cmds = json.loads((ROOT / "shared" / "protocol" / "v1" / "commands.json").read_text(encoding="utf-8"))["commands"]
    return {c: v.get("agent", "") for c, v in cmds.items()}


def derlem_rows(d: Path | None = None, limit: int = 400) -> list[dict]:
    """Gerçek komut cümlesi → "İş:" satırı. Varsayılan kapalı (ORION_DERLEM_SORU=1); çit ve izin train.load_derlem ile aynı"""
    if os.environ.get("ORION_DERLEM_SORU", "0") != "1":
        return []
    d = d or DERLEM_DIR
    if not d.is_dir():
        return []
    from . import datagen
    from .kurgu_kopru import is_row
    from .massive import held_out_keys, norm_key
    held, agents, out = held_out_keys(), _agents(), []
    for p in sorted(d.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if len(out) >= limit:
                return out
            try:
                r = json.loads(line) if line.strip() else None
            except ValueError:
                r = None
            if not r or r.get("training_allowed") is not True or not r.get("src") or not r.get("tgt"):
                continue
            if norm_key(r["src"]) in held or datagen._fenced(r["src"]):
                continue
            try:
                t = json.loads(r["tgt"]) if isinstance(r["tgt"], str) else r["tgt"]
            except ValueError:
                continue
            cmd = t.get("cmd", "")
            agent = agents.get(cmd)
            if not agent or cmd in ("ask", "help"):
                continue
            row = is_row({"agent": agent, "src": r["src"], "cmd": cmd, "gold": {"args": t.get("args") or {}}})
            if row:
                row.update({"source": "orion-derlemi", "license": "cc-by-4.0"})
                out.append(row)
    return out
