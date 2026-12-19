#!/usr/bin/env node
/**
 * SpatialForge 50s Apple × OpenAI Launch Film Renderer (1920x1080 @ 30 FPS, 1,500 frames).
 *
 *   - Floating left titanium smartphone PiP playing real privacy-masked Bilibili clips over
 *     full-bleed 30fps Three.js 3D architecture -> seamless push-in reveal (zero split seam).
 *   - Live Web motion (photo fly-to & Shanghai B1 route check-in/exploration), zero PPT.
 *   - Dual titanium phones (iOS + Android) BOTH continuously moving through the entire 8.0s beat
 *     (3D orbit -> drawer expand -> live real-photo fly-to -> continued gentle orbit), zero QR.
 *   - Clean GitHub open-source scroll, live 5-step Agent Bench replay, calm minimal Chinese copy.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const DOCS_DIR = path.join(REPO_ROOT, 'docs');
const STAGE_HTML = path.join(__dirname, 'stage_50s.html');
const TMP_DIR = '/tmp/sf_film50';
const PLATES_DIR = path.join(TMP_DIR, 'plates');
const CLIPS_DIR = path.join(TMP_DIR, 'clips');

const FPS = 30;
const DURATION_S = 50;
const TOTAL_FRAMES = FPS * DURATION_S; // 1500 frames exact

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
      if (cleanUrl === '/__commercial/stage_50s.html') {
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
  async captureJpg(quality = 93) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'jpeg', quality });
    return Buffer.from(data, 'base64');
  }
  async capturePng() {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png' });
    return Buffer.from(data, 'base64');
  }
  close() { try { this.ws.close(); } catch {} }
}

/**
 * Captures a continuous live WebGL sequence supporting MULTIPLE drag segments & UI clicks
 * so both desktop and mobile viewports stay visibly alive through the very last frame!
 */
async function captureChoreographedClip(cdp, clipName, totalFrames, dragSegments = [], hooks = {}) {
  const outDir = path.join(CLIPS_DIR, clipName);
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });

  let activeSeg = null;
  let lastX = 0;
  let lastY = 0;

  async function releaseDrag() {
    if (activeSeg) {
      await cdp.send('Input.dispatchMouseEvent', {
        type: 'mouseReleased',
        x: lastX,
        y: lastY,
        button: 'left',
        clickCount: 1,
      });
      activeSeg = null;
    }
  }

  for (let i = 0; i < totalFrames; i++) {
    if (hooks[i]) {
      await releaseDrag();
      await hooks[i]();
    }

    const seg = dragSegments.find((s) => i >= s.startFrame && i <= s.endFrame) || null;
    if (seg !== activeSeg) {
      await releaseDrag();
      if (seg) {
        lastX = seg.startX;
        lastY = seg.startY;
        await cdp.send('Input.dispatchMouseEvent', {
          type: 'mousePressed',
          x: lastX,
          y: lastY,
          button: 'left',
          clickCount: 1,
        });
        activeSeg = seg;
      }
    }
    if (activeSeg) {
      const frac = (i - activeSeg.startFrame) / Math.max(1, activeSeg.endFrame - activeSeg.startFrame);
      lastX = Math.round(activeSeg.startX + activeSeg.dxTotal * frac);
      lastY = Math.round(activeSeg.startY + activeSeg.dyTotal * frac);
      await cdp.send('Input.dispatchMouseEvent', {
        type: 'mouseMoved',
        x: lastX,
        y: lastY,
        button: 'left',
        buttons: 1,
      });
    }

    await sleep(34);
    const buf = await cdp.captureJpg(93);
    fs.writeFileSync(path.join(outDir, `${pad3(i)}.jpg`), buf);
  }
  await releaseDrag();
  console.log(`  captured live motion ${clipName}: ${totalFrames} frames`);
  return totalFrames;
}

