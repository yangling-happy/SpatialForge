#!/usr/bin/env node
/**
 * Zero-dependency Headless Chrome CDP driver for SpatialForge Agent Bench.
 *
 * Serves `docs/` locally, drives local Chrome against `docs/bench/capture.html`,
 * renders real Three.js WebGL2 frames across planned camera poses and LOD tiers,
 * extracts real Three.js raycast occlusion & 2D bounding boxes, and writes `raw_captures.json`.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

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
};

function parseArgs(argv) {
  const out = {};
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      const v = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : 'true';
      out[k] = v;
    }
  }
  return out;
}

function findChromeBinary(explicitPath) {
  if (explicitPath && fs.existsSync(explicitPath)) return explicitPath;
  const candidates = [
    process.env.CHROME_BIN,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error('Could not find Chrome/Chromium binary. Pass --chrome /path/to/chrome.');
}

function startStaticServer(docsDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      let rel = decodeURIComponent(cleanUrl).replace(/^\/+/, '');
      if (!rel || rel.endsWith('/')) rel += 'index.html';
      const fullPath = path.resolve(docsDir, rel);
      if (!fullPath.startsWith(path.resolve(docsDir))) {
        res.writeHead(403);
        res.end('Forbidden');
        return;
      }
      if (!fs.existsSync(fullPath) || fs.statSync(fullPath).isDirectory()) {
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
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function waitForJson(url, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(url);
      if (r.ok) return await r.json();
    } catch {
      // retry until Chrome CDP binds
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.ready = new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve);
      this.ws.addEventListener('error', reject);
    });
    this.ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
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

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

async function main() {
  const args = parseArgs(process.argv);
  const docsDir = path.resolve(args['docs-dir'] || '../docs');
  const planPath = path.resolve(args.plan || '/tmp/camera_plan.json');
  const outDir = path.resolve(args['out-dir'] || '/tmp/sf_threejs_capture');
  const chromeBin = findChromeBinary(args.chrome);

  const plan = JSON.parse(fs.readFileSync(planPath, 'utf-8'));
  const rawPngDir = path.join(outDir, 'raw_pngs');
  fs.mkdirSync(rawPngDir, { recursive: true });

  const { server, port } = await startStaticServer(docsDir);
  const debugPort = 19222 + Math.floor(Math.random() * 500);
  const tmpProfile = `/tmp/sf_bench_chrome_${process.pid}_${Date.now()}`;
  fs.mkdirSync(tmpProfile, { recursive: true });

  const chromeArgs = [
    '--headless=new',
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=${tmpProfile}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-background-timer-throttling',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    '--window-size=800,600',
    'about:blank',
  ];

  const chromeProc = spawn(chromeBin, chromeArgs, { stdio: ['ignore', 'pipe', 'pipe'] });
  let cdp = null;

  try {
    const targets = await waitForJson(`http://127.0.0.1:${debugPort}/json/list`, 20000);
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    if (!pageTarget?.webSocketDebuggerUrl) {
      throw new Error('No debuggable Chrome page target found');
    }

    cdp = new CdpClient(pageTarget.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');

    const harnessUrl = `http://127.0.0.1:${port}/bench/capture.html`;
    await cdp.send('Page.navigate', { url: harnessUrl });

    // Wait for capture harness JS module & Three.js RendererCore initialization
    const readyDeadline = Date.now() + 30000;
    let isReady = false;
    while (Date.now() < readyDeadline) {
      isReady = await cdp.evalAsync('Boolean(window.__BENCH_CAPTURE_READY__)');
      if (isReady) break;
      await new Promise((r) => setTimeout(r, 250));
    }
    if (!isReady) throw new Error('Timed out waiting for capture.html Three.js harness');

    // Group views by (scene_id, lod_tier) to load each GLB set once
    const groups = new Map();
    for (const pose of plan.views) {
      const key = `${pose.scene_id}::${pose.lod_tier}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(pose);
    }

    const capturedViews = [];
    let count = 0;

    for (const [key, poses] of groups.entries()) {
      const [sceneId, lodTier] = key.split('::');
      const loadRes = await cdp.evalAsync(
        `window.__BENCH_CAPTURE__.loadScene(${JSON.stringify(sceneId)}, ${JSON.stringify(lodTier)})`
      );
      console.log(`Loaded ${sceneId} [${lodTier}] (${loadRes.triangles} tris, ${Math.round(loadRes.payload_bytes / 1024)} KB)`);

      for (const pose of poses) {
        const res = await cdp.evalAsync(
          `window.__BENCH_CAPTURE__.renderAndMeasure(${JSON.stringify(pose)})`
        );
        const base64 = res.png_data_url.replace(/^data:image\/png;base64,/, '');
        const relPng = `raw_pngs/${pose.view_id}.png`;
        fs.writeFileSync(path.join(outDir, relPng), Buffer.from(base64, 'base64'));
        capturedViews.push({
          view_id: res.view_id,
          scene_id: res.scene_id,
          lod_tier: res.lod_tier,
          raw_png_file: relPng,
          triangles: res.triangles,
          payload_bytes: res.payload_bytes,
          objects: res.objects,
        });
        count++;
        if (count % 15 === 0 || count === plan.views.length) {
          console.log(`Captured ${count}/${plan.views.length} real WebGL2 views...`);
        }
      }
    }

    const outJson = path.join(outDir, 'raw_captures.json');
    fs.writeFileSync(
      outJson,
      JSON.stringify(
        {
          captured_at: new Date().toISOString(),
          capture_backend: 'threejs_webgl2_raycast',
          total_views: capturedViews.length,
          views: capturedViews,
        },
        null,
        2
      ),
      'utf-8'
    );
    console.log(`Saved ${capturedViews.length} real Three.js captures -> ${outJson}`);
  } finally {
    if (cdp) cdp.close();
    chromeProc.kill('SIGTERM');
    server.close();
    await new Promise((r) => setTimeout(r, 350));
    try {
      fs.rmSync(tmpProfile, { recursive: true, force: true, maxRetries: 3 });
    } catch {
      // Chrome profile cleanup best-effort
    }
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
