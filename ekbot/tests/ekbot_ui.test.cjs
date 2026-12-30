// node --test tests/ekbot_ui.test.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
require("../web/market-ui.js");
require("../web/engine/logos.js");
const {intervals,source,series,merge} = globalThis.EkChart;
const logos = globalThis.SBLogos;

test("On grafik seçimi ve sekiz kaynak aralığı", () => {
    assert.deepEqual(Object.keys(intervals).map(source),
        ["1m","1m","5m","5m","15m","30m","1h","2h","4h","1d"]);
});
for (const [key, step] of [["2m",60000],["10m",300000]]) {
    const bar = n => ({open_time:n*step, open:5, high:7, low:4, close:6, volume:2});
    const a = bar(0), b = {...bar(1),high:10,low:3,close:8,volume:4};
    test(key+" UTC sınırı, eksik yarı ve açık mum", () => {
        assert.deepEqual(series(key,[b]),[]);
        assert.deepEqual(series(key,[a,bar(2)]),[]);
        assert.deepEqual(series(key,[a],step*2),[]);
        assert.equal(series(key,[a],step-1)[0].closed,false);
        assert.deepEqual(series(key,[a,b]),[{...a,high:10,low:3,close:8,volume:6,close_time:step*2-1,closed:true}]);
    });
    test(key+" yinelenen güncelleme hacmi iki kez saymaz", () => {
        const data = {};
        merge(data,key,[b,a],true);
        merge(data,key,[{...b,volume:5}]);
        merge(data,"1m",[a]);
        assert.equal(data.candles[0].volume,7);
        assert.equal(a.volume,2);
        merge(data,source(key),[a,b],true);
        assert.deepEqual(data.candles,[a,b]);
    });
}
test("Katalog geçersiz kayıtları ve uzak resim adreslerini sayfaya taşımaz", () => {
    assert.equal(logos.install({ABC:{name:"Alpha",logo:true},Z:{name:"<img>"}, "X/Y":{name:"Y"}}),1);
    assert.equal(logos.coinName("abc"),"Alpha");
    assert.match(logos.coinLogo("ABC"),/src="\/__logo\/ABC"/);
    logos.install({});
    assert.equal(logos.coinName("ABC"),"Alpha");
    assert.equal(logos.coinName("BTC"),"Bitcoin");
});

test("Paketli renkli SOL ve gri ETH, katalog güncellendiğinde korunur", () => {
    require("../web/engine/logo-index.js");
    const fs = require("node:fs");
    const dir = require("node:path").join(__dirname, "../web/icons/coins");
    // Açık kopyada üçüncü kişi simgeleri ve dizin dosyası bulunmaz.
    if (!fs.existsSync(dir)) return;
    const entries = require("../web/icons/coins/index.json");
    assert.deepEqual(globalThis.SBLogoFiles, entries);
    logos.install({SOL:{name:"Solana",logo:true},ETH:{name:"Ethereum",logo:true}});
    for (const symbol of ["SOL","ETH"]) {
        const html = logos.coinLogo(symbol);
        assert.equal(entries[symbol], symbol + ".png");
        assert.ok(html.includes('src="' + logos.logoFile(symbol) + '"'));
        assert.ok(html.includes('data-next="/__logo/' + symbol + '"'));
        assert.equal((html.match(/<img /g) || []).length,1);
        assert.equal(fs.readFileSync(dir + "/" + entries[symbol]).subarray(0,8).toString("hex"),"89504e470d0a1a0a");
    }
});

test("Katalog olmadan da isim ve harf rozeti kullanılabilir", () => {
    assert.equal(logos.coinName("BMT"), "Bubblemaps");
    assert.equal(logos.coinName("MIRA"), "Mira");
    assert.doesNotMatch(logos.coinLogo("UNKNOWN"), /<img/);
    assert.match(logos.coinLogo("UNKNOWN"), /<b /);
});

test("Orion güncel logoyu önce dener ve paketli logoyu yedek tutar", () => {
    require("../web/engine/logo-index.js");
    logos.install({ADA:{name:"Cardano",logo:true,revision:"-123-456"}});
    const html = logos.coinLogo("ADA");
    assert.ok(html.includes('src="/__logo/ADA?v=-123-456"'));
    assert.ok(html.includes('data-next="' + logos.logoFile("ADA") + '"'));
    logos.install({ADA:{name:"Cardano",logo:true,revision:'" onload="bad'}});
    assert.doesNotMatch(logos.coinLogo("ADA"), /bad/);
});

