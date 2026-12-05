# Roof of Byliny_BurntIzba02: steep 48-deg (ROOF_SLOPE=1.1085) intact weathered vertical-plank
# roof covering the right third on both slopes with watertight recessed dark under-sheathing,
# jagged individually fractured charred plank tips along the diagonal burn-off edge, heavy crossed
# gable bargeboards (причелины) peaking at FINIAL_H=4.900 m, weathered ridge cap (охлупень),
# intact gable purlins (слеги) with visible round log ends, and exposed blackened charred framing
# (snapped ridge pole, 6 slope-aligned charred rafters, drooping charred purlins/laths, and
# diagonal broken cross-struts) anchored solidly into the intact roof and walls.
# Built by blender-part-builder; shared numbers come from dims.py.

import math
import random
import bmesh
from mathutils import Vector

# Material slot indices used consistently across all roof objects
MAT_LOG = 0
MAT_LOG_END = 1
MAT_PLANK = 2
MAT_TIMBER = 3
MAT_CHAR = 4

ROOF_ANGLE = math.atan(ROOF_SLOPE)
COS_A = math.cos(ROOF_ANGLE)
SIN_A = math.sin(ROOF_ANGLE)

# Roof plank eaves reach & spacing: each slope ends 6 mm clear of its own bargeboard inner face!
# Back slope (-X inner bargeboard inner face 3.221): PLANK_X_RIGHT_BACK = 3.215
# Front slope (+X outer bargeboard inner face 3.292): PLANK_X_RIGHT_FRONT = 3.286
PLANK_EAVES_Y = 2.195
PLANK_X_RIGHT_BACK = 3.215
PLANK_X_RIGHT_FRONT = 3.286
PLANK_PITCH = 0.214
PLANK_GAP = 0.008

# Charred ridge pole left tip (keeps size.x ~ 4.14 m inside 4.02 +-5% gate while matching front/back silhouette)
RIDGE_TIP_X = -0.740


def _roof_z(y_abs):
    return ROOF_RIDGE_Z - ROOF_SLOPE * y_abs


def _y_from_z(z):
    return max(0.0, (ROOF_RIDGE_Z - z) / ROOF_SLOPE)


def _materials():
    return [M("log"), M("log_end"), M("plank"), M("timber"), M("char_wood")]


def _add_round_loft(bm, stations, segments=12, seg_mats=None, cap_start_mat=None, cap_end_mat=None,
                    phase=0.0, end_slant=0.0):
    """Loft a closed circular/elliptical log or charred purlin through stations [(Vector, rx, rz), ...]
    with triangle-fan end caps (zero ngons). `end_slant` adds an oblique fracture angle at the tip."""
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
        mi = seg_mats[k] if seg_mats is not None else MAT_LOG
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


def _add_rect_loft(bm, stations, seg_mats=None, cap_start_mat=None, cap_end_mat=None):
    """Loft a closed rectangular timber/rafter through stations [(p_center, side_vec, up_vec, w, h), ...].
    All quad faces, zero ngons."""
    loops = []
    for pos, sv, uv, w, h in stations:
        c = Vector(pos)
        s = Vector(sv).normalized() * (0.5 * w)
        u = Vector(uv).normalized() * (0.5 * h)
        pts = [c - s - u, c + s - u, c + s + u, c - s + u]
        loops.append([bm.verts.new(p) for p in pts])

    faces = []
    for k in range(len(loops) - 1):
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


def _add_purlin_beam(bm, pts_r, seg_mats, cap_start_mat, cap_end_mat, segments=12, slant=0.07, phase=0.0):
    """Convenience wrapper around `_add_round_loft` with chamfered sawn outer gable end when `cap_start_mat==MAT_LOG_END`."""
    stations = []
    mats = []
    if cap_start_mat == MAT_LOG_END:
        p0, rx0, rz0 = pts_r[0]
        p1 = Vector(pts_r[1][0])
        ax = (p1 - Vector(p0)).normalized()
        stations.append((Vector(p0), rx0 * 0.90, rz0 * 0.90))
        stations.append((Vector(p0) + ax * 0.014, rx0, rz0))
        mats.append(MAT_LOG)
        for k in range(1, len(pts_r)):
            stations.append(pts_r[k])
            mats.append(seg_mats[k - 1])
    else:
        stations = list(pts_r)
        mats = list(seg_mats)
    _add_round_loft(bm, stations, segments=segments, seg_mats=mats,
                    cap_start_mat=cap_start_mat, cap_end_mat=cap_end_mat,
                    phase=phase, end_slant=slant)


