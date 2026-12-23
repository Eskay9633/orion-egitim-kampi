/* Coin simgeleri — uygulamanın **içinde** çizilir.

   Depo kuralı: "Borsa rozetleri uygulamanın içinde SVG olarak
   çizilir; logo ya da başka görsel dışarıdan indirilmez" ve
   "APK tek başına çalışır". Coin simgeleri de aynı kurala
   uyar: hiçbir görsel ağdan çekilmez, CDN kullanılmaz, gizli
   anahtar gerekmez. Liste kayarken indirilecek bir şey
   olmadığı için tekrar indirme ya da yavaşlama da olmaz.

   logo-index.js, çevrimdışı simgeyi baz varlık koduyla bulur.
   Orion'da seçilmiş simgeler korunur, diğerleri katalogdan yenilenir.
   İki kaynak da yoksa okunabilir bir harf rozeti kalır.

   Eşleme **Binance'in baz varlık kodu** üzerinden yapılır
   (BTCUSDT -> BTC). Aynı sembolü taşıyan farklı ağlardaki
   coinler karışmasın diye anahtar borsanın kendi künyesinden
   gelir; uydurma bir eşleme yapılmaz. Tanınmayan bir kod
   sessizce baş harf rozetine düşer.

   Orion içinde (2026-12-23) üçüncü katman: Orion'un kendi
   katalogu `install(entries)` ile yüklenir ve simgeyi
   **cihazdaki yerel kopyadan** (`/__logo/KOD`) okur; ağ ve
   disk işi Orion'daki EkCatalog'dadır, bu dosya ağa çıkmaz.
   Tek başına EK BOT'ta ve tarayıcıda `install` çağrılmaz,
   yukarıdaki iki katman aynen geçerlidir. */

