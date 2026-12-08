<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · [简体中文](README.zh-CN.md) · **日本語**

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-A100--80GB%20Hunyuan3D--2%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Gateway-6.6MB%20Binary-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** は、スマホの店舗動画から軽量な **3D実写店舗マップ** を構築するエッジ＆クラウド協調エンジンです。地下商業施設や密集路地での **配達員ラスト100m案内** と、消費者の **オープンキッチン3D衛生確認** を、**Google Colab Pro+（追加API費ゼロ）＋ Go エッジゲートウェイ ＋ Kotlin Multiplatform** で実現します。

---

## 実写店舗動画 → クリーンな 3D 建築デジタルツイン（Colab A100-80GB · Qwen2.5-VL + Hunyuan3D-2）

字幕やカット飛びが多い実写店舗動画から単純に深度メッシュを作ると破綻・欠損が発生します。**SpatialForge** は **Colab GPU `Qwen2.5-VL`** で建築構造・看板・動線・衛生評価を抽出し、**Colab `NVIDIA A100-SXM4-80GB`** 上の **Tencent `Hunyuan3D-2`（`320³`）** で石獅子・竹せいろ・電動バイク・雪木などの主要造形を生成、破綻ゼロ・360°回転可能な 3A PBR 建築モデルとして WebGL2（**120 FPS**）で描画します。

<div align="center">
  <img src="docs/media/real-video-3d-buildings.gif" alt="Colab A100 Qwen2.5-VL + Hunyuan3D-2 実写動画 3D 建築抽象デモ" width="94%"/>
  <br/><sub>2026年12月の Bilibili 実拍動画3本から構築した3つの360° 3A PBR 3D 建築モデル（干渉ゼロ・20–23 ms ロード・120 FPS）。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-architecture.png" alt="実写フレームから Colab A100 建築抽象・3D モデルへの比較" width="96%"/>
</div>

| 実拍抽象 3D 建築（90 `.glb`） | 元動画（2026-12） | Colab A100 造形（`Hunyuan3D-2`） | HIGH | LOW（弱電波） | 干渉 | Qwen2.5-VL |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **深セン城中村 手作り肉まん店** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | 竹せいろ＋電動バイク2台 | 74.7K面 (574 KB) | 12.6K面 (**-74.7%**) | `0` | **A · 95** |
| **上海 華盛街 B1 地下商店街** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | 7番出口屋根＋14段エスカレーター | 1.5K面 (239 KB) | 0.9K面 (**-65.3%**) | `0` | **A · 96** |
| **北京 姚江胡同カフェ** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | 青石獅子2体＋中庭の雪木 | 74.5K面 (584 KB) | 12.7K面 (**-74.6%**) | `0` | **A · 97** |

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

| 3D 店舗シーン（検証済み `.glb` 全204個） | フロア・受取口 | 衛生評価 | HIGH（消費者） | MID（配達員 4G/5G） | LOW（地下弱電波） | 干渉 |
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
