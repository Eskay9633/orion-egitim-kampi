"""Köprü (sahibin kararı 2026-12-10: "iki beyin konsepti aynen kalsın ama ortak bir köprü şart").

Komut beyni ile sohbet beyni ayrı modellerdir; köprü aralarındaki tek ortak dildir. Telefondaki karşılığı
`orion-core/.../bridge/Kopru.kt`; ikisi de `shared/protocol/v1/kopru.json` örnekleriyle sınanır.

  komut → sohbet:  Bilgi satırında "Sonuç: Chloe › calc.eval: 245 × 17 = 4.165"
  sohbet → komut:  cevapta tek satır 'İş: {"cmd":"timer.start","args":{"minutes":10}}' (telefonda onaya düşer)
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

SONUC = "Sonuç: "
IS = "İş: "
MAX = 300
YASAK = {"ask"}
NAMES = {"ekbot": "EK BOT"}
SPEC = Path(__file__).resolve().parents[2] / "shared/protocol/v1/kopru.json"

_LINE = re.compile(r"^\s*İş:\s*(\{.*\})\s*$", re.M)
_CUE = re.compile(r"(^|\s)(peki|bunu|bunun|bu sonuc|sonucu|onu|onun|yarisi|iki kati|neden|niye|nasil yani|o zaman|"
                  r"kim hesapladi|kim buldu|kaynagi|tekrar eder|tekrarla|kisaca|ozetle|yuvarla|hangisi)(\s|$|[?.,!])")


_FOLD = str.maketrans({"ı": "i", "ğ": "g", "ş": "s", "ç": "c", "ö": "o", "ü": "u", "â": "a", "î": "i", "û": "u", "\u0307": None})


def ad(agent: str) -> str:
    return NAMES.get(agent, agent[:1].upper() + agent[1:])


def sonuc(agent: str, cmd: str, reply: str) -> str:
    body = re.sub(r"\s+", " ", reply).strip()
    line = f"{SONUC}{ad(agent)} › {cmd}: {body}"
    if len(line) <= MAX:
        return line
    cut = line[:MAX - 1]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > MAX // 2 else cut).rstrip(" ,;:") + "…"


def cagri(text: str) -> tuple[str, dict] | None:
    m = _LINE.search(text or "")
    if not m:
        return None
    try:
        o = json.loads(m.group(1))
    except ValueError:
        return None
    if not isinstance(o, dict) or not isinstance(o.get("cmd"), str):
        return None
    cmd = o["cmd"].strip()
    if not cmd or cmd in YASAK:
        return None
    args = o.get("args") if isinstance(o.get("args"), dict) else {}
    return cmd, args


def satir(cmd: str, args: dict) -> str:
    """Kotlin JsonObject.toString() ile aynı: boşluksuz, anahtar sırası korunur"""
    return IS + json.dumps({"cmd": cmd, "args": args}, ensure_ascii=False, separators=(",", ":"))


def temiz(text: str) -> str:
    return "\n".join(x for x in text.split("\n") if not _LINE.fullmatch(x)).strip()


@lru_cache(maxsize=1)
def _takip_soz() -> frozenset:
    return frozenset(load_spec()["takip_soz"])


def takip(q: str) -> bool:
    t = q.lower().translate(_FOLD).strip()
    words = re.findall(r"[a-z0-9]+", t)
    if not words or len(words) > 12 or _CUE.search(t) is None:
        return False
    return all(w in _takip_soz() or w.isdigit() for w in words)  # cümlenin kendi konusu varsa takip değildir (Kotlin ile aynı)


def load_spec(path: Path = SPEC) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
