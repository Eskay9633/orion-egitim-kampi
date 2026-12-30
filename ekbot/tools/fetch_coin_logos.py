#!/usr/bin/env python3
"""Coin logolarını **geliştirme sırasında** indirir.

Bu betik uygulamanın parçası değildir; çalışma anında hiç
çağrılmaz. İndirilen dosyalar `web/icons/coins/` altına yazılır
ve APK'ya gömülür, böylece uygulama logoları çevrimdışı
gösterir. Depo kuralı "çalışma anında görsel indirilmez"
korunur.

Kaynaklar ve kullanım koşulları `web/icons/coins/KAYNAKLAR.md`
dosyasına yazılır. Yalnızca koşulları paketlemeye elveren
kaynaklar kullanılır:

  * spothq/cryptocurrency-icons — CC0 1.0 (kamu malı)
  * trustwallet/assets — MIT
  * 0xa3k5/web3icons — MIT

Eşleme **coin kimliğiyle** yapılır: Trust Wallet kayıtlarında
zincir ve sözleşme adresi açıkça yazılıdır, böylece aynı sembolü
taşıyan farklı coinler karışmaz. Kimliği doğrulanamayan coin
için dosya indirilmez; uygulama o coinde baş harf rozetine
düşer.

Kullanım:  python3 tools/fetch_coin_logos.py
"""

from __future__ import annotations

import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "icons" / "coins"

SPOT = (
    "https://raw.githubusercontent.com/spothq/"
    "cryptocurrency-icons/master/svg/color/{code}.svg"
)

TRUST = (
    "https://raw.githubusercontent.com/trustwallet/"
    "assets/master/blockchains/{path}"
)

WEB3 = (
    "https://raw.githubusercontent.com/0xa3k5/"
    "web3icons/main/raw-svgs/{path}.svg"
)

# spothq (CC0). Sembol -> dosya adı.
FROM_SPOT = [
    "BTC", "BNB", "XRP", "ADA", "DOGE", "TRX", "LINK",
    "MATIC", "DOT", "AVAX", "LTC", "UNI", "ATOM", "XLM", "ETC", "FIL",
    "ICP", "VET", "ALGO", "AAVE", "MKR", "CRV", "GRT", "SAND", "MANA",
    "XTZ", "EOS", "MTL", "ZEC", "ONE", "THETA", "CHZ", "ENJ", "ZIL",
    "BAT", "COMP", "SNX", "YFI", "SUSHI", "QNT", "APE", "LRC", "ANKR",
    "KSM", "STX", "USDT", "USDC", "1INCH",
]

# Trust Wallet (MIT). Sembol -> (zincir/yol, kimlik notu).
FROM_TRUST = {
    "ETH":  ("ethereum/info/logo.png", "Ethereum zinciri, yerel varlık"),
    "SOL":  ("solana/info/logo.png", "Solana zinciri, yerel varlık"),
    "TON":  ("ton/info/logo.png", "TON zinciri, yerel varlık"),
    "APT":  ("aptos/info/logo.png", "Aptos zinciri, yerel varlık"),
    "ARB":  ("arbitrum/info/logo.png", "Arbitrum zinciri"),
    "OP":   ("optimism/info/logo.png", "Optimism zinciri"),
    "NEAR": ("near/info/logo.png", "NEAR zinciri, yerel varlık"),
    "HBAR": ("hedera/info/logo.png", "Hedera zinciri, yerel varlık"),
    "SUI":  ("sui/info/logo.png", "Sui zinciri, yerel varlık"),
    "SEI":  ("sei/info/logo.png", "Sei zinciri, yerel varlık"),
    "FTM":  ("fantom/info/logo.png", "Fantom zinciri, yerel varlık"),
    "EGLD": ("elrond/info/logo.png", "MultiversX zinciri, yerel varlık"),
    "RUNE": ("thorchain/info/logo.png", "THORChain zinciri"),
    "KAVA": ("kava/info/logo.png", "Kava zinciri, yerel varlık"),
    "ROSE": ("oasis/info/logo.png", "Oasis zinciri, yerel varlık"),
    "CELO": ("celo/info/logo.png", "Celo zinciri, yerel varlık"),
    "INJ":  ("nativeinjective/info/logo.png", "Injective zinciri"),

    "SHIB": (
        "ethereum/assets/0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE/logo.png",
        "Ethereum ERC-20 0x95aD…C4cE",
    ),
    "LDO": (
        "ethereum/assets/0x5A98FcBEA516Cf06857215779Fd812CA3beF1B32/logo.png",
        "Ethereum ERC-20 0x5A98…1B32",
    ),
    "AXS": (
        "ethereum/assets/0xBB0E17EF65F82Ab018d8EDd776e8DD940327B28b/logo.png",
        "Ethereum ERC-20 0xBB0E…B28b",
    ),
    "IMX": (
        "ethereum/assets/0xF57e7e7C23978C3cAEC3C3548E3D615c346e79fF/logo.png",
        "Ethereum ERC-20 0xF57e…79fF",
    ),
    "RNDR": (
        "ethereum/assets/0x6De037ef9aD2725EB40118Bb1702EBb27e4Aeb24/logo.png",
        "Ethereum ERC-20 0x6De0…eb24",
    ),
    "PEPE": (
        "ethereum/assets/0x6982508145454Ce325dDbE47a25d4ec3d2311933/logo.png",
        "Ethereum ERC-20 0x6982…1933",
    ),
    "GALA": (
        "ethereum/assets/0xd1d2Eb1B1e90B638588728b4130137D262C87cae/logo.png",
        "Ethereum ERC-20 0xd1d2…7cae",
    ),
    "WLD": (
        "ethereum/assets/0x163f8C2467924be0ae7B5347228CABF260318753/logo.png",
        "Ethereum ERC-20 0x163f…8753",
    ),
    "POL": (
        "ethereum/assets/0x455e53CBB86018Ac2B8092FdCd39d8444aFFC3F6/logo.png",
        "Ethereum ERC-20 0x455e…C3F6",
    ),
    "CAKE": (
        "smartchain/assets/0x0E09FaBB73Bd3Ade0a17ECC321fD13a19e81cE82/logo.png",
        "BNB Smart Chain BEP-20 0x0E09…cE82",
    ),
}

