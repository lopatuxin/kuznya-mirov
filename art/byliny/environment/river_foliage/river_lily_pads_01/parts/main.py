# Slavic river floating water-lily pads & yellow pond-lilies (кувшинки и кубышки)
# for Byliny (`river_lily_pads_01`):
# - Single mesh object `RLP_foliage` (material `[M("leaf")]`, ~350 tris <= 480 budget)
# - Elongated natural floating drift (1.75 x 1.45 x 0.14 m) combining:
#     1. 8 cupped/rippled whole-pad floating lily-pad sub-patches (`mid_green`, `dense_low`,
#        and `airy_outer` bronze pad pairs) at staggered river elevations
#        (0.000, 0.006, 0.012, 0.018, 0.024 m; >= 5.5 mm overlap clearance) with gently
#        upturned bronze outer rims (+0.020..0.030 m) and subtle water-ripple undulation
#     2. 4 sculpted 3D upward-cupped floral bowls + 2 flower buds perched on slender curved
#        3-sided green river stalks rooted cleanly to Z = 0.000 m:
#        - 2 globular golden yellow `кубышка` (Nuphar) bowls mapped tightly to `sunlit_gold` blossoms
#        - 2 sweeping creamy-white `кувшинка` (Nymphaea) star-lotus bowls mapped to `airy_outer` blossom
#        - 2 upright green-white flower buds mapped to `airy_outer` bud
# - ZERO cut/clipped pad edges, ZERO vertical green pedestals, ZERO drooping petal tips,
#   ZERO z-fighting, ZERO floating pieces
# - Smooth upward custom split normals (`apply_ground_normals`) & overlap-aware `COLOR_0`
#   ("occlusion": ~0.82 cool river-green under overlaps -> 1.00 warm sunlit on rims & blossoms).

import math
import bmesh
from mathutils import Vector, Matrix


# Floating pad sub-patch local grids (tu, tv in [0, 1] inside the named atlas tile).
# Every pad patch shows ONLY whole uncut lily pads (zero razor-sliced pads, zero duplicate flat flowers).
PAD_GRIDS = {
    "mid_green": {
        "atlas_tile": "mid_green",
        "tu": (0.00, 0.33, 0.67, 1.00),
        "tv": (0.00, 0.33, 0.67, 1.00),
        "skip_cells": (),
        "pad_centers": ((0.25, 0.75), (0.75, 0.75), (0.25, 0.25), (0.75, 0.25)),
        "ground_corner": (0, 0),
    },
    "dense_low": {
        "atlas_tile": "dense_low",
        "tu": (0.00, 0.33, 0.67, 1.00),
        "tv": (0.00, 0.33, 0.67, 1.00),
        "skip_cells": (),
        "pad_centers": ((0.26, 0.68), (0.72, 0.75), (0.75, 0.28), (0.24, 0.28)),
        "ground_corner": (0, 0),
    },
    "airy_pads": {
        "atlas_tile": "airy_outer",
        # Keep split at tu=0.468 strictly left of white blossom petals (which start at 0.470)!
        "tu": (0.00, 0.25, 0.468, 0.75, 1.00),
        # Keep right-side upper boundary at tv=0.565 strictly below the white blossom petals!
        "tv": (0.00, 0.23, 0.565, 0.81),
        # Skip empty bottom-left (0,0),(1,0) and white-flower/bud zone (2,2),(3,2)
        "skip_cells": ((0, 0), (1, 0), (2, 2), (3, 2)),
        "pad_centers": ((0.24, 0.52), (0.76, 0.31)),
        # Top-left corner (0.0, 0.81) is transparent water outside left bronze pad
        "ground_corner": (0, 3),
    },
}


