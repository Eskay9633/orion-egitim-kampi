"""Üretilen APK'nın yapısal doğrulaması.

Android cihaz gerekmez: paket içeriği, hizalama ve imza bloğu
doğrudan dosyadan kontrol edilir. APK henüz üretilmemişse test
atlanır (./android/build_apk.sh ile üretilir).
"""

from __future__ import annotations

import re
import struct
import unittest
import zipfile
from pathlib import Path

APK_PATH = (
    Path(__file__).resolve().parents[1] / "android" / "dist" / "signalbot.apk"
)

# APK İmza Şeması v2 bloğunun sonundaki sabit.
APK_SIGNING_BLOCK_MAGIC = b"APK Sig Block 42"


@unittest.skipUnless(APK_PATH.is_file(), "APK üretilmemiş")
class ApkStructureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = APK_PATH.read_bytes()
        cls.archive = zipfile.ZipFile(APK_PATH)

    def test_required_entries_exist(self) -> None:
        names = set(self.archive.namelist())

        for required in (
            "AndroidManifest.xml",
            "classes.dex",
            "resources.arsc",
            "res/mipmap/ic_launcher.png",
        ):
            self.assertIn(required, names)

    def test_engine_is_embedded(self) -> None:
        """Uygulama sunucusuz çalışacaksa motor içeride olmalı."""

        names = set(self.archive.namelist())

        for required in (
            "assets/web/index.html",
            "assets/web/app.js",
            "assets/web/app.css",
            "assets/web/engine/config.js",
            "assets/web/engine/indicators.js",
            "assets/web/engine/forecast.js",
            "assets/web/engine/rules.js",
            "assets/web/engine/binance.js",
            "assets/web/engine/news.js",
            "assets/web/engine/links.js",
            "assets/web/engine/api.js",
        ):
            self.assertIn(required, names)

    def test_embedded_engine_matches_repository(self) -> None:
        """APK'daki motor depodakiyle aynı sürüm olmalı.

        Liste bilerek geniş: İsabet ekranı ölçümü `journal.js`,
        düzeni `app.css` ve betik sırası `index.html` içinde
        duruyor. Bunlar denetlenmediği için APK'da eski bir
        arayüzle gezmek mümkündü — ekranda düzeltilmiş bir hata
        cihazda düzelmemiş görünüyor, aynı düzeltme ikinci kez
        yazılıyordu.

        `engine/build.js` listede **yok**: yapı damgası APK'ya
        gömülürken üretiliyor, depodaki kopyayla eşleşmesi
        beklenmez (bkz. test_build_stamp_is_embedded).
        """

        root = APK_PATH.resolve().parents[2] / "web"

        for name in (
            "index.html",
            "app.js",
            "app.css",
            "engine/journal.js",
            "engine/api.js",
            "engine/config.js",
            "engine/forecast.js",
            "engine/rules.js",
            "engine/indicators.js",
        ):
            embedded = self.archive.read("assets/web/" + name)
            current = (root / name).read_bytes()

            self.assertEqual(
                embedded,
                current,
                f"{name} APK'da güncel değil — ./android/build_apk.sh",
            )

    def test_build_stamp_is_embedded(self) -> None:
        """Ekrandaki sürüm satırı doğrulanabilir olmalı.

        Telefondaki uygulama depodaki koddan geri kalabiliyor ve
        ekranda bunu söyleyen hiçbir şey yoktu. Yapı damgası
        APK'ya gömülüyor, İsabet ekranının altında yazıyor ve
        sürümü manifestteki `versionName` ile aynı olmalı —
        yoksa kullanıcının okuduğu sürüm uydurma olur.
        """

        names = set(self.archive.namelist())

        self.assertIn("assets/web/engine/build.js", names)

        source = self.archive.read(
            "assets/web/engine/build.js"
        ).decode("utf-8")

        manifest = (
            APK_PATH.resolve().parents[2]
            / "android"
            / "AndroidManifest.xml"
        ).read_text(encoding="utf-8")

        version = re.search(
            r'android:versionName="([^"]*)"', manifest
        ).group(1)

        self.assertIn(f'version: "{version}"', source)

        # Damga boş kalırsa satır "kaynak" der ve hiçbir şeyi
        # doğrulamaz; gömülen kopyada dolu olmalı.
        stamp = re.search(r'stamp: "([^"]*)"', source).group(1)

        self.assertTrue(stamp, "APK'daki yapı damgası boş")

    def test_dex_header_is_valid(self) -> None:
        dex = self.archive.read("classes.dex")

        self.assertTrue(dex.startswith(b"dex\n"))

        # Başlıktaki dosya boyutu gerçek boyutla uyuşmalı.
        file_size = struct.unpack_from("<I", dex, 32)[0]

        self.assertEqual(file_size, len(dex))

    def test_binary_manifest_is_axml(self) -> None:
        manifest = self.archive.read("AndroidManifest.xml")

        # 0x0003 = XML chunk türü.
        self.assertEqual(
            struct.unpack_from("<H", manifest, 0)[0],
            0x0003,
        )

        self.assertIn(b"c\x00o\x00m\x00.\x00s\x00i\x00g", manifest)

    def test_launcher_label_is_ek_bot(self) -> None:
        """Başlatıcıda görünen ad EK BOT olmalı.

        Ad `strings.xml` içinde EK BOT'tu ama manifest eski
        değişmez metni kullanıyordu: uygulama adı iki yerde
        yazılıydı ve biri unutulmuştu.
        """

        manifest = Path("android/AndroidManifest.xml").read_text(
            encoding="utf-8"
        )

        self.assertIn('android:label="@string/app_name"', manifest)
        self.assertNotIn('android:label="Signal Bot"', manifest)

        strings = Path("android/res/values/strings.xml").read_text(
            encoding="utf-8"
        )

        self.assertIn("EK BOT", strings)

    def test_closed_app_scanning_is_declared(self) -> None:
        """Kapalıyken tarama için gerekenler bildirilmiş mi?

        Alarm cihazı uyandırmalı, tarama sırasında işlemci
        uyumamalı, sürekli izleme kipi için ön plan servisi
        bulunmalı. Biri eksikse uygulama kapalıyken sessizce hiç
        çalışmaz — ve bunun dışarıdan görünen bir belirtisi
        olmaz.
        """

        manifest = Path("android/AndroidManifest.xml").read_text(
            encoding="utf-8"
        )

        for needed in (
            "android.permission.WAKE_LOCK",
            "android.permission.FOREGROUND_SERVICE",
            "android.permission.RECEIVE_BOOT_COMPLETED",
            'android:name="com.signalbot.app.ScanService"',
        ):
            self.assertIn(needed, manifest, needed)

        scheduler = Path(
            "android/src/com/signalbot/app/ScanScheduler.java"
        ).read_text(encoding="utf-8")

        # Uyandırmayan alarm ekran kapalıyken hiç çalışmaz.
        self.assertIn("ELAPSED_REALTIME_WAKEUP", scheduler)
        self.assertNotIn(
            "AlarmManager.ELAPSED_REALTIME,",
            scheduler,
        )

        # Doze'da çalışabilmesi için bu yöntem şart.
        self.assertIn("setAndAllowWhileIdle", scheduler)

        receiver = Path(
            "android/src/com/signalbot/app/ScanReceiver.java"
        ).read_text(encoding="utf-8")

        # Tek seferlik alarm: zincir her turda yeniden kurulmalı.
        self.assertIn("ScanScheduler.schedule(context)", receiver)
        self.assertIn("PARTIAL_WAKE_LOCK", receiver)

    def test_fullscreen_chart_can_turn_landscape(self) -> None:
        """Tam ekran grafik yatay açılmalı.

        Uygulama dikey kilitli; kilidi yalnızca tam ekran
        süresince kaldıran bir köprü yöntemi olmazsa grafik
        yatayda hiç açılamaz.
        """

        activity = Path(
            "android/src/com/signalbot/app/MainActivity.java"
        ).read_text(encoding="utf-8")

        self.assertIn("public void setLandscape(", activity)
        self.assertIn("SCREEN_ORIENTATION_SENSOR_LANDSCAPE", activity)
        self.assertIn("SCREEN_ORIENTATION_PORTRAIT", activity)

        manifest = Path("android/AndroidManifest.xml").read_text(
            encoding="utf-8"
        )

        # Ekran çevrilince etkinlik yeniden kurulmamalı, yoksa
        # WebView baştan yüklenir ve odak ekranı kaybolur.
        self.assertIn("orientation", manifest)
        self.assertIn("screenSize", manifest)

    def test_background_notifications_are_logged(self) -> None:
        """Telefona düşen bildirim uygulamada da görünmeli.

        Kullanıcının gördüğü fark buydu: arka plan taraması
        bildirim gönderiyor ama arayüzün uyarı listesi bellekte
        tutulduğu için o bildirimin uygulamada hiç izi olmuyordu.
        Native taraf artık gönderdiğini yazar, arayüz okur.
        """

        scanner = Path(
            "android/src/com/signalbot/app/WatchScanner.java"
        ).read_text(encoding="utf-8")

        self.assertIn("logNotification(", scanner)

        # Hem hareket hem seviye bildirimi yazılmalı.
        self.assertGreaterEqual(scanner.count("logNotification("), 3)

        activity = Path(
            "android/src/com/signalbot/app/MainActivity.java"
        ).read_text(encoding="utf-8")

        self.assertIn("public String getNativeAlerts()", activity)
        self.assertIn("public void clearNativeAlerts()", activity)
        self.assertIn("KEY_ALERT_LOG", activity)

        app = Path("web/app.js").read_text(encoding="utf-8")

        self.assertIn("function mergeNativeAlerts()", app)
        self.assertIn("getNativeAlerts", app)

    def test_back_button_navigates_inside_the_app(self) -> None:
        """Geri tuşu açık ekranı kapatmalı, uygulamadan çıkmamalı.

        Tek sayfalık arayüzde WebView'in gezinme geçmişi hiç
        oluşmuyor; `canGoBack()` her zaman false dönüyor ve geri
        tuşu doğrudan uygulamadan çıkıyordu — açık bir coin
        ekranı varken bile.
        """

        activity = Path(
            "android/src/com/signalbot/app/MainActivity.java"
        ).read_text(encoding="utf-8")

        self.assertIn("public void setCanGoBack(", activity)
        self.assertIn("window.SBGoBack", activity)

        app = Path("web/app.js").read_text(encoding="utf-8")

        self.assertIn("window.SBGoBack = goBack;", app)
        self.assertIn("function backTarget()", app)

        # Piyasa sekmesindeyken geri tuşu uygulamadan çıkmalı:
        # her durumu yakalamak kullanıcıyı uygulamada hapseder.
        self.assertIn('if (state.view !== "market") return "view";', app)

    def data_offset(self, name: str) -> int:
        """Girdinin gerçek veri başlangıcı.

        Hizalama dolgusu yerel başlıktaki extra alanına yazılır;
        merkezi dizindeki extra alanı boş kalabilir, bu yüzden
        yerel başlık okunur.
        """

        info = self.archive.getinfo(name)

        header = self.payload[
            info.header_offset : info.header_offset + 30
        ]

        name_length, extra_length = struct.unpack("<HH", header[26:30])

        return info.header_offset + 30 + name_length + extra_length

    def test_resources_are_uncompressed_and_aligned(self) -> None:
        """Android 11+ resources.arsc için bunu şart koşar."""

        info = self.archive.getinfo("resources.arsc")

        self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
        self.assertEqual(self.data_offset("resources.arsc") % 4, 0)

    def test_every_stored_entry_is_aligned(self) -> None:
        for info in self.archive.infolist():
            if info.compress_type != zipfile.ZIP_STORED:
                continue

            alignment = 4096 if info.filename.endswith(".so") else 4

            self.assertEqual(
                self.data_offset(info.filename) % alignment,
                0,
                f"{info.filename} hizalı değil",
            )

    def test_v2_signature_block_present(self) -> None:
        self.assertIn(APK_SIGNING_BLOCK_MAGIC, self.payload)

    def test_size_is_reasonable(self) -> None:
        # Kabuk uygulama küçük olmalı; büyürse yanlış bir şey
        # paketlenmiş demektir.
        self.assertLess(len(self.payload), 2_000_000)
        self.assertGreater(len(self.payload), 5_000)


if __name__ == "__main__":
    unittest.main()
