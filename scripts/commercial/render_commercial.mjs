#!/usr/bin/env node
/**
 * SpatialForge 20s Apple-Style Commercial Video Renderer (1920x1080 @ 60 FPS).
 *
 * Phase 1: Captures crisp high-DPI live UI plates from real SpatialForge Store Map & Agent Bench.
 * Phase 2: Renders 1,200 deterministic 1920x1080 frames (combining real 60fps Three.js WebGL2
 *          architectural orbits, Apple Keynote typography, live UI bezels, and 3-tier LOD spec)
 *          piping lossless PNG frames directly into FFmpeg alongside the 120 BPM soundtrack.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const DOCS_DIR = path.join(REPO_ROOT, 'docs');
const STAGE_HTML = path.join(__dirname, 'stage.html');
const TMP_DIR = '/tmp/sf_commercial_build';
const PLATES_DIR = path.join(TMP_DIR, 'plates');

const FPS = 60;
const DURATION_S = 20;
const TOTAL_FRAMES = FPS * DURATION_S; // 1200 frames exact

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.hdr': 'application/octet-stream',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
  '.webmanifest': 'application/manifest+json',
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function findChrome() {
  const candidates = [
    process.env.CHROME_BIN,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error('Google Chrome binary not found');
}

function startServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      if (cleanUrl === '/__commercial/stage.html') {
        res.writeHead(200, { 'Content-Type': MIME['.html'] });
        fs.createReadStream(STAGE_HTML).pipe(res);
        return;
      }
      if (cleanUrl.startsWith('/__plates/')) {
        const fname = path.basename(cleanUrl);
        const fp = path.join(PLATES_DIR, fname);
        if (!fs.existsSync(fp)) {
          res.writeHead(404);
          res.end('Not found');
          return;
        }
        res.writeHead(200, { 'Content-Type': MIME['.png'] });
        fs.createReadStream(fp).pipe(res);
        return;
      }

      let rel = decodeURIComponent(cleanUrl).replace(/^\/+/, '');
      if (!rel || rel.endsWith('/')) rel += 'index.html';
      const fullPath = path.resolve(DOCS_DIR, rel);
      if (!fullPath.startsWith(DOCS_DIR) || !fs.existsSync(fullPath) || fs.statSync(fullPath).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, {
        'Content-Type': MIME[ext] || 'application/octet-stream',
        'Access-Control-Allow-Origin': '*',
      });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => resolve({ server, port: server.address().port }));
  });
}

async function waitForJson(url, timeoutMs = 15000) {
  const end = Date.now() + timeoutMs;
  while (Date.now() < end) {
    try {
      const r = await fetch(url);
      if (r.ok) return await r.json();
    } catch {}
    await sleep(150);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.ready = new Promise((res, rej) => {
      this.ws.addEventListener('open', res);
      this.ws.addEventListener('error', rej);
    });
    this.ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
  }
  async send(method, params = {}) {
    await this.ready;
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async evalAsync(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      throw new Error(`Page eval error: ${JSON.stringify(res.exceptionDetails)}`);
    }
    return res.result?.value;
  }
  async capturePng() {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png' });
    return Buffer.from(data, 'base64');
  }
  close() {
    try {
      this.ws.close();
    } catch {}
  }
}

async function main() {
  const outMp4 = path.resolve(process.argv[2] || path.join(DOCS_DIR, 'media/spatialforge-commercial-20s.mp4'));
  const audioWav = path.resolve(process.argv[3] || path.join(TMP_DIR, 'soundtrack.wav'));
  if (!fs.existsSync(audioWav)) {
    throw new Error(`Soundtrack WAV missing at ${audioWav}. Run compose_soundtrack.py first.`);
  }

  fs.mkdirSync(PLATES_DIR, { recursive: true });
  const { server, port } = await startServer();
  const baseUrl = `http://127.0.0.1:${port}`;

  const debugPort = 19512;
  const profileDir = `/tmp/sf_commercial_chrome_${process.pid}_${Date.now()}`;
  fs.mkdirSync(profileDir, { recursive: true });

  const chrome = spawn(
    findChrome(),
    [
      '--headless=new',
      `--remote-debugging-port=${debugPort}`,
      `--user-data-dir=${profileDir}`,
      '--no-first-run',
      '--no-default-browser-check',
      '--disable-background-timer-throttling',
      '--enable-webgl',
      '--ignore-gpu-blocklist',
      '--window-size=1920,1080',
      'about:blank',
    ],
    { stdio: 'ignore' },
  );

  let cdp = null;
  let ffmpeg = null;

  try {
    const targets = await waitForJson(`http://127.0.0.1:${debugPort}/json/list`);
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    cdp = new CdpClient(pageTarget.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');

    // === PHASE 1: Capture Razor-Sharp 1480x820@2x Live UI Plates from Real SpatialForge & Agent Bench ===
    console.log('[1/3] Capturing high-DPI live UI plates from real SpatialForge & Agent Bench...');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1480,
      height: 820,
      deviceScaleFactor: 2,
      mobile: false,
    });

    // Plate 1: Live SpatialForge 3D Store Map (Shanghai B1 LOW 220 KB Rider Mode)
    await cdp.send('Page.navigate', { url: `${baseUrl}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3400);
    fs.writeFileSync(path.join(PLATES_DIR, 'store_ui.png'), await cdp.capturePng());
    console.log('  captured store_ui.png');

    // Plate 2: Live Agent Bench 3D-Synced Visual Inspector (GT vs Pred)
    await cdp.send('Page.navigate', { url: `${baseUrl}/bench/` });
    await sleep(2400);
    await cdp.evalAsync(`
      document.getElementById('tab-inspector').click();
    `);
    await sleep(2600);
    await cdp.evalAsync(`
      const tf = document.getElementById('filter-task');
      tf.value = 'object_localization';
      tf.dispatchEvent(new Event('change'));
    `);
    await sleep(2600);
    fs.writeFileSync(path.join(PLATES_DIR, 'bench_inspector.png'), await cdp.capturePng());
    console.log('  captured bench_inspector.png');

    // Plates 3-6: Live Agent Bench Multi-Step Trajectory Replay (Step 1, Step 2 LOOP, Step 3 LOOP, Step 6 RECOVER)
    await cdp.evalAsync(`document.getElementById('tab-replay').click();`);
    await sleep(2200);
    await cdp.evalAsync(`
      const rm = document.getElementById('replay-model');
      rm.value = '1'; // mock_loop_prone
      rm.dispatchEvent(new Event('change'));
    `);
    await sleep(2400);

    const replayStepIndices = [0, 1, 2, 5];
    for (let i = 0; i < replayStepIndices.length; i++) {
      const idx = replayStepIndices[i];
      await cdp.evalAsync(`(() => {
        const chips = document.querySelectorAll('#replay-step-strip .step-chip');
        if (chips[${idx}]) chips[${idx}].click();
      })()`);
      await sleep(1100);
      fs.writeFileSync(path.join(PLATES_DIR, `replay_${i}.png`), await cdp.capturePng());
      console.log(`  captured replay_${i}.png (step idx ${idx})`);
    }

    // Locate real Three.js HIGH/MID/LOW captures of real_sz_baozi from dataset v1.0.0 for Shot 07
    const views = JSON.parse(fs.readFileSync(path.join(DOCS_DIR, 'bench/datasets/v1.0.0/views.json'), 'utf-8'));
    const findImg = (vid) => {
      const v = views.find((x) => x.view_id === vid);
      if (!v) throw new Error(`Missing view ${vid}`);
      return `${baseUrl}/bench/datasets/v1.0.0/images/${v.image_filename}`;
    };

    // === PHASE 2: Render All 1,200 Frames at 1920x1080 60 FPS Piped to FFmpeg ===
    console.log('[2/3] Loading 1920x1080 film stage & starting FFmpeg H.264 High Profile encoder...');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await cdp.send('Page.navigate', { url: `${baseUrl}/__commercial/stage.html` });
    const deadline = Date.now() + 25000;
    while (Date.now() < deadline) {
      if (await cdp.evalAsync('Boolean(window.__FILM_READY__)')) break;
      await sleep(150);
    }

    await cdp.evalAsync(`window.__FILM__.preloadAssets(${JSON.stringify({
      store_ui: `${baseUrl}/__plates/store_ui.png`,
      bench_inspector: `${baseUrl}/__plates/bench_inspector.png`,
      replay_0: `${baseUrl}/__plates/replay_0.png`,
      replay_1: `${baseUrl}/__plates/replay_1.png`,
      replay_2: `${baseUrl}/__plates/replay_2.png`,
      replay_3: `${baseUrl}/__plates/replay_3.png`,
      lod_high: findImg('real_sz_baozi__overview__high'),
      lod_mid: findImg('real_sz_baozi__overview__mid'),
      lod_low: findImg('real_sz_baozi__overview__low'),
    })})`);

    fs.mkdirSync(path.dirname(outMp4), { recursive: true });
    ffmpeg = spawn(
      'ffmpeg',
      [
        '-y',
        '-f', 'image2pipe',
        '-vcodec', 'png',
        '-framerate', String(FPS),
        '-i', '-',
        '-i', audioWav,
        '-map', '0:v:0',
        '-map', '1:a:0',
        '-c:v', 'libx264',
        '-profile:v', 'high',
        '-level', '4.2',
        '-crf', '19',
        '-preset', 'slow',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-ar', '48000',
        '-movflags', '+faststart',
        '-shortest',
        outMp4,
      ],
      { stdio: ['pipe', 'ignore', 'pipe'] },
    );

    let ffErr = '';
    ffmpeg.stderr.on('data', (d) => { ffErr += d.toString(); });

    const tStart = Date.now();
    for (let f = 0; f < TOTAL_FRAMES; f++) {
      await cdp.evalAsync(`window.__FILM__.renderFrame(${f}, ${FPS})`);
      const pngBuf = await cdp.capturePng();
      const canContinue = ffmpeg.stdin.write(pngBuf);
      if (!canContinue) {
        await new Promise((r) => ffmpeg.stdin.once('drain', r));
      }
      if ((f + 1) % 120 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
        console.log(`  rendered ${f + 1}/${TOTAL_FRAMES} frames (${((f + 1) / FPS).toFixed(1)}s / 20.0s) in ${elapsed}s`);
      }
    }

    console.log('[3/3] Finalizing H.264 + AAC master mux...');
    ffmpeg.stdin.end();
    const exitCode = await new Promise((resolve) => ffmpeg.on('close', resolve));
    if (exitCode !== 0) {
      throw new Error(`FFmpeg failed (code ${exitCode}):\n${ffErr.slice(-1500)}`);
    }
    const stat = fs.statSync(outMp4);
    console.log(`SUCCESS: Rendered 20.00s 1080p60 commercial -> ${outMp4} (${(stat.size / 1024 / 1024).toFixed(2)} MB)`);
  } finally {
    if (cdp) cdp.close();
    chrome.kill('SIGTERM');
    server.close();
    await sleep(350);
    try {
      fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 3 });
    } catch {}
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
