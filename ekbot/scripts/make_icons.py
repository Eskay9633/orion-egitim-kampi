"""EK BOT ikonlarını üretir.

Ek paket kullanmaz; PNG dosyaları zlib ile doğrudan yazılır.
Çalıştırmak için: python scripts/make_icons.py
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "icons"

BACKGROUND = (7, 10, 16)

# Uygulamanın yazımıyla aynı: koyu kare, beyaz harfler.
MARK_BG = (22, 26, 31)
MARK_INK = (255, 255, 255)


def write_png(path: Path, pixels: list[list[tuple[int, int, int]]]) -> None:
    height = len(pixels)
    width = len(pixels[0])

    raw = bytearray()

    for row in pixels:
        raw.append(0)  # filtre tipi: none

        for red, green, blue in row:
            raw.extend((red, green, blue))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def blend(
    base: tuple[int, int, int],
    color: tuple[int, int, int],
    alpha: float,
) -> tuple[int, int, int]:
    return tuple(
        int(base[index] * (1 - alpha) + color[index] * alpha)
        for index in range(3)
    )


def rounded_square(
    size: int,
    padding_ratio: float,
    color: tuple[int, int, int],
) -> tuple[list[list[tuple]], int, int]:
    """Yuvarlatılmış dolu kare. Zemin bu, harfler üstüne gelir."""

    pixels = [[BACKGROUND for _ in range(size)] for _ in range(size)]

    inner = int(size * padding_ratio)
    span = size - inner * 2
    radius = int(span * 0.23)

    for y in range(inner, size - inner):
        for x in range(inner, size - inner):
            local_x = x - inner
            local_y = y - inner

            corner_x = min(local_x, span - 1 - local_x)
            corner_y = min(local_y, span - 1 - local_y)

            if corner_x < radius and corner_y < radius:
                distance = (
                    (radius - corner_x) ** 2 + (radius - corner_y) ** 2
                ) ** 0.5

                if distance > radius:
                    continue

            pixels[y][x] = color

    return pixels, inner, span


def draw_icon(size: int, padding_ratio: float) -> list[list[tuple]]:
    """Koyu kare içinde beyaz "EK" — uygulamanın yazımıyla aynı.

    Harfler geometrik olarak dikdörtgen ve doğrulardan kurulur;
    yazı tipi dosyası gerekmez ve her boyutta keskin çıkar.
    """

    pixels, inner, span = rounded_square(size, padding_ratio, MARK_BG)

    # Harf kutusu: kare içinde ortalanmış.
    glyph_width = span * 0.62
    glyph_height = span * 0.40

    left = inner + (span - glyph_width) / 2
    top = inner + (span - glyph_height) / 2

    stroke = glyph_height * 0.235

    def fill(x0: float, y0: float, x1: float, y1: float) -> None:
        for y in range(int(round(y0)), int(round(y1))):
            if not 0 <= y < size:
                continue

            for x in range(int(round(x0)), int(round(x1))):
                if 0 <= x < size:
                    pixels[y][x] = MARK_INK

    def line(x0: float, y0: float, x1: float, y1: float) -> None:
        """Kalın doğru: köşegenler için."""

        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        half = stroke / 2

        for step in range(steps):
            ratio = step / max(steps - 1, 1)

            cx = x0 + (x1 - x0) * ratio
            cy = y0 + (y1 - y0) * ratio

            fill(cx - half, cy - half, cx + half, cy + half)

    # İki harf, aralarında boşluk.
    gap = glyph_width * 0.10
    letter = (glyph_width - gap) / 2

    # E — üç yatay çubuk ve bir dikey
    e_left = left
    fill(e_left, top, e_left + stroke, top + glyph_height)
    fill(e_left, top, e_left + letter, top + stroke)
    fill(
        e_left,
        top + (glyph_height - stroke) / 2,
        e_left + letter * 0.82,
        top + (glyph_height + stroke) / 2,
    )
    fill(
        e_left,
        top + glyph_height - stroke,
        e_left + letter,
        top + glyph_height,
    )

    # K — bir dikey ve iki köşegen
    k_left = left + letter + gap
    fill(k_left, top, k_left + stroke, top + glyph_height)

    line(
        k_left + stroke * 0.6,
        top + glyph_height / 2,
        k_left + letter - stroke / 2,
        top + stroke / 2,
    )
    line(
        k_left + stroke * 0.6,
        top + glyph_height / 2,
        k_left + letter - stroke / 2,
        top + glyph_height - stroke / 2,
    )

    return pixels


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    write_png(OUTPUT / "icon-192.png", draw_icon(192, 0.02))
    write_png(OUTPUT / "icon-512.png", draw_icon(512, 0.02))

    # Maskable ikon kenarlardan kırpılabildiği için içerik daha dar.
    write_png(OUTPUT / "maskable-512.png", draw_icon(512, 0.16))

    # Android başlatıcı ikonu aynı çizimi kullanır.
    launcher = (
        OUTPUT.parents[1] / "android" / "res" / "mipmap" / "ic_launcher.png"
    )

    launcher.parent.mkdir(parents=True, exist_ok=True)
    write_png(launcher, draw_icon(512, 0.02))

    print(f"{launcher.relative_to(OUTPUT.parents[1])}: "
          f"{launcher.stat().st_size} bayt")

    for name in ("icon-192.png", "icon-512.png", "maskable-512.png"):
        path = OUTPUT / name
        print(f"{path.relative_to(OUTPUT.parents[1])}: {path.stat().st_size} bayt")


if __name__ == "__main__":
    main()
