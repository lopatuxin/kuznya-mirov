# Openings of the Byliny farmstead barn: heavy timber wide double barn doorway frame
# with overhanging lintel & ground-seated low sloped threshold sill on +X gable; two
# vertical-plank Z-braced barn doors with forged-iron strap hinges, jamb pintles, bolt
# heads & pull rings swung wide open outward (matching hero_3q.png); compact square
# upper hayloft loading hatch timber frame (hollow open cavity) + crooked sagging
# weathered Z-braced plank shutter tucked under the +X roof overhang. Shared coordinates
# come from dims.py.

# Barn double door constants
DOOR_LEAF_W = 1.032
DOOR_LEAF_Z0 = 0.168                 # 8 mm clear above ground-seated sill (DOOR_Z0=0.160)
DOOR_LEAF_Z1 = DOOR_OPEN_Z1 - 0.014  # 2.006 (14 mm shadow clearance under lintel 2.020; ~1.84 m tall)
DOOR_SWING_LEFT_DEG = 94.0           # -Y leaf swung wide outward (4 deg splayed past +X)
DOOR_SWING_RIGHT_DEG = 98.0          # +Y leaf swung wide outward (8 deg splayed past +X)
DOOR_PIVOT_X = 3.362                 # proud of +X jamb face (3.346) so hinge barrel reads cleanly
DOOR_PIVOT_Y = 1.114                 # +-Y hinge axis on jamb outer face
DOOR_RAIL_Z_LO = 0.415               # lower rail + pintle stays above stone plinth (0.280)
DOOR_RAIL_Z_HI = 1.635
DOOR_RAIL_H = 0.124

# Compact square hayloft hatch & tucked crooked shutter constants (LOFT_Y=+-0.350, LOFT_Z=2.860..3.560)
LOFT_FRAME_Y0 = LOFT_Y0 - 0.030      # -0.380 (overlaps gable cutout +-0.350 by 30 mm)
LOFT_FRAME_Y1 = LOFT_Y1 + 0.030      # +0.380
LOFT_FRAME_Z0 = LOFT_Z0 - 0.025      # 2.835
LOFT_FRAME_Z1 = LOFT_Z1 + 0.020      # 3.580 (with Z_min=0.000 -> size.z = 3.580 m, +3.8% of 3.45 m)
LOFT_FW_Y = 0.070
LOFT_OPEN_Y0 = LOFT_FRAME_Y0 + LOFT_FW_Y   # -0.310 (0.620 m clear opening width)
LOFT_OPEN_Y1 = LOFT_FRAME_Y1 - LOFT_FW_Y   # +0.310
LOFT_OPEN_Z0 = LOFT_FRAME_Z0 + 0.060       # 2.895 (0.630 m clear opening height)
LOFT_OPEN_Z1 = LOFT_FRAME_Z1 - 0.055       # 3.525

SHUTTER_H = 0.620                    # fits 0.630 m clear opening height cleanly
SHUTTER_SWING_DEG = 155.0            # 25 deg out from +X gable wall (outer tip X <= 3.62 m < 3.66 m!)
SHUTTER_SAG_DEG = 6.0                # weathered crooked sag downward on outer edge
SHUTTER_PIVOT = Vector((3.302, LOFT_OPEN_Y1 + 0.036, 2.995))  # lower hinge pivot on +Y jamb
SHUTTER_W_BOT = -0.100               # shutter bottom relative to lower hinge pivot
SHUTTER_W_TOP = SHUTTER_W_BOT + SHUTTER_H  # +0.520


def _box_bounds(bm, x0, x1, y0, y1, z0, z1, mat_index=0):
    return box(
        bm,
        (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)),
        (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
        mat_index=mat_index,
    )


def _extrude_quad(bm, pts_uv, w0, w1, plane="XZ", mat_index=0):
    return prism(
        pts_uv,
        abs(w1 - w0),
        plane=plane,
        offset=0.5 * (w0 + w1),
        bm=bm,
        mat_index=mat_index,
    )


