# Walls of the Byliny burned log izba ("Разорённый хутор"):
# - Tight-packed irregular beveled fieldstone rubble foundation (Z=0.000..FOUND_Z_TOP) with
#   stoop clearance and recessed rubble footing core supporting interior floor joists
# - 9 exterior courses of notched round horizontal logs (сруб в обло, 12-seg cylinders) with
#   half-course stagger on left/right gable walls + bottom sleeper log (подкатное бревно),
#   deterministic course-to-course radius & end-length variation, cleanly split/notched around
#   all 4 openings
# - 2 upper under-eaves long-wall courses (k=9, 10) terminating inside the gable walls up to
#   WALL_UPPER_Z=3.240 m flush under the 42.16-deg roof underside (front k=10 broken cleanly
#   across the central burned roof breach X=-0.40..+1.92)
# - Two triangular round-log gables (самцовые фронтоны) miter-cut to the 42.1-deg roof pitch

import math
import random
import bmesh


# Course center heights: front/back on whole courses, left/right staggered by +0.5*COURSE_STEP.
# Bottom sill (k=0) is thicker (SILL_LOG_R=0.155), so step from k=0 to k=1 is 0.277 m,
# then exact COURSE_STEP=0.265 m up to k=8 top at WALL_TOP_Z=2.640 m.
# Upper under-eaves courses k=9, 10 rise cleanly from WALL_TOP_Z=2.640 to WALL_UPPER_Z=3.240 m.
_FB_Z0 = 0.368
_FB_Z1 = 0.645
_UPPER_Z9 = 2.782
_UPPER_R9 = 0.154
_UPPER_R10 = 0.158
_UPPER_Z10 = WALL_UPPER_Z - _UPPER_R10  # 3.082 m -> top exactly WALL_UPPER_Z = 3.240 m
_PODKAT_Z = 0.320
_LOG_SEGS = 12

# Alternating deterministic radius multipliers (+-3.6%, within +-4%) so every seam overlaps >=14 mm.
_FB_R_MULT = (1.000, 1.000, 1.036, 0.979, 1.029, 0.986, 1.021, 1.014, 1.000)
_LR_R_MULT = (0.968, 1.014, 1.000, 1.029, 0.979, 1.021, 0.993, 1.029, 1.000)
_GABLE_R_MULT = (1.021, 0.986, 1.029, 0.979, 1.014, 0.986, 1.007)

# Deterministic protruding end-length offsets so no two adjacent corner caps share a plane.
# Along X (+-0.024 m around LOG_PROTRUDE_X=0.370)
_PROTRUDE_X_A = (-0.018, 0.021, -0.011, 0.016, -0.023, 0.009, -0.015, 0.022, -0.008)
_PROTRUDE_X_B = (0.014, -0.019, 0.024, -0.009, 0.018, -0.022, 0.012, -0.016, 0.020)
# Along Y (+-0.018 m around LOG_PROTRUDE_Y=0.355 -> +-2.135 +- 0.018 m matching ref/right.png)
_PROTRUDE_Y_A = (-0.014, 0.015, -0.009, 0.012, -0.017, 0.007, -0.012, 0.016, -0.006)
_PROTRUDE_Y_B = (0.011, -0.015, 0.018, -0.007, 0.013, -0.016, 0.009, -0.013, 0.015)

# Per-course cut-plane stagger (>=4 mm between neighbors) so stacked opening cut caps never coplanar-overlap.
_CUT_STAGGER = (-0.006, 0.006, -0.003, 0.009, -0.009, 0.003, -0.006, 0.006, 0.000)

# Material slot indices on BI_walls_logs (all perimeter log shafts use M("log") for smooth vertex char)
_MAT_LOG = 0
_MAT_END = 1
_MAT_TIMBER = 2


def _bw_layer(bm):
    return bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")


def _mark_ring_bevel(bm, ring_verts, weight=1.0):
    bw = _bw_layer(bm)
    n = len(ring_verts)
    for i in range(n):
        e = bm.edges.get((ring_verts[i], ring_verts[(i + 1) % n]))
        if e is not None:
            e[bw] = weight


