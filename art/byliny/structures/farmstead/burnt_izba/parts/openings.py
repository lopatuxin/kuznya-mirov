# Openings of the burnt izba: front heavy timber doorway frame (колода), inward-ajar
# plank door with forged-iron strap hinges & pull ring, 2-step timber porch stoop,
# front boarded window with diagonal cross-board, right gable 4-pane window, and back
# shuttered window with cross-cleats & iron latch ring. Shared coordinates come from dims.py.

DOOR_SWING_DEG = 24.0
DOOR_W = 0.940
DOOR_H = 1.640
DOOR_Z_BOT = 0.485
DOOR_PIVOT = (DOOR_OPEN_X0 + 0.020, -WALL_HALF_Y)


def _box_bounds(bm, x0, x1, y0, y1, z0, z1, mat_index=0):
    return box(
        bm,
        (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)),
        (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
        mat_index=mat_index,
    )


def _extrude_quad(bm, pts_uv, w0, w1, plane="XZ", mat_index=0):
    """Extrude a 4-vertex polygon (all-quads, zero ngons) from w0 to w1."""
    return prism(
        pts_uv,
        abs(w1 - w0),
        plane=plane,
        offset=0.5 * (w0 + w1),
        bm=bm,
        mat_index=mat_index,
    )


def _add_stepped_stringer(bm, x0, x1, y_front, y_step, y_back, z_bot, z_mid, z_top, mat_index=0):
    """Manifold all-quad L-shaped stepped stringer seated on exact z_bot (zero ngons, zero T-junctions)."""
    # 6 perimeter vertices on YZ plane; split L-face cleanly into 2 quads across diagonal 1->4
    prof = [
        (y_front, z_bot),  # 0
        (y_back, z_bot),   # 1
        (y_back, z_top),   # 2
        (y_step, z_top),   # 3
        (y_step, z_mid),   # 4
        (y_front, z_mid),  # 5
    ]
    lo = [bm.verts.new((x0, y, z)) for y, z in prof]
    hi = [bm.verts.new((x1, y, z)) for y, z in prof]
    fs = []
    # Two manifold quads sharing exact edge 1<->4 (lower-front quad + upper-rear quad)
    for side_v, flip in ((lo, True), (hi, False)):
        q1 = (side_v[0], side_v[1], side_v[4], side_v[5])
        q2 = (side_v[1], side_v[2], side_v[3], side_v[4])
        for q in (q1, q2):
            f = bm.faces.new(list(reversed(q)) if flip else q)
            f.material_index = mat_index
            fs.append(f)
    # Perimeter faces around the 6-edge loop
    for i in range(6):
        j = (i + 1) % 6
        f = bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        f.material_index = mat_index
        fs.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _door_xform(u, v_depth, z):
    """Transform door-local coordinates (u along leaf width, v_depth inward +Y, z up)
    into world space, pivoted at DOOR_PIVOT and swung DOOR_SWING_DEG inward (+Y)."""
    ang = math.radians(DOOR_SWING_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = DOOR_PIVOT
    wx = px + u * ca - v_depth * sa
    wy = py + u * sa + v_depth * ca
    return Vector((wx, wy, z))


def _add_door_box(bm, u0, u1, v0, v1, z0, z1, mat_index=0):
    corners_local = [
        (u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0),
        (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1),
    ]
    vs = [bm.verts.new(_door_xform(*c)) for c in corners_local]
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


def _add_forged_strap_door(bm, stations_u_hh, z_center, v_front, v_back, chamfer=0.004, mat_index=0):
    """Build a symmetrical forged-iron strap hinge in door-local space from stations
    [(u, half_height), ...] as one all-quad manifold mesh with hammered front bevels."""
    # Decompose longitudinally into quad strips (no ngons!):
    # At each station i: 4 cross-section vertices:
    #   0: back-bot, 1: front-shoulder-bot, 2: front-crown-bot,
    #   3: front-crown-top, 4: front-shoulder-top, 5: back-top
    n = len(stations_u_hh)
    v_sh = v_front + chamfer
    rings = []
    for i, (u, hh) in enumerate(stations_u_hh):
        # Slight longitudinal inset on crown at start/end for authentic hammered end-bevel
        u_cr = u + (chamfer if i == 0 else (-chamfer if i == n - 1 else 0.0))
        hh_cr = max(0.003, hh - chamfer)
        pts = [
            _door_xform(u, v_back, z_center - hh),
            _door_xform(u, v_sh, z_center - hh),
            _door_xform(u_cr, v_front, z_center - hh_cr),
            _door_xform(u_cr, v_front, z_center + hh_cr),
            _door_xform(u, v_sh, z_center + hh),
            _door_xform(u, v_back, z_center + hh),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    fs = []
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(6):
            kn = (k + 1) % 6
            fs.append(bm.faces.new((a[k], a[kn], b[kn], b[k])))

    # End caps split cleanly into 2 quads each (0-1-4-5 and 1-2-3-4) -> zero ngons!
    for r, flip in ((rings[0], True), (rings[-1], False)):
        for q in ((r[0], r[1], r[4], r[5]), (r[1], r[2], r[3], r[4])):
            fs.append(bm.faces.new(list(reversed(q)) if flip else q))

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_forged_nail(bm, p_base, p_tip, r_base, r_tip, mat_index=0):
    """4-sided forged medieval iron nail/bolt head (all quads, zero ngons)."""
    p0, p1 = Vector(p_base), Vector(p_tip)
    ax = (p1 - p0).normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-6:
        side = ax.cross(Vector((1.0, 0.0, 0.0)))
    side.normalize()
    up = side.cross(ax).normalized()
    phase = math.pi * 0.25  # rotated 45 deg like a forged square rosehead nail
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


def _add_ring_loop(bm, pts_3d, radius, segs=8, mat_index=0):
    """Closed smooth tubular ring swept along a closed 3D loop of points (all quads)."""
    pts = [Vector(p) for p in pts_3d]
    n = len(pts)
    nrm = Vector((0.0, 0.0, 0.0))
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nrm.x += (a.y - b.y) * (a.z + b.z)
        nrm.y += (a.z - b.z) * (a.x + b.x)
        nrm.z += (a.x - b.x) * (a.y + b.y)
    if nrm.length < 1e-9:
        nrm = Vector((0.0, -1.0, 0.0))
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
    # Outer threshold sill (Z=DOOR_Z0..DOOR_Z0+0.070, gentle outward drip slope, seated into stoop)
    _extrude_quad(
        bm,
        [
            (-1.970, DOOR_Z0 - 0.010),
            (-1.775, DOOR_Z0 - 0.010),
            (-1.775, DOOR_Z0 + 0.070),
            (-1.970, DOOR_Z0 + 0.058),
        ],
        DOOR_X0,
        DOOR_X1,
        plane="YZ",
        mat_index=0,
    )
    # Inner threshold rebate step (clears inward-swinging door bottom at Z=0.485)
    _box_bounds(bm, DOOR_X0 + 0.005, DOOR_X1 - 0.005, -1.785, -1.555, DOOR_Z0 - 0.015, DOOR_Z0 + 0.030, mat_index=0)

    # Heavy left and right timber jambs (Y=-1.96..-1.56, seated into threshold & lintel)
    _box_bounds(bm, DOOR_X0, DOOR_OPEN_X0, -1.960, -1.560, DOOR_Z0 + 0.045, DOOR_OPEN_Z1 + 0.015, mat_index=0)
    _box_bounds(bm, DOOR_OPEN_X1, DOOR_X1, -1.960, -1.560, DOOR_Z0 + 0.045, DOOR_OPEN_Z1 + 0.015, mat_index=0)

    # Inner rabbeted door-stop strips along both jambs (authentic stepped koloda)
    _box_bounds(bm, DOOR_OPEN_X0 - 0.010, DOOR_OPEN_X0 + 0.022, -1.925, -1.808, DOOR_Z0 + 0.055, DOOR_OPEN_Z1 + 0.005, mat_index=0)
    _box_bounds(bm, DOOR_OPEN_X1 - 0.022, DOOR_OPEN_X1 + 0.010, -1.925, -1.808, DOOR_Z0 + 0.055, DOOR_OPEN_Z1 + 0.005, mat_index=0)

    # Heavy overhanging lintel header (X=-2.30..-0.58, Z=DOOR_OPEN_Z1..DOOR_FRAME_Z1, proud on -Y)
    _box_bounds(bm, -2.300, -0.580, -1.985, -1.555, DOOR_OPEN_Z1, DOOR_FRAME_Z1, mat_index=0)

    return _finalize_obj("BI_openings_door_frame", bm, col, [M("timber")], bevel_w=0.012, bevel_segs=2)


def _build_door_leaf(col):
    bm = bmesh.new()
    # 4 rough vertical beveled planks with realistic width & thickness variation + 8 mm gaps
    plank_widths = [0.236, 0.228, 0.232, 0.220]
    plank_thicks = [0.044, 0.041, 0.046, 0.042]
    gap = 0.008
    u = 0.0
    for w, t in zip(plank_widths, plank_thicks):
        _add_door_box(bm, u, u + w, 0.022 - t, 0.022, DOOR_Z_BOT, DOOR_Z_BOT + DOOR_H, mat_index=0)
        u += w + gap

    # 2 horizontal back battens (шпонки) on interior (+v) side behind the strap hinges
    for bz in (0.780, 1.790):
        _add_door_box(bm, 0.028, DOOR_W - 0.028, 0.016, 0.062, bz - 0.056, bz + 0.056, mat_index=1)

    return _finalize_obj("BI_openings_door_leaf", bm, col, [M("plank"), M("timber")], bevel_w=0.007, bevel_segs=2)


def _build_stoop(col):
    bm = bmesh.new()
    # 3 solid all-quad stepped timber stringers seated cleanly at exact Z=0.000
    for sx0, sx1 in ((-2.280, -2.140), (-1.515, -1.375), (-0.750, -0.610)):
        _add_stepped_stringer(bm, sx0, sx1, -2.422, -2.140, -1.750, 0.000, 0.173, 0.394, mat_index=0)

    # Solid risers closing front faces under lower and upper treads (seated on Z=0.000 / lower tread)
    _box_bounds(bm, -2.290, -0.600, -2.442, -2.400, 0.000, 0.182, mat_index=0)
    _box_bounds(bm, -2.260, -0.630, -2.182, -2.138, 0.215, 0.402, mat_index=0)

    # Lower step treads: 2 thick weathered horizontal planks along X (exact STOOP_X0..STOOP_X1, Y_FRONT=-2.47)
    _box_bounds(bm, STOOP_X0, STOOP_X1, STOOP_Y_FRONT, -2.320, 0.170, 0.226, mat_index=1)
    _box_bounds(bm, STOOP_X0 + 0.004, STOOP_X1 - 0.004, -2.312, -2.155, 0.170, 0.222, mat_index=1)

    # Upper landing treads: 3 thick weathered horizontal planks along X (top exact STOOP_Z_TOP=0.450)
    ux0, ux1 = STOOP_X0 + 0.030, STOOP_X1 - 0.030
    _box_bounds(bm, ux0, ux1, -2.212, -2.062, 0.390, STOOP_Z_TOP, mat_index=1)
    _box_bounds(bm, ux0 + 0.003, ux1 - 0.003, -2.054, -1.910, 0.390, STOOP_Z_TOP - 0.004, mat_index=1)
    _box_bounds(bm, ux0 + 0.003, ux1 - 0.003, -1.902, -1.755, 0.390, STOOP_Z_TOP - 0.002, mat_index=1)

    return _finalize_obj("BI_openings_stoop", bm, col, [M("timber"), M("plank")], bevel_w=0.010, bevel_segs=2)


def _build_win_front(col):
    bm = bmesh.new()
    fw = 0.120
    sh = 0.120
    x0, x1, z0, z1 = WIN_F_X0, WIN_F_X1, WIN_F_Z0, WIN_F_Z1
    ix0, ix1 = x0 + fw, x1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    # Left and right jambs (mitered top corners, depth Y=-1.960..-1.580)
    _extrude_quad(bm, [(x0, iz0 - 0.015), (ix0, iz0 - 0.015), (ix0, iz1), (x0, z1)], -1.960, -1.580, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(ix1, iz0 - 0.015), (x1, iz0 - 0.015), (x1, z1), (ix1, iz1)], -1.960, -1.580, plane="XZ", mat_index=0)

    # Top mitered lintel (4 mm prouder/deeper -> clean miter seam, zero coplanar overlap)
    _extrude_quad(bm, [(x0, z1), (x1, z1), (ix1, iz1), (ix0, iz1)], -1.965, -1.575, plane="XZ", mat_index=0)

    # Projecting sloped bottom sill ledge (Y=-1.985..-1.575)
    _extrude_quad(
        bm,
        [(-1.985, z0), (-1.575, z0), (-1.575, iz0), (-1.985, iz0 - 0.014)],
        x0,
        x1,
        plane="YZ",
        mat_index=0,
    )

    # Dark recessed interior backing plate (char_wood)
    _box_bounds(bm, ix0 - 0.025, ix1 + 0.025, -1.670, -1.630, iz0 - 0.020, iz1 + 0.020, mat_index=2)

    # Recessed dark horizontal bar visible inside the central gap on front.png
    _box_bounds(bm, ix0 - 0.020, ix1 + 0.020, -1.785, -1.735, 1.670, 1.750, mat_index=0)

    # 4 rough vertical weathered boards inside (2 left, dark central gap, 2 right matching front.png)
    vboards = [
        (1.214, 1.336, -1.878, -1.840),
        (1.344, 1.464, -1.872, -1.838),
        (1.706, 1.812, -1.877, -1.840),
        (1.820, 1.918, -1.871, -1.838),
    ]
    for bx0, bx1, by0, by1 in vboards:
        _box_bounds(bm, bx0, bx1, by0, by1, iz0 - 0.012, iz1 + 0.012, mat_index=1)

    # ONE prominent diagonal nailed cross-board from top-left down to bottom-right
    p0 = Vector((1.290, 0.0, 1.910))
    p1 = Vector((1.810, 0.0, 1.200))
    d = (p1 - p0).normalized()
    perp = Vector((-d.z, 0.0, d.x)) * 0.072  # plank width 0.144 m
    diag_poly = [
        (p0.x - perp.x, p0.z - perp.z),
        (p0.x + perp.x, p0.z + perp.z),
        (p1.x + perp.x, p1.z + perp.z),
        (p1.x - perp.x, p1.z - perp.z),
    ]
    _extrude_quad(bm, diag_poly, -1.915, -1.870, plane="XZ", mat_index=1)

    return _finalize_obj("BI_openings_win_front", bm, col, [M("timber"), M("plank"), M("char_wood")], bevel_w=0.008, bevel_segs=1)


def _build_win_right(col):
    bm = bmesh.new()
    fw = 0.135
    sh = 0.140
    y0, y1, z0, z1 = WIN_R_Y0, WIN_R_Y1, WIN_R_Z0, WIN_R_Z1
    iy0, iy1 = y0 + fw, y1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    # Left (-Y) and right (+Y) jambs with mitered top corners (X=3.020..3.384)
    _extrude_quad(bm, [(y0, iz0 - 0.015), (iy0, iz0 - 0.015), (iy0, iz1), (y0, z1)], 3.020, 3.384, plane="YZ", mat_index=0)
    _extrude_quad(bm, [(iy1, iz0 - 0.015), (y1, iz0 - 0.015), (y1, z1), (iy1, iz1)], 3.020, 3.384, plane="YZ", mat_index=0)

    # Top mitered header (4 mm prouder -> crisp miter shadow, zero coplanar overlap)
    _extrude_quad(bm, [(y0, z1), (y1, z1), (iy1, iz1), (iy0, iz1)], 3.020, 3.388, plane="YZ", mat_index=0)

    # Projecting sloped bottom sill (strictly within X=3.020..3.400)
    _extrude_quad(
        bm,
        [(3.020, z0), (3.400, z0), (3.400, iz0 - 0.014), (3.020, iz0)],
        y0,
        y1,
        plane="XZ",
        mat_index=0,
    )

    # Inner recessed sash trim lip framing the 4 panes
    sash_t = 0.026
    _box_bounds(bm, 3.242, 3.320, iy0 - 0.010, iy0 + sash_t, iz0 - 0.005, iz1 + 0.005, mat_index=0)
    _box_bounds(bm, 3.242, 3.320, iy1 - sash_t, iy1 + 0.010, iz0 - 0.005, iz1 + 0.005, mat_index=0)
    _box_bounds(bm, 3.246, 3.316, iy0 + sash_t - 0.005, iy1 - sash_t + 0.005, iz0 - 0.010, iz0 + sash_t, mat_index=0)
    _box_bounds(bm, 3.246, 3.316, iy0 + sash_t - 0.005, iy1 - sash_t + 0.005, iz1 - sash_t, iz1 + 0.010, mat_index=0)

    # Crisp centered vertical & horizontal cross muntins (recessed cleanly behind sash -> zero coplanar overlap)
    ymid = 0.5 * (y0 + y1)
    zmid = 0.5 * (z0 + z1)
    _box_bounds(bm, 3.238, 3.308, ymid - 0.028, ymid + 0.028, iz0 - 0.005, iz1 + 0.005, mat_index=0)
    _box_bounds(bm, 3.249, 3.304, iy0 - 0.005, iy1 + 0.005, zmid - 0.028, zmid + 0.028, mat_index=0)

    # Dark recessed backing plate set 0.06 m behind muntins' back face (3.240 - 0.060 = 3.180)
    _box_bounds(bm, 3.140, 3.180, iy0 - 0.030, iy1 + 0.030, iz0 - 0.025, iz1 + 0.025, mat_index=1)

    return _finalize_obj("BI_openings_win_right", bm, col, [M("timber"), M("char_wood")], bevel_w=0.007, bevel_segs=1)


def _build_win_back(col):
    bm = bmesh.new()
    fw = 0.125
    sh = 0.140
    x0, x1, z0, z1 = WIN_B_X0, WIN_B_X1, WIN_B_Z0, WIN_B_Z1
    ix0, ix1 = x0 + fw, x1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    # Left and right jambs (mitered top corners, Y=1.580..1.940)
    _extrude_quad(bm, [(x0, iz0 - 0.015), (ix0, iz0 - 0.015), (ix0, iz1), (x0, z1)], 1.580, 1.940, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(ix1, iz0 - 0.015), (x1, iz0 - 0.015), (x1, z1), (ix1, iz1)], 1.580, 1.940, plane="XZ", mat_index=0)

    # Top mitered header (4 mm prouder -> clean miter shadow)
    _extrude_quad(bm, [(x0, z1), (x1, z1), (ix1, iz1), (ix0, iz1)], 1.580, 1.944, plane="XZ", mat_index=0)

    # Projecting sloped bottom sill (strictly within Y=1.580..1.960)
    _extrude_quad(
        bm,
        [(1.580, z0), (1.960, z0), (1.960, iz0 - 0.014), (1.580, iz0)],
        x0,
        x1,
        plane="YZ",
        mat_index=0,
    )

    # Dark interior backing behind shutter seams
    _box_bounds(bm, ix0 - 0.025, ix1 + 0.025, 1.750, 1.790, iz0 - 0.020, iz1 + 0.020, mat_index=2)

    # 4 vertical weathered shutter planks with crisp 8 mm gaps and subtle thickness variation
    gap = 0.008
    span = (ix1 - ix0) - 0.008
    pw = (span - 3.0 * gap) / 4.0
    thicks = [0.038, 0.034, 0.039, 0.035]
    px = ix0 + 0.004
    for t in thicks:
        _box_bounds(bm, px, px + pw, 1.816, 1.816 + t, iz0 - 0.010, iz1 + 0.010, mat_index=1)
        px += pw + gap

    # 2 slightly tilted horizontal cross-cleats matching back.png (Z~1.82 and Z~1.26)
    cleats = [
        (ix0 + 0.008, 1.798, ix1 - 0.008, 1.838, 0.045),
        (ix0 + 0.008, 1.248, ix1 - 0.008, 1.276, 0.045),
    ]
    for cx0, cz0, cx1, cz1, hh in cleats:
        d = Vector((cx1 - cx0, 0.0, cz1 - cz0)).normalized()
        perp = Vector((-d.z, 0.0, d.x)) * hh
        poly = [
            (cx0 - perp.x, cz0 - perp.z),
            (cx1 - perp.x, cz1 - perp.z),
            (cx1 + perp.x, cz1 + perp.z),
            (cx0 + perp.x, cz0 + perp.z),
        ]
        _extrude_quad(bm, poly, 1.848, 1.890, plane="XZ", mat_index=1)

    return _finalize_obj("BI_openings_win_back", bm, col, [M("timber"), M("plank"), M("char_wood")], bevel_w=0.007, bevel_segs=1)


