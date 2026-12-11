/**
 * Pure-JS Offline ISO/IEC 18004 QR Code Encoder (Byte Mode, Versions 1–12, ECC Level M)
 * + Apple/Google Minimalist Store Poster Canvas Renderer.
 *
 * Zero external CDN dependencies — works 100% offline in underground B1/B2 basements.
 */

const GF_EXP = new Uint8Array(512);
const GF_LOG = new Uint8Array(256);
(() => {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
})();

function gfMul(a, b) {
  if (a === 0 || b === 0) return 0;
  return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

function rsGeneratorPoly(degree) {
  let poly = [1];
  for (let i = 0; i < degree; i++) {
    const next = new Array(poly.length + 1).fill(0);
    const root = GF_EXP[i];
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], root);
    }
    poly = next;
  }
  return poly;
}

function rsRemainder(data, ecCount) {
  const gen = rsGeneratorPoly(ecCount);
  const res = new Uint8Array(ecCount);
  for (let i = 0; i < data.length; i++) {
    const factor = data[i] ^ res[0];
    res.copyWithin(0, 1);
    res[ecCount - 1] = 0;
    if (factor !== 0) {
      for (let j = 0; j < ecCount; j++) {
        res[j] ^= gfMul(gen[j + 1], factor);
      }
    }
  }
  return res;
}

// ISO/IEC 18004 Table 9 for ECC Level M (Versions 1..12)
// [version, ecPerBlock, g1Blocks, g1Data, g2Blocks, g2Data, alignCoords]
const QR_M_SPECS = [
  [1, 10, 1, 16, 0, 0, []],
  [2, 16, 1, 28, 0, 0, [6, 18]],
  [3, 26, 1, 44, 0, 0, [6, 22]],
  [4, 18, 2, 32, 0, 0, [6, 26]],
  [5, 24, 2, 43, 0, 0, [6, 30]],
  [6, 16, 4, 27, 0, 0, [6, 34]],
  [7, 18, 4, 31, 0, 0, [6, 22, 38]],
  [8, 22, 2, 38, 2, 39, [6, 24, 42]],
  [9, 22, 3, 36, 2, 37, [6, 26, 46]],
  [10, 26, 4, 43, 1, 44, [6, 28, 50]],
  [11, 30, 1, 50, 4, 51, [6, 30, 54]],
  [12, 22, 6, 36, 2, 37, [6, 32, 58]],
];

function computeFormatBits(maskPattern) {
  // ECC Level M = 00 in 2-bit format indicator
  const data = (0b00 << 3) | (maskPattern & 0b111);
  let rem = data << 10;
  for (let i = 14; i >= 10; i--) {
    if ((rem >> i) & 1) rem ^= 0x537 << (i - 10);
  }
  return ((data << 10) | rem) ^ 0x5412;
}

function computeVersionBits(version) {
  let rem = version << 12;
  for (let i = 17; i >= 12; i--) {
    if ((rem >> i) & 1) rem ^= 0x1f25 << (i - 12);
  }
  return (version << 12) | rem;
}