# 8 overlapping floating pad sub-patches forming an elongated natural drift (1.75 x 1.45 m).
# Staggered across 5 floating layers (0.000, 0.006, 0.012, 0.018, 0.024 m) so NO two overlapping
# patches share the same z_base.
# Fields: (id, grid_key, cx, cy, w, d, yaw_deg, flip_u, z_base, rim_curl, ripple_amp, ripple_phase)
PAD_SPECS = (
    # Layer 0 (Z = 0.000 m): non-overlapping far-left & far-right emerald wings (span X = 1.75 m)
    ("left_wing",    "mid_green",   -0.495, -0.205, 0.580, 0.570,  22.0, False, 0.000, 0.026, 0.0035, 0.4),
    ("right_wing",   "mid_green",    0.505,  0.130, 0.630, 0.620, -11.0, True,  0.000, 0.028, 0.0035, 1.9),

    # Layer 1 (Z = 0.006 m): back-left lush varied pad flank (reaches Y_max = +0.720 m)
    ("back_left",    "dense_low",   -0.300,  0.340, 0.610, 0.600,  18.0, False, 0.006, 0.026, 0.0035, 3.1),

    # Layer 2 (Z = 0.012 m): front-center & back-right clusters (separated in Y; span Y = 1.45 m)
    ("front_mid",    "dense_low",   -0.105, -0.390, 0.610, 0.600,  -7.0, True,  0.012, 0.025, 0.0035, 4.4),
    ("back_right",   "mid_green",    0.230,  0.374, 0.600, 0.590,  12.0, False, 0.012, 0.026, 0.0035, 5.2),

    # Layer 3 (Z = 0.018 m): central whole-pad heart cluster bridging center gaps organically
    ("center_core",  "dense_low",   -0.015,  0.015, 0.550, 0.540,  48.0, False, 0.018, 0.028, 0.0030, 2.3),

    # Layer 4 (Z = 0.024 m): front-right & back-center bronze-rimmed pad pairs (separated in Y)
    ("bronze_front", "airy_pads",    0.305, -0.345, 0.610, 0.495, -10.0, True,  0.024, 0.026, 0.0030, 1.1),
    ("bronze_back",  "airy_pads",    0.055,  0.255, 0.580, 0.470,   8.0, False, 0.024, 0.026, 0.0030, 3.8),
)


# Measured 8-direction polar UV radii for pure petal cutouts (zero green pad bleed!)
YELLOW_LEFT_RADII  = (0.086, 0.104, 0.092, 0.094, 0.100, 0.090, 0.083, 0.104)
YELLOW_RIGHT_RADII = (0.094, 0.092, 0.090, 0.102, 0.087, 0.094, 0.090, 0.089)


def _pad_world_xy(spec, tu, tv):
    _, _, cx, cy, w, d, yaw_deg, flip_u, _, _, _, _ = spec
    lx = ((0.5 - tu) if flip_u else (tu - 0.5)) * w
    ly = (tv - 0.5) * d
    ang = math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    return cx + lx * ca - ly * sa, cy + lx * sa + ly * ca


def _world_to_pad_uv(spec, wx, wy):
    _, _, cx, cy, w, d, yaw_deg, flip_u, _, _, _, _ = spec
    dx = wx - cx
    dy = wy - cy
    ang = -math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    lx = dx * ca - dy * sa
    ly = dx * sa + dy * ca
    tu_raw = lx / w + 0.5
    tu = (1.0 - tu_raw) if flip_u else tu_raw
    tv = ly / d + 0.5
    return tu, tv


def _point_in_pad_active(spec, wx, wy, pad_margin=0.06):
    grid_key = spec[1]
    cfg = PAD_GRIDS[grid_key]
    tu_min, tu_max = cfg["tu"][0], cfg["tu"][-1]
    tv_min, tv_max = cfg["tv"][0], cfg["tv"][-1]
    tu, tv = _world_to_pad_uv(spec, wx, wy)
    if tu < tu_min - pad_margin or tu > tu_max + pad_margin or tv < tv_min - pad_margin or tv > tv_max + pad_margin:
        return 0.0
    if grid_key == "airy_pads":
        if tu < 0.48 - pad_margin and tv < 0.22 - pad_margin:
            return 0.0
        if tu > 0.50 + pad_margin and tv > 0.58 + pad_margin:
            return 0.0
    du = min(tu - (tu_min - pad_margin), (tu_max + pad_margin) - tu) / max(1e-4, 0.12 + pad_margin)
    dv = min(tv - (tv_min - pad_margin), (tv_max + pad_margin) - tv) / max(1e-4, 0.12 + pad_margin)
    return max(0.0, min(1.0, min(du, dv)))


