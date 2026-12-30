"""Instala el APK en un emulador como lo haría una persona (tocando el archivo en Descargas) y juega un turno.

Las capturas van al artefacto «capturas» y también al registro, en base64, entre @@IMG y @@END.
"""
import base64, io, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
from collections import namedtuple
from PIL import Image

APK, PKG = sys.argv[1], 'com.ongregs.negociacion'
Node = namedtuple('Node', 'text kind checkable checked x1 y1 x2 y2')
os.makedirs('shots', exist_ok=True)
# Lo que distingue la fase en curso: los nombres están siempre a la vista en la lista de tiempos.
DEAL, BUILD, CARD = 'Intercambios entre jugadores', 'Construir o cambiar en el puerto', 'Comprar o usar una carta'


def adb(*args, raw=False):
    try:
        out = subprocess.run(['adb', *args], capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return b'' if raw else ''
    return out.stdout if raw else (out.stdout + out.stderr).decode(errors='replace')


def sh(command):
    return adb('shell', command)


def shot(name):
    png = adb('exec-out', 'screencap', '-p', raw=True)
    if not png:
        return
    open(f'shots/{name}.png', 'wb').write(png)
    small, data = Image.open(io.BytesIO(png)).convert('RGB'), io.BytesIO()
    small.thumbnail((900, 900))
    small.save(data, 'JPEG', quality=62)
    print(f'::group::captura {name}\n@@IMG {name}')
    text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000):
        print(text[i:i + 4000])
    print('@@END\n::endgroup::', flush=True)
    return Image.open(io.BytesIO(png)).convert('RGB')


def launch():
    sh(f'am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {PKG}/.MainActivity')
    time.sleep(3)


def alive():
    """Reabre la app si el sistema la ha cerrado: Android 14 lo hace al reiniciarse los servicios de Google."""
    if not sh(f'pidof {PKG}').strip():
        print('Android ha cerrado la app; se vuelve a abrir', flush=True)
        launch()


def nodes(tries=5):
    sh('rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml')
    try:
        tree = ET.fromstring(sh('cat /sdcard/ui.xml'))
    except ET.ParseError:  # pasa a veces si la pantalla está cambiando
        if tries == 3 and PKG in sh('dumpsys window | grep mCurrentFocus'):
            sh('input keyevent HOME')  # Android 9 deja a ratos de describir la ventana hasta que se vuelve a ella
            time.sleep(1)
            launch()
        return nodes(tries - 1) if tries > 1 else []
    return [Node((n.get('text') or n.get('content-desc') or '').strip(), n.get('class', ''), n.get('checkable') == 'true',
                 n.get('checked') == 'true', *map(int, re.findall(r'-?\d+', n.get('bounds', '[0,0][0,0]'))))
            for n in tree.iter('node')]


def texts(found=None):
    return [n.text for n in (nodes() if found is None else found) if n.text]


def touch(node, wait=1.0):
    sh(f'input tap {(node.x1 + node.x2) // 2} {(node.y1 + node.y2) // 2}')
    time.sleep(wait)


def fail(message):
    shot('fallo')
    crash = sh('logcat -d -b crash')[-2500:]
    print('::error::' + f'{message}\n{texts()}\n{crash}'.replace('\n', '%0A'), flush=True)
    print(sh(f"logcat -d -b main,system,events | grep -E '{PKG}|lowmemorykiller|am_kill|am_crash|am_anr|packageinstaller' | tail -90"), flush=True)
    sys.exit(1)


def patient(found):
    """Cierra el aviso «no responde», que a veces sale porque el emulador va lento."""
    for n in found:
        if n.text in ('Esperar', 'Wait'):
            touch(n)


def expect(*wanted, tries=12):
    """Espera a que la pantalla tenga todos los textos."""
    seen = []
    for _ in range(tries):
        alive()
        seen = nodes()
        have = texts(seen)
        if all(w in have for w in wanted):
            print('bien:', wanted, flush=True)
            return seen
        patient(seen)
        time.sleep(1.5)
    fail(f'se esperaba {wanted}')


def device_time():
    return sh('date +%T.%N').strip()


def wait(begin, second):
    """Espera hasta `second` segundos después de `begin`, pendiente de que la app siga abierta."""
    while time.time() < begin + second:
        alive()
        time.sleep(max(0, min(1, begin + second - time.time())))


