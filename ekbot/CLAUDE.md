# EK BOT — proje kuralları

Bu dosya, depoda çalışan herkes (ve yapay zekâ ajanları) için
bağlayıcı kuralları içerir.

## Amaç

Tek amaç vardır: **sinyal üretmek**. Piyasayı tarar, ilk 20 yükselen
ve ilk 20 düşen coini listeler, seçilen coine odaklanır ve kısa /
orta / uzun vade hedef bölgelerini olasılıklarıyla verir. Emir
göndermez, cüzdana ve API anahtarına erişmez. Bu kapsamın dışına
çıkan özellik eklenmez.

## Dal ve teslim

- Tüm geliştirme **`main`** dalında yapılır ve `main`'e push edilir.
- Ayrı özellik dalı açılmaz.
- **Açık kopya** (sahibin kararı 2026-12-21): EK BOT halka açık
  `orion-egitim-kampi/ekbot/` altında Orion Lisansı 1.0 ile durur ve
  geri test orada koşar. Kaynak bu depodur; kopya yalnız
  `tools/acik-esitle.sh` ile yenilenir. İmza anahtarı, APK ve üçüncü
  kişi coin logoları açık kopyaya girmez.

## İki motor

- Analiz iki yerde çalışır: `signals/` (Python, sunucu modu) ve
  `web/engine/` (JavaScript, uygulama ve tarayıcı modu).
- **Birinde yapılan her davranış değişikliği diğerinde de yapılır.**
  `tests/test_parity.py` ikisini aynı girdiyle çalıştırıp sonuçları
  karşılaştırır; eşlik bozulursa test kırılır.
- Yeni bir gösterge, kural ya da eşik önce Python'a, sonra JS'e
  yazılır; eşik değerleri iki tarafta da config dosyasından okunur.
- Arka plan taraması uygulama kapalıyken motora erişemez; hedef ve
  geçersizleme kuralının üçüncü bir kopyası
  `android/.../SignalLevels.java` içindedir. Bu kural değişirse üç
  yer birden değişir; `tests/test_signal_levels.py` sapmayı
  yakalar. Java tarafına başka analiz kodu konmaz.

## Bağımlılık

- Sunucu ve analiz tarafı **yalnızca Python standart kütüphanesini**
  kullanır. Termux'ta ek paket kurulumu gerekmemelidir.
- Uygulama tarafı hiçbir sunucuya bağımlı olmamalıdır: APK tek
  başına çalışır.
- Arayüz tarafında çerçeve, paket yöneticisi ya da CDN kullanılmaz.
- APK üretimi Android SDK gerektirmez.

## Veri

- Ana kaynak **Binance Global public REST**'tir.
- Analiz **yalnızca kapanmış mumlarla** yapılır. Oluşmakta olan mum
  sadece grafikte ve canlı fiyatta gösterilir. Bu kural defterin
  ölçüm turu için de geçerlidir: mum sağlayıcısı `split_klines`
  ile oluşanı ayıklamalıdır, yoksa aynı kayıt iki motorda farklı
  sonuçlanır.
- Gelen mum listesi temizlenmeden kullanılmaz (bozuk satır, tekrar
  eden zaman damgası, sıralama).
- **Bozuk veri kendinden emin bir uç sinyale dönüşemez.** En
  tehlikeli bozukluk yanlış görünen değil, *ideal* görünendir:
  çapraz emir defteri sıfır makasla kusursuz likidite gibi
  okunurdu. Denetim pozitiflikle bitmez — NaN her
  karşılaştırmadan kaçar (`nan <= 0` da yanlıştır), gövde fitilin
  dışına taşamaz, agresif alım toplam hacmi aşamaz, derinlik
  kademesi negatif olamaz ve sıra borsadan gelse de garanti
  edilmez. Ölçülemeyen bir değer sıfıra değil **kötü yöne**
  yazılır.
- **Atılan satır sessiz kalmaz.** Temizlik iyidir ama temizlemek
  zorunda kalmak kaynağın o an sağlıksız olduğunun kanıtıdır;
  atılan mum ve kademe sayısı veri güvenine gerekçesiyle girer
  (`dropped`, `crossed`, `dropped_levels`).
- **Delik ölçülmekle kalmaz, analizden çıkarılır.** Mum
  serisinde boşluk varsa göstergeler deliğin iki yakasını yan
  yana okuyup olmamış bir sıçramayı gerçek sanar. Kesintisiz son
  parça göstergeleri besleyecek kadar uzunsa analiz onunla
  yapılır (`contiguous_tail` / `contiguousTail`); değilse tam
  seri kalır ve kararı veri güveni verir. Grafik yine ham seriyi
  gösterir.
- Veri eski ya da eksikse sinyal üretilmez; kural K1 bunu uygular.
- **Uygulamanın saati borsanın saatidir.** Zaman damgası üreten
  her yer `market/clock.py` / `web/engine/clock.js` üzerinden
  okur; cihaz saati yalnızca **süre ölçmek** için kullanılır
  (istek kaç ms sürdü gibi). "Mum kapandı mı", defterdeki vade
  ve geçersizleme zamanları, uyarı ve yanıt zaman damgaları
  buna dahildir — hepsi mum zamanlarıyla karşılaştırılır.
  Sapma ölçülemezse analiz durmaz, veri güveni düşer.
- Yalnız kalan aykırı baskı (tek hatalı tik) **silinmez**,
  işaretlenir ve yalnızca fitili komşularından çıkan eşiğe
  çekilir. Açılış ve kapanış hiç değişmez, grafik ham veriyi
  gösterir. Ayırt edici ölçüt büyüklük değil **sürekliliktir**:
  gerçek bir oynaklık patlaması bastırılmaz.
- Ortalamaya dayalı ölçüler tek bir uçuğa teslim olmamalıdır;
  oynaklık medyan tabanlı dayanıklı ölçüyle okunur
  (`analysis/quality.py`).
