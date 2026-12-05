# Roof of the Byliny farmstead barn (Byliny_FarmsteadBarn):
# Full-length steep 43.9-deg vertical weathered plank pitched roof (unified M('plank') for
# seamless soot-halo painting in the materials pass) with recessed dark under-sheathing,
# smooth organic oval/teardrop front-slope (-Y) fire breach dipping to the front eave,
# matching open back-slope (+Y) V-notch with split charred ridge pole & broken carved ridge
# cap (охлупень) allowing wide open sky peek, sparse organic charred horizontal purlins
# (continuous + snapped stubs), 4 charred breach rafters + concealed intact framing in the
# exact 43.9-deg roof plane, and heavy lapped crossed gable bargeboards (причелины) peaking
# at FINIAL_H = 5.100 m.
# Built by blender-part-builder; shared numbers come from dims.py.

import math
import random
import bmesh
from mathutils import Vector

# Consistent material slot indices across all roof objects
MAT_PLANK = 0
MAT_TIMBER = 1
MAT_CHAR = 2

ROOF_ANGLE = math.atan(ROOF_SLOPE)
COS_A = math.cos(ROOF_ANGLE)
SIN_A = math.sin(ROOF_ANGLE)

# Roof plank span & layout (distinct X extents per layer -> zero coplanar overlaps)
PLANK_X_SPAN = 3.650
PLANK_EAVES_Y = 2.695
PLANK_COUNT = 27
PLANK_GAP = 0.008
PLANK_BASE_THICK = 0.042

# Subtle aged ridge curve measured from ref/front.png & ref/back.png:
# Z=4.652 at mid-span rising gently to Z=4.702 at gable ends (|X|=3.65)
RIDGE_MID_Z = 4.652
RIDGE_END_RISE = 0.050


def _materials():
    return [M("plank"), M("timber"), M("char_wood")]


def _ridge_z_at(x):
    u = min(1.0, abs(x) / PLANK_X_SPAN)
    return RIDGE_MID_Z + RIDGE_END_RISE * (u * u)


def _roof_z(y_abs, x=0.0):
    """Outer roof plank surface Z at distance y_abs from ridge (Y=0) and longitudinal X.
    Blends the subtle ridge sag linearly down to a level eave line at y_abs = EAVES_HALF_Y."""
    t_eave = min(1.0, max(0.0, y_abs / EAVES_HALF_Y))
    z_ridge = _ridge_z_at(x)
    return z_ridge * (1.0 - t_eave) + ROOF_EAVES_Z * t_eave


def _y_from_z(z, x=0.0):
    z_ridge = _ridge_z_at(x)
    denom = max(1e-5, z_ridge - ROOF_EAVES_Z)
    return max(0.0, min(EAVES_HALF_Y, (z_ridge - z) / denom * EAVES_HALF_Y))