def bells(since):
    """Segundos tras `since` en los que Android empezó a emitir sonidos de más de un segundo, según su mezclador."""
    seconds = lambda t: sum(float(x) * m for x, m in zip(t.split(':'), (3600, 60, 1)))
    history = re.findall(r'\d\d-\d\d (\d\d:\d\d:\d\d\.\d+):\s*\[([^\]]*)\]', sh('dumpsys media.audio_flinger'))
    long = {seconds(t) - seconds(since) for t, power in history if len(re.findall(r'-\d+\.\d', power)) > 17}
    return [round(s, 1) for s in sorted(long) if s > 0]


SOURCE = ('autorizar de esta fuente', 'permitir de esta fuente', 'permitir desde esta fuente', 'allow from this source')


def install():
    """Toca el APK en Descargas y acepta lo que Android vaya preguntando. Devuelve lo que preguntó."""
    for _ in range(30):  # recién arrancado, Android tarda en dejar escribir en Descargas
        sent = adb('push', APK, '/sdcard/Download/turno-catan.apk').strip()
        if str(os.path.getsize(APK)) in sh('ls -l /sdcard/Download/turno-catan.apk'):
            break
        time.sleep(3)
    else:
        fail(f'no se pudo copiar el APK a Descargas: {sent}')
    # Dos maneras de abrir Descargas: la primera se cierra sola en Android 9 y anteriores.
    folder = ["am start -a android.intent.action.VIEW -t vnd.android.document/directory "
              "-d 'content://com.android.externalstorage.documents/document/primary%3ADownload'",
              'am start -a android.intent.action.VIEW_DOWNLOADS']
    if int(sh('getprop ro.build.version.sdk')) < 29:
        folder.reverse()
    sh(folder[0])
    accept = ['Instalar de todas formas', 'Instalar de todos modos', 'Instalar sin analizar', 'Más detalles', 'Ajustes',
              'Continuar', 'Instalar', 'Actualizar', 'Install anyway', 'Install without scanning', 'More details',
              'Settings', 'Continue', 'Install', 'Update', 'turno-catan.apk']
    last, story, idle, allowed = None, [], 0, False
    for i in range(40):
        time.sleep(2)
        now = nodes()
        have = texts(now)
        done = next((n for n in now if n.text.lower() in ('abrir', 'open')), None)
        if done and f'package:{PKG}' in sh(f'pm list packages {PKG}'):
            shot('0-instalada')
            print('INSTALADA; última pantalla:', have, flush=True)
            touch(done, 6)
            for _ in range(20):
                if sh(f'pidof {PKG}').strip():
                    break
                time.sleep(1)
            return story
        if have != last:
            print('PANTALLA', have, flush=True)
            shot(f'0-instalar-{i}')
            story.append(have)
            last = have
        source = next((n for n in now if n.text.lower() in SOURCE), None)
        if source:  # en Android 16 el interruptor no se describe como tal: se toca su fila
            switch = next((n for n in now if n.checkable), None)
            if not (switch.checked if switch else allowed):
                touch(switch or source)
                allowed = True
            sh('input keyevent BACK')
            continue
        patient(now)
        link = next((n for n in now if re.search(r'\n(instalar sin analizar|install without scanning)$', n.text, re.I)), None)
        if link and idle < 3:  # Play Protect lo pone como última línea de un párrafo
            sh(f'input tap {(link.x1 + link.x2) // 2} {link.y2 - (link.y2 - link.y1) // 12}')
            idle += 1
            continue
        button = next((n for label in accept for n in now if n.text.lower() == label.lower()), None)
        if button:
            touch(button)
            idle = 0
        elif idle > 4:
            folder.reverse()
            sh(folder[0])
            idle = 0
        else:
            idle += 1
    fail('no se pudo instalar tocando el archivo')


print('Android', sh('getprop ro.build.version.release').strip(), 'API', sh('getprop ro.build.version.sdk').strip(),
      sh('getprop ro.build.fingerprint').strip(), '| WebView', re.findall(r'versionName=\S+', sh('dumpsys package com.google.android.webview'))[:1],
      '| idioma', sh('getprop persist.sys.locale').strip() or sh('getprop ro.product.locale').strip(), flush=True)
if 'com.android.vending' in sh('pm list packages com.android.vending'):
    # Avisos en español donde está Play Protect. En Android 14, cambiar el idioma reinicia los servicios de Google
    # y con ellos se cierra la app.
    for app in ('com.android.vending', 'com.google.android.packageinstaller', 'com.android.settings', 'com.google.android.documentsui'):
        sh(f'cmd locale set-app-locales {app} --user 0 --locales es-ES')
