"""Cümle → plan (sahibin isteği 2026-11-28: "komut beyni cümleyi plana çevirmeyi öğrensin", kural katmanına yaslanmadan).

Tek işli cümlenin hedefi bugünkü gibi {"cmd","args"}; birden çok işli, koşullu ya da bir adımın sonucunu kullanan cümlenin
hedefi bir PLAN:

    {"plan":[{"cmd":"market.crypto","args":{"coin":"bitcoin","currency":"usd"}},
             {"cmd":"market.alert","args":{"coin":"bitcoin","currency":"usd","direction":"below"},
              "use":{"kind":"alert","amount":5000,"dir":"below"}}]}

Adım alanları (Kotlin Orchestrator.fromModel ile aynı): cmd, args, isteğe bağlı cond (koşul: above/below/down/up/has/
none/some) ve use (calc: fiyat × mult; alert: amount ya da pct). Her adım bir öncekinin sonucunu okuyabilir; metindeki
"{onceki}" önceki adımın çıktısıdır. Göreli alarmın "price" alanı yazılmaz (anlık fiyattan hesaplanır).

Yalnız eğitim akışına girer; ölçü: shared/core-model/plan-eval.jsonl (elle yazılmış, eğitime girmez).
"""
from __future__ import annotations

import random

from . import datagen as D
from .protocol import canonical, validate_request

PREV = "{onceki}"
PLAN_FRAC = 0.06

# Plana girebilen tek işler (her biri kendi şablonundan)
_ACTIONS = ["reminder.set", "note.write", "timer.start", "calendar.add", "market.alert"]
_LOOKUPS = ["calendar.list", "reminder.list", "market.crypto", "msg.inbox", "note.search", "research.start", "calc.eval"]
_JOIN = [", ", " ve ", ", sonra ", " sonra ", " ardından ", ", ardından ", " ve sonra ", ", bir de "]
_REF_NOTE = ["sonucu not al", "bunu not al", "bunu notlarıma ekle", "sonucunu not et", "bunu kaydet", "sonucu notlarıma yaz"]
_REF_REM = [("bunu yarın 9'da hatırlat", "d+1@09:00"), ("bunu akşam 8'de bana hatırlat", "d+0@20:00"),
            ("sonucu yarın sabah 10'da hatırlat", "d+1@10:00"), ("bunu 1 saat sonra hatırlat", "+1h"),
            ("bunu cuma 9'da hatırlat", "fri@09:00")]
_COINS = [("bitcoin", "bitcoin"), ("btc", "btc"), ("ethereum", "ethereum"), ("eth", "eth"), ("solana", "solana"),
          ("doge", "doge"), ("xrp", "xrp"), ("cardano", "cardano"), ("bnb", "bnb"), ("avax", "avax")]
_CUR = [("dolar", "usd"), ("tl", "try"), ("lira", "try")]
_LOOK_CRYPTO = ["{c} kaç {k} bak", "{c} kaç {k}", "{c} fiyatına bak", "{c} ne kadar {k}", "{c} şu an kaç {k}", "{c} fiyatı ne {k} olarak"]
_THOUSAND = {1: "bin", 1000: "milyon"}


def _part(rng: random.Random, cmd: str) -> tuple[str, dict]:
    tr, args = rng.choice(D._templates_for(cmd, "train"))(rng, "train")
    return tr.strip().rstrip(".!"), args


def _amount(rng: random.Random, big: bool) -> tuple[str, float]:
    """Yazılış ve değer: "5 bin" → 5000, "750" → 750, "1,5 milyon" → 1500000."""
    if big:
        n = rng.choice([1, 2, 3, 5, 10, 15, 20, 25, 50, 80, 90, 100, 120, 150])
        return f"{n} bin", float(n * 1000)
    n = rng.choice([50, 100, 150, 200, 250, 300, 500, 750])
    return str(n), float(n)


def _crypto_step(coin: str, cur: str) -> dict:
    return {"cmd": "market.crypto", "args": {"coin": coin, "currency": cur}}


def _crypto_phrase(rng: random.Random) -> tuple[str, dict, str, str]:
    c, coin = rng.choice(_COINS)
    k, cur = rng.choice(_CUR)
    return rng.choice(_LOOK_CRYPTO).replace("{c}", c).replace("{k}", k), _crypto_step(coin, cur), coin, cur


def _num(v: float):
    return int(v) if float(v).is_integer() else v


