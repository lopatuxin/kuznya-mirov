# Byliny oak supply barrel (Byliny_Barrel): 18 curved beveled staves, recessed 5-plank
# top and bottom heads with circular backer discs, chamfered wooden bung plug, 4 forged
# iron hoops with dome rivets. Shared dimensions and materials M("plank"), M("iron") come
# from dims.py.

import math
import random
import bmesh
from mathutils import Vector

# Measured non-hoop stave envelope from ref/front.png (RMSE 1.0 mm), anchored to dims.py
R_STAVE_END = R_END - 0.0085       # 0.2935 m outer stave radius at Z=0 / TOTAL_H
R_STAVE_BELLY = R_BELLY - 0.0028   # 0.3522 m outer stave belly radius at Z=TOTAL_H/2
PROFILE_EXP = 1.72                 # smooth coopered stave curvature

# Chime chamfer & stave seam geometry
CHIME_BEVEL_Z = 0.008              # vertical height of outer/inner chime lip bevel
CHIME_BEVEL_R = 0.0045             # radial inset at very top/bottom stave edge
SEAM_BEVEL_W = 0.0030              # 3 mm chamfer width on each side of stave vertical seam
SEAM_BEVEL_D = 0.0032              # 3.2 mm depth of vertical V-seam groove
SEAM_ROOT_GAP = 0.0002             # 0.2 mm half-gap at seam root (tightly coopered, crisp V-groove)
STAVE_JITTER_R = 0.0014            # +-1.4 mm natural radial variation stave-to-stave
# 10 Z-rings (9 segments): gentle broad belly curve without mid-height polygonal kink
STAVE_Z_T = (0.000, 0.009, 0.110, 0.250, 0.420, 0.580, 0.750, 0.890, 0.991, 1.000)

# Recessed 5-plank barrel heads (top and bottom) + solid recessed backer discs
HEAD_PLANKS = 5
HEAD_THICK = 0.024                 # 24 mm thick oak head planks
HEAD_EMBED = 0.011                 # 11 mm radial embed inside stave inner wall (r_disc ~ 0.2835 m)
HEAD_SEAM_BEVEL = 0.0018           # 1.8 mm bevel per plank edge (~3.6 mm total V-seam)
HEAD_SEAM_GAP = 0.0004             # 0.4 mm micro-gap between planks
HEAD_JITTER_Z = 0.0007             # subtle hand-fitted plank height offset
HEAD_CRESCENT_SEGS = 6             # curved perimeter segments on outer crescent planks
BACKER_THICK = 0.004               # 4 mm solid circular seal disc behind plank seams
BACKER_OFFSET = 0.004              # 4 mm behind outer head surface (~2.2 mm behind seam bevel root)
BACKER_SEGS = 18

# Top-head wooden bung plug (matching ref/hero_3q.png, centered cleanly on plank #1)
BUNG_XY = (0.142, -0.112)          # front-right quadrant, safely clear of seams & chime wall
BUNG_R_BOT = 0.040                 # slightly tapered cooper's bung (~8.4 cm top diam)
BUNG_R_TOP = 0.043
BUNG_EMBED = 0.012                 # seated 12 mm into head (4 mm clear of backer & plank bottoms)
BUNG_PROUD = 0.032                 # 32 mm proud of head (10 mm below top chime rim)
BUNG_CHAMFER = 0.0045              # 4.5 mm top edge chamfer
BUNG_SEGS = 20                     # round up close

# 4 forged iron hoops at HOOP_Z_FRACS from dims.py with reference-measured band widths
HOOP_WIDTHS = (0.064, 0.060, 0.056, 0.054)  # bottom, lower-mid, upper-mid, top (m)
HOOP_PROUD = 0.0068                # 6.8 mm radial protrusion proud of nominal stave surface
HOOP_EMBED = 0.0030                # 3 mm embed inside staves so hoops grip tightly everywhere
HOOP_CHAMFER_Z = 0.0038            # forged beveled top/bottom hoop edges
HOOP_SEGS = 32

# Forged dome rivets: front lap-joint pair (ref/front.png) + balanced 45-deg spacing around hoop
RIVET_LAP_X = 0.035                # +-35 mm front lap-joint pair around -Y (-90 deg)
RIVET_OTHER_DEG = (-45.0, 0.0, 45.0, 90.0, 135.0, 180.0, -135.0)
RIVET_RADIUS = 0.0102              # 20.4 mm head diameter (matching front.png & hero_3q.png)
RIVET_PROUD = 0.0055               # 5.5 mm dome protrusion proud of hoop outer face
RIVET_EMBED = 0.0035               # 3.5 mm seated deeply into iron hoop (zero shadow gap)
RIVET_SEGS = 6


