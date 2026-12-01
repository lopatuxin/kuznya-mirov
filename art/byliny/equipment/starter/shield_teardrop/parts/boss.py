# Forged iron shield boss: curved circular flange conforming to SHIELD_Y(x),
# organic forged collar fillet, hand-hammered hemispherical dome (32x12), and 8 chunky domed rivets.

FLANGE_EMBED = 0.0040
FLANGE_PROUD = 0.0035
FLANGE_TAPER = 0.0012
NECK_H = 0.0025
COLLAR_FILLET_W = 0.0045
HAMMER_AMP = 0.00055
BODY_SEGMENTS = 32
DOME_RINGS = 12

RIVET_RING_R = 0.5 * (BOSS_DOME_R + BOSS_FLANGE_R)
RIVET_R = 0.0056
RIVET_H = 0.0044
RIVET_EMBED = 0.0018
RIVET_COLLAR_H = 0.0006
RIVET_SEGMENTS = 8
RIVET_RINGS = 3


def _shield_normal(x):
    x_clamped = max(-R_CURVE * 0.9, min(R_CURVE * 0.9, x))
    nx = x_clamped / R_CURVE
    ny = -math.sqrt(R_CURVE * R_CURVE - x_clamped * x_clamped) / R_CURVE
    return Vector((nx, ny, 0.0)).normalized()


def _boss_point(r, theta, h):
    x = r * math.cos(theta)
    z = BOSS_Z + r * math.sin(theta)
    y = SHIELD_Y(x) - h
    return (x, y, z)


def _hammer_peen(theta, phi):
    """Low-amplitude (~0.4-0.6 mm) C-inf smooth hand-forged hammer-peen undulation on the dome."""
    rn = math.cos(phi)
    ux = rn * math.cos(theta)
    uz = rn * math.sin(theta)
    env = math.sin(phi) ** 1.3
    raw = (
        0.42 * math.sin(7.3 * ux + 4.1 * uz + 0.6)
        + 0.34 * math.cos(5.8 * ux - 8.4 * uz + 1.8)
        + 0.24 * math.sin(11.2 * ux + 9.7 * uz + 2.5)
        + 0.18 * math.cos(13.5 * ux - 6.3 * uz + 0.3)
    )
    return HAMMER_AMP * env * raw


