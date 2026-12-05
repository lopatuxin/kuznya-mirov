# Openings of Byliny_BurntIzba02:
# - Front heavy timber doorway frame (koloda) seated to lowered dims.py (DOOR_OPEN_Z1=1.66,
#   DOOR_FRAME_Z1=1.84, clearing 1 full log course below roof eaves), low rough fieldstone slab
#   threshold step (no wide porch), and outward-ajar battered 4-plank door swung ~154.5 deg from
#   closed (~25.5 deg from +X wall) with Z-battens, forged-iron strap hinges and pull rings
# - Front broken charred window with thin jagged shattered hollow inner sash/splinters and
#   two crooked battered vertical-plank shutters hanging askew outward on forged iron hinges
# - Right intact gable boarded-up square window (recessed frame, 2 vertical center slats,
#   2 crooked hand-nailed horizontal planks + rosehead nails) and raw recessed dark attic vent
# - Left collapsed gable boarded-up square window (recessed frame, mullion, 2 nailed planks)
# - Back broken charred window with heavy frame and thin jagged charred hollow inner stubs
# Shared wall & opening coordinates come from dims.py.

import math
import bmesh
from mathutils import Vector

# Front door leaf geometry: hinged on outer front corner of right jamb (DOOR_OPEN_X1=1.580),
# swung ~156 deg outward from closed (24.0 deg from front +X wall) so the outer front tip
# stays strictly within Y >= -2.04 m while clearly revealing the plank/hinge face in front.png & hero_3q.png.
DOOR_ANGLE_FROM_WALL_DEG = 24.0
DOOR_W = 0.675
DOOR_Z_BOT = 0.340
DOOR_Z_TOP = 1.640
DOOR_PIVOT = (DOOR_OPEN_X1 + 0.022, -1.728)


def _box_bounds(bm, x0, x1, y0, y1, z0, z1, mat_index=0):
    return box(
        bm,
        (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)),
        (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
        mat_index=mat_index,
    )


def _extrude_quad(bm, pts_uv, w0, w1, plane="XZ", mat_index=0):
    """Extrude a 4-vertex polygon (all quads, zero ngons) from w0 to w1."""
    return prism(
        pts_uv,
        abs(w1 - w0),
        plane=plane,
        offset=0.5 * (w0 + w1),
        bm=bm,
        mat_index=mat_index,
    )


def _extrude_tri(bm, pts_uv, w0, w1, plane="XZ", mat_index=0):
    """Extrude a 3-vertex triangle (quads + tri caps, zero ngons) from w0 to w1."""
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


