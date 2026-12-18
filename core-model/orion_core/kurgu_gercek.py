"""Kasaba gerçeklik paketi (2026-12-18; sahibin kararı: "kasaba simülasyonu birazcık gerçekleri görmeli", üç madde onaylı).

1. daginik-*  Gerçek konuşma dağınıktır. Sözü yarıda kesilen ("dur, kapı çalıyor") sonra dönen ("ne diyordum?"); sayıyı yanlış
              hatırlayan ("8.15 değil miydi?"); belirsiz gösteren ("şey, hani o fırın"); tek mesajda iki iş isteyen; konuyu
              değiştirip geri dönen; cümlesini yarıda düzelten. Orion önceki sözü hatırlar, Bilgi'yle düzeltir, iki aday varsa
              tahmin etmez sorar, iki isteğin ikisini de cevaplar.
2. oran-*     Gerçek oranlar: Türkiye yıllık TÜFE (TÜİK, Aralık/Aralık; 2018-2024) ile fiyat ve maaş hesabı, üç ilin yaklaşık
              aylık sıcaklık ortalamasıyla "mevsime göre" yorum. Sayılar Bilgi satırında yazılıdır; model onları okur, uydurmaz.
              Kaynak: TÜİK TÜFE bültenleri (değerler bellekten, tek tek doğrulanmadı); sıcaklıklar MGM uzun yıllar
              ortalamalarına yakın yuvarlak değerler (doğrulanmadı). Lisans: istatistik değeri, alıntı; "doğrulanmadı".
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


# ------------------------------------------------------------------ 2. gerçek oranlar

# TÜİK yıllık TÜFE, Aralık/Aralık (%). Değerler bellekten; tek tek doğrulanmadı.
TUFE = {2018: "20,30", 2019: "11,84", 2020: "14,60", 2021: "36,08", 2022: "64,27", 2023: "64,77", 2024: "44,38"}
# Yaklaşık aylık ortalama sıcaklık (°C), MGM uzun yıllar ortalamasına yakın yuvarlak değerler; doğrulanmadı.
AY = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
YAKIN = {"Ankara": "Ankara'ya", "İstanbul": "İstanbul'a", "Antalya": "Antalya'ya"}
SICAK = {"Ankara": [0, 2, 6, 11, 16, 20, 24, 24, 19, 13, 7, 2],
         "İstanbul": [6, 6, 8, 12, 17, 22, 24, 25, 21, 17, 12, 8],
         "Antalya": [10, 11, 13, 16, 21, 25, 29, 29, 25, 20, 15, 11]}
URUN = [("ekmek", 5), ("simit", 5), ("bir kilo domates", 10), ("bir litre süt", 15), ("bir kilo peynir", 100)]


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


def enflasyon(g, town):
    y = g.choice(sorted(TUFE))
    rate = TUFE[y]
    name, base = g.choice(URUN)
    old = base * g.randint(2, 8)
    k = g.randrange(3)
    if k == 0:  # ürün enflasyondan çok mu arttı
        pct = g.choice([30, 40, 50, 60, 70, 80, 100])
        new = Decimal(old) * (100 + pct) / 100
        ctx = (f"{town} pazarı. TÜİK yıllık enflasyon (TÜFE, Aralık) {y}: %{rate}. {name.capitalize()} {y - 1} sonunda "
               f"{old} TL, {y} sonunda {_tr(new)} TL.")
        diff = new - old
        cmp_ = "üstünde" if pct > _d(rate) else "altında"
        q = g.choice([f"{name.capitalize()} enflasyondan çok mu arttı?", f"{name.capitalize()} fiyatı enflasyona göre nasıl?"])
        a = (f"Artış {_tr(new)} - {old} = {_tr(diff)} TL. {_tr(diff)} ÷ {old} = {_tr(diff / old)}, yani yüzde {pct}. "
             f"Aynı yıl enflasyon yüzde {rate}; {name} enflasyonun {cmp_} kaldı.")
        return ctx, [(q, a)], "oran-enflasyon"
    if k == 1:  # aynı oranla artsaydı
        rent = g.randint(20, 120) * 100
        f = Decimal(100) + _d(rate)
        mult = _tr(f / 100, 4)
        new = Decimal(rent) * f / 100
        ctx = f"{town}. Kira {y} başında {_tr(Decimal(rent))} TL. TÜİK yıllık enflasyon (TÜFE, Aralık) {y}: %{rate}."
        q = g.choice(["Kira enflasyon kadar artsaydı ne olurdu?", "Enflasyon oranında zam gelirse kira kaç olur?"])
        a = (f"Yüzde {rate} artış, {mult} ile çarpmak demek: {_tr(Decimal(rent))} × {mult} = {_tr(new)} TL. "
             "Gerçek zam sözleşmeye ve yasal sınıra bağlıdır; bu yalnız enflasyon kadar artış hesabı.")
        return ctx, [(q, a)], "oran-kira"
    # maaşın gerçek değeri
    raise_ = g.choice([25, 30, 40, 50, 60, 70, 80])
    f = Decimal(100) + _d(rate)
    ratio = (Decimal(100 + raise_) / f)
    ctx = (f"{town}. {g.choice(PEOPLE)} {y} yılında yüzde {raise_} zam aldı. TÜİK yıllık enflasyon (TÜFE, Aralık) "
           f"{y}: %{rate}.")
    q = g.choice(["Zam enflasyonu karşıladı mı?", "Alım gücüm arttı mı azaldı mı?"])
    up = ratio >= 1
    a = (g.choice(["Zammı enflasyona bölelim: ", "Zam çarpanını enflasyon çarpanına bölelim: "]) + f"{_tr(Decimal(100 + raise_) / 100)} ÷ {_tr(f / 100, 4)} = {_tr(ratio)}. "
         + ("Birin üstünde: alım gücü arttı, zam enflasyonu karşıladı." if up
            else f"Birin altında: alım gücü düştü, zam yüzde {rate} enflasyonu karşılamadı."))
    return ctx, [(q, a)], "oran-maas"


def mevsim(g, town):
    city = g.choice(sorted(SICAK))
    m = g.randrange(12)
    norm = SICAK[city][m]
    k = g.randrange(2)
    if k == 0:
        today = norm + g.choice([o for o in (-7, -5, -3, 0, 4, 6, 8) if norm + o >= 0])
        ctx = (f"{town} (iklimi {YAKIN[city]} yakın). {AY[m].capitalize()} ortalaması yaklaşık {norm} derece. "
               f"Bugün {today} derece.")
        q = g.choice([f"Bugün {AY[m]} için normal mi?", "Hava mevsime göre nasıl?"])
        if today > norm:
            a = f"Farkı bulalım: {today} - {norm} = {today - norm}. Ortalamadan {today - norm} derece sıcak; mevsime göre ılık bir gün."
        elif today < norm:
            a = f"Farkı bulalım: {norm} - {today} = {norm - today}. Ortalamadan {norm - today} derece soğuk; kalın giyin."
        else:
            a = f"Tam mevsim normalinde: ortalama da bugün de {norm} derece."
        return ctx, [(q, a)], "oran-mevsim"
    hot = max(range(12), key=lambda i: SICAK[city][i])
    cold = min(range(12), key=lambda i: SICAK[city][i])
    ctx = (f"{town} (iklimi {YAKIN[city]} yakın). Aylık ortalamalar yaklaşık: en sıcak {AY[hot]} {SICAK[city][hot]} derece, "
           f"en soğuk {AY[cold]} {SICAK[city][cold]} derece.")
    q = g.choice(["Yazla kış arasında kaç derece fark var?", "En sıcak ayla en soğuk ay arasındaki fark ne?"])
    a = (f"{SICAK[city][hot]} - {SICAK[city][cold]} = {SICAK[city][hot] - SICAK[city][cold]}. En sıcak ay {AY[hot]}, en "
         f"soğuk ay {AY[cold]}; aradaki fark {SICAK[city][hot] - SICAK[city][cold]} derece.")
    return ctx, [(q, a)], "oran-mevsim"


def oran_rows(d: dict, n: int = 36) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-oran")
    towns = [t["name"] for t in d.get("towns") or []]
    if not towns:
        return []
    out = []
    for i in range(n):
        ctx, turns, kind = (enflasyon if i % 3 else mevsim)(g, g.choice(towns))
        r = _row(ctx, turns, kind)
        if r:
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
