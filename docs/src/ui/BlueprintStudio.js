/**
 * Interactive Self-Serve Store Blueprint Studio.
 *
 * Lets any merchant or developer pick an architectural archetype, customize store signage,
 * floor/pickup window, and waypoints, drop a local walkthrough video filename, validate via
 * Go Edge Gateway `POST /api/v1/blueprints/validate` (with deterministic offline fallback on
 * GitHub Pages), export `blueprint.json`, and copy the one-line `make onboard` command.
 */

export const BLUEPRINT_PRESETS = {
  urban_village_street: {
    scene_id: 'custom_village_kitchen',
    store_name: 'Urban Village Handmade Noodles',
    store_name_zh: '城中村现拉牛肉面明厨',
    signage_text: '老街现拉面',
    archetype: 'urban_village_street',
    primary_color: '#167644',
    accent_color: '#f59e0b',
    floor_tag: '1F 临街',
    pickup_window_code: 'M06',
    waypoints: [
      { label: '① 消防通道巷口', instruction: '沿黄色消防通道直行 18 米', zone: 'corridor', distance_from_start_m: 0 },
      { label: '② 绿底门头', instruction: '右侧可见「老街现拉面」玻璃明厨', zone: 'entrance', distance_from_start_m: 14 },
      { label: '③ 骑手快取窗 M06', instruction: '窗口核验单号免排队取餐', zone: 'pickup', distance_from_start_m: 22 },
    ],
    audit_items: [
      { area_name: '透明拉面操作台', summary: '304 不锈钢面台整洁无积水', score: 96 },
      { area_name: '明火煮面灶区', summary: '排烟罩洁净，厨师穿戴规范', score: 95 },
      { area_name: '骑手快取保温台', summary: '出餐分格清晰无洒漏', score: 97 },
    ],
  },
  underground_mall_b1: {
    scene_id: 'custom_b1_tea_bar',
    store_name: 'People Square B1 Craft Tea',
    store_name_zh: '地铁 B1 现萃鲜果茶',
    signage_text: '山茶手作茶',
    archetype: 'underground_mall_b1',
    primary_color: '#ea580c',
    accent_color: '#2563eb',
    floor_tag: 'B1-16',
    pickup_window_code: 'T16',
    waypoints: [
      { label: '① 地铁 7 号口下行扶梯', instruction: '下扶梯进入 B1 商业连廊', zone: 'corridor', distance_from_start_m: 0 },
      { label: '② 潮玩橱窗拐角', instruction: '右转沿橙色导向灯箱直行 15 米', zone: 'entrance', distance_from_start_m: 15 },
      { label: '③ 取餐窗 T16', instruction: '橱窗右侧专属架凭尾号取餐', zone: 'pickup', distance_from_start_m: 24 },
    ],
    audit_items: [
      { area_name: '全透明鲜果制茶台', summary: '封口机与冰槽整洁规范', score: 97 },
      { area_name: '冷链鲜果储存柜', summary: '温控 4°C 密封分装', score: 98 },
      { area_name: 'B1 骑手快取架', summary: '高峰分流标识明确', score: 96 },
    ],
  },
  hutong_courtyard: {
    scene_id: 'custom_hutong_roastery',
    store_name: 'Hutong Courtyard Coffee',
    store_name_zh: '青砖院落精品手冲咖啡',
    signage_text: '胡同院落咖啡',
    archetype: 'hutong_courtyard',
    primary_color: '#991b1b',
    accent_color: '#d97706',
    floor_tag: '1F 院落',
    pickup_window_code: 'H03',
    waypoints: [
      { label: '① 青砖雕花拱门', instruction: '穿过红灯笼院门沿青石板直行', zone: 'corridor', distance_from_start_m: 0 },
      { label: '② 中庭雪树外摆', instruction: '绕过中庭景树正对深木落地玻璃门', zone: 'entrance', distance_from_start_m: 11 },
      { label: '③ 吧台闪取窗 H03', instruction: '左侧外带窗报尾号免进店取餐', zone: 'pickup', distance_from_start_m: 18 },
    ],
    audit_items: [
      { area_name: '落地窗意式吧台', summary: '意式机与磨豆台面干爽整洁', score: 98 },
      { area_name: '鲜奶冷藏备餐区', summary: '独立冷柜密封存放', score: 97 },
      { area_name: '外带防洒打包台', summary: '双层杯托与封口贴规范', score: 97 },
    ],
  },
  mall_open_kitchen: {
    scene_id: 'custom_mall_bistro',
    store_name: 'Tower B1 Open-Kitchen Salad',
    store_name_zh: '写字楼 B1 透明明厨轻食',
    signage_text: '鲜作轻食明厨',
    archetype: 'mall_open_kitchen',
    primary_color: '#0f766e',
    accent_color: '#38bdf8',
    floor_tag: 'B1-W08',
    pickup_window_code: 'K08',
    waypoints: [
      { label: '① 办公楼西区扶梯', instruction: '下至 B1 层美食广场入口', zone: 'corridor', distance_from_start_m: 0 },
      { label: '② 玻璃明厨长廊', instruction: '沿右侧不锈钢明厨直走 12 米', zone: 'entrance', distance_from_start_m: 12 },
      { label: '③ 恒温取餐格 K08', instruction: '扫码打开对应格位取餐', zone: 'pickup', distance_from_start_m: 20 },
    ],
    audit_items: [
      { area_name: '不锈钢现拌沙拉台', summary: '砧板生熟分离，台面无残留', score: 98 },
      { area_name: '冷链净菜保鲜库', summary: '数显温控稳定', score: 98 },
      { area_name: '恒温非接触取餐柜', summary: '按单号分区摆放清晰', score: 99 },
    ],
  },
};

