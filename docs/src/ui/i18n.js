/**
 * SpatialForge Trilingual i18n Engine (zh-CN / en / ja)
 *
 * Eliminates hardcoded copy from HTML/JS and keeps chrome concise in Apple / Google style.
 */

export const SUPPORTED_LANGS = ['zh-CN', 'en', 'ja'];

export const MESSAGES = {
  'zh-CN': {
    meta: { title: 'SpatialForge — 3D 门店空间地图' },
    brand: { subtitle: '实景转 3D 门店地图' },
    nav: {
      realGroup: '实拍建筑',
      syntheticGroup: '商业门店',
      statusLocal: '本地离线',
      pinsClean: '纯净',
      pinsShow: '标注',
      pinsTitle: '切换纯净建筑视野与空间标注',
      mobile: '移动端',
      mobileTitle: '切换 iOS / Android 移动视图',
      capture: '建店',
      captureTitle: '自助建店蓝图与 Colab A100',
      share: '扫码',
      shareTitle: '单店直达链接与离线二维码海报',
      themeLight: '浅色',
      themeDark: '深色',
      themeTitle: '切换深浅色主题',
      cinema: '沉浸',
      cinemaTitle: '隐藏界面 (H)',
      restoreHud: '显示界面 (H)',
      langButton: '中 / EN',
      langTitle: '切换语言 (中文 / English / 日本語)',
      github: 'GitHub',
    },
    panel: {
      collapseLeft: '收起',
      collapseRight: '收起',
      reopenLeft: '导航面板',
      reopenRight: '性能与画质',
      riderTab: '骑手',
      consumerTab: '明厨',
      walkStart: '开始导航 · ~{sec}s',
      walkStop: '停止导航',
      waypointsHeader: '最后 100 米动线',
      auditHeader: '明厨核验',
      auditVerified: '{count} 项通过',
      refsHeader: '实拍原帧对照',
      inspectorHeader: '空间检查器',
      inspectorDefault: '点击 3D 锚点、实拍帧或建筑构件查看详情。',
      exportGlb: '导出 .glb',
      lodHeader: '自适应 LOD',
      lodTierLabel: '带宽与几何档位',
      lodHigh: '高清',
      lodMid: '均衡',
      lodLow: '省流',
      policyHigh: '全精度 PBR 详情与透视明厨。',
      policyMid: '4G/5G 均衡省流 · Meshopt + Draco。',
      policyLow: '地下弱网极速加载 · 超轻量几何。',
      policyPortalHigh: 'Colab VGGT-1B 多视角融合高精度模型。',
      policyPortalMid: 'Colab VGGT-1B 移动端均衡模型。',
      policyPortalLow: 'Colab VGGT-1B 弱网轻量模型。',
      mTriangles: '三角面',
      mPayload: '体积',
      mSavings: '省流',
      mLoadTime: '加载',
      mCacheHit: '缓存命中',
      mCollisions: '物理穿模',
      lightingLabel: '光影预设',
      lightMall: '商场',
      lightBistro: '餐吧',
      lightBakery: '烘焙',
      lightNight: '夜景',
      viewportLabel: '视角控制',
      camOverview: '全景',
      camOrbit: '环绕',
      camMesh: '线框',
      stepBadge: '第 {step}/{total} 步',
      arrived: '已到达',
      distanceRemaining: '距取餐 {dist}m',
      distanceFromEntry: '距入口：',
      verifiedAt: '核验时间：',
      pickupTag: '取餐 {code}',
      gradeScore: '{grade} · {score}',
      portalStations: '{shots} 镜头 → {portals} 站',
      recenter: '回到地标',
      voiceOff: '语音关',
      voiceOn: '语音开',
      progressDone: '已打卡 {done}/{total} · 剩余 ~{sec}s',
      progressComplete: '全部 {total} 步已打卡 · 抵达取餐口',
      markArrived: '标记已到达',
    },
    pwa: {
      header: '地下室离线包',
      netOnline: '在线',
      netOffline: '离线中',
      notCached: '未缓存 · 缓存后断网可秒开 LOW/MID 档',
      cached: '已离线缓存 · {kb} KB（{files} 文件）',
      caching: '正在缓存 {done}/{total}...',
      cacheBtn: '缓存本门店',
      cachedBtn: '更新缓存',
      clearBtn: '清理',
      cachedToast: '已离线缓存 {name}（{kb} KB），断网可用',
      clearedToast: '已清理该门店离线缓存',
      offlineBanner: '当前处于离线模式 · 正在使用本地缓存',
    },
    share: {
      title: '单店直达与离线二维码',
      subtitle: '离线 3D 寻店',
      posterHint: '扫码直达 3D 门店地图 · 支持断网打开',
      linkLabel: '单店直达 Deep Link（含模式与清晰度）',
      copyBtn: '复制链接',
      copiedToast: '已复制单店直达链接',
      downloadBtn: '下载二维码海报',
      downloadedToast: '已导出门店二维码海报 PNG',
    },
    studio: {
      tabStudio: '自助建店蓝图',
      tabWorker: 'Colab GPU 节点',
      presetVillage: '城中村临街',
      presetMallB1: '地下 B1 街',
      presetHutong: '胡同院落',
      presetKitchen: '商场明厨',
      nameLabel: '门店名称',
      signageLabel: '门头招牌文字',
      floorLabel: '楼层 / 区域',
      pickupLabel: '骑手取餐口',
      colorLabel: '门头主色',
      videoLabel: '本地探店视频（可选，仅读文件名）',
      videoNone: '选择视频生成命令',
      waypointsLabel: '寻路动线节点（每行「地标：说明」，至少 3 行）',
      validateBtn: '校验蓝图',
      exportBtn: '导出 JSON',
      copyCmdBtn: '复制建店命令',
      cmdLabel: '一键本地建店命令（含抽帧脱敏与三档 LOD）',
      validOk: '校验通过（{src}）· 0 穿模 · 预计 LOW 档 {low} KB（省流 {sav}%）',
      validWarn: '校验通过 · 发现 {col} 处重叠将由求解器自动排开 · LOW 档 {low} KB',
      validErr: '蓝图校验未通过：{errs}',
      copiedCmd: '已复制 make onboard 命令',
      exportedJson: '已导出 blueprint.json',
    },
    command: {
      placeholder: '搜索门店锚点（如：取餐口、后厨、咖啡机）或输入指令生成...',
      locate: '定位',
      build: '生成 3D',
    },
    mobile: {
      desktopBtn: '桌面',
      iosBtn: 'iOS',
      androidBtn: 'Android',
      detailsOpen: '展开详情',
      detailsClose: '收起',
      arLabel: '实景 AR',
      moreBtn: '更多',
    },
    modal: {
      title: '手机采集 · Colab A100 管线',
      close: '关闭',
      summary: '录制 45 秒走店视频，自动剔除模糊与脱敏人脸，在 Colab A100 重构 3D 建筑并烘焙三档 LOD。',
      step1Title: '1. 视频抽帧与人脸脱敏',
      step1Desc: 'video_ingest.py · 拉普拉斯清晰度筛选',
      step2Title: '2. Colab A100 建筑重构',
      step2Desc: 'Qwen2.5-VL 语义抽象 + Hunyuan3D-2 2K UV',
      step3Title: '3. Go 网关三档 LOD 分发',
      step3Desc: '地下弱网低成本省流 · 消费者高清明厨巡检',
      urlLabel: 'Colab A100 或 Go 边缘网关地址',
      urlPlaceholder: 'https://example-tunnel.trycloudflare.com',
      useLocal: '使用离线门店',
      connect: '连接节点',
      connected: '已连接 · {device} 就绪',
      unreachable: '节点未连通（{msg}），已切换离线门店。',
    },
    toast: {
      pinsOn: '已开启空间标注',
      pinsOff: '已切换纯净建筑视野',
      riderMode: '骑手模式 · 均衡 LOD 已启用',
      consumerMode: '明厨模式 · 高清详情已启用',
      arrived: '已抵达 {label}',
      located: '已定位 · {name}',
      auditLocated: '明厨核验 · {name} ({score}/100)',
      workerOffline: '离线模式 — 请连接 Colab GPU 或使用定位',
      streamError: '生成中断：{msg}',
      reconstructed: '已在 Colab GPU 重构：{title}',
    },
  },
  en: {
    meta: { title: 'SpatialForge — 3D Store Maps' },
    brand: { subtitle: 'Video to 3D Store Map' },
    nav: {
      realGroup: 'Real 3D',
      syntheticGroup: 'Stores',
      statusLocal: 'Offline',
      pinsClean: 'Clean',
      pinsShow: 'Pins',
      pinsTitle: 'Toggle Clean Architecture / Spatial Pins',
      mobile: 'Mobile',
      mobileTitle: 'Preview iOS & Android Views',
      capture: 'Build',
      captureTitle: 'Self-Serve Store Studio & Colab A100',
      share: 'QR',
      shareTitle: 'Deep Link & Offline QR Poster',
      themeLight: 'Light',
      themeDark: 'Dark',
      themeTitle: 'Toggle Light / Dark Theme',
      cinema: 'Cinema',
      cinemaTitle: 'Hide HUD (H)',
      restoreHud: 'Show UI (H)',
      langButton: 'EN / 中文',
      langTitle: 'Switch Language (EN / 中文 / 日本語)',
      github: 'GitHub',
    },
    panel: {
      collapseLeft: 'Hide',
      collapseRight: 'Hide',
      reopenLeft: 'Explorer',
      reopenRight: 'Telemetry',
      riderTab: 'Rider',
      consumerTab: 'Kitchen',
      walkStart: 'Start Route · ~{sec}s',
      walkStop: 'Stop Route',
      waypointsHeader: 'Last-100m Route',
      auditHeader: 'Kitchen Audit',
      auditVerified: '{count} verified',
      refsHeader: 'Source Frames',
      inspectorHeader: 'Inspector',
      inspectorDefault: 'Select a 3D pin, source frame, or landmark.',
      exportGlb: 'Export .glb',
      lodHeader: 'Adaptive LOD',
      lodTierLabel: 'Quality & Bandwidth',
      lodHigh: 'High',
      lodMid: 'Mid',
      lodLow: 'Low',
      policyHigh: 'Full PBR inspection detail.',
      policyMid: 'Balanced 4G/5G · Meshopt + Draco.',
      policyLow: 'Fast weak-signal cellular streaming.',
      policyPortalHigh: 'Colab VGGT-1B multi-view textured mesh.',
      policyPortalMid: 'Balanced VGGT-1B 96px fusion.',
      policyPortalLow: 'Lightweight cellular VGGT-1B mesh.',
      mTriangles: 'Triangles',
      mPayload: 'Payload',
      mSavings: 'Saved',
      mLoadTime: 'Load',
      mCacheHit: 'Cache',
      mCollisions: 'Collisions',
      lightingLabel: 'Lighting',
      lightMall: 'Mall',
      lightBistro: 'Bistro',
      lightBakery: 'Studio',
      lightNight: 'Night',
      viewportLabel: 'Camera',
      camOverview: 'Reset',
      camOrbit: 'Orbit',
      camMesh: 'Wire',
      stepBadge: 'STEP {step}/{total}',
      arrived: 'Arrived',
      distanceRemaining: '{dist}m left',
      distanceFromEntry: 'From entry: ',
      verifiedAt: 'Verified: ',
      pickupTag: 'Pickup {code}',
      gradeScore: '{grade} · {score}',
      portalStations: '{shots} shots → {portals} 3D',
      recenter: 'Recenter',
      voiceOff: 'Voice Off',
      voiceOn: 'Voice On',
      progressDone: '{done}/{total} checked · ~{sec}s left',
      progressComplete: 'All {total} steps checked · At pickup',
      markArrived: 'Mark step arrived',
    },
    pwa: {
      header: 'Offline Store Pack',
      netOnline: 'Online',
      netOffline: 'Offline',
      notCached: 'Not cached · Save LOW/MID for zero-signal B1/B2',
      cached: 'Cached offline · {kb} KB ({files} files)',
      caching: 'Caching {done}/{total}...',
      cacheBtn: 'Cache Store',
      cachedBtn: 'Refresh Pack',
      clearBtn: 'Clear',
      cachedToast: 'Cached {name} ({kb} KB) for offline use',
      clearedToast: 'Cleared offline pack for this store',
      offlineBanner: 'Offline Mode · Rendering from local PWA cache',
    },
    share: {
      title: 'Share & Offline QR Poster',
      subtitle: 'Offline 3D Map',
      posterHint: 'Scan for 3D store route & open-kitchen map',
      linkLabel: 'Direct Deep Link (scene, mode & LOD)',
      copyBtn: 'Copy Link',
      copiedToast: 'Deep link copied to clipboard',
      downloadBtn: 'Download Poster PNG',
      downloadedToast: 'Exported store QR poster PNG',
    },
    studio: {
      tabStudio: 'Store Studio',
      tabWorker: 'Colab Worker',
      presetVillage: 'Street Alley',
      presetMallB1: 'B1 Arcade',
      presetHutong: 'Courtyard',
      presetKitchen: 'Mall Kitchen',
      nameLabel: 'Store Name',
      signageLabel: 'Signage Fascia',
      floorLabel: 'Floor / Zone',
      pickupLabel: 'Pickup Window',
      colorLabel: 'Brand Color',
      videoLabel: 'Local Video (optional, filename only)',
      videoNone: 'Pick local video',
      waypointsLabel: 'Route Waypoints ("Label: Instruction", min 3 lines)',
      validateBtn: 'Validate',
      exportBtn: 'Export JSON',
      copyCmdBtn: 'Copy CLI',
      cmdLabel: 'One-line CLI onboarding (ingest + 3-tier LOD)',
      validOk: 'Valid ({src}) · 0 collisions · Est. LOW {low} KB (-{sav}%)',
      validWarn: 'Valid · {col} overlap(s) auto-resolved · Est. LOW {low} KB',
      validErr: 'Validation failed: {errs}',
      copiedCmd: 'Copied make onboard command',
      exportedJson: 'Exported blueprint.json',
    },
    command: {
      placeholder: 'Search store pins (pickup, kitchen, espresso) or build 3D...',
      locate: 'Locate',
      build: 'Build 3D',
    },
    mobile: {
      desktopBtn: 'Desktop',
      iosBtn: 'iOS',
      androidBtn: 'Android',
      detailsOpen: 'Route & Audit',
      detailsClose: 'Collapse',
      arLabel: 'AR View',
      moreBtn: 'More',
    },
    modal: {
      title: 'Capture · Colab A100 Pipeline',
      close: 'Close',
      summary: 'Capture a 45s walkthrough clip, filter blur, mask faces, and bake 3-tier PBR 3D twins on Colab A100.',
      step1Title: '01 · Video Ingest & Privacy Blur',
      step1Desc: 'video_ingest.py · Laplacian clarity filter',
      step2Title: '02 · Colab A100 Reconstruction',
      step2Desc: 'Qwen2.5-VL layout + Hunyuan3D-2 2K UV props',
      step3Title: '03 · 3-Tier Go Edge Streaming',
      step3Desc: 'Low-bandwidth B1 routing & full-detail audit',
      urlLabel: 'Colab A100 Worker or Gateway URL',
      urlPlaceholder: 'https://example-tunnel.trycloudflare.com',
      useLocal: 'Use Offline Stores',
      connect: 'Connect',
      connected: 'Connected · {device} ready',
      unreachable: 'Unreachable ({msg}). Using baked offline stores.',
    },
    toast: {
      pinsOn: 'Spatial pins enabled',
      pinsOff: 'Clean architecture view',
      riderMode: 'Rider Mode · Balanced LOD',
      consumerMode: 'Kitchen Audit · High LOD',
      arrived: 'Arrived at {label}',
      located: 'Located · {name}',
      auditLocated: 'Audit · {name} ({score}/100)',
      workerOffline: 'Offline — connect Colab GPU or search local pins',
      streamError: 'Stream interrupted: {msg}',
      reconstructed: 'Reconstructed {title} on Colab GPU',
    },
  },
  ja: {
    meta: { title: 'SpatialForge — 3D 店舗マップ' },
    brand: { subtitle: '動画 → 3D 店舗マップ' },
    nav: {
      realGroup: '実写建築',
      syntheticGroup: '商業店舗',
      statusLocal: 'オフライン',
      pinsClean: '純粋表示',
      pinsShow: 'ピン表示',
      pinsTitle: '純粋建築ビュー / ピン切替',
      mobile: 'モバイル',
      mobileTitle: 'iOS / Android 表示プレビュー',
      capture: '作成',
      captureTitle: 'セルフ店舗作成・Colab A100',
      share: 'QR',
      shareTitle: '直通リンク・オフライン QR ポスター',
      themeLight: 'ライト',
      themeDark: 'ダーク',
      themeTitle: 'ライト / ダーク切替',
      cinema: '没入',
      cinemaTitle: 'UI を隠す (H)',
      restoreHud: 'UI を表示 (H)',
      langButton: '日本語',
      langTitle: '言語切替 (日本語 / 中文 / EN)',
      github: 'GitHub',
    },
    panel: {
      collapseLeft: '隠す',
      collapseRight: '隠す',
      reopenLeft: 'ナビ',
      reopenRight: '性能',
      riderTab: '配達',
      consumerTab: '衛生',
      walkStart: 'ルート開始 · ~{sec}s',
      walkStop: '停止',
      waypointsHeader: 'ラスト 100m 案内',
      auditHeader: '衛生チェック',
      auditVerified: '{count} 件確認済',
      refsHeader: '元フレーム比較',
      inspectorHeader: 'インスペクター',
      inspectorDefault: '3D ピン・元フレーム・建築部材を選択。',
      exportGlb: '.glb 書出',
      lodHeader: '適応型 LOD',
      lodTierLabel: '帯域と描画品質',
      lodHigh: '高精細',
      lodMid: '標準',
      lodLow: '軽量',
      policyHigh: 'フル PBR ディテール表示。',
      policyMid: '4G/5G 最適化 · Meshopt + Draco。',
      policyLow: '地下・弱電波向け超軽量メッシュ。',
      policyPortalHigh: 'Colab VGGT-1B 高精細モデル。',
      policyPortalMid: 'Colab VGGT-1B 標準モデル。',
      policyPortalLow: 'Colab VGGT-1B 軽量モデル。',
      mTriangles: 'ポリゴン',
      mPayload: '容量',
      mSavings: '削減率',
      mLoadTime: '読込',
      mCacheHit: 'キャッシュ',
      mCollisions: '干渉',
      lightingLabel: '照明',
      lightMall: 'モール',
      lightBistro: 'ビストロ',
      lightBakery: 'スタジオ',
      lightNight: 'ナイト',
      viewportLabel: 'カメラ',
      camOverview: '全景',
      camOrbit: '周回',
      camMesh: '線画',
      stepBadge: 'STEP {step}/{total}',
      arrived: '到着',
      distanceRemaining: '残り {dist}m',
      distanceFromEntry: '入口から：',
      verifiedAt: '検証日時：',
      pickupTag: '受取 {code}',
      gradeScore: '{grade} · {score}',
      portalStations: '{shots} カット → {portals} 地点',
      recenter: '現在地へ',
      voiceOff: '音声オフ',
      voiceOn: '音声オン',
      progressDone: '完了 {done}/{total} · 残り ~{sec}s',
      progressComplete: '全 {total} 地点に到着 · 受取口',
      markArrived: '到着チェック',
    },
    pwa: {
      header: 'オフライン保存',
      netOnline: 'オンライン',
      netOffline: 'オフライン',
      notCached: '未保存 · 地下の圏外向けに LOW/MID を保存',
      cached: 'オフライン保存済 · {kb} KB ({files} 件)',
      caching: '保存中 {done}/{total}...',
      cacheBtn: 'この店舗を保存',
      cachedBtn: '再保存',
      clearBtn: '削除',
      cachedToast: '{name} ({kb} KB) をオフライン保存しました',
      clearedToast: 'オフラインキャッシュを削除しました',
      offlineBanner: 'オフラインモード · ローカルキャッシュで表示中',
    },
    share: {
      title: '共有リンク・オフライン QR',
      subtitle: 'オフライン 3D',
      posterHint: 'スキャンして 3D 店舗マップを開く',
      linkLabel: 'ダイレクトリンク（店舗・モード・LOD 指定）',
      copyBtn: 'リンクをコピー',
      copiedToast: '直通リンクをコピーしました',
      downloadBtn: 'ポスター PNG 保存',
      downloadedToast: 'QR ポスター PNG を保存しました',
    },
    studio: {
      tabStudio: 'セルフ店舗作成',
      tabWorker: 'Colab GPU 接続',
      presetVillage: '路地裏店舗',
      presetMallB1: '地下街 B1',
      presetHutong: '胡同・中庭',
      presetKitchen: 'モール厨房',
      nameLabel: '店舗名',
      signageLabel: '看板テキスト',
      floorLabel: 'フロア・区画',
      pickupLabel: '受取窓口',
      colorLabel: 'メインカラー',
      videoLabel: 'ローカル動画（任意・ファイル名のみ取得）',
      videoNone: '動画を選択',
      waypointsLabel: '案内ポイント（1行ごと「地点：案内」、3行以上）',
      validateBtn: 'ブループリント検証',
      exportBtn: 'JSON 書出',
      copyCmdBtn: 'コマンド複製',
      cmdLabel: 'ワンライン生成コマンド（顔ぼかし＋3段階 LOD）',
      validOk: '検証 OK ({src}) · 干渉 0 · 推定 LOW {low} KB (-{sav}%)',
      validWarn: '検証 OK · {col} 件の重なりを自動解消 · LOW {low} KB',
      validErr: '検証エラー：{errs}',
      copiedCmd: 'make onboard コマンドをコピーしました',
      exportedJson: 'blueprint.json を書き出しました',
    },
    command: {
      placeholder: '受取口・キッチン・エスプレッソ等を検索...',
      locate: '検索',
      build: '3D 生成',
    },
    mobile: {
      desktopBtn: 'PC',
      iosBtn: 'iOS',
      androidBtn: 'Android',
      detailsOpen: 'ルート詳細',
      detailsClose: '閉じる',
      arLabel: 'AR 表示',
      moreBtn: '設定',
    },
    modal: {
      title: 'スマホ撮影 · Colab A100',
      close: '閉じる',
      summary: '45秒の店内動画をブレ除去・顔ぼかしし、Colab A100 で 3D 建築と 3 段階 LOD を生成。',
      step1Title: '01 · 動画取込とプライバシー保護',
      step1Desc: 'video_ingest.py · ブレ自動除外',
      step2Title: '02 · Colab A100 3D 再構成',
      step2Desc: 'Qwen2.5-VL 解析 + Hunyuan3D-2 2K UV',
      step3Title: '03 · Go ゲートウェイ配信',
      step3Desc: '弱電波向け省通信と高精細検査に対応',
      urlLabel: 'Colab A100 または Go ゲートウェイ URL',
      urlPlaceholder: 'https://example-tunnel.trycloudflare.com',
      useLocal: 'ローカル店舗を使用',
      connect: '接続',
      connected: '接続完了 · {device}',
      unreachable: '接続失敗 ({msg}) · オフライン表示中',
    },
    toast: {
      pinsOn: '空間ピンを表示',
      pinsOff: '純粋建築ビュー',
      riderMode: '配達モード · 標準 LOD',
      consumerMode: '衛生モード · 高精細 LOD',
      arrived: '{label} に到着',
      located: 'フォーカス · {name}',
      auditLocated: '衛生項目 · {name} ({score}/100)',
      workerOffline: 'オフライン — Colab GPU を接続または検索',
      streamError: '中断しました：{msg}',
      reconstructed: 'Colab GPU で再構成：{title}',
    },
  },
};

