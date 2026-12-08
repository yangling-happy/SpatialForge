/**
 * Byte-budgeted LRU ArrayBuffer cache mirroring KMP `LruAssetCache`.
 */
export class LruBufferCache {
  constructor(maxBytes = 128 * 1024 * 1024) {
    this.maxBytes = maxBytes;
    this.map = new Map();
    this.usedBytes = 0;
    this.hits = 0;
    this.misses = 0;
    this.evictions = 0;
  }

  get(key) {
    if (!this.map.has(key)) {
      this.misses++;
      return null;
    }
    const buf = this.map.get(key);
    this.map.delete(key);
    this.map.set(key, buf);
    this.hits++;
    return buf;
  }

  put(key, buf) {
    if (buf.byteLength > this.maxBytes) return;
    if (this.map.has(key)) {
      this.usedBytes -= this.map.get(key).byteLength;
      this.map.delete(key);
    }
    while (this.usedBytes + buf.byteLength > this.maxBytes && this.map.size > 0) {
      const oldestKey = this.map.keys().next().value;
      this.usedBytes -= this.map.get(oldestKey).byteLength;
      this.map.delete(oldestKey);
      this.evictions++;
    }
    this.map.set(key, buf);
    this.usedBytes += buf.byteLength;
  }

  hitRatePct() {
    const total = this.hits + this.misses;
    return total === 0 ? 0 : Math.round((this.hits / total) * 100);
  }
}
