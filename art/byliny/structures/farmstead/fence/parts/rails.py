# Rough-hewn split-pine rails, center-post wooden pegs, and X-crossed twisted bast/hemp rope
# lashings for Byliny_FarmsteadFence (Round 2: seated circular-post rope wraps, zero-interpenetration
# crossings, curvature-adapted smooth 8-seg rope loops with metre UVs, organic axe-chopped tips,
# and log/log_end peg split).
# Built by blender-part-builder; shared numbers come from dims.py.

import math
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Local geometry constants (metres) measured against ref/front.png, ref/left.png, ref/back.png
RAIL_EMBED_Y = 0.014          # embed rail back face into posts (zero gaps on rounded posts, zero z-fighting)
RAIL_FRONT_Y = -0.1820        # convex split-log front face matching ref/left.png (-0.183)
RAIL_X_LEFT = -1.420          # left overhanging blunt-chopped tip
RAIL_X_RIGHT = 1.422          # right overhanging axe-beveled tapered tip

PEG_RADIUS_BASE = 0.0225      # dowel radius inside rail/post
PEG_RADIUS_TIP = 0.0205       # subtle whittled taper at exposed end
PEG_Y_BACK = -0.026           # deeply pinned into the leaning center post
PEG_Y_TIP = -0.2155           # protruding ~33 mm proud of rail front (matches ref/left.png -0.214)

# Sleek taut twisted bast/hemp rope: subtly flattened against wood (16.4 mm thick x 23.0 mm wide)
# so over/under crossings clear with ZERO interpenetration while pegs remain clearly visible in left.png
ROPE_R_RAD = 0.0082           # radial half-thickness perpendicular to wood surface
ROPE_R_LAT = 0.0115           # lateral half-width parallel to wood surface (~23.0 mm visual width)
ROPE_RING_SEGS = 8            # smooth 8-segment cross-section (finish_shading 85 deg -> zero faceting)
ROPE_LOOP_STEPS = 25          # curvature-adapted rings resampled from dense 96-pt seated spline (<=6,000 tris)
ROPE_NEST_DEPTH = 0.0018      # inner rope skin nests ~1.8 mm onto wood (taut seated contact, zero gap)
ROPE_CROSS_DEPRESS = 0.0024   # under-strand seats slightly deeper at crossing apex
ROPE_CROSS_CLEAR = 0.0016     # guaranteed skin-to-skin clearance between crossing strands (zero overlap)

# Per-rail measured Z profile & organic axe-chopped right-tip curve:
# (z_center, half_h, left_notch_style, chop_x0, tip_z_mid, tip_z_end, wave_phase)
_RAIL_TUNING = [
    # Bottom rail (dims: z=0.422, h=0.155; front: 0.342..0.504; left: 0.340..0.498; back: 0.321..0.484)
    (0.421, 0.082, "bot", 1.205, 0.414, 0.450, 0.6),
    # Middle rail (dims: z=0.760, h=0.168; front: 0.682..0.843; left: 0.676..0.846)
    (0.760, 0.082, "mid", 1.192, 0.748, 0.776, 1.9),
    # Top rail (dims: z=1.088, h=0.162; front: 1.010..1.174; left: 1.002..1.180)
    (1.092, 0.085, "top", 1.200, 1.084, 1.114, 3.3),
]


def _center_post_x(z):
    xb, xt, h = POST_SPECS[1]
    t = max(0.0, min(1.0, z / h))
    return xb + (xt - xb) * t


