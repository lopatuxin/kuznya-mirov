# Low spreading Slavic early-autumn riverbank shrub (`bush_autumn_01`) for Byliny:
# - BAU_stems: 8 gnarled 4-sided woodland canes grounded at Z = 0.0 + 4 cleft/rear forked twigs
#   via foliage_kit.add_curved_branch (344 tris), zero non-manifold edges, lifted COLOR_0 occlusion.
# - BAU_foliage: 238 sculpted 6-tri trimmed diamond sprig cards via foliage_kit.add_sprig_card
#   (1,428 tris; total 1,772 <= 1,800 tris) across 7 wide low-spreading LOBES + stem-corridor
#   bridges + 360-deg olive-green ground skirts transitioning organically into warm amber-gold
#   and copper-russet upper crown shoots, with per-lobe dome normals & COLOR_0 occlusion.

import math
import random
import bmesh
from mathutils import Vector

STEM_SEED = 5309
FOLIAGE_SEED = 8741


def _build_stems(col):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 4 tall gnarled main canes (5 control points = 4 spans -> 38 tris each = 152 tris)
    tall_stems = [
        # 1. Primary crooked central crown cane arching gently right & slightly rear into center_top
        (
            [(0.01, 0.01, 0.0), (0.06, 0.04, 0.25), (0.11, 0.06, 0.54), (0.05, 0.10, 0.82), (-0.02, 0.10, 1.13)],
            [0.019, 0.015, 0.012, 0.008, 0.005],
        ),
        # 2. Left upper crooked cane arching naturally into left_upper
        (
            [(-0.04, 0.01, 0.0), (-0.11, 0.03, 0.20), (-0.23, 0.02, 0.39), (-0.36, 0.08, 0.56), (-0.49, 0.10, 0.71)],
            [0.018, 0.014, 0.011, 0.008, 0.005],
        ),
        # 3. Right upper crooked cane arching visibly through the right cleft into right_upper
        (
            [(0.04, 0.02, 0.0), (0.13, 0.04, 0.19), (0.26, 0.04, 0.37), (0.39, 0.09, 0.52), (0.50, 0.12, 0.65)],
            [0.018, 0.014, 0.011, 0.008, 0.005],
        ),
        # 4. Rear arching cane -> skirt_back (grounded low at Z = 0.23..0.25)
        (
            [(-0.01, 0.05, 0.0), (-0.04, 0.14, 0.13), (0.01, 0.25, 0.22), (-0.03, 0.35, 0.25), (-0.01, 0.45, 0.23)],
            [0.017, 0.014, 0.011, 0.008, 0.005],
        ),
    ]

    # 4 mid/skirt curved canes (4 control points = 3 spans -> 30 tris each = 120 tris)
    mid_stems = [
        # 5. Companion central-left sinuous cane curving forward-up into center_mid / center_top
        (
            [(-0.03, -0.02, 0.0), (-0.06, -0.08, 0.26), (0.01, -0.10, 0.54), (-0.08, -0.08, 0.85)],
            [0.016, 0.013, 0.009, 0.005],
        ),
        # 6. Lower-left spreading skirt cane -> skirt_left
        (
            [(-0.05, -0.03, 0.0), (-0.17, -0.12, 0.11), (-0.31, -0.22, 0.19), (-0.45, -0.29, 0.17)],
            [0.015, 0.012, 0.008, 0.005],
        ),
        # 7. Lower-right spreading skirt cane -> skirt_right
        (
            [(0.05, -0.03, 0.0), (0.18, -0.11, 0.12), (0.33, -0.21, 0.20), (0.47, -0.27, 0.18)],
            [0.015, 0.012, 0.008, 0.005],
        ),
        # 8. Front-mid curving cane -> center_mid
        (
            [(0.02, -0.04, 0.0), (0.05, -0.14, 0.19), (0.00, -0.18, 0.36), (0.04, -0.14, 0.52)],
            [0.014, 0.011, 0.008, 0.005],
        ),
    ]

    # 2 visible cleft forked twigs rooted directly on canes 2 & 3 (3 pts -> 22 tris each = 44 tris)
    cleft_twigs = [
        # Fork 1: left cleft V-fork branching crisply off left_upper cane
        (
            [(-0.22, 0.02, 0.37), (-0.30, -0.06, 0.53), (-0.41, -0.08, 0.68)],
            [0.010, 0.008, 0.005],
        ),
        # Fork 2: right cleft V-fork branching crisply off right_upper cane (no coplanar side)
        (
            [(0.24, 0.04, 0.35), (0.30, -0.05, 0.52), (0.37, -0.04, 0.68)],
            [0.010, 0.008, 0.005],
        ),
    ]

    # 2 rear flanking twigs rooted directly on rear cane 4 (2 pts -> 14 tris each = 28 tris)
    rear_twigs = [
        (
            [(0.01, 0.25, 0.22), (-0.25, 0.35, 0.25)],
            [0.009, 0.005],
        ),
        (
            [(0.01, 0.25, 0.22), (0.26, 0.36, 0.26)],
            [0.009, 0.005],
        ),
    ]

    for pts, radii in tall_stems + mid_stems:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.0)
    for pts, radii in cleft_twigs + rear_twigs:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.6, v_start=0.5)

    obj = obj_from_bm("BAU_stems", bm, col, materials=[M("bark")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    apply_stem_occlusion_vcol(me, z_top=0.90, min_val=0.86)
    return obj


def _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad):
    """Map unit-sphere direction and shell radius into world coordinates matching the
    low-spreading asymmetric autumn riverbank silhouette in ref/front.png and ref/top3q.png."""
    px = ux * rx * rad
    py = uy * ry * rad
    pz = uz * rz * rad

    if lobe_name == "center_top":
        # Broad 360-deg rounded copper-amber dome (full front-to-back in Y too, no flat side profile)
        taper = 1.0 - 0.24 * max(0.0, uz) ** 1.35
        if ux > 0.0:
            px = px * 1.16 * taper + 0.05 * max(0.0, 1.0 - abs(uz))
            if uz < -0.20:
                px *= 0.80
                pz += 0.02
        else:
            px = px * 1.06 * taper - 0.02 * max(0.0, 1.0 - abs(uz))
        py = py * 1.22 * (1.0 - 0.16 * max(0.0, uz))
        pz = pz * 0.88 + 0.01
    elif lobe_name == "center_mid":
        px *= 0.90
        py *= 1.14
        pz *= 0.94
    elif lobe_name == "left_upper":
        # Full warm golden-amber left flank with generous 3D Y fullness
        if ux < 0.0:
            px = px * 0.72
        else:
            px = px * 0.86
        if uz > 0.15:
            pz = pz * 1.08 + 0.02
        else:
            pz = pz * 0.92
        py *= 1.16
    elif lobe_name == "right_upper":
        # Slightly lower, distinct copper-amber right flank with generous 3D Y fullness
        if ux > 0.0:
            px = px * 0.84 + 0.02
        else:
            px = px * 0.72
            if uz > 0.05:
                pz -= 0.02
        py *= 1.16
        pz = pz * 0.94
    elif lobe_name == "skirt_left":
        # Wide low-spreading olive-green left skirt (widest band of the shrub)
        if uz > 0.0:
            px *= 0.96
            py *= 1.06
        else:
            px *= 1.00
            py *= 1.14
            pz *= 0.94
        if uy < 0.0:
            py *= 1.08
    elif lobe_name == "skirt_right":
        # Wide low-spreading olive-green right skirt draping slightly fuller down-right
        if uz > 0.0:
            px *= 0.96
            py *= 1.06
        else:
            px *= 1.00
            py *= 1.14
            pz *= 0.96
        if uy < 0.0:
            py *= 1.08
    elif lobe_name == "skirt_back":
        # Full 360-deg low ground-draping olive-green back skirt
        if uz > 0.0:
            px *= 0.94
            py *= 1.04
        else:
            px *= 0.98
            py *= 1.12
            pz *= 0.94

    return c_vec + Vector((px, py, pz))


def _build_foliage(col):
    rng = random.Random(FOLIAGE_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    lobe_by_name = {name: (Vector(c), (rx, ry, rz)) for name, c, rx, ry, rz in LOBES}

    # 34 + 26 + 26 + 24 + 25 + 25 + 26 = 186 main lobe sprig cards
    # Autumn color gradient: mossy-olive lower skirts (dense_low) -> warm olive-amber mid
    # (mid_green / airy_outer) -> rich amber-gold & copper-russet upper crown (sunlit_gold).
    lobe_cfg = {
        "center_top": {
            "count": 34,
            "core_frac": 0.26,
            "len_range": (0.34, 0.43),
            "wid_range": (0.28, 0.36),
            "r_shell": (0.42, 0.82),
            "grow_z": 0.68,
            "tiles_low":  [("mid_green", 0.36), ("airy_outer", 0.28), ("sunlit_gold", 0.36)],
            "tiles_high": [("sunlit_gold", 0.64), ("airy_outer", 0.24), ("mid_green", 0.12)],
        },
        "center_mid": {
            "count": 26,
            "core_frac": 0.34,
            "len_range": (0.35, 0.44),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.38, 0.80),
            "grow_z": 0.30,
            "tiles_low":  [("dense_low", 0.62), ("mid_green", 0.38)],
            "tiles_high": [("mid_green", 0.54), ("airy_outer", 0.26), ("sunlit_gold", 0.20)],
        },
        "left_upper": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.34, 0.43),
            "wid_range": (0.28, 0.36),
            "r_shell": (0.40, 0.80),
            "grow_z": 0.48,
            "tiles_low":  [("mid_green", 0.52), ("dense_low", 0.20), ("airy_outer", 0.28)],
            "tiles_high": [("sunlit_gold", 0.42), ("airy_outer", 0.34), ("mid_green", 0.24)],
        },
        "right_upper": {
            "count": 24,
            "core_frac": 0.28,
            "len_range": (0.33, 0.42),
            "wid_range": (0.27, 0.35),
            "r_shell": (0.40, 0.80),
            "grow_z": 0.46,
            "tiles_low":  [("mid_green", 0.46), ("dense_low", 0.18), ("airy_outer", 0.36)],
            "tiles_high": [("sunlit_gold", 0.52), ("airy_outer", 0.28), ("mid_green", 0.20)],
        },
        "skirt_left": {
            "count": 25,
            "core_frac": 0.28,
            "len_range": (0.35, 0.44),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.38, 0.78),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 0.84), ("mid_green", 0.16)],
            "tiles_high": [("dense_low", 0.56), ("mid_green", 0.40), ("airy_outer", 0.04)],
        },
        "skirt_right": {
            "count": 25,
            "core_frac": 0.28,
            "len_range": (0.35, 0.44),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.38, 0.78),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 0.84), ("mid_green", 0.16)],
            "tiles_high": [("dense_low", 0.56), ("mid_green", 0.40), ("airy_outer", 0.04)],
        },
        "skirt_back": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.35, 0.45),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.38, 0.78),
            "grow_z": -0.16,
            "tiles_low":  [("dense_low", 0.82), ("mid_green", 0.18)],
            "tiles_high": [("dense_low", 0.52), ("mid_green", 0.42), ("airy_outer", 0.06)],
        },
    }

    face_meta = []
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    def place_sprig(center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                    tile_name, flip_u, c_vec, radii, sprig_jitter, anchor_frac=0.46,
                    min_z=0.015, min_nz_floor=0.30):
        is_warm = (tile_name == "sunlit_gold")
        add_sprig_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
            tile_name, flip_u, (c_vec, radii, sprig_jitter, is_warm),
            anchor_frac=anchor_frac, min_z=min_z, min_nz_floor=min_nz_floor,
        )

    # 1. Main 7 billowing lobes (186 sprigs)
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
                uz = 0.76 - 1.68 * (sub_i + 0.5) / sub_n
            else:
                uz = 0.94 - 1.78 * (sub_i + 0.5) / sub_n
            uz = max(-0.94, min(0.96, uz + rng.uniform(-0.08, 0.08)))
            r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
            theta = sub_i * golden_angle + rng.uniform(-0.30, 0.30)
            ux = r_xy * math.cos(theta)
            uy = r_xy * math.sin(theta)

            if is_core:
                rad = rng.uniform(0.08, 0.38)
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
                grow_hint += Vector((-0.42, 0.0, 0.22))
            elif lobe_name == "right_upper":
                grow_hint += Vector((0.42, 0.0, 0.20))
            elif lobe_name == "skirt_left":
                grow_hint += Vector((-0.40, -0.22, -0.20))
            elif lobe_name == "skirt_right":
                grow_hint += Vector((0.40, -0.22, -0.20))
            elif lobe_name == "skirt_back":
                grow_hint += Vector((0.0, 0.42, -0.20))
            grow_hint.normalize()

            length = rng.uniform(*cfg["len_range"])
            width = rng.uniform(*cfg["wid_range"])
            if is_core:
                length *= 0.95
                width *= 1.04

            arch = rng.uniform(0.05, 0.11)
            droop = rng.uniform(0.07, 0.17) if is_skirt else rng.uniform(0.04, 0.11)
            cup_sign = 1.0 if (idx % 2 == 0) else -0.82
            cup = cup_sign * rng.uniform(0.12, 0.18)
            twist = rng.uniform(-0.22, 0.22)

            is_upper_outer = (not is_core) and (uz > 0.18 or center_pt.z > 0.78)
            tile_name = pick_weighted(rng, cfg["tiles_high"] if is_upper_outer else cfg["tiles_low"])
            flip_u = (idx % 2 == 1)
            card_min_z = 0.015 if is_skirt else 0.045

            if is_skirt and (not is_core) and uz < -0.22:
                center_pt.z = max(0.045, min(center_pt.z, 0.105))

            place_sprig(
                center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                tile_name, flip_u, c_vec, (rx, ry, rz), rng.uniform(0.90, 1.08),
                min_z=card_min_z, min_nz_floor=nz_floor,
            )

    # 2. Stem-corridor bridges & 360-deg ground-flank cards (38 sprigs)
    macro_c = Vector((0.0, 0.02, 0.42))
    macro_r = (0.58, 0.56, 0.42)

    bridge_specs = [
        # Left cleft/flank bridges (6): center_mid <-> left_upper / skirt_left
        ((-0.24, -0.14, 0.44), (-0.45, -0.38, 0.81), (-0.72, -0.26, 0.44), 0.38, 0.33, "mid_green"),
        ((-0.34,  0.04, 0.48), (-0.52, -0.25, 0.80), (-0.82,  0.10, 0.42), 0.37, 0.32, "mid_green"),
        ((-0.28,  0.24, 0.48), (-0.46,  0.42, 0.78), (-0.68,  0.50, 0.40), 0.39, 0.33, "mid_green"),
        ((-0.38, -0.18, 0.36), (-0.55, -0.38, 0.74), (-0.78, -0.34, 0.08), 0.39, 0.34, "dense_low"),
        ((-0.22, -0.24, 0.32), (-0.38, -0.54, 0.75), (-0.62, -0.50, 0.12), 0.37, 0.32, "dense_low"),
        ((-0.34,  0.28, 0.62), (-0.46,  0.46, 0.76), (-0.68,  0.48, 0.44), 0.37, 0.32, "airy_outer"),

        # Right flank/skirt bridges (6): knit right_upper <-> skirt_right / center_mid
        (( 0.28, -0.16, 0.38), ( 0.45, -0.40, 0.80), ( 0.72, -0.24, 0.30), 0.38, 0.33, "dense_low"),
        (( 0.38,  0.06, 0.44), ( 0.52, -0.22, 0.80), ( 0.82,  0.12, 0.36), 0.37, 0.32, "mid_green"),
        (( 0.30,  0.26, 0.50), ( 0.46,  0.44, 0.77), ( 0.68,  0.50, 0.40), 0.39, 0.33, "mid_green"),
        (( 0.42, -0.18, 0.36), ( 0.55, -0.38, 0.74), ( 0.78, -0.34, 0.08), 0.39, 0.34, "dense_low"),
        (( 0.24, -0.24, 0.32), ( 0.38, -0.54, 0.75), ( 0.62, -0.48, 0.12), 0.37, 0.32, "dense_low"),
        (( 0.58, -0.04, 0.40), ( 0.62, -0.22, 0.75), ( 0.86, -0.12, 0.16), 0.38, 0.33, "mid_green"),

        # Upper crown collar & 360-deg shoulder bridges (6): knit center_top front, back, left & right
        ((-0.24, -0.22, 0.84), (-0.36, -0.46, 0.81), (-0.46, -0.42, 0.72), 0.38, 0.33, "airy_outer"),
        ((-0.22,  0.28, 0.84), (-0.34,  0.48, 0.81), (-0.44,  0.48, 0.70), 0.38, 0.33, "sunlit_gold"),
        (( 0.26, -0.20, 0.88), ( 0.38, -0.44, 0.81), ( 0.48, -0.40, 0.72), 0.38, 0.33, "sunlit_gold"),
        (( 0.26,  0.28, 0.86), ( 0.38,  0.48, 0.79), ( 0.48,  0.46, 0.68), 0.38, 0.33, "sunlit_gold"),
        (( 0.34,  0.04, 0.82), ( 0.48, -0.16, 0.86), ( 0.62,  0.08, 0.68), 0.37, 0.31, "airy_outer"),
        ((-0.04, -0.32, 0.74), (-0.08, -0.56, 0.82), (-0.12, -0.68, 0.58), 0.39, 0.34, "mid_green"),

        # Rear stem-corridor & upper-rear fill bridges (6): full rounded back/side volume
        (( 0.00,  0.28, 0.40), ( 0.00,  0.54, 0.84), ( 0.00,  0.86, 0.28), 0.40, 0.34, "dense_low"),
        ((-0.18,  0.30, 0.38), (-0.32,  0.54, 0.78), (-0.46,  0.78, 0.24), 0.39, 0.34, "dense_low"),
        (( 0.18,  0.30, 0.38), ( 0.32,  0.54, 0.78), ( 0.46,  0.78, 0.24), 0.39, 0.34, "dense_low"),
        ((-0.30,  0.34, 0.52), (-0.46,  0.52, 0.72), (-0.62,  0.64, 0.30), 0.39, 0.34, "mid_green"),
        (( 0.30,  0.34, 0.52), ( 0.46,  0.52, 0.72), ( 0.62,  0.64, 0.30), 0.39, 0.34, "mid_green"),
        (( 0.02,  0.40, 0.62), ( 0.06,  0.54, 0.84), ( 0.08,  0.78, 0.44), 0.40, 0.35, "airy_outer"),

        # Low front-base tuck cards (4): full forward olive-green lower billow framing the canes
        ((-0.28, -0.45, 0.12), (-0.34, -0.56, 0.76), (-0.50, -0.82, -0.20), 0.38, 0.32, "dense_low"),
        (( 0.26, -0.45, 0.10), ( 0.34, -0.56, 0.76), ( 0.50, -0.82, -0.22), 0.38, 0.32, "dense_low"),
        ((-0.12, -0.56, 0.11), (-0.16, -0.60, 0.78), (-0.22, -0.92, -0.20), 0.39, 0.33, "dense_low"),
        (( 0.14, -0.54, 0.11), ( 0.20, -0.60, 0.78), ( 0.24, -0.90, -0.20), 0.39, 0.33, "dense_low"),

        # Low side-flank & outer-waist perimeter cards (6): seal sides 360-deg & fill wide skirt shoulders
        ((-0.58, -0.06, 0.14), (-0.64,  0.00, 0.77), (-0.94, -0.10, -0.22), 0.39, 0.33, "dense_low"),
        ((-0.52,  0.22, 0.13), (-0.58,  0.32, 0.75), (-0.84,  0.42, -0.24), 0.39, 0.33, "dense_low"),
        (( 0.60, -0.06, 0.14), ( 0.64,  0.00, 0.77), ( 0.94, -0.10, -0.22), 0.39, 0.34, "dense_low"),
        (( 0.54,  0.22, 0.13), ( 0.58,  0.32, 0.75), ( 0.84,  0.42, -0.24), 0.39, 0.33, "dense_low"),
        ((-0.62, -0.10, 0.28), (-0.62, -0.18, 0.76), (-0.94, -0.14, -0.14), 0.37, 0.32, "dense_low"),
        (( 0.63, -0.08, 0.28), ( 0.62, -0.18, 0.76), ( 0.94, -0.12, -0.14), 0.37, 0.32, "dense_low"),

        # Low rear ground-draping skirt cards (4): ground skirt_back flush at Z = 0.02..0.10
        ((-0.28,  0.54, 0.09), (-0.36,  0.58, 0.73), (-0.48,  0.82, -0.28), 0.40, 0.34, "dense_low"),
        (( 0.28,  0.54, 0.09), ( 0.36,  0.58, 0.73), ( 0.48,  0.82, -0.28), 0.40, 0.34, "dense_low"),
        ((-0.06,  0.64, 0.08), (-0.08,  0.62, 0.78), (-0.12,  0.92, -0.30), 0.41, 0.35, "dense_low"),
        (( 0.08,  0.62, 0.10), ( 0.12,  0.62, 0.78), ( 0.18,  0.90, -0.26), 0.40, 0.34, "dense_low"),
    ]

    for b_idx, (pos, up_v, grow_v, l_val, w_val, tile) in enumerate(bridge_specs):
        p = Vector(pos)
        is_low = p.z < 0.20
        place_sprig(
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
            macro_c,
            macro_r,
            rng.uniform(0.90, 1.06),
            min_z=0.015 if is_low else 0.04,
            min_nz_floor=0.28,
        )

    # 3. Feathery outward crown & apex shoots (14 sprigs)
    ct_c, ct_r = lobe_by_name["center_top"]
    lu_c, lu_r = lobe_by_name["left_upper"]
    ru_c, ru_r = lobe_by_name["right_upper"]

    crown_shoots = [
        # center_top rounded 360-deg copper-russet & golden apex + front/back/side crown shoulders (6)
        (ct_c, ct_r, ( 0.00,  0.04, 1.20), ( 0.06, -0.24, 0.97), ( 0.10,  0.22, 0.96), 0.33, 0.24, "sunlit_gold"),
        (ct_c, ct_r, (-0.12,  0.12, 1.15), (-0.30,  0.40, 0.86), (-0.42,  0.38, 0.82), 0.34, 0.26, "sunlit_gold"),
        (ct_c, ct_r, ( 0.16,  0.14, 1.13), ( 0.36,  0.42, 0.83), ( 0.46,  0.42, 0.78), 0.34, 0.26, "sunlit_gold"),
        (ct_c, ct_r, (-0.22, -0.16, 1.05), (-0.42, -0.42, 0.80), (-0.54, -0.44, 0.72), 0.35, 0.26, "airy_outer"),
        (ct_c, ct_r, ( 0.28,  0.10, 1.04), ( 0.48,  0.28, 0.83), ( 0.62,  0.28, 0.72), 0.35, 0.26, "sunlit_gold"),
        (ct_c, ct_r, ( 0.12, -0.22, 0.99), ( 0.24, -0.54, 0.80), ( 0.34, -0.66, 0.66), 0.36, 0.27, "sunlit_gold"),

        # left_upper outward-upward amber-copper feathery shoots (4)
        (lu_c, lu_r, (-0.52, -0.10, 0.85), (-0.46, -0.40, 0.80), (-0.66, -0.34, 0.66), 0.34, 0.26, "sunlit_gold"),
        (lu_c, lu_r, (-0.54,  0.22, 0.78), (-0.50,  0.44, 0.74), (-0.72,  0.46, 0.50), 0.33, 0.26, "airy_outer"),
        (lu_c, lu_r, (-0.38,  0.26, 0.88), (-0.32,  0.52, 0.79), (-0.48,  0.56, 0.68), 0.34, 0.26, "sunlit_gold"),
        (lu_c, lu_r, (-0.56, -0.16, 0.68), (-0.56, -0.44, 0.70), (-0.78, -0.42, 0.38), 0.33, 0.26, "airy_outer"),

        # right_upper outward-upward copper-amber feathery shoots (4)
        (ru_c, ru_r, ( 0.54, -0.08, 0.79), ( 0.46, -0.40, 0.80), ( 0.66, -0.32, 0.66), 0.34, 0.26, "sunlit_gold"),
        (ru_c, ru_r, ( 0.54,  0.22, 0.72), ( 0.50,  0.44, 0.74), ( 0.74,  0.46, 0.48), 0.33, 0.26, "airy_outer"),
        (ru_c, ru_r, ( 0.42,  0.26, 0.80), ( 0.34,  0.54, 0.77), ( 0.50,  0.58, 0.64), 0.35, 0.27, "sunlit_gold"),
        (ru_c, ru_r, ( 0.58, -0.14, 0.62), ( 0.56, -0.42, 0.71), ( 0.78, -0.38, 0.32), 0.33, 0.26, "airy_outer"),
    ]

    for s_idx, (lc, lr, pos, up_v, grow_v, l_val, w_val, tile) in enumerate(crown_shoots):
        place_sprig(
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
            lc,
            lr,
            1.04,
            anchor_frac=0.38,
            min_z=0.10,
            min_nz_floor=0.20,
        )

    obj = obj_from_bm("BAU_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    apply_dome_normals(me, face_meta, dome_weight=0.72, up_bias=0.50)
    apply_shrub_occlusion_vcol(me, face_meta, TOTAL_H, bush_core=(0.0, 0.0, 0.32), core_rad=0.80)
    return obj


def build(sc, col):
    _build_stems(col)
    _build_foliage(col)
