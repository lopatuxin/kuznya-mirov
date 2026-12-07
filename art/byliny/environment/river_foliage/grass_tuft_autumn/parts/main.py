# Early-autumn riverside meadow grass clump (`grass_tuft_autumn`) for Byliny:
# - GTA_foliage: 41 sculpted curved/cupped arched botanical cards (492 tris <= 500) built with
#   `add_arched_card` from art/byliny/_lib/foliage_kit.py across 4 closely clustered organic
#   micro-subtufts (R <= 0.14 m at Z = 0.0):
#   * 15 outer 360-deg meadow fountain fans (`dense_low` & `mid_green`) with even organic radial
#     lengths (~0.43..0.46 m * oval), raised pitch (55..60 deg), and soft arch (49..56 deg) — zero
#     pointy side wings and zero detached flat front lobes
#   * 8 mid-low bridging collar fans (`dense_low` & `mid_green`, r = 0.05..0.11 m, pitch 58..64 deg,
#     bend 44..51 deg) staggered evenly all around 360 deg so no bare crescent gap opens at 55 deg
#   * 6 asymmetric offset-root central core fans (r0 = 0.035..0.068 m, non-opposite azimuths,
#     tangential sweep past origin) eliminating any straight center V-seam or top-down hole
#   * 12 upper airy wheat-gold seed panicle fans (`sunlit_gold` & `airy_outer`, pitch <= 73 deg)
#     rising to Z = 0.38..0.54 m
# - Face winding reversed so every triangle's geometric normal faces upward (+Z) and aligns with
#   terrain-blended custom split normals (`cn . fn > 0`) for clean 55-deg lighting.

import math
import random
import bmesh
from mathutils import Vector

CLUMP_SEED = 8423

# 4 closely clustered organic micro-subtufts inside R = 0.14 m at Z = 0.0
SUBTUFTS = (
    Vector((-0.076, -0.056, 0.0)),
    Vector(( 0.064, -0.052, 0.0)),
    Vector((-0.042,  0.074, 0.0)),
    Vector(( 0.048,  0.068, 0.0)),
)

# Tapered botanical card profiles (4 rows -> segs = 3, 12 tris/card with cup > 0)
# Narrow base row (0.44..0.48) matches the narrow rooted tuft neck in foliage_meadow_grass/color.png
OUTER_FOUNTAIN_PROFILE = (0.50, 1.02, 0.56, 0.12)
BRIDGE_COLLAR_PROFILE = (0.46, 1.04, 0.88, 0.38)
CORE_WEAVE_PROFILE = (0.48, 1.02, 0.90, 0.42)
PLUME_WIDTH_PROFILE = (0.44, 0.88, 0.66, 0.12)


def _oval_scale(yaw):
    """Calibrated slight oval (X ~ 0.93 m, Y ~ 0.90 m) for natural 360-deg footprint."""
    cx, sy = math.cos(yaw), math.sin(yaw)
    return math.hypot(cx * 1.00, sy * (TOTAL_D / TOTAL_W))


def _nearest_subtuft(yaw):
    """Select the micro-subtuft facing closest to `yaw` so radiating blades emerge naturally."""
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    return max(SUBTUFTS, key=lambda c: c.dot(d))


def _clamp_root(pt, max_r=0.135):
    r = math.hypot(pt.x, pt.y)
    if r > max_r:
        s = max_r / r
        return Vector((pt.x * s, pt.y * s, 0.0))
    return Vector((pt.x, pt.y, 0.0))