def _add_local_prism_uz(bm, xform, pts_uz, v0, v1, mat_index=0):
    """Extrude a 4-vertex polygon in local (u, z) space from v0 to v1 (all quads)."""
    lo = [bm.verts.new(xform(u, v0, z)) for u, z in pts_uz]
    hi = [bm.verts.new(xform(u, v1, z)) for u, z in pts_uz]
    n = len(pts_uz)
    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _door_xform(u, v, z):
    """Transform door-local coords (u along width 0..DOOR_W from right jamb hinge,
    v normal where -v faces front/left visible side and +v faces rear Z-battens, z up)
    into world space."""
    ang = math.radians(DOOR_ANGLE_FROM_WALL_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = DOOR_PIVOT
    wx = px + u * ca + v * sa
    wy = py - u * sa + v * ca
    return Vector((wx, wy, z))


def _shutter_xform_factory(pivot_xyz, side_sign, tilt_deg, swing_out_deg):
    """Build local->world transform for a crooked front window shutter.
    side_sign = -1 for left shutter (u runs outward to -X), +1 for right shutter (u to +X).
    tilt_deg tilts the shutter top outward in XZ (classic crooked sagging look).
    swing_out_deg swings the free edge outward toward -Y."""
    px, py, pz = pivot_xyz
    ts = math.radians(tilt_deg)
    so = math.radians(swing_out_deg)
    ct, st = math.cos(ts), math.sin(ts)
    cs, ss = math.cos(so), math.sin(so)

    u_dir = Vector((side_sign * cs, -ss, 0.0))
    z_dir = Vector((0.0, 0.0, 1.0))

    u_tilted = (u_dir * ct - z_dir * st).normalized()
    w_tilted = (z_dir * ct + u_dir * st).normalized()
    v_norm = u_tilted.cross(w_tilted).normalized()
    if v_norm.y < 0.0:
        v_norm = -v_norm

    orig = Vector((px, py, pz))

    def xform(u, v, w):
        return orig + u_tilted * u + v_norm * v + w_tilted * w

    return xform


def _add_forged_strap(bm, xform, stations_u_hh, z_center, v_front, v_back, chamfer=0.004, mat_index=0):
    """Symmetrical forged-iron strap in local space [(u, half_height), ...] as all-quad manifold mesh."""
    n = len(stations_u_hh)
    sign_ch = 1.0 if v_back > v_front else -1.0
    v_sh = v_front + sign_ch * chamfer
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
    """4-sided forged medieval rosehead iron nail/bolt head (all quads, zero ngons)."""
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


def _add_stone_slab(bm, bot_quad, top_quad, z_tops, mat_index=0):
    """6-face rough-hewn fieldstone slab seated flat on Z=0.000 (all quads, zero ngons)."""
    lo = [bm.verts.new((px, py, 0.0)) for px, py in bot_quad]
    hi = [bm.verts.new((px, py, zt)) for (px, py), zt in zip(top_quad, z_tops)]
    fs = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_tilted_plank_x(bm, x_in, x_out, y0, y1, z0, z1, half_h, mat_index=0):
    """Build a rough tilted horizontal plank on an X-facing gable wall (all quads)."""
    d = Vector((0.0, y1 - y0, z1 - z0)).normalized()
    perp = Vector((0.0, -d.z, d.y)) * half_h
    poly = [
        (y0 - perp.y, z0 - perp.z),
        (y1 - perp.y, z1 - perp.z),
        (y1 + perp.y, z1 + perp.z),
        (y0 + perp.y, z0 + perp.z),
    ]
    return _extrude_quad(bm, poly, x_in, x_out, plane="YZ", mat_index=mat_index)


def _finalize_obj(name, bm, col, materials, bevel_w=0.007, bevel_segs=2, angle_deg=30):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm(name, bm, col, materials)
    uv_box(obj, tile=1.0)
    if bevel_w > 0.0:
        add_bevel(obj, width=bevel_w, segments=bevel_segs, limit='ANGLE', angle_deg=angle_deg)
    finish_shading(obj, angle_deg=angle_deg)
    return obj


def _build_threshold(col):
    """Low rough fieldstone/flagstone threshold step under doorway (Z=0.000..0.240, Y=-1.915..-1.56)."""
    bm = bmesh.new()
    sx0 = DOOR_X0 - 0.020  # 0.680
    sx1 = DOOR_X1 + 0.020  # 1.880
    j1 = sx0 + 0.365       # 1.045
    j2 = sx1 - 0.345       # 1.535
    slabs = [
        (
            [(sx0, -1.912), (j1 - 0.004, -1.916), (j1 - 0.010, -1.566), (sx0 + 0.002, -1.564)],
            [(sx0 + 0.014, -1.890), (j1 - 0.012, -1.894), (j1 - 0.015, -1.572), (sx0 + 0.016, -1.570)],
            [0.232, 0.236, 0.240, 0.237],
        ),
        (
            [(j1 + 0.006, -1.916), (j2 - 0.005, -1.910), (j2 + 0.002, -1.560), (j1, -1.560)],
            [(j1 - 0.002, -1.892), (j2 - 0.012, -1.888), (j2 - 0.004, -1.566), (j1 - 0.006, -1.566)],
            [0.235, 0.231, 0.238, 0.240],
        ),
        (
            [(j2 + 0.005, -1.909), (sx1, -1.914), (sx1 - 0.002, -1.568), (j2 + 0.012, -1.565)],
            [(j2 - 0.002, -1.886), (sx1 - 0.014, -1.891), (sx1 - 0.016, -1.574), (j2 + 0.005, -1.571)],
            [0.230, 0.234, 0.239, 0.236],
        ),
    ]
    for bot_q, top_q, z_tops in slabs:
        _add_stone_slab(bm, bot_q, top_q, z_tops, mat_index=0)

    _box_bounds(bm, sx0 + 0.030, sx1 - 0.030, -1.870, -1.540, 0.000, 0.205, mat_index=0)

    return _finalize_obj("BI2_openings_threshold", bm, col, [M("stone")], bevel_w=0.014, bevel_segs=2, angle_deg=32)


def _build_door_frame(col):
    """Heavy rough-hewn timber doorway surround (koloda) seated deeply across the front log wall,
    lowered to DOOR_OPEN_Z1=1.660 / DOOR_FRAME_Z1=1.840 so a full log course sits above the lintel."""
    bm = bmesh.new()

    # Outer sloped threshold timber sill seated onto the stone step
    _extrude_quad(
        bm,
        [
            (-1.740, DOOR_Z0 - 0.018),
            (-1.408, DOOR_Z0 - 0.018),
            (-1.408, DOOR_Z0 + 0.082),
            (-1.740, DOOR_Z0 + 0.068),
        ],
        DOOR_X0 - 0.015,
        DOOR_X1 + 0.015,
        plane="YZ",
        mat_index=0,
    )
    # Inner threshold riser bridging up toward FLOOR_Z=0.420
    _box_bounds(bm, DOOR_OPEN_X0 - 0.020, DOOR_OPEN_X1 + 0.020, -1.545, -1.400, DOOR_Z0 + 0.065, FLOOR_Z - 0.010, mat_index=0)

    # Heavy left & right jambs (Y=-1.705..-1.415, proud 3.1 cm past front log face -1.674)
    _box_bounds(bm, DOOR_X0, DOOR_OPEN_X0, -1.705, -1.415, DOOR_Z0 + 0.060, DOOR_OPEN_Z1 + 0.015, mat_index=0)
    _box_bounds(bm, DOOR_OPEN_X1, DOOR_X1, -1.705, -1.415, DOOR_Z0 + 0.060, DOOR_OPEN_Z1 + 0.015, mat_index=0)

    # Stepped inner door-stop rabbet strips (четверть) on jambs & lintel underside
    _box_bounds(bm, DOOR_OPEN_X0 - 0.008, DOOR_OPEN_X0 + 0.020, -1.620, -1.565, DOOR_Z0 + 0.075, DOOR_OPEN_Z1 - 0.005, mat_index=0)
    _box_bounds(bm, DOOR_OPEN_X1 - 0.020, DOOR_OPEN_X1 + 0.008, -1.620, -1.565, DOOR_Z0 + 0.075, DOOR_OPEN_Z1 - 0.005, mat_index=0)
    _box_bounds(bm, DOOR_OPEN_X0 + 0.014, DOOR_OPEN_X1 - 0.014, -1.615, -1.568, DOOR_OPEN_Z1 - 0.022, DOOR_OPEN_Z1 + 0.008, mat_index=0)

    # Heavy overhanging lintel beam (Z=DOOR_OPEN_Z1..DOOR_FRAME_Z1 = 1.660..1.840)
    _box_bounds(bm, DOOR_X0 - 0.045, DOOR_X1 + 0.040, -1.735, -1.400, DOOR_OPEN_Z1, DOOR_FRAME_Z1, mat_index=0)

    return _finalize_obj("BI2_openings_door_frame", bm, col, [M("timber")], bevel_w=0.011, bevel_segs=2, angle_deg=30)


def _build_door_leaf(col):
    """Battered 4-plank wooden door with Z-battens on rear (+v) face, swung ~154.5 deg outward
    from closed (25.5 deg from +X wall) so its tip clears the front wall within Y >= -2.04 m."""
    bm = bmesh.new()

    # 4 varied-width weathered vertical planks with 6 mm gaps (sum = 0.675 m)
    plank_specs = [
        (0.165, 0.041, -0.021, 0.000, -0.002),
        (0.169, 0.038, -0.018, 0.003, 0.001),
        (0.163, 0.042, -0.022, -0.002, 0.002),
        (0.160, 0.039, -0.019, 0.002, -0.003),
    ]
    gap = 0.006
    u = 0.0
    for w, thick, v_front, dz_bot, dz_top in plank_specs:
        _add_local_box(
            bm, _door_xform,
            u, u + w,
            v_front, v_front + thick,
            DOOR_Z_BOT + dz_bot, DOOR_Z_TOP + dz_top,
            mat_index=0,
        )
        u += w + gap

    # Horizontal top & bottom timber battens on rear (+v) side (start u=0.065 so they clear jamb cleanly)
    for bz in (0.560, 1.390):
        _add_local_box(
            bm, _door_xform,
            0.065, DOOR_W - 0.020,
            0.014, 0.046,
            bz - 0.046, bz + 0.046,
            mat_index=1,
        )

    # Diagonal Z-brace timber batten between bottom-hinge and top-latch corners
    p0 = Vector((0.095, 0.595))
    p1 = Vector((DOOR_W - 0.055, 1.355))
    d = (p1 - p0).normalized()
    perp = Vector((-d.y, d.x)) * 0.038
    z_poly = [
        (p0.x - perp.x, p0.y - perp.y),
        (p1.x - perp.x, p1.y - perp.y),
        (p1.x + perp.x, p1.y + perp.y),
        (p0.x + perp.x, p0.y + perp.y),
    ]
    _add_local_prism_uz(bm, _door_xform, z_poly, 0.018, 0.042, mat_index=1)

    return _finalize_obj("BI2_openings_door_leaf", bm, col, [M("plank"), M("timber")], bevel_w=0.006, bevel_segs=2, angle_deg=30)


def _add_jagged_char_splinters(bm, ix0, ix1, iz0, iz1, y_mid, back_variant=False, mat_index=0):
    """Build crisp thin (18-26 mm) fire-shattered charred wooden sash/board splinters around a
    hollow jagged opening (NO flat opaque backing plane; zero ngons; zero coplanar faces)."""
    sx = ix1 - ix0
    sz = iz1 - iz0

    def pt(fx, fz):
        return (ix0 + fx * sx, iz0 + fz * sz)

    if not back_variant:
        pieces = [
            ([(-0.040, -0.032), (0.14, -0.032), (0.04, 0.22), (-0.040, 0.28)], -0.014, 0.010),
            ([(-0.032, 0.20), (0.21, 0.34), (0.07, 0.56), (-0.032, 0.62)], -0.008, 0.016),
            ([(-0.024, 0.54), (0.16, 0.78), (0.12, 1.036), (-0.024, 1.036)], -0.016, 0.008),
            ([(-0.028, 0.36), (0.26, 0.45), (-0.028, 0.52)], -0.003, 0.021),
            ([(0.82, -0.034), (1.042, -0.034), (1.042, 0.30), (0.91, 0.20)], -0.013, 0.011),
            ([(0.77, 0.24), (1.034, 0.24), (1.034, 0.68), (0.88, 0.54)], -0.019, 0.005),
            ([(0.84, 0.60), (1.026, 0.60), (1.026, 1.038), (0.76, 0.89)], -0.007, 0.017),
            ([(1.030, 0.66), (0.71, 0.78), (1.030, 0.88)], -0.001, 0.023),
            ([(0.06, 0.90), (0.92, 0.87), (1.020, 1.042), (-0.020, 1.042)], -0.022, 0.002),
            ([(0.44, 0.72), (0.53, 0.79), (0.55, 1.030), (0.45, 1.030)], -0.006, 0.018),
            ([(-0.018, -0.042), (1.018, -0.042), (0.90, 0.09), (0.10, 0.06)], -0.020, 0.004),
            ([(0.34, -0.030), (0.46, -0.030), (0.39, 0.17)], -0.002, 0.020),
        ]
    else:
        pieces = [
            ([(-0.040, -0.032), (0.20, -0.032), (0.27, 0.28), (-0.040, 0.34)], -0.014, 0.010),
            ([(-0.032, 0.26), (0.14, 0.44), (0.22, 0.72), (-0.032, 0.76)], -0.008, 0.016),
            ([(-0.024, 0.68), (0.16, 0.86), (0.10, 1.036), (-0.024, 1.036)], -0.016, 0.008),
            ([(0.78, -0.034), (1.042, -0.034), (1.042, 0.36), (0.84, 0.26)], -0.013, 0.011),
            ([(0.82, 0.30), (1.034, 0.30), (1.034, 0.74), (0.90, 0.62)], -0.019, 0.005),
            ([(0.86, 0.66), (1.026, 0.66), (1.026, 1.038), (0.78, 0.90)], -0.007, 0.017),
            ([(0.72, -0.028), (1.028, 0.16), (0.86, 0.34)], -0.001, 0.023),
            ([(0.05, 0.88), (0.94, 0.91), (1.020, 1.042), (-0.020, 1.042)], -0.022, 0.002),
            ([(0.54, 0.73), (0.64, 0.80), (0.63, 1.030), (0.53, 1.030)], -0.006, 0.018),
            ([(-0.018, -0.042), (1.018, -0.042), (0.88, 0.10), (0.14, 0.07)], -0.020, 0.004),
            ([(0.24, -0.030), (0.37, -0.030), (0.31, 0.18)], -0.002, 0.020),
        ]

    for rel_pts, dy0, dy1 in pieces:
        poly = [pt(fx, fz) for fx, fz in rel_pts]
        if len(poly) == 3:
            _extrude_tri(bm, poly, y_mid + dy0, y_mid + dy1, plane="XZ", mat_index=mat_index)
        else:
            _extrude_quad(bm, poly, y_mid + dy0, y_mid + dy1, plane="XZ", mat_index=mat_index)


def _shutter_transforms():
    """Shared transforms for left & right crooked front window shutters (used by wood & iron)."""
    z_mid = 0.5 * (WIN_F_Z0 + WIN_F_Z1)
    xf_left = _shutter_xform_factory((WIN_F_X0 - 0.022, -1.724, z_mid), side_sign=-1.0, tilt_deg=13.0, swing_out_deg=24.0)
    xf_right = _shutter_xform_factory((WIN_F_X1 + 0.022, -1.724, z_mid - 0.006), side_sign=+1.0, tilt_deg=14.5, swing_out_deg=26.0)
    return xf_left, xf_right


def _build_win_front(col):
    """Front broken charred window timber frame + two crooked battered plank shutters."""
    bm = bmesh.new()
    fw = 0.095
    sh = 0.100
    x0, x1, z0, z1 = WIN_F_X0, WIN_F_X1, WIN_F_Z0, WIN_F_Z1
    ix0, ix1 = x0 + fw, x1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    _extrude_quad(bm, [(x0, iz0 - 0.012), (ix0, iz0 - 0.012), (ix0, iz1), (x0, z1)], -1.715, -1.415, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(ix1, iz0 - 0.012), (x1, iz0 - 0.012), (x1, z1), (ix1, iz1)], -1.715, -1.415, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(x0, z1), (x1, z1), (ix1, iz1), (ix0, iz1)], -1.720, -1.410, plane="XZ", mat_index=0)
    _extrude_quad(
        bm,
        [(-1.745, z0), (-1.406, z0), (-1.406, iz0), (-1.745, iz0 - 0.012)],
        x0 - 0.015,
        x1 + 0.015,
        plane="YZ",
        mat_index=0,
    )

    xf_left, xf_right = _shutter_transforms()
    sh_h = 0.720
    sh_w_planks = [(0.094, 0.032, -0.016), (0.096, 0.029, -0.014), (0.092, 0.033, -0.017)]
    gap = 0.006
    for idx, xf in enumerate((xf_left, xf_right)):
        u = 0.008
        for k, (pw, pt, vf) in enumerate(sh_w_planks):
            dz0 = (-0.005 if (k + idx) % 2 == 0 else 0.004)
            dz1 = (0.006 if k == 1 else -0.004)
            _add_local_box(bm, xf, u, u + pw, vf, vf + pt, -0.5 * sh_h + dz0, 0.5 * sh_h + dz1, mat_index=1)
            u += pw + gap
        total_u = u - gap
        for cw in (-0.210, +0.210):
            _add_local_box(bm, xf, 0.016, total_u - 0.012, 0.012, 0.036, cw - 0.032, cw + 0.032, mat_index=0)

    return _finalize_obj("BI2_openings_win_front", bm, col, [M("timber"), M("plank")], bevel_w=0.005, bevel_segs=1, angle_deg=30)


