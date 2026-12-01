# Continuous U-profile stitched dark leather rim wrapping the curved teardrop shield perimeter,
# with physical saddlestitch dashes (front & back) and 7 radial whip-stitch wraps at rear tip.
# Built by blender-part-builder; shared shield dimensions and profile come from dims.py.

import math
import bmesh
from mathutils import Vector

N_HALF = 34          # stations per side (total closed loop = 2 * N_HALF = 68)
CURV_WEIGHT = 0.28   # dense stationing on rounded top arch and broad blunt bottom tip

# Slimmer, tight-wrapped rawhide U-channel profile: (u_inward_m, y_offset_from_mid_m).
# Plank surfaces lie at y_offset = -PLANK_THICK/2 (-0.010 m front) and +PLANK_THICK/2 (+0.010 m back).
# Proud leather outer faces sit 2.4 mm proud of planks (total rim thickness 24.8 mm).
# Hidden inner channel tucks 2.5 mm inside plank thickness and angles to an inner web apex at
# (_WEB_U, 0.0) so zero faces are coplanar with planks and hidden tris stay minimal.
_HALF_P = PLANK_THICK * 0.5
_TUCK = _HALF_P - 0.0025  # 0.0075 m from plank midplane (2.5 mm inside plank surface)
_WEB_U = 0.0055           # inner U-channel web apex (5.5 mm inside outer edge)

RIM_PROFILE = [
    # Smooth rounded outer leather edge (from outer apex toward front face)
    (0.0000,  0.0000),
    (0.0012, -0.0064),
    (0.0044, -0.0114),
    (0.0085, -0.0124),  # front outer crown (2.4 mm proud of plank front)
    # Front stitched band: subtle recessed groove -> raised inner lip -> crisp step into wood
    (0.0122, -0.0118),  # front stitch groove (1.8 mm proud; stitches seat cleanly here)
    (0.0168, -0.0124),  # front raised inner stitched lip (2.4 mm proud)
    (0.0204, -0.0114),  # crisp inner lip drop (1.4 mm proud)
    (0.0208, -_TUCK),   # plunges 2.5 mm inside plank front face
    # Streamlined hidden inner U-channel web deep inside plank thickness
    (_WEB_U,  0.0000),
    # Back face (exact mirror of front face)
    (0.0208, +_TUCK),   # emerges from 2.5 mm inside plank back face
    (0.0204, +0.0114),
    (0.0168, +0.0124),  # back raised inner stitched lip (2.4 mm proud)
    (0.0122, +0.0118),  # back stitch groove
    (0.0085, +0.0124),  # back outer crown (2.4 mm proud)
    (0.0044, +0.0114),
    (0.0012, +0.0064),
]

STITCH_U = 0.0122        # inward position of stitch groove
STITCH_COUNT = 56        # saddlestitch dashes around full perimeter (symmetric across X=0)
STITCH_LEN = 0.022       # length of each saddlestitch dash along perimeter (m)
STITCH_HALF_W = 0.00165  # half-width of saddlestitch cord across groove (3.3 mm total width)
STITCH_BASE_Y = 0.0111   # buried 0.7 mm inside stitch groove floor (0.0118 m)
STITCH_CREST_Y = 0.0133  # proud 1.5 mm above groove floor (0.9 mm above rim crown)

WHIP_COUNT = 7           # 7 radial whip-stitch leather wraps at rear bottom tip (Z < 0.055 m)
WHIP_STEP_S = 0.019      # outer arc spacing between adjacent radial whip-stitch wraps (m)
WHIP_HALF_W_BASE = 0.0021
WHIP_HALF_W_TOP = 0.0015
WHIP_BACK_CUTOFF_Z = 0.048


