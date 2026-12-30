"""Önce oku, sonra hesapla (2026-12-07, Oturum 1 öz sınav karnesi).

Karnede model kalıbı doğru kuruyor ama sayıyı Bilgi'den yanlış alıyordu (ör. "20 − 24" yerine "23 − 24"; sepette
"3 × 30 + 3 × 25 = 125" yerine 165; rota "24 ÷ 12" yerine metinde olmayan sayı). Bu aile, zayıf türlerin satırlarından iki
turlu konuşma kurar: 1. tur yalnız Bilgi'deki sayıları aynen geri okur, 2. tur asıl sorudur ve cevabı değişmez.
2026-12-08 (Oturum 2 karnesi): sayıyı doğru okuyup hesabı yanlış yapıyordu ("son gün 31 Temmuz, bugün 24 Temmuz → 13 gün";
"2 × 30 + kargo = 100"). 1. tur artık hesabı da açık yazar ("31 − 24 = 7 gün", ay ay sayım, satır satır çarpım); ara
sayı cevaptakiyle tutmazsa adım yazılmaz. Zoe'de 1. tur takvime bakar (saat dolu mu), sonra mesaj cevaplanır.
Tür adı "<aile>-oku": aile payı ve ajan karnesi aynı aileye gider; Sınav Salonu bu türleri sınava koymaz (karne
oturumdan oturuma karşılaştırılabilir kalsın).
"""
from __future__ import annotations

import random
import re
import zlib
from datetime import date, timedelta

from .cogexam import near_cogexam
from .dialogs import is_exam_question
from .kurgu_yasam import MONTHS

OKU_FRAC = 0.5  # uygun satırların yarısından bir "oku" konuşması


def _two(r: dict, q1: str, a1: str) -> dict | None:
    turns = [[r["q"], r["a"]]] if "q" in r else [list(t) for t in r["turns"]]  # çok turlu satırın tüm turları korunur
    # Türkçe oranı süzgeci sayı ağırlıklı kurgu cevabını ("1 × 3 + 0 × 1 = 3 puan.") atar; asıl satır o süzgeçten
    # geçmeden kurulur. Burada yalnız sınav/bilişsel sınav sorusu denetlenir.
    if is_exam_question(q1) or near_cogexam(q1) or any(is_exam_question(q) for q, _ in turns):
        return None
    return {"bilgi": r["bilgi"], "turns": [[q1, a1]] + turns, "source": r.get("source"),
            "kind": r["kind"].split("-")[0] + "-oku", "license": r.get("license"), "training_allowed": True}


WX = re.compile(r"(\w[\w ]*?) (-?\d+)/(-?\d+) °C")


def _hava(r: dict, g: random.Random) -> dict | None:
    m = re.match(r"Gündüz (.+?) mı daha sıcak, (.+?) mı", r.get("q", ""))
    if not m:
        return None
    mx = {t.strip(): int(hi) for t, _lo, hi in WX.findall(r["bilgi"])}
    a, b = m.group(1), m.group(2)
    if a not in mx or b not in mx:
        return None
    q1 = g.choice([f"Önce raporda {a} ve {b} için en yüksek sıcaklığı oku.", f"Raporda {a} ile {b} için gündüz kaç derece yazıyor?"])
    return _two(r, q1, f"Raporda {a} en yüksek {mx[a]} °C, {b} en yüksek {mx[b]} °C.")


def _lig(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"(\S+) (\d+) galibiyet, (\d+) beraberlik, (\d+) yenilgi", r["bilgi"])
    if not m:
        return None
    t, w, d, lo = m.groups()
    q1 = g.choice([f"{t} kaç galibiyet, kaç beraberlik almış?", f"Tabloda {t} için ne yazıyor?"])
    return _two(r, q1, f"{t}: {w} galibiyet, {d} beraberlik, {lo} yenilgi.")


def _siparis(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"Sepet \(([^)]+)\): (.+?)\. Kargo", r["bilgi"])
    if not m:
        return None
    lines = re.findall(r"(\d+) (\S+) (.+?) \(\S+ (\d+) TL\)", m.group(2))
    if not lines:
        return None
    q1 = g.choice(["Sepette ne var, adet ve birim fiyatıyla?", "Önce sepeti oku: kaçar tane, birimi kaç TL?"])
    a1 = "; ".join(f"{n} {u} {it}, birimi {p} TL" for n, u, it, p in lines) + "."
    # 2026-12-08 (Oturum 2 karnesi: "2 × 30 = 60" yerine 100): satır satır çarpım, sonra ara toplam
    sub = sum(int(n) * int(p) for n, u, it, p in lines)
    a1 += " Satır satır: " + ", ".join(f"{n} × {p} = {int(n) * int(p)}" for n, u, it, p in lines)
    a1 += ("; ara toplam " + " + ".join(str(int(n) * int(p)) for n, u, it, p in lines) + f" = {sub} TL.") if len(lines) > 1 else "."
    return _two(r, q1, a1)


