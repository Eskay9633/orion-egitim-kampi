/* Grafik aralığı sadece ekrana aittir. Analiz, bildirim ve tahmin
   vadeleri için motor kendi kapanmış mumlarını kullanmaya devam eder. */
(function (root) {
    "use strict";
    const intervals = {
        "1m":"1 dk", "2m":"2 dk", "5m":"5 dk", "10m":"10 dk", "15m":"15 dk",
        "30m":"30 dk", "1h":"60 dk", "2h":"2 saat", "4h":"4 saat", "1d":"24 saat"
    };
    function source(key) {
        return key === "2m" ? "1m" : key === "10m" ? "5m" : key;
    }
    // UTC sınırları. Aynı açık mumun yeni sürümü eskisinin yerine geçer.
    // Eksik ilk yarı veya arada boşluk varsa sahte kapanış üretilmez.
    function series(key, rows, now = Date.now()) {
        if (source(key) === key) return rows.slice(-240);
        const step = key === "2m" ? 60000 : 300000;
        const out = [];
        for (let i = 0; i < rows.length; i++) {
            const a = rows[i], b = rows[i + 1];
            if (a.open_time % (2 * step)) continue;
            if (b && b.open_time !== a.open_time + step) continue;
            const end = a.open_time + 2 * step - 1;
            if (!b && end < now) continue;
            const bar = {...a, close_time:end, closed:!!b && (b.closed ?? end < now)};
            if (b) {
                bar.close = b.close;
                bar.high = Math.max(a.high,b.high);
                bar.low = Math.min(a.low,b.low);
                for (const field of ["volume","quote_volume","trade_count","taker_buy_base","taker_buy_quote"]) {
                    if (a[field] != null && b[field] != null) bar[field] = Number(a[field]) + Number(b[field]);
                }
            }
            out.push(bar);
        }
        return out.slice(-240);
    }
    function merge(data, key, rows, reset = false) {
        if (!reset && data.interval !== key) return;
        const byTime = new Map();
        if (!reset) for (const r of data.sourceRows || []) byTime.set(r.open_time,r);
        for (const r of rows) byTime.set(r.open_time,r);
        const raw = Array.from(byTime.values()).sort((a,b)=>a.open_time-b.open_time).slice(-480);
        data.interval = key;
        data.sourceRows = raw;
        data.candles = series(key,raw);
    }
    root.EkChart = {intervals, source, series, merge};
})(typeof window === "undefined" ? globalThis : window);
