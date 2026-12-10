"""Motor hakemi (2026-12-10; sahibin onayladığı öneri: "telefondaki motorlar simülasyonun hakemi olsun").

Ajanların kendi işlerinde (hesap, takvim, mesaj kutusu, çeviri, kod kutusu ...) eğitim cevabını Python'da elle yazmak
yerine telefonun GERÇEK motoru yazar: simülasyon cevabı ile telefonun cevabı hiç ayrışmaz.

  1. python -m orion_core.motor_hakem istek /tmp/istek.jsonl      (eğitim tohumu; sınav sorularıyla çakışan atılır)
  2. MOTOR_HAKEM_IN=/tmp/istek.jsonl MOTOR_HAKEM_OUT=/tmp/cevap.jsonl gradle -p orion-core test --tests '*MotorHakemTest*'
  3. python -m orion_core.motor_hakem paketle /tmp/cevap.jsonl    → shared/core-model/motor-hakem.jsonl.gz

Motorun cevabı değişirse MotorHakemTest kırılır (ilk 80 satır her koşuda yeniden hesaplanır) ve dosya yeniden üretilir.
Sınav soruları (ajan-motor-sinavi.jsonl) bu dosyaya girmez; datagen._fence de ayrıca dışlar.
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from functools import lru_cache
from pathlib import Path

from .ajan_motor_sinavi import _key, build

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "shared/core-model/motor-hakem.jsonl.gz"
EXAM = ROOT / "shared/core-model/ajan-motor-sinavi.jsonl"
SEED, PER = 2026_12_11, 300


def istek(out: Path) -> int:
    exam = [json.loads(x) for x in EXAM.read_text(encoding="utf-8").splitlines() if x.strip()]
    keys = {_key(x) for x in exam}
    srcs = {x["src"] for x in exam if x.get("src")}
    rows = [x for x in build(ROOT, SEED, PER) if _key(x) not in keys and x.get("src") not in srcs]
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    return len(rows)


def paketle(src: Path, out: Path = SHIPPED) -> int:
    rows = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)


@lru_cache(maxsize=1)
def load(path: str = str(SHIPPED)) -> tuple[dict, ...]:
    p = Path(path)
    if not p.exists():
        return ()
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return tuple(json.loads(x) for x in f if x.strip())


def sample(rng: random.Random, n: int) -> list[dict]:
    rows = load()
    return rng.sample(list(rows), min(n, len(rows))) if rows else []


def main(argv=None) -> None:
    argv = argv or sys.argv[1:]
    if argv[:1] == ["istek"]:
        print(istek(Path(argv[1])), "soru")
    elif argv[:1] == ["paketle"]:
        print(paketle(Path(argv[1]), Path(argv[2]) if len(argv) > 2 else SHIPPED), "satır")
    else:
        raise SystemExit("kullanım: motor_hakem istek <çıktı> | paketle <kotlin çıktısı> [gz]")


if __name__ == "__main__":
    main()
