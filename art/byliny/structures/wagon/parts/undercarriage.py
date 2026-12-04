# Undercarriage of the Byliny raided merchant wagon ("Заросший тракт").
# 4 ten-spoke wooden wheels with forged iron tires & lathe-turned banded hubs,
# front/rear chamfered axles & bolsters with iron clamp straps, longitudinal
# reach beam with curved front hound & rear sway braces, and twin tapered
# horse shafts resting cleanly on Z = 0.000 m.
# Shared dimensions come from dims.py (loaded into globals by build_part).

import math
import bpy
import bmesh
from mathutils import Vector

# Wheel & spoke geometry
WHEEL_SEGMENTS = 28          # divisible by 4 -> exact bottom vertex at Z = 0.000
HUB_SEGMENTS = 16
SPOKE_COUNT = 10
SPOKE_PHASE_DEG = 18.0       # vertical spokes at 90 deg and 270 deg (right.png)
TIRE_THICK = 0.016           # radial thickness of forged iron outer tire
TIRE_CROWN = 0.004           # slight outer tread shoulder chamfer
FELLOE_INSET_X = 0.003       # iron tire overhangs wooden felloe 3 mm per side (>2 mm coplanar tol)
FELLOE_RADIAL = 0.064        # wooden felloe radial thickness (outer embeds 2 mm into tire)

# Axles & bolsters
AXLE_F_H = 0.112             # front axle height (Z = 0.409..0.521, ref front axle_bot = 0.418)
AXLE_F_D = 0.128
AXLE_R_H = 0.120             # rear axle height (Z = 0.420..0.540)
AXLE_R_D = 0.136
BOLSTER_TOP_Z = Z_BED_BOT + 0.010  # 0.725 m: seats 10 mm cleanly into underside of body
BOLSTER_HALF_X = 0.635       # inside BOX_HALF_X_BOT (0.655), clear of wheels (0.733)
STRAP_X = 0.200              # vertical forged iron axle clamp straps (ref front/back |X|=0.18..0.22)

# Twin tapered front shafts (оглобли) — measured directly on right.png, front.png, back.png
SHAFT_TIP_X = 0.382          # centered between front.png (0.389) and back.png (0.374)
SHAFT_TIP_Z = 0.0377         # bottom front edge seats exactly on Z = 0.0000 m (clamped >= 0)
SHAFT_AXLE_X = 0.544         # where shafts cross front axle/bolster at Y_WHEEL_F
SHAFT_AXLE_Z = 0.593         # follows measured 12.6 deg slope from right.png


def _cap_quads(bm, loop, flip, mat_index):
    """Close a 4-, 6-, or 8-vertex loop using quads only (0 ngons)."""
    vs = list(reversed(loop)) if flip else list(loop)
    n = len(vs)
    faces = []
    if n == 4:
        faces.append(bm.faces.new((vs[0], vs[1], vs[2], vs[3])))
    elif n == 6:
        faces.append(bm.faces.new((vs[0], vs[1], vs[2], vs[5])))
        faces.append(bm.faces.new((vs[2], vs[3], vs[4], vs[5])))
    elif n == 8:
        faces.append(bm.faces.new((vs[0], vs[1], vs[2], vs[7])))
        faces.append(bm.faces.new((vs[2], vs[3], vs[6], vs[7])))
        faces.append(bm.faces.new((vs[3], vs[4], vs[5], vs[6])))
    else:
        c = sum((v.co for v in vs), Vector()) / n
        vc = bm.verts.new(c)
        for i in range(n):
            faces.append(bm.faces.new((vs[i], vs[(i + 1) % n], vc)))
    for f in faces:
        f.material_index = mat_index
    return faces


def _rect_4(w, h):
    """4-point CCW rectangle in local (u, v)."""
    hw, hh = w * 0.5, h * 0.5
    return [(hw, -hh), (hw, hh), (-hw, hh), (-hw, -hh)]


