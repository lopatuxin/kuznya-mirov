# Rear hardware of the teardrop shield: two curved horizontal oak cross-battens
# with 8 forged iron rivets, a brown leather forearm loop (4 tab rivets), and a
# forged dark iron handgrip handle (2 lug rivets).
# Built by blender-part-builder; shared dimensions come from dims.py.

import math
import bmesh
from mathutils import Vector

BATTEN_SEGS = 16
BATTEN_MARGIN_TOP = 0.0290
BATTEN_MARGIN_BOT = 0.0320
BATTEN_EMBED = 0.0020
BATTEN_BEVEL = 0.0025

STRAP_THICK = 0.0085
STRAP_TAB_H = 0.028
STRAP_TAB_EMBED = 0.0015
STRAP_TAB_PROUD = 0.0065
STRAP_FOREARM_ARCH = 0.148

GRIP_TAB_W = 0.032
GRIP_TAB_PROUD = 0.0055
GRIP_ARCH = 0.104
GRIP_WAIST_W = 0.026
GRIP_CROWN_T = 0.024

# Rivet X positions kept clear of vertical plank seams (PLANK_XS = +/-0.048, +/-0.142)
RIVET_TOP_XS = (-0.165, -0.024, 0.024, 0.165)
RIVET_BOT_XS = (-0.112, -0.024, 0.024, 0.112)
RIVET_TAB_OFFSETS = (-0.014, 0.014)
RIVET_SEGS = 8


def _back_frame(x):
    """Surface point y_back(x), unit tangent +X, and unit rear normal +Y on the rear planks."""
    x_c = max(-R_CURVE * 0.9, min(R_CURVE * 0.9, x))
    sin_a = x_c / R_CURVE
    cos_a = math.sqrt(max(1e-9, 1.0 - sin_a * sin_a))
    y = SHIELD_Y(x_c) + PLANK_THICK
    tangent = Vector((cos_a, sin_a, 0.0))
    normal = Vector((-sin_a, cos_a, 0.0))
    return y, tangent, normal


def _build_batten(name, bz, bh, margin, col):
    """Curved oak cross-batten hugging y_back(x) with square-cut vertical ends clear of BS_rim."""
    z_bot = bz - bh * 0.5
    z_top = bz + bh * 0.5
    # Evaluate teardrop half-width at the narrowest edge of the batten so square-cut ends stay clear of rim
    hw = min(TEARDROP_HALF_W(z_bot), TEARDROP_HALF_W(z_top)) - margin

    sections = []
    for i in range(BATTEN_SEGS + 1):
        u = -1.0 + 2.0 * i / BATTEN_SEGS
        x = u * hw
        y, _, n = _back_frame(x)
        pb_surf = Vector((x, y, z_bot))
        pt_surf = Vector((x, y, z_top))
        sec = [
            pb_surf - n * BATTEN_EMBED,
            pb_surf + n * BATTEN_THICK,
            pt_surf + n * BATTEN_THICK,
            pt_surf - n * BATTEN_EMBED,
        ]
        sections.append(sec)

    bm = loft(sections, closed=True, cap_start=True, cap_end=True)
    obj = obj_from_bm(name, bm, col, materials=[M("brace_wood")])
    add_bevel(obj, width=BATTEN_BEVEL, segments=2, limit='ANGLE', angle_deg=30)
    finish_shading(obj, angle_deg=30)
    return obj


def _cubic_bezier(p0, p1, p2, p3, t):
    mt = 1.0 - t
    return (
        mt * mt * mt * p0
        + 3.0 * mt * mt * t * p1
        + 3.0 * mt * t * t * p2
        + t * t * t * p3
    )


