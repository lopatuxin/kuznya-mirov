# Bank abutments of the Byliny wooden road bridge ("Заросший тракт"):
# North (Y > 0) and south (Y < 0) twin notched round-log cribs (ряжи) with
# half-course stagger, protruding corner log ends (outer <= +-3.929 m),
# hewn longitudinal top wall-plate sill timbers closing the top Y-wall up to
# Z_CAP_TOP = 1.765 m under the deck stringers, timber/log recessed crib infill,
# and a center timber retaining frame with heavy cap sleeper beams,
# tight-lapped offset diagonal X-bracing, and forged iron bolts.
# Shared measurements come from dims.py (loaded into globals by build_part).

import math
import bmesh
from mathutils import Vector


# Notched log-crib parameters (8-segment smooth-shaded cylinders, phase=pi/8 -> flat top/bottom)
LOG_SEG = 8
LOG_PHASE = math.pi / LOG_SEG
LOG_COS = math.cos(math.pi / LOG_SEG)
LOG_H_NOM = 0.11413
LOG_R_NOM = LOG_H_NOM / LOG_COS
LOG_COURSES = 8

# Crib wall centerlines (positive quadrant; mirrored for sx, sy in (-1, +1))
# X_OUT_CL = 3.74 aligns directly with outer pier piling / stringer (PILING_XS[-1]);
# outer Y-wall face sits at ~3.854 m, protruding X-log ends reach 3.880..3.929 m
# (strictly within |X| <= 3.930 m, matching outer pier pilings and PARTS size.x = 7.86 m).
X_OUT_CL = 3.74
X_IN_CL = 2.00
Y_OUT_CL = 7.66
Y_IN_CL = 5.58

# Center retaining frame stations (behind front/river X-walls with clean clearance)
Y_FRAME_OUT = 7.30
Y_FRAME_IN = 5.94

# Deterministic ±4% radius multipliers per course (breaks machine uniformity)
R_SCALE_Y = (1.03, 0.97, 1.02, 0.96, 1.04, 0.98, 1.01, 0.97)
R_SCALE_X = (0.98, 1.04, 0.96, 1.02, 0.97, 1.03, 0.99, 1.01)

# Outer X-wall protruding log ends: strictly <= 3.930 m, all >= 3.887 m (proud of outer Y-wall
# face at 3.850..3.859 m), pairwise differences >= 0.006 m so no two end discs are ever coplanar.
X_OUT_ENDS = (3.893, 3.923, 3.899, 3.929, 3.887, 3.917, 3.905, 3.911)

# Inner X-wall and Y-wall protruding log overhangs past crossing wall's outer face.
# All 8 values differ by >= 0.008 m so no two end discs in a wall are ever coplanar.
OVH_IN_X = (0.194, 0.162, 0.202, 0.170, 0.210, 0.178, 0.186, 0.154)
OVH_OUT_Y = (0.178, 0.218, 0.162, 0.202, 0.186, 0.210, 0.170, 0.194)
OVH_IN_Y = (0.202, 0.170, 0.210, 0.162, 0.194, 0.178, 0.218, 0.186)


def _course_z():
    z_y0 = LOG_H_NOM
    z_x7 = Z_CAP_TOP - LOG_H_NOM
    dz = (z_x7 - z_y0) / (LOG_COURSES - 0.5)
    return z_y0, dz


