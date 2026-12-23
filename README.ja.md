<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · [简体中文](README.zh-CN.md) · **日本語**

[![オンライン 3D デモ](https://img.shields.io/badge/オンライン%203D%20デモ-GitHub%20Pages-2563eb?style=flat-square)](https://yangling-happy.github.io/SpatialForge/)
[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-A100--80GB%20Hunyuan3D--2%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Gateway-6.6MB%20Binary-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** は、スマホの店舗動画から軽量なオフライン 3D 店舗マップを構築するエンジンです。任意の店舗動画を取り込む**セルフ 3D 構築 CLI**、地下街の圏外でも開ける**オフライン PWA・QR ポスター配布**、Google Colab Pro+（追加 API 費ゼロ）・Go ゲートウェイ・Kotlin Multiplatform・**SpatialForge Agent Bench** を備えています。

<div align="center">
  <a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">
    <img src="docs/media/spatialforge-film-50s-poster.png" alt="SpatialForge 50秒プロモーション映像を見る（1080p・音声あり）" width="96%"/>
  </a>
  <br/><sub>50秒ローンチ映像（1080p 音声あり）　<a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">ブラウザで視聴</a>　<a href="docs/media/spatialforge-film-50s.mp4">MP4 ファイル</a>　<a href="https://yangling-happy.github.io/SpatialForge/">オンライン 3D デモ</a>　<a href="https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html">MCP App 3D カード</a>　<a href="https://yangling-happy.github.io/SpatialForge/bench/">Agent Bench</a></sub>
</div>

---

## 実写動画 → 3D 建築

カット飛びや字幕を含む店舗動画を直接深度メッシュ化すると破綻します。SpatialForge はカット分割と顔ぼかしの後、**Qwen2.5-VL** で建築構造・看板・動線を抽出し、**Colab A100** 上の **Hunyuan3D-2** で 10 種の 2K UV 造形を生成、干渉ゼロ・3 段階 LOD の 360° PBR 3D 建築として出力します。

<div align="center">
  <img src="docs/media/real-video-3d-buildings.gif" alt="Colab A100 Qwen2.5-VL + Hunyuan3D-2 実写動画 3D 建築デモ" width="94%"/>
  <br/><sub>2026年12月の Bilibili 実拍動画3本の WebGL2 描画（干渉ゼロ・40–124 ms ロード・60–120 FPS）。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-architecture.png" alt="実写フレームから Colab A100 Hunyuan3D-2 2K UV・3D 建築への比較" width="96%"/>
  <br/><sub>顔ぼかし済み実写フレーム → Colab A100 <code>Hunyuan3D-2</code> 2K UV 造形 → 360° PBR 3D 建築。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/colab-a100-hunyuan3d-heroes.png" alt="Colab A100 Hunyuan3D-2 10種 2K UV 造形一覧" width="92%"/>
  <br/><sub>Colab A100 <code>Hunyuan3D-2</code> で生成した 10 種の 2K UV 造形（WebGL2 描画）。</sub>
</div>

| 3D 建築（96 `.glb`） | 元動画（2026-12） | A100 2K UV 造形 | HIGH | LOW（弱電波） | 干渉 | 評価 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **深セン城中村 手作り肉まん店** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | 竹せいろ＋電動バイク2台＋赤椅子＋看板 | 99.5K面 (2,097 KB) | 19.4K面 (398 KB, **-81.0%**) | `0` | **A · 95** |
| **上海 華盛街 B1 地下商店街** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | アニメ展示棚＋プランター2基 | 68.0K面 (998 KB) | 11.9K面 (220 KB, **-78.0%**) | `0` | **A · 96** |
| **北京 姚江胡同カフェ** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | 青石獅子2体＋雪木＋赤提灯＋エスプレッソマシン | 145.4K面 (2,306 KB) | 33.0K面 (615 KB, **-73.3%**) | `0` | **A · 97** |

---

## 実写動画の検証

5 本の実写動画で `video_ingest.py`（ブレ除去・顔ぼかし）と Colab GPU 上の `Qwen2.5-VL-7B`・`COLMAP SfM` を検証済みです（生データ：[`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json)）。

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="深セン城中村 手作り肉まん店（2026-12-07）" width="240"/>
      <br/><strong>Case 1 · 深セン肉まん店</strong>（<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">Bilibili</a>）
      <br/><sub>70 → 36 採用・<strong>顔15件マスク</strong>・Qwen2.5-VL（17.0s）：衛生 <strong>95/100</strong>・3ステップ誘導。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="上海 地下商店街（2026-12-07）" width="100%"/>
      <br/><strong>Case 2 · 上海 華盛街 B1 地下商店街</strong>（<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">Bilibili</a>）
      <br/><sub>71 → 36 採用・<strong>顔17件マスク</strong>・Qwen2.5-VL（10.4s）：<code>人民広場駅7番出口</code> 等の地下誘導を抽出。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="北京 胡同カフェ（2026-12-06）" width="100%"/>
      <br/><strong>Case 3 · 北京 姚江胡同カフェ</strong>（<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">Bilibili</a>）
      <br/><sub>70 → 36 採用・<strong>顔10件マスク</strong>・Qwen2.5-VL（17.1s）：胡同入口と案内板をランドマーク化。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="密集路地ウォークスルー" width="240"/>
      <br/><strong>Case 4 · 密集路地</strong>（<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4</a> · <code>HumynLabs/Street-videos</code>）
      <br/><sub>71 → 50 採用・<strong>顔163件マスク</strong>・COLMAP SfM（207s）：<strong>541個の3D点群</strong>（誤差0.74px）。</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="4K 商店街 COLMAP 3D 再構築" width="96%"/>
  <br/><sub><strong>Case 5 · 4K 商店街実拍：</strong>顔13件マスク・COLMAP SfM（<code>16/35</code> カメラ、誤差 <code>0.0054px</code>）・Qwen2.5-VL 看板認識（<code>SOL COFFEE</code>）。</sub>
</div>

---

## インタラクティブ 3D 店舗デモ

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge 利用フロー" width="92%"/>
  <br/><sub>リアルタイム3言語切替（日本語 / 中文 / EN）・開閉式サイドバー対応（<a href="docs/media/spatialforge-film-50s.mp4">50秒プロモーション映像</a> / <a href="docs/media/spatialforge-commercial-20s.mp4">20秒ティザー</a> / <a href="docs/media/spatialforge-demo.mp4">デモ動画</a>）。</sub>
</div>

<div align="center">
  <img src="docs/media/mobile-android-ios-demo.png" alt="SpatialForge iOS・Android モバイルビュー" width="94%"/>
  <br/><sub><strong>iOS・Android モバイル表示：</strong>Web 上部の <code>モバイル</code> で切替、または RealityKit（<code>iosApp/</code>）・Filament（<code>androidApp/</code>）を実行できます。</sub>
</div>

| 3D 店舗（検証済み `.glb` 全210個） | フロア・受取口 | 衛生評価 | HIGH | MID（4G/5G） | LOW（弱電波） | 干渉 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14 · A04` | **A · 98** | 3,211 KB | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08 · B12` | **A · 97** | 3,137 KB | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03 · C02` | **A · 99** | 3,059 KB | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## Agent-Native CLI・MCP Server・MCP App

AI エージェント向けに低トークンな構造化 CLI（`./scripts/spatialforge --json`）、7 ツール厳選の **MCP Server**（Python `stdio`＋Go Streamable HTTP `/mcp`）、対話内埋め込み 3D ビューア **MCP App**（[ライブプレビュー](https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html)）、クロスホスト Skill（[`skills/spatialforge/SKILL.md`](skills/spatialforge/SKILL.md)）を備えています。設定例は [`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md) を参照してください。

---

## クイックスタート

構成・API仕様：[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) / **MCP & CLI**：[`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md) / **Agent Skill**：[`skills/spatialforge/SKILL.md`](skills/spatialforge/SKILL.md) / **Agent Bench**：[`agent-bench/`](agent-bench/README.md)（[評価ワークベンチ](https://yangling-happy.github.io/SpatialForge/bench/)） / 設計判断（ADR）：[`docs/adr/`](docs/adr/README.md) / 共通データ契約（SSOT）：[`contracts/`](contracts/README.md) / Colab 手順：[`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md) / 前提知識：[`docs/knowledge/`](docs/knowledge/README.md) / ハイライト：[`docs/highlights/`](docs/highlights/README.md) / 著作権表示：[`COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md)

```bash
make run                                                                            # Go ゲートウェイ＋オフライン PWA 3D UI 起動（GPU不要）
make onboard VIDEO=path/to/store.mp4 NAME="B1 Cafe" ARCHETYPE=underground_mall_b1   # 任意の新規店舗動画から 3 段階 LOD 3D 店舗を自動生成
make ingest VIDEO=path/to/store.mp4 OUT=tmp/out                                     # 実写動画のブレ除去＆顔ぼかし抽出
make verify                                                                         # Python / Go / KMP / Android / iOS / Web 一括検証
```

MIT License — [`yangling-happy`](https://github.com/yangling-happy/SpatialForge)

> **第三者素材の著作権について**：実写比較フレームは公開動画（Bilibili `BV1Vkk9zaEwy`・`BV1F6kDzTE9n`・`BV1tqCMzwE81`）および `HumynLabs/Street-videos` を非営利の研究検証目的で参照し、人物顔ぼかし処理を行っています。著作権は原著作者・各プラットフォームに帰属します。削除等のご要望は [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md) を参照のうえ GitHub Issues または `yamber0302@qq.com` までご連絡ください。
