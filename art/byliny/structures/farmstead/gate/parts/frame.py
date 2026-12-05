# Frame of Byliny_FarmsteadGate:
#   1. Two asymmetric rough grey fieldstone base collars (angular split cobbles seated on Z=0)
#   2. Two stout rough-hewn weathered vertical timber gateposts (chamfered lofted logs, dense lower rings)
#   3. Two symmetric pegged diagonal timber knee-braces recessed inside posts/lintel with wooden dowels
#   4. Massive rough-hewn horizontal overhead lintel beam seated flush over post tops
#   5. Narrow overhanging two-slope wooden rain cap (flush gable ends, clinker planks, dense scorch cuts)

import math
import bmesh
from mathutils import Vector

# Calibrated Y centerline from ref/right.png (PORTAL_Y is -1.144)
FRAME_YC = PORTAL_Y + 0.008  # -1.136 m, centered on post, lintel, and ridge peak in right.png

# Post cross-section (inner face stays at |X| = POST_CX - 0.5*POST_W = 1.955 m for leaf joints)
POST_INNER_X = POST_CX - 0.5 * POST_W  # 1.955 m
POST_OUTER_X = 2.392                   # ref/front.png & ref/back.png outer face
POST_HALF_Y = 0.207                    # Y = -1.343..-0.929 (width 0.414 m, matches right.png & WING_Y0)

# Lintel beam extents (ref/front.png +-2.744, ref/right.png Y=-1.362..-0.911)
LINTEL_HX = LINTEL_HALF_X + 0.004      # 2.744 m
LINTEL_HY = 0.215                      # Y = -1.351..-0.921 (width 0.430 m, 8 mm clean reveal over posts)
LINTEL_TOP_Z = LINTEL_Z1 - 0.004       # 3.846 m

# Knee-brace 45-deg line equations measured on ref/front.png & ref/back.png
# Recessed cleanly INSIDE the 0.414 m posts and 0.430 m lintel (zero bulge in right.png)
BRACE_INNER_Z0 = 2.532                 # lower edge meets inner post face |X|=1.955
BRACE_OUTER_Z0 = 2.950                 # upper edge meets inner post face |X|=1.955
BRACE_MORTISE_POST_X = 2.135           # tenon seats 18 cm into post
BRACE_MORTISE_LINTEL_Z = 3.540         # tenon seats 13 cm into lintel
BRACE_HALF_Y = 0.120                   # 0.240 m thick in Y (recessed 87 mm inside posts, 95 mm inside lintel)
PEG_PROTRUDE = 0.018                   # wooden mortise dowels proud on front/back faces of braces
PEG_RADIUS = 0.024

# Rain cap dimensions measured on ref/right.png, ref/front.png & ref/back.png
# Flush gable ends: Course A, Course B, and ridge aligned within 10 mm
CAP_EAVE_HX = 2.878                    # outer X of lower overhanging eaves (total X ~ 5.76 m, -0.8%)
CAP_UPPER_HX = 2.868                   # aligned within 10 mm of Course A
CAP_RIDGE_HX = 2.870                   # aligned within 8 mm of Course A and 2 mm of Course B
CAP_EAVE_HY = 0.419                    # eaves span Y = -1.555..-0.717 (ref/right.png -1.558..-0.724)
CAP_PITCH_RAD = math.radians(35.6)     # measured slope on ref/right.png


def _add_loft_closed(bm, sections, side_mat=0, cap0_mat=1, cap1_mat=1, cap_dome=0.0, mark_cap_bevel=None):
    """Loft closed quad rings with triangle-fan end caps (zero ngons, watertight)."""
    loops = [[bm.verts.new(p) for p in sec] for sec in sections]
    n = len(sections[0])
    faces = []
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = side_mat
            faces.append(f)

    # Start cap
    c0 = sum((v.co for v in loops[0]), Vector()) / n
    c0_next = sum((v.co for v in loops[1]), Vector()) / n
    if cap_dome != 0.0:
        d0 = (c0 - c0_next).normalized()
        c0 = c0 + d0 * cap_dome
    vc0 = bm.verts.new(c0)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((loops[0][j], loops[0][i], vc0))
        f.material_index = cap0_mat
        faces.append(f)

    # End cap
    c1 = sum((v.co for v in loops[-1]), Vector()) / n
    c1_prev = sum((v.co for v in loops[-2]), Vector()) / n
    if cap_dome != 0.0:
        d1 = (c1 - c1_prev).normalized()
        c1 = c1 + d1 * cap_dome
    vc1 = bm.verts.new(c1)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((loops[-1][i], loops[-1][j], vc1))
        f.material_index = cap1_mat
        faces.append(f)

    if mark_cap_bevel is not None:
        for lp in (loops[0], loops[-1]):
            for i in range(n):
                j = (i + 1) % n
                e = bm.edges.get((lp[i], lp[j]))
                if e is not None:
                    e[mark_cap_bevel] = 1.0

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _hewn_rect_ring_12(cx, cy, hx, hy, ch=0.030, ch_lo=None, bulge=0.0025, jitter_fn=None):
    """12-vertex hand-hewn chamfered rectangle loop (CCW).
    `ch_lo`: optional tighter chamfer on the -v (-hy) side (e.g. lintel underside meeting post tops)."""
    cl = ch if ch_lo is None else ch_lo
    pts = [
        (-hx + cl, -hy - bulge * 0.4),
        (0.0, -hy - bulge),
        (hx - cl, -hy - bulge * 0.4),
        (hx + bulge * 0.4, -hy + cl),
        (hx + bulge, 0.0),
        (hx + bulge * 0.4, hy - ch),
        (hx - ch, hy + bulge * 0.4),
        (0.0, hy + bulge),
        (-hx + ch, hy + bulge * 0.4),
        (-hx - bulge * 0.4, hy - ch),
        (-hx - bulge, 0.0),
        (-hx - bulge * 0.4, -hy + cl),
    ]
    out = []
    for idx, (x, y) in enumerate(pts):
        if jitter_fn is not None:
            dx, dy = jitter_fn(idx, x, y)
            x += dx
            y += dy
        out.append((cx + x, cy + y))
    return out