- **Bot kendi verisinden daha emin olamaz.** Tazelik, delik,
  aykırı baskı, mum kapsamı, saat sapması ve borsalar arası
  fiyat ayrışması tek bir veri güveni puanına indirilir;
  tahminin güveni ve hedef olasılıkları bu puanı aşamaz. Düşük
  güven sinyali susturmaz, iddiasını kısar. Sağlama için
  çekilen veri puana girmelidir: girmezse tek kaynağa güvenmiş
  oluruz.

## Hız

- Bir coinin tam analizi **5 saniyeyi** aşmamalıdır
  (`ANALYSIS_BUDGET_SECONDS`). Süreler ölçülür ve yanıtla döner.
- Yeni bir ağ isteği eklenmeden önce mevcut istekle birleştirilebilir
  mi diye bakılır. Bağlantılar havuzdan alınır, yanıtlar gzip istenir.
- **Analizi bekleten her istek tek dalgada gider.** Dalga sayısı
  gecikmeyi doğrudan çarpar: ayrı beklenen her istek bir
  gidiş-dönüş daha demektir. Python tarafında işçi sayısı iş
  sayısına göre ölçülür (sabit işçi, fazla işi sessizce sıraya
  sokar); uygulama tarafında sembol künyesi, saat sağlaması,
  vadeli veri ve borsa fiyatları ana `Promise.all` içindedir.
  Haber bunun dışındadır, beklenmez.
  `tests/test_speed.py` ile `tests/test_app_engine.py` dalgayı
  sayar.
- Haber ve benzeri yan veriler analizi bloklamaz.

## Veri

- Vadeli piyasa verisi yalnızca **okunur**; bot spot içindir, emir
  göndermez, vadeli işlem açmaz.
- Yeni bir veri kaynağı eklenirken önce "bu, fiyatı okumamıza ne
  katıyor" sorusu yanıtlanır; katkısı yoksa eklenmez.
- Emir defteri görüntüsü tek başına delil sayılmaz; gerçekleşen
  işlemle birlikte okunur (`web/engine/tape.js`). Toplama yalnızca
  uygulamada yapılır, yorum iki motorda da aynıdır.
- Analiz Binance Global verisiyle yapılır; diğer borsalar yalnızca
  fiyatın sağlamasıdır (`market/exchanges.py`). Yanıt vermeyen
  borsa sessizce atlanır, analiz durmaz.
- Borsa rozetleri uygulamanın içinde SVG olarak çizilir; logo ya da
  başka görsel dışarıdan indirilmez.
- **Uyarı ve defter uygulama kapanınca sıfırlanmaz.** Uyarılar
  saklanır ve `ALERT_RETENTION_HOURS` dolunca düşer; defter
  zaten kalıcıdır. Saklanan uyarı yeniden bildirilmez: "nereye
  kadar bildirildi" işareti de saklanır. İkisi de cihazın
  kendisine yazılır, cihazlar arasında paylaşılmaz.
- Üretilen her tahmin sinyal defterine yazılır ve sonucu ölçülür.
  **Kayıt tek başına doğrulanabilir olmalıdır:** giriş bölgesi ve
  çıkış fiyatı kayda girer, getiri bölgenin ortasından ölçülür.
  "Tuttu" demenin sağlaması bu iki fiyat ve kapanış süresidir:
  kullanıcı borsanın grafiğinde hangi aralığa bakacağını
  bilebilmelidir.
- **Karnenin ölçü birimi kayıt değil tahmindir.** Bir coini
  analiz etmek üç kayıt üretir (kısa/orta/uzun); üçü de aynı
  mumları ve aynı yönü okur, üçünü ayrı saymak bir doğru
  tahmini üç isabet gösterir. Grup coin + üretim anıdır,
  kayıtlarının tamamı kapanınca sonuçlanır, sonucu çoğunluk
  verir ve berabere kalırsa tutmadı sayılır.
- **Girilebilirlik okuma anında hesaplanır, saklanan bayrağa
  mahkûm değildir.** `evaluate` yalnızca **açık** kayıtlara bakar;
  bir kayıt kapandıktan sonra bayrağı bir daha güncellenmez. Bir
  düzeltme yalnızca yeni kayıtlara uygulanırsa eski kayıtlar
  yanlış hâlleriyle donar ve karne konuşmaya devam eder.
  `was_enterable` / `wasEnterable` iki bilgiyi birleştirir ve
  ikisi de kaydın kendi alanlarında yazılıdır: tahmin değil
  aritmetik.
- **Giriş bölgesi fiyatın etrafına kurulur, o yüzden sinyal
  doğduğu an girilebilirdi.** Ölçüm bunu saymazsa hızlı kapanan
  her kayıt "girilemedi" yazılır ve karne "hiçbirine
  girilemedi" der. `resolve` yalnızca kayıttan sonraki mumlara
  bakar ve sonucu veren mumun dokunuşunu saymaz; arada mum
  kalmayınca bilgi kayboluyordu. Başlangıç değeri kaydın kendi
  fiyatından okunur (`price_in_zone` / `priceInZone`).
- **Doğru tahmin ile alınabilir tahmin ayrı ölçülür.** Fiyat
  giriş bölgesine hiç uğramadan hedefe giderse tahmin doğrudur
  ama o işleme girilemezdi; kayıt bölgeye değip değmediğini
  taşır ve karne ikisini ayrı gösterir. Belirsizlikte (aynı mumda
  hem giriş hem hedef) temkinli taraf kazanır.
  Eşik değişikliği önerileri ölçülen isabete dayanmalıdır. Defter
  iki motorda da vardır (`signals/journal.py`,
  `web/engine/journal.js`); biri değişirse diğeri de değişir.