def _chamfer_rect(w, h, ch):
    """8-point CCW chamfered rectangle in local (u, v)."""
    hw, hh = w * 0.5, h * 0.5
    c = min(ch, hw * 0.45, hh * 0.45)
    return [
        (hw - c, -hh),
        (hw, -hh + c),
        (hw, hh - c),
        (hw - c, hh),
        (-hw + c, hh),
        (-hw, hh - c),
        (-hw, -hh + c),
        (-hw + c, -hh),
    ]


def _spoke_section(rx, rt, squareness):
    """8-point cross-section blending chamfered square (1.0) to smooth oval (0.0)."""
    sq = _chamfer_rect(rx * 2.0, rt * 2.0, min(rx, rt) * 0.34)
    ov = []
    for i in range(8):
        ang = -math.pi * 0.375 + i * (math.pi * 0.25)
        ov.append((rx * math.cos(ang), rt * math.sin(ang)))
    s = max(0.0, min(1.0, squareness))
    return [
        (sq[i][0] * s + ov[i][0] * (1.0 - s), sq[i][1] * s + ov[i][1] * (1.0 - s))
        for i in range(8)
    ]


def _frame_axes(tang, up_hint):
    up_ref = Vector(up_hint).normalized()
    u_ax = tang.cross(up_ref)
    if u_ax.length < 1e-6:
        u_ax = tang.cross(Vector((1.0, 0.0, 0.0)))
    u_ax.normalize()
    v_ax = u_ax.cross(tang).normalized()
    return u_ax, v_ax


