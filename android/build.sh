#!/usr/bin/env bash
# Compila el APK sin Gradle. En Ubuntu:
#   apt-get install aapt apksigner zipalign dalvik-exchange libandroid-23-java default-jdk-headless
# Uso: KEYSTORE=ruta/clave.jks KEYSTORE_PASS=... android/build.sh
# Si la clave no existe se crea. Guárdala: hace falta la misma para publicar actualizaciones.
set -euo pipefail
cd "$(dirname "$0")"
: "${KEYSTORE:?Indica KEYSTORE}" "${KEYSTORE_PASS:?Indica KEYSTORE_PASS}"
export KEYSTORE_PASS
SDK=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
rm -rf build; mkdir -p build/{gen,classes,assets}
cp ../index.html build/assets/
aapt package -f -m -J build/gen -M AndroidManifest.xml -S res -A build/assets -I "$SDK" -0 arsc -F build/app.apk
javac -nowarn --release 8 -encoding UTF-8 -cp "$SDK" -d build/classes $(find src build/gen -name '*.java')
dalvik-exchange --dex --min-sdk-version=21 --output=build/classes.dex build/classes
(cd build && aapt add app.apk classes.dex >/dev/null)
zipalign -f -p 4 build/app.apk build/aligned.apk
[ -f "$KEYSTORE" ] || keytool -genkeypair -keystore "$KEYSTORE" -storepass:env KEYSTORE_PASS -alias app \
  -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Negociacion"
apksigner sign --ks "$KEYSTORE" --ks-pass env:KEYSTORE_PASS --out ../turno-catan.apk build/aligned.apk
rm -f ../turno-catan.apk.idsig
echo "Listo: turno-catan.apk"
