# Walls of Byliny_BurntIzba02 ("Разорённый хутор", Заросший тракт) — Round 2:
# - 2 staggered running-bond courses of organic rounded/split river cobbles seated strictly at Z=0.000
#   (14-16 cobbles/course front/back, 8-10/course sides) + recessed rubble footing core raised to Z=0.006
#   so zero coplanar ground faces arise
# - 10 courses of notched horizontal round logs (сруб в обло, 10-seg cylinders, M("log") sides +
#   M("log_end") outer corner caps) with half-course stagger + bottom sleeper logs on gable walls,
#   cleanly split around the lowered front doorway (leaving 1 full continuous log course above the
#   Z=1.840 lintel beneath Z=1.985 eaves) and all 4 windows (no stray middle log stubs outside openings)
# - Continuous upper wall plate k=10 (resting directly on k=9) + bevel-hewn k=11 under the intact
#   right roof meeting the 48-deg roof underside up to WALL_UPPER_Z=2.78 with zero sky/grass gap;
#   all log shafts stay on M("log") for smooth vertex-color charring (no mid-log material cliffs)
# - Intact +X triangular round-log gable (самцовый фронтон, Z=2.38..4.44) with square attic vent cutout
# - Clean, physical collapsed -X triangular round-log gable rising in stepped jagged tapered log courses
#   to a ragged triangular peak near Z=3.94 m with an unobstructed charred upper vent cutout
#   (Y=-0.16..+0.16, Z=3.06..3.46) and zero midair cantilevered logs

import math
import random
import bmesh


# Course heights: front/back on whole courses (k=0..9), left/right staggered by +0.5*_FB_STEP.
# Bottom sill k=0 (SILL_LOG_R=0.125) seats into stone plinth Z=0.250; k=7 (1.722..1.956) runs
# continuous above lowered doorway lintel (Z=1.840) beneath Z=1.985 eaves; k=9 tops at Z=2.38 m.
_FB_Z0 = 0.336
_FB_Z1 = 0.552
_FB_STEP = 0.2145
_PODKAT_Z = 0.292
_LOG_SEGS = 10

# Subtle deterministic radius multipliers (+-3%) guaranteeing >=12 mm overlap on every horizontal seam.
_FB_R_MULT = (1.000, 1.020, 0.990, 1.028, 0.988, 1.024, 0.992, 1.026, 0.990, 0.985)
_LR_R_MULT = (0.986, 1.022, 0.994, 1.026, 0.988, 1.022, 0.994, 1.024, 0.992, 1.000)
_GABLE_R_MULT = (1.016, 0.990, 1.024, 0.988, 1.018, 0.992, 1.014, 0.994, 1.008)

# Deterministic protruding corner offsets (1-2 cm) so no two adjacent log end caps share a plane.
_PROTRUDE_X_L = (-0.012, 0.014, -0.008, 0.012, -0.014, 0.007, -0.010, 0.013, -0.006, 0.004)
_PROTRUDE_X_R = (0.014, -0.010, 0.016, -0.006, 0.015, -0.012, 0.012, -0.008, 0.015, -0.004)
_PROTRUDE_Y_A = (-0.011, 0.013, -0.007, 0.010, -0.013, 0.006, -0.010, 0.012, -0.005)
_PROTRUDE_Y_B = (0.009, -0.012, 0.014, -0.005, 0.011, -0.013, 0.007, -0.009, 0.011)

# Per-course opening cut-plane stagger (>=3 mm between neighbors) so stacked cut caps never coplanar-overlap.
_CUT_STAGGER = (-0.006, 0.006, -0.003, 0.009, -0.009, 0.003, -0.006, 0.006, -0.002, 0.004)

# Material slots on BI2_walls_logs (all log shafts stay M("log") for smooth vertex-color charring;
# M("char_wood") is reserved strictly for standalone snapped charred rafter-foot stubs).
_MAT_LOG = 0
_MAT_END = 1
_MAT_TIMBER = 2
_MAT_CHAR = 3

# Small charred upper vent cutout on collapsed -X gable (visible in hero_3q.png)
_VENT_L_Y0 = -0.160
_VENT_L_Y1 = 0.160
_VENT_L_Z0 = 3.060
_VENT_L_Z1 = 3.460


def _bw_layer(bm):
    return bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")


def _mark_ring_bevel(bm, ring_verts, weight=1.0):
    bw = _bw_layer(bm)
    n = len(ring_verts)
    for i in range(n):
        e = bm.edges.get((ring_verts[i], ring_verts[(i + 1) % n]))
        if e is not None:
            e[bw] = weight


def _clip_poly_halfplane(pts, a_coef, b_coef, c_bound):
    """Clip 2D convex polygon [(u, v), ...] to region a*u + b*v <= c_bound."""
    def val(p):
        return a_coef * p[0] + b_coef * p[1] - c_bound

    out = []
    n = len(pts)
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        d0, d1 = val(p0), val(p1)
        in0, in1 = d0 <= 1e-9, d1 <= 1e-9
        if in0:
            out.append(p0)
        if in0 != in1:
            t = d0 / (d0 - d1) if abs(d0 - d1) > 1e-12 else 0.0
            out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))

    dedup = []
    for p in out:
        if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 1e-4:
            dedup.append(p)
    if len(dedup) > 1 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) <= 1e-4:
        dedup.pop()
    return dedup


def _circle_profile(r, segments=_LOG_SEGS, dz_lo=None, dz_hi=None, halfplanes=()):
    """CCW 2D cross-section [(u, dz), ...] of a circle with vertices at exact +-r vertically."""
    phase = math.pi / segments
    pts = [
        (r * math.cos(phase + 2.0 * math.pi * i / segments),
         r * math.sin(phase + 2.0 * math.pi * i / segments))
        for i in range(segments)
    ]
    if dz_lo is not None:
        pts = _clip_poly_halfplane(pts, 0.0, -1.0, -dz_lo)
    if dz_hi is not None:
        pts = _clip_poly_halfplane(pts, 0.0, 1.0, dz_hi)
    for a_c, b_c, c_b in halfplanes:
        pts = _clip_poly_halfplane(pts, a_c, b_c, c_b)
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