const SCENE_I18N = {
  real_sz_baozi: {
    'zh-CN': { short: '深圳手工包子', name: '深圳城中村手工包子 · 3D 实景', floor: '城中村 1F', pickup: '蒸笼快取窗' },
    en: { short: 'Shenzhen Baozi', name: 'Shenzhen Baozi Shop · 3D Twin', floor: 'Alley 1F', pickup: 'Steamer Bay' },
    ja: { short: '深セン肉まん店', name: '深セン城中村 肉まん店 · 3D', floor: '路地 1F', pickup: 'せいろ受取口' },
    waypoints: {
      sz_wp_1: {
        en: ['Fire-Lane Entry', 'Enter past yellow fire-lane grid straight 8m'],
        ja: ['消防通路入口', '黄色の消防格子に沿って直進 8m'],
      },
      sz_wp_2: {
        en: ['AC Wall Units', 'Pass 3 AC condensers and fire-lane sign'],
        ja: ['室外機目印', '壁掛け室外機 3 台と看板を通過'],
      },
      sz_wp_3: {
        en: ['Green Fascia', 'Spot green Baozi sign & stainless menu stand'],
        ja: ['緑の看板前', '手作り肉まんの緑看板とメニュー前'],
      },
      sz_wp_4: {
        en: ['Steamer Pickup', 'Skip queue and pick up hot orders at steamer counter'],
        ja: ['せいろ受取口', '行列を回避し蒸し器前で直接受取'],
      },
      sz_wp_5: {
        en: ['Open Kitchen', 'Inspect clear glass prep counter & exhaust hood'],
        ja: ['オープン厨房', 'ガラス越しの調理台と換気フード'],
      },
    },
    audits: {
      sz_audit_1: {
        en: ['Hood & Uniforms', 'Qwen2.5-VL: aprons/masks worn; stainless hood clean'],
        ja: ['換気と衛生服', 'Qwen2.5-VL：衛生帽・マスク着用、フード清潔'],
      },
      sz_audit_2: {
        en: ['Prep Bench', 'Clear glass reveals clean stainless bench & plated buns'],
        ja: ['調理ベンチ', 'ガラス内でステンレス台と蒸し器を明瞭確認'],
      },
      sz_audit_3: {
        en: ['Steamer Zone', 'Hunyuan3D-2 steamers separated cleanly from queue'],
        ja: ['蒸し器エリア', 'せいろ受取口と客動線を明確に分離'],
      },
      sz_audit_4: {
        en: ['GPS-Free Landmarks', 'Eaves, AC units & fire grid resolve alley GPS drift'],
        ja: ['路地ランドマーク', '室外機と屋根庇で密集路地の GPS 誤差を解消'],
      },
    },
    keyframes: {
      ref_1: { en: '① Alley Entry', ja: '① 路地入口' },
      ref_2: { en: '② Open Kitchen', ja: '② 厨房内景' },
      ref_3: { en: '③ Steamer Bay', ja: '③ せいろ窓' },
    },
  },
  real_sh_mall: {
    'zh-CN': { short: '上海华盛地下街', name: '上海华盛街 B1 地下街 · 3D 实景', floor: 'B1 地铁连廊', pickup: '7号口-B108' },
    en: { short: 'Shanghai B1 Mall', name: 'Shanghai Huasheng B1 Mall · 3D Twin', floor: 'B1 Arcade', pickup: 'Exit 7-B108' },
    ja: { short: '上海 華盛街 B1', name: '上海 華盛街地下街 · 3D', floor: 'B1 連絡通路', pickup: '7番口-B108' },
    waypoints: {
      sh_wp_1: {
        en: ['Exit 7 Canopy', 'Follow tactile paving into Metro Exit 7 glass truss'],
        ja: ['7番出口屋根', '誘導ブロック沿いに 7 番出口キャノピーへ'],
      },
      sh_wp_2: {
        en: ['Huasheng Escalator', 'Turn right at orange Huasheng banner & LED stairs'],
        ja: ['華盛街エスカレーター', 'オレンジ看板下の LED エスカレーターを下る'],
      },
      sh_wp_3: {
        en: ['B1 Landing', 'Pass red notice board under backlit ceiling guide'],
        ja: ['B1 踊り場', '赤い案内板横を抜け吊り下げ表示へ'],
      },
      sh_wp_4: {
        en: ['Wayfinding Fork', 'Turn left at totem for Huasheng B1-08'],
        ja: ['案内支柱分岐', '支柱を左折し華盛小亭 B1-08 方面へ'],
      },
      sh_wp_5: {
        en: ['B108 Pickup', 'Arrive at recessed glass express counter B108'],
        ja: ['B108 受取口', 'ガラス窓の華盛小亭受取口へ到着'],
      },
    },
    audits: {
      sh_audit_1: {
        en: ['Exit 7 Landmark', 'Steel glass canopy & planters eliminate B1 GPS loss'],
        ja: ['7番口目印', 'ガラス庇と植栽で入構時の位置ずれを解消'],
      },
      sh_audit_2: {
        en: ['Escalator Safety', '14 grooved treads + skirt LEDs guide B1 descent'],
        ja: ['エスカレーター', '14段踏板と LED 誘導帯で安全な降車動線'],
      },
      sh_audit_3: {
        en: ['Huasheng Counter', 'Walnut bar, POS & menu lightbox clean behind glass'],
        ja: ['華盛小亭店内', 'ガラス内の木製カウンターとメニュー灯箱が清潔'],
      },
      sh_audit_4: {
        en: ['Anime Showcase', 'B1 ceiling baffles & A100 gashapon bay illuminated'],
        ja: ['ガチャ展示棚', 'B1 照明とアニメ展示ケースを明瞭に配置'],
      },
    },
    keyframes: {
      ref_1: { en: '① Exit 7 Plaza', ja: '① 7番出口広場' },
      ref_2: { en: '② B1 Escalator', ja: '② B1 エスカレーター' },
      ref_3: { en: '③ B1 Showcase', ja: '③ B1 店舗棚' },
    },
  },
  real_bj_hutong: {
    'zh-CN': { short: '北京姚江胡同咖啡', name: '北京姚江胡同咖啡 · 3D 实景', floor: '胡同院落', pickup: '院落木廊窗' },
    en: { short: 'Beijing Hutong Cafe', name: 'Beijing Hutong Courtyard Cafe · 3D Twin', floor: 'Courtyard', pickup: 'Porch Bay' },
    ja: { short: '北京 胡同カフェ', name: '北京 姚江胡同カフェ · 3D', floor: '四合院中庭', pickup: '木廊受取口' },
    waypoints: {
      bj_wp_1: {
        en: ['Stone Lion Corner', 'Pass snowy stone lions & crimson barrel-tile gallery'],
        ja: ['青石獅子入口', '雪を被った石獅子と朱塗り回廊を通過'],
      },
      bj_wp_2: {
        en: ['Hutong Directory', 'Check courtyard directory board toward brick arch'],
        ja: ['胡同案内板', '案内板前の青レンガ門方向へ進む'],
      },
      bj_wp_3: {
        en: ['Yaojiang Archway', 'Walk through grey-brick archway beside snow tree'],
        ja: ['姚江アーチ門', '雪木の立つレンガアーチをくぐり中庭へ'],
      },
      bj_wp_4: {
        en: ['Courtyard Bistro', 'Pass wrought-iron tables toward glazed cafe porch'],
        ja: ['中庭テラス', '鉄製カフェテーブル横のガラス店舗へ'],
      },
      bj_wp_5: {
        en: ['Espresso Window', 'Pick up order facing espresso bar inside wood frame'],
        ja: ['木枠受取口', '窓内のエスプレッソマシン正面で受取'],
      },
    },
    audits: {
      bj_audit_1: {
        en: ['Crimson Colonnade', 'Barrel-tile snow roof, lanterns & lions anchor entry'],
        ja: ['朱塗り古建築', '瓦屋根・提灯・青石獅子が確実な目印に'],
      },
      bj_audit_2: {
        en: ['Brick Archway', 'Yaojiang courtyard gate prevents wrong-alley detours'],
        ja: ['レンガアーチ門', '奥まった中庭店舗の入口を迷わず案内'],
      },
      bj_audit_3: {
        en: ['Espresso Bar', 'Clear timber bay showcases A100 espresso machine'],
        ja: ['カフェカウンター', '透過窓内の二連エスプレッソ機を明確表示'],
      },
      bj_audit_4: {
        en: ['Winter Slip Check', 'Courtyard cobble pickup path kept clear of snow'],
        ja: ['冬季通路確認', '積雪時でも中庭の配達通路を安全確保'],
      },
    },
    keyframes: {
      ref_1: { en: '① Stone Lions', ja: '① 回廊と石獅子' },
      ref_2: { en: '② Brick Archway', ja: '② レンガ院門' },
      ref_3: { en: '③ Espresso Bar', ja: '③ カフェ店内' },
    },
  },
  mall_b1_coffee: {
    'zh-CN': { short: 'B1 精品咖啡馆', name: '商场 B1 精品咖啡馆', floor: 'B1-W14', pickup: 'A04' },
    en: { short: 'B1 Coffee Bar', name: 'B1 Specialty Coffee Bar', floor: 'B1-W14', pickup: 'A04' },
    ja: { short: 'B1 カフェバー', name: 'B1 スペシャルティカフェ', floor: 'B1-W14', pickup: 'A04' },
    waypoints: {
      wp_1: { en: ['① B1 Escalator', 'Exit west escalator into B1 concourse'], ja: ['① B1 エスカレーター', '西側出口からコンコースへ'] },
      wp_2: { en: ['② Main Entrance', 'Turn right past storefront planter'], ja: ['② 店舗入口', '植栽横を右折'] },
      wp_3: { en: ['③ Bar Corner', 'Follow walnut espresso counter corridor'], ja: ['③ カウンター角', '木製バー横を直進'] },
      wp_4: { en: ['④ Rider Lane', 'Stay right along express pickup strip'], ja: ['④ 配達レーン', '専用受取通路へ'] },
      wp_5: { en: ['⑤ Rack A04', 'Collect order cleanly at shelf A04'], ja: ['⑤ 受取棚 A04', '棚 A04 で注文を受取'] },
    },
    audits: {
      audit_prep: { en: ['Stainless Prep Bar', 'Sanitized prep deck & espresso group heads'], ja: ['調理台', '清潔なステンレス作業台と器具'] },
      audit_pickup: { en: ['Pickup Rack A04', 'Zero customer overlap express pickup shelf'], ja: ['受取棚 A04', '来店客と動線が重ならない受取口'] },
      audit_cold: { en: ['Cold-Chain Fridge', 'Dairy chiller maintained at 2–4 °C'], ja: ['コールドチェーン', '乳製品冷蔵 2–4℃ を維持'] },
      audit_dining: { en: ['Seating Area', 'Clean seating and clear aisle width'], ja: ['客席エリア', '通路幅とテーブル衛生を確認'] },
    },
  },
  office_bistro_kitchen: {
    'zh-CN': { short: 'B2 明厨轻食', name: '写字楼 B2 明厨轻食店', floor: 'B2-08', pickup: 'B12' },
    en: { short: 'B2 Open Bistro', name: 'Tower B2 Open-Kitchen Bistro', floor: 'B2-08', pickup: 'B12' },
    ja: { short: 'B2 ビストロ', name: 'オフィス B2 ビストロ', floor: 'B2-08', pickup: 'B12' },
    waypoints: {
      wb_1: { en: ['① B2 Lift Lobby', 'Exit Tower B lifts toward food court'], ja: ['① B2 エレベーター前', 'フードコート方面へ進む'] },
      wb_2: { en: ['② Stall Aisle', 'Head past digital menu board'], ja: ['② 通路前', '案内モニター横を通過'] },
      wb_3: { en: ['③ Left Turn', 'Turn left toward steel kitchen window'], ja: ['③ 左側案内窓', 'オープン厨房前で左折'] },
      wb_4: { en: ['④ Window B12', 'Arrive at peak-hour rider window B12'], ja: ['④ 窓口 B12', '専用窓口 B12 に到着'] },
    },
    audits: {
      bistro_kitchen: { en: ['Open Prep Island', 'Full glass visibility over prep line'], ja: ['オープン厨房', '調理ライン全体をガラス越しに確認'] },
      bistro_pickup: { en: ['Window B12', 'Dedicated rush-hour thermal staging'], ja: ['窓口 B12', 'ピーク時用の保温待機台を設置'] },
      bistro_cold: { en: ['Fresh Chiller', 'Sealed salad prep cold bins'], ja: ['生鮮冷蔵庫', '密封冷蔵トレイで温度管理'] },
      bistro_pass: { en: ['Contactless Pass', 'Sanitized stainless pass-through'], ja: ['非接触カウンター', '清潔なステンレス受渡台'] },
    },
  },
  corner_craft_bakery: {
    'zh-CN': { short: '精酿烘焙工坊', name: '街角精酿烘焙工坊', floor: '1F-03', pickup: 'C02' },
    en: { short: 'Craft Bakery', name: 'Artisan Craft Bakery', floor: '1F-03', pickup: 'C02' },
    ja: { short: 'クラフトベーカリー', name: '角地ベーカリー工房', floor: '1F-03', pickup: 'C02' },
    waypoints: {
      wc_1: { en: ['① Street 1F', 'Enter glass door facing courtyard path'], ja: ['① 1F 入口', 'ガラス扉から入店'] },
      wc_2: { en: ['② Stone Counter', 'Walk east past artisan pastry display'], ja: ['② 展示台横', '東側通路を直進'] },
      wc_3: { en: ['③ Flash Bay C02', 'Pick up fresh order at window C02'], ja: ['③ 受取窓 C02', '窓口 C02 で受取完了'] },
    },
    audits: {
      bakery_kitchen_a: { en: ['Baking Cooling Bay', 'Clean oven deck and wire cooling racks'], ja: ['焼成キッチン', '清潔なオーブンと冷却ラック'] },
      bakery_c02_a: { en: ['Express Shelf C02', 'Labeled thermal takeout rack'], ja: ['専用棚 C02', '整理されたテイクアウト受取棚'] },
      bakery_bar_a: { en: ['Stone Display', 'Enclosed sneeze-guard pastry counter'], ja: ['石材展示台', '飛沫防止カバー付きの陳列台'] },
    },
  },
};

