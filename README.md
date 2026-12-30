# ONGregs

## Turno Catán

Temporizador para partidas de Catán. Cada turno tiene tres fases, cada una con su tiempo: negociación,
construcción (o puerto) y carta de desarrollo. Al acabar una suena una campana y empieza la siguiente;
tras la última vuelve a negociación y espera parado.

- [`turno-catan.apk`](turno-catan.apk?raw=true): la app lista para instalar (Android 5 o posterior).
- `index.html`: el temporizador, en un solo archivo. Se abre en cualquier navegador y funciona sin conexión.
- `android/`: la app que lo incluye. Se compila con `android/build.sh` (instrucciones dentro).
- `tests/`: `node --test tests/turno.test.js` prueba el turno en un navegador; `tests/emulador.py` instala
  el APK en un emulador y juega un turno (lo ejecuta GitHub Actions al cambiar el APK).
