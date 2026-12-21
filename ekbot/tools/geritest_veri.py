"""Geri test verisi: Binance'in kamuya açık aylık mum dosyaları (data.binance.vision).

Yalnız okur; anahtar, hesap ya da emir yok. Ham dosyalar yerel diske yazılır, depoya
girmez (yeniden yayımlama izni doğrulanmadı). Biçim: SEMBOL-ARALIK.csv (başlıksız 12 sütun).

Kullanım: python3 tools/geritest_veri.py --out veri --symbols BTCUSDT,ETHUSDT --months 2024-01..2025-06
"""

from __future__ import annotations

import argparse
import io
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://data.binance.vision/data/spot/monthly/klines"
INTERVALS = ("15m", "4h", "1d")


def months(span: str) -> list[str]:
    start, _, end = span.partition("..")
    y, m = map(int, start.split("-"))
    ey, em = map(int, (end or start).split("-"))
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def fetch(url: str) -> bytes | None:
    request = urllib.request.Request(url, headers={"User-Agent": "ekbot-geritest"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            time.sleep(2 * (attempt + 1))
        except OSError:
            time.sleep(2 * (attempt + 1))
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--symbols", default="BTCUSDT,ETHUSDT")
    parser.add_argument("--months", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    missing = 0
    for symbol in [s.strip().upper() for s in args.symbols.split(",") if s.strip()]:
        for interval in INTERVALS:
            target = out / f"{symbol}-{interval}.csv"
            with target.open("w") as sink:
                for month in months(args.months):
                    name = f"{symbol}-{interval}-{month}"
                    data = fetch(f"{BASE}/{symbol}/{interval}/{name}.zip")
                    if data is None:
                        missing += 1
                        print(f"yok: {name}")
                        continue
                    with zipfile.ZipFile(io.BytesIO(data)) as archive:
                        for member in archive.namelist():
                            text = archive.read(member).decode()
                            sink.write(text if text.endswith("\n") else text + "\n")
            print(f"{target.name}: {sum(1 for _ in target.open())} satır")
    print(f"eksik ay dosyası: {missing}")


if __name__ == "__main__":
    main()
