# Low spreading Slavic riverbank fine-grass & mossy-turf understory carpet
# (`river_understory_grass_01`) for Byliny ("За Калиновым мостом") — Round 2 AAA rebuild:
# ONE ultra-clean low-poly object `RUG_foliage` (material `[M("leaf")]`, 376 tris <= 380):
#   1. Base layer — 5 asymmetrically sized, tightly overlapping low domed mossy-turf cushions
#      (`dense_low`: 5 circular 8-spoke 2-ring convex 24-tri loaves across R = 0.03..0.22 m
#      + 3 tucked rounded 8-tri diagonal valley pillows = 144 tris) hugging Z = 0.00..0.082 m
#      with smooth curved rims, zero straight edges, zero hexagonal starfish bays, and zero
#      bare interior ground holes across a ~0.95 x 0.91 m organically asymmetric footprint.
#   2. Upper layer — 29 soft lower-pitched curved bold grass sprays (29 x 8 = 232 tris):
#      - 12 olive meadow grass sprays (`mid_green`),
#      - 8 warm golden-ochre wild-oat accent sprays (`sunlit_gold`),
#      - 9 open olive-bronze outer feathering sprays (`airy_outer`),
#      rooted directly in the mossy turf shoulders (`base_z = 0.012..0.048 m`) as asymmetric
#      breeze-swept meadow drifts covering core, mid-shoulders, and outer rim continuously
#      (`pitch = 38..60 deg`, `bend = 32..50 deg`, Z = 0.09..0.24 m) — zero bullseye center,
#      zero concentric bare moss moat, zero circular wreath, and zero X-card creases.
#   3. 100% upward geometric face winding aligned with terrain-blended custom split normals
#      (`cn . fn > 0` on every face), `apply_ground_normals`, and root-to-tip `occlusion` COLOR_0.

import math
import random
import bmesh
from mathutils import Vector

SEED = 9137

# Tight UV boxes from the rebuilt bold 2x2 atlas `foliage_understory_grass/tiles.json`
# (Blender V=0 bottom, V=1 top).
GRASS_TILES = {
    "dense_low":   (0.0234, 0.4766, 0.0947, 0.4053),  # bottom_left: scalloped mossy-turf cushion
    "airy_outer":  (0.5332, 0.9678, 0.0488, 0.4639),  # bottom_right: open olive-bronze outer spray
    "mid_green":   (0.0342, 0.4619, 0.5313, 0.9648),  # top_left: bold olive-green meadow spray
    "sunlit_gold": (0.5645, 0.9492, 0.5273, 0.9707),  # top_right: warm golden-ochre oat grass
}

# 3-row (segs=2) tapered botanical width profiles for add_arched_card -> 8 tris per cupped spray
_MID_PROFILE = (0.88, 1.05, 0.78)
_GOLD_PROFILE = (0.86, 1.04, 0.76)
_AIRY_PROFILE = (0.88, 1.05, 0.80)


def _make_loaf_grid(phase_rad=0.0):
    """Build a 17-vertex, 24-triangle circular 2-ring convex mossy-turf cushion in normalized
    (sn, tn) coords. Both the inner shoulder ring (8 spokes, r~0.58, z_fac~0.76) and outer rim
    (8 spokes, r~0.96, z_fac~0.00..0.04) follow a smooth organic ellipse so zero straight edges
    appear from 55 deg at any 360-deg rotation."""
    verts = [(0.0, 0.0, 1.00)]
    for k in range(8):
        ang = k * (math.pi * 0.25) + phase_rad
        r_in = 0.58 * (1.0 + 0.045 * math.sin(3.0 * ang + 0.5))
        z_in = 0.76 + 0.04 * math.cos(2.0 * ang + 0.4)
        verts.append((r_in * math.cos(ang), r_in * math.sin(ang), z_in))
    for k in range(8):
        ang = k * (math.pi * 0.25) + phase_rad
        r_out = min(0.99, 0.96 * (1.0 + 0.035 * math.cos(3.0 * ang - 0.5)))
        z_out = 0.00 if (k % 2 == 0) else 0.04
        verts.append((r_out * math.cos(ang), r_out * math.sin(ang), z_out))
    return verts


