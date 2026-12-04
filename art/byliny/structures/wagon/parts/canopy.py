# Hooped torn canvas canopy of the Byliny raided merchant wagon ("Заросший тракт").
# Round 2 sculpted revision:
#   - BW_canopy_hoops:   4 chamfered bent-wood arched hoops (Hoop 4 at Y=2.390 clear of rear
#                        collar; hoop feet at |X|=0.657..0.687 cleanly inside body side walls)
#   - BW_canopy_battens: 5 smoothly bowed upper interior longitudinal wooden stringer battens
#                        (u = 0.36..0.64, all Z >= 2.18 m cleanly above the +X raid tear so ZERO
#                        horizontal bars appear across the tear from either exterior or interior)
#   - BW_canopy_cloth:   watertight double-walled draped burlap canopy (outward normals on both
#                        outer & inner shells for doubleSided: false), C1 softly rounded hoop
#                        crests, bold 26-36 mm sculpted tension folds, deep 37 mm scalloped lower
#                        hem waves (Z=1.215..1.252 m), rich 30 mm fluted front parted curtains
#                        with crisp 8 cm lower-left V-notch, thick 8-9.5 cm pleated rear arch
#                        collar + diagonally draped gathered tattered +X flap, and organic
#                        21-point jagged +X raid tear framed around Hoop 3 with smooth quad
#                        surround (0 shading dent below tear) and multi-pointed curled torn skirt.

import math
import bpy
import bmesh
from mathutils import Vector

# Measured outer half-arch profile (|X|, Z) from front.png and back.png (hem to crown),
# with lower hem clearing top rail (RAIL_OUT_X = 0.750) while sitting snugly inside hemp rope (0.758).
_ARCH_CTRL = [
    (0.760, 1.242),
    (0.759, 1.275),
    (0.754, 1.310),
    (0.746, 1.350),
    (0.741, 1.435),
    (0.738, 1.535),
    (0.733, 1.620),
    (0.724, 1.700),
    (0.709, 1.780),
    (0.684, 1.860),
    (0.656, 1.940),
    (0.613, 2.020),
    (0.557, 2.100),
    (0.479, 2.180),
    (0.429, 2.222),
    (0.363, 2.262),
    (0.287, 2.298),
    (0.185, 2.330),
    (0.085, 2.345),
    (0.000, 2.348),
]

# Longitudinal hoop positions: Hoops 1-3 follow dims.py HOOP_YS; Hoop 4 moved forward to 2.390 m
# so it sits cleanly inside the thick pleated rear collar with 0 collar intersections.
_HOOP_YS_LOCAL = [HOOP_YS[0], HOOP_YS[1], HOOP_YS[2], 2.390]

# Front & rear longitudinal canopy bounds measured on right.png
_Y_FRONT_RIM = -0.546
_Y_REAR_EDGE = 2.492

# 7 rope tie-down stations along each side rail (unified with body.py _rope_peak_ys)
_TIE_YS = [-0.460, 0.040, 0.450, 0.990, 1.490, 2.020, 2.410]

# Max roofline sag depth per bay (H0-H1, H1-H2, H2-H3) measured on right.png
_BAY_SAGS = [0.068, 0.082, 0.074]


