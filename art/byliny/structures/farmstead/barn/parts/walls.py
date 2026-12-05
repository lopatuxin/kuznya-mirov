# Walls of the Byliny farmstead wooden barn ("амбар хутора", Разорённый хутор):
# - 2 staggered running-bond courses of irregular beveled river cobbles (Z=0.000..FOUND_Z_TOP=0.280)
#   plus recessed rubble footing core (bottom Z=0.006, zero coplanar ground faces), stopping cleanly
#   at the wide +X barn doorway jambs (|Y| >= 1.18 m) so openings' threshold sill sits on Z=0.000
# - 9 exterior courses of notched round horizontal logs (сруб в обло, 12-seg cylinders, 1-seg bevel
#   on protruding log_end rims) with half-course stagger on -X/+X gable walls + bottom sleeper logs:
#   solid windowless -Y and +Y long walls, solid -X gable lower wall, +X gable lower wall cleanly
#   split around the wide double barn doorway with dark M("timber") cut caps
# - 2 under-eave upper wall plate courses (Z=2.34..WALL_UPPER_Z=2.74) bevel-clipped cleanly inside
#   the 44-deg roof underside (margin 0.145 m -> zero coplanar overlaps with roof sheathing); intact
#   on back (+Y), cleanly split around the front eave fire breach (X=+1.04..+1.90) on front (-Y)
# - Vertical weathered plank upper gable triangles (Z=2.44..4.58) framed by a horizontal tie-beam
#   at Z=2.34..2.46 on both -X (solid) and +X (compact square hayloft hatch cutout LOFT_Y0..LOFT_Y1,
#   LOFT_Z0..LOFT_Z1) with solid dark inner timber backing & horizontal nailing cleats

import math
import random
import bmesh


# Horizontal log course heights:
# Front/Back (-Y/+Y) on whole courses k=0..8; Left/Right (-X/+X) staggered +0.5*COURSE_STEP
# plus bottom sleeper half-log (подкатное бревно) seated on FOUND_Z_TOP.
_FB_Z0 = 0.400
_FB_Z1 = 0.632
_PODKAT_Z = 0.324
_UPPER_Z9 = 2.420
_UPPER_Z10 = 2.615
_LOG_SEGS = 12

# Alternating deterministic radius multipliers (+-3.0%) keeping >=12 mm notch overlap at every seam.
_FB_R_MULT = (1.000, 1.015, 0.982, 1.028, 0.978, 1.024, 0.985, 1.018, 1.000)
_LR_R_MULT = (0.985, 1.020, 0.982, 1.026, 0.978, 1.022, 0.986, 1.020, 1.000)

# Deterministic corner end-length offsets (+-0.018 m along X, +-0.015 m along Y)
# so adjacent protruding log end caps never lie in the same plane.
_PROTRUDE_X_A = (-0.016, 0.014, -0.008, 0.018, -0.014, 0.008, -0.018, 0.012, -0.006)
_PROTRUDE_X_B = (0.012, -0.014, 0.018, -0.008, 0.016, -0.018, 0.010, -0.012, 0.014)
_PROTRUDE_Y_A = (-0.012, 0.014, -0.007, 0.011, -0.015, 0.006, -0.010, 0.013, -0.005)
_PROTRUDE_Y_B = (0.010, -0.013, 0.015, -0.006, 0.012, -0.014, 0.008, -0.011, 0.012)

# Per-course cut-plane stagger (>=4 mm between neighbors) at the +X doorway opening.
_CUT_STAGGER = (-0.008, 0.006, -0.004, 0.009, -0.009, 0.004, -0.006, 0.008, 0.000)

# Front (-Y) eave fire breach split span for upper plate logs _UPPER_Z9 / _UPPER_Z10
_FRONT_BREACH_X0 = 1.040
_FRONT_BREACH_X1 = 1.900

# Cobblestone plinth doorway stop (|Y| >= 1.18 m cleanly outside doorway sill, supporting jambs)
_PLINTH_DOOR_Y = 1.180

# Gable geometry constants
_GABLE_TIE_Z0 = 2.340
_GABLE_TIE_Z1 = 2.460
_GABLE_HALF_Y = 2.160
_GABLE_SLOPE_PEAK = 4.585     # ROOF_RIDGE_Z - 0.095 -> gable top ~4.585 m cleanly inside roof
_GABLE_BACK_PEAK = 4.565      # inner backing tucked 20 mm lower under roof slope
_PLANK_X_IN = 3.185           # inner face of vertical gable planks
_PLANK_THICK = 0.036          # base thickness (36..42 mm with jitter)
_PLANK_GAP = 0.008            # crisp 8 mm vertical board seam

