# Wild Slavic riverbank broadleaf herb & tall weed clump (`weed_clump_tall`) for Byliny:
# - WCT_foliage: single cohesive botanical mesh (<= 650 tris, material [M("leaf")]):
#   * 26 cupped curved broad ribbed burdock/butterbur & shaded broadleaf rosette cards
#     (`mid_green` + `dense_low`, 3 concentric rings draping 360 deg to R = 0.48..0.55 m,
#     Z = 0.00..0.41 m)
#   * 17 slender curved upright meadowsweet/wormwood & wild riverbank sorrel stalks
#     (`sunlit_gold` + `airy_outer`, rising cleanly from center to Z = 0.66..0.82 m
#     with natural un-pinched panicle proportions and varied 360-deg azimuths)
#   * Upward-biased dome custom split normals around (0, 0, 0.25) and root-to-tip
#     COLOR_0 ("occlusion") vertex color attribute for seamless terrain grounding.

import math
import random
import bmesh
from mathutils import Vector

SEED = 7343
DOME_CENTER = Vector((0.0, 0.0, 0.25))


def _ellipse_scale(yaw, rx=1.045, ry=0.960):
    cx = math.cos(yaw)
    sy = math.sin(yaw)
    return math.hypot(rx * cx, ry * sy)


def _build_foliage(col):
    rng = random.Random(SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    # Broad burdock cluster profile: compact stem base, lush wide ribbed blades, rounded tip
    broad_profile = [0.64, 1.04, 1.00, 0.74]
    # Meadowsweet plume profile: slim lower stem, full branching flower panicle, natural tip taper
    plume_profile = [0.38, 0.84, 1.00, 0.56]
    # Wild riverbank sorrel shoot profile: slender arching leafy stems with wispy seed tips
    sorrel_profile = [0.36, 0.78, 0.92, 0.50]

    # -------------------------------------------------------------------------
    # 1. Lower/mid wide ground-hugging rosette of broad ribbed burdock leaves
    #    26 sculpted cupped curved cards (12 tris each = 312 tris)
    # -------------------------------------------------------------------------

    # 1a. Outer ground-draping skirt (12 cards, full 360 deg, R = 0.49..0.55 m)
    #     Alternating low ground-kissers & higher-arched outer leaves to bridge Z = 0.00..0.20 m
    outer_tiles = [
        "mid_green", "mid_green", "dense_low",
        "mid_green", "mid_green", "dense_low",
        "mid_green", "mid_green", "dense_low",
        "mid_green", "mid_green", "dense_low",
    ]
    for i in range(12):
        yaw = math.radians(i * 30.0) + rng.uniform(-0.05, 0.05)
        esc = _ellipse_scale(yaw, rx=1.045, ry=0.960)
        x_bias = 0.022 * max(0.0, math.cos(yaw))
        r0 = rng.uniform(0.044, 0.060)
        base_pt = Vector((r0 * math.cos(yaw) + 0.016, r0 * math.sin(yaw), 0.0))

        # Alternate low ground-draping tips and fuller mid-low arches for lush layered skirt
        if i % 2 == 0:
            pitch_base = rng.uniform(0.58, 0.63)
            bend_deg = rng.uniform(70.0, 72.0)
            length = (rng.uniform(0.472, 0.495) + x_bias) * esc
        else:
            pitch_base = rng.uniform(0.67, 0.73)
            bend_deg = rng.uniform(67.0, 72.0)
            length = (rng.uniform(0.460, 0.485) + x_bias) * esc
        width = rng.uniform(0.37, 0.43)
        cup = rng.uniform(0.085, 0.110)
        twist_deg = (1.0 if i % 2 == 0 else -1.0) * rng.uniform(4.0, 11.0)
        tile = outer_tiles[i]
        jitter = rng.uniform(0.92, 1.05)

        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=base_pt,
            yaw=yaw,
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile,
            flip_u=(i % 2 == 1),
            meta_tuple=(DOME_CENTER, jitter, 0.0),
            width_profile=broad_profile,
            min_z=0.0,
        )

    # 1b. Mid arching burdock rosette (8 cards, offset ~15 deg, Z = 0.20..0.32 m)
    #     5 mid_green + 3 dense_low; smoothly fills lower-mid flanks (R = 0.43..0.48 m)
    mid_tiles = [
        "mid_green", "dense_low", "mid_green", "mid_green",
        "dense_low", "mid_green", "mid_green", "dense_low",
    ]
    for i in range(8):
        yaw = math.radians(14.0 + i * 45.0) + rng.uniform(-0.06, 0.06)
        esc = _ellipse_scale(yaw, rx=1.03, ry=0.95)
        r0 = rng.uniform(0.036, 0.056)
        x_shoulder = 0.025 * max(0.0, math.cos(yaw))
        base_pt = Vector((r0 * math.cos(yaw) + 0.014, r0 * math.sin(yaw), 0.0))

        pitch_base = rng.uniform(0.76, 0.84)
        bend_deg = rng.uniform(56.0, 64.0)
        length = (rng.uniform(0.445, 0.480) + x_shoulder) * esc
        width = rng.uniform(0.37, 0.43)
        cup = rng.uniform(0.09, 0.12)
        twist_deg = (-1.0 if i % 2 == 0 else 1.0) * rng.uniform(8.0, 16.0)
        tile = mid_tiles[i]
        jitter = rng.uniform(0.93, 1.06)

        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=base_pt,
            yaw=yaw,
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile,
            flip_u=(i % 2 == 0),
            meta_tuple=(DOME_CENTER, jitter, 0.02),
            width_profile=broad_profile,
            min_z=0.0,
        )

    # 1c. Upper-inner cradling burdock crown (6 cards, Z = 0.33..0.42 m, R = 0.35..0.41 m)
    #     4 mid_green + 2 dense_low; bridges lower dome cleanly into upper stalks
    inner_specs = [
        # (yaw_deg, pitch_base, bend_deg, length, width, z0, twist_deg, tile)
        (   6.0, 0.94, 45.0, 0.46, 0.38, 0.06,  24.0, "mid_green"),
        (  64.0, 0.93, 46.0, 0.42, 0.36, 0.05, -14.0, "mid_green"),
        ( 138.0, 0.94, 45.0, 0.44, 0.37, 0.06,  20.0, "dense_low"),
        ( 176.0, 0.93, 46.0, 0.43, 0.37, 0.05, -22.0, "mid_green"),
        (-134.0, 0.94, 45.0, 0.43, 0.36, 0.06,  18.0, "mid_green"),
        ( -36.0, 0.94, 45.0, 0.46, 0.38, 0.06, -22.0, "dense_low"),
    ]
    for i, (yaw_deg, pitch_base, bend_deg, length, width, z0, twist_deg, tile) in enumerate(inner_specs):
        yaw = math.radians(yaw_deg) + rng.uniform(-0.04, 0.04)
        r0 = rng.uniform(0.022, 0.038)
        base_pt = Vector((r0 * math.cos(yaw) + 0.012, r0 * math.sin(yaw), z0))
        cup = rng.uniform(0.095, 0.12)
        jitter = rng.uniform(0.95, 1.07)

        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=base_pt,
            yaw=yaw,
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile,
            flip_u=(i % 2 == 1),
            meta_tuple=(DOME_CENTER, jitter, 0.03),
            width_profile=broad_profile,
            min_z=0.0,
        )

    # -------------------------------------------------------------------------
    # 2. Upper tall airy meadowsweet/wormwood & wild sorrel herb stalks
    #    17 slender curved upright cards (12 tris each = 204 tris; total = 516 tris)
    #    Natural un-pinched panicle widths rising to Z = 0.66..0.82 m
    # -------------------------------------------------------------------------
    # Each entry: (yaw_deg, r0, z0, pitch_base, bend_deg, length, width, twist_deg, tile)
    upper_stalks = [
        # --- Tall meadowsweet panicles (9 cards: sunlit_gold) ---
        # 1. Hero peak: central-right leaning slightly back-right -> X ~ +0.13, Z = 0.82 m
        (  60.0, 0.016, 0.02, 1.42, 16.0, 0.83, 0.20,  26.0, "sunlit_gold"),
        # 2. Second tall peak: central-left back -> X ~ -0.09, Z = 0.77 m
        ( 112.0, 0.018, 0.02, 1.39, 17.0, 0.78, 0.20, -26.0, "sunlit_gold"),
        # 3. Right outer signature meadowsweet plume -> X ~ +0.36, Z = 0.70 m
        ( -12.0, 0.036, 0.02, 1.25, 24.0, 0.76, 0.20,  44.0, "sunlit_gold"),
        # 4. Mid-right meadowsweet peak -> X ~ +0.23, Z = 0.73 m
        (  28.0, 0.026, 0.02, 1.34, 20.0, 0.76, 0.19, -34.0, "sunlit_gold"),
        # 5. Front-center plume (top3q foreground, closes side-view V-gap) -> Z = 0.69 m
        ( -84.0, 0.020, 0.02, 1.40, 17.0, 0.70, 0.19,  22.0, "sunlit_gold"),
        # 6. Back-center 3D plume (closes side-view V-gap) -> Z = 0.70 m
        (  90.0, 0.020, 0.02, 1.40, 17.0, 0.70, 0.19, -24.0, "sunlit_gold"),
        # 7. Front-left golden plume (top3q left) -> X ~ -0.15, Z = 0.68 m
        (-124.0, 0.024, 0.02, 1.35, 19.0, 0.71, 0.19, -34.0, "sunlit_gold"),
        # 8. Front-right companion plume -> X ~ +0.20, Z = 0.67 m
        ( -46.0, 0.030, 0.02, 1.30, 22.0, 0.72, 0.19, -32.0, "sunlit_gold"),
        # 9. Left-flank upper plume -> X ~ -0.22, Z = 0.67 m
        ( 150.0, 0.024, 0.02, 1.32, 21.0, 0.71, 0.19, -38.0, "sunlit_gold"),

        # --- Wild riverbank sorrel & wormwood shoots (8 cards: airy_outer) ---
        # Airy 360-deg halo framing the golden panicles cleanly
        (  10.0, 0.036, 0.00, 1.26, 25.0, 0.74, 0.18,  40.0, "airy_outer"),
        (  46.0, 0.032, 0.00, 1.34, 21.0, 0.72, 0.17, -28.0, "airy_outer"),
        (  84.0, 0.028, 0.00, 1.38, 18.0, 0.70, 0.17,  20.0, "airy_outer"),
        ( 132.0, 0.024, 0.00, 1.35, 20.0, 0.71, 0.17,  30.0, "airy_outer"),
        ( 166.0, 0.024, 0.00, 1.32, 21.0, 0.70, 0.18, -36.0, "airy_outer"),
        (-102.0, 0.028, 0.00, 1.37, 19.0, 0.69, 0.17,  26.0, "airy_outer"),
        ( -64.0, 0.030, 0.00, 1.34, 21.0, 0.70, 0.17, -24.0, "airy_outer"),
        ( -26.0, 0.034, 0.00, 1.25, 25.0, 0.73, 0.18,  36.0, "airy_outer"),
    ]

    for idx, (yaw_deg, r0, z0, pitch_base, bend_deg, length, width, twist_deg, tile) in enumerate(upper_stalks):
        yaw = math.radians(yaw_deg)
        base_pt = Vector((r0 * math.cos(yaw) + 0.014, r0 * math.sin(yaw), z0))
        cup = rng.uniform(0.035, 0.055)
        jitter = rng.uniform(0.95, 1.06)
        warm_boost = 0.14 if tile == "sunlit_gold" else 0.05
        prof = plume_profile if tile == "sunlit_gold" else sorrel_profile

        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=base_pt,
            yaw=yaw,
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile,
            flip_u=(idx % 2 == 1),
            meta_tuple=(DOME_CENTER, jitter, warm_boost),
            width_profile=prof,
            min_z=0.0,
        )

    # Reverse add_arched_card downward (-Z) winding so upper burdock & stalk faces point +Z cleanly
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    obj = obj_from_bm("WCT_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Upward-biased dome custom split normals around (0, 0, 0.25)
    apply_dome_normals(me, face_meta, dome_weight=0.76, up_bias=0.70)
    # Root-to-tip & center-to-outer grounding AO in COLOR_0 ("occlusion")
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.55, root_ao=0.48, tip_warm=0.08)
    return obj


def build(sc, col):
    _build_foliage(col)
