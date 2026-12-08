import * as THREE from 'three';

/**
 * Zero-latency bilingual (CN/EN) spatial focus resolver mirroring KMP `SpatialFocusEngine`.
 */
export function resolveSpatialFocus(manifest, query) {
  if (!manifest || !manifest.objects.length) return null;
  const q = query.trim().toLowerCase();
  let best = manifest.objects[0];
  let bestScore = -1;

  for (const obj of manifest.objects) {
    let score = 0;
    const hay = [obj.id, obj.name, obj.category, obj.description, ...(obj.tags || [])]
      .join(' ')
      .toLowerCase();
    if (q && hay.includes(q)) score += 4.0;
    for (const tag of obj.tags || []) {
      const t = tag.toLowerCase();
      if (t && (q.includes(t) || t.includes(q))) score += 3.5;
    }
    for (const tok of q.split(/[\s,，。、的到看]+/).filter((x) => x.length >= 2)) {
      if (hay.includes(tok)) score += 1.5;
    }
    if (score > bestScore) {
      bestScore = score;
      best = obj;
    }
  }

  const p = best.transform.position;
  const centerY = p.y + best.bbox.height * 0.52;
  const radius = Math.max(best.bbox.width, best.bbox.height, best.bbox.depth);
  const dist = Math.max(0.72, radius * 2.15);

  return {
    object: best,
    score: Math.max(0, bestScore),
    target: new THREE.Vector3(p.x, centerY, p.z),
    cameraPos: new THREE.Vector3(p.x + dist * 0.52, centerY + dist * 0.30, p.z + dist * 0.88),
  };
}
