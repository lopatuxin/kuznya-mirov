# Low creeping Slavic riverbank clover & broadleaf groundcover understory
# (`river_understory_clover_01`), built for Byliny ("За Калиновым мостом").
# Single cohesive mesh `RUC_foliage` (<= 380 tris) layered across 3 staggered
# ground-hugging tiers of domed, tilted 3D botanical cushions with terrain-blended
# custom split normals (`apply_ground_normals`) and root-to-tip `occlusion` COLOR_0.

import math
import bmesh
from mathutils import Vector, Matrix


def _add_domed_pillow(
    bm,
    uv_layer,
    face_meta,
    center,
    sx,
    sy,
    yaw_deg,
    tilt_deg,
    tilt_dir_deg,
    dome_h,
    edge_drop,
    wave_amp,
    wave_phase,
    tile_name,
    grid=3,
    flip_u=False,
    flip_v=False,
    min_z=0.0,
    max_z=None,
    ground_skirt=False,
    jitter=1.0,
    warm_boost=0.0,
    mat_index=0,
):
    """Build one smoothly domed, tilted, organically undulating botanical rosette
    pillow (`grid=3` -> 8 tris, `grid=4` -> 18 tris) mapped cleanly onto one
    quadrant of `ATLAS_TILES` with zero corner clipping and upward face normals."""
    u0, u1, v0, v1 = ATLAS_TILES[tile_name]
    yaw_rad = math.radians(yaw_deg)
    tilt_rad = math.radians(tilt_deg)
    dir_rad = math.radians(tilt_dir_deg)

    rot_yaw = Matrix.Rotation(yaw_rad, 3, "Z")
    tilt_axis = Vector((-math.sin(dir_rad), math.cos(dir_rad), 0.0))
    rot_tilt = Matrix.Rotation(tilt_rad, 3, tilt_axis)
    rot_mat = rot_tilt @ rot_yaw
    c_vec = Vector(center)

    n = grid
    coords = []
    uvs = []
    for iy in range(n):
        tv = iy / (n - 1)
        lv = 2.0 * tv - 1.0  # -1..+1
        row_pts = []
        row_uvs = []
        for ix in range(n):
            tu = ix / (n - 1)
            lu = 2.0 * tu - 1.0  # -1..+1
            r2 = lu * lu + lv * lv
            dome = dome_h * (1.0 - 0.45 * r2)
            curl = -edge_drop * ((r2 * 0.5) ** 1.35)
            wave = wave_amp * math.sin(lu * 2.1 + wave_phase) * math.cos(lv * 1.9 - wave_phase * 0.7)
            p_loc = Vector((lu * 0.5 * sx, lv * 0.5 * sy, dome + curl + wave))
            p_w = c_vec + (rot_mat @ p_loc)
            row_pts.append(p_w)

            un = (1.0 - tu) if flip_u else tu
            vn = (1.0 - tv) if flip_v else tv
            row_uvs.append((u0 + un * (u1 - u0), v0 + vn * (v1 - v0)))
        coords.append(row_pts)
        uvs.append(row_uvs)

    if ground_skirt:
        # Drape outer rim flush onto Z = 0.0 while keeping interior dome vertices elevated
        # (>= 0.016 m) so skirts seal cleanly to terrain with zero flat coplanar faces.
        for iy in range(n):
            for ix in range(n):
                is_border = (ix == 0 or ix == n - 1 or iy == 0 or iy == n - 1)
                p = coords[iy][ix]
                if is_border:
                    if p.z < 0.016:
                        p.z = 0.0
                else:
                    p.z = max(0.016, p.z)
        lo_z = min(p.z for row in coords for p in row)
        if lo_z > 1e-4:
            for iy in range(n):
                for ix in range(n):
                    is_border = (ix == 0 or ix == n - 1 or iy == 0 or iy == n - 1)
                    if is_border and coords[iy][ix].z <= lo_z + 0.014:
                        coords[iy][ix].z = 0.0
    else:
        lo_z = min(p.z for row in coords for p in row)
        if lo_z < min_z:
            dz = min_z - lo_z
            for row in coords:
                for p in row:
                    p.z += dz

    if max_z is not None:
        hi_z = max(p.z for row in coords for p in row)
        if hi_z > max_z:
            lo_cur = min(p.z for row in coords for p in row)
            span = max(1e-5, hi_z - lo_cur)
            scale = max(0.2, (max_z - lo_cur) / span)
            for row in coords:
                for p in row:
                    p.z = lo_cur + (p.z - lo_cur) * scale

    verts = [[bm.verts.new(p) for p in row] for row in coords]
    meta = (c_vec, jitter, warm_boost)

    mid = 0.5 * (n - 2)
    for iy in range(n - 1):
        for ix in range(n - 1):
            v00 = verts[iy][ix]
            v10 = verts[iy][ix + 1]
            v11 = verts[iy + 1][ix + 1]
            v01 = verts[iy + 1][ix]
            uv00 = uvs[iy][ix]
            uv10 = uvs[iy][ix + 1]
            uv11 = uvs[iy + 1][ix + 1]
            uv01 = uvs[iy + 1][ix]

            # Symmetric radial triangulation around pillow center (all normals +Z)
            if (ix <= mid) == (iy <= mid):
                tris = (
                    ((v00, uv00), (v10, uv10), (v11, uv11)),
                    ((v00, uv00), (v11, uv11), (v01, uv01)),
                )
            else:
                tris = (
                    ((v00, uv00), (v10, uv10), (v01, uv01)),
                    ((v10, uv10), (v11, uv11), (v01, uv01)),
                )
            for tri in tris:
                f = bm.faces.new((tri[0][0], tri[1][0], tri[2][0]))
                f.material_index = mat_index
                f.smooth = True
                for lp, (_, uv_pt) in zip(f.loops, tri):
                    lp[uv_layer].uv = uv_pt
                face_meta.append(meta)