function buildCodewords(utf8Bytes, spec) {
  const [version, ecPerBlock, g1Blocks, g1Data, g2Blocks, g2Data] = spec;
  const totalDataBytes = g1Blocks * g1Data + g2Blocks * g2Data;
  const charCountBits = version <= 9 ? 8 : 16;

  const bits = [];
  const pushBits = (val, len) => {
    for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
  };

  pushBits(0b0100, 4); // Byte mode
  pushBits(utf8Bytes.length, charCountBits);
  for (const b of utf8Bytes) pushBits(b, 8);

  const maxBits = totalDataBytes * 8;
  const term = Math.min(4, maxBits - bits.length);
  pushBits(0, term);
  while (bits.length % 8 !== 0) bits.push(0);

  const padBytes = [0xec, 0x11];
  let padIdx = 0;
  while (bits.length < maxBits) {
    pushBits(padBytes[padIdx & 1], 8);
    padIdx++;
  }

  const dataBytes = new Uint8Array(totalDataBytes);
  for (let i = 0; i < totalDataBytes; i++) {
    let v = 0;
    for (let b = 0; b < 8; b++) v = (v << 1) | bits[i * 8 + b];
    dataBytes[i] = v;
  }

  const dataBlocks = [];
  const ecBlocks = [];
  let offset = 0;
  for (let i = 0; i < g1Blocks; i++) {
    const blk = dataBytes.slice(offset, offset + g1Data);
    offset += g1Data;
    dataBlocks.push(blk);
    ecBlocks.push(rsRemainder(blk, ecPerBlock));
  }
  for (let i = 0; i < g2Blocks; i++) {
    const blk = dataBytes.slice(offset, offset + g2Data);
    offset += g2Data;
    dataBlocks.push(blk);
    ecBlocks.push(rsRemainder(blk, ecPerBlock));
  }

  const interleaved = [];
  const maxDataLen = Math.max(g1Data, g2Data);
  for (let i = 0; i < maxDataLen; i++) {
    for (const blk of dataBlocks) {
      if (i < blk.length) interleaved.push(blk[i]);
    }
  }
  for (let i = 0; i < ecPerBlock; i++) {
    for (const blk of ecBlocks) interleaved.push(blk[i]);
  }
  return Uint8Array.from(interleaved);
}

function maskCond(mask, r, c) {
  switch (mask) {
    case 0: return (r + c) % 2 === 0;
    case 1: return r % 2 === 0;
    case 2: return c % 3 === 0;
    case 3: return (r + c) % 3 === 0;
    case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    case 5: return ((r * c) % 2) + ((r * c) % 3) === 0;
    case 6: return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
    case 7: return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
    default: return false;
  }
}

function computePenalty(mat, n) {
  let score = 0;
  // Rule 1: runs of 5+ same color
  for (let r = 0; r < n; r++) {
    let run = 1;
    for (let c = 1; c < n; c++) {
      if (mat[r * n + c] === mat[r * n + c - 1]) {
        run++;
        if (run === 5) score += 3;
        else if (run > 5) score += 1;
      } else run = 1;
    }
  }
  for (let c = 0; c < n; c++) {
    let run = 1;
    for (let r = 1; r < n; r++) {
      if (mat[r * n + c] === mat[(r - 1) * n + c]) {
        run++;
        if (run === 5) score += 3;
        else if (run > 5) score += 1;
      } else run = 1;
    }
  }
  // Rule 2: 2x2 same-color blocks
  for (let r = 0; r < n - 1; r++) {
    for (let c = 0; c < n - 1; c++) {
      const v = mat[r * n + c];
      if (v === mat[r * n + c + 1] && v === mat[(r + 1) * n + c] && v === mat[(r + 1) * n + c + 1]) {
        score += 3;
      }
    }
  }
  // Rule 4: dark ratio balance
  let dark = 0;
  for (let i = 0; i < n * n; i++) if (mat[i]) dark++;
  const pct = (dark * 100) / (n * n);
  score += Math.floor(Math.abs(pct - 50) / 5) * 10;
  return score;
}

