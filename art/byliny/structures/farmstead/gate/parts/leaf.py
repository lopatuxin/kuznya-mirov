# Battered vertical-picket gate wing (swung 83.5 deg back behind left post, canted 6.5 deg inward),
# flush right-post broken forged-iron pintle hinges, and rear curved vertical iron latch/handle
# for Byliny_FarmsteadGate.
# Built by blender-part-builder; shared constants come from dims.py.

import math
import bmesh
from mathutils import Vector, Matrix

# ---------------------------------------------------------------------------
# Part-local constants (measured from ref/right.png, ref/back.png & ref/hero_3q.png, metres)
# ---------------------------------------------------------------------------

# 9 hand-split broad vertical pickets measured directly from ref/right.png:
# (yt0, yt1) at Z=1.80, (yb0, yb1) at Z=0.35, z_top, z_bot, thickness_x, top_slant, bot_slant
# Max Z=2.028, min Z=0.175 -> span 1.853 m (+4.1% of PARTS["leaf"]["size"]["z"] = 1.78 m).
PICKET_SPECS = [
    (-0.868, -0.634, -0.914, -0.660, 2.028, 0.308, 0.042, -0.006,  0.006),
    (-0.596, -0.326, -0.620, -0.363, 2.002, 0.308, 0.036, -0.010, -0.005),
    (-0.287, -0.042, -0.324, -0.080, 1.944, 0.320, 0.040,  0.005,  0.007),
    ( 0.008,  0.242, -0.028,  0.217, 1.956, 0.330, 0.035, -0.008, -0.006),
    ( 0.281,  0.537,  0.256,  0.501, 1.894, 0.258, 0.041, -0.008,  0.008),
    ( 0.577,  0.809,  0.528,  0.772, 1.868, 0.270, 0.037, -0.006, -0.006),
    ( 0.849,  1.081,  0.787,  1.044, 1.856, 0.282, 0.039,  0.005,  0.006),
    ( 1.133,  1.377,  1.083,  1.328, 1.868, 0.294, 0.036, -0.005, -0.007),
    ( 1.429,  1.670,  1.380,  1.622, 1.908, 0.175, 0.042, -0.012,  0.004),
]

# X layering in un-canted wing frame around WING_X = -1.910
# Every adjacent layer embeds >= 3 mm with >= 3 mm plane separation (zero floating, zero coplanar).
PICKET_X0 = -1.946           # outer (-X) face of pickets
RAIL_X0 = -1.918             # rails embed 4..14 mm into picket +X faces (-1.911..-1.904)
RAIL_X1 = -1.868             # rails +X face (50 mm thick timber)
BRACE_X0 = -1.913            # Z-brace inset 5 mm from RAIL_X0, embeds cleanly into all pickets
BRACE_X1 = -1.874            # Z-brace inset 6 mm from RAIL_X1 (39 mm thick timber)
STRAP_X0 = -1.872            # strap hinges embed 4 mm into RAIL_X1 (-1.868)
STRAP_X1 = -1.856            # strap hinge proud outer face (16 mm thick at hinge root)

# Horizontal rail sag trajectories measured from ref/right.png
TOP_RAIL_Y0 = -0.928
TOP_RAIL_Y1 = 1.676
TOP_RAIL_Z0 = 1.675          # center Z at Y0
TOP_RAIL_Z1 = 1.572          # center Z at Y1
TOP_RAIL_H0 = 0.172
TOP_RAIL_H1 = 0.166

BOT_RAIL_Y0 = -0.928
BOT_RAIL_Y1 = 1.650
BOT_RAIL_Z0 = 0.620          # center Z at Y0
BOT_RAIL_Z1 = 0.510          # center Z at Y1
BOT_RAIL_H0 = 0.180
BOT_RAIL_H1 = 0.170

# Inward cant of the open left gate wing (+6.5 deg inward -> ~83.5 deg open, far end X ~ -1.61 m)
WING_CANT_DEG = 6.5

# Left post hinge axis & chamfer-hugging L-pintle bracket
# Measured finished left post: flat inner face X=-1.951 (Y=-1.307..-0.969), flat rear Y=-0.931 (X=-2.355..-1.990)
LEFT_POST_INNER_X = -POST_CX + 0.5 * POST_W   # -1.955
POST_REAR_Y = PORTAL_Y + 0.5 * POST_W         # -0.934
PIN_X = -1.874
PIN_Y = -0.916
LEFT_PINTLE_X_MIN = -2.012   # rear arm seats onto flat rear face past -1.990 chamfer
LEFT_PINTLE_Y_MIN = -1.032   # inner arm seats onto flat inner face past -0.969 chamfer