def _catmull_rom_centripetal(p0, p1, p2, p3, n_sub, alpha=0.5):
    """Sample segment p1->p2 of a centripetal Catmull-Rom spline (excluding p2)."""
    def _t_next(ti, a, b):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        return ti + max(d, 1e-9) ** alpha

    t0 = 0.0
    t1 = _t_next(t0, p0, p1)
    t2 = _t_next(t1, p1, p2)
    t3 = _t_next(t2, p2, p3)
    pts = []
    for k in range(n_sub):
        t = t1 + (t2 - t1) * (k / n_sub)
        a1x = (t1 - t) / (t1 - t0) * p0[0] + (t - t0) / (t1 - t0) * p1[0]
        a1z = (t1 - t) / (t1 - t0) * p0[1] + (t - t0) / (t1 - t0) * p1[1]
        a2x = (t2 - t) / (t2 - t1) * p1[0] + (t - t1) / (t2 - t1) * p2[0]
        a2z = (t2 - t) / (t2 - t1) * p1[1] + (t - t1) / (t2 - t1) * p2[1]
        a3x = (t3 - t) / (t3 - t2) * p2[0] + (t - t2) / (t3 - t2) * p3[0]
        a3z = (t3 - t) / (t3 - t2) * p2[1] + (t - t2) / (t3 - t2) * p3[1]

        b1x = (t2 - t) / (t2 - t0) * a1x + (t - t0) / (t2 - t0) * a2x
        b1z = (t2 - t) / (t2 - t0) * a1z + (t - t0) / (t2 - t0) * a2z
        b2x = (t3 - t) / (t3 - t1) * a2x + (t - t1) / (t3 - t1) * a3x
        b2z = (t3 - t) / (t3 - t1) * a2z + (t - t1) / (t3 - t1) * a3z

        cx = (t2 - t) / (t2 - t1) * b1x + (t - t1) / (t2 - t1) * b2x
        cz = (t2 - t) / (t2 - t1) * b1z + (t - t1) / (t2 - t1) * b2z
        pts.append((cx, cz))
    return pts


def _compute_inner_offsets(pts, u_max, n_half):
    """Smooth inward offset vectors (dx, dz) from outer closed CCW loop `pts`, gently relaxed
    around the lower tip so the inner lip always forms a broad rounded U-curve."""
    n = len(pts)
    inner_pts = []
    for i in range(n):
        if i == 0:
            nx, nz = 0.0, 1.0
        elif i == n_half:
            nx, nz = 0.0, -1.0
        else:
            pm = pts[(i - 1) % n]
            pp = pts[(i + 1) % n]
            tx = pp[0] - pm[0]
            tz = pp[1] - pm[1]
            ln = math.hypot(tx, tz)
            nx, nz = -tz / ln, tx / ln
        inner_pts.append([pts[i][0] + u_max * nx, pts[i][1] + u_max * nz])

    # Relax inner curve near bottom tip (z < 0.095 m) to keep broad, smooth U-curve
    for _ in range(8):
        nxt = [list(p) for p in inner_pts]
        for i in range(n):
            z0 = pts[i][1]
            if z0 < 0.095:
                blend = 0.40 * (1.0 - z0 / 0.095)
                pm = inner_pts[(i - 1) % n]
                pp = inner_pts[(i + 1) % n]
                nxt[i][0] = inner_pts[i][0] * (1.0 - blend) + 0.5 * (pm[0] + pp[0]) * blend
                nxt[i][1] = inner_pts[i][1] * (1.0 - blend) + 0.5 * (pm[1] + pp[1]) * blend
        nxt[0][0] = 0.0
        nxt[n_half][0] = 0.0
        inner_pts = nxt

    return [(inner_pts[i][0] - pts[i][0], inner_pts[i][1] - pts[i][1]) for i in range(n)]


def _smooth_teardrop_loop(n_half=N_HALF):
    """Build both the curvature-weighted station loop for the rim body and a dense symmetric
    reference loop for uniform arc-length stitch placement."""
    right_ctrl = [(w, z) for z, w in TEARDROP_PROFILE]
    left_ctrl = [(-w, z) for z, w in reversed(TEARDROP_PROFILE[1:-1])]
    ctrl = right_ctrl + left_ctrl
    m = len(ctrl)
    n_right_segs = len(right_ctrl) - 1

    dense_r = []
    for i in range(n_right_segs):
        p0 = ctrl[(i - 1) % m]
        p1 = ctrl[i]
        p2 = ctrl[(i + 1) % m]
        p3 = ctrl[(i + 2) % m]
        dense_r.extend(_catmull_rom_centripetal(p0, p1, p2, p3, n_sub=20))
    dense_r.append((0.0, SHIELD_H))
    dense_r = [(max(0.0, x), max(0.0, min(SHIELD_H, z))) for x, z in dense_r]
    dense_r[0] = (0.0, 0.0)
    dense_r[-1] = (0.0, SHIELD_H)

    # Curvature-weighted arc length along right half
    weights = [0.0]
    nd = len(dense_r)
    for i in range(1, nd):
        dx = dense_r[i][0] - dense_r[i - 1][0]
        dz = dense_r[i][1] - dense_r[i - 1][1]
        ds = math.hypot(dx, dz)
        if 1 <= i < nd - 1:
            bx = dense_r[i + 1][0] - dense_r[i][0]
            bz = dense_r[i + 1][1] - dense_r[i][1]
            la, lb = math.hypot(dx, dz), math.hypot(bx, bz)
            if la > 1e-9 and lb > 1e-9:
                cos_a = max(-1.0, min(1.0, (dx * bx + dz * bz) / (la * lb)))
                dth = math.acos(cos_a)
            else:
                dth = 0.0
        else:
            dth = 0.0
        weights.append(weights[-1] + ds + CURV_WEIGHT * dth)

    total_w = weights[-1]
    right_pts = [(0.0, 0.0)]
    idx = 0
    for k in range(1, n_half):
        target = total_w * (k / n_half)
        while idx < nd - 2 and weights[idx + 1] < target:
            idx += 1
        span = max(1e-9, weights[idx + 1] - weights[idx])
        t = (target - weights[idx]) / span
        x = dense_r[idx][0] + t * (dense_r[idx + 1][0] - dense_r[idx][0])
        z = dense_r[idx][1] + t * (dense_r[idx + 1][1] - dense_r[idx][1])
        right_pts.append((x, z))
    right_pts.append((0.0, SHIELD_H))

    pts = right_pts + [(-x, z) for x, z in reversed(right_pts[1:-1])]
    u_max = max(u for u, _ in RIM_PROFILE)
    offsets = _compute_inner_offsets(pts, u_max, n_half)

    return pts, offsets, u_max