def _strap_path_samples(arch_outer, is_handgrip=False):
    """Return list of (z, h_mid, width, thickness) along the full vertical strap or iron grip."""
    z_mid = (STRAP_Z0 + STRAP_Z1) * 0.5
    half_len = (STRAP_Z1 - STRAP_Z0) * 0.5
    arch_half = half_len - STRAP_TAB_H
    tab_proud = GRIP_TAB_PROUD if is_handgrip else STRAP_TAB_PROUD
    tab_w = GRIP_TAB_W if is_handgrip else STRAP_W
    tab_t = tab_proud + STRAP_TAB_EMBED
    tab_h_mid = (tab_proud - STRAP_TAB_EMBED) * 0.5

    crown_t = GRIP_CROWN_T if is_handgrip else STRAP_THICK
    crown_h_mid = arch_outer - crown_t * 0.5

    if is_handgrip:
        # Forged iron handle: crisp S-neck out of riveted lugs with thick bogatyr grip bar
        p0 = Vector((0.0, crown_h_mid))
        p1 = Vector((arch_half * 0.68, crown_h_mid))
        p2 = Vector((arch_half * 0.80, tab_h_mid))
        p3 = Vector((arch_half, tab_h_mid))
    else:
        # Broad heavy leather forearm loop: generous U-arch sized for a bogatyr forearm
        p0 = Vector((0.0, crown_h_mid))
        p1 = Vector((arch_half * 0.76, crown_h_mid))
        p2 = Vector((arch_half * 0.90, tab_h_mid))
        p3 = Vector((arch_half, tab_h_mid))

    n_half = 12
    upper = []
    for i in range(n_half + 1):
        t = i / n_half
        pt = _cubic_bezier(p0, p1, p2, p3, t)
        s = t * t * (3.0 - 2.0 * t)
        if is_handgrip:
            s_w = s * s
            w = GRIP_WAIST_W + (tab_w - GRIP_WAIST_W) * s_w
            th = crown_t + (tab_t - crown_t) * s_w
        else:
            w = tab_w
            th = STRAP_THICK + (tab_t - STRAP_THICK) * (s * s)
        upper.append((pt.x, pt.y, w, th))

    # Flat mounting tab/lug with rounded outer end
    tab_pts = [
        (arch_half + STRAP_TAB_H * 0.45, tab_h_mid, tab_w, tab_t),
        (half_len - 0.0045, tab_h_mid, tab_w, tab_t),
        (half_len - 0.0018, tab_h_mid, tab_w * 0.86, tab_t * 0.94),
        (half_len, tab_h_mid - 0.0005, tab_w * 0.64, tab_t * 0.76),
    ]
    upper.extend(tab_pts)

    full = []
    for dz, hm, w, th in reversed(upper[1:]):
        full.append((z_mid - dz, hm, w, th))
    for dz, hm, w, th in upper:
        full.append((z_mid + dz, hm, w, th))
    return full


def _cap_8ring_quads(bm, ring_verts, flip=False, mat_index=0):
    """Close an 8-vertex chamfered rectangle ring with 3 convex quads (zero ngons)."""
    quads = [
        (0, 1, 2, 7),
        (7, 2, 3, 6),
        (6, 3, 4, 5),
    ]
    for a, b, c, d in quads:
        verts = (ring_verts[d], ring_verts[c], ring_verts[b], ring_verts[a]) if flip else (
            ring_verts[a], ring_verts[b], ring_verts[c], ring_verts[d]
        )
        f = bm.faces.new(verts)
        f.material_index = mat_index


