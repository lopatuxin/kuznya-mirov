# Roof of the burnt izba: 7 round purlins (слеги + конь) with charred broken stubs,
# exact 42.16-deg charred breach rafters seated on purlins & upper wall plates,
# concealed under-cap framing + recessed dark under-sheathing (тес вразбежку),
# individual rough-hewn vertical roof planks (тёс) with irregular multi-step burnt ends,
# tangential hanging scorched plank, carved ridge cap (охлупень), and notched gable
# bargeboards (причелины) with crossed finials.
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

# Roof plank eaves reach & spacing (clear of bargeboard inner face 3.854 by 6 mm -> zero coplanar)
PLANK_EAVES_Y = 2.635
PLANK_X_SPAN = 3.848
PLANK_COUNT = 30
PLANK_GAP = 0.008


def _roof_z(y_abs):
    return ROOF_RIDGE_Z - ROOF_SLOPE * y_abs


def _y_from_z(z):
    return max(0.0, (ROOF_RIDGE_Z - z) / ROOF_SLOPE)


def _materials():
    return [M("log"), M("log_end"), M("plank"), M("timber"), M("char_wood")]


def _add_round_loft(bm, stations, segments=12, seg_mats=None, cap_start_mat=None, cap_end_mat=None,
                    phase=0.0, end_slant=0.0):
    """Loft a closed circular/elliptical log or charred purlin through stations [(Vector, rx, rz), ...]
    with triangle-fan end caps (zero ngons). `end_slant` adds an oblique broken fracture angle at the tip."""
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


def _add_purlin_stub(bm, x_outer, x_char_start, x_tip, y_base, z_base, r_base,
                     tip_dy=0.0, tip_dz=0.0, mid_pts=None, is_outer_gable=True,
                     slant=0.07, seed=0):
    """Build one continuous purlin anchored at x_outer extending into the breach to x_tip,
    with a chamfered sawn log-end at x_outer and a blunt oblique-fractured charred break at x_tip.
    `x_char_start` is tucked deep inside the intact roof caps so zero pale log shows in the breach."""
    rnd = random.Random(seed)
    dir_in = 1.0 if x_tip > x_outer else -1.0
    stations = []
    seg_mats = []

    if is_outer_gable:
        stations.append(((x_outer, y_base, z_base), r_base * 0.90, r_base * 0.90))
        stations.append(((x_outer + dir_in * 0.014, y_base, z_base), r_base, r_base))
        seg_mats.append(MAT_LOG)
    else:
        stations.append(((x_outer, y_base, z_base), r_base * 0.96, r_base * 0.96))

    stations.append(((x_char_start, y_base, z_base), r_base * 0.96, r_base * 0.95))
    seg_mats.append(MAT_LOG if is_outer_gable else MAT_CHAR)

    if mid_pts:
        for mx, my, mz, r_scale in mid_pts:
            stations.append(((mx, my, mz), r_base * r_scale, r_base * r_scale * 0.96))
            seg_mats.append(MAT_CHAR)

    tip_p = Vector((x_tip, y_base + tip_dy, z_base + tip_dz))
    stations.append((tip_p, r_base * 0.78, r_base * 0.72))
    seg_mats.append(MAT_CHAR)

    cap0 = MAT_LOG_END if is_outer_gable else MAT_CHAR
    segs = 12 if is_outer_gable else 8
    _add_round_loft(bm, stations, segments=segs, seg_mats=seg_mats,
                    cap_start_mat=cap0, cap_end_mat=MAT_CHAR,
                    phase=rnd.uniform(0.0, math.pi / 6.0), end_slant=slant)


