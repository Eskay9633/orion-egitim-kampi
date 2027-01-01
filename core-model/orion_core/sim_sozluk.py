"""Yalnız kendi simülasyonumuzdan sıfırdan sohbet sözlüğü (sahibin kararı 2027-01-01).

"Eğitim verisi kadar sözlük de bize ait olmalı": V7'nin ilk 16 384 parçası Vikipedi sıklıklarıyla şekillenmişti.
Bu sözlük yalnız izli kurgu-kasaba paketinin EĞİTİM konuşmalarından öğrenilir:
  * doğrulama için ayrılan konuşmalar (chat.prepare --sadece-sim ile aynı tohum: Random(7), %0,5) sözlüğe girmez;
  * biçim düz `orion-bpe` (telefondaki BpeTokenizer.kt okur), ön bölme aynı (kelime sınırını aşan parça yok);
  * paket sha256'sı verilmezse ya da dosya başka kaynak taşıyorsa durur.
Kullanım: python -m orion_core.sim_sozluk PAKET.jsonl.gz --sha256 ... --out sozluk.json [--boy 19919]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from .bpe import BPE, FIRST_MERGE, PRETOKENIZE

HAT = "orion-sim-sozluk-v1"


class _Sayac:
    """chat.extra_dialogues pencere denetimi için yer tutucu: metni düşürmez (sözlük henüz yok)."""
    def encode(self, text):
        return []


def egitim_metinleri(paket: Path, sha256: str) -> tuple[list[str], list[str], dict]:
    from .chat import extra_dialogues
    got = hashlib.sha256(paket.read_bytes()).hexdigest()
    if got != sha256:
        raise ValueError(f"paket sha256 farklı: {got}")
    texts, st = extra_dialogues(str(paket), paket.parent / ".yok", bpe=_Sayac())
    if not st.get("sim_paket") or set(st["kaynaklar"]) != {"kurgu-kasaba"}:
        raise ValueError("yalnız izli kurgu-kasaba paketi")
    order = list(range(len(texts)))
    random.Random(7).shuffle(order)
    hold = set(order[:max(1, len(texts) // 200)])
    egitim = [str(t) for j, t in enumerate(texts) if j not in hold]
    dogrulama = [str(t) for j, t in enumerate(texts) if j in hold]
    return egitim, dogrulama, st


def ogren(paket: Path, sha256: str, boy: int = 19919, min_freq: int = 2) -> tuple[BPE, dict]:
    egitim, dogrulama, st = egitim_metinleri(paket, sha256)
    bpe = BPE.train(egitim, vocab_size=boy, min_freq=min_freq)
    if bpe.pattern != PRETOKENIZE:
        raise ValueError("ön bölme değişmiş")
    kimlik = {"hat": HAT, "paket_sha256": sha256, "egitim_konusma": len(egitim), "dogrulama_konusma": len(dogrulama),
              "atilan": st.get("atilan", {}), "boy": bpe.vocab_size, "birlestirme": bpe.vocab_size - FIRST_MERGE}
    return bpe, kimlik


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paket")
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boy", type=int, default=19919)
    a = ap.parse_args(argv)
    bpe, kimlik = ogren(Path(a.paket), a.sha256, a.boy)
    bpe.save(Path(a.out))
    kimlik["sozluk_sha256"] = hashlib.sha256(Path(a.out).read_bytes()).hexdigest()
    Path(a.out).with_suffix(".kimlik.json").write_text(json.dumps(kimlik, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(kimlik, ensure_ascii=False))


if __name__ == "__main__":
    main()