def _build_strap(name, sx, arch_outer, is_handgrip, col):
    """Vertical arched leather forearm loop or forged iron handgrip with 8-vert rounded section."""
    yb, tangent, normal = _back_frame(sx)
    origin = Vector((sx, yb, 0.0))
    up = Vector((0.0, 0.0, 1.0))

    samples = _strap_path_samples(arch_outer, is_handgrip=is_handgrip)
    m = len(samples)

    loops = []
    bm = bmesh.new()
    for idx, (z, hm, w, th) in enumerate(samples):
        if idx == 0:
            dz = samples[1][0] - samples[0][0]
            dh = samples[1][1] - samples[0][1]
        elif idx == m - 1:
            dz = samples[-1][0] - samples[-2][0]
            dh = samples[-1][1] - samples[-2][1]
        else:
            dz = samples[idx + 1][0] - samples[idx - 1][0]
            dh = samples[idx + 1][1] - samples[idx - 1][1]
        length = math.hypot(dz, dh)
        if length < 1e-9:
            nz_c, nh_c = 0.0, 1.0
        else:
            nz_c, nh_c = -dh / length, dz / length

        center = origin + up * z + normal * hm
        thick_dir = (up * nz_c + normal * nh_c).normalized()

        hw = w * 0.5
        ht = th * 0.5
        cu = min(hw * 0.42, 0.0065 if is_handgrip else 0.0025)
        cv = min(ht * 0.42, 0.0060 if is_handgrip else 0.0022)

        pts_2d = [
            (-hw + cu, -ht),
            (hw - cu, -ht),
            (hw, -ht + cv),
            (hw, ht - cv),
            (hw - cu, ht),
            (-hw + cu, ht),
            (-hw, ht - cv),
            (-hw, -ht + cv),
        ]
        ring_v = [bm.verts.new(center + tangent * u + thick_dir * v) for u, v in pts_2d]
        loops.append(ring_v)

    for a, b in zip(loops, loops[1:]):
        for i in range(8):
            j = (i + 1) % 8
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 0

    _cap_8ring_quads(bm, loops[0], flip=True, mat_index=0)
    _cap_8ring_quads(bm, loops[-1], flip=False, mat_index=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mat_role = "iron" if is_handgrip else "leather"
    obj = obj_from_bm(name, bm, col, materials=[M(mat_role)])
    finish_shading(obj, angle_deg=42)
    return obj


def _add_rivet(bm, pos, normal, radius, height, embed=0.0020, segments=RIVET_SEGS, mat_index=0):
    """Closed manifold forged iron domed rivet (8 radial segs x 3 rings, zero ngons)."""
    n = normal.normalized()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(n.dot(ref)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()

    profile = [
        (radius, -embed),
        (radius * 0.96, height * 0.28),
        (radius * 0.62, height * 0.80),
    ]
    rings = []
    for r, h in profile:
        loop = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            pt = pos + n * h + (u * math.cos(ang) + v * math.sin(ang)) * r
            loop.append(bm.verts.new(pt))
        rings.append(loop)

    pole_bot = bm.verts.new(pos - n * embed)
    pole_top = bm.verts.new(pos + n * height)

    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))

    for i in range(segments):
        j = (i + 1) % segments
        faces.append(bm.faces.new((rings[0][j], rings[0][i], pole_bot)))
        faces.append(bm.faces.new((rings[-1][i], rings[-1][j], pole_top)))

    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _build_rivets(col):
    """All 14 forged iron rivets: 4 top batten, 4 bottom batten, 4 leather forearm tab, 2 iron grip lug."""
    bm = bmesh.new()

    # 4 rivets on upper batten back face (clear of plank seams at +/-0.048 and +/-0.142)
    for rx in RIVET_TOP_XS:
        yb, _, nb = _back_frame(rx)
        pos = Vector((rx, yb, BATTEN_TOP_Z)) + nb * BATTEN_THICK
        _add_rivet(bm, pos, nb, radius=0.0058, height=0.0040, embed=0.0022, segments=RIVET_SEGS)

    # 4 rivets on lower batten back face (clear of plank seams)
    for rx in RIVET_BOT_XS:
        yb, _, nb = _back_frame(rx)
        pos = Vector((rx, yb, BATTEN_BOT_Z)) + nb * BATTEN_THICK
        _add_rivet(bm, pos, nb, radius=0.0055, height=0.0038, embed=0.0022, segments=RIVET_SEGS)

    tab_zs = (STRAP_Z0 + 0.0135, STRAP_Z1 - 0.0135)

    # 4 rivets on brown leather forearm loop mounting tabs (2 per tab at STRAP_RIGHT_X = +0.086)
    yb_r, tangent_r, normal_r = _back_frame(STRAP_RIGHT_X)
    for tz in tab_zs:
        for du in RIVET_TAB_OFFSETS:
            pos = Vector((STRAP_RIGHT_X, yb_r, tz)) + tangent_r * du + normal_r * STRAP_TAB_PROUD
            _add_rivet(bm, pos, normal_r, radius=0.0042, height=0.0030, embed=0.0022, segments=RIVET_SEGS)

    # 2 larger centered rivets on forged iron handgrip mounting lugs (1 per lug at STRAP_LEFT_X = -0.096)
    yb_l, _, normal_l = _back_frame(STRAP_LEFT_X)
    for tz in tab_zs:
        pos = Vector((STRAP_LEFT_X, yb_l, tz)) + normal_l * GRIP_TAB_PROUD
        _add_rivet(bm, pos, normal_l, radius=0.0052, height=0.0036, embed=0.0022, segments=RIVET_SEGS)

    obj = obj_from_bm("BS_back_rivets", bm, col, materials=[M("iron")])
    finish_shading(obj, angle_deg=55)
    return obj


def build(sc, col):
    _build_batten("BS_back_batten_top", BATTEN_TOP_Z, BATTEN_TOP_H, BATTEN_MARGIN_TOP, col)
    _build_batten("BS_back_batten_bot", BATTEN_BOT_Z, BATTEN_BOT_H, BATTEN_MARGIN_BOT, col)
    # Rear view (+Y looking -Y): +X is image-left (leather forearm loop), -X is image-right (iron handgrip)
    _build_strap("BS_back_strap_left", STRAP_LEFT_X, GRIP_ARCH, is_handgrip=True, col=col)
    _build_strap("BS_back_strap_right", STRAP_RIGHT_X, STRAP_FOREARM_ARCH, is_handgrip=False, col=col)
    _build_rivets(col)