# Three staggered botanical tiers + steeped perimeter drapery skirts:
#   (center, sx, sy, yaw_deg, tilt_deg, tilt_dir_deg, dome_h, edge_drop,
#    wave_amp, wave_phase, tile_name, grid, flip_u, flip_v, min_z, max_z,
#    ground_skirt, jitter, warm_boost)
CUSHIONS = [
    # ------------------------------------------------------------------
    # TIER 1: Base skirt cushions (Z = 0.00..0.090 m, outward tilt 15-26 deg)
    # Grounded flush at Z = 0.0 with irregular asymmetrical outline matching
    # ref/top3q.png: creeping ground-ivy/plantain runners (`airy_outer`) reach
    # X = -0.47..+0.48 m and Y = -0.45..+0.46 m over deep broadleaf mats (`dense_low`).
    # ------------------------------------------------------------------
    ((-0.330, -0.045, 0.015), 0.25, 0.23,  16.0, 15.0, 188.0, 0.022, 0.016, 0.004, 0.4, "airy_outer",  3, False, False, 0.000, 0.056, True,  0.94, 0.00),
    (( 0.340,  0.045, 0.015), 0.25, 0.24, 196.0, 15.0,   8.0, 0.022, 0.016, 0.004, 1.3, "airy_outer",  3, True,  False, 0.000, 0.056, True,  0.95, 0.00),
    ((-0.195, -0.175, 0.026), 0.35, 0.33,  42.0, 22.0, 225.0, 0.044, 0.022, 0.006, 2.1, "dense_low",   4, False, False, 0.000, 0.090, True,  0.92, 0.00),
    (( 0.085, -0.255, 0.022), 0.34, 0.32, 118.0, 20.0, 280.0, 0.038, 0.020, 0.006, 3.0, "dense_low",   4, True,  False, 0.000, 0.084, True,  0.93, 0.00),
    (( 0.245, -0.155, 0.020), 0.31, 0.28, 252.0, 22.0, 326.0, 0.032, 0.018, 0.005, 4.1, "airy_outer",  3, False, True,  0.000, 0.080, True,  0.95, 0.00),
    ((-0.195,  0.180, 0.026), 0.35, 0.33, 304.0, 22.0, 136.0, 0.044, 0.022, 0.006, 5.0, "dense_low",   4, False, True,  0.000, 0.092, True,  0.91, 0.00),
    ((-0.035,  0.285, 0.020), 0.31, 0.30,  74.0, 18.0,  96.0, 0.034, 0.018, 0.005, 0.8, "airy_outer",  3, True,  True,  0.000, 0.080, True,  0.96, 0.00),
    (( 0.215,  0.170, 0.024), 0.35, 0.33, 162.0, 22.0,  42.0, 0.042, 0.020, 0.006, 1.9, "dense_low",   4, True,  True,  0.000, 0.088, True,  0.92, 0.00),
    ((-0.065, -0.055, 0.022), 0.32, 0.30, 224.0, 14.0, 210.0, 0.040, 0.018, 0.005, 2.7, "dense_low",   3, False, False, 0.000, 0.085, True,  0.90, 0.00),

    # ------------------------------------------------------------------
    # TIER 1B: Steeper perimeter foliage-drape skirts (tilt 31-35 deg, 4 cards)
    # Give genuine leafy 3D thickness from low 0-15 deg front/side/back views
    # so layered cushions never read as horizontal pancakes.
    # ------------------------------------------------------------------
    ((-0.245, -0.080, 0.038), 0.25, 0.21,  84.0, 33.0, 202.0, 0.030, 0.016, 0.004, 1.2, "dense_low",   3, True,  False, 0.000, 0.104, True,  0.93, 0.00),
    (( 0.255, -0.050, 0.040), 0.25, 0.21, 268.0, 33.0, 348.0, 0.030, 0.016, 0.004, 2.8, "dense_low",   3, False, True,  0.000, 0.106, True,  0.94, 0.00),
    (( 0.010, -0.225, 0.036), 0.29, 0.22, 212.0, 32.0, 270.0, 0.034, 0.018, 0.005, 2.3, "dense_low",   3, False, False, 0.000, 0.102, True,  0.94, 0.00),
    ((-0.025,  0.220, 0.038), 0.28, 0.22,  36.0, 32.0,  88.0, 0.032, 0.018, 0.005, 4.6, "mid_green",   3, True,  False, 0.000, 0.106, True,  0.96, 0.02),
    ((-0.180,  0.120, 0.042), 0.24, 0.21, 148.0, 31.0, 145.0, 0.030, 0.016, 0.004, 3.7, "mid_green",   3, False, True,  0.000, 0.108, True,  0.96, 0.02),

    # ------------------------------------------------------------------
    # TIER 2: Mid overlapping clover/strawberry cushions (Z = 0.014..0.150 m)
    # Gently domed + varied pitch (14-24 deg) intersecting Tier 1 solidly while
    # framing the subtle natural breathing pocket around (+0.07, +0.05).
    # ------------------------------------------------------------------
    ((-0.210, -0.040, 0.072), 0.33, 0.32,  14.0, 18.0, 194.0, 0.048, 0.018, 0.006, 0.6, "mid_green",   4, False, False, 0.016, 0.142, False, 0.99, 0.04),
    (( 0.220, -0.030, 0.076), 0.34, 0.32, 146.0, 18.0, 352.0, 0.050, 0.018, 0.006, 1.7, "mid_green",   4, True,  False, 0.018, 0.148, False, 1.00, 0.04),
    ((-0.105, -0.150, 0.068), 0.32, 0.30, 278.0, 22.0, 250.0, 0.046, 0.018, 0.006, 2.6, "dense_low",   4, False, True,  0.014, 0.138, False, 0.95, 0.02),
    (( 0.120, -0.150, 0.070), 0.32, 0.30,  58.0, 21.0, 296.0, 0.046, 0.018, 0.006, 3.5, "mid_green",   4, True,  True,  0.016, 0.140, False, 0.99, 0.04),
    ((-0.135,  0.145, 0.074), 0.33, 0.31, 188.0, 19.0, 126.0, 0.048, 0.018, 0.006, 4.4, "dense_low",   4, True,  False, 0.018, 0.144, False, 0.95, 0.02),
    (( 0.190,  0.140, 0.075), 0.32, 0.30, 316.0, 19.0,  46.0, 0.046, 0.016, 0.005, 5.2, "mid_green",   4, False, True,  0.018, 0.146, False, 0.98, 0.04),
    ((-0.065,  0.010, 0.092), 0.30, 0.28,  92.0, 14.0, 174.0, 0.044, 0.016, 0.006, 1.1, "mid_green",   4, False, False, 0.040, 0.152, False, 1.01, 0.05),

    # ------------------------------------------------------------------
    # TIER 3: Upper accent clover-flower tufts (Z = 0.05..0.198 m)
    # Softly domed & varied pitch (17-24 deg) so sparse muted creamy-ochre
    # wildflower specks (`sunlit_gold`) & fresh clover/grass wisps (`mid_green`)
    # sit organically across the crown without any steep shark-fin ridge.
    # ------------------------------------------------------------------
    (( 0.020, -0.055, 0.120), 0.23, 0.22,  26.0, 18.0, 246.0, 0.054, 0.020, 0.005, 0.9, "sunlit_gold", 4, False, False, 0.068, 0.196, False, 1.04, 0.14),
    ((-0.175, -0.040, 0.106), 0.23, 0.22, 156.0, 19.0, 206.0, 0.040, 0.016, 0.005, 2.0, "sunlit_gold", 3, True,  False, 0.056, 0.156, False, 1.03, 0.12),
    (( 0.205, -0.060, 0.108), 0.24, 0.22, 286.0, 19.0, 330.0, 0.040, 0.016, 0.005, 3.1, "sunlit_gold", 3, False, True,  0.056, 0.158, False, 1.03, 0.12),
    ((-0.110,  0.125, 0.114), 0.24, 0.23,  64.0, 21.0, 132.0, 0.044, 0.016, 0.005, 4.2, "mid_green",   3, True,  False, 0.060, 0.168, False, 1.02, 0.06),
    (( 0.155,  0.120, 0.106), 0.23, 0.22, 198.0, 20.0,  42.0, 0.038, 0.015, 0.005, 5.3, "mid_green",   3, True,  True,  0.054, 0.156, False, 1.01, 0.05),
    ((-0.030, -0.125, 0.102), 0.23, 0.21, 332.0, 21.0, 266.0, 0.040, 0.016, 0.005, 1.5, "mid_green",   3, False, True,  0.050, 0.154, False, 1.01, 0.05),
]