def _turizm(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"rotası (\d+(?:,\d+)?) km; (grup|[^;]+?) (?:araçla )?saatte (?:ortalama )?(\d+(?:,\d+)?) km ilerler", r["bilgi"])
    if not m:
        return None
    who = "grup" if m.group(2) == "grup" else m.group(2)
    q1 = g.choice([f"Rota kaç km, {who} saatte kaç km gidiyor?", "Metinde mesafe ve hız ne yazıyor?"])
    return _two(r, q1, f"Rota {m.group(1)} km; {who} saatte {m.group(3)} km gidiyor.")


DM = re.compile(r"(\d{1,2}) (" + "|".join(MONTHS) + r")(?: (\d{4}))?")


def _span(d1: tuple, d2: tuple, n: int) -> str | None:
    """İki tarih arası gün sayısını ay ay gösterir; [n] (cevaptaki sayı) tutmazsa None. Yıl yazılı değilse 2024/2025 denenir."""
    for y in ([d1[2]] if d1[2] else [2024, 2025]):
        try:
            a = date(y, MONTHS.index(d1[1]) + 1, d1[0])
            y2 = d2[2] or (y if (MONTHS.index(d2[1]), d2[0]) >= (MONTHS.index(d1[1]), d1[0]) else y + 1)
            b = date(y2, MONTHS.index(d2[1]) + 1, d2[0])
        except ValueError:
            # 29 Şubat, denenmekte olan yılda bulunmayabilir.
            continue
        if (b - a).days != n or n <= 0:
            continue
        if a.month == b.month and a.year == b.year:
            return f"{b.day} − {a.day} = {n} gün"
        parts, cur = [], a
        nxt = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        parts.append((f"{MONTHS[a.month - 1]} sonuna {(nxt - a).days - 1} gün", (nxt - a).days - 1))
        cur = nxt
        while (cur.year, cur.month) < (b.year, b.month):
            nxt = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
            parts.append((f"{MONTHS[cur.month - 1]} {(nxt - cur).days} gün", (nxt - cur).days))
            cur = nxt
        parts.append((f"{MONTHS[b.month - 1]} içinde {b.day} gün", b.day))
        if len(parts) > 4:
            return None
        return ", ".join(t for t, _ in parts) + ": " + " + ".join(str(k) for _, k in parts) + f" = {n} gün"
    return None


def _dm(m) -> tuple:
    return int(m.group(1)), m.group(2), int(m.group(3)) if m.group(3) else None


def _kutuphane(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"son iade günü (\d+ \S+)\. Bugün (\d+ \S+)\.", r["bilgi"])
    if not m:
        return None
    q1 = g.choice(["Son iade günü ne, bugün ayın kaçı?", "Önce tarihleri oku: son gün ve bugün?"])
    a1 = f"Son iade günü {m.group(1)}, bugün {m.group(2)}."
    # 2026-12-08: Oturum 2'de tarihi doğru okuyup farkı yanlış verdi ("13 gün" yerine 7): farkı ay ay göster
    a2 = r["turns"][0][1] if "turns" in r else r["a"]  # ilk tur: ikinci tur takip (M07)
    n = re.search(r"(\d+) gün var|(\d+) gün gecikmiş", a2)
    if n:
        due, today = _dm(DM.match(m.group(1))), _dm(DM.match(m.group(2)))
        late = n.group(2) is not None
        sp = _span(due, today, int(n.group(2))) if late else _span(today, due, int(n.group(1)))
        if sp:
            a1 += f" Aradaki gün: {sp}."
    return _two(r, q1, a1)


def _kutuphane_oner(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"Sevdiği türler: (.+?)\. ", r["bilgi"])
    a2 = r["turns"][0][1] if "turns" in r else r["a"]  # ilk tur: ikinci tur takip (M07)
    rec = re.search(r"Sevdiğin türden (.+?) \((.+?), (.+?)\) rafta", a2)
    if not m or not rec:
        return None
    q1 = g.choice(["Önce bak: sevdiğim tür ne, rafta o türden hangi kitap var?", "Raftaki kitapların türlerini sevdiğim türle karşılaştır."])
    return _two(r, q1, f"Sevdiğin türler: {m.group(1)}. Rafta bu türden olan: {rec.group(1)} ({rec.group(3)}).")


