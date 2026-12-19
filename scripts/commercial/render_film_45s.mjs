#!/usr/bin/env node
/**
 * SpatialForge 45s Apple × OpenAI Launch Film Renderer (1920x1080 @ 30 FPS, 1,350 frames).
 *
 * Zero static PPT slides, zero QR codes, zero middot bullets:
 *   Phase 1A: Extracts real privacy-masked Bilibili walkthrough footage clips via FFmpeg.
 *   Phase 1B: Captures live continuous WebGL motion from the real Web app (photo fly-to &
 *             1.52m first-person rider walk), dual live mobile 3D viewports (iOS walk +
 *             Android 360-deg open-kitchen orbit), live GitHub repo, and live Agent Bench replay.
 *   Phase 2:  Composites 1,350 lossless 1080p30 frames (real footage -> 30fps Three.js 3D
 *             split-to-fullscreen transitions + live interactive UI motion) into H.264 + AAC.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const DOCS_DIR = path.join(REPO_ROOT, 'docs');
const STAGE_HTML = path.join(__dirname, 'stage_45s.html');
const TMP_DIR = '/tmp/sf_film45';
const PLATES_DIR = path.join(TMP_DIR, 'plates');
const CLIPS_DIR = path.join(TMP_DIR, 'clips');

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
const pad3 = (n) => String(n).padStart(3, '0');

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

function extractRealClip(clipName, mp4Rel, ss, dur, vf) {
  const outDir = path.join(CLIPS_DIR, clipName);
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  const src = path.join(REPO_ROOT, mp4Rel);
  const res = spawnSync(
    'ffmpeg',
    [
      '-v', 'error',
      '-ss', String(ss),
      '-t', String(dur),
      '-i', src,
      '-vf', vf,
      '-q:v', '2',
      '-start_number', '0',
      path.join(outDir, '%03d.jpg'),
    ],
    { encoding: 'utf8' },
  );
  if (res.status !== 0) {
    throw new Error(`FFmpeg clip extraction failed for ${clipName}: ${res.stderr}`);
  }
  const files = fs.readdirSync(outDir).filter((f) => f.endsWith('.jpg'));
  console.log(`  extracted ${clipName}: ${files.length} real video frames`);
  return files.length;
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
      if (cleanUrl.startsWith('/__clips/')) {
        const parts = cleanUrl.slice('/__clips/'.length).split('/');
        const fp = path.join(CLIPS_DIR, path.basename(parts[0] || ''), path.basename(parts[1] || ''));
        if (!fs.existsSync(fp)) { res.writeHead(404); res.end('Not found'); return; }
        res.writeHead(200, { 'Content-Type': MIME['.jpg'] });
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
  async captureJpg(quality = 92) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'jpeg', quality });
    return Buffer.from(data, 'base64');
  }
  async capturePng() {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png' });
    return Buffer.from(data, 'base64');
  }
  close() { try { this.ws.close(); } catch {} }
}

async function captureDragSequence(cdp, clipName, totalFrames, dragCfg, hooks = {}) {
  const outDir = path.join(CLIPS_DIR, clipName);
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  const { startX, startY, dxTotal, dyTotal, startFrame = 0, endFrame = totalFrames - 1 } = dragCfg;
  let dragging = false;
  for (let i = 0; i < totalFrames; i++) {
    if (hooks[i]) {
      if (dragging) {
        await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: startX, y: startY, button: 'left', clickCount: 1 });
        dragging = false;
      }
      await hooks[i]();
    }
    if (i >= startFrame && i <= endFrame) {
      const frac = (i - startFrame) / Math.max(1, endFrame - startFrame);
      const curX = Math.round(startX + dxTotal * frac);
      const curY = Math.round(startY + dyTotal * frac);
      if (!dragging) {
        await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: curX, y: curY, button: 'left', clickCount: 1 });
        dragging = true;
      } else {
        await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: curX, y: curY, button: 'left', buttons: 1 });
      }
    } else if (dragging) {
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: startX, y: startY, button: 'left', clickCount: 1 });
      dragging = false;
    }
    await sleep(32);
    const buf = await cdp.captureJpg(93);
    fs.writeFileSync(path.join(outDir, `${pad3(i)}.jpg`), buf);
  }
  if (dragging) {
    await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: startX, y: startY, button: 'left', clickCount: 1 });
  }
  console.log(`  captured live drag-motion ${clipName}: ${totalFrames} frames`);
  return totalFrames;
}

async function main() {
  const outMp4 = path.resolve(process.argv[2] || path.join(DOCS_DIR, 'media/spatialforge-film-45s.mp4'));
  const audioWav = path.resolve(process.argv[3] || path.join(TMP_DIR, 'soundtrack_45s.wav'));
  if (!fs.existsSync(audioWav)) {
    throw new Error(`Soundtrack WAV missing at ${audioWav}`);
  }

  fs.mkdirSync(PLATES_DIR, { recursive: true });
  fs.mkdirSync(CLIPS_DIR, { recursive: true });

  // === PHASE 1A: Extract Real Privacy-Masked Bilibili Moving Video Clips (Subtitle-Cropped Clean!) ===
  console.log('[1/4] Extracting real privacy-masked Bilibili walkthrough footage...');
  const clipCounts = {};
  // Cold open: walking down narrow snowy Beijing hutong alley (zero subtitles in upper 74%!)
  clipCounts.real_open = extractRealClip(
    'real_open',
    'docs/media/real_cases/case3-bj-hutong-coffee.mp4',
    4.6,
    2.5,
    'fps=30,crop=iw:ih*0.74:0:ih*0.08,scale=1280:720:flags=lanczos',
  );
  // Beijing Hutong snowy archway walkthrough (crop out bottom subtitle bar + top corner logo)
  clipCounts.real_bj = extractRealClip(
    'real_bj',
    'docs/media/real_cases/case3-bj-hutong-coffee.mp4',
    1.3,
    2.6,
    'fps=30,crop=iw:ih*0.72:0:ih*0.08,scale=960:-2:flags=lanczos',
  );
  // Shanghai People's Square Exit 7 walkthrough (crop out large bottom subtitle strip)
  clipCounts.real_sh = extractRealClip(
    'real_sh',
    'docs/media/real_cases/case2-sh-underground-mall.mp4',
    4.3,
    2.6,
    'fps=30,crop=iw:ih*0.66:0:ih*0.08,scale=960:-2:flags=lanczos',
  );
  // Shenzhen Urban-Village narrow alley walkthrough (crop strictly above vertical subtitle at ~78% height)
  clipCounts.real_sz = extractRealClip(
    'real_sz',
    'docs/media/real_cases/case1-sz-baozi.mp4',
    0.2,
    2.6,
    'fps=30,crop=iw:ih*0.64:0:ih*0.09,scale=540:-2:flags=lanczos',
  );

  const { server, port: stagePort } = await startStageServer();
  const stageBase = `http://127.0.0.1:${stagePort}`;

  const gwBin = path.join(REPO_ROOT, 'dist/spatialforge-gateway');
  const gwPort = 18946;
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

  const debugPort = 19568;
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

    // === PHASE 1B: Capture Live Continuous Motion (Web, Mobile, GitHub, Agent Bench) ===
    console.log('[2/4] Capturing live continuous WebGL motion from Web, Mobile, GitHub & Agent Bench...');

    // 1. Live GitHub Repo Plate (light theme, crisp header flush under chrome)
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
    await cdp.evalAsync(`(() => {
      document.querySelectorAll('header.Header-old, .Header-old, .js-header-wrapper, .signup-prompt-bg, .AppHeader').forEach((el) => {
        el.style.display = 'none';
      });
    })()`);
    await sleep(350);
    fs.writeFileSync(path.join(PLATES_DIR, 'github_repo.png'), await cdp.capturePng());
    console.log('  captured live github_repo.png');

    await cdp.send('Emulation.setEmulatedMedia', {
      features: [{ name: 'prefers-color-scheme', value: 'dark' }],
    });

    // 2. Live Web Motion Clip A: Real Photo Click -> Smooth Live 3D Camera Fly-To (56 live frames!)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1480,
      height: 784,
      deviceScaleFactor: 1.5,
      mobile: false,
    });
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=rider&lod=high&lang=zh-CN` });
    await sleep(3400);
    clipCounts.web_flyto = await captureDragSequence(
      cdp,
      'web_flyto',
      56,
      { startX: 740, startY: 390, dxTotal: 70, dyTotal: -10, startFrame: 0, endFrame: 9 },
      {
        10: async () => {
          await cdp.evalAsync(`(() => {
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[1]) cards[1].click();
          })()`);
        },
        38: async () => {
          await cdp.evalAsync(`(() => {
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[2]) cards[2].click();
          })()`);
        },
      },
    );

    // 3. Live Web Motion Clip B: Shanghai B1 Smooth 3D Route Exploration + Waypoint Check-In (60 live frames!)
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    clipCounts.web_walk = await captureDragSequence(
      cdp,
      'web_walk',
      60,
      { startX: 740, startY: 390, dxTotal: -220, dyTotal: 25, startFrame: 0, endFrame: 26 },
      {
        14: async () => {
          await cdp.evalAsync(`(() => {
            const checks = document.querySelectorAll('.wp-check-btn');
            if (checks[0]) checks[0].click();
          })()`);
        },
        28: async () => {
          await cdp.evalAsync(`(() => {
            const checks = document.querySelectorAll('.wp-check-btn');
            if (checks[1]) checks[1].click();
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[1]) cards[1].click();
          })()`);
        },
        45: async () => {
          await cdp.evalAsync(`(() => {
            const checks = document.querySelectorAll('.wp-check-btn');
            if (checks[2]) checks[2].click();
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[2]) cards[2].click();
          })()`);
        },
      },
    );

    // 4. Live Agent Bench Multi-Step 3D Replay (5 consecutive real steps advancing live!)
    await cdp.send('Page.navigate', { url: `${appBase}/bench/` });
    await sleep(2400);
    await cdp.evalAsync(`document.getElementById('tab-replay')?.click()`);
    await sleep(2000);
    await cdp.evalAsync(`(() => {
      const rm = document.getElementById('replay-model');
      rm.value = '1';
      rm.dispatchEvent(new Event('change'));
    })()`);
    await sleep(2200);
    const benchDir = path.join(CLIPS_DIR, 'bench_replay');
    fs.rmSync(benchDir, { recursive: true, force: true });
    fs.mkdirSync(benchDir, { recursive: true });
    const benchSteps = 5;
    for (let i = 0; i < benchSteps; i++) {
      await cdp.evalAsync(`(() => {
        const chips = document.querySelectorAll('#replay-step-strip .step-chip');
        if (chips[${i}]) chips[${i}].click();
      })()`);
      await sleep(850);
      fs.writeFileSync(path.join(benchDir, `${pad3(i)}.jpg`), await cdp.captureJpg(93));
    }
    clipCounts.bench_replay = benchSteps;
    console.log(`  captured live Agent Bench replay: ${benchSteps} steps`);

    // 5. Live Mobile Motion Left (iOS 390x844): Smooth Gesture 3D Orbit on Shanghai B1 + Drawer Reveal (ZERO QR, ZERO wall clip!)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 390,
      height: 844,
      deviceScaleFactor: 2,
      mobile: true,
    });
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    clipCounts.mob_ios = await captureDragSequence(
      cdp,
      'mob_ios',
      68,
      { startX: 230, startY: 420, dxTotal: -72, dyTotal: 10, startFrame: 0, endFrame: 36 },
      {
        38: async () => {
          await cdp.evalAsync(`document.getElementById('btn-mobile-sheet-toggle')?.click()`);
        },
      },
    );

    // 6. Live Mobile Motion Right (Android 390x844): Smooth Gesture 3D Orbit on Shenzhen Open Kitchen (ZERO QR!)
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=consumer&lod=high&lang=zh-CN` });
    await sleep(3200);
    clipCounts.mob_and = await captureDragSequence(
      cdp,
      'mob_and',
      68,
      { startX: 150, startY: 420, dxTotal: 110, dyTotal: -8, startFrame: 0, endFrame: 66 },
    );

    // === PHASE 2: Composite All 1,350 Frames (1920x1080 @ 30 FPS) into H.264 + AAC ===
    console.log('[3/4] Rendering 1,350 1080p30 frames & piping to FFmpeg H.264 High Profile...');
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
    await cdp.evalAsync(`window.__FILM45__.init(${JSON.stringify({ frameBase: stageBase, clipCounts })})`);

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

    console.log('[4/4] Finalizing H.264 + AAC 45s master mux & clean poster plate...');
    await cdp.evalAsync('window.__FILM45__.renderCleanPosterHero()');
    fs.writeFileSync(path.join(path.dirname(audioWav), 'poster_clean_hero.png'), await cdp.capturePng());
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