def _add_charred_strut(bm, points, widths, heights, mat_idx=MAT_CHAR):
    """Build a slightly irregular tapered charred beam/lath/cross-strut along a 3D polyline."""
    stations = []
    n = len(points)
    for idx, (pt, w, h) in enumerate(zip(points, widths, heights)):
        p = Vector(pt)
        if idx == 0:
            ax = (Vector(points[1]) - p).normalized()
        elif idx == n - 1:
            ax = (p - Vector(points[idx - 1])).normalized()
        else:
            ax = (Vector(points[idx + 1]) - Vector(points[idx - 1])).normalized()
        sv = ax.cross(Vector((0.0, 0.0, 1.0)))
        if sv.length < 1e-6:
            sv = Vector((0.0, 1.0, 0.0))
        sv.normalize()
        uv = sv.cross(ax).normalized()
        stations.append((p, sv, uv, w, h))
    _add_rect_loft(bm, stations, seg_mats=[mat_idx] * (n - 1),
                   cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _build_purlins_and_struts(col):
    """Build the snapped charred ridge pole (конь), 4 intact gable purlins (слеги) with sawn
    round log ends visible beneath the right gable bargeboards (right.png), drooping charred
    breach purlins/laths projecting out of the intact roof, and 2 broken diagonal cross-struts
    resting cleanly against the rafters and wall top plates."""
    bm = bmesh.new()

    # 1. Main ridge pole (конь): right gable (X=+3.20) through intact gable wall (X=+2.74)
    #    out across central breach to snapped charred tip at RIDGE_TIP_X (-0.74).
    #    Top surface sits at Z=4.34..4.35 m matching front.png & back.png horizontal silhouette!
    _add_purlin_beam(
        bm,
        pts_r=[
            ((3.200, 0.0, 4.280), 0.090, 0.090),
            ((2.400, 0.0, 4.275), 0.090, 0.090),
            ((1.050, 0.0, 4.265), 0.088, 0.088),
            ((0.150, 0.0, 4.255), 0.086, 0.084),
            ((-0.450, 0.0, 4.245), 0.082, 0.080),
            ((RIDGE_TIP_X, 0.0, 4.232), 0.064, 0.056),
        ],
        seg_mats=[MAT_LOG, MAT_CHAR, MAT_CHAR, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_LOG_END,
        cap_end_mat=MAT_CHAR,
        segments=12,
        slant=0.05,
        phase=0.15,
    )

    # 2. Upper BACK purlin (+Y, visible round log_end on right.png at Y=+0.60, Z=3.58)
    #    Projects out of intact back roof as the upper drooping charred purlin/lath reaching X=-0.74
    #    past the leftmost back rafter (matching front.png & back.png protruding charred tip at Z~3.14!).
    _add_purlin_beam(
        bm,
        pts_r=[
            ((3.205, 0.600, 3.580), PURLIN_R, PURLIN_R),
            ((2.350, 0.600, 3.580), PURLIN_R, PURLIN_R),
            ((0.920, 0.720, 3.540), 0.080, 0.080),
            ((0.200, 0.900, 3.360), 0.072, 0.070),
            ((-0.450, 1.060, 3.190), 0.066, 0.064),
            ((-0.735, 1.130, 3.120), 0.048, 0.044),
        ],
        seg_mats=[MAT_LOG, MAT_CHAR, MAT_CHAR, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_LOG_END,
        cap_end_mat=MAT_CHAR,
        segments=10,
        slant=0.04,
        phase=0.30,
    )

    # 3. Upper FRONT purlin (-Y, visible round log_end on right.png at Y=-0.60, Z=3.58)
    #    Reaches X=3.282 right behind the outer (-Y) bargeboard so zero gap on right/front 3/4!
    #    Projects out of intact front roof as the middle drooping charred purlin across front rafters.
    _add_purlin_beam(
        bm,
        pts_r=[
            ((3.282, -0.600, 3.580), PURLIN_R, PURLIN_R),
            ((2.350, -0.600, 3.580), PURLIN_R, PURLIN_R),
            ((0.950, -0.780, 3.460), 0.078, 0.078),
            ((0.320, -1.010, 3.225), 0.070, 0.068),
            ((-0.260, -1.210, 3.010), 0.064, 0.062),
            ((-0.520, -1.290, 2.930), 0.048, 0.044),
        ],
        seg_mats=[MAT_LOG, MAT_CHAR, MAT_CHAR, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_LOG_END,
        cap_end_mat=MAT_CHAR,
        segments=10,
        slant=0.05,
        phase=0.45,
    )

    # 4. Lower FRONT purlin (-Y, visible round log_end on right.png at Y=-1.18, Z=2.94)
    #    Reaches X=3.285 right behind the outer (-Y) bargeboard, snaps off charred at front breach.
    _add_purlin_beam(
        bm,
        pts_r=[
            ((3.285, -1.180, 2.940), PURLIN_R, PURLIN_R),
            ((2.350, -1.180, 2.940), PURLIN_R, PURLIN_R),
            ((0.980, -1.180, 2.935), 0.084, 0.084),
            ((0.520, -1.180, 2.920), 0.066, 0.060),
        ],
        seg_mats=[MAT_LOG, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_LOG_END,
        cap_end_mat=MAT_CHAR,
        segments=10,
        slant=0.05,
        phase=0.10,
    )

    # 5. Lower BACK purlin (+Y, visible round log_end on right.png at Y=+1.18, Z=2.94)
    #    Supports the lower intact back skirt and snaps off across the back breach rafters.
    _add_purlin_beam(
        bm,
        pts_r=[
            ((3.210, 1.180, 2.940), PURLIN_R, PURLIN_R),
            ((2.350, 1.180, 2.940), PURLIN_R, PURLIN_R),
            ((0.800, 1.180, 2.935), 0.084, 0.084),
            ((0.150, 1.220, 2.890), 0.074, 0.070),
            ((-0.340, 1.260, 2.840), 0.056, 0.052),
        ],
        seg_mats=[MAT_LOG, MAT_CHAR, MAT_CHAR, MAT_CHAR],
        cap_start_mat=MAT_LOG_END,
        cap_end_mat=MAT_CHAR,
        segments=10,
        slant=0.05,
        phase=0.60,
    )

    # 6. Lower FRONT broken diagonal cross-strut (framed cleanly along right breach edge, X >= +0.17 m
    #    so the central ruined stone hearth stays unobstructed from the 55-deg game camera):
    #    Anchored deep inside intact front roof, crossing front rafters down onto front wall top plate
    #    (Y=-WALL_HALF_Y=-1.56, Z=WALL_TOP_Z=2.45).
    _add_charred_strut(
        bm,
        points=[
            (1.20, -0.92, 3.34),
            (0.74, -1.14, 3.08),
            (0.38, -1.36, 2.81),
            (0.22, -1.56, 2.41),
        ],
        widths=[0.095, 0.094, 0.090, 0.078],
        heights=[0.115, 0.114, 0.108, 0.094],
        mat_idx=MAT_CHAR,
    )

    # 7. Second tilted broken diagonal cross-strut on BACK slope (+Y, visible in back.png & hero_3q.png):
    #    Anchored inside intact back roof, crossing back rafters down to back wall top plate.
    _add_charred_strut(
        bm,
        points=[
            (1.08, 0.98, 3.28),
            (0.55, 1.16, 3.09),
            (0.15, 1.32, 2.89),
            (-0.42, 1.56, 2.41),
        ],
        widths=[0.092, 0.092, 0.088, 0.076],
        heights=[0.110, 0.110, 0.104, 0.090],
        mat_idx=MAT_CHAR,
    )

    o = obj_from_bm("BI2_roof_purlins", bm, col, _materials())
    finish_shading(o, angle_deg=35)
    return o


def _add_slope_charred_rafter(bm, x_top, x_bot, y_top_abs, y_bot_abs, side_sign,
                              w=0.115, d_top=0.120, h_perp=0.148, seed=0):
    """Build one charred breach rafter lying STRICTLY IN THE EXACT 47.95-deg ROOF PLANE
    (ROOF_SLOPE=1.1085), meeting the charred ridge pole at Y=0 (Z_top=4.36, Z_bot=4.14)
    and seated directly onto the wall top plate at |Y|=WALL_HALF_Y=1.56 (Z_bot=2.41 <= 2.45)."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))

    p_top_surf = Vector((x_top, side_sign * y_top_abs, _roof_z(y_top_abs)))
    p_bot_surf = Vector((x_bot, side_sign * y_bot_abs, _roof_z(y_bot_abs)))
    ax = (p_top_surf - p_bot_surf).normalized()
    sv = n_in.cross(ax).normalized()
    uv = -n_in

    ts = [0.0, 0.30, 0.65, 0.88, 1.0]
    w_scales = [1.02, 0.99, 0.96, 0.92, 0.84]
    h_scales = [1.02, 1.00, 0.98, 0.93, 0.82]

    stations = []
    for t, ws, hs in zip(ts, w_scales, h_scales):
        ya = y_bot_abs + (y_top_abs - y_bot_abs) * t
        xa = x_bot + (x_top - x_bot) * t
        h_loc = h_perp * hs
        p_surf = Vector((xa, side_sign * ya, _roof_z(ya)))
        p_mid = p_surf + n_in * (d_top + 0.5 * h_loc)
        if 0.1 < t < 0.92:
            p_mid += sv * rnd.uniform(-0.005, 0.005)
        stations.append((p_mid, sv, uv, w * ws, h_loc))

    _add_rect_loft(bm, stations, seg_mats=[MAT_CHAR] * (len(stations) - 1),
                   cap_start_mat=MAT_CHAR, cap_end_mat=MAT_CHAR)


def _add_cap_rafter(bm, x_pos, side_sign, y_top=0.04, y_bot=2.04, mat_idx=MAT_TIMBER):
    """Concealed structural rafter under intact right roof at exact 47.95-deg slope:
    top at d_top=0.080 (embedded 10 mm into batten bottom 0.090, strictly clear of planks & sheathing),
    deepening cleanly at |Y|=1.56 to seat solidly onto WALL_TOP_Z=2.450 (and WALL_UPPER_Z=2.780),
    then tapering neatly inside the eaves line."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    sx_vec = Vector((1.0, 0.0, 0.0))

    ys = sorted(set([y_top, y_bot] + [y for y in (0.65, 1.56, 1.80) if y_top + 0.06 < y < y_bot - 0.06]))

    def perp_depth(ya):
        if ya <= 0.65:
            return 0.155
        if ya <= 1.58:
            return 0.155 + 0.095 * ((ya - 0.65) / 0.93)  # reaches 0.250 at |Y|=1.56 -> Z_bot=2.318 into walls!
        if ya <= 1.80:
            return 0.250 - 0.130 * ((ya - 1.58) / 0.22)  # rises cleanly clear of outer wall log
        return max(0.060, 0.120 - 0.060 * ((ya - 1.80) / 0.24))  # strictly hidden above plank eave Z=2.08

    d_top = 0.080
    stations = []
    for ya in ys:
        d = perp_depth(ya)
        p_surf = Vector((x_pos, side_sign * ya, _roof_z(ya)))
        p_mid = p_surf + n_in * (d_top + 0.5 * d)
        stations.append((p_mid, sx_vec, -n_in, 0.096, d))

    _add_rect_loft(bm, stations, seg_mats=[mat_idx] * (len(stations) - 1),
                   cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _add_batten(bm, x0, x1, y_abs, side_sign, mat_idx=MAT_TIMBER, w_slope=0.075, d_top=0.038, h_perp=0.052, x_char=None):
    """Longitudinal roof batten (обрешётка) at perpendicular depth 0.038..0.090:
    strictly non-coplanar with sheathing (0.018..0.032) and plank outer faces (0.000),
    overlapping plank inner faces (0.042..0.050) and cap rafter tops (0.080).
    When `x_char` is given (x0 < x_char < x1), the burnt left span [x0..x_char] gets MAT_CHAR."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    tang = Vector((0.0, side_sign * COS_A, -SIN_A))
    off = n_in * (d_top + 0.5 * h_perp)
    if x_char is not None and x0 + 0.02 < x_char < x1 - 0.02:
        pts = [Vector((x, side_sign * y_abs, _roof_z(y_abs))) + off for x in (x0, x_char, x1)]
        stations = [(p, tang, -n_in, w_slope, h_perp) for p in pts]
        _add_rect_loft(bm, stations, seg_mats=[MAT_CHAR, mat_idx],
                       cap_start_mat=MAT_CHAR, cap_end_mat=mat_idx)
    else:
        p0 = Vector((x0, side_sign * y_abs, _roof_z(y_abs))) + off
        p1 = Vector((x1, side_sign * y_abs, _roof_z(y_abs))) + off
        stations = [(p0, tang, -n_in, w_slope, h_perp), (p1, tang, -n_in, w_slope, h_perp)]
        _add_rect_loft(bm, stations, seg_mats=[mat_idx], cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _add_eave_stub_tail(bm, x_pos, side_sign, mat_idx=MAT_CHAR):
    """Short charred eave rafter heel tucked strictly beneath the leftmost charred eave-stub
    plank (y=1.76..2.02, Z_top <= 2.53), seated directly into the wall top log at |Y|=1.56,
    Z=2.40 <= WALL_TOP_Z=2.45 and engaging the lower eave batten at y_abs=1.98."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    sx_vec = Vector((1.0, 0.0, 0.0))
    d_top = 0.080
    # At y=1.76, d_bot=0.275 -> |Y|=1.556, Z=2.405 (seated solidly into wall top log!);
    # tapers cleanly to d=0.075 at y=2.02 (tucked strictly behind plank eaves Z=2.08).
    stations = []
    for ya, d in ((1.76, 0.195), (1.88, 0.125), (2.02, 0.075)):
        p_surf = Vector((x_pos, side_sign * ya, _roof_z(ya)))
        p_mid = p_surf + n_in * (d_top + 0.5 * d)
        stations.append((p_mid, sx_vec, -n_in, 0.092, d))
    _add_rect_loft(bm, stations, seg_mats=[mat_idx, mat_idx], cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _build_rafters(col):
    """Build 6 exposed charred breach rafters (3 front, 3 back) strictly at exact 47.95-deg
    ROOF_SLOPE seated onto wall top plates & meeting the charred ridge pole, plus concealed
    structural framing under the intact right roof."""
    bm_exp = bmesh.new()

    # --- BACK SLOPE (+Y) EXPOSED CHARRED RAFTERS ---
    # y_top_abs=0.125 tucks cleanly into the round ridge pole flanks (no boxy nubs poking through top!);
    # y_bot_abs=1.78 seats the rafter heel dead-center on |Y|=WALL_HALF_Y=1.56 at Z_in=2.39 <= WALL_TOP_Z=2.45!
    # 1. Leftmost leaning back rafter (balanced midpoint between front.png & back.png!)
    _add_slope_charred_rafter(
        bm_exp, x_top=-0.40, x_bot=-0.54, y_top_abs=0.125, y_bot_abs=1.78,
        side_sign=+1.0, w=0.118, d_top=0.120, h_perp=0.148, seed=11,
    )
    # 2. Central back rafter (Pair 2)
    _add_slope_charred_rafter(
        bm_exp, x_top=0.22, x_bot=0.14, y_top_abs=0.120, y_bot_abs=1.78,
        side_sign=+1.0, w=0.116, d_top=0.120, h_perp=0.148, seed=12,
    )
    # 3. Burn-off border back rafter supporting jagged back roof edge
    _add_slope_charred_rafter(
        bm_exp, x_top=0.72, x_bot=0.64, y_top_abs=0.125, y_bot_abs=1.78,
        side_sign=+1.0, w=0.110, d_top=0.120, h_perp=0.148, seed=13,
    )

    # --- FRONT SLOPE (-Y) EXPOSED CHARRED RAFTERS ---
    # 4. Leftmost front rafter (forms inverted-V pair with back rafter #1)
    _add_slope_charred_rafter(
        bm_exp, x_top=-0.28, x_bot=-0.25, y_top_abs=0.125, y_bot_abs=1.78,
        side_sign=-1.0, w=0.118, d_top=0.120, h_perp=0.148, seed=21,
    )
    # 5. Central front rafter (forms inverted-V pair with back rafter #2)
    _add_slope_charred_rafter(
        bm_exp, x_top=0.31, x_bot=0.38, y_top_abs=0.120, y_bot_abs=1.78,
        side_sign=-1.0, w=0.116, d_top=0.120, h_perp=0.148, seed=22,
    )
    # 6. Burn-off border front rafter supporting jagged front roof edge
    _add_slope_charred_rafter(
        bm_exp, x_top=0.88, x_bot=0.70, y_top_abs=0.125, y_bot_abs=1.78,
        side_sign=-1.0, w=0.110, d_top=0.120, h_perp=0.148, seed=23,
    )

    o_exp = obj_from_bm("BI2_roof_rafters", bm_exp, col, _materials())
    add_bevel(o_exp, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o_exp, angle_deg=35)

    # --- CONCEALED INTACT CAP FRAMING (under intact right roof) ---
    # Start at y_top=0.24 and stagger front/back X by 0.04 m (and keep right edge < 3.15, clear of batten ends)
    bm_fr = bmesh.new()
    for xr in (1.28, 1.82, 2.36, 2.74, 3.06):
        _add_cap_rafter(bm_fr, xr, -1.0, y_top=0.24, y_bot=2.02, mat_idx=MAT_TIMBER)
        _add_cap_rafter(bm_fr, xr + 0.04, +1.0, y_top=0.24, y_bot=2.02, mat_idx=MAT_TIMBER)

    # Short eave support rafters under lower burn-off skirt on back & front
    _add_cap_rafter(bm_fr, 0.78, -1.0, y_top=1.18, y_bot=2.02, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, 0.05, +1.0, y_top=1.55, y_bot=2.02, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, 0.56, +1.0, y_top=0.95, y_bot=2.02, mat_idx=MAT_TIMBER)
    # Tucked charred rafter heels directly supporting the leftmost short charred eave-stub planks
    _add_eave_stub_tail(bm_fr, 0.42, -1.0, mat_idx=MAT_CHAR)
    _add_eave_stub_tail(bm_fr, -0.28, +1.0, mat_idx=MAT_CHAR)

    # Longitudinal battens recessed cleanly inside burn-off margins, extending up to each slope's bargeboard;
    # lower eave battens reach x0=0.36 (front) and x0=-0.36 (back) behind the leftmost short eave-stub planks!
    _add_batten(bm_fr, 0.36, 3.27, 1.98, -1.0, MAT_TIMBER, x_char=0.68)
    _add_batten(bm_fr, 0.72, 3.27, 1.48, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, 0.90, 3.27, 0.94, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, 1.10, 3.27, 0.36, -1.0, MAT_TIMBER)

    _add_batten(bm_fr, -0.36, 3.20, 1.98, +1.0, MAT_TIMBER, x_char=0.06)
    _add_batten(bm_fr, 0.28, 3.20, 1.48, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, 0.58, 3.20, 0.94, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, 0.90, 3.20, 0.36, +1.0, MAT_TIMBER)

    o_fr = obj_from_bm("BI2_roof_framing", bm_fr, col, _materials())
    finish_shading(o_fr, angle_deg=35)
    return o_exp, o_fr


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


def _add_sheathing_strip(bm, xy_top_pairs, y_eaves, side_sign, d_top=0.018, thick=0.014):
    """Closed recessed under-sheathing panel (тес вразбежку, M('timber')) along the 47.95-deg
    slope at perpendicular depth 0.018..0.032: strictly non-coplanar with outer plank faces
    (0.000), plank undersides (0.042..0.050), and battens (0.038..0.090). Seals 100% of
    8 mm vertical plank grooves and the bargeboard seam so ZERO vertical sky slits appear."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    loops = []
    for x, y_top in xy_top_pairs:
        p_e = Vector((x, side_sign * y_eaves, _roof_z(y_eaves)))
        p_t = Vector((x, side_sign * y_top, _roof_z(y_top)))
        v0 = bm.verts.new(p_e + n_in * d_top)
        v1 = bm.verts.new(p_t + n_in * d_top)
        v2 = bm.verts.new(p_t + n_in * (d_top + thick))
        v3 = bm.verts.new(p_e + n_in * (d_top + thick))
        loops.append((v0, v1, v2, v3))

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


def _build_sheathing(col, front_profile, back_profile):
    """Build watertight dark under-sheathing panels behind both intact right roof slopes,
    tucked 25+ mm behind each slope's bargeboard inner face (front to X=+3.315, back to X=+3.250)
    and inset 26-28 cm behind jagged burnt plank tips so sheathing never pokes past notches."""
    bm = bmesh.new()
    y_eaves = PLANK_EAVES_Y - 0.030  # 2.165 (inset 3 cm above plank eaves)
    y_ridge = 0.014

    # Front slope sheathing (+0.62 .. +3.315, tucked into outer -Y bargeboard)
    f_xs = [0.62, 0.76, 0.90, 1.06, 1.18, 3.315]
    f_pairs = []
    for x in f_xs:
        z_p = _eval_profile(front_profile, x)
        y_t = y_ridge if x >= 1.18 else min(y_eaves - 0.10, _y_from_z(z_p) + 0.28)
        f_pairs.append((x, y_t))
    _add_sheathing_strip(bm, f_pairs, y_eaves, -1.0)

    # Back slope sheathing (-0.04 .. +3.250, tucked into inner +Y bargeboard)
    b_xs = [-0.04, 0.16, 0.36, 0.54, 0.72, 0.88, 1.02, 3.250]
    b_pairs = []
    for x in b_xs:
        z_p = _eval_profile(back_profile, x)
        y_t = y_ridge if x >= 1.02 else min(y_eaves - 0.10, _y_from_z(z_p) + 0.28)
        b_pairs.append((x, y_t))
    _add_sheathing_strip(bm, b_pairs, y_eaves, +1.0)

    o = obj_from_bm("BI2_roof_sheathing", bm, col, _materials())
    finish_shading(o, angle_deg=35)
    return o


def _add_roof_plank(bm, x0, x1, y_eaves, y_top, side_sign, thick,
                    mat_body, mat_tip=None, break_style=None, jagged_len=0.0, seed=0):
    """Build one closed rough-hewn vertical plank on the 47.95-deg roof slope with varied
    non-picket irregular burnt ends (`break_style` in 0..3):
      0 = steep oblique shear (angled charred break across full board width)
      1 = two-tier stepped split board (flat burnt ledge + narrower side splinter)
      2 = blunt ragged flat-burnt end (stubby uneven charred lip)
      3 = asymmetric narrow edge splinter (flush with left or right edge)
    All-quad topology, zero ngons."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    w = x1 - x0
    tip_m = mat_tip if mat_tip is not None else mat_body

    def cross_ring(ya_l, ya_r, xa, xb, th):
        p0 = Vector((xa, side_sign * ya_l, _roof_z(ya_l)))
        p1 = Vector((xb, side_sign * ya_r, _roof_z(ya_r)))
        p2 = p1 + n_in * th
        p3 = p0 + n_in * th
        return [bm.verts.new(p) for p in (p0, p1, p2, p3)]

    rings = [cross_ring(y_eaves, y_eaves, x0, x1, thick)]
    seg_mats = []

    if break_style is not None and jagged_len > 0.02:
        y_sh = min(y_eaves - 0.08, y_top + jagged_len)
        flip = (seed % 2 == 0)

        if break_style == 0:
            y_hi = y_top
            y_lo = min(y_eaves - 0.06, y_top + rnd.uniform(0.16, 0.28))
            y_mid = min(y_eaves - 0.05, y_lo + 0.14)
            rings.append(cross_ring(y_mid, y_mid, x0, x1, thick * 0.98))
            seg_mats.append(mat_body)
            if flip:
                rings.append(cross_ring(y_hi, y_lo, x0, x1, thick * 0.78))
            else:
                rings.append(cross_ring(y_lo, y_hi, x0, x1, thick * 0.78))
            seg_mats.append(tip_m)

        elif break_style == 1:
            rings.append(cross_ring(y_sh + rnd.uniform(-0.02, 0.02),
                                    y_sh + rnd.uniform(-0.02, 0.02), x0, x1, thick * 0.94))
            seg_mats.append(mat_body)
            sw = w * rnd.uniform(0.42, 0.58)
            xa, xb = (x0, x0 + sw) if flip else (x1 - sw, x1)
            y_step = max(y_top + 0.04, y_sh - 0.04)
            rings.append(cross_ring(y_step, y_step, xa, xb, thick * 0.88))
            seg_mats.append(tip_m)
            rings.append(cross_ring(y_top, y_top + rnd.uniform(-0.04, 0.04), xa, xb, thick * 0.66))
            seg_mats.append(tip_m)

        elif break_style == 2:
            y_pre = min(y_eaves - 0.06, y_top + 0.14)
            rings.append(cross_ring(y_pre, y_pre, x0, x1, thick * 0.96))
            seg_mats.append(mat_body)
            d_l = rnd.uniform(-0.04, 0.04)
            d_r = rnd.uniform(-0.04, 0.04)
            rings.append(cross_ring(max(0.01, y_top + d_l), max(0.01, y_top + d_r),
                                    x0 + 0.06 * w, x1 - 0.06 * w, thick * 0.66))
            seg_mats.append(tip_m)

        else:
            y_sl_hi = max(y_top + 0.06, y_sh - 0.08)
            y_sl_lo = min(y_eaves - 0.06, y_sh + 0.08)
            if flip:
                rings.append(cross_ring(y_sl_hi, y_sl_lo, x0, x1, thick * 0.92))
                seg_mats.append(mat_body)
                xa, xb = x0, x0 + w * rnd.uniform(0.28, 0.40)
                rings.append(cross_ring(y_top, y_top + 0.05, xa, xb, thick * 0.58))
                seg_mats.append(tip_m)
            else:
                rings.append(cross_ring(y_sl_lo, y_sl_hi, x0, x1, thick * 0.92))
                seg_mats.append(mat_body)
                xa, xb = x1 - w * rnd.uniform(0.28, 0.40), x1
                rings.append(cross_ring(y_top + 0.05, y_top, xa, xb, thick * 0.58))
                seg_mats.append(tip_m)
    else:
        rings.append(cross_ring(y_top, y_top, x0, x1, thick))
        seg_mats.append(mat_body)

    faces = []
    for k in range(len(rings) - 1):
        mi = seg_mats[k]
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
            faces.append(f)

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_body
    f1 = bm.faces.new(rings[-1])
    f1.material_index = seg_mats[-1]
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_planks(col):
    """Build individual weathered vertical roof planks (тёс) on both slopes covering the intact
    right third, with diagonal jagged burn-off profiles matching front.png and back.png.
    Every plank uses unified M('plank') so the material pass applies a seamless smooth charcoal
    burn gradient without any razor-straight mid-board material cliff."""
    bm = bmesh.new()
    rnd = random.Random(202)

    plank_w = PLANK_PITCH - PLANK_GAP

    front_profile = [
        (0.36, 2.54),
        (0.46, 2.86),
        (0.58, 3.16),
        (0.70, 3.58),
        (0.82, 3.92),
        (0.94, 4.28),
        (1.06, ROOF_RIDGE_Z),
        (3.30, ROOF_RIDGE_Z),
    ]
    back_profile = [
        (-0.34, 2.56),
        (-0.14, 2.66),
        (0.06,  2.92),
        (0.26,  3.26),
        (0.44,  3.64),
        (0.60,  3.92),
        (0.74,  4.22),
        (0.88,  ROOF_RIDGE_Z),
        (3.30,  ROOF_RIDGE_Z),
    ]

    break_seq = (1, 0, 3, 2, 0, 1, 2, 3, 1, 2, 0, 3)

    # Index each slope backward from its own bargeboard inner face so zero right-edge gap exists!
    n_slots = 18
    for idx in range(n_slots):
        # --- FRONT SLOPE (-Y) ---
        fx1 = PLANK_X_RIGHT_FRONT - idx * PLANK_PITCH
        fx0 = fx1 - plank_w
        fxc = 0.5 * (fx0 + fx1)
        y_eaves_f = PLANK_EAVES_Y + rnd.uniform(-0.016, 0.016)
        thick_f = ROOF_DECK_THICK + rnd.uniform(-0.004, 0.004)
        if fxc >= 0.36:
            if fxc >= 1.12:
                _add_roof_plank(bm, fx0, fx1, y_eaves_f, 0.008, -1.0, thick_f,
                                MAT_PLANK, break_style=None, seed=100 + idx)
            else:
                z_top = _eval_profile(front_profile, fxc) + rnd.uniform(-0.04, 0.04)
                z_top = min(ROOF_RIDGE_Z - 0.04, max(2.42, z_top))
                y_top = _y_from_z(z_top)
                jag = rnd.uniform(0.16, 0.28)
                style = break_seq[idx % len(break_seq)]
                _add_roof_plank(bm, fx0, fx1, y_eaves_f, y_top, -1.0, thick_f,
                                MAT_PLANK, mat_tip=MAT_PLANK, break_style=style, jagged_len=jag, seed=100 + idx)

        # --- BACK SLOPE (+Y) ---
        bx1 = PLANK_X_RIGHT_BACK - idx * PLANK_PITCH
        bx0 = bx1 - plank_w
        bxc = 0.5 * (bx0 + bx1)
        y_eaves_b = PLANK_EAVES_Y + rnd.uniform(-0.016, 0.016)
        thick_b = ROOF_DECK_THICK + rnd.uniform(-0.004, 0.004)
        if bxc >= -0.34:
            if bxc >= 0.94:
                _add_roof_plank(bm, bx0, bx1, y_eaves_b, 0.008, +1.0, thick_b,
                                MAT_PLANK, break_style=None, seed=300 + idx)
            else:
                z_top = _eval_profile(back_profile, bxc) + rnd.uniform(-0.04, 0.04)
                z_top = min(ROOF_RIDGE_Z - 0.04, max(2.44, z_top))
                y_top = _y_from_z(z_top)
                jag = rnd.uniform(0.14, 0.26)
                style = break_seq[(idx + 4) % len(break_seq)]
                _add_roof_plank(bm, bx0, bx1, y_eaves_b, y_top, +1.0, thick_b,
                                MAT_PLANK, mat_tip=MAT_PLANK, break_style=style, jagged_len=jag, seed=300 + idx)

    o = obj_from_bm("BI2_roof_planks", bm, col, _materials())
    add_bevel(o, width=0.004, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o, front_profile, back_profile


def _build_ridge(col):
    """Build weathered carved timber ridge cap (охлупень, M('timber')) straddling Y=0 along the
    intact ridge from X=+3.230 leftward to charred snapped beak tip at X=+0.740 (matching front.png
    & back.png slight upward rise toward right gable: Z=4.535 -> 4.575)."""
    bm = bmesh.new()
    base_prof = [
        (0.000,  0.000),
        (0.082, -0.024),
        (0.142, -0.104),
        (0.112, -0.144),
        (0.000, -0.092),
        (-0.112, -0.144),
        (-0.142, -0.104),
        (-0.082, -0.024),
    ]
    n = len(base_prof)

    # Stations from right gable crossing crotch (X=+3.298, clear of front planks at 3.286) leftward to snapped tip
    stations = [
        (3.298, 4.576, 1.00, 1.00),
        (2.400, 4.556, 1.00, 1.00),
        (1.450, 4.538, 1.00, 1.00),
        (1.000, 4.534, 0.96, 0.96),
        (0.860, 4.532, 0.80, 0.78),
        (0.740, 4.525, 0.48, 0.44),
    ]
    seg_mats = [MAT_TIMBER, MAT_TIMBER, MAT_TIMBER, MAT_CHAR, MAT_CHAR]

    loops = []
    for x, zt, sy, sz in stations:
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

    # 3 convex quads per end cap (zero ngons!)
    cap_quads = [(0, 1, 4, 7), (1, 2, 3, 4), (4, 5, 6, 7)]
    for loop, flip, mi in ((loops[0], True, MAT_TIMBER), (loops[-1], False, MAT_CHAR)):
        for q in cap_quads:
            vs = [loop[i] for i in (reversed(q) if flip else q)]
            f = bm.faces.new(vs)
            f.material_index = mi
            faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    o = obj_from_bm("BI2_roof_ridge", bm, col, _materials())
    add_bevel(o, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _add_bargeboard_plank(bm, x_base, thick, side_sign):
    """Build one heavy gable bargeboard (причелина) in YZ with exact crossed scissor finial
    reaching FINIAL_H=4.900 m, perpendicular square finial cut, wide 23 cm weathered blade,
    and bevelled eaves tip dipping to Z=1.915 at |Y|=2.21 and extending to |Y|=2.308.
    Applies subtle 0.9-deg weathered rake matching front.png & back.png right-edge profile."""
    # (y_top_u, z_top, y_bot_u, z_bot) where actual Y = side_sign * y_u
    # Negative y_u crosses past Y=0 into the opposite finial arm!
    pairs_u = [
        (-0.295, FINIAL_H, -0.462, 4.716),
        (-0.140, 4.745,    -0.312, 4.540),
        (0.000,  4.602,     0.000, 4.225),
        (0.950,  3.545,     0.950, 3.175),
        (1.850,  2.550,     1.850, 2.135),
        (2.020,  2.362,     2.005, 2.025),
        (2.214,  2.136,     2.215, 1.898),
        (2.315,  2.022,     2.310, 1.985),
    ]

    def x_rake(z):
        # +1.5 cm outward flare at eaves (Z=1.9), -1.5 cm inward at finial (Z=4.9)
        return x_base + 0.015 * ((3.40 - z) / 1.50)

    loops = []
    for yt, zt, yb, zb in pairs_u:
        xt = x_rake(zt)
        xb = x_rake(zb)
        pts = [
            (xt - 0.5 * thick, side_sign * yt, zt),
            (xt + 0.5 * thick, side_sign * yt, zt),
            (xb + 0.5 * thick, side_sign * yb, zb),
            (xb - 0.5 * thick, side_sign * yb, zb),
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
    """Build crossed gable bargeboards (причелины) on the intact +X gable with 3 mm lap
    separation so crossing faces never z-fight, tied solidly to the ridge pole & gable."""
    bm = bmesh.new()
    thick = 0.068
    # Inner plank (+Y eaves -> -Y finial): x_base = 3.255 -> X ~ 3.206..3.304
    _add_bargeboard_plank(bm, 3.255, thick, +1.0)
    # Outer plank (-Y eaves -> +Y finial, passes over in right.png!): x_base = 3.326 -> X ~ 3.277..3.375
    _add_bargeboard_plank(bm, 3.326, thick, -1.0)
    # Concealed ridge lap-pin / tie block anchoring both bargeboards cleanly into ridge pole & roof
    beam(bm, (3.08, 0.0, 4.38), (3.33, 0.0, 4.44), 0.11, 0.11, mat_index=MAT_TIMBER)

    o = obj_from_bm("BI2_roof_bargeboards", bm, col, _materials())
    add_bevel(o, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def build(sc, col):
    _build_purlins_and_struts(col)
    _build_rafters(col)
    _, f_prof, b_prof = _build_planks(col)
    _build_sheathing(col, f_prof, b_prof)
    _build_ridge(col)
    _build_bargeboards(col)