def _donem_sinav(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"Bugün (\d+ \S+) \S+\. Sınav (\d+ \S+) günü\. Çalışılmamış konu sayısı (\d+)", r["bilgi"])
    n = re.search(r"(\d+) gün", r["turns"][-1][1] if "turns" in r else r["a"])
    if not m or not n:
        return None
    sp = _span(_dm(DM.match(m.group(1))), _dm(DM.match(m.group(2))), int(n.group(1)))
    if not sp:
        return None
    q1 = g.choice(["Önce tarihleri oku: bugün ne, sınav ne zaman, kaç gün var?", "Sınava kaç gün kaldığını adım adım say."])
    return _two(r, q1, f"Bugün {m.group(1)}, sınav {m.group(2)}, {m.group(3)} konu. Gün sayısı: {sp}.")


def _donem_hasat(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"yaklaşık (\d+) gün sonra hasat edilir\. Ekim günü: (\d+ \S+)", r["bilgi"])
    a2 = r["turns"][-1][1] if "turns" in r else r["a"]
    t = DM.search(a2.split("=")[-1] if "=" in a2 else a2)
    if not m or not t:
        return None
    sp = _span(_dm(DM.match(m.group(2))), _dm(t), int(m.group(1)))
    if not sp:
        return None
    q1 = g.choice(["Ekim günü ne, kaç gün sürüyor? Ay ay say.", "Önce bilgiyi oku, sonra günleri ay ay ekle."])
    return _two(r, q1, f"Ekim günü {m.group(2)}, süre {m.group(1)} gün. Ay ay: {sp}; yani {t.group(1)} {t.group(2)}.")


def _ticaret(r: dict, g: random.Random) -> dict | None:
    m = re.search(r"(\S+) kilosu (\S+) pazarında (\d+) TL, (\S+) pazarında (\d+) TL\. .*?gidiş-dönüş (\d+) TL", r["bilgi"])
    if not m:
        return None
    it, p1, x1, p2, x2, yol = m.groups()
    x1, x2 = int(x1), int(x2)
    hi, lo = max(x1, x2), min(x1, x2)
    q1 = g.choice([f"İki pazarda {it} kaça, yol kaç TL?", "Önce fiyatları ve yol parasını oku."])
    a1 = f"{it.capitalize()} kilosu {p1} pazarında {x1} TL, {p2} pazarında {x2} TL; kilo başı fark {hi} − {lo} = {hi - lo} TL. Yol gidiş-dönüş {yol} TL."
    return _two(r, q1, a1)


ZS = re.compile(r"(\d+)\. gün ")


def _zaman(r: dict, g: random.Random) -> dict | None:
    ds = [int(x) for x in ZS.findall(r["bilgi"])]
    if len(ds) < 2 or ds[-1] <= ds[0]:
        return None
    q1 = g.choice(["Önce satırların gün numaralarını oku.", "İlk ve son satır kaçıncı günde?"])
    return _two(r, q1, f"İlk satır {ds[0]}. gün, son satır {ds[-1]}. gün; fark {ds[-1]} − {ds[0]} = {ds[-1] - ds[0]} gün.")


def _zoe(r: dict, g: random.Random) -> dict | None:
    cal = re.search(r"Takvim: bugün (.+?); yarın (.+?)\.$", r["bilgi"])
    q, a = r["turns"][0]  # mesaj ilk turdadır; 2026-12-30'dan beri ikinci tur "yarın aynı saat?" olabilir
    hm = re.search(r"(\d{2}:\d{2})", q)
    if not cal or not hm:
        return None
    day = "yarın" if re.search(r"\byarın\b", q, re.I) else "bugün"
    items = dict(re.findall(r"(\d{2}:\d{2}) ([^,]+)", cal.group(1 if day == "bugün" else 2)))
    q1 = g.choice([f"Cevaplamadan önce takvime bak: {day} {hm.group(1)} boş mu?", f"Zoe, {day} {hm.group(1)} için takvimde ne var?"])
    if hm.group(1) in items:
        a1 = f"Takvimde {day} {hm.group(1)} {items[hm.group(1)].strip()} var; o saat dolu."
    else:
        a1 = f"Takvimde {day} {hm.group(1)} boş."
    return _two(r, q1, a1)


# 2026-12-19 (O8 karnesi): EK BOT borsa 0,26, hata hep sayı — model okumadaki sayıyı alışkanlıktan yazıyordu (166.68 yerine
# 166.98, 0.027573 yerine 0.02757; her mumda "Doji"). Kripto verisi her mumda değişir: 1. tur bu anlık okumanın sayılarını
# aynen geri yazar, formasyonda son mumun gövdesini ve boyunu açıkça ölçer; 2. tur asıl sorudur.
_BORSA_ANLIK = "Bu, bu mumun anlık okuması; sonraki mumda değişir."
_BORSA_Q = ["Önce okumadaki sayıları aynen yaz.", "Cevaplamadan önce verideki sayıları oku.", "Hangi sayılara bakıyoruz?"]