def _clip_poly_z(pts, z_bound, keep_above):
    """Clip a 2D convex polygon [(u, z), ...] against z >= z_bound or z <= z_bound."""
    def inside(p):
        return p[1] >= z_bound - 1e-9 if keep_above else p[1] <= z_bound + 1e-9

    out = []
    n = len(pts)
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        ia, ib = inside(a), inside(b)
        if ia:
            out.append(a)
        if ia != ib:
            dz = b[1] - a[1]
            t = (z_bound - a[1]) / dz if abs(dz) > 1e-12 else 0.0
            out.append((a[0] + t * (b[0] - a[0]), z_bound))

    dedup = []
    for p in out:
        if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 1e-4:
            dedup.append(p)
    if len(dedup) > 1 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) <= 1e-4:
        dedup.pop()
    return dedup


def _circle_profile(r, segments=_LOG_SEGS, dz_lo=None, dz_hi=None):
    """CCW 2D cross-section [(u, dz), ...] of a circle optionally notched flat at dz_lo / dz_hi."""
    pts = [
        (r * math.cos(2.0 * math.pi * i / segments), r * math.sin(2.0 * math.pi * i / segments))
        for i in range(segments)
    ]
    if dz_lo is not None:
        pts = _clip_poly_z(pts, dz_lo, keep_above=True)
    if dz_hi is not None:
        pts = _clip_poly_z(pts, dz_hi, keep_above=False)
    return pts


def _add_fan_cap(bm, ring_verts, center_co, reverse, mat_index):
    """Cap a closed ring with a centroid triangle fan (zero ngons)."""
    cv = bm.verts.new(center_co)
    n = len(ring_verts)
    fs = []
    for i in range(n):
        j = (i + 1) % n
        tri = (ring_verts[j], ring_verts[i], cv) if reverse else (ring_verts[i], ring_verts[j], cv)
        f = bm.faces.new(tri)
        f.material_index = mat_index
        fs.append(f)
    return fs


def _add_log_along_x(bm, x0, x1, y, z, r, mat_side, mat_cap0, mat_cap1,
                     z_clip_lo=None, z_clip_hi=None, bevel_cap0=None, bevel_cap1=None):
    """Build a horizontal round (or flat-notched) log along X with zero ngons."""
    if x1 - x0 < 0.02:
        return
    dz_lo = (z_clip_lo - z) if z_clip_lo is not None else None
    dz_hi = (z_clip_hi - z) if z_clip_hi is not None else None
    prof = _circle_profile(r, _LOG_SEGS, dz_lo=dz_lo, dz_hi=dz_hi)
    if len(prof) < 3:
        return

    la = [bm.verts.new((x0, y + u, z + dz)) for u, dz in prof]
    lb = [bm.verts.new((x1, y + u, z + dz)) for u, dz in prof]
    n = len(prof)
    fs = []
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((la[i], la[j], lb[j], lb[i]))
        f.material_index = mat_side
        fs.append(f)

    cy = y + sum(u for u, _ in prof) / n
    cz = z + sum(dz for _, dz in prof) / n
    fs.extend(_add_fan_cap(bm, la, (x0, cy, cz), reverse=True, mat_index=mat_cap0))
    fs.extend(_add_fan_cap(bm, lb, (x1, cy, cz), reverse=False, mat_index=mat_cap1))
    bmesh.ops.recalc_face_normals(bm, faces=fs)

    # Bevel visible outer protruding corner rims (or explicitly flagged exposed break ends)
    if (mat_cap0 == _MAT_END) if bevel_cap0 is None else bevel_cap0:
        _mark_ring_bevel(bm, la, 1.0)
    if (mat_cap1 == _MAT_END) if bevel_cap1 is None else bevel_cap1:
        _mark_ring_bevel(bm, lb, 1.0)


