"""Kasaba 2.5 — Oyun Atölyesi (2026-12-05; sahibin isteği: "oyun gelişme bölümü").

Kasabalı bir masa oyunu tasarlar, asistan tasarım ortağıdır. Simülasyon (atolye.ts) projeyi (birimler, sürüm, değişiklik
günlüğü) günler boyu taşır; burada her iş hesapla kurulur ve cevap hesabın kendisidir:
  - zar: olasılık, kesirle tam (36 sonuç sayılır)
  - denge: düello kaç vuruşta biter; maliyet başına güç (saldırı × can / maliyet²) en yüksek birim baskındır
  - labirent: ızgarada en kısa yol (genişlik öncelikli arama); yol yoksa "çıkış yok"
  - deneme: az deneme oyunuyla "dengesiz" denmez (Wilson %95 aralığı yarıyı içeriyorsa)
  - puan: puan çizelgesiyle oyun sonu
  - surum: oyunun değişiklik geçmişi
Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import math
import random
from collections import deque
from fractions import Fraction

from .ek import ek_yaz
from .kurgu_asistan import _row
from .kurgu_soz import vary_row


def pct(x: float) -> str:
    s = f"{x * 100:.1f}"
    return "%" + (s[:-2] if s.endswith(".0") else s.replace(".", ","))


def frac(f: Fraction) -> str:
    return f"{f.numerator}/{f.denominator}"


# ------------------------------------------------------------------ zar

def zar(g: random.Random, game: str) -> tuple[str, str]:
    k = g.choice(["toplam", "alti", "enaz"])
    if k == "toplam":
        s = g.randint(2, 12)
        ways = [(a, b) for a in range(1, 7) for b in range(1, 7) if a + b == s]
        f = Fraction(len(ways), 36)
        q = f"{game} oyununda iki zar atılıyor. Toplamın tam {s} gelme olasılığı nedir?"
        lst = ", ".join(f"{a}+{b}" for a, b in ways)
        a = (f"İki zarın 36 eşit olasılıklı sonucu var. Toplamı {s} yapanlar: {lst}; yani {len(ways)} tane. Olasılık "
             f"{len(ways)}/36" + (f" = {frac(f)}" if f.denominator != 36 else "") + f", yaklaşık {pct(float(f))}.")
        return q, a
    if k == "alti":
        n = g.randint(2, 4)
        f = 1 - Fraction(5, 6) ** n
        q = f"{n} zar birden atılınca en az birinin 6 gelme olasılığı kaç?"
        a = (f"Tersinden hesaplamak kolay: hiçbirinin 6 gelmemesi (5/6) üssü {n} = {frac(Fraction(5, 6) ** n)}. "
             f"En az bir 6 gelmesi 1 eksi bu, yani {frac(f)}; yaklaşık {pct(float(f))}.")
        return q, a
    t = g.randint(2, 6)
    f = Fraction(7 - t, 6)
    q = f"Tek zar atınca en az {t} gelirse hamle geçerli sayılıyor. Hamlenin geçerli olma olasılığı ne?"
    a = (f"{t} ve üstü {7 - t} yüz var: {', '.join(str(x) for x in range(t, 7))}. Olasılık {7 - t}/6"
         + (f" = {frac(f)}" if f.denominator != 6 else "") + f", yaklaşık {pct(float(f))}.")
    return q, a


# ------------------------------------------------------------------ denge

def worth(u: dict) -> float:
    return u["atk"] * u["hp"] / (u["cost"] ** 2)


def duel(a: dict, b: dict) -> tuple[int, int, str]:
    ha, hb = math.ceil(b["hp"] / a["atk"]), math.ceil(a["hp"] / b["atk"])
    return ha, hb, a["name"] if ha < hb else b["name"] if hb < ha else ""


def denge(v: dict) -> tuple[str, list[tuple[str, str]]]:
    us = v["units"]
    ctx = "Birimler: " + "; ".join(f"{u['name']} saldırı {u['atk']}, can {u['hp']}, maliyet {u['cost']}" for u in us)
    turns = []
    a, b = (next(u for u in us if u["name"] == n) for n in (v["a"], v["b"]))
    if a["name"] != b["name"]:
        ha, hb, win = duel(a, b)
        q = f"{_c(a['name'])} ile {b['name']} düelloya girerse kim kazanır? İkisi aynı anda vuruyor."
        ans = (f"{_c(a['name'])}, {b['name']} birimini {b['hp']} bölü {a['atk']}, yukarı yuvarlayınca {ha} vuruşta düşürür. "
               f"{_c(b['name'])} ise {a['name']} birimini {a['hp']} bölü {b['atk']}, yani {hb} vuruşta düşürür. ")
        ans += (f"Daha az vuruşa ihtiyaç duyan {win} kazanır." if win else "İkisi de aynı turda düşer; düello berabere biter.")
        turns.append((q, ans))
    ranked = sorted(us, key=worth, reverse=True)
    best, second = ranked[0], ranked[1]
    vals = "; ".join(f"{u['name']} {u['atk']}×{u['hp']}/{u['cost']}² = {worth(u):.2f}".replace(".", ",") for u in ranked)
    q = "Hangi birim maliyetine göre fazla güçlü, ne önerirsin?"
    ratio = f"{worth(best) / worth(second):.1f}".replace(".", ",")
    ans = (f"Kaba bir ölçü: saldırı çarpı can, bölü maliyetin karesi. Değerler: {vals}. En yükseği {best['name']}; "
           f"ikinciyle arası {ratio} kat"
           f". Öneri: {best['name']} maliyetini {best['cost']} yerine {best['cost'] + 1} yap, sonra deneme oyunlarıyla bak.")
    turns.append((q, ans))

    # M07 (2026-12-30): yarısında ikinci tur önerinin sonucunu yeniden hesaplar (ortak rastgele akış tüketilmez)
    if random.Random(f"{ctx}|denge").random() < 0.5:
        yeni = dict(best, cost=best["cost"] + 1)
        r2 = sorted([yeni if u is best else u for u in us], key=worth, reverse=True)
        w = _v(yeni)
        q2 = f"{_c(best['name'])}{ek_yaz(best['name'], '(n)In')} maliyetini {yeni['cost']} yaparsam ne değişir?"
        if r2[0] is yeni:
            a2 = (f"{_c(best['name'])} için yeni değer {best['atk']}×{best['hp']}/{yeni['cost']}² = {w}; yine en yüksek, "
                  f"{r2[1]['name']} birimini ({_v(r2[1])}) geçiyor. " +
                  "Bir adım yetmiyor; deneme oyunuyla bakıp gerekirse maliyeti bir daha artır.")
        else:
            a2 = (f"{_c(best['name'])} için yeni değer {best['atk']}×{best['hp']}/{yeni['cost']}² = {w}; artık en yüksek "
                  f"{r2[0]['name']} ({_v(r2[0])}). Tek adım dengeyi değiştirdi; bu kez {r2[0]['name']} birimine "
                  "de bakmak gerekir.")
        turns.append((q2, a2))
    return ctx, turns


def _v(u: dict) -> str:
    return f"{worth(u):.2f}".replace(".", ",")


def _c(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]


# ------------------------------------------------------------------ labirent

def labirent(g: random.Random) -> tuple[str, str]:
    n = g.choice([4, 5])
    grid = [["." if g.random() > 0.3 else "#" for _ in range(n)] for _ in range(n)]
    grid[0][0], grid[n - 1][n - 1] = "G", "Ç"
    dist = {(0, 0): 0}
    dq = deque([(0, 0)])
    while dq:
        r, c = dq.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = r + dr, c + dc
            if 0 <= x < n and 0 <= y < n and grid[x][y] != "#" and (x, y) not in dist:
                dist[(x, y)] = dist[(r, c)] + 1
                dq.append((x, y))
    rows = " / ".join("".join(row) for row in grid)
    q = (f"Seviye taslağım {n}×{n}: {rows}. G giriş, Ç çıkış, # duvar; yalnız yukarı, aşağı, sağa, sola gidiliyor. "
         "En kısa yol kaç adım?")
    end = (n - 1, n - 1)
    if end in dist:
        a = (f"Girişten başlayıp her adımda bir kare ilerleyerek komşu kareleri tarayınca çıkışa en az {dist[end]} adımda "
             f"ulaşılıyor. Daha kısa bir yol yok; {2 * (n - 1)} adımdan az olamazdı zaten.")
    else:
        a = ("Bu seviyede çıkışa ulaşan bir yol yok: girişten ulaşılabilen bütün kareleri taradım, duvarlar çıkışı tamamen "
             "kapatıyor. Bir duvarı kaldırman gerekir, yoksa oyuncu takılır.")
    return q, a


# ------------------------------------------------------------------ deneme

def wilson(w: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def deneme(v: dict, kayitta: bool = False) -> tuple[str, str]:
    """kayitta: sayılar soruda değil Bilgi'deki deneme kaydında (2026-12-26 paket ölçümü: Bilgi süstü)"""
    n, w, side = v["n"], v["w"], v["side"]
    lo, hi = wilson(w, n)
    q = ("Deneme kaydına göre oyun dengesiz mi?" if kayitta else
         f"{n} deneme oyununda {side} taraf {w} kez kazandı. Oyun dengesiz mi?")
    a = (f"{side.capitalize()} tarafın kazanma oranı {w}/{n}, yani {pct(w / n)}. Ama deneme sayısı da önemli: %95 güvenle "
         f"gerçek oran {pct(lo)} ile {pct(hi)} arasında. ")
    if lo <= 0.5 <= hi:
        a += "Bu aralık yarıyı içeriyor; dengesiz demek için henüz erken, daha çok deneme oyunu oynayalım."
    elif lo > 0.5:
        a += f"Aralığın tamamı yarının üstünde; {side} taraf gerçekten avantajlı görünüyor, dengelemek gerekir."
    else:
        a += f"Aralığın tamamı yarının altında; {side} taraf gerçekten dezavantajlı görünüyor, onu güçlendirmek gerekir."
    return q, a


