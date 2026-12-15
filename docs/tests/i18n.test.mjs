import test from 'node:test';
import assert from 'node:assert/strict';

import { I18nManager, MESSAGES, SUPPORTED_LANGS, registerLocale } from '../src/ui/i18n.js';

function flattenKeys(obj, prefix = '') {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      Object.assign(out, flattenKeys(v, full));
    } else {
      out[full] = v;
    }
  }
  return out;
}

function extractPlaceholders(str) {
  return Array.from(String(str).matchAll(/\{(\w+)\}/g), (m) => m[1]).sort();
}

test('zh-CN, en, and ja locale packs have 100% key and placeholder parity', () => {
  assert.ok(SUPPORTED_LANGS.includes('zh-CN'));
  assert.ok(SUPPORTED_LANGS.includes('en'));
  assert.ok(SUPPORTED_LANGS.includes('ja'));

  const base = flattenKeys(MESSAGES['zh-CN']);
  const baseKeys = Object.keys(base).sort();
  assert.ok(baseKeys.length > 100, `Expected >100 i18n keys, got ${baseKeys.length}`);

  for (const lang of ['en', 'ja']) {
    const flat = flattenKeys(MESSAGES[lang]);
    const keys = Object.keys(flat).sort();
    assert.deepEqual(keys, baseKeys, `Locale '${lang}' keys diverged from zh-CN`);
    for (const k of baseKeys) {
      assert.equal(typeof flat[k], 'string', `Locale '${lang}' key '${k}' must be string`);
      assert.ok(flat[k].trim().length > 0, `Locale '${lang}' key '${k}' must be non-empty`);
      assert.deepEqual(
        extractPlaceholders(flat[k]),
        extractPlaceholders(base[k]),
        `Placeholder mismatch on '${k}' between zh-CN and ${lang}`,
      );
    }
  }
});

test('I18nManager interpolates variables, switches languages, and supports dynamic locale registration', () => {
  const mgr = new I18nManager('zh-CN');
  assert.equal(mgr.t('panel.stepBadge', { step: 2, total: 5 }), '第 2/5 步');

  const events = [];
  const unsub = mgr.onChange((lang) => events.push(lang));
  mgr.setLang('en');
  assert.equal(mgr.t('panel.stepBadge', { step: 2, total: 5 }), 'STEP 2/5');
  assert.deepEqual(events, ['en']);
  unsub();

  // Fallback to English or key name
  assert.equal(mgr.t('nonexistent.deep.key'), 'nonexistent.deep.key');

  // Pluggable 4th locale registration
  registerLocale('ko-test', {
    messages: { meta: { title: 'SpatialForge KO' }, nav: { realGroup: '실사 3D' } },
  });
  mgr.setLang('ko-test');
  assert.equal(mgr.t('nav.realGroup'), '실사 3D');
  assert.equal(mgr.t('panel.lodHigh'), 'High'); // falls back cleanly to English
});