# Right post broken pintle hinges (mounted flush on flat inner face Y=-1.055..-0.975, Y <= -0.968)
RIGHT_POST_INNER_X = POST_CX - 0.5 * POST_W   # +1.955 (finished post inner face ~ +1.947)
RIGHT_PLATE_Y0 = -1.055
RIGHT_PLATE_Y1 = -0.975
RIGHT_PLATE_YC = 0.5 * (RIGHT_PLATE_Y0 + RIGHT_PLATE_Y1)  # -1.015
RIGHT_UPPER_Z = 1.535
RIGHT_LOWER_Z = 0.560        # cleanly clears STONE_H = 0.440

# Rear curved vertical forged-iron latch/handle on right post back (+Y) face (ref/back.png)
# Finished right post rear face crowns around Y=-0.923; handle stays <= X=+2.188 so size.x <= 4.20 m (+4.5%)
HANDLE_X_UPPER = 2.118
HANDLE_X_LOWER = 2.132
HANDLE_X_BOW = 2.176
HANDLE_Z0 = 1.325
HANDLE_Z1 = 1.675
HANDLE_POST_Y = -0.923


def _lerp(a, b, t):
    return a + (b - a) * t


def _rail_z(y, y0, y1, z0, z1):
    t = (y - y0) / (y1 - y0)
    return _lerp(z0, z1, t)


def _rail_h(y, y0, y1, h0, h1):
    t = (y - y0) / (y1 - y0)
    return _lerp(h0, h1, t)


def _cant_matrix():
    """Rotation around the hinge vertical pintle axis (PIN_X, PIN_Y) swinging +Y inward toward +X."""
    piv = Vector((PIN_X, PIN_Y, 0.0))
    return Matrix.Translation(piv) @ Matrix.Rotation(math.radians(-WING_CANT_DEG), 4, 'Z') @ Matrix.Translation(-piv)