# Material slot indices
_MAT_LOG = 0
_MAT_END = 1
_MAT_TIMBER = 2

_GMAT_PLANK = 0
_GMAT_TIMBER = 1


def _bw_layer(bm):
    return bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")


def _mark_ring_bevel(bm, ring_verts, weight=1.0):
    bw = _bw_layer(bm)
    n = len(ring_verts)
    for i in range(n):
        e = bm.edges.get((ring_verts[i], ring_verts[(i + 1) % n]))
        if e is not None:
            e[bw] = weight


def _clip_poly_halfplane(pts, a, b, c):
    """Clip a 2D convex polygon [(u, z), ...] to keep a*u + b*z <= c."""
    def inside(p):
        return a * p[0] + b * p[1] <= c + 1e-9

    out = []
    n = len(pts)
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        i0, i1 = inside(p0), inside(p1)
        if i0:
            out.append(p0)
        if i0 != i1:
            d0 = a * p0[0] + b * p0[1] - c
            d1 = a * p1[0] + b * p1[1] - c
            denom = d0 - d1
            t = d0 / denom if abs(denom) > 1e-12 else 0.0
            out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))

    dedup = []
    for p in out:
        if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 1e-4:
            dedup.append(p)
    if len(dedup) > 1 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) <= 1e-4:
        dedup.pop()
    return dedup


def _circle_profile(r, segments=_LOG_SEGS, dz_lo=None, dz_hi=None, extra_planes=()):
    """CCW 2D cross-section [(u, dz), ...] of a circle optionally clipped by half-planes."""
    pts = [
        (r * math.cos(2.0 * math.pi * i / segments), r * math.sin(2.0 * math.pi * i / segments))
        for i in range(segments)
    ]
    if dz_lo is not None:
        pts = _clip_poly_halfplane(pts, 0.0, -1.0, -dz_lo)
    if dz_hi is not None:
        pts = _clip_poly_halfplane(pts, 0.0, 1.0, dz_hi)
    for a, b, c in extra_planes:
        pts = _clip_poly_halfplane(pts, a, b, c)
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
                     z_clip_lo=None, z_clip_hi=None, roof_clip=None,
                     bevel_cap0=None, bevel_cap1=None):
    """Build a horizontal round (or clipped/beveled) log along X with zero ngons.
    roof_clip: (side_sign, margin) clips z + ROOF_SLOPE*|y| <= ROOF_RIDGE_Z - margin."""
    if x1 - x0 < 0.02:
        return
    dz_lo = (z_clip_lo - z) if z_clip_lo is not None else None
    dz_hi = (z_clip_hi - z) if z_clip_hi is not None else None
    extra = []
    if roof_clip is not None:
        side_sign, margin = roof_clip
        rhs = (ROOF_RIDGE_Z - margin) - z - ROOF_SLOPE * abs(y)
        extra.append((side_sign * ROOF_SLOPE, 1.0, rhs))

    prof = _circle_profile(r, _LOG_SEGS, dz_lo=dz_lo, dz_hi=dz_hi, extra_planes=extra)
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


def _add_cobble(bm, bot_quad, top_quad, z_bots, z_tops, mat_index=0):
    """Build one irregular 6-face river cobble block with all 12 edges beveled (zero ngons)."""
    bw = _bw_layer(bm)
    lo = [bm.verts.new((px, py, zb)) for (px, py), zb in zip(bot_quad, z_bots)]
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

    for i in range(4):
        j = (i + 1) % 4
        for a, b in ((hi[i], hi[j]), (lo[i], lo[j]), (lo[i], hi[i])):
            e = bm.edges.get((a, b))
            if e is not None:
                e[bw] = 1.0


def _cobble_splits(u_start, u_end, count, stagger, rng):
    """Generate irregular stone seam positions along [u_start, u_end], staggered for running bond."""
    weights = [rng.uniform(0.68, 1.38) for _ in range(count)]
    if stagger and count >= 2:
        weights[0] *= 0.58
        weights[-1] *= 0.58
    wsum = sum(weights)
    span = u_end - u_start
    j_bot = [u_start]
    j_top = [u_start + rng.uniform(-0.012, 0.012)]
    cur = u_start
    for k in range(count - 1):
        cur += span * (weights[k] / wsum)
        j_bot.append(cur)
        j_top.append(cur + rng.uniform(-0.032, 0.032))
    j_bot.append(u_end)
    j_top.append(u_end + rng.uniform(-0.012, 0.012))
    return j_bot, j_top