def _add_log(bm, p0, p1, r, ring_ts=()):
    """Closed smooth-shaded log from p0 to p1 with optional interior axial edge rings at
    normalized parameters `ring_ts` in (0, 1) for Cycles vertex AO at notched corners/mid-wall."""
    p0_v, p1_v = Vector(p0), Vector(p1)
    span = p1_v - p0_v
    ax = span.normalized()
    side = ax.cross(Vector((0, 0, 1)))
    if side.length < 1e-6:
        side = ax.cross(Vector((1, 0, 0)))
    side.normalize()
    up = side.cross(ax).normalized()

    ts = [0.0] + [t for t in ring_ts if 0.02 < t < 0.98] + [1.0]
    loops = []
    for t in ts:
        c = p0_v + span * t
        loops.append([
            bm.verts.new(
                c + (
                    side * math.cos(LOG_PHASE + 2.0 * math.pi * i / LOG_SEG)
                    + up * math.sin(LOG_PHASE + 2.0 * math.pi * i / LOG_SEG)
                ) * r
            )
            for i in range(LOG_SEG)
        ])

    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(LOG_SEG):
            j = (i + 1) % LOG_SEG
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 0
            fs.append(f)

    # Horizontal-strip cap triangulation for LOG_SEG=8 (vertices 0,3,4,7 lie on the exposed
    # horizontal equator, 1,2 on top crest, 5,6 on bottom crest) so no triangle spans directly
    # between top and bottom notched contact seams (prevents buried-vertex AO bleed across cap).
    l0, l1 = loops[0], loops[-1]
    cap_tris = ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 7), (4, 5, 7), (5, 6, 7))
    for a_i, b_i, c_i in cap_tris:
        f0 = bm.faces.new((l0[c_i], l0[b_i], l0[a_i]))
        f0.material_index = 1
        f1 = bm.faces.new((l1[a_i], l1[b_i], l1[c_i]))
        f1.material_index = 1
        fs.extend((f0, f1))

    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _ring_ts_for(a0, a1, c0, c1, mode):
    """Normalized axial ring positions along a log spanning [a0, a1] that crosses
    perpendicular walls at centerlines c0 < c1."""
    if mode == 0:
        return ()
    span = a1 - a0
    if span <= 1e-6:
        return ()
    mid = 0.5 * (c0 + c1)
    if mode == 1:
        return ((mid - a0) / span,)
    # Place corner rings ~12 mm outside the thickest (+4%) crossing log's flat face so
    # Cycles vertex AO captures crisp notched-corner occlusion without grazing/burying vertices.
    inset = 1.04 * LOG_H_NOM + 0.012
    if mode == 2:
        return (
            (c0 + inset - a0) / span,
            (c1 - inset - a0) / span,
        )
    return (
        (c0 + inset - a0) / span,
        (mid - a0) / span,
        (c1 - inset - a0) / span,
    )


