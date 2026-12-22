# EK BOT

Binance Global spot verisiyle çalışan, telefonda uygulama gibi
kullanılan kripto sinyal botu. Tek işi vardır: piyasayı tarar,
**ilk 20 yükselen** ve **ilk 20 düşen** coini listeler, seçilen
coine odaklanır ve **kısa / orta / uzun vade hedef bölgelerini**
olasılıklarıyla birlikte gösterir.

Ek Python paketi gerekmez; yalnızca standart kütüphane kullanılır.

**API anahtarı gerekmez.** Kullanılan Binance uçlarının tümü
herkese açıktır (`api.binance.com` ve `fapi.binance.com` public
REST + WebSocket). Bot emir göndermez, bakiye okumaz, cüzdana
dokunmaz — bu yüzden anahtar da, imzalı istek de gerekmez.
Binance hesabınıza uygulamada giriş yapmanız istenmez.

---

## Kurulum ve çalıştırma

### Termux (Android)

```bash
pkg install python git
git clone <depo-adresi> signal-bot
cd signal-bot
./start.sh
```

Sonra tarayıcıda `http://127.0.0.1:8000` adresini aç.

### Sunucu modu (isteğe bağlı)

Bilgisayarda ya da Termux'ta sunucuyu çalıştırmak isterseniz analiz
Python motoruyla yapılır; arayüz aynıdır.

### Uygulama olarak kullanma (PWA)

1. Adresi Chrome ile aç.
2. Menü → **Ana ekrana ekle**.
3. Simgeden aç: tam ekran, adres çubuğu yok, kendi ikonu var.

Uygulama kabuğu service worker ile önbelleğe alınır; bağlantı
koptuğunda son görünüm korunur, piyasa verisi ise her zaman
canlı çekilir.

### Masaüstü / sunucu

```bash
SIGNALBOT_HOST=0.0.0.0 SIGNALBOT_PORT=8000 ./start.sh
```

> `0.0.0.0` ile açarsanız uygulama yerel ağdaki herkese açılır.
> Güvenilmeyen ağlarda `127.0.0.1` tercih edin.

---

## Uygulama (APK) — sunucu gerekmez

**Termux gerekmez, sunucu gerekmez:** arayüz ve analiz motoru
APK'nın içindedir, uygulama Binance'e doğrudan bağlanır.

### İndirme