def _add_cobble_row_x(bm, x_start, x_end, y_out, y_in, count, z_lo, z_hi, flat_ground, stagger, rng, gap=0.011):
    """Lay one horizontal course of irregular rounded river cobbles along X."""
    j_bot, j_top = _cobble_splits(x_start, x_end, count, stagger, rng)
    sign_out = -1.0 if y_out < y_in else 1.0
    half_g = 0.5 * gap

    for k in range(count):
        xb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        xb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        xt0 = j_top[k] + (half_g if k > 0 else 0.0)
        xt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)

        dy_stone = rng.uniform(-0.016, 0.016) * sign_out
        yo_b = y_out + dy_stone
        yo_t = yo_b - sign_out * rng.uniform(0.012, 0.028)
        yi_b = y_in
        yi_t = y_in + sign_out * 0.012

        y0_b, y1_b = (yo_b, yi_b) if sign_out < 0 else (yi_b, yo_b)
        y0_t, y1_t = (yo_t, yi_t) if sign_out < 0 else (yi_t, yo_t)

        bot_q = [(xb0, y0_b), (xb1, y0_b), (xb1, y1_b), (xb0, y1_b)]
        top_q = [(xt0, y0_t), (xt1, y0_t), (xt1, y1_t), (xt0, y1_t)]
        if flat_ground:
            z_bots = [0.0, 0.0, 0.0, 0.0]
        else:
            zb_base = z_lo + rng.uniform(-0.004, 0.004)
            z_bots = [zb_base + rng.uniform(-0.002, 0.002) for _ in range(4)]
        zt_base = z_hi + rng.uniform(-0.008, 0.009)
        z_tops = [zt_base + rng.uniform(-0.006, 0.006) for _ in range(4)]
        _add_cobble(bm, bot_q, top_q, z_bots, z_tops)


def _add_cobble_row_y(bm, y_start, y_end, x_out, x_in, count, z_lo, z_hi, flat_ground, stagger, rng, gap=0.011):
    """Lay one horizontal course of irregular rounded river cobbles along Y."""
    j_bot, j_top = _cobble_splits(y_start, y_end, count, stagger, rng)
    sign_out = -1.0 if x_out < x_in else 1.0
    half_g = 0.5 * gap

    for k in range(count):
        yb0 = j_bot[k] + (half_g if k > 0 else 0.0)
        yb1 = j_bot[k + 1] - (half_g if k < count - 1 else 0.0)
        yt0 = j_top[k] + (half_g if k > 0 else 0.0)
        yt1 = j_top[k + 1] - (half_g if k < count - 1 else 0.0)

        dx_stone = rng.uniform(-0.016, 0.016) * sign_out
        xo_b = x_out + dx_stone
        xo_t = xo_b - sign_out * rng.uniform(0.012, 0.028)
        xi_b = x_in
        xi_t = x_in + sign_out * 0.012

        x0_b, x1_b = (xo_b, xi_b) if sign_out < 0 else (xi_b, xo_b)
        x0_t, x1_t = (xo_t, xi_t) if sign_out < 0 else (xi_t, xo_t)

        bot_q = [(x0_b, yb0), (x1_b, yb0), (x1_b, yb1), (x0_b, yb1)]
        top_q = [(x0_t, yt0), (x1_t, yt0), (x1_t, yt1), (x0_t, yt1)]
        if flat_ground:
            z_bots = [0.0, 0.0, 0.0, 0.0]
        else:
            zb_base = z_lo + rng.uniform(-0.004, 0.004)
            z_bots = [zb_base + rng.uniform(-0.002, 0.002) for _ in range(4)]
        zt_base = z_hi + rng.uniform(-0.008, 0.009)
        z_tops = [zt_base + rng.uniform(-0.006, 0.006) for _ in range(4)]
        _add_cobble(bm, bot_q, top_q, z_bots, z_tops)


