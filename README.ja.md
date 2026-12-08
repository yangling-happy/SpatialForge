<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · [简体中文](README.zh-CN.md) · **日本語**

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ A100](https://img.shields.io/badge/Colab%20Pro%2B-A100%20追加API費用ゼロ-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Edge%20Gateway-SSE%20%2B%20Fallback-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/Kotlin%20Multiplatform-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

<h3>45秒のスマホ店舗動画から実写3D店舗マップを構築：<br/>配達員向け「ラスト100m屋内ナビ」＆消費者向け「オープンキッチン3D衛生確認」</h3>

</div>

---

## プロダクト利用フロー（ユーザー視点デモ）

> **エンドツーエンド体験**：① 店舗・配達員がスマホで45秒の動線動画を撮影しプライバシー保護処理してアップロード → ② 配達員は **Rider モード**（地下 B1/B2 弱電波でも `MID/LOW` LOD で通信量を **71%〜88.9% 削減**）で **3D床面ルート** を目線高さ 1.55m で確認し専用受取棚へ直行 → ③ 消費者は **Consumer モード**（`HIGH` LOD）で **3Dオープンキッチン衛生監査ピン**（Aランク・98点）を自在に確認 → ④ Apple / Vercel 調のダーク・ライト極簡 UI を Web / Android / iOS で共通提供。

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge プロダクト利用フロー" width="94%"/>
  <br/>
  <sub>
    <strong>編集済み 1280×800 H.264 デモ動画（25.7秒・30 FPS）：</strong>
    <a href="docs/media/spatialforge-demo.mp4">再生 / ダウンロード <code>docs/media/spatialforge-demo.mp4</code></a>
  </sub>
</div>

---

## 解決する現場の課題（エッジ＆クラウド協調）

| 現場の課題 | 従来の2D地図・静止画の限界 | SpatialForge のエッジ＆クラウド解決策 |
| :--- | :--- | :--- |
| **地下商業施設（B1/B2）でのラスト100m迷子** | 2D平面図ではエスカレーター出口や配達員専用受取口が直感的に分からず、ランチピークの弱電波環境で1件あたり3〜5分ロスが発生。 | **エッジ側最適化**：KMP `RouteWalkthroughEngine` が `LOW/MID` LOD（最小 **355 KB・88.9%軽量化**）を選択し、1.55m 一人称視点で専用受取棚 `A04` / `B12` / `C02` まで3D誘導。 |
| **デリバリー注文時の厨房衛生への不安** | 宣材写真は最新性が保証できず、ライブカメラは低画質・高帯域で空間全体が把握しにくい。 | **クラウドVLM＋3D監査**：Colab Pro+ A100 上で `Qwen2.5-VL` が顔ぼかし済みキーフレームを自動評価し、`304ステンレス調理台` や `4°C冷蔵管理` の監査ピンを3D空間に配置。 |
| **3D構築コストと常時GPUサーバー費** | 商用3D APIや常時稼働GPUサーバーは月額コストが高く、ピーク外の遊休負荷が大きい。 | **Colab A100＋Goエッジゲートウェイ**：1店舗あたり約 **5.5 コンピューティングユニット（追加API費用ゼロ）** で事前ベイクし、ピーク時は6.6 MBの単体 **Goゲートウェイ** で高速配信＆自動フォールバック。 |

---

## 実機 3D 店舗ギャラリー（実ブラウザ検証済み・エラー 0 件）

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/store-02-rider-route.png" alt="B1 スペシャルティコーヒー 3D床面ルート"/>
      <br/><sub><strong>B1 Specialty Coffee Bar（Rider モード・MID LOD・98 FPS）</strong><br/>B1エスカレーターから受取棚 A04 までの3D床面ルートと番号付き空間ピン（通信量 -71.5%）。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-03-rider-walkthrough.png" alt="配達員一人称ウォークスルー"/>
      <br/><sub><strong>1.55m 一人称ウォークスルー（STEP 4/5・残り 5.5m）</strong><br/>Catmull-Rom 補間による自然な歩行視点と上部ステップ案内バナー。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/store-04-consumer-kitchen.png" alt="オープンキッチン 3D 衛生監査"/>
      <br/><sub><strong>Consumer オープンキッチン3D監査（HIGH LOD・120 FPS）</strong><br/>認証済み監査ピン（Aランク・98/100）をクリックし、304ステンレス調理台を近接確認。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-06-bakery-light.png" alt="クラフトベーカリー ライトテーマ"/>
      <br/><sub><strong>Artisan Craft Bakery（Light Gallery テーマ・113 FPS）</strong><br/>32-bit HDRI＋AgX トーンマッピングと Apple/Vercel 調のミニマル UI、AABB干渉ゼロ。</sub>
    </td>
  </tr>
</table>

---

## Google Colab Pro+ A100 パイプライン＆実測ベンチマーク

[`colab/`](colab/) の4本のノートブックで動画抽出・3DGS再構築・`Qwen2.5-VL` 衛生監査・Spatial-LLM 微調整（QLoRA + DPO + GGUF）・Go ゲートウェイ連携まで一気通貫で実行できます（詳細は [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md)）。

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="3階層 LOD ピラミッド実測ベンチマーク" width="90%"/>
</div>

| 実写3D店舗マップ | フロア・受取口 | 衛生ランク | HIGH（消費者監査） | MID（配達員 4G/5G） | LOW（B1/B2 弱電波） | 衝突解決 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14` · `A04` | **A · 98** | 3,210.6 KB (119K tris) | 915.9 KB (**-71.5%**) | 357.8 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08` · `B12` | **A · 97** | 3,136.9 KB (133K tris) | 973.6 KB (**-69.0%**) | 379.6 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03` · `C02` | **A · 99** | 3,058.8 KB (126K tris) | 886.7 KB (**-71.0%**) | 355.0 KB (**-88.4%**) | `3 → 0` |

---

## ワンコマンド起動（ローカル GPU 不要）

```bash
# Go エッジゲートウェイ単体バイナリで3D店舗UI＆APIを即座に起動
./dist/spatialforge-gateway --addr :8080 --docs ./docs --rps 120 --burst 240
# ブラウザで http://127.0.0.1:8080 を開く
```

GitHub Pages 公開用ワークフロー（[`.github/workflows/pages.yml`](.github/workflows/pages.yml)）は事前検証済みです。リポジトリを Private から Public へ切り替えた後、Actions から手動実行するだけで静的公開できます。

---

## ライセンス

MIT License — [LICENSE](LICENSE) を参照。開発：[`yangling-happy`](https://github.com/yangling-happy/SpatialForge)。