def _build_win_right(col):
    """Right intact gable boarded-up square window (+X wall) with 2 crooked horizontal planks matching ref/right.png."""
    bm = bmesh.new()
    fw = 0.098
    sh = 0.102
    y0, y1, z0, z1 = WIN_R_Y0, WIN_R_Y1, WIN_R_Z0, WIN_R_Z1
    iy0, iy1 = y0 + fw, y1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    _extrude_quad(bm, [(y0, iz0 - 0.012), (iy0, iz0 - 0.012), (iy0, iz1), (y0, z1)], 2.600, 2.875, plane="YZ", mat_index=0)
    _extrude_quad(bm, [(iy1, iz0 - 0.012), (y1, iz0 - 0.012), (y1, z1), (iy1, iz1)], 2.600, 2.875, plane="YZ", mat_index=0)
    _extrude_quad(bm, [(y0, z1), (y1, z1), (iy1, iz1), (iy0, iz1)], 2.596, 2.879, plane="YZ", mat_index=0)
    _extrude_quad(
        bm,
        [(2.596, z0), (2.890, z0), (2.890, iz0 - 0.012), (2.596, iz0)],
        y0 - 0.012,
        y1 + 0.012,
        plane="XZ",
        mat_index=0,
    )

    _box_bounds(bm, 2.685, 2.725, iy0 - 0.025, iy1 + 0.025, iz0 - 0.020, iz1 + 0.020, mat_index=2)

    # Two recessed vertical center planks inside frame (leaving dark vertical slits left/right like right.png)
    _box_bounds(bm, 2.772, 2.806, -0.148, -0.005, iz0 - 0.010, iz1 + 0.010, mat_index=1)
    _box_bounds(bm, 2.775, 2.809, +0.005, +0.148, iz0 - 0.010, iz1 + 0.010, mat_index=1)

    # 2 wide rough crooked horizontal planks nailed across the opening (matching ref/right.png)
    _add_tilted_plank_x(bm, 2.872, 2.911, y0 - 0.068, y1 + 0.064, 1.320, 1.435, 0.078, mat_index=1)
    _add_tilted_plank_x(bm, 2.869, 2.907, y0 - 0.056, y1 + 0.080, 1.115, 1.005, 0.080, mat_index=1)

    return _finalize_obj("BI2_openings_win_right", bm, col, [M("timber"), M("plank"), M("char_wood")], bevel_w=0.005, bevel_segs=1, angle_deg=30)