def _plan(steps: list[dict]) -> dict:
    for s in steps:
        for k in ("use", "cond"):
            if k in s:
                s[k] = {a: (_num(b) if isinstance(b, float) else b) for a, b in s[k].items()}
        args = dict(s["args"])
        if s.get("use", {}).get("kind") == "alert":
            args["price"] = 1  # doğrulama için; hedefte yazılmaz
        if s.get("use", {}).get("kind") == "calc":
            args = {"expr": "0"}
        validate_request({"v": 1, "id": "g", "cmd": s["cmd"], "args": args})
    return {"plan": steps}


def family_multi(rng: random.Random) -> tuple[str, dict]:
    """İki-üç bağımsız iş: "yarın 9'da dişçiyi hatırlat, sonra bitcoin kaç bak"."""
    n = 3 if rng.random() < 0.15 else 2
    pool = _ACTIONS[:-1] + _LOOKUPS[:5]
    parts, steps = [], []
    for _ in range(n):
        cmd = rng.choice(pool)
        if cmd == "market.crypto":
            tr, st, _, _ = _crypto_phrase(rng)
        else:
            tr, args = _part(rng, cmd)
            st = {"cmd": cmd, "args": args}
        # İki nokta üst üstelik serbest metin (not al: …) yalnız son parça olabilir
        if ":" in tr and len(parts) < n - 1:
            return family_multi(rng)
        parts.append(tr); steps.append(st)
    src = parts[0]
    for p in parts[1:]:
        src += rng.choice(_JOIN) + p
    return src, _plan(steps)


def family_ref(rng: random.Random) -> tuple[str, dict]:
    """Sonucu aktarma: "bitcoin kaç tl bak ve sonucu not al", "takvimime bak ve bunu yarın 9'da hatırlat"."""
    r = rng.random()
    if r < 0.45:
        tr, first, _, _ = _crypto_phrase(rng)
    else:
        cmd = rng.choice(["calendar.list", "reminder.list", "research.start", "calc.eval", "note.search", "msg.inbox"])
        tr, args = _part(rng, cmd)
        if ":" in tr:
            return family_ref(rng)
        first = {"cmd": cmd, "args": args}
    if rng.random() < 0.6:
        second = {"cmd": "note.write", "args": {"text": PREV}}
        tail = rng.choice(_REF_NOTE)
    else:
        tail, at = rng.choice(_REF_REM)
        second = {"cmd": "reminder.set", "args": {"at": at, "text": PREV}}
    return tr + rng.choice([" ve ", ", ", ", sonra "]) + tail, _plan([first, second])


def family_calc(rng: random.Random) -> tuple[str, dict]:
    """Fiyattan hesap: "bitcoin fiyatına bak, 0,5 tanesi kaç eder"."""
    tr, first, _, _ = _crypto_phrase(rng)
    q = rng.choice(["0,5", "2", "3", "0,25", "10", "1,5", "0,1", "5"])
    tail = rng.choice(["{q} tanesi kaç eder", "{q} tanesi kaç eder hesapla", "{q} tane alsam kaç eder", "{q} tanesi ne tutar"]).replace("{q}", q)
    step = {"cmd": "calc.eval", "args": {}, "use": {"kind": "calc", "mult": float(q.replace(",", "."))}}
    return tr + rng.choice([", ", " ve ", " sonra "]) + tail, _plan([first, step])


def family_rel_alert(rng: random.Random) -> tuple[str, dict]:
    """Göreli alarm: "bitcoin kaç dolar bak ve 5 bin dolar düşerse haber ver", "ethereum yüzde 10 yükselirse uyar"."""
    c, coin = rng.choice(_COINS)
    k, cur = rng.choice(_CUR)
    down = rng.random() < 0.5
    tell = rng.choice(["haber ver", "uyar", "bildir", "haberim olsun"])
    if rng.random() < 0.5:
        p = rng.choice([3, 5, 8, 10, 15, 20, 25])
        verb = rng.choice(["düşerse", "gerilerse", "değer kaybederse"] if down else ["yükselirse", "artarsa", "değer kazanırsa"])
        tail = f"yüzde {p} {verb} {tell}"
        use = {"kind": "alert", "pct": float(p), "dir": "below" if down else "above"}
    else:
        w, v = _amount(rng, big=coin in ("bitcoin", "btc"))
        verb = rng.choice(["düşerse", "düşünce", "gerilerse"] if down else ["yükselirse", "artarsa", "yükselince"])
        tail = f"{w} {k} {verb} {tell}"
        use = {"kind": "alert", "amount": v, "dir": "below" if down else "above"}
    alert = {"cmd": "market.alert", "args": {"coin": coin, "currency": "usd" if cur == "usd" else "try", "direction": use["dir"]}, "use": use}
    if rng.random() < 0.5:
        look = rng.choice(_LOOK_CRYPTO).replace("{c}", c).replace("{k}", k)
        src = look + rng.choice([" ve ", ", "]) + tail
    else:
        src = f"{c} {tail}"
    return src, _plan([_crypto_step(coin, cur), alert])


