# Kasaba simülasyonu (yalnız motor)

Belirlenimci kasaba simülasyonunun motoru (`src/core`) ve dışa aktarım betiği. Arayüz burada yok. AgentTownLab'dan
doğdu; 2026-12-03'ten beri kaynak işlem deposunun `tools/gelisim/simulasyon` klasörüdür, buraya eşitlenir; burada
değiştirilmez.

Kasaba 2.0 (2026-12-03): okul + bilgi yarışması (pas dersi: bilmiyorum demek yanlıştan iyidir), Kasaba TV (günün
kelimesi, akşam bülteni, hava durumu, reklam; hata günü ve ertesi gün düzeltme), gazete arşivi, yeni bölgeler (savana,
orman ve av sezonu, doğa yolu, kıyı ve kale) ve turist rehberi, postane ve sipariş. Nüfus ~200'den ~270'e çıktı.
Bölge ve av kuralları kasabanın kendi KURGU yönetmeliğidir, gerçek mevzuat değildir.

**İlçe (2026-12-04).** `scripts/export-ilce.ts` bir ilçe kurar: merkez Şafak + Karabulak, Kocabaş, Akyamaç, Ilıcak,
Yassıtaş; altı kasaba aynı fazda ilerler, her kasabanın halkı ilçe tohumundan yeniden adlandırılır. Kasabalar arasını
`src/core/ilce/ilce-engine.ts` yürütür: otobüs çizelgesi ve aktarma, ücret, ilçe içi göç ve ilçe dışından yeni gelenler
(nüfus artar, kasaba başına en çok 480), 30 günde bir sayım, ilçe meclisi bütçesi ve oylama, ilçe pazarı, ilçe gazetesi,
hava ve mevsim (kar/sel yolu kapatır, sefer iptal), ilçe futbol ligi (180 günde bir sezon), iş ilanları, kooperatif kredisi (basit faiz);
nöbetçi eczane sırası ve hastane sabit kuraldır.

**Telefon günü (2026-12-04).** `src/core/ilce/telefon.ts`: her gün her kasabadan iki kişi telefonuna (asistanına) 2–4
istek söyler; istekler kişinin hayatından doğar: evde biten şey, yaklaşan randevu, pazar fiyatıyla hesap, iş başvurusu
sonrası e-posta, soğukta kombi, sevdiği şarkı, gittiği lokanta. Asistanın işi olanlar (liste, takvim, hatırlatıcı, hesap,
e-posta, alarm listesi) ile olmayanlar (çalma listesi, müzik, masa ayırtma, ev cihazı, saat sorusu, film, taksi, hava)
aynı günde karşıt çift kurar. Kayıt yalnız anlamı tutar (ilçe kaydında `telefon`); cümleye çeviri
`core-model/orion_core/kurgu_telefon.py`. Ayrı rng akışıdır: eski kayıtlar birebir aynı kalır.

**Kasaba WhatsApp'ı (2026-12-04, Zoe).** `src/core/ilce/mesaj.ts`: her gün her kasabadan iki kasabalının telefonuna bir
konuşma düşer. Mesajlar günün olayından (lig galibiyeti, iş ilanı, kapanan yol, sağanak) ya da gündelik hayattan
(selam, teşekkür, davet, gecikme, rica, borç, hastalık, fotoğraf, arka arkaya uzun anlatım) doğar. Kayıt yalnız
durumu tutar: kişi sahibin listesinde mi, grup mu, sahip son 2 saatte yazmış mı, sahibin bugün/yarın takvimi,
araya karışan "2 yeni mesaj" özet satırı. Zoe'nin ne yapacağına `core-model/orion_core/kurgu_zoe.py` karar verir.
Ayrı rng akışıdır.

`kurgu-verisi` iş akışı günde iki kez uzun koşar: 2 paralel iş, her biri ~5 saat boyunca 3'er ilçeyi aynı anda kurar
(4 yıllık tarih), her ilçeyi hemen soru-cevaba çevirip havuza ekler (`kurgu.py --rows-out`), sonunda havuzdan pay
kurallarıyla seçip `diyalog-kurgu` (eğitim seti) ve `kurgu-havuz` (bütün havuz) Release'lerine koyar. İlçe tohumu
≥ 1 000 000; sınav kasabaları (900–904) hiç kullanılmaz.

Kişisel veri yok: kasabalılar kurgudur, "Orion" adı kasabada "Arin" olur. Borsa Mah.'deki coinler kurgudur; borsa
dersleri yatırım tavsiyesi değildir.

```bash
cd simulasyon && npm install
npx esbuild scripts/export-kurgu.ts --bundle --platform=node --format=esm --outfile=/tmp/k.mjs
node /tmp/k.mjs kasaba.jsonl 10000 2 1200   # çıktı, ilk tohum, kasaba sayısı, faz
npx esbuild scripts/export-ilce.ts --bundle --platform=node --format=esm --outfile=/tmp/i.mjs
node /tmp/i.mjs kasabalar.jsonl ilce.jsonl 1001 1 2880   # kasaba satırları, ilçe kaydı, ilk ilçe tohumu, ilçe sayısı, faz
```