def _loft_quads(bm, sections, mat_index=0):
    """Loft closed 4-or-6-vert sections and cap ends cleanly with quads (zero ngons)."""
    loops = [[bm.verts.new(p) for p in sec] for sec in sections]
    n = len(sections[0])
    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            fs.append(f)

    def _cap(loop, reverse):
        if len(loop) == 4:
            verts = list(reversed(loop)) if reverse else list(loop)
            f = bm.faces.new(verts)
            f.material_index = mat_index
            fs.append(f)
        elif len(loop) == 6:
            pairs = [(0, 1, 4, 5), (1, 2, 3, 4)]
            for idx in pairs:
                verts = [loop[k] for k in (reversed(idx) if reverse else idx)]
                f = bm.faces.new(verts)
                f.material_index = mat_index
                fs.append(f)
        else:
            c = sum((v.co for v in loop), Vector((0, 0, 0))) / len(loop)
            vc = bm.verts.new(c)
            for i in range(len(loop)):
                j = (i + 1) % len(loop)
                verts = (loop[j], loop[i], vc) if reverse else (loop[i], loop[j], vc)
                f = bm.faces.new(verts)
                f.material_index = mat_index
                fs.append(f)

    _cap(loops[0], True)
    _cap(loops[-1], False)
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_chamfered_cyl(bm, p0, p1, r0, r1=None, segments=10, chamfer=0.0025, mat_index=0, phase=0.0):
    """Cylinder with chamfered end rims and triangle-fan pole caps (zero ngons, crisp without bevel mod)."""
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    vec = p1 - p0
    length = vec.length
    ax = vec.normalized()
    side = ax.cross(Vector((0, 0, 1)))
    if side.length < 1e-6:
        side = ax.cross(Vector((1, 0, 0)))
    side.normalize()
    up = side.cross(ax).normalized()

    ch = min(chamfer, length * 0.18, r0 * 0.25, r1 * 0.25)
    stations = [
        (p0, r0 - ch),
        (p0 + ax * ch, r0),
        (p1 - ax * ch, r1),
        (p1, r1 - ch),
    ]
    loops = []
    for c, r in stations:
        loops.append([
            bm.verts.new(
                c + (side * math.cos(phase + 2.0 * math.pi * i / segments)
                     + up * math.sin(phase + 2.0 * math.pi * i / segments)) * r
            )
            for i in range(segments)
        ])
    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            fs.append(f)
    va = bm.verts.new(p0)
    vb = bm.verts.new(p1)
    for i in range(segments):
        j = (i + 1) % segments
        f0 = bm.faces.new((loops[0][j], loops[0][i], va))
        f1 = bm.faces.new((loops[-1][i], loops[-1][j], vb))
        f0.material_index = mat_index
        f1.material_index = mat_index
        fs.extend((f0, f1))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_rosehead_bolt(bm, center, normal, radius=0.016, height=0.012, embed=0.006, mat_index=0):
    """Faceted 6-sided hand-forged rosehead bolt (already chamfered in geometry, 36 tris total)."""
    c = Vector(center)
    n = Vector(normal).normalized()
    t1 = n.cross(Vector((0, 0, 1)))
    if t1.length < 1e-6:
        t1 = n.cross(Vector((0, 1, 0)))
    t1.normalize()
    t2 = n.cross(t1).normalized()

    segs = 6
    rings = [
        (-embed, radius * 0.85),
        (height * 0.35, radius),
        (height * 0.80, radius * 0.52),
    ]
    loops = []
    for d, r in rings:
        cc = c + n * d
        loops.append([
            bm.verts.new(cc + (t1 * math.cos(2.0 * math.pi * i / segs + 0.3)
                               + t2 * math.sin(2.0 * math.pi * i / segs + 0.3)) * r)
            for i in range(segs)
        ])
    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            fs.append(f)
    v_bot = bm.verts.new(c - n * embed)
    v_top = bm.verts.new(c + n * height)
    for i in range(segs):
        j = (i + 1) % segs
        f0 = bm.faces.new((loops[0][j], loops[0][i], v_bot))
        f1 = bm.faces.new((loops[-1][i], loops[-1][j], v_top))
        f0.material_index = mat_index
        f1.material_index = mat_index
        fs.extend((f0, f1))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_square_nail(bm, center, normal, radius=0.010, height=0.007, embed=0.005, mat_index=0):
    """Authentic medieval hand-forged 4-sided pyramid-head nail (16 tris, zero ngons)."""
    c = Vector(center)
    n = Vector(normal).normalized()
    t1 = n.cross(Vector((0, 0, 1)))
    if t1.length < 1e-6:
        t1 = n.cross(Vector((0, 1, 0)))
    t1.normalize()
    t2 = n.cross(t1).normalized()

    segs = 4
    base_ring = [
        bm.verts.new(c - n * embed + (t1 * math.cos(math.pi * (0.25 + 0.5 * i))
                                      + t2 * math.sin(math.pi * (0.25 + 0.5 * i))) * (radius * 0.9))
        for i in range(segs)
    ]
    mid_ring = [
        bm.verts.new(c + n * (height * 0.35) + (t1 * math.cos(math.pi * (0.25 + 0.5 * i))
                                                + t2 * math.sin(math.pi * (0.25 + 0.5 * i))) * radius)
        for i in range(segs)
    ]
    v_top = bm.verts.new(c + n * height)
    fs = [bm.faces.new(list(reversed(base_ring)))]
    for i in range(segs):
        j = (i + 1) % segs
        fs.append(bm.faces.new((base_ring[i], base_ring[j], mid_ring[j], mid_ring[i])))
        fs.append(bm.faces.new((mid_ring[i], mid_ring[j], v_top)))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _build_picket(bm, idx, spec, mat_index=0):
    """Hand-split weathered vertical picket with subtle organic width/thickness variation and
    chamfered uneven top/bottom ends. Picket #9 gets the split bottom notch from right.png."""
    yt0, yt1, yb0, yb1, z_top, z_bot, thick, top_slant, bot_slant = spec
    is_notched = (idx == 8)

    def edges_at_z(z):
        u = (z - 0.35) / (1.80 - 0.35)
        return _lerp(yb0, yt0, u), _lerp(yb1, yt1, u)

    phase = idx * 1.73 + 0.4
    stations = [0.00, 0.035, 0.50, 0.965, 1.00]
    sections = []

    for s_i, t in enumerate(stations):
        z_base = _lerp(z_bot, z_top, t)
        y0, y1 = edges_at_z(z_base)
        ym = _lerp(y0, y1, 0.46)

        w_rip = 0.0025 * math.sin(phase + t * 5.2)
        x_rip = 0.0018 * math.cos(phase * 1.3 + t * 4.1)

        x_inset = 0.006 if s_i in (0, len(stations) - 1) else 0.0
        y_inset = 0.006 if s_i in (0, len(stations) - 1) else 0.0

        xa = PICKET_X0 + x_inset + x_rip
        xb = PICKET_X0 + thick - x_inset + x_rip
        ya = y0 + y_inset - w_rip
        yb = y1 - y_inset + w_rip

        dz_l = (bot_slant if t < 0.2 else (top_slant if t > 0.8 else 0.0)) * (-0.5)
        dz_r = -dz_l
        za = z_base + dz_l
        zb = z_base + dz_r
        zm = 0.5 * (za + zb)

        if is_notched:
            notch_lift = 0.022 if s_i == 0 else (0.006 if s_i == 1 else 0.0)
            sec = [
                (xa, ya, za),
                (xa, ym, zm + notch_lift),
                (xa, yb, zb),
                (xb, yb, zb),
                (xb, ym, zm + notch_lift),
                (xb, ya, za),
            ]
        else:
            sec = [
                (xa, ya, za),
                (xa, yb, zb),
                (xb, yb, zb),
                (xb, ya, za),
            ]
        sections.append(sec)

    return _loft_quads(bm, sections, mat_index=mat_index)


