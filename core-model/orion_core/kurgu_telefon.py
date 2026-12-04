"""Kasabalının telefon günü → komut beyni örnekleri (2026-12-04, sahibin kararı: "simülasyonu geliştir, veriyi oradan al").

Simülasyon (tools/gelisim/simulasyon/src/core/ilce/telefon.ts) her gün kasabalıların telefona söylediği istekleri
ANLAM olarak kaydeder: tür + değerler (liste adı, ürün, randevu günü/saati, şarkı, lokanta...). Burada her istek bir
Türkçe cümleye ve protokol komutuna çevrilir. Cümle kalıpları bizim; değerler kasabanın hayatından gelir.

Orion'un işi olanlar: liste ekle/oku (etiketli not), takvim, hatırlatıcı, hesap, e-posta, alarm listesi.
İşi olmayanlar (cmd = ask; cevabı sohbet beyni verir, yeni komut YOK): çalma listesi, müzik, lokantada masa, ev cihazı,
saat/tarih sorusu, film, taksi, hava. Aynı kişinin aynı günkü istekleri karşıt çift kurar: "alışveriş listeme süt ekle"
ile "yolculuk listeme Yayla Yolu'nu ekle"; "takvime veli toplantısı" ile "lokantada masa"; "kaç eder" ile "saat kaç".

Defter: simülasyon çıktısından istek kayıtları (`build_defter`) → shared/core-model/telefon-defteri.jsonl.gz. Eğitim
anında cümleye çevrilir (her çekilişte farklı kalıp ve üslup). Kişi adı deftere girmez (yalnız e-posta göndereninin ilk
adı, o da kurgu). Lisans orion-kendi.
"""
from __future__ import annotations

import gzip
import json
import random
from functools import lru_cache
from pathlib import Path

from .kapsam_disi import _abl, num_words, uslup

DEFTER = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "telefon-defteri.jsonl.gz"

WD = [("pazartesi", "mon"), ("salı", "tue"), ("çarşamba", "wed"), ("perşembe", "thu"), ("cuma", "fri"), ("cumartesi", "sat"),
      ("pazar günü", "sun")]