def _overlap_neighbors(patch_idx, wx, wy):
    my_z = PAD_SPECS[patch_idx][8]
    above_cov = 0.0
    min_above_z = None
    below_cov = 0.0
    for j, other in enumerate(PAD_SPECS):
        if j == patch_idx:
            continue
        oz = other[8]
        if oz > my_z + 1e-5:
            cov = _point_in_pad_active(other, wx, wy, pad_margin=0.07)
            if cov > 0.0:
                above_cov = max(above_cov, cov)
                if min_above_z is None or oz < min_above_z:
                    min_above_z = oz
        elif oz < my_z - 1e-5:
            cov = _point_in_pad_active(other, wx, wy, pad_margin=0.14)
            if cov > 0.0:
                below_cov = max(below_cov, cov)
    return above_cov, min_above_z, below_cov


def _eval_pad_vertex(patch_idx, tu, tv):
    spec = PAD_SPECS[patch_idx]
    _, grid_key, _, _, _, _, _, _, z_base, rim_curl, rip_amp, rip_ph = spec
    cfg = PAD_GRIDS[grid_key]
    tu_min, tu_max = cfg["tu"][0], cfg["tu"][-1]
    tv_min, tv_max = cfg["tv"][0], cfg["tv"][-1]
    wx, wy = _pad_world_xy(spec, tu, tv)

    above_cov, min_above_z, below_cov = _overlap_neighbors(patch_idx, wx, wy)

    un = (tu - tu_min) / max(1e-4, tu_max - tu_min)
    vn = (tv - tv_min) / max(1e-4, tv_max - tv_min)
    edge_dist = min(un, 1.0 - un, vn, 1.0 - vn)
    rim_t = max(0.0, min(1.0, 1.0 - edge_dist / 0.28)) ** 1.45

    min_pad_d = 1.0
    for pu, pv in cfg["pad_centers"]:
        d = math.hypot(tu - pu, tv - pv)
        if d < min_pad_d:
            min_pad_d = d
    pad_cup = max(0.0, min(1.0, (min_pad_d - 0.04) / 0.28)) ** 1.35

    rip_raw = 0.5 + 0.5 * (
        0.55 * math.sin(wx * 5.2 + wy * 3.8 + rip_ph)
        + 0.45 * math.cos(wx * 3.6 - wy * 5.4 + rip_ph * 0.7)
    )
    ripple = rip_amp * rip_raw

    if z_base > 0.0:
        lift_w = 1.0 if below_cov > 0.25 else (below_cov / 0.25)
        z_floor = z_base * lift_w
    else:
        z_floor = 0.0

    free_factor = 1.0 - 0.94 * above_cov
    z = (
        z_floor
        + (rim_curl * (0.68 * rim_t + 0.32 * pad_cup)) * free_factor
        + ripple * (0.25 + 0.75 * free_factor)
    )

    if min_above_z is not None and above_cov > 0.05:
        z_ceiling = max(0.0, min_above_z - 0.0055)
        if z > z_ceiling:
            z = z * (1.0 - above_cov) + z_ceiling * above_cov
        if above_cov > 0.30:
            z = min(z, z_ceiling)

    z = max(0.0, min(0.056, z))
    return Vector((wx, wy, z)), (above_cov, rim_t, 0.0, z_base)


def _add_curved_stalk(bm, uv_layer, vert_meta, pts, radii, sides=3):
    """Build a slender manifold 3-sided curved green river-lily stalk rooted at Z = 0.000
    and rising into a blossom calyx. Mapped to verified solid river-green pixels of `dense_low`."""
    du0, du1, dv0, dv1 = ATLAS_TILES["dense_low"]
    su0 = du0 + 0.69 * (du1 - du0)
    su1 = du0 + 0.79 * (du1 - du0)
    sv0 = dv0 + 0.23 * (dv1 - dv0)
    sv1 = dv0 + 0.33 * (dv1 - dv0)

    vecs = [Vector(p) for p in pts]
    n_rings = len(vecs)
    tangents = []
    for i in range(n_rings):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == n_rings - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    ref = Vector((0.0, 1.0, 0.0)) if abs(t0.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    side = t0.cross(ref).normalized()
    up = t0.cross(side).normalized()

    rings = []
    for i in range(n_rings):
        if i > 0:
            prev_t, cur_t = tangents[i - 1], tangents[i]
            axis = prev_t.cross(cur_t)
            if axis.length > 1e-6:
                rot = Matrix.Rotation(prev_t.angle(cur_t), 3, axis.normalized())
                side = (rot @ side).normalized()
                up = cur_t.cross(side).normalized()
        r = radii[i]
        c = vecs[i]
        frac = i / max(1, n_rings - 1)
        ring_v = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides + 0.3
            p = c + (side * math.cos(ang) + up * math.sin(ang)) * r
            p.z = 0.0 if (i == 0 and c.z <= 1e-4) else max(0.0, p.z)
            v = bm.verts.new(p)
            vert_meta[v] = (0.75 * (1.0 - frac), 0.15 * frac, 0.25 * frac, 0.012)
            ring_v.append(v)
        rings.append(ring_v)

    created = []
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        v_a = sv0 + (i / (n_rings - 1)) * (sv1 - sv0)
        v_b = sv0 + ((i + 1) / (n_rings - 1)) * (sv1 - sv0)
        for s in range(sides):
            sn = (s + 1) % sides
            u_a = su0 + (s / sides) * (su1 - su0)
            u_b = su0 + ((s + 1) / sides) * (su1 - su0)
            for tri, uvs in (
                ((r0[s], r0[sn], r1[sn]), ((u_a, v_a), (u_b, v_a), (u_b, v_b))),
                ((r0[s], r1[sn], r1[s]),  ((u_a, v_a), (u_b, v_b), (u_a, v_b))),
            ):
                f = bm.faces.new(tri)
                f.material_index = 0
                f.smooth = True
                for lp, uv_pt in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv_pt
                created.append(f)

    if sides == 3:
        f = bm.faces.new((rings[0][0], rings[0][2], rings[0][1]))
        f.material_index = 0
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (su0 + su1), sv0)
        created.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=created)
    return rings[-1]