def _sample_closed_polyline(pts, offsets, s_target, cum_s, total_s):
    """Interpolate outer point (x0, z0), inward offset (ox, oz), and unit tangent (tx, tz)
    along a closed polyline at arc-length `s_target`."""
    s = s_target % total_s
    n = len(pts)
    # Binary search interval
    lo, hi = 0, n
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if cum_s[mid] <= s:
            lo = mid
        else:
            hi = mid
    i = lo % n
    j = (i + 1) % n
    seg_s = max(1e-9, cum_s[lo + 1] - cum_s[lo])
    t = (s - cum_s[lo]) / seg_s
    x0 = pts[i][0] + t * (pts[j][0] - pts[i][0])
    z0 = pts[i][1] + t * (pts[j][1] - pts[i][1])
    ox = offsets[i][0] + t * (offsets[j][0] - offsets[i][0])
    oz = offsets[i][1] + t * (offsets[j][1] - offsets[i][1])
    tx = pts[j][0] - pts[i][0]
    tz = pts[j][1] - pts[i][1]
    tl = max(1e-9, math.hypot(tx, tz))
    return (x0, z0), (ox, oz), (tx / tl, tz / tl)


def _add_saddlestitch_dash(bm, p_start, p_end, n_in, side_sign, mat_index=0):
    """Closed 3-sided raised cord bead (8 tris) seated inside the stitch groove.
    `side_sign = -1` for front face, `+1` for back face."""
    # Two ends: each has 3 verts (outer base buried, inner base buried, proud center ridge crest)
    ends = []
    for x, z in (p_start, p_end):
        nx, nz = n_in
        xo, zo = x - STITCH_HALF_W * nx, z - STITCH_HALF_W * nz
        xi, zi = x + STITCH_HALF_W * nx, z + STITCH_HALF_W * nz
        yo = SHIELD_Y(xo) + _HALF_P + side_sign * STITCH_BASE_Y
        yi = SHIELD_Y(xi) + _HALF_P + side_sign * STITCH_BASE_Y
        yc = SHIELD_Y(x) + _HALF_P + side_sign * STITCH_CREST_Y
        ends.append([
            bm.verts.new((xo, yo, zo)),
            bm.verts.new((xi, yi, zi)),
            bm.verts.new((x, yc, z)),
        ])
    a, b = ends
    faces = [
        bm.faces.new((a[0], b[0], b[1], a[1])),
        bm.faces.new((a[1], b[1], b[2], a[2])),
        bm.faces.new((a[2], b[2], b[0], a[0])),
        bm.faces.new((a[2], a[1], a[0])),
        bm.faces.new((b[0], b[1], b[2])),
    ]
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _add_whip_stitch_wrap(bm, p0, off, tang, u_max, mat_index=0):
    """Closed arched flat-top rawhide whip-stitch strap (28 tris) crossing radially across the
    rear bottom rim band from the outer shoulder to the inner lip with uniform width."""
    x0, z0 = p0
    ox, oz = off
    tx, tz = tang
    # 4 radial stations: (u_frac, y_base_from_mid, y_top_from_mid)
    # Rides cleanly 1.5 mm proud across the entire rear band; ends tuck inside rim leather.
    stations = [
        (0.10, 0.0064, 0.0094),  # tucked into rear outer rounded edge (z > 0)
        (0.38, 0.0110, 0.0139),  # proud over rear outer crown
        (0.78, 0.0110, 0.0139),  # proud over stitch groove & inner lip crown
        (0.97, 0.0090, 0.0115),  # tucked cleanly into rear inner lip drop
    ]
    rings = []
    for frac, yb, yt in stations:
        cx = x0 + frac * ox
        cz = z0 + frac * oz
        xlb, zlb = cx - WHIP_HALF_W_BASE * tx, cz - WHIP_HALF_W_BASE * tz
        xrb, zrb = cx + WHIP_HALF_W_BASE * tx, cz + WHIP_HALF_W_BASE * tz
        xlt, zlt = cx - WHIP_HALF_W_TOP * tx, cz - WHIP_HALF_W_TOP * tz
        xrt, zrt = cx + WHIP_HALF_W_TOP * tx, cz + WHIP_HALF_W_TOP * tz
        rings.append([
            bm.verts.new((xlb, SHIELD_Y(xlb) + _HALF_P + yb, zlb)),
            bm.verts.new((xrb, SHIELD_Y(xrb) + _HALF_P + yb, zrb)),
            bm.verts.new((xrt, SHIELD_Y(xrt) + _HALF_P + yt, zrt)),
            bm.verts.new((xlt, SHIELD_Y(xlt) + _HALF_P + yt, zlt)),
        ])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            k2 = (k + 1) % 4
            faces.append(bm.faces.new((a[k], b[k], b[k2], a[k2])))
    faces.append(bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0])))
    faces.append(bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3])))
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build(sc, col):
    pts, offsets, u_max = _smooth_teardrop_loop(N_HALF)
    n_perim = len(pts)
    n_prof = len(RIM_PROFILE)

    bm = bmesh.new()
    rings = []
    for i in range(n_perim):
        x0, z0 = pts[i]
        ox, oz = offsets[i]
        ring_verts = []
        for u, dy in RIM_PROFILE:
            frac = u / u_max
            x = x0 + frac * ox
            z = z0 + frac * oz
            y = SHIELD_Y(x) + _HALF_P + dy
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)

    # Closed torus-topology quad sweep for the main rim body
    body_faces = []
    for i in range(n_perim):
        a = rings[i]
        b = rings[(i + 1) % n_perim]
        for k in range(n_prof):
            k2 = (k + 1) % n_prof
            f = bm.faces.new((a[k], b[k], b[k2], a[k2]))
            f.material_index = 0
            body_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=body_faces)

    # Cumulative arc lengths along the stitch groove centerline and outer perimeter
    stitch_frac = STITCH_U / u_max
    groove_pts = [(pts[i][0] + stitch_frac * offsets[i][0],
                   pts[i][1] + stitch_frac * offsets[i][1]) for i in range(n_perim)]
    cum_g = [0.0]
    for i in range(n_perim):
        j = (i + 1) % n_perim
        cum_g.append(cum_g[-1] + math.hypot(groove_pts[j][0] - groove_pts[i][0],
                                            groove_pts[j][1] - groove_pts[i][1]))
    total_g = cum_g[-1]

    # Running saddlestitches seated in both front and rear stitch grooves
    half_dash = STITCH_LEN * 0.5
    for k in range(STITCH_COUNT):
        s_mid = (k + 0.5) / STITCH_COUNT * total_g
        p_a, _, _ = _sample_closed_polyline(groove_pts, offsets, s_mid - half_dash, cum_g, total_g)
        p_b, _, _ = _sample_closed_polyline(groove_pts, offsets, s_mid + half_dash, cum_g, total_g)
        p_m, off_m, _ = _sample_closed_polyline(groove_pts, offsets, s_mid, cum_g, total_g)
        ol = max(1e-9, math.hypot(off_m[0], off_m[1]))
        n_in = (off_m[0] / ol, off_m[1] / ol)
        # Front face saddlestitches run continuously around full perimeter
        _add_saddlestitch_dash(bm, p_a, p_b, n_in, side_sign=-1, mat_index=0)
        # Rear face saddlestitches yield to the 7 radial whip-stitches at bottom tip (Z < 0.055 m)
        if p_m[1] >= WHIP_BACK_CUTOFF_Z:
            _add_saddlestitch_dash(bm, p_a, p_b, n_in, side_sign=+1, mat_index=0)

    # 7 radial whip-stitch leather wraps gathering the rear bottom tip (Z < 0.055 m)
    cum_o = [0.0]
    for i in range(n_perim):
        j = (i + 1) % n_perim
        cum_o.append(cum_o[-1] + math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]))
    total_o = cum_o[-1]
    half_whip = WHIP_COUNT // 2
    for idx_w in range(-half_whip, half_whip + 1):
        s_w = idx_w * WHIP_STEP_S
        p0, off, tang = _sample_closed_polyline(pts, offsets, s_w, cum_o, total_o)
        _add_whip_stitch_wrap(bm, p0, off, tang, u_max, mat_index=0)

    rim_obj = obj_from_bm("BS_rim", bm, col, materials=[M("leather")])
    finish_shading(rim_obj, angle_deg=44)
