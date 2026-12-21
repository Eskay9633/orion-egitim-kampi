"""Coin başına dış kaynak bağlantıları.

Ana veri kaynağı Binance Global'dir; CoinMarketCap ve TradingView
doğrulama ve derinlemesine inceleme için açılır.
"""

from __future__ import annotations

# CoinMarketCap sayfa adları sembolden her zaman türetilemediği
# için sık kullanılanlar burada eşlenir. Listede olmayan coin
# için arama bağlantısı kullanılır.
COIN_SLUGS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "BNB": "bnb",
    "SOL": "solana",
    "XRP": "xrp",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "TRX": "tron",
    "AVAX": "avalanche",
    "LINK": "chainlink",
    "DOT": "polkadot",
    "MATIC": "polygon",
    "POL": "polygon-ecosystem-token",
    "TON": "toncoin",
    "SHIB": "shiba-inu",
    "LTC": "litecoin",
    "BCH": "bitcoin-cash",
    "UNI": "uniswap",
    "NEAR": "near-protocol",
    "APT": "aptos",
    "ICP": "internet-computer",
    "ETC": "ethereum-classic",
    "XLM": "stellar",
    "FIL": "filecoin",
    "ATOM": "cosmos",
    "HBAR": "hedera",
    "ARB": "arbitrum",
    "OP": "optimism",
    "SUI": "sui",
    "SEI": "sei",
    "INJ": "injective",
    "TIA": "celestia",
    "RNDR": "render-token",
    "RENDER": "render",
    "IMX": "immutable-x",
    "AAVE": "aave",
    "MKR": "maker",
    "GRT": "the-graph",
    "SAND": "the-sandbox",
    "MANA": "decentraland",
    "AXS": "axie-infinity",
    "FTM": "fantom",
    "ALGO": "algorand",
    "VET": "vechain",
    "PEPE": "pepe",
    "WIF": "dogwifhat",
    "BONK": "bonk1",
    "FLOKI": "floki-inu",
    "JUP": "jupiter-ag",
    "PYTH": "pyth-network",
    "WLD": "worldcoin-org",
    "ORDI": "ordi",
    "STX": "stacks",
    "RUNE": "thorchain",
    "EGLD": "elrond-egld",
    "THETA": "theta-network",
    "FET": "fetch-ai",
    "CRV": "curve-dao-token",
    "LDO": "lido-dao",
    "ENA": "ethena",
    "ONDO": "ondo-finance",
}

# Haber eşleştirmesinde kullanılan tam adlar.
COIN_NAMES = {
    "BTC": "Bitcoin",
    "ETH": "Ethereum",
    "BNB": "Binance Coin",
    "SOL": "Solana",
    "XRP": "Ripple",
    "ADA": "Cardano",
    "DOGE": "Dogecoin",
    "TRX": "Tron",
    "AVAX": "Avalanche",
    "LINK": "Chainlink",
    "DOT": "Polkadot",
    "MATIC": "Polygon",
    "POL": "Polygon",
    "TON": "Toncoin",
    "SHIB": "Shiba Inu",
    "LTC": "Litecoin",
    "BCH": "Bitcoin Cash",
    "UNI": "Uniswap",
    "NEAR": "Near",
    "APT": "Aptos",
    "XLM": "Stellar",
    "FIL": "Filecoin",
    "ATOM": "Cosmos",
    "HBAR": "Hedera",
    "ARB": "Arbitrum",
    "OP": "Optimism",
    "SUI": "Sui",
    "SEI": "Sei",
    "INJ": "Injective",
    "TIA": "Celestia",
    "PEPE": "Pepe",
    "WIF": "dogwifhat",
    "BONK": "Bonk",
    "AAVE": "Aave",
    "MKR": "Maker",
    "GRT": "The Graph",
    "ENA": "Ethena",
    "ONDO": "Ondo",
}


def coin_keywords(base_asset: str) -> list[str]:
    base_asset = base_asset.upper()

    keywords = [base_asset]

    name = COIN_NAMES.get(base_asset)

    if name:
        keywords.append(name)

    slug = COIN_SLUGS.get(base_asset)

    if slug:
        keywords.append(slug.replace("-", " "))

    return keywords


def external_links(symbol: str, base_asset: str) -> dict:
    symbol = symbol.upper()
    base_asset = base_asset.upper()

    slug = COIN_SLUGS.get(base_asset)

    coinmarketcap = (
        f"https://coinmarketcap.com/currencies/{slug}/"
        if slug
        else f"https://coinmarketcap.com/search/?q={base_asset}"
    )

    return {
        "binance": f"https://www.binance.com/en/trade/{base_asset}_USDT",
        "binance_spot": (
            f"https://www.binance.com/en/trade/{base_asset}_USDT"
            "?type=spot"
        ),
        "tradingview": (
            f"https://www.tradingview.com/chart/?symbol=BINANCE%3A{symbol}"
        ),
        "tradingview_symbol": f"BINANCE:{symbol}",
        "coinmarketcap": coinmarketcap,
        "coingecko": f"https://www.coingecko.com/en/search?query={base_asset}",
    }