def _roof_half_y(z, inset=0.095):
    """Maximum |Y| staying inside the 48-deg roof envelope at height z."""
    return max(0.018, (ROOF_RIDGE_Z - inset - z) / ROOF_SLOPE)


def _add_log_along_x(bm, x0, x1, y, z, r, mat_side, mat_cap0, mat_cap1,
                     z_clip_lo=None, z_clip_hi=None, halfplanes=(),
                     bevel_cap0=None, bevel_cap1=None):
    """Build a horizontal round (or flat/bevel-notched) log along X with zero ngons."""
    if x1 - x0 < 0.02:
        return
    dz_lo = (z_clip_lo - z) if z_clip_lo is not None else None
    dz_hi = (z_clip_hi - z) if z_clip_hi is not None else None
    prof = _circle_profile(r, _LOG_SEGS, dz_lo=dz_lo, dz_hi=dz_hi, halfplanes=halfplanes)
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

    if (mat_cap0 == _MAT_END) if bevel_cap0 is None else bevel_cap0:
        _mark_ring_bevel(bm, la, 1.0)
    if (mat_cap1 == _MAT_END) if bevel_cap1 is None else bevel_cap1:
        _mark_ring_bevel(bm, lb, 1.0)


def _add_broken_log_x(bm, x0, x1, y, z, r, break_end, seed, mat_body=_MAT_LOG,
                      mat_other_cap=_MAT_TIMBER, break_len=0.20, halfplanes=()):
    """Horizontal log along X with jagged burned/broken taper kept cleanly on M('log') (no material cliff).
    break_end: 'lo', 'hi', or 'both'.
    """
    span = x1 - x0
    if span < 0.05:
        return
    rng = random.Random(seed)
    prof = _circle_profile(r, _LOG_SEGS, halfplanes=halfplanes)
    if len(prof) < 3:
        return
    n = len(prof)
    bl = min(break_len, 0.45 * span)

    def jagged_ring(x_base, sign_dir):
        pts = []
        for u, dz in prof:
            burn_bias = -0.024 * (dz / max(r, 1e-4))
            shrink = rng.uniform(0.75, 0.94)
            jag = (rng.uniform(-0.030, 0.038) + burn_bias) * sign_dir
            pts.append((x_base + jag, y + u * shrink, z + dz * shrink))
        return pts

    if break_end == "hi":
        x_mid = x1 - bl
        r0 = [bm.verts.new((x0, y + u, z + dz)) for u, dz in prof]
        r1 = [bm.verts.new((x_mid, y + u, z + dz)) for u, dz in prof]
        r2 = [bm.verts.new(p) for p in jagged_ring(x1, +1.0)]
        rings = (r0, r1, r2)
        cap0_mat, cap1_mat = mat_other_cap, _MAT_TIMBER
        tip_shift0, tip_shift1 = 0.0, +0.020
    elif break_end == "lo":
        x_mid = x0 + bl
        r0 = [bm.verts.new(p) for p in jagged_ring(x0, -1.0)]
        r1 = [bm.verts.new((x_mid, y + u, z + dz)) for u, dz in prof]
        r2 = [bm.verts.new((x1, y + u, z + dz)) for u, dz in prof]
        rings = (r0, r1, r2)
        cap0_mat, cap1_mat = _MAT_TIMBER, mat_other_cap
        tip_shift0, tip_shift1 = -0.020, 0.0
    else:
        r0 = [bm.verts.new(p) for p in jagged_ring(x0, -1.0)]
        r1 = [bm.verts.new(p) for p in jagged_ring(x1, +1.0)]
        rings = (r0, r1)
        cap0_mat, cap1_mat = _MAT_TIMBER, _MAT_TIMBER
        tip_shift0, tip_shift1 = -0.016, +0.016

    fs = []
    for ra, rb in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
            f.material_index = mat_body
            fs.append(f)

    c0 = tuple(sum(v.co[ax] for v in rings[0]) / n for ax in range(3))
    c1 = tuple(sum(v.co[ax] for v in rings[-1]) / n for ax in range(3))
    c0 = (c0[0] + tip_shift0, c0[1], c0[2])
    c1 = (c1[0] + tip_shift1, c1[1], c1[2])
    fs.extend(_add_fan_cap(bm, rings[0], c0, reverse=True, mat_index=cap0_mat))
    fs.extend(_add_fan_cap(bm, rings[-1], c1, reverse=False, mat_index=cap1_mat))
    bmesh.ops.recalc_face_normals(bm, faces=fs)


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