export class I18nManager {
  constructor() {
    this.lang = this._detectInitialLang();
    this.listeners = new Set();
  }

  _detectInitialLang() {
    const params = new URLSearchParams(window.location.search);
    const paramLang = params.get('lang');
    if (SUPPORTED_LANGS.includes(paramLang)) return paramLang;

    const saved = localStorage.getItem('spatialforge_lang');
    if (SUPPORTED_LANGS.includes(saved)) return saved;

    const nav = (navigator.language || '').toLowerCase();
    if (nav.startsWith('zh')) return 'zh-CN';
    if (nav.startsWith('ja')) return 'ja';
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
    localStorage.setItem('spatialforge_lang', next);
    this.applyDom(document);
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

  applyDom(root = document) {
    document.documentElement.lang = this.lang;
    document.title = this.t('meta.title');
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

  localizeCatalogName(entry) {
    const tr = SCENE_I18N[entry?.scene_id]?.[this.lang];
    return tr?.short || entry?.short_name || entry?.title || entry?.scene_id || '';
  }

  localizeStoreMeta(manifest) {
    const meta = manifest?.store_meta || {};
    const tr = SCENE_I18N[manifest?.scene_id]?.[this.lang];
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
    const tr = SCENE_I18N[sceneId]?.waypoints?.[wp.id]?.[this.lang];
    if (Array.isArray(tr)) return { label: tr[0], instruction: tr[1] };
    return { label: wp.label, instruction: wp.instruction };
  }

  localizeAuditItem(sceneId, item) {
    if (!item) return { areaName: '', summary: '' };
    const tr = SCENE_I18N[sceneId]?.audits?.[item.id]?.[this.lang];
    if (Array.isArray(tr)) return { areaName: tr[0], summary: tr[1] };
    return { areaName: item.area_name, summary: item.summary };
  }

  localizeKeyframe(sceneId, kf) {
    if (!kf) return { label: '', note: '' };
    const labelTr = SCENE_I18N[sceneId]?.keyframes?.[kf.id]?.[this.lang];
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