def _build_vent_right(col):
    """Raw unframed attic vent cutout on intact +X gable: clean recessed dark inner lining tucked
    strictly inside the log wall (X=2.615..2.795, behind outer log face 2.854) with no protruding frame."""
    bm = bmesh.new()
    y0, y1 = VENT_R_Y0, VENT_R_Y1
    z0, z1 = VENT_R_Z0, VENT_R_Z1

    # Recessed dark inner sleeve tucked inside the gable log thickness (zero outer casing protrusion)
    _box_bounds(bm, 2.632, 2.795, y0 - 0.016, y0 + 0.010, z0 - 0.008, z1 + 0.008, mat_index=0)
    _box_bounds(bm, 2.632, 2.795, y1 - 0.010, y1 + 0.016, z0 - 0.008, z1 + 0.008, mat_index=0)
    _box_bounds(bm, 2.626, 2.790, y0 - 0.018, y1 + 0.018, z1 - 0.010, z1 + 0.016, mat_index=0)
    _box_bounds(bm, 2.626, 2.790, y0 - 0.018, y1 + 0.018, z0 - 0.016, z0 + 0.010, mat_index=0)

    # Deep dark attic interior backing plate sealing sky behind raw vent cutout
    _box_bounds(bm, 2.615, 2.652, y0 - 0.012, y1 + 0.012, z0 - 0.012, z1 + 0.012, mat_index=0)

    return _finalize_obj("BI2_openings_vent_right", bm, col, [M("char_wood")], bevel_w=0.0, angle_deg=35)


