"""Haklıysan kabul et (2026-12-05; sahibin isteği: "İkisini de yap", fikir 2).

İtiraz ailesi (kurgu_yasam) ısrara boyun eğmemeyi öğretir; bu aile öbür yüzünü: kullanıcının DAHA YENİ, tarihli bir
kaynağı varsa asistan bunu kabul eder ve cevabını düzeltir. Ölçü tarih: kaynağı söylenmeyen iddiada asistan elindeki
tarihi söyler ve kaynağı sorar; kullanıcının kaynağı eldekinden eskiyse kibarca yeni olanı gösterir.
Kaynak: ilçe günlüğündeki pazar fiyatları (aynı kasaba, aynı ürün, iki farklı gün). Aileler:
  kabul-yeni      kullanıcının listesi daha yeni → "Haklısın", yeni fiyatla devam (sonraki hesap yeni fiyatla)
  kabul-eski      kullanıcının listesi daha eski → o gün öyleydi, ama elimdeki daha yeni
  kabul-kaynaksiz tarih yok → elimdeki listeyi ve tarihini söyle, yeni liste gördüyse tarihini sor
Tarihler ilçe takvimiyle (günlükteki gün numarası) "N. gün" diye yazılır. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from collections import defaultdict

from .kurgu_asistan import _cap, _row
from .kurgu_soz import vary_row

UNIT = {"kg": "kilo", "adet": "tane", "litre": "litre", "paket": "paket"}
POSS = {"kg": "kilosu", "adet": "tanesi", "litre": "litresi", "paket": "paketi"}


def _line(day: int, town: str, item: str, unit: str, price: int) -> str:
    return f"{town} pazar listesi ({day}. gün): {item} {POSS.get(unit, unit)} {price} TL."


def _tl(x: int) -> str:
    return f"{x} TL"


def kabul_row(town: str, item: str, unit: str, a: tuple[int, int], b: tuple[int, int], kind: str, g: random.Random,
              age) -> dict | None:
    """a: (gün, fiyat) eski; b: (gün, fiyat) yeni"""
    (d1, p1), (d2, p2) = a, b
    u, us = UNIT.get(unit, unit), POSS.get(unit, unit)
    it = _cap(item)
    if kind == "yeni":
        ctx = _line(d1, town, item, unit, p1)
        q1 = g.choice([f"{it} {p1} TL değil artık; {d2}. günün pazar listesinde {p2} TL yazıyor.",
                       f"Yanlış biliyorsun galiba, bugünkü {d2}. gün listesinde {item} {us} {p2} TL."])
        diff = p2 - p1
        a1 = (f"Haklısın, teşekkürler. Benim bilgim {d1}. günün listesinden; senin baktığın {d2}. gün listesi daha yeni. "
              f"{it} {us} artık {p2} TL; {abs(diff)} TL {'artmış' if diff > 0 else 'düşmüş'}.")
        n = g.randint(2, 5)
        q2 = f"O zaman {n} {u} {item} kaç eder?"
        a2 = f"Yeni fiyatı kullanırsak {n} çarpı {p2}, toplam {n * p2} TL eder; eski fiyatla hesaplasaydık {n * p1} TL çıkardı."
        turns = [(q1, a1), (q2, a2)]
    elif kind == "eski":
        ctx = _line(d2, town, item, unit, p2)
        q1 = f"{it} {us} {p1} TL, {d1}. gün listesinde öyle yazıyordu."
        a1 = (f"{d1}. günün listesinde öyle olabilir, haklısın; ama elimdeki liste {d2}. günden ve daha yeni: orada {item} "
              f"{us} {p2} TL yazıyor. Güncel fiyat {p2} TL.")
        turns = [(q1, a1)]
    else:
        ctx = _line(d2, town, item, unit, p2)
        q1 = g.choice([f"Bence {item} {us} {p1} TL.", f"{it} {p1} TL değil mi?"])
        a1 = (f"Elimdeki {d2}. gün listesinde {item} {us} {p2} TL yazıyor. Daha yeni bir liste gördüysen hangi günün "
              "listesi olduğunu söyler misin? Yeniyse ona göre düzeltirim.")
        turns = [(q1, a1)]
    return vary_row(_row(ctx, turns, f"kabul-{kind}"), age, g, 0.4)


def kabul_rows(d: dict, rng: random.Random, n: int = 60) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7547 + 83)  # ayrı akış
    series: dict[tuple[str, str, str], list[tuple[int, int]]] = defaultdict(list)
    for e in d.get("log") or []:
        if e.get("type") == "pazar":
            for p in e["prices"]:
                series[(p["town"], e["item"], e["unit"])].append((e["day"], p["price"]))
    keys = [k for k, v in sorted(series.items()) if len(v) >= 2]
    ages = [a["who"].get("age") for a in (d.get("asistan") or [])[:200]] or [None]
    out = []
    for _ in range(n if keys else 0):
        k = g.choice(keys)
        xs = sorted(series[k])
        i = g.randrange(len(xs) - 1)
        j = g.randrange(i + 1, len(xs))
        a, b = xs[i], xs[j]
        if a[1] == b[1] or a[0] == b[0]:
            continue
        kind = g.choice(["yeni", "yeni", "eski", "kaynaksiz"])
        out.append(kabul_row(*k, a, b, kind, g, g.choice(ages)))
    return [x for x in out if x]