def _rail_z_bounds(idx, x):
    """Natural rough-hewn rail (z_bot, z_top, y_front, y_back) at world X."""
    zc, hh, _, cx0, tip_zm, tip_ze, ph = _RAIL_TUNING[idx]
    t_norm = (x - RAIL_X_LEFT) / (RAIL_X_RIGHT - RAIL_X_LEFT)
    wave_z = 0.0036 * math.sin(2.0 * math.pi * (1.25 * t_norm) + ph) + 0.0016 * math.cos(2.0 * math.pi * (2.9 * t_norm) - ph)
    wave_h = 0.0022 * math.sin(2.0 * math.pi * (2.1 * t_norm) + ph * 1.4)
    wave_y = 0.0014 * math.sin(2.0 * math.pi * (2.2 * t_norm) + ph * 0.7)

    z_bot = zc - hh + wave_z - wave_h
    z_top = zc + hh + wave_z + wave_h
    y_front = RAIL_FRONT_Y + wave_y
    y_back = RAIL_Y_BACK + RAIL_EMBED_Y

    # Match front.png slight upward rise on top rail ends
    if idx == 2 and abs(x) > 1.05:
        u_end = min(1.0, (abs(x) - 1.05) / 0.37)
        z_top += 0.003 * u_end

    # Subtle weathered axe-nick on the top edge of the middle rail around X = +0.345 (visible in front.png)
    if idx == 1 and abs(x - 0.345) < 0.042:
        k = 1.0 - abs(x - 0.345) / 0.042
        z_top -= 0.011 * k

    # Organic hand-chopped axe-bevel taper on right (+X) overhang (smooth concave axe curve, no milled step)
    if x > cx0:
        u = min(1.0, (x - cx0) / (RAIL_X_RIGHT - cx0))
        if u < 0.42:
            s = u / 0.42
            e = s * s * (3.0 - 2.0 * s)
            z_bot = z_bot * (1.0 - e) + tip_zm * e
        else:
            s = (u - 0.42) / 0.58
            e = s ** 0.88
            z_bot = tip_zm * (1.0 - e) + tip_ze * e
        z_top -= 0.005 * (u ** 1.8)
        y_front += 0.018 * (u ** 1.25)
        y_back -= 0.014 * (u ** 1.25)

    # Slight weathered taper on far left overhang (matches front.png)
    if x < -1.35:
        u_l = min(1.0, (-1.35 - x) / (-1.35 - RAIL_X_LEFT))
        y_front += 0.008 * u_l
        z_bot += 0.003 * u_l
        z_top -= 0.002 * u_l

    return z_bot, z_top, y_front, y_back


def _rail_front_y_at(idx, x, z):
    """Exact front D-profile Y surface coordinate of rail `idx` at `(x, z)`."""
    zb, zt, yf, yb = _rail_z_bounds(idx, x)
    h = max(1e-4, zt - zb)
    d = yb - yf
    v = max(0.0, min(1.0, (z - zb) / h))
    if v <= 0.11:
        t = v / 0.11
        return yf + (0.35 * (1.0 - t) + 0.06 * t) * d
    if v <= 0.28:
        t = (v - 0.11) / 0.17
        return yf + 0.06 * (1.0 - t) * d
    if v <= 0.72:
        return yf
    if v <= 0.89:
        t = (v - 0.72) / 0.17
        return yf + 0.06 * t * d
    t = (v - 0.89) / 0.11
    return yf + (0.06 * (1.0 - t) + 0.35 * t) * d


def _d_section_pts(x, z_bot, z_top, y_front, y_back, left_notch=None, notch_scale=1.0, end_inset=0.0):
    """10-vertex split-log D-profile loop: flat back against post, rounded convex front matching left.png.
    Loop order: [B0, F0, F1, F2, F3, F4, F5, B3, B2, B1] -> caps cleanly with 4 strictly convex quads."""
    if end_inset > 0.0:
        max_z_in = 0.24 * (z_top - z_bot)
        zi = min(end_inset, max_z_in)
        yi = min(end_inset, 0.24 * (y_back - y_front))
        z_bot += zi
        z_top -= zi
        y_front += yi
        y_back -= yi

    h = z_top - z_bot
    d = y_back - y_front

    # Rustic weathered split-grain notch / axe-bevel on far-left overhanging tip (matches front.png & hero_3q.png)
    dx = [0.0] * 10
    if left_notch == "top":
        dx[2] = 0.018 * notch_scale
        dx[3] = 0.012 * notch_scale
        dx[9] = 0.014 * notch_scale
    elif left_notch == "mid":
        dx[4] = 0.008 * notch_scale
        dx[5] = 0.017 * notch_scale
        dx[8] = 0.013 * notch_scale
    elif left_notch == "bot":
        dx[0] = 0.012 * notch_scale
        dx[1] = 0.016 * notch_scale
        dx[2] = 0.009 * notch_scale

    return [
        (x + dx[0], y_back,              z_bot + 0.09 * h),  # 0: B0
        (x + dx[1], y_front + 0.35 * d,  z_bot),             # 1: F0 (bottom crest)
        (x + dx[2], y_front + 0.06 * d,  z_bot + 0.11 * h),  # 2: F1 (bottom-front shoulder)
        (x + dx[3], y_front,             z_bot + 0.28 * h),  # 3: F2 (lower front)
        (x + dx[4], y_front,             z_bot + 0.72 * h),  # 4: F3 (upper front)
        (x + dx[5], y_front + 0.06 * d,  z_bot + 0.89 * h),  # 5: F4 (top-front shoulder)
        (x + dx[6], y_front + 0.35 * d,  z_top),             # 6: F5 (top crest)
        (x + dx[7], y_back,              z_bot + 0.91 * h),  # 7: B3
        (x + dx[8], y_back,              z_bot + 0.65 * h),  # 8: B2
        (x + dx[9], y_back,              z_bot + 0.35 * h),  # 9: B1
    ]


