"""Anti-leakage protections: opaque content-hashed image filenames, PNG metadata scrubbing, and prompt audits."""

from __future__ import annotations

import hashlib
import io
import re
from typing import Iterable

from PIL import Image

from .schemas import BenchmarkSample

OPAQUE_IMAGE_PATTERN = re.compile(r"^obs_[0-9a-f]{12}\.png$")

# Neutral visual descriptors for all foreground objects across the 6 SpatialForge scenes.
# Intentionally strips internal scene IDs, object IDs, Bilibili BV codes, A100/Hunyuan3D tags, and .glb names.
NEUTRAL_OBJECT_LABELS: dict[str, tuple[str, str]] = {
    # real_sz_baozi
    "sz_firelane_road": ("alley pavement base", "巷道地面底座"),
    "sz_handshake_building": ("multi-story tiled residential building", "多层白瓷砖住宅楼"),
    "sz_ac_units_and_sign": ("row of wall-mounted AC outdoor units", "成排空调外机与墙面警示牌"),
    "sz_green_storefront": ("green-roofed open storefront kiosk", "绿色顶棚开放式店铺门面"),
    "sz_bamboo_steamer_tower": ("stacked bamboo steamer counter", "多层竹蒸笼热蒸台"),
    "sz_open_kitchen_counter": ("stainless steel open kitchen prep counter", "不锈钢开放明厨操作台"),
    "sz_menu_lightbox": ("illuminated vertical menu board", "立式暖光价目灯箱"),
    "sz_menu_stand": ("foldable metal A-frame sidewalk sign", "不锈钢折叠 A 字立牌"),
    "sz_red_stool_stack": ("stack of red plastic stools", "红色塑料叠凳"),
    "sz_queue_stanchions": ("queue barrier stanchions", "排队分流隔离带"),
    "sz_ebike_1": ("left yellow-box delivery scooter", "左侧带黄保温箱的配送电动车"),
    "sz_ebike_2": ("right yellow-box delivery scooter", "右侧带黄保温箱的配送电动车"),
    # real_sh_mall
    "sh_terrazzo_plaza": ("terrazzo plaza ground", "水磨石广场地面"),
    "sh_metro_exit7_canopy": ("steel-and-glass transit entrance canopy", "钢构玻璃地铁出口雨棚"),
    "sh_huasheng_escalator_bank": ("orange-arched double escalator entrance", "橙色门头双排下行扶梯入口"),
    "sh_red_notice_board": ("red-framed standing directory notice board", "红框立式商铺公告栏"),
    "sh_shop_left_pavilion": ("left glass-front snack stall", "左侧玻璃明档小吃铺"),
    "sh_shop_right_anime": ("right purple-lit collectible display shop", "右侧紫光潮玩展示柜商铺"),
    "sh_arcade_ceiling_canopy": ("underground corridor ceiling canopy", "地下连廊铝格栅吊顶"),
    "sh_wayfinding_totem": ("vertical corridor wayfinding pillar", "通道中央导视立柱"),
    "sh_planter_1": ("left ornamental potted planter", "左侧观赏绿植盆栽"),
    "sh_planter_2": ("right ornamental potted planter", "右侧观赏绿植盆栽"),
    # real_bj_hutong
    "bj_snow_cobble_alley": ("snowy stone courtyard pavement", "覆雪青石板院落地面"),
    "bj_crimson_colonnade": ("two-story vermilion timber pavilion", "朱红二层木构回廊阁楼"),
    "bj_hutong_archway": ("gray-brick arched courtyard gateway", "青砖拱形院门牌楼"),
    "bj_stone_lion_l": ("left carved stone lion statue", "左侧雕刻青石狮"),
    "bj_stone_lion_r": ("right carved stone lion statue", "右侧雕刻青石狮"),
    "bj_directory_board": ("wooden courtyard guide board", "木框院落导览展板"),
    "bj_courtyard_snow_tree": ("snow-dusted winter courtyard tree", "院落覆雪冬树"),
    "bj_cafe_timber_facade": ("timber-and-glass courtyard cafe porch", "木构玻璃咖啡屋门廊与吧台"),
    "bj_iron_bistro_1": ("left dark wrought-iron outdoor table set", "左侧铁艺外摆咖啡桌椅"),
    "bj_iron_bistro_2": ("right dark wrought-iron outdoor table set", "右侧铁艺外摆咖啡桌椅"),
    # mall_b1_coffee
    "espresso_bar": ("wooden front espresso and order bar", "胡桃木前台点餐水吧"),
    "open_kitchen_bench": ("rear stainless open-kitchen prep bench", "后方不锈钢明厨备餐操作台"),
    "rider_pickup_rack": ("right-side express pickup shelf", "右侧骑手快取货架"),
    "cold_supply_crate": ("dark cold-chain supply storage crate", "冷链原料储物箱"),
    "bar_display_riser": ("low display riser on front bar", "前台低矮展示托台"),
    "pour_over_cup": ("small porcelain pour-over cup", "陶瓷手冲品鉴杯"),
    "bar_florals": ("decorative botanical vase on counter", "吧台绿植花瓶"),
    "roaster_heritage_cam": ("vintage display camera on counter", "吧台复古展示相机"),
    "kitchen_carafe": ("tall stainless beverage carafe", "不锈钢饮品冷萃壶"),
    "kitchen_order_chime": ("compact order dispatch speaker", "后厨叫号播报音箱"),
    "pickup_beacon_lamp": ("warm glowing pickup desk lamp", "暖光取餐台灯"),
    "lounge_sofa": ("waiting lounge sofa", "等候区双人沙发"),
    "dining_chair": ("foreground coral customer armchair", "前景珊瑚色单人扶手椅"),
    # office_bistro_kitchen
    "bistro_counter": ("metallic front service counter", "金属前台点餐台"),
    "open_kitchen_island": ("rear stainless kitchen prep island", "后方不锈钢明厨备餐岛"),
    "pickup_window_b12": ("left-side express pickup rack", "左侧快取窗口货架"),
    "cold_chain_box": ("insulated cold-chain storage chest", "冷链保温储物箱"),
    "pass_through_riser": ("stainless meal pass-through tray riser", "不锈钢出餐托盘台"),
    "rider_helmet_prop": ("safety helmet resting on pickup shelf", "取餐架上的骑手头盔"),
    "order_caller_deck": ("peak-hour order dispatch console", "午高峰叫号分单台"),
    "soup_porcelain_bowl": ("white porcelain soup bowl", "白色陶瓷汤碗"),
    "cold_press_bottle": ("tall cold-pressed beverage bottle", "冷压饮品瓶"),
    "kitchen_herb_vase": ("fresh herb vase on kitchen island", "备餐台鲜香草花瓶"),
    "kitchen_beacon_lamp": ("open-kitchen inspection work lamp", "明厨核验台灯"),
    "rider_footwear_case": ("non-slip gear display case", "防滑工装展示盒"),
    "bistro_chair": ("foreground quick-dine chair", "前景快餐座椅"),
    # corner_craft_bakery
    "bakery_bar": ("slate-top front bakery counter", "石板前台烘焙柜台"),
    "baking_kitchen": ("rear open baking and cooling bench", "后方现烤冷却操作台"),
    "express_rack_c02": ("right-side express pickup shelf", "右侧闪取货架"),
    "artisan_cup": ("handcrafted tasting cup on counter", "柜台手工品鉴杯"),
    "bakery_florals": ("glass floral vase on counter", "柜台玻璃花瓶"),
    "customer_shades": ("pair of dark sunglasses on counter", "柜台上的墨镜"),
    "bakery_camera": ("retro camera on rear baking bench", "后厨操作台上的复古相机"),
    "bakery_carafe": ("tall syrup and water carafe", "饮品与糖浆玻璃瓶"),
    "c02_beacon": ("warm glowing pickup beacon lamp", "取餐架暖光灯"),
    "bakery_sofa": ("left-side courtyard waiting sofa", "左侧等候沙发"),
    "bakery_chair": ("foreground lounge chair", "前景休闲单人椅"),
}

