# EK BOT — açık kopya

Bu klasör EK BOT'un analiz motorunun ve uygulamasının açık kopyasıdır. Lisans: **Orion Lisansı 1.0**
(`LISANS.txt`): bireysel ve ticari olmayan kullanım serbest, ticari kullanım Orion'un yazılı iznine bağlı,
"Kaynak: Orion" atfı zorunlu.

- EK BOT yalnız **sinyal** üretir: emir göndermez, cüzdana ve API anahtarına erişmez.
  Üretilen hedefler olasılık hesabıdır, **yatırım tavsiyesi değildir**.
- Bu kopyada coin logoları yoktur (üçüncü kişilere ait); uygulama baş harf rozeti gösterir.
  İmza anahtarı ve derlenmiş APK da yoktur.
- Geri test: `tools/geritest_veri.py` geçmiş mumları indirir (veri depoya girmez),
  `tools/geritest.py` ayar adaylarını öğrenme/sınav dönemlerinde karşılaştırır. Geçmişte tutan bir ayarın
  gelecekte de tutacağının garantisi yoktur.
- Kodu burada değiştirme: kaynak özel depodadır, buraya `tools/acik-esitle.sh` ile eşitlenir.
