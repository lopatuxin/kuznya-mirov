# Damp Slavic waterline riverbank understory carpet (`river_understory_shore_01`) for Byliny:
# ONE ultra-clean low-poly object `RUS_foliage` (material `[M("leaf")]`, <= 380 tris):
#   1. Plump domed 3D moss cushions with creeping marsh-marigold & fallen amber autumn leaves
#      (`dense_low`: 4 rounded 8-spoke 2-ring convex 24-tri primary lobes + 4 tucked 8-tri
#      diagonal valley skirts + 1 recessed 8-tri central moss bridge = 136 tris). The raised
#      inner shoulder ring follows a smooth 8-spoke circle (zero flat 12-o'clock horizon edge)
#      while the outer rim encloses the full alpha margin (+-0.92 corners) so zero polygon
#      edges ever clip opaque moss or marsh-marigold leaves at any 360-deg rotation.
#   2. Rising arching baby sedge shoots (`mid_green`, 11 cupped 2-segment arched cards = 88 tris)
#      and delicate miniature young fernlets (`sunlit_gold`, 10 cupped 2-segment arched cards =
#      80 tris, including a dedicated north-rim overhanging fernlet across Y=+0.34..+0.44 m)
#      rooted deep inside the moss valleys & shoulders up to Z=0.18..0.26 m.
#   3. Overhanging wet-shore grass & rush shoots (`airy_outer`, 9 cupped 2-segment arched
#      cards = 72 tris, including dual north-rim drapes) rooted inside the cushions and
#      draping downward over the 360-deg perimeter.
#   4. Upward geometric face winding aligned with terrain-blended custom split normals
#      (`cn . fn > 0` on 100% of faces), `apply_ground_normals`, and root-to-tip macro AO
#      (`apply_clump_occlusion_vcol`) in vertex color attribute "occlusion".

import math
import random
import bmesh
from mathutils import Vector

SEED = 7319


def _make_loaf_grid(jitter_seed=0.0):
    """Build a 17-vertex, 24-triangle convex 2-ring moss-loaf template in normalized (sn, tn):
    - Inner shoulder ring (verts 1..8): smooth 8-spoke circle (r~0.56, z_fac~0.76) whose
      cardinal points bulge cleanly beyond the diagonals -> rounded 55-deg dome horizon
      with zero straight horizontal cut at 12 o'clock.
    - Outer grounded rim (verts 9..16): covers the full dense_low alpha margin (cardinals
      at +-1.00, corners at +-0.92 in transparent checkerboard) -> zero scissor-clipped leaves."""
    verts = [(0.0, 0.0, 1.00)]
    # 8-spoke circular inner convex shoulder ring
    for k in range(8):
        ang = k * (math.pi * 0.25)
        r_in = 0.56 * (1.0 + 0.045 * math.sin(3.0 * ang + jitter_seed))
        z_in = 0.76 + 0.04 * math.cos(2.0 * ang + jitter_seed * 0.7)
        verts.append((r_in * math.cos(ang), r_in * math.sin(ang), z_in))
    # 8-point outer rim strictly enclosing the opaque dense_low foliage silhouette
    outer_pts = (
        ( 1.00,  0.00, 0.04),  # 9:  E
        ( 0.92,  0.92, 0.00),  # 10: NE
        ( 0.00,  1.00, 0.04),  # 11: N
        (-0.92,  0.92, 0.00),  # 12: NW
        (-1.00,  0.00, 0.04),  # 13: W
        (-0.92, -0.92, 0.00),  # 14: SW
        ( 0.00, -1.00, 0.04),  # 15: S
        ( 0.92, -0.92, 0.00),  # 16: SE
    )
    verts.extend(outer_pts)
    return verts


# 24 CCW (+Z) triangles for the 17-vert 8-spoke 2-ring convex dome
_LOAF_TRIS = tuple(
    [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)]
    + [(1 + k, 9 + k, 9 + (k + 1) % 8) for k in range(8)]
    + [(1 + k, 9 + (k + 1) % 8, 1 + (k + 1) % 8) for k in range(8)]
)

# 9-vertex, 8-triangle domed pillow for tucked valley skirts & central moss bridge
# (outer corners at +-0.92 stay in dense_low's transparent alpha margin -> zero leaf clipping)
_PILLOW_GRID = (
    (-0.92, -0.92, 0.00),  # 0: SW rim
    ( 0.00, -1.00, 0.10),  # 1: S rim
    ( 0.92, -0.92, 0.00),  # 2: SE rim
    (-1.00,  0.00, 0.10),  # 3: W rim
    ( 0.00,  0.00, 1.00),  # 4: crown
    ( 1.00,  0.00, 0.10),  # 5: E rim
    (-0.92,  0.92, 0.00),  # 6: NW rim
    ( 0.00,  1.00, 0.10),  # 7: N rim
    ( 0.92,  0.92, 0.00),  # 8: NE rim
)