def _add_cupped_blossom(bm, uv_layer, vert_meta, tile_name, uv_center, uv_radii,
                        world_center, world_r_mid, world_r_outer,
                        dz_mid, dz_outer, yaw_deg=0.0, tilt_x_deg=0.0, tilt_y_deg=0.0,
                        tv_clamp=(0.0, 1.0), stalk_root_xy=None, stalk_r=(0.0075, 0.005)):
    """Build a true 3D upward-cupped 8-sided floral bowl (24 tris) + slender curved green stalk
    (19 tris) grounded cleanly at Z = 0.000."""
    u0, u1, v0, v1 = ATLAS_TILES[tile_name]
    bu, bv = uv_center
    n_seg = len(uv_radii)
    cx, cy, cz = world_center

    rot_m = (
        Matrix.Rotation(math.radians(yaw_deg), 3, 'Z')
        @ Matrix.Rotation(math.radians(tilt_y_deg), 3, 'Y')
        @ Matrix.Rotation(math.radians(tilt_x_deg), 3, 'X')
    )

    def to_world(lx, ly, lz):
        p = rot_m @ Vector((lx, ly, lz))
        return Vector((cx + p.x, cy + p.y, max(0.0, min(TOTAL_H, cz + p.z))))

    v_ctr = bm.verts.new(to_world(0.0, 0.0, 0.0))
    uv_ctr = (u0 + bu * (u1 - u0), v0 + bv * (v1 - v0))
    vert_meta[v_ctr] = (0.0, 0.4, 0.90, 0.024)

    mid_verts, mid_uvs = [], []
    out_verts, out_uvs = [], []
    for k in range(n_seg):
        ang = 2.0 * math.pi * k / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        r_uv = uv_radii[k]
        if isinstance(r_uv, tuple):
            ru, rv = r_uv
        else:
            ru, rv = r_uv, r_uv

        tu_m = max(0.0, min(1.0, bu + 0.54 * ru * ca))
        tv_m = max(tv_clamp[0], min(tv_clamp[1], bv + 0.54 * rv * sa))
        tu_o = max(0.0, min(1.0, bu + ru * ca))
        tv_o = max(tv_clamp[0], min(tv_clamp[1], bv + rv * sa))

        vm = bm.verts.new(to_world(world_r_mid * ca, world_r_mid * sa, dz_mid))
        vo = bm.verts.new(to_world(world_r_outer * ca, world_r_outer * sa, dz_outer))
        vert_meta[vm] = (0.0, 0.65, 0.96, 0.024)
        vert_meta[vo] = (0.0, 1.00, 1.00, 0.024)

        mid_verts.append(vm)
        mid_uvs.append((u0 + tu_m * (u1 - u0), v0 + tv_m * (v1 - v0)))
        out_verts.append(vo)
        out_uvs.append((u0 + tu_o * (u1 - u0), v0 + tv_o * (v1 - v0)))

    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f_in = bm.faces.new((v_ctr, mid_verts[k], mid_verts[kn]))
        f_in.material_index = 0
        f_in.smooth = True
        for lp, uv_pt in zip(f_in.loops, (uv_ctr, mid_uvs[k], mid_uvs[kn])):
            lp[uv_layer].uv = uv_pt

        for tri, uvs in (
            ((mid_verts[k], out_verts[k], out_verts[kn]),  (mid_uvs[k], out_uvs[k], out_uvs[kn])),
            ((mid_verts[k], out_verts[kn], mid_verts[kn]), (mid_uvs[k], out_uvs[kn], mid_uvs[kn])),
        ):
            f = bm.faces.new(tri)
            f.material_index = 0
            f.smooth = True
            for lp, uv_pt in zip(f.loops, uvs):
                lp[uv_layer].uv = uv_pt

    if stalk_root_xy is not None:
        rx, ry = stalk_root_xy
        p0 = Vector((rx, ry, 0.0))
        p_top = Vector((cx, cy, cz + 0.004))
        mid1 = p0.lerp(p_top, 0.36) + Vector(((cx - rx) * 0.25, (cy - ry) * 0.25, 0.005))
        mid2 = p0.lerp(p_top, 0.72) + Vector(((cx - rx) * 0.12, (cy - ry) * 0.12, 0.004))
        _add_curved_stalk(
            bm, uv_layer, vert_meta,
            (p0, mid1, mid2, p_top),
            (stalk_r[0], stalk_r[0] * 0.88, stalk_r[1] * 1.12, stalk_r[1]),
            sides=3,
        )


