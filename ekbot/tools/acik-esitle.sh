#!/usr/bin/env bash
# EK BOT'u halka açık Orion gelişim deposuna (orion-egitim-kampi) kopyalar: <hedef>/ekbot/
# Sahibin kararı 2026-12-21: EK BOT açık depoda, Orion Lisansı 1.0 ile; geri test orada koşar.
# Yalnız git'te izlenen dosyalar gider. ASLA gitmeyenler:
#   android/keystore/  imza anahtarı (açığa çıkarsa başkası EK BOT adına güncelleme imzalar)
#   android/dist/      derlenmiş APK
#   web/icons/coins/   üçüncü kişilerin logoları (CC0/MIT; Orion Lisansı yalnız bizim içeriğe konur)
# Kullanım: tools/acik-esitle.sh /yol/orion-egitim-kampi
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="${1:?hedef depo klasörü}/ekbot"
LIS="${ORION_LISANS:-$SRC/../Jarvis-/shared/lisans/ORION-LISANSI.txt}"
test -f "$LIS" || { echo "Orion Lisansı bulunamadı: $LIS" >&2; exit 1; }
rm -rf "$DST" && mkdir -p "$DST"
git -C "$SRC" archive HEAD | tar -C "$DST" -xf - \
  --exclude='android/keystore' --exclude='android/dist' --exclude='web/icons/coins'
cp "$LIS" "$DST/LISANS.txt"
git -C "$SRC" rev-parse --short HEAD > "$DST/KAYNAK.txt"
cat > "$DST/ACIK-KOPYA.md" <<'NOT'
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
NOT
# Güvenlik: anahtar, imza ya da gizli bilgi benzeri hiçbir şey geçmesin
if find "$DST" \( -name '*.p12' -o -name '*.jks' -o -name '*.keystore' -o -name '*.pem' -o -name '*.apk' \) | grep -q . ; then
  echo "HATA: imza/anahtar/APK dosyası bulundu, gönderme!" >&2; exit 1
fi
if grep -rIlE "BEGIN (RSA|OPENSSH|EC)? ?PRIVATE KEY|ghp_[A-Za-z0-9]{20}|ORION_KEY_[A-Z]+=" "$DST"; then
  echo "HATA: gizli bilgi benzeri içerik bulundu, gönderme!" >&2; exit 1
fi
test ! -e "$DST/web/icons/coins" || { echo "HATA: üçüncü kişi logoları açık kopyaya giremez" >&2; exit 1; }
echo "EK BOT açık kopyası: $DST ($(cat "$DST/KAYNAK.txt"))"