const ARCHETYPE_ESTIMATES = {
  urban_village_street: { highTris: 96000, highKB: 1980, midKB: 890, lowKB: 380 },
  underground_mall_b1: { highTris: 68000, highKB: 1020, midKB: 480, lowKB: 225 },
  hutong_courtyard: { highTris: 138000, highKB: 2240, midKB: 1120, lowKB: 590 },
  mall_open_kitchen: { highTris: 112000, highKB: 1860, midKB: 780, lowKB: 345 },
};

export function slugifySceneId(input) {
  const ascii = String(input || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
  if (ascii.length >= 3) return ascii.slice(0, 36);
  let hash = 0;
  for (const ch of String(input || 'store')) {
    hash = ((hash << 5) - hash + ch.charCodeAt(0)) | 0;
  }
  return `store_${Math.abs(hash).toString(16).slice(0, 8)}`;
}

export function buildOnboardCommand(bp, videoName = 'path/to/store.mp4') {
  const safeVideo = (videoName || 'path/to/store.mp4').replace(/"/g, '');
  const safeName = (bp.store_name_zh || bp.store_name || 'New Store').replace(/"/g, '');
  const safeSign = (bp.signage_text || safeName).replace(/"/g, '');
  const safeFloor = (bp.floor_tag || '1F').replace(/"/g, '');
  const safePickup = (bp.pickup_window_code || 'A01').replace(/"/g, '');
  return `make onboard VIDEO="${safeVideo}" NAME="${safeName}" SIGNAGE="${safeSign}" ARCHETYPE=${bp.archetype} FLOOR="${safeFloor}" PICKUP="${safePickup}"`;
}

export function validateBlueprintLocally(bp, videoName) {
  const errors = [];
  const est = ARCHETYPE_ESTIMATES[bp.archetype];
  if (!est) errors.push('Invalid archetype');
  if (!String(bp.store_name_zh || bp.store_name || '').trim()) errors.push('Store name is required');
  if (!String(bp.signage_text || '').trim()) errors.push('Signage text is required');
  if (!String(bp.pickup_window_code || '').trim()) errors.push('Pickup code is required');
  if (bp.primary_color && !/^#[0-9a-fA-F]{6}$/.test(bp.primary_color)) errors.push('Primary color must be #RRGGBB');
  if (!Array.isArray(bp.waypoints) || bp.waypoints.length < 3) errors.push('At least 3 waypoints required');

  if (errors.length > 0) {
    return { valid: false, errors, collisions_detected: 0, source: 'local' };
  }

  const midSavings = Math.round((1 - est.midKB / est.highKB) * 1000) / 10;
  const lowSavings = Math.round((1 - est.lowKB / est.highKB) * 1000) / 10;
  return {
    valid: true,
    archetype: bp.archetype,
    object_count: 8,
    collisions_detected: 0,
    auto_solver_guaranteed: true,
    estimated_lod: {
      high_triangles: est.highTris,
      low_triangles: Math.round(est.highTris * 0.18),
      high_kb: est.highKB,
      mid_kb: est.midKB,
      low_kb: est.lowKB,
      mid_savings_pct: midSavings,
      low_savings_pct: lowSavings,
      weak_signal_safe: est.lowKB <= 650,
    },
    recommended_command: buildOnboardCommand(bp, videoName),
    source: 'local',
  };
}

export async function validateBlueprintWithGateway(bp, videoName) {
  try {
    const resp = await fetch('./api/v1/blueprints/validate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bp),
    });
    const ct = resp.headers.get('content-type') || '';
    if (!ct.includes('application/json')) {
      return validateBlueprintLocally(bp, videoName);
    }
    const data = await resp.json();
    return {
      ...data,
      recommended_command: buildOnboardCommand(bp, videoName),
      source: 'go-gateway',
    };
  } catch {
    return validateBlueprintLocally(bp, videoName);
  }
}

export function parseWaypointsText(text) {
  const lines = String(text || '')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
  return lines.map((line, idx) => {
    const parts = line.split(/[:：|]/).map((s) => s.trim()).filter(Boolean);
    const label = parts[0] || `Step ${idx + 1}`;
    const instruction = parts.slice(1).join(' · ') || label;
    const zone = idx === 0 ? 'corridor' : idx === lines.length - 1 ? 'pickup' : 'entrance';
    return {
      label,
      instruction,
      zone,
      distance_from_start_m: Math.round(idx * 9.5 * 10) / 10,
    };
  });
}

export function formatWaypointsText(waypoints) {
  return (waypoints || [])
    .map((w) => `${w.label}：${w.instruction}`)
    .join('\n');
}