def _cap_d_section_quads(bm, loop, mat_index, reverse=False):
    """Cap a 10-vertex D-section loop with 4 strictly convex quads (zero ngons, zero poles)."""
    quads = [
        (loop[0], loop[9], loop[2], loop[1]),
        (loop[9], loop[4], loop[3], loop[2]),
        (loop[9], loop[8], loop[5], loop[4]),
        (loop[8], loop[7], loop[6], loop[5]),
    ]
    fs = []
    for q in quads:
        f = bm.faces.new(list(reversed(q)) if reverse else q)
        f.material_index = mat_index
        fs.append(f)
    return fs


def _build_rails_bm():
    bm = bmesh.new()
    for idx in range(3):
        _, _, style, cx0, _, _, _ = _RAIL_TUNING[idx]
        # 16 X-stations: 2-step chamfered left tip with rustic split notch, bay camber, middle axe-nick,
        # and smooth multi-station organic axe-bevel taper on right overhanging tip (948 tris total)
        stations = [
            (RAIL_X_LEFT,          0.0075, style, 1.0),
            (RAIL_X_LEFT + 0.007,  0.0024, style, 0.42),
            (RAIL_X_LEFT + 0.024,  0.0000, None,  0.0),
            (-1.062,               0.0000, None,  0.0),
            (-0.540,               0.0000, None,  0.0),
            (-0.015,               0.0000, None,  0.0),
            (0.300,                0.0000, None,  0.0),
            (0.345,                0.0000, None,  0.0),
            (0.390,                0.0000, None,  0.0),
            (0.974,                0.0000, None,  0.0),
            (cx0,                  0.0000, None,  0.0),
            (cx0 + 0.052,          0.0000, None,  0.0),
            (cx0 + 0.108,          0.0000, None,  0.0),
            (1.362,                0.0000, None,  0.0),
            (RAIL_X_RIGHT - 0.006, 0.0024, None,  0.0),
            (RAIL_X_RIGHT,         0.0065, None,  0.0),
        ]
        loops = []
        for x, inset, notch, nsc in stations:
            zb, zt, yf, yb = _rail_z_bounds(idx, x)
            pts = _d_section_pts(x, zb, zt, yf, yb, left_notch=notch, notch_scale=nsc, end_inset=inset)
            loops.append([bm.verts.new(p) for p in pts])

        n = 10
        rail_faces = []
        for a, b in zip(loops, loops[1:]):
            for i in range(n):
                j = (i + 1) % n
                f = bm.faces.new((a[i], a[j], b[j], b[i]))
                # Keep M("log") on entire body + sloped axe cuts; reserve M("log_end") strictly for end caps
                f.material_index = 0
                rail_faces.append(f)

        # Transverse end caps ONLY get M("log_end") (slot 1)
        rail_faces.extend(_cap_d_section_quads(bm, loops[0], mat_index=1, reverse=True))
        rail_faces.extend(_cap_d_section_quads(bm, loops[-1], mat_index=1, reverse=False))
        bmesh.ops.recalc_face_normals(bm, faces=rail_faces)

    return bm


