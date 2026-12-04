# Deck superstructure of the Byliny wooden road bridge ("Заросший тракт"):
# - 7 longitudinal round stringer logs (Z=1.760..2.011 m) with Y-subdivisions for AO
#   and crisp 5 mm log_end chamfered tips (zero pinched bark collar)
# - 5 cantilevered transverse outrigger cross-bearers at POST_YS (Z=2.005..2.105 m
#   over stringers, downward underside corbel flare down to Z=1.975 m strictly outside
#   |X| > 3.92 m) + 12 intermediate transverse cross-bearers (X=-4.25..+4.25 m,
#   Z=2.005..2.105 m, spaced ~0.95 m including Y=+-7.65 m under thresholds)
# - 56 rough-hewn top-chamfered oak deck planks (Z=2.100..2.225 m, 12.5 cm thick,
#   +-4 mm rustic height jitter, 8-9 mm gaps) + 2 beveled approach threshold timbers
#   (slope < 22 deg down to Z=2.150 m at Y=+-8.00 m), all subdivided along X at 17
#   key roadway/curb/post stations for worn wagon wheel tracks and Cycles contact AO.

import math
import random
import bmesh

STR_SEGMENTS = 12
STR_HALF_Y = 7.90
STR_Y_STATIONS = (-7.66, -5.58, -2.18, 0.00, 2.18, 5.58, 7.66)
# 5 mm axial x 7 mm radial chamfer: |ny| = 0.814 > 0.75 so shared_materials.py
# merges the chamfer ring into the same centered radial log_end disc as the flat cap.
STR_END_CHAMFER_Y = 0.005
STR_END_CHAMFER_R = 0.007

OUTRIG_CORBEL_START_X = 3.92   # 51 mm clear of outer stringers (max |X| = 3.869 m)
OUTRIG_CORBEL_FULL_X = 4.00
OUTRIG_CORBEL_TIP_IN_X = 4.88
OUTRIG_CORBEL_BOT_Z = 1.975    # sturdy outer cantilever depth matching ref/front.png
OUTRIG_TIP_BOT_Z = 1.995
OUTRIG_TIP_TAPER_Y = 0.008

CROSS_HALF_X = 4.25
CROSS_W = 0.16
# 12 intermediate cross-bearers (~0.95 m average pitch with the 5 outriggers at POST_YS)
CROSS_YS = (
    -7.65, -6.885,
    -5.10, -4.08,
    -2.04, -1.02,
    1.02, 2.04,
    4.08, 5.10,
    6.885, 7.65,
)

DECK_HALF_Y = 8.00
THRESH_W = 0.34
THRESH_RAMP_RUN = 0.24
THRESH_LIP_Z = 2.150           # drop 0.075 m over 0.234 m ramp = 17.8 deg (< 22 deg)

PLANK_COUNT = 56               # + 2 threshold timbers = 58 timbers total
PLANK_GAP_MIN = 0.008
PLANK_GAP_MAX = 0.009
PLANK_X_JITTER = 0.025         # max |X| = 4.48 + 0.025 = 4.505 m
PLANK_Z_JITTER = 0.004         # min top Z = 2.221 m >= 2 mm above CURB_Z_BOT (2.219 m)
# Top chamfer: 8 mm Y x 7 mm Z -> n.z = 0.753 > 0.70 so wagon rut weathering blends smoothly
PLANK_CHAMF_Y = 0.008
PLANK_CHAMF_Z = 0.007

# 17 key X stations (16 interior segments) resolving worn wheel tracks (|X| < 3.65, +-1.18 m)
# and Cycles contact AO directly beneath curbs (+-3.85 m) and guard posts (+-4.10 m).
PLANK_XS = (
    -4.48, -4.10, -3.85, -3.50, -2.50, -1.65, -1.18, -0.55,
    0.00,
    0.55, 1.18, 1.65, 2.50, 3.50, 3.85, 4.10, 4.48,
)