def family_cond(rng: random.Random) -> tuple[str, dict]:
    """Koşul: "bitcoin 100 bin doların üstündeyse not al: sat", "ethereum düşüşteyse yarın 9'da bakmayı hatırlat"."""
    r = rng.random()
    act_cmd = rng.choice(["note.write", "reminder.set", "timer.start"])
    act_tr, act_args = _part(rng, act_cmd)
    if r < 0.4:
        c, coin = rng.choice(_COINS)
        k, cur = rng.choice(_CUR)
        w, v = _amount(rng, big=coin in ("bitcoin", "btc"))
        above = rng.random() < 0.5
        word = rng.choice(["üstündeyse", "üzerindeyse", "geçtiyse"] if above else ["altındaysa", "altına düştüyse"])
        gen = {"dolar": "doların", "tl": "tl'nin", "lira": "liranın"}[k] if word in ("üstündeyse", "üzerindeyse", "altındaysa") \
            else {"dolar": "doları", "tl": "tl'yi", "lira": "lirayı"}[k] if word == "geçtiyse" else {"dolar": "doların", "tl": "tl'nin", "lira": "liranın"}[k]
        src = f"{c} {w} {gen} {word} {act_tr}"
        look = _crypto_step(coin, cur)
        cond = {"kind": "above" if above else "below", "value": v, "currency": cur}
    elif r < 0.65:
        c, coin = rng.choice(_COINS)
        down = rng.random() < 0.5
        word = rng.choice(["düşüşteyse", "düşüyorsa", "eksideyse"] if down else ["yükselişteyse", "yükseliyorsa", "artıdaysa"])
        src = f"{c} {word} {act_tr}"
        look = _crypto_step(coin, "try")
        cond = {"kind": "down" if down else "up"}
    elif r < 0.85:
        w = rng.choice(["dişçi", "kuaför", "doktor", "veteriner", "spor", "ingilizce", "proje", "müşteri"])
        noun = rng.choice(["randevum", "toplantım", "dersim"])
        src = rng.choice(["bugün {w} {n} varsa {a}", "takvimimde bugün {w} {n} varsa {a}", "bugün {w} {n} varsa, {a}"]) \
            .replace("{w}", w).replace("{n}", noun).replace("{a}", act_tr)
        look = {"cmd": "calendar.list", "args": {"day": "d+0"}}
        cond = {"kind": "has", "word": w}
    else:
        none = rng.random() < 0.6
        src = (rng.choice(["hiç hatırlatıcım yoksa", "hatırlatıcım yoksa", "bekleyen hatırlatıcım yoksa"]) if none else
               rng.choice(["hatırlatıcım varsa", "bekleyen hatırlatıcım varsa"])) + " " + act_tr
        look = {"cmd": "reminder.list", "args": {}}
        cond = {"kind": "none" if none else "some"}
    act = {"cmd": act_cmd, "args": act_args, "cond": cond}
    return src, _plan([look, act])


FAMILIES = [(family_multi, 0.40), (family_ref, 0.18), (family_calc, 0.10), (family_rel_alert, 0.14), (family_cond, 0.18)]
MAX_SRC = 160
MAX_TGT = 300


def plan_example(rng: random.Random) -> dict:
    """Eğitim örneği (t2c görevi, hedef plan). Çok uzunsa (bağlam 192 jeton) yeniden çekilir."""
    for _ in range(30):
        f = rng.choices([f for f, _ in FAMILIES], weights=[w for _, w in FAMILIES])[0]
        src, plan = f(rng)
        src = rng.choice(D.POLITE_PRE) + src
        tgt = canonical(plan)
        if len(src) <= MAX_SRC and len(tgt) <= MAX_TGT:
            return {"task": "t2c", "src": src.strip(), "tgt": tgt}
    return {"task": "t2c", "src": src.strip(), "tgt": canonical(plan)}