sh('settings put system screen_off_timeout 1800000')
sh('settings put secure stylus_handwriting_enabled 0')
sh('logcat -c')

# En los primeros minutos los servicios de Google se reinician, y Android cierra la app que los esté usando.
while float(sh('cat /proc/uptime').split()[0]) < 240:
    time.sleep(3)
story = install()

# 1. Pantalla inicial, sin tapar por las barras del sistema.
start = expect('Negociación', DEAL, '1:30', 'Listo', 'Iniciar', 'Siguiente', 'Volver al inicio')
screen = shot('1-inicio')
frames = re.findall(r'type=(statusBars|navigationBars)[^\n]*?frame=\[(\d+),(\d+)\]\[(\d+),(\d+)\]', sh('dumpsys window'))
bars = {kind: tuple(map(int, box)) for kind, *box in frames}
inside = [n for n in start if n.text and 'Button' in n.kind or n.text == 'Negociación']
top, bottom = min(n.y1 for n in inside), max(n.y2 for n in inside)
print('barras:', bars, '| contenido de', top, 'a', bottom, flush=True)
if 'statusBars' in bars and top < bars['statusBars'][3]:
    fail(f'el contenido empieza en {top}, debajo de la barra de estado {bars}')
if 'navigationBars' in bars and bottom > bars['navigationBars'][1]:
    fail(f'el contenido acaba en {bottom}, debajo de la barra de navegación {bars}')

at = {n.text: n for n in start}
width, height = map(int, re.findall(r'(\d+)x(\d+)', sh('wm size'))[-1])
clock, state = at['1:30'], at['Listo']


