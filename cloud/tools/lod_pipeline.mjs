import { createHash } from 'node:crypto';
import { mkdir, readFile, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { getBounds, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import {
  dedup,
  draco,
  prune,
  simplify,
  textureCompress,
  weld,
} from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import { MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';

/**
 * SpatialForge AAA PBR 3-Tier LOD Baker (glTF-Transform + Meshoptimizer + Draco + WebP).
 *
 * Preserves 100% of AAA PBR textures (Albedo, Normal, MetallicRoughness, AO, Emissive, Sheen)
 * while generating normalized metric HIGH / MID / LOW .glb pyramids with exact telemetry.
 *
 * Usage:
 *   node lod_pipeline.mjs <input.glb> <output_dir> <object_id> <url_prefix> <target_w> <target_h> <target_d> [yaw_deg]
 */

function countGeometry(doc) {
  let triangles = 0;
  let vertices = 0;
  for (const mesh of doc.getRoot().listMeshes()) {
    for (const prim of mesh.listPrimitives()) {
      const pos = prim.getAttribute('POSITION');
      if (pos) vertices += pos.getCount();
      const idx = prim.getIndices();
      if (idx) {
        triangles += Math.floor(idx.getCount() / 3);
      } else if (pos) {
        triangles += Math.floor(pos.getCount() / 3);
      }
    }
  }
  return { triangles, vertices };
}

function normalizeRootToMetricBBox(doc, targetW, targetH, targetD, yawDeg = 0) {
  const scene = doc.getRoot().getDefaultScene() || doc.getRoot().listScenes()[0];
  if (!scene) return;

  const b = getBounds(scene);
  const sizeX = Math.max(b.max[0] - b.min[0], 1e-4);
  const sizeY = Math.max(b.max[1] - b.min[1], 1e-4);
  const sizeZ = Math.max(b.max[2] - b.min[2], 1e-4);

  const scale = Math.min(targetW / sizeX, targetH / sizeY, targetD / sizeZ);
  const cx = 0.5 * (b.min[0] + b.max[0]);
  const minY = b.min[1];
  const cz = 0.5 * (b.min[2] + b.max[2]);

  // Wrap existing scene roots in a clean pivot node so bottom-center sits at (0, 0, 0)
  const existingChildren = [...scene.listChildren()];
  const offsetNode = doc.createNode('sf_offset').setTranslation([-cx, -minY, -cz]);
  for (const child of existingChildren) {
    scene.removeChild(child);
    offsetNode.addChild(child);
  }

  const rad = (yawDeg * Math.PI) / 180.0;
  const pivotNode = doc
    .createNode('sf_normalized_root')
    .setScale([scale, scale, scale])
    .setRotation([0, Math.sin(rad / 2), 0, Math.cos(rad / 2)])
    .addChild(offsetNode);

  scene.addChild(pivotNode);
}

async function bakeTier(io, inputBuf, tierSpec, targetDims, outFile) {
  const doc = await io.readBinary(new Uint8Array(inputBuf));
  normalizeRootToMetricBBox(
    doc,
    targetDims.w,
    targetDims.h,
    targetDims.d,
    targetDims.yawDeg,
  );

  await doc.transform(dedup(), prune());

  if (tierSpec.simplifyRatio < 1.0) {
    await doc.transform(
      weld({ tolerance: 0.0005 }),
      simplify({
        simplifier: MeshoptSimplifier,
        ratio: tierSpec.simplifyRatio,
        error: tierSpec.simplifyError,
      }),
    );
  }

  // Compress textures to WebP with tier-appropriate resolution
  await doc.transform(
    textureCompress({
      encoder: sharp,
      targetFormat: 'webp',
      resize: [tierSpec.maxTex, tierSpec.maxTex],
      quality: tierSpec.webpQuality,
    }),
  );

  // Apply Draco geometry compression on MID & LOW tiers (and HIGH if configured)
  if (tierSpec.useDraco) {
    await doc.transform(draco({ method: 'edgebreaker' }));
  }

  const outBinary = await io.writeBinary(doc);
  await writeFile(outFile, outBinary);
  const stats = await stat(outFile);
  const sha256 = createHash('sha256').update(outBinary).digest('hex');
  const { triangles, vertices } = countGeometry(doc);

  return {
    tier: tierSpec.tier,
    triangles,
    vertices,
    size_bytes: stats.size,
    sha256,
    draco_compressed: tierSpec.useDraco,
  };
}

async function main() {
  const [, , inputPath, outputDir, objectId, urlPrefix, tw, th, td, yawStr] = process.argv;
  if (!inputPath || !outputDir || !objectId) {
    console.error('Usage: node lod_pipeline.mjs <input.glb> <output_dir> <object_id> <url_prefix> <w> <h> <d> [yaw]');
    process.exit(1);
  }

  await MeshoptSimplifier.ready;
  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      'draco3d.decoder': await draco3d.createDecoderModule(),
      'draco3d.encoder': await draco3d.createEncoderModule(),
    });

  await mkdir(outputDir, { recursive: true });
  const inputBuf = await readFile(inputPath);
  const targetDims = {
    w: parseFloat(tw || '0.5'),
    h: parseFloat(th || '0.5'),
    d: parseFloat(td || '0.5'),
    yawDeg: parseFloat(yawStr || '0'),
  };

  const specs = [
    { tier: 'high', simplifyRatio: 1.0, simplifyError: 0.0, maxTex: 1024, webpQuality: 86, useDraco: true },
    { tier: 'mid', simplifyRatio: 0.42, simplifyError: 0.008, maxTex: 512, webpQuality: 76, useDraco: true },
    { tier: 'low', simplifyRatio: 0.16, simplifyError: 0.025, maxTex: 256, webpQuality: 65, useDraco: true },
  ];

  const result = {};
  for (const spec of specs) {
    const filename = `${objectId}_${spec.tier}.glb`;
    const outFile = path.join(outputDir, filename);
    const info = await bakeTier(io, inputBuf, spec, targetDims, outFile);
    result[spec.tier] = {
      ...info,
      url: `${urlPrefix.replace(/\/$/, '')}/${filename}`,
    };
  }

  console.log(JSON.stringify(result));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
