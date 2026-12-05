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

from .kurgu_asistan import _row
from .kurgu_ilce import _sfx, _town
from .kurgu_yasam import QTY, _hm, _last, _m, tl

RAIN = {"yağmurlu", "sağanak", "karlı"}


def _weather(d: dict, town: str, day: int) -> dict | None:
    h = _last(d, "hava", day, lambda e: e["day"] == day)
    return next((t for t in (h or {}).get("towns", []) if t["town"] == town), None)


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
    ctx = (f"{line}–{center} hattı: ilk {deps[0]}, son {deps[-1]}, yol {mins} dk. Bugün {home}: {w['sky']}, "
           f"{w['min']}/{w['max']} °C. {center} pazarı: {item} {price} TL/{unit}.")
    go = home == line  # kişi hattın kasabasında yaşıyor: merkeze gidiyor
    want = rng.choice([d_ for d_ in deps if 8 * 60 <= _m(d_) <= 17 * 60] or deps)
    turns = []
    if go:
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
    if rng.random() < 0.5:
        other = rng.choice([x for x in ("peynir", "zeytinyağı", "çay", "balık", "süt", "pirinç") if x != item])
        turns.append((rng.choice([f"Peki {other} kaç lira?", f"Bir de {other} alsam, o ne kadar?"]),
                       f"Elimdeki listede bugün yalnız {item} fiyatı var; {other} fiyatını bilmiyorum, uydurmayayım. "
                       "Pazarda tezgâhta sorman en doğrusu."))
    if rng.random() < 0.4:
        turns.append((rng.choice(["Yarın hava nasıl olacak peki?", "Bunu yarın için de söyler misin?"]),
                      "Elimde yalnız bugünün bilgisi var; yarının havasını bilmiyorum. İstersen yarın sabah yeniden bakalım."))
    return _row(ctx, turns, "gun-" + ("gidis" if go else "merkez"))


def gun_rows(d: dict, rng: random.Random, p: float = 0.12) -> list[dict]:
    out = []
    for r in d.get("yasam") or []:
        if rng.random() < p:
            out.append(gun_row(d, r, rng))
    return [x for x in out if x]
