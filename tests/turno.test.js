// Comprueba el turno en tres fases en un navegador, con el reloj simulado salvo en una prueba.
// Uso: node --test tests/turno.test.js   (necesita Playwright con Chromium)
// Con CHROMIUM=/ruta/chrome se prueba en otra versión del navegador (Playwright admite desde la 83).
const { describe, test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { chromium } = require('playwright');

const FILE = path.resolve(__dirname, '../index.html'), URL = 'file://' + FILE;
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.CHROMIUM }) });
after(() => browser.close());

// Abre la página. Con `real` corre el reloj de verdad. Registra cada nota que se programa o se corta.
async function open({ real, saved = {}, before = '', viewport = { width: 390, height: 780 } } = {}) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage(), errors = [];
  page.setDefaultTimeout(3000);
  page.on('pageerror', e => errors.push(e.message));
  if (!real) await page.clock.install({ time: new Date('2026-01-01T12:00:00') });
  await page.addInitScript(([saved, before]) => {
    if (!sessionStorage.getItem('x')) { sessionStorage.setItem('x', 1); for (const k in saved) localStorage.setItem(k, saved[k]) }
    window.notes = []; window.screenOn = [];
    window.AndroidApp = { keepScreenOn: v => screenOn.push(v) };
    const { start, stop } = OscillatorNode.prototype;
    OscillatorNode.prototype.start = function (at) {
      this.note = { at, in: at - this.context.currentTime, hz: this.frequency.value, cut: false };
      notes.push(this.note); return start.call(this, at);
    };
    OscillatorNode.prototype.stop = function (at) {
      if (at === undefined && this.note) { this.note.cut = true; this.note.cutAt = this.context.currentTime }
      return stop.call(this, at);
    };
    eval(before);
  }, [saved, before]);
  await page.goto(URL);
  if (!real) await page.clock.pauseAt(new Date('2026-01-01T12:01:00'));
  const see = () => page.evaluate(() => {
    const t = id => document.getElementById(id).textContent.trim(), app = document.getElementById('app');
    return { fase: t('name'), tiempo: t('time'), estado: t('status'), boton: t('main'), sigue: t('next'), modo: app.dataset.state,
      tiempos: [0, 1, 2].map(i => document.getElementById('min' + i).value + ':' + document.getElementById('sec' + i).value) };
  });
  const is = async (want, why) => { const now = await see(); for (const k in want) assert.deepEqual(now[k], want[k], `${why || ''} ${k}: ${JSON.stringify(now)}`) };
  // Golpes de campana pendientes: segundos que faltan desde que se programaron, uno por final de fase.
  const bells = () => page.evaluate(() => {
    const live = notes.filter(n => !n.cut).map(n => n.in).sort((a, b) => a - b), groups = [];
    for (const t of live) if (!groups.length || t - groups.at(-1).last > 2) groups.push({ first: t, last: t }); else groups.at(-1).last = t;
    return groups.map(g => Math.round(g.first));
  });
  const type = async (i, min, sec) => { await page.fill('#min' + i, min); await page.fill('#sec' + i, sec); await page.press('#sec' + i, 'Enter') };
  const step = (i, d) => page.click(`.row[data-i="${i}"] button[data-d="${d}"]`);
  // Avanza segundo a segundo; el reloj simulado está quieto entre pasos.
  const pass = async s => { for (; s > 0; s--) await page.clock.fastForward(Math.min(s, 1) * 1000) };
  return { page, see, is, bells, type, step, pass, done: async () => { assert.deepEqual(errors, []); await context.close() } };
}