# 24 CCW (+Z) triangles for the 17-vert 8-spoke 2-ring elliptical dome
_LOAF_TRIS = tuple(
    [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)]
    + [(1 + k, 9 + k, 9 + (k + 1) % 8) for k in range(8)]
    + [(1 + k, 9 + (k + 1) % 8, 1 + (k + 1) % 8) for k in range(8)]
)

# 9-vertex, 8-triangle rounded-circle domed pillow for tucked valley shoulders
_PILLOW_GRID = (
    (-0.72, -0.72, 0.00),  # 0: SW rim
    ( 0.00, -0.98, 0.12),  # 1: S rim
    ( 0.72, -0.72, 0.00),  # 2: SE rim
    (-0.98,  0.00, 0.12),  # 3: W rim
    ( 0.00,  0.00, 1.00),  # 4: crown
    ( 0.98,  0.00, 0.12),  # 5: E rim
    (-0.72,  0.72, 0.00),  # 6: NW rim
    ( 0.00,  0.98, 0.12),  # 7: N rim
    ( 0.72,  0.72, 0.00),  # 8: NE rim
)

_PILLOW_TRIS = (
    (0, 1, 4), (1, 2, 4), (2, 5, 4), (5, 8, 4),
    (8, 7, 4), (7, 6, 4), (6, 3, 4), (3, 0, 4),
)


def _add_turf_cushion(bm, uv_layer, face_meta, center_xy, base_z, rx, ry, dome_h,
                      yaw_deg, tilt_deg, plump=True, phase_deg=0.0,
                      flip_u=False, flip_v=False, jitter=1.0, warm_boost=0.0):
    """Build one sculpted domed mossy-turf cushion (`dense_low`: 24-tri 2-ring loaf or
    8-tri rounded valley pillow) grounded cleanly onto Z = 0.0."""
    u0, u1, v0, v1 = GRASS_TILES["dense_low"]
    cx, cy = center_xy
    yaw = math.radians(yaw_deg)
    cyaw, syaw = math.cos(yaw), math.sin(yaw)

    fwd = Vector((cyaw, syaw, 0.0))
    right = Vector((-syaw, cyaw, 0.0))
    tilt_rad = math.radians(tilt_deg)
    ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

    fwd_t = fwd * ct - Vector((0.0, 0.0, st))
    up_t = fwd * st + Vector((0.0, 0.0, ct))
    origin = Vector((cx, cy, base_z))

    grid = _make_loaf_grid(math.radians(phase_deg)) if plump else _PILLOW_GRID
    tris = _LOAF_TRIS if plump else _PILLOW_TRIS

    bm_verts = []
    uvs = []
    for sn, tn, z_fac in grid:
        lx = sn * rx
        ly = tn * ry
        lz = z_fac * dome_h
        p = origin + right * lx + fwd_t * ly + up_t * lz
        p.z = max(0.0, p.z)
        bm_verts.append(bm.verts.new(p))

        un = 0.5 + 0.5 * sn
        vn = 0.5 + 0.5 * tn
        if flip_u:
            un = 1.0 - un
        if flip_v:
            vn = 1.0 - vn
        uvs.append((u0 + un * (u1 - u0), v0 + vn * (v1 - v0)))

    meta = (Vector((cx, cy, base_z + 0.5 * dome_h)), jitter, warm_boost)
    for tri in tris:
        f = bm.faces.new((bm_verts[tri[0]], bm_verts[tri[1]], bm_verts[tri[2]]))
        f.material_index = 0
        f.smooth = True
        for lp, vi in zip(f.loops, tri):
            lp[uv_layer].uv = uvs[vi]
        face_meta.append(meta)


