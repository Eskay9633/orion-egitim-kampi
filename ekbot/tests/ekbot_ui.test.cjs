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
