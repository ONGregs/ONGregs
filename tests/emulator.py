"""Prueba el APK en un emulador: abre, empieza una partida de 30 min, apaga la pantalla y comprueba la subida."""
import os, re, subprocess, sys, time
import xml.etree.ElementTree as ET

os.makedirs('shots', exist_ok=True)

def adb(*a, raw=False):
    out = subprocess.run(['adb', *a], capture_output=True, timeout=120).stdout
    return out if raw else out.decode(errors='replace')

def shot(name):
    open(f'shots/{name}.png', 'wb').write(adb('exec-out', 'screencap', '-p', raw=True))

def nodes():
    adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
    try:
        return [((n.get('text') or n.get('content-desc') or ''), n.get('bounds'))
                for n in ET.fromstring(adb('shell', 'cat', '/sdcard/ui.xml')).iter('node')]
    except ET.ParseError:
        return []

def tap(label, tries=12):
    seen = []
    for _ in range(tries):
        seen = nodes()
        for text, box in seen:
            if text.startswith(label):
                x1, y1, x2, y2 = map(int, re.findall(r'\d+', box))
                adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
                time.sleep(2)
                return
        time.sleep(3)
    fail(f'no aparece "{label}"; se ve {[t for t, _ in seen if t][:20]}')

def fail(message):
    shot('fallo')
    crash = adb('logcat', '-d', '-b', 'crash')[-1500:]
    print('::error::' + (message + '\n' + crash).replace('\n', '%0A'))
    sys.exit(1)

def title():
    found = re.search(r'pkg=com\.ongregs\.ciegas.*?android\.title=String \(([^)]*)\)',
                      adb('shell', 'dumpsys', 'notification', '--noredact'), re.S)
    return found and found.group(1)

print(adb('install', '-r', sys.argv[1]))
adb('shell', 'pm', 'grant', 'com.ongregs.ciegas', 'android.permission.POST_NOTIFICATIONS')
adb('logcat', '-c')
adb('shell', 'am', 'start', '-W', '-n', 'com.ongregs.ciegas/.MainActivity')
time.sleep(8)
shot('1-preparacion')
tap('30 min')
tap('Empezar partida')
shot('2-partida')
first = title()
if not first:
    time.sleep(15)
    service = adb('shell', 'dumpsys', 'activity', 'services', 'com.ongregs.ciegas')[:900]
    fail(f'no hay notificación de partida; 15 s después: {title()}\n{[t for t, _ in nodes() if t][:12]}\n{service}\n'
         + adb('logcat', '-d', '-s', 'AndroidRuntime:E', 'chromium:I', 'ActivityManager:W')[-1200:])
adb('shell', 'input', 'keyevent', 'HOME')
adb('shell', 'input', 'keyevent', 'SLEEP')
time.sleep(5 * 60 + 5)
second = title()
players = adb('shell', 'dumpsys', 'audio')
rang = len(re.findall(r'player piid:\d+ .*?event:started', players))
adb('shell', 'input', 'keyevent', 'WAKEUP')
adb('shell', 'wm', 'dismiss-keyguard')
adb('shell', 'am', 'start', '-W', '-n', 'com.ongregs.ciegas/.MainActivity')
time.sleep(4)
shot('3-nivel-2')
texts = [t for t, _ in nodes()]
if not second or second == first:
    fail(f'las ciegas no subieron con la pantalla apagada: {first} -> {second}')
if 'Nivel 2' not in texts:
    fail(f'la interfaz no está en el nivel 2: {texts[:15]}')
if not rang:
    fail('no consta ningún sonido reproducido')
print(f'::notice::Con la pantalla apagada: {first} -> {second}; sonidos iniciados: {rang}')
