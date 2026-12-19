#!/usr/bin/env node
/**
 * SpatialForge 45s Apple × OpenAI Launch Film Renderer (1920x1080 @ 30 FPS, 1,350 frames).
 *
 * Phase 1: Starts the real compiled Go Edge Gateway (`dist/spatialforge-gateway`),
 *          captures crisp 2x Retina live plates from:
 *            - Real GitHub page (`https://github.com/yangling-happy/SpatialForge`)
 *            - Live Web App 4-step walkthrough (photo fly-to, rider check-in, PWA+QR, Go Studio validation)
 *            - Live Mobile 390x844 views (iOS collapsed/expanded drawer, Android open kitchen & QR)
 *            - Live Agent Bench views (3D synced Inspector, Trajectory Replay steps, LOD Matrix)
 * Phase 2: Renders 1,350 lossless PNG frames combining live 30fps Three.js architectural orbits
 *          and editorial Apple/OpenAI motion graphics piped directly to FFmpeg H.264 + AAC.
 * Phase 3: Extracts a high-res clickable poster thumbnail (`spatialforge-film-45s-poster.png`)
 *          for embedding cleanly in README.md / README.zh-CN.md / README.ja.md.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const DOCS_DIR = path.join(REPO_ROOT, 'docs');
const STAGE_HTML = path.join(__dirname, 'stage_45s.html');
const TMP_DIR = '/tmp/sf_film45';
const PLATES_DIR = path.join(TMP_DIR, 'plates');

const FPS = 30;
const DURATION_S = 45;
const TOTAL_FRAMES = FPS * DURATION_S; // 1350 frames exact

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

function startStageServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      if (cleanUrl === '/__commercial/stage_45s.html') {
        res.writeHead(200, { 'Content-Type': MIME['.html'] });
        fs.createReadStream(STAGE_HTML).pipe(res);
        return;
      }
      if (cleanUrl.startsWith('/__plates/')) {
        const fp = path.join(PLATES_DIR, path.basename(cleanUrl));
        if (!fs.existsSync(fp)) { res.writeHead(404); res.end('Not found'); return; }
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

async function waitForUrl(url, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try { const r = await fetch(url); if (r.ok) return r; } catch {}
    await sleep(180);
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
  async capturePng(extra = {}) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png', ...extra });
    return Buffer.from(data, 'base64');
  }
  close() { try { this.ws.close(); } catch {} }
}

async function main() {
  const outMp4 = path.resolve(process.argv[2] || path.join(DOCS_DIR, 'media/spatialforge-film-45s.mp4'));
  const audioWav = path.resolve(process.argv[3] || path.join(TMP_DIR, 'soundtrack_45s.wav'));
  if (!fs.existsSync(audioWav)) {
    throw new Error(`Soundtrack WAV missing at ${audioWav}`);
  }

  fs.mkdirSync(PLATES_DIR, { recursive: true });
  const { server, port: stagePort } = await startStageServer();
  const stageBase = `http://127.0.0.1:${stagePort}`;

  // Start the real Go Edge Gateway so Web Studio calls the real POST /api/v1/blueprints/validate!
  const gwBin = path.join(REPO_ROOT, 'dist/spatialforge-gateway');
  const gwPort = 18944;
  let gwProc = null;
  let appBase = stageBase;
  if (fs.existsSync(gwBin)) {
    gwProc = spawn(gwBin, ['--addr', `127.0.0.1:${gwPort}`, '--docs', DOCS_DIR, '--rps', '300', '--burst', '600'], {
      stdio: 'ignore',
    });
    await waitForUrl(`http://127.0.0.1:${gwPort}/healthz`, 10000);
    appBase = `http://127.0.0.1:${gwPort}`;
    console.log(`Started live Go Edge Gateway on ${appBase}`);
  }

  const debugPort = 19566;
  const profileDir = `/tmp/sf_film45_chrome_${process.pid}_${Date.now()}`;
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
    const targetsResp = await waitForUrl(`http://127.0.0.1:${debugPort}/json/list`, 15000);
    const targets = await targetsResp.json();
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    cdp = new CdpClient(pageTarget.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');

    // === PHASE 1: Capture All Real Plates (GitHub + 4 Web Steps + 4 Mobile Views + Agent Bench) ===
    console.log('[1/3] Capturing live GitHub, Web, Mobile & Agent Bench high-DPI plates...');

    // 1A. Real GitHub Repo Page (1460x1850 light theme, clean scroll plate!)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1460,
      height: 1850,
      deviceScaleFactor: 2,
      mobile: false,
    });
    await cdp.send('Emulation.setEmulatedMedia', {
      features: [{ name: 'prefers-color-scheme', value: 'light' }],
    });
    await cdp.send('Page.navigate', { url: 'https://github.com/yangling-happy/SpatialForge' });
    await sleep(4500);
    // Hide global dark GitHub top marketing bar so repo header sits flush under macOS browser chrome
    await cdp.evalAsync(`(() => {
      document.querySelectorAll('header.Header-old, .Header-old, .js-header-wrapper, .signup-prompt-bg, .AppHeader').forEach((el) => {
        el.style.display = 'none';
      });
    })()`);
    await sleep(400);
    fs.writeFileSync(path.join(PLATES_DIR, 'github_repo.png'), await cdp.capturePng());
    console.log('  captured live github_repo.png');

    // Reset color scheme to dark for dark UI plates
    await cdp.send('Emulation.setEmulatedMedia', {
      features: [{ name: 'prefers-color-scheme', value: 'dark' }],
    });

    // 1B. Live Web 4-Step Walkthrough (1480x790 @ 2x)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1480,
      height: 790,
      deviceScaleFactor: 2,
      mobile: false,
    });

    // Web Step 1: Real photo click -> 3D fly-to on Shenzhen open kitchen
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=rider&lod=high&lang=zh-CN` });
    await sleep(3400);
    await cdp.evalAsync(`(() => {
      const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
      if (cards[1]) cards[1].click();
    })()`);
    await sleep(1600);
    fs.writeFileSync(path.join(PLATES_DIR, 'web_step1_flyto.png'), await cdp.capturePng());
    console.log('  captured web_step1_flyto.png');

    // Web Step 2: Shanghai B1 Rider check-in + 219.7 KB LOW LOD
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    await cdp.evalAsync(`(() => {
      const checks = document.querySelectorAll('.wp-check-btn');
      for (let i = 0; i < Math.min(3, checks.length); i++) checks[i].click();
    })()`);
    await sleep(1000);
    fs.writeFileSync(path.join(PLATES_DIR, 'web_step2_rider.png'), await cdp.capturePng());
    console.log('  captured web_step2_rider.png');

    // Web Step 3: Offline PWA Cache + Scannable Public GitHub Pages QR Share Poster modal
    await cdp.evalAsync(`(() => {
      document.getElementById('btn-cache-store')?.click();
    })()`);
    await sleep(1400);
    await cdp.evalAsync(`(async () => {
      document.getElementById('btn-share-modal')?.click();
      const input = document.getElementById('share-deeplink-input');
      const publicLink = 'https://yangling-happy.github.io/SpatialForge/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN';
      if (input) input.value = publicLink;
      const { renderStorePosterCanvas } = await import('/src/ui/QrPoster.js');
      const canvas = document.getElementById('qr-poster-canvas');
      if (canvas) {
        renderStorePosterCanvas(canvas, {
          url: publicLink,
          storeName: '上海华盛街 B1 地下街 · 3D 实景',
          floorTag: 'B1 地铁连廊',
          pickupCode: '取餐 7号口-B108',
          hygieneLabel: 'A · 96',
          subtitle: '离线 3D 寻店',
          hint: '扫码直达 3D 门店地图 · 支持断网打开',
          isLight: false,
        });
      }
    })()`);
    await sleep(900);
    fs.writeFileSync(path.join(PLATES_DIR, 'web_step3_qr_offline.png'), await cdp.capturePng());
    console.log('  captured web_step3_qr_offline.png');

    // Web Step 4: Blueprint Studio + Real Go Gateway Validation (POST /api/v1/blueprints/validate)
    await cdp.evalAsync(`(() => {
      document.getElementById('btn-close-share')?.click();
      document.getElementById('btn-worker-modal')?.click();
    })()`);
    await sleep(700);
    await cdp.evalAsync(`(() => {
      document.querySelector('#studio-preset-buttons [data-archetype="underground_mall_b1"]')?.click();
    })()`);
    await sleep(400);
    await cdp.evalAsync(`(() => {
      document.getElementById('btn-bp-validate')?.click();
    })()`);
    await sleep(1100);
    fs.writeFileSync(path.join(PLATES_DIR, 'web_step4_studio.png'), await cdp.capturePng());
    console.log('  captured web_step4_studio.png');

    // 1C. Live Agent Bench Plates (1480x790 @ 2x)
    await cdp.send('Page.navigate', { url: `${appBase}/bench/` });
    await sleep(2400);
    await cdp.evalAsync(`document.getElementById('tab-inspector')?.click()`);
    await sleep(2500);
    await cdp.evalAsync(`(() => {
      const tf = document.getElementById('filter-task');
      tf.value = 'object_localization';
      tf.dispatchEvent(new Event('change'));
    })()`);
    await sleep(2400);
    fs.writeFileSync(path.join(PLATES_DIR, 'bench_inspector.png'), await cdp.capturePng());
    console.log('  captured bench_inspector.png');

    await cdp.evalAsync(`document.getElementById('tab-replay')?.click()`);
    await sleep(2000);
    await cdp.evalAsync(`(() => {
      const rm = document.getElementById('replay-model');
      rm.value = '1';
      rm.dispatchEvent(new Event('change'));
    })()`);
    await sleep(2200);
    for (let i = 0; i < 3; i++) {
      await cdp.evalAsync(`(() => {
        const chips = document.querySelectorAll('#replay-step-strip .step-chip');
        if (chips[${i}]) chips[${i}].click();
      })()`);
      await sleep(1000);
      fs.writeFileSync(path.join(PLATES_DIR, `bench_replay_${i}.png`), await cdp.capturePng());
    }
    console.log('  captured bench_replay_0..2.png');

    await cdp.evalAsync(`document.getElementById('tab-lod')?.click()`);
    await sleep(1800);
    fs.writeFileSync(path.join(PLATES_DIR, 'bench_lod_diff.png'), await cdp.capturePng());
    console.log('  captured bench_lod_diff.png');

    // 1D. Live Mobile 390x844 @ 2x Retina Plates (iOS & Android Viewports!)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 390,
      height: 844,
      deviceScaleFactor: 2,
      mobile: true,
    });

    // Mobile iOS Collapsed (Shanghai B1 Rider LOW)
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    fs.writeFileSync(path.join(PLATES_DIR, 'mobile_ios_collapsed.png'), await cdp.capturePng());
    console.log('  captured mobile_ios_collapsed.png');

    // Mobile iOS Expanded Sheet
    await cdp.evalAsync(`(() => {
      document.getElementById('btn-mobile-sheet-toggle')?.click();
    })()`);
    await sleep(700);
    fs.writeFileSync(path.join(PLATES_DIR, 'mobile_ios_expanded.png'), await cdp.capturePng());
    console.log('  captured mobile_ios_expanded.png');

    // Mobile Android Consumer Open Kitchen (Shenzhen Baozi)
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=consumer&lod=high&lang=zh-CN` });
    await sleep(3200);
    fs.writeFileSync(path.join(PLATES_DIR, 'mobile_android_kitchen.png'), await cdp.capturePng());
    console.log('  captured mobile_android_kitchen.png');

    // Mobile Android QR Share Modal (with real scannable GitHub Pages Deep Link!)
    await cdp.evalAsync(`(async () => {
      document.getElementById('btn-mobile-share')?.click();
      const input = document.getElementById('share-deeplink-input');
      const publicLink = 'https://yangling-happy.github.io/SpatialForge/?scene=real_sz_baozi&mode=consumer&lod=high&lang=zh-CN';
      if (input) input.value = publicLink;
      const { renderStorePosterCanvas } = await import('/src/ui/QrPoster.js');
      const canvas = document.getElementById('qr-poster-canvas');
      if (canvas) {
        renderStorePosterCanvas(canvas, {
          url: publicLink,
          storeName: '深圳城中村手工包子 · 3D 实景',
          floorTag: '城中村 1F',
          pickupCode: '取餐 蒸笼快取窗',
          hygieneLabel: 'A · 95',
          subtitle: '离线 3D 寻店',
          hint: '扫码直达 3D 门店地图 · 支持断网打开',
          isLight: false,
        });
      }
    })()`);
    await sleep(700);
    fs.writeFileSync(path.join(PLATES_DIR, 'mobile_android_qr.png'), await cdp.capturePng());
    console.log('  captured mobile_android_qr.png');

    // === PHASE 2: Render All 1,350 Frames (1920x1080 @ 30 FPS) Piped to FFmpeg ===
    console.log('[2/3] Loading 45s 1920x1080 film stage & starting FFmpeg H.264 High Profile encoder...');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await cdp.send('Page.navigate', { url: `${stageBase}/__commercial/stage_45s.html` });
    const deadline = Date.now() + 25000;
    while (Date.now() < deadline) {
      if (await cdp.evalAsync('Boolean(window.__FILM45_READY__)')) break;
      await sleep(150);
    }

    const plateMap = {};
    for (const name of [
      'github_repo',
      'web_step1_flyto',
      'web_step2_rider',
      'web_step3_qr_offline',
      'web_step4_studio',
      'mobile_ios_collapsed',
      'mobile_ios_expanded',
      'mobile_android_kitchen',
      'mobile_android_qr',
      'bench_inspector',
      'bench_replay_0',
      'bench_replay_1',
      'bench_replay_2',
      'bench_lod_diff',
    ]) {
      plateMap[name] = `${stageBase}/__plates/${name}.png`;
    }
    await cdp.evalAsync(`window.__FILM45__.preloadAssets(${JSON.stringify(plateMap)})`);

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
        '-level', '4.1',
        '-crf', '21',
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
      await cdp.evalAsync(`window.__FILM45__.renderFrame(${f}, ${FPS})`);
      const pngBuf = await cdp.capturePng();
      if (!ffmpeg.stdin.write(pngBuf)) {
        await new Promise((r) => ffmpeg.stdin.once('drain', r));
      }
      if ((f + 1) % 150 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
        console.log(`  rendered ${f + 1}/${TOTAL_FRAMES} frames (${((f + 1) / FPS).toFixed(1)}s / 45.0s) in ${elapsed}s`);
      }
    }

    console.log('[3/3] Finalizing H.264 + AAC 45s master mux...');
    ffmpeg.stdin.end();
    const exitCode = await new Promise((resolve) => ffmpeg.on('close', resolve));
    if (exitCode !== 0) {
      throw new Error(`FFmpeg failed (code ${exitCode}):\n${ffErr.slice(-1500)}`);
    }
    const stat = fs.statSync(outMp4);
    console.log(`SUCCESS: Rendered 45.00s 1080p30 launch film -> ${outMp4} (${(stat.size / 1024 / 1024).toFixed(2)} MB)`);
  } finally {
    if (cdp) cdp.close();
    chrome.kill('SIGTERM');
    if (gwProc) gwProc.kill('SIGTERM');
    server.close();
    await sleep(350);
    try { fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 3 }); } catch {}
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