# web3icons (MIT). Sembol -> (yol, kimlik notu).
FROM_WEB3 = {
    "ASTR": ("networks/branded/astar", "Astar Network marka işareti"),
    "TIA":  ("tokens/branded/TIA", "Celestia"),
    "FLOW": ("tokens/branded/FLOW", "Flow"),
    "ORDI": ("tokens/branded/ORDI", "ORDI"),
}

CONTEXT = ssl.create_default_context()

# PNG'ler kaynakta 256–512 px; listede 34 px görünüyorlar.
# Küçültme APK'yı gereksiz şişirmemek için yapılır ve
# **yalnızca** Pillow kuruluysa çalışır: betiğin kendisi
# standart kütüphaneyle de tamamlanır, yalnızca dosyalar
# büyük kalır.
PNG_SIZE = 72

try:
    from PIL import Image  # type: ignore

    HAVE_PILLOW = True
except ImportError:  # pragma: no cover - ortama bağlı
    HAVE_PILLOW = False


def shrink_png(raw: bytes) -> bytes:
    """PNG'yi listedeki boyuta indirir, oranını korur."""

    if not HAVE_PILLOW:
        return raw

    import io

    try:
        image = Image.open(io.BytesIO(raw))
    except Exception:
        return raw

    if max(image.size) <= PNG_SIZE:
        return raw

    image = image.convert("RGBA")

    # Oran korunur: kare değilse uzun kenar PNG_SIZE olur.
    image.thumbnail((PNG_SIZE, PNG_SIZE), Image.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)

    smaller = buffer.getvalue()

    return smaller if len(smaller) < len(raw) else raw


def get(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "ek-bot-logo-fetch"}
    )

    with urllib.request.urlopen(request, timeout=25, context=CONTEXT) as response:
        return response.read()


