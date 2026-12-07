# Byliny AAA riverbank cascading sedge tussock (`river_sedge_01`):
# - Single object `RSG_foliage` (material `[M("leaf")]`, <= 600 tris) built via `foliage_kit.py`.
# - Dynamically loads tight UV rects from `foliage_sedge/tiles.json` (bold 12-18 mm sword-ribbon
#   sedge atlas, straight-to-gently-fanning upward blades in all 4 quadrants).
# - 51 sculpted gently cupped arched botanical cards (588 tris):
#     * 21 outer draping fountain cards (`mid_green` & `airy_outer`, segs=3, 12 tris each,
#       bend_deg=55..78): 3 interleaved smooth cascade sub-tiers draping gracefully outward to
#       kiss the riverbank lip (Z=0.00..0.05 m at R=0.47..0.52 m) without curling inward.
#     * 14 mid fuller body cards (`dense_low` & `mid_green`, segs=3, 12 tris each,
#       bend_deg=42..60): rich dark-emerald dome shoulder volume for the 55-deg camera.
#     * 10 upper airy crown & splayed seed-spike shoots (segs=3, 12 tris each):
#       4 splayed `sunlit_gold` seed-spike shoots (`pitch_base=0.96..1.18`, `bend_deg=35..48`,
#       `r0=0.06..0.10 m`) radiating organically outward + 6 upper airy/crown shoots reaching
#       Z=0.56..0.76 m (zero center shaving-brush).
#     * 6 low-seated staggered inner core shoots (`dense_low` & `mid_green`, segs=2, 8 tris each,
#       `z0=0.02..0.06 m`, narrow base profile, subtle cup) emerging naturally from the heart
#       with zero folded polygon V-crease.
# - Upward sky-facing per-card geometric winding (`geom_normal.z > 0` on all tiers), dome
#   custom split normals around (0, 0, 0.24), and root-to-tip COLOR_0 `occlusion`.

import json
import math
import os
import random
import bmesh
from mathutils import Vector


SEDGE_SEED = 7321
DOME_CENTER = Vector((0.0, 0.0, 0.24))
DOME_UP_BIAS = 0.72
DOME_WEIGHT = 0.78


