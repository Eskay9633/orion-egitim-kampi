"""Sıfırdan bayt düzeyinde BPE tokenizer (Orion'a ait; hazır sözlük yok).

Kimlik düzeni:
  0..7      özel işaretler (<pad> <bos> <eos> <sep> <t2c> <plan> <ans> <unk>)
  8..263    256 bayt
  264..     birleştirmeler (merges) sırasıyla
Ön bölme: harf dizileri, TEK TEK rakamlar (saat/sayı kopyalamayı kolaylaştırır),
noktalama dizileri ve boşluklar. Tur 3: kelime sonundaki yaygın Türkçe ekler ayrı parça olur
("ödemeyi" → "ödeme" + "yi", "telefonda" → "telefon" + "da"); böylece model kökü girdiden
kopyalayıp eki değiştirebilir (ör. mastar: "ödeme" + "k"). Bölme kayıpsızdır (parçalar boşluksuz birleşir). Kotlin karşılığı: orion-core/.../model/BpeTokenizer.kt
(aynı düzenli ifade; Java ve Python `regex` aynı bölmeyi verir, test vektörleriyle sınanır).
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import regex as re

SPECIALS = ["<pad>", "<bos>", "<eos>", "<sep>", "<t2c>", "<plan>", "<ans>", "<unk>"]
PAD, BOS, EOS, SEP, T2C, PLAN, ANS, UNK = range(8)
TASK_TOKEN = {"t2c": T2C, "plan": PLAN, "ans": ANS}
BYTE_OFFSET = len(SPECIALS)
FIRST_MERGE = BYTE_OFFSET + 256

# Ayrılan ekler: çoğul/iyelik, bulunma/ayrılma, belirtme/yönelme (kaynaştırmalı) ve -ile.
SUFFIXES = ("larımı|lerimi|larını|lerini|larım|lerim|ların|lerin|ları|leri|lar|ler|dan|den|tan|ten|"
            "da|de|ta|te|yla|yle|yı|yi|yu|yü|mı|mi|mu|mü|ya|ye|nı|ni|nu|nü")
PRETOKENIZE = (r" ?\p{L}{3,}?(?=(?:" + SUFFIXES + r")(?!\p{L}))| ?\p{L}+| ?\p{N}| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+")
LEGACY_PRETOKENIZE = r" ?\p{L}+| ?\p{N}| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+"
_PRE = re.compile(PRETOKENIZE)
# Sürüm 2 (sahibin onayı 2027-01-01, orta ayar): ifade katmanı. Ön bölmenin art arda HARF parçaları (bu desene TAM uyan)
# tek kesit olur; kesitin taban kimlikleri üstünde ifade birleştirmeleri sırayla uygulanır (her adımda en düşük sıralı çift,
# soldan sağa bütün örtüşmeyen örnekleri). Rakam, noktalama, boşluk ve satır sonu kesiti böler. Kotlin: BpeTokenizer.kt.
IFADE_HARF = r" ?\p{L}+"


def pretokenize(text: str, pattern=None) -> list[str]:
    return (pattern or _PRE).findall(text)


class BPE:
    def __init__(self, merges: list[tuple[int, int]], pattern: str = PRETOKENIZE, ifade=None):
        self.pattern = pattern
        self._pre = re.compile(pattern)
        self.merges = [tuple(m) for m in merges]
        self.ranks = {m: i for i, m in enumerate(self.merges)}
        self.vocab: dict[int, bytes] = {BYTE_OFFSET + b: bytes([b]) for b in range(256)}
        for i, (a, b) in enumerate(self.merges):
            self.vocab[FIRST_MERGE + i] = self.vocab[a] + self.vocab[b]
        self._cache: dict[str, list[int]] = {}
        self.ifade = [tuple(m) for m in ifade or ()]
        self._ifade_ranks = {m: i for i, m in enumerate(self.ifade)}
        ilk = FIRST_MERGE + len(self.merges)
        for i, (a, b) in enumerate(self.ifade):
            if a not in self.vocab or b not in self.vocab:
                raise ValueError("ifade birleştirmesi tanımsız parçaya dayanıyor")
            self.vocab[ilk + i] = self.vocab[a] + self.vocab[b]
        self._harf = re.compile(IFADE_HARF)
        self._kesit_cache: dict[str, list[int]] = {}

    @property
    def vocab_size(self) -> int:
        return FIRST_MERGE + len(self.merges) + len(self.ifade)

    # ------------------------------------------------------------------ eğitim
    @classmethod
    def train(cls, texts, vocab_size: int = 4096, min_freq: int = 2) -> "BPE":
        word_freq: Counter[str] = Counter()
        for t in texts:
            word_freq.update(pretokenize(t))
        words = [[BYTE_OFFSET + b for b in w.encode("utf-8")] for w in word_freq]
        freqs = list(word_freq.values())
        pair_count: Counter = Counter()
        where: dict[tuple[int, int], set[int]] = defaultdict(set)
        for wi, w in enumerate(words):
            for p in zip(w, w[1:]):
                pair_count[p] += freqs[wi]
                where[p].add(wi)
        merges: list[tuple[int, int]] = []
        while FIRST_MERGE + len(merges) < vocab_size and pair_count:
            # en sık çift; eşitlikte en küçük kimlik çifti (deterministik)
            best, cnt = max(pair_count.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
            if cnt < min_freq:
                break
            new_id = FIRST_MERGE + len(merges)
            merges.append(best)
            for wi in list(where.pop(best, ())):
                w = words[wi]
                f = freqs[wi]
                for p in zip(w, w[1:]):
                    pair_count[p] -= f
                    if pair_count[p] <= 0:
                        del pair_count[p]
                out, i = [], 0
                while i < len(w):
                    if i + 1 < len(w) and (w[i], w[i + 1]) == best:
                        out.append(new_id)
                        i += 2
                    else:
                        out.append(w[i])
                        i += 1
                words[wi] = out
                for p in zip(out, out[1:]):
                    pair_count[p] += f
                    where[p].add(wi)
            pair_count.pop(best, None)
        return cls(merges)

    def extend(self, texts, n_new: int, min_freq: int = 2) -> "BPE":
        """Var olan tokenizer'ın SONUNA n_new birleştirme ekler (sahibin kararı 2026-12-13: sıfırlamadan geliştirme).
        Eski birleştirmeler ve kimlikler aynen kalır; metin önce eski birleştirmelerle kodlanır, en sık komşu çiftler
        yeni parça olur. Ön bölme kuralı değişmez (eski model aynı kelimeleri aynı yerden bölmeye devam eder).
        Öncelik kuyruğu (tembel silme): eşitlikte en küçük kimlik çifti, train() ile aynı deterministik kural."""
        import heapq
        word_freq: Counter[str] = Counter()
        for t in texts:
            word_freq.update(self._pre.findall(t))
        words = [list(self._encode_chunk(w)) for w in word_freq]
        freqs = list(word_freq.values())
        pair_count: Counter = Counter()
        where: dict[tuple[int, int], set[int]] = defaultdict(set)
        for wi, w in enumerate(words):
            for p in zip(w, w[1:]):
                pair_count[p] += freqs[wi]
                where[p].add(wi)
        heap = [(-c, p) for p, c in pair_count.items()]
        heapq.heapify(heap)
        merges = list(self.merges)
        target = len(self.merges) + n_new
        while len(merges) < target and heap:
            negc, best = heapq.heappop(heap)
            cnt = pair_count.get(best, 0)
            if cnt != -negc:  # bayat kayıt: güncel sayıyla yeniden koy
                if cnt > 0:
                    heapq.heappush(heap, (-cnt, best))
                continue
            if cnt < min_freq:
                break
            new_id = FIRST_MERGE + len(merges)
            merges.append(best)
            touched = set()
            for wi in list(where.pop(best, ())):
                w = words[wi]
                f = freqs[wi]
                for p in zip(w, w[1:]):
                    pair_count[p] -= f
                    touched.add(p)
                    if pair_count[p] <= 0:
                        del pair_count[p]
                out, i = [], 0
                while i < len(w):
                    if i + 1 < len(w) and (w[i], w[i + 1]) == best:
                        out.append(new_id)
                        i += 2
                    else:
                        out.append(w[i])
                        i += 1
                words[wi] = out
                for p in zip(out, out[1:]):
                    pair_count[p] += f
                    where[p].add(wi)
                    touched.add(p)
            pair_count.pop(best, None)
            for p in touched:
                c = pair_count.get(p, 0)
                if c > 0:
                    heapq.heappush(heap, (-c, p))
        return BPE(merges, self.pattern)

    # ------------------------------------------------------------------ kodlama
    def _encode_chunk(self, chunk: str) -> list[int]:
        if chunk in self._cache:
            return self._cache[chunk]
        ids = [BYTE_OFFSET + b for b in chunk.encode("utf-8")]
        while len(ids) > 1:
            best_rank, best_i = None, -1
            for i in range(len(ids) - 1):
                r = self.ranks.get((ids[i], ids[i + 1]))
                if r is not None and (best_rank is None or r < best_rank):
                    best_rank, best_i = r, i
            if best_rank is None:
                break
            ids = ids[:best_i] + [FIRST_MERGE + best_rank] + ids[best_i + 2:]
        if len(self._cache) < getattr(self, "_cache_limit", 200_000):
            self._cache[chunk] = ids
        return ids

    def _kesit(self, parts: list[str]) -> list[int]:
        key = "\x00".join(parts)
        hit = self._kesit_cache.get(key)
        if hit is not None:
            return hit
        ids = [i for p in parts for i in self._encode_chunk(p)]
        ilk, yok = FIRST_MERGE + len(self.merges), len(self.ifade)
        while len(ids) > 1:
            r = min((self._ifade_ranks.get(p, yok) for p in zip(ids, ids[1:])), default=yok)
            if r == yok:
                break
            a, b = self.ifade[r]
            out, j = [], 0
            while j < len(ids):
                if j + 1 < len(ids) and ids[j] == a and ids[j + 1] == b:
                    out.append(ilk + r); j += 2
                else:
                    out.append(ids[j]); j += 1
            ids = out
        if len(self._kesit_cache) < 500_000:
            self._kesit_cache[key] = ids
        return ids

    def encode(self, text: str) -> list[int]:
        out: list[int] = []
        if not self.ifade:
            for c in self._pre.findall(text):
                out.extend(self._encode_chunk(c))
            return out
        run: list[str] = []
        for c in self._pre.findall(text):
            if self._harf.fullmatch(c):
                run.append(c)
                continue
            if run:
                out.extend(self._kesit(run)); run = []
            out.extend(self._encode_chunk(c))
        if run:
            out.extend(self._kesit(run))
        return out

    def decode(self, ids) -> str:
        return b"".join(self.vocab.get(i, b"") for i in ids if i >= BYTE_OFFSET).decode("utf-8", errors="replace")

    # ------------------------------------------------------------------ dosya
    def to_json(self) -> dict:
        d = {"format": "orion-bpe", "version": 1, "specials": SPECIALS, "byte_offset": BYTE_OFFSET,
             "pretokenize": self.pattern, "merges": [list(m) for m in self.merges],
             # copy.py: modelin sözlüğü = bpe + bu kadar işaretçi (girdiden kopyalama)
             "pointers": 96}
        if self.ifade:
            d.update(version=2, ifade={"harf": IFADE_HARF, "merges": [list(m) for m in self.ifade]})
        return d

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.to_json(), separators=(",", ":")), encoding="utf-8")

    @classmethod
    def load(cls, path: Path, *, enable_v6=False) -> "BPE":
        if enable_v6:
            from .v6_codec import TypedV6
            return TypedV6(Path(path).read_bytes())
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if d.get("format") == "orion-typed-v7":  # sahibin kararı 2026-12-31 (O12 V7 ile); paket yoksa hiçbir yol V7 değildir
            from .v7_codec import TypedV7
            return TypedV7.paketten(d)
        surum = d.get("version", 1)
        allowed = {"format", "version", "specials", "byte_offset", "pretokenize", "merges", "pointers"} | (
            {"ifade"} if surum == 2 else set())
        if (set(d) - allowed or d.get("format") != "orion-bpe" or surum not in (1, 2)
                or d.get("byte_offset") != BYTE_OFFSET or d.get("specials", SPECIALS) != SPECIALS):
            raise ValueError("Desteklenmeyen sözlük kuralları")
        ifade = None
        if surum == 2:
            f = d.get("ifade")
            if not isinstance(f, dict) or set(f) != {"harf", "merges"} or f["harf"] != IFADE_HARF or not f["merges"]:
                raise ValueError("Desteklenmeyen ifade katmanı")
            ifade = [tuple(m) for m in f["merges"]]
        return cls([tuple(m) for m in d["merges"]], d.get("pretokenize", LEGACY_PRETOKENIZE), ifade)
