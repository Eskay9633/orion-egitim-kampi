/* Açık kaynak haber akışı — news/feed.py portu.

   RSS istekleri uygulama içinde native köprüden geçer; tarayıcıda
   CORS engeli olursa haber sessizce boş kalır, analiz etkilenmez. */

(function (root) {
    "use strict";

    const config = root.SBConfig;
    const links = root.SBLinks;

    const POSITIVE_WORDS = [
        "surge", "rally", "soar", "gain", "bull", "record", "high",
        "adoption", "approval", "approved", "partnership", "upgrade",
        "inflow", "inflows", "buy", "boost", "jump", "breakout",
        "launch", "etf", "institutional", "accumulate",
    ];

    const NEGATIVE_WORDS = [
        "crash", "plunge", "drop", "fall", "bear", "hack", "exploit",
        "lawsuit", "sec sues", "ban", "outflow", "outflows",
        "sell-off", "selloff", "liquidation", "liquidations", "dump",
        "fraud", "scam", "warning", "delist", "delisting", "halt",
        "collapse",
    ];

    const cache = {
        at: 0,
        items: [],
        errors: [],
        refreshing: false,
    };

    function stripTags(value) {
        const text = String(value || "").replace(/<[^>]+>/g, " ");

        const decoded = text
            .replace(/&amp;/g, "&")
            .replace(/&lt;/g, "<")
            .replace(/&gt;/g, ">")
            .replace(/&quot;/g, '"')
            .replace(/&#39;/g, "'")
            .replace(/&nbsp;/g, " ");

        return decoded.replace(/\s+/g, " ").trim();
    }

    function classifyTone(title, summary) {
        const text = (title + " " + summary).toLowerCase();

        const positive = POSITIVE_WORDS.filter(
            (word) => text.indexOf(word) !== -1
        ).length;

        const negative = NEGATIVE_WORDS.filter(
            (word) => text.indexOf(word) !== -1
        ).length;

        if (positive > negative) return "positive";
        if (negative > positive) return "danger";

        return "neutral";
    }

    function parseFeed(source, xmlText) {
        if (typeof DOMParser === "undefined") return [];

        const parser = new DOMParser();
        const document = parser.parseFromString(xmlText, "text/xml");

        const items = [];

        const read = (node, tag) => {
            const element = node.getElementsByTagName(tag)[0];
            return element ? element.textContent : "";
        };

        const rssItems = document.getElementsByTagName("item");

        for (let index = 0; index < rssItems.length; index += 1) {
            const node = rssItems[index];

            const title = stripTags(read(node, "title"));
            const link = String(read(node, "link") || "").trim();

            const summary = stripTags(
                read(node, "description") || read(node, "summary")
            );

            const published = Date.parse(
                read(node, "pubDate") || read(node, "published") || ""
            );

            if (title && link) {
                items.push({
                    source: source,
                    title: title,
                    link: link,
                    summary: summary.slice(0, 280),
                    published_at: isNaN(published) ? 0 : published,
                    tone: classifyTone(title, summary),
                });
            }
        }

        const atomItems = document.getElementsByTagName("entry");

        for (let index = 0; index < atomItems.length; index += 1) {
            const node = atomItems[index];

            const title = stripTags(read(node, "title"));

            const linkElement = node.getElementsByTagName("link")[0];

            const link = linkElement
                ? linkElement.getAttribute("href") || ""
                : "";

            const summary = stripTags(
                read(node, "summary") || read(node, "content")
            );

            const published = Date.parse(
                read(node, "published") || read(node, "updated") || ""
            );

            if (title && link) {
                items.push({
                    source: source,
                    title: title,
                    link: link,
                    summary: summary.slice(0, 280),
                    published_at: isNaN(published) ? 0 : published,
                    tone: classifyTone(title, summary),
                });
            }
        }

        // Başlıklar İngilizce gelir; arayüz Türkçedir. Etiket ve
        // çeviri burada eklenir, orijinal başlık korunur.
        return items.map((item) => root.SBTranslate.localize(item));
    }

    async function refresh() {
        if (cache.refreshing) return;

        cache.refreshing = true;

        const collected = [];
        const errors = [];

        await Promise.all(
            config.newsFeeds.map(async (feed) => {
                try {
                    const text = await root.SBBinance.relayText(feed[1]);
                    collected.push.apply(
                        collected,
                        parseFeed(feed[0], text)
                    );
                } catch (error) {
                    errors.push(feed[0] + ": " + error.message);
                }
            })
        );

        const seen = {};
        const unique = [];

        collected
            .sort((a, b) => b.published_at - a.published_at)
            .forEach((item) => {
                const key = item.title.toLowerCase().slice(0, 90);

                if (seen[key]) return;

                seen[key] = true;
                unique.push(item);
            });

        if (unique.length || !cache.items.length) {
            cache.items = unique;
            cache.at = Date.now();
        }

        cache.errors = errors;
        cache.refreshing = false;
    }

    function snapshot() {
        if (Date.now() - cache.at >= config.newsCacheSeconds * 1000) {
            refresh();
        }

        return {
            items: cache.items.slice(),
            errors: cache.errors.slice(),
            updated_at: cache.at,
            ready: cache.items.length > 0,
        };
    }

    function matchesCoin(item, keywords) {
        const text = (item.title + " " + item.summary).toLowerCase();

        return keywords.some((keyword) => {
            const lowered = keyword.toLowerCase();

            if (keyword.length <= 5) {
                const pattern = new RegExp(
                    "(^|[^a-z0-9])" +
                        lowered.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") +
                        "($|[^a-z0-9])"
                );

                return pattern.test(text);
            }

            return text.indexOf(lowered) !== -1;
        });
    }

    function sentimentSummary(items) {
        if (!items.length) {
            return {
                tone: "neutral",
                label: "Haber akışı sakin",
                positive: 0,
                negative: 0,
                total: 0,
            };
        }

        const positive = items.filter(
            (item) => item.tone === "positive"
        ).length;

        const negative = items.filter(
            (item) => item.tone === "danger"
        ).length;

        let tone = "neutral";
        let label = "Haber akışı dengeli";

        if (positive > negative * 1.5 && positive >= 2) {
            tone = "positive";
            label = "Haber akışı olumlu";
        } else if (negative > positive * 1.5 && negative >= 2) {
            tone = "danger";
            label = "Haber akışı olumsuz";
        }

        return {
            tone: tone,
            label: label,
            positive: positive,
            negative: negative,
            total: items.length,
        };
    }

    function coinNews(baseAsset, limit) {
        limit = limit || 12;

        const data = snapshot();
        const keywords = links.coinKeywords(baseAsset);

        const matched = data.items.filter((item) =>
            matchesCoin(item, keywords)
        );

        const general = matched.length ? [] : data.items.slice(0, limit);

        return {
            base_asset: String(baseAsset || "").toUpperCase(),
            keywords: keywords,
            items: matched.slice(0, limit),
            general: general,
            errors: data.errors,
            updated_at: data.updated_at,
            sentiment: sentimentSummary(
                matched.length ? matched : general
            ),
        };
    }

    function feed(symbol) {
        if (symbol) {
            const base = String(symbol).toUpperCase().replace(/USDT$/, "");
            return Object.assign({ symbol: symbol }, coinNews(base));
        }

        const data = snapshot();

        return {
            items: data.items.slice(0, config.newsLimit),
            errors: data.errors,
            updated_at: data.updated_at,
            ready: data.ready,
            sources: config.newsFeeds.map((item) => item[0]),
            sentiment: sentimentSummary(data.items),
        };
    }

    root.SBNews = {
        parseFeed: parseFeed,
        classifyTone: classifyTone,
        matchesCoin: matchesCoin,
        sentimentSummary: sentimentSummary,
        snapshot: snapshot,
        refresh: refresh,
        coinNews: coinNews,
        feed: feed,
        cache: cache,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
