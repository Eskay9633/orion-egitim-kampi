# Kasaba simülasyonu (yalnız motor)

Belirlenimci kasaba simülasyonunun motoru (`src/core`) ve dışa aktarım betiği. Arayüz burada yok. AgentTownLab'dan
doğdu; 2026-12-03'ten beri kaynak işlem deposunun `tools/gelisim/simulasyon` klasörüdür, buraya eşitlenir; burada
değiştirilmez.

Kasaba 2.0 (2026-12-03): okul + bilgi yarışması (pas dersi: bilmiyorum demek yanlıştan iyidir), Kasaba TV (günün
kelimesi, akşam bülteni, hava durumu, reklam; hata günü ve ertesi gün düzeltme), gazete arşivi, yeni bölgeler (savana,
orman ve av sezonu, doğa yolu, kıyı ve kale) ve turist rehberi, postane ve sipariş. Nüfus ~200'den ~270'e çıktı.
Bölge ve av kuralları kasabanın kendi KURGU yönetmeliğidir, gerçek mevzuat değildir.

`kurgu-verisi` iş akışı 6 saatte bir YENİ tohumlarla kasabalar kurar (tohum 10000 + çalıştırma × 20; sınav kasabaları
900–904 hiç kullanılmaz), `core-model/orion_core/kurgu.py` ile soru-cevaba çevirir ve `diyalog-kurgu` Release'ine koyar.

Kişisel veri yok: kasabalılar kurgudur, "Orion" adı kasabada "Arin" olur. Borsa Mah.'deki coinler kurgudur; borsa
dersleri yatırım tavsiyesi değildir.

```bash
cd simulasyon && npm install
npx esbuild scripts/export-kurgu.ts --bundle --platform=node --format=esm --outfile=/tmp/k.mjs
node /tmp/k.mjs kasaba.jsonl 10000 2 1200   # çıktı, ilk tohum, kasaba sayısı, faz
```