def _add_log_along_y(bm, y0, y1, x, z, r, mat_side, mat_cap0, mat_cap1,
                     z_clip_lo=None, z_clip_hi=None):
    """Build a horizontal round (or flat-notched) log along Y with zero ngons."""
    if y1 - y0 < 0.02:
        return
    dz_lo = (z_clip_lo - z) if z_clip_lo is not None else None
    dz_hi = (z_clip_hi - z) if z_clip_hi is not None else None
    prof = _circle_profile(r, _LOG_SEGS, dz_lo=dz_lo, dz_hi=dz_hi)
    if len(prof) < 3:
        return

    la = [bm.verts.new((x + u, y0, z + dz)) for u, dz in prof]
    lb = [bm.verts.new((x + u, y1, z + dz)) for u, dz in prof]
    n = len(prof)
    fs = []
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((la[i], la[j], lb[j], lb[i]))
        f.material_index = mat_side
        fs.append(f)

    cx = x + sum(u for u, _ in prof) / n
    cz = z + sum(dz for _, dz in prof) / n
    fs.extend(_add_fan_cap(bm, la, (cx, y0, cz), reverse=False, mat_index=mat_cap0))
    fs.extend(_add_fan_cap(bm, lb, (cx, y1, cz), reverse=True, mat_index=mat_cap1))
    bmesh.ops.recalc_face_normals(bm, faces=fs)

    if mat_cap0 == _MAT_END:
        _mark_ring_bevel(bm, la, 1.0)
    if mat_cap1 == _MAT_END:
        _mark_ring_bevel(bm, lb, 1.0)


def _add_gable_log_along_y(bm, x, z, r, max_half_y, slope_inset=0.100,
                           mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER):
    """Build one triangular-gable log along Y miter-cut cleanly on a single planar slope."""
    prof = _circle_profile(r, _LOG_SEGS)
    n = len(prof)
    z_lo = z - r
    z_hi = z + r
    hy_lo = min(max_half_y, (ROOF_RIDGE_Z - slope_inset - z_lo) / ROOF_SLOPE)
    hy_hi = max(0.018, (ROOF_RIDGE_Z - slope_inset - z_hi) / ROOF_SLOPE)
    hy_lo = max(hy_lo, hy_hi + 0.010)

    la, lb = [], []
    ys_lo, ys_hi = [], []
    for u, dz in prof:
        vz = z + dz
        t = (vz - z_lo) / (z_hi - z_lo)
        hy = hy_lo + t * (hy_hi - hy_lo)
        la.append(bm.verts.new((x + u, -hy, vz)))
        lb.append(bm.verts.new((x + u, +hy, vz)))
        ys_lo.append(-hy)
        ys_hi.append(+hy)

    fs = []
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((la[i], la[j], lb[j], lb[i]))
        f.material_index = mat_side
        fs.append(f)

    fs.extend(_add_fan_cap(bm, la, (x, sum(ys_lo) / n, z), reverse=False, mat_index=mat_cap))
    fs.extend(_add_fan_cap(bm, lb, (x, sum(ys_hi) / n, z), reverse=True, mat_index=mat_cap))
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _add_split_log_x(bm, x_start, x_end, y, z, r, course_idx, openings,
                     mat_side, mat_end0, mat_end1):
    """Place a horizontal log along X, splitting or flat-notching it around any overlapping openings."""
    z_bot = z - r
    z_top = z + r
    stag = _CUT_STAGGER[course_idx % len(_CUT_STAGGER)]

    ops = []
    for op in sorted(openings, key=lambda d: d["u0"]):
        if z_top <= op["z0"] + 0.032 or z_bot >= op["z1"] - 0.032:
            continue
        u0 = op["u0"] + stag
        u1 = op["u1"] - stag
        if z_bot < op["z0"] - 0.020:
            ops.append(("notch_top", u0, u1, op["cut_lo_z"]))
        elif z_top > op["z1"] + 0.020:
            ops.append(("notch_bot", u0, u1, op["cut_hi_z"]))
        else:
            ops.append(("split", u0, u1, None))

    if not ops:
        _add_log_along_x(bm, x_start, x_end, y, z, r, mat_side, mat_end0, mat_end1)
        return

    cur = x_start
    for kind, u0, u1, z_cut in ops:
        cap0 = mat_end0 if cur == x_start else _MAT_TIMBER
        _add_log_along_x(bm, cur, u0, y, z, r, mat_side, cap0, _MAT_TIMBER)
        if kind == "notch_top":
            _add_log_along_x(bm, u0, u1, y, z, r, mat_side, _MAT_TIMBER, _MAT_TIMBER, z_clip_hi=z_cut)
        elif kind == "notch_bot":
            _add_log_along_x(bm, u0, u1, y, z, r, mat_side, _MAT_TIMBER, _MAT_TIMBER, z_clip_lo=z_cut)
        cur = u1

    cap0 = mat_end0 if cur == x_start else _MAT_TIMBER
    _add_log_along_x(bm, cur, x_end, y, z, r, mat_side, cap0, mat_end1)