def _resample_polyline(pts, n_segs):
    """Resample 2D polyline [(x, z), ...] to n_segs+1 evenly spaced arc-length points."""
    dists = [0.0]
    for a, b in zip(pts, pts[1:]):
        dists.append(dists[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = dists[-1]
    out = []
    k = 0
    for i in range(n_segs + 1):
        target = total * i / n_segs
        while k < len(dists) - 2 and dists[k + 1] < target:
            k += 1
        span = max(1e-9, dists[k + 1] - dists[k])
        t = (target - dists[k]) / span
        x = pts[k][0] * (1.0 - t) + pts[k + 1][0] * t
        z = pts[k][1] * (1.0 - t) + pts[k + 1][1] * t
        out.append((x, z))
    return out


def _full_arch_table(n_half=16):
    """Symmetric full arch [(x, z), ...] from +X hem (u=0) over crown (u=0.5) to -X hem (u=1)."""
    half = _resample_polyline(_ARCH_CTRL, n_half)
    left = [(-x, z) for (x, z) in reversed(half[:-1])]
    return half + left


def _eval_arch(table, u):
    """Evaluate position (x, z) and outward 2D unit normal (nx, nz) on arch table for u in [0, 1]."""
    n = len(table) - 1
    u_clamped = max(0.0, min(1.0, u))
    f = u_clamped * n
    i0 = min(n - 1, int(f))
    t = f - i0
    x = table[i0][0] * (1.0 - t) + table[i0 + 1][0] * t
    z = table[i0][1] * (1.0 - t) + table[i0 + 1][1] * t
    im = max(0, i0 - 1)
    ip = min(n, i0 + 2)
    tx = table[ip][0] - table[im][0]
    tz = table[ip][1] - table[im][1]
    ln = math.hypot(tx, tz)
    if ln < 1e-9:
        return x, z, 0.0, 1.0
    tx, tz = tx / ln, tz / ln
    return x, z, tz, -tx


def _sag_and_ridge(y):
    """Return (sag_m, hoop_ridge_m, end_drop_m) at longitudinal coordinate y.
    Uses C1 smooth sin(pi*t)^1.45 so the roofline rounds softly over every hoop crest
    (zero pointy shark-fin kinks)."""
    h = HOOP_YS
    sag = 0.0
    for k in range(3):
        if h[k] <= y <= h[k + 1]:
            t = (y - h[k]) / (h[k + 1] - h[k])
            sag = _BAY_SAGS[k] * (math.sin(math.pi * t) ** 1.45)
            break
    # Broad, gentle rounded crest swell over each hoop bow
    ridge = 0.0
    for yh in h:
        d = abs(y - yh)
        if d < 0.140:
            ridge = max(ridge, 0.005 * (math.cos(0.5 * math.pi * d / 0.140) ** 2))
    end_drop = 0.0
    if y < h[0]:
        t = min(1.0, (h[0] - y) / (h[0] - _Y_FRONT_RIM))
        end_drop = 0.020 * (t ** 2.0)
    elif y > h[3]:
        t = min(1.0, (y - h[3]) / (_Y_REAR_EDGE - h[3]))
        end_drop = 0.032 * (t ** 2.0)
    return sag, ridge, end_drop


def _hem_z_at(y):
    """Deep 37 mm scalloped lower hem wave: pulled down to Z=1.215 m at the 7 tie-down points,
    arching cleanly up to Z=1.252 m between ties (<= RAIL_TOP_Z 1.254 -> 0 sky slit), and
    lifting cleanly above corner L-brackets (Z<=1.244) and stanchion cap plates (Z<=1.241)."""
    dmin = min(abs(y - yt) for yt in _TIE_YS)
    t = min(1.0, dmin / 0.165)
    z = 1.215 + 0.037 * (math.sin(0.5 * math.pi * t) ** 1.15)

    # Clear front/rear corner iron L-brackets (Z <= 1.244 at Y <= -0.500 and Y >= 2.442),
    # top rail front corner (Z <= 1.254 at Y <= -0.500), and front/rear rope tail anchors.
    if y < -0.480:
        w = min(1.0, (-0.480 - y) / 0.018)
        z = max(z, 1.215 + 0.042 * w)
    elif y > 2.426:
        w = min(1.0, (y - 2.426) / 0.018)
        z = max(z, 1.215 + 0.042 * w)

    # Clear all 4 interior stanchion iron cap plates (Z <= 1.241 at STANCHION_YS[1:-1] +- 0.044)
    for ys in STANCHION_YS[1:-1]:
        ds = abs(y - ys)
        if ds < 0.048:
            z = max(z, 1.246)
        elif ds < 0.062:
            w = 1.0 - (ds - 0.048) / 0.014
            z = max(z, 1.246 * w + z * (1.0 - w))
    return z


def _hoop_proximity_damp(y):
    """Smooth factor in [0, 1]: 0 directly on any hoop bow, ramping smoothly to 1 away from hoops."""
    dmin = min(abs(y - yh) for yh in _HOOP_YS_LOCAL)
    if dmin <= 0.050:
        return 0.0
    if dmin >= 0.145:
        return 1.0
    t = (dmin - 0.050) / 0.095
    return t * t * (3.0 - 2.0 * t)


def _barrel_surface(table, u, y):
    """Evaluate 3D outer canvas surface position (x, y, z) on the main barrel with bold
    sculpted tension folds fanning upward from the 7 lower hem tie points."""
    x0, z0, nx, nz = _eval_arch(table, u)
    sag, ridge, end_drop = _sag_and_ridge(y)

    z_base = 1.242
    h_frac = max(0.0, min(1.0, (z0 - z_base) / (HOOP_Z_TOP - z_base)))
    z = z0 - (sag + end_drop) * (h_frac ** 1.50)

    # Scalloped hem shift applied smoothly to lower ~28 cm of side skirt
    hem_shift = _hem_z_at(y) - z_base
    hem_w = max(0.0, 1.0 - (z0 - z_base) / 0.28)
    z += hem_shift * (hem_w ** 1.45)

    # Gentle radial inward billow between hoops along upper shoulders/flanks
    flank_w = math.sin(math.pi * max(0.0, min(1.0, (z0 - 1.27) / (HOOP_Z_TOP - 1.27))))
    inward = 0.25 * sag * (flank_w ** 1.15)

    # Bold sculpted cloth drapery folds with asymmetric pinched crease troughs & broad draped swells
    # (never smooth plastic sine-wave pillows!):
    # 1. Diagonal tension pleats fanning upward from all 7 tie-down pull points into the bays.
    # 2. Sweeping U-shaped catenary swag folds drooping across each bay flank.
    # 3. Gentle diagonal slack wrinkles across the upper crown (Z > 1.98 m) so top game-camera view
    #    shows natural heavy canvas drape rather than a smooth rubber cylinder.
    fold = 0.0
    if HOOP_YS[0] - 0.03 <= y <= HOOP_YS[3] + 0.03:
        hoop_d = _hoop_proximity_damp(y)
        z_norm = max(0.0, min(1.0, (z0 - 1.29) / 0.98))
        side_env = (math.sin(math.pi * z_norm) ** 0.72)
        side_sign = 1.0 if x0 >= 0.0 else -1.0

        fan_acc = 0.0
        for idx_t, yt in enumerate(_TIE_YS):
            dy = y - yt
            dz = max(0.0, z0 - 1.25)
            r_tie = math.hypot(dy, dz * 0.82)
            if r_tie < 0.72:
                w_tie = (math.cos(0.5 * math.pi * r_tie / 0.72) ** 1.45)
                ang = math.atan2(dy, dz + 0.07)
                c_p = math.cos(ang * 5.6 + side_sign * 0.35 + idx_t * 0.45)
                # Asymmetric pinched crease profile: sharp narrow inward troughs, broad soft ridges!
                pleat = c_p - 0.34 * (1.0 - c_p * c_p)
                fan_acc += 0.0195 * pleat * w_tie

        bay_fold = 0.0
        for k in range(3):
            if HOOP_YS[k] <= y <= HOOP_YS[k + 1]:
                yc = 0.5 * (HOOP_YS[k] + HOOP_YS[k + 1])
                span = HOOP_YS[k + 1] - HOOP_YS[k]
                dy_n = (y - yc) / (0.5 * span)
                dz_n = max(0.0, (z0 - 1.28) / 0.90)
                swag_phase = (dy_n * dy_n * 2.1 - dz_n * 2.3 + k * 0.55 + side_sign * 0.25) * math.pi
                s_b = math.sin(swag_phase)
                bay_fold = 0.0155 * (s_b - 0.24 * (1.0 - s_b * s_b)) * (1.0 - 0.35 * dz_n)
                break

        fold = (fan_acc + bay_fold) * side_env * hoop_d
        if z0 < 1.40:
            fold *= max(0.0, (z0 - 1.30) / 0.10)

    ridge_w = min(1.0, max(0.0, (z0 - 1.28) / 0.08))
    dr = ridge * ridge_w - inward + fold

    if dr < -0.023:
        dr = -0.023
    elif dr > 0.016:
        dr = 0.016

    x = x0 + nx * dr
    z = z + nz * dr * 0.36

    # Keep the ENTIRE lower skirt (rows i=0 at z0=1.242 and i=1 at z0=1.338) strictly outside
    # RAIL_OUT_X (0.750) even after inward wall thickness (5.0..5.4 mm -> |X_in| >= 0.7510)
    # while staying inside rope peaks (0.7580) -> 0 BW_body_frame intersections!
    if z0 < 1.385:
        t_sk = max(0.0, min(1.0, (z0 - 1.345) / 0.040))
        dmin = min(abs(y - yt) for yt in _TIE_YS)
        tie_w = max(0.0, 1.0 - dmin / 0.14)
        # 0.7600 at tie points, 0.7594 mid-scallop -> inner wall at >= 0.7542 > 0.7500 -> 0 frame hits & 0 coplanar!
        x_skirt = 0.7594 + 0.0006 * tie_w
        ax = x_skirt * (1.0 - t_sk) + abs(x) * t_sk
        if z0 <= 1.348:
            ax = max(0.7594, min(0.7602, ax))
        x = math.copysign(ax, x if abs(x) > 1e-6 else 1.0)

    return Vector((x, y, z))


# ---------------------------------------------------------------------------
# 1. BENT-WOOD ARCHED HOOPS & 5 UPPER INTERIOR LONGITUDINAL WOODEN BATTENS
# ---------------------------------------------------------------------------

def _hoop_centerline(table, n_segs=16):
    """Centerline [(x, z, nx, nz), ...] of one bent-wood hoop.
    - Lower legs (Z=1.140..1.255) sit at |X|=0.672 (+-0.015 -> 0.657..0.687 m), cleanly inside
      RAIL_IN_X (0.690 m) and inner side wall planks (>=0.694 m) for 0 body intersections!
    - Upper arch outer face sits >=27 mm inside outer arch profile (16+ mm clear of inner cloth)."""
    pts_upper = []
    for i in range(1, n_segs):
        u = i / n_segs
        x, z, nx, nz = _eval_arch(table, u)
        if z >= 1.35:
            # Outer face sits 27 mm inside outer canvas profile; radial depth 30 mm -> center at -42 mm
            pts_upper.append((x - nx * 0.042, z - nz * 0.042, nx, nz))

    leg_r = [
        (0.672, 1.140, 1.0, 0.0),
        (0.672, 1.255, 1.0, 0.0),
        (0.686, 1.315, 0.99, -0.10),
    ]
    leg_l = [
        (-0.686, 1.315, -0.99, -0.10),
        (-0.672, 1.255, -1.0, 0.0),
        (-0.672, 1.140, -1.0, 0.0),
    ]
    return leg_r + pts_upper + leg_l


def _build_hoops(col, table):
    """Build 4 bent-wood arched hoops with chamfered rectangular bow section (38x30 mm)."""
    bm = bmesh.new()
    cl = _hoop_centerline(table, n_segs=16)
    half_y = 0.019   # 38 mm along Y
    half_r = 0.015   # 30 mm radially (feet span |X|=0.657..0.687 < RAIL_IN_X 0.690)

    for yh in _HOOP_YS_LOCAL:
        sections = []
        for (x, z, nx, nz) in cl:
            p_in_f = (x - nx * half_r, yh - half_y, z - nz * half_r)
            p_out_f = (x + nx * half_r, yh - half_y, z + nz * half_r)
            p_out_b = (x + nx * half_r, yh + half_y, z + nz * half_r)
            p_in_b = (x - nx * half_r, yh + half_y, z - nz * half_r)
            sections.append([p_in_f, p_out_f, p_out_b, p_in_b])
        loft(sections, closed=True, cap_start=True, cap_end=True, bm=bm, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BW_canopy_hoops", bm, col, [M("timber")])
    add_bevel(obj, width=0.004, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def _build_battens(col, table):
    """Build 5 symmetric upper interior longitudinal wooden stringer battens (24x18 mm) bridging
    all 4 hoops across the ceiling (u = 0.36, 0.43, 0.50, 0.57, 0.64 — all Z >= 2.18 m, cleanly
    ABOVE the +X raid tear so ZERO horizontal cross-bars appear inside the tear in any view!).
    Every batten follows a smooth bow staying strictly >= 14 mm inside the sagging inner ceiling."""
    bm = bmesh.new()
    half_t = 0.012   # 24 mm tangentially
    half_r = 0.009   # 18 mm radially
    y_start = _HOOP_YS_LOCAL[0] - 0.014
    y_end = _HOOP_YS_LOCAL[3] + 0.014

    y_pts = [y_start]
    for k in range(3):
        ya, yb = _HOOP_YS_LOCAL[k], _HOOP_YS_LOCAL[k + 1]
        y_pts.append(ya + 0.25 * (yb - ya))
        y_pts.append(ya + 0.50 * (yb - ya))
        y_pts.append(ya + 0.75 * (yb - ya))
        y_pts.append(yb if k < 2 else y_end)

    for ub in (0.36, 0.43, 0.50, 0.57, 0.64):
        x0, z0, nx, nz = _eval_arch(table, ub)
        tx, tz = -nz, nx
        nv = Vector((nx, 0.0, nz))
        tv = Vector((tx, 0.0, tz))
        # Hoop inner face sits at d = 0.057 m; batten center at hoops = 0.063 (embeds 3 mm cleanly)
        sections = []
        for yy in y_pts:
            p_surf = _barrel_surface(table, ub, yy)
            d_surf = (x0 - p_surf.x) * nx + (z0 - p_surf.z) * nz
            d_c = max(0.063, d_surf + 0.028 + half_r)
            c = Vector((x0 - nx * d_c, yy, z0 - nz * d_c))
            sections.append([
                tuple(c - nv * half_r - tv * half_t),
                tuple(c + nv * half_r - tv * half_t),
                tuple(c + nv * half_r + tv * half_t),
                tuple(c - nv * half_r + tv * half_t),
            ])
        loft(sections, closed=True, cap_start=True, cap_end=True, bm=bm, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BW_canopy_battens", bm, col, [M("timber")])
    add_bevel(obj, width=0.0025, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


# ---------------------------------------------------------------------------
# 2. DOUBLE-WALLED DRAPED CANVAS CANOPY WITH CURTAINS, REAR FLAP & RAID TEAR
# ---------------------------------------------------------------------------

def _coons_patch(top_edge, bot_edge, left_edge, right_edge):
    """Generate (M+1)x(K+1) grid of 3D Vectors via transfinite Coons interpolation."""
    m = len(bot_edge) - 1
    k = len(left_edge) - 1
    c00 = bot_edge[0]
    c10 = bot_edge[m]
    c01 = top_edge[0]
    c11 = top_edge[m]
    grid = []
    for i in range(m + 1):
        s = i / m
        col_pts = []
        for j in range(k + 1):
            t = j / k
            if i == 0:
                p = left_edge[j].copy()
            elif i == m:
                p = right_edge[j].copy()
            elif j == 0:
                p = bot_edge[i].copy()
            elif j == k:
                p = top_edge[i].copy()
            else:
                p_u = left_edge[j] * (1.0 - s) + right_edge[j] * s
                p_v = bot_edge[i] * (1.0 - t) + top_edge[i] * t
                p_b = (
                    c00 * (1.0 - s) * (1.0 - t)
                    + c10 * s * (1.0 - t)
                    + c01 * (1.0 - s) * t
                    + c11 * s * t
                )
                p = p_u + p_v - p_b
            col_pts.append(p)
        grid.append(col_pts)
    return grid


def _point_in_poly_2d(px, py, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _dist_pt_seg_2d(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    d2 = vx * vx + vy * vy
    t = 0.0 if d2 < 1e-12 else max(0.0, min(1.0, (wx * vx + wy * vy) / d2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _cell_near_poly(y0, y1, u0, u1, poly, margin_y=0.022, margin_u_top=0.010, margin_u_bot=0.010):
    """True if 2D cell [y0,y1]x[u0,u1] intersects or lies within tight margin of polygon."""
    corners = [(y0, u0), (y1, u0), (y1, u1), (y0, u1), (0.5 * (y0 + y1), 0.5 * (u0 + u1))]
    for cx, cy in corners:
        if _point_in_poly_2d(cx, cy, poly):
            return True
    for px, py in poly:
        if y0 - margin_y <= px <= y1 + margin_y and u0 - margin_u_top <= py <= u1 + margin_u_bot:
            return True
    m_avg = 0.5 * (margin_y + margin_u_top)
    n = len(poly)
    for cx, cy in corners:
        for i in range(n):
            ax, ay = poly[i]
            bx, by = poly[(i + 1) % n]
            if _dist_pt_seg_2d(cx, cy, ax, ay, bx, by) < m_avg:
                return True
    return False


def _thicken_sheet_to_solid(bm_sheet, thick_default=0.011, thin_verts=None):
    """Turn a single-surface orientable 2-manifold sheet into a 100% watertight double-walled solid.
    Outer shell sits at sheet vertices; inner shell offsets inward along smooth vertex normals
    by `thick_default` (or custom thickness from `thin_verts` dict). Rim quads stitch every
    boundary edge cleanly so both outer and inner walls have outward-facing normals."""
    thin_verts = thin_verts or {}
    bm_sheet.verts.ensure_lookup_table()
    bm_sheet.faces.ensure_lookup_table()
    bm_sheet.edges.ensure_lookup_table()
    bm_sheet.normal_update()

    v_nrm = {}
    for v in bm_sheet.verts:
        acc = Vector((0.0, 0.0, 0.0))
        for f in v.link_faces:
            acc += f.normal * max(1e-6, f.calc_area())
        if acc.length < 1e-9:
            acc = Vector((0.0, 0.0, 1.0))
        else:
            acc.normalize()
        v_nrm[v.index] = acc

    bm_out = bmesh.new()
    out_v = {}
    in_v = {}
    for v in bm_sheet.verts:
        t = thin_verts.get(v.index, thick_default)
        n = v_nrm[v.index]
        out_v[v.index] = bm_out.verts.new(v.co)
        in_v[v.index] = bm_out.verts.new(v.co - n * t)

    for f in bm_sheet.faces:
        idxs = [v.index for v in f.verts]
        fo = bm_out.faces.new([out_v[i] for i in idxs])
        fo.material_index = 0
        fi = bm_out.faces.new([in_v[i] for i in reversed(idxs)])
        fi.material_index = 0

    for e in bm_sheet.edges:
        if len(e.link_faces) == 1:
            f = e.link_faces[0]
            a_idx, b_idx = None, None
            for lp in f.loops:
                if lp.edge == e:
                    a_idx = lp.vert.index
                    b_idx = lp.link_loop_next.vert.index
                    break
            if a_idx is not None:
                fr = bm_out.faces.new((out_v[b_idx], out_v[a_idx], in_v[a_idx], in_v[b_idx]))
                fr.material_index = 0

    bmesh.ops.recalc_face_normals(bm_out, faces=bm_out.faces)
    return bm_out


def _build_cloth(col, table):
    """Build the complete draped double-walled canvas canopy shell."""
    bm_s = bmesh.new()
    thin_verts = {}

    # 32-segment arch (16 per side -> ~9.5 cm spacing): silky drapery folds inside <= 9,500 tris
    n_half = 16
    nu = n_half * 2

    # Explicit Y-stations aligned with all 7 tie points, stanchion cap edges, 4 hoops & raid tear
    y_stations = [
        _Y_FRONT_RIM,   # 0: -0.546
        -0.498,         # 1: front corner L-bracket edge
        HOOP_YS[0],     # 2: -0.460 (Hoop 1 / Tie 1)
        -0.365,         # 3
        -0.235,         # 4
        -0.068,         # 5: Stanchion 1 front edge
        0.022,          # 6: Stanchion 1 rear edge (clears cap plate Z<=1.241 cleanly!)
        0.040,          # 7: Tie 2
        0.165,          # 8
        0.310,          # 9
        HOOP_YS[1],     # 10: 0.450 (Hoop 2 / Tie 3)
        0.562,          # 11: Stanchion 2 front edge
        0.658,          # 12: Stanchion 2 rear edge
        0.790,          # 13
        0.900,          # 14
        0.990,          # 15: Tie 4
        1.095,          # 16
        1.200,          # 17
        1.305,          # 18: Stanchion 3
        1.400,          # 19
        HOOP_YS[2],     # 20: 1.490 (Hoop 3 / Tie 5)
        1.585,          # 21
        1.685,          # 22
        1.795,          # 23
        1.915,          # 24: Stanchion 4 front edge
        2.002,          # 25: Stanchion 4 rear edge (clears cap plate cleanly!)
        2.020,          # 26: Tie 6
        2.155,          # 27
        2.285,          # 28
        2.390,          # 29: Hoop 4
        2.410,          # 30: Tie 7
        2.442,          # 31: rear corner L-bracket edge
        _Y_REAR_EDGE,   # 32: 2.492
    ]
    nv = len(y_stations) - 1

    def u_for_yz(y_val, z_target):
        best_u, best_err = 0.25, 1e9
        for k in range(241):
            u_try = 0.5 * k / 240.0
            p_try = _barrel_surface(table, u_try, y_val)
            err = abs(p_try.z - z_target)
            if err < best_err:
                best_err, best_u = err, u_try
        return best_u

    # 1. Organic 21-point jagged raid tear on +X flank framed around Hoop 3 (Y = 1.490 m)!
    # Spans Y = 0.965..1.668 m, Z = 1.718..2.158 m so Hoop 3 arcs proudly across the right-middle
    # third of the opening, with ZERO horizontal cross-bars in either foreground or background!
    tear_yz = [
        (0.965, 1.915),   # 0: ragged left slit tip
        (1.035, 1.958),   # 1: stepped upper-left rip
        (1.078, 1.946),   # 2: cloth snag
        (1.148, 2.008),   # 3
        (1.192, 1.998),   # 4: upper snag
        (1.262, 2.068),   # 5
        (1.318, 2.118),   # 6
        (1.385, 2.158),   # 7: sharp asymmetric top apex
        (1.438, 2.100),   # 8: descending upper-right rip
        (1.488, 2.072),   # 9: crosses over Hoop 3 (Y=1.49)
        (1.548, 2.012),   # 10
        (1.592, 1.982),   # 11: right shoulder snag
        (1.652, 1.918),   # 12
        (1.668, 1.832),   # 13: rightmost edge (18 cm past Hoop 3!)
        (1.638, 1.752),   # 14: lower-right corner
        (1.555, 1.732),   # 15: lower rim right (curled skirt attaches 20..15)
        (1.455, 1.722),   # 16: lower rim right-center
        (1.345, 1.718),   # 17: lower rim center
        (1.235, 1.738),   # 18: lower rim left-center
        (1.135, 1.785),   # 19: lower rim left
        (1.045, 1.848),   # 20: lower-left transition
    ]

    hole_u_list = [u_for_yz(yt, zt) for (yt, zt) in tear_yz]
    tear_yu = [(tear_yz[k][0], hole_u_list[k]) for k in range(len(tear_yz))]

    # Remove ONLY barrel quads intersecting tear_yu with tight margins so regular barrel quads
    # directly below Z <= 1.66 m remain 100% intact (0 shading dent, 0 Hoop 3 chord hit!).
    removed = set()
    for i in range(4, 15):
        ua, ub = i / nu, (i + 1) / nu
        for j in range(13, 24):
            ya, yb = y_stations[j], y_stations[j + 1]
            if _cell_near_poly(ya, yb, ua, ub, tear_yu, margin_y=0.018, margin_u_top=0.008, margin_u_bot=0.008):
                removed.add((i, j))

    by_i = {}
    for (i, j) in removed:
        by_i.setdefault(i, []).append(j)
    for i, js in by_i.items():
        for j in range(min(js), max(js) + 1):
            removed.add((i, j))

    used_verts = set()
    for i in range(nu):
        for j in range(nv):
            if (i, j) not in removed:
                used_verts.update([(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)])

    grid = [[None] * (nv + 1) for _ in range(nu + 1)]
    for (i, j) in sorted(used_verts):
        v = bm_s.verts.new(_barrel_surface(table, i / nu, y_stations[j]))
        grid[i][j] = v
        if i in (0, nu):
            thin_verts[v] = 0.0052  # |X_out|=0.7565..0.7570 -> |X_in|>=0.7512 > RAIL_OUT_X (0.750)
        elif i in (1, nu - 1):
            thin_verts[v] = 0.0056  # keeps lower skirt row i=1 strictly clear of top rail too!

    for i in range(nu):
        for j in range(nv):
            if (i, j) in removed:
                continue
            bm_s.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))

    # Extract exact CCW boundary loop of removed cell cluster in (y, u) space
    dir_edges = set()
    for (i, j) in removed:
        for a, b in (
            ((i, j), (i, j + 1)),
            ((i, j + 1), (i + 1, j + 1)),
            ((i + 1, j + 1), (i + 1, j)),
            ((i + 1, j), (i, j)),
        ):
            if (b, a) in dir_edges:
                dir_edges.remove((b, a))
            else:
                dir_edges.add((a, b))

    nxt = {a: b for (a, b) in dir_edges}
    start = min(nxt.keys())
    cut_loop = []
    cur = start
    while True:
        cut_loop.append(cur)
        cur = nxt[cur]
        if cur == start:
            break

    win_verts = [grid[i][j] for (i, j) in cut_loop]
    win_2d = [Vector((y_stations[j], i / nu)) for (i, j) in cut_loop]

    # Place hole vertices directly on the exact smooth barrel surface (ZERO sudden step lift ->
    # silky smooth shading directly below the tear and 0 Hoop 3 inner-wall collisions!)
    hole_verts = []
    hole_2d = []
    for k, (yt, zt) in enumerate(tear_yz):
        ut = hole_u_list[k]
        p = _barrel_surface(table, ut, yt)
        v = bm_s.verts.new(p)
        hole_verts.append(v)
        hole_2d.append(Vector((yt, ut)))
        thin_verts[v] = 0.007

    # Triangulate the annulus between cut_loop (CCW outer) and tear_yz (CW -> reversed to CCW inner)
    # via shortest-diagonal two-pointer zipper merge in isotropic 2D metres (y, u * 3.08).
    # Every triangle strictly bridges 1 edge of win_verts to 1 vertex of hole_verts (or vice versa):
    # ZERO win-to-win chords, ZERO folded 100+ deg creases, ZERO shading dent below the tear!
    u_scale = 3.08
    win_iso = [Vector((p.x, p.y * u_scale)) for p in win_2d]
    # Reverse hole_verts / hole_2d copy to CCW for synchronized two-pointer zipper
    hole_ccw_v = list(reversed(hole_verts))
    hole_ccw_iso = [Vector((p.x, p.y * u_scale)) for p in reversed(hole_2d)]

    n_w = len(win_iso)
    n_h = len(hole_ccw_iso)
    # Start at closest (win[0], hole_ccw[h0]) pair
    h0 = min(range(n_h), key=lambda k: (win_iso[0] - hole_ccw_iso[k]).length)

    def _area2(a, b, c):
        return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)

    # Global minimum-cost DP over (dw, dh) in [0..n_w] x [0..n_h] (~700 states, <1 ms):
    # strictly forbids any zero/negative-area triangle around all 360 deg so ZERO folds occur!
    INF = 1e18
    dp = [[INF] * (n_h + 1) for _ in range(n_w + 1)]
    prv = [[None] * (n_h + 1) for _ in range(n_w + 1)]
    dp[0][0] = 0.0

    for dw in range(n_w + 1):
        iw = dw % n_w
        iw_n = (dw + 1) % n_w
        pw = win_iso[iw]
        pw_n = win_iso[iw_n]
        for dh in range(n_h + 1):
            cur_c = dp[dw][dh]
            if cur_c >= INF * 0.5:
                continue
            ih = (h0 + dh) % n_h
            ih_n = (h0 + dh + 1) % n_h
            ph = hole_ccw_iso[ih]
            ph_n = hole_ccw_iso[ih_n]
            if dw < n_w:
                a_w = _area2(pw, pw_n, ph)
                if a_w > 1e-7:
                    # Prefer short, well-conditioned triangles (perimeter + diagonal)
                    c_w = cur_c + (pw_n - ph).length + 0.25 * (pw - ph).length
                    if c_w < dp[dw + 1][dh]:
                        dp[dw + 1][dh] = c_w
                        prv[dw + 1][dh] = 'W'
            if dh < n_h:
                a_h = _area2(pw, ph_n, ph)
                if a_h > 1e-7:
                    c_h = cur_c + (pw - ph_n).length + 0.25 * (pw - ph).length
                    if c_h < dp[dw][dh + 1]:
                        dp[dw][dh + 1] = c_h
                        prv[dw][dh + 1] = 'H'

    # Backtrack globally optimal all-positive-area triangulation
    zipper_tris = []
    dw, dh = n_w, n_h
    while dw > 0 or dh > 0:
        step = prv[dw][dh]
        if step == 'W':
            dw -= 1
            iw, iw_n = dw % n_w, (dw + 1) % n_w
            ih = (h0 + dh) % n_h
            zipper_tris.append((win_verts[iw], win_verts[iw_n], hole_ccw_v[ih]))
        else:
            dh -= 1
            iw = dw % n_w
            ih, ih_n = (h0 + dh) % n_h, (h0 + dh + 1) % n_h
            zipper_tris.append((win_verts[iw], hole_ccw_v[ih_n], hole_ccw_v[ih]))

    for (va, vb, vc) in zipper_tris:
        if va == vb or vb == vc or vc == va:
            continue
        n = (vb.co - va.co).cross(vc.co - va.co)
        mid = (va.co + vb.co + vc.co) / 3.0
        ref_out = Vector((mid.x, 0.0, max(0.0, mid.z - 1.55)))
        if n.dot(ref_out) < 0.0:
            vb, vc = vc, vb
        bm_s.faces.new((va, vb, vc))

    # 2. Continuous multi-pointed gravity-draped curled torn cloth skirt along lower tear rim!
    # Uses a 3-row smooth rounded fold:
    #   - Row 1 (lip_v): steps +9 mm outward (90 deg bend) so vertex normal at rim_lr stays
    #     smoothly outward-upward -> ZERO inner-wall pinch or horizontal line below the tear!
    #   - Row 2 (roll_v): arches gently outward +14..17 mm into the rounded cloth roll.
    #   - Row 3 (tip_v): hangs downward under gravity (+11..14 mm outward) in 3 ragged tongues.
    rim_lr = [hole_verts[20], hole_verts[19], hole_verts[18], hole_verts[17], hole_verts[16], hole_verts[15]]
    e0 = bm_s.edges.get((rim_lr[0], rim_lr[1]))
    f0 = e0.link_faces[0]
    forward = False
    for lp in f0.loops:
        if lp.edge == e0:
            forward = (lp.vert == rim_lr[0])
            break

    # Row 1: short outward lip step (+9..10 mm outward at same Z) -> clean 90 deg rounded hinge!
    lip_v = []
    for k, rv in enumerate(rim_lr):
        idx_h = 20 - k
        ut = hole_u_list[idx_h]
        _, _, nx, nz = _eval_arch(table, ut)
        v = bm_s.verts.new(rv.co + Vector((nx, 0.0, nz)) * 0.0095 + Vector((0.0, 0.0, -0.002)))
        thin_verts[v] = 0.006
        lip_v.append(v)

    roll_targets = [
        (1.062, 1.816, 0.013),
        (1.148, 1.752, 0.015),
        (1.242, 1.704, 0.017),
        (1.342, 1.686, 0.017),
        (1.448, 1.696, 0.015),
        (1.538, 1.710, 0.012),
    ]
    tip_targets = [
        (1.092, 1.744, 0.014),  # left hanging tooth
        (1.178, 1.726, 0.015),  # ragged notch
        (1.246, 1.654, 0.016),  # left-center tooth
        (1.335, 1.572, 0.015),  # iconic long central hanging torn tongue!
        (1.442, 1.678, 0.013),  # right-center notch
        (1.512, 1.652, 0.012),  # right hanging tooth (stays tucked inside arch silhouette!)
    ]

    roll_v, tip_v = [], []
    for (yt, zt, curl) in roll_targets:
        ut = u_for_yz(yt, zt)
        p = _barrel_surface(table, ut, yt)
        _, _, nx, nz = _eval_arch(table, ut)
        v = bm_s.verts.new(p + Vector((nx, 0.0, nz)) * curl)
        thin_verts[v] = 0.0058
        roll_v.append(v)

    for (yt, zt, curl) in tip_targets:
        ut = u_for_yz(yt, zt)
        p = _barrel_surface(table, ut, yt)
        _, _, nx, nz = _eval_arch(table, ut)
        v = bm_s.verts.new(p + Vector((nx, 0.0, nz)) * curl)
        thin_verts[v] = 0.0052
        tip_v.append(v)

    for k in range(len(rim_lr) - 1):
        a, b = rim_lr[k], rim_lr[k + 1]
        al, bl = lip_v[k], lip_v[k + 1]
        ar, br = roll_v[k], roll_v[k + 1]
        at, bt = tip_v[k], tip_v[k + 1]
        if forward:
            bm_s.faces.new((b, a, al, bl))
            bm_s.faces.new((bl, al, ar, br))
            bm_s.faces.new((br, ar, at, bt))
        else:
            bm_s.faces.new((a, b, bl, al))
            bm_s.faces.new((al, bl, br, ar))
            bm_s.faces.new((ar, br, bt, at))

    # 3. Front Parted A-Frame Curtains (two rich 8x8 Coons patches welded to front arch ring j=0)
    # m_c + k_c == n_half == 16! Bold 30 mm peak-to-valley vertical cloth flutes centered cleanly
    # near the front arch plane, wavy frayed doorway edges, crisp 8 cm lower-left (-X) V-notch,
    # and inner surface strictly clear of front iron straps (Y_in <= -0.579 < -0.572) & corner L-brackets!
    m_c, k_c = 8, 8
    y_front_door = _Y_FRONT_RIM - 0.008  # -0.554 upper doorway plane

    v_crown_f = grid[n_half][0]
    v_apex_f = bm_s.verts.new(Vector((0.0, y_front_door + 0.003, 2.248)))

    for side in (1, -1):
        if side == 1:
            rim_chain = [grid[i][0] for i in range(0, n_half + 1)]
        else:
            rim_chain = [grid[nu - i][0] for i in range(0, n_half + 1)]

        outer_side = [v.co.copy() for v in rim_chain[0:k_c + 1]]
        top_arc = [v.co.copy() for v in rim_chain[k_c:n_half + 1]]

        x_hem_out = rim_chain[0].co.x
        z_hem_out = rim_chain[0].co.z
        x_door_bot = side * 0.192
        y_front_drape = -0.586  # inner wall <= -0.5795 (cleanly forward of straps -0.572 & rivets -0.576!)

        bot_hem = []
        for ii in range(m_c + 1):
            s = ii / m_c
            xh = x_hem_out * (1.0 - s) + x_door_bot * s
            if ii == 0:
                bot_hem.append(rim_chain[0].co.copy())
                continue
            elif ii == 1:
                # Step cleanly ABOVE front top rail (RAIL_TOP_Z = 1.254) & corner L-bracket (Z<=1.244)
                xh = side * 0.642
                zh = max(1.258, z_hem_out + 0.002)
                yh = -0.578
            else:
                # Drape boldly down over front bulkhead lip to Z=1.192..1.208 with wavy cloth scallops
                zh = 1.210 * (1.0 - s) + 1.192 * s + 0.011 * math.sin(math.pi * s * 2.2)
                yh = y_front_drape - 0.004 * math.sin(math.pi * s * 2.5)
            # Crisp 8.2 cm deep ragged V-notch on lower-left (-X) curtain hem matching ref/front.png!
            if side == -1 and ii == 3:
                xh = -0.495
                zh = 1.196
                yh = y_front_drape - 0.002
            elif side == -1 and ii == 4:
                xh = -0.435
                zh = 1.278  # 8.2 cm crisp V-notch apex!
                yh = y_front_drape + 0.004
            elif side == -1 and ii == 5:
                xh = -0.378
                zh = 1.195
                yh = y_front_drape - 0.002
            bot_hem.append(Vector((xh, yh, zh)))

        # 9-station organic frayed parted doorway edge matching ref/front.png
        door_profile = [
            (0.192, 1.192, y_front_drape - y_front_door),
            (0.175, 1.335, -0.014),
            (0.155, 1.482, -0.002),
            (0.128, 1.630, 0.006),
            (0.098, 1.782, 0.009),
            (0.066, 1.938, 0.009),
            (0.034, 2.092, 0.006),
            (0.000, 2.248, 0.003),
            (0.000, v_crown_f.co.z, 0.000),
        ]
        inner_door = []
        for jj, (dx, dz, y_in) in enumerate(door_profile):
            if jj == k_c:
                inner_door.append(v_crown_f.co.copy())
            elif jj == k_c - 1:
                inner_door.append(v_apex_f.co.copy())
            else:
                jitter = (0.009 if (jj % 2 == 1) else -0.006) * side
                inner_door.append(Vector((side * dx + jitter, y_front_door + y_in, dz)))

        patch_pts = _coons_patch(top_arc, bot_hem, outer_side, inner_door)

        # Bold 30 mm peak-to-valley sculpted vertical cloth flutes centered neatly around the curtain
        # plane so right-view silhouette stays crisp while front/3Q show deep hand-draped cloth folds!
        for ii in range(1, m_c):
            for jj in range(0, k_c):
                s = ii / m_c
                t = jj / k_c
                env = (math.sin(math.pi * s) ** 0.85) * ((1.0 - t) ** 0.72)
                # Balanced +-15 mm flutes (= 30 mm peak-to-valley relief!)
                flute = 0.0155 * math.sin(s * math.pi * 4.6 + t * 1.15 + side * 0.45)
                patch_pts[ii][jj].y += flute * env
                # Keep curtain strictly forward of front iron straps (-0.572) in lower overlap band
                if patch_pts[ii][jj].z < 1.255 and abs(patch_pts[ii][jj].x) < 0.635:
                    patch_pts[ii][jj].y = min(patch_pts[ii][jj].y, -0.585)
                # Keep outer lower corner strictly above top rail (RAIL_TOP_Z=1.254) & corner L-bracket
                if abs(patch_pts[ii][jj].x) >= 0.640 and patch_pts[ii][jj].z < 1.258:
                    patch_pts[ii][jj].z = 1.258

        c_verts = [[None] * (k_c + 1) for _ in range(m_c + 1)]
        for ii in range(m_c + 1):
            for jj in range(k_c + 1):
                if ii == 0:
                    c_verts[ii][jj] = rim_chain[jj]
                elif jj == k_c:
                    c_verts[ii][jj] = rim_chain[k_c + ii]
                elif ii == m_c and jj == k_c - 1:
                    c_verts[ii][jj] = v_apex_f
                else:
                    v = bm_s.verts.new(patch_pts[ii][jj])
                    c_verts[ii][jj] = v
                    if jj == 0:
                        thin_verts[v] = 0.006
                    elif jj == 1 or ii == m_c:
                        thin_verts[v] = 0.007

        for ii in range(m_c):
            for jj in range(k_c):
                va, vb, vc, vd = c_verts[ii][jj], c_verts[ii + 1][jj], c_verts[ii + 1][jj + 1], c_verts[ii][jj + 1]
                n = (vb.co - va.co).cross(vd.co - va.co)
                if n.y > 0.0:
                    bm_s.faces.new((va, vd, vc, vb))
                else:
                    bm_s.faces.new((va, vb, vc, vd))

    # 4. Thick Pleated Rear Arch Collar (7.8-9.5 cm radial border framing the open arch warmly,
    # matching ref/back.png! Stays at Y >= 2.434 m, strictly behind Hoop 4 at Y <= 2.409 m -> 0 hits!)
    collar_steps = [
        (0.004,  0.022, 0.018, 0.003),
        (-0.008, 0.050, 0.042, 0.007),
        (-0.026, 0.076, 0.064, 0.010),
        (-0.044, 0.095, 0.078, 0.008),
    ]
    collar_rings = [[grid[i][nv] for i in range(nu + 1)]]
    for step_idx, (dy, r_crown, r_side, p_amp) in enumerate(collar_steps):
        ring_v = []
        for i in range(nu + 1):
            u = i / nu
            p_edge = grid[i][nv].co
            _, _, nx, nz = _eval_arch(table, u)
            h_w = max(0.0, min(1.0, (p_edge.z - 1.242) / (HOOP_Z_TOP - 1.242)))
            r_in = r_side * (1.0 - h_w) + r_crown * h_w
            if i in (0, nu):
                r_in *= 0.55
            elif i in (1, nu - 1):
                r_in *= 0.85
            p_new = p_edge + Vector((-nx * r_in, dy, -nz * r_in))
            pleat = p_amp * math.sin(u * math.pi * 16.0 + step_idx * 0.35)
            p_new.y += pleat
            if p_new.y < 2.434:
                p_new.y = 2.434
            # Keep lower rear collar corners strictly above rear top rail (RAIL_TOP_Z = 1.254)
            if i in (0, 1, nu - 1, nu) and p_new.z < 1.262:
                p_new.z = 1.262
            v = bm_s.verts.new(p_new)
            ring_v.append(v)
            if step_idx == len(collar_steps) - 1:
                thin_verts[v] = 0.0085
        collar_rings.append(ring_v)

    for r in range(len(collar_rings) - 1):
        ra, rb = collar_rings[r], collar_rings[r + 1]
        for i in range(nu):
            bm_s.faces.new((ra[i], rb[i], rb[i + 1], ra[i + 1]))

    # 5. Sculpted Draped & Gathered Tattered +X Rear Flap (image-LEFT in ref/back.png!)
    # Attaches seamlessly to collar_rings[-1][2..16] (15 stations), sweeping diagonally with deep
    # radial drapery pleats into a tightly pinched tie-gather cuff at (X=+0.635, Z=1.385 m).
    i_flap_lo = 2
    i_flap_hi = n_half  # 16
    flap_edge_xz = [
        (0.635, 1.385),  # i=2  (pinched tie-gather cuff at lower +X corner)
        (0.602, 1.430),  # i=3
        (0.550, 1.484),  # i=4
        (0.495, 1.542),  # i=5
        (0.440, 1.605),  # i=6
        (0.388, 1.668),  # i=7  (soft frayed dip)
        (0.362, 1.635),  # i=8  (organic hanging cloth tatter)
        (0.315, 1.738),  # i=9
        (0.272, 1.805),  # i=10 (second frayed notch)
        (0.244, 1.780),  # i=11 (small soft hanging tatter)
        (0.195, 1.898),  # i=12
        (0.148, 1.982),  # i=13
        (0.100, 2.065),  # i=14
        (0.052, 2.142),  # i=15
        (0.008, 2.212),  # i=16 (meets crown inner rim cleanly)
    ]
    n_flap_rings = 6
    flap_rows = [[collar_rings[-1][i] for i in range(i_flap_lo, i_flap_hi + 1)]]
    n_f = len(flap_edge_xz)
    gather_pt = Vector((0.638, 2.442, 1.388))

    for rr in range(1, n_flap_rings + 1):
        frac = rr / n_flap_rings
        row_v = []
        for idx in range(n_f):
            p_start = flap_rows[0][idx].co
            tx, tz = flap_edge_xz[idx]
            s_idx = idx / (n_f - 1)

            if idx == 0:
                p = p_start.lerp(Vector((0.625, 2.438, 1.385)), frac)
            elif idx == n_f - 1:
                p = p_start.lerp(Vector((0.008, p_start.y - 0.008, p_start.z - 0.016)), frac)
            else:
                p_lin = p_start.lerp(Vector((tx, p_start.y - 0.006 * frac, tz)), frac)
                gather_pull = 0.068 * math.sin(math.pi * frac) * math.sin(math.pi * s_idx) * (1.0 - 0.45 * s_idx)
                p = p_lin.lerp(gather_pt, gather_pull)
                fold_env = math.sin(math.pi * s_idx) * (0.35 + 0.65 * math.sin(0.5 * math.pi * frac))
                pleat_arg = s_idx * math.pi * 7.0 - frac * 1.4
                fold_y = 0.016 * math.sin(pleat_arg) * fold_env
                belly_y = 0.018 * math.sin(math.pi * frac) * math.sin(math.pi * s_idx)
                p.y = p_start.y + belly_y + fold_y

            if p.y < 2.426:
                p.y = 2.426

            v = bm_s.verts.new(p)
            row_v.append(v)
            if rr == n_flap_rings:
                thin_verts[v] = 0.0065
        flap_rows.append(row_v)

    for rr in range(n_flap_rings):
        ra, rb = flap_rows[rr], flap_rows[rr + 1]
        for idx in range(n_f - 1):
            bm_s.faces.new((ra[idx], rb[idx], rb[idx + 1], ra[idx + 1]))

    bm_s.verts.index_update()
    bm_s.verts.ensure_lookup_table()
    thin_by_idx = {v.index: t for v, t in thin_verts.items()}

    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    crown_v = grid[n_half][14]
    crown_n = sum((f.normal for f in crown_v.link_faces), Vector((0, 0, 0)))
    if crown_n.z < 0.0:
        bmesh.ops.reverse_faces(bm_s, faces=bm_s.faces)

    bm_solid = _thicken_sheet_to_solid(bm_s, thick_default=0.011, thin_verts=thin_by_idx)
    bm_s.free()

    obj = obj_from_bm("BW_canopy_cloth", bm_solid, col, [M("canvas")])
    finish_shading(obj, angle_deg=55)
    return obj


def build(sc, col=None):
    col = col or part_coll(sc, "canopy")
    table = _full_arch_table(n_half=16)
    _build_hoops(col, table)
    _build_battens(col, table)
    _build_cloth(col, table)