def _build_crib_logs(bm, sx, sy, z_y0, dz):
    shift = (0 if sx > 0 else 2) + (0 if sy > 0 else 1)

    def pick(arr, k):
        return arr[(k + shift) % LOG_COURSES]

    x_in_face = X_IN_CL - LOG_H_NOM
    y_out_face = Y_OUT_CL + LOG_H_NOM
    y_in_face = Y_IN_CL - LOG_H_NOM

    for k in range(LOG_COURSES):
        # Budget-compliant axial subdivision tiers (keeps total abutments = 6,496 <= 6,500 tris,
        # preserving headroom under whole-bridge BUDGET_TRIS = 28,000):
        # - Courses k=6,7 (Z = 1.23..1.765 m, 100% of exposed above-waterline logs, water Z=1.40 m)
        #   on outer Y, outer X, inner X (24 logs): mode=3 (4 axial segments: corner1 + mid + corner2)
        # - Course k=5 (Z = 1.02..1.36 m, shallow water above riverbed Z=1.01 m) on outer Y & outer X
        #   (8 logs): mode=2 (3 axial segments: corner1 + corner2)
        # - Lower buried/submerged courses k=0..4 & occluded inner Y-wall: mode=0 (1 axial segment)
        mode_outer = 3 if k >= 6 else (2 if k == 5 else 0)
        mode_inner_x = 3 if k >= 6 else 0
        mode_inner_y = 0

        # Y-walls (outer and inner side walls, whole courses 0..7)
        ry_out = LOG_R_NOM * R_SCALE_Y[(k + shift) % LOG_COURSES]
        ry_in = LOG_R_NOM * R_SCALE_Y[(k + shift + 3) % LOG_COURSES]

        zy_out = ry_out * LOG_COS + 1e-5 if k == 0 else z_y0 + k * dz
        zy_in = ry_in * LOG_COS + 1e-5 if k == 0 else z_y0 + k * dz

        y0_o = y_in_face - pick(OVH_IN_Y, k)
        y1_o = min(8.00, y_out_face + pick(OVH_OUT_Y, k))
        ts_yo = _ring_ts_for(y0_o, y1_o, Y_IN_CL, Y_OUT_CL, mode_outer)
        _add_log(bm, (sx * X_OUT_CL, sy * y0_o, zy_out), (sx * X_OUT_CL, sy * y1_o, zy_out), ry_out, ts_yo)

        y0_i = y_in_face - pick(OVH_IN_Y, (k + 4) % LOG_COURSES)
        y1_i = min(8.00, y_out_face + pick(OVH_OUT_Y, (k + 4) % LOG_COURSES))
        ts_yi = _ring_ts_for(y0_i, y1_i, Y_IN_CL, Y_OUT_CL, mode_inner_y)
        _add_log(bm, (sx * X_IN_CL, sy * y0_i, zy_in), (sx * X_IN_CL, sy * y1_i, zy_in), ry_in, ts_yi)

        # X-walls (front/approach and river walls, half-course stagger 0.5..7.5)
        rx_out = LOG_R_NOM * R_SCALE_X[(k + shift) % LOG_COURSES]
        rx_in = LOG_R_NOM * R_SCALE_X[(k + shift + 5) % LOG_COURSES]

        if k == LOG_COURSES - 1:
            zx_out = Z_CAP_TOP - rx_out * LOG_COS
            zx_in = Z_CAP_TOP - rx_in * LOG_COS
        else:
            zx_out = z_y0 + (k + 0.5) * dz
            zx_in = z_y0 + (k + 0.5) * dz

        x0_o = x_in_face - pick(OVH_IN_X, k)
        x1_o = pick(X_OUT_ENDS, k)
        ts_xo = _ring_ts_for(x0_o, x1_o, X_IN_CL, X_OUT_CL, mode_outer)
        _add_log(bm, (sx * x0_o, sy * Y_OUT_CL, zx_out), (sx * x1_o, sy * Y_OUT_CL, zx_out), rx_out, ts_xo)

        x0_i = x_in_face - pick(OVH_IN_X, (k + 4) % LOG_COURSES)
        x1_i = pick(X_OUT_ENDS, (k + 4) % LOG_COURSES)
        ts_xi = _ring_ts_for(x0_i, x1_i, X_IN_CL, X_OUT_CL, mode_inner_x)
        _add_log(bm, (sx * x0_i, sy * Y_IN_CL, zx_in), (sx * x1_i, sy * Y_IN_CL, zx_in), rx_in, ts_xi)


def _build_crib_infill(bm, sx, sy):
    # Materials on BB_abut_infill: mat_index=0 -> M("timber"), mat_index=1 -> M("log")
    # (M("log_end") is strictly reserved for circular saw-cut log end discs in BB_abut_logs.)

    # 1. Ground-level foundation half-sills under the half-staggered X-walls (M("log"))
    xc = sx * 0.5 * (X_IN_CL + X_OUT_CL)
    xw = X_OUT_CL - X_IN_CL
    sill_h = 0.145
    for y_cl in (Y_OUT_CL, Y_IN_CL):
        box(bm, (xc, sy * y_cl, 0.5 * sill_h), (xw, 0.18, sill_h), mat_index=1)

    # 2. Dark ballast/rubble bed inside upper crib cavity (M("log"))
    yc = sy * 0.5 * (Y_IN_CL + Y_OUT_CL)
    bed_w = (X_OUT_CL - X_IN_CL) - 0.12
    bed_l = (Y_OUT_CL - Y_IN_CL) - 0.14
    box(bm, (xc, yc, 1.49), (bed_w, bed_l, 0.14), mat_index=1)

    # 3. Recessed rough-hewn sleeper timbers across crib top (M("timber")):
    # kept strictly below wall-plate bottom (1.642 m) and inside Y-wall centerlines.
    n_sleepers = 4
    y_lo = Y_IN_CL + LOG_H_NOM + 0.03
    y_hi = Y_OUT_CL - LOG_H_NOM - 0.03
    span_y = y_hi - y_lo
    gap = 0.016
    w_y = (span_y - gap * (n_sleepers - 1)) / n_sleepers
    top_offsets = (0.000, 0.008, -0.008, 0.004)
    len_x = (X_OUT_CL - X_IN_CL) - 0.16
    for i in range(n_sleepers):
        yi = y_lo + (i + 0.5) * w_y + i * gap
        z_top = 1.628 + top_offsets[i]
        z_bot = 1.525
        box(bm, (xc, sy * yi, 0.5 * (z_bot + z_top)), (len_x, w_y, z_top - z_bot), mat_index=0)

    # 4. Inner Y-wall longitudinal wall-plate sill timber (верхний венец-лежень, M("timber")):
    # seats onto top inner Y-wall log (crest 1.658..1.667 m) and closes up under deck stringer plane;
    # top at 1.762 m (3 mm below Z_CAP_TOP=1.765 m -> zero coplanar overlap with X-wall/cap tops,
    # still 2.4 mm above stringer underside 1.7596 m -> zero daylight gap).
    wp_z_bot = 1.642
    wp_z_top = 1.762
    box(
        bm,
        (sx * X_IN_CL, yc, 0.5 * (wp_z_bot + wp_z_top)),
        (0.19, Y_OUT_CL - Y_IN_CL, wp_z_top - wp_z_bot),
        mat_index=0,
    )