def _build_rail(bm, y0, y1, z0, z1, h0, h1, seed=0.0, mat_index=1):
    """Rough-hewn horizontal gate rail sagging gently from y0 to y1."""
    ts = [0.00, 0.03, 0.50, 0.97, 1.00]
    sections = []
    for i, t in enumerate(ts):
        y = _lerp(y0, y1, t)
        zc = _lerp(z0, z1, t)
        hh = 0.5 * _lerp(h0, h1, t)
        z_rip = 0.0028 * math.sin(seed + t * 6.5)
        x_rip = 0.0015 * math.cos(seed * 1.7 + t * 5.0)
        end_c = 0.006 if i == len(ts) - 1 else 0.0
        xa = RAIL_X0 + (0.003 if i == len(ts) - 1 else 0.0)
        xb = RAIL_X1 - end_c + x_rip
        za = zc - hh + end_c + z_rip
        zb = zc + hh - end_c + z_rip
        sections.append([
            (xa, y, za),
            (xb, y, za),
            (xb, y, zb),
            (xa, y, zb),
        ])
    return _loft_quads(bm, sections, mat_index=mat_index)


def _build_z_brace(bm, mat_index=1):
    """Diagonal compression Z-brace seated cleanly between bottom-hinge corner and top-far corner."""
    y_lo_left = -0.785
    y_lo_right = -0.505
    y_hi_left = 1.225
    y_hi_right = 1.505

    def bot_rail_top(y):
        return _rail_z(y, BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_Z0, BOT_RAIL_Z1) + 0.5 * _rail_h(
            y, BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_H0, BOT_RAIL_H1
        )

    def top_rail_bot(y):
        return _rail_z(y, TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_Z0, TOP_RAIL_Z1) - 0.5 * _rail_h(
            y, TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_H0, TOP_RAIL_H1
        )

    p_lo_top = Vector((0.0, y_lo_left, bot_rail_top(y_lo_left) - 0.008))
    p_lo_bot = Vector((0.0, y_lo_right, bot_rail_top(y_lo_right) - 0.008))
    p_hi_top = Vector((0.0, y_hi_left, top_rail_bot(y_hi_left) + 0.008))
    p_hi_bot = Vector((0.0, y_hi_right, top_rail_bot(y_hi_right) + 0.008))

    ts = [0.00, 0.33, 0.67, 1.00]
    sections = []
    for t in ts:
        pt = p_lo_top.lerp(p_hi_top, t)
        pb = p_lo_bot.lerp(p_hi_bot, t)
        rip = 0.002 * math.sin(t * math.pi * 2.0 + 0.6)
        xa = BRACE_X0
        xb = BRACE_X1 + rip
        sections.append([
            (xa, pb.y, pb.z),
            (xb, pb.y, pb.z),
            (xb, pt.y, pt.z),
            (xa, pt.y, pt.z),
        ])
    return _loft_quads(bm, sections, mat_index=mat_index)


def _build_left_strap_blade(bm_iron, bm_hw, z_func, mat_index=0):
    """Wing-side tapered forged-iron strap blade + spearhead finial + strap rosehead bolts.
    Built in un-canted wing space and canted with the wing around (PIN_X, PIN_Y)."""
    profile = [
        (PIN_Y,  0.054, 0.017),
        (-0.560, 0.043, 0.015),
        (-0.215, 0.032, 0.013),
        (-0.165, 0.058, 0.014),   # spearhead widest shoulders
        (-0.042, 0.005, 0.008),   # forged spearhead tip
    ]
    sections = []
    for y, hh, thick in profile:
        zc = z_func(y)
        xa = STRAP_X0
        xb = STRAP_X0 + thick
        sections.append([
            (xa, y, zc - hh),
            (xb, y, zc - hh * 0.90),
            (xb, y, zc + hh * 0.90),
            (xa, y, zc + hh),
        ])
    _loft_quads(bm_iron, sections, mat_index=mat_index)

    for y_bolt, r_b in [(-0.79, 0.015), (-0.54, 0.014), (-0.30, 0.013), (-0.155, 0.013)]:
        zc = z_func(y_bolt)
        _add_rosehead_bolt(
            bm_hw, (STRAP_X1 - 0.002, y_bolt, zc), (1, 0, 0),
            radius=r_b, height=0.011, embed=0.006, mat_index=mat_index,
        )


