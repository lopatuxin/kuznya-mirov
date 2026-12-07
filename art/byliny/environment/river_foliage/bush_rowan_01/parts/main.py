# Wild Slavic riverbank viburnum / rowan berry shrub (`bush_rowan_01`) for Byliny:
# - BRW_stems: 8 gnarled 4-sided viburnum/rowan canes grounded at Z = 0.0 + 4 cleft/rear twigs
#   via `add_curved_branch` (344 tris), lifted COLOR_0 ("occlusion") via `apply_stem_occlusion_vcol`.
# - BRW_foliage: 238 sculpted 6-triangle trimmed diamond sprig cards via `add_sprig_card`
#   (1,428 tris; total 1,772 <= 1,800) spanning 7 cohesive LOBES + stem-corridor bridges +
#   360-deg leafy green lower skirt (`dense_low` keeps lower skirt berry-free green) + balanced
#   crimson-berry upper/outer crown sprigs (`mid_green`, `sunlit_gold`, `airy_outer`), with
#   per-lobe dome custom split normals (`apply_dome_normals`) and macro interior AO
#   (`apply_shrub_occlusion_vcol`).

import math
import random
import bmesh
from mathutils import Vector


STEM_SEED = 5309
FOLIAGE_SEED = 8731


def _build_stems(col):
    """Build BRW_stems: 8 gnarled multi-stem viburnum/rowan canes grounded at Z = 0.0
    + 4 cleft/rear forked twigs via foliage_kit.add_curved_branch (344 tris, 4 sides)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 4 tall gnarled main canes (5 control points -> 38 tris each = 152 tris)
    tall_stems = [
        # 1. Primary central crown cane -> center_top
        (
            [(-0.01, 0.01, 0.0), (0.04, 0.03, 0.30), (-0.02, 0.05, 0.64), (0.04, 0.02, 0.96), (0.02, 0.04, 1.26)],
            [0.020, 0.016, 0.012, 0.008, 0.005],
        ),
        # 2. Left upper crooked cane arching through left cleft -> left_upper
        (
            [(-0.04, 0.01, 0.0), (-0.13, 0.02, 0.22), (-0.28, 0.00, 0.42), (-0.43, 0.06, 0.60), (-0.58, 0.07, 0.76)],
            [0.019, 0.015, 0.011, 0.008, 0.005],
        ),
        # 3. Right upper crooked cane arching through right cleft -> right_upper
        (
            [(0.04, 0.02, 0.0), (0.14, 0.03, 0.23), (0.29, 0.02, 0.44), (0.44, 0.08, 0.62), (0.58, 0.09, 0.78)],
            [0.019, 0.015, 0.011, 0.008, 0.005],
        ),
        # 4. Rear arching cane -> skirt_back
        (
            [(-0.01, 0.05, 0.0), (-0.04, 0.15, 0.15), (0.01, 0.26, 0.25), (-0.03, 0.37, 0.28), (-0.02, 0.47, 0.26)],
            [0.018, 0.014, 0.011, 0.008, 0.005],
        ),
    ]

    # 4 mid/skirt curved canes (4 control points -> 30 tris each = 120 tris)
    mid_stems = [
        # 5. Companion central-left cane -> center_mid / center_top
        (
            [(-0.03, -0.02, 0.0), (-0.08, -0.06, 0.31), (-0.02, -0.03, 0.64), (-0.06, 0.01, 0.96)],
            [0.017, 0.013, 0.009, 0.005],
        ),
        # 6. Lower left skirt arching cane -> skirt_left
        (
            [(-0.06, -0.04, 0.0), (-0.18, -0.13, 0.13), (-0.33, -0.22, 0.21), (-0.45, -0.29, 0.19)],
            [0.016, 0.012, 0.008, 0.005],
        ),
        # 7. Lower right skirt arching cane -> skirt_right
        (
            [(0.06, -0.04, 0.0), (0.19, -0.12, 0.14), (0.35, -0.21, 0.22), (0.47, -0.27, 0.20)],
            [0.016, 0.012, 0.008, 0.005],
        ),
        # 8. Front-mid curving cane -> center_mid
        (
            [(0.02, -0.05, 0.0), (0.05, -0.14, 0.22), (0.01, -0.18, 0.42), (0.03, -0.13, 0.60)],
            [0.015, 0.011, 0.008, 0.005],
        ),
    ]

    # 2 visible cleft forked twigs anchored inside left/right upper canes (3 points -> 22 tris each = 44 tris)
    cleft_twigs = [
        (
            [(-0.24, 0.01, 0.37), (-0.36, -0.04, 0.53), (-0.50, -0.05, 0.70)],
            [0.010, 0.008, 0.005],
        ),
        (
            [(0.25, 0.02, 0.39), (0.37, -0.02, 0.56), (0.51, -0.01, 0.73)],
            [0.010, 0.008, 0.005],
        ),
    ]

    # 2 rear flanking twigs anchored inside rear cane (2 points -> 14 tris each = 28 tris)
    rear_twigs = [
        (
            [(0.00, 0.25, 0.24), (-0.25, 0.36, 0.28)],
            [0.009, 0.005],
        ),
        (
            [(0.00, 0.25, 0.24), (0.25, 0.37, 0.29)],
            [0.009, 0.005],
        ),
    ]

    for pts, radii in tall_stems + mid_stems:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.0)
    for pts, radii in cleft_twigs + rear_twigs:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.6, v_start=0.5)

    obj = obj_from_bm("BRW_stems", bm, col, materials=[M("bark")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    apply_stem_occlusion_vcol(me, z_top=1.05, min_val=0.86)
    return obj


def _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad):
    """Map unit sphere direction (ux, uy, uz) and shell radius `rad` into world position
    inside each cohesive viburnum/rowan lobe, matching ref/front.png silhouette notches
    while preserving lush 360-deg volume from ref/top3q.png."""
    px = ux * rx * rad
    py = uy * ry * rad
    pz = uz * rz * rad

    if lobe_name == "center_top":
        taper = 1.0 - 0.34 * max(0.0, uz) ** 1.25
        px = px * taper + 0.02
        if uz < 0.12:
            px *= 0.80
        py = py * (1.0 - 0.16 * max(0.0, uz))
        pz = pz * 0.94 + 0.01
    elif lobe_name == "center_mid":
        px *= 0.90
        py *= 0.96
    elif lobe_name == "left_upper":
        px = px * 0.82 - 0.025 - 0.02 * uz
        if ux > 0.0 and uz > -0.05:
            px *= 0.56
            pz -= 0.06
        py *= 0.90
        pz = pz * 0.86
    elif lobe_name == "right_upper":
        px = px * 0.82 + 0.025 + 0.02 * uz
        if ux < 0.0 and uz > -0.05:
            px *= 0.54
            pz -= 0.06
        py *= 0.90
        pz = pz * 0.86
    elif lobe_name == "skirt_left":
        if uz > 0.0:
            px *= 0.78
            py *= 0.88
            pz *= 0.80
        else:
            px *= 0.90
            py *= 1.06
            pz *= 0.96
        px += 0.03
    elif lobe_name == "skirt_right":
        if uz > 0.0:
            px *= 0.78
            py *= 0.88
            pz *= 0.76
        else:
            px *= 0.98
            px += 0.04
            py *= 1.06
            pz *= 0.96
    elif lobe_name == "skirt_back":
        if uz > 0.0:
            px *= 0.90
            py *= 1.00
        else:
            px *= 0.94
            py *= 1.12
            pz *= 0.96

    return c_vec + Vector((px, py, pz))


def _build_foliage(col):
    """Build BRW_foliage: 238 sculpted 6-tri trimmed diamond sprig cards (1,428 tris) via
    foliage_kit.add_sprig_card, with per-lobe dome custom split normals and macro interior AO."""
    rng = random.Random(FOLIAGE_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    lobe_by_name = {name: (Vector(c), (rx, ry, rz)) for name, c, rx, ry, rz in LOBES}

    # 30 + 28 + 26 + 26 + 26 + 26 + 28 = 190 main lobe sprigs
    # Lower skirts stay purely lush green (`dense_low` has no berries); upper/outer crowns
    # carry balanced ruby-crimson berry clusters (`mid_green`, `sunlit_gold`) & delicate tips (`airy_outer`).
    lobe_cfg = {
        "center_top": {
            "count": 30,
            "core_frac": 0.28,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.42, 0.82),
            "grow_z": 0.72,
            "tiles_low":  [("dense_low", 0.45), ("mid_green", 0.55)],
            "tiles_high": [("mid_green", 0.42), ("sunlit_gold", 0.34), ("airy_outer", 0.24)],
        },
        "center_mid": {
            "count": 28,
            "core_frac": 0.34,
            "len_range": (0.37, 0.47),
            "wid_range": (0.30, 0.39),
            "r_shell": (0.38, 0.82),
            "grow_z": 0.34,
            "tiles_low":  [("dense_low", 0.82), ("mid_green", 0.18)],
            "tiles_high": [("dense_low", 0.38), ("mid_green", 0.42), ("sunlit_gold", 0.20)],
        },
        "left_upper": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.48,
            "tiles_low":  [("dense_low", 0.42), ("mid_green", 0.58)],
            "tiles_high": [("mid_green", 0.40), ("sunlit_gold", 0.36), ("airy_outer", 0.24)],
        },
        "right_upper": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.48,
            "tiles_low":  [("dense_low", 0.42), ("mid_green", 0.58)],
            "tiles_high": [("mid_green", 0.40), ("sunlit_gold", 0.36), ("airy_outer", 0.24)],
        },
        "skirt_left": {
            "count": 26,
            "core_frac": 0.30,
            "len_range": (0.36, 0.45),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.36, 0.76),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 1.00)],
            "tiles_high": [("dense_low", 0.90), ("airy_outer", 0.10)],
        },
        "skirt_right": {
            "count": 26,
            "core_frac": 0.30,
            "len_range": (0.36, 0.45),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.36, 0.76),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 1.00)],
            "tiles_high": [("dense_low", 0.90), ("airy_outer", 0.10)],
        },
        "skirt_back": {
            "count": 28,
            "core_frac": 0.30,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.38, 0.78),
            "grow_z": -0.15,
            "tiles_low":  [("dense_low", 1.00)],
            "tiles_high": [("dense_low", 0.88), ("airy_outer", 0.12)],
        },
    }

    face_meta = []
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    # -------------------------------------------------------------------------
    # 1. Main 7 billowing lobes (190 sprigs)
    # -------------------------------------------------------------------------
    for lobe_name, center_xyz, rx, ry, rz in LOBES:
        cfg = lobe_cfg[lobe_name]
        c_vec = Vector(center_xyz)
        count = cfg["count"]
        n_core = max(4, int(round(count * cfg["core_frac"])))
        is_skirt = lobe_name.startswith("skirt")

        for idx in range(count):
            is_core = idx < n_core
            sub_n = n_core if is_core else (count - n_core)
            sub_i = idx if is_core else (idx - n_core)

            if is_skirt:
                uz = 0.78 - 1.72 * (sub_i + 0.5) / sub_n
            else:
                uz = 0.94 - 1.80 * (sub_i + 0.5) / sub_n
            uz = max(-0.94, min(0.96, uz + rng.uniform(-0.08, 0.08)))
            r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
            theta = sub_i * golden_angle + rng.uniform(-0.30, 0.30)
            ux = r_xy * math.cos(theta)
            uy = r_xy * math.sin(theta)

            if is_core:
                rad = rng.uniform(0.08, 0.40)
            else:
                r0, r1 = cfg["r_shell"]
                rad = rng.uniform(r0, r1)

            center_pt = _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad)

            out_dir = Vector((ux / rx, uy / ry, uz / rz))
            out_dir = out_dir.normalized() if out_dir.length > 1e-5 else Vector((0.0, 0.0, 1.0))

            is_feathery = (not is_core) and (idx % 4 == 0) and (uz > -0.15)
            nz_floor = 0.20 if is_feathery else 0.30
            up_z_bias = 0.44 if is_feathery else 0.62

            up_target = Vector((
                out_dir.x * 0.66 + rng.uniform(-0.15, 0.15),
                out_dir.y * 0.66 + rng.uniform(-0.15, 0.15),
                max(out_dir.z, -0.10) * 0.44 + up_z_bias + rng.uniform(-0.08, 0.10),
            )).normalized()

            grow_hint = Vector((
                out_dir.x * 0.68 + rng.uniform(-0.35, 0.35),
                out_dir.y * 0.68 + rng.uniform(-0.35, 0.35),
                cfg["grow_z"] + rng.uniform(-0.25, 0.25),
            ))
            if lobe_name == "left_upper":
                grow_hint += Vector((-0.46, 0.0, 0.18))
            elif lobe_name == "right_upper":
                grow_hint += Vector((0.46, 0.0, 0.18))
            elif lobe_name == "skirt_left":
                grow_hint += Vector((-0.38, -0.24, -0.22))
            elif lobe_name == "skirt_right":
                grow_hint += Vector((0.40, -0.24, -0.22))
            elif lobe_name == "skirt_back":
                grow_hint += Vector((0.0, 0.42, -0.20))
            grow_hint.normalize()

            length = rng.uniform(*cfg["len_range"])
            width = rng.uniform(*cfg["wid_range"])
            if is_core:
                length *= 0.96
                width *= 1.04

            arch = rng.uniform(0.05, 0.11)
            droop = rng.uniform(0.07, 0.17) if is_skirt else rng.uniform(0.04, 0.11)
            cup_sign = 1.0 if (idx % 2 == 0) else -0.82
            cup = cup_sign * rng.uniform(0.12, 0.18)
            twist = rng.uniform(-0.22, 0.22)

            is_upper_outer = (not is_core) and (uz > 0.16 or center_pt.z > 0.92)
            tile_name = pick_weighted(rng, cfg["tiles_high"] if is_upper_outer else cfg["tiles_low"])
            flip_u = (idx % 2 == 1)
            card_min_z = 0.015 if is_skirt else 0.045

            if is_skirt and (not is_core) and uz < -0.22:
                center_pt.z = max(0.045, min(center_pt.z, 0.11))

            meta = (c_vec, (rx, ry, rz), rng.uniform(0.90, 1.08), tile_name == "sunlit_gold")
            add_sprig_card(
                bm, uv_layer, face_meta, ATLAS_TILES,
                center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                tile_name, flip_u, meta,
                min_z=card_min_z, min_nz_floor=nz_floor,
            )

    # -------------------------------------------------------------------------
    # 2. Stem-corridor bridges & 360-deg leafy green ground-flank cards (36 sprigs)
    # -------------------------------------------------------------------------
    macro_c = Vector((0.0, 0.02, 0.48))
    macro_r = (0.60, 0.58, 0.48)

    bridge_specs = [
        # Left cleft stem-corridor bridges (6): center_mid <-> left_upper / skirt_left
        ((-0.24, -0.06, 0.48), (-0.45, -0.35, 0.82), (-0.75, -0.15, 0.48), 0.39, 0.34, "dense_low"),
        ((-0.36,  0.04, 0.54), (-0.52, -0.25, 0.80), (-0.82,  0.10, 0.42), 0.38, 0.33, "mid_green"),
        ((-0.28,  0.14, 0.50), (-0.48,  0.35, 0.78), (-0.72,  0.40, 0.40), 0.40, 0.34, "dense_low"),
        ((-0.38, -0.14, 0.40), (-0.55, -0.35, 0.75), (-0.80, -0.30, 0.08), 0.40, 0.35, "dense_low"),
        ((-0.22, -0.18, 0.36), (-0.38, -0.52, 0.76), (-0.65, -0.45, 0.14), 0.38, 0.33, "dense_low"),
        ((-0.38,  0.18, 0.58), (-0.50,  0.38, 0.78), (-0.75,  0.32, 0.46), 0.37, 0.32, "mid_green"),

        # Right cleft stem-corridor bridges (6): center_mid <-> right_upper / skirt_right
        (( 0.25, -0.05, 0.50), ( 0.45, -0.35, 0.82), ( 0.75, -0.12, 0.48), 0.39, 0.34, "dense_low"),
        (( 0.37,  0.06, 0.56), ( 0.52, -0.22, 0.80), ( 0.82,  0.12, 0.42), 0.38, 0.33, "mid_green"),
        (( 0.28,  0.16, 0.52), ( 0.48,  0.35, 0.78), ( 0.72,  0.40, 0.40), 0.40, 0.34, "dense_low"),
        (( 0.39, -0.12, 0.42), ( 0.55, -0.35, 0.75), ( 0.80, -0.28, 0.08), 0.40, 0.35, "dense_low"),
        (( 0.23, -0.16, 0.38), ( 0.38, -0.52, 0.76), ( 0.65, -0.42, 0.14), 0.38, 0.33, "dense_low"),
        (( 0.38,  0.20, 0.60), ( 0.50,  0.38, 0.78), ( 0.75,  0.32, 0.46), 0.37, 0.32, "mid_green"),

        # Center-mid to center-top collar bridges (4)
        ((-0.14, -0.14, 0.78), (-0.32, -0.48, 0.82), (-0.45, -0.35, 0.72), 0.38, 0.33, "mid_green"),
        (( 0.14, -0.12, 0.80), ( 0.32, -0.48, 0.82), ( 0.45, -0.30, 0.72), 0.38, 0.33, "mid_green"),
        ((-0.14,  0.18, 0.78), (-0.32,  0.48, 0.82), (-0.40,  0.42, 0.68), 0.38, 0.33, "dense_low"),
        (( 0.15,  0.18, 0.80), ( 0.32,  0.48, 0.82), ( 0.40,  0.42, 0.68), 0.38, 0.33, "mid_green"),

        # Rear stem-corridor bridges (8): center_mid/upper flanks <-> skirt_back
        (( 0.00,  0.22, 0.42), ( 0.00,  0.52, 0.85), ( 0.00,  0.86, 0.30), 0.42, 0.36, "dense_low"),
        ((-0.18,  0.24, 0.40), (-0.34,  0.52, 0.78), (-0.48,  0.78, 0.25), 0.41, 0.35, "dense_low"),
        (( 0.18,  0.24, 0.40), ( 0.34,  0.52, 0.78), ( 0.48,  0.78, 0.25), 0.41, 0.35, "dense_low"),
        ((-0.34,  0.28, 0.48), (-0.52,  0.46, 0.72), (-0.68,  0.58, 0.30), 0.40, 0.34, "mid_green"),
        (( 0.34,  0.28, 0.50), ( 0.52,  0.46, 0.72), ( 0.68,  0.58, 0.30), 0.40, 0.34, "mid_green"),
        (( 0.04,  0.37, 0.54), ( 0.08,  0.52, 0.85), ( 0.12,  0.80, 0.42), 0.40, 0.35, "mid_green"),
        ((-0.24,  0.36, 0.34), (-0.42,  0.56, 0.71), (-0.55,  0.72, -0.10), 0.40, 0.35, "dense_low"),
        (( 0.24,  0.36, 0.34), ( 0.42,  0.56, 0.71), ( 0.55,  0.72, -0.10), 0.40, 0.35, "dense_low"),

        # Low front-base tuck cards (4): pure leafy green base skirt (Z = 0.015..0.18)
        ((-0.20, -0.26, 0.11), (-0.32, -0.52, 0.79), (-0.52, -0.78, -0.22), 0.38, 0.33, "dense_low"),
        (( 0.20, -0.26, 0.11), ( 0.32, -0.52, 0.79), ( 0.52, -0.78, -0.22), 0.38, 0.33, "dense_low"),
        ((-0.08, -0.38, 0.12), (-0.15, -0.56, 0.81), (-0.25, -0.88, -0.18), 0.38, 0.33, "dense_low"),
        (( 0.10, -0.36, 0.14), ( 0.18, -0.56, 0.81), ( 0.28, -0.86, -0.14), 0.38, 0.33, "dense_low"),

        # Low side-flank ground perimeter cards (4): pure leafy green left/right skirts
        ((-0.52,  0.00, 0.12), (-0.64,  0.00, 0.77), (-0.92, -0.10, -0.24), 0.40, 0.35, "dense_low"),
        ((-0.48,  0.22, 0.12), (-0.58,  0.32, 0.75), (-0.82,  0.42, -0.24), 0.40, 0.35, "dense_low"),
        (( 0.56,  0.00, 0.12), ( 0.64,  0.00, 0.77), ( 0.92, -0.10, -0.24), 0.40, 0.35, "dense_low"),
        (( 0.52,  0.22, 0.12), ( 0.58,  0.32, 0.75), ( 0.82,  0.42, -0.24), 0.40, 0.35, "dense_low"),

        # Low rear ground-draping skirt cards (4): pure leafy green rear skirt flush on ground
        ((-0.26,  0.56, 0.09), (-0.36,  0.56, 0.74), (-0.48,  0.80, -0.28), 0.40, 0.35, "dense_low"),
        (( 0.26,  0.56, 0.09), ( 0.36,  0.56, 0.74), ( 0.48,  0.80, -0.28), 0.40, 0.35, "dense_low"),
        ((-0.06,  0.68, 0.08), (-0.08,  0.60, 0.79), (-0.12,  0.90, -0.30), 0.42, 0.36, "dense_low"),
        (( 0.08,  0.65, 0.10), ( 0.12,  0.60, 0.79), ( 0.18,  0.88, -0.26), 0.40, 0.35, "dense_low"),
    ]

    for b_idx, (pos, up_v, grow_v, l_val, w_val, tile) in enumerate(bridge_specs):
        p = Vector(pos)
        is_low = p.z < 0.20
        meta = (macro_c, macro_r, rng.uniform(0.90, 1.06), tile == "sunlit_gold")
        add_sprig_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            p,
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            rng.uniform(0.05, 0.10),
            rng.uniform(0.08, 0.16) if is_low else rng.uniform(0.04, 0.10),
            (1.0 if b_idx % 2 == 0 else -0.82) * rng.uniform(0.12, 0.17),
            rng.uniform(-0.18, 0.18),
            tile,
            b_idx % 2 == 1,
            meta,
            min_z=0.015 if is_low else 0.04,
            min_nz_floor=0.28,
        )

    # -------------------------------------------------------------------------
    # 3. Feathery outward crown & apex berry-tip shoots (12 sprigs)
    # -------------------------------------------------------------------------
    ct_c, ct_r = lobe_by_name["center_top"]
    lu_c, lu_r = lobe_by_name["left_upper"]
    ru_c, ru_r = lobe_by_name["right_upper"]

    crown_shoots = [
        # center_top rounded lush apex & upper flank shoots (4) -> tapers cleanly to Z ~ 1.51..1.52 m
        (ct_c, ct_r, ( 0.03, -0.01, 1.42), ( 0.10, -0.40, 0.91), ( 0.05,  0.04, 0.99), 0.30, 0.20, "sunlit_gold"),
        (ct_c, ct_r, (-0.06,  0.05, 1.35), (-0.26,  0.34, 0.90), (-0.28,  0.18, 0.93), 0.31, 0.22, "airy_outer"),
        (ct_c, ct_r, ( 0.16,  0.06, 1.29), ( 0.38,  0.32, 0.86), ( 0.46,  0.22, 0.85), 0.32, 0.23, "sunlit_gold"),
        (ct_c, ct_r, (-0.12, -0.06, 1.25), (-0.40, -0.34, 0.85), (-0.46, -0.18, 0.84), 0.31, 0.23, "airy_outer"),

        # left_upper outward berry shoots (4) -> fills outer-left flank to X ~ -0.88, Z ~ 0.68..0.98
        (lu_c, lu_r, (-0.67,  0.02, 0.89), (-0.48, -0.30, 0.82), (-0.74, -0.08, 0.64), 0.34, 0.26, "sunlit_gold"),
        (lu_c, lu_r, (-0.70,  0.14, 0.81), (-0.54,  0.34, 0.76), (-0.82,  0.22, 0.48), 0.34, 0.26, "airy_outer"),
        (lu_c, lu_r, (-0.63,  0.22, 0.88), (-0.38,  0.46, 0.80), (-0.62,  0.42, 0.64), 0.33, 0.25, "sunlit_gold"),
        (lu_c, lu_r, (-0.68, -0.06, 0.68), (-0.60, -0.34, 0.72), (-0.86, -0.22, 0.32), 0.33, 0.25, "airy_outer"),

        # right_upper outward berry shoots (4) -> fills outer-right flank to X ~ +0.89, Z ~ 0.70..1.00
        (ru_c, ru_r, ( 0.67,  0.04, 0.91), ( 0.48, -0.30, 0.82), ( 0.74, -0.06, 0.64), 0.34, 0.26, "sunlit_gold"),
        (ru_c, ru_r, ( 0.70,  0.16, 0.83), ( 0.54,  0.34, 0.76), ( 0.82,  0.24, 0.48), 0.34, 0.26, "airy_outer"),
        (ru_c, ru_r, ( 0.64,  0.26, 0.92), ( 0.34,  0.42, 0.84), ( 0.62,  0.42, 0.64), 0.33, 0.25, "sunlit_gold"),
        (ru_c, ru_r, ( 0.68, -0.04, 0.70), ( 0.60, -0.32, 0.72), ( 0.86, -0.20, 0.32), 0.33, 0.25, "airy_outer"),
    ]

    for s_idx, (lc, lr, pos, up_v, grow_v, l_val, w_val, tile) in enumerate(crown_shoots):
        meta = (lc, lr, 1.04, tile == "sunlit_gold")
        add_sprig_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            Vector(pos),
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            0.06,
            0.05,
            (1.0 if s_idx % 2 == 0 else -0.85) * 0.14,
            0.12 if s_idx % 2 == 0 else -0.12,
            tile,
            s_idx % 2 == 1,
            meta,
            anchor_frac=0.38,
            min_z=0.10,
            min_nz_floor=0.20,
        )

    obj = obj_from_bm("BRW_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Per-lobe spherical/dome transferred custom split normals & macro interior AO COLOR_0
    apply_dome_normals(me, face_meta, dome_weight=0.72, up_bias=0.50)
    apply_shrub_occlusion_vcol(
        me, face_meta, TOTAL_H,
        bush_core=(0.0, 0.0, 0.38), core_rad=0.86, min_ao=0.46, low_z_cut=0.22,
    )
    return obj


def build(sc, col):
    _build_stems(col)
    _build_foliage(col)