# ------------------------------------------------------------------ puan

PIECES = [("ev", "ev"), ("kule", "kule"), ("yol", "tamamlanmış yol"), ("bayrak", "bayrak")]


def puan(g: random.Random, players: list[str]) -> tuple[str, str] | None:
    pts = {k: g.randint(1, 5) for k, _ in PIECES}
    a_, b_ = players[:2]
    cnt = {p: {k: g.randint(0, 4) for k, _ in PIECES} for p in (a_, b_)}
    tot = {p: sum(cnt[p][k] * pts[k] for k in pts) for p in (a_, b_)}
    table = ", ".join(f"{name} {pts[k]} puan" for k, name in PIECES)
    have = " ".join(f"{p}: " + ", ".join(f"{cnt[p][k]} {name}" for k, name in PIECES) + "." for p in (a_, b_))
    q = f"Puan çizelgesi: {table}. Oyun sonunda {have} Kim kazandı?"
    lines = []
    for p in (a_, b_):
        parts = " artı ".join(f"{cnt[p][k]} çarpı {pts[k]}" for k, _ in PIECES)
        lines.append(f"{p} için {parts} = {tot[p]} puan")
    res = (f"{a_ if tot[a_] > tot[b_] else b_} {abs(tot[a_] - tot[b_])} puan farkla kazandı." if tot[a_] != tot[b_]
           else "Puanlar eşit; berabere.")
    return q, "Her parçanın adedini puanıyla çarpıp toplayalım: " + "; ".join(lines) + ". " + res