def _build_left_post_pintle(bm_iron, bm_hw, z_pin, mat_index=0):
    """Post-side forged corner pintle plate hugging the chamfered rear-inner corner of the
    left post (-1.990..-1.951, -0.969..-0.931), gudgeon shoulders, knuckle barrel, and vertical pin."""
    z0 = z_pin - 0.112
    z1 = z_pin + 0.112

    # Corner-wrapping forged iron strap hugging the 38 mm diagonal post chamfer cleanly with zero gap
    xy_wrap = [
        ((LEFT_PINTLE_X_MIN, -0.920), (LEFT_PINTLE_X_MIN, -0.962)),
        ((-1.984,            -0.920), (-1.992,            -0.962)),
        ((-1.940,            -0.964), (-1.986,            -0.976)),
        ((-1.940, LEFT_PINTLE_Y_MIN), (-1.986, LEFT_PINTLE_Y_MIN)),
    ]
    sections = []
    for (ox, oy), (ix, iy) in xy_wrap:
        sections.append([
            (ix, iy, z0),
            (ox, oy, z0),
            (ox, oy, z1),
            (ix, iy, z1),
        ])
    _loft_quads(bm_iron, sections, mat_index=mat_index)

    # Bolts on flat inner face (Y=-1.002 <= -0.969) and flat rear face (X=-1.998 <= -1.990)
    for dz_b in (-0.070, 0.070):
        _add_rosehead_bolt(
            bm_hw, (-1.940, -1.002, z_pin + dz_b), (1, 0, 0),
            radius=0.013, height=0.010, embed=0.006, mat_index=mat_index,
        )
        _add_rosehead_bolt(
            bm_hw, (-1.998, -0.920, z_pin + dz_b), (0, 1, 0),
            radius=0.013, height=0.010, embed=0.006, mat_index=mat_index,
        )

    # Forged hinge knuckle barrel & vertical pintle pin at (PIN_X, PIN_Y)
    _add_chamfered_cyl(
        bm_hw,
        (PIN_X, PIN_Y, z_pin - 0.060),
        (PIN_X, PIN_Y, z_pin + 0.060),
        0.023, 0.023, segments=10, chamfer=0.003, mat_index=mat_index,
    )
    _add_chamfered_cyl(
        bm_hw,
        (PIN_X, PIN_Y, z_pin - 0.095),
        (PIN_X, PIN_Y, z_pin + 0.092),
        0.013, 0.012, segments=8, chamfer=0.002, mat_index=mat_index,
    )
    # Horizontal pintle gudgeon shoulders anchoring pin back into the chamfer-wrap plate
    for dz_sh in (-0.075, 0.074):
        beam(
            bm_iron,
            (-1.972, -0.952, z_pin + dz_sh),
            (PIN_X + 0.004, PIN_Y + 0.004, z_pin + dz_sh),
            0.030, 0.024, mat_index=mat_index,
        )


def _build_wing_fasteners(bm_hw, mat_index=0):
    """Hand-forged square pyramid nail heads pinning rails across outer pickets."""
    for y_p in (0.12, 0.40, 0.69, 0.96, 1.25, 1.54):
        zt = _rail_z(y_p, TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_Z0, TOP_RAIL_Z1)
        zb = _rail_z(y_p, BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_Z0, BOT_RAIL_Z1)
        _add_square_nail(bm_hw, (RAIL_X1, y_p, zt + 0.022), (1, 0, 0), radius=0.010, height=0.007, embed=0.005, mat_index=mat_index)
        _add_square_nail(bm_hw, (RAIL_X1, y_p, zb - 0.020), (1, 0, 0), radius=0.010, height=0.007, embed=0.005, mat_index=mat_index)


def _loft_forged_ribbon(bm, pts, mat_index=0):
    """Loft a flat/bent forged iron strap through [(x, y, z, half_h, thick, roll_rad), ...]."""
    secs = []
    for px, py, pz, hh, th, roll in pts:
        cr, sr = math.cos(roll), math.sin(roll)
        ht = 0.5 * th
        corners_2d = [(-ht, -hh), (ht, -hh), (ht, hh), (-ht, hh)]
        secs.append([(px, py + u * cr - v * sr, pz + u * sr + v * cr) for u, v in corners_2d])
    return _loft_quads(bm, secs, mat_index=mat_index)