| Yol | Nereden |
|---|---|
| Son yapı | [`surum-son`](https://github.com/Eskay9633/signal-bot/releases/tag/surum-son) yayını — main'e her gönderimde tazelenir, bağlantı sabit kalır |
| Belirli sürüm | `v` ile başlayan etiket gönderilir (örn. `v4.6`); o sürüm için ayrı bir yayın açılır |
| Depodan | `android/dist/signalbot.apk` |

Depo gizli olduğu için indirme bağlantısı telefonda GitHub'a giriş
yapılmasını ister. Kurulumda "bilinmeyen kaynaklara izin ver"
uyarısı onaylanır.

- Favori coinler uygulama kapalıyken de taranır: sert hareket,
  **hedefe ulaşma** ve **senaryo bozulması** telefon bildirimi olur
- Android 7.0 ve üzeri
- Yeniden üretmek için: `./android/build_apk.sh` (Android SDK gerekmez)

Ayrıntı: [android/README.md](android/README.md)

### İki motor, tek davranış

Aynı analiz iki yerde çalışabilir:

| Mod | Motor | Ne zaman |
|---|---|---|
| Uygulama / tarayıcı | `web/engine/*.js` | Sunucu yoksa (varsayılan) |
| Sunucu | Python (`signals/`) | `./start.sh` çalışıyorsa |

Arayüz açılışta sunucuyu yoklar; yoksa motoru kendi içinde çalıştırır.
`tests/test_parity.py` iki motorun aynı girdiye aynı yanıtı verdiğini
her testte doğrular — biri değişip diğeri unutulursa test kırılır.

---

## Veri kaynakları ve okuma

| Kaynak | Ne veriyor | Nasıl okunuyor |
|---|---|---|
| Spot mum (kapanmış) | Trend, momentum, oynaklık | Yarım mum analize girmez |
| Emir defteri (20 seviye) | Anlık arz/talep, duvarlar | Saniyelik akış, grafiğin altında |
| aggTrades (500 işlem) | Gerçek alıcı/satıcı baskısı | Toplulaştırılmış, geniş pencere |
| Canlı derinlik + işlem akışı | Manipülasyon kalıpları | Emilim, sahte duvar, buzdağı |
| Vadeli piyasa | Kaldıraçlı tarafın konumlanması | Fonlama, açık pozisyon, long/short |
| Hacim profili | Fiyatın gerçekten işlem gördüğü bölgeler | POC ve değer alanı |
| Diğer borsalar (5 adet) | Fiyat piyasa geneli mi, tek borsaya mı özgü | Binance referans, fark yüzdesi |
| Mum formasyonları | Dönüş ve devam işareti | Trende göre ağırlıklı, son 3 mum |
| Piyasa para akışı | Paranın yükselene mi düşene mi aktığı | 24s hacim, yön ayrımı, BTC payı |
| Açık kaynak haber | Olay riski | Coin bazlı filtre, olumlu/olumsuz |

**Vadeli veri neden var:** bot spot içindir, vadeli işlem yapmaz.
Ama kaldıraçlı tarafın konumlanması (fonlama pahalıysa long
kalabalık, açık pozisyon artarken fiyat düşüyorsa yeni satıcılar
geliyor) spot fiyattan önce sinyal verir. Yalnızca okunur.

---

## Emir akışı okuması — manipülasyon

Emir defteri manipüle edilebilir, akış edilemez. Uygulama canlı
derinlik görüntülerini ve gerçekleşen işlemleri biriktirip üç
kalıbı arar:

| Kalıp | Ne görünür | Ne oluyor |
|---|---|---|
| **Emilim** | Agresif alım baskın ama fiyat kıpırdamıyor | Karşıda pasif satıcı var: **gizli satış** |
| | Agresif satış baskın ama fiyat düşmüyor | Karşıda pasif alıcı var: **gizli alım** |
| **Sahte duvar** | Büyük emir işlem görmeden kayboluyor | Destek/direnç oyunu |
| **Buzdağı** | Aynı seviye defalarca yeniden doluyor | Görünen küçük, arkadaki emir büyük |

Sonuç emir defterinin hemen altında **GİZLİ ALIM / GİZLİ SATIŞ /
SAHTE DESTEK / SAHTE DİRENÇ / AKIŞ NORMAL** olarak yazar,
gerekçesiyle birlikte. Akış tahminin tam tersini güçlü biçimde
gösteriyorsa **K12 kuralı sinyali keser**.

Toplama uygulamada canlı akıştan yapılır; yorum iki motorda da
aynıdır ve eşlik testiyle sabitlenir.

---

## Borsa fiyatları — tek kaynak değil

Analiz **Binance Global** verisiyle yapılır ve orada işlem yapılır;
bu değişmedi. Ama fiyatın sağlaması için beş borsa daha okunur:

| Borsa | Rozet |
|---|---|
| Binance Global *(referans)* | sarı **B** |
| OKX | koyu **O** |
| Bybit | turuncu **Y** |
| KuCoin | yeşil **K** |
| MEXC | mavi **M** |
| Gate.io | lacivert **G** |

Her satırda borsanın rozeti, adı, fiyatı ve **Binance'e göre farkı**
yazar. Rozetler uygulamanın içinde SVG olarak çizilir; dışarıdan
görsel indirilmez, APK tek başına çalışır.

**Neden gerekli:** tek borsada oluşan sapma o borsanın likidite
sorunudur ya da orada yürüyen bir oyundur — piyasanın yönü değildir.
Hareket birkaç borsada birden görülüyorsa gerçektir.

| Borsalar arası fark | Okuma |
|---|---|
| %0.35 altı | `BORSALAR UYUMLU` — fiyat piyasa geneliyle uyumlu |
| %0.35 – %0.90 | `HAFİF AYRIŞMA` — hareket henüz her yere yayılmamış |
| %0.90 üstü | `AYRIŞMA VAR` — likidite sorunu ya da yürüyen bir oyun |

Ayrıca Binance'in diğerlerinin ortalamasına göre **primi** ölçülür:
yön yukarı ve Binance primliyse hareket ağırlıkla Binance'tedir,
diğerleri henüz takip etmemiştir. Kural **K13** bunu yazar.

Borsa fiyatı **yan veridir**: hepsi yanıtsız kalsa bile analiz
üretilir, yalnızca karşılaştırma kartı boş kalır. Zaman aşımı 1.5
saniyedir ve istekler paraleldir.

Kod: `market/exchanges.py` + `signals/quotes.py` —
`web/engine/quotes.js`

---

## Zaman dilimi uyumu

15 dakikalık grafikte alım işareti çıkabilir; ama günlük grafikte
düşüş sürüyorsa o işaret çoğu zaman sadece bir tepki yükselişidir.

Her zaman diliminin trend yapısı ayrı okunur (EMA20 / EMA50
açıklığı) ve **üst dilim daha ağır basar**:

| Dilim | Ağırlık |
|---|---|
| 1m | 0.4 |
| 15m | 0.8 |
| 1h | 1.0 |
| 4h | 1.3 |
| 1d | 1.8 |

Etiketler: `TAM UYUM`, `ÇOĞUNLUK UYUMLU`, `KARIŞIK`, `YÖN YOK`.
En üst dilim ters yöndeyse ayrıca uyarı yazılır.

**K3'ten farkı:** K3 üç vadenin *tahminlerini* karşılaştırır, bu
kural mumların *gerçek trendini*. Biri modelin ne dediğini, diğeri
piyasanın ne yaptığını ölçer. Kural **K14** bunu yazar.

Kod: `signals/timeframes.py` — `web/engine/timeframes.js`

---

## Mum formasyonları

Formasyon tek başına sinyal değildir; **trendin neresinde**
oluştuğuna göre değer kazanır. Düşüşün dibinde yutan boğa mumu
ile yükselişin tepesinde aynı mum aynı şeyi anlatmaz.

| Formasyon | Yön | Anlamlı olduğu yer |
|---|---|---|
| Çekiç / ters çekiç | Yukarı | Düşüş sonrası |
| Kayan yıldız | Aşağı | Yükseliş sonrası |
| Yutan boğa / ayı | Yön belirtir | Karşı trendin sonunda |
| Sabah / akşam yıldızı | Yön belirtir | Üç mumluk dönüş |
| Üç asker / üç karga | Yön belirtir | Devam işareti |
| İçeri mum (inside bar) | Nötr | Sıkışma, kırılım beklentisi |
| Doji | Nötr | Kararsızlık |

Son üç mum azalan ağırlıkla okunur (`1.0 / 0.6 / 0.35`): en son
mumun formasyonu en çok, üç önceki en az sayılır. Toplam yön
`build_bias` içinde **15 numaralı etken** olarak tahmine girer.

Kod: `analysis/patterns.py` — `web/engine/patterns.js`

---

## Piyasaya para giriş / çıkış

Coin bazlı değil, **piyasa geneli** ölçülür: 24 saatlik işlem
hacmi yükselen ve düşen coinler arasında nasıl bölünmüş?

- **Giren**: yükseliş kaydeden coinlerin toplam USDT hacmi
- **Çıkan**: düşüş kaydeden coinlerin toplam USDT hacmi
- **Net yön**: `(giren − çıkan) / toplam` — yüzde olarak
- **BTC payı**: toplam hacmin ne kadarı BTC'de. Pay yükselirken
  net yön negatifse para altcoinden BTC'ye kaçıyor demektir.

Etiketler: `PARA GİRİŞİ`, `PARA ÇIKIŞI`, `YATAY`.

Kod: `signals/picks.py` — `web/engine/picks.js`

---

## Bot tavsiyesi — iki aday

Favorilerin **dışından** iki coin önerilir. Öneri emir değildir,
sıralama sonucudur; eşikler `signals/picks.py` içindedir.

**Yükselen aday** — hareketi başlamış ama uzamamış olan:

| Koşul | Eşik |
|---|---|
| En az hacim | 20M $ |
| Değişim aralığı | %1 – %15 |
| Günlük aralıktaki yer | en fazla %92 (tepeye yapışmamış) |

**Riskli aday** — kazancı da kaybı da büyük olan:

| Koşul | Eşik |
|---|---|
| Hacim aralığı | 3M – 120M $ (likit ama küçük) |
| Değişim aralığı | %3 – %40 |
| En az gün içi salınım | %6 |

İki aday hiçbir zaman aynı coin olmaz; favoriler ve yükselen
aday riskli seçimden çıkarılır. Aday bulunamazsa `null` döner —
zorlama öneri üretilmez.

---

## Ölçülen isabet — defter

Bot her tahmini deftere yazar: hangi coin, hangi vade, hedef nerede,
senaryo sınırı nerede. Sonradan mumlarla ölçer:

- **tuttu** — hedefe, senaryo sınırından önce değdi
- **tutmadı** — önce senaryo sınırına değdi
- **süre doldu** — vade bitti, ikisi de olmadı

**İsabet** sekmesinde vade bazında oran ve **kalibrasyon** tablosu
çıkar: "%80 dedi, %62 tuttu" gibi. Yapay zekâ yok; sayım, oran ve
karşılaştırma var. Eşikler bu ölçüme bakılarak ayarlanır.

Defter iki motorda da vardır: uygulamada telefonun kendi deposunda
(`web/engine/journal.js`), sunucuda `data/journal.json` içinde
(`signals/journal.py`). Karar veren kod aynıdır ve
`tests/test_journal_parity.py` ikisini aynı girdiyle karşılaştırır.

### Ölçümün sınırları

Bir sayının ne ölçtüğü kadar **ne ölçmediği** de yazılı olmalı;
yoksa ekrandaki oran, hak etmediği bir güven kazanır.

- **Değerlendirme vadeyle sınırlıdır.** Yalnızca tahminin üretildiği
  an ile vadesi arasına *tamamen sığan* mumlar sayılır
  (`in_window`). Vade sonrasındaki hedef ya da stop teması
  sayılmaz; süre dolumu çıkışı vade sonrasındaki mumdan alınmaz.
- **Sınır mumları belirsizdir.** Tahminin doğduğu ya da vadenin
  bittiği mum, olay sırasını kanıtlamaz: OHLC yükseğin mi alçağın mı
  önce görüldüğünü söylemez. Bu mumlar sayılmaz, gerekiyorsa sonuç
  `outcome_unproven` ile işaretlenir ve ekranda "doğrulanamadı"
  diye görünür.
- **Aynı mumda hedef ve stop** olursa temkinli taraf kazanır: kayıt
  *tutmadı* sayılır. Politika iki motorda da aynıdır.
- **Ölçüm birimi tahmindir**, kayıt değil: bir coinin aynı anda
  üretilen üç vadesi tek tahmindir ve sonucu çoğunlukla belirlenir.
  Tek bir vadenin hedef başarısı için ekrandaki vade süzgeci
  kullanılır; o zaman her tahmin tek kayıttan oluşur.
- **Süresi dolanlar paydadadır.** İsabet oranı =
  tuttu ÷ (tuttu + tutmadı + süresi doldu).

### Varsayımsal ortalama getiri

İsabet oranı tek başına yanıltır: %42 tutturan bir bot, ödülü
riskinden büyükse kazandırır. Ekran bu yüzden tahmin başına ortalama
getiriyi de gösterir — ama **kazanç olarak değil, varsayım olarak**:

- Ölçü giriş bölgesinin **ortasıdır**; bölgeye temas etmek, o
  fiyattan işlem gerçekleştiğini kanıtlamaz.
- Komisyon, kayma ve fonlama **dahil değildir**.
- Düşüş senaryosunda getiri yönseldir: artı getiri fiyatın düştüğü
  anlamına gelir, spot alım kazancı değildir.
- Tahmin doğruluğu ile işlem yapılabilirlik ayrıdır: fiyat giriş
  bölgesine hiç uğramadan hedefe gidebilir.

Bölüşüm **getirinin işaretine** göredir, "tuttu / tutmadı" durumuna
göre değil; artı, eksi ve tam sıfır ayrı sayılır. Böylece ekrandaki
çarpım başlıktaki sayıyı verir:

    ortalama = artı payı × artı ortalaması
             + eksi payı × eksi ortalaması

Paylar yuvarlanmamış adetlerden okunur; yuvarlama yalnızca
gösterimdedir. Getirisi ölçülemeyen tahmin sıfır sayılmaz, hesap
dışında bırakılır ve kapsam ekranda yazar.

Belirsizlik gizlenmez ama abartılmaz da: aralık ±1,96 × standart
hata ile kurulur ve **en az iki örnek** ister. Tek örnekte ortalama
gösterilir, aralık gösterilmez — "kanıtlandı" gibi mutlak bir söz
ekranda durmaz.

### Ölçüm kuralı değişirse

`resolve` değiştiğinde eski kuralla kapanmış kayıtlar yanlış sonuç
taşıyor olabilir. Kayıt **silinmez**: `rule_version` ile işaretlenir
ve yeterli mum geçmişi bulunabilirse (`covers_window`) yeniden
ölçülür. Geçmiş yetmezse kayıt "doğrulanamadı" diye durur; ölçülmemiş
bir sonucu ölçülmüş gibi göstermek, yanlış sonucu göstermekten daha
kötüdür.

### Hangi yapı çalışıyor?

Telefondaki uygulama depodaki koddan geri kalabilir (APK eski kalır,
tarayıcı önbelleği eski dosyayı tutar). İsabet ekranının altındaki
satır bunu söyler: sürüm, yapı damgası ve motorun nereden yüklendiği
(`uygulama (APK)` / `tarayıcı` / `yerel dosya`). Damga
`android/build_apk.sh` tarafından APK'ya gömülür;
`tests/test_apk.py` hem damganın dolu olduğunu hem de gömülü
arayüzün depodakiyle birebir aynı olduğunu denetler.

### Hedef ve senaryo bildirimi

Açık bir sinyalin hedefine ya da geçersizleme seviyesine değildiğinde
uyarı üretilir — tahminin sonucu beklemeden haber verilir:

| Uyarı | Ne zaman |
|---|---|
| 🎯 hedefe ulaştı | Fiyat hedef bölgesini gördü |
| 🛑 senaryo bozuldu | Fiyat geçersizleme seviyesini kırdı |

Aynı sinyal için bir kez bildirilir, vadesi dolmuş kayıt sessizdir.
Geçersizleme önce bakılır: tek fiyatla ikisine birden değildiyse
hangisinin önce olduğu bilinemez, temkinli taraf kazanır.

Ek ağ isteği yapılmaz; tarayıcının zaten çektiği fiyatlar kullanılır.
Uygulama kapalıyken kararı Android tarafı verir
(`android/src/com/signalbot/app/SignalLevels.java`); o kopyanın
motordan sapmadığını `tests/test_signal_levels.py` doğrular.

---

## Canlı akış ve tema

- **WebSocket akışı:** fiyat, emir defteri, işlemler ve seçili mum
  borsadan anında gelir; uygulama saniyede bir sormaz. Veri ve pil
  tüketimi belirgin düşer. Akış kurulamazsa REST'e geri dönülür.
- **Tema:** Binance Global renk düzeni. Açık tema varsayılan, koyu
  tema **Ayar → Tema** ile açılır. Grafik dahil tüm renkler tek
  yerden (CSS değişkenleri) gelir.
- **Grafik zaman dilimleri:** 1m, 5m, 15m, 30m, 1h, 2h, 4h.
  Vade tahminleri kendi dilimlerini kullanır (15m / 4h / 1d),
  grafikteki seçim onları değiştirmez.

---

## Tarama geniş, sinyal sıkı

"İlk 20 yükselen" listesi piyasanın ne yaptığını gösterir; hangi
coine sinyal üretileceği ayrı bir karardır. Bu ikisi iki ayrı
eşiktir ve birleştirilmez:

| Soru | Eşik | Varsayılan |
|---|---|---|
| Listede görünsün mü? | `SCAN_MIN_QUOTE_VOLUME` | 1M $ |
| Sinyal üretilsin mi? | `RULE_MIN_QUOTE_VOLUME` (kural K2) | 10M $ |

İkisi aynı sayı olduğunda liste yalan söyler: gerçekten yükselen
bir coin yalnızca hacmi düşük diye hiç taranmaz ve borsanın
listesiyle uyuşmaz.

Arada kalan coin — yükselmiş ama ince — listede görünür ve
**İNCE** rozetiyle işaretlenir. Açıldığında K2 sinyali yine de
engeller: hedef hesabı ince piyasada güvenilir değildir.

---

## Haberler — Türkçe etiket ve çeviri

Haber kaynakları İngilizce yayın yapar; arayüz Türkçedir. Her
başlık iki katmanda okunur:

| Katman | Ne yapar | Güvenilirlik |
|---|---|---|
| **Etiket** | Coin + olay türü + ton (`SOL · kesinti · stake`) | Kalıp eşleşmesi — yüksek |
| **Çeviri** | Başlığın Türkçesi | Sözlük tabanlı — çoğu başlıkta anlaşılır |

Çeviri önce bilinen başlık kalıplarını dener (İngilizce
"X plans to Y" yapısı Türkçede "X, Y planlıyor" olur; sözcük
sözlüğü bunu tek başına kuramaz), sonra ifade ve terim sözlüğünü
uygular. Sayılar Türkçe yazıma çevrilir: `99.4%` → `%99,4`,
`$140` → `140 dolar`.

Çeviri kusursuz değildir, bu yüzden **orijinal başlık atılmaz** ve
kartın altında küçük punto ile durur. Anlamı taşıyan asıl bilgi
etikettir.

Sözlük tek dosyadadır: `web/engine/lexicon.js`. Python tarafı
(`news/translate.py`) aynı dosyayı okur, bu yüzden iki kopya
tutulmaz ve sapamaz. Dış bir çeviri servisine bağımlılık yoktur;
çeviri çevrimdışı, anında ve veri harcamadan yapılır.

---

## Veri kalitesi — okumanın kalitesi

Doğru zamanda doğru veri kazançtır; **yanlış veriyle emin olmak**
en pahalı hatadır. Bot bu yüzden veriyi üç aşamada süzer.

### 1. Aykırı baskı — silinmez, sınırlanır

Tek bir hatalı tik ya da anlık fitil, ortalamaya dayalı ölçüleri
savurur. Ölçülen etki (300 mumluk seri, tek mumun tepesi %25):

| Ölçü | Önce | Sonra |
|---|---|---|
| ATR | +%292 | +%18 |
| ADX | 3.2 → 87.0 | 3.2 → 14.4 |
| Beklenen aralık | %1.83 → %7.18 | %1.83 → %2.04 |
| Hedef olasılığı | %58 → **%95** | %58 → %67 |

Mum **silinmez**: gerçek bir çöküş de olabilir, onu görmemek daha
kötüdür. Yalnızca **fitili** komşularından çıkan eşiğe çekilir;
açılış ve kapanış hiç değişmez, grafik ham veriyi gösterir.

Ayırt edici ölçüt büyüklük değil **sürekliliktir**. Eşik her mum
için komşularından hesaplanır:

- Yalnız fırlayan mum → komşuları sakin, eşik düşük, mum aykırı.
- Gerçek oynaklık patlaması → komşular da genişlemiş, eşik onlarla
  yükselir, hareket bastırılmaz.

Gerçek patlamada dayanıklı ölçü klasik ATR'nin %97'sini korur.

### 2. Veri güveni — bot kendi verisinden emin olamaz

Tazelik, mum boşluğu, aykırı baskı, mum kapsamı ve saat sapması
tek bir puana indirilir (0-100). Tahminin güveni bu puanı aşamaz;
hedef olasılıklarının tavanı da puanla birlikte 95'ten 50'ye iner.

Sinyal **susturulmaz** — karar kullanıcıda kalır. Kısılan yalnızca
iddiadır: ekranda "veri güveni %72; güven 84 yerine 72
gösteriliyor" yazar ve nedeni sıralanır. Kural K15 bunu nota
yansıtır.

### 3. Borsa saatiyle hizalama

Uygulamanın saati borsanın saatidir. Telefon saati birkaç dakika
kayabilir; analiz ise mum zaman damgalarıyla çalışır ve o damgalar
borsa saatindedir. İkisi karışırsa:

- Saat **ileriyse** oluşmakta olan mum "kapanmış" sayılır ve analiz
  yarım mumla yapılır.
- Saat **geriyse** taze veri "eski" görünür, kural K1 boşuna keser.
- Defterdeki vade ve geçersizleme zamanları mum zamanlarıyla
  karşılaştırıldığı için sonuç yanlış ölçülür.

Bu yüzden zaman damgası üreten her yer tek bir saatten okur
(`market/clock.py`, `web/engine/clock.js`). Cihaz saati yalnızca
**süre ölçmek** için kullanılır — bir isteğin kaç ms sürdüğünde
sapmanın önemi yoktur.

Sapma gidiş-dönüş süresinin yarısı yol payı sayılarak hesaplanır ve
beş dakikada bir tazelenir. Ölçüm başarısızsa önceki sapma korunur,
analiz durmaz; yalnızca veri güveni düşer.

---

## Bot kuralları

Tahmin motoru "ne olabilir" der; kural motoru "sinyal üretilir mi"
der. On beş adlandırılmış kural vardır ve her biri gerekçesini
arayüzde gösterir:

| Kod | Kural | Engelleyici |
|---|---|---|
| K1 | Veri kalitesi — mumlar güncel, kesintisiz ve yeterli mi | evet |
| K2 | Likidite — 24s hacim ve alış/satış makası | evet |
| K3 | Vade uyumu — kısa/orta/uzun aynı yönü gösteriyor mu | hayır |
| K4 | Trend gücü — ADX eşiği | hayır |
| K5 | Hacim onayı — hacim oranı ve agresif alıcı yönü | hayır |
| K6 | Emir defteri — derinlik dengesi, önde duvar var mı | hayır |
| K7 | Aşırı uzama — tepe kovalanmaz, düşen bıçak tutulmaz | evet |
| K8 | Risk / ödül — ilk hedefe mesafe / senaryo sınırı | hayır |
| K9 | Güven eşiği — tahmin güveni | hayır |
| K10 | Oynaklık — sıkışma ve ATR uyarısı | hayır |
| K11 | Vadeli konumlanma — fonlama, açık pozisyon, long/short | hayır |
| K12 | Emir akışı — görünen defter ile gerçekleşen işlem uyuşuyor mu | evet |
| K13 | Borsa uyumu — fiyat piyasa geneli mi, tek borsaya mı özgü | hayır |
| K14 | Zaman dilimi uyumu — üst dilim bu yönü destekliyor mu | hayır |

Engelleyici bir kural sağlanmazsa, coin ne kadar iyi görünürse
görünsün sinyal üretilmez. Puan eşiği aşılırsa karar
**ALIM İZLENEBİLİR** ya da **SATIŞ BASKISI**, aksi halde **BEKLE**
olur. Tüm eşikler ortam değişkeniyle ayarlanır.

---

## Hız ve veri doğruluğu

- Bir coinin tam analizi için hedef **5 saniye**; aşama süreleri
  ölçülür, yanıtta döner ve odak ekranında görünür.
- Binance bağlantıları havuzda tutulur (keep-alive) ve yanıtlar
  gzip ile alınır; her istekte TLS el sıkışması yapılmaz.
- Her vade için yalnızca gereken sayıda mum istenir, grafik verisi
  sade alan adlarıyla gönderilir.
- **Analiz yalnızca kapanmış mumlarla yapılır.** Oluşmakta olan mum
  RSI, ATR ve hacim oranını yanıltacağı için dışarıda bırakılır;
  grafikte ve canlı fiyatta ise görünmeye devam eder.
- Gelen mum listesi temizlenir: bozuk satır, tekrar eden zaman
  damgası ve sıralama hataları elenir; boşluklar raporlanır.
- Haber çekimi analizi bloklamaz, arka planda tazelenir.

---

## Tahmin nasıl üretiliyor

Her vade için üç bağımsız girdi birleştirilir:

| Girdi | Ne bakılıyor |
|---|---|
| **Mum yapısı** | EMA dizilimi, regresyon eğimi ve r², MACD, RSI, Stokastik RSI, ADX/DI, ATR, Bollinger sıkışması, mum gövde/fitil karakteri |
| **Hacim** | Hacim oranı, OBV birikimi, agresif alıcı (taker) oranı, VWAP konumu, hacim profili (POC + değer alanı) |
| **Order book** | Alış/satış derinlik dengesi, son işlem baskısı, büyük emir duvarları |

Her etken ağırlıklı puan üretir, toplamı **-100 … +100** arası bir
yön eğilimine (bias) dönüşür. Buradan:

- **Yön olasılığı**: eğilimden türetilen yukarı/aşağı yüzdesi.
- **Beklenen hareket**: ATR ve gerçekleşen oynaklık, vade süresine
  karekök ile ölçeklenir; sıkışma varsa genişleme payı eklenir.
- **Hedef bölgeleri**: fiyatın üstündeki ve altındaki gerçek
  seviyeler (tepe/dip kümeleri, POC, değer alanı sınırları,
  Bollinger bantları, fibonacci seviyeleri, emir duvarları)
  birleştirilir. Yapısal seviye yetersizse ATR projeksiyonu
  kullanılır. Her hedef bir bölge (alt–üst sınır) olarak verilir.
- **Dokunma olasılığı**: rassal yürüyüşte bir bariyere dokunma
  olasılığı `2 · (1 − Φ(d/σ))` ile hesaplanır, yön eğilimine göre
  kaydırılır.
- **Senaryo sınırı**: tahminin geçersiz sayılacağı fiyat.
- **Güven skoru**: etkenlerin ne kadar aynı yönde olduğunu,
  trend gücünü ve veri yeterliliğini birleştirir.

Vadeler `config.py` içinde tanımlıdır (varsayılan):

| Vade | Mum | Ufuk | Süre |
|---|---|---|---|
| Kısa | 15m | 16 mum | ~4 saat |
| Orta | 4h | 12 mum | ~2 gün |
| Uzun | 1d | 10 mum | ~10 gün |

Üç vadenin ortak sonucu ayrıca **genel görünüm** olarak özetlenir.

---

## Ekranlar

- **Piyasa**: piyasa nabzı (yükselen/düşen sayısı, genişlik,
  BTC), **para giriş/çıkış** kartı, **iki bot tavsiyesi**
  (yükselen aday + riskli aday), ilk 20 yükselen, ilk 20 düşen,
  hacim liderleri, favoriler.
- **Odak**: bir coine dokununca açılır. Canlı fiyat, mum grafiği
  (hedef bölgeleri ve senaryo sınırı grafiğin üzerinde çizilir),
  üç vadeli tahmin, grafiğin hemen altında **saniyelik emir
  defteri**, **borsa fiyatları** (altı borsa, logolu), **zaman
  dilimi uyumu**, mum formasyonları, göstergeler, kural toplam notu
  (tek satır — dokununca ayrıntı açılır),
  Binance / TradingView / CoinMarketCap bağlantıları.
- **Haber** ekranı yoktur (2026-12-22): uygulama haber çekmez,
  kripto haberlerini Orion'da Vera okur. Python sunucusunun
  `/api/news` ucu ve motordaki haber kodu duruyor; sinyal
  kararına haber hiç girmez.
- **Uyarı**: arka plan tarayıcının ürettiği hızlı yükseliş, sert
  düşüş, hacim patlaması ve ilk 20 listesine giriş uyarıları.
  İzin verilirse favori coinler için telefon bildirimi gönderilir.
- **Ayar**: bağlantı durumu, vade tanımları, bildirim ve önbellek.

---

## Kaynaklar

- **Binance Global public REST** — ana veri kaynağı (fiyat, mum,
  derinlik, işlem). API anahtarı istemez, cüzdana erişmez.
  Bir uç nokta cevap vermezse sıradaki adres denenir.
- **CoinMarketCap** ve **TradingView** — coin başına derin
  inceleme bağlantıları.
- **Açık kaynak haber RSS** — CoinDesk, Cointelegraph, Decrypt,
  CryptoSlate, Bitcoin Magazine, The Block, Binance duyuruları.

---

## API uçları

| Uç | Açıklama |
|---|---|
| `GET /api/market` | İlk 20 yükselen / düşen, hacim liderleri, piyasa nabzı |
| `GET /api/coin/{SEMBOL}?interval=15m` | Tam odak paketi (analiz + tahmin + kurallar + defter + haber) |
| `GET /api/forecast/{SEMBOL}` | Yalnızca üç vadeli tahmin |
| `GET /api/live/{SEMBOL}` | Hafif canlı güncelleme |
| `GET /api/book/{SEMBOL}` | Yalnızca emir defteri — saniyelik yenileme |
| `GET /api/candles/{SEMBOL}?interval=&limit=` | Mum verisi |
| `GET /api/news?symbol=` | Haber akışı (coin filtresiyle) |
| `GET /api/alerts?since=` | Tarayıcı uyarıları (hedef ve senaryo bildirimi dahil) |
| `GET /api/journal` | Ölçülen isabet karnesi ve kalibrasyon |
| `POST /api/journal/clear` | Defteri boşaltır |
| `POST /api/watchlist` | İzleme listesini kaydeder |
| `GET /api/health` | Bağlantı ve tarayıcı durumu |

---

## Yapılandırma

Tümü ortam değişkeni ile ezilir (`config.py`):

```
SIGNALBOT_HOST, SIGNALBOT_PORT
SIGNALBOT_TOP_LIMIT        # varsayılan 20
SIGNALBOT_MIN_VOLUME       # listeye girmek için 24s hacim eşiği
SIGNALBOT_SHORT_INTERVAL   # kısa vade mumu (15m)
SIGNALBOT_MEDIUM_INTERVAL  # orta vade mumu (4h)
SIGNALBOT_LONG_INTERVAL    # uzun vade mumu (1d)
SIGNALBOT_SCANNER          # arka plan tarayıcı açık/kapalı
SIGNALBOT_ALERT_PUMP       # hızlı yükseliş eşiği (%)
SIGNALBOT_ALERT_DUMP       # sert düşüş eşiği (%)
SIGNALBOT_MAX_HEAVY        # eşzamanlı ağır istek sayısı
SIGNALBOT_BUDGET           # analiz süre bütçesi (saniye, varsayılan 5)
SIGNALBOT_RULE_ADX         # K4 trend gücü eşiği
SIGNALBOT_RULE_VOLUME_RATIO# K5 hacim onayı eşiği
SIGNALBOT_RULE_OVEREXTENDED# K7 aşırı uzama eşiği (%)
SIGNALBOT_RULE_RR          # K8 risk/ödül eşiği
SIGNALBOT_RULE_CONFIDENCE  # K9 güven eşiği
SIGNALBOT_RULE_SCORE       # sinyal için gereken kural puanı
```

---

## Testler

```bash
./run_tests.sh
```

295 test; hiçbiri internete çıkmaz. Binance yanıtları ve haber
beslemeleri sentetik verilerle taklit edilir, üretilen APK ise
yapısal olarak doğrulanır. Testte taklit edilen yalnızca ağdır:
uygulamanın kendisi her zaman Binance Global'in gerçek genel
API'sinden okur, örnek ya da tanıtım verisi taşımaz.

İkonları yeniden üretmek için:

```bash
python scripts/make_icons.py
```

---

## Uyarı

Signal Bot yalnızca sinyal üretir: emir göndermez, cüzdana ve API
anahtarına erişmez. Üretilen hedefler olasılık hesabıdır, kesin
fiyat vaadi değildir ve yatırım tavsiyesi sayılmaz.
