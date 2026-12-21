/* Yapı damgası.

   Telefondaki uygulama ile depodaki kod birbirinden ayrılabilir:
   APK eski kalır, tarayıcı önbelleği eski dosyayı tutar. Ekranda
   bunu söyleyen hiçbir şey yoktu — düzeltilmiş bir hata cihazda
   düzelmemiş görünüyor, aynı düzeltme ikinci kez yazılıyordu.

   Bu dosya İsabet ekranının altındaki sürüm satırını besler.
   `android/build_apk.sh` APK'ya kopyalarken damgayı kaynak
   sürümüyle (commit) yeniden yazar; depoda duran hâli
   "kaynak" der, çünkü doğrudan kaynaktan çalışan bir kopyanın
   damgası yoktur. */

(function (root) {
    "use strict";

    root.SBBuild = {
        // android/AndroidManifest.xml -> android:versionName
        version: "8.0",

        // Yapı sırasında yazılır; kaynaktan çalışırken boştur.
        stamp: "",
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