def _build_right_broken_hinges(bm_iron, bm_hw, iron_mat=0):
    """Two dark forged-iron pintle brackets mounted flush on the flat inner face of the RIGHT post
    (Y=-1.055..-0.975, safely forward of the rear corner chamfer at Y=-0.968):
    - Upper (Z=1.535): clean bent & forked torn iron strap stub + hinge collar matching hero_3q.png.
    - Lower (Z=0.560): bent empty forged-iron pintle pin cleanly above the fieldstone base collar."""
    x_emb = RIGHT_POST_INNER_X + 0.036   # +1.991 (embeds 40+ mm into right post)
    x_face = RIGHT_POST_INNER_X - 0.020  # +1.935 (proud 12 mm off rough-hewn inner face ~ +1.947)
    plate_w_y = RIGHT_PLATE_Y1 - RIGHT_PLATE_Y0  # 0.080 m

    # --- 1. UPPER RIGHT PINTLE (Z = 1.535): flush plate, collar, clean bent/forked iron strap ---
    zu = RIGHT_UPPER_Z
    box(
        bm_iron,
        (0.5 * (x_face + x_emb), RIGHT_PLATE_YC, zu),
        (x_emb - x_face, plate_w_y, 0.190),
        mat_index=iron_mat,
    )
    for dz_b in (-0.066, 0.066):
        _add_rosehead_bolt(
            bm_hw, (x_face, RIGHT_PLATE_YC, zu + dz_b), (-1, 0, 0),
            radius=0.013, height=0.010, embed=0.006, mat_index=iron_mat,
        )

    kn_c = Vector((x_face - 0.028, RIGHT_PLATE_YC, zu))
    beam(
        bm_iron,
        (x_face + 0.010, RIGHT_PLATE_YC, zu),
        (kn_c.x - 0.006, kn_c.y, zu),
        0.034, 0.040, mat_index=iron_mat,
    )
    _add_chamfered_cyl(
        bm_hw,
        (kn_c.x, kn_c.y, zu - 0.056),
        (kn_c.x, kn_c.y, zu + 0.060),
        0.018, 0.017, segments=10, chamfer=0.0025, mat_index=iron_mat,
    )

    # Unbroken neck of the bent iron strap stub (projects inward -X, droops slightly -Z, slight twist)
    neck_pts = [
        (kn_c.x + 0.004, kn_c.y,          zu,         0.032, 0.014, 0.00),
        (kn_c.x - 0.052, kn_c.y - 0.010,  zu - 0.010, 0.031, 0.013, 0.10),
        (kn_c.x - 0.108, kn_c.y - 0.022,  zu - 0.024, 0.030, 0.012, 0.18),
    ]
    _loft_forged_ribbon(bm_iron, neck_pts, mat_index=iron_mat)

    # Single forged rivet head still seated in the bent strap neck
    _add_rosehead_bolt(
        bm_hw,
        (kn_c.x - 0.068, kn_c.y - 0.020, zu - 0.014),
        (0.0, -0.98, 0.16),
        radius=0.012, height=0.009, embed=0.006, mat_index=iron_mat,
    )

    # Clean forked/split sheared iron tip (matches the dark bent forked strap on hero_3q.png)
    # Upper bent prong (longer, curling slightly downward/forward)
    prong_hi = [
        (kn_c.x - 0.100, kn_c.y - 0.020, zu - 0.006, 0.015, 0.012, 0.16),
        (kn_c.x - 0.152, kn_c.y - 0.032, zu - 0.016, 0.013, 0.011, 0.24),
        (kn_c.x - 0.205, kn_c.y - 0.042, zu - 0.032, 0.006, 0.008, 0.30),
    ]
    _loft_forged_ribbon(bm_iron, prong_hi, mat_index=iron_mat)

    # Lower bent prong (slightly shorter, splaying downward)
    prong_lo = [
        (kn_c.x - 0.100, kn_c.y - 0.021, zu - 0.038, 0.014, 0.012, 0.20),
        (kn_c.x - 0.145, kn_c.y - 0.028, zu - 0.056, 0.012, 0.010, 0.28),
        (kn_c.x - 0.184, kn_c.y - 0.032, zu - 0.076, 0.005, 0.008, 0.34),
    ]
    _loft_forged_ribbon(bm_iron, prong_lo, mat_index=iron_mat)

    # --- 2. LOWER RIGHT PINTLE (Z = 0.560): flush plate + bent empty iron pintle pin ---
    zl = RIGHT_LOWER_Z
    box(
        bm_iron,
        (0.5 * (x_face + x_emb), RIGHT_PLATE_YC, zl),
        (x_emb - x_face, plate_w_y, 0.160),
        mat_index=iron_mat,
    )
    for dz_b in (-0.054, 0.054):
        _add_rosehead_bolt(
            bm_hw, (x_face, RIGHT_PLATE_YC, zl + dz_b), (-1, 0, 0),
            radius=0.013, height=0.010, embed=0.006, mat_index=iron_mat,
        )
    arm_p0 = Vector((x_face + 0.010, RIGHT_PLATE_YC, zl - 0.010))
    arm_p1 = Vector((x_face - 0.088, RIGHT_PLATE_YC - 0.018, zl - 0.024))
    beam(bm_iron, arm_p0, arm_p1, 0.026, 0.024, mat_index=iron_mat)
    pin_base = arm_p1 + Vector((0.010, 0.002, -0.012))
    pin_tip = pin_base + Vector((-0.014, -0.010, 0.095))
    _add_chamfered_cyl(bm_hw, pin_base, pin_tip, 0.013, 0.011, segments=8, chamfer=0.002, mat_index=iron_mat)