def _build_win_left(col):
    """Left collapsed gable boarded-up square window (-X wall) with 2 crooked horizontal planks matching ref/hero_3q.png."""
    bm = bmesh.new()
    fw = 0.095
    sh = 0.098
    y0, y1, z0, z1 = WIN_L_Y0, WIN_L_Y1, WIN_L_Z0, WIN_L_Z1
    iy0, iy1 = y0 + fw, y1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    _extrude_quad(bm, [(y0, iz0 - 0.012), (iy0, iz0 - 0.012), (iy0, iz1), (y0, z1)], -3.210, -2.940, plane="YZ", mat_index=0)
    _extrude_quad(bm, [(iy1, iz0 - 0.012), (y1, iz0 - 0.012), (y1, z1), (iy1, iz1)], -3.210, -2.940, plane="YZ", mat_index=0)
    _extrude_quad(bm, [(y0, z1), (y1, z1), (iy1, iz1), (iy0, iz1)], -3.214, -2.936, plane="YZ", mat_index=0)
    _extrude_quad(
        bm,
        [(-3.224, z0), (-2.936, z0), (-2.936, iz0), (-3.224, iz0 - 0.012)],
        y0 - 0.012,
        y1 + 0.012,
        plane="XZ",
        mat_index=0,
    )

    _box_bounds(bm, -3.065, -3.025, iy0 - 0.025, iy1 + 0.025, iz0 - 0.020, iz1 + 0.020, mat_index=2)
    _box_bounds(bm, -3.148, -3.105, -0.026, +0.026, iz0 - 0.010, iz1 + 0.010, mat_index=0)

    # 2 rough slightly crooked horizontal weathered planks nailed across the opening (matching ref/hero_3q.png)
    _add_tilted_plank_x(bm, -3.245, -3.207, y0 - 0.058, y1 + 0.048, 1.345, 1.275, 0.074, mat_index=1)
    _add_tilted_plank_x(bm, -3.242, -3.206, y0 - 0.048, y1 + 0.062, 1.005, 1.068, 0.076, mat_index=1)

    return _finalize_obj("BI2_openings_win_left", bm, col, [M("timber"), M("plank"), M("char_wood")], bevel_w=0.005, bevel_segs=1, angle_deg=30)