def _add_gable_segment_y(bm, x, z, r, y_lo_bound, y_hi_bound, miter_lo, miter_hi,
                         max_half_y, slope_inset=0.095, z_clip_lo=None, z_clip_hi=None,
                         mat_side=_MAT_LOG, mat_cap_lo=_MAT_TIMBER, mat_cap_hi=_MAT_TIMBER,
                         jagged_ends=False, asym_lo=0.0, asym_hi=0.0, seed=0):
    """Build a horizontal gable log (or split segment of one) along Y, miter-cut or jagged-burned."""
    dz_lo = (z_clip_lo - z) if z_clip_lo is not None else None
    dz_hi = (z_clip_hi - z) if z_clip_hi is not None else None
    prof = _circle_profile(r, _LOG_SEGS, dz_lo=dz_lo, dz_hi=dz_hi)
    if len(prof) < 3:
        return
    n = len(prof)
    z_min = min(z + dz for _, dz in prof)
    z_max = max(z + dz for _, dz in prof)
    z_span = max(1e-5, z_max - z_min)

    hy_bot = min(max_half_y, _roof_half_y(z_min, slope_inset))
    hy_top = min(max_half_y, _roof_half_y(z_max, slope_inset))
    hy_bot = max(hy_bot, hy_top + 0.008)

    rng = random.Random(seed)
    la, lb = [], []
    for u, dz in prof:
        vz = z + dz
        t = (vz - z_min) / z_span
        hy = hy_bot + t * (hy_top - hy_bot)
        jag_lo = (rng.uniform(-0.026, 0.026) + asym_lo) if (jagged_ends and miter_lo) else 0.0
        jag_hi = (rng.uniform(-0.026, 0.026) + asym_hi) if (jagged_ends and miter_hi) else 0.0
        # Keep full vertical dz across the barrel so every gable course solidly overlaps its neighbor;
        # apply subtle burned X-pinch and Y jaggedness at the ragged burned ends only.
        shrink_lo = rng.uniform(0.88, 1.00) if (jagged_ends and miter_lo) else 1.0
        shrink_hi = rng.uniform(0.88, 1.00) if (jagged_ends and miter_hi) else 1.0
        ya = (-hy + jag_lo) if miter_lo else y_lo_bound
        yb = (+hy + jag_hi) if miter_hi else y_hi_bound
        if yb <= ya + 0.015:
            return
        la.append(bm.verts.new((x + u * shrink_lo, ya, vz)))
        lb.append(bm.verts.new((x + u * shrink_hi, yb, vz)))

    fs = []
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((la[i], la[j], lb[j], lb[i]))
        f.material_index = mat_side
        fs.append(f)

    ca = tuple(sum(v.co[ax] for v in la) / n for ax in range(3))
    cb = tuple(sum(v.co[ax] for v in lb) / n for ax in range(3))
    if jagged_ends and miter_lo:
        ca = (ca[0], ca[1] - 0.018, ca[2])
    if jagged_ends and miter_hi:
        cb = (cb[0], cb[1] + 0.018, cb[2])
    fs.extend(_add_fan_cap(bm, la, ca, reverse=False, mat_index=mat_cap_lo))
    fs.extend(_add_fan_cap(bm, lb, cb, reverse=True, mat_index=mat_cap_hi))
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _add_split_gable_log_y(bm, x, z, r, course_idx, openings, max_half_y,
                           slope_inset=0.095, mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER,
                           jagged_ends=False, asym_lo=0.0, asym_hi=0.0, seed=0):
    """Miter-cut gable log along Y, cleanly split or notched only where intersecting attic vents."""
    z_bot = z - r
    z_top = z + r
    stag = _CUT_STAGGER[course_idx % len(_CUT_STAGGER)]

    ops = []
    for op in sorted(openings, key=lambda d: d["u0"]):
        graze = op.get("graze", 0.025)
        if z_top <= op["z0"] + graze or z_bot >= op["z1"] - graze:
            continue
        u0 = op["u0"] + stag
        u1 = op["u1"] - stag
        if z_bot < op["z0"] - 0.012:
            ops.append(("notch_top", u0, u1, op["cut_lo_z"]))
        elif z_top > op["z1"] + 0.012:
            ops.append(("notch_bot", u0, u1, op["cut_hi_z"]))
        else:
            ops.append(("split", u0, u1, None))

    if not ops:
        _add_gable_segment_y(
            bm, x, z, r, -max_half_y, +max_half_y, True, True, max_half_y,
            slope_inset=slope_inset, mat_side=mat_side, mat_cap_lo=mat_cap, mat_cap_hi=mat_cap,
            jagged_ends=jagged_ends, asym_lo=asym_lo, asym_hi=asym_hi, seed=seed,
        )
        return

    kind, u0, u1, z_cut = ops[0]
    _add_gable_segment_y(
        bm, x, z, r, -max_half_y, u0, True, False, max_half_y,
        slope_inset=slope_inset, mat_side=mat_side, mat_cap_lo=mat_cap, mat_cap_hi=_MAT_TIMBER,
        jagged_ends=jagged_ends, asym_lo=asym_lo, asym_hi=0.0, seed=seed,
    )
    if kind == "notch_top":
        _add_gable_segment_y(
            bm, x, z, r, u0, u1, False, False, max_half_y,
            slope_inset=slope_inset, z_clip_hi=z_cut, mat_side=mat_side,
            mat_cap_lo=_MAT_LOG, mat_cap_hi=_MAT_LOG, jagged_ends=False,
        )
    elif kind == "notch_bot":
        _add_gable_segment_y(
            bm, x, z, r, u0, u1, False, False, max_half_y,
            slope_inset=slope_inset, z_clip_lo=z_cut, mat_side=mat_side,
            mat_cap_lo=_MAT_LOG, mat_cap_hi=_MAT_LOG, jagged_ends=False,
        )
    _add_gable_segment_y(
        bm, x, z, r, u1, +max_half_y, False, True, max_half_y,
        slope_inset=slope_inset, mat_side=mat_side, mat_cap_lo=_MAT_TIMBER, mat_cap_hi=mat_cap,
        jagged_ends=jagged_ends, asym_lo=0.0, asym_hi=asym_hi, seed=seed + 17,
    )


def _add_split_log_x(bm, x_start, x_end, y, z, r, course_idx, openings,
                     mat_side, mat_end0, mat_end1):
    """Horizontal log along X, cutting only logs whose cross-section genuinely enters an opening."""
    z_bot = z - r
    z_top = z + r
    stag = _CUT_STAGGER[course_idx % len(_CUT_STAGGER)]

    ops = []
    for op in sorted(openings, key=lambda d: d["u0"]):
        graze_lo = op.get("graze_lo", 0.085)
        graze_hi = op.get("graze_hi", 0.085)
        if z_top <= op["z0"] + graze_lo or z_bot >= op["z1"] - graze_hi:
            continue
        u0 = op["u0"] + stag
        u1 = op["u1"] - stag
        if op.get("split_only"):
            ops.append(("split", u0, u1, None))
        elif z_bot < op["z0"] - 0.015:
            ops.append(("notch_top", u0, u1, op["cut_lo_z"]))
        elif z_top > op["z1"] + 0.015:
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
            _add_log_along_x(bm, u0, u1, y, z, r, mat_side, _MAT_LOG, _MAT_LOG, z_clip_hi=z_cut)
        elif kind == "notch_bot":
            _add_log_along_x(bm, u0, u1, y, z, r, mat_side, _MAT_LOG, _MAT_LOG, z_clip_lo=z_cut)
        cur = u1

    cap0 = mat_end0 if cur == x_start else _MAT_TIMBER
    _add_log_along_x(bm, cur, x_end, y, z, r, mat_side, cap0, mat_end1)


