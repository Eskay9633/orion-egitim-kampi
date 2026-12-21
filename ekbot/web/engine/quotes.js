/* Çoklu borsa fiyat karşılaştırması — signals/quotes.py ve
   market/exchanges.py portu.

   Binance Global birincil kaynaktır; diğer borsalar yalnızca
   "bu fiyat piyasa geneli mi, tek borsaya özgü bir sapma mı"
   sorusunu yanıtlar. Yanıt vermeyen borsa sessizce atlanır. */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;
    const settings = root.SBConfig;

    const REFERENCE = "binance";

    const EXCHANGES = [
        {
            key: "binance",
            name: "Binance Global",
            short: "Binance",
            base: "https://api.binance.com",
            path: "/api/v3/ticker/price",
            format: "JOINED",
            param: "symbol",
            field: ["price"],
            color: "#f0b90b",
            mark: "B",
        },
        {
            key: "okx",
            name: "OKX",
            short: "OKX",
            base: "https://www.okx.com",
            path: "/api/v5/market/ticker",
            format: "DASH",
            param: "instId",
            field: ["data", 0, "last"],
            color: "#1f2937",
            mark: "O",
        },
        {
            key: "bybit",
            name: "Bybit",
            short: "Bybit",
            base: "https://api.bybit.com",
            path: "/v5/market/tickers",
            format: "JOINED",
            param: "symbol",
            extra: { category: "spot" },
            field: ["result", "list", 0, "lastPrice"],
            color: "#f7a600",
            mark: "Y",
        },
        {
            key: "kucoin",
            name: "KuCoin",
            short: "KuCoin",
            base: "https://api.kucoin.com",
            path: "/api/v1/market/orderbook/level1",
            format: "DASH",
            param: "symbol",
            field: ["data", "price"],
            color: "#24ae8f",
            mark: "K",
        },
        {
            key: "mexc",
            name: "MEXC",
            short: "MEXC",
            base: "https://api.mexc.com",
            path: "/api/v3/ticker/price",
            format: "JOINED",
            param: "symbol",
            field: ["price"],
            color: "#1972f5",
            mark: "M",
        },
        {
            key: "gate",
            name: "Gate.io",
            short: "Gate",
            base: "https://api.gateio.ws",
            path: "/api/v4/spot/tickers",
            format: "UNDERSCORE",
            param: "currency_pair",
            field: [0, "last"],
            color: "#2354e6",
            mark: "G",
        },
    ];

    // ----------------------------------------------------------
    // Yorum — Python ile birebir aynı
    // ----------------------------------------------------------

    function unavailable(reason) {
        return {
            available: false,
            reference: REFERENCE,
            reference_price: 0,
            quotes: [],
            sources: 0,
            spread_percent: 0,
            premium_percent: 0,
            label: "TEK KAYNAK",
            tone: "neutral",
            reason: reason,
            notes: [],
        };
    }

    function cleanRows(rows) {
        const cleaned = [];
        const seen = {};

        (rows || []).forEach((row) => {
            const key = String(row.exchange || "").trim().toLowerCase();

            if (!key || seen[key]) return;

            const price = Number(row.price);

            if (!isFinite(price) || price <= 0) return;

            seen[key] = true;

            cleaned.push({
                exchange: key,
                name: String(row.name === undefined ? key : row.name),
                price: price,
            });
        });

        return cleaned;
    }

    function build(rows) {
        const cleaned = cleanRows(rows);

        const referenceRow = cleaned.filter(
            (row) => row.exchange === REFERENCE
        )[0];

        if (!referenceRow) {
            return unavailable("Binance fiyatı okunamadı.");
        }

        const minSources = Math.max(settings.quoteMinSources, 2);

        if (cleaned.length < minSources) {
            return unavailable(
                "Karşılaştırma için yeterli borsa yanıt vermedi."
            );
        }

        const referencePrice = referenceRow.price;

        const quotes = cleaned.map((row) => ({
            exchange: row.exchange,
            name: row.name,
            price: row.price,
            diff_percent:
                ((row.price - referencePrice) / referencePrice) * 100,
            is_reference: row.exchange === REFERENCE,
        }));

        // Binance her zaman başta; gerisi fiyata göre yüksekten düşüğe.
        quotes.sort((left, right) => {
            const leftRank = left.is_reference ? 0 : 1;
            const rightRank = right.is_reference ? 0 : 1;

            if (leftRank !== rightRank) return leftRank - rightRank;

            return right.price - left.price;
        });

        const prices = cleaned.map((row) => row.price);
        const lowest = Math.min.apply(null, prices);
        const highest = Math.max.apply(null, prices);

        const spread =
            lowest > 0 ? ((highest - lowest) / lowest) * 100 : 0;

        const others = cleaned
            .filter((row) => row.exchange !== REFERENCE)
            .map((row) => row.price);

        const averageOther =
            others.reduce((total, value) => total + value, 0) /
            others.length;

        const premium =
            averageOther > 0
                ? ((referencePrice - averageOther) / averageOther) * 100
                : 0;

        const notes = [];

        let label;
        let tone;

        if (spread >= settings.quoteSpreadAlert) {
            label = "AYRIŞMA VAR";
            tone = "danger";
            notes.push(
                "Borsalar arası fark %" +
                    fixed(spread, 2) +
                    " — bu kadar açık fark tek borsada likidite " +
                    "sorunu ya da yürüyen bir oyun anlamına gelir."
            );
        } else if (spread >= settings.quoteSpreadWarn) {
            label = "HAFİF AYRIŞMA";
            tone = "neutral";
            notes.push(
                "Borsalar arası fark %" +
                    fixed(spread, 2) +
                    " — normalin üstünde, hareket henüz her yere " +
                    "yayılmamış."
            );
        } else {
            label = "BORSALAR UYUMLU";
            tone = "positive";
            notes.push(
                "Borsalar arası fark %" +
                    fixed(spread, 2) +
                    " — fiyat piyasa geneliyle uyumlu."
            );
        }

        if (Math.abs(premium) >= settings.quoteSpreadWarn) {
            const direction = premium > 0 ? "üstünde" : "altında";

            notes.push(
                "Binance, diğer borsaların ortalamasının %" +
                    fixed(Math.abs(premium), 2) +
                    " " +
                    direction +
                    "."
            );
        }

        return {
            available: true,
            reference: REFERENCE,
            reference_price: referencePrice,
            quotes: quotes,
            sources: cleaned.length,
            spread_percent: spread,
            premium_percent: premium,
            label: label,
            tone: tone,
            reason: "",
            notes: notes,
        };
    }

    // ----------------------------------------------------------
    // Ağ — market/exchanges.py karşılığı
    // ----------------------------------------------------------

    function splitSymbol(symbol) {
        symbol = symbol.toUpperCase();

        const quotes = ["USDT", "USDC", "FDUSD", "TRY", "BTC", "ETH"];

        for (let index = 0; index < quotes.length; index += 1) {
            const quote = quotes[index];

            if (
                symbol.length > quote.length &&
                symbol.slice(-quote.length) === quote
            ) {
                return [symbol.slice(0, -quote.length), quote];
            }
        }

        return [symbol, ""];
    }

    function formatSymbol(symbol, style) {
        const parts = splitSymbol(symbol);
        const base = parts[0];
        const quote = parts[1];

        if (!quote) return symbol.toUpperCase();

        if (style === "DASH") return base + "-" + quote;
        if (style === "UNDERSCORE") return base + "_" + quote;

        return base + quote;
    }

    function dig(payload, field) {
        let current = payload;

        for (let index = 0; index < field.length; index += 1) {
            const step = field[index];

            if (typeof step === "number") {
                if (!Array.isArray(current) || current.length <= step) {
                    return null;
                }

                current = current[step];
            } else {
                if (
                    current === null ||
                    typeof current !== "object" ||
                    current[step] === undefined
                ) {
                    return null;
                }

                current = current[step];
            }
        }

        return current;
    }

    async function fetchPrice(exchange, symbol, relay) {
        const params = Object.assign({}, exchange.extra || {});
        params[exchange.param] = formatSymbol(symbol, exchange.format);

        const query = new URLSearchParams(params).toString();
        const url = exchange.base + exchange.path + "?" + query;

        try {
            const payload = await relay(url);
            const raw = dig(payload, exchange.field);

            if (raw === null) return null;

            const price = Number(raw);

            if (!isFinite(price) || price <= 0) return null;

            return {
                exchange: exchange.key,
                name: exchange.name,
                short: exchange.short,
                price: price,
                color: exchange.color,
                mark: exchange.mark,
            };
        } catch (error) {
            // Yanıt vermeyen borsa analizi durdurmaz.
            return null;
        }
    }

    async function collect(symbol, relay) {
        if (!settings.quotesEnabled) return [];

        const results = await Promise.all(
            EXCHANGES.map((exchange) =>
                fetchPrice(exchange, symbol, relay)
            )
        );

        return results.filter((row) => row);
    }

    function catalog() {
        return EXCHANGES.map((exchange) => ({
            key: exchange.key,
            name: exchange.name,
            short: exchange.short,
            color: exchange.color,
            mark: exchange.mark,
        }));
    }

    root.SBQuotes = {
        build: build,
        collect: collect,
        catalog: catalog,
        formatSymbol: formatSymbol,
        splitSymbol: splitSymbol,
        exchanges: EXCHANGES,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
