# Byliny AAA riverbank woodland fern rosette (`river_fern_cluster_01`, прибрежный папоротник).
# Built as a single organic 3-tier frond rosette (`RFN_foliage`, 45 fronds = 540 <= 650 tris)
# using `art/byliny/_lib/foliage_kit.py`:
#   - Tier 1 (16 lower ground-draping & arching rosette fronds): `dense_low` paired fronds & `mid_green`
#   - Tier 2 (12 mid lush overlapping starburst fronds): `mid_green`, `sunlit_gold`, `dense_low`
#   - Tier 3 (14 gracefully arching vase crown & curling fiddlehead shoots): `sunlit_gold`, `mid_green`, `airy_outer`
#   - Crown heart (3 low deeply-shaded inner fronds): seal the center rosette cleanly from 55-deg & top views
#   - Upward-facing card winding + dome custom split normals around (0, 0, 0.16)
#   - Root-to-tip & center-to-outer COLOR_0 ("occlusion") for deep crown shading & sunlit tips.

import math
import random
import bmesh
from mathutils import Vector

FERN_SEED = 7351
DOME_CENTER = Vector((0.0, 0.0, 0.16))

# Tile-specific width profiles along t = 0..1 (4 rows -> segs=3 -> 12 tris/card).
# Single lanceolate fronds taper cleanly to a feathery pinnate tip without needle pinching;
# paired V-fronds (`dense_low`, `airy_outer`) narrow at the root and spread across diverging tips.
WIDTH_PROFILES = {
    "dense_low":   [0.42, 0.88, 0.82, 0.56],
    "airy_outer":  [0.40, 0.78, 0.92, 0.78],
    "mid_green":   [0.40, 0.92, 0.68, 0.21],
    "sunlit_gold": [0.38, 0.92, 0.64, 0.19],
}

WIDTH_RATIOS = {
    "dense_low":   (0.64, 0.72),
    "airy_outer":  (0.68, 0.76),
    "mid_green":   (0.43, 0.50),
    "sunlit_gold": (0.40, 0.47),
}


def _elliptic_scale(yaw):
    """Gentle 1.25 x 1.20 m natural rosette asymmetry (fuller along X than Y)."""
    rx = 0.5 * TOTAL_W
    ry = 0.5 * TOTAL_D
    cx = math.cos(yaw)
    sy = math.sin(yaw)
    r_ref = 0.5 * (rx + ry)
    r_dir = 1.0 / math.sqrt((cx / rx) ** 2 + (sy / ry) ** 2)
    return r_dir / r_ref


def _card_width(rng, tile_name, length):
    w0, w1 = WIDTH_RATIOS[tile_name]
    return length * rng.uniform(w0, w1)


