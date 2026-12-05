# Interior of the Byliny farmstead wooden barn ("амбар хутора"):
# - Sealed dark crawlspace subfloor (M("char_wood"), Z=0.14..0.256 m, spanning X=-3.035..+3.035,
#   Y=-1.905..+1.905) blocking all sky/grass leaks through floor cracks or open double doors.
# - Heavy transverse floor joists & perimeter ledgers (Z=0.242..0.330 m) plus doorway threshold
#   riser beam at +X (X=+2.88..+3.02, Z=0.224..0.352 m) sealing the step-up behind the open doors.
# - Rough-hewn weathered plank barn floor (Z=FLOOR_Z=0.36 m, M("plank"), 11 longitudinal plank
#   rows with 9 mm seams, staggered over joists, intact at +X doorway with a small charred
#   burn-through slot under the roof fire breach revealing charred joists & dark subfloor).
# - Structural timber barn framing (M("timber") + scorched breach beams M("char_wood")):
#   4 sturdy interior vertical timber wall posts (X=-1.50, +1.50, Y=+-1.830, Z=0.335..2.456 m)
#   on footing pads with diagonal knee braces, 4 corner posts (X=+-2.92), longitudinal wall girts,
#   and transverse heavy loft tie-beams at Z=LOFT_FLOOR_Z=2.42 m (including a fire-waisted
#   blackened tie-beam at X=+1.50 and snapped charred loft joists at X=+0.68 and X=+2.25).
# - Partial dark timber hayloft floor (M("plank")) covering the intact -X rear half (X=-3.00..-0.10)
#   with a low hayloft edge curb rail (reaching Z=2.540 m), transitioning into ragged splintered
#   charred plank edges (M("char_wood")) around the fire-damaged +X zone beneath the roof hole.
# - Fallen charred roof rafters, snapped round purlin log, and layered splintered roof boards
#   grounded solidly on the barn floor directly in the 55-deg roof-hole sightline while keeping
#   the immediate +X doorway entry clear.
# Built by blender-part-builder; shared numbers come from dims.py.

import math
import random
import bmesh
from mathutils import Vector, Euler


# Bounds & layout constants (strictly inside walls X in [-3.04, +3.04], Y in [-1.92, +1.92], Z in [0.14, 2.54])
SUBFLOOR_X_HALF = 3.035     # 6.070 m span vs dims.py target 6.06 m (+0.2%)
SUBFLOOR_Y_HALF = 1.905     # 3.810 m span vs dims.py target 3.78 m (+0.8%)
SUBFLOOR_Z_BOT = 0.140      # lowest interior Z (total Z span 0.140..2.540 = 2.400 m exact)
SUBFLOOR_Z_TOP = 0.250

JOIST_Z_BOT = 0.242         # embeds 14 mm into subfloor top (0.256)
JOIST_Z_TOP = 0.330         # embeds 10 mm into floorboard underside (0.320)
PLANK_Z_BOT = 0.320         # mean plank thickness 0.040 m -> Z_top ~ FLOOR_Z (0.360)
FLOOR_X_HALF = 3.024
FLOOR_Y_HALF = 1.884

POST_Y = 1.830              # 0.136 m thick -> outer face 1.898 (touches inner log wall, >15 mm bevel clearance from tie-beams)
TIE_Y_HALF = 1.908          # transverse tie-beam span 3.816 m (+0.95% of 3.78 m, strictly inside +-1.92)
TIE_Z_BOT = 2.326
TIE_Z_TOP = 2.476           # centered at 2.401 m, loft deck seated at Z=2.466..2.506
LOFT_Z_BOT = 2.466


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


