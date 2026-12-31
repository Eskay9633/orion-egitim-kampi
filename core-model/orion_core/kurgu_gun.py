"""Bağlı, çok işli konuşmalar (2026-12-05; sahibin isteği: "hepsini yap").

Aynı kasabalı aynı gün birkaç işi peş peşe sorar ve önceki sözlere gönderme yapar: "peki son sefer?", "oradan iki
kilo alsam?", "o saatte hava nasıl olur?", "bunu yarın için de söyler misin?". Bilgi satırında günün üç bilgisi durur
(hat, hava, merkez pazarı); her cevap yalnız Bilgi'den ve önceki turlardan çıkar. Gönderilen şey Bilgi'de yoksa
(yarının havası, başka ürün) uydurulmaz.

Kaynak: ilçe kaydının `yasam` kayıtları (kişi, kasaba, gün) + aynı kaydın `log`'u (hava, pazar). Simülasyonda ek
kayıt yok. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_asistan import _row
from .kurgu_ilce import _sfx, _town
from .kurgu_yasam import QTY, _hm, _last, _m, tl

RAIN = {"yağmurlu", "sağanak", "karlı"}


def _weather(d: dict, town: str, day: int) -> dict | None:
    h = _last(d, "hava", day, lambda e: e["day"] == day)
    return next((t for t in (h or {}).get("towns", []) if t["town"] == town), None)


def _sefer(t: dict) -> str:
    """Hattın saat kuralı Bilgi'de açık: düzenli aralıksa aralık, değilse kalkışların kendisi"""
    deps = t["departures"]
    h = t.get("headway")
    if h and all(_m(b) - _m(a) == h for a, b in zip(deps, deps[1:])):
        return f"ilk {deps[0]}, son {deps[-1]}, {h} dakikada bir"
    return f"ilk {deps[0]}, son {deps[-1]} (kalkışlar: {', '.join(deps)})"


def _yetis(deps: list[str], mins: int, need: int, yer: str) -> str:
    """K01/D: bir saate yetişmek için en geç binilecek sefer; hesabı açık yazar"""
    ok = [d_ for d_ in deps if _m(d_) + mins <= need]
    if not ok:
        return (f"İlk otobüs {_sfx(deps[0], 'loc')} kalkıp {_sfx(_hm(_m(deps[0]) + mins), 'loc')} varıyor; "
                f"{ek(_hm(need), '(y)A')} otobüsle yetişemezsin.")
    d_ = ok[-1]
    arr = _m(d_) + mins
    pay = need - arr
    return (f"En geç {ek(d_, 'DA')}ki otobüse bin: {d_} + {mins} dakika = {_hm(arr)}, {yer} "
            + (f"{pay} dakika erken olursun." if pay else "tam vaktinde olursun."))


def _donus(deps: list[str], bas: int, en_az: int, en_cok: int) -> str:
    """E03: işin süresi belirsiz; belirsizlik kararı değiştiriyorsa söyler, değiştirmiyorsa sormaz"""
    son = _m(deps[-1])
    e1, e2 = bas + en_az, bas + en_cok
    if e2 <= son:
        return (f"Yetişirsin: işin en geç {_sfx(_hm(e2), 'loc')} biter, son dönüş otobüsü {_sfx(deps[-1], 'loc')}. "
                "Süresinin tam ne olacağı bu kararı değiştirmiyor.")
    if e1 > son:
        return (f"Yetişemezsin: işin en erken {_sfx(_hm(e1), 'loc')} biter, son dönüş otobüsü {deps[-1]}. "
                "Dönüş için başka yol ayarlaman gerekir.")
    return (f"Kesin söyleyemem: {_sfx(_hm(e1), 'loc')} biterse son otobüse ({deps[-1]}) yetişirsin, "
            f"{_sfx(_hm(e2), 'loc')} biterse kaçmış olur. İşin ne kadar süreceği belli olunca söyle.")


