# Two mid-stream timber pile-bent piers of the Byliny wooden road bridge.
# Built by blender-part-builder; shared dimensions come from dims.py.
# Construction:
#   - 14 tapered round vertical timber pilings (7 per pier at PILING_XS, 10-segment
#     9-station lofts with subtle organic per-post variation, M("log") sides and
#     M("log_end") caps, mortised 3.5 cm into the cap beam underside)
#   - 2 heavy hand-hewn squared timber cap beams (насадки) at Z_CAP_BOT..Z_CAP_TOP,
#     subdivided along X around all 7 PILING_XS (+-0.19 m) for crisp joint vertex AO
#   - 4 chamfered timber corbel blocks supporting the cantilevered cap beam ends under
#     outer pilings 0 & 6 on both piers
#   - 12 diagonal X-bracing timbers across 3 bays (0-2, 2-4, 4-6), offset cleanly on
#     opposite faces of the pilings (py - 0.17 rising, py + 0.17 falling) with vertical
#     plumb end cuts, horizontal shoulder/seat trims, and longitudinal AO stations at
#     piling exits & mid-bay crossing (zero coplanar overlaps)
#   - 44 forged iron square washer plates & tapered square bolt heads / nuts pinning
#     every brace-to-piling joint on both faces of each pier

import math
import bmesh

# Part-local constants (measured directly off ref/front.png and ref/right.png)
PILING_SEGS = 10
PILING_TOP_Z = Z_CAP_BOT + 0.035          # 1.530 m, mortised 3.5 cm into cap beam
# 9 vertical loft stations: foot/waterline moss gradient + brace-joint AO + crisp stop at Z_CAP_BOT
PILING_ZS = (
    Z_BASE,
    0.165,
    0.360,
    0.620,
    0.880,
    1.150,
    1.380,
    Z_CAP_BOT - 0.005,
    PILING_TOP_Z,
)
# Per-post radii (within +-3..5% of PILING_R=0.190; outer/bay-divider posts slightly
# stouter than mid-bay posts, matching ref/front.png measured widths & outer edges +-3.92 m)
PILING_RADII_BOT = (0.186, 0.180, 0.190, 0.179, 0.190, 0.180, 0.186)
PILING_RADII_TOP = (0.178, 0.174, 0.182, 0.173, 0.182, 0.174, 0.178)

# Cap beam X-subdivision margin around each piling center (matches PILING_R = 0.190 m)
CAP_PILING_MARGIN = 0.190

# Diagonal X-bracing geometry (fitted to ref/front.png brace bottom & top edges)
BRACE_Y_OFF = 0.170                       # opposite faces of pilings: py - 0.17 and py + 0.17
BRACE_THICK = 0.090                       # Y thickness (spans +-0.125 .. +-0.215 from py)
BRACE_Z_LO = 0.240                        # centerline Z at low-end piling axis
BRACE_Z_HI = 1.405                        # centerline Z at high-end piling axis
BRACE_PERP_H = 0.212                      # beam height perpendicular to its axis
BRACE_Z_MIN = 0.165                       # horizontal lower seat trim (leaves mossy foot clear)
BRACE_Z_MAX = Z_CAP_BOT - 0.004           # horizontal upper shoulder trim under cap beam
BRACE_END_OVER = 0.105                    # extension past piling axis (< PILING_R)
BRACE_PILING_CLEAR = 0.220                # X station outside outer piling edge to stop buried AO
BRACE_MID_CLEAR = 0.170                   # +-X stations outside mid-bay piling exit (no buried inner AO)

# Forged iron through-bolt hardware
BOLT_Z_LO = 0.245
BOLT_Z_MID = 0.823
BOLT_Z_HI = 1.392
WASHER_W_END = 0.094
WASHER_W_MID = 0.106
WASHER_PROUD = 0.013
BOLT_HEAD_W = 0.046
BOLT_HEAD_PROUD = 0.024


def _det(i, j, k=0):
    """Deterministic pseudo-random float in [-1, 1] for subtle hand-hewn timber variation."""
    v = math.sin(i * 12.9898 + j * 78.233 + k * 37.719) * 43758.5453
    return 2.0 * (v - math.floor(v)) - 1.0