def _add_split_log_y(bm, y_start, y_end, x, z, r, course_idx, openings, mat_side, mat_end0, mat_end1):
    """Horizontal log along Y, cutting only logs whose cross-section genuinely enters an opening."""
    z_bot = z - r
    z_top = z + r
    stag = _CUT_STAGGER[course_idx % len(_CUT_STAGGER)]

    ops = []
    for op in sorted(openings, key=lambda d: d["u0"]):
        graze_lo = op.get("graze_lo", 0.085)
        graze_hi = op.get("graze_hi", 0.085)
        if z_top <= op["z0"] + graze_lo or z_bot >= op["z1"] - graze_hi:
            continue
        u0 = op["u0"] + stag
        u1 = op["u1"] - stag
        if op.get("split_only"):
            ops.append(("split", u0, u1, None))
        elif z_bot < op["z0"] - 0.015:
            ops.append(("notch_top", u0, u1, op["cut_lo_z"]))
        elif z_top > op["z1"] + 0.015:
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
            _add_log_along_y(bm, u0, u1, x, z, r, mat_side, _MAT_LOG, _MAT_LOG, z_clip_hi=z_cut)
        elif kind == "notch_bot":
            _add_log_along_y(bm, u0, u1, x, z, r, mat_side, _MAT_LOG, _MAT_LOG, z_clip_lo=z_cut)
        cur = u1

    cap0 = mat_end0 if cur == y_start else _MAT_TIMBER
    _add_log_along_y(bm, cur, y_end, x, z, r, mat_side, cap0, mat_end1)