FORBIDDEN_SUBSTRINGS_GENERIC = (
    ".glb",
    "scene.json",
    "hunyuan3d",
    "a100",
    "bv1vkk9zaewy",
    "bv1f6kdzte9n",
    "bv1tqcmzwe81",
    "real_sz_baozi",
    "real_sh_mall",
    "real_bj_hutong",
    "mall_b1_coffee",
    "office_bistro_kitchen",
    "corner_craft_bakery",
)


def neutral_label_for(object_id: str, fallback_name: str = "") -> tuple[str, str]:
    if object_id in NEUTRAL_OBJECT_LABELS:
        return NEUTRAL_OBJECT_LABELS[object_id]
    cleaned = re.sub(r"\b(A100|Hunyuan3D|BV[0-9A-Za-z]+)\b", "", fallback_name).strip()
    cleaned = cleaned or "visible store fixture"
    return (cleaned, cleaned)


def make_opaque_image_name(raw_bytes: bytes, salt: str = "") -> str:
    """Create a deterministic, non-leaking content hash filename `obs_<12hex>.png`."""
    digest = hashlib.sha256(raw_bytes + salt.encode("utf-8")).hexdigest()
    return f"obs_{digest[:12]}.png"


def strip_png_metadata(png_bytes: bytes) -> bytes:
    """Re-encode PNG with zero textual metadata / EXIF chunks and compact 256-color palette."""
    with Image.open(io.BytesIO(png_bytes)) as img:
        rgb = img.convert("RGB")
        quant = rgb.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        buf = io.BytesIO()
        quant.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def has_png_text_metadata(png_bytes: bytes) -> bool:
    """Return True if PNG contains any tEXt, zTXt, or iTXt metadata chunks."""
    with Image.open(io.BytesIO(png_bytes)) as img:
        return bool(img.info.get("exif") or any(k not in {"dpi", "gamma", "srgb"} for k in img.info))