def _quad_loft_capped(bm, sections, mat_side=0, mat_cap=0):
    """Quad-only closed loft through N equal-length 4-point rings (zero ngons)."""
    loops = [[bm.verts.new(p) for p in sec] for sec in sections]
    n = len(sections[0])
    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_side
            fs.append(f)
    f0 = bm.faces.new(list(reversed(loops[0])))
    f0.material_index = mat_cap
    f1 = bm.faces.new(loops[-1])
    f1.material_index = mat_cap
    fs.extend((f0, f1))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _quad_cap_loop(bm, loop, flip=False, mat_index=1):
    """Cap an even-length N-vertex ring (N >= 6) with (N/2 - 1) quads (zero ngons, no center pole)."""
    n = len(loop)
    quads = [(0, 1, 2, n - 1)]
    for a in range(2, n // 2):
        quads.append((a, a + 1, n - a, n + 1 - a))
    fs = []
    for q in quads:
        verts = [loop[i] for i in (reversed(q) if flip else q)]
        f = bm.faces.new(verts)
        f.material_index = mat_index
        fs.append(f)
    return fs


def _add_piling(bm, px, py, idx, pier_idx):
    """Build one tapered 10-segment round piling with 9 Z stations (foot/waterline moss,
    brace-joint AO, and crisp cap-beam stop at Z_CAP_BOT - 0.005) and quad caps (zero ngons)."""
    r_bot = PILING_RADII_BOT[idx]
    r_top = PILING_RADII_TOP[idx]
    # Subtle per-pier variation (+-1.0%)
    scale = 1.0 + 0.010 * _det(idx, pier_idx, 1)
    r_bot *= scale
    r_top *= scale
    # Organic radial phase so cylinder facets do not align coplanarly with cap beam Y faces
    phase = 0.18 + 0.45 * _det(idx, pier_idx, 2)

    # Precompute smooth cross-section profile per radial vertex so trunk grain runs naturally
    # along Z without per-ring corrugation across the tight 4 cm mortise band at the top
    irreg_base = [_det(idx * 13 + k, pier_idx, 5) for k in range(PILING_SEGS)]
    irreg_drift = [_det(idx * 13 + k, pier_idx, 6) for k in range(PILING_SEGS)]
    bow_x = 0.003 * _det(idx, pier_idx, 3)
    bow_y = 0.003 * _det(idx, pier_idx, 4)

    loops = []
    for z in PILING_ZS:
        t = z / PILING_TOP_Z
        r_lin = r_bot * (1.0 - t) + r_top * t
        # Subtle base flare near the riverbed foot and gentle mid-height waist; true at top mortise
        flare = 0.012 * ((1.0 - t) ** 4)
        waist = -0.006 * math.sin(math.pi * t)
        r_cur = r_lin * (1.0 + flare + waist)
        # Subtle mid-height organic curvature (zero at base and top so seats stay exact)
        bow = math.sin(math.pi * t)
        ox = bow_x * bow
        oy = bow_y * bow
        ring_verts = []
        for k in range(PILING_SEGS):
            ang = phase + 2.0 * math.pi * k / PILING_SEGS
            irreg = 1.0 + 0.008 * irreg_base[k] + 0.007 * irreg_drift[k] * bow
            rk = r_cur * irreg
            ring_verts.append(bm.verts.new((px + ox + rk * math.cos(ang),
                                            py + oy + rk * math.sin(ang),
                                            z)))
        loops.append(ring_verts)

    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(PILING_SEGS):
            j = (i + 1) % PILING_SEGS
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 0
            fs.append(f)

    # Bottom and top end-grain quad-strip caps (material_index=1 -> M("log_end"), zero ngons)
    fs.extend(_quad_cap_loop(bm, loops[0], flip=True, mat_index=1))
    fs.extend(_quad_cap_loop(bm, loops[-1], flip=False, mat_index=1))

    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_cap_beam(bm, py, pier_idx):
    """Heavy hand-hewn squared cap beam (насадка) across -CAP_HALF_X..+CAP_HALF_X,
    subdivided at +-CAP_PILING_MARGIN around each of the 7 PILING_XS for crisp Cycles AO."""
    xs = [-CAP_HALF_X]
    for px in PILING_XS:
        xs.append(px - CAP_PILING_MARGIN)
        xs.append(px + CAP_PILING_MARGIN)
    xs.append(CAP_HALF_X)

    half_y = 0.5 * CAP_THICK_Y
    sections = []
    for x in xs:
        u = x / CAP_HALF_X
        # Smooth low-frequency hand-hewn bow (zero at beam ends; never dips below Z_CAP_BOT - 1.5 mm
        # so piling ring 7 at Z_CAP_BOT - 5 mm and brace top at Z_CAP_BOT - 4 mm stay cleanly clear)
        env = max(0.0, math.cos(0.5 * math.pi * u))
        dy_f = 0.004 * env * math.sin(2.4 * u + 1.3 * pier_idx + 0.5)
        dy_b = 0.004 * env * math.sin(2.1 * u + 2.7 * pier_idx + 1.8)
        dz_b = 0.0015 * env * (0.3 + math.sin(2.7 * u + 0.9 * pier_idx + 2.2))
        dz_t = -0.0015 * env * (0.5 + 0.5 * math.sin(1.9 * u + 1.7 * pier_idx))
        y0 = py - half_y + dy_f
        y1 = py + half_y + dy_b
        z0 = Z_CAP_BOT + dz_b
        z1 = Z_CAP_TOP + dz_t
        sections.append([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)])
    return _quad_loft_capped(bm, sections, mat_side=0, mat_cap=0)


