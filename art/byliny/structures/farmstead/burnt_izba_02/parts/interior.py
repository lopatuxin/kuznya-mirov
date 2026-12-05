# Interior of the second burnt izba (Byliny_BurntIzba02):
# - Sealed dark charred crawlspace subfloor box (M("char_wood"), Z=0.125..0.280 m)
# - Heavy transverse floor joists + inset perimeter ledgers (M("timber"), M("char_wood"))
# - Weathered timber plank floor on joists (Z=FLOOR_Z=0.42 m, M("plank")) with scorched/charred
#   broken planks (M("char_wood")) around the burn-through breach revealing joists & subfloor
# - Tall ruined polygonal/rounded rough fieldstone hearth ring / stove base (M("stone"),
#   X=-0.60..+0.35, Y=-0.25..+0.68, Z=0.40..1.38 m) positioned in the rear-center of the open
#   roof breach so it is unobstructed in both hero_3q and 55-deg game views, with flat-bedded
#   coursed masonry, sunken dark ash & charred firewood bowl (M("char_wood")), and tumbled rubble
# - Grounded collapsed charred roof-plank lean-to baffle (X=-2.03..-0.93, Y=+0.48..+1.37,
#   Z=0.42..1.89 m) blocking direct sky/grass glare through aligned WIN_F and WIN_B in front,
#   back, and 55-deg game views
# - Grounded diagonal fallen charred roof rafters, purlin, and splintered roof boards strictly
#   clear of the open front doorway sightline (DOOR_OPEN_X0=0.86..DOOR_OPEN_X1=1.58) and inside
#   X=-2.90..+2.58, Y=-1.40..+1.40, Z<=1.91 m (every piece grounded, zero floating).
# Built by blender-part-builder; shared dimensions come from dims.py.

import math
import random
import bmesh
from mathutils import Vector, Euler


# Interior bounds derived from dims.py
SUBFLOOR_X0 = WALL_X_LEFT + 0.060      # -3.020 m (embeds 54 mm into left wall logs)
SUBFLOOR_X1 = WALL_X_RIGHT - 0.060     # +2.680 m (embeds 54 mm into right wall logs)
SUBFLOOR_HY = WALL_HALF_Y - 0.060      # 1.500 m (embeds 54 mm into front/back wall logs)
SUBFLOOR_Z0 = 0.125                    # +5 mm clear of walls plinth course seam at Z=0.120 (zero coplanar)
SUBFLOOR_Z1 = 0.280

JOIST_Z_BOT = 0.240                    # embeds 40 mm into subfloor & 10 mm into plinth top (0.250)
JOIST_Z_TOP = 0.386                    # embeds 6 mm into floor planks (PLANK_Z_BOT = 0.380)
PLANK_Z_BOT = 0.380
FLOOR_X0 = -2.960
FLOOR_X1 = 2.620
FLOOR_HY = 1.440

# Hearth ring center & outer envelope: X=-0.60..+0.35, Y=-0.25..+0.68, Z=0.40..1.38 m
HEARTH_CX = -0.125
HEARTH_CY = 0.215


def _cap_quads(bm, loop, flip=False, mat_index=0):
    """Fill a closed vertex loop (n >= 3) with quads/tris only — zero ngons, zero wire edges."""
    pts = list(reversed(loop)) if flip else list(loop)
    n = len(pts)
    faces = []
    if n <= 4:
        f = bm.faces.new(pts)
        f.material_index = mat_index
        faces.append(f)
        return faces
    a, b = 1, n - 1
    f0 = bm.faces.new((pts[0], pts[a], pts[a + 1], pts[b]))
    f0.material_index = mat_index
    faces.append(f0)
    a += 1
    while b - a >= 3:
        f = bm.faces.new((pts[a], pts[a + 1], pts[b - 1], pts[b]))
        f.material_index = mat_index
        faces.append(f)
        a += 1
        b -= 1
    if b - a == 2:
        f = bm.faces.new((pts[a], pts[a + 1], pts[b]))
        f.material_index = mat_index
        faces.append(f)
    return faces


def _loft_closed(bm, rings, mat_index=0):
    """Loft equal-length 3D point loops into a closed solid (pure quads/tris, zero ngons)."""
    vloops = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(vloops[0])
    faces = []
    for a, b in zip(vloops, vloops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)
    faces.extend(_cap_quads(bm, vloops[0], flip=True, mat_index=mat_index))
    faces.extend(_cap_quads(bm, vloops[-1], flip=False, mat_index=mat_index))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _hearth_ring_pt(theta, rx, ry):
    """Rounded-D / chamfered-square perimeter point around (HEARTH_CX, HEARTH_CY):
    squarer masonry corner at back-left (-X, +Y), rounder polygonal arc at front-right (+X, -Y)."""
    ct, st = math.cos(theta), math.sin(theta)
    back_left = 0.5 * (1.0 - ct) * 0.5 + 0.5 * (1.0 + st) * 0.5
    p = 2.10 + 1.15 * back_left
    denom = (abs(ct) ** p + abs(st) ** p) ** (1.0 / p)
    scale = 1.0 / max(denom, 1e-6)
    return HEARTH_CX + ct * scale * rx, HEARTH_CY + st * scale * ry