def audit_prompt_leakage(
    sample: BenchmarkSample,
    forbidden_object_ids: Iterable[str] = (),
) -> list[str]:
    """Return a list of anti-leakage violations (empty list means clean)."""
    violations: list[str] = []
    for img_file in sample.prompt.image_files:
        if not OPAQUE_IMAGE_PATTERN.match(img_file):
            violations.append(f"{sample.sample_id}: non-opaque image filename '{img_file}'")

    blob = " ".join(
        [
            sample.prompt.instruction,
            sample.prompt.instruction_zh,
            " ".join(sample.prompt.choices),
        ]
    ).lower()

    for token in FORBIDDEN_SUBSTRINGS_GENERIC:
        if token in blob:
            violations.append(f"{sample.sample_id}: leaked forbidden token '{token}' in prompt")

    for oid in forbidden_object_ids:
        if oid.lower() in blob:
            violations.append(f"{sample.sample_id}: leaked internal object_id '{oid}' in prompt")

    # Never leak LOD tier hints in prompts (especially critical for lod_robustness!)
    if re.search(r"\b(lod_low|lod_mid|lod_high|draco)\b", blob):
        violations.append(f"{sample.sample_id}: leaked LOD/compression metadata in prompt")

    return violations


def audit_dataset_anti_leakage(
    samples: list[BenchmarkSample],
    all_object_ids: Iterable[str],
) -> list[str]:
    oid_list = list(all_object_ids)
    all_violations: list[str] = []
    for sample in samples:
        all_violations.extend(audit_prompt_leakage(sample, oid_list))
    return all_violations