def _build_pegs_bm():
    """Three rough-whittled round wooden dowels pinning the rails into the leaning center post.
    Shaft & chamfer shoulder get M("log") (slot 0); small circular front end face ONLY gets M("log_end") (slot 1)."""
    bm = bmesh.new()
    segs = 8
    for idx in range(3):
        zc_nom = _RAIL_TUNING[idx][0]
        x_p = _center_post_x(zc_nom)
        zb, zt, yf, _ = _rail_z_bounds(idx, x_p)
        z_p = 0.5 * (zb + zt)

        stations = [
            (PEG_Y_BACK, PEG_RADIUS_BASE),
            (yf + 0.004, PEG_RADIUS_BASE),
            (PEG_Y_TIP + 0.0055, PEG_RADIUS_TIP),
            (PEG_Y_TIP + 0.0010, PEG_RADIUS_TIP * 0.72),
        ]
        loops = []
        for y_val, r_val in stations:
            ring_v = []
            for k in range(segs):
                ang = 2.0 * math.pi * k / segs + idx * 0.35
                rk = r_val * (1.0 + 0.035 * math.sin(3.0 * ang + idx * 1.7))
                ring_v.append(bm.verts.new((x_p + rk * math.cos(ang), y_val, z_p + rk * math.sin(ang))))
            loops.append(ring_v)

        peg_faces = []
        for a, b in zip(loops, loops[1:]):
            for k in range(segs):
                kn = (k + 1) % segs
                f = bm.faces.new((a[k], a[kn], b[kn], b[k]))
                f.material_index = 0  # M("log") along cylindrical shaft & bevel shoulder
                peg_faces.append(f)

        # Buried back end gets M("log") (slot 0); ONLY small proud front circular face gets M("log_end") (slot 1)
        v_back = bm.verts.new((x_p, PEG_Y_BACK, z_p))
        v_front = bm.verts.new((x_p, PEG_Y_TIP, z_p))
        for k in range(segs):
            kn = (k + 1) % segs
            f0 = bm.faces.new((loops[0][kn], loops[0][k], v_back))
            f0.material_index = 0
            f1 = bm.faces.new((loops[-1][k], loops[-1][kn], v_front))
            f1.material_index = 1
            peg_faces.extend((f0, f1))

        bmesh.ops.recalc_face_normals(bm, faces=peg_faces)

    return bm


def _posts_bvh(sc):
    """Read-only BVH of the built `posts` part in `sc` when present (falls back to None -> analytical post)."""
    c = bpy.data.collections.get(f"{sc.name}_part_posts")
    if c is None or c.hide_render:
        return None
    post_objs = [o for o in c.all_objects if o.type == 'MESH' and "stone" not in o.name.lower()]
    if not post_objs:
        return None
    dg = depsgraph_of(post_objs)
    verts, polys = [], []
    for o in post_objs:
        co, ps, _ = _world_mesh(o, dg)
        base = len(verts)
        verts += [tuple(p) for p in co]
        polys += [tuple(base + i for i in p) for p in ps]
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _post_skin_radius(post_bvh, px, theta, z):
    """Exact horizontal radius from `(px, POST_Y, z)` to outer post wood skin at azimuth `theta`
    (`0 = +X`, `pi/2 = +Y back`, `pi = -X`, `-pi/2 = -Y front`). Falls back to circular `POST_THICK/2`."""
    if post_bvh is not None:
        dx, dy = math.cos(theta), math.sin(theta)
        orig = Vector((px + dx * 0.28, POST_Y + dy * 0.28, z))
        hit = post_bvh.ray_cast(orig, Vector((-dx, -dy, 0.0)), 0.28)
        if hit[0] is not None:
            return math.hypot(hit[0].x - px, hit[0].y - POST_Y)
    rx = 0.5 * POST_THICK
    ry = 0.475 * POST_THICK if math.sin(theta) >= 0.0 else 0.505 * POST_THICK
    c, s = math.cos(theta), math.sin(theta)
    return 1.0 / math.sqrt((c / rx) ** 2 + (s / ry) ** 2)


def _flat_top_arch(u, flat_half=0.22, fall_end=0.72):
    """Smooth C1 flat-topped raised-cosine hump: 1.0 across crossing diamond |u| <= flat_half,
    smoothly settling to 0.0 by |u| >= fall_end -> rounded arch (no triangular beak, zero overlap)."""
    au = abs(u)
    if au <= flat_half:
        return 1.0
    if au >= fall_end:
        return 0.0
    t = (au - flat_half) / (fall_end - flat_half)
    return 0.5 * (1.0 + math.cos(math.pi * t))


