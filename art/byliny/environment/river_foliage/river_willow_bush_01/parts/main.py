# Wild Slavic riverbank osier willow shrub (`river_willow_bush_01`) for Byliny:
# - RWB_stems: 9 slender upward-then-arching 4-sided willow canes grounded at Z = 0.0
#   with full 3D fountain spread + 4 forked cleft/rear twigs (366 tris, zero non-manifold edges,
#   lifted occlusion vcol).
# - RWB_foliage: 236 sculpted 6-tri trimmed diamond willow sprig cards (1,416 tris; total 1,782 <= 1,800)
#   spanning 7 cascading LOBES + 360-deg upper/lower fountain volume + stem-corridor bridges
#   + weeping ground-draping skirt + overarching feathery crown shoots, with per-lobe dome normals
#   and COLOR_0 occlusion.

import math
import random
import bmesh
from mathutils import Vector


STEM_SEED = 5309
FOLIAGE_SEED = 8741


def _build_stems(col):
    """Build RWB_stems: 9 slender multi-stem willow canes grounded flush at Z = 0.0
    rising in a tight vase bundle and arching smoothly outward in 360 deg + 4 cleft/rear twigs (366 tris)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 4 tall 4-span parabolic arching willow canes (5 pts -> 38 tris each = 152 tris)
    tall_stems = [
        # 1. Primary central crown cane -> center_top
        (
            [(-0.01, 0.01, 0.0), (0.03, 0.03, 0.38), (-0.03, 0.06, 0.80), (0.04, 0.05, 1.22), (0.02, 0.04, 1.56)],
            [0.023, 0.019, 0.014, 0.009, 0.005],
        ),
        # 2. Left upper parabolic sweeping cane arching through visible left cleft -> left_upper
        (
            [(-0.04, 0.01, 0.0), (-0.11, 0.02, 0.36), (-0.27, 0.03, 0.72), (-0.48, 0.05, 0.98), (-0.68, 0.06, 1.08)],
            [0.022, 0.018, 0.014, 0.009, 0.005],
        ),
        # 3. Right upper parabolic sweeping cane arching through visible right cleft -> right_upper
        (
            [(0.04, 0.02, 0.0), (0.12, 0.03, 0.36), (0.29, 0.05, 0.71), (0.50, 0.08, 0.96), (0.70, 0.10, 1.05)],
            [0.022, 0.018, 0.014, 0.009, 0.005],
        ),
        # 4. Rear sweeping cane -> skirt_back (smooth upward arch into rear skirt)
        (
            [(-0.01, 0.05, 0.0), (-0.03, 0.17, 0.20), (0.01, 0.33, 0.34), (-0.02, 0.50, 0.39), (-0.03, 0.65, 0.36)],
            [0.020, 0.016, 0.012, 0.008, 0.005],
        ),
    ]

    # 4 mid/skirt 3-span smooth arching canes (4 pts -> 30 tris each = 120 tris)
    mid_stems = [
        # 5. Upper-front-left companion arching cane (adds 3D -Y canopy support)
        (
            [(-0.03, -0.02, 0.0), (-0.08, -0.10, 0.38), (-0.11, -0.24, 0.78), (-0.14, -0.36, 1.12)],
            [0.019, 0.015, 0.010, 0.005],
        ),
        # 6. Lower left weeping skirt cane -> skirt_left (smooth arch, no sharp elbow)
        (
            [(-0.06, -0.02, 0.0), (-0.19, -0.10, 0.20), (-0.40, -0.21, 0.32), (-0.63, -0.31, 0.30)],
            [0.019, 0.015, 0.010, 0.005],
        ),
        # 7. Lower right weeping skirt cane -> skirt_right (smooth arch, no sharp elbow)
        (
            [(0.06, -0.02, 0.0), (0.20, -0.09, 0.19), (0.42, -0.20, 0.31), (0.65, -0.29, 0.28)],
            [0.019, 0.015, 0.010, 0.005],
        ),
        # 8. Front-mid arching cane -> front center_mid
        (
            [(0.02, -0.04, 0.0), (0.06, -0.16, 0.30), (0.04, -0.32, 0.62), (0.06, -0.44, 0.84)],
            [0.017, 0.013, 0.009, 0.005],
        ),
    ]

    # 9th slender upper-back arching cane (2 spans -> 22 tris; adds 3D +Y upper crown support)
    extra_stems = [
        (
            [(0.03, 0.04, 0.0), (0.10, 0.22, 0.50), (0.14, 0.46, 1.02)],
            [0.017, 0.012, 0.006],
        ),
    ]

    # 2 visible cleft V-fork twigs anchored cleanly inside left/right upper canes (2 spans -> 22 tris each = 44 tris)
    cleft_twigs = [
        (
            [(-0.20, 0.026, 0.56), (-0.36, -0.05, 0.84), (-0.54, -0.09, 1.00)],
            [0.011, 0.008, 0.005],
        ),
        (
            [(0.21, 0.041, 0.55), (0.38, -0.03, 0.83), (0.56, -0.06, 0.98)],
            [0.011, 0.008, 0.005],
        ),
    ]

    # 2 rear upward-sweeping twigs anchored cleanly inside rear cane (1 span -> 14 tris each = 28 tris)
    rear_twigs = [
        (
            [(0.005, 0.33, 0.34), (-0.26, 0.49, 0.44)],
            [0.010, 0.005],
        ),
        (
            [(0.005, 0.33, 0.34), (0.28, 0.47, 0.42)],
            [0.010, 0.005],
        ),
    ]

    for pts, radii in tall_stems + mid_stems + extra_stems:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.2, v_start=0.0)
    for pts, radii in cleft_twigs + rear_twigs:
        add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.5)

    obj = obj_from_bm("RWB_stems", bm, col, materials=[M("bark")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    apply_stem_occlusion_vcol(me, z_top=1.20, min_val=0.86)
    return obj


def _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad):
    """Map unit sphere direction (ux, uy, uz) and shell radius `rad` into an asymmetric,
    full-360-deg cascading osier willow sub-lobe without flat side fins or pom-pom balls."""
    px = ux * rx * rad
    py = uy * ry * rad
    pz = uz * rz * rad

    if lobe_name == "center_top":
        # Lush 360-deg fountain apex reaching Z ~ 1.85 m with full Y depth
        taper = 1.0 - 0.14 * max(0.0, uz) ** 1.35
        px = px * (1.10 * taper) + 0.02
        py = py * (1.42 * (1.0 - 0.14 * max(0.0, uz)))
        pz = pz * 0.98 + 0.06
    elif lobe_name == "center_mid":
        # Full 3D mid-heart with deep Y volume while keeping lower-front stem vase readable
        px *= 0.88 if uz < 0.0 else 0.96
        py *= 1.24
        pz = pz * 0.92 + 0.06
    elif lobe_name == "left_upper":
        # Elevated arching left bough with full Y fullness (slightly forward-biased for 3D asymmetry)
        px = px * 0.80 - 0.02 * max(0.0, -uz)
        if ux < -0.15 and uz < 0.35:
            px *= 0.84
        py = py * 1.22 - 0.05
        pz = pz * 1.12 + 0.16 - 0.04 * max(0.0, -uz)
    elif lobe_name == "right_upper":
        # Elevated arching right bough peaking slightly higher with slight +Y offset for 3D asymmetry
        px = px * 0.82 + 0.02 * max(0.0, -uz)
        if ux > 0.15 and uz < 0.30:
            px *= 0.86
        py = py * 1.22 + 0.06
        pz = pz * 1.16 + 0.20 - 0.04 * max(0.0, -uz)
    elif lobe_name == "skirt_left":
        # Wide weeping left riverbank skirt billowing higher on shoulder & draping flush to ground
        if uz > 0.0:
            px *= 0.96
            py *= 1.00
            pz = pz * 1.24 + 0.06
        else:
            px *= 1.04
            py *= 1.06
            pz *= 0.94
        px -= 0.04
    elif lobe_name == "skirt_right":
        # Wide weeping right riverbank skirt billowing higher on shoulder & draping flush to ground
        if uz > 0.0:
            px *= 0.96
            py *= 1.00
            pz = pz * 1.22 + 0.05
        else:
            px *= 1.04
            py *= 1.06
            pz *= 0.94
        px += 0.04
    elif lobe_name == "skirt_back":
        # Full lush rear weeping skirt grounding the +Y side cleanly for 360-deg rotation
        if uz > 0.0:
            px *= 0.98
            py *= 1.04
            pz = pz * 1.16 + 0.06
        else:
            px *= 1.02
            py *= 1.10
            pz *= 0.94
        py += 0.03

    return c_vec + Vector((px, py, pz))


def _build_foliage(col):
    """Build RWB_foliage: 236 sculpted 6-tri trimmed diamond willow sprig cards (1,416 tris)
    with elongated weeping silhouettes, full 360-deg 3D volume, per-lobe dome custom normals,
    and COLOR_0 occlusion."""
    rng = random.Random(FOLIAGE_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    lobe_by_name = {name: (Vector(c), (rx, ry, rz)) for name, c, rx, ry, rz in LOBES}

    # 27 + 25 + 25 + 25 + 24 + 24 + 25 = 175 main lobe sprigs (reclaimed 3 deep core cards for front-base skirt)
    lobe_cfg = {
        "center_top": {
            "count": 27,
            "core_frac": 0.22,
            "len_range": (0.43, 0.54),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.42, 0.84),
            "grow_z": 0.36,
            "tiles_low":  [("mid_green", 0.70), ("dense_low", 0.30)],
            "tiles_high": [("mid_green", 0.54), ("airy_outer", 0.26), ("sunlit_gold", 0.20)],
        },
        "center_mid": {
            "count": 25,
            "core_frac": 0.28,
            "len_range": (0.43, 0.53),
            "wid_range": (0.31, 0.40),
            "r_shell": (0.38, 0.82),
            "grow_z": -0.10,
            "tiles_low":  [("dense_low", 0.62), ("mid_green", 0.38)],
            "tiles_high": [("mid_green", 0.72), ("dense_low", 0.16), ("airy_outer", 0.12)],
        },
        "left_upper": {
            "count": 25,
            "core_frac": 0.24,
            "len_range": (0.44, 0.55),
            "wid_range": (0.29, 0.38),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.12,
            "tiles_low":  [("mid_green", 0.66), ("dense_low", 0.34)],
            "tiles_high": [("mid_green", 0.52), ("airy_outer", 0.28), ("sunlit_gold", 0.20)],
        },
        "right_upper": {
            "count": 25,
            "core_frac": 0.24,
            "len_range": (0.44, 0.55),
            "wid_range": (0.29, 0.38),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.12,
            "tiles_low":  [("mid_green", 0.66), ("dense_low", 0.34)],
            "tiles_high": [("mid_green", 0.52), ("airy_outer", 0.28), ("sunlit_gold", 0.20)],
        },
        "skirt_left": {
            "count": 24,
            "core_frac": 0.25,
            "len_range": (0.47, 0.58),
            "wid_range": (0.31, 0.40),
            "r_shell": (0.40, 0.82),
            "grow_z": -0.48,
            "tiles_low":  [("dense_low", 0.70), ("mid_green", 0.30)],
            "tiles_high": [("mid_green", 0.66), ("dense_low", 0.16), ("airy_outer", 0.18)],
        },
        "skirt_right": {
            "count": 24,
            "core_frac": 0.25,
            "len_range": (0.47, 0.58),
            "wid_range": (0.31, 0.40),
            "r_shell": (0.40, 0.82),
            "grow_z": -0.48,
            "tiles_low":  [("dense_low", 0.70), ("mid_green", 0.30)],
            "tiles_high": [("mid_green", 0.66), ("dense_low", 0.16), ("airy_outer", 0.18)],
        },
        "skirt_back": {
            "count": 25,
            "core_frac": 0.24,
            "len_range": (0.46, 0.58),
            "wid_range": (0.32, 0.41),
            "r_shell": (0.40, 0.84),
            "grow_z": -0.36,
            "tiles_low":  [("dense_low", 0.68), ("mid_green", 0.32)],
            "tiles_high": [("mid_green", 0.64), ("dense_low", 0.16), ("airy_outer", 0.20)],
        },
    }

    face_meta = []
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    # -------------------------------------------------------------------------
    # 1. Main 7 cascading willow lobes (178 sprigs)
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
                uz = 0.82 - 1.76 * (sub_i + 0.5) / sub_n
            else:
                uz = 0.94 - 1.82 * (sub_i + 0.5) / sub_n
            uz = max(-0.94, min(0.96, uz + rng.uniform(-0.08, 0.08)))
            r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
            theta = sub_i * golden_angle + rng.uniform(-0.28, 0.28)
            ux = r_xy * math.cos(theta)
            uy = r_xy * math.sin(theta)

            if is_core:
                rad = rng.uniform(0.10, 0.40)
            else:
                r0, r1 = cfg["r_shell"]
                rad = rng.uniform(r0, r1)

            center_pt = _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad)

            # Keep lower-front center open enough so the multi-stem willow root vase reads cleanly
            if lobe_name == "center_mid" and center_pt.y < -0.14 and abs(center_pt.x) < 0.22 and center_pt.z < 0.48:
                center_pt.z = 0.48 + rng.uniform(0.0, 0.08)

            out_dir = Vector((ux / rx, uy / ry, uz / rz))
            out_dir = out_dir.normalized() if out_dir.length > 1e-5 else Vector((0.0, 0.0, 1.0))

            # Weeping outer willow shoots pitch gracefully outward & downward;
            # keep upper-crown shoots >= 0.24 so golden top sprigs stay full at 55 deg
            is_weeping_outer = (not is_core) and (idx % 3 == 0 or is_skirt)
            nz_floor = 0.18 if is_skirt else (0.24 if is_weeping_outer else 0.26)
            up_z_bias = 0.42 if is_skirt else (0.48 if is_weeping_outer else 0.58)

            up_target = Vector((
                out_dir.x * 0.68 + rng.uniform(-0.14, 0.14),
                out_dir.y * 0.68 + rng.uniform(-0.14, 0.14),
                max(out_dir.z, -0.14) * 0.42 + up_z_bias + rng.uniform(-0.08, 0.09),
            )).normalized()

            grow_hint = Vector((
                out_dir.x * 0.74 + rng.uniform(-0.28, 0.28),
                out_dir.y * 0.74 + rng.uniform(-0.28, 0.28),
                cfg["grow_z"] + rng.uniform(-0.22, 0.18),
            ))
            if lobe_name == "left_upper":
                grow_hint += Vector((-0.44, 0.0, -0.22 if uz < 0.15 else 0.14))
            elif lobe_name == "right_upper":
                grow_hint += Vector((0.44, 0.0, -0.22 if uz < 0.15 else 0.14))
            elif lobe_name == "skirt_left":
                grow_hint += Vector((-0.44, -0.22, -0.40))
            elif lobe_name == "skirt_right":
                grow_hint += Vector((0.44, -0.22, -0.40))
            elif lobe_name == "skirt_back":
                grow_hint += Vector((0.0, 0.46, -0.34))
            elif lobe_name == "center_top" and uz < 0.45:
                grow_hint += Vector((out_dir.x * 0.30, out_dir.y * 0.30, -0.22))
            grow_hint.normalize()

            length = rng.uniform(*cfg["len_range"])
            width = rng.uniform(*cfg["wid_range"])
            if is_core:
                length *= 0.94
                width *= 1.04
            elif is_weeping_outer:
                length *= 1.07
                width *= 0.92

            # Pronounced willow arch-then-droop curve (droop = 0.12..0.22 on outer & skirt shoots)
            arch = rng.uniform(0.08, 0.14) if is_weeping_outer else rng.uniform(0.05, 0.10)
            if is_skirt or is_weeping_outer:
                droop = rng.uniform(0.13, 0.22)
            else:
                droop = rng.uniform(0.08, 0.14)
            cup_sign = 1.0 if (idx % 2 == 0) else -0.82
            cup = cup_sign * rng.uniform(0.10, 0.16)
            twist = rng.uniform(-0.20, 0.20)

            is_upper_outer = (not is_core) and (uz > 0.18 or center_pt.z > 1.18)
            tile_name = pick_weighted(rng, cfg["tiles_high"] if is_upper_outer else cfg["tiles_low"])
            flip_u = (idx % 2 == 1)
            card_min_z = 0.015 if is_skirt else 0.065

            if is_skirt and (not is_core) and uz < -0.20:
                center_pt.z = max(0.055, min(center_pt.z, 0.16))

            is_gold = (tile_name == "sunlit_gold")
            add_sprig_card(
                bm, uv_layer, face_meta, ATLAS_TILES,
                center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                tile_name, flip_u, (c_vec, (rx, ry, rz), rng.uniform(0.90, 1.08), is_gold),
                min_z=card_min_z, min_nz_floor=nz_floor,
            )

    # -------------------------------------------------------------------------
    # 2. Stem-corridor bridges, 360-deg Y-depth upper boughs & ground-draping skirts (39 sprigs)
    # -------------------------------------------------------------------------
    macro_c = Vector((0.0, 0.02, 0.62))
    macro_r = (0.72, 0.72, 0.58)

    bridge_specs = [
        # Left cleft stem-corridor bridges (4): organic link while keeping left cane visible
        ((-0.30, -0.05, 0.68), (-0.44, -0.35, 0.82), (-0.75, -0.15, 0.22), 0.47, 0.35, "mid_green"),
        ((-0.42,  0.06, 0.78), (-0.52, -0.24, 0.80), (-0.82,  0.10, 0.18), 0.46, 0.35, "dense_low"),
        ((-0.36,  0.22, 0.74), (-0.48,  0.35, 0.78), (-0.74,  0.38, 0.15), 0.47, 0.35, "mid_green"),
        ((-0.56, -0.18, 0.58), (-0.58, -0.32, 0.74), (-0.84, -0.24, -0.32), 0.50, 0.36, "dense_low"),

        # Right cleft stem-corridor bridges (4): organic link while keeping right cane cleft readable
        (( 0.31, -0.04, 0.70), ( 0.44, -0.35, 0.82), ( 0.75, -0.12, 0.22), 0.47, 0.35, "mid_green"),
        (( 0.43,  0.08, 0.80), ( 0.52, -0.22, 0.80), ( 0.82,  0.12, 0.18), 0.46, 0.35, "dense_low"),
        (( 0.36,  0.24, 0.76), ( 0.48,  0.35, 0.78), ( 0.74,  0.38, 0.15), 0.47, 0.35, "mid_green"),
        (( 0.58, -0.16, 0.56), ( 0.58, -0.32, 0.74), ( 0.84, -0.22, -0.34), 0.50, 0.36, "dense_low"),

        # Upper-front (-Y) cascading willow boughs (4): gives lush 3D depth from side & 55-deg views
        ((-0.20, -0.40, 1.18), (-0.28, -0.56, 0.78), (-0.32, -0.82, -0.14), 0.50, 0.35, "mid_green"),
        (( 0.22, -0.38, 1.14), ( 0.30, -0.56, 0.78), ( 0.34, -0.82, -0.18), 0.50, 0.35, "mid_green"),
        ((-0.08, -0.54, 0.90), (-0.12, -0.64, 0.76), (-0.16, -0.84, -0.34), 0.52, 0.36, "airy_outer"),
        (( 0.16, -0.52, 0.86), ( 0.20, -0.64, 0.74), ( 0.24, -0.84, -0.36), 0.52, 0.36, "mid_green"),

        # Upper-back (+Y) cascading willow boughs (6): eliminates side-view fin, gives full 360-deg dome
        ((-0.21,  0.34, 1.21), (-0.30,  0.56, 0.77), (-0.34,  0.80, -0.12), 0.50, 0.35, "mid_green"),
        (( 0.24,  0.46, 1.22), ( 0.30,  0.56, 0.77), ( 0.34,  0.80, -0.14), 0.50, 0.35, "mid_green"),
        (( 0.02,  0.58, 1.04), ( 0.04,  0.64, 0.77), ( 0.06,  0.86, -0.28), 0.52, 0.36, "airy_outer"),
        ((-0.32,  0.42, 0.92), (-0.44,  0.56, 0.70), (-0.54,  0.76, -0.28), 0.50, 0.35, "mid_green"),
        (( 0.36,  0.52, 0.96), ( 0.44,  0.56, 0.70), ( 0.54,  0.76, -0.28), 0.50, 0.35, "mid_green"),
        (( 0.04,  0.56, 0.74), ( 0.06,  0.62, 0.78), ( 0.10,  0.84, -0.32), 0.52, 0.38, "dense_low"),

        # Mid-rear stem-corridor bridges (4): seamlessly unite crown to skirt_back
        ((-0.24,  0.34, 0.58), (-0.34,  0.52, 0.78), (-0.48,  0.78, 0.06), 0.49, 0.38, "dense_low"),
        (( 0.24,  0.34, 0.58), ( 0.34,  0.52, 0.78), ( 0.48,  0.78, 0.06), 0.49, 0.38, "dense_low"),
        ((-0.44,  0.40, 0.62), (-0.52,  0.46, 0.72), (-0.68,  0.58, -0.10), 0.48, 0.37, "mid_green"),
        (( 0.44,  0.40, 0.64), ( 0.52,  0.46, 0.72), ( 0.68,  0.58, -0.10), 0.48, 0.37, "mid_green"),

        # Front-flank & asymmetric front-base drooping willow skirt cards (7):
        # continuously ground the front perimeter at 55 deg without a two-legged bay
        ((-0.44, -0.36, 0.18), (-0.46, -0.48, 0.74), (-0.64, -0.66, -0.40), 0.48, 0.36, "dense_low"),
        (( 0.44, -0.36, 0.18), ( 0.46, -0.48, 0.74), ( 0.64, -0.66, -0.40), 0.48, 0.36, "dense_low"),
        ((-0.34, -0.58, 0.20), (-0.34, -0.56, 0.75), (-0.46, -0.82, -0.38), 0.48, 0.36, "dense_low"),
        (( 0.34, -0.56, 0.20), ( 0.34, -0.56, 0.75), ( 0.46, -0.80, -0.38), 0.48, 0.36, "mid_green"),
        ((-0.18, -0.46, 0.18), (-0.18, -0.48, 0.86), (-0.28, -0.88, -0.34), 0.52, 0.38, "dense_low"),
        (( 0.04, -0.50, 0.23), ( 0.05, -0.50, 0.86), ( 0.10, -0.90, -0.36), 0.54, 0.39, "mid_green"),
        (( 0.17, -0.38, 0.14), ( 0.20, -0.46, 0.86), ( 0.34, -0.86, -0.34), 0.50, 0.37, "dense_low"),

        # Low side-flank weeping perimeter cards (4): seal left/right sides flush to ground
        ((-0.68,  0.00, 0.18), (-0.64,  0.00, 0.77), (-0.90, -0.10, -0.40), 0.50, 0.37, "dense_low"),
        ((-0.58,  0.24, 0.18), (-0.58,  0.32, 0.75), (-0.82,  0.42, -0.40), 0.50, 0.37, "dense_low"),
        (( 0.68,  0.00, 0.18), ( 0.64,  0.00, 0.77), ( 0.90, -0.10, -0.40), 0.50, 0.37, "dense_low"),
        (( 0.58,  0.24, 0.18), ( 0.58,  0.32, 0.75), ( 0.82,  0.42, -0.40), 0.50, 0.37, "dense_low"),

        # Low rear ground-draping weeping skirt curtain (6): ground skirt_back flush & hit Y depth
        ((-0.34,  0.64, 0.15), (-0.36,  0.56, 0.74), (-0.48,  0.80, -0.42), 0.50, 0.38, "dense_low"),
        (( 0.34,  0.64, 0.15), ( 0.36,  0.56, 0.74), ( 0.48,  0.80, -0.42), 0.50, 0.38, "dense_low"),
        ((-0.10,  0.76, 0.14), (-0.12,  0.60, 0.79), (-0.15,  0.88, -0.44), 0.52, 0.39, "dense_low"),
        (( 0.12,  0.74, 0.16), ( 0.14,  0.60, 0.79), ( 0.18,  0.86, -0.42), 0.50, 0.38, "mid_green"),
        ((-0.42,  0.56, 0.32), (-0.48,  0.54, 0.69), (-0.62,  0.68, -0.35), 0.50, 0.37, "mid_green"),
        (( 0.42,  0.56, 0.32), ( 0.48,  0.54, 0.69), ( 0.62,  0.68, -0.35), 0.50, 0.37, "mid_green"),
    ]

    for b_idx, (pos, up_v, grow_v, l_val, w_val, tile) in enumerate(bridge_specs):
        p = Vector(pos)
        is_low = p.z < 0.32
        is_y_bough = abs(p.y) > 0.36 and p.z > 0.70
        add_sprig_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            p,
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            rng.uniform(0.08, 0.13) if is_y_bough else rng.uniform(0.07, 0.12),
            rng.uniform(0.14, 0.21) if (is_low or is_y_bough) else rng.uniform(0.08, 0.14),
            (1.0 if b_idx % 2 == 0 else -0.82) * rng.uniform(0.10, 0.16),
            rng.uniform(-0.18, 0.18),
            tile,
            b_idx % 2 == 1,
            (macro_c, macro_r, rng.uniform(0.90, 1.06), False),
            min_z=0.015 if is_low else 0.05,
            min_nz_floor=0.20 if (is_low or is_y_bough) else 0.26,
        )

    # -------------------------------------------------------------------------
    # 3. Graceful overarching crown plumes & weeping perimeter trails (22 sprigs)
    #    Unmistakable cascading osier willow silhouette across all 360 degrees.
    # -------------------------------------------------------------------------
    ct_c, ct_r = lobe_by_name["center_top"]
    lu_c, lu_r = lobe_by_name["left_upper"]
    ru_c, ru_r = lobe_by_name["right_upper"]
    sl_c, sl_r = lobe_by_name["skirt_left"]
    sr_c, sr_r = lobe_by_name["skirt_right"]
    sb_c, sb_r = lobe_by_name["skirt_back"]

    weeping_shoots = [
        # Center-top overarching fountain plumes reaching Z = 1.84..1.85 m in 360 deg (6)
        (ct_c, ct_r, ( 0.04, -0.02, 1.75), ( 0.08, -0.32, 0.94), ( 0.36, -0.20, 0.62), 0.44, 0.28, "sunlit_gold", 0.12, 0.16),
        (ct_c, ct_r, (-0.14,  0.06, 1.66), (-0.28, -0.14, 0.95), (-0.58,  0.12, 0.56), 0.48, 0.29, "airy_outer",  0.13, 0.19),
        (ct_c, ct_r, ( 0.24,  0.08, 1.68), ( 0.36,  0.10, 0.93), ( 0.68,  0.18, 0.48), 0.48, 0.29, "sunlit_gold", 0.13, 0.20),
        (ct_c, ct_r, (-0.28, -0.18, 1.54), (-0.44, -0.38, 0.81), (-0.68, -0.44, 0.18), 0.50, 0.30, "airy_outer",  0.13, 0.21),
        (ct_c, ct_r, ( 0.30, -0.14, 1.51), ( 0.46, -0.36, 0.81), ( 0.72, -0.38, 0.16), 0.50, 0.30, "mid_green",   0.13, 0.21),
        (ct_c, ct_r, (-0.02,  0.34, 1.58), (-0.06,  0.42, 0.90), (-0.10,  0.84, 0.12), 0.50, 0.30, "sunlit_gold", 0.13, 0.20),

        # Left-upper high overarching crests & cascading willow shoulder plumes (4)
        (lu_c, lu_r, (-0.54,  0.02, 1.44), (-0.36, -0.26, 0.89), (-0.68, -0.12, 0.44), 0.48, 0.29, "sunlit_gold", 0.13, 0.19),
        (lu_c, lu_r, (-0.64,  0.18, 1.32), (-0.46,  0.08, 0.88), (-0.80,  0.22, -0.14), 0.52, 0.30, "airy_outer",  0.12, 0.22),
        (lu_c, lu_r, (-0.70, -0.08, 0.72), (-0.58, -0.28, 0.76), (-0.84, -0.18, -0.46), 0.54, 0.32, "airy_outer",  0.12, 0.22),
        (lu_c, lu_r, (-0.50,  0.34, 1.36), (-0.36,  0.36, 0.86), (-0.56,  0.58, 0.12), 0.50, 0.29, "mid_green",   0.12, 0.20),

        # Right-upper high overarching crests & cascading willow shoulder plumes (4)
        (ru_c, ru_r, ( 0.60,  0.06, 1.50), ( 0.38, -0.24, 0.89), ( 0.70, -0.08, 0.48), 0.50, 0.29, "sunlit_gold", 0.13, 0.19),
        (ru_c, ru_r, ( 0.68,  0.20, 1.36), ( 0.48,  0.12, 0.87), ( 0.80,  0.22, -0.14), 0.52, 0.30, "airy_outer",  0.12, 0.22),
        (ru_c, ru_r, ( 0.74, -0.06, 0.68), ( 0.58, -0.28, 0.76), ( 0.84, -0.16, -0.48), 0.54, 0.32, "airy_outer",  0.12, 0.22),
        (ru_c, ru_r, ( 0.54,  0.36, 1.40), ( 0.36,  0.38, 0.85), ( 0.56,  0.58, 0.14), 0.50, 0.29, "mid_green",   0.12, 0.20),

        # Outer weeping skirt ground-draping waterfall trails (8: 3 left, 3 right, 2 rear)
        (sl_c, sl_r, (-0.80, -0.20, 0.56), (-0.64, -0.26, 0.72), (-0.86, -0.20, -0.50), 0.54, 0.32, "mid_green",   0.11, 0.22),
        (sl_c, sl_r, (-0.86, -0.32, 0.26), (-0.66, -0.30, 0.68), (-0.88, -0.24, -0.48), 0.54, 0.32, "airy_outer",  0.10, 0.21),
        (sl_c, sl_r, (-0.54, -0.68, 0.24), (-0.42, -0.58, 0.70), (-0.54, -0.78, -0.44), 0.52, 0.32, "mid_green",   0.11, 0.20),

        (sr_c, sr_r, ( 0.80, -0.18, 0.54), ( 0.64, -0.26, 0.72), ( 0.86, -0.18, -0.50), 0.54, 0.32, "mid_green",   0.11, 0.22),
        (sr_c, sr_r, ( 0.86, -0.30, 0.24), ( 0.66, -0.30, 0.68), ( 0.88, -0.22, -0.48), 0.54, 0.32, "airy_outer",  0.10, 0.21),
        (sr_c, sr_r, ( 0.54, -0.66, 0.24), ( 0.42, -0.58, 0.70), ( 0.54, -0.78, -0.44), 0.52, 0.32, "mid_green",   0.11, 0.20),

        # Rear skirt weeping plumes anchored cleanly inside skirt_back shell
        (sb_c, sb_r, (-0.34,  0.64, 0.44), (-0.36,  0.60, 0.71), (-0.46,  0.80, -0.44), 0.54, 0.33, "airy_outer",  0.11, 0.21),
        (sb_c, sb_r, ( 0.34,  0.64, 0.44), ( 0.36,  0.60, 0.71), ( 0.46,  0.80, -0.44), 0.54, 0.33, "airy_outer",  0.11, 0.21),
    ]

    for s_idx, (lc, lr, pos, up_v, grow_v, l_val, w_val, tile, arch_v, droop_v) in enumerate(weeping_shoots):
        is_gold = (tile == "sunlit_gold")
        is_crown = s_idx < 14
        add_sprig_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            Vector(pos),
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            arch_v,
            droop_v,
            (1.0 if s_idx % 2 == 0 else -0.84) * 0.13,
            0.12 if s_idx % 2 == 0 else -0.12,
            tile,
            s_idx % 2 == 1,
            (lc, lr, 1.04, is_gold),
            anchor_frac=0.38,
            min_z=0.015 if pos[2] < 0.40 else 0.08,
            min_nz_floor=0.24 if is_crown else 0.18,
        )

    obj = obj_from_bm("RWB_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # AAA Shading Data 1: Per-lobe spherical/dome transferred custom split normals
    apply_dome_normals(me, face_meta, dome_weight=0.72, up_bias=0.48)

    # AAA Shading Data 2: Macro interior-to-exterior AO & warm-tip/cool-interior tint in COLOR_0
    apply_shrub_occlusion_vcol(
        me, face_meta, TOTAL_H,
        bush_core=(0.0, 0.0, 0.46),
        core_rad=1.02,
        min_ao=0.46,
        low_z_cut=0.24,
    )
    return obj


def build(sc, col):
    _build_stems(col)
    _build_foliage(col)