def _flat_stone_block(bm, center, size, rot=(0.0, 0.0, 0.0), seed=0, mat_index=0):
    """Hand-laid rough flat-bedded medieval fieldstone block (8-sided 3-ring chamfered slab,
    pure quads/tris): wide horizontal bedding planes with lightly chamfered coping edges."""
    rnd = random.Random(seed)
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    M_rot = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)

    base_xy = [
        (-0.98, -0.78),
        (-0.36, -1.00),
        (0.36, -1.00),
        (0.98, -0.78),
        (0.98, 0.78),
        (0.36, 1.00),
        (-0.36, 1.00),
        (-0.98, 0.78),
    ]
    jxy = [(x * (1.0 + rnd.uniform(-0.05, 0.05)), y * (1.0 + rnd.uniform(-0.05, 0.05))) for x, y in base_xy]

    rings = []
    for zl, sc_x, sc_y in ((-sz, 0.94, 0.94), (0.35 * sz, 1.01, 1.01), (sz, 0.88, 0.87)):
        pts = []
        for bx, by in jxy:
            px = bx * sx * sc_x * (1.0 + rnd.uniform(-0.03, 0.03))
            py = by * sy * sc_y * (1.0 + rnd.uniform(-0.03, 0.03))
            pz = zl + rnd.uniform(-0.005, 0.005)
            pts.append(c + M_rot @ Vector((px, py, pz)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _rubble_rock(bm, center, size, rot=(0.0, 0.0, 0.0), seed=0, mat_index=0):
    """Fallen rough flat-bedded fieldstone chunk (5-sided 3-ring slab rock, pure quads/tris)."""
    rnd = random.Random(seed)
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    M_rot = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)

    angs = [2.0 * math.pi * i / 5.0 + rnd.uniform(-0.18, 0.18) for i in range(5)]
    rads = [1.0 + rnd.uniform(-0.14, 0.14) for _ in range(5)]
    mx = max(abs(math.cos(a)) * r for a, r in zip(angs, rads))
    my = max(abs(math.sin(a)) * r for a, r in zip(angs, rads))

    rings = []
    for zl, sc in ((-sz, 0.92), (0.20 * sz, 1.02), (sz, 0.78)):
        pts = []
        for a, r in zip(angs, rads):
            px = (math.cos(a) * r / mx) * sx * sc * (1.0 + rnd.uniform(-0.05, 0.05))
            py = (math.sin(a) * r / my) * sy * sc * (1.0 + rnd.uniform(-0.05, 0.05))
            pz = zl + (rnd.uniform(-0.006, 0.006) if zl > -sz + 1e-4 else 0.0)
            pts.append(c + M_rot @ Vector((px, py, pz)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _charred_beam(bm, p0, p1, w, h, taper1=0.76, splinter0=True, splinter1=True,
                  roll=0.0, seed=0, mat_index=0):
    """Hewn charred roof beam from p0 to p1 with 3 sections and fractured oblique burned ends."""
    rnd = random.Random(seed)
    p0, p1 = Vector(p0), Vector(p1)
    dv = p1 - p0
    L = dv.length
    ax = dv / L
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-5:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = side.cross(ax).normalized()
    cr, sr = math.cos(roll), math.sin(roll)
    s_vec = side * cr + up * sr
    u_vec = -side * sr + up * cr

    ts = [0.0, 0.52, 1.0]
    scales = [0.96 if splinter0 else 1.0, 1.0, taper1 if splinter1 else 1.0]
    rings = []
    for idx, (t, sc_f) in enumerate(zip(ts, scales)):
        base = p0 + ax * (L * t)
        hw = 0.5 * w * sc_f
        hh = 0.5 * h * sc_f
        corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        pts = []
        for ci, (cx, cy) in enumerate(corners):
            along_off = 0.0
            if idx == 0 and splinter0:
                along_off = rnd.uniform(-0.030, 0.030)
            elif idx == 2 and splinter1:
                along_off = (0.036 if ci in (1, 2) else -0.036) + rnd.uniform(-0.010, 0.010)
            pts.append(base + ax * along_off + s_vec * (cx + rnd.uniform(-0.004, 0.004))
                       + u_vec * (cy + rnd.uniform(-0.004, 0.004)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _charred_log(bm, p0, p1, r0, r1, segments=8, rings_n=3, seed=0, mat_index=0):
    """Broken charred round purlin or firewood log with quad-capped fractured ends (zero ngons)."""
    rnd = random.Random(seed)
    p0, p1 = Vector(p0), Vector(p1)
    dv = p1 - p0
    L = dv.length
    ax = dv / L
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-5:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = side.cross(ax).normalized()

    ts = [0.0, 1.0] if rings_n == 2 else [0.0, 0.54, 1.0]
    rings = []
    for idx, t in enumerate(ts):
        base = p0 + ax * (L * t)
        r = r0 * (1.0 - t) + r1 * t
        pts = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            rr = r * (1.0 + rnd.uniform(-0.05, 0.05))
            a_off = 0.0
            if idx == 0:
                a_off = 0.024 * math.cos(ang + 0.5)
            elif idx == len(ts) - 1:
                a_off = 0.036 * math.sin(ang - 0.3)
            pts.append(base + ax * a_off + (side * math.cos(ang) + up * math.sin(ang)) * rr)
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _broken_plank(bm, p0, p1, width, thick, roll=0.0, taper0=1.0, taper1=0.74,
                  skew0=0.05, skew1=0.10, mat_index=0):
    """Broken splintered plank from p0 to p1 (2-ring tapered loft with skewed broken ends)."""
    p0, p1 = Vector(p0), Vector(p1)
    dv = p1 - p0
    ax = dv.normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-5:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = side.cross(ax).normalized()
    cr, sr = math.cos(roll), math.sin(roll)
    s_vec = side * cr + up * sr
    u_vec = -side * sr + up * cr

    hw0 = 0.5 * width * taper0
    hw1 = 0.5 * width * taper1
    ht = 0.5 * thick

    def _sec(center, hw, skew):
        s_a = skew
        s_b = -skew * 0.65
        return [
            center + ax * s_a - s_vec * hw - u_vec * ht,
            center + ax * s_b + s_vec * hw - u_vec * ht,
            center + ax * s_b + s_vec * hw + u_vec * ht,
            center + ax * s_a - s_vec * hw + u_vec * ht,
        ]

    return _loft_closed(bm, [_sec(p0, hw0, skew0), _sec(p1, hw1, skew1)], mat_index=mat_index)


def _build_subfloor_and_joists(col):
    """Sealed dark charred crawlspace subfloor box (Z=0.125..0.280 m) + 7 heavy transverse
    floor joists along Y + 2 inset perimeter ledger beams along X."""
    bm_sub = bmesh.new()
    sub_cx = 0.5 * (SUBFLOOR_X0 + SUBFLOOR_X1)
    sub_lx = SUBFLOOR_X1 - SUBFLOOR_X0
    sub_ly = SUBFLOOR_HY * 2.0
    sub_cz = 0.5 * (SUBFLOOR_Z0 + SUBFLOOR_Z1)
    sub_lz = SUBFLOOR_Z1 - SUBFLOOR_Z0
    box(bm_sub, (sub_cx, 0.0, sub_cz), (sub_lx, sub_ly, sub_lz), mat_index=0)
    bmesh.ops.recalc_face_normals(bm_sub, faces=bm_sub.faces)
    obj_sub = obj_from_bm("BI2_interior_subfloor", bm_sub, col, [M("char_wood")])
    finish_shading(obj_sub)

    bm_j = bmesh.new()
    joist_xs = [-2.88, -1.96, -1.04, -0.17, 0.70, 1.62, 2.54]
    jh = JOIST_Z_TOP - JOIST_Z_BOT
    jz = 0.5 * (JOIST_Z_BOT + JOIST_Z_TOP)
    for x in joist_xs:
        mi = 1 if (-1.20 <= x <= 0.85) else 0  # 0=timber, 1=char_wood under central burn breach
        box(bm_j, (x, 0.0, jz), (0.130, FLOOR_HY * 2.0 + 0.02, jh), mat_index=mi)

    lz_bot = JOIST_Z_BOT + 0.008
    lz_top = JOIST_Z_TOP - 0.010
    lz = 0.5 * (lz_bot + lz_top)
    lh = lz_top - lz_bot
    for sy in (-1.0, 1.0):
        box(bm_j, (sub_cx, sy * 1.385, lz), (5.38, 0.090, lh), mat_index=0)

    bmesh.ops.recalc_face_normals(bm_j, faces=bm_j.faces)
    obj_j = obj_from_bm("BI2_interior_joists", bm_j, col, [M("timber"), M("char_wood")])
    finish_shading(obj_j)
    return obj_sub, obj_j


def _build_floor(col):
    """Weathered timber floorboards (M("plank")) staggered over transverse joists at FLOOR_Z=0.42 m,
    with scorched/charred broken planks (M("char_wood")) around the burn-through breach left and
    east of the hearth revealing blackened joists and the sealed crawlspace subfloor below."""
    bm = bmesh.new()
    rnd = random.Random(108)

    n_rows = 9
    gap = 0.008
    total_y = FLOOR_HY * 2.0  # 2.88 m (-1.44..+1.44)
    plank_w = (total_y - gap * (n_rows - 1)) / n_rows

    # Each row: list of (x0, x1, mat_index, broken_left, broken_right)
    # mat_index: 0=plank (weathered), 1=char_wood (scorched/charred near central breach)
    # Butt joints land cleanly over joists (-1.96, -1.04, -0.17, +0.70, +1.62)
    rows_spec = [
        # Row 0 (front wall & doorway threshold X=0.70..1.86 — intact weathered planks)
        [(-2.96, -1.044, 0, False, False), (-1.036, 0.696, 0, False, False), (0.704, 2.62, 0, False, False)],
        # Row 1 (front-mid, intact weathered planks across doorway corridor)
        [(-2.96, -1.964, 0, False, False), (-1.956, -0.174, 0, False, False), (-0.166, 2.62, 0, False, False)],
        # Row 2 (front-left burn-through gap X=-1.46..-0.80 revealing blackened joist -1.04 & subfloor)
        [(-2.96, -1.964, 0, False, False), (-1.956, -1.46, 1, False, True), (-0.80, 0.696, 1, True, False), (0.704, 2.62, 0, False, False)],
        # Row 3 (front rim of hearth at X=-0.60..+0.35 + left burn-through gap X=-1.52..-0.82)
        [(-2.96, -1.964, 0, False, False), (-1.956, -1.52, 1, False, True), (-0.82, 0.696, 1, True, False), (0.704, 2.62, 0, False, False)],
        # Row 4 (under hearth center + left burn-through gap X=-1.40..-0.84)
        [(-2.96, -1.964, 0, False, False), (-1.956, -1.40, 1, False, True), (-0.84, 0.696, 1, True, False), (0.704, 1.616, 0, False, False), (1.624, 2.62, 0, False, False)],
        # Row 5 (under hearth rear & baffle foot + small east burn slot X=+0.46..+0.80)
        [(-2.96, -1.964, 0, False, False), (-1.956, 0.46, 1, False, True), (0.80, 1.616, 0, True, False), (1.624, 2.62, 0, False, False)],
        # Row 6 (under rear hearth & baffle + small east burn slot X=+0.44..+0.76)
        [(-2.96, -1.964, 0, False, False), (-1.956, 0.44, 1, False, True), (0.76, 1.616, 0, True, False), (1.624, 2.62, 0, False, False)],
        # Row 7 (back-mid behind hearth)
        [(-2.96, -1.044, 0, False, False), (-1.036, 0.696, 1, False, False), (0.704, 2.62, 0, False, False)],
        # Row 8 (back wall edge)
        [(-2.96, -1.964, 0, False, False), (-1.956, -0.174, 0, False, False), (-0.166, 2.62, 0, False, False)],
    ]

    for row_idx, segments in enumerate(rows_spec):
        y0 = -FLOOR_HY + row_idx * (plank_w + gap)
        yc = y0 + 0.5 * plank_w
        for x0, x1, mi, brk_l, brk_r in segments:
            thick = 0.038 + rnd.uniform(0.0, 0.005)
            zc = PLANK_Z_BOT + 0.5 * thick
            pw = plank_w - rnd.uniform(0.0, 0.003)
            if brk_l or brk_r:
                t0 = 0.78 if brk_l else 1.0
                t1 = 0.78 if brk_r else 1.0
                sk0 = 0.055 if brk_l else 0.0
                sk1 = 0.060 if brk_r else 0.0
                _broken_plank(bm, (x0, yc, zc), (x1, yc, zc), pw, thick,
                              roll=0.0, taper0=t0, taper1=t1, skew0=sk0, skew1=sk1, mat_index=mi)
            else:
                box(bm, (0.5 * (x0 + x1), yc, zc), (x1 - x0, pw, thick), mat_index=mi)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI2_interior_floor", bm, col, [M("plank"), M("char_wood")])
    add_bevel(obj, width=0.004, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_hearth(col):
    """Tall ruined polygonal/rounded rough fieldstone hearth ring / stove base (M("stone"),
    X=-0.60..+0.35, Y=-0.25..+0.68, Z=0.40..1.38 m) placed in the rear-center of the open
    burned roof cavity so it reads clearly in BOTH hero_3q and 55-deg game views:
    solid stone hearth base pad, 5 stacked running-bond courses of flat-bedded fieldstone
    blocks (front-east crumbled notch at Z~0.96 m, west & back walls to Z~1.16 m, back-left
    broken crown peaking at Z~1.37 m), sunken dark ash/charcoal bowl with charred firewood
    (M("char_wood")), and tumbled rubble cobbles on the floor."""
    bm_stone = bmesh.new()
    bm_ash = bmesh.new()
    bm_rubble = bmesh.new()
    rnd = random.Random(309)

    # 1. Solid stone hearth floor pad (Z = 0.402 .. 0.680, raised bed inside ring so firepit
    #    bowl sits clearly visible in the upper half of the stone curb from hero_3q & 55-deg!)
    n_pad = 10
    pad_lo = [(*_hearth_ring_pt(2.0 * math.pi * i / n_pad, 0.43, 0.42), 0.402) for i in range(n_pad)]
    pad_hi = [(*_hearth_ring_pt(2.0 * math.pi * i / n_pad, 0.40, 0.39), 0.680) for i in range(n_pad)]
    _loft_closed(bm_stone, [pad_lo, pad_hi], mat_index=0)

    # 2. Stacked rough flat-bedded fieldstone ring walls (~0.96 m tall, Z = 0.404..1.375 m)
    # Centerline radii rx=0.372, ry=0.362, thickness ~0.194 m -> outer X=-0.595..+0.345, Y=-0.245..+0.675
    rx_mid, ry_mid = 0.372, 0.362
    n_ring = 9
    course_defs = [
        # (z_bot, z_top, phase_offset, keep_fn)
        # Course 0: full 9-stone foundation ring seated into floor (Z ~ 0.406..0.610)
        (0.406, 0.610, 0.00, lambda a360: True),
        # Course 1: full 9-stone running-bond course (Z ~ 0.584..0.790)
        (0.584, 0.790, 0.50, lambda a360: True),
        # Course 2: full 9-stone course (Z ~ 0.764..0.974) — crumbled front-east lip finishes cleanly here (~0.96 m)
        (0.764, 0.974, 0.04, lambda a360: True),
        # Course 3: 7 stones — open crumbled front-east notch around 330..28 deg stays at ~0.96 m
        (0.948, 1.164, 0.52, lambda a360: not (a360 >= 330.0 or a360 <= 28.0)),
        # Course 4: 4 ruined back-left corner crown stones (85..225 deg, peaking cleanly at Z ~ 1.37 m)
        (1.136, 1.368, 0.06, lambda a360: (85.0 <= a360 <= 225.0)),
    ]

    seed_id = 400
    for c_idx, (zb, zt, phase, keep_fn) in enumerate(course_defs):
        h_nom = zt - zb
        for i in range(n_ring):
            theta = 2.0 * math.pi * (i + phase) / n_ring
            a360 = math.degrees(theta) % 360.0
            if not keep_fn(a360):
                continue

            px, py = _hearth_ring_pt(theta, rx_mid, ry_mid)
            dt = 0.05
            tx1, ty1 = _hearth_ring_pt(theta + dt, rx_mid, ry_mid)
            tx0, ty0 = _hearth_ring_pt(theta - dt, rx_mid, ry_mid)
            tang_ang = math.atan2(ty1 - ty0, tx1 - tx0)

            nx1, ny1 = _hearth_ring_pt(theta + math.pi / n_ring, rx_mid, ry_mid)
            nx0, ny0 = _hearth_ring_pt(theta - math.pi / n_ring, rx_mid, ry_mid)
            seg_len = math.hypot(nx1 - nx0, ny1 - ny0)

            z_off = rnd.uniform(-0.006, 0.006)
            h_cur = h_nom * rnd.uniform(0.95, 1.04)
            if c_idx == 2 and (a360 >= 330.0 or a360 <= 28.0):
                h_cur *= 0.88  # weathered crumbled notch on front-east rim (~0.94 m)
            if c_idx == 4:
                h_cur = 0.228 if (115.0 <= a360 <= 190.0) else 0.192

            zc = zb + 0.5 * h_cur + z_off
            if c_idx == 0:
                zc = max(zc, 0.408 + 0.5 * h_cur)
            if c_idx == 4:
                zc = min(zc, 1.374 - 0.5 * h_cur)

            stone_len = seg_len * rnd.uniform(1.04, 1.10)
            stone_thk = (0.196 - 0.006 * c_idx) * rnd.uniform(0.96, 1.03)
            tilt_x = rnd.uniform(-0.026, 0.026)
            tilt_y = rnd.uniform(-0.026, 0.026)

            _flat_stone_block(
                bm_stone,
                (px, py, zc),
                (stone_len, stone_thk, h_cur),
                rot=(tilt_x, tilt_y, tang_ang + rnd.uniform(-0.03, 0.03)),
                seed=seed_id,
                mat_index=0,
            )
            seed_id += 1

    # 3. Hollow firepit bowl interior: sunken dark ash/charcoal bed + charred firewood stubs
    # Sunken cleanly at Z = 0.665..0.840 m below the stone curb (Z = 0.94..1.37 m)
    n_ash = 8
    ash_r0 = [(*_hearth_ring_pt(2.0 * math.pi * i / n_ash, 0.285, 0.275), 0.665) for i in range(n_ash)]
    ash_r1 = [(*_hearth_ring_pt(2.0 * math.pi * i / n_ash, 0.275, 0.265), 0.775 + rnd.uniform(-0.010, 0.012)) for i in range(n_ash)]
    ash_r2 = [(*_hearth_ring_pt(2.0 * math.pi * i / n_ash, 0.145, 0.135), 0.840 + rnd.uniform(-0.010, 0.014)) for i in range(n_ash)]
    _loft_closed(bm_ash, [ash_r0, ash_r1, ash_r2], mat_index=0)

    # 3 short charred firewood billets resting criss-crossed inside the dark firepit bowl
    _charred_log(bm_ash, (HEARTH_CX - 0.20, HEARTH_CY - 0.08, 0.822),
                 (HEARTH_CX + 0.16, HEARTH_CY + 0.07, 0.846), 0.042, 0.033, segments=6, rings_n=2, seed=480)
    _charred_log(bm_ash, (HEARTH_CX - 0.11, HEARTH_CY + 0.13, 0.830),
                 (HEARTH_CX + 0.14, HEARTH_CY - 0.12, 0.866), 0.039, 0.031, segments=6, rings_n=2, seed=481)
    _charred_log(bm_ash, (HEARTH_CX - 0.03, HEARTH_CY - 0.14, 0.856),
                 (HEARTH_CX + 0.06, HEARTH_CY + 0.11, 0.884), 0.035, 0.028, segments=6, rings_n=2, seed=482)

    # 4. Fallen flat-bedded fieldstone rubble tumbled off the broken front-east rim onto the floor
    #    (strictly clear of the open front doorway corridor X >= 0.86!)
    zf = 0.412
    rubble_specs = [
        ((0.40, -0.02, zf + 0.056), (0.24, 0.19, 0.120), (0.04, -0.04, 0.42)),
        ((0.52, 0.24, zf + 0.052), (0.22, 0.17, 0.112), (-0.04, 0.05, 1.15)),
        ((0.38, 0.48, zf + 0.054), (0.21, 0.17, 0.116), (0.04, 0.04, 0.78)),
        ((0.62, 0.06, zf + 0.046), (0.19, 0.15, 0.100), (-0.04, -0.04, 1.52)),
        ((0.24, -0.34, zf + 0.050), (0.22, 0.16, 0.108), (0.04, -0.04, -0.38)),
        ((-0.08, -0.38, zf + 0.048), (0.20, 0.15, 0.104), (-0.04, 0.04, 0.25)),
        ((-0.68, 0.34, zf + 0.048), (0.19, 0.15, 0.104), (-0.04, -0.04, -0.65)),
        # Two small crumbled rim stones tumbled inside the firepit ash bowl
        ((HEARTH_CX + 0.15, HEARTH_CY - 0.04, 0.832), (0.15, 0.12, 0.084), (0.09, -0.07, 0.55)),
        ((HEARTH_CX - 0.06, HEARTH_CY - 0.15, 0.822), (0.14, 0.11, 0.080), (-0.08, 0.06, -0.42)),
    ]
    for idx, (pos, sz, rot) in enumerate(rubble_specs):
        _rubble_rock(bm_rubble, pos, sz, rot=rot, seed=520 + idx, mat_index=0)

    bmesh.ops.recalc_face_normals(bm_stone, faces=bm_stone.faces)
    obj_stone = obj_from_bm("BI2_interior_hearth", bm_stone, col, [M("stone")])
    finish_shading(obj_stone, angle_deg=38)

    bmesh.ops.recalc_face_normals(bm_ash, faces=bm_ash.faces)
    obj_ash = obj_from_bm("BI2_interior_hearth_ash", bm_ash, col, [M("char_wood")])
    finish_shading(obj_ash, angle_deg=42)

    bmesh.ops.recalc_face_normals(bm_rubble, faces=bm_rubble.faces)
    obj_rubble = obj_from_bm("BI2_interior_rubble", bm_rubble, col, [M("stone")])
    finish_shading(obj_rubble, angle_deg=40)
    return obj_stone, obj_ash, obj_rubble


def _build_fallen_beams(col):
    """Grounded diagonal fallen charred roof rafters, collapsed roof-panel lean-to framing
    (supporting the WIN_F/WIN_B interior baffle), rear tie purlin, and snapped floor log.
    100% CLEAR of the open front doorway corridor (DOOR_OPEN_X0=0.86..DOOR_OPEN_X1=1.58)
    and 100% CLEAR of the stone hearth ring (X=-0.60..+0.35, Y=-0.25..+0.68).
    Strictly inside X=-2.90..+2.58, Y=-1.40..+1.40, Z<=1.91 m (size_z ~ 1.78 m)."""
    bm = bmesh.new()

    # 1. Left hero diagonal fallen rafter (runs left of hearth from front-left floor back-left
    #    matching hero_3q.png; crosses Beam 2 at (-2.38, +0.94, 1.38))
    _charred_beam(bm, (-1.34, -1.24, 0.435), (-2.50, 1.30, 1.620), 0.135, 0.125,
                  taper1=0.72, splinter0=True, splinter1=True, roll=0.14, seed=601, mat_index=0)

    # 2. Left-gable collapsed rafter propping Beam 1 & tying into left lean-to rafter Beam 3
    #    (locks under Beam 1 at (-2.38, +0.94, 1.31) and locks into Beam 3 at (-2.00, +1.18, 1.60))
    _charred_beam(bm, (-2.80, 0.44, 0.435), (-1.94, 1.24, 1.660), 0.120, 0.115,
                  taper1=0.74, splinter0=True, splinter1=True, roll=-0.15, seed=602, mat_index=0)

    # 3. Collapsed roof-panel lean-to left rafter (frames left side of WIN_F/WIN_B baffle,
    #    grounded on floor at Y=+0.46, rises with a slight organic slump to Y=+1.29, Z=1.74 m)
    _charred_beam(bm, (-2.00, 0.46, 0.435), (-1.94, 1.29, 1.740), 0.125, 0.118,
                  taper1=0.76, splinter0=True, splinter1=True, roll=0.05, seed=603, mat_index=0)

    # 4. Collapsed roof-panel lean-to right rafter (frames right side of WIN_F/WIN_B baffle,
    #    clear west of hearth X=-0.60, grounded on floor at Y=+0.48, rises to Y=+1.31, Z=1.80 m)
    _charred_beam(bm, (-1.00, 0.48, 0.435), (-0.96, 1.31, 1.800), 0.125, 0.118,
                  taper1=0.76, splinter0=True, splinter1=True, roll=-0.05, seed=604, mat_index=0)

    # 5. Lower tilted charred roof batten spanning lean-to rafters Beams 3 & 4 (X=-2.10..-0.86)
    _charred_beam(bm, (-2.10, 0.74, 0.855), (-0.86, 0.79, 0.935), 0.095, 0.088,
                  taper1=0.84, splinter0=True, splinter1=True, roll=0.05, seed=605, mat_index=0)

    # 6. Upper slumped charred rear roof purlin tying Beams 2, 3, 4, 7 & 8 along the back cavity
    #    (Y=+1.16..+1.20 — 50 cm behind hearth; stops at X=+0.70, strictly west of doorway X>=0.86!)
    _charred_beam(bm, (-2.12, 1.15, 1.500), (0.69, 1.20, 1.665), 0.105, 0.095,
                  taper1=0.80, splinter0=True, splinter1=True, roll=-0.06, seed=606, mat_index=0)

    # 7. East-of-hearth fallen rafter staying STRICTLY WEST of front doorway (X=+0.52..+0.68 < 0.86!)
    #    and clear east of hearth (X=+0.35); crosses Beam 6 & locks into Beam 8 near (+0.64, +1.18, 1.72)
    _charred_beam(bm, (0.52, -1.04, 0.435), (0.65, 1.28, 1.845), 0.130, 0.122,
                  taper1=0.72, splinter0=True, splinter1=True, roll=0.10, seed=607, mat_index=0)

    # 8. Back-wall prop rafter behind the hearth locking under Beam 7 & Beam 6 (strictly X <= +0.74 < 0.86!)
    _charred_beam(bm, (-0.34, 1.26, 0.435), (0.68, 1.18, 1.800), 0.120, 0.114,
                  taper1=0.74, splinter0=True, splinter1=True, roll=-0.14, seed=608, mat_index=0)

    # 9. Fallen snapped round charred purlin (слега) lying low across the left burn-through breach
    _charred_log(bm, (-2.18, -0.68, 0.470), (-0.72, 0.24, 0.480), 0.074, 0.058,
                 segments=8, rings_n=3, seed=609, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI2_interior_beams", bm, col, [M("char_wood")])
    add_bevel(obj, width=0.007, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_debris_boards(col):
    """Grounded collapsed charred roof-plank lean-to baffle (blocking 100% of sky/grass glare
    through aligned WIN_F and WIN_B in front, back, and 55-deg game views) plus scattered
    splintered roof boards (M("char_wood") and M("plank")) completely clear of the front doorway
    corridor (X=0.86..1.58) and stone hearth bowl."""
    bm = bmesh.new()

    # Tuple: (p0, p1, width, thick, roll, taper0, taper1, skew0, skew1, mat_index)
    # mat_index: 0 = M("char_wood"), 1 = M("plank")
    planks = []

    # --- A. Collapsed charred roof-plank lean-to baffle (7 overlapping slumped boards, M("char_wood")) ---
    # Spans continuously X = -2.04 .. -0.90 m, sloping with a slight organic slump from floor
    # (Y=+0.49, Z=0.425) up to (Y=+1.33, Z=1.75..1.83 m), nailed across Beams 3, 4, 5, 6.
    # Back layer (4 boards) + front-lapped seam-covering layer (3 boards) with >= 50 mm overlap
    # and irregular alternating snapped tips so it reads as broken roof decking with ZERO light leaks!
    # Tuple: (bx_bot, bx_top, y_top, z_top, width, sk0, sk1)
    baffle_back = [
        (-1.93, -1.87, 1.31, 1.755, 0.228, 0.04, 0.05),
        (-1.63, -1.57, 1.33, 1.815, 0.224, -0.03, -0.04),
        (-1.33, -1.28, 1.33, 1.785, 0.232, 0.03, 0.05),
        (-1.04, -0.99, 1.32, 1.770, 0.226, -0.04, -0.05),
    ]
    for bx0, bx1, yt, zt, bw, sk0, sk1 in baffle_back:
        planks.append(((bx0, 0.50, 0.425), (bx1, yt, zt), bw, 0.034, 0.0, 1.0, 0.94, sk0, sk1, 0))

    # Front-lapped seam-covering boards (offset -28 mm in Y / +14 mm in Z along room-facing slope normal ->
    # 6 mm physical embed into back layer, ZERO coplanar faces!)
    baffle_front = [
        (-1.78, -1.71, 1.29, 1.795, 0.232, -0.04, -0.05),
        (-1.48, -1.43, 1.31, 1.835, 0.228, 0.04, 0.04),
        (-1.18, -1.12, 1.30, 1.765, 0.236, -0.03, 0.05),
    ]
    for bx0, bx1, yt, zt, bw, sk0, sk1 in baffle_front:
        planks.append(((bx0, 0.472, 0.438), (bx1, yt, zt), bw, 0.034, 0.0, 1.0, 0.92, sk0, sk1, 0))

    # --- B. Scattered floor-hugging & leaning splintered roof boards (clear of doorway X=0.80..1.66!) ---
    planks.extend([
        # Left-front floor debris
        ((-2.58, -1.04, 0.432), (-1.56, -0.52, 0.436), 0.21, 0.038, 0.04, 0.88, 0.66, 0.06, 0.11, 0),
        ((-2.44, -0.24, 0.432), (-1.42, -0.88, 0.438), 0.19, 0.036, -0.05, 0.84, 0.70, 0.05, 0.09, 0),
        ((-2.62, 0.78, 0.432), (-1.92, 1.18, 0.438), 0.20, 0.038, 0.03, 0.90, 0.68, 0.06, 0.10, 0),
        # Front-center floor board (between front wall and hearth, well west of doorway)
        ((-1.18, -1.14, 0.432), (0.34, -0.84, 0.438), 0.19, 0.036, 0.03, 0.82, 0.68, 0.05, 0.09, 0),
        # Back-right corner floor board tucked east of doorway corridor (X >= 1.72)
        ((1.72, 0.96, 0.432), (2.42, 0.42, 0.436), 0.21, 0.038, -0.04, 0.86, 0.68, 0.06, 0.10, 1),
        # Slanted charred board leaning from left-front floor cleanly onto Beam 1 at (-1.68, -0.50, 0.78)
        ((-2.36, -0.78, 0.432), (-1.69, -0.52, 0.765), 0.19, 0.038, 0.16, 0.90, 0.66, 0.05, 0.06, 0),
        # Slanted weathered roof board leaning from floor behind hearth onto Beam 7 at (+0.60, +0.42, 1.30)
        ((-0.02, 1.06, 0.432), (0.59, 0.44, 1.280), 0.20, 0.038, -0.14, 0.88, 0.64, 0.05, 0.05, 1),
        # Slanted weathered roof board resting from front-left floor across fallen purlin Beam 9
        ((-1.88, -1.06, 0.432), (-1.18, -0.14, 0.560), 0.20, 0.038, 0.10, 0.86, 0.68, 0.05, 0.08, 1),
    ])

    for p0, p1, w, th, roll, t0, t1, sk0, sk1, mi in planks:
        _broken_plank(bm, p0, p1, w, th, roll=roll, taper0=t0, taper1=t1,
                      skew0=sk0, skew1=sk1, mat_index=mi)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI2_interior_debris", bm, col, [M("char_wood"), M("plank")])
    add_bevel(obj, width=0.005, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def build(sc, col):
    _build_subfloor_and_joists(col)
    _build_floor(col)
    _build_hearth(col)
    _build_fallen_beams(col)
    _build_debris_boards(col)