export function encodeQrMatrix(text) {
  const bytes = new TextEncoder().encode(String(text || ''));
  let spec = null;
  for (const cand of QR_M_SPECS) {
    const [ver, , g1B, g1D, g2B, g2D] = cand;
    const cap = g1B * g1D + g2B * g2D;
    const headerBytes = ver <= 9 ? 2 : 3;
    if (bytes.length + headerBytes <= cap) {
      spec = cand;
      break;
    }
  }
  if (!spec) {
    // Fallback to max supported capacity by trimming trailing query if URL is extraordinarily long
    spec = QR_M_SPECS[QR_M_SPECS.length - 1];
  }

  const [version, , , , , , alignCoords] = spec;
  const n = version * 4 + 17;
  const isFunc = new Uint8Array(n * n);
  const base = new Uint8Array(n * n);

  const setFunc = (r, c, dark) => {
    if (r < 0 || c < 0 || r >= n || c >= n) return;
    isFunc[r * n + c] = 1;
    base[r * n + c] = dark ? 1 : 0;
  };

  // Finder patterns + separators
  const drawFinder = (tr, tc) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const r = tr + dr;
        const c = tc + dc;
        if (r < 0 || c < 0 || r >= n || c >= n) continue;
        const inBorder = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
        const isDark =
          inBorder &&
          (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
        setFunc(r, c, isDark);
      }
    }
  };
  drawFinder(0, 0);
  drawFinder(0, n - 7);
  drawFinder(n - 7, 0);

  // Timing patterns
  for (let i = 8; i < n - 8; i++) {
    setFunc(6, i, i % 2 === 0);
    setFunc(i, 6, i % 2 === 0);
  }

  // Alignment patterns
  for (const ar of alignCoords) {
    for (const ac of alignCoords) {
      if ((ar === 6 && ac === 6) || (ar === 6 && ac === n - 7) || (ar === n - 7 && ac === 6)) continue;
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          const dist = Math.max(Math.abs(dr), Math.abs(dc));
          setFunc(ar + dr, ac + dc, dist !== 1);
        }
      }
    }
  }

  // Reserve format info areas & dark module
  for (let i = 0; i <= 8; i++) {
    if (i !== 6) {
      setFunc(8, i, false);
      setFunc(i, 8, false);
    }
  }
  for (let i = n - 8; i < n; i++) {
    setFunc(8, i, false);
    setFunc(i, 8, false);
  }
  setFunc(n - 8, 8, true);

  // Version info for versions >= 7
  if (version >= 7) {
    const vBits = computeVersionBits(version);
    for (let i = 0; i < 18; i++) {
      const bit = ((vBits >> i) & 1) === 1;
      const r = Math.floor(i / 3);
      const c = n - 11 + (i % 3);
      setFunc(r, c, bit);
      setFunc(c, r, bit);
    }
  }

  // Place data + ECC codewords in standard zigzag order
  const codewords = buildCodewords(bytes.slice(0, 280), spec);
  let bitIndex = 0;
  const totalBits = codewords.length * 8;
  let upward = true;
  for (let right = n - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < n; step++) {
      const r = upward ? n - 1 - step : step;
      for (let j = 0; j < 2; j++) {
        const c = right - j;
        if (isFunc[r * n + c]) continue;
        let bit = 0;
        if (bitIndex < totalBits) {
          bit = (codewords[bitIndex >> 3] >> (7 - (bitIndex & 7))) & 1;
          bitIndex++;
        }
        base[r * n + c] = bit;
      }
    }
    upward = !upward;
  }

  // Try all 8 standard masks and pick lowest penalty
  let bestMat = null;
  let bestScore = Infinity;

  for (let mask = 0; mask < 8; mask++) {
    const mat = base.slice();
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        if (!isFunc[r * n + c] && maskCond(mask, r, c)) {
          mat[r * n + c] ^= 1;
        }
      }
    }
    // Write 15-bit format info around finders
    const fmt = computeFormatBits(mask);
    for (let i = 0; i < 6; i++) mat[i * n + 8] = (fmt >> i) & 1;
    mat[7 * n + 8] = (fmt >> 6) & 1;
    mat[8 * n + 8] = (fmt >> 7) & 1;
    mat[8 * n + 7] = (fmt >> 8) & 1;
    for (let i = 9; i < 15; i++) mat[8 * n + (14 - i)] = (fmt >> i) & 1;

    for (let i = 0; i < 8; i++) mat[8 * n + (n - 1 - i)] = (fmt >> i) & 1;
    for (let i = 8; i < 15; i++) mat[(n - 15 + i) * n + 8] = (fmt >> i) & 1;
    mat[(n - 8) * n + 8] = 1;

    const score = computePenalty(mat, n);
    if (score < bestScore) {
      bestScore = score;
      bestMat = mat;
    }
  }

  return { size: n, modules: bestMat, version };
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export function renderStorePosterCanvas(
  canvas,
  { url, storeName, floorTag, pickupCode, hygieneLabel, subtitle, hint, isLight = false },
) {
  if (!canvas) return null;
  const W = 640;
  const H = 800;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');

  // Outer card background
  ctx.fillStyle = isLight ? '#f5f5f7' : '#09090b';
  ctx.fillRect(0, 0, W, H);

  drawRoundedRect(ctx, 28, 28, W - 56, H - 56, 28);
  ctx.fillStyle = isLight ? '#ffffff' : '#141418';
  ctx.fill();
  ctx.strokeStyle = isLight ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.12)';
  ctx.lineWidth = 2;
  ctx.stroke();

  // Header brand + badge
  ctx.fillStyle = isLight ? '#52525b' : '#a1a1aa';
  ctx.font = '600 18px -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif';
  ctx.fillText('SPATIALFORGE · 3D STORE MAP', 62, 82);

  if (hygieneLabel) {
    drawRoundedRect(ctx, W - 186, 56, 124, 34, 17);
    ctx.fillStyle = isLight ? 'rgba(22,163,74,0.12)' : 'rgba(34,197,94,0.16)';
    ctx.fill();
    ctx.fillStyle = isLight ? '#15803d' : '#4ade80';
    ctx.font = '600 16px -apple-system, BlinkMacSystemFont, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(hygieneLabel, W - 124, 79);
    ctx.textAlign = 'left';
  }

  // Store name
  ctx.fillStyle = isLight ? '#09090b' : '#fafafa';
  ctx.font = '700 32px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  const cleanTitle = (storeName || 'SpatialForge Store').slice(0, 22);
  ctx.fillText(cleanTitle, 62, 134);

  // Floor & Pickup metadata pills
  ctx.fillStyle = isLight ? '#52525b' : '#a1a1aa';
  ctx.font = '500 19px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  ctx.fillText(`${floorTag || '1F'}  ·  ${pickupCode || 'A01'}  ·  ${subtitle || 'Offline 3D'}`, 62, 172);

  // Pure white high-contrast QR stage (guarantees instant smartphone scan)
  const qrBoxSize = 420;
  const qrBoxX = (W - qrBoxSize) / 2;
  const qrBoxY = 206;
  drawRoundedRect(ctx, qrBoxX, qrBoxY, qrBoxSize, qrBoxSize, 22);
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  ctx.strokeStyle = isLight ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.14)';
  ctx.lineWidth = 1.5;
  ctx.stroke();

  const qr = encodeQrMatrix(url);
  const quietModules = 4;
  const totalMods = qr.size + quietModules * 2;
  const modPx = Math.floor((qrBoxSize - 24) / totalMods);
  const drawSize = modPx * totalMods;
  const startX = Math.round(qrBoxX + (qrBoxSize - drawSize) / 2);
  const startY = Math.round(qrBoxY + (qrBoxSize - drawSize) / 2);

  ctx.fillStyle = '#09090b';
  for (let r = 0; r < qr.size; r++) {
    for (let c = 0; c < qr.size; c++) {
      if (qr.modules[r * qr.size + c]) {
        ctx.fillRect(
          startX + (c + quietModules) * modPx,
          startY + (r + quietModules) * modPx,
          modPx,
          modPx,
        );
      }
    }
  }

  // Footer instructions & short URL
  ctx.textAlign = 'center';
  ctx.fillStyle = isLight ? '#09090b' : '#fafafa';
  ctx.font = '600 20px -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  ctx.fillText(hint || 'Scan to open offline 3D store map', W / 2, 676);

  ctx.fillStyle = isLight ? '#71717a' : '#a1a1aa';
  ctx.font = '400 14px ui-monospace, SFMono-Regular, Menlo, monospace';
  const urlShort = url.length > 62 ? `${url.slice(0, 59)}...` : url;
  ctx.fillText(urlShort, W / 2, 712);
  ctx.textAlign = 'left';

  return qr;
}