def _add_split_log_y(bm, y_start, y_end, x, z, r, course_idx, openings, mat_side, mat_end0, mat_end1):
    """Place a horizontal log along Y, splitting or flat-notching it around any overlapping openings."""
    z_bot = z - r
    z_top = z + r
    stag = _CUT_STAGGER[course_idx % len(_CUT_STAGGER)]

    ops = []
    for op in sorted(openings, key=lambda d: d["u0"]):
        if z_top <= op["z0"] + 0.032 or z_bot >= op["z1"] - 0.032:
            continue
        u0 = op["u0"] + stag
        u1 = op["u1"] - stag
        if z_bot < op["z0"] - 0.020:
            ops.append(("notch_top", u0, u1, op["cut_lo_z"]))
        elif z_top > op["z1"] + 0.020:
            ops.append(("notch_bot", u0, u1, op["cut_hi_z"]))
        else:
            ops.append(("split", u0, u1, None))

    if not ops:
        _add_log_along_y(bm, y_start, y_end, x, z, r, mat_side, mat_end0, mat_end1)
        return

    cur = y_start
    for kind, u0, u1, z_cut in ops:
        cap0 = mat_end0 if cur == y_start else _MAT_TIMBER
        _add_log_along_y(bm, cur, u0, x, z, r, mat_side, cap0, _MAT_TIMBER)
        if kind == "notch_top":
            _add_log_along_y(bm, u0, u1, x, z, r, mat_side, _MAT_TIMBER, _MAT_TIMBER, z_clip_hi=z_cut)
        elif kind == "notch_bot":
            _add_log_along_y(bm, u0, u1, x, z, r, mat_side, _MAT_TIMBER, _MAT_TIMBER, z_clip_lo=z_cut)
        cur = u1

    cap0 = mat_end0 if cur == y_start else _MAT_TIMBER
    _add_log_along_y(bm, cur, y_end, x, z, r, mat_side, cap0, mat_end1)


def _add_rubble_stone(bm, bot_quad, top_quad, z_tops, mat_index=0):
    """Build one irregular tight-packed 6-face fieldstone block seated flat on Z=0.000."""
    bw = _bw_layer(bm)
    lo = [bm.verts.new((px, py, 0.0)) for px, py in bot_quad]
    hi = [bm.verts.new((px, py, zt)) for (px, py), zt in zip(top_quad, z_tops)]

    fs = [
        bm.faces.new(list(reversed(lo))),
        bm.faces.new(hi),
    ]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)

    # Mark all 12 stone edges for clean quad-only beveling (keeps flat bottom quad seated on Z=0, zero ngons)
    for i in range(4):
        j = (i + 1) % 4
        for a, b in ((hi[i], hi[j]), (lo[i], lo[j]), (lo[i], hi[i])):
            e = bm.edges.get((a, b))
            if e is not None:
                e[bw] = 1.0


