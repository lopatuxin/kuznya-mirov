# Interior of the burnt izba: heavy floor joists & crawlspace ash subfloor on foundation top,
# uniform rough-hewn plank floor (M("plank") for smooth radial vertex-color burning, staggered
# over joists with central burn-through slot), ruined traditional Russian masonry stove (печь)
# positioned in the open central-left roof breach sightline (X=-1.55..-0.10, Y=0.22..1.58)
# facing -Y/+X with stepped plinth, firewood niche, 5-voussoir firebox arch, collapsed vault,
# and east rubble fan, 5 fallen charred rafters/purlins (leaning beams embedded solidly into
# inner back wall logs), layered broken charred roof-plank heap, and broken corner wall bench.
# Built by blender-part-builder; shared dimensions come from dims.py.

import math
import random
import bmesh
from mathutils import Vector, Euler


# Bounds & layout constants (strictly inside walls X in [-3.10, 3.10], Y in [-1.69, 1.69])
JOIST_Z_BOT = 0.205         # overlaps FOUND_Z_TOP (0.220) by 15 mm
JOIST_Z_TOP = 0.384         # overlaps plank underside (0.380) by 4 mm
PLANK_Z_BOT = 0.380
FLOOR_X_HALF = 3.090        # span 6.18 m vs dims.py target 6.12 m (+1.0%)
FLOOR_Y_HALF = 1.660        # span 3.32 m vs dims.py target 3.26 m (+1.8%)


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


def _masonry_block(bm, center, size, rot=(0.0, 0.0, 0.0), taper_top=0.95,
                   jitter=0.04, seed=0, mat_index=0):
    """Hand-dressed rough rectangular stone/masonry block (4-sided tapered prism, pure quads)."""
    rnd = random.Random(seed)
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    M_rot = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)

    base_corners = [(-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)]
    lo, hi = [], []
    for cx, cy in base_corners:
        jx0 = rnd.uniform(-jitter, jitter) * sx
        jy0 = rnd.uniform(-jitter, jitter) * sy
        jx1 = rnd.uniform(-jitter, jitter) * sx
        jy1 = rnd.uniform(-jitter, jitter) * sy
        jz1 = rnd.uniform(-0.008, 0.008)
        lo.append(c + M_rot @ Vector((cx + jx0, cy + jy0, -sz)))
        hi.append(c + M_rot @ Vector(((cx + jx1) * taper_top, (cy + jy1) * taper_top, sz + jz1)))
    return _loft_closed(bm, [lo, hi], mat_index=mat_index)