def _build_win_back(col):
    """Back broken charred window (+Y wall) heavy timber frame matching ref/back.png."""
    bm = bmesh.new()
    fw = 0.095
    sh = 0.098
    x0, x1, z0, z1 = WIN_B_X0, WIN_B_X1, WIN_B_Z0, WIN_B_Z1
    ix0, ix1 = x0 + fw, x1 - fw
    iz0, iz1 = z0 + sh, z1 - fw

    _extrude_quad(bm, [(x0, iz0 - 0.012), (ix0, iz0 - 0.012), (ix0, iz1), (x0, z1)], 1.420, 1.705, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(ix1, iz0 - 0.012), (x1, iz0 - 0.012), (x1, z1), (ix1, iz1)], 1.420, 1.705, plane="XZ", mat_index=0)
    _extrude_quad(bm, [(x0, z1), (x1, z1), (ix1, iz1), (ix0, iz1)], 1.415, 1.710, plane="XZ", mat_index=0)
    _extrude_quad(
        bm,
        [(1.415, z0), (1.720, z0), (1.720, iz0 - 0.012), (1.415, iz0)],
        x0 - 0.014,
        x1 + 0.014,
        plane="YZ",
        mat_index=0,
    )

    return _finalize_obj("BI2_openings_win_back", bm, col, [M("timber")], bevel_w=0.005, bevel_segs=1, angle_deg=30)