def build(sc, col):
    rng = random.Random(CLUMP_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    def emit_card(base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
                  tile_name, flip_u, profile, center_vec, warm_boost):
        jitter = rng.uniform(0.93, 1.05)
        add_arched_card(
            bm,
            uv_layer,
            face_meta,
            ATLAS_TILES,
            base_pt,
            yaw,
            math.radians(pitch_deg),
            length,
            width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile_name,
            flip_u=flip_u,
            meta_tuple=(center_vec, jitter, warm_boost),
            segs=3,
            width_profile=profile,
            min_z=0.0,
            mat_index=0,
        )

    # -------------------------------------------------------------------------
    # 1. Outer 360-deg meadow fountain fans (15 cards = 180 tris)
    #    Odd count (15) avoids symmetric opposite pairs; smooth organic lengths
    #    (0.38..0.44 m, <= 12% neighbor stagger — zero pointy side wings).
    #    Uniformly raised pitch (56..60 deg) & soft bend (48..56 deg) across all
    #    360 deg eliminate flat front lobes and bare crescent gaps at 55 deg.
    # -------------------------------------------------------------------------
    outer_specs = [
        # (yaw_deg, pitch_deg, bend_deg, length, width, tile)
        (  4.0, 55.5, 60.5, 0.422, 0.210, "dense_low"),
        ( 28.0, 56.5, 55.0, 0.366, 0.225, "mid_green"),
        ( 48.0, 64.0, 46.0, 0.452, 0.285, "dense_low"),
        ( 78.0, 57.5, 51.0, 0.440, 0.310, "dense_low"),
        (104.0, 58.0, 51.0, 0.446, 0.310, "mid_green"),
        (130.0, 64.0, 46.0, 0.450, 0.285, "dense_low"),
        (154.0, 56.5, 55.0, 0.366, 0.225, "dense_low"),
        (178.0, 55.5, 60.5, 0.420, 0.210, "mid_green"),
        (202.0, 56.5, 54.0, 0.368, 0.225, "dense_low"),
        (224.0, 59.0, 50.0, 0.415, 0.270, "dense_low"),
        (248.0, 58.5, 49.0, 0.452, 0.305, "mid_green"),
        (272.0, 59.0, 48.5, 0.464, 0.315, "dense_low"),
        (296.0, 58.5, 49.5, 0.450, 0.305, "dense_low"),
        (320.0, 59.0, 50.0, 0.412, 0.270, "mid_green"),
        (340.0, 56.5, 54.0, 0.368, 0.225, "dense_low"),
    ]
    for i, (yaw_deg, pitch_deg, bend_deg, length, width, tile) in enumerate(outer_specs):
        yaw = math.radians(yaw_deg + rng.uniform(-3.0, 3.0))
        sub = _nearest_subtuft(yaw)
        dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        r_off = rng.uniform(0.026, 0.044)
        jit = Vector((rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008), 0.0))
        base_pt = _clamp_root(sub + dir_xy * r_off + jit, max_r=0.136)
        warm_boost = -0.03 if tile == "dense_low" else 0.01
        cup = rng.uniform(0.050, 0.062)
        twist_deg = rng.uniform(-4.5, 4.5)
        emit_card(
            base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 1), OUTER_FOUNTAIN_PROFILE, sub, warm_boost,
        )

    # -------------------------------------------------------------------------
    # 2a. Mid-low bridging collar fans (8 cards = 96 tris)
    #     Evenly spaced every ~45 deg around 360 deg (r = 0.05..0.11 m, pitch
    #     58..64 deg, bend 44..50 deg) so no bare crescent gap opens at 55 deg
    #     from any camera azimuth (0, 90, 180, 270).
    # -------------------------------------------------------------------------
    bridge_yaws = (12.0, 58.0, 104.0, 150.0, 196.0, 242.0, 288.0, 334.0)
    for i, yaw_deg in enumerate(bridge_yaws):
        yaw = math.radians(yaw_deg + rng.uniform(-4.5, 4.5))
        sub = _nearest_subtuft(yaw)
        dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        jit = Vector((rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), 0.0))
        base_pt = _clamp_root(sub * 0.68 + dir_xy * rng.uniform(0.010, 0.024) + jit, max_r=0.100)
        pitch_deg = rng.uniform(59.0, 64.5)
        bend_deg = rng.uniform(44.0, 49.5)
        length = rng.uniform(0.305, 0.345) * _oval_scale(yaw)
        width = rng.uniform(0.275, 0.310)
        tile = "dense_low" if (i % 2 == 0) else "mid_green"
        warm_boost = -0.02 if tile == "dense_low" else 0.02
        cup = rng.uniform(0.056, 0.076)
        twist_deg = rng.uniform(-11.0, 11.0)
        emit_card(
            base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 0), BRIDGE_COLLAR_PROFILE, sub, warm_boost,
        )

    # -------------------------------------------------------------------------
    # 2b. Asymmetric offset-root central core fans (6 cards = 72 tris)
    #     Non-opposite azimuths rooted at r0 = 0.035..0.068 m with tangential
    #     sweep past the origin and staggered heights/twists — seals the center
    #     from 55 deg with zero straight V-seam.
    # -------------------------------------------------------------------------
    core_specs = [
        # (root_ang_deg, r0, yaw_deg, pitch_deg, bend_deg, length, width, tile)
        (165.0, 0.052,  18.0, 61.0, 46.0, 0.295, 0.265, "dense_low"),
        (232.0, 0.044,  84.0, 66.0, 42.0, 0.335, 0.260, "mid_green"),
        (295.0, 0.060, 146.0, 63.0, 45.0, 0.315, 0.270, "dense_low"),
        ( 48.0, 0.038, 206.0, 68.0, 40.0, 0.350, 0.255, "mid_green"),
        (106.0, 0.064, 264.0, 59.0, 47.0, 0.305, 0.275, "dense_low"),
        (178.0, 0.046, 326.0, 67.0, 42.0, 0.340, 0.255, "mid_green"),
    ]
    for i, (r_ang, r0, yaw_deg, pitch_deg, bend_deg, length, width, tile) in enumerate(core_specs):
        ra = math.radians(r_ang + rng.uniform(-6.0, 6.0))
        base_pt = Vector((math.cos(ra) * r0, math.sin(ra) * r0, 0.0))
        yaw = math.radians(yaw_deg + rng.uniform(-6.0, 6.0))
        cup = rng.uniform(0.058, 0.078)
        twist_deg = (1.0 if i % 2 == 0 else -1.0) * rng.uniform(10.0, 17.0)
        warm_boost = -0.01 if tile == "dense_low" else 0.03
        emit_card(
            base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 1), CORE_WEAVE_PROFILE, Vector((0.0, 0.0, 0.0)), warm_boost,
        )

    # -------------------------------------------------------------------------
    # 3. Upper airy wheat-gold seed panicle fans (12 cards = 144 tris)
    #    5 tall staggered crown plumes rising to Z = 0.45..0.54 m (pitch <= 73 deg
    #    so every triangle keeps upward geometric normal aligned with custom dome
    #    normal: cn . fn > 0) + 7 fanning upper-shoulder seed plumes wrapping 360 deg.
    # -------------------------------------------------------------------------
    crown_specs = [
        # (subtuft_idx, yaw_deg, pitch_deg, length, width, bend_deg, tile)
        (1,  70.0, 73.0, 0.614, 0.118, 24.0, "sunlit_gold"),
        (0,  98.0, 72.0, 0.568, 0.135, 25.0, "sunlit_gold"),
        (2,  84.0, 72.0, 0.522, 0.155, 25.0, "sunlit_gold"),
        (3, 232.0, 71.0, 0.502, 0.240, 30.0, "airy_outer"),
        (0, 308.0, 71.0, 0.506, 0.240, 30.0, "sunlit_gold"),
    ]
    for idx, (s_idx, yaw_deg, pitch_deg, length, width, bend_deg, tile) in enumerate(crown_specs):
        sub = SUBTUFTS[s_idx]
        yaw = math.radians(yaw_deg + rng.uniform(-4.0, 4.0))
        jit = Vector((rng.uniform(-0.014, 0.014), rng.uniform(-0.014, 0.014), 0.0))
        base_pt = _clamp_root(sub * 0.45 + jit, max_r=0.075)
        cup = rng.uniform(0.050, 0.064)
        twist_deg = rng.uniform(-8.0, 8.0)
        warm_boost = 0.14 if tile == "sunlit_gold" else 0.08
        emit_card(
            base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
            tile, (idx % 2 == 1), PLUME_WIDTH_PROFILE, sub, warm_boost,
        )

    fan_plume_specs = [
        # (yaw_deg, pitch_deg, bend_deg, length, width, tile)
        ( 24.0, 69.0, 37.0, 0.488, 0.265, "airy_outer"),
        ( 76.0, 71.0, 33.0, 0.478, 0.220, "sunlit_gold"),
        (144.0, 71.0, 35.0, 0.490, 0.240, "sunlit_gold"),
        (184.0, 70.0, 36.0, 0.348, 0.160, "airy_outer"),
        (242.0, 70.0, 34.0, 0.495, 0.275, "sunlit_gold"),
        (286.0, 70.0, 34.0, 0.495, 0.275, "airy_outer"),
        (344.0, 70.0, 36.0, 0.348, 0.160, "sunlit_gold"),
    ]
    for i, (yaw_deg, pitch_deg, bend_deg, length, width, tile) in enumerate(fan_plume_specs):
        yaw = math.radians(yaw_deg + rng.uniform(-4.0, 4.0))
        sub = _nearest_subtuft(yaw)
        jit = Vector((rng.uniform(-0.014, 0.014), rng.uniform(-0.014, 0.014), 0.0))
        base_pt = _clamp_root(sub * 0.62 + jit, max_r=0.095)
        cup = rng.uniform(0.052, 0.068)
        twist_deg = rng.uniform(-10.0, 10.0)
        warm_boost = 0.12 if tile == "sunlit_gold" else 0.08
        emit_card(
            base_pt, yaw, pitch_deg, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 0), PLUME_WIDTH_PROFILE, sub, warm_boost,
        )

    # Reverse card winding so geometric normals face upward (+Z) instead of downward (-Z),
    # aligning every face normal with upward-biased custom split normals (`cn . fn > 0`).
    bmesh.ops.reverse_faces(bm, faces=bm.faces)

    obj = obj_from_bm("GTA_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    apply_ground_normals(me, center_z=0.04, up_weight=0.76, radial_weight=0.24)
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.48, root_ao=0.54, tip_warm=0.08)
    return obj