def _build_body_bm():
    bm = bmesh.new()
    bw_layer = bm.edges.layers.float.new("bevel_weight_edge")

    # Profile (r, h, bevel_weight, phi_or_none) from back center pole -> curved back face
    # -> outer rim -> gently tapered forged flange -> organic concave forged collar fillet
    # -> 12-ring hammered hemispherical dome -> apex pole.
    # Positive h = forward (-Y) proud of SHIELD_Y(x); negative h = embedded (+Y) inside planks.
    flange_rivet_h = FLANGE_PROUD + 0.5 * FLANGE_TAPER
    flange_neck_h = FLANGE_PROUD + FLANGE_TAPER
    neck_top_h = flange_neck_h + NECK_H
    dome_cap_h = BOSS_DOME_H - NECK_H - FLANGE_TAPER
    taper_slope = FLANGE_TAPER / (BOSS_FLANGE_R - BOSS_DOME_R)

    profile = [
        (0.0, -FLANGE_EMBED, 0.0, None),
        (0.027, -FLANGE_EMBED, 0.0, None),
        (BOSS_DOME_R, -FLANGE_EMBED, 0.0, None),
        (BOSS_FLANGE_R, -FLANGE_EMBED, 0.0, None),
        (BOSS_FLANGE_R, FLANGE_PROUD, 1.0, None),
        (RIVET_RING_R, flange_rivet_h, 0.0, None),
        (BOSS_DOME_R + COLLAR_FILLET_W, flange_neck_h - COLLAR_FILLET_W * taper_slope, 0.0, None),
        (BOSS_DOME_R + 0.0020, flange_neck_h + 0.0005, 0.0, None),
        (BOSS_DOME_R + 0.0005, flange_neck_h + 0.0015, 0.0, None),
        (BOSS_DOME_R, neck_top_h, 0.0, None),
    ]

    for k in range(1, DOME_RINGS):
        phi = (math.pi * 0.5) * (k / DOME_RINGS)
        r = BOSS_DOME_R * math.cos(phi)
        h = neck_top_h + dome_cap_h * math.sin(phi)
        profile.append((r, h, 0.0, phi))

    profile.append((0.0, FLANGE_PROUD + BOSS_DOME_H, 0.0, None))

    angles = [2.0 * math.pi * i / BODY_SEGMENTS for i in range(BODY_SEGMENTS)]
    back_pole = bm.verts.new(_boss_point(0.0, 0.0, profile[0][1]))
    apex_h = profile[-1][1] + _hammer_peen(0.0, math.pi * 0.5)
    front_pole = bm.verts.new(_boss_point(0.0, 0.0, apex_h))

    rings = []
    for r, h, _, phi in profile[1:-1]:
        ring_verts = []
        for th in angles:
            if phi is not None:
                d = _hammer_peen(th, phi)
                rr = max(0.0005, r + d * math.cos(phi))
                hh = h + d * math.sin(phi)
            else:
                rr, hh = r, h
            ring_verts.append(bm.verts.new(_boss_point(rr, th, hh)))
        rings.append(ring_verts)

    for i in range(BODY_SEGMENTS):
        j = (i + 1) % BODY_SEGMENTS
        bm.faces.new((back_pole, rings[0][j], rings[0][i]))

    for ring_a, ring_b in zip(rings, rings[1:]):
        for i in range(BODY_SEGMENTS):
            j = (i + 1) % BODY_SEGMENTS
            bm.faces.new((ring_a[i], ring_a[j], ring_b[j], ring_b[i]))

    last_ring = rings[-1]
    for i in range(BODY_SEGMENTS):
        j = (i + 1) % BODY_SEGMENTS
        bm.faces.new((last_ring[i], last_ring[j], front_pole))

    bm.edges.ensure_lookup_table()
    for ring_verts, (_, _, weight, _) in zip(rings, profile[1:-1]):
        if weight <= 0.0:
            continue
        for i in range(BODY_SEGMENTS):
            j = (i + 1) % BODY_SEGMENTS
            edge = bm.edges.get((ring_verts[i], ring_verts[j]))
            if edge is not None:
                edge[bw_layer] = weight

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _add_rivet(bm, theta):
    cx = RIVET_RING_R * math.cos(theta)
    cz = BOSS_Z + RIVET_RING_R * math.sin(theta)
    origin = Vector((cx, SHIELD_Y(cx) - (FLANGE_PROUD + 0.5 * FLANGE_TAPER), cz))

    n = _shield_normal(cx)
    u = Vector((-n.y, n.x, 0.0)).normalized()
    v = Vector((0.0, 0.0, 1.0))

    profile = [
        (0.0, -RIVET_EMBED),
        (RIVET_R, -RIVET_EMBED),
        (RIVET_R, RIVET_COLLAR_H),
    ]
    dome_h = RIVET_H - RIVET_COLLAR_H
    for k in range(1, RIVET_RINGS):
        phi = (math.pi * 0.5) * (k / RIVET_RINGS)
        r = RIVET_R * math.cos(phi)
        h = RIVET_COLLAR_H + dome_h * math.sin(phi)
        profile.append((r, h))
    profile.append((0.0, RIVET_H))

    angles = [2.0 * math.pi * i / RIVET_SEGMENTS for i in range(RIVET_SEGMENTS)]

    def pt(r, ang, h):
        return origin + u * (r * math.cos(ang)) + v * (r * math.sin(ang)) + n * h

    back_pole = bm.verts.new(origin + n * profile[0][1])
    front_pole = bm.verts.new(origin + n * profile[-1][1])
    rings = [
        [bm.verts.new(pt(r, ang, h)) for ang in angles]
        for r, h in profile[1:-1]
    ]

    faces = []
    for i in range(RIVET_SEGMENTS):
        j = (i + 1) % RIVET_SEGMENTS
        faces.append(bm.faces.new((back_pole, rings[0][j], rings[0][i])))

    for ring_a, ring_b in zip(rings, rings[1:]):
        for i in range(RIVET_SEGMENTS):
            j = (i + 1) % RIVET_SEGMENTS
            faces.append(bm.faces.new((ring_a[i], ring_a[j], ring_b[j], ring_b[i])))

    last_ring = rings[-1]
    for i in range(RIVET_SEGMENTS):
        j = (i + 1) % RIVET_SEGMENTS
        faces.append(bm.faces.new((last_ring[i], last_ring[j], front_pole)))

    bmesh.ops.recalc_face_normals(bm, faces=faces)


def _build_rivets_bm():
    bm = bmesh.new()
    for k in range(BOSS_RIVETS):
        theta = 2.0 * math.pi * k / BOSS_RIVETS
        _add_rivet(bm, theta)
    return bm


def build(sc, col):
    iron_mat = [M("iron")]

    body = obj_from_bm("BS_boss_body", _build_body_bm(), col, iron_mat)
    add_bevel(body, width=0.0015, segments=2, limit="WEIGHT")
    finish_shading(body, angle_deg=35)

    rivets = obj_from_bm("BS_boss_rivets", _build_rivets_bm(), col, iron_mat)
    finish_shading(rivets, angle_deg=50)
