"""Kasaba kütüphanesinin metinleri (2026-11-30, sahibin isteği: "kütüphane koyalım, öğretmen kitap okutsun, özet istesin").

AgentTownLab'ın kütüphane kataloğundaki eserlerin metnini Vikikaynak'tan (tr.wikisource.org) indirir, LİSANSI TEK TEK
denetler ve bölüm/parça yapısına böler. Simülasyon metni tutmaz; ders verisi (ders.py) buradaki parçalarla birleşir.

Lisans kuralı (FSEK: yazarın ölümünden sonra 70 yıl): yazarın ölüm yılı Wikidata'dan (P570) OKUNUR — katalogdaki yıl
yalnız ipucudur. Bir eser ancak (1) Vikikaynak'ta yeterli metinle bulunduysa ve (2) Wikidata ölüm yılı + 70 < bu yıl
ise "dogrulandi" olur. Aksi hâlde "dogrulanmadi" ya da "uygun-degil" kalır ve EĞİTİME GİRMEZ.
Çıktı satırı: {workId, title, author, page, license, died_wikidata, categories, chapters: [{n, parts: {baş, orta, son}}]}.
Ağ yalnız GitHub Actions'ta (bu modül saf ayrıştırma + istek; testler ağsız).
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

WS_API = "https://tr.wikisource.org/w/api.php"
WD_API = "https://www.wikidata.org/w/api.php"
UA = {"User-Agent": "OrionEgitim/1.0 (egitim verisi; kamu mali metinler)"}
PD_YEARS = 70
MIN_CHARS = 800
PARTS = ("baş", "orta", "son")


def _get(url: str, params: dict, tries: int = 4) -> dict:
    q = urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(f"{url}?{q}", headers=UA), timeout=60).read()
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))
    return {}


# ------------------------------------------------------------------ ayrıştırma (ağsız, test edilir)

_DROP_BLOCKS = re.compile(r"<(table|style|script|sup)[^>]*>.*?</\1>", re.S | re.I)
_DROP_DIVS = re.compile(r'<div[^>]*class="[^"]*(ws-noexport|header|navigation|licenseContainer|mw-references)[^"]*"[^>]*>.*?</div>',
                        re.S | re.I)
_PARA = re.compile(r"<p[^>]*>(.*?)</p>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def paragraphs_from_html(page_html: str) -> list[str]:
    """Vikikaynak sayfa HTML'inden düz paragraflar (gezinti, tablo, dipnot atılır)."""
    t = _DROP_DIVS.sub(" ", _DROP_BLOCKS.sub(" ", page_html))
    out = []
    for m in _PARA.finditer(t):
        p = html.unescape(_TAG.sub("", m.group(1)))
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) >= 40:  # kısa satırlar (başlık, imza, sayfa numarası) paragraf değil
            out.append(p)
    return out


