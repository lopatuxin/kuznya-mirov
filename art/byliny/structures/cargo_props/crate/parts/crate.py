# Wooden supply crate (Byliny_Crate): recessed horizontal oak wall planks, recessed 5-board
# top lid and bottom deck, chamfered perimeter timber frame with corner posts and lid rim,
# single diagonal braces on long +/-Y faces, split X-braces on short +/-X faces, 8 forged iron
# corner L-brackets, 4 slim top-lid iron corner clasps, 40 forged dome rivets, and 8 top-lid rail nails.
# Built by blender-part-builder; shared dimensions come from dims.py.

import bmesh
import bpy
import math
from mathutils import Vector, Matrix

# Derived dimensions anchored to dims.py (CRATE_W=0.955, CRATE_D=0.680, TOTAL_H=0.680,
# FRAME_T=0.070, PLANK_INSET=0.024) so the outer hardware envelope hits SIZE cleanly.
RIVET_R = 0.0075
RIVET_H = 0.0035
IRON_T = 0.0060
CLASP_T = 0.0032
CLASP_RIVET_H = 0.0022
NAIL_R = 0.0036                                    # ~7.2 mm diam forged lid rail nail heads
NAIL_H = 0.0020                                    # 2.0 mm proud on top-lid rails

HX_RAIL = 0.5 * CRATE_W - (IRON_T + RIVET_H)      # 0.4680 m -> rail width 0.936 m
HY_RAIL = 0.5 * CRATE_D - (IRON_T + RIVET_H)      # 0.3305 m -> rail depth 0.661 m
RAIL_D = FRAME_T                                   # 0.0700 m inward thickness

Z_BOT_0 = 0.0000
Z_BOT_1 = 0.0880                                   # bottom perimeter rail height (matches front.png)
Z_LID_TOP = TOTAL_H - (CLASP_T + CLASP_RIVET_H)    # 0.6746 m (slim 3.2 mm clasps + 2.2 mm rivets = 0.680 m)
Z_LID_BOT = 0.6380                                 # lid seam fixed to front.png
LID_H = Z_LID_TOP - Z_LID_BOT                      # 0.0366 m
Z_TOP_0 = Z_LID_BOT - 0.0820                       # 0.5560 m -> top perimeter rail height 0.082 m

POST_STEP = 0.0030                                 # 3 mm step-in matching front.png & avoiding coplanar
HX_POST = HX_RAIL - POST_STEP                      # 0.4650 m
HY_POST = HY_RAIL - POST_STEP                      # 0.3275 m
POST_W = 0.0760                                    # sturdy corner post matching front.png inner edge
X_OPEN = HX_POST - POST_W                          # 0.3890 m (long wall inner opening half-width)
Y_OPEN = HY_POST - POST_W                          # 0.2515 m (short wall inner opening half-width)

LID_STEP = 0.0050                                  # 5 mm lid step-in matching front.png
HX_LID = HX_RAIL - LID_STEP                        # 0.4630 m
HY_LID = HY_RAIL - LID_STEP                        # 0.3255 m
LID_END_W = 0.0900                                 # short-end lid rail width (4 mm margin inside clasps)
LID_SIDE_W = FRAME_T                               # 0.0700 m long-side lid rail width
X_LID_OPEN = HX_LID - LID_END_W                    # 0.3730 m
Y_LID_OPEN = HY_LID - LID_SIDE_W                   # 0.2555 m

PLANK_T = 0.0220                                   # oak plank thickness
PLANK_SEAM_GAP = 0.0006                            # back-face separation (watertight)
PLANK_CHAMFER = 0.0032                             # ~6.4 mm wide beveled front V-groove
PLANK_SUBDIV = 4                                   # 4 lengthwise subdivisions for AO & relief

BRACE_W_LONG = 0.0740                              # long-face single diagonal brace width
BRACE_W_SHORT = 0.0640                             # short-face X-brace width
BRACE_CHAMFER = 0.0030

BRACKET_H = 0.0440
BRACKET_Z_BOT = 0.0505                             # center Z of bottom L-brackets (matches front.png)
BRACKET_Z_TOP = 0.5970                             # center Z of top L-brackets (matches front.png)
BRACKET_ARM_X = 0.1660                             # along long +/-Y face (matches front.png)
BRACKET_ARM_Y = 0.1300                             # along short +/-X face (matches hero_3q.png)

CLASP_CX = 0.4050                                  # center X of top lid iron clasps (matches front.png)
CLASP_W = 0.0560
CLASP_TOP_LEN = 0.1220