def _add_outer_corbel(bm, px, py, outer_side):
    """Tapered chamfered timber corbel/collar block supporting the cantilevered cap beam over
    outer pilings 0 (-1) and 6 (+1). Clean 2-ring tapered frustum loft (zero ngons, slanted
    chamfer on all 4 sides, zero wasted bevel on the top buried inside the cap beam), recessed
    in Y from both cap beam (+-0.190) and braces (+-0.125..+-0.215) -> zero coplanar overlap."""
    half_y_top = 0.162
    half_y_bot = 0.154
    z_top = Z_CAP_BOT + 0.008   # embedded 8 mm into cap beam underside
    z_bot = Z_CAP_BOT - 0.050   # 1.445 m lower collar edge (clears upper piling bolt cleanly)

    if outer_side == -1:
        x_lo_top, x_hi_top = px - 0.28, px + 0.26     # -4.02 .. -3.48 (fits front.png notch!)
        x_lo_bot, x_hi_bot = px - 0.17, px + 0.18     # -3.91 .. -3.56 (snug to piling head)
    else:
        x_lo_top, x_hi_top = px - 0.26, px + 0.28     # +3.48 .. +4.02
        x_lo_bot, x_hi_bot = px - 0.18, px + 0.17     # +3.56 .. +3.91

    yb0, yb1 = py - half_y_bot, py + half_y_bot
    yt0, yt1 = py - half_y_top, py + half_y_top
    sections = [
        [(x_lo_bot, yb0, z_bot), (x_hi_bot, yb0, z_bot), (x_hi_bot, yb1, z_bot), (x_lo_bot, yb1, z_bot)],
        [(x_lo_top, yt0, z_top), (x_hi_top, yt0, z_top), (x_hi_top, yt1, z_top), (x_lo_top, yt1, z_top)],
    ]
    return _quad_loft_capped(bm, sections, mat_side=0, mat_cap=0)


def _add_brace(bm, x0, x1, py_center, rising, bay_idx, pier_idx):
    """One diagonal X-bracing timber with plumb vertical end cuts, horizontal shoulder/seat
    trims at Z_MIN and Z_MAX, and longitudinal AO stations bracketing outer & mid-bay piling
    exits (zero buried inner-face AO smear across open diagonal spans).
    Clean 8-station quad loft along X (zero ngons, planar Y faces)."""
    span = x1 - x0
    slope = (BRACE_Z_HI - BRACE_Z_LO) / span
    if not rising:
        slope = -slope
    z_at_x0 = BRACE_Z_LO if rising else BRACE_Z_HI
    cos_a = 1.0 / math.sqrt(1.0 + slope * slope)
    half_dz = 0.5 * BRACE_PERP_H / cos_a

    xa = x0 - BRACE_END_OVER
    xb = x1 + BRACE_END_OVER

    x_lo_trim = x0 + (BRACE_Z_MIN - (z_at_x0 - half_dz)) / slope
    x_hi_trim = x0 + (BRACE_Z_MAX - (z_at_x0 + half_dz)) / slope

    x_left_kink = max(xa + 0.04, min(x0 + 0.35, min(x_lo_trim, x_hi_trim)))
    x_right_kink = min(xb - 0.04, max(x1 - 0.35, max(x_lo_trim, x_hi_trim)))
    x_left_clear = max(x_left_kink + 0.06, x0 + BRACE_PILING_CLEAR)
    x_right_clear = min(x_right_kink - 0.06, x1 - BRACE_PILING_CLEAR)
    x_mid = 0.5 * (x0 + x1)
    xs = (
        xa,
        x_left_kink,
        x_left_clear,
        x_mid - BRACE_MID_CLEAR,
        x_mid + BRACE_MID_CLEAR,
        x_right_clear,
        x_right_kink,
        xb,
    )

    half_y = 0.5 * BRACE_THICK
    y0 = py_center - half_y
    y1 = py_center + half_y
    sections = []
    for x in xs:
        zc = z_at_x0 + slope * (x - x0)
        zb = max(BRACE_Z_MIN, zc - half_dz)
        zt = min(BRACE_Z_MAX, zc + half_dz)
        sections.append([(x, y0, zb), (x, y1, zb), (x, y1, zt), (x, y0, zt)])
    return _quad_loft_capped(bm, sections, mat_side=0, mat_cap=0)


