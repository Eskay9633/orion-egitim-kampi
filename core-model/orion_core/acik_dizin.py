"""Orion Açık Dizini (2026-12-17; sahibin onayı "üçüne de onay", vizyon üçlüsü A).

Telefona paket indirilmez: dizin açık depoda haftada bir kurulur, Release dosyaları olarak durur; telefon soru anında
yalnız gereken parçaları okur (`orion-core/web/OpenIndex.kt`). Sunucu yok, anahtar yok.

Biçim (v1):
  meta.json            {"v", "kaynak", "lisans", "anlik", "docs", "shards", "per_doc_shard", "k", "kuruldu"}
  t-XXX.json.gz        kök → [[belge no, puan×100], ...]   (kök parçası = fnv1a32(kök) % shards; kök başına en iyi k belge)
  d-XXXX.json.gz       [[başlık, kısa metin], ...]          (belge no // per_doc_shard)
Kök, telefondaki `SearchIndex.tokens` ile AYNI: Türkçe küçük harf + aksan katlama, harf/rakam sözcükleri, durak sözcükler
atılır, 5 harfe kısaltılır. Ortak sınama vektörleri `shared/web/acik-dizin-vektorleri.json` (iki tarafın testi okur).
Puan BM25'tir (k1 1,2, b 0,75); başlık sözcükleri üç kez sayılır. Telefon sorgu köklerinin puanlarını toplar.

Kaynak 1: Türkçe Vikipedi (CC BY-SA 4.0) — Hugging Face `wikimedia/wikipedia` anlık görüntüsü. Atıf: her sonuç
Vikipedi bağlantısıyla gösterilir. Eğitim verisine GİRMEZ (yalnız arama). Orion Lisansı bu dizine uygulanmaz.
"""
from __future__ import annotations

import gzip
import shutil
import heapq
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

FOLD = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
STOP = {"ve", "ile", "bir", "bu", "su", "da", "de", "mi", "mu", "ne", "icin", "gibi", "olan", "olarak",
        "daha", "en", "cok", "ama", "ya", "ki", "o", "the", "and", "of", "to", "in", "is", "nedir", "nasil", "neden"}
WORD = re.compile(r"[^\W_]+")
K1, B = 1.2, 0.75
TITLE_W = 3
MAX_TEXT = 3000  # telefondaki SearchIndex.MAX_TEXT ile aynı
SNIPPET = 220
SHARDS = 256
PER_DOC_SHARD = 1000
TOP_K = 48
TITLE_SHARDS = 64  # tam başlık parçaları: b-XX.json.gz {başlık anahtarı: belge no}
MAX_ASSETS = 990
WIKI = "https://tr.wikipedia.org/wiki/"
LICENSE = "Vikipedi, CC BY-SA 4.0"