def _catmull_rom_closed(ctrl, steps):
    m = len(ctrl)
    pts = [Vector(p) for p in ctrl]
    out = []
    for i in range(steps):
        u_tot = i * m / steps
        seg = int(u_tot) % m
        t = u_tot - math.floor(u_tot)
        p0 = pts[(seg - 1) % m]
        p1 = pts[seg]
        p2 = pts[(seg + 1) % m]
        p3 = pts[(seg + 2) % m]
        t2 = t * t
        t3 = t2 * t
        q = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        out.append(q)
    return out


def _resample_curvature_adaptive(pts, nrms, target_n, curv_weight=3.2):
    """Resample a dense closed curve `(pts, nrms)` to `target_n` points, concentrating samples on
    high-curvature corners and crossing arches so `target_n = 25` matches 40+ uniform steps on bends."""
    m = len(pts)
    weights = [0.0]
    for i in range(m):
        p_prev = pts[(i - 1) % m]
        p_curr = pts[i]
        p_next = pts[(i + 1) % m]
        e0 = p_curr - p_prev
        e1 = p_next - p_curr
        ds = e1.length
        if e0.length > 1e-6 and e1.length > 1e-6:
            ang = e0.angle(e1)
        else:
            ang = 0.0
        # Weight each segment by length + turning angle so bends receive dense rings
        weights.append(weights[-1] + ds + curv_weight * ang * 0.025)

    total_w = weights[-1]
    out_p, out_n = [], []
    j = 0
    for k in range(target_n):
        wt = total_w * (k / target_n)
        while j < m - 1 and weights[j + 1] < wt:
            j += 1
        span = max(1e-9, weights[j + 1] - weights[j])
        frac = (wt - weights[j]) / span
        p0, p1 = pts[j], pts[(j + 1) % m]
        n0, n1 = nrms[j], nrms[(j + 1) % m]
        out_p.append(p0.lerp(p1, frac))
        out_n.append(n0.lerp(n1, frac).normalized())
    return out_p, out_n