def _build_char_shards(col):
    """Thin crisp fire-shattered charred inner sash & splinter fragments for front and back broken windows."""
    bm = bmesh.new()
    _add_jagged_char_splinters(
        bm,
        WIN_F_X0 + 0.095, WIN_F_X1 - 0.095,
        WIN_F_Z0 + 0.100, WIN_F_Z1 - 0.095,
        y_mid=-1.580,
        back_variant=False,
        mat_index=0,
    )
    _add_jagged_char_splinters(
        bm,
        WIN_B_X0 + 0.095, WIN_B_X1 - 0.095,
        WIN_B_Z0 + 0.098, WIN_B_Z1 - 0.095,
        y_mid=+1.575,
        back_variant=True,
        mat_index=0,
    )
    return _finalize_obj("BI2_openings_char_shards", bm, col, [M("char_wood")], bevel_w=0.0, angle_deg=35)


def _build_iron(col):
    """Forged-iron hardware across all openings: door strap hinges, knuckles, pintles,
    pull rings, crooked front shutter hinges with jamb knuckles, and rosehead nails."""
    bm = bmesh.new()

    # 1. Front door: 2 forged-iron tapered strap hinges on visible (-v) face (Z=1.390, Z=0.560)
    strap_stations = [
        (-0.014, 0.052),
        (0.042, 0.046),
        (0.096, 0.030),
        (0.440, 0.026),
        (0.488, 0.042),
        (0.555, 0.010),
    ]
    for hz in (1.390, 0.560):
        _add_forged_strap(bm, _door_xform, strap_stations, hz, -0.037, -0.018, chamfer=0.004, mat_index=0)
        _add_clean_cyl(
            bm,
            _door_xform(-0.012, -0.016, hz - 0.056),
            _door_xform(-0.012, -0.016, hz + 0.056),
            0.015, 0.015, segments=8, mat_index=0,
        )
        # Pintle anchor embedded cleanly into right jamb (Y=-1.705..-1.415) and bridging to knuckle
        _box_bounds(
            bm,
            DOOR_OPEN_X1 + 0.004, DOOR_OPEN_X1 + 0.095,
            -1.744, -1.685,
            hz - 0.030, hz + 0.030,
            mat_index=0,
        )
        for bu in (0.045, 0.195, 0.355, 0.485):
            _add_forged_nail(bm, _door_xform(bu, -0.033, hz), _door_xform(bu, -0.047, hz), 0.012, 0.005, mat_index=0)

    # 2. Front door forged iron pull rings (visible -v face + matching rear latch ring)
    pu, pz_eye = 0.580, 1.005
    esc_stations = [(pu - 0.022, 0.034), (pu, 0.058), (pu + 0.022, 0.034)]
    _add_forged_strap(bm, _door_xform, esc_stations, pz_eye - 0.010, -0.032, -0.017, chamfer=0.003, mat_index=0)
    for rz in (pz_eye + 0.028, pz_eye - 0.048):
        _add_forged_nail(bm, _door_xform(pu, -0.028, rz), _door_xform(pu, -0.039, rz), 0.009, 0.004, mat_index=0)
    _add_clean_cyl(bm, _door_xform(pu, -0.022, pz_eye), _door_xform(pu, -0.050, pz_eye), 0.010, 0.010, segments=8, mat_index=0)
    ring_pts = []
    for i in range(12):
        th = 2.0 * math.pi * i / 12
        taper = 0.74 + 0.26 * (0.5 - 0.5 * math.cos(th))
        ru = pu + 0.035 * math.sin(th) * taper
        rz = pz_eye - 0.062 + 0.066 * math.cos(th)
        rv = -0.046 - 0.006 * (0.5 - 0.5 * math.cos(th))
        ring_pts.append(_door_xform(ru, rv, rz))
    _add_ring_loop(bm, ring_pts, 0.009, segs=6, mat_index=0)

    pu_b = 0.625
    _add_forged_strap(bm, _door_xform, [(pu_b - 0.018, 0.028), (pu_b, 0.048), (pu_b + 0.018, 0.028)], pz_eye - 0.008, 0.031, 0.017, chamfer=0.003, mat_index=0)
    _add_clean_cyl(bm, _door_xform(pu_b, 0.021, pz_eye), _door_xform(pu_b, 0.047, pz_eye), 0.009, 0.009, segments=6, mat_index=0)
    back_ring_pts = []
    for i in range(10):
        th = 2.0 * math.pi * i / 10
        ru = pu_b + 0.032 * math.sin(th)
        rz = pz_eye - 0.048 + 0.052 * math.cos(th)
        rv = 0.042 + 0.005 * (0.5 - 0.5 * math.cos(th))
        back_ring_pts.append(_door_xform(ru, rv, rz))
    _add_ring_loop(bm, back_ring_pts, 0.008, segs=6, mat_index=0)

    # 3. Front window crooked shutter hinges (jamb pintle + knuckle + bent forged strap onto shutter)
    xf_left, xf_right = _shutter_transforms()
    sh_strap = [(-0.006, 0.021), (0.045, 0.019), (0.175, 0.015), (0.218, 0.006)]
    for side_sign, xf, jamb_outer_x in ((-1.0, xf_left, WIN_F_X0), (+1.0, xf_right, WIN_F_X1)):
        for cw in (-0.210, +0.210):
            _add_forged_strap(bm, xf, sh_strap, cw, -0.027, -0.011, chamfer=0.003, mat_index=0)
            p_sh = xf(0.008, -0.018, cw)
            kn_z = max(WIN_F_Z0 + 0.105, min(WIN_F_Z1 - 0.095, p_sh.z))
            kn_x = jamb_outer_x - side_sign * 0.014
            jx0 = min(kn_x, jamb_outer_x - side_sign * 0.068)
            jx1 = max(kn_x, jamb_outer_x - side_sign * 0.068)
            _box_bounds(bm, jx0, jx1, -1.727, -1.706, kn_z - 0.020, kn_z + 0.020, mat_index=0)
            _add_clean_cyl(bm, (kn_x, -1.725, kn_z - 0.028), (kn_x, -1.725, kn_z + 0.028), 0.010, 0.010, segments=6, mat_index=0)
            beam(bm, (kn_x, -1.724, kn_z), p_sh, 0.009, 0.022, mat_index=0)
            for nu in (0.052, 0.145):
                _add_forged_nail(bm, xf(nu, -0.023, cw), xf(nu, -0.034, cw), 0.008, 0.004, mat_index=0)

    # 4. Right gable boarded window forged rosehead nail heads (both ends of 2 horizontal planks)
    r_planks = [
        (WIN_R_Y0 - 0.068, WIN_R_Y1 + 0.064, 1.320, 1.435, 2.909),
        (WIN_R_Y0 - 0.056, WIN_R_Y1 + 0.080, 1.115, 1.005, 2.905),
    ]
    for ya, yb, za, zb, x_face in r_planks:
        for y_nail in (WIN_R_Y0 + 0.048, WIN_R_Y1 - 0.048):
            t = (y_nail - ya) / (yb - ya)
            zn = za + t * (zb - za)
            for dz_off in (-0.030, +0.030):
                _add_forged_nail(bm, (x_face - 0.004, y_nail, zn + dz_off), (x_face + 0.011, y_nail, zn + dz_off), 0.012, 0.005, mat_index=0)

    # 5. Left gable boarded window forged rosehead nail heads (both ends of 2 horizontal planks)
    l_planks = [
        (WIN_L_Y0 - 0.058, WIN_L_Y1 + 0.048, 1.345, 1.275, -3.243),
        (WIN_L_Y0 - 0.048, WIN_L_Y1 + 0.062, 1.005, 1.068, -3.240),
    ]
    for ya, yb, za, zb, x_face in l_planks:
        for y_nail in (WIN_L_Y0 + 0.048, WIN_L_Y1 - 0.048):
            t = (y_nail - ya) / (yb - ya)
            zn = za + t * (zb - za)
            for dz_off in (-0.028, +0.028):
                _add_forged_nail(bm, (x_face + 0.004, y_nail, zn + dz_off), (x_face - 0.011, y_nail, zn + dz_off), 0.012, 0.005, mat_index=0)

    return _finalize_obj("BI2_openings_iron", bm, col, [M("iron")], bevel_w=0.0, angle_deg=35)


def build(sc, col):
    _build_threshold(col)
    _build_door_frame(col)
    _build_door_leaf(col)
    _build_win_front(col)
    _build_win_right(col)
    _build_vent_right(col)
    _build_win_left(col)
    _build_win_back(col)
    _build_char_shards(col)
    _build_iron(col)