def _load_atlas_tiles():
    """Load fresh UV bounding boxes from `foliage_sedge/tiles.json` next to FOLIAGE_ATLAS
    (falls back to `ATLAS_TILES` from dims.py if missing)."""
    tiles = dict(ATLAS_TILES)
    tiles_path = os.path.join(os.path.dirname(FOLIAGE_ATLAS), "tiles.json")
    if os.path.exists(tiles_path):
        with open(tiles_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw = data.get("tiles", {})
        role_map = {
            "dense_low": "bottom_left",
            "airy_outer": "bottom_right",
            "mid_green": "top_left",
            "sunlit_gold": "top_right",
        }
        for role, quad in role_map.items():
            if quad in raw and "uv" in raw[quad]:
                tiles[role] = tuple(raw[quad]["uv"])
    return tiles


def _elliptical_scale(yaw, sx=1.028, sy=0.978):
    """Subtle plan-view oval matching SIZE (X=1.05 m, Y=1.00 m) while keeping 360-deg poise."""
    cx, cy = math.cos(yaw), math.sin(yaw)
    return math.hypot(cx * sx, cy * sy)


def _warm_for_tile(tile_name):
    if tile_name == "sunlit_gold":
        return 0.14
    if tile_name == "airy_outer":
        return 0.05
    if tile_name == "dense_low":
        return -0.04
    return 0.0


def build(sc, col):
    rng = random.Random(SEDGE_SEED)
    atlas_tiles = _load_atlas_tiles()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    def emit_card(base_pt, yaw, pitch_base, length, width, bend_deg, cup, twist_deg,
                  tile_name, flip_u, width_profile, min_z=0.0):
        jitter = rng.uniform(0.93, 1.04)
        meta = (DOME_CENTER, jitter, _warm_for_tile(tile_name))
        n_before = len(bm.faces)
        add_arched_card(
            bm, uv_layer, face_meta, atlas_tiles,
            base_pt=base_pt,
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
            width_profile=width_profile,
            min_z=min_z,
            mat_index=0,
        )
        bm.faces.ensure_lookup_table()
        new_faces = bm.faces[n_before:]
        nz_area_sum = 0.0
        for f in new_faces:
            f.normal_update()
            nz_area_sum += f.normal.z * f.calc_area()
        # Flip add_arched_card() downward (-cos(ang)*Z) winding so every card faces skyward (nz > 0)
        if nz_area_sum < 0.0:
            for f in new_faces:
                f.normal_flip()

    # ------------------------------------------------------------------
    # 1. Outer draping fountain ring (21 cards x 12 tris = 252 tris)
    #    3 interleaved waterfall sub-tiers (7 each), smooth bend_deg 55..78
    #    so bold sword-ribbon blades cascade outward to the riverbank lip
    #    without double-bending or curling back inward.
    # ------------------------------------------------------------------
    n_outer = 21
    for i in range(n_outer):
        yaw = (2.0 * math.pi * i / n_outer) + rng.uniform(-0.075, 0.075)
        esc = _elliptical_scale(yaw, sx=1.028, sy=0.978)
        sub = i % 3
        tile = "mid_green" if (i % 5 not in (1, 3)) else "airy_outer"
        if sub == 0:
            # Ground-kissing lowest waterfall skirt (Z_tip ~0.00..0.04 m at R=0.47..0.52 m)
            r0 = rng.uniform(0.088, 0.115) * esc
            pitch_base = rng.uniform(0.54, 0.66)
            bend_deg = rng.uniform(64.0, 76.0)
            length = rng.uniform(0.415, 0.448) * esc
            width = rng.uniform(0.37, 0.44)
            width_profile = [0.36, 0.92, 0.98, 0.66]
        elif sub == 1:
            # Mid-low cascading bridge curtain (Z_tip ~0.07..0.15 m at R=0.45..0.50 m)
            r0 = rng.uniform(0.080, 0.106) * esc
            pitch_base = rng.uniform(0.74, 0.88)
            bend_deg = rng.uniform(65.0, 77.0)
            length = rng.uniform(0.435, 0.470) * esc
            width = rng.uniform(0.38, 0.45)
            width_profile = [0.36, 0.94, 0.98, 0.68]
        else:
            # Upper-outer cascading fountain arches (Z_tip ~0.22..0.32 m at R=0.42..0.47 m)
            r0 = rng.uniform(0.068, 0.095) * esc
            pitch_base = rng.uniform(1.04, 1.18)
            bend_deg = rng.uniform(55.0, 68.0)
            length = rng.uniform(0.465, 0.505) * esc
            width = rng.uniform(0.37, 0.44)
            width_profile = [0.38, 0.94, 0.98, 0.70]

        base_pt = Vector((math.cos(yaw) * r0, math.sin(yaw) * r0, 0.0))
        cup = rng.uniform(0.045, 0.065)
        twist_deg = rng.uniform(-9.0, 9.0)
        emit_card(
            base_pt, yaw, pitch_base, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 1), width_profile, min_z=0.0,
        )

    # ------------------------------------------------------------------
    # 2. Mid fuller body ring (14 cards x 12 tris = 168 tris)
    #    Rich dark-emerald (`dense_low`) + `mid_green` volume building the
    #    rounded cascading dome shoulder (Z=0.36..0.52 m, R=0.33..0.42 m).
    # ------------------------------------------------------------------
    n_mid = 14
    for i in range(n_mid):
        yaw = (2.0 * math.pi * (i + 0.35) / n_mid) + rng.uniform(-0.08, 0.08)
        esc = _elliptical_scale(yaw, sx=1.015, sy=0.985)
        tile = "dense_low" if (i % 3 != 2) else "mid_green"
        r0 = rng.uniform(0.050, 0.082) * esc
        pitch_base = rng.uniform(1.20, 1.33)
        bend_deg = rng.uniform(42.0, 58.0)
        length = rng.uniform(0.52, 0.58) * esc
        width = rng.uniform(0.35, 0.42)
        cup = rng.uniform(0.040, 0.060)
        twist_deg = rng.uniform(-11.0, 11.0)
        base_pt = Vector((math.cos(yaw) * r0, math.sin(yaw) * r0, 0.0))
        emit_card(
            base_pt, yaw, pitch_base, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 0), [0.38, 0.94, 0.96, 0.68], min_z=0.0,
        )

    # ------------------------------------------------------------------
    # 3. Upper airy crown & splayed seed-spike shoots (10 cards x 12 tris = 120 tris)
    #    4 widely splayed `sunlit_gold` seed-spike shoots (`pitch_base=0.96..1.18`,
    #    `bend=35..48`, `r0=0.06..0.10 m`) radiating organically outward instead of
    #    bunching in the center + 6 feathery upper arching crown shoots to 0.76 m.
    # ------------------------------------------------------------------
    splayed_gold_specs = [
        # (yaw_rad, r0, pitch_base, bend_deg, length, width, tile)
        (0.58,  0.065, 1.18, 36.0, 0.680, 0.34, "sunlit_gold"),  # upper-right-back splayed spikes (~Z=0.53 m)
        (-0.82, 0.082, 1.08, 42.0, 0.620, 0.35, "sunlit_gold"),  # front-right splayed spikes (~Z=0.42 m)
        (-2.42, 0.092, 0.99, 46.0, 0.580, 0.34, "sunlit_gold"),  # front-left splayed spikes (~Z=0.35 m)
        (2.38,  0.074, 1.13, 39.0, 0.650, 0.34, "sunlit_gold"),  # upper-left-back splayed spikes (~Z=0.48 m)
    ]
    for i, (yaw, r0, pitch_base, bend_deg, length, width, tile) in enumerate(splayed_gold_specs):
        esc = _elliptical_scale(yaw, sx=1.015, sy=0.985)
        base_pt = Vector((math.cos(yaw) * r0 * esc, math.sin(yaw) * r0 * esc, 0.0))
        cup = rng.uniform(0.035, 0.052)
        twist_deg = rng.uniform(-10.0, 10.0)
        emit_card(
            base_pt, yaw, pitch_base, length * esc, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 1), [0.36, 0.94, 0.90, 0.58], min_z=0.0,
        )

    # 6 upper airy & tall arching crown shoots (gracefully leaning off-center, zero center brush)
    upper_specs = [
        # (yaw_rad, r0, pitch_base, bend_deg, length, width, tile)
        (1.88,  0.052, 1.37, 33.0, 0.855, 0.27, "sunlit_gold"),  # tallest off-center plume (~Z=0.76 m)
        (0.76,  0.056, 1.32, 36.0, 0.705, 0.30, "airy_outer"),   # tall back-right airy shoot (~Z=0.64 m)
        (-1.24, 0.055, 1.29, 39.0, 0.675, 0.32, "airy_outer"),   # front-right upper crown (~Z=0.58 m)
        (2.74,  0.058, 1.24, 44.0, 0.665, 0.33, "mid_green"),    # upper-left shoulder crown (~Z=0.53 m)
        (1.16,  0.050, 1.32, 36.0, 0.685, 0.32, "airy_outer"),   # back upper crown (~Z=0.61 m)
        (-2.22, 0.056, 1.27, 41.0, 0.645, 0.32, "mid_green"),    # front-left upper crown (~Z=0.55 m)
    ]
    for i, (yaw, r0, pitch_base, bend_deg, length, width, tile) in enumerate(upper_specs):
        base_pt = Vector((math.cos(yaw) * r0, math.sin(yaw) * r0, 0.0))
        cup = rng.uniform(0.035, 0.050)
        twist_deg = rng.uniform(-11.0, 11.0)
        wp = [0.36, 0.92, 0.80, 0.42] if i == 0 else [0.36, 0.94, 0.88, 0.52]
        emit_card(
            base_pt, yaw, pitch_base, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 0), wp, min_z=0.0,
        )

    # ------------------------------------------------------------------
    # 4. Inner emerging core shoots (6 cards x 8 tris = 48 tris)
    #    Low-seated (z0=0.02..0.06 m), narrow-based, gently cupped dark-emerald
    #    shoots at staggered irregular azimuths; 3 cross gently across the core
    #    with slender mid-blades so neither a pinhole nor a folded polygon shows.
    # ------------------------------------------------------------------
    inner_azimuths = (0.18, 1.34, 2.26, 3.38, 4.48, 5.56)
    for i, yaw_base in enumerate(inner_azimuths):
        yaw = yaw_base + rng.uniform(-0.14, 0.14)
        tile = "dense_low" if (i % 3 != 1) else "mid_green"
        r0 = rng.uniform(-0.032, -0.016) if (i % 2 == 0) else rng.uniform(0.012, 0.038)
        z0 = rng.uniform(0.020, 0.058)
        base_pt = Vector((math.cos(yaw) * r0, math.sin(yaw) * r0, z0))
        pitch_base = rng.uniform(1.02, 1.26)
        bend_deg = rng.uniform(34.0, 48.0)
        length = rng.uniform(0.35, 0.44)
        width = rng.uniform(0.26, 0.33)
        cup = rng.uniform(0.025, 0.040)
        twist_deg = rng.uniform(-12.0, 12.0)
        emit_card(
            base_pt, yaw, pitch_base, length, width, bend_deg, cup, twist_deg,
            tile, (i % 2 == 1), [0.28, 0.82, 0.62], min_z=0.005,
        )

    obj = obj_from_bm("RSG_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    apply_dome_normals(me, face_meta, dome_weight=DOME_WEIGHT, up_bias=DOME_UP_BIAS)
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.54, root_ao=0.50, tip_warm=0.08)
    return obj