- Mum formasyonu tek başına yön kararı vermez; oluştuğu trende
  göre ağırlıklanır (`analysis/patterns.py`). **Eğilim eşiği sabit
  bir yüzde olamaz:** on beş dakikalık mumda %0,6 gerçek bir
  eğilimdir, günlük mumda gürültüdür. Sabit eşikle günlük seride
  "yatay" %4,8'e düşüyor ve neredeyse her formasyon eğilim içinde
  sayılıp güçlü ağırlık alıyordu. Eşik mumun kendi medyan
  hareketinden ölçeklenir (`trend_threshold` / `trendThreshold`);
  `tests/test_trend_scale.py` bağlar. Hedeflerin vadeye göre
  ölçeklenmesiyle aynı kuraldır.
- Para giriş/çıkış ölçümü piyasa geneli içindir, tek coin için
  kullanılmaz.
- **Coin tek başına okunmaz: lokomotife de bakılır.** Bir
  altcoinin kendi grafiği ne söylerse söylesin, BTC sert hareket
  ettiğinde çoğu parite onu takip eder. Korelasyon, beta ve
  BTC'nin kendi hareketi birlikte okunur (`market_alignment` /
  `marketAlignment`). **Korelasyon zayıfsa faktör hiç girmez:**
  bağı olmayan bir coine BTC'nin yönünü dayatmak sinyali bozar.
  Lokomotifin kendisine (BTC) uygulanmaz. Mumlar ana dalgada ve
  önbellekli gelir; ek gidiş-dönüş yoktur.
- **Gösterge, fiyatı doğruluyor mu?** Fiyat yeni tepe yapıyor ama
  RSI ve MACD önceki tepelerinin altında kalıyorsa yükseliş kendi
  içinde zayıflıyor demektir (`divergence`). Bu, göstergenin kendi
  değerinden ayrı bir bilgidir. Yalnızca **son iki salınım**
  karşılaştırılır ve **fiyatın yeni bir uç yapması şarttır**;
  bu şart kalkarsa "ayrışma" her tepede bulunur ve hiçbir şey
  anlatmaz.
- **Gösterge fiyatın değerini okur, yapı davranışını okur.**
  Yükselen tepe / yükselen dip dizisi ile düşen tepe / düşen dip
  dizisi aynı RSI değerinde bile farklı şey anlatır; ikincisi
  hiçbir salınım göstergesinde görünmez (`market_structure` /
  `marketStructure`). Yapı **kırılımı** ise dönüşün en erken
  işaretidir ve **kapanışla** ölçülür: fitille aşmak kırılım
  değildir.
- **Kapanışsız kırılım kırılımın tersidir.** Fitil son dibi
  deler ama kapanış geri alırsa aşağıda duran zararı-durdur
  emirleri toplanmıştır; hareket satış değil satıcının
  tasfiyesidir (`liquidity_sweep` / `liquiditySweep`). Bu ayrım
  olmazsa aynı mum bir yerde "destek kırıldı", başka yerde "dip
  toplandı" diye okunur. Sürtünme süpürme sayılmaz: fitil
  seviyeyi `LIQUIDITY_DEPTH_MIN` (ATR katı) kadar delmelidir.
  `tests/test_market_structure.py` ikisini de bağlar.
- **Vadeler birbirine yapışamaz.** Uzun vade kısa vadeden
  belirgin ölçüde uzağa bakmazsa üç tahmin aynı şeyi söyler ve
  bir doğru tahmin karnede üç isabet gibi görünür. Ölçü ekranda
  durur (odakta "Vade ayrımı" paneli, `SPREAD_MIN_RATIO`) ve
  `tests/test_horizon_spread.py` ile bağlanır: bozulma koddan
  değil gözden de anlaşılmalıdır.
- **Hedef, o vadede beklenen tipik hareketin anlamlı bir bölümü
  kadar uzakta olmalıdır** (`TARGET_MIN_REACH`). Beklenen hareket
  vadeye göre karekökle ölçeklenir; hedef tabanı da onunla
  ölçeklenmezse en yakın yapısal seviye hedef olur, uzun vadeli
  sinyal saatler içinde kapanır ve karne %100 isabet gösterir.
  İki hedef arasındaki açıklık da vadeyle ölçeklenir
  (`TARGET_GAP`).
- **Ölçülmeyen bir yüzde iddia edilmez.** Bot yön için de bir
  "olasılık" söylüyordu: `50 + eğilim × 0,42`. Bu, eğilim
  puanının kılık değiştirmiş hâliydi — deftere yazılmıyor,
  kalibrasyona girmiyor, dolayısıyla hiçbir zaman
  doğrulanamıyordu. Yön artık **puan** olarak yazılır
  (`direction_score`, ortadan başlayan çubuk); ölçülen tek
  olasılık hedefin kendisininkidir. Etiket eşikleri eski
  yüzdelerin tam karşılığında durur (`DIRECTION_STRONG`,
  `DIRECTION_LEAN`); yuvarlanırlarsa hangi coinin "YUKARI"
  sayıldığı sessizce değişir, `tests/test_forecast.py` bağlar.
  Aynı gerekçeyle kadran tek bir büyüklük gösterir: dolgusu ile
  ortasındaki sayı aynı şeydir.
- **Söylenen olasılık, ölçülen olayla aynı olay olmalıdır.**
  Bot "hedefe dokunma olasılığı" söylüyordu ama defter bunu
  ölçmüyor: `resolve` hedef ile geçersizleme arasında bir
  **yarış** görür — sınır önce kırılırsa kayıt tutmadı sayılır,
  fiyat sonradan hedefe gitse bile. Tek bariyerli olasılık bu
  yarıştan her zaman büyüktür; kalibrasyon "%65-80" kovasında
  gerçekleşeni ~%48 gösteriyordu. Sayı iki **gerçek üst sınırın**
  küçüğüdür: hedefe vade içinde hiç dokunulmuyorsa önce de
  dokunulamaz (`barrier_touch`), sınırsız sürede bile hedefe önce
  varma payı bu kadardır (`race_share`). Bu yüzden geçersizleme
  hedeflerden **önce** kurulur. Formül Monte Carlo ile bağlanır
  (`tests/test_touch_probability.py`): yürüyüş fiilen koşturulur,
  sapma dört puanı geçemez.