def _add_bolt_assembly(bm, x, z, y_surface, normal_y, washer_w, is_nut=False, embed_wood=0.006):
    """Forged iron tapered square washer plate + forged tapered square bolt head (or nut)
    mounted on a Y-facing surface at `y_surface` pointing along `normal_y` (-1 or +1).
    2-ring chamfered frustums (24 tris total per assembly, zero coplanar faces, zero ngons)."""
    ny = float(normal_y)
    # 1. Forged square washer plate (tapered chamfer frustum, embedded cleanly into timber)
    y_in = y_surface - ny * embed_wood
    y_w_out = y_surface + ny * WASHER_PROUD

    hw = 0.5 * washer_w
    hw_top = hw * 0.86
    w_secs = [
        [(x - hw, y_in, z - hw), (x + hw, y_in, z - hw), (x + hw, y_in, z + hw), (x - hw, y_in, z + hw)],
        [(x - hw_top, y_w_out, z - hw_top), (x + hw_top, y_w_out, z - hw_top),
         (x + hw_top, y_w_out, z + hw_top), (x - hw_top, y_w_out, z + hw_top)],
    ]
    _quad_loft_capped(bm, w_secs, mat_side=0, mat_cap=0)

    # 2. Forged square bolt head (or slightly smaller nut), embedded 4 mm into washer
    hb = 0.5 * (BOLT_HEAD_W * (0.92 if is_nut else 1.0))
    hb_crown = hb * 0.76
    y_b_in = y_w_out - ny * 0.004
    y_b_tip = y_w_out + ny * BOLT_HEAD_PROUD
    b_secs = [
        [(x - hb, y_b_in, z - hb), (x + hb, y_b_in, z - hb), (x + hb, y_b_in, z + hb), (x - hb, y_b_in, z + hb)],
        [(x - hb_crown, y_b_tip, z - hb_crown), (x + hb_crown, y_b_tip, z - hb_crown),
         (x + hb_crown, y_b_tip, z + hb_crown), (x - hb_crown, y_b_tip, z + hb_crown)],
    ]
    _quad_loft_capped(bm, b_secs, mat_side=0, mat_cap=0)