def _chamfered_box(bm, x0, x1, y0, y1, z0, z1, ch=0.004, mat_index=0):
    """Axis-aligned solid box with 1-segment 45-degree chamfer on all 12 edges (all quads/tris, 0 ngons)."""
    vs = [
        bm.verts.new((x, y, z))
        for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)
    ]
    # 6 faces with outward CCW normals
    fdefs = [
        (0, 2, 3, 1),  # -X
        (4, 5, 7, 6),  # +X
        (0, 1, 5, 4),  # -Y
        (2, 6, 7, 3),  # +Y
        (0, 4, 6, 2),  # -Z
        (1, 3, 7, 5),  # +Z
    ]
    faces = []
    for fd in fdefs:
        f = bm.faces.new([vs[i] for i in fd])
        f.material_index = mat_index
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if ch > 0.0:
        edges = list({e for f in faces for e in f.edges})
        res = bmesh.ops.bevel(
            bm, geom=edges, offset=ch, offset_type='OFFSET',
            segments=1, profile=0.5, affect='EDGES', clamp_overlap=True,
        )
        new_fs = [f for f in res.get("faces", ()) if f.is_valid]
        for f in new_fs:
            f.material_index = mat_index
        valid_fs = [f for f in faces if f.is_valid] + new_fs
        bmesh.ops.recalc_face_normals(bm, faces=valid_fs)