def _add_round_log(bm, cx, y0, y1, cz, rx, rz, segments, rng, bark_mat=0, end_mat=1):
    """Lofted rustic round stringer log along Y with AO Y-subdivisions, crisp 5 mm
    log_end chamfered tips (mat_index=1 on both chamfer ring and cap disc), and
    triangle-fan end caps (zero ngons)."""
    ys = [y0, y0 + STR_END_CHAMFER_Y, *STR_Y_STATIONS, y1 - STR_END_CHAMFER_Y, y1]
    n_mid = len(STR_Y_STATIONS)

    rxs = [rx - STR_END_CHAMFER_R, rx]
    rzs = [rz - STR_END_CHAMFER_R, rz]
    dxs = [0.0, 0.0]
    for _ in range(n_mid):
        rxs.append(rx + rng.uniform(-0.0015, 0.0015))
        rzs.append(rz + rng.uniform(-0.0005, 0.0005))
        dxs.append(rng.uniform(-0.0025, 0.0025))
    rxs.extend((rx, rx - STR_END_CHAMFER_R))
    rzs.extend((rz, rz - STR_END_CHAMFER_R))
    dxs.extend((0.0, 0.0))

    rings = []
    for y, r_x, r_z, dx in zip(ys, rxs, rzs, dxs):
        loop = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            vx = cx + dx + r_x * math.cos(ang)
            vz = cz + r_z * math.sin(ang)
            loop.append(bm.verts.new((vx, y, vz)))
        rings.append(loop)

    fs = []
    n_strips = len(rings) - 1
    for s_idx in range(n_strips):
        a, b = rings[s_idx], rings[s_idx + 1]
        # Both end chamfer rings get end_mat so zero pinched bark collar shows on tips
        mi = end_mat if s_idx in (0, n_strips - 1) else bark_mat
        for i in range(segments):
            j = (i + 1) % segments
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
            fs.append(f)

    # Triangle-fan end caps (zero ngons, end-grain material)
    v_start = bm.verts.new((cx, y0, cz))
    v_end = bm.verts.new((cx, y1, cz))
    for i in range(segments):
        j = (i + 1) % segments
        f0 = bm.faces.new((rings[0][j], rings[0][i], v_start))
        f0.material_index = end_mat
        f1 = bm.faces.new((rings[-1][i], rings[-1][j], v_end))
        f1.material_index = end_mat
        fs.extend((f0, f1))

    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _build_stringers(col):
    bm = bmesh.new()
    rng = random.Random(101)
    # Center between Z_CAP_TOP (1.765) and Z_STR_TOP (2.010):
    # Z span 1.760..2.011 m -> 5 mm seat into pier/abutment cap, 6 mm seat into cross-bearers
    str_z = 0.5 * (Z_CAP_TOP + Z_STR_TOP) - 0.0020   # 1.8855 m
    rz_nom = 0.1255

    # Distinct deterministic end jitters (8 mm step) so no two end discs share a plane
    jit_s = [-0.024, -0.016, -0.008, 0.000, 0.008, 0.016, 0.024]
    jit_n = [-0.024, -0.016, -0.008, 0.000, 0.008, 0.016, 0.024]
    rng.shuffle(jit_s)
    rng.shuffle(jit_n)

    for idx, sx in enumerate(PILING_XS):
        # Outer stringers max |X| = 3.74 + 0.129 = 3.869 m (51 mm clear of |X| = 3.92 corbel)
        rx = STRINGER_R + (0.003 if idx in (0, len(PILING_XS) - 1) else rng.uniform(-0.0015, 0.0015))
        y0 = -STR_HALF_Y + jit_s[idx]
        y1 = STR_HALF_Y + jit_n[idx]
        _add_round_log(bm, sx, y0, y1, str_z, rx, rz_nom, STR_SEGMENTS, rng, bark_mat=0, end_mat=1)

    obj = obj_from_bm("BB_deck_stringers", bm, col, [M("log"), M("log_end")])
    finish_shading(obj, angle_deg=42)
    uv_box(obj, tile=1.0)
    return obj


