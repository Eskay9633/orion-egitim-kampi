"""Hesap denetçisi — telefondaki `agentbrain/HesapDenetci.kt` ile aynı kural (2026-12-10).

Cevaptaki "a op b ... = c" işlemlerini yeniden hesaplar; yanlış sonucu ve aynı cümledeki tekrarını düzeltir. Kesir, yüzde,
saat, "≈", eksi ve 2'den uzun ondalık atlanır; yuvarlanmış doğru sonuç ("56 ÷ 50 = 1,1") doğru sayılır.
Veri denetiminde (veri_denetim.py) altın cevabın kendi hesabı tutuyor mu diye bakmak için kullanılır.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, getcontext

getcontext().prec = 34
NUM = r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"
OPS = r"[+\-−×*/÷]|(?<=\d )x(?= \d)"
EXPR = re.compile(rf"(?<![\d.,%:/])((?:{NUM})(?:\s*(?:{OPS})\s*(?:{NUM}))+)\s*=\s*({NUM})(?![\d%/]|[,:.]\d|\s*(?:{OPS})\s*\d)")
TOKEN = re.compile(rf"{NUM}|{OPS}")
GROUPED = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?")
SENTENCE_END = re.compile(r"[.!?](?!\d)")


def _parse(t: str) -> Decimal:
    return Decimal(t.replace(".", "").replace(",", ".")) if GROUPED.fullmatch(t) else Decimal(t.replace(",", "."))


def evaluate(expr: str) -> Decimal | None:
    toks = TOKEN.findall(expr)
    if len(toks) < 3 or len(toks) % 2 == 0:
        return None
    nums = [_parse(t) for t in toks[0::2]]
    ops = [{"−": "-", "×": "*", "x": "*", "÷": "/"}.get(o, o) for o in toks[1::2]]
    terms, adds = [nums[0]], []
    for o, n in zip(ops, nums[1:]):
        if o == "*":
            terms[-1] *= n
        elif o == "/":
            if n == 0:
                return None
            terms[-1] /= n
        else:
            adds.append(o)
            terms.append(n)
    r = terms[0]
    for o, n in zip(adds, terms[1:]):
        r = r + n if o == "+" else r - n
    return r


def _matches(v: Decimal, got: str) -> bool:
    g = _parse(got)
    scale = max(0, -g.as_tuple().exponent)
    return v.quantize(Decimal(1).scaleb(-scale), rounding=ROUND_HALF_UP) == g


def _format(v: Decimal, like: str) -> str | None:
    s = v.normalize()
    if -s.as_tuple().exponent > 2:
        return None
    ip = int(abs(s))
    frac = abs(s) - ip
    out = f"{ip:,}".replace(",", ".") if GROUPED.fullmatch(like) else str(ip)
    if frac:
        out += "," + format(frac.normalize(), "f").split(".")[1]
    return ("-" if s < 0 else "") + out


def _swap(text: str, wrong: str, right: str) -> str:
    return re.sub(rf"(?<![\d.,]){re.escape(wrong)}(?!\d|,\d)", right, text)


def duzelt(answer: str, known: str = "") -> str:
    out, fixes, pos = answer, {}, 0
    while True:
        m = EXPR.search(out, pos)
        if not m:
            break
        expr = m.group(1)
        for w, r in fixes.items():
            expr = _swap(expr, w, r)
        v, got = evaluate(expr), m.group(2)
        if v is None or _matches(v, got) or v < 0:
            pos = m.end()
            continue
        new = _format(v, got)
        if new is None:
            pos = m.end()
            continue
        seg = expr + out[m.end(1):m.start(2)] + new
        out = out[:m.start()] + seg + out[m.end():]
        pos = m.start() + len(seg)
        e = SENTENCE_END.search(out, pos)
        end = e.start() if e else len(out)
        out = out[:pos] + _swap(out[pos:end], got, new) + out[end:]
        if not re.search(rf"(?<![\d.,]){re.escape(got)}(?!\d|,\d)", known):
            fixes[got] = new
    if fixes:
        tail = out[pos:]
        for w, r in fixes.items():
            tail = _swap(tail, w, r)
        out = out[:pos] + tail
    return out