test("Binance simge ve tam adları güvenle gösterilir", () => {
    assert.equal(logos.install({
        "币安人生":{name:"币安人生",logo:true},
        "牛来":{name:"牛来",logo:true},
        TEST:{name:"A & B",logo:true},
        "A/B":{name:"geçersiz",logo:true},
        "Z":{name:"<img>",logo:true},
    }),3);
    assert.equal(logos.coinName("TEST"),"A & B");
    assert.ok(logos.coinLogo("牛来").includes("/__logo/" + encodeURIComponent("牛来")));
    assert.equal(logos.coinName("BNCB"),"BNB Standard Corporation (bStocks)");
});

test("İlk resim hatasında yedeğe geçilir, son hatada yalnız resim kaldırılır", () => {
    require("../web/engine/logo-index.js");
    logos.install({SOL:{name:"Solana",logo:true}});
    const html = logos.coinLogo("SOL");
    const next = html.match(/data-next="([^"]+)"/)[1];
    const handler = html.match(/onerror="([^"]+)"/)[1];
    const image = {dataset:{next}, removed:false, remove(){this.removed=true;}};
    // Uygulamanın kendi ürettiği olay işleyicisini ağ kullanmadan çalıştır.
    const fail = require("node:vm").runInNewContext("(function(){" + handler + "})");
    fail.call(image);
    assert.equal(image.src,"/__logo/SOL");
    assert.equal(image.removed,false);
    assert.equal(image.dataset.next,undefined);
    fail.call(image);
    assert.equal(image.removed,true);
});

test("Grafik başlığı analiz vadesini ve Trader hesabını birbirinden ayırır", () => {
    const fs = require("node:fs");
    const app = fs.readFileSync(require.resolve("../web/app.js"), "utf8");
    const start = app.indexOf("function renderChartCaption()");
    const end = app.indexOf("function renderChartLevels(",start);
    assert.ok(start >= 0 && end > start);
    const cell = {};
    const context = {
        $: id => id === "chart-cap" ? cell : null,
        periods: globalThis.EkChart,
        state:{focus:{data:{interval:"15m"},horizon:"short"}},
        activeHorizon:()=>({title:"Kısa vade"}),
        spanName:{short:"4 saat",medium:"2 gün"},
        tradeLabels:{medium:"2 gün",test:"Deneme"},
        traderMode:false,tradeBook:"medium"
    };
    const render = require("node:vm").runInNewContext(
        app.slice(start,end) + "\nrenderChartCaption", context
    );
    render();
    assert.match(cell.textContent,/15 dk mum\s+·\s+Tahmin · 4 saat/);
    context.state.focus.data.interval = "2m";
    render();
    assert.match(cell.textContent,/2 dk mum\s+·\s+Tahmin · 4 saat/);
    context.traderMode = true;
    render();
    assert.match(cell.textContent,/2 dk mum\s+·\s+Sanal · 2 gün/);
    context.tradeBook = "test";
    render();
    assert.match(cell.textContent,/2 dk mum\s+·\s+Deneme$/);
});