def _r_stave(z):
    """Nominal outer stave radius at height z (0..TOTAL_H)."""
    t = max(0.0, min(1.0, z / TOTAL_H))
    return R_STAVE_END + (R_STAVE_BELLY - R_STAVE_END) * (1.0 - abs(2.0 * t - 1.0) ** PROFILE_EXP)


def _stave_ring_radii(t, dr):
    """(r_outer, r_inner) for a stave at normalized height t, including end-chime chamfers."""
    z = t * TOTAL_H
    ro = _r_stave(z) + dr
    ri = ro - STAVE_THICK
    if t <= 1e-6 or t >= 1.0 - 1e-6:
        ro -= CHIME_BEVEL_R
        ri += CHIME_BEVEL_R * 0.7
    return ro, ri


def _build_staves(col):
    """18 individual curved, chamfered oak staves with crisp vertical seams and natural jitter."""
    bm = bmesh.new()
    rnd = random.Random(42)
    dtheta = 2.0 * math.pi / STAVE_COUNT
    half_a = 0.5 * dtheta

    # Deterministic radial jitter; keep side-silhouette staves (k=4,5,13,14) very close to nominal
    jitters = []
    for k in range(STAVE_COUNT):
        j = rnd.uniform(-STAVE_JITTER_R, STAVE_JITTER_R)
        if k in (4, 5, 13, 14):
            j *= 0.45
        jitters.append(j)

    for k in range(STAVE_COUNT):
        # k=0 centered at -Y (-pi/2) to match ref/front.png (1 full stave dead-center, 9 visible)
        tc = -0.5 * math.pi + k * dtheta
        dr = jitters[k]
        rings = []
        for t in STAVE_Z_T:
            z = t * TOTAL_H
            ro, ri = _stave_ring_radii(t, dr)
            da_root = SEAM_ROOT_GAP / ro
            da_sh = (SEAM_ROOT_GAP + SEAM_BEVEL_W) / ro
            da_in = 0.00005 / ri

            # 7-vertex coopered cross-section (CCW around stave when viewed from +Z):
            # 0: outer-left seam root, 1: outer-left chamfer shoulder, 2: outer crown,
            # 3: outer-right chamfer shoulder, 4: outer-right seam root,
            # 5: inner-right corner, 6: inner-left corner
            pts = (
                (tc - half_a + da_root, ro - SEAM_BEVEL_D),
                (tc - half_a + da_sh, ro),
                (tc, ro),
                (tc + half_a - da_sh, ro),
                (tc + half_a - da_root, ro - SEAM_BEVEL_D),
                (tc + half_a - da_in, ri),
                (tc - half_a + da_in, ri),
            )
            rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for a, r in pts])

        n_sec = 7
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(n_sec):
                j = (i + 1) % n_sec
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

        # Closed quad+tri end caps (0 ngons): 7-gon split into 2 quads + 1 tri
        b = rings[0]
        bm.faces.new((b[6], b[5], b[4], b[0]))
        bm.faces.new((b[0], b[4], b[3], b[1]))
        bm.faces.new((b[1], b[3], b[2]))

        u = rings[-1]
        bm.faces.new((u[0], u[4], u[5], u[6]))
        bm.faces.new((u[1], u[3], u[4], u[0]))
        bm.faces.new((u[2], u[3], u[1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BO_staves", bm, col, [M("plank")])
    finish_shading(obj, angle_deg=26)
    return obj


def _add_crescent_plank(bm, y_chord, sign, r_disc, z_lo, z_hi, outer_up, n_arc=6):
    """Outer crescent oak plank whose outer perimeter follows the true circle r_disc (0 ngons)."""
    # sign = -1 for -Y crescent (outer arc y < y_chord); sign = +1 for +Y crescent (y > y_chord)
    alpha = math.asin(min(0.95, abs(y_chord) / r_disc))
    margin = 0.025  # keep tips embedded ~7.5 mm inside stave wall with non-degenerate bevels
    if sign < 0:
        a0 = -math.pi + alpha + margin
        a1 = -alpha - margin
    else:
        a0 = math.pi - alpha - margin
        a1 = alpha + margin

    y_bev = y_chord + sign * HEAD_SEAM_BEVEL
    slices = []
    for i in range(n_arc + 1):
        a = a0 + (a1 - a0) * (i / n_arc)
        x = r_disc * math.cos(a)
        y_arc = r_disc * math.sin(a)
        if outer_up:
            z_bev = z_hi - HEAD_SEAM_BEVEL
            pts = (
                (x, y_arc, z_lo),
                (x, y_arc, z_hi),
                (x, y_bev, z_hi),
                (x, y_chord, z_bev),
                (x, y_chord, z_lo),
            )
        else:
            z_bev = z_lo + HEAD_SEAM_BEVEL
            pts = (
                (x, y_arc, z_lo),
                (x, y_arc, z_hi),
                (x, y_chord, z_hi),
                (x, y_chord, z_bev),
                (x, y_bev, z_lo),
            )
        slices.append([bm.verts.new(p) for p in pts])

    for s0, s1 in zip(slices, slices[1:]):
        for i in range(5):
            j = (i + 1) % 5
            bm.faces.new((s0[i], s0[j], s1[j], s1[i]))

    # Strictly convex pentagon end caps split into 1 quad + 1 tri (0 ngons)
    for sl, flip in ((slices[0], False), (slices[-1], True)):
        if outer_up:
            f1, f2 = (sl[0], sl[1], sl[2], sl[4]), (sl[2], sl[3], sl[4])
        else:
            f1, f2 = (sl[0], sl[1], sl[2], sl[3]), (sl[0], sl[3], sl[4])
        if flip:
            f1, f2 = tuple(reversed(f1)), tuple(reversed(f2))
        bm.faces.new(f1)
        bm.faces.new(f2)


def _add_inner_plank(bm, y0, y1, r_disc, z_lo, z_hi, outer_up):
    """Interior oak head plank with circularly curved ends at r_disc and beveled seams (0 ngons)."""
    y_min = y0 + HEAD_SEAM_GAP
    y_max = y1 - HEAD_SEAM_GAP
    y_b0 = y_min + HEAD_SEAM_BEVEL
    y_b1 = y_max - HEAD_SEAM_BEVEL
    y_mid = 0.5 * (y_min + y_max)

    def xmax(y):
        return math.sqrt(max(1e-6, r_disc * r_disc - y * y))

    if outer_up:
        z_bev = z_hi - HEAD_SEAM_BEVEL
        sec_yz = (
            (y_min, z_lo),
            (y_min, z_bev),
            (y_b0, z_hi),
            (y_mid, z_hi),
            (y_b1, z_hi),
            (y_max, z_bev),
            (y_max, z_lo),
            (y_mid, z_lo),
        )
    else:
        z_bev = z_lo + HEAD_SEAM_BEVEL
        sec_yz = (
            (y_min, z_bev),
            (y_min, z_hi),
            (y_mid, z_hi),
            (y_max, z_hi),
            (y_max, z_bev),
            (y_b1, z_lo),
            (y_mid, z_lo),
            (y_b0, z_lo),
        )

    xs = [xmax(y) for y, _ in sec_yz]
    s0 = [bm.verts.new((-xs[j], sec_yz[j][0], sec_yz[j][1])) for j in range(8)]
    s1 = [bm.verts.new((+xs[j], sec_yz[j][0], sec_yz[j][1])) for j in range(8)]

    for i in range(8):
        j = (i + 1) % 8
        bm.faces.new((s0[i], s0[j], s1[j], s1[i]))

    # Strictly convex octagon end caps split cleanly across y_mid (2 quads + 2 tris, 0 ngons)
    for sl, flip in ((s0, False), (s1, True)):
        if outer_up:
            fs = (
                (sl[7], sl[0], sl[1], sl[2]),
                (sl[7], sl[2], sl[3]),
                (sl[7], sl[3], sl[4]),
                (sl[7], sl[4], sl[5], sl[6]),
            )
        else:
            fs = (
                (sl[6], sl[7], sl[0], sl[1]),
                (sl[6], sl[1], sl[2]),
                (sl[6], sl[2], sl[3]),
                (sl[6], sl[3], sl[4], sl[5]),
            )
        for f in fs:
            bm.faces.new(tuple(reversed(f)) if flip else f)


def _add_backer_disc(bm, r_disc, z_lo, z_hi, segs=18):
    """Thin solid circular seal disc behind recessed head seams so zero light/holes pass through."""
    bot = [
        bm.verts.new((r_disc * math.cos(2.0 * math.pi * i / segs), r_disc * math.sin(2.0 * math.pi * i / segs), z_lo))
        for i in range(segs)
    ]
    top = [
        bm.verts.new((r_disc * math.cos(2.0 * math.pi * i / segs), r_disc * math.sin(2.0 * math.pi * i / segs), z_hi))
        for i in range(segs)
    ]
    c_bot = bm.verts.new((0.0, 0.0, z_lo))
    c_top = bm.verts.new((0.0, 0.0, z_hi))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
        bm.faces.new((bot[j], bot[i], c_bot))
        bm.faces.new((top[i], top[j], c_top))


def _build_heads(col):
    """Recessed circular 5-plank oak top and bottom heads + solid backer seal discs."""
    bm = bmesh.new()
    rnd = random.Random(108)

    r_inner_head = _r_stave(HEAD_RECESS) - STAVE_THICK
    r_disc = r_inner_head + HEAD_EMBED  # ~0.2835 m: deeply embedded in 30 mm stave wall everywhere
    strip_w = 2.0 * r_disc / HEAD_PLANKS

    heads_cfg = (
        (TOTAL_H - HEAD_RECESS - HEAD_THICK, TOTAL_H - HEAD_RECESS, True),
        (HEAD_RECESS, HEAD_RECESS + HEAD_THICK, False),
    )
    for z_lo_base, z_hi_base, outer_up in heads_cfg:
        for idx in range(HEAD_PLANKS):
            y0 = -r_disc + idx * strip_w
            y1 = y0 + strip_w
            dz = rnd.uniform(-HEAD_JITTER_Z, HEAD_JITTER_Z)
            zl, zh = z_lo_base + dz, z_hi_base + dz
            if idx == 0:
                _add_crescent_plank(bm, y1 - HEAD_SEAM_GAP, -1, r_disc, zl, zh, outer_up, n_arc=HEAD_CRESCENT_SEGS)
            elif idx == HEAD_PLANKS - 1:
                _add_crescent_plank(bm, y0 + HEAD_SEAM_GAP, +1, r_disc, zl, zh, outer_up, n_arc=HEAD_CRESCENT_SEGS)
            else:
                _add_inner_plank(bm, y0, y1, r_disc, zl, zh, outer_up)

        # Solid recessed circular backer disc ~2.2 mm behind plank seam bevel roots (0 coplanar)
        if outer_up:
            bz_hi = z_hi_base - BACKER_OFFSET
            bz_lo = bz_hi - BACKER_THICK
        else:
            bz_lo = z_lo_base + BACKER_OFFSET
            bz_hi = bz_lo + BACKER_THICK
        _add_backer_disc(bm, r_disc - 0.001, bz_lo, bz_hi, segs=BACKER_SEGS)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BO_heads", bm, col, [M("plank")])
    finish_shading(obj, angle_deg=30)
    return obj


def _build_bung(col):
    """Protruding chamfered cylindrical wooden bung plug seated in top head plank."""
    bm = bmesh.new()
    bx, by = BUNG_XY
    z_head = TOTAL_H - HEAD_RECESS
    z0 = z_head - BUNG_EMBED
    z1 = z_head + BUNG_PROUD - BUNG_CHAMFER
    z2 = z_head + BUNG_PROUD

    prof = (
        (BUNG_R_BOT, z0),
        (BUNG_R_TOP, z1),
        (BUNG_R_TOP - BUNG_CHAMFER, z2),
    )
    loops = []
    for r, z in prof:
        loops.append([
            bm.verts.new((
                bx + r * math.cos(2.0 * math.pi * i / BUNG_SEGS),
                by + r * math.sin(2.0 * math.pi * i / BUNG_SEGS),
                z,
            ))
            for i in range(BUNG_SEGS)
        ])

    for a, b in zip(loops, loops[1:]):
        for i in range(BUNG_SEGS):
            j = (i + 1) % BUNG_SEGS
            bm.faces.new((a[i], a[j], b[j], b[i]))

    v_bot = bm.verts.new((bx, by, z0))
    v_top = bm.verts.new((bx, by, z2))
    for i in range(BUNG_SEGS):
        j = (i + 1) % BUNG_SEGS
        bm.faces.new((loops[0][j], loops[0][i], v_bot))
        bm.faces.new((loops[-1][i], loops[-1][j], v_top))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BO_bung", bm, col, [M("plank")])
    finish_shading(obj, angle_deg=35)
    return obj


def _build_hoops(col):
    """4 conical hand-forged iron barrel hoops wrapping snugly at HOOP_Z_FRACS with chamfered edges."""
    bm = bmesh.new()

    for frac, width in zip(HOOP_Z_FRACS, HOOP_WIDTHS):
        zc = frac * TOTAL_H
        half_w = 0.5 * width
        z_lo = zc - half_w
        z_hi = zc + half_w

        r_stave_lo = _r_stave(z_lo)
        r_stave_hi = _r_stave(z_hi)

        # 4-vertex forged-bevel cross-section: snug inner edge buried 3 mm inside staves,
        # chamfered top/bottom edges tapering cleanly to the proud outer iron band
        sec_rz = (
            (r_stave_lo - HOOP_EMBED, z_lo),
            (r_stave_lo + HOOP_PROUD, z_lo + HOOP_CHAMFER_Z),
            (r_stave_hi + HOOP_PROUD, z_hi - HOOP_CHAMFER_Z),
            (r_stave_hi - HOOP_EMBED, z_hi),
        )

        rings = []
        for r, z in sec_rz:
            rings.append([
                bm.verts.new((
                    r * math.cos(2.0 * math.pi * i / HOOP_SEGS),
                    r * math.sin(2.0 * math.pi * i / HOOP_SEGS),
                    z,
                ))
                for i in range(HOOP_SEGS)
            ])

        n_s = len(sec_rz)
        for s in range(n_s):
            sn = (s + 1) % n_s
            a, b = rings[s], rings[sn]
            for i in range(HOOP_SEGS):
                j = (i + 1) % HOOP_SEGS
                bm.faces.new((a[i], a[j], b[j], b[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BO_hoops", bm, col, [M("iron")])
    finish_shading(obj, angle_deg=25)
    return obj


def _add_dome_rivet(bm, center, normal, radius, height, embed, segs=6):
    """One closed forged dome rivet aligned to local hoop surface normal (0 ngons)."""
    n = Vector(normal).normalized()
    ref = Vector((0.0, 0.0, 1.0))
    u = ref.cross(n)
    if u.length < 1e-6:
        u = Vector((1.0, 0.0, 0.0))
    u.normalize()
    v = n.cross(u).normalized()

    c = Vector(center)
    r_mid = radius * 0.72
    h_mid = height * 0.62

    base = [
        bm.verts.new(c - n * embed + (u * math.cos(2.0 * math.pi * i / segs) + v * math.sin(2.0 * math.pi * i / segs)) * radius)
        for i in range(segs)
    ]
    mid = [
        bm.verts.new(c + n * h_mid + (u * math.cos(2.0 * math.pi * i / segs) + v * math.sin(2.0 * math.pi * i / segs)) * r_mid)
        for i in range(segs)
    ]
    apex = bm.verts.new(c + n * height)

    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((base[i], base[j], mid[j], mid[i]))
        bm.faces.new((mid[i], mid[j], apex))

    if segs == 6:
        bm.faces.new((base[0], base[5], base[4], base[1]))
        bm.faces.new((base[1], base[4], base[3], base[2]))
    else:
        b_cen = bm.verts.new(c - n * embed)
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((base[j], base[i], b_cen))


def _build_rivets(col):
    """Forged dome rivet heads evenly spaced every 45 deg around all 4 hoops plus front lap pair."""
    bm = bmesh.new()
    eps_z = 0.005

    for frac in HOOP_Z_FRACS:
        zc = frac * TOTAL_H
        r_surf = _r_stave(zc) + HOOP_PROUD
        dr_dz = (_r_stave(zc + eps_z) - _r_stave(zc - eps_z)) / (2.0 * eps_z)

        # Front lap-joint pair at x = +-RIVET_LAP_X around -Y (-90 deg) + 7 rivets every 45 deg
        da_lap = math.asin(min(0.9, RIVET_LAP_X / r_surf))
        angles = [-0.5 * math.pi - da_lap, -0.5 * math.pi + da_lap]
        angles += [math.radians(d) for d in RIVET_OTHER_DEG]

        for a in angles:
            ca, sa = math.cos(a), math.sin(a)
            pos = (r_surf * ca, r_surf * sa, zc)
            nrm = (ca, sa, -dr_dz)
            _add_dome_rivet(bm, pos, nrm, RIVET_RADIUS, RIVET_PROUD, RIVET_EMBED, segs=RIVET_SEGS)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BO_rivets", bm, col, [M("iron")])
    finish_shading(obj, angle_deg=75)
    return obj


def build(sc, col=None):
    """Build all oak barrel meshes (BO_*) into the barrel part collection."""
    if col is None:
        col = part_coll(sc, "barrel")
    _build_staves(col)
    _build_heads(col)
    _build_bung(col)
    _build_hoops(col)
    _build_rivets(col)