def _charred_beam(bm, p0, p1, w, h, taper0=1.0, taper1=0.72, splinter0=False, splinter1=True,
                  roll=0.0, seed=0, mat_index=0):
    """Hewn charred timber beam from p0 to p1 with 3 sections and fractured burned ends."""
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
    scales = [taper0, 0.5 * (taper0 + 1.0), taper1]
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
                along_off = (0.040 if ci in (0, 3) else -0.040) + rnd.uniform(-0.014, 0.014)
            elif idx == 2 and splinter1:
                along_off = (0.055 if ci in (1, 2) else -0.045) + rnd.uniform(-0.016, 0.016)
            jx = rnd.uniform(-0.004, 0.004) if (idx > 0 or splinter0) else 0.0
            jy = rnd.uniform(-0.004, 0.004) if (idx > 0 or splinter0) else 0.0
            pts.append(base + ax * along_off + s_vec * (cx + jx) + u_vec * (cy + jy))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _waisted_tie_beam(bm, x_c, y0, y1, z_c, w, h, sag=0.032, waist_y=-0.30, seed=0, mat_index=1):
    """Full-span transverse tie-beam along Y that narrows & sags slightly where charred by the fire."""
    rnd = random.Random(seed)
    stations = [
        (y0, 1.00, 1.00, 0.000),
        (y0 + 0.60, 0.96, 0.95, -0.007),
        (waist_y, 0.72, 0.72, -sag),
        (y1 - 0.82, 0.88, 0.86, -0.012),
        (y1, 1.00, 1.00, 0.000),
    ]
    rings = []
    for idx, (yy, sw, sh, dz) in enumerate(stations):
        hw = 0.5 * w * sw
        hh = 0.5 * h * sh
        corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        pts = []
        for cx, cz in corners:
            jx = rnd.uniform(-0.004, 0.004) if 0 < idx < len(stations) - 1 else 0.0
            jz = rnd.uniform(-0.004, 0.004) if 0 < idx < len(stations) - 1 else 0.0
            pts.append(Vector((x_c + cx + jx, yy, z_c + dz + cz + jz)))
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _charred_log(bm, p0, p1, r0, r1, segments=8, rings_n=3, seed=0, mat_index=0):
    """Broken charred round purlin log with quad-capped fractured ends (zero ngons)."""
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
                a_off = 0.038 * math.cos(ang + 0.5)
            elif idx == len(ts) - 1:
                a_off = 0.052 * math.sin(ang - 0.3)
            pts.append(base + ax * a_off + (side * math.cos(ang) + up * math.sin(ang)) * rr)
        rings.append(pts)
    return _loft_closed(bm, rings, mat_index=mat_index)


def _broken_plank(bm, p0, p1, width, thick, roll=0.0, taper0=1.0, taper1=0.72,
                  skew0=0.04, skew1=0.10, mat_index=0):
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


