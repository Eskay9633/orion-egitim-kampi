# Signal Bot — Android uygulaması

Bağımsız uygulama. Sunucu gerekmez, Termux gerekmez.

Arayüz **ve** analiz motoru APK'nın içindedir; uygulama Binance
Global'e doğrudan bağlanır, analizi telefonda yapar.

## Nasıl çalışır

```
 ┌──────────────── APK ────────────────┐
 │  WebView (arayüz + motor, assets/)  │
 │            ↕ istekler               │
 │  Native köprü (Relay.java)          │────► Binance / haber RSS
 │  Arka plan tarayıcı (AlarmManager)  │────► telefon bildirimi
 └─────────────────────────────────────┘
```

- WebView'in yaptığı her istek native tarafta karşılanır:
  `https://signalbot.local/...` APK içindeki dosyaya,
  `https://signalbot.local/__relay?url=...` ise Binance'e gider.
  Böylece tarayıcı kısıtları (CORS) devre dışı kalır ve haber
  kaynakları da okunabilir.
- Analiz motoru (`web/engine/*.js`) Python motorunun birebir
  portudur; `tests/test_parity.py` ikisinin aynı sonucu verdiğini
  her testte doğrular.
- Fiyat, emir defteri ve mum verisi WebSocket ile anında akar;
  bağlantı kurulamazsa REST sorgusuna geri dönülür.
- Favori yaptığınız coinler native tarafa yazılır. Uygulama kapalı
  olsa bile 15 dakikada bir kontrol edilir; sert hareket varsa
  telefon bildirimi gelir. Ayar: **Ayar → Arka planda tarama**.

## Kurulum

1. `android/dist/signalbot.apk` dosyasını telefona kopyalayın
2. Dosya yöneticisinden açın
3. "Bilinmeyen kaynaklardan yüklemeye izin ver" uyarısını onaylayın

Android 7.0 ve üzeri (minSdk 24, targetSdk 32).

## APK üretme

Android SDK ya da Android Studio gerekmez. JDK 17+, Python 3 ve
internet yeterli:

```bash
./android/build_apk.sh
```

Çıktı: `android/dist/signalbot.apk`

| Adım | Araç | Kaynak |
|---|---|---|
| Derleme | `javac` | JDK |
| Dex | `dalvik-dx` | Maven Central |
| Manifest + kaynak kodlama | `ARSCLib` (aapt2 yerine) | Maven Central |
| Hizalama | `tools/align_apk.py` (zipalign yerine) | depoda |
| İmzalama | `apksig` | Maven Central |

Araçlar bir kez indirilip `android/.cache` içinde saklanır.

## Dosyalar

| Yol | Görev |
|---|---|
| `src/.../MainActivity.java` | WebView, dosya sunumu, native köprü |
| `src/.../Relay.java` | Binance ve haber isteklerini yapan katman |
| `src/.../WatchScanner.java` | Arka plan taraması ve bildirim |
| `src/.../ScanScheduler.java` | 15 dakikalık alarm |
| `src/.../ScanReceiver.java` | Alarm tetiklendiğinde çalışır |
| `src/.../BootReceiver.java` | Telefon açılınca alarmı kurar |
| `stubs/` | Eski derleme başlığında olmayan işaretler (APK'ya girmez) |
| `tools/` | Paketleme, hizalama, imzalama, doğrulama |

## İmzalama anahtarı

`keystore/signalbot.p12` depoda (parola: `signalbot`). Her sürüm
aynı imzayla üretilir, böylece uygulama kaldırılmadan güncellenir.
Kişisel kurulum içindir; dağıtım için kendi anahtarınızı üretin
(dosyayı silip `SIGNALBOT_KEY_PASSWORD=... ./android/build_apk.sh`).

## Uygulama içindeki veri

- Spot mum, emir defteri ve işlemler (aggTrades)
- Vadeli piyasa bağlamı: fonlama, açık pozisyon, long/short oranı
- Canlı emir akışı okuması: emilim, sahte duvar ve buzdağı
  kalıpları (grafiğin altındaki defterin devamında)
- Sinyal defteri: üretilen tahminler cihazda saklanır, sonuçları
  sonradan mumlarla ölçülür (İsabet sekmesi). Veri telefondan
  dışarı çıkmaz.

## Sınırlar

- Analiz telefonda çalıştığı için ilk açılışta mum verisi indirilir;
  bağlantı yoksa uygulama veri gösteremez.
- Arka plan taraması pil için gevşek zamanlıdır (Doze modunda
  gecikebilir); tam analiz değil, "bakmaya değer hareket" taramasıdır.
- Uygulama içi uyarılar WebView'de bildirim olarak çıkmaz; telefon
  bildirimi native taraftan gelir.