- **İsabet oranı tek başına yanıltır.** %42 tutturan bir bot,
  ödülü riskinden büyükse kazandırır; ekranda yalnızca oran
  durursa kullanıcı her bakışında "bot piyasayı okuyamıyor"
  sonucunu çıkarır. Karnenin başında **beklenen değer** durur
  (`expectancy` / `record_return`): her sinyale giriş bölgesinin
  **ortasından** girip hedefte ya da geçersizlemede çıkılsaydı
  tahmin başına ne olurdu. Bir vaat değil aritmetiktir; iki fiyat
  da kayıtta yazılıdır. Birim tahmindir, kayıt değil. Aralık
  sıfırın iki yanına yayılıyorsa işaret bile kanıtlanmamıştır ve
  renk verilmez. **Ekrandaki çarpım başlıktaki sayıyı
  vermelidir:** bölüşüm getirinin işaretine göredir (`win_rate`),
  kaydın "tuttu / tutmadı" durumuna göre değil. İkisi farklı
  bölüşümdür — bir tahmin çoğunlukla tutmasa da getirisi artıda
  kapanabilir — ve karıştırılırsa denklem başlığı tutmaz;
  ölçülen veride tutma oranı %33 iken kazandıran tahmin oranı
  %51'di. Özdeşlik: ortalama = pay × kâr + (1 - pay) × zarar.
- **Bot kendi dediğini de ölçer.** İsabet oranı "kaçı tuttu"
  der; kalibrasyon "bot %76 dediğinde gerçekten 76'sı mı
  tutuyor" der. İkisi ayrıdır: her tahmine %90 yazıp %60
  tutturan bot iyi bir isabet oranı gösterir ama ağzından çıkan
  sayı yalandır. Kova birimi kayıttır (olasılığı söyleyen
  kayıttır), **aralık birimi tahmindir**: aynı anda üretilen
  kayıtlar bağımsız değildir, kayıt sayısıyla hesaplanan aralık
  botu olduğundan iyi gösterir. Bot kendi eşiğini bu ölçüyle
  değiştirmez; yalnızca geçmişini önümüze koyar.
- **Yeni iddia geçmişiyle birlikte gösterilir.** Odakta coin
  başına karne durur (`symbol_record` / `symbolRecord`): kaç
  tahmin, kaçı tuttu, Wilson aralığı, son üçü, gerçekleşen
  ortalama süre ve kaçına girilebildiği. Coin başına kayıt
  azdır; aralık geniş çıkar ve öyle görünür.
- **"Nereye kadar" tek başına yetmez, "şu an ne oranla" da
  gerekir.** Aynı tahmin doğduğu anda 2,4:1 olabilir, fiyat
  hedefe yaklaştığında 0,6:1'e düşer — hâlâ geçerli görünürken
  alınmaya değmez. Oran iki motorda da `risk_reward` /
  `riskReward` ile hesaplanır; fiyat geçersizlemenin ya da
  hedefin ötesindeyse oran değil **durum** yazılır, konum
  kırpılmaz.
- **Oran beklenmez, belirsizliği yazılır.** Çok değişkenli bir
  piyasada veri birikmesini beklemek en pahalı hatadır — karar o
  arada verilir. Oran ilk kayıttan itibaren gösterilir, yanında
  Wilson aralığıyla: 1/1 için "%100, gerçek oran %21–100".
  Renk ancak aralık bir tarafa düştüğünde verilir.
- **Kağıt al-sat emir değildir, maliyetli bir sağlamadır** (sahibin
  kararı 2026-12-18). Beklenen değer maliyetsiz bir varsayımdır;
  kağıt hesabı aynı sinyallere sanal bakiyeyle girer: komisyon ve
  kayma iki yönde, nakit sınırlı, coin başına tek işlem, açık işlem
  sınırı, spotta açığa satış yok (yalnız kural onaylı yükseliş).
  Doğrulanmamış sonuç işlem sayılmaz; işleme dönüşmeyen sinyal
  nedeniyle sayılır. Hesap defterden okunur, ağa çıkmaz
  (`signals/paper.py`, `web/engine/paper.js`, `PAPER_*`;
  `tests/test_paper.py` eşliği bağlar). Gerçek al-sat bu kapsamın
  dışındadır.
- **Orion karneyi okur, hesabı EK BOT yapar.** Defter her ölçüldüğünde
  kısa bir özet cihaza yazılır (`signalbot.scorecard`; `signals/scorecard.py`,
  `web/engine/scorecard.js`): tahmin isabeti ve Wilson aralığı, beklenen
  değer, kağıt hesabı, en iddialı kalibrasyon kovası ve vadesi geçip
  ölçülmemiş kayıt sayısı. Orion (Mike › Lyra) bu özeti olduğu gibi okur,
  yeniden hesaplamaz ve EK BOT'un eşiğine dokunmaz. Özet ağa çıkmaz;
  `tests/test_scorecard.py` eşliği bağlar.
- **Karne, botun sinyalini her okumadan ayırır.** Defter bir coin
  açıldığında kurallar "BEKLE" dese de kayıt yazar; kayıt
  atılmaz (veri değerlidir) ama sinyal sayılmaz. Kural onaylı
  tahminlerin oranı ayrı gösterilir.