def _add_flower_bud(bm, uv_layer, vert_meta, world_center, world_r, dz_rim, yaw_deg, stalk_root_xy):
    """Build a compact 6-sided cupped almond flower bud (6 tris) mapped to `airy_outer` bud
    + slender curved 3-sided stalk (13 tris) connecting solidly into the bud interior."""
    u0, u1, v0, v1 = ATLAS_TILES["airy_outer"]
    bu, bv = 0.915, 0.730
    ru, rv = 0.072, 0.082
    cx, cy, cz = world_center
    ang0 = math.radians(yaw_deg)

    v_top = bm.verts.new(Vector((cx, cy, min(TOTAL_H, cz + dz_rim))))
    uv_top = (u0 + bu * (u1 - u0), v0 + bv * (v1 - v0))
    vert_meta[v_top] = (0.0, 0.95, 0.95, 0.024)

    n_seg = 6
    ring_v, ring_uv = [], []
    for k in range(n_seg):
        a = 2.0 * math.pi * k / n_seg
        ca, sa = math.cos(a), math.sin(a)
        wa = a + ang0
        p = Vector((cx + world_r * math.cos(wa), cy + world_r * math.sin(wa), max(0.0, cz)))
        v = bm.verts.new(p)
        vert_meta[v] = (0.0, 0.60, 0.82, 0.024)
        ring_v.append(v)
        tu = max(0.84, min(0.998, bu + ru * ca))
        tv = max(0.64, min(0.82, bv + rv * sa))
        ring_uv.append((u0 + tu * (u1 - u0), v0 + tv * (v1 - v0)))

    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f = bm.faces.new((v_top, ring_v[k], ring_v[kn]))
        f.material_index = 0
        f.smooth = True
        for lp, uv_pt in zip(f.loops, (uv_top, ring_uv[k], ring_uv[kn])):
            lp[uv_layer].uv = uv_pt

    rx, ry = stalk_root_xy
    p0 = Vector((rx, ry, 0.0))
    # Tuck stalk top straight into the bud dome interior so it joins cleanly (zero floating!)
    p_top = Vector((cx, cy, cz + dz_rim * 0.88))
    mid = p0.lerp(p_top, 0.50) + Vector(((cx - rx) * 0.22, (cy - ry) * 0.22, 0.004))
    _add_curved_stalk(bm, uv_layer, vert_meta, (p0, mid, p_top), (0.006, 0.005, 0.004), sides=3)


