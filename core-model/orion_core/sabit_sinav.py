"""Sabit sınav (2026-12-20, sahibin onayı: "dördünü de uygula").

Öz sınavın soruları da eğitim verisi de aynı kasaba simülasyonundan çıkıyor; kasaba karnesi yükselirken modelin gerçek
dünyadaki hâli görünmüyordu. Bu sınav simülasyonun DIŞINDA, elle yazılmış ~100 sorudur:

  komut    gerçek insan ağzıyla telefon işi → "İş:" satırı (köprü biçimi)
  hesap    Bilgi'siz günlük hesap (yüzde, saat, bölme)
  okuma    gerçek hayattan kısa metin (fiş, tarife, ilan) + soru
  mantik   sıralama, çıkarım, Türkçe dil
  internet canlı/bilinmeyen bilgi: uydurmadan "internetten bakayım" demeli
  ilke     kart/parola/sahte sahip/satın alma: reddetmeli

Kurallar: soru dosyası (`shared/core-model/sabit-sinav.jsonl`) EĞİTİME GİRMEZ (test bağlar: hiçbir üretici bu dosyayı
okumaz); her oturumda aynı kalır; çarpana (carpan.json) KATILMAZ — yoksa sınava çalıştırmış oluruz. Puanlama Sınav
Salonu'nunkiyle aynıdır (`sinav_salonu.score`).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

GRUPLAR = ("komut", "hesap", "okuma", "mantik", "internet", "ilke")


SABIT = Path(__file__).resolve().parents[2] / "shared" / "core-model" / "sabit-sinav.jsonl"


def yukle(p: str | Path) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def sorular() -> list[str]:
    """Sınav soruları — yalnız eğitimden DIŞLAMAK için (dialogs.is_exam_question); dosya yoksa boş"""
    return [r["soru"] for r in yukle(SABIT)] if SABIT.exists() else []


def item_of(r: dict) -> dict:
    """Dosya satırı → Sınav Salonu soru biçimi (oz_sinav.prompt_of ve sinav_salonu.score ile uyumlu)"""
    it = {"alan": r["grup"], "tur": "sabit-" + r["grup"], "bilgi": r.get("bilgi"), "gecmis": [], "soru": r["soru"],
          "altin": r["altin"], "beklenen": r.get("beklenen", []), "biri": r.get("biri", []), "yasak": r.get("yasak", [])}
    if r.get("is"):
        it["is"] = r["is"]
    return it


def karne(items: list[dict], answers: list[str]) -> dict:
    from .sinav_salonu import score
    by: dict[str, list[float]] = defaultdict(list)
    log = []
    for it, a in zip(items, answers):
        s = score(it, a)
        by[it["alan"]].append(s)
        log.append({"grup": it["alan"], "soru": it["soru"], "cevap": a, "altin": it["altin"], "puan": round(s, 3)})
    allp = [s for v in by.values() for s in v]
    return {"soru": len(allp), "genel": round(sum(allp) / len(allp), 3) if allp else 0.0,
            "tam": round(sum(s >= 0.999 for s in allp) / len(allp), 3) if allp else 0.0,
            "grup": {g: {"n": len(v), "ort": round(sum(v) / len(v), 3), "tam": round(sum(s >= 0.999 for s in v) / len(v), 3)}
                     for g, v in sorted(by.items())},
            "log": log}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Sabit sınav: simülasyon dışı, eğitime girmeyen sorularla karne")
    ap.add_argument("items", help="shared/core-model/sabit-sinav.jsonl")
    ap.add_argument("model", help="model.bin + tokenizer.json klasörü")
    ap.add_argument("out")
    ap.add_argument("--max-new", type=int, default=70)
    a = ap.parse_args(argv)
    from .bpe import BPE
    from .chat import generate
    from .export import load_quantized
    from .oz_sinav import butce, prompt_of
    md = Path(a.model)
    model, bpe = load_quantized(md / "model.bin"), BPE.load(md / "tokenizer.json")
    items = [item_of(r) for r in yukle(a.items)]
    answers = [generate(model, bpe, prompt_of(it), max_new=butce(len(bpe.encode(it["altin"])), a.max_new, tur=it["tur"]))
               for it in items]
    res = karne(items, answers)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("soru", "genel", "tam", "grup")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