def _build_purlins(col):
    """Build the 7 gable-projecting round purlins at PURLIN_STATIONS (with updated ridge purlin
    Z=4.660 acting directly as the charred ridge beam across the breach!) plus internal snapped
    right-cap diagonal charred purlins. All log->char transitions tucked deep under intact caps."""
    bm = bmesh.new()

    # 0: Main ridge purlin (конь) at PURLIN_STATIONS[0] = (0.000, 4.660)
    # Visible round log_end tucked cleanly into gable bargeboard peak, continuous charred beam across breach!
    # All log->char transitions sit inside the gable walls (X=+-3.05) so zero pale log shows inside the cavity.
    y0, z0 = PURLIN_STATIONS[0]
    _add_purlin_stub(
        bm, x_outer=-3.876, x_char_start=-3.05, x_tip=0.66,
        y_base=y0, z_base=z0, r_base=PURLIN_R,
        tip_dz=-0.032,
        mid_pts=[(-0.75, y0, z0 - 0.005, 0.90), (0.05, y0, z0 - 0.015, 0.86)],
        is_outer_gable=True, slant=0.09, seed=10,
    )
    _add_purlin_stub(
        bm, x_outer=3.876, x_char_start=3.05, x_tip=1.14,
        y_base=y0, z_base=z0, r_base=PURLIN_R,
        tip_dz=-0.055,
        mid_pts=[(1.75, y0, z0 - 0.025, 0.88)],
        is_outer_gable=True, slant=-0.08, seed=11,
    )

    # 1: Front upper purlin (-0.440, 4.140)
    y1, z1 = PURLIN_STATIONS[1]
    _add_purlin_stub(
        bm, x_outer=-3.879, x_char_start=-3.05, x_tip=0.22,
        y_base=y1, z_base=z1, r_base=PURLIN_R,
        tip_dz=-0.06,
        mid_pts=[(-0.72, y1, z1 - 0.01, 0.88)],
        is_outer_gable=True, slant=0.08, seed=20,
    )
    _add_purlin_stub(
        bm, x_outer=3.873, x_char_start=3.05, x_tip=0.95,
        y_base=y1, z_base=z1, r_base=PURLIN_R,
        tip_dz=0.04,
        mid_pts=[(2.00, y1, z1 + 0.06, 0.88)],
        is_outer_gable=True, slant=-0.08, seed=21,
    )

    # 2: Back upper purlin (+0.440, 4.140)
    y2, z2 = PURLIN_STATIONS[2]
    _add_purlin_stub(
        bm, x_outer=-3.872, x_char_start=-3.05, x_tip=0.08,
        y_base=y2, z_base=z2, r_base=PURLIN_R,
        tip_dz=-0.04,
        mid_pts=[(-0.82, y2, z2 - 0.01, 0.88)],
        is_outer_gable=True, slant=0.08, seed=30,
    )
    _add_purlin_stub(
        bm, x_outer=3.878, x_char_start=3.05, x_tip=0.96,
        y_base=y2, z_base=z2, r_base=PURLIN_R,
        tip_dz=0.04,
        mid_pts=[(1.82, y2, z2 + 0.06, 0.88)],
        is_outer_gable=True, slant=-0.08, seed=31,
    )

    # 3: Front middle purlin (-0.900, 3.700)
    y3, z3 = PURLIN_STATIONS[3]
    _add_purlin_stub(
        bm, x_outer=-3.881, x_char_start=-3.05, x_tip=0.35,
        y_base=y3, z_base=z3, r_base=PURLIN_R,
        tip_dz=-0.03,
        is_outer_gable=True, slant=0.07, seed=40,
    )
    _add_purlin_stub(
        bm, x_outer=3.874, x_char_start=3.05, x_tip=2.04,
        y_base=y3, z_base=z3, r_base=PURLIN_R,
        tip_dz=-0.02,
        is_outer_gable=True, slant=-0.06, seed=41,
    )

    # 4: Back middle purlin (+0.900, 3.700)
    y4, z4 = PURLIN_STATIONS[4]
    _add_purlin_stub(
        bm, x_outer=-3.875, x_char_start=-3.05, x_tip=-0.76,
        y_base=y4, z_base=z4, r_base=PURLIN_R,
        tip_dz=-0.02, is_outer_gable=True, slant=0.06, seed=50,
    )
    _add_purlin_stub(
        bm, x_outer=3.880, x_char_start=3.05, x_tip=1.80,
        y_base=y4, z_base=z4, r_base=PURLIN_R,
        tip_dz=-0.02, is_outer_gable=True, slant=-0.06, seed=51,
    )

    # Straight snapped drooping charred beams emerging from right (+X) cap (front.png & back.png diagonal bar)
    _add_purlin_stub(
        bm, x_outer=3.19, x_char_start=3.05, x_tip=0.60,
        y_base=-0.78, z_base=4.015, r_base=0.082,
        tip_dz=-0.30,
        mid_pts=[(2.05, -0.78, 3.935, 0.90)],
        is_outer_gable=False, slant=-0.09, seed=45,
    )
    _add_purlin_stub(
        bm, x_outer=3.19, x_char_start=3.05, x_tip=0.54,
        y_base=0.78, z_base=4.005, r_base=0.082,
        tip_dz=-0.29,
        mid_pts=[(1.82, 0.78, 3.915, 0.90)],
        is_outer_gable=False, slant=-0.09, seed=55,
    )

    # 5: Front lower purlin (-1.400, 3.200) - supports hanging plank at X=+1.67
    y5, z5 = PURLIN_STATIONS[5]
    _add_purlin_stub(
        bm, x_outer=-3.873, x_char_start=-3.05, x_tip=0.45,
        y_base=y5, z_base=z5, r_base=PURLIN_R,
        tip_dz=-0.03, is_outer_gable=True, slant=0.07, seed=60,
    )
    _add_purlin_stub(
        bm, x_outer=3.877, x_char_start=3.05, x_tip=1.22,
        y_base=y5, z_base=z5, r_base=PURLIN_R,
        tip_dz=-0.02, mid_pts=[(1.72, y5, z5 - 0.005, 0.92)],
        is_outer_gable=True, slant=-0.07, seed=61,
    )

    # 6: Back lower purlin (+1.400, 3.200)
    y6, z6 = PURLIN_STATIONS[6]
    _add_purlin_stub(
        bm, x_outer=-3.878, x_char_start=-3.05, x_tip=0.02,
        y_base=y6, z_base=z6, r_base=PURLIN_R,
        tip_dz=-0.03, is_outer_gable=True, slant=0.06, seed=70,
    )
    _add_purlin_stub(
        bm, x_outer=3.872, x_char_start=3.05, x_tip=0.14,
        y_base=y6, z_base=z6, r_base=PURLIN_R,
        tip_dz=-0.02, is_outer_gable=True, slant=-0.06, seed=71,
    )

    o = obj_from_bm("BI_roof_purlins", bm, col, _materials())
    finish_shading(o, angle_deg=35)
    return o