def _add_nested_stone_row_x(bm, x_start, x_end, y_out, y_in, count, rng, gap=0.009):
    """Lay tight-packed fieldstones along X with slanted interlocking mortar joints."""
    weights = [rng.uniform(0.72, 1.35) for _ in range(count)]
    wsum = sum(weights)
    span = x_end - x_start
    j_bot = [x_start]
    j_top = [x_start + rng.uniform(-0.010, 0.010)]
    cur = x_start
    for k in range(count - 1):
        cur += span * (weights[k] / wsum)
        j_bot.append(cur)
        j_top.append(cur + rng.uniform(-0.045, 0.045))
    j_bot.append(x_end)
    j_top.append(x_end + rng.uniform(-0.010, 0.010))

    sign_out = -1.0 if y_out < y_in else 1.0
    half_g = 0.5 * gap
    for k in range(count):
        xb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        xb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        xt0 = j_top[k] + (half_g if k > 0 else 0.0)
        xt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)

        dy_stone = rng.uniform(-0.012, 0.014) * sign_out
        yo_b = y_out + dy_stone
        yo_t = yo_b - sign_out * rng.uniform(0.024, 0.042)
        yi_b = y_in
        yi_t = y_in + sign_out * 0.015

        y0_b, y1_b = (yo_b, yi_b) if sign_out < 0 else (yi_b, yo_b)
        y0_t, y1_t = (yo_t, yi_t) if sign_out < 0 else (yi_t, yo_t)

        bot_q = [(xb0, y0_b), (xb1, y0_b), (xb1, y1_b), (xb0, y1_b)]
        top_q = [(xt0, y0_t), (xt1, y0_t), (xt1, y1_t), (xt0, y1_t)]
        z_base = FOUND_Z_TOP + rng.uniform(-0.005, 0.009)
        z_tops = [z_base + rng.uniform(-0.004, 0.004) for _ in range(4)]
        _add_rubble_stone(bm, bot_q, top_q, z_tops)


def _add_nested_stone_row_y(bm, y_start, y_end, x_out, x_in, count, rng, gap=0.009):
    """Lay tight-packed fieldstones along Y with slanted interlocking mortar joints."""
    weights = [rng.uniform(0.72, 1.35) for _ in range(count)]
    wsum = sum(weights)
    span = y_end - y_start
    j_bot = [y_start]
    j_top = [y_start + rng.uniform(-0.010, 0.010)]
    cur = y_start
    for k in range(count - 1):
        cur += span * (weights[k] / wsum)
        j_bot.append(cur)
        j_top.append(cur + rng.uniform(-0.045, 0.045))
    j_bot.append(y_end)
    j_top.append(y_end + rng.uniform(-0.010, 0.010))

    sign_out = -1.0 if x_out < x_in else 1.0
    half_g = 0.5 * gap
    for k in range(count):
        yb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        yb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        yt0 = j_top[k] + (half_g if k > 0 else 0.0)
        yt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)

        dx_stone = rng.uniform(-0.012, 0.014) * sign_out
        xo_b = x_out + dx_stone
        xo_t = xo_b - sign_out * rng.uniform(0.024, 0.042)
        xi_b = x_in
        xi_t = x_in + sign_out * 0.015

        x0_b, x1_b = (xo_b, xi_b) if sign_out < 0 else (xi_b, xo_b)
        x0_t, x1_t = (xo_t, xi_t) if sign_out < 0 else (xi_t, xo_t)

        bot_q = [(x0_b, yb0), (x1_b, yb0), (x1_b, yb1), (x0_b, yb1)]
        top_q = [(x0_t, yt0), (x1_t, yt0), (x1_t, yt1), (x0_t, yt1)]
        z_base = FOUND_Z_TOP + rng.uniform(-0.005, 0.009)
        z_tops = [z_base + rng.uniform(-0.004, 0.004) for _ in range(4)]
        _add_rubble_stone(bm, bot_q, top_q, z_tops)