def build(sc, col):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    for spec in CUSHIONS:
        (
            center, sx, sy, yaw_deg, tilt_deg, tilt_dir_deg,
            dome_h, edge_drop, wave_amp, wave_phase,
            tile_name, grid, flip_u, flip_v, min_z, max_z,
            ground_skirt, jitter, warm_boost,
        ) = spec
        _add_domed_pillow(
            bm,
            uv_layer,
            face_meta,
            center=center,
            sx=sx,
            sy=sy,
            yaw_deg=yaw_deg,
            tilt_deg=tilt_deg,
            tilt_dir_deg=tilt_dir_deg,
            dome_h=dome_h,
            edge_drop=edge_drop,
            wave_amp=wave_amp,
            wave_phase=wave_phase,
            tile_name=tile_name,
            grid=grid,
            flip_u=flip_u,
            flip_v=flip_v,
            min_z=min_z,
            max_z=max_z,
            ground_skirt=ground_skirt,
            jitter=jitter,
            warm_boost=warm_boost,
            mat_index=0,
        )

    obj = obj_from_bm("RUC_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Terrain-blended predominantly upward custom split normals so low clover carpet
    # lights smoothly like velvet groundcover without faceted card seams.
    apply_ground_normals(me, center_z=0.0, up_weight=0.86, radial_weight=0.14)

    # Root-to-tip & center-to-outer grounding AO + warm wildflower tip tint in COLOR_0 ("occlusion").
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.50, root_ao=0.60, tip_warm=0.06)
    return obj