def split_chapters(paras: list[str], chapters: int) -> list[dict]:
    """Paragrafları eşit bölüme, her bölümü baş/orta/son üç parçaya böler (her parça en az bir paragraf)."""
    chapters = max(1, min(chapters, len(paras) // 3 or 1))
    out = []
    per = len(paras) / chapters
    for c in range(chapters):
        chunk = paras[round(c * per): round((c + 1) * per)]
        if len(chunk) < 3:
            continue
        third = len(chunk) / 3
        parts = {PARTS[i]: chunk[round(i * third): round((i + 1) * third)] for i in range(3)}
        out.append({"n": c + 1, "parts": parts})
    return out


# Vikikaynak'ın kendi "telif bilgisi yok" işareti: yazar kamu malı olsa da sayfadaki metnin hangi baskıdan geldiği
# (sadeleştirilmiş baskıda sadeleştirenin hakkı olabilir) belli değil → doğrulanmadı (sahibin kuralı: emin değilsen alma).
UNCLEAR_CATS = ("Telif_bilgisi_bulunmayan", "Telif bilgisi bulunmayan")
# Sahibin kararıyla alınan sayfalar (yazar kamu malı; belirsiz olan yalnız sayfadaki baskının kaynağı). Kayda geçer.
# (2026-12-01: yanlış anlamayla eklenen kayıt geri alındı — sahip böyle bir karar vermedi; liste boş)
OWNER_APPROVED: dict[str, str] = {}


def pd_status(died: int | None, chars: int, this_year: int | None = None, categories: list[str] | None = None,
              owner_approved: bool = False) -> str:
    """FSEK: ölümden sonra 70 yıl dolup ertesi yıl başı kamu malı. Ölüm yılı okunamadıysa, metin yoksa ya da sayfa
    "telif bilgisi yok" işaretliyse doğrulanmadı."""
    y = this_year or date.today().year
    if died is None or chars < MIN_CHARS:
        return "dogrulanmadi"
    if any(u in c for c in (categories or []) for u in UNCLEAR_CATS) and not owner_approved:
        return "dogrulanmadi"
    return "dogrulandi" if died + PD_YEARS < y else "uygun-degil"


def died_from_claims(entity: dict) -> int | None:
    for c in entity.get("claims", {}).get("P570", []):
        t = c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time", "")
        m = re.match(r"[+-](\d{4})", t)
        if m:
            return int(m.group(1))
    return None


# ------------------------------------------------------------------ ağ (Actions)

def author_died(name: str) -> int | None:
    s = _get(WD_API, {"action": "wbsearchentities", "search": name, "language": "tr", "type": "item", "limit": 5, "format": "json"})
    ids = [x["id"] for x in s.get("search", [])]
    if not ids:
        return None
    ents = _get(WD_API, {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims|descriptions", "format": "json"})
    for i in ids:  # arama sırası: ilk insan (P570 taşıyan) seçilir
        d = died_from_claims(ents.get("entities", {}).get(i, {}))
        if d:
            return d
    return None


def fetch_page(page: str, title: str, author: str) -> tuple[str | None, list[str], list[str]]:
    """(bulunan sayfa adı, paragraflar, kategoriler). Sayfa yoksa başlık + yazarla arar."""
    for cand in [page] + _search(title, author):
        r = _get(WS_API, {"action": "parse", "page": cand, "prop": "text|categories", "redirects": 1, "format": "json",
                          "formatversion": 2})
        if "parse" not in r:
            continue
        paras = paragraphs_from_html(r["parse"].get("text", ""))
        cats = [c.get("category", "") for c in r["parse"].get("categories", [])]
        if sum(len(p) for p in paras) >= MIN_CHARS:
            return r["parse"].get("title", cand), paras, cats
    return None, [], []


def _search(title: str, author: str) -> list[str]:
    r = _get(WS_API, {"action": "query", "list": "search", "srsearch": f"{title} {author}", "srlimit": 5, "format": "json"})
    return [x["title"] for x in r.get("query", {}).get("search", []) if title.split()[0].lower() in x["title"].lower()]


def build(catalog: list[dict], out: Path, stats_out: Path | None = None) -> dict:
    rows, stats = [], {"toplam": len(catalog), "dogrulandi": 0, "dogrulanmadi": 0, "uygun-degil": 0, "eserler": {}}
    died_cache: dict[str, int | None] = {}
    for w in catalog:
        if w["author"] not in died_cache:
            try:
                died_cache[w["author"]] = author_died(w["author"])
            except Exception as e:  # ağ hatası: doğrulanamadı
                print(f"kutuphane: {w['author']} ölüm yılı okunamadı: {e!r}", flush=True)
                died_cache[w["author"]] = None
            time.sleep(1)
        died = died_cache[w["author"]]
        try:
            page, paras, cats = fetch_page(w.get("source") or w["title"], w["title"], w["author"])
        except Exception as e:
            print(f"kutuphane: {w['title']} indirilemedi: {e!r}", flush=True)
            page, paras, cats = None, [], []
        chars = sum(len(p) for p in paras)
        approved = w["title"] in OWNER_APPROVED
        lic = pd_status(died, chars, categories=cats, owner_approved=approved)
        if died is not None and w.get("died_hint") and abs(died - w["died_hint"]) > 1:
            print(f"kutuphane: {w['author']} katalog yılı {w['died_hint']} ≠ Wikidata {died} (Wikidata esas)", flush=True)
        stats[lic] += 1
        stats["eserler"][w["id"]] = {"lisans": lic, "sayfa": page, "karakter": chars, "olum_wikidata": died}
        print(f"kutuphane: {w['title']} → {lic} ({chars} karakter, sayfa {page!r}, ölüm {died})", flush=True)
        if lic != "dogrulandi":
            continue
        rows.append({"workId": w["id"], "title": w["title"], "author": w["author"], "page": page,
                     "source": f"https://tr.wikisource.org/wiki/{urllib.parse.quote(page.replace(' ', '_'))}",
                     "license": "kamu-mali", "died_wikidata": died, "categories": cats,
                     "sahip_onayi": OWNER_APPROVED.get(w["title"]),
                     "chapters": split_chapters(paras, int(w.get("chapters", 1)))})
        time.sleep(1)
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if stats_out:
        stats_out.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return stats


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Kasaba kütüphanesi metinleri (Vikikaynak, lisans denetimli)")
    ap.add_argument("catalog", help="katalog JSON (AgentTownLab dışa aktarımı: kurgu/katalog.json)")
    ap.add_argument("out")
    ap.add_argument("--stats")
    a = ap.parse_args(argv)
    cat = json.loads(Path(a.catalog).read_text(encoding="utf-8"))
    st = build(cat, Path(a.out), Path(a.stats) if a.stats else None)
    print(json.dumps({k: v for k, v in st.items() if k != "eserler"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
