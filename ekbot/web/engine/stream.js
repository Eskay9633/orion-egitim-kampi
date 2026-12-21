/* Binance canlı akış katmanı (WebSocket).

   REST ile her birkaç saniyede bir sorgu yerine, borsa veriyi
   değiştikçe kendisi gönderir:

     !ticker@arr        tüm paritelerin 24s özeti (saniyede bir)
     <sembol>@kline_1m  oluşmakta olan mum
     <sembol>@depth20   emir defteri ilk 20 seviye
     <sembol>@aggTrade  gerçekleşen işlemler

   Böylece gecikme kalkar, veri ve pil tüketimi düşer. Bağlantı
   kurulamazsa arayüz REST'e geri döner. */

(function (root) {
    "use strict";

    const config = root.SBConfig;

    const BASE_URLS = [
        "wss://stream.binance.com:9443",
        "wss://stream.binance.com:443",
        "wss://data-stream.binance.vision",
    ];

    const RECONNECT_MIN_MS = 1500;
    const RECONNECT_MAX_MS = 30000;

    function isSupported() {
        return typeof WebSocket !== "undefined";
    }

    function buildStreamUrl(streams, baseIndex) {
        const base = BASE_URLS[
            Math.abs(baseIndex || 0) % BASE_URLS.length
        ];

        if (streams.length === 1) {
            return base + "/ws/" + streams[0];
        }

        return base + "/stream?streams=" + streams.join("/");
    }

    /** Ham mesajı, tek akış ya da birleşik akış farkını gizleyerek verir. */
    function unwrap(message) {
        if (!message) return null;

        if (message.stream && message.data) {
            return { stream: message.stream, data: message.data };
        }

        if (message.e) {
            return { stream: "", data: message };
        }

        // !ticker@arr tek akışta dizi gönderir.
        if (Array.isArray(message)) {
            return { stream: "!ticker@arr", data: message };
        }

        return null;
    }

    // ------------------------------------------------------------
    // Dönüştürücüler — saf fonksiyonlar, test edilebilir
    // ------------------------------------------------------------

    /** 24 saatlik özet mesajını iç ticker biçimine çevirir. */
    function tickerFromStream(row, meta) {
        const price = Number(row.c);
        const high = Number(row.h);
        const low = Number(row.l);
        const span = high - low;

        return {
            symbol: row.s,
            base_asset: meta
                ? meta.base_asset
                : String(row.s).replace(/USDT$/, ""),
            price: price,
            change_percent: Number(row.P),
            price_change: Number(row.p),
            open: Number(row.o),
            high: high,
            low: low,
            range_position: span > 0 ? (price - low) / span : 0.5,
            volume: Number(row.v),
            quote_volume: Number(row.q),
            trade_count: Number(row.n || 0),
            price_precision: meta ? meta.price_precision : 6,
        };
    }

    /** Mum mesajını iç mum biçimine çevirir. */
    function candleFromStream(message) {
        const candle = message.k || message;

        return {
            open_time: Number(candle.t),
            open: Number(candle.o),
            high: Number(candle.h),
            low: Number(candle.l),
            close: Number(candle.c),
            volume: Number(candle.v),
            close_time: Number(candle.T),
            quote_volume: Number(candle.q),
            trade_count: Number(candle.n || 0),
            taker_buy_base: Number(candle.V || 0),
            taker_buy_quote: Number(candle.Q || 0),
            closed: Boolean(candle.x),
        };
    }

    /** Derinlik mesajını emir defteri özetine çevirir. */
    function orderBookFromStream(message, summarize) {
        const convert = (rows) =>
            (rows || []).map((row) => ({
                price: Number(row[0]),
                quantity: Number(row[1]),
                value: Number(row[0]) * Number(row[1]),
            }));

        return summarize(
            convert(message.bids || message.b),
            convert(message.asks || message.a)
        );
    }

    /**
     * Gerçekleşen işlemlerden alıcı baskısı.
     *
     * aggTrade akışında `m` alanı "alıcı maker mı" demektir:
     * true ise satış tarafı agresif.
     */
    function tradeFromStream(message) {
        const price = Number(message.p);
        const quantity = Number(message.q);

        return {
            id: message.a,
            price: price,
            quantity: quantity,
            quote_value: price * quantity,
            time: Number(message.T),
            buyer_is_maker: Boolean(message.m),
            side: message.m ? "sell" : "buy",
        };
    }

    /** Yeni mumu listeye ekler ya da sonuncuyu günceller. */
    function mergeCandle(candles, candle) {
        if (!candles.length) return [candle];

        const last = candles[candles.length - 1];

        if (last.open_time === candle.open_time) {
            candles[candles.length - 1] = candle;
            return candles;
        }

        if (candle.open_time > last.open_time) {
            candles.push(candle);

            if (candles.length > 400) candles.shift();
        }

        return candles;
    }

    // ------------------------------------------------------------
    // Bağlantı
    // ------------------------------------------------------------

    function createConnection(streams, onMessage, onStatus) {
        let socket = null;
        let attempt = 0;
        let closed = false;
        let timer = null;

        function status(state, detail) {
            if (onStatus) onStatus(state, detail);
        }

        function connect() {
            if (closed || !isSupported()) return;

            const url = buildStreamUrl(streams, attempt);

            try {
                socket = new WebSocket(url);
            } catch (error) {
                schedule();
                return;
            }

            socket.onopen = function () {
                attempt = 0;
                status("open", url);
            };

            socket.onmessage = function (event) {
                let payload;

                try {
                    payload = JSON.parse(event.data);
                } catch (error) {
                    return;
                }

                const message = unwrap(payload);

                if (message) onMessage(message);
            };

            socket.onclose = function () {
                if (closed) return;

                status("closed", "");
                schedule();
            };

            socket.onerror = function () {
                status("error", "");

                try {
                    socket.close();
                } catch (error) {
                    /* zaten kapalı olabilir */
                }
            };
        }

        function schedule() {
            if (closed) return;

            attempt += 1;

            const delay = Math.min(
                RECONNECT_MIN_MS * Math.pow(1.7, attempt - 1),
                RECONNECT_MAX_MS
            );

            clearTimeout(timer);
            timer = setTimeout(connect, delay);
        }

        connect();

        return {
            close: function () {
                closed = true;
                clearTimeout(timer);

                if (socket) {
                    try {
                        socket.close();
                    } catch (error) {
                        /* önemsiz */
                    }
                }
            },
            isOpen: function () {
                return Boolean(
                    socket && socket.readyState === 1
                );
            },
        };
    }

    root.SBStream = {
        isSupported: isSupported,
        buildStreamUrl: buildStreamUrl,
        unwrap: unwrap,
        tickerFromStream: tickerFromStream,
        candleFromStream: candleFromStream,
        orderBookFromStream: orderBookFromStream,
        tradeFromStream: tradeFromStream,
        mergeCandle: mergeCandle,
        createConnection: createConnection,
        BASE_URLS: BASE_URLS,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