def _add_corner_cobble(bm, x_out, x_in, y_out, y_in, z_lo, z_hi, flat_ground, rng):
    """Build one interlocking corner river-cobble quoin stone."""
    sx = -1.0 if x_out < x_in else 1.0
    sy = -1.0 if y_out < y_in else 1.0
    xo_b = x_out + sx * rng.uniform(-0.005, 0.009)
    yo_b = y_out + sy * rng.uniform(-0.005, 0.009)
    xo_t = xo_b - sx * rng.uniform(0.014, 0.024)
    yo_t = yo_b - sy * rng.uniform(0.014, 0.024)
    xi_t = x_in + sx * 0.012
    yi_t = y_in + sy * 0.012

    x0_b, x1_b = (xo_b, x_in) if sx < 0 else (x_in, xo_b)
    y0_b, y1_b = (yo_b, y_in) if sy < 0 else (y_in, yo_b)
    x0_t, x1_t = (xo_t, xi_t) if sx < 0 else (xi_t, xo_t)
    y0_t, y1_t = (yo_t, yi_t) if sy < 0 else (yi_t, yo_t)

    bot_q = [(x0_b, y0_b), (x1_b, y0_b), (x1_b, y1_b), (x0_b, y1_b)]
    top_q = [(x0_t, y0_t), (x1_t, y0_t), (x1_t, y1_t), (x0_t, y1_t)]
    if flat_ground:
        z_bots = [0.0, 0.0, 0.0, 0.0]
    else:
        zb_base = z_lo + rng.uniform(-0.003, 0.003)
        z_bots = [zb_base + rng.uniform(-0.002, 0.002) for _ in range(4)]
    zt_base = z_hi + rng.uniform(-0.004, 0.008)
    z_tops = [zt_base + rng.uniform(-0.004, 0.004) for _ in range(4)]
    _add_cobble(bm, bot_q, top_q, z_bots, z_tops)


def _build_foundation(col):
    """Build 2 staggered courses of irregular river cobbles + recessed rubble footing core,
    stopping cleanly at the +X doorway jambs (|Y| >= 1.18 m) so doorway sill sits on Z=0.000."""
    rng = random.Random(7321)
    bm = bmesh.new()

    fx = FOUND_HALF_X
    fy = FOUND_HALF_Y
    wall_t = 0.44
    gap = 0.011

    # Course 0 (bottom, Z=0.000..~0.148) & Course 1 (upper, staggered running bond, Z=~0.126..0.280)
    # Course 1 sits slightly inset horizontally (~12 mm) for natural stone plinth batter and embeds
    # 12-22 mm into Course 0 tops (strictly distinct Z planes -> zero coplanar overlaps, zero floating).
    courses = [
        # (z_lo, z_hi, flat_ground, stagger, inset_xy, corner_w, corner_d)
        (0.000, 0.148, True, False, 0.000, 0.44, 0.36),
        (0.126, FOUND_Z_TOP, False, True, 0.014, 0.34, 0.46),
    ]

    for z_lo, z_hi, flat_g, stagger, inset, cw, cd in courses:
        fx_c = fx - inset
        fy_c = fy - inset

        # 4 alternating interlocking corner cobbles
        _add_corner_cobble(bm, -fx_c, -fx_c + cw, -fy_c, -fy_c + cd, z_lo, z_hi, flat_g, rng)
        _add_corner_cobble(bm, +fx_c, +fx_c - cw, -fy_c, -fy_c + cd, z_lo, z_hi, flat_g, rng)
        _add_corner_cobble(bm, -fx_c, -fx_c + cw, +fy_c, +fy_c - cd, z_lo, z_hi, flat_g, rng)
        _add_corner_cobble(bm, +fx_c, +fx_c - cw, +fy_c, +fy_c - cd, z_lo, z_hi, flat_g, rng)

        # Front (-Y) and Back (+Y) long walls: 15 cobbles + 2 corners = 17 cobbles per course
        _add_cobble_row_x(
            bm, -fx_c + cw + gap, +fx_c - cw - gap, -fy_c, -fy_c + wall_t,
            count=15, z_lo=z_lo, z_hi=z_hi, flat_ground=flat_g, stagger=stagger, rng=rng, gap=gap,
        )
        _add_cobble_row_x(
            bm, -fx_c + cw + gap, +fx_c - cw - gap, +fy_c, +fy_c - wall_t,
            count=15, z_lo=z_lo, z_hi=z_hi, flat_ground=flat_g, stagger=stagger, rng=rng, gap=gap,
        )

        # Left (-X) solid gable wall: 9 cobbles + 2 corners = 11 cobbles per course
        _add_cobble_row_y(
            bm, -fy_c + cd + gap, +fy_c - cd - gap, -fx_c, -fx_c + wall_t,
            count=9, z_lo=z_lo, z_hi=z_hi, flat_ground=flat_g, stagger=stagger, rng=rng, gap=gap,
        )

        # Right (+X) gable wall: stop cleanly at wide doorway jambs (|Y| >= _PLINTH_DOOR_Y = 1.180 m);
        # zero stonework across doorway opening Y=-1.18..+1.18 so timber threshold sill rests on Z=0.000.
        door_stop = _PLINTH_DOOR_Y + (0.008 if stagger else 0.000)
        _add_cobble_row_y(
            bm, -fy_c + cd + gap, -door_stop, +fx_c, +fx_c - wall_t,
            count=2, z_lo=z_lo, z_hi=z_hi, flat_ground=flat_g, stagger=stagger, rng=rng, gap=gap,
        )
        _add_cobble_row_y(
            bm, +door_stop, +fy_c - cd - gap, +fx_c, +fx_c - wall_t,
            count=2, z_lo=z_lo, z_hi=z_hi, flat_ground=flat_g, stagger=stagger, rng=rng, gap=gap,
        )

    # Recessed dark rubble mortar core behind the tight cobble joints (zero bevel weight,
    # bottom raised to Z=0.006 m -> zero coplanar ground faces; stops cleanly at |Y| >= 1.185 m).
    def add_core(x0, x1, y0, y1, z_lo, z_hi):
        box(bm, (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z_lo + z_hi)), (x1 - x0, y1 - y0, z_hi - z_lo), mat_index=0)

    add_core(-fx + 0.08, +fx - 0.08, -fy + 0.07, -1.84, 0.006, 0.228)
    add_core(-fx + 0.08, +fx - 0.08, +1.84, +fy - 0.07, 0.006, 0.232)
    add_core(-fx + 0.08, -2.98, -1.82, +1.82, 0.006, 0.226)
    add_core(+2.98, +fx - 0.08, -1.82, -_PLINTH_DOOR_Y - 0.006, 0.006, 0.230)
    add_core(+2.98, +fx - 0.08, +_PLINTH_DOOR_Y + 0.006, +1.82, 0.006, 0.234)

    obj = obj_from_bm("BN_walls_foundation", bm, col, materials=[M("stone")])
    add_bevel(obj, width=0.022, segments=1, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=48)
    return obj