_NUM_SFX = {0: "da", 1: "de", 2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de", 9: "da", 10: "da", 11: "de", 12: "de"}
UNIT_TR = {"kg": ("kilo", "kilosu"), "adet": ("tane", "tanesi"), "litre": ("litre", "litresi"), "paket": ("paket", "paketi")}


def day_phrase(rng: random.Random, off: int, wd: int) -> tuple[str, str]:
    """(Türkçe, kod): 1 → yarın (d+1), 2 → öbür gün (d+2) ya da gün adı; sonrası gün adı (mon..sun)."""
    if off == 1 and rng.random() < 0.8:
        return "yarın", "d+1"
    if off == 2 and rng.random() < 0.5:
        return "öbür gün", "d+2"
    name, code = WD[wd]
    if not name.endswith("günü") and rng.random() < 0.3:
        name += " günü"
    return name, code


def clock_phrase(hm: str) -> str:
    """'14:00' → "öğleden sonra 2'de", '08:30' → "sabah 8:30'da", '19:00' → "akşam 7'de"."""
    h, m = (int(x) for x in hm.split(":"))
    part = "sabah" if h < 12 else "öğlen" if h == 12 else "öğleden sonra" if h < 18 else "akşam"
    h12 = h if h <= 12 else h - 12
    if m:
        return f"{part} {h12}:{m:02d}'{'da' if m == 30 else _NUM_SFX[m % 10 or 10]}"
    return f"{part} {h12}'{_NUM_SFX[h12]}"


def _acc_inf(text: str) -> str:
    """'ilacını almak' → 'ilacını almayı', 'faturayı ödemek' → 'faturayı ödemeyi'."""
    return text[:-1] + ("yı" if text.endswith("mak") else "yi")


def _ask(rng: random.Random, tr: str) -> tuple[str, str, dict]:
    tr = uslup(rng, tr)
    return "ask", tr, {"question": tr}


def realize(req: dict, rng: random.Random, town: str = "") -> tuple[str, str, dict]:
    """Bir istek kaydı → (komut, cümle, argümanlar)."""
    k = req["k"]
    if k == "liste-ekle":
        lst, x = req["list"], req["item"]
        sfx = rng.choice(["listeme", "listesine"])
        tr = rng.choice([f"{lst} {sfx} {x} ekle", f"{lst} {sfx} {x} ekler misin", f"{x} {lst} {sfx} eklensin",
                         f"{lst} {sfx} {x} yaz"])
        args = {"text": x, "tags": [lst]}
        return "note.write", uslup(rng, tr, {"t": x, "g": lst}, fold_ok=False), args
    if k == "liste-oku":
        lst = req["list"]
        tr = rng.choice([f"{lst} listemi oku", f"{lst} listemi göster", f"{lst} listemde ne var", f"{lst} listemi aç"])
        return "note.search", uslup(rng, tr, {"q": lst}, fold_ok=False), {"query": lst}
    if k in ("takvim", "hatirlat"):
        dt, code = day_phrase(rng, req["off"], req["wd"])
        ct = clock_phrase(req["hm"])
        at = f"{code}@{req['hm']}"
        if k == "takvim":
            ev = req["event"]
            tr = rng.choice([f"{dt} {ct} {ev} takvime ekle", f"takvimime {dt} {ct} {ev} ekle", f"{ev} için {dt} {ct} takvime yaz",
                             f"{dt} {ct} {ev} var, takvimime koy"])
            return "calendar.add", uslup(rng, tr, {"t": ev, "d": dt, "c": ct}, fold_ok=False), {"title": ev, "start": at}
        x = req["text"]
        tr = rng.choice([f"{dt} {ct} {_acc_inf(x)} hatırlat", f"{dt} {ct} bana {_acc_inf(x)} hatırlat",
                         f"{_acc_inf(x)} {dt} {ct} hatırlatır mısın"])
        return "reminder.set", uslup(rng, tr, {"t": x, "a": _acc_inf(x), "d": dt, "c": ct}, fold_ok=False), {"at": at, "text": x}
    if k == "hesap":
        q, unit, item, price = req["qty"], req["unit"], req["item"], req["price"]
        u, per = UNIT_TR[unit]
        if rng.random() < 0.5:
            tr = f"{q} {u} {item}, {per} {price} liradan kaç eder"
        else:
            tr = f"{num_words(q)} {u} {item}, {per} {num_words(price)} lira, toplam kaç eder"
        return "calc.eval", uslup(rng, tr, {"q": tr}, fold_ok=False), {"expr": f"{q}*{price}"}
    if k == "eposta":
        n = req.get("from")
        if n:
            tr = rng.choice([f"{_abl(n)} e-posta geldi mi", f"{_abl(n)} mail var mı", f"{_abl(n)} gelen e-postaya bak"])
            return "mail.check", uslup(rng, tr, {"query": n}, fold_ok=False), {"query": n}
        tr = rng.choice(["e-postama bak", "yeni mail var mı", "gelen kutumu kontrol et", "bugün e-posta geldi mi", "postalarıma bak"])
        return "mail.check", uslup(rng, tr), {}
    if k == "alarm-liste":
        tr = rng.choice(["alarmlarım ne zaman çalacak", "kurulu alarmlarım neler", "hatırlatıcılarımı göster", "hangi alarmları kurmuştum"])
        return "reminder.list", uslup(rng, tr), {}
    # ---- Orion'un işi olmayanlar → ask
    if k == "calma-listesi":
        s, lst = req["song"], req["list"]
        return _ask(rng, rng.choice([f"{s} şarkısını {lst} listeme ekle", f"{lst} çalma listesine {s} ekle",
                                     f"{s} parçasını {lst} listesine koy", f"çalma listeme {s} ekle"]))
    if k == "muzik":
        s, g = req.get("song"), req["genre"]
        return _ask(rng, rng.choice([f"{s} çal", f"{s} şarkısını aç"]) if s else rng.choice([f"biraz {g} aç", f"{g} çal", f"bana {g} dinlet"]))
    if k == "masa":
        dt, _ = day_phrase(rng, req["off"], req["wd"])
        ct, v, n = clock_phrase(req["hm"]), req["venue"], req["people"]
        return _ask(rng, rng.choice([f"{v} için {dt} {ct} {n} kişilik masa ayırt", f"{dt} {ct} {_case(v, 'loc')} {n} kişilik yer ayırt",
                                     f"{_case(v, 'abl')} {dt} için rezervasyon yap"]))
    if k == "cihaz":
        d, act, room, deg = req["device"], req["act"], req.get("room"), req.get("deg")
        acc = {"kombi": "kombiyi", "klima": "klimayı", "ışık": "ışığı", "lamba": "lambayı", "televizyon": "televizyonu"}[d]
        where = f"{room} " if room else ""
        if act == "ayarla" and deg:
            return _ask(rng, rng.choice([f"{acc} {deg} dereceye ayarla", f"evi {deg} dereceye ısıt", f"{acc} {deg} dereceye getir"]))
        verb = "aç" if act == "ac" else "kapat"
        return _ask(rng, rng.choice([f"{where}{acc} {verb}", f"{where}{acc} {verb} lütfen", f"{acc} {verb}ır mısın"]))
    if k == "saat-soru":
        w = req["what"]
        return _ask(rng, rng.choice({"saat": ["saat kaç", "şu an saat kaç oldu", "saat kaçı gösteriyor"],
                                     "gun": ["bugün günlerden ne", "bugün hangi gün", "yarın hangi gün"],
                                     "tarih": ["bugün ayın kaçı", "bugünün tarihi ne", "ay sonuna kaç gün var"]}[w]))
    if k == "film":
        t = req.get("title")
        return _ask(rng, rng.choice([f"{t} filmi kaçta başlıyor", f"{t} filmini aç"]) if t else
                    rng.choice(["bu akşam ne izlesem", "bana bir film öner", "televizyonda bu akşam ne var"]))
    if k == "taksi":
        return _ask(rng, rng.choice([f"{_dat_town(req['to'])} taksi çağır", f"bana {_dat_town(req['to'])} gidecek bir taksi bul"]))
    if k == "hava-soru":
        t = req["town"]
        when = "yarın" if req["off"] else rng.choice(["bugün", "şimdi"])
        return _ask(rng, rng.choice([f"{when} {t}'ta hava nasıl", f"{when} yağmur yağacak mı", f"{when} şemsiye alayım mı",
                                     f"{when} dışarısı soğuk mu"]))
    raise ValueError(f"bilinmeyen istek türü: {k}")


def _case(name: str, case: str) -> str:
    """Kesmeli bulunma/ayrılma eki: Pide'de, Kebap'tan, Lokantası'nda, Evi'nden (ı/i/u/ü ile biten tamlama → n kaynaşması)."""
    low = name.lower()
    v = next((c for c in reversed(low) if c in "aeıioöuü"), "a")
    a = "a" if v in "aıou" else "e"
    last = low[-1]
    if last in "ıiuü":
        pre = "n" + "d"
    elif last in "ae":
        pre = "d"
    else:
        pre = "t" if last in "fstkçşhp" else "d"
    return f"{name}'{pre}{a}" + ("n" if case == "abl" else "")


def _dat_town(t: str) -> str:
    """İlçe kasaba adları ünsüzle biter ve son ünlüsü kalındır (ILCE_TOWNS): Karabulak'a."""
    return f"{t}'a"


def build_defter(ilce_files: list[Path], out: Path, limit: int = 30000, seed: int = 7) -> dict:
    """İlçe kayıtlarındaki telefon isteklerinden defter (yalnız istek + kasaba adı; kişi adı yok)."""
    from collections import Counter
    rows = []
    for p in ilce_files:
        op = gzip.open if str(p).endswith(".gz") else open
        with op(p, "rt", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                for t in d.get("telefon", []):
                    for q in t["reqs"]:
                        rows.append({"town": t["town"], "req": q})
    rng = random.Random(seed)
    rng.shuffle(rows)
    rows = rows[:limit]
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {"istek": len(rows), "turler": dict(Counter(r["req"]["k"] for r in rows).most_common())}


@lru_cache(maxsize=1)
def defter() -> tuple[dict, ...]:
    if not DEFTER.exists():
        return ()
    with gzip.open(DEFTER, "rt", encoding="utf-8") as f:
        return tuple(json.loads(line) for line in f if line.strip())


def telefon_example(rng: random.Random) -> tuple[str, str, dict] | None:
    """Defterden rastgele bir istek → (komut, cümle, argümanlar); defter yoksa None."""
    d = defter()
    if not d:
        return None
    r = rng.choice(d)
    return realize(r["req"], rng, r.get("town", ""))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="İlçe kayıtlarından telefon defteri")
    ap.add_argument("ilce", nargs="+")
    ap.add_argument("--out", default=str(DEFTER))
    ap.add_argument("--limit", type=int, default=30000)
    a = ap.parse_args()
    print(json.dumps(build_defter([Path(x) for x in a.ilce], Path(a.out), a.limit), ensure_ascii=False))
