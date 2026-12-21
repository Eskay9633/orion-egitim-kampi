/* Odak ekranının yenileme kaynağını denetler.

   Tam analiz saate değil mum kapanışına bağlı olmalı; ekran da
   sonuç değişmediyse baştan kurulmamalı. Bu iki kural yalnızca
   kaynakta okunabilir (tarayıcı gerektiriyor), bu yüzden burada
   davranış değil **kodun kendisi** sınanır. */

const fs = require("fs");
const path = require("path");

const source = fs.readFileSync(
    path.join(__dirname, "..", "web", "app.js"),
    "utf8"
);

const bulgular = {};

// 1. Sabit süreli tam analiz turu kalmamalı.
bulgular.sabit_tur_yok = !/focusFull:\s*\d+/.test(source);

// 2. Yenileme bir sonraki mum kapanışına kurulmalı.
bulgular.kapanisa_bagli =
    source.includes("function nextAnalysisDelay") &&
    source.includes("scheduleFullAnalysis");

// 3. Sonuç değişmediyse gövde baştan kurulmamalı.
bulgular.imza_karsilastirmasi =
    source.includes("function analysisSignature") &&
    /if \(same\) \{\s*\n\s*drawChart\(\);/.test(source);

// 4. Çizim kareye sıkıştırılmalı.
bulgular.kareye_sikistirma =
    /function drawChart\(\) \{\s*\n\s*if \(chartFrame\) return;/.test(source);

// 5. Aynı kapsamda iki kez tanımlanan fonksiyon olmamalı:
//    ikincisi birincisini sessizce eziyor.
const seen = {};
const duplicates = [];
const re = /^\s{4}function\s+([A-Za-z0-9_$]+)\s*\(/gm;

let match;

while ((match = re.exec(source))) {
    const line = source.slice(0, match.index).split("\n").length;

    if (seen[match[1]]) {
        duplicates.push(`${match[1]} (${seen[match[1]]} / ${line})`);
    } else {
        seen[match[1]] = line;
    }
}

bulgular.tekrar_eden_fonksiyon = duplicates;

/* 6. Yakınlaştırma düğmesi süreyle değil işaretle ayıklanmalı.

   Süre kilidi, art arda dokunan kullanıcının dokunuşlarını da
   yutuyordu: üç hızlı dokunuşun ikisi kayboluyordu. */
bulgular.zoom_sure_kilidi_yok =
    !/Date\.now\(\) - handled < \d+/.test(source) &&
    source.includes("let fromPointer = false;");

/* 7. Belge ve pencere dinleyicileri bir kez bağlanmalı.

   Her odak çiziminde bağlanınca dört coin açmak dört keydown ve
   dört resize dinleyicisi bırakıyordu; hiçbiri kaldırılmıyordu. */
bulgular.pencere_dinleyicisi_tek_sefer =
    source.includes("function bindWindowOnce") &&
    source.includes("if (windowBound) return;");

/* 8. Geçmiş iz katmanı varsayılan kapalı olmalı ve sağ bölüme
   taşmamalı.

   Açık senaryonun giriş / hedef / geçersizleme seviyeleri
   grafiğin asıl işidir; geçmiş iz oraya taşarsa ikisi birbirine
   karışır. Ölçüldü: kırpma olmadan on iki kapanmış kayıt tuvali
   çizgi yığınına çeviriyordu. */
bulgular.iz_varsayilan_kapali = /trace:\s*false/.test(source);

bulgular.iz_sol_bolumde_kalir =
    source.includes("function drawTrace") &&
    /context\.clip\(\)/.test(source) &&
    source.includes("view.projection");

/* 9. İz birimi kayıt değil tahmin olmalı.

   Bir coini analiz etmek üç kayıt üretir; üçünü ayrı çizmek aynı
   anda üç kutu, üç çizgi ve üç nokta demek — hem okunmaz hem de
   karnenin saydığıyla çelişir. */
bulgular.iz_tahmin_basina =
    /const groups = \{\};/.test(source) &&
    /group\.hits \* 2 > group\.count/.test(source);

/* 10. Kalibrasyon aralığı kayıt sayısına göre çizilemez.

   Arayüz kovanın kendi hesapladığı low/high değerlerini
   kullanmalı; kendi başına yeniden hesaplarsa iki motor ayrışır. */
bulgular.kalibrasyon_bantli =
    source.includes("cal-band") &&
    source.includes("cal-said") &&
    source.includes("bucket.verdict");

/* 11. Defter ölçümü İsabet ekranına bağlı kalmamalı.

   Ölçüm yalnızca `loadScore` içinden çağrılıyordu; kullanıcı o
   sekmeye girmezse hiçbir tahmin kapanmıyor ve karne "veri
   girmiyor" gibi duruyordu. */
bulgular.defter_zamanlayicisi =
    source.includes("function tickJournal") &&
    /timers\.journal = setInterval\(tickJournal/.test(source) &&
    /journal:\s*\d+/.test(source);

bulgular.defter_one_gelince =
    /if \(state\.focus\.symbol\) startFocusTimers\(\);[\s\S]{0,200}?tickJournal\(\)/.test(
        source
    );

/* 12. Mum saati etiketleri genişliğe göre ölçeklenmeli.

   Sabit sekiz etiketle yatay tam ekran, dikey ekranla aynı
   sayıda saat gösteriyordu: ekran iki kat genişken etiket arası
   boşluk iki katına çıkıyor, saatler "gitmiş" gibi duruyordu. */
bulgular.saat_etiketi_olcekli =
    source.includes("TIME_LABEL_WIDTH") &&
    !/Math\.min\(8, Math\.floor\(plotWidth/.test(source);

/* 13. Tam ekranda dilim seçici bulunmalı.

   Seçici grafiğin dışında, sayfa akışındaydı; tam ekran sayfayı
   örtünce 1m–4h tamamen erişilemez oluyordu. Yatayda grafiğe
   bakarken dilim değiştirmek asıl istenen şey. */
bulgular.tam_ekran_dilim_secici =
    source.includes('id="chart-intervals"') &&
    source.includes("function bindIntervals") &&
    /rows = \[\$\("interval-chips"\), \$\("chart-intervals"\)\]/.test(
        source
    );

/* İki şerit tek karar noktasından yönetilmeli: ayrı ayrı
   yazılırsa seçim birinde değişip diğerinde kalır. */
bulgular.dilim_secici_tek_kaynak =
    (source.match(/localStorage\.setItem\("signalbot\.interval"/g) || [])
        .length === 1;

/* 14. Tavsiye uygulama kapanınca unutulmamalı.

   Histerezis yalnızca bellekteydi: oturum içinde öneri yerinde
   kalıyor ama her açılışta sıralama sıfırdan yapılıyor ve başka
   bir coin çıkıyordu. */
const engine = fs.readFileSync(
    path.join(__dirname, "..", "web", "engine", "api.js"),
    "utf8"
);

bulgular.tavsiye_kalici =
    engine.includes("PICK_KEY") &&
    engine.includes("function restorePicks") &&
    engine.includes("function persistPicks") &&
    /persistPicks\(\);/.test(engine);

// Bayat bir seçim bugünü çıpalamasın.
bulgular.tavsiye_bayatlar = /pickMemoryHours/.test(engine);

/* 15. Arka plan taraması havuzu kullanıcının seçimiyle sınırlı
   olmalı: favoriler + botun iki tavsiyesi. */
bulgular.tarama_havuzu =
    engine.includes("function buildSweepPool") &&
    /scanner\.watchlist,/.test(engine) &&
    /snapshot \? snapshot\.gainers : \[\]/.test(engine) &&
    /config\.sweepMaxSymbols/.test(engine);

// Sıra sıra: bir turda hepsi birden ağa çıkmasın.
bulgular.tarama_sirali =
    /sweep\.index = \(sweep\.index \+ 1\) % pool\.length/.test(engine) &&
    engine.includes("sweep.busy");

/* 16. Girilebilir listesi piyasa çekimine bağlı olmamalı:
   okuduğu her şey yerel. */
bulgular.liste_bagimsiz =
    /timers\.enterable = setInterval\(\s*renderEnterable/.test(source);

/* 17. "Girilebilir sinyaller" karnesi kalkmalı: giriş bölgesi
   fiyatın etrafına kurulduğu için hep %100 yazıyordu. */
bulgular.girilebilir_karnesi_kalkti =
    !source.includes("Girilebilir sinyaller");

/* 18. Karne sayı değil, **doğrulanabilir kayıt** olmalı: her
   kayıttan grafiğe bir yol çıkmalı. Kullanıcı borsanın
   grafiğinde hangi aralığa bakacağını bilmeden "tuttu"yu
   doğrulayamaz. */
bulgular.kayittan_grafige =
    /class="jd-open"/.test(source) &&
    /openFocus\(jump\.dataset\.open\)/.test(source);

/* Oradan gelindiğinde geçmiş iz katmanı açılmalı: gelinen soru
   "nerede olduğu"dur, cevabı o katmandır. */
bulgular.kayittan_iz_acilir =
    /state\.focus\.trace = true;[\s\S]{0,80}?openFocus\(jump\.dataset\.open\)/.test(
        source
    );

/* 19. İsabet ekranı isabet oranıyla yetinmemeli.

   %42 tek başına yanıltır: ödül riskten büyükse o oran
   kazandırır. Ekran bunu söylemediği sürece kullanıcı her
   bakışında "bot okuyamıyor" sonucunu çıkarır. */
bulgular.beklenen_deger_var =
    /function expectancyCard/.test(source) &&
    /stats\.expectancy/.test(source) &&
    /\$\{expectancyCard\(stats, signals\)\}/.test(source);

/* Denklem başlıktaki sayıyı vermeli: bölüşüm getirinin
   işaretine göre, "tuttu / tutmadı"ya göre değil.

   Paylar **adetlerden** okunur. Yuvarlanmış bir yüzdeyi
   (Math.round(win_rate)) çarpıma sokmak, sonra da kaybettiren
   payını "100 - o yüzde" diye türetmek iki hata yapıyordu:
   hesap yuvarlanmış değerle ilerliyor ve tam sıfır getiriler
   sessizce kaybeden tarafa yazılıyordu. Artık artı, eksi ve
   sıfır ayrı sayılıyor; ekranda üçü de görünüyor. */
bulgular.denklem_baslikla_tutarli =
    /const share = \(count\) => \(count \/ value\.count\) \* 100;/.test(
        source
    ) &&
    !/piece\("tuttu"/.test(source) &&
    !/100 - winRate/.test(source) &&
    /share\(value\.wins\)/.test(source) &&
    /share\(value\.losses\)/.test(source) &&
    /share\(value\.zeros\)/.test(source);

/* Şerit başlığı gösterilen blok sayısını söylemeli. */
bulgular.serit_basligi_dogru =
    /<span>Son \$\{blocks\.length\} tahmin<\/span>/.test(source);

/* İşaret ayrışmadan renk verilmez — ve "kanıtlandı" denmez.

   İki ayrı iddia vardı. Birincisi: tek örnekte standart hata
   sıfır kabul ediliyor, low == high çıkıyor ve bir tek kayıt
   "aralık sıfırın bir tarafında" diye kesinliğe dönüşüyordu.
   Artık aralık en az iki örnek istiyor; tek örnekte low null
   kalıyor ve ekran bunu açıkça söylüyor. İkincisi: "kanıtlandı"
   mutlak bir sözdü; ölçülen şey yalnızca **bu örneklemde
   işaretin ayrışması**. Kullanılan aralığın varsayımları
   açılır bölümde yazılı. */
bulgular.beklenen_deger_belirsizligi =
    /ev-range \$\{value\.sign_clear \? "" : "warn"\}/.test(source) &&
    !/kanıtlanmadı/.test(source) &&
    /anlamlı bir aralık kurulamaz/.test(source) &&
    /Aralığın varsayımı/.test(source);

/* 20. Şerit gerçek kronolojiyi göstermeli.

   Önceki çözüm sonuçlananları ayırıp açıkları sona iliştiriyordu
   (decided.slice(-20).concat(pending.slice(-4))). Şerit gri
   bloklardan kurtuluyordu ama başlığı "eskiden yeniye" derken
   sıra artık kronolojik değildi: açık kalmış eski bir tahmin,
   kendinden yeni onlarca tahminin sağına düşüyordu.

   Doğrusu sırayı bozmamak. Şerit motorun ürettiği `timeline`
   dizisini olduğu gibi çiziyor: gruplar **tam defter** üzerinden
   kuruluyor (kırpılmış bir kuyruktan grup kurmak, üçüncü kaydı
   dışarıda kalan grupları yanlışlıkla "sonuçlandı" sayıyordu),
   dizi created_at'e göre artan sırada ve başlık, bloklar ve
   sayaçlar aynı diziyi sayıyor. */
bulgular.serit_sonuc_gosterir =
    !/const decided = graded\.filter/.test(source) &&
    !/concat\(pending\.slice/.test(source) &&
    /function outcomeTimeline\(timeline\)/.test(source) &&
    /const blocks = timeline \|\| \[\];/.test(source) &&
    /\$\{outcomeTimeline\(stats\.timeline\)\}/.test(source);

/* 21. Ölçülmeyen bir yüzde ekranda durmamalı.

   `probability_up` = 50 + eğilim × 0,42 idi: eğilim puanının
   kılık değiştirmiş hâli. Deftere yazılmıyor, kalibrasyona
   girmiyor, dolayısıyla doğrulanamıyordu. Yön artık puan olarak
   yazılıyor. */
bulgular.sahte_yuzde_yok =
    !/horizon\.probability_up|horizon\.probability_down/.test(source) &&
    !/dokunma olasılığı/.test(source) &&
    /horizon\.direction_score/.test(source);

/* Kadran tek bir büyüklük göstermeli: dolgusu ve ortasındaki
   sayı aynı şey olmalı. */
bulgular.kadran_tek_olcu =
    /const trust = clampPercent\(horizon\.confidence\)/.test(source) &&
    /\$\{dialColor\} 0deg \$\{arc\}deg/.test(source);

const engineForecast = fs.readFileSync(
    path.join(__dirname, "..", "web", "engine", "forecast.js"),
    "utf8"
);

/* Söylenen olay ile ölçülen olay aynı adı taşımalı: defter
   "dokunma"yı değil, sınırdan önce varmayı ölçüyor. */
bulgular.ozet_olcuyu_soyler =
    !/uzakta, dokunma olasılığı/.test(engineForecast) &&
    /uzakta, geçersizlemeden önce varma olasılığı/.test(
        engineForecast
    ) &&
    !/probabilityUp/.test(engineForecast);

process.stdout.write(JSON.stringify(bulgular));