def _rope_loop_samples(post_bvh, px, ri, diag_sign, is_over):
    """Build a dense smooth closed curve hugging the circular post + D-rail surface with rounded
    flat-topped crossing arches (strictly zero strand overlap, zero air gaps), then resample
    curvature-adaptively to ROPE_LOOP_STEPS rings."""
    zb, zt, yf, yb = _rail_z_bounds(ri, px)
    zc = 0.5 * (zb + zt)
    hz = 0.5 * (zt - zb)
    s = diag_sign

    r_seat = ROPE_R_RAD - ROPE_NEST_DEPTH
    # Effective radial thickness accounts for 5.5% helical twist ridge -> guaranteed zero overlap
    r_rad_max = ROPE_R_RAD * 1.055
    sep_needed = 2.0 * r_rad_max + ROPE_CROSS_CLEAR
    # Under-strand depresses slightly at crossing; over-strand lifts the remainder
    r_lift_over = sep_needed - ROPE_CROSS_DEPRESS

    r_right = _post_skin_radius(post_bvh, px, 0.0, zc)
    r_left = _post_skin_radius(post_bvh, px, math.pi, zc)
    y_crest = yf + 0.35 * (yb - yf)

    # Smooth 24-station dense control loop around the combined (rail front + post circular back) hull
    # Using smooth cosine-blended Z around flanks so there are ZERO abrupt wire kinks!
    ctrl_p = []
    ctrl_n = []

    def add(p, n):
        ctrl_p.append(Vector(p))
        ctrl_n.append(Vector(n).normalized())

    # 1. FRONT DIAGONAL (9 smooth points across rail front face, u in [-0.90..+0.90])
    for u in (-0.90, -0.68, -0.44, -0.22, 0.00, 0.22, 0.44, 0.68, 0.90):
        x_span = r_right if u >= 0.0 else r_left
        x = px + u * (x_span * 0.94)
        z = zc - s * u * (hz * 0.88)
        y_wood = _rail_front_y_at(ri, x, z)
        arch = _flat_top_arch(u, flat_half=0.22, fall_end=0.72)
        d_off = (r_seat + r_lift_over * arch) if is_over else (r_seat - ROPE_CROSS_DEPRESS * arch)
        y = y_wood - d_off
        nz = -s * (u ** 3) * 0.45
        add((x, y, z), (0.0, -1.0, nz))

    # 2. RIGHT RAIL CREST & CIRCULAR POST FLANK (smooth geodesic curve from front-right -> back-right)
    # 2a. Directly over/under rail crest aligned with post edge (zero horizontal elbow!)
    add((px + r_right * 0.97, y_crest, zc - s * (hz + r_seat)), (0.35, -0.18, -s * 0.92))
    # 2b. Smooth wrap around circular post flank: theta = -38, -10, +18 deg
    for th_deg, z_f in ((-38.0, 0.97), (-10.0, 0.94), (18.0, 0.88)):
        th = math.radians(th_deg)
        z = zc - s * hz * z_f
        r_p = _post_skin_radius(post_bvh, px, th, z)
        r_c = r_p + r_seat
        add((px + r_c * math.cos(th), POST_Y + r_c * math.sin(th), z), (math.cos(th), math.sin(th), -s * 0.20))

    # 3. BACK DIAGONAL ACROSS CIRCULAR POST REAR (9 smooth points, theta = 44 deg .. 136 deg)
    for v in (-1.00, -0.74, -0.48, -0.22, 0.00, 0.22, 0.48, 0.74, 1.00):
        th = math.radians(90.0 + 46.0 * v)
        # Crisp taut X diagonal across post back with smooth eased transition into flanks
        z_curve = 0.65 * v + 0.35 * math.sin(0.5 * math.pi * v)
        z = zc + s * (hz * 0.84) * z_curve
        r_p = _post_skin_radius(post_bvh, px, th, z)
        arch = _flat_top_arch(v, flat_half=0.22, fall_end=0.74)
        d_off = (r_seat + r_lift_over * arch) if is_over else (r_seat - ROPE_CROSS_DEPRESS * arch)
        r_c = r_p + d_off
        add((px + r_c * math.cos(th), POST_Y + r_c * math.sin(th), z), (math.cos(th), math.sin(th), 0.0))

    # 4. LEFT CIRCULAR POST FLANK & RAIL CREST (mirror of Segment 2)
    for th_deg, z_f in ((162.0, 0.88), (190.0, 0.94), (218.0, 0.97)):
        th = math.radians(th_deg)
        z = zc + s * hz * z_f
        r_p = _post_skin_radius(post_bvh, px, th, z)
        r_c = r_p + r_seat
        add((px + r_c * math.cos(th), POST_Y + r_c * math.sin(th), z), (math.cos(th), math.sin(th), s * 0.20))
    add((px - r_left * 0.97, y_crest, zc + s * (hz + r_seat)), (-0.35, -0.18, s * 0.92))

    # Evaluate silky-smooth 96-point closed Catmull-Rom spline, then resample curvature-adaptively
    dense_p = _catmull_rom_closed(ctrl_p, 96)
    dense_n = [v.normalized() for v in _catmull_rom_closed(ctrl_n, 96)]
    res_p, res_n = _resample_curvature_adaptive(dense_p, dense_n, ROPE_LOOP_STEPS, curv_weight=3.2)

    # Re-seat resampled rings onto exact wood skin (prevents Catmull-Rom chord dip/overshoot while
    # preserving smooth tangents and crossing arch clearance)
    seated_p = []
    for p in res_p:
        q = p.copy()
        if q.y >= -0.045:
            # Post flank & back: snap radial distance to exact post skin + seated offset (plus arch if back crossing)
            dx, dy = q.x - px, q.y - POST_Y
            th = math.atan2(dy, dx)
            r_p = _post_skin_radius(post_bvh, px, th, q.z)
            # Check if within back-crossing arch band (theta near 90 deg -> v in [-1..+1])
            v_b = (math.degrees(th) - 90.0) / 46.0
            arch = _flat_top_arch(v_b, flat_half=0.22, fall_end=0.74) if abs(v_b) < 1.0 else 0.0
            d_off = (r_seat + r_lift_over * arch) if is_over else (r_seat - ROPE_CROSS_DEPRESS * arch)
            r_target = r_p + d_off
            q.x = px + r_target * math.cos(th)
            q.y = POST_Y + r_target * math.sin(th)
        elif q.y <= -0.145 and abs(q.z - zc) <= hz * 0.95:
            # Rail front & front shoulders: prevent dipping inside rail front skin
            y_wood = _rail_front_y_at(ri, q.x, q.z)
            x_span = r_right if q.x >= px else r_left
            u_f = (q.x - px) / max(1e-4, x_span * 0.94)
            arch = _flat_top_arch(u_f, flat_half=0.22, fall_end=0.72) if abs(u_f) < 1.0 else 0.0
            d_off = (r_seat + r_lift_over * arch) if is_over else (r_seat - ROPE_CROSS_DEPRESS * arch)
            q.y = y_wood - d_off
        seated_p.append(q)

    return seated_p, res_n