def _build_right_rear_latch(bm_iron, bm_hw, iron_mat=0):
    """~36 cm tall curved dark forged-iron vertical latch/handle bolted onto the back (+Y)
    flat face of the right post (X ~ +2.09..+2.19, Z = 1.325..1.675), matching ref/back.png."""
    y_emb = HANDLE_POST_Y - 0.042    # -0.965 (embeds 42 mm into crowned rear post face)
    y_face = HANDLE_POST_Y + 0.013   # -0.910 (proud 13 mm off rear post face)

    # 1. Upper and lower forged mounting flanges bolted solidly into the rear post face
    z_top_fl = HANDLE_Z1 - 0.025     # 1.650
    z_bot_fl = HANDLE_Z0 + 0.028     # 1.353
    box(
        bm_iron,
        (HANDLE_X_UPPER, 0.5 * (y_emb + y_face), z_top_fl),
        (0.056, y_face - y_emb, 0.060),
        mat_index=iron_mat,
    )
    box(
        bm_iron,
        (HANDLE_X_LOWER, 0.5 * (y_emb + y_face), z_bot_fl),
        (0.062, y_face - y_emb, 0.062),
        mat_index=iron_mat,
    )
    _add_rosehead_bolt(
        bm_hw, (HANDLE_X_UPPER, y_face, z_top_fl), (0, 1, 0),
        radius=0.013, height=0.010, embed=0.006, mat_index=iron_mat,
    )
    _add_rosehead_bolt(
        bm_hw, (HANDLE_X_LOWER, y_face, z_bot_fl), (0, 1, 0),
        radius=0.013, height=0.010, embed=0.006, mat_index=iron_mat,
    )

    # 2. Curved forged-iron vertical latch/handle bar bowing cleanly outward in +Y and +X
    # Centerline points: embedded cleanly into upper flange -> arches up/out -> bowed vertical grip -> lower keeper
    curve = [
        Vector((HANDLE_X_UPPER - 0.006, y_face - 0.016, z_top_fl + 0.004)),
        Vector((HANDLE_X_UPPER + 0.008, y_face + 0.022, HANDLE_Z1 - 0.002)),
        Vector((HANDLE_X_BOW - 0.016,   y_face + 0.044, HANDLE_Z1 - 0.024)),
        Vector((HANDLE_X_BOW,           y_face + 0.052, 1.565)),
        Vector((HANDLE_X_BOW + 0.002,   y_face + 0.054, 1.495)),
        Vector((HANDLE_X_BOW - 0.010,   y_face + 0.046, 1.420)),
        Vector((HANDLE_X_LOWER + 0.014, y_face + 0.026, z_bot_fl + 0.012)),
        Vector((HANDLE_X_LOWER - 0.004, y_face - 0.016, z_bot_fl - 0.002)),
    ]
    radii = [0.012, 0.013, 0.014, 0.015, 0.015, 0.014, 0.013, 0.012]

    sections = []
    n_pts = len(curve)
    for i, (p, r) in enumerate(zip(curve, radii)):
        if i == 0:
            tan = (curve[1] - curve[0]).normalized()
        elif i == n_pts - 1:
            tan = (curve[-1] - curve[-2]).normalized()
        else:
            tan = (curve[i + 1] - curve[i - 1]).normalized()
        # Local frame perpendicular to tangent
        ref_v = Vector((1, 0, 0)) if abs(tan.x) < 0.85 else Vector((0, 0, 1))
        u = tan.cross(ref_v).normalized()
        v = tan.cross(u).normalized()
        # Slightly flattened hand-forged bar cross-section (4-vert quad loft -> clean bevels, zero ngons)
        sections.append([
            tuple(p - u * r - v * (r * 0.85)),
            tuple(p + u * r - v * (r * 0.85)),
            tuple(p + u * r + v * (r * 0.85)),
            tuple(p - u * r + v * (r * 0.85)),
        ])
    _loft_quads(bm_iron, sections, mat_index=iron_mat)

    # 3. Small forged keeper ring/hasp collar at the lower catch (matches ref/back.png silhouette)
    _add_chamfered_cyl(
        bm_hw,
        (HANDLE_X_LOWER + 0.012, y_face + 0.018, z_bot_fl - 0.016),
        (HANDLE_X_LOWER + 0.012, y_face + 0.018, z_bot_fl + 0.026),
        0.022, 0.020, segments=8, chamfer=0.003, mat_index=iron_mat,
    )