def _add_split_stone(bm, center, radii, yaw=0.0, pitch=0.0, roll=0.0, seed=0, flat_ground=False, mat_index=0):
    """Angular hand-split fieldstone cobble built from a 10x4 quad-ring mesh with deterministic
    cleavage-plane flattening (broad crisp rock facets, watertight, zero ngons).
    When flat_ground=True, bottom pole and lowest ring seat flat on Z=0.000."""
    n_lon = 10
    cx, cy, cz = center
    rx, ry, rz = radii
    cyaw, syaw = math.cos(yaw), math.sin(yaw)
    cpit, spit = math.cos(pitch), math.sin(pitch)
    crol, srol = math.cos(roll), math.sin(roll)

    # Deterministic rock cleavage planes & ridge harmonics from seed
    p1 = (seed * 1.73 + 0.4) % (2.0 * math.pi)
    p2 = (seed * 2.91 + 1.1) % (2.0 * math.pi)
    p3 = (seed * 4.17 + 2.3) % (2.0 * math.pi)

    # 5 hand-split cleavage planes in normalized unit-stone space:
    # 1 slanted top fracture + 4 irregular side fracture facets
    planes = []
    # Top slanted cleavage facet
    t_az = p1
    t_tilt = 0.24 + 0.16 * (0.5 + 0.5 * math.sin(seed * 3.1))
    nt = Vector((math.sin(t_tilt) * math.cos(t_az), math.sin(t_tilt) * math.sin(t_az), math.cos(t_tilt))).normalized()
    planes.append((nt, 0.78 + 0.06 * math.cos(seed * 2.7)))
    # 4 angular side cleavage facets around perimeter
    for k in range(4):
        az = p2 + k * (0.5 * math.pi) + 0.28 * math.sin(seed * 1.9 + k * 2.3)
        el = 0.18 * math.sin(seed * 2.5 + k * 1.7)
        ns = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))).normalized()
        dist = 0.77 + 0.09 * (0.5 + 0.5 * math.cos(seed * 4.3 + k * 1.9))
        planes.append((ns, dist))

    def deform(u, v, w):
        ang = math.atan2(v, u)
        # Subtle irregular polygonal bulge before cleavage clipping
        rad = 1.0 + 0.09 * math.sin(2.0 * ang + p1) * (1.0 - 0.4 * w * w)
        rad += 0.065 * math.cos(3.0 * ang + p3) * (1.0 - 0.5 * abs(w))
        p = Vector((u * rad, v * rad, w))

        # Flatten against cleavage planes (keeps crisp weathered bevel on split ridges, never degenerate)
        for nrm, d in planes:
            ex = p.dot(nrm) - d
            if ex > 0.0:
                p = p - nrm * (ex * 0.76)

        x = p.x * rx
        y = p.y * ry
        z = p.z * rz

        y1 = y * crol - z * srol
        z1 = y * srol + z * crol
        x2 = x * cpit + z1 * spit
        z2 = -x * spit + z1 * cpit
        x3 = x2 * cyaw - y1 * syaw
        y3 = x2 * syaw + y1 * cyaw
        return Vector((cx + x3, cy + y3, cz + z2))

    lats = [-0.36 * math.pi, -0.06 * math.pi, 0.19 * math.pi, 0.39 * math.pi]
    rings = []
    for li, phi in enumerate(lats):
        cp, sp = math.cos(phi), math.sin(phi)
        ring_v = []
        for i in range(n_lon):
            th = 2.0 * math.pi * i / n_lon
            pt = deform(cp * math.cos(th), cp * math.sin(th), sp)
            if flat_ground:
                if li == 0:
                    pt.z = 0.0
                else:
                    pt.z = max(pt.z, 0.030 * li)
            else:
                pt.z = max(pt.z, 0.015)
            ring_v.append(bm.verts.new(pt))
        rings.append(ring_v)

    p_south = deform(0.0, 0.0, -1.0)
    p_south.z = 0.0 if flat_ground else max(p_south.z, 0.012)
    p_north = deform(0.0, 0.0, 1.0)
    v_south = bm.verts.new(p_south)
    v_north = bm.verts.new(p_north)

    faces = []
    for i in range(n_lon):
        j = (i + 1) % n_lon
        f = bm.faces.new((rings[0][j], rings[0][i], v_south))
        f.material_index = mat_index
        faces.append(f)
    for a, b in zip(rings, rings[1:]):
        for i in range(n_lon):
            j = (i + 1) % n_lon
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)
    for i in range(n_lon):
        j = (i + 1) % n_lon
        f = bm.faces.new((rings[-1][i], rings[-1][j], v_north))
        f.material_index = mat_index
        faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _build_stones(col):
    """Two distinct asymmetric mossy rough grey fieldstone base collars (Z=0.000..0.54 m).
    Left collar rear stays strictly Y <= -0.74 (and <= -0.88 above Z=0.24) so gate picket #1 clears cleanly."""
    bm = bmesh.new()

    # Tuple format in local post coords (dx_world relative to post center, dy relative to FRAME_YC):
    #   (dx, dy, cz, rx, ry, rz, yaw_deg, pitch_deg, roll_deg, flat_ground, seed)
    # LEFT POST COLLAR (around X = -POST_CX = -2.165; outward = -dx, inward = +dx):
    left_stones = [
        # Course 1 (ground-seated, flat on Z=0.000)
        # Broad front-left anchor boulder (reaches Y ~ -1.665)
        (-0.09, -0.340, 0.092, 0.235, 0.190, 0.125, 14, 4, -3, True, 11),
        # Front-inner blocky corner stone (reaches X ~ -1.78, Y ~ -1.60)
        (0.20, -0.255, 0.094, 0.205, 0.185, 0.128, -26, -3, 4, True, 17),
        # Heavy outer-front wedge boulder (reaches X ~ -2.665)
        (-0.330, -0.210, 0.112, 0.205, 0.190, 0.144, 28, 5, -4, True, 23),
        # Outer flank split boulder (reaches X ~ -2.665)
        (-0.330, 0.060, 0.110, 0.200, 0.205, 0.142, -12, -4, 3, True, 29),
        # Back-outer corner boulder (rear Y <= -0.75)
        (-0.245, 0.230, 0.094, 0.190, 0.175, 0.128, -36, 3, -3, True, 35),
        # Inner flank stone (reaches X ~ -1.78, Z ~ 0.21)
        (0.245, 0.005, 0.090, 0.165, 0.185, 0.118, 16, 2, -2, True, 41),
        # Back-inner low wedge (stays low under gate wing, Y <= -0.77)
        (0.19, 0.210, 0.078, 0.170, 0.160, 0.102, 31, -2, 3, True, 47),
        # Back-center low flat cobble (Y <= -0.75, strictly <= -0.74!)
        (-0.02, 0.240, 0.080, 0.210, 0.150, 0.105, 9, -2, -2, True, 53),

        # Course 2 (interlocked mid tier, Z = 0.18..0.42)
        # Front-left angular mid stone (reaches Y ~ -1.55)
        (-0.08, -0.285, 0.275, 0.195, 0.158, 0.118, -16, 5, -5, False, 59),
        # Front-right mid cobble (staggered seam over Course 1!)
        (0.14, -0.235, 0.260, 0.175, 0.150, 0.110, 22, -4, 4, False, 65),
        # Outer-front sturdy block (reaches X ~ -2.60)
        (-0.302, -0.140, 0.282, 0.180, 0.165, 0.124, -21, -5, 5, False, 71),
        # Outer-back mid block (reaches X ~ -2.60)
        (-0.288, 0.095, 0.278, 0.180, 0.170, 0.122, 17, 4, -4, False, 77),
        # Back-outer tucked block (Y <= -0.86)
        (-0.20, 0.160, 0.220, 0.160, 0.120, 0.095, -28, -3, 3, False, 83),
        # Inner flank mid cobble (reaches X ~ -1.88, Z ~ 0.34)
        (0.19, 0.030, 0.235, 0.145, 0.150, 0.102, -13, -3, 4, False, 89),
        # Back-center tucked chinking stone (clears wing Z >= 0.28, Y <= -0.89)
        (-0.01, 0.150, 0.192, 0.170, 0.110, 0.076, -6, 2, -2, False, 95),

        # Course 3 (asymmetric crown stones hugging outer & front faces, Z = 0.35..0.54)
        # Outer split crown boulder (covers front.png Z=0.44..0.54, X=-2.37..-2.55, inside post Y)
        (-0.285, -0.025, 0.456, 0.160, 0.150, 0.104, -11, -6, 4, False, 101),
        # Outer-front sloping shoulder stone
        (-0.205, -0.195, 0.386, 0.148, 0.140, 0.090, 24, 5, -5, False, 107),
        # Front-center upper flat capstone (matches right.png front dome Z=0.35..0.44)
        (0.03, -0.245, 0.382, 0.165, 0.135, 0.076, -14, -4, 3, False, 113),
    ]

    # RIGHT POST COLLAR (around X = +POST_CX = +2.165; outward = +dx, inward = -dx):
    # Deliberately different boulder breakdown, stone sizes, seam stagger, and cap silhouette!
    right_stones = [
        # Course 1 (ground-seated, flat on Z=0.000)
        # Two staggered front base stones instead of one wide central boulder
        (-0.13, -0.330, 0.090, 0.205, 0.185, 0.122, -19, 3, 4, True, 131),
        (0.15, -0.325, 0.094, 0.200, 0.190, 0.126, 15, -4, -3, True, 139),
        # Tall chunky outer corner stone (reaches X ~ +2.655)
        (0.322, -0.135, 0.114, 0.200, 0.205, 0.146, -22, 5, 3, True, 149),
        # Outer-rear blocky boulder (reaches X ~ +2.635)
        (0.308, 0.135, 0.104, 0.195, 0.195, 0.134, 19, -3, -4, True, 157),
        # Back-outer corner stone
        (0.18, 0.250, 0.090, 0.188, 0.168, 0.118, -29, 4, 2, True, 163),
        # Inner-front corner cobble (reaches X ~ +1.78)
        (-0.250, -0.170, 0.092, 0.165, 0.180, 0.120, 25, -3, -3, True, 173),
        # Inner-rear cobble (reaches X ~ +1.79)
        (-0.235, 0.090, 0.088, 0.162, 0.180, 0.114, -14, 2, 3, True, 181),
        # Back-inner stone
        (-0.11, 0.240, 0.082, 0.190, 0.160, 0.106, 12, -2, -2, True, 191),
        # Low rear mossy footing slab behind right post (open side with no gate wing;
        # keeps frame overall size.y ~ 1.015 m inside dims.py size.y = 1.06 +- 5%)
        (0.04, 0.360, 0.052, 0.182, 0.120, 0.070, -13, 2, -2, True, 199),

        # Course 2 (interlocked angular mid stones with totally different seam stagger!)
        # Broad centered front slab bridging the two lower front boulders
        (0.01, -0.280, 0.270, 0.215, 0.155, 0.114, 9, 4, -4, False, 211),
        # Front-outer angled block (reaches X ~ +2.57)
        (0.265, -0.205, 0.265, 0.170, 0.160, 0.118, 27, -5, 5, False, 223),
        # Outer-center tall split stone (reaches X ~ +2.58)
        (0.280, 0.025, 0.282, 0.172, 0.180, 0.126, -16, 4, -3, False, 229),
        # Back-outer angular stone
        (0.210, 0.190, 0.232, 0.160, 0.140, 0.100, 31, -4, 4, False, 239),
        # Front-inner wedged block
        (-0.200, -0.160, 0.240, 0.148, 0.145, 0.100, -24, 3, 4, False, 241),
        # Inner-rear cobble
        (-0.185, 0.070, 0.228, 0.142, 0.145, 0.095, 17, -3, -4, False, 251),
        # Back-center mid stone
        (0.01, 0.185, 0.200, 0.180, 0.130, 0.084, -11, 3, -2, False, 257),

        # Course 3 (asymmetric crown stones hugging outer & front faces)
        # Outer-rear split capstone (shifted slightly back compared to left post)
        (0.268, 0.040, 0.452, 0.156, 0.148, 0.100, 16, -6, -4, False, 263),
        # Outer-front upper cobble
        (0.222, -0.150, 0.402, 0.146, 0.138, 0.090, -19, 5, 5, False, 269),
        # Front-inner upper capstone
        (-0.07, -0.235, 0.372, 0.160, 0.134, 0.075, 13, -3, -3, False, 277),
    ]

    for px, spec in ((-POST_CX, left_stones), (POST_CX, right_stones)):
        for (dx, dy, cz, rx, ry, rz, yaw_d, pit_d, rol_d, fg, seed) in spec:
            _add_split_stone(
                bm,
                (px + dx, FRAME_YC + dy, cz),
                (rx, ry, rz),
                yaw=math.radians(yaw_d),
                pitch=math.radians(pit_d),
                roll=math.radians(rol_d),
                seed=seed,
                flat_ground=fg,
                mat_index=0,
            )

    o = obj_from_bm("FG_frame_stones", bm, col, [M("stone")])
    # 34 deg sharp threshold accentuates hand-split flat cleavage facets while rounding soft ridges
    finish_shading(o, angle_deg=34)
    uv_box(o, tile=1.0)
    return o