- Tahmin "nereye kadar gider" ile birlikte "nereden girilir"i de
  söyler: giriş bölgesi oynaklık, en yakın destek/direnç ve
  senaryo sınırıyla sınırlanır; sınırın içine taşamaz.
- **Açık tahmini olan coin listede işaretlidir.** Sembolün önünde
  nokta, alt satırda hedef fiyatı. Satırı basılı tutunca giriş,
  hedef ve geçersizleme listeden çıkmadan açılır; kart yalnızca
  *zaten üretilmiş* tahmini gösterir, yeni analiz başlatmaz —
  o, listeyi yirmi tam analize çevirirdi.
- Arka plan taraması favorileri **ve** açık sinyali olan coinleri
  izler. Analiz edilmiş bir coinin hedefi, favori olmasa da
  bildirilir.
- Bot tavsiyesi sıralama sonucudur; aday eşikleri karşılamıyorsa
  öneri üretilmez, zorlama aday gösterilmez.
- **Şu anda girilebilir coinler ayrı bir listedir.** Karnedeki
  "girilebilirdi" ölçüsü geçmişe bakar; ana ekrandaki liste **şu
  ana** bakar: fiyatı bu dakika bir giriş bölgesinin içinde olan
  coinler (`enterable_now` / `enterableNow`). Bölgeye giren
  düşer, çıkan kalkar; senaryosu bozulmuş tahmine girilmez.
  Sıralama ucuz kenardan yapılır. Liste yerel okur — açık
  tahminlerin bölgeleri defterde, fiyatlar taramanın elinde — o
  yüzden piyasa çekimine bağlanmaz, kendi turu vardır.
- **Girilebilirlik ayrı bir karne kutusu değildir.** Giriş
  bölgesi fiyatın etrafına kurulduğu için her sinyal doğduğu an
  girilebilirdir; ölçüldü, 12 kaydın 12'si. Ayrı kutu sonsuza
  kadar %100 yazardı. Karnede yalnızca **kural onayı** ayrımı
  kalır.
- **Tahmin şeridi sonucu gösterir.** Son yirmi dört tahmini
  olduğu gibi almak şeridi gri bloklara çeviriyordu: tahminler
  sonuçlanmadan birikiyor, en yenisi hep açık oluyor ve ekran
  bozuk gibi görünüyordu. Şerit sonuçlanmış tahminlerden kurulur,
  açık olanlar yalnızca sona iliştirilir.
- **Arka plan tam analizi bir öncelik sırasıyla döner.** Havuz
  (`buildSweepPool`): botun iki tavsiyesi, favoriler, ilk 20
  yükselen. Sınıra (`sweepMaxSymbols`) takılınca sondaki elenir
  ve aynı coin havuza iki kez girmez.
- **Taramanın tazelik ölçüsü saat değil mum kapanışıdır.**
  Analizin çıktısı ancak yeni bir mum kapandığında değişir;
  sabit süreli bir sayaç iki türlü de yanılır — erken sorarsa
  istek boşa gider, geç sorarsa kapanmış mum beklemede kalır
  (`sweepDue`). Taban süre (`sweepMinSeconds`) yalnızca mumun
  sık kapandığı dilimler içindir. Tur bir mumdan uzun sürmez,
  yoksa sıranın sonundaki coinler kalıcı olarak bir mum
  geriden gelir.
- **Havuzun büyüklüğü istek hızını belirlemez.** Hız adım
  sıklığındadır (`sweepStepSeconds`): her adımda **tek** coin
  analiz edilir; sırası gelen coin tazeyse adım harcanmaz,
  atlanır. Havuzu büyütmek yalnızca tam turu uzatır. Bu kural
  bozulursa arka plan taraması sessizce pahalılaşır;
  `tests/test_sweep_pool.py` en yoğun anki hızı, yerleşik
  düzendeki ortalama hızı ve tur süresini birlikte bağlar.
- **Tavsiye gereksiz yere değişmez.** Sıralama her turda sıfırdan
  yapılınca öneri titriyordu: en iyi iki skor arasındaki fark
  binde birkaçtır, fiyatın normal oynaması sıralamayı
  değiştirmeye yeter ve ekran altı saniyede bir yenilenir.
  Mevcut aday `PICK_SWITCH_MARGIN` kadar belirgin bir farkla
  geçilmedikçe yerinde kalır; eşiklerini kaybederse beklemeden
  düşer ve yerine **en iyi** aday gelir, listedeki ilk aday
  değil. Seçim **cihaza yazılır**: yalnızca bellekte
  tutulunca uygulama her açıldığında sıralama sıfırdan yapılıyor
  ve öneri değişiyordu. Saklanan seçim `pickMemoryHours` sonra
  çıpa olmaktan çıkar.
- **İki sayım birimi aynı ekranda karışmamalı.** Karne
  kutuları tahmin sayar, "Vadeye göre" ile "Kalibrasyon" kayıt
  sayar. Bir kaydın "tutmadı" olup kutularda görünmemesi
  doğrudur (tahmini henüz kapanmamıştır) ama söylenmezse hata
  sanılır; ekran farkı kendi yazar.
- **Favori listesi tüm künyelerden süzülür.** İlk 20 yükselen /
  düşen / hacim listelerinin birleşimini süzmek, o üç listeye
  girmeyen bir coini favoriye eklemeyi sessizce etkisiz bırakır:
  aramadan bulunan sakin bir coin yıldızlanır, yıldız görünür ama
  liste boş kalır. Favori kullanıcının seçimidir, piyasanın
  sıralamasının artığı değil (`favorite_tickers` /
  `favoriteTickers`). Süzme önbelleğin dışında, okuma anında
  yapılır; yıldıza dokunan kullanıcı piyasa turunu beklemez.
  **Hacim eşiği de favoriye uygulanmaz:** `SCAN_MIN_QUOTE_VOLUME`
  piyasa listeleri içindir. Künye kümesi o eşikle süzülüp
  favoriler de oradan okunursa, ince piyasadaki bir coini
  yıldızlamak yine sessizce etkisiz kalır — hata bir katman
  altına iner. İnce coin listede görünür, "İNCE" diye
  işaretlenir ve sinyali K2 tarafından engellenir.