# ------------------------------------------------------------------

def atolye_row(rec: dict, rng: random.Random) -> dict | None:
    v, game, ver, kind = rec["v"], rec["game"], rec["version"], rec["kind"]
    who = rec["who"]["name"].split()[0]
    ctx = f"Oyun Atölyesi: {game}, sürüm {ver}. Tasarımcı: {rec['who']['name']}."
    if kind == "zar":
        turns = [zar(random.Random(v["seed"]), game)]
    elif kind == "denge":
        extra, turns = denge(v)
        ctx += " " + extra + "."
    elif kind == "labirent":
        turns = [labirent(random.Random(v["seed"]))]
    elif kind == "deneme":
        kayitta = rng.random() < 0.5
        if kayitta:
            ctx += f" Deneme kaydı: {v['n']} oyun oynandı, {v['side']} taraf {v['w']} kez kazandı."
        turns = [deneme(v, kayitta)]
    elif kind == "puan":
        g = random.Random(v["seed"])
        got = puan(g, [who, g.choice(["Selin", "Arda", "Ece", "Mert", "Derya"])])
        turns = [got] if got else []
    elif kind == "surum":
        log = v.get("log") or []
        q = rng.choice([f"{game} oyununda şimdiye kadar neleri değiştirmiştik?", "Oyunun sürüm geçmişini hatırlatır mısın?"])
        if log:
            items = "; ".join(f"{i + 2}. sürümde {x}" for i, x in enumerate(log))
            a = f"Kayıtlara göre {game} şu değişikliklerden geçti: {items}. Şu an {ver}. sürümdeyiz."
            ctx += " Değişiklikler: " + "; ".join(log) + "."
        else:
            a = f"Henüz bir değişiklik yapmadık; {game} hâlâ ilk sürümünde. Denge hesabıyla başlamak ister misin?"
        turns = [(q, a)]
    else:
        return None
    if not turns:
        return None
    return vary_row(_row(ctx, turns, f"atolye-{kind}"), rec["who"].get("age"), rng, 0.4)


def atolye_rows(d: dict, rng: random.Random) -> list[dict]:
    return [x for x in (atolye_row(r, rng) for r in d.get("atolye") or []) if x]