def _build_posts(col):
    """Two stout rough-hewn vertical timber gateposts (Z=0.000..POST_Z1=3.600) with dense lower
    horizontal rings at Z = 0.45, 0.65, 0.85, 1.05, 1.25 m for smooth moss vertex blending."""
    bm = bmesh.new()
    z_levels = [
        0.000, 0.24, 0.45, 0.65, 0.85, 1.05, 1.25,
        1.55, 1.95, 2.40, 2.85, 3.25, 3.44, POST_Z1,
    ]

    for side_idx, sx in enumerate((-1.0, 1.0)):
        base_cx = sx * 0.5 * (POST_INNER_X + POST_OUTER_X)
        base_hx = 0.5 * (POST_OUTER_X - POST_INNER_X)
        sections = []

        for z in z_levels:
            t = z / POST_Z1
            butt = max(0.0, 1.0 - z / 1.10) ** 1.7
            hx = base_hx + 0.007 * butt
            hy = POST_HALF_Y + 0.009 * butt

            # Keep inner face at |X| = 1.955 m; seat top cleanly into lintel underside (Z >= 3.41)
            cx = base_cx + sx * (0.007 * butt)
            cy = FRAME_YC - 0.006 * butt

            # Zero sway at ground and at lintel joint (Z >= 3.25) so post enters lintel flush
            top_fade = max(0.0, min(1.0, (3.35 - z) / 0.60))
            env = math.sin(math.pi * t) * top_fade
            sway_x = sx * 0.004 * env * math.sin(t * 2.2 * math.pi + side_idx * 1.3)
            sway_y = 0.0025 * env * math.cos(t * 1.9 * math.pi + side_idx * 2.1)

            def jitter(idx, x, y, _z=z, _t=t, _s=side_idx):
                ad = 0.003 * math.sin(_t * 7.0 + idx * 1.7 + _s * 2.5)
                groove = 0.0
                if idx in (1, 7) and 0.45 < _z < 2.85:
                    groove = -0.005 * math.sin(math.pi * (_z - 0.45) / 2.40) * (1.0 if idx == 1 else 0.7)
                if abs(x) >= abs(y):
                    dx, dy = math.copysign(ad, x), 0.0
                else:
                    dx, dy = 0.0, math.copysign(ad + groove, y)
                if _z < 0.01 or _z > 3.35:
                    dx *= 0.2
                    dy *= 0.2
                return dx, dy

            ring_xy = _hewn_rect_ring_12(
                cx + sway_x,
                cy + sway_y,
                hx,
                hy,
                ch=0.028,
                bulge=0.0025,
                jitter_fn=jitter,
            )
            sections.append([(x, y, z) for (x, y) in ring_xy])

        _add_loft_closed(bm, sections, side_mat=0, cap0_mat=1, cap1_mat=1)

    o = obj_from_bm("FG_frame_posts", bm, col, [M("log"), M("log_end")])
    add_bevel(o, width=0.008, segments=2, limit='ANGLE', angle_deg=50)
    finish_shading(o, angle_deg=42)
    uv_box(o, tile=1.0)
    return o