- **Tarama geniş, sinyal sıkıdır.** "Listede görünsün mü"
  (`SCAN_MIN_QUOTE_VOLUME`) ile "sinyal üretilsin mi" (kural K2,
  `RULE_MIN_QUOTE_VOLUME`) ayrı eşiklerdir ve birleştirilmez.
  Liste piyasayı olduğu gibi göstermelidir; ince piyasadaki coin
  listede görünür, işaretlenir ve K2 tarafından engellenir.

## EK BOT Trader (sahibin kararı 2026-12-22)

- Trader EK BOT'un parçası değil, onun **okuyucusudur**: Orion'da (`Jarvis-/orion-core/trader/`) durur, adaylarını
  bu deponun defterinden (`signalbot.journal`) okur. EK BOT'un analizi, kuralları ve eşikleri Trader için değişmez;
  EK BOT kendisi yine emir göndermez.
- Şu an yalnız gölge mod; gerçek emir yetkisi sahibin ayrı onayına bağlıdır. Ayrıntı `Jarvis-/docs/TRADER.md`.

## Siena, video (sahibin onayı 2026-12-27)

- Siena EK BOT'un içerik üreticisidir ama kodu Orion'dadır (`Jarvis-/orion-core/video/`, `app/exec/Siena*.kt`).
  Buradaki tek parça alt çubuktaki "Video" bağlantısıdır (`/__video`, `.orion-only`); tek başına EK BOT'ta görünmez.
- Defteri yalnız okur; analiz, kural ve eşikler Siena için değişmez. Hiçbir şeyi kendiliğinden paylaşmaz.

## Bildirim

- **Kapatılan bildirim, hiç olmayan bildirimdir.** Sürekli izleme
  açıkken bot iki dakikada bir tarar; kısıtsız bırakılırsa
  kullanıcı bildirimleri tamamen kapatır. Üç kısıt vardır ve
  hepsi kullanıcınındır: sessiz saatler, coin başına bekleme,
  yalnızca favoriler.
- **Geçersizleme bildirimi her kısıtı deler.** Senaryonun
  bozulduğunu sabaha bırakmak, susmanın pahalıya patladığı tek
  durumdur.
- Kısıt yalnızca telefonun ses çıkarmasını engeller; uyarı
  listede yine görünür.
- **Uyarı listesi tür tür toplanır.** Aynı türden ardışık
  uyarılar tek satırda birleşir, dokununca açılır; hedef ve
  geçersizleme hiçbir zaman gruplanmaz — gruplamanın tek amacı
  bu ikisinin öne çıkmasıdır. Gün ayracı ("Bugün / Dün") cihazın
  yerel gününe bakar; sessiz saatlerle aynı gerekçe, borsa saati
  kuralının ikinci bilinçli istisnası.
- **Telefona düşen her bildirim uygulama içindeki uyarı
  listesinde de vardır.** Arka plan taraması uygulamadan ayrı bir
  süreçtir; gönderdiği bildirimi belleğe değil cihaza yazar
  (`WatchScanner.logNotification` → `KEY_ALERT_LOG`), uygulama
  açılınca listeye katılır (`mergeNativeAlerts`) ve kayıt
  temizlenir. Kimlikle tekilleştirilir: aynı bildirim iki kez
  listeye girmez. Bildirimi görüp uygulamada bulamamak, botun
  yanıldığını sanmaya yol açar.
- Sessiz saatlerin ölçüsü **cihazın yerel saatidir**, borsanın
  değil: "gece 03:00" kullanıcının gecesidir. Bu, borsa saati
  kuralının bilinçli tek istisnasıdır.
- Karar üç yerde yazılıdır (`signals/notify.py`,
  `web/engine/notify.js`, `android/.../NotifyPolicy.java`);
  `tests/test_notify_policy.py` üçünü karşılaştırır.

## Uygulama kapalıyken

- **"Arka plan" ile "kapalı" aynı şey değildir.** Ekran kapalıyken
  sistem uykuya (Doze) girer; cihazı uyandırmayan alarm hiç
  çalışmaz, sıradan alarm belirsiz süre ertelenir. Alarm
  `ELAPSED_REALTIME_WAKEUP` + `setAndAllowWhileIdle` olmalıdır ve
  tek seferlik olduğu için her tarama sonunda yeniden kurulur.
- Tarama ağa çıkar; iş bitmeden telefon uyumasın diye kendi
  uyanıklık kilidi alınır ve her koşulda bırakılır.
- Sürekli izleme (`ScanService`) ön plan servisidir. Android bunu
  yalnızca kalıcı bildirimle veriyor; bu yüzden varsayılan
  kapalıdır, kullanıcı açar. Kalıcı bildirim gizlenmez.
- Sınır dürüstçe söylenir: kullanıcı "zorla durdur" derse ya da
  üretici katmanı süreci öldürürse hiçbir yöntem çalışmaz.
  Uygulama pil kısıtlamasını ölçer ve ayar ekranını açmayı önerir;
  ayarı kendi adına değiştiremez.

## Kurallar

- Sinyal kararı `signals/rules.py` içindeki adlandırılmış kurallarla
  verilir. Yeni bir koşul eklenecekse kural olarak eklenir; koda
  gömülü sihirli eşik yazılmaz.
- Eşikler `config.py` üzerinden ortam değişkeniyle ayarlanabilir olmalı.
- Engelleyici kurallar (veri kalitesi, likidite, aşırı uzama)
  atlanamaz.

## Test

