"""Kişisel/gizli veri temizleyici. Kotlin karşılığı: orion-core/.../privacy/Scrubber.kt."""
from __future__ import annotations

import regex as re  # \p{L} ve değişken uzunluklu lookbehind için

RULES = [
    ("ANAHTAR", re.compile(r"(?:sk-(?:proj-|ant-)?|gsk_|xai-|hf_|AIza|ghp_|gho_|github_pat_|glpat-)[A-Za-z0-9_\-]{16,}")),
    ("ANAHTAR", re.compile(r"(?i)(?<=bearer )[A-Za-z0-9._\-]{12,}")),
    ("PAROLA", re.compile(r"(?i)(?<=(?:şifre|şifrem|sifre|parola|parolam|password|passwd|pin)\s{0,3}[:=]\s{0,3})\S+")),
    ("EPOSTA", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("IBAN", re.compile(r"\bTR\d{2}(?: ?\d{4}){5} ?\d{2}\b")),
    # G6 (2026-12-30): küçük harf "tr" ve tireli yazım
    ("IBAN", re.compile(r"(?i)\btr\d{2}(?:[ \-]?\d{4}){5}[ \-]?\d{2}\b")),
    ("KART", re.compile(r"\b\d{4}[ \-]\d{4}[ \-]\d{4}[ \-]\d{4}\b")),
    ("KART", re.compile(r"\b\d(?:[ \-]?\d){12,18}\b"), "luhn"),
    ("TELEFON", re.compile(r"(?:\+90[ \-]?|\b0)5\d{2}[ \-]?\d{3}[ \-]?\d{2}[ \-]?\d{2}\b")),
    # G6: "0 532 ...", "(0532) ...", "(532) ...", baştaki 0 olmadan ayraçlı "532 123 45 67"
    ("TELEFON", re.compile(r"(?:\b0 |\(0?)5\d{2}\)?[ \-]?\d{3}[ \-]?\d{2}[ \-]?\d{2}\b")),
    ("TELEFON", re.compile(r"\b5\d{2}[ \-]\d{3}[ \-]\d{2}[ \-]\d{2}\b")),
    ("TCKN", re.compile(r"\b[1-9]\d{10}\b")),
    ("ADRES", re.compile(r"(?i)[\p{L}]+ (?:Mah\.|Mahallesi|Cad\.|Caddesi|Cd\.|Sok\.|Sokak|Sokağı|Sk\.)(?:[ ,]+[\p{L}\d.:/]+){0,6}?[ ,]+No ?: ?\d+[\p{L}]?(?:[ ,]+(?:Daire|D\.|Kat) ?:? ?\d+)?(?: [\p{Lu}][\p{L}]+)?")),
]
HARD = {"ANAHTAR", "PAROLA", "KART", "IBAN", "TCKN"}


def luhn(s: str) -> bool:
    """Ayraçsız ya da düzensiz yazılmış kart numarası (13–19 hane) yalnız Luhn'dan geçerse kart sayılır."""
    d = [int(c) for c in s if c.isdigit()]
    if not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, x in enumerate(reversed(d)):
        if i % 2 == 1:
            x *= 2
            if x > 9:
                x -= 9
        total += x
    return total % 10 == 0


def _ok(rule, value: str) -> bool:
    return len(rule) < 3 or luhn(value)


def _hit(rule, text: str) -> bool:
    return any(_ok(rule, m.group(0)) for m in rule[1].finditer(text))


def scrub(text: str) -> str:
    for rule in RULES:
        label = rule[0]
        text = rule[1].sub(lambda m, r=rule: f"<GIZLI:{label}>" if _ok(r, m.group(0)) else m.group(0), text)
    return text


def contains_secret(text: str) -> bool:
    return any(_hit(r, text) for r in RULES)


def contains_hard_secret(text: str) -> bool:
    return any(_hit(r, text) for r in RULES if r[0] in HARD)