def _add_round_peg(bm, p0, p1, radius, segments=10, mat_index=1, bevel_layer=None):
    """Round wooden mortise dowel with subtly crowned whittled ends (zero ngons, zero coplanar)."""
    v0, v1 = Vector(p0), Vector(p1)
    ax = (v1 - v0).normalized()
    side = ax.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-6:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = side.cross(ax).normalized()

    sections = []
    for c in (v0, v1):
        sec = []
        for i in range(segments):
            th = 2.0 * math.pi * i / segments
            sec.append(tuple(c + (side * math.cos(th) + up * math.sin(th)) * radius))
        sections.append(sec)
    _add_loft_closed(
        bm,
        sections,
        side_mat=mat_index,
        cap0_mat=mat_index,
        cap1_mat=mat_index,
        cap_dome=0.004,
        mark_cap_bevel=bevel_layer,
    )


def _build_braces(col):
    """Two symmetric pegged 45-deg diagonal timber knee-braces (~0.24 m thick in Y, mortised cleanly
    inside posts and lintel) with protruding round wooden dowels on front & back brace faces."""
    bm = bmesh.new()
    bw = bm.edges.layers.float.new("bevel_weight_edge")
    hy = BRACE_HALF_Y  # 0.120 m -> 0.240 m total Y thickness
    ch_y = 0.016

    for side_idx, sx in enumerate((-1.0, 1.0)):
        x_post_m = BRACE_MORTISE_POST_X
        dx_post = x_post_m - POST_INNER_X
        z_in_post = BRACE_INNER_Z0 - dx_post
        z_out_post = BRACE_OUTER_Z0 - dx_post

        x_in_lintel_bot = POST_INNER_X - (LINTEL_Z0 - BRACE_INNER_Z0)
        x_out_lintel_bot = POST_INNER_X - (LINTEL_Z0 - BRACE_OUTER_Z0)

        x_in_lintel_top = POST_INNER_X - (BRACE_MORTISE_LINTEL_Z - BRACE_INNER_Z0)
        x_out_lintel_top = POST_INNER_X - (BRACE_MORTISE_LINTEL_Z - BRACE_OUTER_Z0)

        spans = [
            ((x_post_m, z_in_post), (x_post_m, z_out_post)),
            ((POST_INNER_X, BRACE_INNER_Z0), (POST_INNER_X, BRACE_OUTER_Z0)),
            ((1.65, BRACE_INNER_Z0 + (POST_INNER_X - 1.65)), (1.84, BRACE_OUTER_Z0 + (POST_INNER_X - 1.84))),
            ((1.37, BRACE_INNER_Z0 + (POST_INNER_X - 1.37)), (1.66, BRACE_OUTER_Z0 + (POST_INNER_X - 1.66))),
            ((x_in_lintel_bot, LINTEL_Z0), (x_out_lintel_bot, LINTEL_Z0)),
            ((x_in_lintel_top, BRACE_MORTISE_LINTEL_Z), (x_out_lintel_top, BRACE_MORTISE_LINTEL_Z)),
        ]

        sections = []
        for si, ((xb, zb), (xt, zt)) in enumerate(spans):
            rip = 0.002 * math.sin(si * 1.5 + side_idx * 2.0)
            pb = Vector((sx * xb, 0.0, zb))
            pt = Vector((sx * xt, 0.0, zt))
            v_bt = pt - pb
            t_ch = 0.070
            p_b_in = pb + v_bt * t_ch
            p_t_in = pt - v_bt * t_ch

            pts_8 = [
                (p_b_in.x, FRAME_YC - hy - rip, p_b_in.z),
                (pb.x, FRAME_YC - hy + ch_y, pb.z),
                (pb.x, FRAME_YC + hy - ch_y, pb.z),
                (p_b_in.x, FRAME_YC + hy + rip, p_b_in.z),
                (p_t_in.x, FRAME_YC + hy + rip, p_t_in.z),
                (pt.x, FRAME_YC + hy - ch_y, pt.z),
                (pt.x, FRAME_YC - hy + ch_y, pt.z),
                (p_t_in.x, FRAME_YC - hy - rip, p_t_in.z),
            ]
            if sx < 0.0:
                pts_8 = list(reversed(pts_8))
            sections.append(pts_8)

        _add_loft_closed(bm, sections, side_mat=0, cap0_mat=0, cap1_mat=0, mark_cap_bevel=bw)

        # Round wooden mortise dowels projecting cleanly on front & back faces of the braces
        # (well inside post Y envelope +-0.207 so zero protrusion in right.png)
        y0 = FRAME_YC - hy - PEG_PROTRUDE
        y1 = FRAME_YC + hy + PEG_PROTRUDE
        _add_round_peg(bm, (sx * 1.875, y0, 2.815), (sx * 1.875, y1, 2.815), PEG_RADIUS, segments=10, mat_index=1, bevel_layer=bw)
        _add_round_peg(bm, (sx * 1.375, y0, 3.320), (sx * 1.375, y1, 3.320), PEG_RADIUS, segments=10, mat_index=1, bevel_layer=bw)

    o = obj_from_bm("FG_frame_braces", bm, col, [M("timber"), M("log_end")])
    add_bevel(o, width=0.005, segments=2, limit='WEIGHT')
    finish_shading(o, angle_deg=42)
    uv_box(o, tile=1.0)
    return o


