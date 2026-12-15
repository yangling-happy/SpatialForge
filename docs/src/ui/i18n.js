/**
 * SpatialForge Lightweight Multi-Locale Engine (zh-CN / en / ja + pluggable locales).
 *
 * Locale packs live independently under `./locales/{lang}.js` so adding a new
 * language or verifying key completeness in Node tests requires zero DOM coupling.
 */

import zhCN from './locales/zh-CN.js';
import en from './locales/en.js';
import ja from './locales/ja.js';

export const LOCALE_PACKS = {
  'zh-CN': zhCN,
  en,
  ja,
};

export const SUPPORTED_LANGS = Object.keys(LOCALE_PACKS);

export const MESSAGES = {
  'zh-CN': zhCN.messages,
  en: en.messages,
  ja: ja.messages,
};

export function registerLocale(langCode, pack) {
  if (!langCode || !pack?.messages) {
    throw new Error('Locale pack must specify a language code and messages object');
  }
  LOCALE_PACKS[langCode] = { messages: pack.messages, scenes: pack.scenes || {} };
  MESSAGES[langCode] = pack.messages;
  if (!SUPPORTED_LANGS.includes(langCode)) {
    SUPPORTED_LANGS.push(langCode);
  }
}

export class I18nManager {
  constructor(initialLang = null) {
    this.lang = initialLang && SUPPORTED_LANGS.includes(initialLang)
      ? initialLang
      : this._detectInitialLang();
    this.listeners = new Set();
  }

  _detectInitialLang() {
    if (typeof window !== 'undefined' && window.location) {
      const params = new URLSearchParams(window.location.search);
      const paramLang = params.get('lang');
      if (SUPPORTED_LANGS.includes(paramLang)) return paramLang;
    }

    if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') {
      const saved = localStorage.getItem('spatialforge_lang');
      if (SUPPORTED_LANGS.includes(saved)) return saved;
    }

    if (typeof navigator !== 'undefined') {
      const nav = (navigator.language || '').toLowerCase();
      if (nav.startsWith('zh')) return 'zh-CN';
      if (nav.startsWith('ja')) return 'ja';
    }
    return 'en';
  }

  onChange(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  setLang(lang) {
    const next = SUPPORTED_LANGS.includes(lang) ? lang : 'en';
    if (this.lang === next) return;
    this.lang = next;
    if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') {
      localStorage.setItem('spatialforge_lang', next);
    }
    if (typeof document !== 'undefined') {
      this.applyDom(document);
    }
    for (const fn of this.listeners) fn(next);
  }

  cycleLang() {
    const idx = SUPPORTED_LANGS.indexOf(this.lang);
    this.setLang(SUPPORTED_LANGS[(idx + 1) % SUPPORTED_LANGS.length]);
  }

  t(key, vars = {}) {
    const parts = key.split('.');
    let node = MESSAGES[this.lang] || MESSAGES.en;
    for (const p of parts) node = node?.[p];
    if (typeof node !== 'string') {
      node = MESSAGES.en;
      for (const p of parts) node = node?.[p];
    }
    if (typeof node !== 'string') return key;
    return node.replace(/\{(\w+)\}/g, (_, k) => (vars[k] !== undefined ? String(vars[k]) : `{${k}}`));
  }

  applyDom(root = typeof document !== 'undefined' ? document : null) {
    if (!root) return;
    if (root.documentElement) root.documentElement.lang = this.lang;
    if ('title' in root) root.title = this.t('meta.title');
    root.querySelectorAll('[data-i18n]').forEach((el) => {
      el.textContent = this.t(el.dataset.i18n);
    });
    root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
      el.placeholder = this.t(el.dataset.i18nPlaceholder);
    });
    root.querySelectorAll('[data-i18n-title]').forEach((el) => {
      el.title = this.t(el.dataset.i18nTitle);
    });
  }

  _scenePack(sceneId) {
    return LOCALE_PACKS[this.lang]?.scenes?.[sceneId] || null;
  }

  localizeCatalogName(entry) {
    const tr = this._scenePack(entry?.scene_id);
    return tr?.short || entry?.short_name || entry?.title || entry?.scene_id || '';
  }

  localizeStoreMeta(manifest) {
    const meta = manifest?.store_meta || {};
    const tr = this._scenePack(manifest?.scene_id);
    return {
      storeName: tr?.name || (this.lang === 'zh-CN' ? meta.store_name_zh || meta.store_name : meta.store_name || meta.store_name_zh),
      floorTag: tr?.floor || meta.floor_tag || '1F',
      pickupCode: tr?.pickup || meta.pickup_window_code || 'Pickup',
      grade: meta.hygiene_grade || 'A',
      score: meta.hygiene_score ?? 96,
      avgSec: meta.avg_pickup_sec ?? 24,
    };
  }

  localizeWaypoint(sceneId, wp) {
    if (!wp) return { label: '', instruction: '' };
    const tr = this._scenePack(sceneId)?.waypoints?.[wp.id];
    if (Array.isArray(tr)) return { label: tr[0], instruction: tr[1] };
    return { label: wp.label, instruction: wp.instruction };
  }

  localizeAuditItem(sceneId, item) {
    if (!item) return { areaName: '', summary: '' };
    const tr = this._scenePack(sceneId)?.audits?.[item.id];
    if (Array.isArray(tr)) return { areaName: tr[0], summary: tr[1] };
    return { areaName: item.area_name, summary: item.summary };
  }

  localizeKeyframe(sceneId, kf) {
    if (!kf) return { label: '', note: '' };
    const labelTr = this._scenePack(sceneId)?.keyframes?.[kf.id];
    return {
      label: labelTr || kf.label,
      note: this.lang === 'zh-CN'
        ? kf.vlm_note
        : `${labelTr || kf.label} · Colab Qwen2.5-VL + Hunyuan3D-2`,
    };
  }

  localizeObjectName(sceneId, obj) {
    if (!obj) return '';
    if (this.lang === 'zh-CN') return obj.name;
    const match = (obj.prompt || '').match(/:\s*(.+)$/);
    return obj.name_en || (match ? match[1] : obj.category || obj.id);
  }
}