def _build_logs(col):
    """Build 9 exterior + 2 under-eave plate courses of notched round horizontal logs."""
    bm = bmesh.new()

    fb_zs = [_FB_Z0] + [_FB_Z1 + (k - 1) * COURSE_STEP for k in range(1, WALL_COURSES)]
    lr_zs = [z + 0.5 * COURSE_STEP for z in fb_zs]

    # 1. Front (-Y) and Back (+Y) SOLID windowless long walls (k=0..8)
    for k in range(WALL_COURSES):
        z = fb_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _FB_R_MULT[k]
        hx_f0 = WALL_HALF_X + LOG_PROTRUDE_X + _PROTRUDE_X_A[k]
        hx_f1 = WALL_HALF_X + LOG_PROTRUDE_X + _PROTRUDE_X_B[k]
        hx_b0 = WALL_HALF_X + LOG_PROTRUDE_X - _PROTRUDE_X_B[k]
        hx_b1 = WALL_HALF_X + LOG_PROTRUDE_X - _PROTRUDE_X_A[k]

        _add_log_along_x(bm, -hx_f0, +hx_f1, -WALL_HALF_Y, z, r, _MAT_LOG, _MAT_END, _MAT_END)
        _add_log_along_x(bm, -hx_b0, +hx_b1, +WALL_HALF_Y, z, r, _MAT_LOG, _MAT_END, _MAT_END)

    # 1b. Two under-eave upper wall plate courses (k=9, 10, Z=2.34..WALL_UPPER_Z=2.74) bevel-clipped
    # cleanly inside z + ROOF_SLOPE*|y| <= ROOF_RIDGE_Z - 0.145 (zero coplanar overlaps with roof
    # sheathing) and terminated inside the gable backing thickness (|X|=3.160..3.178).
    # Front (-Y): split cleanly clear of front eave fire breach (X=+1.04..+1.90) with staggered cut caps
    # tucked behind intact roof planks so zero horizontal logs stick up inside the burned roof hole.
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.002), _FRONT_BREACH_X0 - 0.003, -WALL_HALF_Y,
        _UPPER_Z9, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        roof_clip=(-1.0, 0.145),
    )
    _add_log_along_x(
        bm, _FRONT_BREACH_X1 + 0.003, +(WALL_HALF_X + 0.014), -WALL_HALF_Y,
        _UPPER_Z9, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        roof_clip=(-1.0, 0.145),
    )
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.016), _FRONT_BREACH_X0 + 0.003, -WALL_HALF_Y,
        _UPPER_Z10, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        z_clip_hi=WALL_UPPER_Z, roof_clip=(-1.0, 0.151),
    )
    _add_log_along_x(
        bm, _FRONT_BREACH_X1 - 0.003, +(WALL_HALF_X + 0.004), -WALL_HALF_Y,
        _UPPER_Z10, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        z_clip_hi=WALL_UPPER_Z, roof_clip=(-1.0, 0.151),
    )
    # Back (+Y): both k=9 and k=10 remain full-length intact under the back roof slope.
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.010), +(WALL_HALF_X + 0.008), +WALL_HALF_Y,
        _UPPER_Z9, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        roof_clip=(+1.0, 0.145),
    )
    _add_log_along_x(
        bm, -(WALL_HALF_X + 0.000), +(WALL_HALF_X + 0.018), +WALL_HALF_Y,
        _UPPER_Z10, LOG_R, _MAT_LOG, _MAT_TIMBER, _MAT_TIMBER,
        z_clip_hi=WALL_UPPER_Z, roof_clip=(+1.0, 0.151),
    )

    # 2. Left (-X, solid) and Right (+X, split around wide double barn doorway) gable walls
    # Bottom sleeper half-logs (подкатные бревна) fill the half-course gap on FOUND_Z_TOP.
    _add_log_along_y(
        bm, -(WALL_HALF_Y + LOG_PROTRUDE_Y - 0.004), +(WALL_HALF_Y + LOG_PROTRUDE_Y + 0.006),
        -WALL_HALF_X, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.010,
    )
    # Right (+X) sleeper cleanly split around wide doorway (cut at +-1.142 tucked inside +-1.24..-1.08 jambs)
    _add_log_along_y(
        bm, -(WALL_HALF_Y + LOG_PROTRUDE_Y + 0.004), DOOR_OPEN_Y0 - 0.062,
        +WALL_HALF_X, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_END, _MAT_TIMBER, z_clip_lo=FOUND_Z_TOP - 0.010,
    )
    _add_log_along_y(
        bm, DOOR_OPEN_Y1 + 0.062, +(WALL_HALF_Y + LOG_PROTRUDE_Y - 0.006),
        +WALL_HALF_X, _PODKAT_Z, SILL_LOG_R,
        _MAT_LOG, _MAT_TIMBER, _MAT_END, z_clip_lo=FOUND_Z_TOP - 0.010,
    )

    for k in range(WALL_COURSES):
        z = lr_zs[k]
        base_r = SILL_LOG_R if k == 0 else LOG_R
        r = base_r * _LR_R_MULT[k]

        if k == WALL_COURSES - 1:
            # Top gable course (k=8, Z~2.31, top 2.43) extends to +-2.248 m, closing the under-eave corner
            # silhouette while keeping z_top + ROOF_SLOPE*|y| <= 4.591 < ROOF_RIDGE_Z - 0.085.
            hy_l0, hy_l1 = 2.242, 2.248
            hy_r0, hy_r1 = 2.246, 2.240
        else:
            hy_l0 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_B[k]
            hy_l1 = WALL_HALF_Y + LOG_PROTRUDE_Y + _PROTRUDE_Y_A[k]
            hy_r0 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_A[k]
            hy_r1 = WALL_HALF_Y + LOG_PROTRUDE_Y - _PROTRUDE_Y_B[k]

        # Left (-X) gable lower wall: solid continuous horizontal logs
        _add_log_along_y(bm, -hy_l0, +hy_l1, -WALL_HALF_X, z, r, _MAT_LOG, _MAT_END, _MAT_END)

        # Right (+X) gable lower wall: split cleanly around wide double barn doorway (Z=0.16..2.02 + lintel to 2.24)
        if z - r < DOOR_OPEN_Z1 + 0.020:
            stag = _CUT_STAGGER[k % len(_CUT_STAGGER)]
            cut_y0 = DOOR_OPEN_Y0 - 0.056 + stag   # ~-1.136 m (inside jamb -1.24..-1.08, clear of -1.08 opening)
            cut_y1 = DOOR_OPEN_Y1 + 0.056 - stag   # ~+1.136 m
            _add_log_along_y(bm, -hy_r0, cut_y0, +WALL_HALF_X, z, r, _MAT_LOG, _MAT_END, _MAT_TIMBER)
            _add_log_along_y(bm, cut_y1, +hy_r1, +WALL_HALF_X, z, r, _MAT_LOG, _MAT_TIMBER, _MAT_END)
        else:
            # Top course (k=8) spans full width across the doorway lintel
            _add_log_along_y(bm, -hy_r0, +hy_r1, +WALL_HALF_X, z, r, _MAT_LOG, _MAT_END, _MAT_END)

    obj = obj_from_bm("BN_walls_logs", bm, col, materials=[M("log"), M("log_end"), M("timber")])
    add_bevel(obj, width=0.008, segments=1, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=42)
    return obj