def _loft_path(bm, pts, sections_uv, up_hint, mat_index=0, cap_start=True, cap_end=True, clamp_z0=False):
    """Loft a closed cross-section along 3D polyline `pts` with quad caps (0 ngons)."""
    pts_v = [Vector(p) for p in pts]
    loops = []
    n_pts = len(pts_v)
    for k, (p, sec) in enumerate(zip(pts_v, sections_uv)):
        if k == 0:
            tang = (pts_v[1] - pts_v[0]).normalized()
        elif k == n_pts - 1:
            tang = (pts_v[-1] - pts_v[-2]).normalized()
        else:
            t0 = (pts_v[k] - pts_v[k - 1]).normalized()
            t1 = (pts_v[k + 1] - pts_v[k]).normalized()
            tang = (t0 + t1).normalized()
        u_ax, v_ax = _frame_axes(tang, up_hint)
        ring_v = []
        for su, sv in sec:
            pos = p + u_ax * su + v_ax * sv
            if clamp_z0 and pos.z < 0.0:
                pos.z = 0.0
            ring_v.append(bm.verts.new(pos))
        loops.append(ring_v)

    faces = []
    m = len(sections_uv[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(m):
            j = (i + 1) % m
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)
    if cap_start:
        faces.extend(_cap_quads(bm, loops[0], True, mat_index))
    if cap_end:
        faces.extend(_cap_quads(bm, loops[-1], False, mat_index))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _subdiv_beam(bm, p0, p1, w0, h0, w1=None, h1=None, ch=0.012, segs=5,
                 up_hint=(0, 0, 1), mat_index=0, clamp_z0=False,
                 bevel_start=0.0, bevel_end=0.0):
    """Chamfered tapered beam subdivided into `segs` spans along length (all quads)."""
    w1 = w0 if w1 is None else w1
    h1 = h0 if h1 is None else h1
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    ts = [i / segs for i in range(segs + 1)]
    pts, secs = [], []
    if bevel_start > 0.0 and L > bevel_start * 3.0:
        t_in = bevel_start / L
        pts.append(p0)
        secs.append(_chamfer_rect(w0 - 2.0 * bevel_start, h0 - 2.0 * bevel_start, ch * 0.6))
        ts[0] = t_in
    if bevel_end > 0.0 and L > bevel_end * 3.0:
        t_out = 1.0 - bevel_end / L
        ts[-1] = t_out
    for t in ts:
        pts.append(p0.lerp(p1, t))
        w = w0 + (w1 - w0) * t
        h = h0 + (h1 - h0) * t
        secs.append(_chamfer_rect(w, h, ch))
    if bevel_end > 0.0 and L > bevel_end * 3.0:
        pts.append(p1)
        secs.append(_chamfer_rect(w1 - 2.0 * bevel_end, h1 - 2.0 * bevel_end, ch * 0.6))
    return _loft_path(bm, pts, secs, up_hint, mat_index=mat_index, clamp_z0=clamp_z0)


def _iron_bar(bm, p0, p1, w0, h0, w1=None, h1=None, segs=1, up_hint=(0, 0, 1), mat_index=1):
    """Compact 4-sided forged iron bar subdivided into `segs` spans (all quads)."""
    w1 = w0 if w1 is None else w1
    h1 = h0 if h1 is None else h1
    p0, p1 = Vector(p0), Vector(p1)
    pts, secs = [], []
    for i in range(segs + 1):
        t = i / segs
        pts.append(p0.lerp(p1, t))
        secs.append(_rect_4(w0 + (w1 - w0) * t, h0 + (h1 - h0) * t))
    return _loft_path(bm, pts, secs, up_hint, mat_index=mat_index)


def _add_iron_sleeve(bm, center, axis_vec, up_hint, w_u, h_v, band_len, thick=0.006,
                     mat_index=1, clamp_z0=False):
    """Single closed watertight hollow-rectangle forged iron collar band (32 tris, 0 ngons)."""
    c = Vector(center)
    ax = Vector(axis_vec).normalized()
    u_ax, v_ax = _frame_axes(ax, up_hint)
    hl = band_len * 0.5
    hu_i, hv_i = w_u * 0.5 - 0.002, h_v * 0.5 - 0.002  # inner wall buried 2 mm inside wood
    hu_o, hv_o = w_u * 0.5 + thick, h_v * 0.5 + thick
    corners_i = [(hu_i, -hv_i), (hu_i, hv_i), (-hu_i, hv_i), (-hu_i, -hv_i)]
    corners_o = [(hu_o, -hv_o), (hu_o, hv_o), (-hu_o, hv_o), (-hu_o, -hv_o)]

    def make_ring(off_ax, corners):
        out = []
        for su, sv in corners:
            pos = c + ax * off_ax + u_ax * su + v_ax * sv
            if clamp_z0 and pos.z < 0.0:
                pos.z = 0.0
            out.append(bm.verts.new(pos))
        return out

    o0 = make_ring(-hl, corners_o)
    o1 = make_ring(hl, corners_o)
    i0 = make_ring(-hl, corners_i)
    i1 = make_ring(hl, corners_i)
    faces = []
    for k in range(4):
        kn = (k + 1) % 4
        faces.append(bm.faces.new((o0[k], o0[kn], o1[kn], o1[k])))   # outer band wall
        faces.append(bm.faces.new((i0[kn], i0[k], i1[k], i1[kn])))   # inner wall (buried)
        faces.append(bm.faces.new((o0[kn], o0[k], i0[k], i0[kn])))   # start rim
        faces.append(bm.faces.new((o1[k], o1[kn], i1[kn], i1[k])))   # end rim
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _torus_ring_x(bm, cx, cy, cz, profile_xr, segments=WHEEL_SEGMENTS, mat_index=0):
    """Revolve closed 2D cross-section [(dx, r), ...] around X-axis through (cx, cy, cz)."""
    m = len(profile_xr)
    loops = []
    for s in range(segments):
        ang = 2.0 * math.pi * s / segments
        ca, sa = math.cos(ang), math.sin(ang)
        ring_v = []
        for dx, r in profile_xr:
            z = cz + r * sa
            if abs(z) < 1e-9:
                z = 0.0
            ring_v.append(bm.verts.new((cx + dx, cy + r * ca, z)))
        loops.append(ring_v)

    faces = []
    for s in range(segments):
        a = loops[s]
        b = loops[(s + 1) % segments]
        for i in range(m):
            j = (i + 1) % m
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _revolve_hub_x(bm, cy, cz, sx, profile, segments=HUB_SEGMENTS):
    """Lathe-turned hub along X on side `sx` (-1 or +1).
    `profile`: [(abs_x, radius, span_mat_index), ...], starting and ending at r=0 poles.
    """
    n_st = len(profile)
    rings = []
    for abs_x, r, _ in profile:
        x = sx * abs_x
        if r <= 1e-9:
            rings.append(bm.verts.new((x, cy, cz)))
        else:
            ring_v = []
            for s in range(segments):
                ang = 2.0 * math.pi * s / segments
                ring_v.append(bm.verts.new((x, cy + r * math.cos(ang), cz + r * math.sin(ang))))
            rings.append(ring_v)

    faces = []
    for k in range(n_st - 1):
        mi = profile[k][2]
        a, b = rings[k], rings[k + 1]
        if isinstance(a, bmesh.types.BMVert) and isinstance(b, list):
            for i in range(segments):
                j = (i + 1) % segments
                f = bm.faces.new((a, b[j], b[i]))
                f.material_index = mi
                faces.append(f)
        elif isinstance(a, list) and isinstance(b, bmesh.types.BMVert):
            for i in range(segments):
                j = (i + 1) % segments
                f = bm.faces.new((a[i], a[j], b))
                f.material_index = mi
                faces.append(f)
        elif isinstance(a, list) and isinstance(b, list):
            for i in range(segments):
                j = (i + 1) % segments
                f = bm.faces.new((a[i], a[j], b[j], b[i]))
                f.material_index = mi
                faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_wheel(bm, yw, r, sx):
    """Build one 10-spoke wooden wagon wheel with forged iron tire, chamfered felloe,
    tapered square-to-oval spokes, lathe-turned banded hub, and forged iron linchpin.
    Material slots: 0 = timber, 1 = iron.
    """
    zc = r
    cx = sx * WHEEL_X

    # 1. Forged iron outer tire band (mat 1), 6-pt crowned outer tread, lowest vert at Z = 0.000
    hw_t = WHEEL_RIM_W * 0.5
    r_in_t = r - TIRE_THICK
    tire_prof = [
        (-hw_t, r_in_t),
        (hw_t, r_in_t),
        (hw_t, r - TIRE_CROWN),
        (hw_t - 0.006, r),
        (-hw_t + 0.006, r),
        (-hw_t, r - TIRE_CROWN),
    ]
    _torus_ring_x(bm, cx, yw, zc, tire_prof, segments=WHEEL_SEGMENTS, mat_index=1)

    # 2. Chamfered wooden felloe rim (mat 0), seated 2 mm into tire, inset 3 mm per side in X
    hw_f = hw_t - FELLOE_INSET_X
    r_out_f = r - TIRE_THICK + 0.002
    r_in_f = r_out_f - FELLOE_RADIAL
    ch_f = 0.009
    felloe_prof = [
        (-hw_f, r_out_f),
        (hw_f, r_out_f),
        (hw_f, r_in_f + ch_f),
        (hw_f - ch_f, r_in_f),
        (-hw_f + ch_f, r_in_f),
        (-hw_f, r_in_f + ch_f),
    ]
    _torus_ring_x(bm, cx, yw, zc, felloe_prof, segments=WHEEL_SEGMENTS, mat_index=0)

    # 3. 10 tapered square-to-oval wooden spokes (mat 0), seated deep in hub & felloe
    r_root = 0.078
    r_neck = 0.140
    r_tip = r_in_f + 0.018
    sec_root = _spoke_section(0.019, 0.024, squareness=0.90)
    sec_neck = _spoke_section(0.017, 0.021, squareness=0.50)
    sec_tip = _spoke_section(0.013, 0.0155, squareness=0.05)
    for k in range(SPOKE_COUNT):
        ang = math.radians(SPOKE_PHASE_DEG + k * (360.0 / SPOKE_COUNT))
        dy, dz = math.cos(ang), math.sin(ang)
        p0 = (cx, yw + r_root * dy, zc + r_root * dz)
        p1 = (cx, yw + r_neck * dy, zc + r_neck * dz)
        p2 = (cx, yw + r_tip * dy, zc + r_tip * dz)
        _loft_path(bm, [p0, p1, p2], [sec_root, sec_neck, sec_tip],
                   up_hint=(0.0, -dz, dy), mat_index=0)

    # 4. Lathe-turned wooden hub with 3 crisp shrunk-on forged iron bands
    # Tuned to front/back union envelope (accounting for 30 mm Z offset between front & rear hubs)
    hub_prof = [
        (0.668, 0.000, 0),
        (0.674, 0.082, 0),
        (0.684, 0.088, 1),   # inner forged iron collar band
        (0.706, 0.092, 0),
        (0.709, 0.088, 0),   # inner wooden nave widening to wheel
        (0.733, 0.096, 0),
        (0.843, 0.096, 0),   # central spoke mortise barrel
        (0.854, 0.090, 1),   # outer main forged iron hub band
        (0.857, 0.094, 1),
        (0.878, 0.083, 0),
        (0.880, 0.074, 0),   # outer wooden hub barrel
        (0.903, 0.072, 1),   # outer forged iron cap ring
        (0.919, 0.068, 0),
        (0.921, 0.039, 0),   # turned protruding wooden axle nose
        (0.942, 0.035, 0),
        (HUB_OUT_X, 0.000, 0),
    ]
    _revolve_hub_x(bm, yw, zc, sx, hub_prof, segments=HUB_SEGMENTS)

    # 5. Single continuous bent forged iron outer linchpin (чека) through axle nose (0 coplanar)
    x_pin = sx * 0.931
    pin_pts = [
        (x_pin, yw, zc - 0.041),
        (x_pin, yw, zc + 0.044),
        (x_pin, yw + 0.013, zc + 0.048),
    ]
    pin_secs = [
        _rect_4(0.009, 0.008),
        _rect_4(0.012, 0.010),
        _rect_4(0.011, 0.010),
    ]
    _loft_path(bm, pin_pts, pin_secs, up_hint=(1.0, 0.0, 0.0), mat_index=1)


def _add_axle_clamp_strap(bm, x_pos, yw, z_ax, ax_h, ax_d, z_top_clamp, mat_index=1):
    """Single continuous forged iron U-strap wrapping underside of axle & sides of bolster."""
    w = 0.056   # strap width along X (local v_ax with up_hint=(1,0,0))
    th = 0.012  # strap thickness in Y-Z plane (local u_ax)
    z_bot = z_ax - ax_h * 0.5 - 0.010  # outer bottom sits at z_bot - th/2 = 0.399 (front)
    hy = ax_d * 0.5 + th * 0.5 + 0.003
    u_pts = [
        (x_pos, yw - hy - 0.006, z_top_clamp),
        (x_pos, yw - hy, z_bot + 0.008),
        (x_pos, yw - hy + 0.014, z_bot),
        (x_pos, yw + hy - 0.014, z_bot),
        (x_pos, yw + hy, z_bot + 0.008),
        (x_pos, yw + hy + 0.006, z_top_clamp),
    ]
    u_secs = [_rect_4(th, w) for _ in u_pts]
    _loft_path(bm, u_pts, u_secs, up_hint=(1.0, 0.0, 0.0), mat_index=mat_index)
    # Forged bolt heads on front & rear faces of strap
    for sy in (-1.0, 1.0):
        _iron_bar(
            bm,
            (x_pos, yw + sy * (hy + 0.004), z_ax + 0.010),
            (x_pos, yw + sy * (hy + 0.016), z_ax + 0.010),
            w0=0.018, h0=0.018, segs=1, up_hint=(0.0, 0.0, 1.0), mat_index=mat_index,
        )


def _build_wheels(sc, col, name, yw, r):
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        _add_wheel(bm, yw, r, sx)
    obj = obj_from_bm(name, bm, col, [M("timber"), M("iron")])
    finish_shading(obj, angle_deg=38)
    return obj


def _build_axles_bolsters(sc, col):
    bm = bmesh.new()

    # Front axle (6 segments along X, tapered spindles into hubs, heavy chamfered center)
    f_xs = [-0.78, -0.66, -0.34, 0.0, 0.34, 0.66, 0.78]
    f_pts = [(x, Y_WHEEL_F, Z_AXLE_F) for x in f_xs]
    f_secs = [
        _chamfer_rect(0.096, 0.096, 0.022) if abs(x) >= 0.70 else _chamfer_rect(AXLE_F_D, AXLE_F_H, 0.015)
        for x in f_xs
    ]
    _loft_path(bm, f_pts, f_secs, up_hint=(0, 0, 1), mat_index=0)

    # Rear axle (6 segments along X)
    r_xs = [-0.78, -0.66, -0.34, 0.0, 0.34, 0.66, 0.78]
    r_pts = [(x, Y_WHEEL_R, Z_AXLE_R) for x in r_xs]
    r_secs = [
        _chamfer_rect(0.102, 0.102, 0.024) if abs(x) >= 0.70 else _chamfer_rect(AXLE_R_D, AXLE_R_H, 0.016)
        for x in r_xs
    ]
    _loft_path(bm, r_pts, r_secs, up_hint=(0, 0, 1), mat_index=0)

    # Front lower fifth-wheel sandboard / turning block (seats 10 mm cleanly into front axle top)
    z_sb_bot = Z_AXLE_F + AXLE_F_H * 0.5 - 0.010
    z_sb_top = 0.605
    h_sb = z_sb_top - z_sb_bot
    _subdiv_beam(
        bm,
        (-0.56, Y_WHEEL_F, z_sb_bot + 0.5 * h_sb),
        (0.56, Y_WHEEL_F, z_sb_bot + 0.5 * h_sb),
        w0=0.145, h0=h_sb, ch=0.012, segs=4, up_hint=(0, 0, 1), mat_index=0,
    )
    # Front upper bolster beam rising cleanly to BOLSTER_TOP_Z = 0.725 m (10 mm into body)
    z_fb_bot = 0.595
    h_fb = BOLSTER_TOP_Z - z_fb_bot
    _subdiv_beam(
        bm,
        (-BOLSTER_HALF_X, Y_WHEEL_F, z_fb_bot + 0.5 * h_fb),
        (BOLSTER_HALF_X, Y_WHEEL_F, z_fb_bot + 0.5 * h_fb),
        w0=0.155, h0=h_fb, ch=0.014, segs=5, up_hint=(0, 0, 1), mat_index=0,
    )

    # Rear lower saddle block seating 12 mm into rear axle top, plus rear upper bolster to BOLSTER_TOP_Z = 0.725 m
    z_rs_bot = Z_AXLE_R + AXLE_R_H * 0.5 - 0.012
    z_rs_top = 0.605
    h_rs = z_rs_top - z_rs_bot
    _subdiv_beam(
        bm,
        (-0.56, Y_WHEEL_R, z_rs_bot + 0.5 * h_rs),
        (0.56, Y_WHEEL_R, z_rs_bot + 0.5 * h_rs),
        w0=0.150, h0=h_rs, ch=0.012, segs=4, up_hint=(0, 0, 1), mat_index=0,
    )
    z_rb_bot = 0.595
    h_rb = BOLSTER_TOP_Z - z_rb_bot
    _subdiv_beam(
        bm,
        (-BOLSTER_HALF_X, Y_WHEEL_R, z_rb_bot + 0.5 * h_rb),
        (BOLSTER_HALF_X, Y_WHEEL_R, z_rb_bot + 0.5 * h_rb),
        w0=0.160, h0=h_rb, ch=0.014, segs=5, up_hint=(0, 0, 1), mat_index=0,
    )

    # Forged iron vertical axle clamp straps (2 on front axle, 2 on rear axle at |X| = 0.20)
    for sx in (-1.0, 1.0):
        _add_axle_clamp_strap(bm, sx * STRAP_X, Y_WHEEL_F, Z_AXLE_F, AXLE_F_H, AXLE_F_D, 0.690, mat_index=1)
        _add_axle_clamp_strap(bm, sx * STRAP_X, Y_WHEEL_R, Z_AXLE_R, AXLE_R_H, AXLE_R_D, 0.695, mat_index=1)

    # Forged iron fifth-wheel kingpin bolt seated cleanly inside front axle (flush with axle bottom)
    _iron_bar(
        bm,
        (0.0, Y_WHEEL_F, Z_AXLE_F - AXLE_F_H * 0.5 + 0.005),
        (0.0, Y_WHEEL_F, BOLSTER_TOP_Z - 0.010),
        w0=0.028, h0=0.028, segs=1, up_hint=(1, 0, 0), mat_index=1,
    )

    obj = obj_from_bm("BW_under_axles_bolsters", bm, col, [M("timber"), M("iron")])
    finish_shading(obj, angle_deg=35)
    return obj


def _build_reach_hounds(sc, col):
    bm = bmesh.new()

    # 1. Central longitudinal reach beam (дрожина), 6 segments along length
    _subdiv_beam(
        bm,
        (0.0, Y_WHEEL_F - 0.04, 0.573),
        (0.0, Y_WHEEL_R + 0.04, 0.601),
        w0=0.145, h0=0.106, w1=0.148, h1=0.108,
        ch=0.014, segs=6, up_hint=(0, 0, 1), mat_index=0,
    )

    # 2. Curved front hound braces visible behind front wheel on right.png (Y=0.36..0.56, Z=0.46..0.63)
    for sx in (-1.0, 1.0):
        hound_pts = [
            (sx * 0.245, Y_WHEEL_F, Z_AXLE_F + 0.012),
            (sx * 0.220, 0.220, 0.482),
            (sx * 0.175, 0.415, 0.494),
            (sx * 0.105, 0.505, 0.542),
            (sx * 0.035, 0.580, 0.580),
        ]
        hound_secs = [_chamfer_rect(0.068, 0.068, 0.009) for _ in hound_pts]
        _loft_path(bm, hound_pts, hound_secs, up_hint=(0, 0, 1), mat_index=0)

    # Forged iron collar sleeve clamping front hound junction to reach beam (Y = 0.56)
    _add_iron_sleeve(
        bm,
        center=(0.0, 0.560, 0.582),
        axis_vec=(0.0, 1.0, 0.013),
        up_hint=(0.0, 0.0, 1.0),
        w_u=0.160, h_v=0.112, band_len=0.044, thick=0.007, mat_index=1,
    )

    # 3. Rear-mid cross-spacer block bridging reach beam up to bed underside (right.png Y=1.30..1.42)
    _subdiv_beam(
        bm,
        (-0.34, 1.360, 0.672),
        (0.34, 1.360, 0.672),
        w0=0.105, h0=0.106, ch=0.010, segs=3, up_hint=(0, 0, 1), mat_index=0,
    )

    # 4. Rear diagonal hound / sway braces from reach beam (Y=1.35) to rear axle (Y=2.015)
    for sx in (-1.0, 1.0):
        _subdiv_beam(
            bm,
            (sx * 0.045, 1.350, 0.592),
            (sx * 0.440, Y_WHEEL_R, Z_AXLE_R + 0.040),
            w0=0.072, h0=0.070, w1=0.078, h1=0.074,
            ch=0.010, segs=4, up_hint=(0, 0, 1), mat_index=0,
        )

    # Forged iron collar sleeve at rear hound junction (Y = 1.36)
    _add_iron_sleeve(
        bm,
        center=(0.0, 1.360, 0.592),
        axis_vec=(0.0, 1.0, 0.013),
        up_hint=(0.0, 0.0, 1.0),
        w_u=0.156, h_v=0.112, band_len=0.044, thick=0.007, mat_index=1,
    )

    obj = obj_from_bm("BW_under_reach_hounds", bm, col, [M("timber"), M("iron")])
    finish_shading(obj, angle_deg=35)
    return obj


def _build_shafts(sc, col):
    bm = bmesh.new()

    for sx in (-1.0, 1.0):
        p_tip = Vector((sx * SHAFT_TIP_X, Y_SHAFT_TIP, SHAFT_TIP_Z))
        p_axle = Vector((sx * SHAFT_AXLE_X, Y_WHEEL_F, SHAFT_AXLE_Z))
        p_root = Vector((sx * X_SHAFT_ROOT, Y_SHAFT_ROOT, Z_SHAFT_ROOT))

        # Main tapered wooden horse shaft (5 segments + clean bevelled wooden tip resting on Z=0.0000)
        _subdiv_beam(
            bm, p_tip, p_axle,
            w0=0.078, h0=0.080, w1=0.100, h1=0.120,
            ch=0.013, segs=5, up_hint=(0, 0, 1), mat_index=0,
            clamp_z0=True, bevel_start=0.006,
        )

        # Rear continuation from front axle mount back to cross-bar root at Y_SHAFT_ROOT
        _subdiv_beam(
            bm, p_axle - Vector((0.0, 0.04, 0.008)), p_root,
            w0=0.094, h0=0.096, w1=0.088, h1=0.090,
            ch=0.012, segs=1, up_hint=(0, 0, 1), mat_index=0,
        )

        # Forged iron axle-bracket sleeve + U-stirrup tying shaft down to front axle
        sh_dir = (p_axle - p_tip).normalized()
        _add_iron_sleeve(
            bm,
            center=p_axle - Vector((0.0, 0.02, 0.004)),
            axis_vec=sh_dir,
            up_hint=(0.0, 0.0, 1.0),
            w_u=0.102, h_v=0.122, band_len=0.048, thick=0.007, mat_index=1,
        )
        stirrup_pts = [
            (sx * SHAFT_AXLE_X, Y_WHEEL_F - 0.068, SHAFT_AXLE_Z + 0.046),
            (sx * SHAFT_AXLE_X, Y_WHEEL_F - 0.068, Z_AXLE_F - AXLE_F_H * 0.5 - 0.002),
            (sx * SHAFT_AXLE_X, Y_WHEEL_F + 0.068, Z_AXLE_F - AXLE_F_H * 0.5 - 0.002),
            (sx * SHAFT_AXLE_X, Y_WHEEL_F + 0.068, SHAFT_AXLE_Z + 0.046),
        ]
        # up_hint=(1,0,0) -> u_ax is thickness in Y-Z (0.010), v_ax is strap width along X (0.042)
        _loft_path(bm, stirrup_pts, [_rect_4(0.010, 0.042) for _ in stirrup_pts],
                   up_hint=(1.0, 0.0, 0.0), mat_index=1)

    # Transverse wooden rear shaft tie-bar at Y_SHAFT_ROOT connecting both shafts into reach beam
    _subdiv_beam(
        bm,
        (-X_SHAFT_ROOT - 0.02, Y_SHAFT_ROOT, Z_SHAFT_ROOT - 0.012),
        (X_SHAFT_ROOT + 0.02, Y_SHAFT_ROOT, Z_SHAFT_ROOT - 0.012),
        w0=0.088, h0=0.082, ch=0.010, segs=4, up_hint=(0, 0, 1), mat_index=0,
    )

    obj = obj_from_bm("BW_under_shafts", bm, col, [M("timber"), M("iron")])
    finish_shading(obj, angle_deg=35)
    return obj


def build(sc, col=None):
    if col is None:
        col = part_coll(sc, "undercarriage")
    _build_wheels(sc, col, "BW_under_wheels_front", Y_WHEEL_F, WHEEL_R_F)
    _build_wheels(sc, col, "BW_under_wheels_rear", Y_WHEEL_R, WHEEL_R_R)
    _build_axles_bolsters(sc, col)
    _build_reach_hounds(sc, col)
    _build_shafts(sc, col)