def _build_lintel(col):
    """Massive rough-hewn horizontal overhead lintel beam (X=-2.744..+2.744, Z=3.410..3.846).
    Tight bottom chamfer (10 mm) aligns cleanly over post tops (Y=-1.343..-0.929) without a corner notch."""
    bm = bmesh.new()
    hy = LINTEL_HY

    xs = [
        -LINTEL_HX, -2.71, -2.63, -2.30, -1.75, -1.10, -0.40,
        0.40, 0.85, 1.20, 1.55, 1.90, 2.25, 2.55, 2.66, 2.715, LINTEL_HX,
    ]
    sections = []

    for x in xs:
        ax = abs(x)
        end_t = max(0.0, (ax - 2.63) / (LINTEL_HX - 2.63))
        bot_lift = 0.034 * (end_t ** 1.6)
        top_drop = 0.006 * (end_t ** 1.5)
        y_taper = 0.009 * (end_t ** 1.5)

        z0 = LINTEL_Z0 + 0.006 + bot_lift
        z1 = LINTEL_TOP_Z - top_drop
        loc_zc = 0.5 * (z0 + z1)
        loc_hz = 0.5 * (z1 - z0)
        loc_hy = hy - y_taper

        def jitter(idx, u, v, _x=x):
            ad = 0.0025 * math.sin(_x * 2.0 + idx * 1.3)
            crack = 0.0
            if idx in (4, 10) and abs(_x) > 1.75:
                crack = -0.006 * min(1.0, (abs(_x) - 1.75) / 0.9)
            if abs(u) >= abs(v):
                return math.copysign(ad + crack, u), 0.0
            dv = math.copysign(ad, v)
            if v < 0.0 and dv < 0.0:
                dv = 0.0
            return 0.0, dv

        # Tight bottom chamfer (ch_lo=0.010) so lintel flat underside spans Y = FRAME_YC +- 0.205,
        # seating smoothly over post tops (+-0.207) with a crisp 8 mm side reveal and zero notch!
        ring_yz = _hewn_rect_ring_12(
            FRAME_YC,
            loc_zc,
            loc_hy,
            loc_hz,
            ch=0.028,
            ch_lo=0.010,
            bulge=0.0025,
            jitter_fn=jitter,
        )
        sections.append([(x, y, z) for (y, z) in ring_yz])

    _add_loft_closed(bm, sections, side_mat=0, cap0_mat=1, cap1_mat=1)

    o = obj_from_bm("FG_frame_lintel", bm, col, [M("log"), M("log_end")])
    add_bevel(o, width=0.008, segments=2, limit='ANGLE', angle_deg=55)
    finish_shading(o, angle_deg=42)
    uv_box(o, tile=1.0)
    return o