def _rubble_rock(bm, center, size, rot=(0.0, 0.0, 0.0), seed=0, mat_index=0):
    """Irregular faceted fallen masonry rubble stone (chamfered 3-ring rock, pure quads)."""
    rnd = random.Random(seed)
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    M_rot = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)

    base_angs = [0.62, 2.32, 3.82, 5.42]
    angs = [a + rnd.uniform(-0.18, 0.18) for a in base_angs]
    rads = [1.0 + rnd.uniform(-0.14, 0.14) for _ in range(4)]
    mx = max(abs(math.cos(a)) * r for a, r in zip(angs, rads))
    my = max(abs(math.sin(a)) * r for a, r in zip(angs, rads))

    rings = []
    for zl, sc in ((-sz, 0.88), (0.06 * sz, 1.05), (sz, 0.60)):
        pts = []
        for a, r in zip(angs, rads):
            px = (math.cos(a) * r / mx) * sx * sc * (1.0 + rnd.uniform(-0.06, 0.06))
            py = (math.sin(a) * r / my) * sy * sc * (1.0 + rnd.uniform(-0.06, 0.06))
            pz = zl + (rnd.uniform(-0.010, 0.010) if zl > -sz + 1e-4 else 0.0)
            pts.append(c + M_rot @ Vector((px, py, pz)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _oriented_box(bm, center, size, rot=(0.0, 0.0, 0.0), mat_index=0):
    """Closed 6-face box centered at `center`, rotated by Euler `rot` (radians)."""
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    M_rot = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)
    lo = [c + M_rot @ Vector(p) for p in ((-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz))]
    hi = [c + M_rot @ Vector(p) for p in ((-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz))]
    return _loft_closed(bm, [lo, hi], mat_index=mat_index)


def _charred_beam(bm, p0, p1, w, h, taper1=0.74, splinter0=False, splinter1=True,
                  roll=0.0, seed=0, mat_index=0):
    """Hewn charred beam from p0 to p1 with 3 sections and fractured oblique burned ends."""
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

    ts = [0.0, 0.55, 1.0]
    scales = [0.94 if splinter0 else 1.0, 1.0, taper1 if splinter1 else 1.0]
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
                along_off = rnd.uniform(-0.05, 0.05)
            elif idx == 2 and splinter1:
                along_off = (0.045 if ci in (1, 2) else -0.045) + rnd.uniform(-0.015, 0.015)
            pts.append(base + ax * along_off + s_vec * (cx + rnd.uniform(-0.004, 0.004))
                       + u_vec * (cy + rnd.uniform(-0.004, 0.004)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _charred_log(bm, p0, p1, r0, r1, segments=8, rings_n=3, seed=0, mat_index=0):
    """Broken charred round purlin/firewood log with quad-capped fractured ends (zero ngons)."""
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

    ts = [0.0, 1.0] if rings_n == 2 else [0.0, 0.55, 1.0]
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
                a_off = 0.035 * math.cos(ang + 0.5)
            elif idx == len(ts) - 1:
                a_off = 0.050 * math.sin(ang - 0.3)
            pts.append(base + ax * a_off + (side * math.cos(ang) + up * math.sin(ang)) * rr)
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _broken_plank(bm, p0, p1, width, thick, roll=0.0, taper0=1.0, taper1=0.72,
                  skew0=0.06, skew1=0.11, mat_index=0):
    """Broken, splintered plank from p0 to p1 (2-ring tapered loft with jagged skewed ends)."""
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


def _build_joists(col):
    """7 heavy transverse floor joists along Y + 2 inset perimeter ledger beams + dark
    crawlspace ash subfloor sealing the central burn-through slot."""
    bm = bmesh.new()
    joist_xs = [-3.01, -2.01, -1.01, 0.00, 1.00, 2.00, 3.01]
    jh = JOIST_Z_TOP - JOIST_Z_BOT
    jz = 0.5 * (JOIST_Z_BOT + JOIST_Z_TOP)
    for x in joist_xs:
        mi = 1 if (-0.80 <= x <= 2.10) else 0  # 0=timber, 1=char_wood
        box(bm, (x, 0.0, jz), (0.14, FLOOR_Y_HALF * 2.0, jh), mat_index=mi)

    # 2 perimeter ledger joists along X inset 40 mm inside end joists (zero coplanar end faces!)
    lz_bot = JOIST_Z_BOT + 0.006
    lz_top = JOIST_Z_TOP - 0.006
    lz = 0.5 * (lz_bot + lz_top)
    lh = lz_top - lz_bot
    for sy in (-1.0, 1.0):
        box(bm, (0.0, sy * 1.600, lz), (6.08, 0.10, lh), mat_index=0)

    # Dark charred ash/earth crawlspace subfloor sealing the central burn-through slot (no sky/grass poke-through)
    box(bm, (0.0, 0.0, 0.250), (5.70, 2.96, 0.070), mat_index=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI_interior_joists", bm, col, [M("timber"), M("char_wood")])
    finish_shading(obj)
    return obj


def _build_floor(col):
    """Rough-hewn wide floorboards along X with 8 mm seams, built uniformly with M("plank")
    so vertex-color soot burns radially with zero Tetris-block seams, staggered over joists,
    with a central burn-through gap revealing blackened joists & crawlspace subfloor below."""
    bm = bmesh.new()
    rnd = random.Random(42)

    n_rows = 9
    gap = 0.008
    total_y = (FLOOR_Y_HALF - 0.01) * 2.0  # 3.30 m (-1.65..+1.65)
    plank_w = (total_y - gap * (n_rows - 1)) / n_rows

    # Natural staggered butt-joints landing cleanly over transverse joists (-2.01, -1.01, 0.00, +1.00, +2.00)
    row_joints = [
        (-2.01, 1.00),
        (-1.01, 2.00),
        (-2.01, 0.00),
        (-1.01, 2.00),
        (-2.01, 2.00),  # row 4: central burn-through slot X = +0.52 .. +1.14
        (-1.01, 2.00),  # row 5: central burn-through slot X = +0.72 .. +1.28
        (-2.01, 1.00),
        (-1.01, 2.00),
        (-2.01, 0.00),
    ]

    for row in range(n_rows):
        y0 = -0.5 * total_y + row * (plank_w + gap)
        yc = y0 + 0.5 * plank_w
        sl, sr = row_joints[row]

        if row == 4:
            # Central burn-through slot under debris heap (clear of stove X <= -0.12)
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, 0.52),
                (1.14, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]
        elif row == 5:
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, 0.72),
                (1.28, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]
        else:
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]

        for x0, x1 in segments:
            thick = 0.038 + rnd.uniform(-0.002, 0.004)
            zc = PLANK_Z_BOT + 0.5 * thick
            pw = plank_w - rnd.uniform(0.0, 0.002)
            box(bm, (0.5 * (x0 + x1), yc, zc), (x1 - x0, pw, thick), mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI_interior_floor", bm, col, [M("plank")])
    add_bevel(obj, width=0.005, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_stove(col):
    """Ruined traditional Russian masonry stove base (печь) placed in the open central-left
    roof breach sightline (X=-1.55..-0.10, Y=0.20..1.58, Z=0.40..1.65 m), facing -Y (and open
    at its collapsed +X shoulder) into the breach so the 55-deg game camera clearly sees the
    stepped fieldstone plinth, firewood niche, hearth ledge, 5-voussoir blackened firebox arch,
    broken upper chimney rim, and fallen rubble stones fanning across X=-0.25..+0.65."""
    bm_stone = bmesh.new()
    bm_rubble = bmesh.new()
    bm_char = bmesh.new()
    zf = 0.410  # seated 10 mm into floor planks

    # Stove envelope: X = -1.54 .. -0.11, Y = 0.22 .. 1.56, Z = 0.404 .. 1.65
    # Firebox mouth faces -Y (straight toward 55-deg game camera!), centered at X = -0.72
    # (offset slightly east on the stove body so the arch sits right in the open roof breach,
    # while the tall broken rear-left chimney stub rises on the -X/+Y shoulder).

    # --- 1. Stepped dressed-stone plinth (опечье, Z = 0.404..0.77) with -Y firewood niche ---
    # Unique bottom/top Z offsets prevent any coplanar overlaps between adjoining blocks.
    plinth = [
        # Lower course (Z ~ 0.404..0.60) leaving recessed firewood niche on -Y (X=-1.04..-0.40, Y=0.24..0.68)
        ((-0.83, 1.12, 0.506), (1.38, 0.86, 0.194), 0.008),    # rear solid plinth mass (bot 0.409)
        ((-1.28, 0.50, 0.506), (0.48, 0.52, 0.182), -0.016),   # west front plinth cheek (bot 0.415)
        ((-0.26, 0.50, 0.500), (0.30, 0.50, 0.192), 0.018),    # east front plinth cheek (bot 0.404)
        # Second stepped plinth course (Z ~ 0.57..0.77) with distinct bottom Zs (0.579, 0.586, 0.572)
        ((-0.83, 1.10, 0.676), (1.34, 0.88, 0.194), -0.010),   # rear stepped plinth (bot 0.579)
        ((-1.26, 0.50, 0.674), (0.46, 0.46, 0.176), 0.020),    # west stepped cheek (bot 0.586)
        ((-0.28, 0.50, 0.670), (0.32, 0.44, 0.196), -0.022),   # east stepped cheek (bot 0.572)
    ]
    for idx, (pos, sz, rz) in enumerate(plinth):
        _masonry_block(bm_stone, pos, sz, rot=(0.0, 0.0, rz), taper_top=0.96,
                       jitter=0.035, seed=200 + idx, mat_index=0)

    # Thick stone hearth deck & projecting front (-Y) hearth ledge (шесток, Z=0.736..0.862)
    _masonry_block(bm_stone, (-0.82, 0.94, 0.799), (1.38, 1.22, 0.126), rot=(0.0, 0.0, 0.008),
                   taper_top=0.98, jitter=0.025, seed=220, mat_index=0)
    _masonry_block(bm_stone, (-0.72, 0.312, 0.794), (0.98, 0.20, 0.104), rot=(0.0, 0.0, -0.012),
                   taper_top=0.96, jitter=0.03, seed=221, mat_index=0)

    # Charred firewood billets tucked inside the -Y firewood niche (подпечье, visible from 55-deg!)
    _charred_log(bm_char, (-0.86, 0.76, 0.460), (-0.82, 0.32, 0.456), 0.052, 0.045, segments=6, rings_n=2, seed=260)
    _charred_log(bm_char, (-0.64, 0.74, 0.460), (-0.68, 0.33, 0.456), 0.050, 0.044, segments=6, rings_n=2, seed=261)
    _charred_log(bm_char, (-0.75, 0.72, 0.525), (-0.73, 0.35, 0.520), 0.044, 0.040, segments=6, rings_n=2, seed=262)

    # --- 2. Main firebox walls (Z ~ 0.83..1.32) framing recessed blackened hearth opening ---
    # Opening on -Y face: X = -1.02 .. -0.42 (0.60 m wide), Z = 0.86 .. 1.32
    upper_walls = [
        ((-0.84, 1.38, 1.074), (1.30, 0.36, 0.492), 0.010),    # rear (+Y) wall (Z=0.828..1.320)
        ((-1.28, 0.96, 1.072), (0.44, 0.56, 0.460), -0.015),   # west rear cheek (Z=0.842..1.302)
        ((-1.24, 0.52, 1.068), (0.42, 0.38, 0.436), 0.018),    # west front cheek (Z=0.850..1.286)
        ((-0.26, 0.98, 1.070), (0.28, 0.54, 0.468), 0.014),    # east rear cheek (Z=0.836..1.304)
        ((-0.28, 0.54, 1.044), (0.26, 0.36, 0.396), -0.020),   # east broken front cheek (lower, Z=0.846..1.242)
    ]
    for idx, (pos, sz, rz) in enumerate(upper_walls):
        _masonry_block(bm_stone, pos, sz, rot=(0.0, 0.0, rz), taper_top=0.95,
                       jitter=0.04, seed=300 + idx, mat_index=0)

    # Crisp 5-voussoir semicircular masonry arch over the firebox mouth (-Y face, X=-1.02..-0.42)
    arch_cx = -0.72
    arch_cz = 1.035
    arch_r = 0.285
    for k in range(5):
        ang = math.radians(148.0 - k * 29.0)  # 148 deg (-X west) to 32 deg (+X east)
        vx = arch_cx + math.cos(ang) * arch_r
        vz = arch_cz + math.sin(ang) * arch_r
        tilt_y = -(ang - math.pi * 0.5)
        vy = 0.40 + (0.009 if k % 2 == 0 else -0.007)
        _masonry_block(bm_stone, (vx, vy, vz), (0.155, 0.24, 0.12), rot=(0.0, tilt_y, 0.0),
                       taper_top=0.92, jitter=0.025, seed=340 + k, mat_index=0)

    # Recessed blackened firebox interior & charred ash/ember bed (non-coplanar offsets)
    box(bm_char, (-0.72, 1.15, 1.050), (0.56, 0.14, 0.40), mat_index=0)   # soot back (+Y) wall (X=-1.00..-0.44)
    box(bm_char, (-1.01, 0.80, 1.030), (0.06, 0.62, 0.35), mat_index=0)   # west soot lining
    box(bm_char, (-0.43, 0.80, 1.040), (0.06, 0.62, 0.36), mat_index=0)   # east soot lining
    _masonry_block(bm_char, (-0.72, 0.78, 0.892), (0.54, 0.68, 0.10), rot=(0.02, 0.0, 0.03),
                   taper_top=0.80, jitter=0.08, seed=360, mat_index=0)    # ash & charcoal mound
    _charred_log(bm_char, (-0.88, 1.00, 0.945), (-0.56, 0.52, 0.925), 0.050, 0.038, segments=6, rings_n=2, seed=361)

    # --- 3. Broken upper masonry rim & rear chimney stub (Z = 1.26 .. 1.65) ---
    # Stepped down dramatically toward the collapsed east (+X) side facing the roof collapse!
    rim = [
        ((-1.26, 1.34, 1.40), (0.48, 0.40, 0.24), (0.02, -0.03, 0.03)),
        ((-0.76, 1.38, 1.38), (0.52, 0.34, 0.22), (-0.02, 0.02, -0.04)),
        ((-0.34, 1.36, 1.33), (0.34, 0.28, 0.16), (0.04, 0.03, 0.06)),
        ((-1.28, 0.88, 1.38), (0.42, 0.46, 0.22), (-0.02, 0.02, -0.02)),
        ((-1.22, 0.52, 1.33), (0.38, 0.32, 0.18), (0.03, -0.03, 0.05)),
        ((-0.26, 0.96, 1.30), (0.24, 0.36, 0.14), (-0.03, 0.04, -0.06)),
        # Highest broken chimney stub stones along rear-left (+Y/-X) reaching Z=1.65
        ((-1.22, 1.35, 1.56), (0.44, 0.34, 0.18), (-0.03, 0.02, -0.05)),
        ((-0.80, 1.37, 1.54), (0.38, 0.30, 0.16), (0.04, -0.02, 0.04)),
        # Fallen masonry vault blocks tumbled inside the broken open stove chamber
        ((-0.74, 0.86, 1.00), (0.28, 0.24, 0.14), (0.14, -0.18, 0.42)),
        ((-0.56, 0.98, 0.98), (0.24, 0.20, 0.13), (-0.16, 0.12, -0.35)),
    ]
    for idx, (pos, sz, rot) in enumerate(rim):
        _masonry_block(bm_stone, pos, sz, rot=rot, taper_top=0.86,
                       jitter=0.07, seed=400 + idx, mat_index=0)

    # --- 4. Fallen hearth masonry rubble fanning across X=-0.25..+0.65, Y=-0.10..+1.15 ---
    # Directly visible straight down through the collapsed roof breach from 55-deg camera!
    rubble = [
        # Fanning east (+X) from the collapsed east stove cheek into the open central breach
        ((-0.02, 1.06, zf + 0.085), (0.28, 0.24, 0.19), (0.04, -0.06, 0.40)),
        ((0.04, 0.72, zf + 0.080), (0.26, 0.22, 0.18), (-0.05, 0.07, 1.10)),
        ((0.24, 0.92, zf + 0.074), (0.24, 0.20, 0.16), (0.06, 0.04, 0.75)),
        ((0.46, 0.68, zf + 0.068), (0.23, 0.19, 0.15), (-0.06, 0.05, 1.45)),
        ((0.60, 0.44, zf + 0.062), (0.21, 0.18, 0.14), (0.05, -0.06, 0.55)),
        ((0.36, 1.12, zf + 0.064), (0.22, 0.18, 0.14), (-0.04, -0.05, 0.90)),
        ((0.02, 0.36, zf + 0.078), (0.25, 0.21, 0.17), (-0.04, -0.07, -0.50)),
        ((0.28, 0.26, zf + 0.065), (0.22, 0.18, 0.15), (0.05, -0.04, 0.25)),
        # Second-tier rubble stones resting solidly on lower stones beside stove east wall
        ((-0.01, 0.90, zf + 0.202), (0.21, 0.18, 0.14), (0.12, -0.10, 0.85)),
        ((0.02, 0.54, zf + 0.188), (0.20, 0.16, 0.13), (-0.10, 0.12, -0.30)),
        # Spilling south-east (-Y/+X) right in front of the hearth ledge (clear of door swing Y<-0.95)
        ((-0.20, 0.06, zf + 0.078), (0.26, 0.22, 0.17), (0.05, 0.04, 0.30)),
        ((0.12, -0.04, zf + 0.068), (0.24, 0.19, 0.15), (-0.06, -0.04, 0.95)),
        ((-0.56, 0.08, zf + 0.072), (0.24, 0.20, 0.16), (0.04, -0.06, -0.60)),
    ]
    for idx, (pos, sz, rot) in enumerate(rubble):
        _rubble_rock(bm_rubble, pos, sz, rot=rot, seed=500 + idx, mat_index=0)

    bmesh.ops.recalc_face_normals(bm_stone, faces=bm_stone.faces)
    obj_stone = obj_from_bm("BI_interior_stove", bm_stone, col, [M("stone")])
    add_bevel(obj_stone, width=0.012, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj_stone)

    bmesh.ops.recalc_face_normals(bm_rubble, faces=bm_rubble.faces)
    obj_rubble = obj_from_bm("BI_interior_rubble", bm_rubble, col, [M("stone")])
    finish_shading(obj_rubble, angle_deg=42)

    bmesh.ops.recalc_face_normals(bm_char, faces=bm_char.faces)
    obj_char = obj_from_bm("BI_interior_stove_char", bm_char, col, [M("char_wood")])
    finish_shading(obj_char, angle_deg=38)
    return obj_stone, obj_rubble, obj_char


def _build_fallen_beams(col):
    """5 dramatic fallen charred rafters, ceiling joists & snapped round purlin log inside
    the burned central cavity. Leaning beams #1, #2, #4 embed solidly INTO the inner round-log
    back wall (tips at Y=+1.66..+1.688 m hitting log crowns at Z=1.45 & Z=1.74 -> BVH overlap > 0,
    zero floating gap, zero poke-through past outer back wall, completely clear of WIN_B and door).
    Tallest beam tip reaches Z=1.855 m so interior Z-span hits exact 1.65 m target."""
    bm = bmesh.new()

    # 1. Hero leaning charred rafter #1: floor (+0.18, -0.78, 0.44) up to inner back wall (+0.58, +1.634, 1.78)
    #    Upper tip embeds solidly into log crown (Y=1.654 at Z=1.75), max Y~1.684 <= 1.69; 0.16 m clear west of WIN_B!
    _charred_beam(bm, (0.18, -0.78, 0.44), (0.58, 1.634, 1.78), 0.15, 0.14,
                  taper1=0.72, splinter0=True, splinter1=True, roll=0.14, seed=601)

    # 2. Crossing propped charred rafter #2: floor (+1.18, -0.88, 0.44) up-left across #1 past stove rubble
    #    to inner back wall (+0.12, +1.628, 1.47) -> embeds solidly into log crown (Y=1.639 at Z=1.45), max Y~1.684 <= 1.69!
    _charred_beam(bm, (1.18, -0.88, 0.44), (0.12, 1.628, 1.47), 0.135, 0.13,
                  taper1=0.74, splinter0=True, splinter1=True, roll=-0.18, seed=602)

    # 3. Fallen broken round charred purlin (слега) lying across the rubble & central debris heap
    _charred_log(bm, (-0.18, -0.02, 0.50), (1.84, 0.24, 0.485), 0.095, 0.075, segments=8, rings_n=3, seed=603)

    # 4. Propped charred rafter #4 (east side of breach): floor (+1.16, -0.34, 0.44) up to solid back-right
    #    wall (+2.14, +1.650, 1.46) -> embeds into log crown (Y=1.639 at Z=1.45), reaching Y~1.686; clear east of WIN_B!
    _charred_beam(bm, (1.16, -0.34, 0.44), (2.14, 1.650, 1.46), 0.13, 0.125,
                  taper1=0.70, splinter0=True, splinter1=True, roll=0.14, seed=604)

    # 5. Fallen charred ceiling joist lying low across front-center floor (seated against front inner wall
    #    between doorway and front window, completely clear of door swing X < -0.82)
    _charred_beam(bm, (-0.42, -1.62, 0.47), (1.60, -0.68, 0.52), 0.14, 0.12,
                  taper1=0.80, splinter0=True, splinter1=True, roll=0.06, seed=605)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI_interior_beams", bm, col, [M("char_wood")])
    add_bevel(obj, width=0.008, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_debris_heap(col):
    """Layered heap of 18 broken, splintered blackened roof planks & charred timber fragments
    resting solidly on the floor (Z=0.42), mingled with the fallen stove rubble and crossed over
    the fallen beams up to Z~0.92 m (clear of the relocated stove body at X<=-0.11, Y>=0.22)."""
    bm = bmesh.new()

    planks = [
        # --- Layer 1: floor-hugging broken roof planks under central-right collapse zone (Z ~ 0.42..0.50) ---
        ((-0.38, -0.42, 0.432), (0.68, -0.74, 0.440), 0.22, 0.042, 0.04, 0.90, 0.65, 0.06, 0.12),
        ((0.06, 0.12, 0.432), (1.12, 0.72, 0.448), 0.21, 0.040, -0.05, 0.85, 0.70, 0.05, 0.10),
        ((0.18, -0.96, 0.432), (1.36, -0.34, 0.455), 0.23, 0.042, 0.06, 0.88, 0.68, 0.07, 0.11),
        ((0.58, 1.06, 0.432), (1.68, 0.52, 0.442), 0.20, 0.040, -0.04, 0.78, 0.92, 0.09, 0.05),
        ((0.92, -0.18, 0.432), (2.02, 0.38, 0.436), 0.22, 0.042, 0.03, 0.92, 0.62, 0.05, 0.13),
        ((0.36, -0.12, 0.432), (1.38, 0.58, 0.442), 0.19, 0.038, -0.06, 0.80, 0.72, 0.08, 0.09),
        ((0.34, -0.36, 0.432), (1.46, -0.96, 0.438), 0.21, 0.040, 0.05, 0.74, 0.88, 0.10, 0.06),
        ((-0.14, -0.82, 0.432), (0.76, -0.22, 0.438), 0.18, 0.038, -0.03, 0.86, 0.64, 0.06, 0.11),

        # --- Layer 2: mid-pile slanted planks propped from floor/rubble onto purlin/joist/Layer 1 (Z ~ 0.43..0.72) ---
        ((0.18, 0.72, 0.435), (0.98, 0.04, 0.640), 0.21, 0.040, 0.16, 0.92, 0.66, 0.05, 0.12),
        ((1.22, 0.82, 0.435), (0.56, -0.04, 0.660), 0.20, 0.040, -0.18, 0.88, 0.68, 0.06, 0.10),
        ((0.02, -0.64, 0.435), (0.86, 0.16, 0.680), 0.22, 0.042, 0.12, 0.85, 0.62, 0.07, 0.12),
        ((1.56, -0.58, 0.435), (0.76, 0.24, 0.630), 0.21, 0.040, -0.14, 0.90, 0.70, 0.06, 0.11),
        ((1.88, 0.66, 0.435), (1.06, 0.04, 0.600), 0.19, 0.038, 0.15, 0.82, 0.68, 0.08, 0.10),

        # --- Layer 3: upper tumbled planks & charred timber chunks over beams & stove east rubble (Z ~ 0.54..0.92) ---
        ((0.22, -0.26, 0.540), (0.92, 0.54, 0.880), 0.18, 0.038, 0.24, 0.84, 0.58, 0.08, 0.13),
        ((1.06, -0.34, 0.540), (0.34, 0.42, 0.860), 0.19, 0.040, -0.26, 0.86, 0.62, 0.07, 0.12),
        ((0.54, 0.56, 0.440), (1.42, 0.12, 0.720), 0.17, 0.038, 0.20, 0.80, 0.64, 0.06, 0.11),
        ((1.24, 0.42, 0.560), (1.84, -0.18, 0.740), 0.18, 0.038, -0.18, 0.88, 0.66, 0.05, 0.10),
        # Broken charred plank leaning off the east rubble onto the central heap
        ((-0.06, 0.54, 0.600), (0.76, 0.14, 0.860), 0.12, 0.075, 0.28, 0.90, 0.72, 0.04, 0.08),
    ]

    for p0, p1, w, th, roll, t0, t1, sk0, sk1 in planks:
        _broken_plank(bm, p0, p1, w, th, roll=roll, taper0=t0, taper1=t1,
                      skew0=sk0, skew1=sk1, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI_interior_debris", bm, col, [M("char_wood")])
    add_bevel(obj, width=0.006, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_bench(col):
    """Rustic joined Russian izba corner wall bench (лавка) along inner right (+X) and
    front-right (-Y) walls (below window sills Z < 1.05 m), with its burned north section
    buckled and tipped onto the floor."""
    bm = bmesh.new()
    # Materials: 0 = M("timber"), 1 = M("char_wood")
    zf = 0.412  # seated 8 mm into floor planks

    # --- A. Right-wall bench (X = +2.54 .. +3.02, Y = -1.52 .. +0.96) ---
    # Intact south trestle leg seated inside foot pad (distinct Z bottoms -> zero coplanar overlap)
    box(bm, (2.78, -1.10, zf + 0.04), (0.46, 0.11, 0.08), mat_index=0)    # foot pad Z=0.412..0.492
    box(bm, (2.78, -1.10, zf + 0.22), (0.42, 0.07, 0.40), mat_index=0)    # leg Z=0.432..0.832
    # Mid trestle leg at Y = -0.10, canted & scorched
    _oriented_box(bm, (2.76, -0.10, zf + 0.20), (0.40, 0.07, 0.41), rot=(0.14, 0.05, 0.0), mat_index=1)
    # Collapsed/snapped north leg tipped on floor at Y = +0.62
    _oriented_box(bm, (2.68, 0.62, zf + 0.08), (0.38, 0.07, 0.24), rot=(1.12, -0.15, 0.35), mat_index=1)

    # Intact south seat plank (M("timber"))
    _broken_plank(bm, (2.78, -1.52, 0.848), (2.78, -0.04, 0.836), 0.46, 0.060,
                  roll=0.03, taper0=1.0, taper1=0.92, skew0=0.0, skew1=0.07, mat_index=0)
    beam(bm, (2.76, -1.10, 0.62), (2.76, -0.08, 0.61), 0.06, 0.08, mat_index=0)

    # Broken/tipped charred north bench plank dipping down to floor at Y=+0.96
    _broken_plank(bm, (2.75, -0.12, 0.820), (2.66, 0.96, 0.435), 0.44, 0.058,
                  roll=-0.14, taper0=0.94, taper1=0.78, skew0=0.06, skew1=0.09, mat_index=1)

    # --- B. Joined front-right wall bench under front window (X = +1.48 .. +2.64, Y = -1.58 .. -1.16) ---
    box(bm, (1.66, -1.37, zf + 0.205), (0.07, 0.38, 0.41), mat_index=1)
    box(bm, (2.42, -1.37, zf + 0.205), (0.07, 0.38, 0.41), mat_index=0)
    beam(bm, (1.66, -1.37, 0.60), (2.42, -1.37, 0.60), 0.06, 0.07, mat_index=0)
    _broken_plank(bm, (1.48, -1.37, 0.818), (2.64, -1.37, 0.838), 0.40, 0.055,
                  roll=-0.04, taper0=0.86, taper1=1.0, skew0=0.05, skew1=0.0, mat_index=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BI_interior_bench", bm, col, [M("timber"), M("char_wood")])
    add_bevel(obj, width=0.008, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def build(sc, col):
    _build_joists(col)
    _build_floor(col)
    _build_stove(col)
    _build_fallen_beams(col)
    _build_debris_heap(col)
    _build_bench(col)
