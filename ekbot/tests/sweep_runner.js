/* Tarama havuzu yardımcısı.

   `buildSweepPool` saf bir fonksiyondur ama api.js tarayıcı
   dünyasında yaşar; burada en küçük taklitlerle yüklenir ve
   yalnızca havuz kurulumu ölçülür. */

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ENGINE = path.join(__dirname, "..", "web", "engine");

const context = {
    console: console,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout,
    setInterval: () => 0,
    clearInterval: () => {},
    fetch: async () => ({ ok: false, json: async () => ({}) }),
    WebSocket: function () {
        this.close = () => {};
    },
    localStorage: {
        data: {},
        getItem(key) {
            return this.data[key] === undefined ? null : this.data[key];
        },
        setItem(key, value) {
            this.data[key] = String(value);
        },
        removeItem(key) {
            delete this.data[key];
        },
    },
    navigator: { onLine: true },
    location: { hostname: "signalbot.local" },
};

context.globalThis = context;
context.window = context;

vm.createContext(context);

[
    "format.js",
    "config.js",
    "clock.js",
    "indicators.js",
    "quality.js",
    "patterns.js",
    "forecast.js",
    "links.js",
    "rules.js",
    "binance.js",
    "stream.js",
    "futures.js",
    "tape.js",
    "picks.js",
    "quotes.js",
    "timeframes.js",
    "journal.js",
    "notify.js",
    "lexicon.js",
    "translate.js",
    "news.js",
    "api.js",
].forEach((name) => {
    vm.runInContext(
        fs.readFileSync(path.join(ENGINE, name), "utf8"),
        context,
        name
    );
});

const request = JSON.parse(fs.readFileSync(0, "utf8"));

process.stdout.write(
    JSON.stringify({
        pool: context.SBApi.buildSweepPool(
            request.picks || null,
            request.watchlist || [],
            request.gainers || [],
            request.limit
        ),
        limit: context.SBConfig.sweepMaxSymbols,
        step: context.SBConfig.sweepStepSeconds,
        floor: context.SBConfig.sweepMinSeconds,
        intervalMinutes:
            context.SBConfig.intervalMinutes[
                context.SBConfig.defaultInterval
            ],
        favorites_from_map: (request.tickerMap
            ? Object.keys(request.tickerMap).map(
                  (symbol) => request.tickerMap[symbol]
              )
            : []
        )
            .filter((item) =>
                (request.watchlist || [])
                    .map((s) => String(s).toUpperCase())
                    .includes(item.symbol)
            )
            .map((item) => item.symbol),
        favorites: context.SBApi.favoriteTickers(
            request.tickers || [],
            request.watchlist || []
        ).map((item) => item.symbol),
        due: (request.due || []).map((item) =>
            context.SBApi.sweepDue(
                item.last || 0,
                item.lastClose || 0,
                item.at,
                item.closed === undefined
                    ? context.SBApi.lastClosedOpen(item.at)
                    : item.closed
            )
        ),
    })
);