def _gable_z_at(y, peak_z=_GABLE_SLOPE_PEAK):
    return peak_z - ROOF_SLOPE * abs(y)


def _add_yz_prism(bm, yz_pts, x0, x1, mat_index, bevel_all=False):
    """Extrude a 3- or 4-vertex YZ polygon cleanly from x0 to x1 (zero ngons)."""
    xa, xb = (x0, x1) if x0 < x1 else (x1, x0)
    va = [bm.verts.new((xa, py, pz)) for py, pz in yz_pts]
    vb = [bm.verts.new((xb, py, pz)) for py, pz in yz_pts]
    n = len(yz_pts)
    fs = [
        bm.faces.new(list(reversed(va))),
        bm.faces.new(vb),
    ]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new((va[i], va[j], vb[j], vb[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)

    if bevel_all:
        bw = _bw_layer(bm)
        for i in range(n):
            j = (i + 1) % n
            for u, v in ((va[i], va[j]), (vb[i], vb[j]), (va[i], vb[i])):
                e = bm.edges.get((u, v))
                if e is not None:
                    e[bw] = 1.0
    return fs


def _add_gable_plank(bm, sx, y0, y1, z0, z1_limit, thick, mat_index=_GMAT_PLANK):
    """Build one vertical weathered gable plank clipped cleanly to the 44-deg roof slope.
    y0 and y1 must not straddle Y=0 so the plank is always a clean 4-vertex trapezoid."""
    zt0 = min(z1_limit, _gable_z_at(y0))
    zt1 = min(z1_limit, _gable_z_at(y1))
    if zt0 - z0 < 0.025 or zt1 - z0 < 0.025:
        return
    yz = [(y0, z0), (y1, z0), (y1, zt1), (y0, zt0)]
    x_in = sx * _PLANK_X_IN
    x_out = sx * (_PLANK_X_IN + thick)
    _add_yz_prism(bm, yz, x_in, x_out, mat_index=mat_index, bevel_all=True)


def _build_gables(col):
    """Build vertical weathered plank gable triangles on -X (solid) and +X (compact square hayloft hatch),
    framed by horizontal tie-beams at Z=2.34..2.46 and backed by solid dark inner timber."""
    rng = random.Random(5103)
    bm = bmesh.new()

    # Board boundaries across Y = -2.16..+2.16 with exact seam at Y=0 and Y=LOFT_Y0/LOFT_Y1 (+-0.350):
    # 8 boards left of hatch (-2.16..-0.35, 0.226 m), 4 across hatch (-0.35..+0.35, 0.175 m), 8 right (+0.35..+2.16).
    left_edges = [-_GABLE_HALF_Y + i * (_GABLE_HALF_Y - abs(LOFT_Y0)) / 8.0 for i in range(8)] + [LOFT_Y0]
    mid_edges = [LOFT_Y0 + i * (LOFT_Y1 - LOFT_Y0) / 4.0 for i in range(5)]
    right_edges = [LOFT_Y1 + i * (_GABLE_HALF_Y - LOFT_Y1) / 8.0 for i in range(9)]
    board_edges = left_edges[:-1] + mid_edges[:-1] + right_edges
    half_g = 0.5 * _PLANK_GAP

    for sx in (-1.0, 1.0):
        has_hatch = (sx > 0.0)

        # 1. Horizontal gable tie-beam at Z=2.34..2.46 framing the base of the vertical planks
        # Extends 14 mm beyond outermost planks (+-2.156) so ends never share a plane with plank edges.
        tie_y = _GABLE_HALF_Y + 0.014
        tie_yz = [(-tie_y, _GABLE_TIE_Z0), (+tie_y, _GABLE_TIE_Z0), (+tie_y, _GABLE_TIE_Z1), (-tie_y, _GABLE_TIE_Z1)]
        _add_yz_prism(
            bm, tie_yz, sx * (WALL_HALF_X - 0.110), sx * (WALL_HALF_X + 0.105),
            mat_index=_GMAT_TIMBER, bevel_all=True,
        )

        # 2. Dark solid inner timber backing behind the vertical planks so zero sky slits ever leak
        z_back_bot = _GABLE_TIE_Z1 - 0.020
        y_back_bot = min(_GABLE_HALF_Y - 0.018, (_GABLE_BACK_PEAK - z_back_bot) / ROOF_SLOPE)
        if not has_hatch:
            # Solid -X backing triangle
            tri_yz = [(-y_back_bot, z_back_bot), (+y_back_bot, z_back_bot), (0.0, _GABLE_BACK_PEAK)]
            _add_yz_prism(
                bm, tri_yz, sx * (_PLANK_X_IN - 0.036), sx * (_PLANK_X_IN + 0.005),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )
        else:
            # +X backing cleanly cut out around compact square hayloft hatch (LOFT_Y0=-0.35..+0.35, Z=2.86..3.56;
            # tucked 16 mm inside frame; staggered X spans guarantee zero coplanar overlaps).
            hy0 = LOFT_Y0 + 0.016  # -0.334
            hy1 = LOFT_Y1 - 0.016  # +0.334
            hz0 = LOFT_Z0 + 0.016  # 2.876
            hz1 = LOFT_Z1 - 0.016  # 3.544

            y_at_hz0 = (_GABLE_BACK_PEAK - hz0) / ROOF_SLOPE
            y_at_hz1 = (_GABLE_BACK_PEAK - hz1) / ROOF_SLOPE

            # Bottom trapezoid (below hatch)
            _add_yz_prism(
                bm,
                [(-y_back_bot, z_back_bot), (+y_back_bot, z_back_bot), (+y_at_hz0, hz0), (-y_at_hz0, hz0)],
                sx * (_PLANK_X_IN - 0.036), sx * (_PLANK_X_IN + 0.005),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )
            # Top triangle (above hatch)
            _add_yz_prism(
                bm,
                [(-y_at_hz1, hz1), (+y_at_hz1, hz1), (0.0, _GABLE_BACK_PEAK)],
                sx * (_PLANK_X_IN - 0.036), sx * (_PLANK_X_IN + 0.005),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )
            # Left & right side trapezoids (overlap bottom/top by 15 mm at staggered X so zero coplanar faces)
            hz0_ov = hz0 - 0.015
            hz1_ov = hz1 + 0.015
            y_ov0 = (_GABLE_BACK_PEAK - 0.008 - hz0_ov) / ROOF_SLOPE
            y_ov1 = (_GABLE_BACK_PEAK - 0.008 - hz1_ov) / ROOF_SLOPE
            _add_yz_prism(
                bm,
                [(-y_ov0, hz0_ov), (hy0, hz0_ov), (hy0, hz1_ov), (-y_ov1, hz1_ov)],
                sx * (_PLANK_X_IN - 0.031), sx * (_PLANK_X_IN + 0.009),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )
            _add_yz_prism(
                bm,
                [(hy1, hz0_ov), (+y_ov0, hz0_ov), (+y_ov1, hz1_ov), (hy1, hz1_ov)],
                sx * (_PLANK_X_IN - 0.031), sx * (_PLANK_X_IN + 0.009),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )

        # 3. Horizontal inner timber nailing cleats (trimmed well inside gable slope)
        for z_rail in (LOFT_Z0 - 0.045, LOFT_Z1 + 0.045):
            rz0 = z_rail - 0.042
            rz1 = z_rail + 0.042
            ry0 = min(_GABLE_HALF_Y - 0.14, (_GABLE_BACK_PEAK - 0.14 - rz0) / ROOF_SLOPE)
            ry1 = min(_GABLE_HALF_Y - 0.14, (_GABLE_BACK_PEAK - 0.14 - rz1) / ROOF_SLOPE)
            _add_yz_prism(
                bm, [(-ry0, rz0), (+ry0, rz0), (+ry1, rz1), (-ry1, rz1)],
                sx * (_PLANK_X_IN - 0.090), sx * (_PLANK_X_IN - 0.032),
                mat_index=_GMAT_TIMBER, bevel_all=False,
            )

        # 4. Vertical weathered gable planks (20 boards per gable, clean gaps & thickness jitter)
        z_plank_bot = _GABLE_TIE_Z1 - 0.018
        for i in range(len(board_edges) - 1):
            ya = board_edges[i] + half_g
            yb = board_edges[i + 1] - half_g
            thick = _PLANK_THICK + rng.uniform(0.0, 0.006)
            mid_y = 0.5 * (ya + yb)

            if has_hatch and (LOFT_Y0 < mid_y < LOFT_Y1):
                # Split cleanly below and above the compact square hayloft hatch
                _add_gable_plank(bm, sx, ya, yb, z_plank_bot, LOFT_Z0 + 0.016, thick)
                thick_hi = _PLANK_THICK + rng.uniform(0.0, 0.006)
                _add_gable_plank(bm, sx, ya, yb, LOFT_Z1 - 0.016, _GABLE_SLOPE_PEAK, thick_hi)
            else:
                _add_gable_plank(bm, sx, ya, yb, z_plank_bot, _GABLE_SLOPE_PEAK, thick)

    obj = obj_from_bm("BN_walls_gables", bm, col, materials=[M("plank"), M("timber")])
    add_bevel(obj, width=0.004, segments=1, limit='WEIGHT')
    obj.modifiers["Bevel"].edge_weight = "bevel_weight_edge"
    finish_shading(obj, angle_deg=35)
    return obj


def build(sc, col):
    _build_foundation(col)
    _build_logs(col)
    _build_gables(col)