def _add_charred_splinter(bm, p0, p1, w0, h0, w1, h1, mat_index=_MAT_CHAR):
    """Standalone snapped charred rafter-foot stub from p0 to p1 with ragged tip (zero ngons)."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    ax = (v1 - v0).normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-4:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = ax.cross(side).normalized()

    s0, u0 = side * (0.5 * w0), up * (0.5 * h0)
    s1, u1 = side * (0.5 * w1), up * (0.5 * h1)

    lo = [
        bm.verts.new(v0 - s0 - u0),
        bm.verts.new(v0 + s0 - u0),
        bm.verts.new(v0 + s0 + u0),
        bm.verts.new(v0 - s0 + u0),
    ]
    hi = [
        bm.verts.new(v1 - s1 - u1 - ax * 0.035),
        bm.verts.new(v1 + s1 - u1 + ax * 0.016),
        bm.verts.new(v1 + s1 + u1 + ax * 0.028),
        bm.verts.new(v1 - s1 + u1 - ax * 0.018),
    ]
    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)


# ==============================================================================
# 1. TWO-COURSE STAGGERED RIVER-COBBLE PLINTH FOUNDATION
# ==============================================================================

def _add_cobble(bm, bot_quad, top_quad, z_bots, z_tops, mat_index=0):
    """Build one organic rounded/split 6-face river cobble (all 12 edges weighted -> zero ngons)."""
    bw = _bw_layer(bm)
    lo = [bm.verts.new((px, py, zb)) for (px, py), zb in zip(bot_quad, z_bots)]
    hi = [bm.verts.new((px, py, zt)) for (px, py), zt in zip(top_quad, z_tops)]

    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)

    # All 12 edges weighted for 1-seg rounded cobble chamfer -> quad+tri only, zero ngons, 44 tris/cobble
    for i in range(4):
        j = (i + 1) % 4
        for a, b in ((hi[i], hi[j]), (lo[i], lo[j]), (lo[i], hi[i])):
            e = bm.edges.get((a, b))
            if e is not None:
                e[bw] = 1.0


def _add_cobble_course_x(bm, x_start, x_end, y_out, y_in, count, z_lo, z_hi, rng,
                         stagger_first=False, gap=0.009, seat_ground=False):
    """Lay one horizontal course of irregular rounded river cobbles along X."""
    if count <= 0 or x_end - x_start < 0.10:
        return
    weights = [rng.uniform(0.76, 1.28) for _ in range(count)]
    if stagger_first and count >= 2:
        # Running-bond stagger: lead with a half-width cobble so joints miss the course below
        weights[0] *= 0.58
        weights[-1] *= 0.72
    wsum = sum(weights)
    span = x_end - x_start

    j_bot = [x_start]
    j_top = [x_start + rng.uniform(-0.008, 0.008)]
    cur = x_start
    for k in range(count - 1):
        cur += span * (weights[k] / wsum)
        j_bot.append(cur)
        j_top.append(cur + rng.uniform(-0.026, 0.026))
    j_bot.append(x_end)
    j_top.append(x_end + rng.uniform(-0.008, 0.008))

    sign_out = -1.0 if y_out < y_in else 1.0
    half_g = 0.5 * gap
    for k in range(count):
        xb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        xb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        xt0 = j_top[k] + (half_g if k > 0 else 0.0)
        xt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)
        if xb1 - xb0 < 0.06 or xt1 - xt0 < 0.06:
            continue

        # Organic per-cobble outer bulge and subtle batter taper
        dy_b = rng.uniform(-0.014, 0.015) * sign_out
        yo_b = y_out + dy_b
        yo_t = yo_b - sign_out * rng.uniform(0.010, 0.022)
        yi_b = y_in
        yi_t = y_in + sign_out * 0.010

        y0_b, y1_b = (yo_b, yi_b) if sign_out < 0 else (yi_b, yo_b)
        y0_t, y1_t = (yo_t, yi_t) if sign_out < 0 else (yi_t, yo_t)

        # Slightly irregular outer-corner twist so cobbles read as natural rounded stones, not boxes
        bot_q = [
            (xb0, y0_b + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0)),
            (xb1, y0_b + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0)),
            (xb1, y1_b + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0)),
            (xb0, y1_b + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0)),
        ]
        top_q = [
            (xt0, y0_t + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0)),
            (xt1, y0_t + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0)),
            (xt1, y1_t + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0)),
            (xt0, y1_t + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0)),
        ]

        if seat_ground:
            z_bots = [0.0, 0.0, 0.0, 0.0]
        else:
            zb_c = z_lo + rng.uniform(-0.003, 0.003)
            z_bots = [zb_c, zb_c, zb_c, zb_c]
        zt_c = z_hi + rng.uniform(-0.007, 0.008)
        z_tops = [zt_c, zt_c, zt_c, zt_c]
        _add_cobble(bm, bot_q, top_q, z_bots, z_tops)


def _add_cobble_course_y(bm, y_start, y_end, x_out, x_in, count, z_lo, z_hi, rng,
                         stagger_first=False, gap=0.009, seat_ground=False):
    """Lay one horizontal course of irregular rounded river cobbles along Y."""
    if count <= 0 or y_end - y_start < 0.10:
        return
    weights = [rng.uniform(0.76, 1.28) for _ in range(count)]
    if stagger_first and count >= 2:
        weights[0] *= 0.58
        weights[-1] *= 0.72
    wsum = sum(weights)
    span = y_end - y_start

    j_bot = [y_start]
    j_top = [y_start + rng.uniform(-0.008, 0.008)]
    cur = y_start
    for k in range(count - 1):
        cur += span * (weights[k] / wsum)
        j_bot.append(cur)
        j_top.append(cur + rng.uniform(-0.026, 0.026))
    j_bot.append(y_end)
    j_top.append(y_end + rng.uniform(-0.008, 0.008))

    sign_out = -1.0 if x_out < x_in else 1.0
    half_g = 0.5 * gap
    for k in range(count):
        yb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        yb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        yt0 = j_top[k] + (half_g if k > 0 else 0.0)
        yt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)
        if yb1 - yb0 < 0.06 or yt1 - yt0 < 0.06:
            continue

        dx_b = rng.uniform(-0.014, 0.015) * sign_out
        xo_b = x_out + dx_b
        xo_t = xo_b - sign_out * rng.uniform(0.010, 0.022)
        xi_b = x_in
        xi_t = x_in + sign_out * 0.010

        x0_b, x1_b = (xo_b, xi_b) if sign_out < 0 else (xi_b, xo_b)
        x0_t, x1_t = (xo_t, xi_t) if sign_out < 0 else (xi_t, xo_t)

        bot_q = [
            (x0_b + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0), yb0),
            (x1_b + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0), yb0),
            (x1_b + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0), yb1),
            (x0_b + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0), yb1),
        ]
        top_q = [
            (x0_t + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0), yt0),
            (x1_t + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0), yt0),
            (x1_t + (rng.uniform(-0.006, 0.006) if sign_out > 0 else 0.0), yt1),
            (x0_t + (rng.uniform(-0.006, 0.006) if sign_out < 0 else 0.0), yt1),
        ]

        if seat_ground:
            z_bots = [0.0, 0.0, 0.0, 0.0]
        else:
            zb_c = z_lo + rng.uniform(-0.003, 0.003)
            z_bots = [zb_c, zb_c, zb_c, zb_c]
        zt_c = z_hi + rng.uniform(-0.007, 0.008)
        z_tops = [zt_c, zt_c, zt_c, zt_c]
        _add_cobble(bm, bot_q, top_q, z_bots, z_tops)


def _build_foundation(col):
    """Build 2 staggered running-bond river-cobble courses seated strictly at Z=0.000 + recessed core."""
    rng = random.Random(8417)
    bm = bmesh.new()

    fx0 = FOUND_X0
    fx1 = FOUND_X1 + 0.040  # matches front.png/back.png stone plinth right edge (+3.05 m)
    fy = FOUND_HALF_Y
    wall_t = 0.36           # cobble stone depth inward from outer plinth edge
    gap = 0.010
    corner_clear = wall_t + 0.016

    # --- Course 0 (bottom, Z=0.000..~0.132): Front & Back own corners; Left & Right fit inside ---
    # Front (-Y): ~11 cobbles left of doorway + ~3 cobbles right of doorway (14 cobbles total)
    _add_cobble_course_x(
        bm, fx0, DOOR_X0 - 0.03, -fy, -fy + wall_t, count=11,
        z_lo=0.0, z_hi=0.132, rng=rng, stagger_first=False, gap=gap, seat_ground=True,
    )
    _add_cobble_course_x(
        bm, DOOR_X1 + 0.03, fx1, -fy, -fy + wall_t, count=3,
        z_lo=0.0, z_hi=0.132, rng=rng, stagger_first=False, gap=gap, seat_ground=True,
    )
    # Back (+Y): 16 cobbles full width
    _add_cobble_course_x(
        bm, fx0, fx1, +fy, +fy - wall_t, count=16,
        z_lo=0.0, z_hi=0.132, rng=rng, stagger_first=False, gap=gap, seat_ground=True,
    )
    # Left (-X) & Right (+X): 8 inner cobbles (+ 2 corner faces = 10 visible across each gable!)
    _add_cobble_course_y(
        bm, -fy + corner_clear, +fy - corner_clear, fx0, fx0 + wall_t, count=8,
        z_lo=0.0, z_hi=0.130, rng=rng, stagger_first=False, gap=gap, seat_ground=True,
    )
    _add_cobble_course_y(
        bm, -fy + corner_clear, +fy - corner_clear, fx1, fx1 - wall_t, count=8,
        z_lo=0.0, z_hi=0.130, rng=rng, stagger_first=False, gap=gap, seat_ground=True,
    )

    # --- Course 1 (top, Z=0.120..~0.252, battered inward 14 mm): Left & Right own corners (running bond!) ---
    fx0_1 = fx0 + 0.014
    fx1_1 = fx1 - 0.014
    fy_1 = fy - 0.014
    # Left (-X) & Right (+X): 10 cobbles full depth, joints staggered from Course 0
    _add_cobble_course_y(
        bm, -fy_1, +fy_1, fx0_1, fx0_1 + wall_t, count=10,
        z_lo=0.118, z_hi=FOUND_Z_TOP + 0.002, rng=rng, stagger_first=True, gap=gap, seat_ground=False,
    )
    _add_cobble_course_y(
        bm, -fy_1, +fy_1, fx1_1, fx1_1 - wall_t, count=10,
        z_lo=0.118, z_hi=FOUND_Z_TOP + 0.002, rng=rng, stagger_first=True, gap=gap, seat_ground=False,
    )
    # Front (-Y): 10 left + 2 right (+ 2 corner faces = 14 visible along front, joints staggered!)
    _add_cobble_course_x(
        bm, fx0_1 + corner_clear, DOOR_X0 - 0.03, -fy_1, -fy_1 + wall_t, count=10,
        z_lo=0.120, z_hi=FOUND_Z_TOP + 0.002, rng=rng, stagger_first=True, gap=gap, seat_ground=False,
    )
    _add_cobble_course_x(
        bm, DOOR_X1 + 0.03, fx1_1 - corner_clear, -fy_1, -fy_1 + wall_t, count=2,
        z_lo=0.120, z_hi=FOUND_Z_TOP + 0.002, rng=rng, stagger_first=True, gap=gap, seat_ground=False,
    )
    # Back (+Y): 14 inner cobbles (+ 2 corner faces = 16 visible along back, joints staggered!)
    _add_cobble_course_x(
        bm, fx0_1 + corner_clear, fx1_1 - corner_clear, +fy_1, +fy_1 - wall_t, count=14,
        z_lo=0.120, z_hi=FOUND_Z_TOP + 0.002, rng=rng, stagger_first=True, gap=gap, seat_ground=False,
    )

    # Recessed dark rubble mortar backing core raised strictly to Z_BOT = 0.006 m (zero coplanar ground faces!)
    # and distinct Z tops well below cobble tops (0.212..0.226 < 0.250), tying every cobble solidly together.
    def add_core(x0, x1, y0, y1, z_lo, z_hi):
        box(bm, (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z_lo + z_hi)), (x1 - x0, y1 - y0, z_hi - z_lo), mat_index=0)

    add_core(fx0 + 0.08, DOOR_X0 - 0.02, -fy + 0.07, -1.36, 0.006, 0.186)
    add_core(DOOR_X0 - 0.01, DOOR_X1 + 0.01, -1.60, -1.36, 0.008, 0.198)
    add_core(DOOR_X1 + 0.02, fx1 - 0.08, -fy + 0.07, -1.36, 0.007, 0.190)
    add_core(fx0 + 0.08, fx1 - 0.08, +1.36, +fy - 0.07, 0.009, 0.188)
    add_core(fx0 + 0.08, WALL_X_LEFT + 0.20, -1.34, +1.34, 0.010, 0.184)
    add_core(WALL_X_RIGHT - 0.20, fx1 - 0.08, -1.34, +1.34, 0.011, 0.192)

    obj = obj_from_bm("BI2_walls_foundation", bm, col, materials=[M("stone")])
    # Generous 1-seg rounded river-cobble bevel (22 mm chamfer, smooth-shaded Weighted Normal, 0 ngons)
    add_bevel(obj, width=0.022, segments=1, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=45)
    return obj


# ==============================================================================
# 2. HORIZONTAL ROUND-LOG WALLS, UPPER PLATES, INTACT +X GABLE & COLLAPSED -X GABLE
# ==============================================================================

def _build_logs(col):
    """Build 10 notched horizontal log courses, under-eave plates, intact +X gable & burned -X gable."""
    bm = bmesh.new()

    fb_zs = [_FB_Z0] + [_FB_Z1 + (k - 1) * _FB_STEP for k in range(1, WALL_COURSES)]
    lr_zs = [z + 0.5 * _FB_STEP for z in fb_zs]

    # Opening cutouts: graze_lo/graze_hi = 0.112 prevents slicing logs whose center sits outside
    # the opening (eliminating bright/floating middle stubs directly above/below windows!).
    front_openings = [
        {
            # Lowered front doorway (DOOR_OPEN_X0=0.86..DOOR_OPEN_X1=1.58, Z=0.25..1.66, frame top 1.84).
            # Splits k=0..6 cleanly; k=7 (1.722..1.956) runs 100% continuous above lintel under Z=1.985 eaves!
            "u0": DOOR_OPEN_X0 - 0.045,
            "u1": DOOR_OPEN_X1 + 0.045,
            "z0": DOOR_Z0,
            "z1": DOOR_OPEN_Z1,
            "graze_lo": 0.020,
            "graze_hi": 0.060,
            "split_only": True,
        },
        {
            # Front broken window: k=2 (center 0.767) & k=6 (center 1.625) stay continuous uncut!
            "u0": WIN_F_X0 + 0.035,
            "u1": WIN_F_X1 - 0.035,
            "z0": WIN_F_Z0,
            "z1": WIN_F_Z1,
            "graze_lo": 0.112,
            "graze_hi": 0.112,
            "cut_lo_z": WIN_F_Z0 + 0.022,
            "cut_hi_z": WIN_F_Z1 - 0.022,
        },
    ]
    back_openings = [
        {
            # Back broken window: k=2 (center 0.767) & k=6 (center 1.625) stay continuous uncut!
            "u0": WIN_B_X0 + 0.035,
            "u1": WIN_B_X1 - 0.035,
            "z0": WIN_B_Z0,
            "z1": WIN_B_Z1,
            "graze_lo": 0.112,
            "graze_hi": 0.112,
            "cut_lo_z": WIN_B_Z0 + 0.022,
            "cut_hi_z": WIN_B_Z1 - 0.022,
        },
    ]
    right_openings = [
        {
            # Right gable window: k=6 (center 1.732, bottom 1.619) stays 100% continuous uncut!
            "u0": WIN_R_Y0 + 0.035,
            "u1": WIN_R_Y1 - 0.035,
            "z0": WIN_R_Z0,
            "z1": WIN_R_Z1,
            "graze_lo": 0.085,
            "graze_hi": 0.085,
            "cut_lo_z": WIN_R_Z0 + 0.024,
            "cut_hi_z": WIN_R_Z1 - 0.022,
        },
    ]
    left_openings = [
        {
            # Left gable window: cuts only courses intersecting [0.80..1.56]
            "u0": WIN_L_Y0 + 0.035,
            "u1": WIN_L_Y1 - 0.035,
            "z0": WIN_L_Z0,
            "z1": WIN_L_Z1,
            "graze_lo": 0.085,
            "graze_hi": 0.085,
            "cut_lo_z": WIN_L_Z0 + 0.024,
            "cut_hi_z": WIN_L_Z1 - 0.022,
        },
    ]
    right_vent_openings = [
        {
            "u0": VENT_R_Y0 + 0.005,
            "u1": VENT_R_Y1 - 0.005,
            "z0": VENT_R_Z0,
            "z1": VENT_R_Z1,
            "graze": 0.025,
            "cut_lo_z": VENT_R_Z0 + 0.006,
            "cut_hi_z": VENT_R_Z1 - 0.006,
        },
    ]
    left_vent_openings = [
        {
            "u0": _VENT_L_Y0 + 0.005,
            "u1": _VENT_L_Y1 - 0.005,
            "z0": _VENT_L_Z0,
            "z1": _VENT_L_Z1,
            "graze": 0.025,
            "cut_lo_z": _VENT_L_Z0 + 0.006,
            "cut_hi_z": _VENT_L_Z1 - 0.006,
        },
    ]

    # 1. Front (-Y) and Back (+Y) long walls: 10 horizontal notched courses (k=0..9)
    for k in range(WALL_COURSES):
        z = fb_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _FB_R_MULT[k]
        xf0 = WALL_X_LEFT - LOG_PROTRUDE_X + 0.015 + _PROTRUDE_X_L[k]
        xf1 = WALL_X_RIGHT + LOG_PROTRUDE_X + 0.040 + _PROTRUDE_X_R[k]
        xb0 = WALL_X_LEFT - LOG_PROTRUDE_X + 0.015 - _PROTRUDE_X_L[k]
        xb1 = WALL_X_RIGHT + LOG_PROTRUDE_X + 0.040 - _PROTRUDE_X_R[k]

        _add_split_log_x(
            bm, xf0, xf1, -WALL_HALF_Y, z, r, k, front_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )
        _add_split_log_x(
            bm, xb0, xb1, +WALL_HALF_Y, z, r, k, back_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )

    # 1b. Upper wall plates k=10 (resting directly on k=9) & k=11 (under intact right roof):
    # All log shafts stay strictly on M("log") so vertex-color charring blends smoothly without seams.
    z_u10 = fb_zs[-1] + _FB_STEP          # 2.482 m (r=0.110 -> top 2.592 m)
    r_u10 = 0.110
    z_u11 = WALL_UPPER_Z - 0.106          # 2.674 m (inner top = 2.780 = WALL_UPPER_Z)
    r_u11 = 0.106
    for sy, x_step0_end, x10_r, x11_r, x_end_off, seed_base in (
        (-1.0, -1.65, 0.54, 0.76, 0.028, 310),
        (+1.0, -1.69, 0.56, 0.78, 0.022, 340),
    ):
        yw = sy * WALL_HALF_Y
        c10 = (ROOF_RIDGE_Z - 0.068) - (z_u10 + ROOF_SLOPE * WALL_HALF_Y)
        c11 = (ROOF_RIDGE_Z - 0.068) - (z_u11 + ROOF_SLOPE * WALL_HALF_Y)
        hp10 = ((sy * ROOF_SLOPE, 1.0, c10),)
        hp11 = ((sy * ROOF_SLOPE, 1.0, c11),)

        # Left upper wall plate resting directly on k=9 from left gable X=-3.08 to burned break -1.66
        _add_broken_log_x(
            bm, WALL_X_LEFT - 0.014, x_step0_end, yw, z_u10, r_u10,
            break_end="hi", seed=seed_base + 1, mat_body=_MAT_LOG, mat_other_cap=_MAT_TIMBER,
            break_len=0.26, halfplanes=hp10,
        )
        # Fire-eaten lower center rim resting directly on k=9 across the central breach (M("log"))
        _add_broken_log_x(
            bm, x_step0_end - 0.08, x10_r + 0.06, yw, z_u10 - 0.044, 0.098,
            break_end="both", seed=seed_base + 3, mat_body=_MAT_LOG, mat_other_cap=_MAT_TIMBER,
            break_len=0.22,
        )
        # Intact right under-eave plate k=10 (X=+0.54..+2.77)
        _add_broken_log_x(
            bm, x10_r, WALL_X_RIGHT + x_end_off, yw, z_u10, r_u10,
            break_end="lo", seed=seed_base + 5, mat_body=_MAT_LOG, mat_other_cap=_MAT_TIMBER,
            break_len=0.20, halfplanes=hp10,
        )
        # Intact right bevel-hewn upper eave plate k=11 (X=+0.76..+2.76, inner top=WALL_UPPER_Z=2.780)
        _add_broken_log_x(
            bm, x11_r, WALL_X_RIGHT + x_end_off - 0.008, yw, z_u11, r_u11,
            break_end="lo", seed=seed_base + 9, mat_body=_MAT_LOG, mat_other_cap=_MAT_TIMBER,
            break_len=0.18, halfplanes=hp11,
        )

    # 1c. Standalone snapped charred rafter-foot stubs seated solidly on the burned front/back wall rim
    # (M("char_wood") strictly on these standalone snapped stubs, leaning inward inside the 48-deg roof).
    for sy, stubs in (
        (-1.0, ((-1.50, 2.94, 0.110, 0.055), (-1.03, 2.72, 0.105, 0.052))),
        (+1.0, ((-1.55, 2.92, 0.110, 0.055), (-1.07, 2.73, 0.105, 0.052))),
    ):
        for sx_c, z_peak, w_base, w_top in stubs:
            z_base = 2.400
            y_base = sy * (WALL_HALF_Y - 0.04)
            y_peak = sy * (_roof_half_y(z_peak, inset=0.15) - 0.05)
            _add_charred_splinter(
                bm, (sx_c, y_base, z_base), (sx_c + 0.010, y_peak, z_peak),
                w_base, 0.080, w_top, 0.045, mat_index=_MAT_CHAR,
            )

    # 2. Left (-X) and Right (+X) gable walls: bottom sleeper + 9 half-course-staggered courses (k=0..8)
    _add_log_along_y(
        bm, -1.856, +1.852, WALL_X_LEFT, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.012,
    )
    _add_log_along_y(
        bm, -1.852, +1.856, WALL_X_RIGHT, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.012,
    )

    for k in range(WALL_COURSES - 1):
        z = lr_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _LR_R_MULT[k]
        hy_l0 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_B[k]
        hy_l1 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_A[k]
        hy_r0 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_A[k]
        hy_r1 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_B[k]

        _add_split_log_y(
            bm, -hy_l0, +hy_l1, WALL_X_LEFT, z, r, k, left_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )
        _add_split_log_y(
            bm, -hy_r0, +hy_r1, WALL_X_RIGHT, z, r, k, right_openings,
            _MAT_LOG, _MAT_END, _MAT_END,
        )

    # 3. Intact Right (+X) triangular round-log gable (самцовый фронтон, g=0..8 + apex g=9)
    gable_base_z = lr_zs[WALL_COURSES - 2] + _FB_STEP  # 2.378 m
    for g, r_mult in enumerate(_GABLE_R_MULT):
        gz = gable_base_z + g * COURSE_STEP
        gr = LOG_R * r_mult
        inset = 0.095 if (g % 2 == 0) else 0.104
        _add_split_gable_log_y(
            bm, WALL_X_RIGHT, gz, gr, g, right_vent_openings, max_half_y=1.84,
            slope_inset=inset, mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER, jagged_ends=False,
        )
    apex_r = 0.100
    apex_z = ROOF_RIDGE_Z - 0.100 - apex_r  # 4.340 -> top 4.440 m
    _add_gable_segment_y(
        bm, WALL_X_RIGHT, apex_z, apex_r, -1.84, +1.84, True, True, 1.84,
        slope_inset=0.104, mat_side=_MAT_LOG, mat_cap_lo=_MAT_TIMBER, mat_cap_hi=_MAT_TIMBER,
    )

    # 4. Clean, physical collapsed Left (-X) triangular round-log gable (peaking raggedly near Z=3.94 m)
    # Stepped/jagged tapered burned horizontal log courses g=0..7, all strictly on M("log") for smooth
    # vertex charring, cleanly pierced by the unobstructed left attic vent (Y=-0.16..+0.16, Z=3.06..3.46),
    # with ZERO midair cantilevered inner logs and ZERO vertical plank spikes!
    left_gable_asymmetry = (
        # (extra_inset, asym_lo, asym_hi) — asymmetric burned-down ragged triangular silhouette
        (0.00, +0.02, -0.02),  # g=0 (z=2.378)
        (0.01, -0.03, +0.01),  # g=1 (z=2.596)
        (0.02, +0.04, -0.03),  # g=2 (z=2.814)
        (0.03, -0.02, +0.03),  # g=3 (z=3.032, notched for vent sill Z=3.06)
        (0.04, +0.03, -0.04),  # g=4 (z=3.250, split for open vent hole)
        (0.05, -0.04, +0.02),  # g=5 (z=3.468, notched for vent header Z=3.46)
        (0.09, +0.06, -0.09),  # g=6 (z=3.686, ragged narrowed shoulder)
    )
    for g, (ex_in, alo, ahi) in enumerate(left_gable_asymmetry):
        gz = gable_base_z + g * _FB_STEP
        gr = LOG_R * _GABLE_R_MULT[g] * (0.96 if g == 6 else 1.0)
        inset = (0.115 if (g % 2 == 0) else 0.124) + ex_in
        _add_split_gable_log_y(
            bm, WALL_X_LEFT, gz, gr, g, left_vent_openings, max_half_y=1.78,
            slope_inset=inset, mat_side=_MAT_LOG, mat_cap=_MAT_TIMBER,
            jagged_ends=True, asym_lo=alo, asym_hi=ahi, seed=500 + g * 13,
        )

    # Ragged tapered burned apex crown log (g=7, Z=3.75..3.94 m) — genuine round log peaking cleanly near 3.94 m!
    crown_r = 0.094
    crown_z = 3.842  # bot = 3.748 (overlaps g=6 top 3.776 by 28 mm!), top = 3.936 m
    _add_gable_segment_y(
        bm, WALL_X_LEFT, crown_z, crown_r, -1.78, +1.78, True, True, 1.78,
        slope_inset=0.31, mat_side=_MAT_LOG, mat_cap_lo=_MAT_TIMBER, mat_cap_hi=_MAT_TIMBER,
        jagged_ends=True, asym_lo=+0.05, asym_hi=-0.10, seed=599,
    )

    mats = [M("log"), M("log_end"), M("timber"), M("char_wood")]
    obj = obj_from_bm("BI2_walls_logs", bm, col, materials=mats)
    add_bevel(obj, width=0.008, segments=2, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=42)
    return obj


def build(sc, col):
    _build_foundation(col)
    _build_logs(col)