def build(sc, col):
    rng = random.Random(FERN_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    def emit_frond(base_r, base_z, yaw, pitch_base, length, bend_deg, cup, twist_deg,
                   tile_name, flip_u, jitter, warm_boost, width_scale=1.0):
        bx = base_r * math.cos(yaw)
        by = base_r * math.sin(yaw)
        base_pt = Vector((bx, by, base_z))
        width = _card_width(rng, tile_name, length) * width_scale
        meta = (DOME_CENTER, jitter, warm_boost)
        add_arched_card(
            bm,
            uv_layer,
            face_meta,
            ATLAS_TILES,
            base_pt,
            yaw=yaw,
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile_name,
            flip_u=flip_u,
            meta_tuple=meta,
            segs=3,
            width_profile=WIDTH_PROFILES[tile_name],
            min_z=0.0,
            mat_index=0,
        )

    # -------------------------------------------------------------------------
    # Tier 1: Lower ground-draping & gracefully arching rosette (16 fronds -> 192 tris)
    #   Sub-tier 1a (8 compact dense lower cushion fronds): paired `dense_low` fronds sitting
    #     snugly inside R=0.46..0.53 m and draping cleanly down to kiss Z=0.00..0.03 m.
    #   Sub-tier 1b (8 slender overarching outer fronds): pointed `mid_green` fronds cresting
    #     smoothly at Z=0.22..0.28 m (bend 94..104 deg) and sweeping to R=0.59..0.63 m.
    # -------------------------------------------------------------------------
    n_t1a = 8
    t1a_tiles = ["dense_low", "dense_low", "mid_green", "dense_low",
                 "dense_low", "dense_low", "mid_green", "dense_low"]
    for i in range(n_t1a):
        yaw = (2.0 * math.pi * (i + 0.5) / n_t1a) + 0.04 + rng.uniform(-0.10, 0.10)
        e_sc = _elliptic_scale(yaw)
        base_r = rng.uniform(0.050, 0.074)
        pitch = rng.uniform(0.72, 0.82)
        bend = rng.uniform(94.0, 104.0)
        length = rng.uniform(0.49, 0.54) * e_sc
        cup = rng.uniform(0.08, 0.11)
        twist = rng.uniform(-8.0, 8.0)
        tile = t1a_tiles[i]
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            tile, (i % 2 == 1), rng.uniform(0.84, 0.94), 0.0,
        )

    n_t1b = 8
    for i in range(n_t1b):
        yaw = (2.0 * math.pi * i / n_t1b) + 0.04 + rng.uniform(-0.09, 0.09)
        e_sc = _elliptic_scale(yaw)
        base_r = rng.uniform(0.048, 0.072)
        pitch = rng.uniform(0.98, 1.07)
        bend = rng.uniform(94.0, 104.0)
        # Cardinal-aligned outer fronds reach the full 1.22..1.26 x 1.18..1.21 m rosette sweep
        is_outer_reach = (i % 2 == 0)
        if is_outer_reach:
            # Slightly fuller reach on +/-Y cardinals so Y stays comfortably inside 1.20 +/- 3%
            y_boost = 1.03 if abs(math.sin(yaw)) > 0.7 else 1.0
            length = rng.uniform(0.60, 0.64) * e_sc * y_boost
        else:
            length = rng.uniform(0.50, 0.55) * e_sc
        cup = rng.uniform(0.08, 0.105)
        twist = rng.uniform(-9.0, 9.0)
        tile = "mid_green" if (i % 4 != 3) else "dense_low"
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            tile, (i % 2 == 0), rng.uniform(0.89, 0.99), 0.0,
        )

    # -------------------------------------------------------------------------
    # Tier 2: Mid lush overlapping starburst (12 fronds -> 144 tris)
    #   Golden-step phyllotaxis with open pinnate separation at 60 px/m and upward front normals.
    # -------------------------------------------------------------------------
    n_t2 = 12
    t2_weights = [("mid_green", 0.74), ("sunlit_gold", 0.18), ("dense_low", 0.08)]
    for i in range(n_t2):
        sector = (i * 5) % n_t2
        yaw = (2.0 * math.pi * (sector + 0.30) / n_t2) + 0.14 + rng.uniform(-0.14, 0.14)
        e_sc = _elliptic_scale(yaw)
        base_r = rng.uniform(0.038, 0.060)
        pitch = rng.uniform(0.95, 1.09)
        bend = rng.uniform(58.0, 70.0)
        length = rng.uniform(0.45, 0.51) * (0.95 + 0.05 * e_sc)
        cup = rng.uniform(0.07, 0.10)
        twist = rng.uniform(-12.0, 12.0)
        tile = pick_weighted(rng, t2_weights)
        warm = 0.14 if tile == "sunlit_gold" else 0.02
        jit = rng.uniform(0.95, 1.05) if tile == "sunlit_gold" else rng.uniform(0.91, 1.02)
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            tile, (i % 2 == 1), jit, warm,
            width_scale=0.90,
        )

    # -------------------------------------------------------------------------
    # Tier 3: Gracefully arching woodland fern vase crown & curling shoots (14 fronds -> 168 tris)
    #   Sub-tier 3a (9 arching crown fronds): pitch 1.12..1.24 rad (64..71 deg), bend 45..58 deg,
    #     arching smoothly outward to Z~0.52..0.66 m with near-zero 55-deg backface area.
    #   Sub-tier 3b (5 inner young curled shoots): airy_outer paired shoots arching gracefully.
    # -------------------------------------------------------------------------
    t3a_specs = [
        # (yaw_deg, role, tile_name) — 360-deg balanced arching woodland fern vase ring
        ( 56.0, "peak",       "sunlit_gold"),
        ( 74.0, "peak",       "mid_green"),
        ( 91.0, "center",     "mid_green"),
        (106.0, "peak",       "sunlit_gold"),
        (119.0, "peak",       "mid_green"),
        (146.0, "side",       "mid_green"),
        (246.0, "front_peak", "sunlit_gold"),
        (295.0, "front_peak", "sunlit_gold"),
        ( 34.0, "side",       "mid_green"),
    ]
    for i, (yaw_deg, role, tile) in enumerate(t3a_specs):
        yaw = math.radians(yaw_deg) + rng.uniform(-0.05, 0.05)
        base_r = rng.uniform(0.018, 0.034)
        if role == "front_peak":
            # Front-side (-Y) diagonal vase fronds arch smoothly outward so 55-deg camera sees
            # bright upper pinnate surfaces while balancing the 360-deg golden crown silhouette.
            pitch = rng.uniform(1.14, 1.19)
            bend = rng.uniform(48.0, 54.0)
            length = rng.uniform(0.76, 0.81)
        elif role == "peak":
            # Tall gracefully arching vase peaks reaching Z=0.65..0.66 m
            pitch = rng.uniform(1.20, 1.24)
            bend = rng.uniform(45.0, 49.0)
            length = rng.uniform(0.85, 0.88)
        elif role == "center":
            # Central crown arches filling the vase funnel cleanly to Z~0.56..0.60 m
            pitch = rng.uniform(1.18, 1.23)
            bend = rng.uniform(48.0, 54.0)
            length = rng.uniform(0.76, 0.81)
        else:
            # Side-flaring vase fronds arching gracefully into the Z~0.46 m upper-side silhouette
            pitch = rng.uniform(1.20, 1.24)
            bend = rng.uniform(45.0, 50.0)
            length = rng.uniform(0.68, 0.72)
        cup = rng.uniform(0.07, 0.095)
        twist = rng.uniform(-10.0, 10.0)
        warm = 0.18 if tile == "sunlit_gold" else 0.05
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            tile, (i % 2 == 0), rng.uniform(0.97, 1.06), warm,
            width_scale=0.80,
        )

    n_t3b = 5
    for i in range(n_t3b):
        yaw = i * golden_angle + 0.62 + rng.uniform(-0.18, 0.18)
        base_r = rng.uniform(0.014, 0.034)
        pitch = rng.uniform(1.04, 1.15)
        bend = rng.uniform(48.0, 58.0)
        length = rng.uniform(0.48, 0.56)
        cup = rng.uniform(0.075, 0.10)
        twist = rng.uniform(-12.0, 12.0)
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            "airy_outer", (i % 2 == 1), rng.uniform(0.93, 1.03), 0.06,
        )

    # -------------------------------------------------------------------------
    # Inner shaded crown-heart seal (3 compact fronds -> 36 tris; total 528 <= 650 tris)
    #   Rooted across the origin (negative base_r) so dense low foliage spans the very center
    #   of the funnel without cluttering the starburst, eliminating any center gap at 55 deg / top.
    # -------------------------------------------------------------------------
    n_heart = 3
    for i in range(n_heart):
        yaw = (2.0 * math.pi * i / n_heart) + 0.50 + rng.uniform(-0.20, 0.20)
        base_r = rng.uniform(-0.045, -0.025)
        pitch = rng.uniform(0.74, 0.90)
        bend = rng.uniform(48.0, 62.0)
        length = rng.uniform(0.32, 0.38)
        cup = rng.uniform(0.08, 0.10)
        twist = rng.uniform(-10.0, 10.0)
        emit_frond(
            base_r, 0.0, yaw, pitch, length, bend, cup, twist,
            "dense_low", (i % 2 == 1), rng.uniform(0.78, 0.86), 0.0,
        )

    # Flip card winding so front faces orient upward (+Z) toward the sky & 55-deg game camera
    for f in bm.faces:
        f.normal_flip()

    obj = obj_from_bm("RFN_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Upward-biased dome custom split normals + root-to-tip COLOR_0 ("occlusion")
    apply_dome_normals(me, face_meta, dome_weight=0.78, up_bias=0.76)
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.63, root_ao=0.46, tip_warm=0.08)
    return obj