def _build_outer_wall_plate(bm_frame, sx, sy):
    # Outer Y-wall longitudinal hewn wall-plate sill timber (верхний венец-лежень, M("timber")):
    # beveled in BB_abut_frame (width=0.015 m), seated onto top outer Y-wall log (crest 1.658..1.667 m)
    # and rising flush to Z_CAP_TOP = 1.765 m directly under the outer deck stringer (bottom 1.7596 m).
    # Y span 5.618..7.622 m -> beveled flat top 5.633..7.607 m clears top X-wall log flat tops
    # (<= 5.6292 and >= 7.6108 m) while intersecting X-wall log upper bevels at Z = 1.7612 m > 1.7596 m.
    yc = sy * 0.5 * (Y_IN_CL + Y_OUT_CL)
    wp_len = (Y_OUT_CL - Y_IN_CL) - 0.076
    wp_z_bot = 1.642
    wp_z_top = Z_CAP_TOP
    box(
        bm_frame,
        (sx * X_OUT_CL, yc, 0.5 * (wp_z_bot + wp_z_top)),
        (0.19, wp_len, wp_z_top - wp_z_bot),
        mat_index=0,
    )


def _add_bolt(bm, center, face_dir_y, size=0.060, proud=0.028):
    cx, cy, cz = center
    depth = proud + 0.010
    shift = face_dir_y * (0.5 * depth - 0.010)
    box(bm, (cx, cy + shift, cz), (size, depth, size), mat_index=0)