def _eval_profile(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / max(1e-6, x1 - x0)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


def _add_round_loft(bm, stations, segments=10, seg_mats=None, cap_start_mat=None, cap_end_mat=None,
                    phase=0.0, end_slant=0.0):
    """Closed circular/elliptical loft through [(Vector, rx, rz), ...] with triangle-fan caps (zero ngons)."""
    loops = []
    n_st = len(stations)
    for idx, (pos, rx, rz) in enumerate(stations):
        pos = Vector(pos)
        if idx == 0:
            ax = (Vector(stations[1][0]) - pos).normalized()
        elif idx == n_st - 1:
            ax = (pos - Vector(stations[idx - 1][0])).normalized()
        else:
            ax = (Vector(stations[idx + 1][0]) - Vector(stations[idx - 1][0])).normalized()
        side = ax.cross(Vector((0.0, 0.0, 1.0)))
        if side.length < 1e-6:
            side = ax.cross(Vector((1.0, 0.0, 0.0)))
        side.normalize()
        up = side.cross(ax).normalized()
        ring_v = []
        for i in range(segments):
            ang = phase + 2.0 * math.pi * i / segments
            ca, sa = math.cos(ang), math.sin(ang)
            pt = pos + side * (ca * rx) + up * (sa * rz)
            if idx == n_st - 1 and abs(end_slant) > 1e-5:
                pt = pt + ax * (end_slant * (0.65 * sa + 0.35 * ca))
            ring_v.append(bm.verts.new(pt))
        loops.append(ring_v)

    faces = []
    for k in range(n_st - 1):
        mi = seg_mats[k] if seg_mats is not None else MAT_TIMBER
        a, b = loops[k], loops[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
            faces.append(f)

    if cap_start_mat is not None:
        vc = bm.verts.new(Vector(stations[0][0]))
        a = loops[0]
        for i in range(segments):
            j = (i + 1) % segments
            f = bm.faces.new((a[j], a[i], vc))
            f.material_index = cap_start_mat
            faces.append(f)

    if cap_end_mat is not None:
        c_end = sum((v.co for v in loops[-1]), Vector()) / segments
        vc = bm.verts.new(c_end)
        b = loops[-1]
        for i in range(segments):
            j = (i + 1) % segments
            f = bm.faces.new((b[i], b[j], vc))
            f.material_index = cap_end_mat
            faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_rect_loft(bm, stations, seg_mats=None, cap_start_mat=None, cap_end_mat=None,
                   end_slant_0=0.0, end_slant_1=0.0):
    """Closed rectangular beam/purlin/rafter loft through [(p_center, side_vec, up_vec, w, h), ...].
    All-quad topology, zero ngons."""
    loops = []
    n_st = len(stations)
    for idx, (pos, sv, uv, w, h) in enumerate(stations):
        c = Vector(pos)
        s = Vector(sv).normalized() * (0.5 * w)
        u = Vector(uv).normalized() * (0.5 * h)
        pts = [c - s - u, c + s - u, c + s + u, c - s + u]
        if idx == 0 and abs(end_slant_0) > 1e-5:
            ax = (Vector(stations[1][0]) - c).normalized()
            pts = [pts[0] - ax * end_slant_0, pts[1] + ax * end_slant_0 * 0.4,
                   pts[2] + ax * end_slant_0, pts[3] - ax * end_slant_0 * 0.4]
        elif idx == n_st - 1 and abs(end_slant_1) > 1e-5:
            ax = (c - Vector(stations[idx - 1][0])).normalized()
            pts = [pts[0] - ax * end_slant_1 * 0.4, pts[1] + ax * end_slant_1,
                   pts[2] + ax * end_slant_1 * 0.4, pts[3] - ax * end_slant_1]
        loops.append([bm.verts.new(p) for p in pts])

    faces = []
    for k in range(n_st - 1):
        mi = seg_mats[k] if seg_mats is not None else MAT_TIMBER
        a, b = loops[k], loops[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
            faces.append(f)

    m0 = cap_start_mat if cap_start_mat is not None else (seg_mats[0] if seg_mats else MAT_TIMBER)
    m1 = cap_end_mat if cap_end_mat is not None else (seg_mats[-1] if seg_mats else MAT_TIMBER)
    f0 = bm.faces.new(list(reversed(loops[0])))
    f0.material_index = m0
    f1 = bm.faces.new(loops[-1])
    f1.material_index = m1
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_slope_purlin(bm, x_stations, y_abs, side_sign, seg_mats, w_slope=0.108, d_top=0.038, h_perp=0.088,
                      cap0=None, cap1=None, end_slant_0=0.0, end_slant_1=0.0):
    """Horizontal purlin/batten (обрешётка / слега) lying in the exact 43.9-deg roof plane at
    perpendicular depth d_top..d_top+h_perp (0.038..0.126): cleanly overlaps plank backs
    (0.040..0.044) above, embeds sheathing (0.060..0.070), and seats onto sloped rafters (0.120..)."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    tang = Vector((0.0, side_sign * COS_A, -SIN_A))
    sub_st = [x_stations[0]]
    sub_mats = []
    for k, (a, b) in enumerate(zip(x_stations, x_stations[1:])):
        dx = b[0] - a[0]
        steps = max(1, int(math.ceil(abs(dx) / 1.25)))
        mi = seg_mats[k]
        for s in range(1, steps + 1):
            t = s / steps
            sub_st.append(tuple(a[i] + (b[i] - a[i]) * t for i in range(5)))
            sub_mats.append(mi)

    stations = []
    for x, ws, hs, dy_s, dz_s in sub_st:
        p_surf = Vector((x, side_sign * y_abs, _roof_z(y_abs, x)))
        h_loc = h_perp * hs
        p_mid = p_surf + n_in * (d_top + 0.5 * h_loc) + Vector((0.0, dy_s, dz_s))
        stations.append((p_mid, tang, -n_in, w_slope * ws, h_loc))
    _add_rect_loft(bm, stations, seg_mats=sub_mats, cap_start_mat=cap0, cap_end_mat=cap1,
                   end_slant_0=end_slant_0, end_slant_1=end_slant_1)


def _build_purlins(col):
    """Build horizontal structural purlins on both front (-Y) and back (+Y) slopes:
    - Front top purlin (ya=0.28) split cleanly OPEN across X=+0.80..+1.66 so the full open sky
      V-notch reads unobstructed in front.png, back.png, and hero_3q.png.
    - Sparse, organic charred purlin stubs across the front fire breach (twin left broken stubs,
      single asymmetric mid-right broken stub, continuous lower cross-purlin + eave-slot batten)
      avoiding any dense ladder repetition. Every piece anchored deep into intact framing."""
    bm = bmesh.new()

    px = 3.642  # distinct from planks (3.650) and ridge cap (3.634) -> zero coplanar ends

    # === FRONT SLOPE (-Y) HORIZONTAL PURLINS ===
    # Row 1 (ya=0.28, Z~4.36): SPLIT OPEN across the sky V-notch (X=+0.80..+1.66) into two charred stubs!
    _add_slope_purlin(
        bm,
        [
            (-px,   1.00, 1.00, 0.0, 0.0),
            ( 0.12, 1.00, 1.00, 0.0, 0.0),
            ( 0.56, 0.90, 0.90, 0.0, -0.005),
            ( 0.80, 0.70, 0.68, 0.0, -0.016),
        ],
        y_abs=0.28, side_sign=-1.0,
        seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR],
        w_slope=0.110, d_top=0.038, h_perp=0.088,
        cap0=MAT_TIMBER, cap1=MAT_CHAR, end_slant_1=0.065,
    )
    _add_slope_purlin(
        bm,
        [
            (1.66, 0.70, 0.68, 0.0, -0.016),
            (1.98, 0.90, 0.90, 0.0, -0.005),
            (2.55, 1.00, 1.00, 0.0, 0.0),
            ( px,  1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=0.28, side_sign=-1.0,
        seg_mats=[MAT_CHAR, MAT_CHAR, MAT_TIMBER],
        w_slope=0.110, d_top=0.038, h_perp=0.088,
        cap0=MAT_CHAR, cap1=MAT_TIMBER, end_slant_0=0.065,
    )

    # Row 2 (ya=0.64, Z~4.02, below back V-notch bottom 4.10):
    # Left ragged snapped stub poking to X=+1.24; right side concealed cleanly inside intact right roof
    _add_slope_purlin(
        bm,
        [
            (-px,   1.00, 1.00, 0.0, 0.0),
            (-0.05, 1.00, 1.00, 0.0, 0.0),
            ( 0.78, 0.94, 0.92, 0.0, -0.006),
            ( 1.24, 0.68, 0.64, 0.0, -0.022),
        ],
        y_abs=0.64, side_sign=-1.0,
        seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR],
        w_slope=0.110, d_top=0.038, h_perp=0.088,
        cap0=MAT_TIMBER, cap1=MAT_CHAR, end_slant_1=0.070,
    )
    _add_slope_purlin(
        bm,
        [
            (2.58, 0.92, 0.92, 0.0, 0.0),
            ( px,  1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=0.64, side_sign=-1.0,
        seg_mats=[MAT_TIMBER],
        w_slope=0.100, d_top=0.038, h_perp=0.088,
        cap0=MAT_CHAR, cap1=MAT_TIMBER,
    )

    # Row 3 (ya=0.98, Z~3.70): longer left snapped stub (X=+1.36) + single expressive mid-right stub (ya=1.14 -> X=+1.92)
    _add_slope_purlin(
        bm,
        [
            (-px,   1.00, 1.00, 0.0, 0.0),
            (-0.05, 1.00, 1.00, 0.0, 0.0),
            ( 0.82, 0.94, 0.92, 0.0, -0.008),
            ( 1.36, 0.66, 0.62, 0.0, -0.026),
        ],
        y_abs=0.98, side_sign=-1.0,
        seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR],
        w_slope=0.112, d_top=0.038, h_perp=0.088,
        cap0=MAT_TIMBER, cap1=MAT_CHAR, end_slant_1=0.080,
    )
    _add_slope_purlin(
        bm,
        [
            (1.92, 0.66, 0.64, 0.0, -0.020),
            (2.42, 0.92, 0.92, 0.0, -0.005),
            (2.65, 1.00, 1.00, 0.0, 0.0),
            ( px,  1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=1.14, side_sign=-1.0,
        seg_mats=[MAT_CHAR, MAT_CHAR, MAT_TIMBER],
        w_slope=0.110, d_top=0.038, h_perp=0.088,
        cap0=MAT_CHAR, cap1=MAT_TIMBER, end_slant_0=0.075,
    )

    # Row 4: Strong lower continuous charred cross-purlin (ya=1.62, Z~3.07)
    _add_slope_purlin(
        bm,
        [
            (-px,   1.00, 1.00, 0.0, 0.0),
            ( 0.30, 1.00, 1.00, 0.0, 0.0),
            ( 0.88, 0.92, 0.90, 0.0, -0.005),
            ( 1.48, 0.86, 0.84, 0.0, -0.012),
            ( 2.15, 0.94, 0.92, 0.0, -0.004),
            ( 2.52, 1.00, 1.00, 0.0, 0.0),
            ( px,   1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=1.62, side_sign=-1.0,
        seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR, MAT_CHAR, MAT_CHAR, MAT_TIMBER],
        w_slope=0.116, d_top=0.038, h_perp=0.090,
        cap0=MAT_TIMBER, cap1=MAT_TIMBER,
    )

    # Row 5: Lower breach batten (ya=2.10, Z~2.61, visible across narrow lower eave slot)
    _add_slope_purlin(
        bm,
        [
            (-px,   1.00, 1.00, 0.0, 0.0),
            ( 0.80, 1.00, 1.00, 0.0, 0.0),
            ( 1.48, 0.84, 0.82, 0.0, -0.008),
            ( 2.08, 1.00, 1.00, 0.0, 0.0),
            ( px,   1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=2.10, side_sign=-1.0,
        seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR, MAT_TIMBER],
        w_slope=0.096, d_top=0.038, h_perp=0.088,
        cap0=MAT_TIMBER, cap1=MAT_TIMBER,
    )

    # Row 6: Concealed eave-line backing batten (ya=2.48, Z~2.25) — split around front eave breach [1.18, 1.78]
    _add_slope_purlin(
        bm,
        [(-px, 1.0, 1.0, 0.0, 0.0), (1.12, 1.0, 1.0, 0.0, 0.0)],
        y_abs=2.48, side_sign=-1.0, seg_mats=[MAT_TIMBER],
        w_slope=0.085, d_top=0.038, h_perp=0.072, cap0=MAT_TIMBER, cap1=MAT_CHAR,
    )
    _add_slope_purlin(
        bm,
        [(1.84, 1.0, 1.0, 0.0, 0.0), (px, 1.0, 1.0, 0.0, 0.0)],
        y_abs=2.48, side_sign=-1.0, seg_mats=[MAT_TIMBER],
        w_slope=0.085, d_top=0.038, h_perp=0.072, cap0=MAT_CHAR, cap1=MAT_TIMBER,
    )

    # === BACK SLOPE (+Y) HORIZONTAL PURLINS ===
    # Back Row 1 (ya=0.34, Z~4.30): split cleanly clear of back sky notch X=+0.70..+1.76
    _add_slope_purlin(
        bm,
        [
            (-px,  1.00, 1.00, 0.0, 0.0),
            (0.45, 1.00, 1.00, 0.0, 0.0),
            (0.70, 0.74, 0.72, 0.0, -0.008),
        ],
        y_abs=0.34, side_sign=+1.0, seg_mats=[MAT_TIMBER, MAT_CHAR],
        w_slope=0.096, d_top=0.038, h_perp=0.088, cap0=MAT_TIMBER, cap1=MAT_CHAR, end_slant_1=0.05,
    )
    _add_slope_purlin(
        bm,
        [
            (1.76, 0.74, 0.72, 0.0, -0.008),
            (2.05, 1.00, 1.00, 0.0, 0.0),
            ( px,  1.00, 1.00, 0.0, 0.0),
        ],
        y_abs=0.34, side_sign=+1.0, seg_mats=[MAT_CHAR, MAT_TIMBER],
        w_slope=0.096, d_top=0.038, h_perp=0.088, cap0=MAT_CHAR, cap1=MAT_TIMBER, end_slant_0=0.05,
    )

    # Back Row 2..4: continuous full-length below back notch (Z<=3.86); Row 2 & 3 blackened across breach cavity
    for ya_b, char_band in ((0.82, (0.35, 2.05)), (1.58, (0.35, 2.05)), (2.32, None)):
        if char_band is not None:
            _add_slope_purlin(
                bm,
                [
                    (-px,          1.0, 1.0, 0.0, 0.0),
                    (char_band[0], 1.0, 1.0, 0.0, 0.0),
                    (char_band[1], 1.0, 1.0, 0.0, 0.0),
                    ( px,          1.0, 1.0, 0.0, 0.0),
                ],
                y_abs=ya_b, side_sign=+1.0, seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_TIMBER],
                w_slope=0.096, d_top=0.038, h_perp=0.088, cap0=MAT_TIMBER, cap1=MAT_TIMBER,
            )
        else:
            _add_slope_purlin(
                bm,
                [(-px, 1.0, 1.0, 0.0, 0.0), (px, 1.0, 1.0, 0.0, 0.0)],
                y_abs=ya_b, side_sign=+1.0, seg_mats=[MAT_TIMBER],
                w_slope=0.096, d_top=0.038, h_perp=0.088, cap0=MAT_TIMBER, cap1=MAT_TIMBER,
            )

    o = obj_from_bm("BN_roof_purlins", bm, col, _materials())
    add_bevel(o, width=0.005, segments=1, limit='ANGLE', angle_deg=45)
    finish_shading(o, angle_deg=35)
    return o


def _add_rafter(bm, x_top, x_bot, y_top_abs, y_bot_abs, side_sign,
                mat_idx=MAT_TIMBER, w=0.115, d_top=0.120, h_perp=0.155, charred_rough=False, seed=0):
    """Build one structural rafter lying STRICTLY in the 43.9-deg roof plane underneath the
    horizontal purlins (d_top=0.120 embeds 6 mm into purlin bottom 0.126), anchored cleanly
    into the ridge pole stubs above and seated onto the wall top plate (|Y|=2.02, Z=2.34) below."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    p_top_s = Vector((x_top, side_sign * y_top_abs, _roof_z(y_top_abs, x_top)))
    p_bot_s = Vector((x_bot, side_sign * y_bot_abs, _roof_z(y_bot_abs, x_bot)))
    ax = (p_top_s - p_bot_s).normalized()
    sv = n_in.cross(ax).normalized()
    uv = -n_in

    if charred_rough:
        ts = [0.0, 0.25, 0.55, 0.80, 1.0]
        ws = [1.00, 0.96, 0.88, 0.86, 0.88]
        hs = [1.00, 0.96, 0.90, 0.82, 0.54]
    else:
        ts = [0.0, 0.50, 0.90, 1.0]
        ws = [1.00, 1.00, 1.00, 0.92]
        hs = [1.00, 1.00, 0.88, 0.54]

    stations = []
    for t, ws_i, hs_i in zip(ts, ws, hs):
        ya = y_bot_abs + (y_top_abs - y_bot_abs) * t
        xa = x_bot + (x_top - x_bot) * t
        tail_scale = max(0.58, 1.0 - max(0.0, ya - 2.22) * 0.90)
        h_loc = h_perp * hs_i * tail_scale
        p_surf = Vector((xa, side_sign * ya, _roof_z(ya, xa)))
        p_mid = p_surf + n_in * (d_top + 0.5 * h_loc)
        if charred_rough and 0.1 < t < 0.9:
            p_mid += sv * rnd.uniform(-0.005, 0.005)
        stations.append((p_mid, sv, uv, w * ws_i, h_loc))

    _add_rect_loft(bm, stations, seg_mats=[mat_idx] * (len(stations) - 1),
                   cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _build_rafters(col):
    """Build 4 blackened charred breach rafters crossing the front fire hole in the exact 43.9-deg
    roof plane (anchored into the broken ridge stubs above and front wall top plate Y=-2.02,
    Z=2.34 below), plus split longitudinal round ridge pole stubs (OPEN across X=+0.78..+1.66)
    and staggered concealed intact timber rafters."""
    bm_exp = bmesh.new()

    # 1. Left exposed breach rafter: anchors squarely into left charred ridge stub (X=+0.75) & frames left sky edge
    _add_rafter(bm_exp, x_top=0.75, x_bot=0.84, y_top_abs=0.072, y_bot_abs=2.32,
                side_sign=-1.0, mat_idx=MAT_CHAR, w=0.118, d_top=0.120, h_perp=0.158,
                charred_rough=True, seed=11)
    # 2. Right exposed breach rafter: anchors into right charred ridge stub (X=+1.84) & frames right sky edge
    _add_rafter(bm_exp, x_top=1.84, x_bot=1.74, y_top_abs=0.072, y_bot_abs=2.32,
                side_sign=-1.0, mat_idx=MAT_CHAR, w=0.118, d_top=0.120, h_perp=0.158,
                charred_rough=True, seed=12)
    # 3. Left-rim charred framing rafter (anchors left intact planks & broken left purlin stubs)
    _add_rafter(bm_exp, x_top=0.24, x_bot=0.24, y_top_abs=0.072, y_bot_abs=2.34,
                side_sign=-1.0, mat_idx=MAT_CHAR, w=0.112, d_top=0.120, h_perp=0.156,
                charred_rough=True, seed=13)
    # 4. Right-rim charred framing rafter (anchors right intact planks & right mid purlin stub)
    _add_rafter(bm_exp, x_top=2.48, x_bot=2.48, y_top_abs=0.072, y_bot_abs=2.34,
                side_sign=-1.0, mat_idx=MAT_CHAR, w=0.112, d_top=0.120, h_perp=0.156,
                charred_rough=True, seed=14)

    o_exp = obj_from_bm("BN_roof_rafters_breach", bm_exp, col, _materials())
    add_bevel(o_exp, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o_exp, angle_deg=35)

    # Concealed intact structural rafters seated INSIDE the gable walls (|X|<=3.02), plus split
    # longitudinal round ridge pole (конь) broken cleanly OPEN across the V-notch X=+0.78..+1.66!
    bm_fr = bmesh.new()

    # Left ridge pole stub: -3.680 (gable/bargeboard) -> charred fractured tip at X=+0.78
    left_ridge = [
        (-3.680, 0.080, 0.080, 0.000),
        (-2.000, 0.080, 0.080, 0.000),
        ( 0.120, 0.078, 0.078, 0.000),
        ( 0.560, 0.070, 0.068, -0.004),
        ( 0.780, 0.056, 0.052, -0.014),
    ]
    _add_round_loft(
        bm_fr,
        [((x, 0.0, _ridge_z_at(x) - 0.090 + dz), rx, rz) for x, rx, rz, dz in left_ridge],
        segments=10, seg_mats=[MAT_TIMBER, MAT_TIMBER, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_TIMBER, cap_end_mat=MAT_CHAR, phase=math.pi / 10.0, end_slant=0.068,
    )

    # Right ridge pole stub: +3.680 (gable/bargeboard) -> charred fractured tip at X=+1.66
    right_ridge = [
        (3.680, 0.080, 0.080, 0.000),
        (2.300, 0.078, 0.078, 0.000),
        (1.900, 0.070, 0.068, -0.004),
        (1.660, 0.056, 0.052, -0.014),
    ]
    _add_round_loft(
        bm_fr,
        [((x, 0.0, _ridge_z_at(x) - 0.090 + dz), rx, rz) for x, rx, rz, dz in right_ridge],
        segments=10, seg_mats=[MAT_TIMBER, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_TIMBER, cap_end_mat=MAT_CHAR, phase=math.pi / 10.0, end_slant=0.068,
    )

    for xr in (-3.02, -2.26, -1.48, -0.68, 3.02):
        _add_rafter(bm_fr, xr, xr, y_top_abs=0.075, y_bot_abs=2.36, side_sign=-1.0, mat_idx=MAT_TIMBER)
    for xr in (-2.94, -2.18, -1.40, -0.60, 2.94):
        _add_rafter(bm_fr, xr, xr, y_top_abs=0.075, y_bot_abs=2.42, side_sign=+1.0, mat_idx=MAT_TIMBER)
    for xr in (0.44, 1.96):
        _add_rafter(bm_fr, xr, xr, y_top_abs=0.075, y_bot_abs=2.42, side_sign=+1.0, mat_idx=MAT_CHAR)

    o_fr = obj_from_bm("BN_roof_framing", bm_fr, col, _materials())
    finish_shading(o_fr, angle_deg=35)
    return o_exp, o_fr


def _add_sheathing_strip(bm, xy_top_pairs, y_eaves, side_sign, d_top=0.060, thick=0.010, char_x_range=None):
    """Recessed dark under-sheathing panel (M('timber'), or M('char_wood') inside char_x_range)
    at perpendicular depth 0.060..0.070: subdivided along both X and Y so every quad is flat and
    matches the exact local roof normal, staying >=18 mm clear of every plank/purlin/rafter."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    sub_pairs = [xy_top_pairs[0]]
    for (xa, ya), (xb, yb) in zip(xy_top_pairs, xy_top_pairs[1:]):
        steps = max(1, int(math.ceil(abs(xb - xa) / 0.90)))
        for s in range(1, steps + 1):
            t = s / steps
            sub_pairs.append((xa + (xb - xa) * t, ya + (yb - ya) * t))

    y_steps = 3
    top_grid = []
    bot_grid = []
    for x, y_top in sub_pairs:
        col_t, col_b = [], []
        for j in range(y_steps + 1):
            ya = y_eaves + (y_top - y_eaves) * (j / y_steps)
            p = Vector((x, side_sign * ya, _roof_z(ya, x)))
            col_t.append(bm.verts.new(p + n_in * d_top))
            col_b.append(bm.verts.new(p + n_in * (d_top + thick)))
        top_grid.append(col_t)
        bot_grid.append(col_b)

    faces = []
    nx = len(sub_pairs)
    for k in range(nx - 1):
        xm = 0.5 * (sub_pairs[k][0] + sub_pairs[k + 1][0])
        mi = MAT_CHAR if (char_x_range is not None and char_x_range[0] <= xm <= char_x_range[1]) else MAT_TIMBER
        for j in range(y_steps):
            f_t = bm.faces.new((top_grid[k][j], top_grid[k][j + 1], top_grid[k + 1][j + 1], top_grid[k + 1][j]))
            f_b = bm.faces.new((bot_grid[k][j], bot_grid[k + 1][j], bot_grid[k + 1][j + 1], bot_grid[k][j + 1]))
            f_t.material_index = mi
            f_b.material_index = mi
            faces.extend([f_t, f_b])
        f_e = bm.faces.new((top_grid[k][0], top_grid[k + 1][0], bot_grid[k + 1][0], bot_grid[k][0]))
        f_u = bm.faces.new((top_grid[k + 1][y_steps], top_grid[k][y_steps], bot_grid[k][y_steps], bot_grid[k + 1][y_steps]))
        f_e.material_index = mi
        f_u.material_index = mi
        faces.extend([f_e, f_u])

    for j in range(y_steps):
        f_l = bm.faces.new((top_grid[0][j + 1], top_grid[0][j], bot_grid[0][j], bot_grid[0][j + 1]))
        f_r = bm.faces.new((top_grid[-1][j], top_grid[-1][j + 1], bot_grid[-1][j + 1], bot_grid[-1][j]))
        f_l.material_index = MAT_TIMBER
        f_r.material_index = MAT_TIMBER
        faces.extend([f_l, f_r])

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_sheathing(col, front_bot_prof, back_notch_prof):
    """Build recessed dark under-sheathing behind intact roof zones ONLY, stopping >=20 cm away
    from all fire-hole and back-notch edges so organic tapered plank ends read cleanly against void/sky."""
    bm = bmesh.new()
    y_eaves = PLANK_EAVES_Y - 0.050
    y_ridge = 0.085
    sx_f = 3.624
    sx_b = 3.616

    # 1. Front-left intact zone (-3.624..+0.02) + lower skirt under left breach stubs (+0.02..+1.06)
    fl_pairs = [(-sx_f, y_ridge), (0.02, y_ridge)]
    for x in (0.18, 0.40, 0.62, 0.84, 1.06):
        z_b = _eval_profile(front_bot_prof, x)
        y_t = min(y_eaves - 0.14, _y_from_z(z_b, x) + 0.12)
        fl_pairs.append((x, y_t))
    _add_sheathing_strip(bm, fl_pairs, y_eaves, -1.0)

    # 2. Front-right lower skirt (+1.88..+2.68) + intact right zone (+2.68..+3.624)
    fr_pairs = []
    for x in (1.88, 2.12, 2.34, 2.52):
        z_b = _eval_profile(front_bot_prof, x)
        y_t = min(y_eaves - 0.14, _y_from_z(z_b, x) + 0.12)
        fr_pairs.append((x, y_t))
    fr_pairs.extend([(2.72, y_ridge), (sx_f, y_ridge)])
    _add_sheathing_strip(bm, fr_pairs, y_eaves, -1.0)

    # 3. Back slope full width (-3.616..+3.616), tracking 8 cm below back ridge V-notch so zero
    #    8 mm vertical sky hairlines leak below the notch while staying hidden behind plank rims!
    bk_xs = [-sx_b, 0.35, 0.64, 0.80, 0.96, 1.16, 1.36, 1.52, 1.66, 1.82, 2.10, sx_b]
    bk_pairs = []
    for x in bk_xs:
        if 0.64 <= x <= 1.82:
            z_n = _eval_profile(back_notch_prof, x)
            y_t = min(y_eaves - 0.16, max(y_ridge, _y_from_z(z_n, x) + 0.085))
        else:
            y_t = y_ridge
        bk_pairs.append((x, y_t))
    _add_sheathing_strip(bm, bk_pairs, y_eaves, +1.0, char_x_range=(0.35, 2.10))

    o = obj_from_bm("BN_roof_sheathing", bm, col, _materials())
    finish_shading(o, angle_deg=35)
    return o


def _add_roof_plank(bm, x0, x1, y_near_l, y_near_r, y_far_l, y_far_r, side_sign, thick,
                    burn_near=False, burn_far=False, splinter_near=None, seed=0):
    """Build one closed vertical roof plank in unified MAT_PLANK (`M('plank')`) whose cut ends
    follow the exact diagonal oval/V-notch tangent `(y_near_l, y_near_r)` / `(y_far_l, y_far_r)`
    with subtle organic charred-edge thinning and optional narrow splinter tooth — eliminating
    boxy 27 cm stair-stepping while keeping all-quad topology (zero ngons)."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    w = x1 - x0
    min_span = min(y_far_l - y_near_l, y_far_r - y_near_r)
    if min_span < 0.07:
        return []

    def cross_ring(ya_l, ya_r, xa, xb, th):
        p0 = Vector((xa, side_sign * ya_l, _roof_z(ya_l, xa)))
        p1 = Vector((xb, side_sign * ya_r, _roof_z(ya_r, xb)))
        p2 = p1 + n_in * th
        p3 = p0 + n_in * th
        return [bm.verts.new(p) for p in (p0, p1, p2, p3)]

    rings = []

    # --- NEAR END (toward ridge) ---
    if burn_near and min_span > 0.22:
        if splinter_near in ("left", "right"):
            # Tapered organic diagonal shoulder with a subtle edge splinter pointing along the curve
            sw = w * rnd.uniform(0.42, 0.56)
            if splinter_near == "left":
                xa, xb = x0, x0 + sw
                y_tip_l = max(0.01, y_near_l - rnd.uniform(0.03, 0.06))
                y_tip_r = y_near_l + (y_near_r - y_near_l) * (sw / w) + rnd.uniform(0.01, 0.03)
            else:
                xa, xb = x1 - sw, x1
                y_tip_l = y_near_l + (y_near_r - y_near_l) * (1.0 - sw / w) + rnd.uniform(0.01, 0.03)
                y_tip_r = max(0.01, y_near_r - rnd.uniform(0.03, 0.06))
            rings.append(cross_ring(y_tip_l, y_tip_r, xa, xb, thick * 0.66))
            y_sh_l = min(y_far_l - 0.08, y_near_l + 0.10)
            y_sh_r = min(y_far_r - 0.08, y_near_r + 0.10)
            rings.append(cross_ring(y_sh_l, y_sh_r, x0, x1, thick * 0.96))
        else:
            # Smooth organic diagonal taper tracking the exact oval / V-notch slope
            rings.append(cross_ring(y_near_l, y_near_r, x0, x1, thick * 0.72))
            y_sh_l = min(y_far_l - 0.06, y_near_l + 0.11)
            y_sh_r = min(y_far_r - 0.06, y_near_r + 0.11)
            rings.append(cross_ring(y_sh_l, y_sh_r, x0, x1, thick * 0.98))
    else:
        rings.append(cross_ring(y_near_l, y_near_r, x0, x1, thick))

    # --- FAR END (toward eaves) ---
    if burn_far and min_span > 0.22:
        y_sh_l = max(y_near_l + 0.06, y_far_l - 0.10)
        y_sh_r = max(y_near_r + 0.06, y_far_r - 0.10)
        rings.append(cross_ring(y_sh_l, y_sh_r, x0, x1, thick * 0.98))
        rings.append(cross_ring(y_far_l, y_far_r, x0, x1, thick * 0.72))
    else:
        rings.append(cross_ring(y_far_l, y_far_r, x0, x1, thick))

    faces = []
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = MAT_PLANK
            faces.append(f)

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = MAT_PLANK
    f1 = bm.faces.new(rings[-1])
    f1.material_index = MAT_PLANK
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_scalloped_flank_plank(bm, x0, x1, y_near, y_far, side_sign, thick, scallop_side, stations_yz):
    """Build an outer breach-flanking roof plank whose breach-facing vertical margin curves
    organically inward around the widest part of the oval fire hole (no ruler-straight flank).
    stations_yz: list of (y_abs, inset_m, th_scale) from ridge to eaves. Unified MAT_PLANK."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    rings = []
    for ya, inset, ts in stations_yz:
        ya_c = max(y_near, min(y_far, ya))
        xa = x0 + (inset if scallop_side == "left" else 0.0)
        xb = x1 - (inset if scallop_side == "right" else 0.0)
        p0 = Vector((xa, side_sign * ya_c, _roof_z(ya_c, xa)))
        p1 = Vector((xb, side_sign * ya_c, _roof_z(ya_c, xb)))
        p2 = p1 + n_in * (thick * ts)
        p3 = p0 + n_in * (thick * ts)
        rings.append([bm.verts.new(p) for p in (p0, p1, p2, p3)])

    faces = []
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = MAT_PLANK
            faces.append(f)

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = MAT_PLANK
    f1 = bm.faces.new(rings[-1])
    f1.material_index = MAT_PLANK
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_planks(col):
    """Build individual weathered vertical roof planks uniformly in M('plank') so the materials
    pass paints seamless charcoal soot halos without a hard material cliff. Every breached plank
    tracks the exact diagonal oval / V-notch curve across its left & right edges (no stair-step)."""
    bm = bmesh.new()
    rnd = random.Random(73)

    raw_w = [1.0 + rnd.uniform(-0.06, 0.06) for _ in range(PLANK_COUNT)]
    avail = 2.0 * PLANK_X_SPAN - (PLANK_COUNT - 1) * PLANK_GAP
    scale = avail / sum(raw_w)
    widths = [w * scale for w in raw_w]

    # Smooth organic oval/teardrop front breach profiles measured off ref/front.png & ref/hero_3q.png
    front_bot_prof = [
        (0.18, 3.88),
        (0.36, 3.52),
        (0.56, 3.18),
        (0.78, 2.86),
        (1.02, 2.74),
        (1.18, 2.60),
        (1.78, 2.62),
        (1.96, 2.84),
        (2.14, 3.06),
        (2.34, 3.36),
        (2.54, 3.74),
    ]
    front_top_left_prof = [
        (0.18, 4.00),
        (0.38, 4.24),
        (0.58, 4.44),
        (0.76, 4.58),
    ]
    front_top_right_prof = [
        (1.96, 4.52),
        (2.16, 4.30),
        (2.36, 4.08),
        (2.54, 3.86),
    ]

    # Smooth jagged V-notch profile on back (+Y) slope matching ref/mask_back.png (deepest Z=4.10 at X=1.36)
    back_notch_prof = [
        (0.68, 4.65),
        (0.80, 4.50),
        (0.96, 4.42),
        (1.16, 4.26),
        (1.36, 4.10),
        (1.52, 4.26),
        (1.66, 4.44),
        (1.78, 4.65),
    ]

    x_cur = -PLANK_X_SPAN
    for k in range(PLANK_COUNT):
        x0 = x_cur
        x1 = x0 + widths[k]
        xc = 0.5 * (x0 + x1)
        x_cur = x1 + PLANK_GAP

        # --- FRONT SLOPE (-Y) ---
        y_eaves_f = PLANK_EAVES_Y + rnd.uniform(-0.018, 0.018)
        thick_f = PLANK_BASE_THICK + rnd.uniform(-0.002, 0.002)
        y_ridge = 0.008

        if x1 <= 0.18 or x0 >= 2.54:
            # Fully intact vertical plank from ridge to eaves
            _add_roof_plank(bm, x0, x1, y_ridge, y_ridge, y_eaves_f, y_eaves_f, -1.0, thick_f, seed=100 + k)
        elif x0 < 0.18 < x1:
            # Outer-left oval border plank: fire-eaten inward scallop along its right (+X) edge!
            _add_scalloped_flank_plank(
                bm, x0, x1, y_ridge, y_eaves_f, -1.0, thick_f, "right",
                [
                    (y_ridge, 0.000, 1.00),
                    (0.32,    0.015, 0.98),
                    (0.62,    0.075, 0.90),
                    (0.92,    0.105, 0.86),
                    (1.22,    0.055, 0.92),
                    (1.56,    0.012, 0.98),
                    (y_eaves_f, 0.000, 1.00),
                ],
            )
        elif x0 < 2.54 < x1:
            # Outer-right oval border plank: fire-eaten inward scallop along its left (-X) edge!
            _add_scalloped_flank_plank(
                bm, x0, x1, y_ridge, y_eaves_f, -1.0, thick_f, "left",
                [
                    (y_ridge, 0.000, 1.00),
                    (0.45,    0.018, 0.98),
                    (0.80,    0.088, 0.88),
                    (1.12,    0.105, 0.86),
                    (1.42,    0.052, 0.92),
                    (1.75,    0.010, 0.98),
                    (y_eaves_f, 0.000, 1.00),
                ],
            )
        elif 1.18 <= xc <= 1.78:
            # Completely burned through from ridge all the way to the front eave
            pass
        else:
            # Lower plank stub: exact diagonal curve evaluated at BOTH x0 and x1 -> smooth oval rim!
            xl_c = max(0.18, min(2.54, x0))
            xr_c = max(0.18, min(2.54, x1))
            zl = _eval_profile(front_bot_prof, xl_c) + rnd.uniform(-0.025, 0.025)
            zr = _eval_profile(front_bot_prof, xr_c) + rnd.uniform(-0.025, 0.025)
            # Keep splinters leaning into the eave-cut corners (X~1.05 left, X~1.90 right)
            spl = "left" if (0.95 < xc < 1.22) else ("right" if (1.76 < xc < 2.02) else None)
            _add_roof_plank(
                bm, x0, x1,
                _y_from_z(zl, x0), _y_from_z(zr, x1),
                y_eaves_f, y_eaves_f, -1.0, thick_f,
                burn_near=True, splinter_near=spl, seed=200 + k,
            )

            # Upper plank stubs on intact ridge flanks ONLY (anchored solidly onto ridge stubs & Row 1 purlin!)
            if x1 <= 0.78:
                zul = _eval_profile(front_top_left_prof, max(0.18, x0)) + rnd.uniform(-0.02, 0.02)
                zur = _eval_profile(front_top_left_prof, min(0.76, x1)) + rnd.uniform(-0.02, 0.02)
                yfl, yfr = _y_from_z(zul, x0), _y_from_z(zur, x1)
                if min(yfl, yfr) > 0.14:
                    _add_roof_plank(bm, x0, x1, y_ridge, y_ridge, yfl, yfr, -1.0, thick_f,
                                    burn_far=True, seed=300 + k)
            elif x0 >= 1.94:
                zul = _eval_profile(front_top_right_prof, max(1.96, x0)) + rnd.uniform(-0.02, 0.02)
                zur = _eval_profile(front_top_right_prof, min(2.54, x1)) + rnd.uniform(-0.02, 0.02)
                yfl, yfr = _y_from_z(zul, x0), _y_from_z(zur, x1)
                if min(yfl, yfr) > 0.14:
                    _add_roof_plank(bm, x0, x1, y_ridge, y_ridge, yfl, yfr, -1.0, thick_f,
                                    burn_far=True, seed=350 + k)

        # --- BACK SLOPE (+Y) ---
        y_eaves_b = PLANK_EAVES_Y + rnd.uniform(-0.018, 0.018)
        thick_b = PLANK_BASE_THICK + rnd.uniform(-0.002, 0.002)

        if x1 > 0.68 and x0 < 1.78:
            # Smooth angled V-notch cut evaluated at BOTH x0 and x1 (zero boxy stair steps!)
            znl = _eval_profile(back_notch_prof, x0) + rnd.uniform(-0.015, 0.015)
            znr = _eval_profile(back_notch_prof, x1) + rnd.uniform(-0.015, 0.015)
            ynl = max(y_ridge, _y_from_z(znl, x0))
            ynr = max(y_ridge, _y_from_z(znr, x1))
            if max(ynl, ynr) > y_ridge + 0.03:
                _add_roof_plank(bm, x0, x1, ynl, ynr, y_eaves_b, y_eaves_b, +1.0, thick_b,
                                burn_near=True, seed=400 + k)
            else:
                _add_roof_plank(bm, x0, x1, y_ridge, y_ridge, y_eaves_b, y_eaves_b, +1.0, thick_b, seed=500 + k)
        else:
            _add_roof_plank(bm, x0, x1, y_ridge, y_ridge, y_eaves_b, y_eaves_b, +1.0, thick_b, seed=500 + k)

    o = obj_from_bm("BN_roof_planks", bm, col, _materials())
    add_bevel(o, width=0.004, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o, front_bot_prof, back_notch_prof


def _add_ridge_span(bm, x_outer, x_char_start, x_tip):
    """Build one weathered ridge cap timber (охлупень) straddling Y=0 along an intact outer
    span, tapering to a charred fractured tip at the open V-notch. Capped with 3 clean convex
    quads (zero ngons, zero zero-area bevel faces)."""
    base_prof = [
        (0.000,  0.008),
        (0.072, -0.020),
        (0.130, -0.098),
        (0.102, -0.132),
        (0.000, -0.078),
        (-0.102, -0.132),
        (-0.130, -0.098),
        (-0.072, -0.020),
    ]
    n = len(base_prof)
    dir_in = 1.0 if x_tip > x_outer else -1.0

    xs = [
        (x_outer, 1.00, 1.00),
        (x_outer + dir_in * 0.80, 1.00, 1.00),
        (x_char_start, 0.98, 0.98),
        (x_char_start + dir_in * 0.16, 0.86, 0.84),
        (x_tip, 0.48, 0.44),
    ]
    seg_mats = [MAT_TIMBER, MAT_TIMBER, MAT_CHAR, MAT_CHAR]

    loops = []
    for x, sy, sz in xs:
        zt = _ridge_z_at(x) + 0.008
        loops.append([bm.verts.new((x, py * sy, zt + pz * sz)) for py, pz in base_prof])

    faces = []
    for k in range(len(loops) - 1):
        mi = seg_mats[k]
        a, b = loops[k], loops[k + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
            faces.append(f)

    cap_quads = [(0, 1, 4, 7), (1, 2, 3, 4), (4, 5, 6, 7)]
    for loop, flip, mi in ((loops[0], True, MAT_TIMBER), (loops[-1], False, MAT_CHAR)):
        for q in cap_quads:
            vs = [loop[i] for i in (reversed(q) if flip else q)]
            f = bm.faces.new(vs)
            f.material_index = mi
            faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_ridge(col):
    """Build weathered carved ridge cap timber (охлупень), cleanly broken and charred over the
    open V-notch X=+0.74..+1.68 matching ref/back.png. Ends at +-3.634 clear of planks/purlins."""
    bm = bmesh.new()
    _add_ridge_span(bm, x_outer=-3.634, x_char_start=0.40, x_tip=0.74)
    _add_ridge_span(bm, x_outer=3.634, x_char_start=2.02, x_tip=1.68)
    o = obj_from_bm("BN_roof_ridge", bm, col, _materials())
    add_bevel(o, width=0.007, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _add_bargeboard_plank(bm, x_lo, x_hi, side_sign):
    """Build one heavy gable bargeboard (причелина) in YZ with exact crossed scissor finial
    reaching FINIAL_H = 5.100 m and double-tooth notched eave cut measured directly from
    ref/right.png. All-quad loft, zero ngons."""
    pairs_u = [
        (-0.305, 5.100, -0.475, 4.924),
        ( 0.000, 4.804, -0.170, 4.628),
        ( 0.340, 4.474,  0.170, 4.298),
        ( 1.350, 3.494,  1.180, 3.318),
        ( 2.380, 2.495,  2.210, 2.319),
        ( 2.550, 2.330,  2.374, 2.148),
        ( 2.625, 2.256,  2.505, 2.022),
        ( 2.675, 2.206,  2.575, 2.075),
        ( 2.735, 2.145,  2.648, 2.022),
    ]

    loops = []
    for yt, zt, yb, zb in pairs_u:
        pts = [
            (x_lo, side_sign * yt, zt),
            (x_hi, side_sign * yt, zt),
            (x_hi, side_sign * yb, zb),
            (x_lo, side_sign * yb, zb),
        ]
        loops.append([bm.verts.new(p) for p in pts])

    faces = []
    for k in range(len(loops) - 1):
        a, b = loops[k], loops[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = MAT_TIMBER
            faces.append(f)

    f0 = bm.faces.new(list(reversed(loops[0])))
    f0.material_index = MAT_TIMBER
    f1 = bm.faces.new(loops[-1])
    f1.material_index = MAT_TIMBER
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_bargeboards(col):
    """Build heavy lapped crossed gable bargeboards (причелины) on both -X and +X gable ends.
    Inner (+Y slope) and outer (-Y slope) boards overlap by 6 mm in X so they interlock cleanly
    with zero coplanar faces while showing the twin finial bars in front.png & back.png."""
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        if sx > 0:
            _add_bargeboard_plank(bm, 3.595, 3.662, +1.0)
            _add_bargeboard_plank(bm, 3.656, 3.724, -1.0)
        else:
            _add_bargeboard_plank(bm, -3.662, -3.595, +1.0)
            _add_bargeboard_plank(bm, -3.724, -3.656, -1.0)
        # Apex tie-block anchoring crossed bargeboards solidly to gable triangle peak & ridge pole
        beam(bm, (sx * 3.12, 0.0, 4.55), (sx * 3.694, 0.0, 4.62), 0.11, 0.11, mat_index=MAT_TIMBER)

    o = obj_from_bm("BN_roof_bargeboards", bm, col, _materials())
    add_bevel(o, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def build(sc, col):
    _build_purlins(col)
    _build_rafters(col)
    _, front_bot_prof, back_notch_prof = _build_planks(col)
    _build_sheathing(col, front_bot_prof, back_notch_prof)
    _build_ridge(col)
    _build_bargeboards(col)
