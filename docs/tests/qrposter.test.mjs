import test from 'node:test';
import assert from 'node:assert/strict';

import { encodeQrMatrix } from '../src/ui/QrPoster.js';

function assertFinderPattern(modules, size, topRow, topCol) {
  for (let dr = 0; dr < 7; dr++) {
    for (let dc = 0; dc < 7; dc++) {
      const expected =
        dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)
          ? 1
          : 0;
      const actual = modules[(topRow + dr) * size + (topCol + dc)];
      assert.equal(
        actual,
        expected,
        `Finder mismatch at (${topRow + dr},${topCol + dc}) in ${size}x${size} matrix`,
      );
    }
  }
}

test('encodeQrMatrix produces valid ISO/IEC 18004 matrices with 3 finder patterns and timing tracks', () => {
  const shortUrl = 'https://yangling-happy.github.io/SpatialForge/';
  const qr = encodeQrMatrix(shortUrl);
  assert.equal(qr.size, qr.version * 4 + 17);
  assert.equal(qr.modules.length, qr.size * qr.size);

  // Verify all 3 7x7 finder patterns
  assertFinderPattern(qr.modules, qr.size, 0, 0);
  assertFinderPattern(qr.modules, qr.size, 0, qr.size - 7);
  assertFinderPattern(qr.modules, qr.size, qr.size - 7, 0);

  // Verify alternating timing patterns along row 6 and col 6
  for (let i = 8; i < qr.size - 8; i++) {
    const expected = i % 2 === 0 ? 1 : 0;
    assert.equal(qr.modules[6 * qr.size + i], expected);
    assert.equal(qr.modules[i * qr.size + 6], expected);
  }

  // Deterministic output
  const qr2 = encodeQrMatrix(shortUrl);
  assert.deepEqual(Array.from(qr2.modules), Array.from(qr.modules));
});

test('encodeQrMatrix scales version automatically for long deep links with query parameters', () => {
  const shortQr = encodeQrMatrix('https://sf.dev/a');
  const deepUrl =
    'https://yangling-happy.github.io/SpatialForge/?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN&step=3';
  const deepQr = encodeQrMatrix(deepUrl);

  assert.ok(deepQr.version > shortQr.version, 'Longer deep link must select higher QR version');
  assert.ok(deepQr.size >= 37);
  assertFinderPattern(deepQr.modules, deepQr.size, 0, 0);
  assertFinderPattern(deepQr.modules, deepQr.size, 0, deepQr.size - 7);
  assertFinderPattern(deepQr.modules, deepQr.size, deepQr.size - 7, 0);

  // Balanced dark/light module ratio (mask penalty optimization sanity)
  const darkCount = deepQr.modules.reduce((acc, v) => acc + v, 0);
  const ratio = darkCount / deepQr.modules.length;
  assert.ok(ratio > 0.3 && ratio < 0.7, `Unexpected dark module ratio: ${ratio.toFixed(3)}`);
});
