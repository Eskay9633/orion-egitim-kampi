# Orion gelişim deposu (halka açık)

Bu depo yalnızca Orion'un modellerini EĞİTİR ve Release olarak yayınlar. Uygulama kodu gizli işlem
deposundadır (Eskay9633/Jarvis-); kod oradan `tools/gelisim-sync.sh` ile buraya eşitlenir.

- Kodu burada değiştirme; işlem deposunda değiştirip eşitle.
- Halka açık depo: telefon verisi, kullanıcı verisi, anahtar, imza dosyası asla girmez. Tek istisna (sahibin kararı
  2026-11-22): sahibin haftalık kartla onayladığı, telefonda temizlenmiş Orion Derlemi (`orion-derlemi/`, CC BY 4.0).
- Yalnızca `main` dalı. Model eşiklerini (`shared/core-model/gate.json`, `app-floor.json`) yalnız sahip değiştirir.
- Orion Lisansı 1.1 (2026-12-27, sahibin onayı): kökteki `LICENSE` yalnız Orion'un hak sahibi olduğu içeriğe uygulanır; `LICENSE-SCOPE.md` istisnaları ve geçmiş sürümleri açıklar. EK BOT'un önceki lisansı ve üçüncü taraf hakları korunur.
- Doğrulanmamış lisans/adres = "doğrulanmadı". Kullanıcıya görünen metinler Türkçe.
- EK BOT (sahibin kararı 2026-12-21): `ekbot/` EK BOT'un açık kopyasıdır, Orion Lisansı 1.0 (`ekbot/LISANS.txt`). Kaynak özel
  `signal-bot` deposu; buraya `tools/acik-esitle.sh` ile eşitlenir (imza anahtarı, APK, üçüncü kişi logoları girmez).
  Geri test `ekbot-geritest` iş akışıyla koşar (`kaggle/ekbot-geritest-istek.txt`); ham mum verisi depoya girmez,
  yalnız sonuç Release'e çıkar. EK BOT emir göndermez; eşiğini yalnız sahip değiştirir.