def _add_slope_charred_rafter(bm, x_top, x_bot, y_top_abs, y_bot_abs, side_sign,
                              w=0.118, d_top=0.072, h_perp=0.168, seed=0):
    """Build one charred breach rafter lying STRICTLY IN THE EXACT 42.16-deg ROOF PLANE
    (ROOF_SLOPE=0.9055), directly under the roof plank deck (`d_top=0.072`) and resting cleanly
    ON TOP of the round purlins (`d_bot=0.240`, zero slicing through purlin centers!).
    `x_top != x_bot` tilts the rafter sideways within the 42.16-deg roof plane."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))

    p_top_surf = Vector((x_top, side_sign * y_top_abs, _roof_z(y_top_abs)))
    p_bot_surf = Vector((x_bot, side_sign * y_bot_abs, _roof_z(y_bot_abs)))
    # Axis strictly inside the 42.16-deg slope plane!
    ax = (p_top_surf - p_bot_surf).normalized()
    # Side vector inside the slope plane perpendicular to ax and n_in
    sv = n_in.cross(ax).normalized()
    uv = -n_in  # outward slope normal

    ts = [0.0, 0.35, 0.72, 0.90, 1.0]
    w_scales = [1.02, 0.98, 0.95, 0.88, 0.66]
    h_scales = [1.02, 1.00, 0.96, 0.88, 0.60]

    stations = []
    for t, ws, hs in zip(ts, w_scales, h_scales):
        ya = y_bot_abs + (y_top_abs - y_bot_abs) * t
        xa = x_bot + (x_top - x_bot) * t
        # Slight deeper belly near purlin #5/#6 (|Y|=1.40) so rafter underside seats cleanly on purlin top
        extra_d = 0.026 * max(0.0, 1.0 - abs(ya - 1.40) / 0.55)
        h_loc = (h_perp + extra_d) * hs
        p_surf = Vector((xa, side_sign * ya, _roof_z(ya)))
        p_mid = p_surf + n_in * (d_top + 0.5 * h_loc)
        if 0.1 < t < 0.94:
            p_mid += sv * rnd.uniform(-0.005, 0.005)
        stations.append((p_mid, sv, uv, w * ws, h_loc))

    seg_mats = [MAT_CHAR] * (len(stations) - 1)
    _add_rect_loft(bm, stations, seg_mats=seg_mats, cap_start_mat=MAT_CHAR, cap_end_mat=MAT_CHAR)


def _add_cap_rafter(bm, x_pos, side_sign, y_top=0.16, y_bot=2.38, mat_idx=MAT_TIMBER):
    """Notched structural rafter under intact roof caps at exact 42.16-deg slope:
    top at perpendicular depth 0.078 (embedded 10 mm into batten bottom 0.088, clear of planks
    and sheathing), resting cleanly ON TOP of purlins and seated down onto WALL_UPPER_Z=3.240
    at |Y|=1.78 m (Z_bot ~ 3.04 m)."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    sx_vec = Vector((1.0, 0.0, 0.0))

    ys = sorted(set([y_top, y_bot] + [y for y in (0.45, 1.40, 1.78, 2.02) if y_top + 0.08 < y < y_bot - 0.08]))

    def perp_depth(ya):
        if ya <= 0.50:
            return 0.165
        if ya <= 1.45:
            return 0.165 + 0.042 * ((ya - 0.50) / 0.95)  # 0.165 -> 0.207 (seats cleanly on purlins #1-#6)
        if ya <= 1.82:
            return 0.207 - 0.032 * ((ya - 1.45) / 0.37)  # 0.175 at |Y|=1.78 -> Z_bot=3.016 into WALL_UPPER_Z=3.240
        return max(0.075, 0.175 - 0.100 * ((ya - 1.82) / 0.56))  # neat concealed tail above eaves Z=2.56

    d_top = 0.078
    stations = []
    for ya in ys:
        d = perp_depth(ya)
        p_surf = Vector((x_pos, side_sign * ya, _roof_z(ya)))
        p_mid = p_surf + n_in * (d_top + 0.5 * d)
        stations.append((p_mid, sx_vec, -n_in, 0.10, d))

    seg_mats = [mat_idx] * (len(stations) - 1)
    _add_rect_loft(bm, stations, seg_mats=seg_mats, cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _add_batten(bm, x0, x1, y_abs, side_sign, mat_idx=MAT_TIMBER, w_slope=0.08, d_top=0.038, h_perp=0.050):
    """Longitudinal roof batten (обрешётка) at perpendicular depth 0.038..0.088:
    strictly clear of under-sheathing (0.018..0.032) and outer plank faces (0.000),
    embedded into plank undersides (0.044..0.052) and cap rafter tops (0.078)."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    tang = Vector((0.0, side_sign * COS_A, -SIN_A))
    p0 = Vector((x0, side_sign * y_abs, _roof_z(y_abs))) + n_in * (d_top + 0.5 * h_perp)
    p1 = Vector((x1, side_sign * y_abs, _roof_z(y_abs))) + n_in * (d_top + 0.5 * h_perp)
    stations = [(p0, tang, -n_in, w_slope, h_perp), (p1, tang, -n_in, w_slope, h_perp)]
    _add_rect_loft(bm, stations, seg_mats=[mat_idx], cap_start_mat=mat_idx, cap_end_mat=mat_idx)


def _build_rafters(col):
    """Build all 4 exposed charred breach rafters strictly at exact 42.16-deg roof slope,
    resting on top of purlins and seated cleanly on upper wall plates, plus concealed cap framing."""
    bm_exp = bmesh.new()

    # Front slope (-Y) breach rafters strictly in the exact 42.16-deg roof plane!
    # 1. Front upright rafter: X=-0.76 at wall/eaves up to X=-0.70 at ridge (Z_top=4.88),
    #    extending down along 42.16 deg to |Y|=2.16 (Z=2.66..2.91) and seated on wall plate at |Y|=1.78
    _add_slope_charred_rafter(
        bm_exp, x_top=-0.70, x_bot=-0.77, y_top_abs=-0.02, y_bot_abs=2.16,
        side_sign=-1.0, w=0.120, d_top=0.072, h_perp=0.168, seed=1,
    )
    # 2. Front tilted broken rafter: leans sideways in X (+0.06 at ridge -> +0.58 at eaves)
    #    while staying STRICTLY in the 42.16-deg roof plane on top of purlins #1, #3, #5!
    _add_slope_charred_rafter(
        bm_exp, x_top=0.06, x_bot=0.58, y_top_abs=-0.02, y_bot_abs=2.16,
        side_sign=-1.0, w=0.120, d_top=0.072, h_perp=0.168, seed=2,
    )
    # Short charred notched wall-plate heel block (подкладка) under the tilted front rafter at
    # Y=-WALL_HALF_Y (-1.78), embedded cleanly into the TOP of breach rim log k=9 (Z=2.78..2.94)
    # without protruding underneath, while upright rafter X=-0.75 rests directly on intact k=10 (3.240).
    beam(bm_exp, (0.49, -WALL_HALF_Y, 2.84), (0.49, -WALL_HALF_Y, 3.09),
         0.106, 0.125, side=(1.0, 0.0, 0.0), mat_index=MAT_CHAR)

    # Back slope (+Y) breach rafters strictly at exact 42.16-deg slope seated on back WALL_UPPER_Z=3.240
    # 3. Back -X rafter at X=-0.82
    _add_slope_charred_rafter(
        bm_exp, x_top=-0.82, x_bot=-0.82, y_top_abs=-0.02, y_bot_abs=1.88,
        side_sign=+1.0, w=0.120, d_top=0.072, h_perp=0.168, seed=3,
    )
    # 4. Back center rafter at X=-0.02
    _add_slope_charred_rafter(
        bm_exp, x_top=-0.02, x_bot=-0.02, y_top_abs=-0.02, y_bot_abs=1.88,
        side_sign=+1.0, w=0.120, d_top=0.072, h_perp=0.168, seed=4,
    )

    o_exp = obj_from_bm("BI_roof_rafters", bm_exp, col, _materials())
    add_bevel(o_exp, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o_exp, angle_deg=35)

    # Concealed under-cap framing (notched rafters seated on WALL_UPPER_Z=3.240 + battens)
    bm_fr = bmesh.new()
    for xr in (-3.52, -2.56, -1.66):
        _add_cap_rafter(bm_fr, xr, -1.0, y_top=0.16, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, -1.08, -1.0, y_top=1.18, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, -0.62, -1.0, y_top=1.74, y_bot=2.38, mat_idx=MAT_TIMBER)
    for xr in (2.34, 2.98, 3.56):
        _add_cap_rafter(bm_fr, xr, -1.0, y_top=0.16, y_bot=2.38, mat_idx=MAT_TIMBER)

    for xr in (-3.42, -2.64, -1.82):
        _add_cap_rafter(bm_fr, xr, +1.0, y_top=0.16, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, -1.18, +1.0, y_top=1.38, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, 0.30, +1.0, y_top=1.36, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, 0.96, +1.0, y_top=1.30, y_bot=2.38, mat_idx=MAT_TIMBER)
    _add_cap_rafter(bm_fr, 1.58, +1.0, y_top=0.92, y_bot=2.38, mat_idx=MAT_TIMBER)
    for xr in (2.22, 2.86, 3.44):
        _add_cap_rafter(bm_fr, xr, +1.0, y_top=0.16, y_bot=2.38, mat_idx=MAT_TIMBER)

    # Longitudinal battens recessed 5+ cm inside breach edges so none poke past plank edges
    _add_batten(bm_fr, -3.82, -0.54, 2.34, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -0.58, 1.88, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -1.24, 1.22, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -1.52, 0.48, -1.0, MAT_TIMBER)

    _add_batten(bm_fr, 2.26, 3.82, 2.34, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, 2.28, 3.82, 1.88, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, 2.28, 3.82, 1.22, -1.0, MAT_TIMBER)
    _add_batten(bm_fr, 2.24, 3.82, 0.48, -1.0, MAT_TIMBER)

    _add_batten(bm_fr, -3.82, -0.84, 2.34, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -0.88, 1.88, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -1.58, 1.22, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, -3.82, -1.90, 0.48, +1.0, MAT_TIMBER)

    _add_batten(bm_fr, 0.04, 3.82, 2.34, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, 0.06, 3.82, 1.88, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, 1.44, 3.82, 1.22, +1.0, MAT_TIMBER)
    _add_batten(bm_fr, 1.98, 3.82, 0.48, +1.0, MAT_TIMBER)

    o_fr = obj_from_bm("BI_roof_framing", bm_fr, col, _materials())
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
    """Build a closed recessed under-sheathing panel (тес вразбежку, M('timber')) along the 42.16-deg
    slope at perpendicular depth 0.018..0.032 (non-coplanar with planks 0.000/0.044+ and battens 0.038+).
    Blocks all bright sky slits through 8 mm plank grooves and bargeboard seams."""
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


def _build_sheathing(col, front_left_profile, back_left_profile, back_right_profile):
    """Build the 4 recessed dark under-sheathing panels covering intact caps and extending 20+ mm
    behind both bargeboard inner faces (to X=+-3.880), stopping cleanly ~12-16 cm short of burnt tips."""
    bm = bmesh.new()
    y_eaves = 2.600
    y_ridge = 0.016

    # 1. Front-left cap sheathing (-3.880 .. -0.54)
    fl_xs = [-3.880, -1.56, -1.35, -1.12, -0.92, -0.72, -0.54]
    fl_pairs = []
    for x in fl_xs:
        z_p = _eval_profile(front_left_profile, x)
        y_t = y_ridge if x <= -1.56 else min(y_eaves - 0.16, _y_from_z(z_p) + 0.24)
        fl_pairs.append((x, y_t))
    _add_sheathing_strip(bm, fl_pairs, y_eaves, -1.0)

    # 2. Front-right cap sheathing (+2.28 .. +3.880)
    fr_pairs = [(2.28, y_ridge + 0.14), (2.42, y_ridge), (3.880, y_ridge)]
    _add_sheathing_strip(bm, fr_pairs, y_eaves, -1.0)

    # 3. Back-left cap sheathing (-3.880 .. -0.88)
    bl_xs = [-3.880, -1.96, -1.72, -1.50, -1.26, -1.04, -0.88]
    bl_pairs = []
    for x in bl_xs:
        z_p = _eval_profile(back_left_profile, x)
        y_t = y_ridge if x <= -1.96 else min(y_eaves - 0.16, _y_from_z(z_p) + 0.24)
        bl_pairs.append((x, y_t))
    _add_sheathing_strip(bm, bl_pairs, y_eaves, +1.0)

    # 4. Back-right cap & lower skirt sheathing (+0.06 .. +3.880)
    br_xs = [0.06, 0.28, 0.60, 0.90, 1.16, 1.40, 1.62, 1.82, 2.02, 3.880]
    br_pairs = []
    for x in br_xs:
        z_p = _eval_profile(back_right_profile, x)
        y_t = y_ridge if x >= 2.02 else min(y_eaves - 0.16, _y_from_z(z_p) + 0.24)
        br_pairs.append((x, y_t))
    _add_sheathing_strip(bm, br_pairs, y_eaves, +1.0)

    o = obj_from_bm("BI_roof_sheathing", bm, col, _materials())
    finish_shading(o, angle_deg=35)
    return o


def _add_roof_plank(bm, x0, x1, y_eaves, y_top, side_sign, thick,
                    mat_body, break_style=None, jagged_len=0.0, seed=0):
    """Build one closed rough-hewn vertical plank on the 42.16-deg roof slope with varied
    non-picket irregular burnt ends (`break_style` in 0..3):
      0 = steep oblique shear (angled charred break across full board width)
      1 = two-tier stepped split board (flat burnt ledge + narrower side splinter)
      2 = blunt ragged flat-burnt end (stubby uneven charred lip)
      3 = asymmetric narrow edge splinter (pushed to left or right edge, never centered)
    All-quad topology, zero ngons."""
    rnd = random.Random(seed)
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    w = x1 - x0

    def cross_ring(ya_l, ya_r, xa, xb, th):
        p0 = Vector((xa, side_sign * ya_l, _roof_z(ya_l)))
        p1 = Vector((xb, side_sign * ya_r, _roof_z(ya_r)))
        p2 = p1 + n_in * th
        p3 = p0 + n_in * th
        return [bm.verts.new(p) for p in (p0, p1, p2, p3)]

    rings = [cross_ring(y_eaves, y_eaves, x0, x1, thick)]

    if break_style is not None and jagged_len > 0.02:
        y_sh = min(y_eaves - 0.08, y_top + jagged_len)
        flip = (seed % 2 == 0)

        if break_style == 0:
            # Steep oblique shear across full board width -> blunt angled end
            y_hi = y_top
            y_lo = min(y_eaves - 0.06, y_top + rnd.uniform(0.18, 0.30))
            if flip:
                rings.append(cross_ring(y_hi, y_lo, x0, x1, thick * 0.80))
            else:
                rings.append(cross_ring(y_lo, y_hi, x0, x1, thick * 0.80))

        elif break_style == 1:
            # Two-tier stepped split: full width up to shoulder, then side splinter stub (45-58% width)
            rings.append(cross_ring(y_sh + rnd.uniform(-0.02, 0.02),
                                    y_sh + rnd.uniform(-0.02, 0.02), x0, x1, thick * 0.94))
            sw = w * rnd.uniform(0.42, 0.58)
            if flip:
                xa, xb = x0, x0 + sw
            else:
                xa, xb = x1 - sw, x1
            # Short step transition so bevel stays crisp and clean
            y_step = max(y_top + 0.04, y_sh - 0.04)
            rings.append(cross_ring(y_step, y_step, xa, xb, thick * 0.88))
            rings.append(cross_ring(y_top, y_top + rnd.uniform(-0.05, 0.05), xa, xb, thick * 0.68))

        elif break_style == 2:
            # Blunt ragged flat-burnt end (subtle bevelled thinning at burnt lip, uneven across width)
            y_pre = min(y_eaves - 0.06, y_top + 0.09)
            rings.append(cross_ring(y_pre, y_pre, x0, x1, thick * 0.96))
            d_l = rnd.uniform(-0.04, 0.04)
            d_r = rnd.uniform(-0.04, 0.04)
            rings.append(cross_ring(max(0.01, y_top + d_l), max(0.01, y_top + d_r),
                                    x0 + 0.06 * w, x1 - 0.06 * w, thick * 0.66))

        else:
            # Asymmetric narrow edge splinter flush with left or right plank edge (never centered spear!)
            y_sl_hi = max(y_top + 0.06, y_sh - 0.08)
            y_sl_lo = min(y_eaves - 0.06, y_sh + 0.08)
            if flip:
                rings.append(cross_ring(y_sl_hi, y_sl_lo, x0, x1, thick * 0.92))
                xa, xb = x0, x0 + w * rnd.uniform(0.24, 0.36)
                rings.append(cross_ring(y_top, y_top + 0.05, xa, xb, thick * 0.58))
            else:
                rings.append(cross_ring(y_sl_lo, y_sl_hi, x0, x1, thick * 0.92))
                xa, xb = x1 - w * rnd.uniform(0.24, 0.36), x1
                rings.append(cross_ring(y_top + 0.05, y_top, xa, xb, thick * 0.58))
    else:
        rings.append(cross_ring(y_top, y_top, x0, x1, thick))

    faces = []
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_body
            faces.append(f)

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_body
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_body
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_burnt_border_plank_right(bm, x0, x1, y_eaves, y_top, side_sign, thick, mat_body):
    """Innermost front-right cap plank bordering the breach (X~+2.10..+2.34): irregular stepped
    fire-eaten inner (-X) margin matching ref/front.png & hero_3q.png instead of a ruler-straight edge."""
    n_in = Vector((0.0, -side_sign * SIN_A, -COS_A))
    # Stations from eaves up to ridge with irregular inward burn scallops along x0 (-X edge)
    stations = [
        (y_eaves, 0.000, thick),
        (2.15,    0.032, thick * 0.98),
        (1.65,    0.088, thick * 0.92),
        (1.18,    0.064, thick * 0.94),
        (0.68,    0.102, thick * 0.90),
        (0.26,    0.042, thick * 0.92),
        (y_top,   0.015, thick * 0.86),
    ]
    rings = []
    for ya, dx_in, th in stations:
        p0 = Vector((x0 + dx_in, side_sign * ya, _roof_z(ya)))
        p1 = Vector((x1, side_sign * ya, _roof_z(ya)))
        p2 = p1 + n_in * th
        p3 = p0 + n_in * th
        rings.append([bm.verts.new(p) for p in (p0, p1, p2, p3)])

    faces = []
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_body
            faces.append(f)

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_body
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_body
    faces.extend([f0, f1])
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_hanging_plank(bm):
    """Single isolated scorched hanging plank in the front breach (M('char_wood')):
    aligned along the exact external common tangent of purlin #5 (Y=-1.40, Z=3.20, R=0.105)
    and front breach top log k=9 (Y=-1.78, Z=2.782, R=0.154): upper end anchored solidly ON TOP
    of purlin #5 (zero air overhang), lower half grazing the OUTER face of log k=9 (~6 mm contact,
    never slicing through the wall log!)."""
    p_top = Vector((1.67, -1.466, 3.275))
    p_bot = Vector((1.84, -2.370, 2.480))
    ax = (p_bot - p_top).normalized()
    side = Vector((1.0, 0.0, 0.0))
    side = (side - ax * side.dot(ax)).normalized()
    n_out = side.cross(ax).normalized()
    if n_out.z < 0:
        n_out = -n_out

    w = 0.205
    th = 0.044
    ts = [0.0, 0.14, 0.84, 1.0]
    ws = [0.68, 0.98, 0.94, 0.72]
    ths = [0.74, 0.98, 0.94, 0.76]
    stations = [(p_top.lerp(p_bot, t), side, n_out, w * ws_i, th * th_i)
                for t, ws_i, th_i in zip(ts, ws, ths)]
    _add_rect_loft(bm, stations, seg_mats=[MAT_CHAR] * 3, cap_start_mat=MAT_CHAR, cap_end_mat=MAT_CHAR)


def _build_planks(col):
    """Build individual vertical rough-hewn roof planks (тёс) on both slopes using unified M('plank')
    for all cap boards (smooth soot gradient painted in material pass -> zero binary black/tan cliff!),
    varied irregular burnt ends, and M('char_wood') only on the isolated hanging plank."""
    bm = bmesh.new()
    rnd = random.Random(42)

    total_w = 2.0 * PLANK_X_SPAN
    pitch = (total_w + PLANK_GAP) / PLANK_COUNT
    plank_w = pitch - PLANK_GAP

    front_left_profile = [
        (-3.90, ROOF_RIDGE_Z),
        (-1.46, ROOF_RIDGE_Z),
        (-1.32, 4.40),
        (-1.12, 4.06),
        (-0.92, 3.94),
        (-0.70, 3.60),
        (-0.48, 3.46),
        (-0.42, 3.28),
    ]
    back_left_profile = [
        (-3.90, ROOF_RIDGE_Z),
        (-1.88, ROOF_RIDGE_Z),
        (-1.72, 4.60),
        (-1.50, 4.10),
        (-1.26, 3.74),
        (-1.02, 3.78),
        (-0.82, 3.52),
        (-0.75, 3.32),
    ]
    back_right_profile = [
        (-0.08, 3.28),
        (0.06, 3.46),
        (0.24, 3.86),
        (0.44, 3.88),
        (0.64, 3.80),
        (0.88, 3.92),
        (1.14, 3.88),
        (1.38, 4.34),
        (1.56, 4.18),
        (1.76, 4.62),
        (1.96, ROOF_RIDGE_Z),
        (3.90, ROOF_RIDGE_Z),
    ]

    # Non-repeating irregular burnt break style sequence (0=oblique, 1=stepped, 2=blunt, 3=edge-splinter)
    break_seq = (1, 0, 3, 2, 0, 1, 2, 3, 1, 2, 0, 3)

    for k in range(PLANK_COUNT):
        x0 = -PLANK_X_SPAN + k * pitch
        x1 = x0 + plank_w
        xc = 0.5 * (x0 + x1)

        # --- FRONT SLOPE (-Y) ---
        y_eaves_f = PLANK_EAVES_Y + rnd.uniform(-0.020, 0.020)
        thick_f = ROOF_DECK_THICK + rnd.uniform(-0.004, 0.005)
        if xc <= -0.43:
            z_top = _eval_profile(front_left_profile, xc)
            is_burnt = xc > -1.52
            if is_burnt:
                z_top = min(ROOF_RIDGE_Z - 0.05, z_top + rnd.uniform(-0.05, 0.05))
                y_top = _y_from_z(z_top)
                jag = rnd.uniform(0.18, 0.34)
                style = break_seq[k % len(break_seq)]
                _add_roof_plank(bm, x0, x1, y_eaves_f, y_top, -1.0, thick_f,
                                MAT_PLANK, break_style=style, jagged_len=jag, seed=100 + k)
            else:
                _add_roof_plank(bm, x0, x1, y_eaves_f, 0.008, -1.0, thick_f,
                                MAT_PLANK, break_style=None, seed=100 + k)
        elif xc >= 1.98 and xc < 2.12:
            # Short jagged burnt lower stub bordering the right front breach (ref/front.png)
            _add_roof_plank(bm, x0 + 0.04, x1, y_eaves_f, _y_from_z(3.04), -1.0, thick_f,
                            MAT_PLANK, break_style=3, jagged_len=0.22, seed=205)
        elif xc >= 2.12:
            if xc < 2.34:
                # Fire-eaten scalloped inner border plank on front-right cap (no ruler-straight edge!)
                _add_burnt_border_plank_right(bm, x0, x1, y_eaves_f, 0.008, -1.0, thick_f, MAT_PLANK)
            else:
                _add_roof_plank(bm, x0, x1, y_eaves_f, 0.008, -1.0, thick_f,
                                MAT_PLANK, break_style=None, seed=200 + k)

        # --- BACK SLOPE (+Y) ---
        y_eaves_b = PLANK_EAVES_Y + rnd.uniform(-0.020, 0.020)
        thick_b = ROOF_DECK_THICK + rnd.uniform(-0.004, 0.005)
        if xc <= -0.76:
            z_top = _eval_profile(back_left_profile, xc)
            is_burnt = xc > -1.92
            if is_burnt:
                z_top = min(ROOF_RIDGE_Z - 0.04, z_top + rnd.uniform(-0.05, 0.05))
                y_top = _y_from_z(z_top)
                jag = rnd.uniform(0.18, 0.34)
                style = break_seq[(k + 5) % len(break_seq)]
                _add_roof_plank(bm, x0, x1, y_eaves_b, y_top, +1.0, thick_b,
                                MAT_PLANK, break_style=style, jagged_len=jag, seed=300 + k)
            else:
                _add_roof_plank(bm, x0, x1, y_eaves_b, 0.008, +1.0, thick_b,
                                MAT_PLANK, break_style=None, seed=300 + k)
        elif xc >= -0.07:
            z_top = _eval_profile(back_right_profile, xc)
            is_burnt = xc < 1.98
            if is_burnt:
                z_top = min(ROOF_RIDGE_Z - 0.04, z_top + rnd.uniform(-0.04, 0.05))
                y_top = _y_from_z(z_top)
                jag = rnd.uniform(0.16, 0.32)
                style = break_seq[(k + 2) % len(break_seq)]
                _add_roof_plank(bm, x0, x1, y_eaves_b, y_top, +1.0, thick_b,
                                MAT_PLANK, break_style=style, jagged_len=jag, seed=400 + k)
            else:
                _add_roof_plank(bm, x0, x1, y_eaves_b, 0.008, +1.0, thick_b,
                                MAT_PLANK, break_style=None, seed=400 + k)

    _add_hanging_plank(bm)

    o = obj_from_bm("BI_roof_planks", bm, col, _materials())
    add_bevel(o, width=0.004, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o, front_left_profile, back_left_profile, back_right_profile


def _add_ridge_span(bm, x_outer, x_char_start, x_tip, tip_z_drop=0.0):
    """Build one carved wooden ridge cap (охлупень) straddling Y=0 along an intact outer ridge span.
    Capped with 3 clean convex quads (zero ngons, zero zero-area bevel faces)."""
    base_prof = [
        (0.000,  0.000),
        (0.085, -0.025),
        (0.145, -0.105),
        (0.115, -0.145),
        (0.000, -0.092),
        (-0.115, -0.145),
        (-0.145, -0.105),
        (-0.085, -0.025),
    ]
    n = len(base_prof)
    dir_in = 1.0 if x_tip > x_outer else -1.0

    def top_z_at(x):
        u = min(1.0, abs(x) / 3.92)
        z = 5.016 + 0.070 * (u * u)
        # Apply gentle drop near inner tip if requested (tightens right cap against diff_front.png)
        t_in = max(0.0, 1.0 - abs(x - x_tip) / 1.40)
        return z - tip_z_drop * (t_in * t_in)

    xs = [
        (x_outer, 1.00, 1.00),
        (x_outer + dir_in * 0.75, 1.00, 1.00),
        (x_char_start, 0.98, 0.98),
        (x_char_start + dir_in * 0.18, 0.88, 0.86),
        (x_tip, 0.56, 0.54),
    ]
    seg_mats = [MAT_TIMBER, MAT_TIMBER, MAT_CHAR, MAT_CHAR]

    loops = []
    for x, sy, sz in xs:
        zt = top_z_at(x)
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
    """Build the carved wooden ridge cap (охлупень) on both intact outer roof spans."""
    bm = bmesh.new()
    # Left ridge cap extended toward center (-1.16); right cap trimmed -3 cm near breach
    _add_ridge_span(bm, x_outer=-3.846, x_char_start=-1.46, x_tip=-1.16, tip_z_drop=0.005)
    _add_ridge_span(bm, x_outer=3.846, x_char_start=2.26, x_tip=2.00, tip_z_drop=0.030)
    o = obj_from_bm("BI_roof_ridge", bm, col, _materials())
    add_bevel(o, width=0.007, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _add_bargeboard_plank(bm, x_center, thick, side_sign):
    """Build one heavy gable bargeboard (причелина) in YZ with carved notched eaves tip
    (dipping to Z=2.302 at |Y|=2.60) and crossed scissor finial peak reaching Z=FINIAL_H (5.150).
    Inner V-bottom at Y=0 lowered to Z=4.745 so raised ridge purlin (Z=4.660, top=4.765) seats
    cleanly into the apex with ZERO dark triangular gap on right.png!"""
    pairs_u = [
        (-0.068, 5.150, -0.012, 4.970),
        (0.000,  5.098,  0.000, 4.745),
        (1.400,  3.762,  1.400, 3.475),
        (2.150,  3.046,  2.150, 2.718),
        (2.380,  2.826,  2.360, 2.475),
        (2.580,  2.634,  2.520, 2.345),
        (2.680,  2.538,  2.598, 2.302),
        (2.722,  2.496,  2.658, 2.392),
        (2.754,  2.460,  2.706, 2.382),
    ]

    x_lo = x_center - 0.5 * thick
    x_hi = x_center + 0.5 * thick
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
    """Build heavy gable bargeboards (причелины) on both -X and +X ends with 13 mm lap offset
    between front/back slopes so crossing planks never share a coplanar face."""
    bm = bmesh.new()
    thick = 0.068
    for sx in (-1.0, 1.0):
        _add_bargeboard_plank(bm, sx * 3.888, thick, -1.0)
        _add_bargeboard_plank(bm, sx * 3.901, thick, +1.0)
        beam(bm, (sx * 3.22, 0.0, 4.78), (sx * 3.895, 0.0, 4.86), 0.11, 0.11, mat_index=MAT_TIMBER)

    o = obj_from_bm("BI_roof_bargeboards", bm, col, _materials())
    add_bevel(o, width=0.006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def build(sc, col):
    _build_purlins(col)
    _build_rafters(col)
    _, fl_p, bl_p, br_p = _build_planks(col)
    _build_sheathing(col, fl_p, bl_p, br_p)
    _build_ridge(col)
    _build_bargeboards(col)