def build(sc, col):
    mat_log = M("log")
    mat_log_end = M("log_end")
    mat_timber = M("timber")
    mat_iron = M("iron")

    bm_pilings = bmesh.new()
    bm_caps = bmesh.new()
    bm_corbels = bmesh.new()
    bm_braces = bmesh.new()
    bm_iron = bmesh.new()

    bays = ((0, 2), (2, 4), (4, 6))
    brace_outer = BRACE_Y_OFF + 0.5 * BRACE_THICK   # 0.215 m from pier center
    piling_outer_face = 0.178                       # curved piling surface in washer zone

    for pier_idx, py in enumerate(PIER_YS):
        # 1. 7 vertical tapered round timber pilings
        for idx, px in enumerate(PILING_XS):
            _add_piling(bm_pilings, px, py, idx, pier_idx)

        # 2. Heavy hewn squared cap beam (насадка)
        _add_cap_beam(bm_caps, py, pier_idx)

        # 3. Chamfered timber corbel blocks supporting cantilevered cap beam over outer pilings
        _add_outer_corbel(bm_corbels, PILING_XS[0], py, outer_side=-1)
        _add_outer_corbel(bm_corbels, PILING_XS[6], py, outer_side=+1)

        # 4. 3 bays of front/back offset diagonal X-bracing timbers
        for bay_idx, (i0, i1) in enumerate(bays):
            x0, x1 = PILING_XS[i0], PILING_XS[i1]
            # Front (-Y): rising left-to-right (matches ref/front.png layering)
            _add_brace(bm_braces, x0, x1, py - BRACE_Y_OFF, True, bay_idx, pier_idx)
            # Back (+Y): falling left-to-right (opposite face, zero intersection)
            _add_brace(bm_braces, x0, x1, py + BRACE_Y_OFF, False, bay_idx, pier_idx)

        # 5. Forged iron square washer plates & square bolt heads / nuts at every brace-piling joint
        # Piling 0 (leftmost): front has low brace, back has high brace
        px0 = PILING_XS[0]
        _add_bolt_assembly(bm_iron, px0, BOLT_Z_LO, py - brace_outer, -1, WASHER_W_END, is_nut=False)
        _add_bolt_assembly(bm_iron, px0, BOLT_Z_LO, py + piling_outer_face, +1, WASHER_W_END, is_nut=True, embed_wood=0.022)
        _add_bolt_assembly(bm_iron, px0, BOLT_Z_HI, py - piling_outer_face, -1, WASHER_W_END, is_nut=True, embed_wood=0.022)
        _add_bolt_assembly(bm_iron, px0, BOLT_Z_HI, py + brace_outer, +1, WASHER_W_END, is_nut=False)

        # Pilings 2 & 4 (inner bay dividers): braces on BOTH front and back at both low & high Z
        for px_div in (PILING_XS[2], PILING_XS[4]):
            for bz in (BOLT_Z_LO, BOLT_Z_HI):
                _add_bolt_assembly(bm_iron, px_div, bz, py - brace_outer, -1, WASHER_W_END, is_nut=False)
                _add_bolt_assembly(bm_iron, px_div, bz, py + brace_outer, +1, WASHER_W_END, is_nut=True)

        # Piling 6 (rightmost): front has high brace, back has low brace
        px6 = PILING_XS[6]
        _add_bolt_assembly(bm_iron, px6, BOLT_Z_LO, py - piling_outer_face, -1, WASHER_W_END, is_nut=True, embed_wood=0.022)
        _add_bolt_assembly(bm_iron, px6, BOLT_Z_LO, py + brace_outer, +1, WASHER_W_END, is_nut=False)
        _add_bolt_assembly(bm_iron, px6, BOLT_Z_HI, py - brace_outer, -1, WASHER_W_END, is_nut=False)
        _add_bolt_assembly(bm_iron, px6, BOLT_Z_HI, py + piling_outer_face, +1, WASHER_W_END, is_nut=True, embed_wood=0.022)

        # Pilings 1, 3, 5 (mid-bay centers): crossing braces on BOTH front and back at BOLT_Z_MID
        for px_mid in (PILING_XS[1], PILING_XS[3], PILING_XS[5]):
            _add_bolt_assembly(bm_iron, px_mid, BOLT_Z_MID, py - brace_outer, -1, WASHER_W_MID, is_nut=False)
            _add_bolt_assembly(bm_iron, px_mid, BOLT_Z_MID, py + brace_outer, +1, WASHER_W_MID, is_nut=True)

    o_pilings = obj_from_bm("BB_pier_pilings", bm_pilings, col, [mat_log, mat_log_end])
    o_caps = obj_from_bm("BB_pier_caps", bm_caps, col, [mat_timber])
    o_corbels = obj_from_bm("BB_pier_corbels", bm_corbels, col, [mat_timber])
    o_braces = obj_from_bm("BB_pier_braces", bm_braces, col, [mat_timber])
    o_iron = obj_from_bm("BB_pier_iron", bm_iron, col, [mat_iron])

    # Real-size box UVs for downstream tiled-PBR material pass
    for o in (o_pilings, o_caps, o_corbels, o_braces, o_iron):
        uv_box(o, tile=1.0)

    # Bevels & shading (crisp hand-hewn 1-seg timber chamfers + weighted normals; smooth round pilings)
    finish_shading(o_pilings, angle_deg=45)

    add_bevel(o_caps, width=0.014, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o_caps, angle_deg=35)

    finish_shading(o_corbels, angle_deg=35)

    add_bevel(o_braces, width=0.010, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o_braces, angle_deg=35)

    finish_shading(o_iron, angle_deg=45)
