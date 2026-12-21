#!/usr/bin/env bash
#
# Signal Bot APK üretimi.
#
# Android SDK ya da Android Studio gerekmez. Yalnızca JDK 17+ ve
# internet bağlantısı yeterlidir; gereken araçlar Maven Central'dan
# bir kez indirilip önbelleğe alınır.
#
#   javac      -> Java kaynaklarını derler
#   dx         -> sınıfları classes.dex dosyasına çevirir
#   ARSCLib    -> manifest ve kaynakları ikili biçime kodlar
#   apksig     -> APK'yı imzalar ve doğrular
#
# Kullanım:  ./android/build_apk.sh
# Çıktı:     android/dist/signalbot.apk

set -euo pipefail

cd "$(dirname "$0")"

ANDROID_DIR="$PWD"
CACHE_DIR="${SIGNALBOT_APK_CACHE:-$ANDROID_DIR/.cache}"
BUILD_DIR="$ANDROID_DIR/.build"
DIST_DIR="$ANDROID_DIR/dist"

KEYSTORE="$ANDROID_DIR/keystore/signalbot.p12"
KEY_ALIAS="signalbot"
KEY_PASSWORD="${SIGNALBOT_KEY_PASSWORD:-signalbot}"

MIN_SDK=24

MAVEN="https://repo1.maven.org/maven2"

PYTHON="python3"
command -v python3 >/dev/null 2>&1 || PYTHON="python"

ARSCLIB_URL="$MAVEN/io/github/reandroid/ARSCLib/1.4.0/ARSCLib-1.4.0.jar"
DX_URL="$MAVEN/com/jakewharton/android/repackaged/dalvik-dx/14.0.0_r21/dalvik-dx-14.0.0_r21.jar"
APKSIG_URL="$MAVEN/com/android/tools/build/apksig/2.3.0/apksig-2.3.0.jar"
ANDROID_JAR_URL="$MAVEN/com/google/android/android/4.1.1.4/android-4.1.1.4.jar"
# org.json Android'de hazır gelir; yalnızca derleme için gerekir.
JSON_URL="$MAVEN/org/json/json/20240303/json-20240303.jar"

say() {
    printf "\n\033[1m>> %s\033[0m\n" "$1"
}

fetch() {
    local url="$1"
    local target="$2"

    if [ -s "$target" ]; then
        return
    fi

    echo "   indiriliyor: $(basename "$target")"
    curl -sSL --fail -o "$target" "$url"
}

# --------------------------------------------------------------
say "Araçlar hazırlanıyor"

mkdir -p "$CACHE_DIR" "$BUILD_DIR" "$DIST_DIR"

fetch "$ARSCLIB_URL"    "$CACHE_DIR/ARSCLib.jar"
fetch "$DX_URL"         "$CACHE_DIR/dx.jar"
fetch "$APKSIG_URL"     "$CACHE_DIR/apksig.jar"
fetch "$ANDROID_JAR_URL" "$CACHE_DIR/android.jar"
fetch "$JSON_URL"        "$CACHE_DIR/json.jar"

# JAVA_TOOL_OPTIONS bazı ortamlarda çıktıyı kirletir.
export JAVA_TOOL_OPTIONS=""

# --------------------------------------------------------------
say "Java kaynakları derleniyor"

rm -rf "$BUILD_DIR/classes" "$BUILD_DIR/main" "$BUILD_DIR/tools" \
    "$BUILD_DIR/stubs"

mkdir -p "$BUILD_DIR/classes" "$BUILD_DIR/tools" "$BUILD_DIR/main" \
    "$BUILD_DIR/stubs"

# Derleme başlığında bulunmayan yeni işaretler. APK'ya konmaz:
# çalışma anında Android'in kendi tanımı kullanılır.
javac --release 8 -nowarn -encoding UTF-8 \
    -d "$BUILD_DIR/stubs" \
    $(find "$ANDROID_DIR/stubs" -name "*.java")

javac \
    --release 8 \
    -nowarn \
    -encoding UTF-8 \
    -cp "$CACHE_DIR/android.jar:$CACHE_DIR/json.jar:$BUILD_DIR/stubs" \
    -d "$BUILD_DIR/classes" \
    $(find "$ANDROID_DIR/src" -name "*.java")

# --------------------------------------------------------------
say "classes.dex üretiliyor"

java -cp "$CACHE_DIR/dx.jar" com.android.dx.command.Main \
    --dex \
    --min-sdk-version=$MIN_SDK \
    --output="$BUILD_DIR/main/classes.dex" \
    "$BUILD_DIR/classes"

# --------------------------------------------------------------
say "Arayüz ve motor gömülüyor"

ASSET_DIR="$BUILD_DIR/main/assets/web"

mkdir -p "$ASSET_DIR"

# Sunucu gerekmez: arayüz ve analiz motoru APK'nın içine girer.
cp "$ANDROID_DIR/../web/index.html" "$ASSET_DIR/"
cp "$ANDROID_DIR/../web/app.js" "$ASSET_DIR/"
cp "$ANDROID_DIR/../web/app.css" "$ASSET_DIR/"
cp "$ANDROID_DIR/../web/manifest.webmanifest" "$ASSET_DIR/"
cp -r "$ANDROID_DIR/../web/engine" "$ASSET_DIR/engine"
cp -r "$ANDROID_DIR/../web/icons" "$ASSET_DIR/icons"