_PILLOW_TRIS = (
    (0, 1, 4), (1, 2, 4), (2, 5, 4), (5, 8, 4),
    (8, 7, 4), (7, 6, 4), (6, 3, 4), (3, 0, 4),
)

# 3-row (segs=2) tapered botanical width profiles for add_arched_card -> 8 tris per cupped card
_SEDGE_PROFILE = (0.94, 1.04, 0.72)
_FERN_PROFILE = (0.94, 1.05, 0.74)
_DRAPE_PROFILE = (0.92, 1.02, 0.76)


def _add_moss_cushion(bm, uv_layer, face_meta, center_xy, base_z, rx, ry, dome_h,
                      yaw, tilt_deg, plump=False, jitter_seed=0.0, flip_u=False, flip_v=False,
                      jitter=1.0, warm_boost=0.02, tile_name="dense_low"):
    """Build a sculpted domed 3D moss pillow card (24-tri 8-spoke loaf or 8-tri pillow)."""
    u0, u1, v0, v1 = ATLAS_TILES[tile_name]
    cx, cy = center_xy
    cyaw, syaw = math.cos(yaw), math.sin(yaw)

    fwd = Vector((cyaw, syaw, 0.0))
    right = Vector((-syaw, cyaw, 0.0))
    tilt_rad = math.radians(tilt_deg)
    ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

    fwd_t = fwd * ct - Vector((0.0, 0.0, st))
    up_t = fwd * st + Vector((0.0, 0.0, ct))
    origin = Vector((cx, cy, base_z))

    grid = _make_loaf_grid(jitter_seed) if plump else _PILLOW_GRID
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