test("Sanalı başlat ve durdur yalnız sanal hizmeti yönetir", () => {
    const app = require("node:fs").readFileSync(require.resolve("../web/app.js"), "utf8");
    const action = require("node:vm").runInNewContext(
        "(" + app.slice(app.indexOf("function simulationAction("), app.indexOf("function paintTrades(")) + ")");
    const off = {running:false, simulationOnly:false, needsControls:false, approved:false};
    const on = {...off, running:true, simulationOnly:true};
    assert.match(action(off), /href="\/__simulation\/start"[^>]*>Sanal Trader’ı başlat/);
    assert.match(action(on), /href="\/__simulation\/stop"[^>]*>Sanal Trader’ı durdur/);
    assert.doesNotMatch(action(null), /__simulation/);
    assert.doesNotMatch(action({}), /__simulation/);
    assert.match(app, /\$\("simulation-command"\).innerHTML = simulationAction\(snapshot\)/);
    assert.doesNotMatch(app.slice(app.indexOf("function paintTrades(")), /simulationAction\(/);
    for (const state of [{running:true}, {approved:true}, {needsControls:true}, {simulationOnly:true},
        {approved:null}, {needsControls:undefined}, {running:0}]) {
        assert.doesNotMatch(action({...off,...state}), /__simulation|__controls/);
    }
    assert.match(action({...on,approved:true}), /__simulation\/stop/);
});

test("Trader kumandası Ayarlar içinde, Karne sekmeleri ve geçmiş arşivi ayrı", () => {
    const fs = require("node:fs");
    const html = fs.readFileSync(require.resolve("../web/index.html"), "utf8");
    const app = fs.readFileSync(require.resolve("../web/app.js"), "utf8");
    assert.doesNotMatch(html, /data-ledger="paper"/);
    assert.match(html, /data-account="signals"[^]*data-account="virtual"[^]*data-account="main"/);
    assert.equal((app.match(/SBApi\.paperLedger\(/g) || []).length, 1);
    assert.doesNotMatch(app, /class="stats-only">.*paperCard/);
    assert.match(html, /id="view-settings"[^]*id="simulation-control"[^]*id="simulation-command"[^]*Binance API ve işlem izinleri/);
    assert.match(html, /id="trade-summary"[^>]*><\/div>\s*<div id="focus-content"/);
    const paper = app.slice(app.indexOf("function archivePaper("), app.indexOf("function expectancyCard("));
    assert.match(paper, /SBApi.journalEntries/);
    assert.match(paper, /SBApi.paperLedger/);
    assert.doesNotMatch(paper, /nativeView|__simulation|__controls|refreshTrades/);
});

test("Eski kağıt hesabın arşiv özeti geçmiş Defter verisiyle hesaplanabilir", () => {
    for (const name of ["config", "format", "journal", "paper"]) require("../web/engine/" + name + ".js");
    const ledger = globalThis.SBPaper.ledger;
    const entry = {symbol:"SOLUSDT", horizon:"short", direction:"up", rule_action:"ALIM İZLENEBİLİR",
        created_at:100, entered:true, entry_low:99, entry_high:101, status:"open", rule_version:2};
    const start = ledger([]).equity;
    const open = ledger([entry]);
    assert.equal(open.open.length, 1);
    assert.equal(open.equity, start);
    const closed = ledger([{...entry, status:"hit", outcome_price:103, resolved_at:200}]);
    assert.equal(closed.open.length, 0);
    assert.equal(closed.closed_count, 1);
    assert.ok(closed.fees_paid > 0 && closed.equity > start);
    assert.equal(ledger([entry]).open.length, 1);
});

test("Alt menüde seçili sekme ince renkli çizgiyle ayrılır, Trader mumları korunur", () => {
    const fs = require("node:fs");
    const css = fs.readFileSync(require.resolve("../web/mobile.css"), "utf8");
    const html = fs.readFileSync(require.resolve("../web/index.html"), "utf8");
    const nav = html.split('<nav class="tabbar"')[1].split("</nav>")[0];
    assert.match(css, /\.tabbar button\{[^}]*font-weight:400/);
    assert.match(css, /\.tabbar button\.active\{[^}]*font-weight:500/);
    assert.match(css, /\.tabbar button\.active:after\{[^}]*background:var\(--tab-color\)/);
    assert.deepEqual(nav.match(/--candle-\w+/g), ["--candle-red","--candle-green","--candle-red"]);
    assert.equal((nav.match(/stroke="currentColor"/g) || []).length, 6);
});

test("Sanal Trader arşivi tek seferliktir, yeni sinyaller eski hesabı değiştirmez", () => {
    const app = require("node:fs").readFileSync(require.resolve("../web/app.js"), "utf8");
    const source = app.slice(app.indexOf("function archivePaper("), app.indexOf("function archiveCard("));
    let raw, count = 0;
    const panel = {}, api = {journalEntries:()=>[{}], paperLedger:()=>({id:++count})};
    const archive = require("node:vm").runInNewContext("("+ source +")", {
        window:{SBApi:api}, SBApi:api, IN_ORION:true, $:()=>panel,
        archiveCard:book=>String(book.id),
        localStorage:{getItem:()=>raw, setItem:(k,v)=>{raw=v;}}
    });
    archive();
    archive();
    assert.equal(count,1);
    assert.equal(panel.innerHTML,"1");
});

test("Görüntülenen hesap seçimi çalışan Trader etiketini değiştirmez", () => {
    const app = require("node:fs").readFileSync(require.resolve("../web/app.js"), "utf8");
    const status = app.slice(app.indexOf("function traderStatus("), app.indexOf("function simulationAction("));
    const context = {tradeBook:"test"};
    require("node:vm").runInNewContext(status, context);
    const data = {running:true, serviceLabel:"Binance Global · Yalnız elle alım"};
    for (const selected of ["test","medium","main"]) {
        context.tradeBook = selected;
        assert.equal(context.traderStatus(data), data.serviceLabel);
    }
    assert.equal(context.traderStatus({running:true}), "Oturum doğrulanamadı");
    assert.match(app, /escapeHtml\(traderStatus\(snapshot\)\)/);
});
