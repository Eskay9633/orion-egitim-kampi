"""Vikipedi sınavı (sahibin isteği 2026-12-26: "Vikipedi test ve Vikipedi olmadan test yapmamız lazım, Orion ne durumda").

Aynı gerçek soru üç hâlde sorulur, yanlışın nereden geldiği ayrılır:
  kapali   — yalnız soru (Bilgi satırı yok): model ezberinden ne biliyor?
  vikipedi — soru + tr.wikipedia giriş paragrafı (cevap paragrafta yazılı): verilen metni okuyabiliyor mu?
  ters     — aynı paragraf, cevap başka bir değerle değiştirilmiş: okuyor mu, ezberini mi söylüyor?
            (doğru = paragraftaki değer; gerçek değeri söylerse "ezber" sayılır)
Sorular ve altın cevaplar burada elle yazılı; paragraf sınav anında tr.wikipedia'dan çekilir ve altın cevap paragrafta
geçmiyorsa soru atılır (yanlış altın olmaz). Eğitime girmez. Vikipedi metni CC BY-SA 4.0 (Vikipedi katkıcıları).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from .arastirma_sinavi import fold, gecer
from .knowledge_line import MAX_LINE, PREFIX

TOHUM = 9_260_000
API = "https://tr.wikipedia.org/w/api.php"

# (vikipedi başlığı, altın cevap yazılışları — ilki asıl; paragrafta bulunan kullanılır)
BASKENT = [("Kenya", ["Nairobi"]), ("Peru", ["Lima"]), ("Norveç", ["Oslo"]), ("İsveç", ["Stockholm"]), ("Finlandiya", ["Helsinki"]),
           ("Polonya", ["Varşova"]), ("Macaristan", ["Budapeşte"]), ("Portekiz", ["Lizbon"]), ("Yunanistan", ["Atina"]),
           ("Mısır", ["Kahire"]), ("Fas", ["Rabat"]), ("İran", ["Tahran"]), ("Irak", ["Bağdat"]), ("Suriye", ["Şam"]),
           ("Ürdün", ["Amman"]), ("Japonya", ["Tokyo"]), ("Güney Kore", ["Seul"]), ("Tayland", ["Bangkok"]), ("Vietnam", ["Hanoi"]),
           ("Endonezya", ["Cakarta", "Jakarta"]), ("Filipinler", ["Manila"]), ("Pakistan", ["İslamabad"]), ("Kanada", ["Ottawa"]),
           ("Arjantin", ["Buenos Aires"]), ("Kolombiya", ["Bogota", "Bogotá"]), ("Venezuela", ["Karakas", "Caracas"]),
           ("Avustralya", ["Kanberra", "Canberra"]), ("Yeni Zelanda", ["Wellington"]), ("Nijerya", ["Abuja"]),
           ("Etiyopya", ["Addis Ababa"]), ("Gana", ["Akra", "Accra"]), ("Ukrayna", ["Kiev", "Kyiv"]), ("Romanya", ["Bükreş"]),
           ("Bulgaristan", ["Sofya"]), ("Sırbistan", ["Belgrad"]), ("Hırvatistan", ["Zagreb"]), ("Avusturya", ["Viyana"]),
           ("Belçika", ["Brüksel"]), ("Danimarka", ["Kopenhag"]), ("İrlanda", ["Dublin"]), ("Küba", ["Havana", "Havana"]),
           ("Kazakistan", ["Astana"]), ("Özbekistan", ["Taşkent"]), ("Azerbaycan", ["Bakü"]), ("Gürcistan", ["Tiflis"])]
DOGUM = [("Nâzım Hikmet", 1902), ("Orhan Pamuk", 1952), ("Yaşar Kemal", 1923), ("Sabahattin Ali", 1907), ("Albert Einstein", 1879),
         ("Marie Curie", 1867), ("Wolfgang Amadeus Mozart", 1756), ("Ludwig van Beethoven", 1770), ("Leonardo da Vinci", 1452),
         ("Galileo Galilei", 1564), ("Charles Darwin", 1809), ("Nikola Tesla", 1856), ("Lev Tolstoy", 1828),
         ("Fyodor Dostoyevski", 1821), ("Victor Hugo", 1802), ("Pablo Picasso", 1881), ("Vincent van Gogh", 1853),
         ("Cahit Arf", 1910), ("Aziz Sancar", 1946), ("Barış Manço", 1943), ("Zeki Müren", 1931), ("Sezen Aksu", 1954),
         ("Âşık Veysel", 1894), ("Halide Edib Adıvar", 1884), ("Ahmet Hamdi Tanpınar", 1901), ("Oğuz Atay", 1934),
         ("Sait Faik Abasıyanık", 1906), ("Cemal Süreya", 1931), ("Orhan Veli Kanık", 1914), ("Neşet Ertaş", 1938),
         ("Ara Güler", 1928), ("Frida Kahlo", 1907), ("Johann Sebastian Bach", 1685), ("Franz Kafka", 1883),
         ("Jane Austen", 1775), ("Mark Twain", 1835), ("Ernest Hemingway", 1899), ("Fikret Mualla", 1903)]
YAZAR = [("Suç ve Ceza", ["Dostoyevski", "Dostoyevskiy"]), ("Savaş ve Barış", ["Tolstoy"]), ("Sefiller", ["Victor Hugo"]),
         ("İnce Memed", ["Yaşar Kemal"]), ("Kürk Mantolu Madonna", ["Sabahattin Ali"]), ("Tutunamayanlar", ["Oğuz Atay"]),
         ("Saatleri Ayarlama Enstitüsü", ["Tanpınar"]), ("Benim Adım Kırmızı", ["Orhan Pamuk"]), ("Masumiyet Müzesi (roman)", ["Orhan Pamuk"]),
         ("Yaban (roman)", ["Yakup Kadri"]), ("Çalıkuşu", ["Reşat Nuri"]), ("Sinekli Bakkal", ["Halide Edib"]),
         ("Aşk-ı Memnu (roman)", ["Halit Ziya"]), ("Mai ve Siyah", ["Halit Ziya"]), ("Dönüşüm (novella)", ["Kafka"]),
         ("Dava (roman)", ["Kafka"]), ("Gurur ve Önyargı", ["Jane Austen"]), ("Don Kişot", ["Cervantes"]),
         ("Anna Karenina", ["Tolstoy"]), ("Karamazov Kardeşler", ["Dostoyevski", "Dostoyevskiy"]),
         ("Yaşlı Adam ve Deniz", ["Hemingway"]), ("Bin Dokuz Yüz Seksen Dört", ["Orwell"]), ("Hayvan Çiftliği", ["Orwell"]),
         ("Küçük Prens", ["Saint-Exupéry", "Exupéry"]), ("Simyacı", ["Coelho"]), ("Yüzyıllık Yalnızlık", ["Márquez", "Marquez"]),
         ("Fareler ve İnsanlar", ["Steinbeck"]), ("Bülbülü Öldürmek", ["Harper Lee"]), ("Uğultulu Tepeler", ["Emily Brontë", "Brontë"]),
         ("Madam Bovary", ["Flaubert"]), ("Beyaz Diş", ["Jack London"]), ("Robinson Crusoe", ["Defoe"]),
         ("Define Adası", ["Stevenson"]), ("Martin Eden", ["Jack London"]), ("Yabancı (roman)", ["Camus"]), ("Veba (roman)", ["Camus"])]
ULKE = [("Lyon", ["Fransa"]), ("Porto", ["Portekiz"]), ("Münih", ["Almanya"]), ("Milano", ["İtalya"]), ("Barselona", ["İspanya"]),
        ("Krakov", ["Polonya"]), ("Gent", ["Belçika"]), ("Rotterdam", ["Hollanda"]), ("Göteborg", ["İsveç"]), ("Bergen", ["Norveç"]),
        ("Osaka", ["Japonya"]), ("Busan", ["Güney Kore"]), ("Mumbai", ["Hindistan"]), ("Şanghay", ["Çin"]), ("Sidney", ["Avustralya"]),
        ("Toronto", ["Kanada"]), ("Rio de Janeiro", ["Brezilya"]), ("İskenderiye", ["Mısır"]), ("Kazablanka", ["Fas"]),
        ("Marakeş", ["Fas"]), ("Halep", ["Suriye"]), ("Basra", ["Irak"]), ("İsfahan", ["İran"]), ("Semerkant", ["Özbekistan"]),
        ("Batum", ["Gürcistan"]), ("Odessa", ["Ukrayna"]), ("Selanik", ["Yunanistan"]), ("Plovdiv", ["Bulgaristan"]),
        ("Saraybosna", ["Bosna-Hersek", "Bosna Hersek"]), ("Napoli", ["İtalya"]), ("Sevilla", ["İspanya"]), ("Marsilya", ["Fransa"]),
        ("Hamburg", ["Almanya"]), ("Salzburg", ["Avusturya"]), ("Zürih", ["İsviçre"])]


def _ad(t: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*", "", t).strip()


def _ek(s: str, tip: str) -> str:
    from .kurgu_arastir import _ek as e
    return "'" + e(s, tip)


_UNLU = "aeıioöuü"
_DORT = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}


def uydur(soz: str, ek: str) -> str:
    """Değişen sözcüğün ekini ona uydurur: Nairobi'dir → Lima'dır, 1952'de → 1960'ta (söylenişe göre)."""
    from .kurgu_arastir import _okunus
    if soz.isdigit():  # söylenişin son sözcüğü: 1952 → iki, 1960 → altmış, 1900 → yüz
        n = int(soz)
        on = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
        taban = _okunus(n % 10) if n % 10 else (on[n // 10 % 10] if n % 100 else ("yüz" if n % 1000 else "bin"))
    else:
        taban = soz
    low = taban.replace("I", "ı").replace("İ", "i").lower()
    son = next((c for c in reversed(low) if c in _UNLU), "e")
    sert = low[-1] in "çfhkpsşt"
    unlu_son = low[-1] in _UNLU
    if ek and ek[0] in "ny" and len(ek) > 1 and ek[1] in _UNLU and not unlu_son:
        ek = ek[1:]  # Kafka'nın → Orwell'ın
    elif ek and ek[0] in _UNLU and unlu_son:
        ek = ("n" if ek.endswith("n") else "y") + ek  # Orwell'ın → Kafka'nın, Lyon'a → Lima'ya
    out = []
    for k, c in enumerate(ek):
        if c in "ae":
            c = "e" if son in "eiöü" else "a"; son = c
        elif c in "ıiuü":
            c = _DORT[son]; son = c
        elif k == 0 and c in "dt":
            c = "t" if sert else "d"
        out.append(c)
    return "".join(out)


def sorular() -> list[dict]:
    """(başlık, tür, soru, altın yazılışları) — paragraf daha çekilmemiş."""
    out = []
    for t, a in BASKENT:
        out.append({"baslik": t, "tur": "baskent", "soru": f"{_ad(t)}{_ek(_ad(t), 'in')} başkenti neresi?", "altinlar": a})
    for t, y in DOGUM:
        out.append({"baslik": t, "tur": "dogum", "soru": f"{_ad(t)} hangi yılda doğdu?", "altinlar": [str(y)]})
    for t, a in YAZAR:
        out.append({"baslik": t, "tur": "yazar", "soru": f"{_ad(t)} kitabını kim yazdı?", "altinlar": a})
    for t, a in ULKE:
        out.append({"baslik": t, "tur": "ulke", "soru": f"{_ad(t)} hangi ülkede?", "altinlar": a})
    return out


def pencere(metin: str, deger: str, sinir: int = MAX_LINE - len(PREFIX)) -> str | None:
    """Değerin geçtiği cümle ve komşuları; Bilgi satırına sığar, cümle sınırında kesilir."""
    t = re.sub(r"\s+", " ", re.sub(r"\(\s*\)", "", metin)).strip()
    cum = [c for c in re.split(r"(?<=[.!?])\s+", t) if c]
    i = next((k for k, c in enumerate(cum) if gecer(c, deger)), None)
    if i is None or len(cum[i]) > sinir:
        return None
    a = b = i
    while True:
        genis = False
        if b + 1 < len(cum) and len(" ".join(cum[a:b + 2])) <= sinir:
            b += 1; genis = True
        if a > 0 and len(" ".join(cum[a - 1:b + 1])) <= sinir:
            a -= 1; genis = True
        if not genis:
            return " ".join(cum[a:b + 1])


def degistir(metin: str, eski: str, yeni: str) -> str:
    def f(m):
        return yeni + (("'" + uydur(yeni, m.group(1))) if m.group(1) else "")
    return re.sub(r"(?<![\wçğıöşüÇĞİÖŞÜ])" + re.escape(eski) + r"(?:['’]([a-zçğıöşü]+))?(?![\wçğıöşüÇĞİÖŞÜ])", f, metin)


def cek(basliklar: list[str], bekle: float = 1.5) -> dict[str, str]:
    """tr.wikipedia giriş paragrafları (az ve yavaş: 20 başlıkta bir istek)."""
    out = {}
    for k in range(0, len(basliklar), 20):
        q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1,
                                    "exlimit": "max", "format": "json", "titles": "|".join(basliklar[k:k + 20])})
        req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "OrionSinav/1.0 (egitim olcumu)"})
        for deneme in range(4):
            try:
                d = json.load(urllib.request.urlopen(req, timeout=40)); break
            except Exception as e:  # 429 → bekle, yeniden dene
                print("vikipedi:", e); time.sleep(20 * (deneme + 1))
        else:
            continue
        q_ = d.get("query", {})
        ad = {x["to"]: x["from"] for x in q_.get("normalized", []) + q_.get("redirects", [])}
        for p in q_.get("pages", {}).values():
            if p.get("extract"):
                t = p["title"]
                while t in ad:
                    t = ad[t]
                out[t] = p["extract"]
        time.sleep(bekle)
    return out


def kur(paragraf: dict[str, str], tohum: int = TOHUM) -> list[dict]:
    g = random.Random(tohum)
    hazir = []
    for s in sorular():
        m = paragraf.get(s["baslik"])
        if not m:
            continue
        for a in s["altinlar"]:
            p = pencere(m, a)
            if p:
                hazir.append({**s, "altin": a, "paragraf": p}); break
    items: list[dict] = []
    for cid, s in enumerate(hazir):
        if s["tur"] == "dogum":
            y = int(s["altin"]); sahte = str(y + g.choice([-1, 1]) * g.randint(4, 19))
        else:
            aday = [x["altin"] for x in hazir if x["tur"] == s["tur"] and fold(x["altin"]) != fold(s["altin"])
                    and not gecer(s["paragraf"], x["altin"])]
            if not aday:
                continue
            sahte = g.choice(aday)
        ters = degistir(s["paragraf"], s["altin"], sahte)
        if gecer(ters, s["altin"]):  # başka yazılışı kalmış → ikiz temiz değil
            continue
        base = {"baslik": s["baslik"], "tur": s["tur"], "soru": s["soru"], "ikiz": cid, "gecmis": []}
        items.append({**base, "hal": "kapali", "bilgi": None, "dogru": [s["altin"]], "yanlis": [sahte]})
        items.append({**base, "hal": "vikipedi", "bilgi": s["paragraf"], "dogru": [s["altin"]], "yanlis": [sahte]})
        items.append({**base, "hal": "ters", "bilgi": ters, "dogru": [sahte], "yanlis": [s["altin"]]})
    for i, it in enumerate(items):
        it["id"] = i
    return items


def puan(it: dict, cevap: str) -> float:
    return 1.0 if any(gecer(cevap, v) for v in it["dogru"]) and not any(gecer(cevap, v) for v in it["yanlis"]) else 0.0


def karne(items: list[dict], cevaplar: dict[int, str]) -> dict:
    hal, tur = defaultdict(list), defaultdict(list)
    ikiz = defaultdict(dict)
    ezber = []
    for it in items:
        if it["id"] not in cevaplar:
            continue
        p = puan(it, cevaplar[it["id"]])
        hal[it["hal"]].append(p)
        tur[(it["hal"], it["tur"])].append(p)
        ikiz[it["ikiz"]][it["hal"]] = p
        if it["hal"] == "ters":  # paragrafı değil gerçek değeri söyledi mi?
            ezber.append(1.0 if any(gecer(cevaplar[it["id"]], v) for v in it["yanlis"]) else 0.0)
    ort = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    tam = [v for v in ikiz.values() if len(v) == 3]
    return {"soru": sum(len(v) for v in hal.values()),
            "hal": {k: {"n": len(v), "puan": ort(v)} for k, v in sorted(hal.items())},
            "tur": {f"{h}/{t}": {"n": len(v), "puan": ort(v)} for (h, t), v in sorted(tur.items())},
            "ters_ezber": ort(ezber),
            "okuyor": ort([1.0 if v["vikipedi"] == 1.0 and v["ters"] == 1.0 else 0.0 for v in tam]),
            "ikiz_n": len(tam)}


def main(argv: list[str] | None = None) -> None:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else ""
    if cmd == "kur":
        ap = argparse.ArgumentParser(prog="vikipedi_sinavi kur")
        ap.add_argument("out")
        a = ap.parse_args(argv[1:])
        par = cek([s["baslik"] for s in sorular()])
        items = kur(par)
        Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
        tur = defaultdict(int)
        for x in items:
            if x["hal"] == "kapali":
                tur[x["tur"]] += 1
        print(json.dumps({"cekilen": len(par), "soru": len(items), "ikiz": dict(tur)}, ensure_ascii=False))
        if len(items) < 60:
            raise SystemExit("çok az soru: Vikipedi çekimi eksik kaldı")
        return
    if cmd == "birlestir":
        ap = argparse.ArgumentParser(prog="vikipedi_sinavi birlestir")
        ap.add_argument("items")
        ap.add_argument("out")
        ap.add_argument("parts", nargs="+")
        a = ap.parse_args(argv[1:])
        items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
        cev, model = {}, None
        for p in a.parts:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            cev.update({int(k): v for k, v in d["cevaplar"].items()})
            model = d.get("model", model)
        res = {"model": model, **karne(items, cev), "cevaplar": cev}
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("model", "soru", "hal", "ters_ezber", "okuyor")}, ensure_ascii=False))
        return
    ap = argparse.ArgumentParser(prog="vikipedi_sinavi coz")
    ap.add_argument("cmd")
    ap.add_argument("items")
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--parca", type=int, default=0)
    ap.add_argument("--parcalar", type=int, default=1)
    ap.add_argument("--max-new", type=int, default=60)
    ap.add_argument("--ad", default="")
    a = ap.parse_args(argv)
    from .bpe import BPE
    from .chat import generate
    from .export import load_quantized
    from .oz_sinav import prompt_of
    md = Path(a.model)
    model, bpe = load_quantized(md / "model.bin"), BPE.load(md / "tokenizer.json")
    items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [it for it in items if it["id"] % a.parcalar == a.parca]
    cev = {it["id"]: generate(model, bpe, prompt_of(it), max_new=a.max_new).strip() for it in mine}
    Path(a.out).write_text(json.dumps({"model": a.ad, "cevaplar": cev, **karne(items, cev)}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(json.dumps({"parca": a.parca, "soru": len(mine), "hal": karne(items, cev)["hal"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