def dark(image):
    """Filas negras en el fondo azul: la parte de la pantalla que se ha quedado sin pintar."""
    rows = [y for y in range(top, bottom) if image.getpixel((width // 40, y)) == (0, 0, 0)]
    return rows and (rows[0], rows[-1])


print('sin pintar al abrir:', dark(screen), flush=True)
if dark(screen):
    time.sleep(5)
    if dark(shot('1-inicio-despues')):
        fail('parte de la pantalla sigue sin pintar')
print('tiempo:', clock[4:], '| estado:', state[4:], '| pantalla:', width, height, flush=True)
if abs(clock.x1 + clock.x2 - width) > width * .06 or abs(state.x1 + state.x2 - width) > width * .06 or state.y1 < clock.y1:
    fail('el tiempo no está centrado en la loseta')
if at['Carta de desarrollo'].y2 > height:
    fail('los tiempos de las fases no caben en la pantalla')
main, following, home = at['Iniciar'], at['Siguiente'], at['Volver al inicio']

# 2. Un tiempo distinto por fase: 0:15, 0:30 y 0:15.
less = sorted((n for n in start if n.text == 'Quitar 15 segundos'), key=lambda n: n.y1)
for row, times in zip(less, (5, 2, 1)):
    for _ in range(times):
        touch(row, .3)
expect(DEAL, '0:15', 'Listo')
shot('2-tiempos')

# 3. Turno completo sin tocar nada: pasa solo de fase y acaba en negociación, parado.
rang, since, begin = [], device_time(), time.time()


def listen():
    """Apunta las campanas nuevas. Hay que hacerlo en cada fase: Android solo recuerda los últimos 10 s de sonido."""
    rang.extend(s for s in bells(since) if all(abs(s - known) > 4 for known in rang))


touch(main, 0)
for name, second in (('3-negociacion', 4), ('4-construccion', 27), ('5-carta', 50)):
    wait(begin, second)
    shot(name)
    listen()
    if name == '4-construccion':
        print('pantalla encendida:', 'KEEP_SCREEN_ON' in sh('dumpsys window windows'), flush=True)
wait(begin, 63)
expect(DEAL, '0:15', 'Turno terminado', 'Iniciar')
shot('6-fin-de-turno')
listen()
print('campanas a los', rang, 'segundos', flush=True)
# El toque tarda en llegar al emulador, así que importa sobre todo lo que va de una campana a otra.
if len(rang) != 3 or not 14 < rang[0] < 19 or abs(rang[1] - rang[0] - 30) > 1 or abs(rang[2] - rang[1] - 15) > 1:
    fail('la campana no ha sonado a los 15, 45 y 60 segundos')
expect(DEAL, '0:15', 'Turno terminado', 'Iniciar')

# 4. «Siguiente» en cada fase y «Volver al inicio» desde las otras dos.
touch(following, .5); touch(main)
expect(BUILD, 'En pausa', 'Continuar')
touch(home)
expect(DEAL, '0:15', 'Listo', 'Iniciar')
touch(following, .5); touch(following, .5); touch(main)
expect(CARD, 'En pausa', 'Terminar turno')
shot('7-carta-en-pausa')
touch(home)
expect(DEAL, '0:15', 'Listo', 'Iniciar')
touch(following, .5); touch(following, .5); touch(following, .5)
expect(DEAL, '0:15', 'Listo', 'Iniciar')

# 5. Escribir un tiempo con el teclado, que no debe tapar el campo.
fields = sorted((n for n in nodes() if n.kind.endswith('EditText')), key=lambda n: (n.y1, n.x1))
touch(fields[-1], 2.5)
shot('8-teclado')
field = max((n for n in nodes() if n.kind.endswith('EditText')), key=lambda n: (n.y1, n.x1))
keyboard = re.search(r'type=ime[^\n]*?frame=\[\d+,(\d+)\]', sh('dumpsys window'))
print('campo hasta', field.y2, '| teclado desde', keyboard and keyboard.group(1), flush=True)
if keyboard and int(keyboard.group(1)) and field.y2 - (field.y2 - field.y1) / 4 > int(keyboard.group(1)):  # por debajo del número
    fail('el teclado tapa el campo')
sh('input text 40'); sh('input keyevent ENTER'); time.sleep(1.5)
if 'inputShown=true' in sh('dumpsys input_method').replace('mInputShown', 'inputShown'):
    sh('input keyevent BACK')

# 6. Los tiempos se conservan al cerrar la app.
sh(f'am force-stop {PKG}')
launch()
values = [n.text for n in sorted((n for n in expect(DEAL, '0:15', 'Iniciar') if n.kind.endswith('EditText')), key=lambda n: (n.y1, n.x1))]
print('tiempos guardados:', values, '| sin pintar al reabrir:', dark(shot('8-reabierta')), flush=True)
if values != ['0', '15', '0', '30', '0', '40']:
    fail(f'tiempos guardados: {values}')

# 7. Si Android cierra la app a mitad de turno, al reabrirla sigue donde toca y la campana suena a su hora.
since, begin = device_time(), time.time()
touch(following, 2)
sh(f'am force-stop {PKG}')
launch()
wait(begin, 35)
resumed = bells(since)
touch(main, .5)  # en pausa, porque con la cuenta en marcha Android no siempre consigue describir la pantalla
expect(CARD, 'En pausa', 'Continuar')
print('campana tras reabrir la app a los', resumed, 'segundos', flush=True)
if len(resumed) != 1 or not 29 < resumed[0] < 34:
    fail('la campana no ha sonado a los 30 segundos al reabrir la app')

# 8. «Atrás» la deja en segundo plano, sin cerrarla.
sh('input keyevent BACK'); time.sleep(1.5)
kept = re.search(r'Hist\s+#\d+: ActivityRecord\{[^}]*' + re.escape(PKG), sh('dumpsys activity activities'))
print('tras Atrás:', texts()[:6], '| sigue abierta:', bool(kept), flush=True)
if not kept:
    fail('«Atrás» cierra la app')
launch()
expect(CARD, 'En pausa')
touch(home)

# 9. Apaisado.
sh('settings put system accelerometer_rotation 0'); sh('settings put system user_rotation 1'); time.sleep(4)
if (nodes() or [clock])[0].x2 <= width:  # hay Android que no gira: se le cambia la forma a la pantalla
    sh(f'wm size {height}x{width}'); time.sleep(4)
wide = {n.text: n for n in expect(DEAL, '0:15', 'Iniciar', 'Siguiente', 'Volver al inicio', 'Carta de desarrollo')}
shot('9-apaisado')
if wide['0:15'].x2 > wide['Iniciar'].x1 or wide['Carta de desarrollo'].y2 > width:
    fail('en apaisado la loseta no está a la izquierda o los tiempos no caben')
sh('settings put system user_rotation 0'); sh('wm size reset')

crash = sh('logcat -d -b crash')
if PKG in crash:
    fail('la app ha fallado')
asked = ' → '.join(' / '.join(s[:7]) for s in story)
print(f'::notice::Android {sh("getprop ro.build.version.release").strip()}: instalada tocando el archivo y turno completo correcto. Preguntas: {asked}'.replace('\n', ' ')[:3900])