def _add_local_box(bm, xform, u0, u1, v0, v1, z0, z1, mat_index=0):
    corners = [
        (u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0),
        (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1),
    ]
    vs = [bm.verts.new(xform(*c)) for c in corners]
    face_idx = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5),
        (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    fs = []
    for fi in face_idx:
        f = bm.faces.new([vs[i] for i in fi])
        f.material_index = mat_index
        fs.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_local_quad_extrude(bm, xform, uz_quad, v0, v1, mat_index=0):
    """Extrude a 4-vertex (u, z) polygon from v0 to v1 in local space (all quads, zero ngons)."""
    lo = [bm.verts.new(xform(u, v0, z)) for u, z in uz_quad]
    hi = [bm.verts.new(xform(u, v1, z)) for u, z in uz_quad]
    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _diag_brace_quad(u0, z0, u1, z1, width):
    """4-vertex diagonal brace polygon clipped flush against horizontal rails at z0 and z1."""
    du = u1 - u0
    dz = z1 - z0
    ln = math.hypot(du, dz)
    half_u = 0.5 * width * ln / abs(dz)
    return [
        (u0 - half_u, z0),
        (u0 + half_u, z0),
        (u1 + half_u, z1),
        (u1 - half_u, z1),
    ]


def _door_xform_fn(side):
    """Transform (u, v, z) -> world Vector for barn door leaf (side=-1 left -Y, +1 right +Y).
    u: 0 at hinge -> DOOR_LEAF_W at outer latch edge.
    v: + toward OUTSIDE face (carrying iron straps), - toward INSIDE face."""
    ang = math.radians(DOOR_SWING_LEFT_DEG if side < 0 else DOOR_SWING_RIGHT_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    eu = Vector((sa, -side * ca, 0.0))
    ev = Vector((ca, side * sa, 0.0))
    piv = Vector((DOOR_PIVOT_X, side * DOOR_PIVOT_Y, 0.0))

    def xform(u, v, z):
        return Vector((piv.x + eu.x * u + ev.x * v, piv.y + eu.y * u + ev.y * v, z))

    return xform


def _shutter_xform(u, v, w):
    """Transform shutter-local (u along width, v toward closed-outside face, w along shutter height
    from lower hinge pivot) into world space with 25-deg outward tuck and 6.0-deg downward sag."""
    ang = math.radians(SHUTTER_SWING_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    eu0 = Vector((sa, -ca, 0.0))
    ev = Vector((ca, sa, 0.0))
    sag = math.radians(SHUTTER_SAG_DEG)
    cs, ss = math.cos(sag), math.sin(sag)
    eu = eu0 * cs - Vector((0.0, 0.0, ss))
    ew = Vector((0.0, 0.0, cs)) + eu0 * ss
    return SHUTTER_PIVOT + eu * u + ev * v + ew * w


def _add_forged_strap(bm, xform, stations_u_hh, z_center, v_back, v_front, chamfer=0.004, mat_index=0):
    """All-quad forged-iron strap with hammered chamfers on v_front face."""
    n = len(stations_u_hh)
    sgn = 1.0 if v_front > v_back else -1.0
    v_sh = v_front - sgn * chamfer
    rings = []
    for i, (u, hh) in enumerate(stations_u_hh):
        u_cr = u + (chamfer if i == 0 else (-chamfer if i == n - 1 else 0.0))
        hh_cr = max(0.003, hh - chamfer)
        pts = [
            xform(u, v_back, z_center - hh),
            xform(u, v_sh, z_center - hh),
            xform(u_cr, v_front, z_center - hh_cr),
            xform(u_cr, v_front, z_center + hh_cr),
            xform(u, v_sh, z_center + hh),
            xform(u, v_back, z_center + hh),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    fs = []
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(6):
            kn = (k + 1) % 6
            fs.append(bm.faces.new((a[k], a[kn], b[kn], b[k])))

    for r, flip in ((rings[0], True), (rings[-1], False)):
        for q in ((r[0], r[1], r[4], r[5]), (r[1], r[2], r[3], r[4])):
            fs.append(bm.faces.new(list(reversed(q)) if flip else q))

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_forged_nail(bm, p_base, p_tip, r_base, r_tip, mat_index=0):
    """4-sided forged medieval rosehead bolt/nail head (all quads, zero ngons)."""
    p0, p1 = Vector(p_base), Vector(p_tip)
    ax = (p1 - p0).normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-6:
        side = ax.cross(Vector((1.0, 0.0, 0.0)))
    side.normalize()
    up = side.cross(ax).normalized()
    phase = math.pi * 0.25
    lo = [
        bm.verts.new(p0 + (side * math.cos(phase + i * math.pi * 0.5) + up * math.sin(phase + i * math.pi * 0.5)) * r_base)
        for i in range(4)
    ]
    hi = [
        bm.verts.new(p1 + (side * math.cos(phase + i * math.pi * 0.5) + up * math.sin(phase + i * math.pi * 0.5)) * r_tip)
        for i in range(4)
    ]
    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_clean_cyl(bm, p0, p1, r0, r1=None, segments=8, mat_index=0):
    """Closed cylinder with fan-triangulated caps (zero ngons)."""
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0).normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-6:
        side = ax.cross(Vector((1.0, 0.0, 0.0)))
    side.normalize()
    up = side.cross(ax).normalized()

    def loop(c, r):
        return [
            bm.verts.new(c + (side * math.cos(2.0 * math.pi * i / segments) + up * math.sin(2.0 * math.pi * i / segments)) * r)
            for i in range(segments)
        ]

    a, b = loop(p0, r0), loop(p1, r1)
    va, vb = bm.verts.new(p0), bm.verts.new(p1)
    fs = []
    for i in range(segments):
        j = (i + 1) % segments
        fs.append(bm.faces.new((a[i], a[j], b[j], b[i])))
        fs.append(bm.faces.new((a[j], a[i], va)))
        fs.append(bm.faces.new((b[i], b[j], vb)))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_ring_loop(bm, pts_3d, radius, segs=6, mat_index=0):
    """Closed tubular forged ring swept along a 3D loop (all quads)."""
    pts = [Vector(p) for p in pts_3d]
    n = len(pts)
    nrm = Vector((0.0, 0.0, 0.0))
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nrm.x += (a.y - b.y) * (a.z + b.z)
        nrm.y += (a.z - b.z) * (a.x + b.x)
        nrm.z += (a.x - b.x) * (a.y + b.y)
    if nrm.length < 1e-9:
        nrm = Vector((1.0, 0.0, 0.0))
    nrm.normalize()

    loops = []
    for i in range(n):
        prev_p = pts[(i - 1) % n]
        next_p = pts[(i + 1) % n]
        tan = (next_p - prev_p).normalized()
        rad_dir = nrm.cross(tan).normalized()
        binorm = tan.cross(rad_dir).normalized()
        ring_v = []
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            offset = (rad_dir * math.cos(th) + binorm * math.sin(th)) * radius
            ring_v.append(bm.verts.new(pts[i] + offset))
        loops.append(ring_v)

    fs = []
    for i in range(n):
        a = loops[i]
        b = loops[(i + 1) % n]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((a[s], a[sn], b[sn], b[s]))
            f.material_index = mat_index
            fs.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _finalize_obj(name, bm, col, materials, bevel_w=0.008, bevel_segs=2, angle_deg=30):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm(name, bm, col, materials)
    uv_box(obj, tile=1.0)
    if bevel_w > 0.0:
        add_bevel(obj, width=bevel_w, segments=bevel_segs, limit='ANGLE', angle_deg=angle_deg)
    finish_shading(obj, angle_deg=angle_deg)
    return obj


def _build_door_frame(col):
    bm = bmesh.new()

    # Heavy rough-hewn outer threshold sill seated flat on Z=0.000 ground (top DOOR_Z0=0.160 -> 0.146 drip)
    _extrude_quad(
        bm,
        [
            (3.135, 0.000),
            (3.395, 0.000),
            (3.395, DOOR_Z0 - 0.014),
            (3.135, DOOR_Z0),
        ],
        DOOR_Y0 - 0.025,
        DOOR_Y1 + 0.025,
        plane="XZ",
        mat_index=0,
    )
    # Inner timber step curb seated flat on Z=0.000 bridging up to interior floor (Z=0.356, X=3.006..3.152)
    # Offset >= 4 mm from interior floor (0.360), joists (0.352) and frame (X=2.998) -> zero coplanar touch
    _box_bounds(bm, 3.006, 3.152, DOOR_Y0 - 0.005, DOOR_Y1 + 0.005, 0.000, FLOOR_Z - 0.004, mat_index=0)

    # Heavy left (-Y) and right (+Y) timber jambs wrapping +X log wall (X=2.984..3.346), seated into sill
    # X_max=3.346 stays 6 mm proud of stone plinth core (3.340) -> zero coplanar z-fighting
    _box_bounds(bm, 2.984, 3.346, DOOR_Y0, DOOR_OPEN_Y0, DOOR_Z0 - 0.020, DOOR_OPEN_Z1 + 0.014, mat_index=0)
    _box_bounds(bm, 2.984, 3.346, DOOR_OPEN_Y1, DOOR_Y1, DOOR_Z0 - 0.020, DOOR_OPEN_Z1 + 0.014, mat_index=0)

    # Inner rabbeted door-stop strips along both jambs (stepped koloda joinery, seated onto sill)
    _box_bounds(bm, 3.215, 3.268, DOOR_OPEN_Y0 - 0.012, DOOR_OPEN_Y0 + 0.020, DOOR_Z0 - 0.005, DOOR_OPEN_Z1 + 0.006, mat_index=0)
    _box_bounds(bm, 3.215, 3.268, DOOR_OPEN_Y1 - 0.020, DOOR_OPEN_Y1 + 0.012, DOOR_Z0 - 0.005, DOOR_OPEN_Z1 + 0.006, mat_index=0)

    # Massive overhanging timber lintel header (Y=-1.325..+1.325 = 2.65 m, prouder on +X and -X)
    _box_bounds(bm, 2.978, 3.372, -1.325, 1.325, DOOR_OPEN_Z1, DOOR_FRAME_Z1, mat_index=0)

    return _finalize_obj("BN_openings_door_frame", bm, col, [M("timber")], bevel_w=0.012, bevel_segs=2)


def _build_door_leaves(col):
    bm = bmesh.new()

    # 5 vertical weathered planks per leaf (~1.84 m tall, Z=0.168..2.006) with width/thickness/end variation + 8 mm gaps
    plank_specs = {
        -1: (
            [0.201, 0.199, 0.205, 0.196, 0.197],
            [0.038, 0.035, 0.040, 0.036, 0.039],
            [(0.000, 0.000), (0.003, -0.002), (-0.002, 0.002), (0.002, -0.003), (-0.001, 0.001)],
        ),
        1: (
            [0.198, 0.204, 0.196, 0.203, 0.197],
            [0.037, 0.040, 0.035, 0.039, 0.036],
            [(0.001, -0.002), (-0.002, 0.002), (0.002, -0.001), (0.000, 0.002), (-0.001, -0.002)],
        ),
    }
    gap = 0.008
    rail_hh = 0.5 * DOOR_RAIL_H
    diag_w = 0.094

    for side in (-1, 1):
        pws, pts, zjits = plank_specs[side]
        xf = _door_xform_fn(side)
        u = 0.004
        for w, t, (jb, jt) in zip(pws, pts, zjits):
            ht = 0.5 * t
            _add_local_box(bm, xf, u, u + w, -ht, ht, DOOR_LEAF_Z0 + jb, DOOR_LEAF_Z1 + jt, mat_index=0)
            u += w + gap
        leaf_end = u - gap

        # Outer (+v) and inner (-v) horizontal top & bottom rails (embedded 3 mm into planks)
        for v0, v1 in ((0.015, 0.038), (-0.038, -0.015)):
            for rz in (DOOR_RAIL_Z_LO, DOOR_RAIL_Z_HI):
                _add_local_box(bm, xf, 0.008, leaf_end - 0.008, v0, v1, rz - rail_hh, rz + rail_hh, mat_index=1)

        # Crisp diagonal compression Z-brace on BOTH faces: bottom-hinge corner up to top-latch corner
        # Slightly recessed (3 mm thinner) than horizontal rails -> zero coplanar z-fighting!
        brace_poly = _diag_brace_quad(
            0.088,
            DOOR_RAIL_Z_LO + rail_hh - 0.008,
            leaf_end - 0.088,
            DOOR_RAIL_Z_HI - rail_hh + 0.008,
            diag_w,
        )
        _add_local_quad_extrude(bm, xf, brace_poly, 0.015, 0.035, mat_index=1)
        _add_local_quad_extrude(bm, xf, brace_poly, -0.035, -0.015, mat_index=1)

    return _finalize_obj("BN_openings_door_leaves", bm, col, [M("plank"), M("timber")], bevel_w=0.006, bevel_segs=1)


def _build_loft_frame(col):
    bm = bmesh.new()

    # Compact square hayloft frame wrapping gable cutout (LOFT_Y=+-0.350, LOFT_Z=2.860..3.560; X_gable=3.095..3.226)
    # Sloped projecting bottom sill ledge (X=3.034..3.315, Y=-0.395..+0.395)
    _extrude_quad(
        bm,
        [
            (3.034, LOFT_FRAME_Z0),
            (3.315, LOFT_FRAME_Z0),
            (3.315, LOFT_OPEN_Z0 - 0.010),
            (3.034, LOFT_OPEN_Z0),
        ],
        LOFT_FRAME_Y0 - 0.015,
        LOFT_FRAME_Y1 + 0.015,
        plane="XZ",
        mat_index=0,
    )

    # Left (-Y) and right (+Y) vertical jambs (X=3.040..3.295, cleanly seated into sill & header)
    _box_bounds(bm, 3.040, 3.295, LOFT_FRAME_Y0, LOFT_OPEN_Y0, LOFT_OPEN_Z0 - 0.012, LOFT_OPEN_Z1 + 0.012, mat_index=0)
    _box_bounds(bm, 3.040, 3.295, LOFT_OPEN_Y1, LOFT_FRAME_Y1, LOFT_OPEN_Z0 - 0.012, LOFT_OPEN_Z1 + 0.012, mat_index=0)

    # Overhanging top header beam (X=3.032..3.308, Y=-0.395..+0.395, Z=3.525..3.580)
    _box_bounds(bm, 3.032, 3.308, LOFT_FRAME_Y0 - 0.015, LOFT_FRAME_Y1 + 0.015, LOFT_OPEN_Z1, LOFT_FRAME_Z1, mat_index=0)

    # Inner stepped door-stop rebates framing the open dark loft cavity (NO backing plate!)
    _box_bounds(bm, 3.190, 3.234, LOFT_OPEN_Y0 - 0.008, LOFT_OPEN_Y0 + 0.014, LOFT_OPEN_Z0 - 0.006, LOFT_OPEN_Z1 + 0.006, mat_index=0)
    _box_bounds(bm, 3.190, 3.234, LOFT_OPEN_Y1 - 0.014, LOFT_OPEN_Y1 + 0.008, LOFT_OPEN_Z0 - 0.006, LOFT_OPEN_Z1 + 0.006, mat_index=0)

    return _finalize_obj("BN_openings_loft_frame", bm, col, [M("timber")], bevel_w=0.008, bevel_segs=2)


def _build_loft_shutter(col):
    bm = bmesh.new()

    # 4 rough vertical weathered planks (0.599 m wide to match 0.620 m clear opening) + 6 mm gaps
    pws = [0.146, 0.142, 0.149, 0.144]
    pts = [0.030, 0.027, 0.031, 0.028]
    w_jit = [(0.000, 0.000), (0.003, -0.003), (-0.003, 0.004), (0.002, -0.003)]
    gap = 0.006
    u = 0.016
    for w, t, (jb, jt) in zip(pws, pts, w_jit):
        ht = 0.5 * t
        _add_local_box(bm, _shutter_xform, u, u + w, -ht, ht, SHUTTER_W_BOT + jb, SHUTTER_W_TOP + jt, mat_index=0)
        u += w + gap
    u_end = u - gap - 0.005

    # Top and bottom horizontal rails set close to shutter edges matching right.png & hero_3q.png
    rail_hh = 0.035
    w_lo = SHUTTER_W_BOT + 0.052
    w_hi = SHUTTER_W_TOP - 0.052
    for v0, v1 in ((-0.029, -0.011), (0.011, 0.028)):
        for rw in (w_lo, w_hi):
            _add_local_box(bm, _shutter_xform, 0.020, u_end, v0, v1, rw - rail_hh, rw + rail_hh, mat_index=1)

    # Diagonal Z-brace on visible (-v) face from bottom-hinge up to top-outer corner (3 mm recessed from rails)
    brace_poly = _diag_brace_quad(
        0.072,
        w_lo + rail_hh - 0.006,
        u_end - 0.058,
        w_hi - rail_hh + 0.006,
        0.062,
    )
    _add_local_quad_extrude(bm, _shutter_xform, brace_poly, -0.026, -0.011, mat_index=1)

    return _finalize_obj("BN_openings_loft_shutter", bm, col, [M("plank"), M("timber")], bevel_w=0.005, bevel_segs=1)


def _build_iron(col):
    bm = bmesh.new()

    # 1. Barn double-door forged-iron hardware: 2 bold tapered strap hinges, proud vertical jamb
    #    pintle plates, cylindrical hinge knuckles with pin caps, rosehead bolts & hanging pull rings
    barn_strap_stations = [
        (-0.008, 0.054),
        (0.068, 0.050),
        (0.145, 0.039),
        (0.750, 0.032),
        (0.835, 0.044),
        (0.900, 0.010),
    ]

    for side in (-1, 1):
        xf = _door_xform_fn(side)
        jy_a = side * (DOOR_OPEN_Y1 + 0.025)
        jy_b = side * (DOOR_OPEN_Y1 + 0.135)
        jy0, jy1 = min(jy_a, jy_b), max(jy_a, jy_b)

        for hz in (DOOR_RAIL_Z_LO, DOOR_RAIL_Z_HI):
            # Tapered forged strap bolted over outside (+v) face of horizontal rail
            _add_forged_strap(bm, xf, barn_strap_stations, hz, 0.035, 0.055, chamfer=0.004, mat_index=0)

            # Proud vertical forged-iron pintle mounting plate anchored deeply into jamb +X face
            _box_bounds(bm, 3.338, 3.362, jy0, jy1, hz - 0.112, hz + 0.112, mat_index=0)
            # Horizontal pintle eye arm bridging jamb plate out to the hinge knuckle
            py_knuck = side * DOOR_PIVOT_Y
            arm_y0 = min(py_knuck, side * (DOOR_OPEN_Y1 + 0.070))
            arm_y1 = max(py_knuck, side * (DOOR_OPEN_Y1 + 0.070))
            _box_bounds(bm, 3.344, 3.378, arm_y0 - 0.014, arm_y1 + 0.014, hz - 0.028, hz + 0.028, mat_index=0)

            # Cylindrical hinge knuckle centered on door pivot axis + small forged pin caps top/bottom
            k_bot = xf(-0.002, 0.034, hz - 0.060)
            k_top = xf(-0.002, 0.034, hz + 0.060)
            _add_clean_cyl(bm, k_bot, k_top, 0.020, 0.020, segments=8, mat_index=0)
            _add_clean_cyl(bm, xf(-0.002, 0.034, hz + 0.056), xf(-0.002, 0.034, hz + 0.074), 0.013, 0.010, segments=6, mat_index=0)
            _add_clean_cyl(bm, xf(-0.002, 0.034, hz - 0.074), xf(-0.002, 0.034, hz - 0.056), 0.010, 0.013, segments=6, mat_index=0)
            # Bridge collar from hinge knuckle cleanly into door hinge-edge rail & strap
            _add_local_box(bm, xf, -0.016, 0.026, 0.014, 0.049, hz - 0.040, hz + 0.040, mat_index=0)

            # Forged rosehead bolt heads along strap
            for bu in (0.058, 0.240, 0.475, 0.710, 0.830):
                _add_forged_nail(bm, xf(bu, 0.051, hz), xf(bu, 0.066, hz), 0.015, 0.006, mat_index=0)

            # 2 forged rosehead bolts clearly visible on vertical jamb pintle plate
            jm_y = side * (DOOR_OPEN_Y1 + 0.088)
            for jz in (hz - 0.076, hz + 0.076):
                _add_forged_nail(bm, (3.358, jm_y, jz), (3.375, jm_y, jz), 0.014, 0.005, mat_index=0)

        # Forged pull ring + diamond escutcheon near outer latch edge on outside (+v) face (Z~1.01)
        pu, pz_eye = DOOR_LEAF_W - 0.128, 1.075
        esc_stations = [
            (pu - 0.030, 0.038),
            (pu, 0.068),
            (pu + 0.030, 0.038),
        ]
        _add_forged_strap(bm, xf, esc_stations, pz_eye - 0.014, 0.015, 0.031, chamfer=0.003, mat_index=0)
        for rz in (pz_eye + 0.034, pz_eye - 0.058):
            _add_forged_nail(bm, xf(pu, 0.028, rz), xf(pu, 0.040, rz), 0.010, 0.004, mat_index=0)
        _add_clean_cyl(bm, xf(pu, 0.024, pz_eye), xf(pu, 0.058, pz_eye), 0.011, 0.011, segments=6, mat_index=0)

        ring_pts = []
        n_ring = 12
        for i in range(n_ring):
            th = 2.0 * math.pi * i / n_ring
            top_taper = 0.76 + 0.24 * (0.5 - 0.5 * math.cos(th))
            ru = pu + 0.046 * math.sin(th) * top_taper
            rz = 1.012 + 0.068 * math.cos(th)
            rv = 0.050 + 0.008 * (0.5 - 0.5 * math.cos(th))
            ring_pts.append(xf(ru, rv, rz))
        _add_ring_loop(bm, ring_pts, 0.010, segs=6, mat_index=0)

    # 2. Hayloft shutter forged-iron strap hinges (2 hinges on +Y jamb) + outer edge latch ring
    loft_strap_stations = [
        (0.014, 0.026),
        (0.062, 0.023),
        (0.360, 0.018),
        (0.425, 0.007),
    ]
    w_hinge_lo = SHUTTER_W_BOT + 0.052
    w_hinge_hi = SHUTTER_W_TOP - 0.052
    for hw in (w_hinge_lo, w_hinge_hi):
        # Tapered iron strap on shutter's closed-exterior (+v) face directly over the rails
        _add_forged_strap(bm, _shutter_xform, loft_strap_stations, hw, 0.025, 0.038, chamfer=0.003, mat_index=0)
        for bu in (0.058, 0.205, 0.355):
            _add_forged_nail(bm, _shutter_xform(bu, 0.035, hw), _shutter_xform(bu, 0.045, hw), 0.009, 0.004, mat_index=0)

        # Jamb pintle plate anchored into +Y loft jamb at exact Z of this hinge + 2 small bolts
        p_jamb_z = SHUTTER_PIVOT.z + hw
        _box_bounds(
            bm,
            3.286,
            3.304,
            LOFT_OPEN_Y1 + 0.008,
            LOFT_OPEN_Y1 + 0.064,
            p_jamb_z - 0.042,
            p_jamb_z + 0.042,
            mat_index=0,
        )
        for jz in (p_jamb_z - 0.024, p_jamb_z + 0.024):
            _add_forged_nail(bm, (3.302, LOFT_OPEN_Y1 + 0.048, jz), (3.312, LOFT_OPEN_Y1 + 0.048, jz), 0.007, 0.003, mat_index=0)

        # Hinge knuckle cylinder at jamb pivot
        _add_clean_cyl(
            bm,
            (3.302, LOFT_OPEN_Y1 + 0.036, p_jamb_z - 0.032),
            (3.302, LOFT_OPEN_Y1 + 0.036, p_jamb_z + 0.032),
            0.012,
            0.012,
            segments=6,
            mat_index=0,
        )
        # Forged hinge tongue bridging from jamb knuckle straight into the (sagged) shutter strap & rail
        p_sh_end = _shutter_xform(0.042, 0.022, hw)
        beam(bm, (3.302, LOFT_OPEN_Y1 + 0.036, p_jamb_z), p_sh_end, 0.018, 0.034, mat_index=0)

    # Small forged-iron latch ring projecting off the outer edge of the crooked shutter (visible in right.png)
    rw_mid = 0.5 * (SHUTTER_W_BOT + SHUTTER_W_TOP)
    u_outer = 0.016 + 0.146 + 0.142 + 0.149 + 0.144 + 3 * 0.006  # 0.615
    _add_clean_cyl(
        bm,
        _shutter_xform(u_outer - 0.022, 0.0, rw_mid),
        _shutter_xform(u_outer + 0.020, 0.0, rw_mid),
        0.008,
        0.008,
        segments=6,
        mat_index=0,
    )
    sh_ring_pts = []
    for i in range(10):
        th = 2.0 * math.pi * i / 10
        ru = u_outer + 0.040 + 0.023 * math.cos(th)
        rw = rw_mid + 0.025 * math.sin(th)
        sh_ring_pts.append(_shutter_xform(ru, 0.0, rw))
    _add_ring_loop(bm, sh_ring_pts, 0.007, segs=6, mat_index=0)

    return _finalize_obj("BN_openings_iron", bm, col, [M("iron")], bevel_w=0.0, angle_deg=35)


def build(sc, col):
    _build_door_frame(col)
    _build_door_leaves(col)
    _build_loft_frame(col)
    _build_loft_shutter(col)
    _build_iron(col)
