/* Coin başına dış kaynak bağlantıları — news/links.py portu. */

(function (root) {
    "use strict";

    const COIN_SLUGS = {
        BTC: "bitcoin", ETH: "ethereum", BNB: "bnb", SOL: "solana",
        XRP: "xrp", ADA: "cardano", DOGE: "dogecoin", TRX: "tron",
        AVAX: "avalanche", LINK: "chainlink", DOT: "polkadot",
        MATIC: "polygon", POL: "polygon-ecosystem-token",
        TON: "toncoin", SHIB: "shiba-inu", LTC: "litecoin",
        BCH: "bitcoin-cash", UNI: "uniswap", NEAR: "near-protocol",
        APT: "aptos", ICP: "internet-computer", ETC: "ethereum-classic",
        XLM: "stellar", FIL: "filecoin", ATOM: "cosmos", HBAR: "hedera",
        ARB: "arbitrum", OP: "optimism", SUI: "sui", SEI: "sei",
        INJ: "injective", TIA: "celestia", RNDR: "render-token",
        RENDER: "render", IMX: "immutable-x", AAVE: "aave",
        MKR: "maker", GRT: "the-graph", SAND: "the-sandbox",
        MANA: "decentraland", AXS: "axie-infinity", FTM: "fantom",
        ALGO: "algorand", VET: "vechain", PEPE: "pepe",
        WIF: "dogwifhat", BONK: "bonk1", FLOKI: "floki-inu",
        JUP: "jupiter-ag", PYTH: "pyth-network", WLD: "worldcoin-org",
        ORDI: "ordi", STX: "stacks", RUNE: "thorchain",
        EGLD: "elrond-egld", THETA: "theta-network", FET: "fetch-ai",
        CRV: "curve-dao-token", LDO: "lido-dao", ENA: "ethena",
        ONDO: "ondo-finance",
    };

    const COIN_NAMES = {
        BTC: "Bitcoin", ETH: "Ethereum", BNB: "Binance Coin",
        SOL: "Solana", XRP: "Ripple", ADA: "Cardano",
        DOGE: "Dogecoin", TRX: "Tron", AVAX: "Avalanche",
        LINK: "Chainlink", DOT: "Polkadot", MATIC: "Polygon",
        POL: "Polygon", TON: "Toncoin", SHIB: "Shiba Inu",
        LTC: "Litecoin", BCH: "Bitcoin Cash", UNI: "Uniswap",
        NEAR: "Near", APT: "Aptos", XLM: "Stellar", FIL: "Filecoin",
        ATOM: "Cosmos", HBAR: "Hedera", ARB: "Arbitrum",
        OP: "Optimism", SUI: "Sui", SEI: "Sei", INJ: "Injective",
        TIA: "Celestia", PEPE: "Pepe", WIF: "dogwifhat",
        BONK: "Bonk", AAVE: "Aave", MKR: "Maker", GRT: "The Graph",
        ENA: "Ethena", ONDO: "Ondo",
    };

    function coinKeywords(baseAsset) {
        const upper = String(baseAsset || "").toUpperCase();
        const keywords = [upper];

        if (COIN_NAMES[upper]) keywords.push(COIN_NAMES[upper]);

        if (COIN_SLUGS[upper]) {
            keywords.push(COIN_SLUGS[upper].replace(/-/g, " "));
        }

        return keywords;
    }

    function externalLinks(symbol, baseAsset) {
        const upperSymbol = String(symbol || "").toUpperCase();
        const upperBase = String(baseAsset || "").toUpperCase();

        const slug = COIN_SLUGS[upperBase];

        return {
            binance:
                "https://www.binance.com/en/trade/" +
                upperBase +
                "_USDT",
            binance_spot:
                "https://www.binance.com/en/trade/" +
                upperBase +
                "_USDT?type=spot",
            tradingview:
                "https://www.tradingview.com/chart/?symbol=BINANCE%3A" +
                upperSymbol,
            tradingview_symbol: "BINANCE:" + upperSymbol,
            coinmarketcap: slug
                ? "https://coinmarketcap.com/currencies/" + slug + "/"
                : "https://coinmarketcap.com/search/?q=" + upperBase,
            coingecko:
                "https://www.coingecko.com/en/search?query=" + upperBase,
        };
    }

    root.SBLinks = {
        coinKeywords: coinKeywords,
        externalLinks: externalLinks,
        COIN_SLUGS: COIN_SLUGS,
        COIN_NAMES: COIN_NAMES,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
