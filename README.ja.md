<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · [简体中文](README.zh-CN.md) · **日本語**

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-VGGT--1B%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Gateway-6.6MB%20Binary-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** は、スマホの店舗動画から軽量な **3D実写店舗マップ** を構築するエッジ＆クラウド協調エンジンです。地下商業施設や密集路地での **配達員ラスト100m案内** と、消費者の **オープンキッチン3D衛生確認** を、**Google Colab Pro+（追加API費ゼロ）＋ Go エッジゲートウェイ ＋ Kotlin Multiplatform** で実現します。

---

## 不連続な店舗動画 → インタラクティブ 3D ポータル（Colab GPU · Meta VGGT-1B 実測）

編集でカットが飛ぶ店舗動画では従来の COLMAP/3DGS が破綻します。**SpatialForge** は自動ショット分割（`detect_shot_boundaries`）＋顔ぼかし後、**Google Colab Pro+ GPU** 上で **Meta `facebook/VGGT-1B`** によるマルチビュー 3D メッシュ融合を実行し、3段階 LOD の `.glb` 空間ポータルを WebGL2（**120 FPS**）で配信します。

<div align="center">
  <img src="docs/media/real-video-3d-portals.gif" alt="Colab VGGT-1B 実写動画 3D ポータル再構築デモ" width="94%"/>
  <br/><sub>2026年12月の Bilibili 実拍動画3本から Google Colab GPU 上で再構築した9ステーションの 3D <code>.glb</code> 実機描画（9–15 ms ロード・120 FPS）。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-comparison.png" alt="実写フレームから Colab VGGT-1B 深度・3D ポータルへの比較" width="96%"/>
</div>

| 実拍再構築店舗（27 `.glb` ポータル） | 元動画（2026-12） | 自動分割 → 3D | Colab T4 VGGT-1B | HIGH | LOW（地下弱電波） | Qwen2.5-VL |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **深セン城中村 手作り肉まん店** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | `6 → 3駅` | `1.95–5.57s` | 265K面 (5.6 MB) | 30K面 (**-87.1%**) | **A · 95** |
| **上海 華盛街 B1 地下商店街** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | `5 → 3駅` | `1.34–1.36s` | 146K面 (3.2 MB) | 16K面 (**-86.6%**) | **A · 96** |
| **北京 姚江胡同カフェ** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | `3 → 3駅` | `1.34–1.42s` | 139K面 (3.2 MB) | 15K面 (**-86.6%**) | **A · 97** |

---

## 実写動画検証ケース（2025–2026 実拍映像 · Colab Pro+ GPU 実測）

以下 5 本の実拍動画で `video_ingest.py`（適応ブレ除去＋OpenCV顔ぼかし）および **Colab Pro+ NVIDIA L4 GPU** 上の `Qwen2.5-VL-7B-Instruct`・`COLMAP SfM` を実測検証済みです（生データ：[`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json)）。

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="深セン城中村 手作り肉まん店（2026-12-07）" width="240"/>
      <br/><strong>Case 1 · 深セン城中村オープンキッチン</strong>（<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">Bilibili 2026-12-07</a>）
      <br/><sub>70フレーム→ブレ除去21→36採用・<strong>顔15件マスク</strong>・Qwen2.5-VL（17.0s）が衛生評価 <strong>95/100</strong> と3ステップ誘導を生成。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="上海 地下商店街（2026-12-07）" width="100%"/>
      <br/><strong>Case 2 · 上海 華盛街 地下商店街</strong>（<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">Bilibili 2026-12-07</a>）
      <br/><sub>71フレーム→ブレ除去21→36採用・<strong>顔17件マスク</strong>・Qwen2.5-VL（10.4s）が <code>人民広場駅7番出口</code> 等の地下誘導を抽出。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="北京 胡同カフェ（2026-12-06）" width="100%"/>
      <br/><strong>Case 3 · 北京 姚江胡同カフェ</strong>（<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">Bilibili 2026-12-06</a>）
      <br/><sub>70フレーム→ブレ除去21→36採用・<strong>顔10件マスク</strong>・Qwen2.5-VL（17.1s）が胡同入口と赤色案内板をランドマーク化。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="密集路地ウォークスルー" width="240"/>
      <br/><strong>Case 4 · GPS劣化 密集路地</strong>（<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4</a> · <code>HumynLabs/Street-videos</code>）
      <br/><sub>71フレーム→ブレ除去21→50採用・<strong>顔163件マスク</strong>・COLMAP SfM（207s）で <strong>541個の3D点群</strong> を再構築（誤差0.74px）。</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="4K 商店街 COLMAP 3D 再構築" width="96%"/>
  <br/><sub><strong>Case 5 · 4K 商店街連続実拍：</strong>COLMAP Exhaustive SfM（<code>16/35</code> カメラ登録・再投影誤差 <code>0.0054px</code>）＋ Qwen2.5-VL 看板認識（<code>SOL COFFEE</code>）。</sub>
</div>

---

## インタラクティブ 3D 店舗マップデモ

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge 利用フロー" width="92%"/>
  <br/><sub><strong>編集済み 1280×800 H.264 デモ動画（25.7s）：</strong><a href="docs/media/spatialforge-demo.mp4"><code>docs/media/spatialforge-demo.mp4</code></a></sub>
</div>

| 3D 店舗シーン（検証済み `.glb` 全141個） | フロア・受取口 | 衛生評価 | HIGH（消費者） | MID（配達員 4G/5G） | LOW（地下弱電波） | 干渉 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14 · A04` | **A · 98** | 3,211 KB | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08 · B12` | **A · 97** | 3,137 KB | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03 · C02` | **A · 99** | 3,059 KB | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## クイックスタート＆構成

構成・API仕様は [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)、Colab 実行手順は [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md) を参照してください。

```bash
make run                                            # Go ゲートウェイ＋3D店舗UI起動（GPU不要）
make ingest VIDEO=path/to/store.mp4 OUT=tmp/out     # 実写動画のブレ除去＆顔ぼかし抽出
make verify                                         # Python / Go / KMP / Android / iOS / Web 一括検証
```

MIT License — [`yangling-happy`](https://github.com/yangling-happy/SpatialForge)