def _add_corner_boulder(bm, x_out, x_in, y_out, y_in, rng):
    """Build one sturdy slightly-tapered corner foundation boulder seated flat on Z=0.000."""
    sx = -1.0 if x_out < x_in else 1.0
    sy = -1.0 if y_out < y_in else 1.0
    xo_b = x_out + sx * rng.uniform(-0.006, 0.010)
    yo_b = y_out + sy * rng.uniform(-0.006, 0.010)
    xo_t = xo_b - sx * rng.uniform(0.026, 0.038)
    yo_t = yo_b - sy * rng.uniform(0.026, 0.038)
    xi_t = x_in + sx * 0.014
    yi_t = y_in + sy * 0.014

    x0_b, x1_b = (xo_b, x_in) if sx < 0 else (x_in, xo_b)
    y0_b, y1_b = (yo_b, y_in) if sy < 0 else (y_in, yo_b)
    x0_t, x1_t = (xo_t, xi_t) if sx < 0 else (xi_t, xo_t)
    y0_t, y1_t = (yo_t, yi_t) if sy < 0 else (yi_t, yo_t)

    bot_q = [(x0_b, y0_b), (x1_b, y0_b), (x1_b, y1_b), (x0_b, y1_b)]
    top_q = [(x0_t, y0_t), (x1_t, y0_t), (x1_t, y1_t), (x0_t, y1_t)]
    z_base = FOUND_Z_TOP + rng.uniform(0.002, 0.010)
    z_tops = [z_base + rng.uniform(-0.003, 0.003) for _ in range(4)]
    _add_rubble_stone(bm, bot_q, top_q, z_tops)


def _build_foundation(col):
    """Build tight-packed irregular fieldstone perimeter blocks + recessed rubble footing core."""
    rng = random.Random(4211)
    bm = bmesh.new()

    fx = FOUND_HALF_X
    fy = FOUND_HALF_Y
    corner_w = 0.66
    corner_d = 0.56
    wall_t = 0.54
    gap = 0.010

    # 4 heavy corner boulders under the notched log cross-joints
    _add_corner_boulder(bm, -fx, -fx + corner_w, -fy, -fy + corner_d, rng)
    _add_corner_boulder(bm, +fx, +fx - corner_w, -fy, -fy + corner_d, rng)
    _add_corner_boulder(bm, -fx, -fx + corner_w, +fy, +fy - corner_d, rng)
    _add_corner_boulder(bm, +fx, +fx - corner_w, +fy, +fy - corner_d, rng)

    # Front (-Y) row: leave clean clearance at the front porch stoop X=STOOP_X0..STOOP_X1
    _add_nested_stone_row_x(bm, -fx + corner_w + gap, STOOP_X0 - 0.025, -fy, -fy + wall_t, count=1, rng=rng, gap=gap)
    _add_nested_stone_row_x(bm, STOOP_X1 + 0.025, +fx - corner_w - gap, -fy, -fy + wall_t, count=5, rng=rng, gap=gap)

    # Back (+Y) row: continuous across full back wall
    _add_nested_stone_row_x(bm, -fx + corner_w + gap, +fx - corner_w - gap, +fy, +fy - wall_t, count=8, rng=rng, gap=gap)

    # Left (-X) and Right (+X) gable rows
    _add_nested_stone_row_y(bm, -fy + corner_d + gap, +fy - corner_d - gap, -fx, -fx + wall_t, count=5, rng=rng, gap=gap)
    _add_nested_stone_row_y(bm, -fy + corner_d + gap, +fy - corner_d - gap, +fx, +fx - wall_t, count=5, rng=rng, gap=gap)

    # Recessed dark rubble mortar core behind the tight stone joints (zero bevel weight,
    # distinct Z tops well below the stones so zero coplanar faces ever arise).
    def add_core(x0, x1, y0, y1, z_hi):
        box(bm, (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * z_hi), (x1 - x0, y1 - y0, z_hi), mat_index=0)

    add_core(-fx + 0.09, STOOP_X0 - 0.03, -fy + 0.08, -1.48, 0.192)
    # Footing under doorway sill (recessed behind stoop Y=-1.87; top 0.224 contacts interior at Z=0.220)
    add_core(STOOP_X0 - 0.01, STOOP_X1 + 0.01, -1.82, -1.48, 0.224)
    add_core(STOOP_X1 + 0.03, +fx - 0.09, -fy + 0.08, -1.48, 0.196)
    add_core(-fx + 0.09, +fx - 0.09, +1.48, +fy - 0.08, 0.194)
    add_core(-fx + 0.09, -2.96, -1.46, +1.46, 0.190)
    add_core(+2.96, +fx - 0.09, -1.46, +1.46, 0.198)

    obj = obj_from_bm("BI_walls_foundation", bm, col, materials=[M("stone")])
    add_bevel(obj, width=0.013, segments=2, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=35)
    return obj