(function (root) {
    "use strict";

    /* Marka renkleri. Yalnızca gerçekten bilinen renkler
       yazılır; bilinmeyen coin nötr griye düşer. */
    var BRAND = {
        BTC: "#f7931a",
        ETH: "#627eea",
        USDT: "#26a17b",
        USDC: "#2775ca",
        BNB: "#f0b90b",
        XRP: "#23292f",
        SOL: "#9945ff",
        ADA: "#0033ad",
        DOGE: "#c2a633",
        TRX: "#eb0029",
        TON: "#0098ea",
        LINK: "#2a5ada",
        MATIC: "#8247e5",
        POL: "#8247e5",
        DOT: "#e6007a",
        AVAX: "#e84142",
        SHIB: "#ffa409",
        LTC: "#345d9d",
        UNI: "#ff007a",
        ATOM: "#2e3148",
        XLM: "#14b6e7",
        ETC: "#3ab83a",
        FIL: "#0090ff",
        APT: "#1f1f1f",
        ARB: "#2d374b",
        OP: "#ff0420",
        NEAR: "#1f1f1f",
        ICP: "#29abe2",
        VET: "#15bdff",
        ALGO: "#1c1c1c",
        HBAR: "#1a1a1a",
        SUI: "#4da2ff",
        SEI: "#9d1f19",
        TIA: "#7b2bf9",
        INJ: "#0082fa",
        AAVE: "#b6509e",
        MKR: "#1aab9b",
        CRV: "#f0e100",
        LDO: "#00a3ff",
        GRT: "#6747ed",
        SAND: "#00adef",
        MANA: "#ff2d55",
        AXS: "#0055d5",
        FTM: "#1969ff",
        EGLD: "#1b46c2",
        XTZ: "#2c7df7",
        EOS: "#1a1a1a",
        IMX: "#0b0e1a",
        RNDR: "#ff4f18",
        PEPE: "#3d8130",
        ASTR: "#0ae2ff",
        MTL: "#0b7de0",
        ZEC: "#ecb244",
        ONE: "#00aee9",
        THETA: "#2ab8e6",
        CAKE: "#d1884f",
        RUNE: "#33ff99",
        KAVA: "#ff564f",
        ROSE: "#0500e2",
        CHZ: "#cd0124",
        ENJ: "#624dbf",
        ZIL: "#49c1bf",
        BAT: "#ff5000",
        COMP: "#00d395",
        SNX: "#5fcdf9",
        YFI: "#006ae3",
        SUSHI: "#fa52a0",
        "1INCH": "#1b314f",
        QNT: "#1a1a1a",
        FLOW: "#00ef8b",
        GALA: "#000000",
        APE: "#0054f9",
        LRC: "#1c60ff",
        ANKR: "#2b6def",
        CELO: "#fcff52",
        KSM: "#000000",
        WIF: "#c3a17a",
        BONK: "#f5ac21",
        JUP: "#c7f284",
        PYTH: "#7142cf",
        STX: "#5546ff",
        ORDI: "#1a1a1a",
        WLD: "#1a1a1a"
    };

    /* Elle çizilmiş işaret **yoktur**.

       Bir markayı yaklaşık çizmek, yanlış logo göstermektir.
       Gerçek logolar `web/icons/coins/` altında yerel dosya
       olarak duruyor (bkz. KAYNAKLAR.md); dosyası olmayan coin
       baş harf rozetine düşer. */

    /* Coin adları.

       Binance künyesi yalnızca kod veriyor (BTC), tasarımda
       ise kodun altında ad duruyor (Bitcoin). Ad da yerel:
       ağdan çekilmez. Bilinmeyen coin için kodun kendisi
       gösterilir — uydurma ad yazılmaz. */
    var NAMES = {
        BANK: "Lorenzo Protocol", MIRA: "Mira", BMT: "Bubblemaps", BNCB: "BNB Standard Corporation (bStocks)",
        BTC: "Bitcoin",
        ETH: "Ethereum",
        BNB: "BNB",
        XRP: "XRP",
        SOL: "Solana",
        ADA: "Cardano",
        DOGE: "Dogecoin",
        TRX: "TRON",
        TON: "Toncoin",
        LINK: "Chainlink",
        MATIC: "Polygon",
        POL: "Polygon",
        DOT: "Polkadot",
        AVAX: "Avalanche",
        SHIB: "Shiba Inu",
        LTC: "Litecoin",
        UNI: "Uniswap",
        ATOM: "Cosmos",
        XLM: "Stellar",
        ETC: "Ethereum Classic",
        FIL: "Filecoin",
        APT: "Aptos",
        ARB: "Arbitrum",
        OP: "Optimism",
        NEAR: "NEAR Protocol",
        ICP: "Internet Computer",
        VET: "VeChain",
        ALGO: "Algorand",
        HBAR: "Hedera",
        SUI: "Sui",
        SEI: "Sei",
        TIA: "Celestia",
        INJ: "Injective",
        AAVE: "Aave",
        MKR: "Maker",
        CRV: "Curve DAO",
        LDO: "Lido DAO",
        GRT: "The Graph",
        SAND: "The Sandbox",
        MANA: "Decentraland",
        AXS: "Axie Infinity",
        FTM: "Fantom",
        EGLD: "MultiversX",
        XTZ: "Tezos",
        EOS: "EOS",
        IMX: "Immutable",
        RNDR: "Render",
        PEPE: "Pepe",
        ASTR: "Astar",
        MTL: "Metal DAO",
        ZEC: "Zcash",
        ONE: "Harmony",
        THETA: "Theta Network",
        CAKE: "PancakeSwap",
        RUNE: "THORChain",
        KAVA: "Kava",
        ROSE: "Oasis",
        CHZ: "Chiliz",
        ENJ: "Enjin Coin",
        ZIL: "Zilliqa",
        BAT: "Basic Attention",
        COMP: "Compound",
        SNX: "Synthetix",
        YFI: "yearn.finance",
        SUSHI: "SushiSwap",
        "1INCH": "1inch",
        QNT: "Quant",
        FLOW: "Flow",
        GALA: "Gala",
        APE: "ApeCoin",
        LRC: "Loopring",
        ANKR: "Ankr",
        CELO: "Celo",
        KSM: "Kusama",
        WIF: "dogwifhat",
        BONK: "Bonk",
        JUP: "Jupiter",
        PYTH: "Pyth Network",
        STX: "Stacks",
        ORDI: "ORDI",
        WLD: "Worldcoin",
        USDT: "Tether",
        USDC: "USD Coin"
    };

    /* Aynı disk rengiyle okunur bir yazı rengi.
       Açık marka renklerinde beyaz harf kaybolur. */
    function ink(hex) {
        var c = String(hex || "").replace("#", "");

        if (c.length !== 6) return "#ffffff";

        var r = parseInt(c.slice(0, 2), 16);
        var g = parseInt(c.slice(2, 4), 16);
        var b = parseInt(c.slice(4, 6), 16);

        // Algılanan parlaklık (ITU-R BT.601).
        var y = (r * 299 + g * 587 + b * 114) / 1000;

        return y > 165 ? "#101828" : "#ffffff";
    }

    /* Tanınmayan coin için kararlı bir renk.

       Rastgele değil, koddan türetilir: aynı coin her açılışta
       aynı rengi alır, liste kayarken renk oynamaz. */
    function fallbackColor(code) {
        var hue = 0;

        for (var i = 0; i < code.length; i += 1) {
            hue = (hue * 31 + code.charCodeAt(i)) % 360;
        }

        return "hsl(" + hue + ", 42%, 46%)";
    }

    /* Baş harfler: en fazla iki karakter.

       "1INCH" gibi rakamla başlayan kodlar da düzgün
       görünmeli; kod olduğu gibi kısaltılır. */
    function initials(code) {
        if (!code) return "?";

        return code.slice(0, code.length > 3 ? 2 : code.length);
    }

    /* Yerel logo dosyasının adresi.

       Dosyalar `web/icons/coins/` altında ve APK'ya gömülü;
       çalışma anında hiçbir şey indirilmez. Yol, motorun
       yüklendiği adresten türetilir ki hem sunucu modunda
       (/static/…) hem uygulama içinde aynı dosyaya işaret
       etsin. */
    var BASE = (function () {
        if (typeof document === "undefined") return "";

        var tags = document.getElementsByTagName("script");

        for (var i = tags.length - 1; i >= 0; i -= 1) {
            var src = tags[i].src || "";
            var at = src.indexOf("/engine/");

            if (at >= 0) return src.slice(0, at) + "/icons/coins/";
        }

        return "icons/coins/";
    })();

    var catalog = Object.create(null);
    function install(entries) {
        var next = Object.create(null);
        Object.keys(entries || {}).forEach(function(code) {
            var item = entries[code];
            if (!/^[A-Z0-9\u4E00-\u9FFF]{1,24}$/.test(code) || !item || typeof item.name !== "string") return;
            var name = item.name.trim().slice(0,80);
            if (!name || /[<>]/.test(name)) return;
            var revision = String(item.revision || "");
            next[code] = {
                name: name, logo: item.logo === true,
                revision: /^-?\d{1,12}-\d{1,16}$/.test(revision) ? revision : ""
            };
        });
        if (Object.keys(next).length) catalog = next;
        return Object.keys(catalog).length;
    }
    function logoFile(code) {
        var files = root.SBLogoFiles;

        return files && files[code] ? BASE + files[code] : null;
    }

    /**
     * Bir coinin simgesi.
     *
     * @param {string} asset  Baz varlık kodu (BTC, SOL…).
     * @param {number} size   Kenar uzunluğu (px). Oran korunur.
     *
     * Gerçek logo dosyası varsa o gösterilir. Dosya yoksa **ya
     * da yüklenemezse** altta duran baş harf rozeti görünür:
     * resim onun üstünü örter, gelmezse rozet kalır. Bu yüzden
     * hiçbir durumda kırık görsel oluşmaz ve bunun için betik
     * çalıştırmak da gerekmez.
     */
    function coinLogo(asset, size) {
        var code = String(asset || "").toUpperCase().trim();
        var box = size || 32;

        var brand = BRAND[code];
        var color = brand || fallbackColor(code || "?");
        var file = logoFile(code);

        var text = initials(code);

        var badge =
            '<b style="color:' + ink(color) + ";font-size:" +
            Math.round(box * (text.length > 2 ? 0.3 : 0.38)) +
            'px">' + escapeText(text) + "</b>";

        // Kullanıcının onayladığı marka simgeleri katalog güncellemesinde değişmez.
        // Diğerlerinde yeni simge yüklenemezse paketli dosyaya yalnız bir kez dön.
        var pinned = ["BTC","ETH","SOL","LINK","AVAX","NEAR"].indexOf(code) !== -1;
        var item = catalog[code];
        var remote = item && item.logo ? "/__logo/" + encodeURIComponent(code) +
            (item.revision ? "?v=" + item.revision : "") : "";
        var src = pinned ? file || remote : remote || file;
        var backup = file && remote ? (pinned ? remote : file) : "";
        var fallback = backup ? ' data-next="' + escapeText(backup) + '"' : "";
        var image = src
            ? '<img src="' + escapeText(src) + '" alt="" decoding="async"' + fallback +
              ' onload="if(this.parentElement)this.parentElement.classList.add(&quot;loaded&quot;)"' +
              ' onerror="if(this.dataset.next){this.src=this.dataset.next;delete this.dataset.next}else{this.remove()}">'
            : "";

        return (
            '<span class="coin-logo" style="width:' + box +
            "px;height:" + box + "px;background:" + color + '"' +
            ' role="img" aria-label="' + escapeText(code) + '">' +
            badge + image +
            "</span>"
        );
    }

    function escapeText(value) {
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function coinName(asset) {
        var code = String(asset || "").toUpperCase().trim();

        var item = catalog[code];
        if (item && item.name.toUpperCase() !== code) return item.name;
        return NAMES[code] || (item && item.name) || code;
    }

    root.SBLogos = {
        coinLogo: coinLogo,
        coinName: coinName,
        install: install,
        brandColor: function (asset) {
            var code = String(asset || "").toUpperCase().trim();

            return BRAND[code] || fallbackColor(code || "?");
        },
        // Sınama için.
        known: Object.keys(BRAND),
        logoFile: logoFile
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