def _align_upward_winding(bm, center_z=0.0, up_weight=0.88, radial_weight=0.12):
    """Ensure 100% of mesh faces have geometric winding aligned with `apply_ground_normals`
    (`cn . fn > 0`) so double-sided foliage cards never flip their custom split normals
    downward into the terrain in Cycles or WebGPU/glTF."""
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        rad = Vector((c.x, c.y, max(0.0, c.z - center_z) * 0.4))
        rad = rad.normalized() if rad.length > 1e-5 else Vector((0.0, 0.0, 1.0))
        cn = Vector((rad.x * radial_weight, rad.y * radial_weight, up_weight + rad.z * radial_weight))
        cn.normalize()
        if f.normal.dot(cn) < 0.0:
            f.normal_flip()
    bm.normal_update()


def build(sc, col):
    rng = random.Random(SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    # -------------------------------------------------------------------------
    # 1. Base Layer: 5 Asymmetrically Sized, Tightly Overlapping Low Domed
    #    Mossy-Turf Cushions + 3 Rounded Valley Shoulders (`dense_low`: 144 tris)
    #    Low ground-hugging moss-and-clover bed (Z = 0.00..0.080 m) spread across
    #    R = 0.03..0.23 m as an organically asymmetric meadow sod patch (slightly
    #    fuller WNW & ESE, softly scalloped N/S) with zero starfish bays & zero hole.
    #    (center_xy, base_z, rx, ry, dome_h, yaw_deg, tilt_deg, plump, phase_deg, fu, fv)
    # -------------------------------------------------------------------------
    turf_cushions = [
        # 5 asymmetrically sized low 24-tri rounded mossy-turf loaves (120 tris)
        ((-0.215,  0.065), 0.005, 0.278, 0.228, 0.070,  154.0,  9.0, True,  14.0, False, False),
        (( 0.220, -0.070), 0.005, 0.268, 0.216, 0.066,  -26.0,  9.5, True, -18.0, True,  False),
        ((-0.015,  0.220), 0.006, 0.270, 0.232, 0.072,  102.0, 10.0, True,  22.0, False, True),
        ((-0.070, -0.210), 0.004, 0.258, 0.220, 0.066, -112.0, 10.0, True, -12.0, True,  True),
        (( 0.025, -0.010), 0.008, 0.246, 0.210, 0.066,   36.0,  6.0, True,   8.0, False, False),

        # 3 tucked rounded 8-tri diagonal valley pillows sealing inner seams (24 tris)
        (( 0.135, -0.175), 0.003, 0.205, 0.170, 0.056,  -48.0, 12.0, False,  0.0, False, True),
        (( 0.160,  0.135), 0.004, 0.192, 0.162, 0.058,   40.0, 12.0, False,  0.0, True,  False),
        ((-0.175,  0.155), 0.004, 0.198, 0.168, 0.058,  132.0, 12.0, False,  0.0, False, False),
    ]

    for c_xy, bz, rx, ry, dh, yaw_d, tilt_d, plump, ph_d, fu, fv in turf_cushions:
        _add_turf_cushion(
            bm, uv_layer, face_meta,
            center_xy=c_xy, base_z=bz, rx=rx, ry=ry, dome_h=dh,
            yaw_deg=yaw_d, tilt_deg=tilt_d, plump=plump, phase_deg=ph_d,
            flip_u=fu, flip_v=fv,
            jitter=rng.uniform(0.93, 1.04), warm_boost=-0.02,
        )

    # -------------------------------------------------------------------------
    # 2. Upper Layer A: Bold Olive-Green Meadow Grass Sprays (`mid_green`:
    #    12 cupped 8-tri sprays = 96 tris)
    #    Rooted INSIDE the upper moss cushion layer (`base_z = 0.028..0.048 m` so
    #    bold grass blades emerge immediately across the entire carpet — eliminating
    #    any bare concentric moss moat!) and arranged as asymmetric breeze-swept
    #    drifts (pitch = 44..60 deg, bend = 32..46 deg, Z = 0.15..0.240 m).
    #    (base_xyz, yaw_deg, pitch_deg, length, width, bend_deg, cup, twist_deg, flip_u)
    # -------------------------------------------------------------------------
    mid_green_specs = [
        # Drift 1: Central-WNW lush meadow core (3 staggered sprays, zero X-cross)
        ((-0.140,  0.015, 0.042),   16.0, 56.0, 0.258, 0.268, 36.0, -0.056,  5.0, False),
        ((-0.045,  0.105, 0.044),  118.0, 55.0, 0.248, 0.260, 37.0, -0.054, -5.0, True),
        ((-0.185,  0.105, 0.034),  162.0, 49.0, 0.232, 0.252, 41.0, -0.054,  6.0, False),

        # Drift 2: Central-ESE broad meadow body (3 staggered sprays)
        (( 0.020, -0.065, 0.044),   48.0, 59.0, 0.262, 0.268, 33.0, -0.058, -4.0, False),
        (( 0.135, -0.025, 0.040),  -22.0, 53.0, 0.244, 0.258, 38.0, -0.056,  5.0, True),
        (( 0.115,  0.115, 0.038),   34.0, 52.0, 0.242, 0.256, 39.0, -0.054, -5.0, False),

        # Drift 3: South-central & SW lush cushions (3 staggered sprays sweeping over S moss)
        ((-0.090, -0.145, 0.036),  -64.0, 52.0, 0.242, 0.262, 40.0, -0.056,  4.0, True),
        (( 0.075, -0.165, 0.034), -138.0, 51.0, 0.236, 0.256, 41.0, -0.054, -6.0, False),
        ((-0.195, -0.085, 0.030), -148.0, 47.0, 0.228, 0.250, 43.0, -0.054,  5.0, False),

        # Drift 4: North & far-flank bridging sprays (3 sprays)
        ((-0.025,  0.195, 0.032),   74.0, 51.0, 0.236, 0.256, 39.0, -0.056, -4.0, True),
        (( 0.215, -0.105, 0.028),  -42.0, 46.0, 0.226, 0.248, 44.0, -0.054,  5.0, False),
        ((-0.115,  0.185, 0.032),  134.0, 50.0, 0.232, 0.250, 40.0, -0.054, -5.0, True),
    ]

    for b_xyz, yaw_d, pitch_d, ln, wd, bend_d, cup, tw_d, fu in mid_green_specs:
        add_arched_card(
            bm, uv_layer, face_meta, GRASS_TILES,
            base_pt=Vector(b_xyz),
            yaw=math.radians(yaw_d),
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d, cup=cup, twist_deg=tw_d,
            tile_name="mid_green", flip_u=fu,
            meta_tuple=(Vector(b_xyz), rng.uniform(0.94, 1.05), 0.03),
            segs=2, width_profile=_MID_PROFILE, min_z=0.0,
        )

    # -------------------------------------------------------------------------
    # 3. Upper Layer B: Warm Golden-Ochre Wild-Oat Accent Sprays (`sunlit_gold`:
    #    8 cupped 8-tri sprays = 64 tris)
    #    Rooted across inner & mid shoulders (`base_z = 0.030..0.048 m`) with
    #    organic oblique sweeping arcs so golden wild-oat seed heads weave evenly
    #    across the whole meadow carpet (peak Z ~ 0.238..0.242 m).
    # -------------------------------------------------------------------------
    sunlit_gold_specs = [
        # Crown & mid-cushion golden oat sprays (zero concentric ring!)
        ((-0.020,  0.020, 0.046),  -32.0, 59.0, 0.258, 0.246, 34.0, -0.054,  5.0, False),
        (( 0.075,  0.045, 0.042),  154.0, 56.0, 0.248, 0.242, 36.0, -0.054, -5.0, True),
        ((-0.115, -0.045, 0.038),  -96.0, 53.0, 0.240, 0.238, 38.0, -0.054,  4.0, False),
        (( 0.035,  0.145, 0.038),   96.0, 54.0, 0.242, 0.238, 38.0, -0.055, -4.0, True),
        (( 0.165,  0.035, 0.034),    8.0, 51.0, 0.236, 0.234, 40.0, -0.054,  6.0, False),
        ((-0.170,  0.035, 0.034), -174.0, 50.0, 0.234, 0.234, 41.0, -0.054, -5.0, True),
        (( 0.110, -0.125, 0.034),  -58.0, 50.0, 0.234, 0.234, 41.0, -0.054,  4.0, False),
        ((-0.055, -0.125, 0.036),   68.0, 54.0, 0.242, 0.238, 38.0, -0.054, -4.0, True),
    ]

    for b_xyz, yaw_d, pitch_d, ln, wd, bend_d, cup, tw_d, fu in sunlit_gold_specs:
        add_arched_card(
            bm, uv_layer, face_meta, GRASS_TILES,
            base_pt=Vector(b_xyz),
            yaw=math.radians(yaw_d),
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d, cup=cup, twist_deg=tw_d,
            tile_name="sunlit_gold", flip_u=fu,
            meta_tuple=(Vector(b_xyz), rng.uniform(0.96, 1.06), 0.14),
            segs=2, width_profile=_GOLD_PROFILE, min_z=0.0,
        )

    # -------------------------------------------------------------------------
    # 4. Upper Layer C: Soft Lower-Pitched Outer Feathering Sprays (`airy_outer`:
    #    9 cupped 8-tri sprays = 72 tris)
    #    Rooted cleanly inside the outer moss shoulders (`base_z = 0.014..0.024 m`)
    #    and sweeping gently outward (`pitch = 38..45 deg`, `bend = 44..50 deg`)
    #    at asymmetric spacing so feathery olive-bronze blades soften the 360-deg
    #    rim onto the painted riverbank ground.
    # -------------------------------------------------------------------------
    airy_outer_specs = [
        # (bx, by, bz, yaw_deg, pitch_deg, length, width, bend_deg, flip_u)
        (-0.265,  0.095, 0.020,  150.0, 41.0, 0.208, 0.244, 46.0, False),
        (-0.255, -0.055, 0.018, -166.0, 39.0, 0.206, 0.240, 48.0, True),
        (-0.145, -0.228, 0.016, -124.0, 39.0, 0.214, 0.248, 48.0, False),
        (-0.010, -0.240, 0.016,  -84.0, 38.0, 0.216, 0.250, 49.0, True),
        ( 0.145, -0.215, 0.016,  -44.0, 39.0, 0.210, 0.244, 48.0, False),
        ( 0.265, -0.055, 0.018,  -16.0, 40.0, 0.208, 0.242, 47.0, True),
        ( 0.220,  0.145, 0.020,   30.0, 42.0, 0.206, 0.240, 45.0, False),
        ( 0.065,  0.250, 0.020,   76.0, 42.0, 0.210, 0.242, 45.0, True),
        (-0.135,  0.240, 0.020,  120.0, 41.0, 0.210, 0.240, 46.0, False),
    ]

    for idx, (bx, by, bz, yaw_d, pitch_d, ln, wd, bend_d, fu) in enumerate(airy_outer_specs):
        add_arched_card(
            bm, uv_layer, face_meta, GRASS_TILES,
            base_pt=Vector((bx, by, bz)),
            yaw=math.radians(yaw_d),
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d,
            cup=-0.054 if (idx % 2 == 0) else -0.048,
            twist_deg=5.0 if fu else -5.0,
            tile_name="airy_outer", flip_u=fu,
            meta_tuple=(Vector((bx, by, bz)), rng.uniform(0.92, 1.05), 0.05),
            segs=2, width_profile=_AIRY_PROFILE, min_z=0.0,
        )

    # Align 100% of triangle geometric normals upward with terrain-blended custom normals (cn . fn > 0)
    _align_upward_winding(bm, center_z=0.0, up_weight=0.88, radial_weight=0.12)

    # -------------------------------------------------------------------------
    # Finalize single mesh `RUG_foliage` + custom ground normals + COLOR_0 AO
    # -------------------------------------------------------------------------
    obj = obj_from_bm("RUG_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Terrain-blended predominantly +Z custom split normals (seamless riverbank grounding)
    apply_ground_normals(me, center_z=0.0, up_weight=0.88, radial_weight=0.12)

    # Root-to-tip & center-to-outer grounding AO + warm tip tint in COLOR_0 ("occlusion")
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.50, root_ao=0.58, tip_warm=0.06)
    return obj