def _add_beveled_plank(bm, p_origin, u_dir, v_dir, n_dir, length, width, thickness,
                       subdiv=4, chamfer=0.0032, relief_fn=None, mat_index=0):
    """Closed manifold plank along u_dir (length), across v_dir (width), proud along n_dir (thickness).
    Back face sits at n=0, front face at n=thickness with 45-degree beveled front long edges
    for crisp 5-6 mm seam grooves. End caps are split cleanly into 2 quads (0 ngons)."""
    p0 = Vector(p_origin)
    u = Vector(u_dir).normalized()
    v = Vector(v_dir).normalized()
    n = Vector(n_dir).normalized()
    c = min(chamfer, width * 0.25, thickness * 0.4)

    # 6-point cross-section in (v, n) coordinates: CCW when viewed from +u
    # 0: back-low, 1: back-high, 2: front-shoulder-high, 3: front-high, 4: front-low, 5: front-shoulder-low
    profile_vn = [
        (-0.5 * width, 0.0),
        (0.5 * width, 0.0),
        (0.5 * width, thickness - c),
        (0.5 * width - c, thickness),
        (-0.5 * width + c, thickness),
        (-0.5 * width, thickness - c),
    ]

    rings = []
    for s in range(subdiv + 1):
        frac = s / subdiv
        u_pos = frac * length
        # Keep the two end sections straight so they tuck cleanly into the frame
        dn = relief_fn(frac) if (relief_fn and 0 < s < subdiv) else 0.0
        ring_vs = []
        for pv, pn in profile_vn:
            # Apply subtle rough-hewn relief only to the front face & chamfer shoulders
            extra = dn if pn > 1e-6 else 0.0
            pt = p0 + u * u_pos + v * pv + n * (pn + extra)
            ring_vs.append(bm.verts.new(pt))
        rings.append(ring_vs)

    faces = []
    nv = len(profile_vn)
    for a, b in zip(rings, rings[1:]):
        for i in range(nv):
            j = (i + 1) % nv
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)

    # Split 6-vertex end caps into 2 clean quads each: (0,1,2,5) and (5,2,3,4)
    r0 = rings[0]
    for q in ((r0[0], r0[5], r0[2], r0[1]), (r0[5], r0[4], r0[3], r0[2])):
        f = bm.faces.new(q)
        f.material_index = mat_index
        faces.append(f)
    r1 = rings[-1]
    for q in ((r1[0], r1[1], r1[2], r1[5]), (r1[5], r1[2], r1[3], r1[4])):
        f = bm.faces.new(q)
        f.material_index = mat_index
        faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _clip_poly_halfplane(poly, a, b, c):
    """Clip 2D CCW polygon to half-plane a*x + b*y <= c (Sutherland-Hodgman)."""
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        d1 = a * p1[0] + b * p1[1] - c
        d2 = a * p2[0] + b * p2[1] - c
        in1 = d1 <= 1e-9
        in2 = d2 <= 1e-9
        if in1:
            out.append(p1)
        if in1 != in2:
            t = d1 / (d1 - d2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
    # Deduplicate near-coincident consecutive vertices
    clean = []
    for p in out:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-6:
        clean.pop()
    return clean


def _inset_convex_poly(poly, dist):
    """Inset a 2D CCW convex polygon inward by `dist` along each edge normal."""
    n = len(poly)
    lines = []
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        # Inward normal for CCW polygon is (-dy/ln, dx/ln)
        nx, ny = -dy / ln, dx / ln
        # Line equation: nx*x + ny*y = nx*x0 + ny*y0 + dist
        lines.append((nx, ny, nx * x0 + ny * y0 + dist))
    res = []
    for i in range(n):
        a1, b1, c1 = lines[(i - 1) % n]
        a2, b2, c2 = lines[i]
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-9:
            res.append(poly[i])
        else:
            res.append(((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det))
    return res


def _fill_convex_quads_tris(bm, verts, flip=False, mat_index=0):
    """Fill a convex polygon loop (n >= 3) using ONLY quads and at most 1 triangle (0 ngons)."""
    vs = list(reversed(verts)) if flip else list(verts)
    n = len(vs)
    faces = []
    if n == 3:
        faces.append(bm.faces.new(vs))
    elif n == 4:
        faces.append(bm.faces.new(vs))
    elif n == 5:
        faces.append(bm.faces.new((vs[0], vs[1], vs[2], vs[3])))
        faces.append(bm.faces.new((vs[0], vs[3], vs[4])))
    elif n == 6:
        faces.append(bm.faces.new((vs[0], vs[1], vs[2], vs[3])))
        faces.append(bm.faces.new((vs[0], vs[3], vs[4], vs[5])))
    else:
        for i in range(1, n - 1):
            faces.append(bm.faces.new((vs[0], vs[i], vs[i + 1])))
    for f in faces:
        f.material_index = mat_index
    return faces


def _extrude_chamfered_poly(bm, poly_2d, to_world_fn, n_back, n_front, chamfer=0.003, mat_index=0):
    """Extrude a 2D CCW convex polygon from `n_back` to `n_front` with a crisp front chamfer,
    generating ONLY quads and triangles (0 ngons)."""
    # Ensure CCW winding in 2D
    area2 = sum(
        poly_2d[i][0] * poly_2d[(i + 1) % len(poly_2d)][1]
        - poly_2d[(i + 1) % len(poly_2d)][0] * poly_2d[i][1]
        for i in range(len(poly_2d))
    )
    if area2 < 0:
        poly_2d = list(reversed(poly_2d))

    thick = abs(n_front - n_back)
    ch = min(chamfer, thick * 0.4)
    sgn = 1.0 if n_front >= n_back else -1.0
    n_sh = n_front - sgn * ch
    inner_2d = _inset_convex_poly(poly_2d, ch)

    v_back = [bm.verts.new(to_world_fn(u, v, n_back)) for u, v in poly_2d]
    v_sh = [bm.verts.new(to_world_fn(u, v, n_sh)) for u, v in poly_2d]
    v_front = [bm.verts.new(to_world_fn(u, v, n_front)) for u, v in inner_2d]

    faces = []
    n = len(poly_2d)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v_back[i], v_back[j], v_sh[j], v_sh[i])))
        faces.append(bm.faces.new((v_sh[i], v_sh[j], v_front[j], v_front[i])))
    faces.extend(_fill_convex_quads_tris(bm, v_back, flip=True, mat_index=mat_index))
    faces.extend(_fill_convex_quads_tris(bm, v_front, flip=False, mat_index=mat_index))
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _strip_halfplanes(p0, p1, half_w):
    """Return the two half-plane constraints (a, b, c) for strip of half-width `half_w` along p0->p1."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    d0 = nx * p0[0] + ny * p0[1]
    return (nx, ny, d0 + half_w), (-nx, -ny, -d0 + half_w)


def _add_l_bracket(bm, sx, sy, z_center, height, arm_x, arm_y, thick, chamfer=0.0018, mat_index=0):
    """Closed forged iron L-bracket wrapping corner (sx*HX_RAIL, sy*HY_RAIL) with 0 ngons.
    Built as 3 clean XY quads (arm X, corner square, arm Y) extruded with chamfered top/bottom."""
    x_in = sx * HX_RAIL
    x_out = sx * (HX_RAIL + thick)
    x_tip = sx * (HX_RAIL + thick - arm_x)
    y_in = sy * HY_RAIL
    y_out = sy * (HY_RAIL + thick)
    y_tip = sy * (HY_RAIL + thick - arm_y)

    # 8 boundary vertices + 0 interior -> L-shape decomposed into 3 clean quads in XY:
    # Inner corner = (x_in, y_in), outer corner = (x_out, y_out)
    # 6 perimeter vertices in order around the L:
    # 0:(x_tip, y_in), 1:(x_in, y_in), 2:(x_in, y_tip), 3:(x_out, y_tip), 4:(x_out, y_out), 5:(x_tip, y_out)
    # Plus 2 helper points on outer faces aligned with inner corner:
    # 6:(x_out, y_in), 7:(x_in, y_out) -> 3 exact rectangular quads:
    #   Q_x = (0, 1, 7, 5), Q_c = (1, 6, 4, 7), Q_y = (1, 2, 3, 6)
    pts_xy = [
        (x_tip, y_in),   # 0
        (x_in, y_in),    # 1
        (x_in, y_tip),   # 2
        (x_out, y_tip),  # 3
        (x_out, y_out),  # 4
        (x_tip, y_out),  # 5
        (x_out, y_in),   # 6
        (x_in, y_out),   # 7
    ]
    z0 = z_center - 0.5 * height
    z1 = z_center + 0.5 * height

    # Outer silhouette chamfer: inset outer X/Y slightly on z0 and z1 rings for forged iron edge feel
    ch = min(chamfer, thick * 0.3, height * 0.2)
    z_levels = [
        (z0, ch),
        (z0 + ch, 0.0),
        (z1 - ch, 0.0),
        (z1, ch),
    ]

    def shifted(idx, inset):
        px, py = pts_xy[idx]
        if inset == 0.0:
            return px, py
        # Push only exterior boundary coordinates inward slightly toward the corner interior
        if idx in (3, 4, 6):
            px -= sx * inset
        if idx in (4, 5, 7):
            py -= sy * inset
        if idx in (0, 5):
            px += sx * inset
        if idx in (2, 3):
            py += sy * inset
        return px, py

    layers = []
    for zv, ins in z_levels:
        layers.append([bm.verts.new((*shifted(i, ins), zv)) for i in range(8)])

    # Perimeter ring indices around the L-outline (8 edges, no T-junctions)
    ring_idx = [0, 1, 2, 3, 6, 4, 7, 5]
    faces = []
    for la, lb in zip(layers, layers[1:]):
        for k in range(len(ring_idx)):
            i0 = ring_idx[k]
            i1 = ring_idx[(k + 1) % len(ring_idx)]
            faces.append(bm.faces.new((la[i0], la[i1], lb[i1], lb[i0])))

    quads = [(0, 1, 7, 5), (1, 6, 4, 7), (1, 2, 3, 6)]
    for q in quads:
        faces.append(bm.faces.new([layers[0][i] for i in reversed(q)]))
        faces.append(bm.faces.new([layers[-1][i] for i in q]))

    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_lid_clasp(bm, sx, sy, mat_index=0):
    """Forged iron top-lid corner clasp wrapping over the +/-Y lid edge onto the top lid rail.
    Built as 3 YZ quads extruded along X with chamfered ends (all quads, 0 ngons)."""
    x0 = sx * CLASP_CX - 0.5 * CLASP_W
    x1 = sx * CLASP_CX + 0.5 * CLASP_W
    y_in = sy * HY_LID
    y_out = sy * (HY_LID + CLASP_T)
    y_tip = sy * (HY_LID + CLASP_T - CLASP_TOP_LEN)
    z_top_in = Z_LID_TOP
    z_top_out = Z_LID_TOP + CLASP_T
    z_drop_bot = Z_LID_BOT + 0.0020  # stops 2 mm above top box rail seam

    pts_yz = [
        (y_tip, z_top_in),    # 0
        (y_in, z_top_in),     # 1
        (y_in, z_drop_bot),   # 2
        (y_out, z_drop_bot),  # 3
        (y_out, z_top_out),   # 4
        (y_tip, z_top_out),   # 5
        (y_out, z_top_in),    # 6
        (y_in, z_top_out),    # 7
    ]
    ch = 0.0009
    x_levels = [
        (x0, ch),
        (x0 + ch, 0.0),
        (x1 - ch, 0.0),
        (x1, ch),
    ]

    def shifted(idx, inset):
        py, pz = pts_yz[idx]
        if inset == 0.0:
            return py, pz
        if idx in (3, 4, 6):
            py -= sy * inset
        if idx in (4, 5, 7):
            pz -= inset
        if idx in (0, 5):
            py += sy * inset
        if idx in (2, 3):
            pz += inset
        return py, pz

    layers = []
    for xv, ins in x_levels:
        layers.append([bm.verts.new((xv, *shifted(i, ins))) for i in range(8)])

    ring_idx = [0, 1, 2, 3, 6, 4, 7, 5]
    faces = []
    for la, lb in zip(layers, layers[1:]):
        for k in range(len(ring_idx)):
            i0 = ring_idx[k]
            i1 = ring_idx[(k + 1) % len(ring_idx)]
            faces.append(bm.faces.new((la[i0], la[i1], lb[i1], lb[i0])))

    quads = [(0, 1, 7, 5), (1, 6, 4, 7), (1, 2, 3, 6)]
    for q in quads:
        faces.append(bm.faces.new([layers[0][i] for i in reversed(q)]))
        faces.append(bm.faces.new([layers[-1][i] for i in q]))

    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_dome_rivet(bm, base_pos, normal, radius=RIVET_R, height=RIVET_H, embed=0.001, segs=7, mat_index=0):
    """Closed forged dome rivet oriented along `normal` with embedded base and 0 ngons."""
    n = Vector(normal).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    t1 = n.cross(ref).normalized()
    t2 = n.cross(t1).normalized()
    bp = Vector(base_pos)

    def ring_at(r, h):
        c = bp + n * h
        return [
            bm.verts.new(c + (t1 * math.cos(2 * math.pi * i / segs)
                              + t2 * math.sin(2 * math.pi * i / segs)) * r)
            for i in range(segs)
        ]

    r_bot = ring_at(radius, -embed)
    r_mid = ring_at(radius * 0.72, height * 0.62)
    v_top = bm.verts.new(bp + n * height)

    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append(bm.faces.new((r_bot[i], r_bot[j], r_mid[j], r_mid[i])))
        faces.append(bm.faces.new((r_mid[i], r_mid[j], v_top)))
    # Close base cleanly using triangle fan from r_bot[0] (segs - 2 tris, 0 ngons)
    for i in range(1, segs - 1):
        faces.append(bm.faces.new((r_bot[0], r_bot[i + 1], r_bot[i])))

    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_planks(col):
    """Recessed horizontal oak wall planks (5/side), 5-board top lid, and 5-board bottom deck."""
    bm = bmesh.new()
    # Deterministic rough-hewn depth relief per plank (metres) so adjacent planks never read flat
    wall_reliefs = (0.0000, 0.0018, -0.0014, 0.0012, -0.0016)
    lid_reliefs = (0.0000, 0.0015, -0.0012, 0.0014, -0.0010)
    tuck_xy = 0.0080
    tuck_z = 0.0060

    open_h = Z_TOP_0 - Z_BOT_1  # 0.470 m
    plank_h = open_h / 5.0      # 0.094 m

    # 1. Long wall horizontal planks (+/-Y faces)
    long_len = 2.0 * (X_OPEN + tuck_xy)
    for sy in (-1.0, 1.0):
        y_back = sy * (HY_RAIL - PLANK_INSET - PLANK_T)
        n_dir = (0.0, sy, 0.0)
        u_dir = (1.0, 0.0, 0.0) if sy < 0 else (-1.0, 0.0, 0.0)
        v_dir = (0.0, 0.0, 1.0)
        x_start = -(X_OPEN + tuck_xy) if sy < 0 else (X_OPEN + tuck_xy)
        for k in range(5):
            z_lo = Z_BOT_1 + k * plank_h - (tuck_z if k == 0 else -0.5 * PLANK_SEAM_GAP)
            z_hi = Z_BOT_1 + (k + 1) * plank_h + (tuck_z if k == 4 else -0.5 * PLANK_SEAM_GAP)
            h_cur = z_hi - z_lo
            zc = 0.5 * (z_lo + z_hi)
            base_off = wall_reliefs[(k + (0 if sy < 0 else 2)) % 5]
            _add_beveled_plank(
                bm, (x_start, y_back, zc), u_dir, v_dir, n_dir,
                long_len, h_cur, PLANK_T + base_off,
                subdiv=PLANK_SUBDIV, chamfer=PLANK_CHAMFER, relief_fn=None,
            )

    # 2. Short wall horizontal planks (+/-X faces)
    short_len = 2.0 * (Y_OPEN + tuck_xy)
    for sx in (-1.0, 1.0):
        x_back = sx * (HX_RAIL - PLANK_INSET - PLANK_T)
        n_dir = (sx, 0.0, 0.0)
        u_dir = (0.0, 1.0, 0.0) if sx > 0 else (0.0, -1.0, 0.0)
        v_dir = (0.0, 0.0, 1.0)
        y_start = -(Y_OPEN + tuck_xy) if sx > 0 else (Y_OPEN + tuck_xy)
        for k in range(5):
            z_lo = Z_BOT_1 + k * plank_h - (tuck_z if k == 0 else -0.5 * PLANK_SEAM_GAP)
            z_hi = Z_BOT_1 + (k + 1) * plank_h + (tuck_z if k == 4 else -0.5 * PLANK_SEAM_GAP)
            h_cur = z_hi - z_lo
            zc = 0.5 * (z_lo + z_hi)
            base_off = wall_reliefs[(k + (1 if sx < 0 else 3)) % 5]
            _add_beveled_plank(
                bm, (x_back, y_start, zc), u_dir, v_dir, n_dir,
                short_len, h_cur, PLANK_T + base_off,
                subdiv=PLANK_SUBDIV, chamfer=PLANK_CHAMFER, relief_fn=None,
            )

    # 3. Recessed top lid planks (5 longitudinal boards running along X)
    lid_len = 2.0 * (X_LID_OPEN + tuck_xy)
    lid_span_y = 2.0 * Y_LID_OPEN
    lid_bw = lid_span_y / 5.0
    z_lid_back = Z_LID_TOP - PLANK_INSET - PLANK_T
    for k in range(5):
        y_lo = -Y_LID_OPEN + k * lid_bw - (tuck_xy if k == 0 else -0.5 * PLANK_SEAM_GAP)
        y_hi = -Y_LID_OPEN + (k + 1) * lid_bw + (tuck_xy if k == 4 else -0.5 * PLANK_SEAM_GAP)
        w_cur = y_hi - y_lo
        yc = 0.5 * (y_lo + y_hi)
        base_off = lid_reliefs[k]
        _add_beveled_plank(
            bm, (-(X_LID_OPEN + tuck_xy), yc, z_lid_back),
            (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
            lid_len, w_cur, PLANK_T + base_off,
            subdiv=PLANK_SUBDIV, chamfer=PLANK_CHAMFER, relief_fn=None,
        )

    # 4. Solid recessed bottom deck (5 longitudinal boards along X, Z = 0.012..0.034 m)
    bot_x_in = HX_RAIL - RAIL_D
    bot_y_in = HY_RAIL - RAIL_D
    bot_bw = (2.0 * bot_y_in) / 5.0
    z_bot_lo, z_bot_hi = 0.0120, 0.0340
    for k in range(5):
        y_lo = -bot_y_in + k * bot_bw - (tuck_xy if k == 0 else -0.5 * PLANK_SEAM_GAP)
        y_hi = -bot_y_in + (k + 1) * bot_bw + (tuck_xy if k == 4 else -0.5 * PLANK_SEAM_GAP)
        _chamfered_box(bm, -(bot_x_in + tuck_xy), bot_x_in + tuck_xy, y_lo, y_hi, z_bot_lo, z_bot_hi, ch=0.0)

    obj = obj_from_bm("BC_planks", bm, col, [M("plank")])
    finish_shading(obj, 35)
    uv_box(obj, tile=0.5)
    return obj


def _build_frame(col):
    """Chamfered outer timber frame: bottom & top perimeter rails, 4 vertical corner posts,
    and recessed-top lid perimeter frame. Clean non-overlapping butt joints (0 coplanar)."""
    bm = bmesh.new()
    ch = 0.0045

    # Bottom and top main perimeter rail rings (long rails full X; short rails strictly between them)
    for z0, z1 in ((Z_BOT_0, Z_BOT_1), (Z_TOP_0, Z_LID_BOT)):
        # Front (-Y) and back (+Y) long rails
        _chamfered_box(bm, -HX_RAIL, HX_RAIL, -HY_RAIL, -HY_RAIL + RAIL_D, z0, z1, ch=ch)
        _chamfered_box(bm, -HX_RAIL, HX_RAIL, HY_RAIL - RAIL_D, HY_RAIL, z0, z1, ch=ch)
        # Left (-X) and right (+X) short rails strictly between long rails (zero overlap)
        _chamfered_box(bm, -HX_RAIL, -HX_RAIL + RAIL_D, -HY_RAIL + RAIL_D, HY_RAIL - RAIL_D, z0, z1, ch=ch)
        _chamfered_box(bm, HX_RAIL - RAIL_D, HX_RAIL, -HY_RAIL + RAIL_D, HY_RAIL - RAIL_D, z0, z1, ch=ch)

    # 4 vertical corner posts strictly between bottom rail top and top rail bottom
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            x0, x1 = (sx * HX_POST - POST_W, sx * HX_POST) if sx > 0 else (sx * HX_POST, sx * HX_POST + POST_W)
            y0, y1 = (sy * HY_POST - POST_W, sy * HY_POST) if sy > 0 else (sy * HY_POST, sy * HY_POST + POST_W)
            _chamfered_box(bm, x0, x1, y0, y1, Z_BOT_1, Z_TOP_0, ch=ch)

    # Top lid perimeter frame (matches hero_3q.png: short-end rails full Y, long rails strictly between)
    ch_lid = 0.0038
    _chamfered_box(bm, -HX_LID, -HX_LID + LID_END_W, -HY_LID, HY_LID, Z_LID_BOT, Z_LID_TOP, ch=ch_lid)
    _chamfered_box(bm, HX_LID - LID_END_W, HX_LID, -HY_LID, HY_LID, Z_LID_BOT, Z_LID_TOP, ch=ch_lid)
    _chamfered_box(bm, -X_LID_OPEN, X_LID_OPEN, -HY_LID, -Y_LID_OPEN, Z_LID_BOT, Z_LID_TOP, ch=ch_lid)
    _chamfered_box(bm, -X_LID_OPEN, X_LID_OPEN, Y_LID_OPEN, HY_LID, Z_LID_BOT, Z_LID_TOP, ch=ch_lid)

    obj = obj_from_bm("BC_frame", bm, col, [M("timber")])
    finish_shading(obj, 35)
    uv_box(obj, tile=0.5)
    return obj


def _build_braces(col):
    """Single mitered diagonal braces on long +/-Y faces and split X-braces on short +/-X faces.
    Seated snugly into frame inner corners, proud of wall planks, recessed behind outer frame."""
    bm = bmesh.new()
    # Slight 0.5 mm snug overlap into inner opening borders so bevels meet frame cleanly
    snug = 0.0005

    # 1. Long-face single diagonal braces (+/-Y)
    # Front (-Y): rises bottom-left (-X, Z_BOT_1) to top-right (+X, Z_TOP_0)
    # Back (+Y): rises bottom-left (+X, Z_BOT_1) to top-right (-X, Z_TOP_0) when facing back
    rect_long = [
        (-X_OPEN - snug, Z_BOT_1 - snug),
        (X_OPEN + snug, Z_BOT_1 - snug),
        (X_OPEN + snug, Z_TOP_0 + snug),
        (-X_OPEN - snug, Z_TOP_0 + snug),
    ]
    y_back_abs = HY_RAIL - PLANK_INSET - 0.0020   # embedded 2 mm into planks for solid contact
    y_front_abs = HY_POST - 0.0040                # recessed 4 mm behind corner posts (0 coplanar)

    for sy in (-1.0, 1.0):
        if sy < 0:
            p0, p1 = (-X_OPEN, Z_BOT_1), (X_OPEN, Z_TOP_0)
        else:
            p0, p1 = (X_OPEN, Z_BOT_1), (-X_OPEN, Z_TOP_0)
        poly = list(rect_long)
        for a, b, c in _strip_halfplanes(p0, p1, 0.5 * BRACE_W_LONG):
            poly = _clip_poly_halfplane(poly, a, b, c)
        _extrude_chamfered_poly(
            bm, poly,
            lambda u, v, w: (u, w, v),
            sy * y_back_abs, sy * y_front_abs,
            chamfer=BRACE_CHAMFER,
        )

    # 2. Short-face crossed X-braces (+/-X): continuous primary diagonal + 2 fitted secondary halves
    # stepped back 3.0 mm from primary front face (ZERO coplanar overlap, ZERO z-fighting).
    rect_short = [
        (-Y_OPEN - snug, Z_BOT_1 - snug),
        (Y_OPEN + snug, Z_BOT_1 - snug),
        (Y_OPEN + snug, Z_TOP_0 + snug),
        (-Y_OPEN - snug, Z_TOP_0 + snug),
    ]
    x_back_abs = HX_RAIL - PLANK_INSET - 0.0020
    x_front_pri = HX_POST - 0.0040                # primary diagonal front face
    x_front_sec = HX_POST - 0.0070                # secondary halves stepped back 3 mm (>2 mm gate)

    for sx in (-1.0, 1.0):
        # On left face (-X, matching hero_3q.png): primary rises from (+Y, bot) to (-Y, top)
        if sx < 0:
            pri_p0, pri_p1 = (Y_OPEN, Z_BOT_1), (-Y_OPEN, Z_TOP_0)
            sec_p0, sec_p1 = (-Y_OPEN, Z_BOT_1), (Y_OPEN, Z_TOP_0)
        else:
            pri_p0, pri_p1 = (-Y_OPEN, Z_BOT_1), (Y_OPEN, Z_TOP_0)
            sec_p0, sec_p1 = (Y_OPEN, Z_BOT_1), (-Y_OPEN, Z_TOP_0)

        # Primary continuous diagonal
        hp_pri = _strip_halfplanes(pri_p0, pri_p1, 0.5 * BRACE_W_SHORT)
        poly_pri = list(rect_short)
        for a, b, c in hp_pri:
            poly_pri = _clip_poly_halfplane(poly_pri, a, b, c)
        _extrude_chamfered_poly(
            bm, poly_pri,
            lambda u, v, w: (w, u, v),
            sx * x_back_abs, sx * x_front_pri,
            chamfer=BRACE_CHAMFER,
        )

        # Secondary diagonal split cleanly into 2 halves on opposite sides of primary strip
        hp_sec = _strip_halfplanes(sec_p0, sec_p1, 0.5 * BRACE_W_SHORT)
        # Opposite half-planes outside the primary strip (with 0.3 mm snug contact into primary edge)
        (a1, b1, c1), (a2, b2, c2) = hp_pri
        for side_plane in ((-a1, -b1, -c1 + 0.0003), (-a2, -b2, -c2 + 0.0003)):
            poly_h = list(rect_short)
            for a, b, c in hp_sec:
                poly_h = _clip_poly_halfplane(poly_h, a, b, c)
            poly_h = _clip_poly_halfplane(poly_h, *side_plane)
            if len(poly_h) >= 3:
                _extrude_chamfered_poly(
                    bm, poly_h,
                    lambda u, v, w: (w, u, v),
                    sx * x_back_abs, sx * x_front_sec,
                    chamfer=BRACE_CHAMFER * 0.85,
                )

    obj = obj_from_bm("BC_braces", bm, col, [M("timber")])
    finish_shading(obj, 35)
    uv_box(obj, tile=0.5)
    return obj


def _build_iron(col):
    """8 forged iron corner L-brackets, 4 top-lid iron corner clasps, and 40 forged dome rivets."""
    bm_br = bmesh.new()
    bm_rv = bmesh.new()

    # 1. 8 corner L-brackets + 32 rivets (2 per arm)
    y_iron_out = HY_RAIL + IRON_T
    x_iron_out = HX_RAIL + IRON_T
    for zc in (BRACKET_Z_BOT, BRACKET_Z_TOP):
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                _add_l_bracket(bm_br, sx, sy, zc, BRACKET_H, BRACKET_ARM_X, BRACKET_ARM_Y, IRON_T)
                # 2 dome rivets on long (+/-Y) arm (matched to front.png)
                for dx in (0.052, 0.142):
                    rx = sx * (x_iron_out - dx)
                    _add_dome_rivet(bm_rv, (rx, sy * y_iron_out, zc), (0.0, sy, 0.0))
                # 2 dome rivets on short (+/-X) arm (matched to hero_3q.png)
                for dy in (0.036, 0.104):
                    ry = sy * (y_iron_out - dy)
                    _add_dome_rivet(bm_rv, (sx * x_iron_out, ry, zc), (sx, 0.0, 0.0))

    # 2. 4 slim top-lid iron corner clasps + 8 low-profile dome rivets (2 on top of each clasp)
    z_clasp_top = Z_LID_TOP + CLASP_T
    y_clasp_out = HY_LID + CLASP_T
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _add_lid_clasp(bm_br, sx, sy)
            for dy in (0.026, 0.094):
                ry = sy * (y_clasp_out - dy)
                _add_dome_rivet(
                    bm_rv, (sx * CLASP_CX, ry, z_clasp_top), (0.0, 0.0, 1.0),
                    radius=RIVET_R * 0.95, height=CLASP_RIVET_H,
                )

    # 3. 8 subtle low-profile forged nail heads along the top-lid frame rails beside the clasps
    y_long_rail_c = 0.5 * (HY_LID + Y_LID_OPEN)        # center Y of +/-Y long lid rails (0.2905 m)
    x_long_nail = X_LID_OPEN - 0.0320                  # 0.3410 m, right beside each corner clasp
    x_short_rail_c = 0.5 * (HX_LID + X_LID_OPEN)       # center X of +/-X short-end lid rails (0.4180 m)
    y_short_nail = (HY_LID + CLASP_T - CLASP_TOP_LEN) - 0.0300  # 0.1767 m, just past clasp inner tip
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _add_dome_rivet(
                bm_rv, (sx * x_long_nail, sy * y_long_rail_c, Z_LID_TOP), (0.0, 0.0, 1.0),
                radius=NAIL_R, height=NAIL_H, embed=0.0010, segs=6,
            )
            _add_dome_rivet(
                bm_rv, (sx * x_short_rail_c, sy * y_short_nail, Z_LID_TOP), (0.0, 0.0, 1.0),
                radius=NAIL_R, height=NAIL_H, embed=0.0010, segs=6,
            )

    o_br = obj_from_bm("BC_iron_brackets", bm_br, col, [M("iron")])
    finish_shading(o_br, 35)
    uv_box(o_br, tile=0.25)

    o_rv = obj_from_bm("BC_iron_rivets", bm_rv, col, [M("iron")])
    finish_shading(o_rv, 70)
    uv_box(o_rv, tile=0.25)
    return [o_br, o_rv]


def build(sc, col=None):
    if col is None:
        col = part_coll(sc, "crate")
    _build_planks(col)
    _build_frame(col)
    _build_braces(col)
    _build_iron(col)