- `./run_tests.sh` internete çıkmadan çalışır ve çalışmaya devam
  etmelidir. Binance ve haber kaynakları testte taklit edilir.
- **Sahte veri gerçeğin ölçüsünü taşımalıdır.** Sentetik mum
  üreticisi oynaklığı mum boyuna göre ölçekler
  (`tests/synthetic.py`); sabit gürültüyle günlük mum on beş
  dakikalıkla aynı yüzdeyi oynar, üç vadenin hedefi kaçınılmaz
  olarak yapışır ve hiçbir test vade ayrımının bozulduğunu
  göremez. Ayrımın kaynağı gerçek veride de budur.
- Analiz ya da kural değişikliği test edilmeden gönderilmez.

## Arayüz

- **Orion'a özel parçalar yalnız Orion'da görünür** (2026-12-23).
  Trader sekmesi, karga düğmesi, Orion coin kataloğu ve
  `/__controls` bağlantısı `.orion-only` sınıfındadır; Orion
  EK BOT'u aynı adreste açar ama `SignalBotNative` köprüsünü
  vermez (`IN_ORION`). Tek başına EK BOT ve tarayıcı modu
  bunları göstermez, ağdan görsel çekmez.

- Uygulamanın adı **EK BOT**'tur; kullanıcıya görünen her yerde
  bu ad kullanılır (paket adı `com.signalbot.app` olarak kalır).
- Liste düzeni OKX'inkine yakındır: altı çizgili sekmeler, ince
  çizgiyle ayrılmış düz satırlar, sabit genişlikte dolgulu
  değişim rozeti ve 24 saatlik mini grafik. Mini grafik listeyi
  **bekletmez**: satırlar önce çizilir, veri arkadan gelir,
  gelmezse satır eksiksiz görünmeye devam eder. Sonuç
  önbelleğe alınır (`SPARK_CACHE_SECONDS`) ve sembol sayısı
  sınırlıdır (`SPARK_MAX_SYMBOLS`). Renk düzeni kullanıcının onayladığı
  tasarımdan gelir (açık gri zemin, beyaz kartlar, mint yeşil
  vurgu): açık tema varsayılan, koyu tema seçenek. Renkler yalnızca CSS değişkenlerinden gelir; grafiğe
  ya da bileşene sabit renk yazılmaz.
- Canlı veri önce WebSocket ile alınır; akış yoksa REST'e düşülür.
- Emir defteri grafiğin altındadır ve saniyede bir yenilenir;
  akış kapalıyken bunun için yalnızca `/api/book/` kullanılır,
  tam analiz saniyede bir çalıştırılmaz.
- Kural panosu ekranda yer kaplamaz: tek satır toplam not
  gösterilir, ayrıntı dokununca açılır. Veri güveni gerekçeleri
  kaç puan götürdükleriyle birlikte listelenir: puan tek başına
  bir şey anlatmaz, neden düştüğü anlatır.
- Odakta **senaryo şeridi** fiyatı giriş, hedef ve geçersizleme
  arasına tek boyutta yerleştirir. Etiketler çakışırsa önem
  sırasına göre elenir; fiyat etiketi her zaman kalır.
- Zaman dilimi uyumu ok değil **çubuk** ile gösterilir: ortadan
  başlar, sağa taşan yükseliş, sola taşan düşüş, uzunluk gücü
  verir. Hangi dilimin ters baktığı görünmelidir.
- Ana sayfada **liste ilk ekranda görünür**. Piyasa nabzı ve bot
  tavsiyesi tek satır şerittir; ayrıntı dokununca açılır. Özet
  kartları listeyi aşağı itmez.
- Uygulama arka plandayken sorgu yapılmaz; zamanlayıcılar durur,
  öne gelince tazelenir. Arka plan izlemeyi native tarama yapar.
- **Geri tuşu uygulamanın içinde gezinir.** Tek sayfalık arayüzde
  WebView geçmişi yoktur; sıradaki adım JS tarafında belirlenir
  (bakış kartı → tam ekran → odak → sekme → çıkış) ve native
  tarafa bildirilir (`setCanGoBack` / `window.SBGoBack`). Geri
  tuşu ancak gidilecek yer kalmadığında uygulamadan çıkar.
- Defterin üstünde **tahmin şeridi** durur: her blok bir tahmin
  grubudur, rengi sonucudur, sırası eskiden yeniye. Kayıt satırına
  dokununca giriş / hedef / geçersizleme ve kural kararı açılır —
  karne bir oran değil, tek tek doğrulanabilir kayıtlar olmalıdır.
  Kartta grafiğe çıkan bir yol durur: kayıt "nerede olduğu"nu
  gösteremezse doğrulanabilir değildir. Oradan gidildiğinde
  geçmiş iz katmanı açılır — gelinen soru odur.
- **Defter arka planda da ölçülür.** Ölçüm yalnızca İsabet
  ekranı açıldığında yapılırsa kullanıcı o sekmeye girmedikçe
  hiçbir tahmin kapanmaz ve karne "veri girmiyor" gibi durur.
  Tur zamanlayıcıya bağlıdır ve uygulama öne gelince de bir kez
  çalışır; vadesi gelmemiş kayıt atlandığı için çoğu tur ağa hiç
  çıkmaz.
- **Giriş bölgesine değme bilgisi silinmez.** Kayıt yaşlandıkça
  çekilen mum penceresi giriş anını dışarıda bırakabilir; yeniden
  hesap "değmedi" derse olmuş bir şey olmamış olur.
- Ölçüm saate değil **mum kapanışına** bağlıdır: yeni mum
  kapanmadan aynı kayıt yeniden indirilmez. Aynı kural odak
  ekranı için de geçerlidir — tam analiz bir sonraki kapanışa
  kurulur, sabit süreli tura bağlanmaz.