def _align_upward_winding(bm, center_z=0.0, up_weight=0.86, radial_weight=0.14):
    """Ensure 100% of mesh faces have geometric winding aligned with `apply_ground_normals`
    (`cn . fn > 0`) so double-sided foliage cards never invert their custom split normals
    into the ground when viewed from 55 deg or the rear hemisphere."""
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
    # 1. Plump Rounded 3D Moss Cushion Carpet (`dense_low`: 4x24 + 5x8 = 136 tris)
    #    4 circular-shouldered 2-ring primary moss lobes (north lobe rotated to 126 deg)
    #    + 4 tucked diagonal valley skirts + 1 recessed central moss bridge sealing (0, 0).
    #    (center_xy, base_z, rx, ry, dome_h, yaw_deg, tilt_deg, plump, j_seed, flip_u, flip_v)
    # -------------------------------------------------------------------------
    moss_cushions = [
        # 4 plump 2-ring primary moss lobes (~0.91 x 0.87 m span, smooth curved horizons)
        ((-0.195, -0.032), 0.014, 0.222, 0.242, 0.132,  174.0, 14.0, True,  0.4, False, False),
        (( 0.200,  0.028), 0.014, 0.224, 0.240, 0.130,   11.0, 14.0, True,  1.9, True,  False),
        (( 0.030, -0.186), 0.013, 0.236, 0.230, 0.128,  -78.0, 15.0, True,  3.2, False, True),
        ((-0.022,  0.178), 0.015, 0.228, 0.224, 0.132,  126.0, 15.5, True,  4.7, True,  True),

        # 4 tucked diagonal valley skirts hugging Z=0 while preserving organic 4-lobe outline
        ((-0.162, -0.138), 0.008, 0.162, 0.145, 0.092, -136.0, 22.0, False, 0.0, True,  False),
        (( 0.165, -0.134), 0.008, 0.162, 0.145, 0.092,  -42.0, 22.0, False, 0.0, False, False),
        ((-0.152,  0.142), 0.010, 0.162, 0.145, 0.096,  134.0, 21.0, False, 0.0, False, True),
        (( 0.156,  0.146), 0.010, 0.162, 0.145, 0.096,   45.0, 21.0, False, 0.0, True,  True),

        # Recessed central moss bridge sealing the core seam with zero pinhole from 55 deg / top
        (( 0.000,  0.005), 0.022, 0.160, 0.142, 0.072, -118.0, 10.0, False, 0.0, True,  False),
    ]

    for c_xy, bz, rx, ry, dh, yaw_d, tilt_d, plump, js, fu, fv in moss_cushions:
        _add_moss_cushion(
            bm, uv_layer, face_meta,
            center_xy=c_xy, base_z=bz, rx=rx, ry=ry, dome_h=dh,
            yaw=math.radians(yaw_d), tilt_deg=tilt_d,
            plump=plump, jitter_seed=js, flip_u=fu, flip_v=fv,
            jitter=rng.uniform(0.94, 1.04), warm_boost=0.02,
        )

    # -------------------------------------------------------------------------
    # 2. Rising Arching Baby Sedge Shoots (`mid_green`: 11 cards x 8 tris = 88 tris)
    #    Rooted deep inside the moss valleys (Z=0.000..0.010) with pitch_base <= 78 deg
    #    so arched blades rise organically to Z=0.22..0.258 m with clean upward winding.
    #    (base_xyz, yaw_deg, pitch_deg, length, width, bend_deg, cup, twist_deg, flip_u)
    # -------------------------------------------------------------------------
    sedge_specs = [
        # Left valley sedge tuft (3 crossed/fanned cards)
        ((-0.235, -0.045, 0.004),  162.0, 75.0, 0.256, 0.260, 39.0, -0.075,  6.0, False),
        ((-0.195,  0.075, 0.008),  116.0, 76.0, 0.250, 0.255, 37.0, -0.070, -5.0, True),
        ((-0.155, -0.125, 0.002), -122.0, 73.0, 0.238, 0.245, 41.0, -0.070,  4.0, False),

        # Center-front signature sedge tuft (3 cards defining the crisp Z ~ 0.258 m apex)
        ((-0.025, -0.065, 0.000),  -56.0, 76.0, 0.278, 0.268, 37.0, -0.075, -5.0, False),
        (( 0.045, -0.040, 0.006),  -16.0, 77.0, 0.268, 0.265, 36.0, -0.070,  6.0, True),
        ((-0.015,  0.030, 0.010),   58.0, 78.0, 0.264, 0.260, 35.0, -0.070, -6.0, False),

        # Right valley sedge tuft (3 crossed/fanned cards)
        (( 0.215, -0.050, 0.004),   16.0, 75.0, 0.258, 0.260, 39.0, -0.075, -5.0, True),
        (( 0.190,  0.075, 0.008),   66.0, 76.0, 0.250, 0.255, 37.0, -0.070,  6.0, False),
        (( 0.155, -0.130, 0.002),  -54.0, 73.0, 0.236, 0.245, 41.0, -0.070, -4.0, True),

        # Back-flank sedge tufts (2 rich cards framing the rear valleys)
        ((-0.118,  0.178, 0.006),  126.0, 74.0, 0.252, 0.260, 40.0, -0.072,  5.0, False),
        (( 0.118,  0.174, 0.006),   54.0, 74.0, 0.250, 0.260, 40.0, -0.072, -5.0, True),
    ]

    for b_xyz, yaw_d, pitch_d, ln, wd, bend_d, cup, tw_d, fu in sedge_specs:
        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=Vector(b_xyz),
            yaw=math.radians(yaw_d),
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d, cup=cup, twist_deg=tw_d,
            tile_name="mid_green", flip_u=fu,
            meta_tuple=(Vector(b_xyz), rng.uniform(0.93, 1.05), 0.04),
            segs=2, width_profile=_SEDGE_PROFILE, min_z=0.0,
        )

    # -------------------------------------------------------------------------
    # 3. Miniature Young Fernlets (`sunlit_gold`: 10 cards x 8 tris = 80 tris)
    #    Delicate young pinnate fronds rising out of the central hollow, back dome,
    #    12-o'clock overhanging north rim (Y=+0.34..+0.44 m), and outer slopes.
    # -------------------------------------------------------------------------
    fern_specs = [
        # Center hollow miniature fernlets (3 cards)
        ((-0.085,  0.030, 0.012),  144.0, 76.0, 0.256, 0.295, 39.0, -0.068, -5.0, False),
        (( 0.080,  0.045, 0.012),   34.0, 76.0, 0.252, 0.290, 39.0, -0.068,  5.0, True),
        (( 0.005, -0.010, 0.014),  -38.0, 75.0, 0.244, 0.285, 41.0, -0.065,  4.0, False),

        # Back moss lobe crown fernlets (3 cards)
        ((-0.062,  0.188, 0.012),  114.0, 73.0, 0.248, 0.290, 44.0, -0.070,  6.0, False),
        (( 0.060,  0.194, 0.012),   68.0, 73.0, 0.246, 0.290, 44.0, -0.070, -6.0, True),
        (( 0.005,  0.125, 0.014),  -12.0, 77.0, 0.242, 0.280, 36.0, -0.065,  4.0, False),

        # Dedicated 12-o'clock north-rim overhanging fernlet scalloping Y = +0.34..+0.44 m
        ((-0.012,  0.252, 0.006),   88.0, 58.0, 0.192, 0.258, 56.0, -0.065,  5.0, False),

        # Stepped shoulder fernlet accents (3 cards tapering organically down left/right slopes)
        ((-0.215,  0.095, 0.008),  154.0, 67.0, 0.214, 0.265, 47.0, -0.065, -4.0, True),
        (( 0.220,  0.085, 0.008),   26.0, 67.0, 0.214, 0.265, 47.0, -0.065,  4.0, False),
        (( 0.265, -0.025, 0.004),  -10.0, 59.0, 0.192, 0.245, 49.0, -0.060,  5.0, False),
    ]

    for b_xyz, yaw_d, pitch_d, ln, wd, bend_d, cup, tw_d, fu in fern_specs:
        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=Vector(b_xyz),
            yaw=math.radians(yaw_d),
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d, cup=cup, twist_deg=tw_d,
            tile_name="sunlit_gold", flip_u=fu,
            meta_tuple=(Vector(b_xyz), rng.uniform(0.96, 1.06), 0.12),
            segs=2, width_profile=_FERN_PROFILE, min_z=0.0,
        )

    # -------------------------------------------------------------------------
    # 4. Overhanging Wet-Shore Grass (`airy_outer`: 9 cards x 8 tris = 72 tris)
    #    Rooted inside the outer moss rim and draping downward over the rounded flanks;
    #    dual north-rim drapes (72 deg & 110 deg) frame 12 o'clock with organic scallops.
    # -------------------------------------------------------------------------
    drape_specs = [
        # (theta_deg, rad_x, rad_y, base_z, pitch_deg, length, width, bend_deg, flip_u)
        (  6.0, 0.242, 0.222, 0.002, 66.0, 0.182, 0.215, 68.0, False),
        ( 72.0, 0.232, 0.240, 0.004, 62.0, 0.186, 0.218, 68.0, False),
        (110.0, 0.236, 0.242, 0.004, 62.0, 0.188, 0.220, 68.0, True),
        (146.0, 0.226, 0.216, 0.004, 68.0, 0.176, 0.210, 67.0, False),
        (178.0, 0.242, 0.222, 0.002, 66.0, 0.182, 0.215, 68.0, True),
        (216.0, 0.222, 0.212, 0.002, 66.0, 0.176, 0.210, 68.0, False),
        (256.0, 0.212, 0.228, 0.002, 66.0, 0.178, 0.212, 68.0, True),
        (294.0, 0.218, 0.218, 0.002, 66.0, 0.176, 0.210, 68.0, False),
        (332.0, 0.232, 0.212, 0.002, 66.0, 0.178, 0.212, 68.0, True),
    ]

    for idx, (th_d, rx, ry, bz, pitch_d, ln, wd, bend_d, fu) in enumerate(drape_specs):
        th = math.radians(th_d)
        bx = rx * math.cos(th)
        by = ry * math.sin(th)
        yaw = th + (math.radians(30.0) if fu else math.radians(-30.0))
        add_arched_card(
            bm, uv_layer, face_meta, ATLAS_TILES,
            base_pt=Vector((bx, by, bz)),
            yaw=yaw,
            pitch_base=math.radians(pitch_d),
            length=ln, width=wd,
            bend_deg=bend_d,
            cup=-0.062 if (idx % 2 == 0) else -0.055,
            twist_deg=6.0 if fu else -6.0,
            tile_name="airy_outer", flip_u=fu,
            meta_tuple=(Vector((bx, by, bz)), rng.uniform(0.92, 1.04), 0.05),
            segs=2, width_profile=_DRAPE_PROFILE, min_z=0.0,
        )

    # Align geometric triangle winding upward with target ground split normals (cn . fn > 0)
    _align_upward_winding(bm, center_z=0.0, up_weight=0.86, radial_weight=0.14)

    # -------------------------------------------------------------------------
    # Finalize single mesh `RUS_foliage` + custom ground normals + COLOR_0 AO
    # -------------------------------------------------------------------------
    obj = obj_from_bm("RUS_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    apply_ground_normals(me, center_z=0.0, up_weight=0.86, radial_weight=0.14)
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.48, root_ao=0.56, tip_warm=0.06)
    return obj
