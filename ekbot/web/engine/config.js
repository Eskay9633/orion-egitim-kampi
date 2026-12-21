/* Uygulama içi yapılandırma — config.py ile aynı varsayılanlar.
   Sunucusuz çalışırken motor bu değerleri kullanır. */

(function (root) {
    "use strict";

    root.SBConfig = {
        binanceBaseUrls: [
            "https://api.binance.com",
            "https://api-gcp.binance.com",
            "https://api1.binance.com",
            "https://api2.binance.com",
            "https://data-api.binance.vision",
        ],

        defaultInterval: "15m",
        candleLimit: 300,
        topLimit: 20,
        // Taramaya girme eşiği. "Listede görünsün mü" sorusudur
        // ve "sinyal üretilsin mi" sorusundan (kural K2,
        // rules.minQuoteVolume) ayrıdır. Tarama geniş, sinyal
        // sıkı: ince piyasadaki coin listede görünür ve "ince"
        // diye işaretlenir, hedef yine de üretilmez.
        scanMinQuoteVolume: 1000000,

        marketCacheSeconds: 5,
        detailCacheSeconds: 45,
        newsCacheSeconds: 600,
        exchangeCacheSeconds: 3600,

        // Çoklu borsa fiyat karşılaştırması (config.py karşılığı)
        quotesEnabled: true,
        quotesTimeout: 1.5,
        quotesCacheSeconds: 5,
        quoteSpreadWarn: 0.35,
        quoteSpreadAlert: 0.90,
        quoteMinSources: 2,

        allowedIntervals: [
            "1m", "3m", "5m", "15m", "30m",
            "1h", "2h", "4h", "6h", "12h", "1d",
        ],

        intervalMinutes: {
            "1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30,
            "1h": 60, "2h": 120, "4h": 240, "6h": 360,
            "12h": 720, "1d": 1440,
        },

        horizonOrder: ["short", "medium", "long"],

        // Giriş bölgesi — "nereden girilir" (config.py karşılığı)
        entryZone: {
            atr: 0.6,
            edge: 0.15,
            margin: 0.001,
        },

        // Veri kalitesi — aykırı baskı ve dayanıklı oynaklık
        // (config.py karşılığı)
        outlierFactor: 4.0,
        outlierWindow: 21,

        dataTrust: {
            stalePenalty: 45.0,
            gapPenalty: 7.0,
            outlierPenalty: 6.0,
            thinPenalty: 20.0,

            // Bozuk satır atıldı: mum ya da derinlik kademesi
            // kendi içinde tutarsız geldi.
            corruptPenalty: 6.0,

            // Çapraz emir defteri: anlık görüntü güvenilmez.
            crossedPenalty: 14.0,
            minCandles: 60,
            quoteSpread: 0.5,
            clockSkewSeconds: 5.0,
        },

        // Piyasa lokomotifi (BTC).
        market: {
            // Korelasyon bunun altındaysa BTC'nin yönü bu coin
            // için bilgi taşımaz; zorlama sinyal üretilmez.
            linkMin: 0.35,

            // BTC hareketi bunun altındaysa yön dayatmıyordur.
            moveMin: 0.4,

            // Baskının tam sayıldığı hareket büyüklüğü (%).
            moveFull: 3.0,

            reference: "BTCUSDT",
            interval: "15m",
            candles: 120,
        },

        // Hedef uzaklığı vadeye göre ölçeklenir (config.py karşılığı)
        targetMinReach: 0.5,
        targetMaxReach: 2.4,
        targetGap: 0.35,

        clockSyncSeconds: 300,

        // Liste satırındaki mini grafik (config.py karşılığı)
        sparkCacheSeconds: 300,
        sparkMaxSymbols: 40,

        // Sinyal defteri (config.py karşılığı)
        journalMaxEntries: 400,
        journalRecent: 90,
        journalTimeline: 24,

        /* Saklanan tavsiye bu kadar süre sonra çıpa olmaktan
           çıkar: bayat bir seçim bugünü bağlamasın. */
        pickMemoryHours: 6,

        /* Arka plan tam analizi: favoriler + bot tavsiyesi.

           Havuz: botun tavsiyesi, favoriler ve ilk 20 yükselen.
           Sıra sıra ilerler — her adımda tek coin.

           Üst sınır istek **hızını** belirlemez; hız adım
           sıklığındadır. Sınır yalnızca tam turun ne kadar
           süreceğini söyler: 24 coin, 10 saniyede bir adımla
           dört dakikada bir tur. */
        sweepMaxSymbols: 24,
        sweepStepSeconds: 10,

        /* Aynı coin bu süre dolmadan hiçbir koşulda yeniden
           analiz edilmez. Asıl ölçü mum kapanışıdır; bu yalnızca
           dakikalık dilim için bir tabandır. */
        sweepMinSeconds: 60,

        /* Piyasa yapısı: fiyatın değeri değil davranışı.
           config.py karşılığı STRUCTURE_* */
        structure: {
            lookback: 90,
            strength: 3,
        },

        /* Likidite süpürmesi: fitille delinip kapanışla geri
           alınan seviye. config.py karşılığı LIQUIDITY_* */
        liquidity: {
            lookback: 60,
            recent: 3,
            depthMin: 0.15,
            depthFull: 0.8,
        },

        // Ödülün riske oranı bu değerin üstündeyse "iyi oran".
        riskRewardGood: 1.5,
        journalMaxEvaluations: 6,

        /* Kağıt üzerinde al-sat: emir göndermez, yalnızca
           hesaplar. config.py karşılığı PAPER_* */
        paper: {
            startBalance: 1000,
            positionFraction: 0.1,
            feeRate: 0.001,
            slippage: 0.0005,
            maxOpen: 5,
            minOrder: 10,
            horizon: "short",
        },

        horizons: {
            short: {
                key: "short",
                title: "Kısa vade",
                interval: "15m",
                horizon: 16,
                lookback: 160,
                orderbook_weight: 1.0,
            },
            medium: {
                key: "medium",
                title: "Orta vade",
                interval: "4h",
                horizon: 12,
                lookback: 200,
                orderbook_weight: 0.45,
            },
            long: {
                key: "long",
                title: "Uzun vade",
                interval: "1d",
                horizon: 10,
                lookback: 240,
                orderbook_weight: 0.15,
            },
        },

        excludedBaseAssets: [
            "USDT", "USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR",
            "TRY", "BRL", "BIDR", "AEUR", "USD1", "RLUSD", "PYUSD",
            "EURI", "XUSD", "USDE", "BFUSD",
        ],

        excludedSuffixes: [
            "UP", "DOWN", "BULL", "BEAR", "3L", "3S", "5L", "5S",
        ],

        rules: {
            minQuoteVolume: 10000000,
            maxSpreadPercent: 0.35,
            minAdx: 18.0,
            minVolumeRatio: 1.05,
            minImbalance: 0.08,
            overextendedPercent: 18.0,
            maxRsi: 78.0,
            minRsi: 22.0,
            minRiskReward: 1.5,
            minConfidence: 55.0,
            minClosedCandles: 60,
            maxGaps: 3,
            signalScore: 62.0,
            dataTrustPass: 70.0,
            quoteSpreadWarn: 0.35,
            quoteSpreadAlert: 0.90,
            quoteMinSources: 2,
        },

        alerts: {
            pumpPercent: 3.0,
            dumpPercent: -3.0,
            volumeRatio: 3.0,
            maxAlerts: 60,
            /* Tarama sıklığı.

               Altmış saniye, uygulama açıkken bakan kullanıcı
               için geç: hedefe değen fiyat bir dakika sonra
               bildiriliyordu. Tur ağa çıkmıyor — piyasa
               anlık görüntüsü ya akıştan ya da beş saniyelik
               önbellekten geliyor — o yüzden sıklaştırmanın
               veri maliyeti yok. Zamanlayıcılar uygulama arka
               plana geçince zaten duruyor. */
            scanSeconds: 20,

            // Uyarı ne kadar durur (config.py karşılığı).
            retentionHours: 24.0,
        },

        newsFeeds: [
            ["CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"],
            ["Cointelegraph", "https://cointelegraph.com/rss"],
            ["Decrypt", "https://decrypt.co/feed"],
            ["CryptoSlate", "https://cryptoslate.com/feed/"],
            ["Bitcoin Magazine", "https://bitcoinmagazine.com/feed"],
            ["The Block", "https://www.theblock.co/rss.xml"],
            [
                "Binance Duyuru",
                "https://www.binance.com/en/support/announcement/rss",
            ],
        ],

        newsLimit: 40,
        analysisBudgetSeconds: 2.5,
        aggTradeLimit: 300,
    };

    // Kendi Binance aynasını kullanmak isteyen ya da testte sahte
    // sunucuya yönlenmek isteyen için tek anahtarlık kapı.
    try {
        const custom =
            typeof localStorage !== "undefined" &&
            localStorage.getItem("signalbot.binance_base");

        if (custom) {
            root.SBConfig.binanceBaseUrls = [custom].concat(
                root.SBConfig.binanceBaseUrls
            );
        }
    } catch (error) {
        /* depolama kapalıysa varsayılanlarla devam */
    }
})(typeof globalThis !== "undefined" ? globalThis : this);