def tidy_svg(raw: bytes) -> bytes:
    """SVG'yi olduğu gibi bırakır, yalnızca boyut niteliklerini atar.

    `width`/`height` kalırsa CSS ile ölçeklenemez ve her ekranda
    farklı boy görünür. `viewBox` korunur: oran bozulmaz.
    """

    text = raw.decode("utf-8", "replace")

    # Yalnızca kök <svg> etiketindeki ölçüler.
    def strip(match: re.Match) -> str:
        tag = match.group(0)
        tag = re.sub(r'\s(width|height)="[^"]*"', "", tag)
        return tag

    return re.sub(r"<svg\b[^>]*>", strip, text, count=1).encode("utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    failed: list[str] = []

    def save(symbol: str, data: bytes, suffix: str, source: str,
             licence: str, url: str, identity: str) -> None:
        path = OUT / f"{symbol}{suffix}"
        path.write_bytes(data)

        records.append({
            "symbol": symbol,
            "file": path.name,
            "bytes": len(data),
            "source": source,
            "license": licence,
            "url": url,
            "identity": identity,
        })

        print(f"  {symbol:<6} {len(data):>7} B  {source}")

    print("spothq/cryptocurrency-icons (CC0 1.0)")

    for symbol in FROM_SPOT:
        url = SPOT.format(code=symbol.lower())

        try:
            save(
                symbol, tidy_svg(get(url)), ".svg",
                "spothq/cryptocurrency-icons", "CC0-1.0", url,
                "sembol eşlemesi (ikon setinin kendi kodu)",
            )
        except urllib.error.HTTPError as error:
            failed.append(f"{symbol} (spothq {error.code})")

    print("\ntrustwallet/assets (MIT)")

    for symbol, (path, identity) in FROM_TRUST.items():
        url = TRUST.format(path=path)

        try:
            save(
                symbol, shrink_png(get(url)), ".png",
                "trustwallet/assets", "MIT", url, identity,
            )
        except urllib.error.HTTPError as error:
            failed.append(f"{symbol} (trustwallet {error.code})")

    print("\n0xa3k5/web3icons (MIT)")

    for symbol, (path, identity) in FROM_WEB3.items():
        url = WEB3.format(path=path)

        try:
            save(
                symbol, tidy_svg(get(url)), ".svg", "0xa3k5/web3icons",
                "MIT", url, identity,
            )
        except urllib.error.HTTPError as error:
            failed.append(f"{symbol} (web3icons {error.code})")

    records.sort(key=lambda item: item["symbol"])

    # Uygulamanın okuduğu dizin: hangi sembolün hangi dosyası var.
    index = {item["symbol"]: item["file"] for item in records}

    (OUT / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )

    # Uygulamaya gömülen dizin.
    #
    # Hangi sembolün dosyası olduğu **çalışma anında** bilinmeli
    # ama bunun için bir istek atılmamalı: liste derleme
    # zamanında buraya yazılır. Dosyası olmayan coin baş harf
    # rozetine düşer.
    module = ROOT / "web" / "engine" / "logo-index.js"

    entries = ",\n".join(
        f'        {symbol!r}: {name!r}'.replace("'", '"')
        for symbol, name in sorted(index.items())
    )

    module.write_text(
        "/* ÜRETİLMİŞ DOSYA — elle düzenlemeyin.\n"
        "\n"
        "   tools/fetch_coin_logos.py tarafından yazılır.\n"
        "   Hangi coinin yerel logo dosyası olduğunu söyler;\n"
        "   kaynaklar ve lisanslar web/icons/coins/KAYNAKLAR.md\n"
        "   dosyasında. Dosyası olmayan coin baş harf rozetine\n"
        "   düşer. */\n"
        "\n"
        "(function (root) {\n"
        '    "use strict";\n'
        "\n"
        "    root.SBLogoFiles = {\n"
        f"{entries}\n"
        "    };\n"
        '})(typeof globalThis !== "undefined" ? globalThis : this);\n',
        encoding="utf-8",
    )

    total = sum(item["bytes"] for item in records)

    lines = [
        "# Coin logoları — kaynak ve kullanım koşulları",
        "",
        "Bu dizindeki dosyalar `tools/fetch_coin_logos.py` ile",
        "**geliştirme sırasında** indirildi ve depoya eklendi.",
        "Uygulama çalışırken hiçbir görsel indirmez; APK logoları",
        "çevrimdışı gösterir.",
        "",
        "Logolar ilgili projelerin markalarıdır ve yalnızca o coini",
        "**tanıtmak** için kullanılır. Aşağıdaki setlerin kendi",
        "kullanım koşulları paketlemeye elverir:",
        "",
        "| Set | Lisans | Adres |",
        "| --- | --- | --- |",
        "| spothq/cryptocurrency-icons | CC0 1.0 (kamu malı) |"
        " https://github.com/spothq/cryptocurrency-icons |",
        "| trustwallet/assets | MIT |"
        " https://github.com/trustwallet/assets |",
        "| 0xa3k5/web3icons | MIT |"
        " https://github.com/0xa3k5/web3icons |",
        "",
        f"Toplam {len(records)} dosya, {total // 1024} KiB.",
        "",
        "## Dosyalar",
        "",
        "| Sembol | Dosya | Kaynak | Lisans | Kimlik |",
        "| --- | --- | --- | --- | --- |",
    ]

    for item in records:
        lines.append(
            f"| {item['symbol']} | {item['file']} | {item['source']} "
            f"| {item['license']} | {item['identity']} |"
        )

    if failed:
        lines += [
            "",
            "## İndirilemeyenler",
            "",
            "Bu coinlerde uygulama baş harf rozetine düşer:",
            "",
            ", ".join(failed),
        ]

    (OUT / "KAYNAKLAR.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\ntoplam: {len(records)} dosya, {total // 1024} KiB")

    if failed:
        print("indirilemedi:", ", ".join(failed))

    return 0


if __name__ == "__main__":
    sys.exit(main())