def gun_row(d: dict, r: dict, rng: random.Random) -> dict | None:
    day, home = r["day"], r["town"]
    center = next(x["name"] for x in d["towns"] if x["center"])
    line = home if home != center else rng.choice([t["name"] for t in d["towns"] if not t["center"]])
    t = _town(d, line)
    w = _weather(d, home, day)
    p = _last(d, "pazar", day)
    if not t.get("departures") or not w or not p:
        return None
    deps, mins = t["departures"], t["minutes"]
    price, item, unit = p["prices"][0]["price"], p["item"], p["unit"]
    sefer = _sefer(t)
    ctx = (f"{line}–{center} hattı: {sefer}, yol {mins} dk; dönüş seferleri aynı saatlerde. Bugün {home}: {w['sky']}, "
           f"{w['min']}/{w['max']} °C. {center} pazarı: {item} {price} TL/{unit}.")
    if len(ctx) > 330:
        ctx = (f"{line}–{center} hattı: ilk {deps[0]}, son {deps[-1]}, yol {mins} dk. Bugün {home}: {w['sky']}, "
               f"{w['min']}/{w['max']} °C. {center} pazarı: {item} {price} TL/{unit}.")
        sefer = ""
    go = home == line  # kişi hattın kasabasında yaşıyor: merkeze gidiyor
    want = rng.choice([d_ for d_ in deps if 8 * 60 <= _m(d_) <= 17 * 60] or deps)
    turns = []
    # 2026-12-31 (K01, 5B.1): sabit saat cevabı ilçeler arası tekrar edip aynı cevap tavanına takılıyordu. Çoğu
    # konuşma artık kişinin kendi saatine yetişme hesabıyla açılır (en geç sefer, pay); düz saat sorusu azaldı.
    acilis = rng.random()
    if sefer and acilis < 0.65:
        need = rng.randrange(_m(deps[0]) + 15, min(_m(deps[-1]) + mins, 18 * 60), 5)
        yer = "merkezde" if go else ek(line, "DA")
        turns.append((rng.choice([f"{yer.capitalize() if go else yer} {_sfx(_hm(need), 'loc')} işim var, en geç hangi otobüse binmeliyim?",
                                  f"Saat {_sfx(_hm(need), 'loc')} {yer} olmam lazım; kaçtaki otobüse bineyim?"]),
                      _yetis(deps, mins, need, yer)))
        if rng.random() < 0.6:
            bas = rng.randrange(max(need, 16 * 60), 21 * 60 + 1, 10)
            a_, b_ = sorted(rng.sample(range(1, 7), 2))
            en_az, en_cok = a_ * 30, b_ * 30
            turns.append((f"Akşam {_sfx(_hm(bas), 'loc')} bir toplantım var, {en_az} ile {en_cok} dakika arası sürer. "
                           "Dönüşte otobüs bulur muyum?", _donus(deps, bas, en_az, en_cok)))
    elif go:
        turns.append((rng.choice(["Merkeze bugün otobüs kaçta var?", "Merkeze gitmem lazım, otobüs saatleri ne?"]),
                      f"İlk otobüs {_sfx(deps[0], 'loc')}, son otobüs {_sfx(deps[-1], 'loc')}; yol {mins} dakika sürüyor."))
        turns.append((rng.choice([f"Peki {_sfx(want, 'loc')} binersem kaçta varırım?", f"{_sfx(want, 'loc')} kalkana binersem ne zaman orada olurum?"]),
                      f"{_sfx(want, 'loc')} binersen yolculuk {mins} dakika sürer; böylece {_sfx(_hm(_m(want) + mins), 'loc')} merkezde olursun."))
    else:
        turns.append((rng.choice([f"{line} otobüsünün son seferi kaçta?", f"{line} tarafına en geç kaçta otobüs var?"]),
                      f"{line} hattının son seferi {_sfx(deps[-1], 'loc')}; yol {mins} dakika."))
    rainy = w["sky"] in RAIN
    turns.append((rng.choice(["O saatte hava nasıl olur, şemsiye alayım mı?", "Peki hava? Şemsiye gerekir mi?"]),
                  (f"Bugün hava {w['sky']}, en yüksek {w['max']} derece; şemsiyeni al." if rainy else
                   f"Bugün hava {w['sky']}, {w['min']} ile {w['max']} derece arası; şemsiyeye gerek yok"
                   + (", ama kalın giyin." if w["max"] <= 8 else "."))))
    n = rng.choice([1, 2, 3]) if unit != "adet" else rng.choice([4, 6, 10])
    turns.append((rng.choice([f"Oradaki pazardan {n} {QTY.get(unit, unit)} {item} alsam kaç tutar?",
                              f"Merkezdeyken {n} {QTY.get(unit, unit)} {item} alayım diyorum, ne kadar eder?"]),
                  f"{center} pazarında {item} {unit} başına {price} TL; {n} çarpı {price}, toplam {tl(n * price)} TL eder."))
    # Listede olmayanı uydurmama turları (sabit cevaplı): aynı cevap tavanı yüzünden seyrek (önce %50 ve %40)
    if rng.random() < 0.15:
        other = rng.choice([x for x in ("peynir", "zeytinyağı", "çay", "balık", "süt", "pirinç") if x != item])
        turns.append((rng.choice([f"Peki {other} kaç lira?", f"Bir de {other} alsam, o ne kadar?"]),
                       f"Elimdeki listede bugün yalnız {item} fiyatı var; {other} fiyatını bilmiyorum, uydurmayayım. "
                       "Pazarda tezgâhta sorman en doğrusu."))
    if rng.random() < 0.1:
        turns.append((rng.choice(["Yarın hava nasıl olacak peki?", "Bunu yarın için de söyler misin?"]),
                      "Elimde yalnız bugünün bilgisi var; yarının havasını bilmiyorum. İstersen yarın sabah yeniden bakalım."))
    return _row(ctx, turns, "gun-" + ("gidis" if go else "merkez"))


def gun_rows(d: dict, rng: random.Random, p: float = 0.12) -> list[dict]:
    out = []
    for r in d.get("yasam") or []:
        if rng.random() < p:
            out.append(gun_row(d, r, rng))
    return [x for x in out if x]