def _build_subfloor(col):
    """Sealed dark crawlspace subfloor (Z=0.140..0.256 m) spanning the full barn footprint
    inside the stone plinth so zero sky or grass rays can ever leak through floor seams or doors."""
    bm = bmesh.new()
    zc = 0.5 * (SUBFLOOR_Z_BOT + SUBFLOOR_Z_TOP)
    zh = SUBFLOOR_Z_TOP - SUBFLOOR_Z_BOT
    box(bm, (0.0, 0.0, zc), (SUBFLOOR_X_HALF * 2.0, SUBFLOOR_Y_HALF * 2.0, zh), mat_index=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_subfloor", bm, col, [M("char_wood")])
    finish_shading(obj)
    return obj


def _build_joists(col):
    """7 heavy transverse timber floor joists along Y + 2 inset perimeter ledgers + doorway
    threshold riser header beam at +X sealing the step up behind the open barn doors."""
    bm = bmesh.new()
    # Materials: 0 = M("timber"), 1 = M("char_wood")
    joist_xs = [-2.95, -1.97, -0.99, 0.00, 0.99, 1.97]
    jh = JOIST_Z_TOP - JOIST_Z_BOT
    jz = 0.5 * (JOIST_Z_BOT + JOIST_Z_TOP)
    for x in joist_xs:
        mi = 1 if (0.00 <= x <= 2.05) else 0
        box(bm, (x, 0.0, jz), (0.14, (SUBFLOOR_Y_HALF - 0.009) * 2.0, jh), mat_index=mi)

    # Heavy +X doorway threshold rim/riser joist (X=+2.88..+3.02, Z=0.224..0.352) closing off
    # the 12 cm step between the doorway threshold sill (Z=0.24) and floorboards (Z=0.36)
    box(bm, (2.956, 0.0, 0.5 * (0.224 + 0.352)), (0.128, (SUBFLOOR_Y_HALF - 0.011) * 2.0, 0.352 - 0.224), mat_index=0)

    # 2 longitudinal perimeter ledger joists inset 20 mm inside end joists & 6 mm inside joist Z
    lz_bot = JOIST_Z_BOT + 0.006
    lz_top = JOIST_Z_TOP - 0.006
    lz = 0.5 * (lz_bot + lz_top)
    lh = lz_top - lz_bot
    for sy in (-1.0, 1.0):
        box(bm, (0.0, sy * 1.835, lz), (5.72, 0.10, lh), mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_joists", bm, col, [M("timber"), M("char_wood")])
    finish_shading(obj)
    return obj


def _build_floor(col):
    """Heavy weathered timber barn floorboards along X (11 rows, 9 mm gaps, staggered butt-joints
    over transverse joists) built uniformly with M("plank") so soot blends smoothly in materials
    pass. Intact at the +X doorway entry; small burn-through slot directly under the roof breach
    exposes the blackened joist & sealed crawlspace subfloor below."""
    bm = bmesh.new()
    rnd = random.Random(73)

    n_rows = 11
    gap = 0.009
    total_y = FLOOR_Y_HALF * 2.0  # 3.768 m (-1.884..+1.884)
    plank_w = (total_y - gap * (n_rows - 1)) / n_rows

    # Staggered butt-joints landing cleanly over transverse joists (-1.97, -0.99, 0.00, +0.99, +1.97)
    row_joints = [
        (-1.97, 0.99),
        (-0.99, 1.97),
        (-1.97, 0.00),
        (-0.99, 1.97),
        (-1.97, 0.99),
        (-0.99, 1.97),  # row 5 (Y ~ 0.00): intact across doorway axis
        (-1.97, 1.97),  # row 6 (Y ~ +0.34): burn-through slot X = +0.92..+1.52 under fire debris
        (-0.99, 1.97),  # row 7 (Y ~ +0.69): burn-through slot X = +1.10..+1.66 under fire debris
        (-1.97, 0.99),
        (-0.99, 1.97),
        (-1.97, 0.00),
    ]

    for row in range(n_rows):
        y0 = -0.5 * total_y + row * (plank_w + gap)
        yc = y0 + 0.5 * plank_w
        sl, sr = row_joints[row]

        if row == 6:
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, 0.92),
                (1.52, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]
        elif row == 7:
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, 1.10),
                (1.66, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]
        else:
            segments = [
                (-FLOOR_X_HALF, sl - 0.004),
                (sl + 0.004, sr - 0.004),
                (sr + 0.004, FLOOR_X_HALF),
            ]

        for x0, x1 in segments:
            thick = 0.040 + rnd.uniform(-0.002, 0.004)
            zc = PLANK_Z_BOT + 0.5 * thick
            pw = plank_w - rnd.uniform(0.0, 0.002)
            box(bm, (0.5 * (x0 + x1), yc, zc), (x1 - x0, pw, thick), mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_floor", bm, col, [M("plank")])
    add_bevel(obj, width=0.005, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_frame(col):
    """Structural heavy timber barn post-and-beam framing:
    - 4 sturdy primary vertical wall posts (X=-1.50, +1.50, Y=+-1.830, Z=0.335..2.456 m)
      on timber footing pads, with transverse diagonal knee braces to the loft tie-beams.
    - 4 corner wall posts (X=+-2.92, Y=+-1.828, Z=0.335..2.450 m, well clear of +X doorway).
    - 2 continuous longitudinal wall girts (Y=+-1.830, Z=2.215..2.338 m).
    - 5 full-span transverse heavy loft tie-beams at Z=LOFT_FLOOR_Z (~2.42 m), with the
      X=+1.50 tie-beam fire-waisted & blackened directly under the burned roof hole.
    - 2 pairs of broken charred secondary loft joists (X=+0.68, X=+2.25) cantilevered from
      the wall girts into the fire breach."""
    bm = bmesh.new()
    # Materials: 0 = M("timber"), 1 = M("char_wood")

    # 1. 4 sturdy primary interior wall posts (X=-1.50, +1.50, Y=+-1.830) + footing pads + knee braces
    for px in (-1.50, 1.50):
        for sy in (-1.0, 1.0):
            py = sy * POST_Y
            # Footing pad seated into floor planks (distinct Z & wider footprint -> zero coplanar)
            box(bm, (px, py - sy * 0.004, 0.5 * (0.344 + 0.398)), (0.22, 0.156, 0.398 - 0.344), mat_index=0)
            # Vertical timber post (0.148 x 0.136, Z=0.335..2.456; outer face 1.898)
            box(bm, (px, py, 0.5 * (0.335 + 2.456)), (0.148, 0.136, 2.456 - 0.335), mat_index=0)
            # Transverse diagonal knee brace (0.102 x 0.102, narrower than post & tie-beam)
            p_lo = (px, py - sy * 0.015, 1.840)
            p_hi = (px, py - sy * 0.560, 2.385)
            beam(bm, p_lo, p_hi, 0.102, 0.102, side=(1.0, 0.0, 0.0), mat_index=0)

    # 2. 4 corner wall posts at gable corners (X=+-2.92, Y=+-1.825; clear of doorway |Y|<=1.24)
    for px in (-2.92, 2.92):
        for sy in (-1.0, 1.0):
            py = sy * 1.825
            box(bm, (px, py, 0.5 * (0.335 + 2.448)), (0.130, 0.130, 2.448 - 0.335), mat_index=0)

    # 3. 2 longitudinal side-wall girts resting against posts underneath the transverse tie-beams
    for sy in (-1.0, 1.0):
        box(bm, (0.0, sy * POST_Y, 0.5 * (2.215 + 2.338)), (5.948, 0.108, 2.338 - 2.215), mat_index=0)

    # 4. Full-span transverse heavy loft tie-beams (Y=-1.908..+1.908, Z~2.40..2.42)
    tie_zc = 0.5 * (TIE_Z_BOT + TIE_Z_TOP)
    tie_h = TIE_Z_TOP - TIE_Z_BOT
    # Rear gable tie-beam (X=-2.92, intact timber)
    box(bm, (-2.92, 0.0, tie_zc), (0.158, TIE_Y_HALF * 2.0, tie_h), mat_index=0)
    # West primary bay tie-beam (X=-1.50, intact timber)
    box(bm, (-1.50, 0.0, tie_zc), (0.178, TIE_Y_HALF * 2.0, tie_h), mat_index=0)
    # Mid-barn loft-edge tie-beam (X=-0.18, intact timber with scorched loft edge resting on it)
    box(bm, (-0.18, 0.0, tie_zc - 0.002), (0.160, TIE_Y_HALF * 2.0, tie_h - 0.004), mat_index=0)
    # East primary bay tie-beam (X=+1.50, directly beneath roof breach: blackened & fire-waisted!)
    _waisted_tie_beam(bm, 1.50, -TIE_Y_HALF, TIE_Y_HALF, tie_zc, 0.178, tie_h,
                      sag=0.032, waist_y=-0.30, seed=301, mat_index=1)
    # East gable tie-beam (X=+2.92, intact timber, safely above doorway lintel Z=2.26)
    box(bm, (2.92, 0.0, tie_zc - 0.002), (0.156, TIE_Y_HALF * 2.0, tie_h - 0.004), mat_index=0)

    # 5. Fire-snapped charred secondary loft joists cantilevered into the roof-hole breach
    #    Anchored into longitudinal girts (|Y|=1.775..1.885) so solidly grounded & zero coplanar
    # At X=+0.68 (west breach zone): short front stub + longer rear stub
    _charred_beam(bm, (0.68, -1.872, 2.392), (0.68, -0.94, 2.352), 0.132, 0.128,
                  taper0=1.0, taper1=0.68, splinter0=False, splinter1=True, roll=0.05, seed=310, mat_index=1)
    _charred_beam(bm, (0.68, 1.872, 2.394), (0.68, 0.36, 2.342), 0.132, 0.128,
                  taper0=1.0, taper1=0.66, splinter0=False, splinter1=True, roll=-0.06, seed=311, mat_index=1)
    # At X=+2.25 (east breach rim): short front stub + longer rear stub supporting surviving back strip
    _charred_beam(bm, (2.25, -1.872, 2.392), (2.25, -1.06, 2.365), 0.128, 0.124,
                  taper0=1.0, taper1=0.72, splinter0=False, splinter1=True, roll=-0.04, seed=312, mat_index=1)
    _charred_beam(bm, (2.25, 1.872, 2.394), (2.25, 0.42, 2.360), 0.128, 0.124,
                  taper0=1.0, taper1=0.70, splinter0=False, splinter1=True, roll=0.05, seed=313, mat_index=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_frame", bm, col, [M("timber"), M("char_wood")])
    add_bevel(obj, width=0.008, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_loft(col):
    """Partial dark timber hayloft floor (M("plank")) covering the intact -X rear half
    (X=-3.00..-0.10) with a low hayloft edge curb rail (reaching Z=2.540 m), plus ragged
    splintered charred plank edges (M("char_wood")) stepping around the fire-damaged +X
    zone directly beneath the burned roof breach."""
    bm = bmesh.new()
    rnd = random.Random(108)
    # Materials: 0 = M("plank"), 1 = M("char_wood")

    n_rows = 10
    gap = 0.012
    total_y = 3.720             # Y = -1.860 .. +1.860
    plank_w = (total_y - gap * (n_rows - 1)) / n_rows

    # Per-row ragged charred extension X-end past the intact X=-0.18 loft tie-beam:
    # Deeply burned away across the front-center fire hole (rows 1..6), surviving farther
    # along the sheltered back (+Y) eaves (rows 7..9) and narrow front eave edge (row 0).
    char_west_ends = [0.78, 0.24, 0.10, 0.32, 0.16, 0.22, 0.42, 0.72, 1.62, 2.98]
    # Surviving east-rim charred stubs anchored on the X=+2.92 & X=+2.25 beams (right of roof hole)
    char_east_starts = [2.12, 2.38, 2.48, 2.58, 2.52, 2.44, 2.32, 2.08, 1.92, None]

    for row in range(n_rows):
        y0 = -0.5 * total_y + row * (plank_w + gap)
        yc = y0 + 0.5 * plank_w
        thick = 0.036 + rnd.uniform(0.0, 0.005)
        zc = LOFT_Z_BOT + 0.5 * thick
        pw = plank_w - rnd.uniform(0.0, 0.003)

        # 1. Intact rear -X hayloft floorboards (full 2.8 m boards spanning -2.92, -1.50, -0.18 beams)
        x_end_intact = -0.14 if row % 2 == 0 else -0.22
        box(bm, (0.5 * (-3.000 + x_end_intact), yc, zc), (x_end_intact - (-3.000), pw, thick), mat_index=0)

        # 2. Scorched/broken charred plank edge stepping raggedly from the -X intact loft into +X breach
        x_tip = char_west_ends[row]
        if row == 9:
            # Sheltered far-back (+Y) row survives continuously along the back wall to +2.98 (charred over fire)
            _broken_plank(bm, (x_end_intact + 0.006, yc, zc), (2.98, yc, zc - 0.004),
                          pw * 0.96, thick, roll=0.01, taper0=0.98, taper1=0.90,
                          skew0=0.01, skew1=0.04, mat_index=1)
        else:
            # Slight downward/upward fire warp on cantilevered broken tips
            z_tip = zc + (0.012 if row in (3, 7) else -0.018 if row in (1, 5, 8) else -0.006)
            _broken_plank(bm, (x_end_intact + 0.006, yc, zc), (x_tip, yc, z_tip),
                          pw * 0.96, thick, roll=rnd.uniform(-0.04, 0.04),
                          taper0=0.98, taper1=rnd.uniform(0.62, 0.84),
                          skew0=0.01, skew1=rnd.uniform(0.06, 0.13), mat_index=1)

        # 3. Surviving charred east-gable rim boards (east of roof hole, grounded on X=+2.92 & +2.25 beams)
        xs = char_east_starts[row]
        if xs is not None:
            z_e0 = zc - rnd.uniform(0.004, 0.014)
            _broken_plank(bm, (xs, yc, z_e0), (2.99, yc, zc),
                          pw * 0.95, thick, roll=rnd.uniform(-0.03, 0.03),
                          taper0=rnd.uniform(0.64, 0.82), taper1=0.98,
                          skew0=rnd.uniform(0.06, 0.12), skew1=0.01, mat_index=1)

    # 4. Low timber hayloft edge curb rail along the intact -X deck rim (X=-0.28, Z=2.494..2.540)
    #    Keeps stored hay from sliding off the loft edge & sets exact max Z = 2.540 m (size_z = 2.400 m).
    #    Split into two lengths around the fire-damaged center edge (distinct Z bottoms -> zero coplanar).
    box(bm, (-0.28, -1.16, 0.5 * (2.494 + 2.540)), (0.088, 1.36, 2.540 - 2.494), mat_index=0)
    box(bm, (-0.28, 1.12, 0.5 * (2.494 + 2.540)), (0.088, 1.44, 2.540 - 2.494), mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_loft", bm, col, [M("plank"), M("char_wood")])
    add_bevel(obj, width=0.005, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_fallen_beams(col):
    """4 dramatic fallen charred roof rafters, snapped loft joist & broken round purlin log
    grounded solidly on the barn floor directly inside the 55-deg roof-hole sightline
    (X=+0.35..+2.20, Y=-0.45..+1.82), keeping the immediate +X doorway entry clear."""
    bm = bmesh.new()

    # 1. Hero leaning fallen charred roof rafter: floor (+0.58, -0.34, 0.39) leaning diagonally
    #    up-back to seat solidly into the back +Y wall post at (+1.44, +1.82, 1.56)
    _charred_beam(bm, (0.58, -0.34, 0.39), (1.44, 1.82, 1.56), 0.145, 0.135,
                  taper0=0.94, taper1=0.70, splinter0=True, splinter1=True, roll=0.14, seed=401)

    # 2. Snapped charred loft beam / rafter lying diagonally across the central burn-through zone
    _charred_beam(bm, (1.92, -0.38, 0.40), (0.46, 1.16, 0.43), 0.135, 0.125,
                  taper0=0.90, taper1=0.72, splinter0=True, splinter1=True, roll=-0.10, seed=402)

    # 3. Fallen charred round roof purlin log (слега) lying across beam #2 & floor debris
    _charred_log(bm, (0.36, 0.48, 0.44), (2.18, 0.90, 0.43), 0.084, 0.068, segments=8, rings_n=3, seed=403)

    # 4. Secondary leaning charred rafter on east side of breach at lower contrasting pitch:
    #    floor (+1.82, +0.24, 0.39) leaning back-east to rest squarely against inner +Y log wall (+2.44, +1.852, 0.98)
    _charred_beam(bm, (1.82, 0.24, 0.39), (2.44, 1.852, 0.98), 0.125, 0.120,
                  taper0=0.92, taper1=0.68, splinter0=True, splinter1=True, roll=-0.16, seed=404)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_beams", bm, col, [M("char_wood")])
    add_bevel(obj, width=0.007, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def _build_debris_boards(col):
    """Layered scatter of 12 broken, splintered charred roof boards grounded solidly on the
    barn floor and propped against the fallen beams beneath the burned roof hole."""
    bm = bmesh.new()

    planks = [
        # Layer 1: floor-hugging broken charred roof planks (seated solidly into floor top Z=0.360)
        ((0.38, -0.18, 0.374), (1.36, -0.52, 0.380), 0.22, 0.040, 0.04, 0.90, 0.66, 0.06, 0.12),
        ((0.44, 0.14, 0.374), (1.42, 0.72, 0.382), 0.21, 0.038, -0.05, 0.86, 0.70, 0.05, 0.11),
        ((0.78, -0.46, 0.374), (1.84, 0.06, 0.382), 0.22, 0.040, 0.05, 0.88, 0.68, 0.07, 0.10),
        ((0.86, 1.24, 0.374), (1.96, 0.84, 0.380), 0.20, 0.038, -0.04, 0.80, 0.92, 0.08, 0.06),
        ((1.16, 0.18, 0.374), (2.16, 0.56, 0.378), 0.21, 0.040, 0.03, 0.92, 0.64, 0.05, 0.12),
        ((0.56, 0.82, 0.374), (1.48, 1.46, 0.380), 0.19, 0.038, -0.05, 0.82, 0.74, 0.07, 0.09),

        # Layer 2: mid-pile slanted planks propped from floor onto purlin & fallen beams (Z ~ 0.38..0.64)
        ((0.52, 0.98, 0.378), (1.32, 0.38, 0.580), 0.20, 0.038, 0.15, 0.90, 0.66, 0.05, 0.11),
        ((1.58, 1.18, 0.378), (0.94, 0.42, 0.610), 0.21, 0.040, -0.17, 0.88, 0.68, 0.06, 0.10),
        ((0.68, -0.22, 0.378), (1.42, 0.48, 0.620), 0.21, 0.040, 0.13, 0.86, 0.64, 0.06, 0.12),
        ((1.98, -0.12, 0.378), (1.18, 0.54, 0.560), 0.20, 0.038, -0.14, 0.90, 0.70, 0.06, 0.10),

        # Layer 3: upper tumbled charred boards crossed over the purlin & leaning rafter (Z ~ 0.46..0.78)
        ((0.76, 0.20, 0.460), (1.46, 0.96, 0.760), 0.18, 0.038, 0.22, 0.84, 0.60, 0.07, 0.12),
        ((1.54, 0.14, 0.480), (0.88, 0.84, 0.720), 0.18, 0.038, -0.24, 0.86, 0.62, 0.06, 0.11),
    ]

    for p0, p1, w, th, roll, t0, t1, sk0, sk1 in planks:
        _broken_plank(bm, p0, p1, w, th, roll=roll, taper0=t0, taper1=t1,
                      skew0=sk0, skew1=sk1, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BN_interior_debris", bm, col, [M("char_wood")])
    add_bevel(obj, width=0.005, segments=1, limit='ANGLE', angle_deg=30)
    finish_shading(obj)
    return obj


def build(sc, col):
    _build_subfloor(col)
    _build_joists(col)
    _build_floor(col)
    _build_frame(col)
    _build_loft(col)
    _build_fallen_beams(col)
    _build_debris_boards(col)