def _build_outriggers(col):
    """5 cantilevered outrigger cross-bearers at Y = POST_YS spanning X = -4.96..+4.96 m.
    Inside |X| <= 3.92 m: Z = Z_OUTRIG_BOT..Z_OUTRIG_TOP (2.005..2.105 m), sitting cleanly
    on stringers with zero interpenetration. Strictly outside |X| > 3.92 m: downward
    underside corbel flare to Z = 1.975 m for sturdy cantilevered knee-brace seats."""
    bm = bmesh.new()
    hw = 0.5 * OUTRIGGER_W
    hw_tip = hw - OUTRIG_TIP_TAPER_Y
    z_bot = Z_OUTRIG_BOT
    z_top = Z_OUTRIG_TOP
    x_out = OUTRIGGER_HALF_X

    profile = (
        (-x_out, hw_tip, OUTRIG_TIP_BOT_Z),
        (-OUTRIG_CORBEL_TIP_IN_X, hw, OUTRIG_CORBEL_BOT_Z),
        (-OUTRIG_CORBEL_FULL_X, hw, OUTRIG_CORBEL_BOT_Z),
        (-OUTRIG_CORBEL_START_X, hw, z_bot),
        (0.0, hw, z_bot),
        (OUTRIG_CORBEL_START_X, hw, z_bot),
        (OUTRIG_CORBEL_FULL_X, hw, OUTRIG_CORBEL_BOT_Z),
        (OUTRIG_CORBEL_TIP_IN_X, hw, OUTRIG_CORBEL_BOT_Z),
        (x_out, hw_tip, OUTRIG_TIP_BOT_Z),
    )

    for py in POST_YS:
        sections = [
            [
                (x, py - hy, zb),
                (x, py + hy, zb),
                (x, py + hy, z_top),
                (x, py - hy, z_top),
            ]
            for x, hy, zb in profile
        ]
        loft(sections, closed=True, cap_start=True, cap_end=True, bm=bm, mat_index=0)

    obj = obj_from_bm("BB_deck_outriggers", bm, col, [M("timber")])
    add_bevel(obj, width=0.009, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    uv_box(obj, tile=1.0)
    return obj


def _build_crossbearers(col):
    """12 intermediate transverse cross-bearers (X = -4.25..+4.25 m, Z = 2.005..2.105 m,
    width 0.16 m) seated cleanly on stringers and carrying planks & approach thresholds."""
    bm = bmesh.new()
    hw = 0.5 * CROSS_W
    z_bot = Z_OUTRIG_BOT
    z_top = Z_OUTRIG_TOP

    for cy in CROSS_YS:
        sections = [
            [
                (x, cy - hw, z_bot),
                (x, cy + hw, z_bot),
                (x, cy + hw, z_top),
                (x, cy - hw, z_top),
            ]
            for x in (-CROSS_HALF_X, CROSS_HALF_X)
        ]
        loft(sections, closed=True, cap_start=True, cap_end=True, bm=bm, mat_index=0)

    obj = obj_from_bm("BB_deck_crossbearers", bm, col, [M("timber")])
    add_bevel(obj, width=0.008, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    uv_box(obj, tile=1.0)
    return obj


def _plan_plank_intervals(rng):
    """Compute Y intervals for 56 interior planks spanning between north & south thresholds,
    with 8-9 mm gaps and guaranteed >= 12 mm clearance from all outrigger and cross-bearer
    side faces (zero coplanar overlaps)."""
    y_start = -DECK_HALF_Y + THRESH_W
    y_end = DECK_HALF_Y - THRESH_W
    total_span = y_end - y_start

    gaps = [rng.uniform(PLANK_GAP_MIN, PLANK_GAP_MAX) for _ in range(PLANK_COUNT + 1)]
    avail = total_span - sum(gaps)
    weights = [1.0 + rng.uniform(-0.04, 0.04) for _ in range(PLANK_COUNT)]
    w_sum = sum(weights)
    widths = [avail * w / w_sum for w in weights]

    intervals = []
    cur = y_start + gaps[0]
    for i in range(PLANK_COUNT):
        y0 = cur
        y1 = cur + widths[i]
        intervals.append([y0, y1])
        cur = y1 + gaps[i + 1]

    forbidden = [py + s * (0.5 * OUTRIGGER_W) for py in POST_YS for s in (-1.0, 1.0)]
    forbidden += [cy + s * (0.5 * CROSS_W) for cy in CROSS_YS for s in (-1.0, 1.0)]
    min_clr = 0.014
    for i in range(PLANK_COUNT - 1):
        e_left = intervals[i][1]
        e_right = intervals[i + 1][0]
        for fy in forbidden:
            if abs(e_left - fy) < min_clr or abs(e_right - fy) < min_clr:
                mid = 0.5 * (e_left + e_right)
                shift = 0.020 if mid >= fy else -0.020
                intervals[i][1] += shift
                intervals[i + 1][0] += shift
                break

    return intervals


def _add_subdivided_plank(bm, x0, x1, y0, y1, z_bot, z_top_l, z_top_r, skew_l, skew_r, mat_index=0):
    """Closed manifold plank subdivided along X at all 17 PLANK_XS stations on top and
    both top longitudinal chamfers, with 3 bottom X stations (x0, 0.0, x1) for clean
    triangle budget, zero ngons, zero T-junctions, and planar faces."""
    xs = [x0, *PLANK_XS[1:-1], x1]
    n = len(xs)          # 17 stations, mid index = 8 (X = 0.00)
    span_x = max(1e-6, x1 - x0)
    pw = y1 - y0
    ch_y = PLANK_CHAMF_Y
    ch_z = PLANK_CHAMF_Z

    def x_at(idx, y_val):
        t_y = (y_val - y0) / pw
        if idx == 0:
            return x0 + skew_l * t_y
        if idx == n - 1:
            return x1 + skew_r * t_y
        return xs[idx]

    def z_top_at(x_val):
        t_x = (x_val - x0) / span_x
        return z_top_l * (1.0 - t_x) + z_top_r * t_x

    sf, tf, tb, sb = [], [], [], []
    for k in range(n):
        x_sf = x_at(k, y0)
        x_tf = x_at(k, y0 + ch_y)
        x_tb = x_at(k, y1 - ch_y)
        x_sb = x_at(k, y1)
        sf.append(bm.verts.new((x_sf, y0, z_top_at(x_sf) - ch_z)))
        tf.append(bm.verts.new((x_tf, y0 + ch_y, z_top_at(x_tf))))
        tb.append(bm.verts.new((x_tb, y1 - ch_y, z_top_at(x_tb))))
        sb.append(bm.verts.new((x_sb, y1, z_top_at(x_sb) - ch_z)))

    # 3 bottom stations aligned with indices 0 (x0), 8 (0.00), 16 (x1)
    bf = [
        bm.verts.new((x0, y0, z_bot)),
        bm.verts.new((0.0, y0, z_bot)),
        bm.verts.new((x1, y0, z_bot)),
    ]
    bb = [
        bm.verts.new((x0 + skew_l, y1, z_bot)),
        bm.verts.new((0.0, y1, z_bot)),
        bm.verts.new((x1 + skew_r, y1, z_bot)),
    ]

    fs = []
    # Top face + front & back top chamfers (16 quads each = 48 quads)
    for k in range(n - 1):
        fs.append(bm.faces.new((sf[k], sf[k + 1], tf[k + 1], tf[k])))
        fs.append(bm.faces.new((tf[k], tf[k + 1], tb[k + 1], tb[k])))
        fs.append(bm.faces.new((tb[k], tb[k + 1], sb[k + 1], sb[k])))

    # Front vertical planar face (17 upper verts -> 3 bottom verts: 18 watertight tris)
    for k in range(0, 4):
        fs.append(bm.faces.new((sf[k], bf[0], sf[k + 1])))
    fs.append(bm.faces.new((sf[4], bf[0], bf[1])))
    for k in range(4, 12):
        fs.append(bm.faces.new((sf[k], bf[1], sf[k + 1])))
    fs.append(bm.faces.new((sf[12], bf[1], bf[2])))
    for k in range(12, 16):
        fs.append(bm.faces.new((sf[k], bf[2], sf[k + 1])))

    # Back vertical planar face (17 upper verts -> 3 bottom verts: 18 watertight tris)
    for k in range(0, 4):
        fs.append(bm.faces.new((sb[k + 1], bb[0], sb[k])))
    fs.append(bm.faces.new((sb[4], bb[1], bb[0])))
    for k in range(4, 12):
        fs.append(bm.faces.new((sb[k + 1], bb[1], sb[k])))
    fs.append(bm.faces.new((sb[12], bb[2], bb[1])))
    for k in range(12, 16):
        fs.append(bm.faces.new((sb[k + 1], bb[2], sb[k])))

    # Bottom face (2 quads)
    fs.append(bm.faces.new((bf[0], bb[0], bb[1], bf[1])))
    fs.append(bm.faces.new((bf[1], bb[1], bb[2], bf[2])))

    # End caps (each hexagon split cleanly into 2 convex quads, zero ngons)
    fs.append(bm.faces.new((bf[0], sf[0], sb[0], bb[0])))
    fs.append(bm.faces.new((sf[0], tf[0], tb[0], sb[0])))
    fs.append(bm.faces.new((bf[2], bb[2], sb[-1], sf[-1])))
    fs.append(bm.faces.new((sf[-1], sb[-1], tb[-1], tf[-1])))

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _add_subdivided_threshold(bm, x0, x1, sy, z_bot, mat_index=0):
    """Beveled approach threshold timber at north (sy=+1) or south (sy=-1) bridge end,
    subdivided along all 17 PLANK_XS stations with < 22 deg walkable ramp slope down
    to THRESH_LIP_Z (2.150 m) at Y = +-8.00 m and pure quad/tri convex end caps."""
    xs = [x0, *PLANK_XS[1:-1], x1]
    y_out = sy * DECK_HALF_Y
    y_crest = sy * (DECK_HALF_Y - THRESH_RAMP_RUN)
    y_in = sy * (DECK_HALF_Y - THRESH_W)
    ch_y = PLANK_CHAMF_Y
    ch_z = PLANK_CHAMF_Z
    lip_ch = 0.006

    # 7-vertex YZ cross-section (CCW in (y, z) for sy=-1; mirrored symmetrically for sy=+1)
    yz_pts = [
        (y_out, z_bot),                              # 0: bf (outer bottom)
        (y_in, z_bot),                               # 1: bb (inner bottom)
        (y_in, Z_DECK_TOP - ch_z),                   # 2: sb (inner side)
        (y_in + sy * ch_y, Z_DECK_TOP),              # 3: tb (inner top chamfer)
        (y_crest, Z_DECK_TOP),                       # 4: cr (ramp crest)
        (y_out - sy * lip_ch, THRESH_LIP_Z),         # 5: tf (outer ramp top)
        (y_out, THRESH_LIP_Z - lip_ch),              # 6: sf (outer lip face)
    ]

    loops = []
    for x in xs:
        loops.append([bm.verts.new((x, y, z)) for y, z in yz_pts])

    fs = []
    m = len(yz_pts)
    for a, b in zip(loops, loops[1:]):
        for i in range(m):
            j = (i + 1) % m
            fs.append(bm.faces.new((a[i], a[j], b[j], b[i])))

    # Convex 2-quad + 1-tri end caps (zero ngons)
    for loop, flip in ((loops[0], True), (loops[-1], False)):
        end_polys = (
            (0, 1, 2, 6),
            (6, 2, 4, 5),
            (2, 3, 4),
        )
        for poly in end_polys:
            vs = [loop[idx] for idx in (reversed(poly) if flip else poly)]
            fs.append(bm.faces.new(vs))

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _build_planks(col):
    rng = random.Random(202)
    intervals = _plan_plank_intervals(rng)
    half_x = 0.5 * DECK_W

    bm_planks = bmesh.new()
    for y0, y1 in intervals:
        x0 = -half_x + rng.uniform(-PLANK_X_JITTER, PLANK_X_JITTER)
        x1 = half_x + rng.uniform(-PLANK_X_JITTER, PLANK_X_JITTER)
        z_bot = Z_DECK_BOT + rng.uniform(-0.002, 0.001)
        dz = rng.uniform(-PLANK_Z_JITTER, PLANK_Z_JITTER)
        tilt = rng.uniform(-0.0012, 0.0012)
        z_top_l = min(Z_DECK_TOP + PLANK_Z_JITTER, max(Z_DECK_TOP - PLANK_Z_JITTER, Z_DECK_TOP + dz - tilt))
        z_top_r = min(Z_DECK_TOP + PLANK_Z_JITTER, max(Z_DECK_TOP - PLANK_Z_JITTER, Z_DECK_TOP + dz + tilt))
        skew_l = rng.uniform(-0.003, 0.003)
        skew_r = rng.uniform(-0.003, 0.003)

        _add_subdivided_plank(bm_planks, x0, x1, y0, y1, z_bot, z_top_l, z_top_r, skew_l, skew_r, mat_index=0)

    obj_planks = obj_from_bm("BB_deck_planks", bm_planks, col, [M("plank")])
    finish_shading(obj_planks, angle_deg=55)
    uv_box(obj_planks, tile=1.0)

    bm_thresh = bmesh.new()
    for sy in (-1.0, 1.0):
        x0 = -half_x + rng.uniform(-0.015, 0.015)
        x1 = half_x + rng.uniform(-0.015, 0.015)
        z_bot = Z_DECK_BOT + (0.001 if sy > 0 else -0.001)
        _add_subdivided_threshold(bm_thresh, x0, x1, sy, z_bot, mat_index=0)

    obj_thresh = obj_from_bm("BB_deck_thresholds", bm_thresh, col, [M("plank")])
    finish_shading(obj_thresh, angle_deg=55)
    uv_box(obj_thresh, tile=1.0)
    return obj_planks, obj_thresh


def build(sc, col):
    _build_stringers(col)
    _build_outriggers(col)
    _build_crossbearers(col)
    _build_planks(col)
