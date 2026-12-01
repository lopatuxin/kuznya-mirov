# Grip of the palitsa: taut overlapping diagonal helical leather wrap (BP_grip_wrap)
# and hand-forged domed iron butt end-cap (BP_butt_cap).
# Shared landmarks come from dims.py (loaded into globals by build_part).

import math
import bmesh

# Helical leather wrap parameters (measured against ref/front.png and dims.py)
WRAP_Z0 = GRIP_Z0        # bottom collar rim (0.0545 m)
WRAP_Z1 = GRIP_Z1        # top collar rim (0.2110 m)
WRAP_TURNS = 8.0         # 1 bottom collar + 6 diagonal helical turns + 1 top collar
WRAP_SEG_PER_TURN = 24   # 24 segments per 360 deg (chord sagitta < 0.17 mm, smooth round collars)
WRAP_MIN_W = 0.0065      # clean start/end tail width (avoids pinched lump)
WRAP_EMBED = 0.0018      # inner wall at r=0.0162..0.0176 m (encloses recessed wood core cleanly)
WRAP_LIP_PROUD = 0.00022 # taut flat leather lower edge (+0.22 mm)
WRAP_CROWN = 0.00012     # near-flat taut leather upper face (+0.12 mm)
WRAP_TUCK_IN = 0.00028   # narrow overlap tuck (-0.28 mm -> 0.50 mm total overlap step)
WRAP_END_TUCK = 0.00055  # gentle radial tuck of start/end tail beneath adjacent collar
WRAP_PHASE = math.pi / 2 # start/end tail seam placed cleanly on the back (+Y)

# Measured outer envelope radius along Z (z_m, r_m) from ref/front.png mask
WRAP_OUTER_PROFILE = [
    (0.052, 0.0203),
    (0.058, 0.0205),
    (0.070, 0.0203),
    (0.082, 0.0195),
    (0.098, 0.0191),
    (0.120, 0.0192),
    (0.142, 0.0194),
    (0.162, 0.0202),
    (0.180, 0.0209),
    (0.194, 0.0215),
    (0.204, 0.0216),
    (0.211, 0.0214),
]

# Butt iron end-cap profile (r_m, z_m): closed at bottom and top poles (zero ngons).
# Lowest point cleanly on Z = 0.000 m; top embedded ~3 mm into oak pommel (starts at 0.009 m).
BUTT_CAP_SEGMENTS = 24
BUTT_CAP_PROFILE = [
    (0.0000, BUTT_CAP_Z0),
    (0.0105, BUTT_CAP_Z0 + 0.0006),
    (0.0165, BUTT_CAP_Z0 + 0.0018),
    (0.0196, BUTT_CAP_Z0 + 0.0033),
    (BUTT_CAP_R, BUTT_CAP_Z0 + 0.0046),
    (BUTT_CAP_R, BUTT_CAP_Z0 + 0.0076),
    (0.0172, BUTT_CAP_Z1 + 0.0010),
    (0.0000, BUTT_CAP_Z1 + 0.0010),
]


def _interp_profile(profile, z):
    if z <= profile[0][0]:
        return profile[0][1]
    if z >= profile[-1][0]:
        return profile[-1][1]
    for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return r0 + (r1 - r0) * t
    return profile[-1][1]


def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0))) if edge1 > edge0 else 0.0
    return t * t * (3.0 - 2.0 * t)


def _smooth_max(a, b, k):
    h = max(0.0, k - abs(a - b)) / k
    return max(a, b) + h * h * k * 0.25


def _smooth_min(a, b, k):
    return -_smooth_max(-a, -b, k)