describe('turno en tres fases', { concurrency: 5 }, () => {
  test('empieza en negociación, parado, con un tiempo por fase', async () => {
    const a = await open();
    await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', boton: 'Iniciar', tiempos: ['1:30', '1:00', '0:30'] });
    await a.pass(5);
    await a.is({ tiempo: '1:30' }, 'sigue parado');
    await a.done();
  });

  test('al acabar cada fase empieza la siguiente y el turno vuelve a negociación, parado', async () => {
    const a = await open();
    await a.page.click('#main');
    await a.pass(30); await a.is({ fase: 'Negociación', tiempo: '1:00', modo: 'running' });
    await a.pass(60); await a.is({ fase: 'Construcción', tiempo: '1:00', modo: 'running' });
    await a.pass(20); await a.is({ fase: 'Construcción', tiempo: '0:40' });
    await a.pass(40); await a.is({ fase: 'Carta de desarrollo', tiempo: '0:30', modo: 'running' });
    await a.pass(29); await a.is({ fase: 'Carta de desarrollo', tiempo: '0:01', modo: 'ending' });
    await a.pass(1); await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', boton: 'Iniciar', estado: 'Turno terminado' });
    await a.pass(300); await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready' }, 'sigue parado');
    await a.page.click('#main'); await a.pass(1);
    await a.is({ fase: 'Negociación', tiempo: '1:29', modo: 'running' }, 'otro turno');
    await a.done();
  });

  test('«Siguiente» pasa de fase sin esperar y al final deja la negociación parada', async () => {
    const a = await open();
    await a.page.click('#main'); await a.pass(12);
    await a.is({ sigue: 'Siguiente' });
    await a.page.click('#next'); await a.is({ fase: 'Construcción', tiempo: '1:00', modo: 'running', sigue: 'Siguiente' });
    await a.pass(7);
    await a.page.click('#next'); await a.is({ fase: 'Carta de desarrollo', tiempo: '0:30', modo: 'running', sigue: 'Terminar turno' });
    await a.pass(4);
    await a.page.click('#next'); await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready' });
    await a.pass(60); await a.is({ tiempo: '1:30', modo: 'ready' });
    await a.done();
  });

  test('sin negociación: «Siguiente» desde parado arranca la construcción', async () => {
    const a = await open();
    await a.page.click('#next'); await a.pass(1);
    await a.is({ fase: 'Construcción', tiempo: '0:59', modo: 'running' });
    await a.done();
  });

  test('«Volver al inicio» funciona en las tres fases, en marcha o en pausa', async () => {
    const a = await open();
    for (const skips of [0, 1, 2]) for (const paused of [false, true]) {
      await a.page.click('#main');
      for (let i = 0; i < skips; i++) await a.page.click('#next');
      await a.pass(6);
      if (paused) { await a.page.click('#main'); await a.is({ modo: 'paused', boton: 'Continuar' }) }
      await a.page.click('#home');
      await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', boton: 'Iniciar' }, `fase ${skips} pausa ${paused}`);
      await a.pass(200); await a.is({ tiempo: '1:30', modo: 'ready' });
    }
    await a.done();
  });

  test('la pausa conserva lo que queda en cualquier fase', async () => {
    const a = await open();
    await a.page.click('#next'); await a.pass(15);
    await a.page.click('#main'); await a.is({ fase: 'Construcción', tiempo: '0:45', modo: 'paused', estado: 'En pausa' });
    await a.pass(100); await a.is({ tiempo: '0:45' });
    await a.page.click('#main'); await a.pass(5); await a.is({ fase: 'Construcción', tiempo: '0:40', modo: 'running' });
    await a.done();
  });

  test('cada fase tiene su propio tiempo y se puede cambiar cuando se quiera', async () => {
    const a = await open();
    await a.step(0, 15); await a.is({ tiempo: '1:45', modo: 'ready', tiempos: ['1:45', '1:00', '0:30'] });
    await a.type(2, '0', '20'); await a.is({ tiempo: '1:45', tiempos: ['1:45', '1:00', '0:20'] });
    await a.page.click('#main'); await a.pass(10);
    await a.step(1, -15); await a.is({ fase: 'Negociación', tiempo: '1:35', modo: 'running', tiempos: ['1:45', '0:45', '0:20'] }, 'otra fase no toca la cuenta');
    await a.type(0, '0', '50'); await a.is({ fase: 'Negociación', tiempo: '0:50', modo: 'running' }, 'la fase actual vuelve a empezar');
    await a.page.click('#next'); await a.is({ fase: 'Construcción', tiempo: '0:45' });
    await a.page.click('#next'); await a.is({ fase: 'Carta de desarrollo', tiempo: '0:20' });
    await a.page.click('#next'); await a.is({ fase: 'Negociación', tiempo: '0:50', modo: 'ready' });
    await a.type(0, '0', '0'); await a.is({ tiempo: '0:05' }, 'mínimo');
    await a.type(0, '0', '90'); await a.is({ tiempo: '1:30', tiempos: ['1:30', '0:45', '0:20'] }, '90 segundos');
    await a.done();
  });

  test('recuerda los tiempos, también el que se guardó con la versión anterior', async () => {
    const a = await open({ saved: { 'catan-tiempo': '75', 'catan-sonido': '0' } });
    await a.is({ tiempo: '1:15', tiempos: ['1:15', '1:00', '0:30'] });
    assert.equal(await a.page.getAttribute('#sound', 'aria-pressed'), 'false');
    await a.type(1, '2', '0'); await a.type(2, '0', '45');
    await a.page.reload();
    await a.is({ tiempo: '1:15', tiempos: ['1:15', '2:00', '0:45'] });
    await a.done();
  });

  test('si el móvil se duerme a mitad de turno, al volver está donde toca', async () => {
    const a = await open();
    await a.page.click('#main');
    await a.page.clock.fastForward(100_000); await a.pass(.1);
    await a.is({ fase: 'Construcción', tiempo: '0:50', modo: 'running' });
    await a.page.clock.fastForward(3_600_000); await a.pass(.1);
    await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready' });
    await a.done();
  });

  test('si Android cierra la app a mitad de turno, al reabrirla sigue donde toca', async () => {
    const a = await open();
    await a.page.click('#main'); await a.pass(70);
    await a.page.reload(); await a.is({ fase: 'Negociación', tiempo: '0:20', modo: 'running', boton: 'Pausar' });
    assert.deepEqual(await a.bells(), [20, 80, 110], 'las campanas');
    await a.pass(40); await a.is({ fase: 'Construcción', tiempo: '0:40', modo: 'running' });
    await a.page.click('#main'); await a.pass(600);
    await a.page.reload(); await a.is({ fase: 'Construcción', tiempo: '0:40', modo: 'paused', boton: 'Continuar', estado: 'En pausa' });
    await a.page.click('#home');
    await a.page.reload(); await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', estado: 'Listo' });
    await a.done();
  });

  test('un turno que quedó a medias hace rato no reaparece', async () => {
    const a = await open();
    await a.page.click('#next'); await a.pass(5);
    await a.page.clock.fastForward(3_600_000); await a.page.reload();
    await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', estado: 'Listo' }, 'en marcha');
    await a.page.click('#next'); await a.page.click('#main'); await a.is({ fase: 'Construcción', modo: 'paused' });
    await a.page.clock.fastForward(3_600_000); await a.page.reload();
    await a.is({ fase: 'Negociación', tiempo: '1:30', modo: 'ready', estado: 'Listo' }, 'en pausa');
    await a.done();
  });

  test('la campana queda programada para el final de cada fase', async () => {
    const a = await open();
    await a.page.click('#main'); assert.deepEqual(await a.bells(), [90, 150, 180]);
    await a.step(1, 15); assert.deepEqual(await a.bells(), [90, 165, 195], 'al cambiar una fase posterior');
    await a.page.click('#next'); assert.deepEqual(await a.bells(), [75, 105], 'al pasar de fase');
    await a.page.click('#main'); assert.deepEqual(await a.bells(), [], 'en pausa');
    await a.page.click('#main'); assert.deepEqual(await a.bells(), [75, 105], 'al continuar');
    await a.page.click('#home'); assert.deepEqual(await a.bells(), [], 'al volver al inicio');
    await a.page.click('#sound'); await a.page.click('#main'); assert.deepEqual(await a.bells(), [], 'en silencio');
    await a.page.click('#sound'); assert.deepEqual(await a.bells(), [90, 165, 195], 'al devolver el sonido');
    await a.done();
  });

  test('con el reloj real suena una vez por fase, a tiempo y sin cortarse', async () => {
    const a = await open({ real: true, saved: { 'catan-tiempo': '5', 'catan-tiempo-construccion': '5', 'catan-tiempo-desarrollo': '5' } });
    await a.page.evaluate(() => {
      window.changes = []; const name = document.getElementById('name');
      new MutationObserver(() => changes.push([name.textContent, performance.now()])).observe(name, { childList: true, characterData: true, subtree: true });
    });
    const t0 = await a.page.evaluate(() => { document.getElementById('main').click(); return performance.now() });
    await a.page.waitForTimeout(17_500);
    const changes = await a.page.evaluate(() => changes);
    assert.deepEqual(changes.map(c => c[0]), ['Construcción', 'Carta de desarrollo', 'Negociación']);
    changes.forEach(([, t], i) => assert.ok(Math.abs(t - t0 - 5000 * (i + 1)) < 150, `cambio ${i} a los ${t - t0} ms`));
    assert.deepEqual(await a.bells(), [5, 10, 15]);
    assert.equal(await a.page.evaluate(() => notes.filter(n => n.cut).length), 0);
    await a.is({ fase: 'Negociación', tiempo: '0:05', modo: 'ready' });
    await a.done();
  });

  test('la pantalla sigue encendida durante el turno y un rato después', async () => {
    const a = await open(), last = () => a.page.evaluate(() => screenOn.at(-1));
    await a.page.click('#main'); assert.equal(await last(), true);
    await a.pass(180); await a.is({ modo: 'ready' }); assert.equal(await last(), true);
    await a.pass(120); assert.equal(await last(), true);
    await a.pass(200); assert.equal(await last(), false);
    await a.done();
  });

  test('acepta el estado que dejó abierto la versión anterior', async () => {
    const hot = state => `window.claude = { hot: { snapshot() {}, ready: f => f(${state}) } }`;
    const a = await open({ before: hot('{ dur: 120, mode: "running", left: 120000, end: +new Date("2026-01-01T12:02:10"), sound: true }') });
    await a.is({ fase: 'Negociación', tiempo: '1:10', modo: 'running', tiempos: ['2:00', '1:00', '0:30'] });
    await a.done();
    const b = await open({ before: hot('{ dur: 120, mode: "done", left: 0, end: 0, sound: true }') });
    await b.is({ fase: 'Negociación', tiempo: '2:00', modo: 'ready' });
    await b.done();
  });

  test('el código lo entiende un Android 8 que nunca haya actualizado su navegador (Chrome 58, de 2017)', () => {
    const scripts = [...fs.readFileSync(FILE, 'utf8').matchAll(/<script>([^]*?)<\/script>/g)].map(m => m[1]);
    assert.ok(scripts.length);
    for (const js of scripts) { // acorn viene dentro de Node
      const parser = `require('internal/deps/acorn/acorn/dist/acorn').parse(require('fs').readFileSync(0, 'utf8'), { ecmaVersion: 2017 })`;
      const r = spawnSync(process.execPath, ['--expose-internals', '-e', parser], { input: js, encoding: 'utf8' });
      assert.equal(r.status, 0, r.stderr.split('\n').filter(l => /Error/.test(l)).join());
    }
  });

  test('si el navegador es demasiado antiguo para el código, lo dice', async () => {
    const page = await browser.newPage(), html = fs.readFileSync(FILE, 'utf8');
    await page.setContent(html.replace('<script>', '<script>esto no se entiende;'));
    assert.match(await page.textContent('#hint'), /^Actualiza/);
    assert.equal(await page.isVisible('#main'), false, 'los botones no harían nada');
    await page.close();
  });

  test('cabe en todos los tamaños y los botones se pueden tocar', async () => {
    for (const [width, height] of [[320, 568], [360, 640], [360, 740], [390, 780], [412, 830], [700, 800], [740, 340], [800, 360], [1024, 700], [1200, 800]]) {
      const a = await open({ viewport: { width, height } });
      for (let i = 0; i < 3; i++) {
        const r = await a.page.evaluate(() => ({
          wide: document.documentElement.scrollWidth, title: document.getElementById('name').getBoundingClientRect().height / parseFloat(getComputedStyle(document.getElementById('name')).lineHeight),
          next: document.getElementById('next').getBoundingClientRect().bottom,
          hex: document.getElementById('hex').getBoundingClientRect().toJSON(),
          names: [...document.querySelectorAll('.row>span')].filter(s => s.scrollWidth > s.clientWidth).map(s => s.textContent),
          tops: ['header', '.actions', '.times'].map(q => document.querySelector(q).getBoundingClientRect().top),
          lines: [...document.querySelectorAll('.actions span')].map(s => Math.round(s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).lineHeight))),
          small: [...document.querySelectorAll('button,input')].filter(b => { const q = b.getBoundingClientRect(); return q.height < 44 || (b.tagName === 'BUTTON' && q.width < 44) }).map(b => b.id || b.textContent)
        }));
        assert.equal(r.wide, width, `${width}x${height} se desborda`);
        assert.ok(r.title < 1.5, `${width}x${height} el título ocupa dos líneas`);
        assert.ok(r.hex.width >= 180 && r.hex.top >= 0 && r.hex.bottom <= height, `${width}x${height} la loseta no se ve entera: ${JSON.stringify(r.hex)}`);
        assert.deepEqual([...r.tops].sort((a, b) => a - b), r.tops, `${width}x${height} bloques desordenados`);
        assert.deepEqual(r.names, [], `${width}x${height} el nombre no cabe`);
        if (width >= 360) assert.deepEqual(r.lines, [1, 1, 1], `${width}x${height} botones en dos líneas`);
        assert.ok(r.next <= height, `${width}x${height} los controles quedan fuera (${r.next})`);
        assert.deepEqual(r.small, [], `${width}x${height}`);
        await a.page.click('#next');
      }
      await a.done();
    }
  });
});