def _sweep_seated_rope(bm, uv_layer, pts, nrms, r_rad, r_lat, segs, twist_turns=6, seed=0.0):
    """Sweep a closed manifold 8-segment taut-rope tube aligned to outward wood normals `nrms`,
    with subtle helical twist modulation and continuous along-tube UVs in real metres."""
    n = len(pts)
    tangents = []
    for i in range(n):
        t = pts[(i + 1) % n] - pts[(i - 1) % n]
        tangents.append(t.normalized())

    arc = [0.0]
    for i in range(n):
        arc.append(arc[-1] + (pts[(i + 1) % n] - pts[i]).length)

    r_avg = 0.5 * (r_rad + r_lat)
    circ = 2.0 * math.pi * r_avg

    loops = []
    for i in range(n):
        ti = tangents[i]
        ui = nrms[i] - ti * nrms[i].dot(ti)
        if ui.length < 1e-5:
            ui = Vector((0.0, 1.0, 0.0)).cross(ti)
        ui.normalize()
        vi = ti.cross(ui).normalized()

        ring_v = []
        phase = 2.0 * math.pi * twist_turns * (arc[i] / max(1e-5, arc[-1])) + seed
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            mod = 1.0 + 0.055 * math.sin(2.0 * th + phase)
            pt = pts[i] + ui * (r_rad * mod * math.cos(th)) + vi * (r_lat * mod * math.sin(th))
            ring_v.append(bm.verts.new(pt))
        loops.append(ring_v)

    fs = []
    for i in range(n):
        a = loops[i]
        b = loops[(i + 1) % n]
        u0, u1 = arc[i], arc[i + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            v0 = circ * (k / segs)
            v1 = circ * ((k + 1) / segs)
            f = bm.faces.new((a[k], a[kn], b[kn], b[k]))
            f.material_index = 0
            uvs = ((u0, v0), (u0, v1), (u1, v1), (u1, v0))
            for lp, uv_co in zip(f.loops, uvs):
                lp[uv_layer].uv = uv_co
            fs.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _build_ropes_bm(sc):
    """Six X-crossed twisted bast/hemp rope lashings binding all 3 rails tightly to left and right posts."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    post_bvh = _posts_bvh(sc)
    outer_posts = [POST_SPECS[0][0], POST_SPECS[2][0]]

    for pi, px in enumerate(outer_posts):
        for ri in range(3):
            for si, (diag_sign, is_over) in enumerate(((1, False), (-1, True))):
                pts, nrms = _rope_loop_samples(post_bvh, px, ri, diag_sign, is_over)
                _sweep_seated_rope(
                    bm, uv_layer, pts, nrms,
                    ROPE_R_RAD, ROPE_R_LAT, ROPE_RING_SEGS,
                    twist_turns=6, seed=(pi * 3 + ri) * 1.1 + si * 2.3,
                )
    return bm


def build(sc, col):
    rails_obj = obj_from_bm("FF_rails_beams", _build_rails_bm(), col, [M("log"), M("log_end")])
    finish_shading(rails_obj, 62)

    pegs_obj = obj_from_bm("FF_rails_pegs", _build_pegs_bm(), col, [M("log"), M("log_end")])
    finish_shading(pegs_obj, 65)

    ropes_obj = obj_from_bm("FF_rails_ropes", _build_ropes_bm(sc), col, [M("rope")])
    finish_shading(ropes_obj, 85)