def fold(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower().translate(FOLD)


def words(s: str) -> list[str]:
    return [w for w in WORD.findall(fold(s)) if len(w) >= 2 and w not in STOP]


def tokens(s: str) -> list[str]:
    return [w[:5] for w in words(s)]


def title_key(s: str) -> str:
    """Tam başlık anahtarı (durak sözcük atılmaz, kısaltılmaz); Kotlin `OpenIndex.titleKey` ile aynı"""
    return " ".join(WORD.findall(fold(s)))


def shard_of(stem: str, shards: int = SHARDS) -> int:
    """FNV-1a 32 bit (UTF-8 baytları); Kotlin `OpenIndex.shardOf` ile aynı"""
    h = 0x811C9DC5
    for b in stem.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h % shards


def snippet(text: str, n: int = SNIPPET) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    dot = cut.rfind(". ")
    return cut[:dot + 1] if dot > n // 2 else cut.rsplit(" ", 1)[0] + "…"


def usable(title: str, text: str) -> bool:
    t = title.lower()
    return len(text) >= 200 and "anlam ayrımı" not in t and not t.startswith(("liste:", "vikipedi:"))


def build(records, out: Path, kaynak: str = "Türkçe Vikipedi", anlik: str = "", shards: int = SHARDS,
          per_doc_shard: int = PER_DOC_SHARD, k: int = TOP_K, redirects=None) -> dict:
    """records: {"title", "text"} akışı. Tek geçiş: kök satırları parça parça geçici dosyalara yazılır, sonra her parça
    kendi içinde BM25'le puanlanıp kök başına en iyi k belge tutulur (bellek: bir parça kadar)."""
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="acik-dizin-"))
    tf_files = [open(tmp / f"{i:03d}.tsv", "w", encoding="utf-8") for i in range(shards)]
    lens: list[int] = []
    titles: list[dict[str, int]] = [dict() for _ in range(TITLE_SHARDS)]
    docs: list[list[str]] = []
    n = 0

    def flush_docs(final: bool = False):
        while len(docs) >= per_doc_shard or (final and docs):
            chunk = docs[:per_doc_shard]
            del docs[:per_doc_shard]
            no = (n - len(docs) - len(chunk)) // per_doc_shard
            with gzip.open(out / f"d-{no:04d}.json.gz", "wt", encoding="utf-8") as f:
                json.dump(chunk, f, ensure_ascii=False, separators=(",", ":"))

    for r in records:
        title, text = (r.get("title") or "").strip(), (r.get("text") or "")
        if not title or not usable(title, text):
            continue
        body = text[:MAX_TEXT]
        tf: dict[str, int] = defaultdict(int)
        for w in tokens(body):
            tf[w] += 1
        for w in tokens(title):
            tf[w] += TITLE_W
        if not tf:
            continue
        doc = n
        lens.append(sum(tf.values()))
        for w, c in tf.items():
            tf_files[shard_of(w, shards)].write(f"{w}\t{doc}\t{c}\n")
        docs.append([title, snippet(body)])
        tk = title_key(title)
        titles[shard_of(tk, TITLE_SHARDS)].setdefault(tk, doc)
        n += 1
        flush_docs()
    flush_docs(final=True)
    for f in tf_files:
        f.close()
    avg = sum(lens) / max(1, len(lens))
    postings = 0
    for i in range(shards):
        by: dict[str, list[tuple[int, int]]] = defaultdict(list)
        with open(tmp / f"{i:03d}.tsv", encoding="utf-8") as f:
            for line in f:
                w, d, c = line.rstrip("\n").split("\t")
                by[w].append((int(d), int(c)))
        os.remove(tmp / f"{i:03d}.tsv")
        shard = {}
        for w, lst in by.items():
            idf = math.log(1 + (n - len(lst) + 0.5) / (len(lst) + 0.5))
            sc = ((idf * c * (K1 + 1) / (c + K1 * (1 - B + B * lens[d] / avg)), d) for d, c in lst)
            best = heapq.nlargest(k, sc)
            shard[w] = [[d, max(1, round(s * 100))] for s, d in best]
            postings += len(best)
        with gzip.open(out / f"t-{i:03d}.json.gz", "wt", encoding="utf-8") as f:
            json.dump(shard, f, ensure_ascii=False, separators=(",", ":"))
    os.rmdir(tmp)
    # Yönlendirmeler (2026-12-17): "ABD" → "Amerika Birleşik Devletleri"; yalnız hedef dizindeyse ve anahtar boşsa
    redirected = 0
    for frm, to in (redirects or ()):
        fk, tk = title_key(frm), title_key(to)
        doc = titles[shard_of(tk, TITLE_SHARDS)].get(tk)
        if doc is None or not fk or fk in titles[shard_of(fk, TITLE_SHARDS)]:
            continue
        titles[shard_of(fk, TITLE_SHARDS)][fk] = doc
        redirected += 1
    for i, t in enumerate(titles):
        with gzip.open(out / f"b-{i:02d}.json.gz", "wt", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, separators=(",", ":"))
    meta = {"v": 1, "kaynak": kaynak, "lisans": LICENSE, "adres": WIKI, "anlik": anlik, "docs": n, "shards": shards,
            "per_doc_shard": per_doc_shard, "k": k, "titles": TITLE_SHARDS, "redirects": redirected, "postings": postings,
            "kuruldu": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


# ------------------------------------------------------------------ kaynak: Hugging Face wikimedia/wikipedia
HF_REPO = "wikimedia/wikipedia"


def latest_snapshot() -> str:
    """En yeni Türkçe anlık görüntü klasörü (ör. 20231101.tr)"""
    import urllib.request
    url = f"https://huggingface.co/api/datasets/{HF_REPO}/tree/main"
    items = json.loads(urllib.request.urlopen(url, timeout=60).read())
    tr = sorted(i["path"] for i in items if i.get("type") == "directory" and i["path"].endswith(".tr"))
    if not tr:
        raise SystemExit("Türkçe Vikipedi anlık görüntüsü bulunamadı")
    return tr[-1]


def wiki_records(snapshot: str, cache: Path):
    import urllib.request

    import pyarrow.parquet as pq
    url = f"https://huggingface.co/api/datasets/{HF_REPO}/tree/main/{snapshot}"
    files = sorted(f["path"] for f in json.loads(urllib.request.urlopen(url, timeout=60).read())
                   if f["path"].endswith(".parquet"))
    cache.mkdir(parents=True, exist_ok=True)
    for p in files:
        local = cache / Path(p).name
        if not local.exists():
            urllib.request.urlretrieve(f"https://huggingface.co/datasets/{HF_REPO}/resolve/main/{p}", local)
        pf = pq.ParquetFile(local)
        for batch in pf.iter_batches(columns=["title", "text"], batch_size=2000):
            yield from batch.to_pylist()
        local.unlink()  # disk: parça parça


# ------------------------------------------------------------------ kaynak: Vikimedya dökümü (yönlendirmeler)
DUMP = "https://dumps.wikimedia.org/trwiki/latest/"
_S = r"'((?:[^'\\]|\\.)*)'"
# page: (page_id, ns, title, [eski sürümlerde page_restrictions,] page_is_redirect, ...)
PAGE_ROW = re.compile(r"\((\d+),(-?\d+)," + _S + r",(?:'(?:[^'\\]|\\.)*',)?([01]),")
# redirect: (rd_from, rd_namespace, rd_title, ...)
RD_ROW = re.compile(r"\((\d+),(-?\d+)," + _S)


def _unesc(s: str) -> str:
    return re.sub(r"\\(.)", r"\1", s).replace("_", " ")


def redirect_pairs(page_lines, redirect_lines):
    """MediaWiki SQL dökümünden (yönlendiren başlık, hedef başlık); yalnız ana ad alanı (0)"""
    src: dict[int, str] = {}
    for line in page_lines:
        if line.startswith(("INSERT INTO", "(")):  # yeni MariaDB dökümü: her satır ayrı
            for pid, ns, title, red in PAGE_ROW.findall(line):
                if ns == "0" and red == "1":
                    src[int(pid)] = _unesc(title)
    for line in redirect_lines:
        if line.startswith(("INSERT INTO", "(")):  # yeni MariaDB dökümü: her satır ayrı
            for pid, ns, title in RD_ROW.findall(line):
                frm = src.get(int(pid))
                if frm and ns == "0":
                    yield frm, _unesc(title)


UA = "OrionAcikDizin/1.0 (https://github.com/Eskay9633/orion-egitim-kampi)"


def wiki_redirects(cache: Path) -> list[tuple[str, str]]:
    import urllib.request
    cache.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in ("page", "redirect"):
        local = cache / f"trwiki-latest-{name}.sql.gz"
        if not local.exists():  # Wikimedia varsayılan Python kimliğini 403 ile geri çevirir
            req = urllib.request.Request(f"{DUMP}trwiki-latest-{name}.sql.gz", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(local, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
        files[name] = local

    def lines(p):
        with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
            yield from f
    pairs = list(redirect_pairs(lines(files["page"]), lines(files["redirect"])))
    if not pairs:  # teşhis: biçim değiştiyse ne geldiğini günlüğe yaz
        for name, p in files.items():
            first = next((ln for ln in lines(p) if ln.startswith("INSERT INTO")), None)
            head = "".join(ln for _, ln in zip(range(3), lines(p)))
            print(f"teşhis {name}: {p.stat().st_size} bayt; baş: {head[:300]!r}; ilk INSERT: {(first or 'yok')[:400]!r}",
                  file=sys.stderr)
    for p in files.values():
        p.unlink()
    return pairs


def main(argv: list[str]) -> None:
    out = Path(argv[0] if argv else "acik-dizin-out")
    snap = latest_snapshot()
    try:
        red = wiki_redirects(out.parent / "acik-dizin-cache")
    except Exception as e:  # döküm okunamazsa dizin yönlendirmesiz kurulur (eski davranış)
        print(f"yönlendirmeler alınamadı: {e}", file=sys.stderr)
        red = []
    print(f"yönlendirme: {len(red)}", file=sys.stderr)
    meta = build(wiki_records(snap, out.parent / "acik-dizin-cache"), out, anlik=snap, redirects=red)
    print(json.dumps(meta, ensure_ascii=False))
    if meta["docs"] < 100_000:
        raise SystemExit(f"çok az belge ({meta['docs']}); yayınlanmamalı")
    files = -(-meta["docs"] // meta["per_doc_shard"]) + meta["shards"] + meta["titles"] + 1
    if files > MAX_ASSETS:  # bir Release'teki dosya sınırı (GitHub belgesine göre 1000; doğrulanmadı)
        raise SystemExit(f"{files} dosya, sınır {MAX_ASSETS}: per_doc_shard büyütülmeli")


if __name__ == "__main__":
    main(sys.argv[1:])