async function main() {
  const outMp4 = path.resolve(process.argv[2] || path.join(DOCS_DIR, 'media/spatialforge-film-50s.mp4'));
  const audioWav = path.resolve(process.argv[3] || path.join(TMP_DIR, 'soundtrack_50s.wav'));
  if (!fs.existsSync(audioWav)) {
    throw new Error(`Soundtrack WAV missing at ${audioWav}`);
  }

  fs.mkdirSync(PLATES_DIR, { recursive: true });
  fs.mkdirSync(CLIPS_DIR, { recursive: true });

  // === PHASE 1A: Extract Subtitle-Cropped Real Privacy-Masked Bilibili Moving Video Clips ===
  console.log('[1/4] Extracting real privacy-masked Bilibili walkthrough footage...');
  const clipCounts = {};
  clipCounts.real_open = extractRealClip(
    'real_open',
    'docs/media/real_cases/case3-bj-hutong-coffee.mp4',
    4.6,
    2.6,
    'fps=30,crop=iw:ih*0.74:0:ih*0.08,scale=1280:720:flags=lanczos',
  );
  clipCounts.real_bj = extractRealClip(
    'real_bj',
    'docs/media/real_cases/case3-bj-hutong-coffee.mp4',
    1.3,
    3.0,
    'fps=30,crop=iw:ih*0.72:0:ih*0.08,scale=960:-2:flags=lanczos',
  );
  clipCounts.real_sh = extractRealClip(
    'real_sh',
    'docs/media/real_cases/case2-sh-underground-mall.mp4',
    4.2,
    3.0,
    'fps=30,crop=iw:ih*0.66:0:ih*0.08,scale=960:-2:flags=lanczos',
  );
  clipCounts.real_sz = extractRealClip(
    'real_sz',
    'docs/media/real_cases/case1-sz-baozi.mp4',
    0.2,
    3.0,
    'fps=30,crop=iw:ih*0.64:0:ih*0.09,scale=540:-2:flags=lanczos',
  );

  const { server, port: stagePort } = await startStageServer();
  const stageBase = `http://127.0.0.1:${stagePort}`;

  const gwBin = path.join(REPO_ROOT, 'dist/spatialforge-gateway');
  const gwPort = 18948;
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

  const debugPort = 19572;
  const profileDir = `/tmp/sf_film50_chrome_${process.pid}_${Date.now()}`;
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

    // === PHASE 1B: Capture Live Continuous Motion (GitHub, Web, Dual-Motion Mobile, Agent Bench) ===
    console.log('[2/4] Capturing live continuous WebGL motion from GitHub, Web, Dual Mobile & Agent Bench...');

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

    // 2. Live Web Motion Clip A: Real Photo Click -> Smooth Live 3D Fly-To (62 live frames)
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1480,
      height: 784,
      deviceScaleFactor: 1.5,
      mobile: false,
    });
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=rider&lod=high&lang=zh-CN` });
    await sleep(3400);
    clipCounts.web_flyto = await captureChoreographedClip(
      cdp,
      'web_flyto',
      62,
      [
        { startX: 740, startY: 390, dxTotal: 75, dyTotal: -8, startFrame: 0, endFrame: 10 },
        { startX: 740, startY: 390, dxTotal: -55, dyTotal: 4, startFrame: 46, endFrame: 61 },
      ],
      {
        12: async () => {
          await cdp.evalAsync(`(() => {
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[1]) cards[1].click();
          })()`);
        },
        34: async () => {
          await cdp.evalAsync(`(() => {
            const cards = document.querySelectorAll('#source-refs-grid .source-ref-btn');
            if (cards[2]) cards[2].click();
          })()`);
        },
      },
    );

    // 3. Live Web Motion Clip B: Shanghai B1 Smooth 3D Route Exploration + Check-In (64 live frames)
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    clipCounts.web_walk = await captureChoreographedClip(
      cdp,
      'web_walk',
      64,
      [
        { startX: 740, startY: 390, dxTotal: -170, dyTotal: 16, startFrame: 0, endFrame: 26 },
        { startX: 740, startY: 390, dxTotal: 90, dyTotal: -8, startFrame: 46, endFrame: 63 },
      ],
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
        42: async () => {
          await cdp.evalAsync(`(() => {
            const checks = document.querySelectorAll('.wp-check-btn');
            if (checks[2]) checks[2].click();
          })()`);
        },
      },
    );

    // 4. Live Agent Bench Multi-Step 3D Replay (5 consecutive real steps)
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

    // 5. Live Mobile Left (iOS 390x844, 88 frames): Continuous Orbit -> Drawer Open -> Ref Fly-To -> Continued Orbit!
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 390,
      height: 844,
      deviceScaleFactor: 2,
      mobile: true,
    });
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN` });
    await sleep(3200);
    clipCounts.mob_ios = await captureChoreographedClip(
      cdp,
      'mob_ios',
      88,
      [
        { startX: 235, startY: 420, dxTotal: -72, dyTotal: 10, startFrame: 0, endFrame: 38 },
        { startX: 165, startY: 280, dxTotal: 78, dyTotal: -6, startFrame: 62, endFrame: 87 },
      ],
      {
        40: async () => {
          await cdp.evalAsync(`document.getElementById('btn-mobile-sheet-toggle')?.click()`);
        },
        50: async () => {
          await cdp.evalAsync(`(() => {
            const refs = document.querySelectorAll('#mobile-refs-row button');
            if (refs[1]) refs[1].click();
          })()`);
        },
      },
    );

    // 6. Live Mobile Right (Android 390x844, 88 frames): Continuous Orbit -> Drawer Open -> Open-Kitchen Fly-To -> Continued Orbit!
    await cdp.send('Page.navigate', { url: `${appBase}/?scene=real_sz_baozi&mode=consumer&lod=high&lang=zh-CN` });
    await sleep(3200);
    clipCounts.mob_and = await captureChoreographedClip(
      cdp,
      'mob_and',
      88,
      [
        { startX: 145, startY: 420, dxTotal: 120, dyTotal: -8, startFrame: 0, endFrame: 42 },
        { startX: 225, startY: 270, dxTotal: -88, dyTotal: 6, startFrame: 64, endFrame: 87 },
      ],
      {
        44: async () => {
          await cdp.evalAsync(`document.getElementById('btn-mobile-sheet-toggle')?.click()`);
        },
        54: async () => {
          await cdp.evalAsync(`(() => {
            const refs = document.querySelectorAll('#mobile-refs-row button');
            if (refs[1]) refs[1].click();
          })()`);
        },
      },
    );

    // === PHASE 2: Render All 1,500 Frames (1920x1080 @ 30 FPS = 50.00s) into H.264 + AAC ===
    console.log('[3/4] Rendering 1,500 1080p30 frames (50.00s) & piping to FFmpeg H.264 High Profile...');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await cdp.send('Page.navigate', { url: `${stageBase}/__commercial/stage_50s.html` });
    const deadline = Date.now() + 25000;
    while (Date.now() < deadline) {
      if (await cdp.evalAsync('Boolean(window.__FILM50_READY__)')) break;
      await sleep(150);
    }
    await cdp.evalAsync(`window.__FILM50__.init(${JSON.stringify({ frameBase: stageBase, clipCounts })})`);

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
      await cdp.evalAsync(`window.__FILM50__.renderFrame(${f}, ${FPS})`);
      const pngBuf = await cdp.capturePng();
      if (!ffmpeg.stdin.write(pngBuf)) {
        await new Promise((r) => ffmpeg.stdin.once('drain', r));
      }
      if ((f + 1) % 150 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
        console.log(`  rendered ${f + 1}/${TOTAL_FRAMES} frames (${((f + 1) / FPS).toFixed(1)}s / 50.0s) in ${elapsed}s`);
      }
    }

    console.log('[4/4] Finalizing H.264 + AAC 50s master mux & clean poster plate...');
    await cdp.evalAsync('window.__FILM50__.renderCleanPosterHero()');
    fs.writeFileSync(path.join(path.dirname(audioWav), 'poster_clean_hero.png'), await cdp.capturePng());
    ffmpeg.stdin.end();
    const exitCode = await new Promise((resolve) => ffmpeg.on('close', resolve));
    if (exitCode !== 0) {
      throw new Error(`FFmpeg failed (code ${exitCode}):\n${ffErr.slice(-1500)}`);
    }
    const stat = fs.statSync(outMp4);
    console.log(`SUCCESS: Rendered 50.00s 1080p30 launch film -> ${outMp4} (${(stat.size / 1024 / 1024).toFixed(2)} MB)`);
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