def _build_grip_wrap(col):
    bm = bmesh.new()
    steps = int(round(WRAP_TURNS * WRAP_SEG_PER_TURN))
    pitch = (WRAP_Z1 - WRAP_Z0) / (WRAP_TURNS - 1.0)

    # 6-vertex taut leather strap cross-section per helical station:
    # 2 inner wall vertices buried inside wood core (r = 0.0162..0.0176 m) + 4 outer flat-taut
    # overlapping strap vertices with a crisp ~0.5 mm shingled overlap ledge between turns.
    loops = []
    for k in range(steps + 1):
        u = WRAP_TURNS * k / steps
        # Negative angle progression -> on front (-Y), diagonal turns slope down from -X to +X.
        theta = WRAP_PHASE - 2.0 * math.pi * u
        ct, st = math.cos(theta), math.sin(theta)

        # C1-smoothly clamped helical edges give flush horizontal bottom/top collars all 360 deg
        # without hard corner kinks where the collars transition into the diagonal spiral.
        z_lo_raw = WRAP_Z0 + (u - 1.0) * pitch
        z_hi_raw = WRAP_Z0 + u * pitch
        z_lo = min(WRAP_Z1 - WRAP_MIN_W, _smooth_max(WRAP_Z0, z_lo_raw, 0.0022))
        z_hi = max(WRAP_Z0 + WRAP_MIN_W, _smooth_min(WRAP_Z1, z_hi_raw, 0.0022))
        w = z_hi - z_lo

        # Long smooth feather at start and end tails so they seat flush under adjacent collar.
        end_tuck = 0.0
        if u < 0.45:
            end_tuck = WRAP_END_TUCK * (1.0 - _smoothstep(0.0, 0.45, u))
        elif u > WRAP_TURNS - 0.45:
            end_tuck = WRAP_END_TUCK * _smoothstep(WRAP_TURNS - 0.45, WRAP_TURNS, u)

        top_collar = _smoothstep(WRAP_TURNS - 1.15, WRAP_TURNS - 0.85, u)
        bot_collar = 1.0 - _smoothstep(0.85, 1.15, u)
        overhang = 0.00022 * (1.0 - bot_collar) * (1.0 - 0.6 * _smoothstep(WRAP_TURNS - 0.4, WRAP_TURNS, u))

        def pt(z_val, r_offset, is_inner=False):
            r_wood = _interp_profile(WOOD_PROFILE, z_val)
            if is_inner:
                r = r_wood - WRAP_EMBED
            else:
                r_env = _interp_profile(WRAP_OUTER_PROFILE, z_val)
                r = r_env + r_offset - end_tuck
            return bm.verts.new((r * ct, r * st, z_val))

        # v0: bottom inner (inside wood core, flush with bottom collar plane)
        # v1: bottom outer bevel underside (crisp narrow shadow step)
        # v2: lower proud edge of flat taut leather strap (only 8% up the strap -> no sausage belly)
        # v3: upper-mid edge of flat taut leather strap (74% of strap width stays crisp & flat)
        # v4: narrow tucked upper bevel edge (tucks cleanly under next overlapping turn)
        # v5: top inner (inside wood core, flush with top collar plane)
        v0 = pt(z_lo + 0.02 * w * (1.0 - bot_collar), 0.0, is_inner=True)
        v1 = pt(z_lo + 0.00020 * bot_collar - overhang, -0.00012)
        v2 = pt(z_lo + 0.09 * w, WRAP_LIP_PROUD)
        v3 = pt(z_hi - 0.16 * w, WRAP_CROWN)
        v4_r_off = -WRAP_TUCK_IN * (1.0 - top_collar) - 0.00025 * top_collar
        v4 = pt(z_hi - 0.02 * w * (1.0 - top_collar) - 0.00030 * top_collar, v4_r_off)
        v5 = pt(z_hi - 0.02 * w * (1.0 - top_collar), 0.0, is_inner=True)
        loops.append([v0, v1, v2, v3, v4, v5])

    n = 6
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))

    # Clean 4-triangle fan end caps from v0 -> zero ngons even after 1-seg weighted bevel.
    s0 = loops[0]
    for i in (4, 3, 2, 1):
        bm.faces.new((s0[0], s0[i + 1], s0[i]))

    s1 = loops[-1]
    for i in (1, 2, 3, 4):
        bm.faces.new((s1[0], s1[i], s1[i + 1]))

    # Bevel weight along the crisp lower leather overlap edge (v2) only -> subtle chamfer, 0 ngons.
    bw = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    bm.edges.ensure_lookup_table()
    for a, b in zip(loops, loops[1:]):
        e = bm.edges.get((a[2], b[2]))
        if e is not None:
            e[bw] = 1.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BP_grip_wrap", bm, col, materials=[M("leather")])
    add_bevel(obj, width=0.00025, segments=1, limit='WEIGHT')
    finish_shading(obj, angle_deg=45)
    return obj


def _build_butt_cap(col):
    bm = revolve(BUTT_CAP_PROFILE, segments=BUTT_CAP_SEGMENTS)
    obj = obj_from_bm("BP_butt_cap", bm, col, materials=[M("iron")])
    add_bevel(obj, width=0.0006, segments=2, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def build(sc, col):
    _build_grip_wrap(col)
    _build_butt_cap(col)
