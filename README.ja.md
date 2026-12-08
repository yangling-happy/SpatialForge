<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Hero Banner" width="100%" />

<p>
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <b>日本語</b>
</p>

[![CI](https://img.shields.io/github/actions/workflow/status/yangling-happy/SpatialForge/ci.yml?branch=main&style=flat-square&color=18181b&labelColor=09090b&label=CI)](https://github.com/yangling-happy/SpatialForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b)](LICENSE)
[![Go Gateway](https://img.shields.io/badge/Go%20Edge%20Gateway-1.24%2B-18181b?style=flat-square&labelColor=09090b&logo=go&logoColor=white)](gateway-go/)
[![KMP](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JS%20%7C%20JVM-18181b?style=flat-square&labelColor=09090b&logo=kotlin&logoColor=white)](shared/)

</div>

---

## 概要

**SpatialForge** は、**Google Colab Pro+ A100**・**Go エッジゲートウェイ**・**Kotlin Multiplatform (KMP)** を統合したエンド・ツー・クラウド 3D 空間生成および適応型 LOD レンダリングエンジンです。

- **3A 級フォトリアル PBR 表現**：実写 32-bit Poly Haven HDRI ライトプローブ、`AgXToneMapping`、ウォールナット木目・ブラッシュドガンメタル・黒大理石のプロシージャル PBR 強化、および 10〜11 個の多層 PBR アセットによる建築空間シーン。
- **最大 -89.8% の適応型 3 段階 LOD**：`glTF-Transform`（Meshoptimizer + Draco + Sharp WebP）により PC（HIGH）・モバイル AR（MID）・モバイル回線（LOW）へ最適配信。
- **Go エッジゲートウェイ（`gateway-go/`）**：Colab GPU ワーカー登録・ヘルスチェック・サーキットブレーカー・ゼロバッファ SSE プロキシ・トークンバケットレート制限・オフラインフォールバック配信を単一バイナリで実装。
- **KMP 共有コア（`shared/`）**：`Math3D`、`BvhSpatialIndex`、`Frustum` カリング、`OctreeIndex`、`SceneDiffEngine`、純 Kotlin `Sha256` LRU キャッシュを Android（Filament）・iOS（RealityKit/ARKit）・PC（Tauri v2）・Web（Three.js）で共有。

## 🎬 デモ動画

https://github.com/yangling-happy/SpatialForge/raw/main/docs/media/spatialforge-demo.mp4

<div align="center">
  <img src="docs/media/demo-walkthrough.gif" alt="SpatialForge デモプレビュー" width="90%" />
</div>

## 🚀 クイックスタート

```bash
git clone https://github.com/yangling-happy/SpatialForge.git
cd SpatialForge

# Go エッジゲートウェイ + 3D ショーケースを起動
cd gateway-go && go run ./cmd/spatialforge-gateway --addr :8080 --docs ../docs
# http://localhost:8080 をブラウザで開く
```

詳細なベンチマーク、Colab A100 ノートブック一覧、品質ゲートについては [English README](README.md) または [简体中文 README](README.zh-CN.md) をご覧ください。
