# Ciegas

App Android de ciegas para torneos caseros de Texas Hold'em. Calcula fichas por jugador, recompras,
niveles y premios según la duración elegida, y avisa con un sonido en cada subida.

- `web/`: interfaz y cálculos. Funciona también abriendo `index.html` en un navegador.
- `android/`: la app. Incluye `web/` sin conexión y un servicio que avisa con la pantalla apagada.
- `tests/`: pruebas del cálculo (`node --test tests/plan.test.js`) y del APK en un emulador.

## Conseguir el APK

En GitHub, **Actions → APK**, última ejecución, descarga `ciegas-apk`. Para compilarlo en local, con
el SDK de Android: `cd android && ./gradlew assembleRelease`.

La clave `android/sideload.keystore` es pública a propósito y solo sirve para instalar la app a mano.
Para Google Play hace falta una clave propia y privada.

## Cómo calcula

- La partida suele acabar cuando la ciega grande ronda el 5 % de las fichas en juego. Los niveles
  suben de forma gradual hasta ese punto a la hora elegida.
- Las fichas en uso se reparten entre los jugadores y una reserva para recompras, así que nunca faltan.
- La recompra cuesta lo mismo por ficha que el buy-in.
- Cada recompra hace crecer el bote y recalcula los niveles que quedan.