- **Sonuç değişmediyse ekran baştan kurulmaz.** Gövdenin
  yeniden yazılması tuvali yeni bir eleman yapar: grafik boşalır,
  defter sıçrar, imleç kaybolur. Analizin imzası karşılaştırılır;
  aynıysa yalnızca grafik yeniden çizilir.
- Grafik çizimi kareye sıkıştırılır: akıştan gelen her tik ayrı
  bir tam çizim yaptırmaz.
- Grafik zaman dilimleri 1 dk, 2 dk, 5 dk, 10 dk, 15 dk, 30 dk,
  60 dk, 2 saat, 4 saat, 24 saattir (sahibin mobil tasarımı
  2026-12-23; tek kaynak `web/market-ui.js`). 2 dk ve 10 dk
  borsada yoktur: 1 dk ve 5 dk kapanmış mumlarından UTC
  sınırıyla toplanır, eksik yarıdan sahte mum üretilmez.
  **Seçici tam ekranda da bulunur:** tam ekran sayfayı örttüğü
  için sayfa akışındaki şerit erişilemez olur, grafiğin içinde
  ikinci bir şerit durur. İkisi tek karar noktasından yönetilir
  (`applyInterval`), yoksa seçim birinde değişip diğerinde
  kalır. Vade
  tahminleri kendi dilimlerini kullanır; grafikteki seçim onları
  değiştirmez — bu yüzden dilim değişimi tam analizi yeniden
  çalıştırmaz, yalnızca mumları indirir.
- Grafikte **hacim şeridi** mumların altındadır: hacimsiz bir
  yükseliş ile hacimli bir yükseliş aynı şey değildir. Ortalamanın
  belirgin üstündeki çubuklar koyu çizilir.
- Grafikte parmak yana sürüklenince **mum imleci** açılır: o mumun
  saati ve dört fiyatı üstteki şeritte görünür. İmleç açıkken
  künye çizilmez, ikisi aynı köşeyi paylaşır. Dikey hareket
  imleci açmaz — sayfa kayabilmelidir.
- Grafikte üç seviye görünür: **giriş bölgesi** (mavi kesikli
  çerçeve, dolgusuz), **hedef bölgeleri** (dolgulu bant ve
  hedefin üstünde düz çizgi) ve **geçersizleme** (kesikli
  kehribar). Üçü de sağ eksende etiketlidir. Etiketler
  çakışırsa önem sırasına göre elenir, çizgi yine de çizilir.
- Seviyelerin adı ve fiyat aralığı **sol üst künyede** toplanır;
  bant içine yazı yazılmaz. Yer daralırsa hedef elenir, giriş ve
  geçersizleme kalır.
- Grafik yakınlaştırılabilir: düğme, fare tekerleği ve iki
  parmak aynı kademe listesini kullanır. Yakınlaştırma yalnızca
  çizimi etkiler — ağdan yeni mum istenmez, seçim saklanır.
  Düğme dokunuş anında uygular; dokunmatikte "click" beklenmez.
- Grafik köşesindeki düğmeyle tam ekran açılır ve **yatağa
  döner**: mum grafiği yataya doğru okunur. Uygulama dikey
  kilitlidir, kilit yalnızca tam ekran süresince kaldırılır.
  Ölçü CSS'ten gelir, yalnızca yeniden çizilir.
- Mum saatleri grafiğin **üst şeridinde** durur; etiket sayısı
  genişliğe göre ölçülür — sabit bir üst sınıra bağlanmaz, yoksa
  yatay tam ekran dikey ekranla aynı sayıda saat gösterir ve
  saatler "gitmiş" gibi durur (`TIME_LABEL_WIDTH`). Gün içi dilimlerde saat:dakika,
  günlük ve üstünde tarih.
- **Seviyeler ileriye bakar.** Bantlar ve seviye çizgileri
  tuvalin yalnızca sağ bölümüne çizilir; sol bölümde giriş ve
  geçersizleme için ince noktalı bir iz kalır. Hedeflerin izi
  çizilmez, yoksa sol bölüm çizgi yığınına döner.
- **Kapanmış tahminlerin izi grafikte açılabilir.** Giriş
  bölgesi kesikli mavi çerçeve, çıkış noktası sonucun renginde.
  Katman **varsayılan kapalıdır** ve yalnızca sol bölüme
  çizilir: sağ bölüm açık senaryonun yeridir, ikisi çakışırsa
  grafiğin asıl işi bozulur. Çizim birimi kayıt değil
  **tahmindir** ve en yeni altı tahminle sınırlıdır; üç vadeyi
  ayrı çizmek tuvali çizgi yığınına çevirir.
- Göstergeler seviye renklerini kullanamaz: EMA'lar nötr gridir.
  Aynı rengi paylaşan iki farklı şey grafiği okunmaz yapar.

## Dil

- Arayüz, günlükler ve kullanıcıya görünen tüm metinler **Türkçe**.
- Kod, değişken ve fonksiyon adları İngilizce; açıklamalar Türkçe.
- Uyarı metnindeki fiyat **altı anlamlı basamakla** yazılır
  (`signal_price` / `signalPrice` / `WatchScanner.trim`). Sabit
  basamak sayısı kuruşluk coin ile üç haneli coine birden
  yetmez; bilimsel gösterim de bildirimde okunmaz. Üç motor aynı
  metni üretir.
- İngilizce gelen haber başlıkları Türkçeleştirilir. Sözlük tek
  dosyadadır (`web/engine/lexicon.js`); Python tarafı aynı
  dosyayı okur, ikinci bir kopya tutulmaz. Çeviri kusurlu
  olabileceği için orijinal başlık hiç atılmaz.
- Dış bir çeviri servisine bağımlılık kurulmaz.

## Uyarı

Üretilen hedefler olasılık hesabıdır. Arayüzde yatırım tavsiyesi
olmadığı belirtilmeden sinyal gösterilmez.