def _build_retaining_bent(bm_frame, bm_iron, sy, y_bent, with_bracing=True):
    yf = sy * y_bent
    post_x = 1.80       # inner face at 1.69 (~ABUT_WING_X_IN), outer face embeds into inner Y-wall
    post_w = 0.22
    cap_h = Z_CAP_TOP - Z_CAP_BOT
    cap_z = 0.5 * (Z_CAP_BOT + Z_CAP_TOP)
    cap_thick = 0.34    # Y range +-0.17 -> clears X-walls cleanly

    # Two sturdy vertical posts from Z=0 to Z_CAP_BOT
    for sx in (-1.0, 1.0):
        box(bm_frame, (sx * post_x, yf, 0.5 * Z_CAP_BOT), (post_w, post_w, Z_CAP_BOT), mat_index=0)

    # Heavy horizontal cap sleeper beam spanning center bay and lapping into inner Y-walls
    box(bm_frame, (0.0, yf, cap_z), (post_x * 2.0 + 0.38, cap_thick, cap_h), mat_index=0)

    # Cap end drift bolts on exposed face
    outer_dir = sy if abs(y_bent - Y_FRAME_OUT) < 0.01 else -sy
    for sx in (-1.0, 1.0):
        _add_bolt(bm_iron, (sx * post_x, yf + outer_dir * (0.5 * cap_thick), cap_z), outer_dir)

    if not with_bracing:
        # Center drift bolt on river-side sleeper beam
        _add_bolt(bm_iron, (0.0, yf + outer_dir * (0.5 * cap_thick), cap_z), outer_dir)
        return

    # Tight-lapped front/back offset diagonal X-bracing timbers:
    # Brace A spans yf - 0.117 .. yf - 0.007, Brace B spans yf + 0.007 .. yf + 0.117
    # -> 7 mm proud of post faces (+-0.110), 14 mm clean clearance at crossing (zero coplanar overlap!)
    brace_t = 0.11
    brace_h = 0.18
    y_a = yf - 0.062
    y_b = yf + 0.062
    x_end = post_x + 0.06
    z_lo = 0.24
    z_hi = Z_CAP_BOT - 0.075

    beam(bm_frame, (-x_end, y_a, z_lo), (x_end, y_a, z_hi), brace_t, brace_h, side=(0, 1, 0), mat_index=0)
    beam(bm_frame, (x_end, y_b, z_lo), (-x_end, y_b, z_hi), brace_t, brace_h, side=(0, 1, 0), mat_index=0)

    # Exact centerline Z at post_x so forged bolts land dead center on both brace and post
    z_mid = 0.5 * (z_lo + z_hi)
    half_dz = 0.5 * (z_hi - z_lo) * (post_x / x_end)
    z_bolt_lo = z_mid - half_dz
    z_bolt_hi = z_mid + half_dz

    # Forged iron through-bolts at all 4 brace-to-post lap joints and center crossing
    # (single clamped rod showing proud bolt head/nut on both front and back faces)
    through_len = 2.0 * (0.062 + 0.5 * brace_t + 0.028)
    for bx, bz in (
        (-post_x, z_bolt_lo),
        (post_x, z_bolt_hi),
        (post_x, z_bolt_lo),
        (-post_x, z_bolt_hi),
        (0.0, z_mid),
    ):
        box(bm_iron, (bx, yf, bz), (0.062, through_len, 0.062), mat_index=0)


def build(sc, col):
    z_y0, dz = _course_z()

    bm_logs = bmesh.new()
    bm_infill = bmesh.new()
    bm_frame = bmesh.new()
    bm_iron = bmesh.new()

    for sy in (-1.0, 1.0):
        for sx in (-1.0, 1.0):
            _build_crib_logs(bm_logs, sx, sy, z_y0, dz)
            _build_crib_infill(bm_infill, sx, sy)
            _build_outer_wall_plate(bm_frame, sx, sy)
        # Approach-side X-braced retaining bent (matches hero_3q.png)
        _build_retaining_bent(bm_frame, bm_iron, sy, Y_FRAME_OUT, with_bracing=True)
        # River-side support bent carrying the 3 central stringers at stream edge
        _build_retaining_bent(bm_frame, bm_iron, sy, Y_FRAME_IN, with_bracing=False)

    # Triangulate octagon log-end caps so mesh_report has zero ngons
    ngons = [f for f in bm_logs.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_logs, faces=ngons)

    o_logs = obj_from_bm("BB_abut_logs", bm_logs, col, [M("log"), M("log_end")])
    finish_shading(o_logs, angle_deg=55)
    uv_box(o_logs, tile=1.0)

    o_infill = obj_from_bm("BB_abut_infill", bm_infill, col, [M("timber"), M("log")])
    finish_shading(o_infill, angle_deg=35)
    uv_box(o_infill, tile=1.0)

    o_frame = obj_from_bm("BB_abut_frame", bm_frame, col, [M("timber")])
    add_bevel(o_frame, width=0.015, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o_frame, angle_deg=35)
    uv_box(o_frame, tile=1.0)

    o_iron = obj_from_bm("BB_abut_iron", bm_iron, col, [M("iron")])
    finish_shading(o_iron, angle_deg=35)
    uv_box(o_iron, tile=0.5)