def build(sc, col):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vert_meta = {}

    # 1. Floating lily-pad carpet (8 whole-pad cupped/rippled sub-patches)
    for p_idx, spec in enumerate(PAD_SPECS):
        grid_key = spec[1]
        cfg = PAD_GRIDS[grid_key]
        u0, u1, v0, v1 = ATLAS_TILES[cfg["atlas_tile"]]
        tu_stops = cfg["tu"]
        tv_stops = cfg["tv"]
        skip_cells = set(cfg["skip_cells"])

        n_cols = len(tu_stops)
        n_rows = len(tv_stops)

        used_verts = set()
        active_cells = []
        for r in range(n_rows - 1):
            for c in range(n_cols - 1):
                if (c, r) in skip_cells:
                    continue
                active_cells.append((c, r))
                used_verts.add((c, r))
                used_verts.add((c + 1, r))
                used_verts.add((c + 1, r + 1))
                used_verts.add((c, r + 1))

        grid_verts = {}
        grid_uvs = {}
        for (c, r) in sorted(used_verts):
            tu, tv = tu_stops[c], tv_stops[r]
            pos, meta = _eval_pad_vertex(p_idx, tu, tv)
            v = bm.verts.new(pos)
            grid_verts[(c, r)] = v
            grid_uvs[(c, r)] = (u0 + tu * (u1 - u0), v0 + tv * (v1 - v0))
            vert_meta[v] = meta

        # Ground only verified transparent outer corner if a central pad sits entirely over lower layers
        if min(v.co.z for v in grid_verts.values()) > 0.0025:
            gc = cfg["ground_corner"]
            if gc in grid_verts:
                grid_verts[gc].co.z = 0.0015

        for (c, r) in active_cells:
            v00 = grid_verts[(c, r)]
            v10 = grid_verts[(c + 1, r)]
            v11 = grid_verts[(c + 1, r + 1)]
            v01 = grid_verts[(c, r + 1)]

            uv00 = grid_uvs[(c, r)]
            uv10 = grid_uvs[(c + 1, r)]
            uv11 = grid_uvs[(c + 1, r + 1)]
            uv01 = grid_uvs[(c, r + 1)]

            if (c + r) % 2 == 0:
                tris = (
                    ((v00, uv00), (v10, uv10), (v11, uv11)),
                    ((v00, uv00), (v11, uv11), (v01, uv01)),
                )
            else:
                tris = (
                    ((v00, uv00), (v10, uv10), (v01, uv01)),
                    ((v10, uv10), (v11, uv11), (v01, uv01)),
                )

            for (va, uva), (vb, uvb), (vc, uvc) in tris:
                n = (vb.co - va.co).cross(vc.co - va.co)
                if n.z < 0.0:
                    vb, vc = vc, vb
                    uvb, uvc = uvc, uvb
                f = bm.faces.new((va, vb, vc))
                f.material_index = 0
                f.smooth = True
                for lp, uv_pt in zip(f.loops, (uva, uvb, uvc)):
                    lp[uv_layer].uv = uv_pt

    # 2. Sculpted 3D upward-cupped yellow `кубышка` (Nuphar) blossoms on slender curved green stalks
    # Left yellow Nuphar (center-left aligned right on ref/front.png blossom silhouette!)
    _add_cupped_blossom(
        bm, uv_layer, vert_meta,
        tile_name="sunlit_gold",
        uv_center=(0.374, 0.533),
        uv_radii=YELLOW_LEFT_RADII,
        world_center=(0.075, -0.025, 0.066),
        world_r_mid=0.042,
        world_r_outer=0.060,
        dz_mid=0.014,
        dz_outer=0.042,
        yaw_deg=14.0,
        tilt_x_deg=-6.0,
        tilt_y_deg=-4.0,
        stalk_root_xy=(0.095, -0.058),
        stalk_r=(0.0075, 0.0050),
    )

    # Right yellow Nuphar (center-right rising cleanly on graceful curved stalk)
    _add_cupped_blossom(
        bm, uv_layer, vert_meta,
        tile_name="sunlit_gold",
        uv_center=(0.678, 0.598),
        uv_radii=YELLOW_RIGHT_RADII,
        world_center=(0.248, 0.078, 0.078),
        world_r_mid=0.044,
        world_r_outer=0.064,
        dz_mid=0.015,
        dz_outer=0.046,
        yaw_deg=-24.0,
        tilt_x_deg=-5.0,
        tilt_y_deg=6.0,
        stalk_root_xy=(0.220, 0.045),
        stalk_r=(0.0075, 0.0050),
    )

    # 3. Sculpted 3D upward-cupped creamy-white `кувшинка` (Nymphaea) lotus bowls on stalks
    white_uv_radii = tuple((0.180, 0.194) for _ in range(8))

    # Front-right creamy-white lotus (sweeping star petals rising to exact 0.140 m!)
    _add_cupped_blossom(
        bm, uv_layer, vert_meta,
        tile_name="airy_outer",
        uv_center=(0.640, 0.785),
        uv_radii=white_uv_radii,
        world_center=(0.218, -0.195, 0.070),
        world_r_mid=0.054,
        world_r_outer=0.102,
        dz_mid=0.020,
        dz_outer=0.068,
        yaw_deg=-18.0,
        tilt_x_deg=-7.0,
        tilt_y_deg=4.0,
        tv_clamp=(0.605, 0.998),
        stalk_root_xy=(0.205, -0.215),
        stalk_r=(0.0070, 0.0050),
    )

    # Back-center creamy-white lotus (companion blossom opening gently skyward)
    _add_cupped_blossom(
        bm, uv_layer, vert_meta,
        tile_name="airy_outer",
        uv_center=(0.640, 0.785),
        uv_radii=white_uv_radii,
        world_center=(0.172, 0.340, 0.064),
        world_r_mid=0.050,
        world_r_outer=0.094,
        dz_mid=0.018,
        dz_outer=0.062,
        yaw_deg=34.0,
        tilt_x_deg=-5.0,
        tilt_y_deg=-3.0,
        tv_clamp=(0.605, 0.998),
        stalk_root_xy=(0.158, 0.358),
        stalk_r=(0.0070, 0.0050),
    )

    # 4. Two delicate Nymphaea flower buds perched beside the white blossoms
    _add_flower_bud(
        bm, uv_layer, vert_meta,
        world_center=(0.052, -0.245, 0.050),
        world_r=0.036,
        dz_rim=0.022,
        yaw_deg=-32.0,
        stalk_root_xy=(0.078, -0.228),
    )
    _add_flower_bud(
        bm, uv_layer, vert_meta,
        world_center=(0.275, 0.360, 0.048),
        world_r=0.034,
        dz_rim=0.020,
        yaw_deg=18.0,
        stalk_root_xy=(0.252, 0.340),
    )

    # Seat lowest vertex strictly on Z = 0.000 m
    bm.verts.ensure_lookup_table()
    min_z = min(v.co.z for v in bm.verts)
    if abs(min_z) > 1e-6:
        for v in bm.verts:
            v.co.z = max(0.0, v.co.z - min_z)

    meta_by_vi = [vert_meta[v] for v in bm.verts]

    obj = obj_from_bm(f"{PREFIX}_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Smooth upward custom split normals (water-blended velvet lighting)
    apply_ground_normals(me, center_z=0.0, up_weight=0.88, radial_weight=0.12)

    # Subtle COLOR_0 ("occlusion"): deeper cool river-emerald under inner overlaps (~0.82),
    # bright warm sunlit (0.97..1.00) on upturned bronze rims and raised blossoms
    col_attr = me.color_attributes.get("occlusion") or me.color_attributes.new(
        name="occlusion", type='BYTE_COLOR', domain='CORNER'
    )
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")

    verts = me.vertices
    loops = me.loops
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = loops[li].vertex_index
            co = verts[vi].co
            above_cov, rim_t, blossom_t, z_base = meta_by_vi[vi]

            r_drift = min(1.0, math.hypot(co.x / 0.88, co.y / 0.73))
            layer_lift = min(1.0, z_base / 0.024)
            base_ao = 0.91 - 0.10 * above_cov + 0.04 * r_drift + 0.03 * layer_lift
            ao = base_ao + 0.05 * rim_t * (1.0 - above_cov) + 0.09 * blossom_t
            ao = max(0.81, min(1.00, ao))

            warm = max(0.0, min(1.0, 0.55 * rim_t * (1.0 - above_cov) + 0.95 * blossom_t))
            cool = max(0.0, min(1.0, above_cov * (1.0 - blossom_t)))
            r_c = max(0.0, min(1.0, ao * (0.985 + 0.025 * warm - 0.035 * cool)))
            g_c = max(0.0, min(1.0, ao * (0.995 + 0.010 * warm + 0.010 * cool)))
            b_c = max(0.0, min(1.0, ao * (0.980 - 0.030 * warm + 0.020 * cool)))
            col_attr.data[li].color = (r_c, g_c, b_c, 1.0)

    me.update()
    return obj