def _build_iron(col):
    bm = bmesh.new()

    # 1. Two forged-iron tapered spear-tip strap hinges on front door (Z=1.79 and Z=0.78)
    # Built as all-quad hammered-bevel profiles (zero ngons!)
    strap_stations = [
        (-0.018, 0.080),
        (0.050, 0.072),
        (0.110, 0.036),
        (0.595, 0.032),
        (0.642, 0.068),
        (0.735, 0.010),
    ]
    for hz in (1.790, 0.780):
        _add_forged_strap_door(bm, strap_stations, hz, -0.037, -0.018, chamfer=0.004, mat_index=0)

        # Cylindrical forged hinge knuckle at left pivot (fan-triangulated caps -> zero ngons)
        knuckle_bot = _door_xform(-0.016, -0.025, hz - 0.082)
        knuckle_top = _door_xform(-0.016, -0.025, hz + 0.082)
        _add_clean_cyl(bm, knuckle_bot, knuckle_top, 0.018, 0.018, segments=10, mat_index=0)

        # Forged pintle anchor plate embedded solidly into the left doorway jamb
        _box_bounds(bm, DOOR_OPEN_X0 - 0.065, DOOR_OPEN_X0 + 0.015, -1.825, -1.785, hz - 0.032, hz + 0.032, mat_index=0)

        # Forged 4-sided medieval rosehead bolt heads along the strap face
        bolts = [
            (0.045, hz - 0.038),
            (0.045, hz + 0.038),
            (0.240, hz),
            (0.450, hz),
            (0.648, hz),
        ]
        for bu, bz in bolts:
            _add_forged_nail(bm, _door_xform(bu, -0.033, bz), _door_xform(bu, -0.047, bz), 0.014, 0.006, mat_index=0)

    # 2. Forged iron door pull ring & chamfered escutcheon plate near right edge of door (Z=1.25)
    pu, pz_eye = 0.840, 1.325
    esc_stations = [
        (pu - 0.028, 0.042),
        (pu, 0.074),
        (pu + 0.028, 0.042),
    ]
    _add_forged_strap_door(bm, esc_stations, pz_eye - 0.012, -0.031, -0.018, chamfer=0.003, mat_index=0)
    for rz in (pz_eye + 0.038, pz_eye - 0.062):
        _add_forged_nail(bm, _door_xform(pu, -0.028, rz), _door_xform(pu, -0.040, rz), 0.010, 0.004, mat_index=0)
    # Eye staple projecting out from escutcheon
    _add_clean_cyl(bm, _door_xform(pu, -0.025, pz_eye), _door_xform(pu, -0.056, pz_eye), 0.012, 0.012, segments=8, mat_index=0)
    # Hanging forged teardrop/oval pull ring (Z=1.155..1.330, centered at Z=1.245)
    ring_pts = []
    n_ring = 14
    for i in range(n_ring):
        th = 2.0 * math.pi * i / n_ring
        top_taper = 0.72 + 0.28 * (0.5 - 0.5 * math.cos(th))
        ru = pu + 0.042 * math.sin(th) * top_taper
        rz = 1.242 + 0.088 * math.cos(th)
        rv = -0.050 - 0.008 * (0.5 - 0.5 * math.cos(th))
        ring_pts.append(_door_xform(ru, rv, rz))
    _add_ring_loop(bm, ring_pts, 0.011, segs=8, mat_index=0)

    # 3. Forged iron nail heads on front window diagonal cross-board
    p0 = Vector((1.290, 0.0, 1.910))
    p1 = Vector((1.810, 0.0, 1.200))
    d = (p1 - p0).normalized()
    perp = Vector((-d.z, 0.0, d.x))
    for t_end in (0.08, 0.92):
        base = p0.lerp(p1, t_end)
        for s_off in (-0.032, 0.032):
            np_pt = base + perp * s_off
            _add_forged_nail(bm, (np_pt.x, -1.910, np_pt.z), (np_pt.x, -1.926, np_pt.z), 0.013, 0.005, mat_index=0)

    # 4. Back shuttered window: forged cleat nail heads + central forged iron latch ring
    ix0, ix1 = WIN_B_X0 + 0.125, WIN_B_X1 - 0.125
    span = (ix1 - ix0) - 0.008
    gap = 0.008
    pw = (span - 3.0 * gap) / 4.0
    plank_xs = [ix0 + 0.004 + k * (pw + gap) + 0.5 * pw for k in range(4)]
    for z_left, z_right in ((1.798, 1.838), (1.248, 1.276)):
        for px in plank_xs:
            frac = (px - ix0) / (ix1 - ix0)
            cz = z_left + frac * (z_right - z_left)
            _add_forged_nail(bm, (px, 1.885, cz), (px, 1.901, cz), 0.012, 0.005, mat_index=0)

    # Central iron escutcheon strap + rivets + eye lug + round latch ring (matching back.png)
    bx_mid, bz_eye = 0.5 * (WIN_B_X0 + WIN_B_X1), 1.590
    _box_bounds(bm, bx_mid - 0.022, bx_mid + 0.022, 1.845, 1.868, bz_eye - 0.068, bz_eye + 0.055, mat_index=0)
    for rz in (bz_eye + 0.035, bz_eye - 0.048):
        _add_forged_nail(bm, (bx_mid, 1.864, rz), (bx_mid, 1.876, rz), 0.009, 0.004, mat_index=0)
    _add_clean_cyl(bm, (bx_mid, 1.860, bz_eye), (bx_mid, 1.896, bz_eye), 0.011, 0.011, segments=8, mat_index=0)
    back_ring_pts = []
    for i in range(14):
        th = 2.0 * math.pi * i / 14
        rx = bx_mid + 0.052 * math.sin(th)
        rz = 1.538 + 0.054 * math.cos(th)
        ry = 1.890 + 0.008 * (0.5 - 0.5 * math.cos(th))
        back_ring_pts.append((rx, ry, rz))
    _add_ring_loop(bm, back_ring_pts, 0.011, segs=8, mat_index=0)

    # No modifier bevel needed on iron: straps/escutcheon have built-in hammered chamfers,
    # nails are forged roseheads, rings & knuckles are smooth curved profiles.
    return _finalize_obj("BI_openings_iron", bm, col, [M("iron")], bevel_w=0.0, angle_deg=35)


def build(sc, col):
    _build_door_frame(col)
    _build_door_leaf(col)
    _build_stoop(col)
    _build_win_front(col)
    _build_win_right(col)
    _build_win_back(col)
    _build_iron(col)