def _build_logs(col):
    """Build 9 exterior + 2 upper under-eaves round-log courses + 2 triangular log gables."""
    bm = bmesh.new()

    fb_zs = [_FB_Z0] + [_FB_Z1 + (k - 1) * COURSE_STEP for k in range(1, WALL_COURSES)]
    lr_zs = [z + 0.5 * COURSE_STEP for z in fb_zs]

    # Opening definitions (overlapping ~0.04 m into timber frames, zero gaps)
    front_openings = [
        {
            "u0": DOOR_OPEN_X0 - 0.050,
            "u1": DOOR_OPEN_X1 + 0.050,
            "z0": DOOR_Z0,
            "z1": DOOR_OPEN_Z1,
            "cut_lo_z": DOOR_Z0 - 0.005,      # hewn flat sill top cleanly below door threshold
            "cut_hi_z": DOOR_OPEN_Z1 + 0.025, # notched header hidden inside heavy lintel (2.13..2.35)
        },
        {
            "u0": WIN_F_X0 + 0.040,
            "u1": WIN_F_X1 - 0.040,
            "z0": WIN_F_Z0,
            "z1": WIN_F_Z1,
            "cut_lo_z": WIN_F_Z0 + 0.020,
            "cut_hi_z": WIN_F_Z1 - 0.020,
        },
    ]
    back_openings = [
        {
            "u0": WIN_B_X0 + 0.040,
            "u1": WIN_B_X1 - 0.040,
            "z0": WIN_B_Z0,
            "z1": WIN_B_Z1,
            "cut_lo_z": WIN_B_Z0 + 0.020,
            "cut_hi_z": WIN_B_Z1 - 0.020,
        },
    ]
    right_openings = [
        {
            "u0": WIN_R_Y0 + 0.040,
            "u1": WIN_R_Y1 - 0.040,
            "z0": WIN_R_Z0,
            "z1": WIN_R_Z1,
            "cut_lo_z": WIN_R_Z0 + 0.020,
            "cut_hi_z": WIN_R_Z1 - 0.020,
        },
    ]

    # 1. Front (-Y) and Back (+Y) long walls (whole exterior courses k=0..8, all using M("log"))
    for k in range(WALL_COURSES):
        z = fb_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _FB_R_MULT[k]
        if k == 0:
            # Slightly wider protruding bottom sill ends matching front.png (~+-3.69 m)
            hx_f0, hx_f1 = 3.694, 3.680
            hx_b0, hx_b1 = 3.682, 3.696
        else:
            hx_f0 = WALL_HALF_X + LOG_PROTRUDE_X + _PROTRUDE_X_A[k]
            hx_f1 = WALL_HALF_X + LOG_PROTRUDE_X + _PROTRUDE_X_B[k]
            hx_b0 = WALL_HALF_X + LOG_PROTRUDE_X - _PROTRUDE_X_B[k]
            hx_b1 = WALL_HALF_X + LOG_PROTRUDE_X - _PROTRUDE_X_A[k]

        _add_split_log_x(
            bm, -hx_f0, +hx_f1, -WALL_HALF_Y, z, r, k, front_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )
        _add_split_log_x(
            bm, -hx_b0, +hx_b1, +WALL_HALF_Y, z, r, k, back_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )

    # 1b. Upper under-eaves long-wall courses (k=9, 10) closing the gap up to WALL_UPPER_Z=3.240 m
    # flush under the 42.16-deg roof underside (Z=3.294 at |Y|=1.78). Terminated cleanly inside
    # the gable walls (+-WALL_HALF_X +- 0.04, distinct per-course X) with no protruding corners.
    # Back wall (+Y): both k=9 and k=10 run full-length.
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.024), +(WALL_HALF_X + 0.034), +WALL_HALF_Y,
        _UPPER_Z9, _UPPER_R9, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
    )
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.036), +(WALL_HALF_X + 0.022), +WALL_HALF_Y,
        _UPPER_Z10, _UPPER_R10, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
    )
    # Front wall (-Y): k=9 runs full-length; k=10 runs on intact outer caps (-3.24..-0.40 and +1.92..+3.24),
    # cleanly burned/broken off across the open front roof breach (-0.40..+1.92).
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.032), +(WALL_HALF_X + 0.026), -WALL_HALF_Y,
        _UPPER_Z9, _UPPER_R9, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
    )
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.022), -0.400, -WALL_HALF_Y,
        _UPPER_Z10, _UPPER_R10, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        bevel_cap0=False, bevel_cap1=True,
    )
    _add_log_along_x(
        bm, +1.920, +(WALL_HALF_X + 0.038), -WALL_HALF_Y,
        _UPPER_Z10, _UPPER_R10, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        bevel_cap0=True, bevel_cap1=False,
    )

    # 2. Left (-X, solid) and Right (+X, window) gable walls (half-course stagger + bottom sleeper)
    # Bottom sleeper half-logs (подкатные бревна) fill the half-course gap on the stone foundation
    # and match ref/right.png bottom sill width (+-2.18 m).
    _add_log_along_y(
        bm, -2.178, +2.186, -WALL_HALF_X, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.010,
    )
    _add_log_along_y(
        bm, -2.174, +2.182, +WALL_HALF_X, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.010,
    )

    for k in range(WALL_COURSES):
        z = lr_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _LR_R_MULT[k]
        hy_l0 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_B[k]
        hy_l1 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_A[k]
        hy_r0 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_A[k]
        hy_r1 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_B[k]

        # Left gable wall (-X): solid, no window
        _add_log_along_y(bm, -hy_l0, +hy_l1, -WALL_HALF_X, z, r, _MAT_LOG, _MAT_END, _MAT_END)
        # Right gable wall (+X): split/notched cleanly around right 4-pane window
        _add_split_log_y(
            bm, -hy_r0, +hy_r1, +WALL_HALF_X, z, r, k, right_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )

    # 3. Two triangular round-log gables (самцовые фронтоны) at X = +-WALL_HALF_X
    # Alternating slope_inset (0.098 / 0.106 m) guarantees zero coplanar overlap on mitered ends.
    gable_base_z = lr_zs[-1] + COURSE_STEP
    for sx in (-1.0, 1.0):
        gx = sx * WALL_HALF_X
        for g, r_mult in enumerate(_GABLE_R_MULT):
            gz = gable_base_z + g * COURSE_STEP
            gr = LOG_R * r_mult
            inset = 0.098 if (g % 2 == 0) else 0.106
            _add_gable_log_along_y(
                bm, gx, gz, gr, max_half_y=2.12, slope_inset=inset,
                mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER,
            )
        # Apex gable log (коньковый самец) topping out at ROOF_RIDGE_Z - 0.12 = 4.850 m
        # Uses 0.106 inset (opposite of g=6's 0.098) so mitered ends never share a plane.
        apex_r = 0.120
        apex_z = ROOF_RIDGE_Z - 0.120 - apex_r
        _add_gable_log_along_y(
            bm, gx, apex_z, apex_r, max_half_y=2.12, slope_inset=0.106,
            mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER,
        )

    mats = [M("log"), M("log_end"), M("timber")]
    obj = obj_from_bm("BI_walls_logs", bm, col, materials=mats)
    add_bevel(obj, width=0.009, segments=2, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=42)
    return obj


def build(sc, col):
    _build_foundation(col)
    _build_logs(col)