def build(sc, col):
    bm_wood = bmesh.new()
    bm_iron_wing = bmesh.new()
    bm_hw_wing = bmesh.new()
    bm_iron_post = bmesh.new()
    bm_hw_post = bmesh.new()

    # 1. Gate wing (un-canted space): 9 hand-split vertical pickets, 2 sagging rails, Z-brace
    for idx, spec in enumerate(PICKET_SPECS):
        _build_picket(bm_wood, idx, spec, mat_index=0)

    _build_rail(
        bm_wood,
        TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_Z0, TOP_RAIL_Z1, TOP_RAIL_H0, TOP_RAIL_H1,
        seed=1.1, mat_index=1,
    )
    _build_rail(
        bm_wood,
        BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_Z0, BOT_RAIL_Z1, BOT_RAIL_H0, BOT_RAIL_H1,
        seed=3.4, mat_index=1,
    )
    _build_z_brace(bm_wood, mat_index=1)

    # 2. Wing-mounted strap blades, spearhead finials, strap bolts, and outer square nails
    _build_left_strap_blade(
        bm_iron_wing, bm_hw_wing,
        lambda y: _rail_z(y, TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_Z0, TOP_RAIL_Z1),
        mat_index=0,
    )
    _build_left_strap_blade(
        bm_iron_wing, bm_hw_wing,
        lambda y: _rail_z(y, BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_Z0, BOT_RAIL_Z1),
        mat_index=0,
    )
    _build_wing_fasteners(bm_hw_wing, mat_index=0)

    # Cant the entire wing + wing straps + wing fasteners +6.5 deg inward around the hinge axis
    m_cant = _cant_matrix()
    for bm in (bm_wood, bm_iron_wing, bm_hw_wing):
        bmesh.ops.transform(bm, matrix=m_cant, verts=list(bm.verts))

    # 3. Post-mounted left pintle corner straps, knuckles & vertical pins (stay aligned with left post)
    _build_left_post_pintle(
        bm_iron_post, bm_hw_post,
        _rail_z(PIN_Y, TOP_RAIL_Y0, TOP_RAIL_Y1, TOP_RAIL_Z0, TOP_RAIL_Z1),
        mat_index=0,
    )
    _build_left_post_pintle(
        bm_iron_post, bm_hw_post,
        _rail_z(PIN_Y, BOT_RAIL_Y0, BOT_RAIL_Y1, BOT_RAIL_Z0, BOT_RAIL_Z1),
        mat_index=0,
    )

    # 4. Right post broken pintle hinges (flush on flat inner face Y=-1.055..-0.975) & rear vertical latch
    _build_right_broken_hinges(bm_iron_post, bm_hw_post, iron_mat=0)
    _build_right_rear_latch(bm_iron_post, bm_hw_post, iron_mat=0)

    # Merge wing + post iron meshes cleanly into FG_leaf_iron (beveled) and FG_leaf_iron_hw (chamfered)
    def _merge_bms(dst, src):
        tmp = bpy.data.meshes.new("_tmp_leaf_merge")
        src.to_mesh(tmp)
        src.free()
        dst.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)

    _merge_bms(bm_iron_post, bm_iron_wing)
    _merge_bms(bm_hw_post, bm_hw_wing)

    for bm in (bm_wood, bm_iron_post, bm_hw_post):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    o_wood = obj_from_bm("FG_leaf_wood", bm_wood, col, [M("plank"), M("timber")])
    o_iron = obj_from_bm("FG_leaf_iron", bm_iron_post, col, [M("iron")])
    o_hw = obj_from_bm("FG_leaf_iron_hw", bm_hw_post, col, [M("iron")])

    # Finish geometry: limited bevels on planks/timbers & straps/plates; pre-chamfered hardware
    # gets weighted normals directly to stay crisp and well under the 6,500 tri budget.
    add_bevel(o_wood, width=0.0045, segments=2, limit='ANGLE', angle_deg=42)
    finish_shading(o_wood, angle_deg=38)
    uv_box(o_wood, tile=1.0)

    add_bevel(o_iron, width=0.002, segments=2, limit='ANGLE', angle_deg=42)
    finish_shading(o_iron, angle_deg=38)
    uv_box(o_iron, tile=1.0)

    finish_shading(o_hw, angle_deg=42)
    uv_box(o_hw, tile=1.0)