# Yapı damgası APK'nın içine yazılır.
#
# Telefondaki uygulama depodaki koddan geri kalabiliyor ve
# ekranda bunu söyleyen hiçbir şey yoktu: düzeltilmiş bir hata
# cihazda düzelmemiş görünüyor, aynı düzeltme ikinci kez
# yazılıyordu. Artık İsabet ekranının altında hangi sürümün ve
# hangi kaynağın çalıştığı yazılı. Depodaki build.js'e
# dokunulmaz; yalnızca gömülen kopya damgalanır.
SURUM=$(sed -n 's/.*android:versionName="\([^"]*\)".*/\1/p' \
    "$ANDROID_DIR/AndroidManifest.xml")

KAYNAK=$(git -C "$ANDROID_DIR/.." rev-parse --short HEAD 2>/dev/null \
    || echo "bilinmiyor")

DAMGA="$KAYNAK-$(date -u +%Y%m%d)"

cat > "$ASSET_DIR/engine/build.js" <<BUILD
/* Yapı damgası — android/build_apk.sh tarafından üretildi. */

(function (root) {
    "use strict";

    root.SBBuild = {
        version: "$SURUM",
        stamp: "$DAMGA",
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
BUILD

echo "   $(find "$ASSET_DIR" -type f | wc -l) dosya gömüldü ($SURUM / $DAMGA)"

say "Kaynaklar ve manifest paketleniyor"

RES_DIR="$BUILD_DIR/main/resources/package_1"

mkdir -p "$RES_DIR"
cp "$ANDROID_DIR/AndroidManifest.xml" "$BUILD_DIR/main/AndroidManifest.xml"
cp -r "$ANDROID_DIR/res" "$RES_DIR/res"

cat > "$RES_DIR/package.json" <<JSON
{"package_id":127,"package_name":"com.signalbot.app"}
JSON

javac -nowarn -encoding UTF-8 \
    -cp "$CACHE_DIR/ARSCLib.jar:$CACHE_DIR/apksig.jar" \
    -d "$BUILD_DIR/tools" \
    "$ANDROID_DIR/tools/Pack.java" \
    "$ANDROID_DIR/tools/Sign.java" \
    "$ANDROID_DIR/tools/Verify.java"

java -cp "$CACHE_DIR/ARSCLib.jar:$BUILD_DIR/tools" Pack \
    "$BUILD_DIR/main" \
    "$BUILD_DIR/signalbot-raw.apk"

# Android 11+ sıkıştırılmamış resources.arsc'nin 4 bayta hizalı
# olmasını şart koşar. İmzalama düzeni koruduğu için hizalama
# imzadan önce yapılır.
"$PYTHON" "$ANDROID_DIR/tools/align_apk.py" \
    "$BUILD_DIR/signalbot-raw.apk" \
    "$BUILD_DIR/signalbot-unsigned.apk"

# --------------------------------------------------------------
say "İmzalanıyor"

if [ ! -f "$KEYSTORE" ]; then
    echo "   yeni anahtar üretiliyor: $KEYSTORE"

    mkdir -p "$(dirname "$KEYSTORE")"

    keytool -genkeypair \
        -keystore "$KEYSTORE" \
        -storetype PKCS12 \
        -storepass "$KEY_PASSWORD" \
        -keypass "$KEY_PASSWORD" \
        -alias "$KEY_ALIAS" \
        -keyalg RSA \
        -keysize 2048 \
        -validity 10000 \
        -dname "CN=Signal Bot, OU=Signal Bot, O=Signal Bot, L=-, S=-, C=TR" \
        >/dev/null 2>&1
fi

java -Dfile.encoding=UTF-8 --add-exports java.base/sun.security.x509=ALL-UNNAMED \
    -cp "$CACHE_DIR/apksig.jar:$BUILD_DIR/tools" Sign \
    "$BUILD_DIR/signalbot-unsigned.apk" \
    "$DIST_DIR/signalbot.apk" \
    "$KEYSTORE" \
    "$KEY_PASSWORD" \
    "$KEY_ALIAS" \
    "$MIN_SDK"

# --------------------------------------------------------------
say "Doğrulanıyor"

java -Dfile.encoding=UTF-8 -cp "$CACHE_DIR/ARSCLib.jar:$BUILD_DIR/tools" Verify \
    "$DIST_DIR/signalbot.apk"

SIZE=$(wc -c < "$DIST_DIR/signalbot.apk")

printf "\n\033[1;32mHazır:\033[0m %s (%s bayt)\n\n" \
    "$DIST_DIR/signalbot.apk" "$SIZE"

echo "Telefona kurmak için:"
echo "  1. APK dosyasını telefona kopyalayın"
echo "  2. Dosya yöneticisinden açın"
echo "  3. 'Bilinmeyen kaynaklara izin ver' uyarısını onaylayın"
echo ""