def _build_rain_cap(col):
    """Narrow overhanging two-slope wooden rain cap:
      - Flush gable ends (Course A, Course B, ridge cap aligned within 8 mm)
      - Dense X cuts across X = +0.8..+2.6 m (spacing ~0.35 m) on all courses for crisp fire scorch & moss
      - Two clinker-lapped plank courses with rustic eave chips + heavy pentagonal ridge cap beam
    """
    bm = bmesh.new()

    slope = math.tan(CAP_PITCH_RAD)
    ct = math.cos(CAP_PITCH_RAD)
    st = math.sin(CAP_PITCH_RAD)
    eave_z_top = 3.826

    def roof_top_z(d_abs):
        return eave_z_top + (CAP_EAVE_HY - d_abs) * slope

    def ridge_settle(x):
        s = (x + CAP_RIDGE_HX) / (2.0 * CAP_RIDGE_HX)
        s = max(0.0, min(1.0, s))
        return -0.024 * (s ** 0.52)

    # 1. Triangular gable support core seated solidly on lintel top (X=-2.73..+2.73)
    core_hy = LINTEL_HY - 0.010
    core_z_eave = roof_top_z(core_hy) - 0.028
    core_z_peak = roof_top_z(0.06) - 0.008
    core_secs = []
    for x in (-LINTEL_HX + 0.012, 0.0, LINTEL_HX - 0.012):
        dz = ridge_settle(x) * 0.45
        core_secs.append([
            (x, FRAME_YC - core_hy, LINTEL_TOP_Z - 0.020),
            (x, FRAME_YC + core_hy, LINTEL_TOP_Z - 0.020),
            (x, FRAME_YC + core_hy, core_z_eave + dz),
            (x, FRAME_YC + 0.072, core_z_peak + dz),
            (x, FRAME_YC - 0.072, core_z_peak + dz),
            (x, FRAME_YC - core_hy, core_z_eave + dz),
        ])
    _add_loft_closed(bm, core_secs, side_mat=1, cap0_mat=1, cap1_mat=1)

    # 2. Under-eave end support cleats tucked neatly under overhanging roof boards (zero coplanar)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            d0, d1 = 0.14, 0.315
            t_cleat = 0.034
            cleat_secs = []
            for x in (sx * 2.64, sx * 2.830):
                dz = ridge_settle(x) * 0.45
                z_hi0 = roof_top_z(d0) - 0.024 + dz
                z_hi1 = roof_top_z(d1) - 0.024 + dz
                ring_c = [
                    (x, FRAME_YC + sy * d0, z_hi0),
                    (x, FRAME_YC + sy * d1, z_hi1),
                    (x, FRAME_YC + sy * (d1 - st * t_cleat), z_hi1 - ct * t_cleat),
                    (x, FRAME_YC + sy * (d0 - st * t_cleat), z_hi0 - ct * t_cleat),
                ]
                if sx * sy < 0.0:
                    ring_c = list(reversed(ring_c))
                cleat_secs.append(ring_c)
            _add_loft_closed(bm, cleat_secs, side_mat=1, cap0_mat=1, cap1_mat=1)

    # 3. Sloped wooden rain-cap planks with dense X cuts across X=+0.8..+2.6 m (spacing <= 0.35 m)
    xs_a = [
        -CAP_EAVE_HX, -2.74, -2.55, -2.15, -1.68, -1.20, -1.13, -1.08, -1.03, -0.95,
        -0.45, 0.00, 0.45, 0.80, 1.15, 1.50, 1.72, 1.85, 1.98, 2.20, 2.55, 2.74, CAP_EAVE_HX,
    ]
    xs_b = [
        -CAP_UPPER_HX, -2.55, -2.00, -1.35, -0.70, 0.00,
        0.45, 0.80, 1.15, 1.50, 1.85, 2.20, 2.55, CAP_UPPER_HX,
    ]

    for sy in (-1.0, 1.0):
        # Course A (lower eave plank): square-cut thick eave tip drops to Z~3.776 matching right.png;
        # subtle bevelled thinning at extreme overhanging ends (|X|>2.74) matches front/back eave line
        thick_a = 0.056
        secs_a = []
        for x in xs_a:
            notch = 0.0
            dv = abs(x - (-1.08))
            if dv < 0.080:
                notch = max(notch, 0.046 * (1.0 - dv / 0.080))
            dg = abs(x - 1.85)
            if dg < 0.25:
                notch = max(notch, 0.028 * math.cos(0.5 * math.pi * dg / 0.25) ** 1.3)

            end_thin = max(0.0, (abs(x) - 2.74) / (CAP_EAVE_HX - 2.74))
            loc_thick_a = thick_a - 0.022 * end_thin
            dz = ridge_settle(x) * 0.45 + 0.003 * math.sin(x * 1.6 + sy * 1.2)
            d_out = CAP_EAVE_HY - notch
            d_in = 0.200
            z_out_top = roof_top_z(d_out) + dz
            z_in_top = roof_top_z(d_in) + dz
            # Subtle 10 mm end taper from outer eave to upper edge (flush with Course B)
            x_in = x * (CAP_UPPER_HX / CAP_EAVE_HX)

            ring_a = [
                (x_in, FRAME_YC + sy * d_in, z_in_top),
                (x, FRAME_YC + sy * d_out, z_out_top),
                (x, FRAME_YC + sy * (d_out - st * loc_thick_a), z_out_top - ct * loc_thick_a),
                (x_in, FRAME_YC + sy * (d_in - st * loc_thick_a), z_in_top - ct * loc_thick_a),
            ]
            if sy < 0.0:
                ring_a = list(reversed(ring_a))
            secs_a.append(ring_a)
        _add_loft_closed(bm, secs_a, side_mat=0, cap0_mat=0, cap1_mat=0)

        # Course B (upper lapped plank): flush gable ends within 8 mm of Course A & ridge cap
        thick_b = 0.048
        lap_lift = 0.011
        secs_b = []
        for x in xs_b:
            dz = ridge_settle(x) * 0.65 + 0.002 * math.cos(x * 1.4 - sy * 0.9)
            d_out = 0.246
            d_in = 0.068
            z_out_top = roof_top_z(d_out) + lap_lift + dz
            z_in_top = roof_top_z(d_in) + lap_lift * 0.65 + dz

            ring_b = [
                (x, FRAME_YC + sy * d_in, z_in_top),
                (x, FRAME_YC + sy * d_out, z_out_top),
                (x, FRAME_YC + sy * (d_out - st * thick_b), z_out_top - ct * thick_b),
                (x, FRAME_YC + sy * (d_in - st * thick_b), z_in_top - ct * thick_b),
            ]
            if sy < 0.0:
                ring_b = list(reversed(ring_b))
            secs_b.append(ring_b)
        _add_loft_closed(bm, secs_b, side_mat=0, cap0_mat=0, cap1_mat=0)

    # 4. Heavy pentagonal ridge cap beam (охлупень) peaking at Z=CAP_PEAK_Z=4.210, flush gable ends
    ridge_xs = [
        -CAP_RIDGE_HX, -2.55, -1.90, -1.15, -0.35, 0.45,
        0.80, 1.15, 1.50, 1.85, 2.20, 2.55, CAP_RIDGE_HX,
    ]
    ridge_secs = []
    for x in ridge_xs:
        end_t = max(0.0, (abs(x) - 2.55) / (CAP_RIDGE_HX - 2.55))
        x_peak = x * (1.0 - 0.003 * end_t)
        dz = ridge_settle(x)
        ry_w = 0.103
        ry_crest = 0.018
        ridge_secs.append([
            (x, FRAME_YC - ry_w, 4.052 + dz),
            (x, FRAME_YC + ry_w, 4.052 + dz),
            (x, FRAME_YC + ry_w, 4.140 + dz),
            (x_peak, FRAME_YC + ry_crest, CAP_PEAK_Z + dz),
            (x_peak, FRAME_YC - ry_crest, CAP_PEAK_Z + dz),
            (x, FRAME_YC - ry_w, 4.140 + dz),
        ])
    _add_loft_closed(bm, ridge_secs, side_mat=1, cap0_mat=1, cap1_mat=1)

    o = obj_from_bm("FG_frame_cap", bm, col, [M("plank"), M("timber")])
    add_bevel(o, width=0.005, segments=2, limit='ANGLE', angle_deg=45)
    finish_shading(o, angle_deg=40)
    uv_box(o, tile=1.0)
    return o


def build(sc, col):
    _build_stones(col)
    _build_posts(col)
    _build_braces(col)
    _build_lintel(col)
    _build_rain_cap(col)