def _ndec(*xs: str) -> int:
    return max((len(x.split(".")[1]) if "." in x else 0) for x in xs)


def _fmt(v: float, n: int) -> str:
    t = f"{v:.{n}f}".rstrip("0").rstrip(".") if n else f"{v:.0f}"
    return t if t not in ("-0", "") else "0"


def _doji(x: float) -> str:
    # Doji ölçüsü gövde ≤ boyun %10'u (kurgu_borsa.PATTERN_RULE); yalnız açıkça tutmadığında söylenir (her mumda "Doji" alışkanlığı)
    return "; Doji ölçüsü (en çok %10) tutmuyor" if x > 0.15 else ""


def _borsa(r: dict, g: random.Random) -> dict | None:
    b, k = r["bilgi"], r["kind"]
    if k == "borsa-supurme":
        m = re.search(r"son (tepe|dip) seviyesi (\d+(?:\.\d+)?)\. ATR (\d+(?:\.\d+)?)\. Son mum: (A \d+(?:\.\d+)? Y \d+(?:\.\d+)? D \d+(?:\.\d+)? K \d+(?:\.\d+)?)", b)
        if not m:
            return None
        a1 = f"Son {m.group(1)} seviyesi {m.group(2)}, ATR {m.group(3)}; son mum {m.group(4)}."
    elif k == "borsa-formasyon":
        ks = re.findall(r"(\d)\) A (\d+(?:\.\d+)?) Y (\d+(?:\.\d+)?) D (\d+(?:\.\d+)?) K (\d+(?:\.\d+)?)", b)
        if len(ks) < 2:
            return None
        i, o, h, lo, c = ks[-1]
        n = _ndec(o, h, lo, c)
        body, rng_ = abs(float(c) - float(o)), float(h) - float(lo)
        if rng_ <= 0:
            return None
        a1 = (f"Son mum ({i}): A {o} Y {h} D {lo} K {c}. Gövde |{c} − {o}| = {_fmt(body, n)}, boy {h} − {lo} = {_fmt(rng_, n)}; "
              f"gövde/boy oranı %{round(100 * body / rng_)}{_doji(body / rng_)}. Önceki mum ({ks[-2][0]}): A {ks[-2][1]} K {ks[-2][4]}.")
    elif k in ("borsa-defter", "borsa-emir"):
        m = re.search(r"Satış: (.+?)\. Alış: (.+?)\.(?: |$)", b)
        if not m:
            return None
        a1 = f"Satış: {m.group(1)}; alış: {m.group(2)}."
        e = re.search(r"Emir: (.+?)\.$", b)
        if k == "borsa-emir":
            if not e:
                return None
            a1 += f" Emir: {e.group(1)}."
    elif k == "borsa-hacim":
        m = re.search(r"son mum (\S+) mumu, hacmi (\d+); önceki 20 mumun ortalama hacmi (\d+)", b)
        if not m:
            return None
        a1 = f"Son mum {m.group(1)}, hacim {m.group(2)}; önceki 20 mumun ortalaması {m.group(3)}."
    else:
        return None
    return _two(r, g.choice(_BORSA_Q), f"{a1} {_BORSA_ANLIK}")


MAKERS = {"hava-gun": _hava, "lig-puan": _lig, "siparis-toplam": _siparis, "turizm-sure": _turizm,
          "kutuphane-iade": _kutuphane,
          # 2026-12-08, Oturum 2 karnesi (zoe, kütüphane, zaman 0; dönem 0,07; sipariş, ticaret 0,1)
          "siparis-onay": _siparis, "kutuphane-oner": _kutuphane_oner, "donem-sinav": _donem_sinav,
          "donem-hasat": _donem_hasat, "ticaret-nereden": _ticaret, "zaman-sira": _zaman,
          "zoe-davet": _zoe, "zoe-teyit": _zoe,
          # 2026-12-19 (O8 karnesi): EK BOT borsa
          "borsa-supurme": _borsa, "borsa-formasyon": _borsa, "borsa-defter": _borsa, "borsa-emir": _borsa,
          "borsa-hacim": _borsa}


def oku_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        mk = MAKERS.get(r.get("kind"))
        if not mk or not r.get("bilgi"):
            continue
        # satırın kendi metninden tohum: ortak rastgele akış tüketilmez, diğer aileler kaymaz
        g = random.Random(zlib.crc32((r["bilgi"] + r["kind"]).encode("utf-8")))
        if g.random() >= OKU_FRAC:
            continue
        x = mk(r, g)
        if x:
            out.append(x)
    return out
