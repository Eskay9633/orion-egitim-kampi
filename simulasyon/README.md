# Kasaba simülasyonu (yalnız motor)

AgentTownLab'ın belirlenimci kasaba simülasyonunun motoru (`src/core`) ve dışa aktarım betiği. Arayüz burada yok.
Kod AgentTownLab'da değiştirilir, buraya eşitlenir; burada değiştirilmez.

`kurgu-verisi` iş akışı 6 saatte bir YENİ tohumlarla kasabalar kurar (tohum 10000 + çalıştırma × 20; sınav kasabaları
900–904 hiç kullanılmaz), `core-model/orion_core/kurgu.py` ile soru-cevaba çevirir ve `diyalog-kurgu` Release'ine koyar.

Kişisel veri yok: kasabalılar kurgudur, "Orion" adı kasabada "Arin" olur. Borsa Mah.'deki coinler kurgudur; borsa
dersleri yatırım tavsiyesi değildir.

```bash
cd simulasyon && npm install
npx esbuild scripts/export-kurgu.ts --bundle --platform=node --format=esm --outfile=/tmp/k.mjs
node /tmp/k.mjs kasaba.jsonl 10000 2 1200   # çıktı, ilk tohum, kasaba sayısı, faz
```
