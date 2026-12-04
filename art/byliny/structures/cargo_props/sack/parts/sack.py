# Plump slouched burlap grain sack (Byliny_Sack): ground-seated heavy base & corner ears
# flat on Z = 0.000 m, deep asymmetric lower gravity slump folds, vertical stitched side seams,
# smooth rounded woven grain belly, pinched gathered neck at Z = NECK_Z with bold radial pleats,
# soft 7-lobe double-walled ruffled mouth up to TOTAL_H, 3-coil helicoid-braided hemp neck rope
# with front-right knot and two dangling tails, and seamless continuous real-world metre UVs.

import math
import bmesh
from mathutils import Vector

N_RAD = 64
ROPE_RADIUS = 0.0110
RIM_THICK = 0.0066
THROAT_THICK = 0.0050


def _clamp(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def _smoothstep(e0, e1, x):
    t = _clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(x, mu, sigma):
    d = (x - mu) / sigma
    return math.exp(-0.5 * d * d)


def _ang_diff(a, b):
    return (a - b + math.pi) % (2.0 * math.pi) - math.pi


def _ang_gauss(theta, center_deg, sigma_deg):
    d = _ang_diff(theta, math.radians(center_deg)) / math.radians(sigma_deg)
    return math.exp(-0.5 * d * d)


def _pchip(x, xs, ys):
    """Monotone piecewise cubic Hermite interpolation (smooth, zero overshoot)."""
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    hs = [xs[i + 1] - xs[i] for i in range(n - 1)]
    ds = [(ys[i + 1] - ys[i]) / hs[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0] = ds[0]
    m[-1] = ds[-1]
    for i in range(1, n - 1):
        if ds[i - 1] * ds[i] <= 0.0:
            m[i] = 0.0
        else:
            w1 = 2.0 * hs[i] + hs[i - 1]
            w2 = hs[i] + 2.0 * hs[i - 1]
            m[i] = (w1 + w2) / (w1 / ds[i - 1] + w2 / ds[i])
    i = 0
    while i < n - 2 and xs[i + 1] < x:
        i += 1
    h = hs[i]
    t = (x - xs[i]) / h
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * ys[i]
        + (t3 - 2.0 * t2 + t) * h * m[i]
        + (-2.0 * t3 + 3.0 * t2) * ys[i + 1]
        + (t3 - t2) * h * m[i + 1]
    )


# Measured silhouette profile from ref/front.png (z_m, left_abs_m, right_abs_m, ry_m).
# Base sits completely flat on Z = 0.000 m out to |X| = 0.346 m, |Y| = 0.236 m with only a
# tight plump ~8-18 mm rounded corner roll at the extreme ear tips (zero floating skirt!).
# Side widths at z = 0.05..0.64 allow ~4.5 mm for the raised stitched side-seam welt so outer
# silhouette matches ref/front.png and SACK_W = 0.728 x SACK_D = 0.520 m accurately.
_BODY_STATIONS = [
    (0.000, 0.352, 0.350, 0.238),
    (0.006, 0.361, 0.359, 0.243),
    (0.016, 0.364, 0.362, 0.246),
    (0.030, 0.361, 0.359, 0.248),
    (0.052, 0.346, 0.335, 0.248),
    (0.078, 0.318, 0.316, 0.248),
    (0.112, 0.308, 0.294, 0.248),
    (0.144, 0.304, 0.278, 0.248),
    (0.175, 0.284, 0.288, 0.248),
    (0.208, 0.270, 0.272, 0.248),
    (0.248, 0.265, 0.268, 0.248),
    (0.305, 0.272, 0.272, 0.247),
    (0.370, 0.266, 0.266, 0.244),
    (0.438, 0.256, 0.255, 0.237),
    (0.505, 0.253, 0.253, 0.227),
    (0.560, 0.245, 0.246, 0.213),
    (0.608, 0.219, 0.223, 0.188),
    (0.652, 0.174, 0.178, 0.150),
    (0.690, 0.131, 0.134, 0.115),
    (0.712, 0.106, 0.107, 0.095),
    (0.725, 0.101, 0.102, 0.091),
    (0.742, 0.105, 0.106, 0.094),
]
_BZ = [p[0] for p in _BODY_STATIONS]
_BXL = [p[1] for p in _BODY_STATIONS]
_BXR = [p[2] for p in _BODY_STATIONS]
_BRY = [p[3] for p in _BODY_STATIONS]


def _mouth_rim_shape(theta):
    """Return (r_rim, z_rim, dr_ruffle) around the 360-deg ruffled cloth mouth.
    Soft, rolled 7-lobe sinusoidal cloth waves (no harsh origami star spikes!) matching
    ref/front.png crests/wings and ref/hero_3q.png undulating open cloth pouch."""
    ct, st = math.cos(theta), math.sin(theta)
    # Soft gathered oval: wider along +-X flared wings, compact rounded front/back
    r_base = 0.156 + 0.042 * (ct * ct) + 0.005 * ct

    # Pure smooth 7-lobe sinusoidal cloth waves + broad gentle asymmetry (sigma >= 20 deg)
    harm7 = math.cos(7.0 * (theta - math.radians(3.0)))
    harm5 = math.cos(5.0 * (theta - math.radians(14.0)))
    dr = (
        0.020 * harm7
        + 0.006 * harm5
        + 0.024 * _ang_gauss(theta, 180.0, 24.0)    # smooth left wing flare to x=-0.204
        - 0.011 * _ang_gauss(theta, 150.0, 22.0)    # soft upper-left contour
        - 0.004 * _ang_gauss(theta, 2.0, 20.0)      # soft right wing tip to x=+0.218
        + 0.023 * _ang_gauss(theta, 26.0, 24.0)     # smooth upper-right wing shoulder
        - 0.012 * _ang_gauss(theta, -94.0, 22.0)    # soft front-center wave valley
        - 0.010 * _ang_gauss(theta, -142.0, 22.0)   # soft front-left wave valley
        - 0.010 * _ang_gauss(theta, -44.0, 22.0)    # soft front-right wave valley
    )

    # Smooth balanced 360-deg wavy rim heights (hits ref/front.png crests at 0.909 / 0.900 / 0.920)
    z_base = 0.876
    wing_damp = 1.0 - 0.58 * (ct ** 4)
    dz = (
        +0.012 * harm7 * wing_damp
        - 0.035 * _ang_gauss(theta, 176.0, 24.0)    # soft left wing tip (~0.844)
        - 0.021 * _ang_gauss(theta, 156.0, 20.0)    # smooth upper-left transition
        - 0.033 * _ang_gauss(theta, 0.0, 22.0)      # soft right wing tip (~0.845)
        + 0.016 * _ang_gauss(theta, 32.0, 22.0)     # smooth upper-right shoulder
        + 0.024 * _ang_gauss(theta, 54.0, 21.0)     # highest crest at x=+0.11 (~0.920)
        - 0.019 * _ang_gauss(theta, 75.0, 18.0)     # soft valley right of center
        + 0.021 * _ang_gauss(theta, 92.0, 19.0)     # center crest (~0.900)
        - 0.016 * _ang_gauss(theta, 110.0, 18.0)    # soft valley left of center
        + 0.027 * _ang_gauss(theta, 128.0, 20.0)    # left-center crest (~0.909)
        + 0.012 * _ang_gauss(theta, -114.0, 22.0)   # balanced front-left wave crest
        + 0.010 * _ang_gauss(theta, -68.0, 22.0)    # balanced front-right wave crest
        - 0.012 * _ang_gauss(theta, -92.0, 19.0)    # front-center lip dip
        - 0.011 * _ang_gauss(theta, -42.0, 19.0)    # front-right lip dip above knot
    )

    return r_base + dr, z_base + dz, dr


def _shoulder_pleats(theta, z):
    """Deep, smooth radial gathering pleats radiating downward from the cinched neck
    (z = 0.44..0.742 m), continuous with the 7 mouth flutes above the rope."""
    env = _smoothstep(0.44, 0.58, z) * (1.0 - 0.45 * _smoothstep(0.690, 0.728, z))
    if env <= 1e-5:
        return 0.0
    t_down = _clamp((0.725 - z) / 0.25, 0.0, 1.0)
    # Gentle guard right at +-X side seams so ref/front.png outline remains clean
    side_guard = 1.0 - 0.85 * (math.cos(theta) ** 6)

    # Smooth continuous 7-pleat harmonic base + crisp pinched hero front pleats matching ref/front.png
    harm_pleat = 0.009 * math.cos(7.0 * (theta - math.radians(3.0) + 0.08 * t_down))
    hero_pleats = (
        -0.029 * _ang_gauss(theta, -104.0 - 11.0 * t_down, 9.2)    # crisp deep front-left shadow furrow
        +0.020 * _ang_gauss(theta, -83.0 - 3.0 * t_down, 13.0)     # plump front-center fold crest
        -0.026 * _ang_gauss(theta, -58.0 + 7.0 * t_down, 9.2)      # crisp front-right furrow under tail
        +0.015 * _ang_gauss(theta, -126.0 - 7.0 * t_down, 13.0)    # front-left outer fold crest
        -0.021 * _ang_gauss(theta, -148.0 - 5.0 * t_down, 10.5)    # far front-left crease
        -0.020 * _ang_gauss(theta, -32.0 + 6.0 * t_down, 10.5)     # far front-right crease
        -0.022 * _ang_gauss(theta, 75.0, 11.0)                     # back-right pleat furrow
        +0.015 * _ang_gauss(theta, 92.0, 14.0)                     # back-center ridge
        -0.022 * _ang_gauss(theta, 110.0, 11.0)                    # back-left pleat furrow
        -0.017 * _ang_gauss(theta, 146.0, 11.5)                    # back far-left furrow
        -0.017 * _ang_gauss(theta, 36.0, 11.5)                     # back far-right furrow
    )
    return env * side_guard * (harm_pleat + hero_pleats)


def _gravity_folds(theta, z):
    """Heavy asymmetric lower horizontal/diagonal gravity slump creases & plump rolls
    across z = 0.03..0.34 m (front, flanks, and back)."""
    env = _smoothstep(0.024, 0.056, z) * (1.0 - _smoothstep(0.25, 0.36, z))
    if env <= 1e-5:
        return 0.0
    ct, st = math.cos(theta), math.sin(theta)
    side_guard = 1.0 - 0.88 * (ct ** 8)
    front_w = _smoothstep(-0.05, -0.38, st)
    back_w = _smoothstep(0.05, 0.38, st)

    # Bold diagonal slump crease sweeping across front-right + heavy pillow roll above it
    z_cr_r = 0.145 - 0.078 * _clamp(1.0 - ct, 0.0, 1.35)
    fold_fr = (
        -0.028 * _gauss(z, z_cr_r, 0.014) * _ang_gauss(theta, -48.0, 32.0)
        +0.018 * _gauss(z, z_cr_r + 0.036, 0.021) * _ang_gauss(theta, -44.0, 35.0)
        -0.016 * _gauss(z, 0.068, 0.013) * _ang_gauss(theta, -34.0, 25.0)
    )
    # Stacked diagonal slump folds on front-left (matches ref/front.png & ref/hero_3q.png!)
    z_cr_l = 0.165 - 0.092 * _clamp(1.0 + ct, 0.0, 1.35)
    fold_fl = (
        -0.027 * _gauss(z, z_cr_l, 0.014) * _ang_gauss(theta, -134.0, 32.0)
        +0.017 * _gauss(z, z_cr_l + 0.035, 0.021) * _ang_gauss(theta, -136.0, 35.0)
        -0.021 * _gauss(z, 0.074 - 0.028 * _clamp(1.0 + ct, 0.0, 1.0), 0.013) * _ang_gauss(theta, -146.0, 26.0)
    )
    # Heavy settled lower-front grain sag + gentle horizontal slump wrinkle across center front
    sag_front = (
        +0.009 * _gauss(z, 0.092, 0.044) * front_w * (1.0 - ct * ct)
        -0.010 * _gauss(z, 0.132, 0.018) * front_w * (1.0 - ct * ct)
        +0.008 * _gauss(z, 0.178, 0.026) * front_w * (1.0 - ct * ct)
    )
    # Asymmetric diagonal back gravity folds
    z_cr_b1 = 0.155 - 0.065 * ct
    z_cr_b2 = 0.082 + 0.038 * ct
    fold_back = (
        -0.019 * _gauss(z, z_cr_b1, 0.019) * back_w
        +0.014 * _gauss(z, z_cr_b1 + 0.041, 0.025) * back_w
        -0.014 * _gauss(z, z_cr_b2, 0.017) * back_w
    )
    return env * side_guard * (fold_fr + fold_fl + sag_front + fold_back)


def _side_seam_welt(theta, z):
    """Crisp raised stitched burlap side-seam welt running along both +-X flanks
    (z = 0.02..0.66 m, matching ref/hero_3q.png!) with subtle stitch puckers."""
    env = _smoothstep(0.018, 0.048, z) * (1.0 - _smoothstep(0.58, 0.67, z))
    if env <= 1e-5:
        return 0.0
    # Narrow raised pinched seam welt (+5.2 mm) with flanking stitched tuck channels (-2.2 mm)
    # Plus subtle coarse-twine stitch pucker undulation every ~7 cm
    pucker = 1.0 + 0.22 * math.sin(2.0 * math.pi * z / 0.072)
    welt_l = (
        +0.0052 * pucker * _ang_gauss(theta, 180.0, 4.8)
        -0.0022 * _ang_gauss(theta, 171.5, 4.5)
        -0.0022 * _ang_gauss(theta, -171.5, 4.5)
    )
    welt_r = (
        +0.0052 * pucker * _ang_gauss(theta, 0.0, 4.8)
        -0.0022 * _ang_gauss(theta, 8.5, 4.5)
        -0.0022 * _ang_gauss(theta, -8.5, 4.5)
    )
    return env * (welt_l + welt_r)


def body_point(theta, z, pleat_scale=1.0):
    """Exact world (x, y, z) on the outer sack body for 0.0 <= z <= 0.742 m.
    Base sits completely flat on Z = 0.000 m with zero floating overhang."""
    ct, st = math.cos(theta), math.sin(theta)
    rxl = _pchip(z, _BZ, _BXL)
    rxr = _pchip(z, _BZ, _BXR)
    ry = _pchip(z, _BZ, _BRY)

    # Separate plump grain-belly oval from pinched dog-ear corner lobes (z < 0.22 m).
    # Lower base (z < 0.04) stays wide and full across the ground contact so ears rest solidly on Z=0!
    rx_core = min(rxl, rxr, 0.276)
    ear_l = max(0.0, rxl - rx_core)
    ear_r = max(0.0, rxr - rx_core)

    ear_exp = 2.6 + 1.2 * _smoothstep(0.00, 0.08, z)
    rx_side = rx_core if z < 0.22 else (rxr if ct >= 0.0 else rxl)
    x = rx_side * ct
    if ct >= 0.0:
        x += ear_r * (abs(ct) ** ear_exp)
    else:
        x -= ear_l * (abs(ct) ** ear_exp)
    y = ry * st

    # Subtle asymmetric grain slouch on mid-belly (faded cleanly to 0 at Z=0 ground plane)
    slouch_y = 0.0035 * math.sin(theta * 2.0 + 0.7) * _gauss(z, 0.36, 0.16) * _smoothstep(0.02, 0.08, z)
    y += slouch_y

    dr = (
        pleat_scale * _shoulder_pleats(theta, z)
        + _gravity_folds(theta, z)
        + _side_seam_welt(theta, z)
    )
    r_xy = math.hypot(x, y)
    if r_xy > 1e-6:
        scale = (r_xy + dr) / r_xy
        x *= scale
        y *= scale

    return Vector((x, y, max(0.0, z)))


def mouth_outer_point(theta, s):
    """Exact world (x, y, z) on the outer flared ruffled mouth for s in [0.0, 1.0].
    Soft S-curved cloth flare with smooth rolled waves."""
    p0 = body_point(theta, 0.742)
    r0 = math.hypot(p0.x, p0.y)
    ang0 = math.atan2(p0.y, p0.x)

    r_rim, z_rim, dr_ruffle = _mouth_rim_shape(theta)

    # Smooth cloth flare that opens crisply then softens slightly approaching the rolled lip
    flare = (s ** 0.80) * (1.0 - 0.03 * (s ** 3))
    ruffle_prog = s ** 0.84
    r_base_rim = r_rim - dr_ruffle
    r = r0 + (r_base_rim - r0) * flare + dr_ruffle * ruffle_prog

    z = 0.742 + (z_rim - 0.742) * (s ** 0.96)
    return Vector((r * math.cos(ang0), r * math.sin(ang0), z))


def _surface_frame_body(theta, z, pleat_scale=1.0):
    """Return (point, outward_normal) on the sack body for snug rope placement."""
    dth = 0.02
    dz = 0.004
    p = body_point(theta, z, pleat_scale=pleat_scale)
    pt = body_point(theta + dth, z, pleat_scale=pleat_scale) - body_point(theta - dth, z, pleat_scale=pleat_scale)
    pz = body_point(theta, min(0.742, z + dz), pleat_scale=pleat_scale) - body_point(theta, max(0.0, z - dz), pleat_scale=pleat_scale)
    n = pt.cross(pz)
    if n.length < 1e-9:
        n = Vector((math.cos(theta), math.sin(theta), 0.0))
    else:
        n.normalize()
    if n.x * math.cos(theta) + n.y * math.sin(theta) < 0.0:
        n = -n
    return p, n


def _build_sack_body(col):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    thetas = [2.0 * math.pi * k / N_RAD for k in range(N_RAD)]

    # 1. Flat ground-seated base (Z = 0.000 m, entire belly & corner ears seated flat on earth!)
    outer_base = [body_point(th, 0.0) for th in thetas]
    for p in outer_base:
        p.z = 0.0
    mid_base = [Vector((p.x * 0.52, p.y * 0.52, 0.0)) for p in outer_base]
    v_bot_center = bm.verts.new((0.0, 0.0, 0.0))

    rings_pts = [mid_base, outer_base]

    # 2. Dense outer body rings from z = 0.006 up to z = 0.742 m (smooth lower slump & shoulders)
    body_zs = [
        0.006, 0.016, 0.030, 0.052, 0.076, 0.102, 0.128, 0.154,
        0.182, 0.215, 0.260, 0.320, 0.390, 0.455, 0.508, 0.555,
        0.596, 0.634, 0.668, 0.698, 0.722, 0.742,
    ]
    for z in body_zs:
        pts = [body_point(th, z) for th in thetas]
        for p in pts:
            if p.z < 0.0:
                p.z = 0.0
        rings_pts.append(pts)

    # 3. Outer ruffled mouth rings (s in (0, 1])
    mouth_ss = [0.20, 0.42, 0.64, 0.84, 1.00]
    mouth_outer_pts = []
    for s in mouth_ss:
        pts = [mouth_outer_point(th, s) for th in thetas]
        mouth_outer_pts.append(pts)
        rings_pts.append(pts)

    # 4. Soft rolled double-walled cloth hem (~10 mm thick, 4 smooth roll steps -> silky rounded lip)
    rim_pts = mouth_outer_pts[-1]
    prev_pts = mouth_outer_pts[-2]
    half_t = RIM_THICK * 0.5

    d_ins = []
    d_ups = []
    for k in range(N_RAD):
        p_prev = rim_pts[(k - 1) % N_RAD]
        p_next = rim_pts[(k + 1) % N_RAD]
        t_th = (p_next - p_prev).normalized()
        t_s = (rim_pts[k] - prev_pts[k]).normalized()
        n_out = t_th.cross(t_s)
        if n_out.length < 1e-6:
            n_out = Vector((math.cos(thetas[k]), math.sin(thetas[k]), 0.0))
        else:
            n_out.normalize()
        rad_in = Vector((-rim_pts[k].x, -rim_pts[k].y, 0.0)).normalized()
        d_in = (-0.65 * n_out + 0.35 * rad_in).normalized()
        d_ins.append(d_in)
        d_ups.append(t_s)

    for ang_deg in (45.0, 90.0, 135.0, 180.0):
        a = math.radians(ang_deg)
        pts = []
        for k in range(N_RAD):
            c_hem = rim_pts[k] + d_ins[k] * half_t
            p = c_hem - d_ins[k] * (half_t * math.cos(a)) + d_ups[k] * (half_t * math.sin(a))
            pts.append(p)
        rings_pts.append(pts)

    # 5. Soft folded inner mouth cavity descending to a gently cupped throat (Z = 0.720 m)
    # Eliminates any harsh pinched spike pole while preserving deep solid cavity walls!
    inner_ss = [0.76, 0.50, 0.24, 0.04]
    for s in inner_ss:
        thick = THROAT_THICK + (RIM_THICK - THROAT_THICK) * s
        raw_out = [mouth_outer_point(th, s) for th in thetas]
        raw_up = [mouth_outer_point(th, min(1.0, s + 0.08)) for th in thetas]
        raw_dn = [mouth_outer_point(th, max(0.0, s - 0.08)) for th in thetas]
        pts = []
        for k in range(N_RAD):
            p = raw_out[k]
            t_th = (raw_out[(k + 1) % N_RAD] - raw_out[(k - 1) % N_RAD]).normalized()
            t_s = (raw_up[k] - raw_dn[k]).normalized()
            n_out = t_th.cross(t_s)
            if n_out.length < 1e-6:
                n_out = Vector((p.x, p.y, 0.0)).normalized()
            else:
                n_out.normalize()
            rad_in = Vector((-p.x, -p.y, 0.0)).normalized()
            d_in = (-0.50 * n_out + 0.50 * rad_in).normalized()
            pin = p + d_in * thick
            r_in = math.hypot(pin.x, pin.y)
            r_out = math.hypot(p.x, p.y)
            _, _, dr_r = _mouth_rim_shape(thetas[k])
            # Soft rounded folded throat well (no sharp spike convergence!)
            r_throat = 0.038 + 0.14 * dr_r
            blend = _smoothstep(0.0, 0.62, s)
            r_final = r_throat + (min(r_in, r_out - thick * 0.75) - r_throat) * blend
            r_final = max(0.024, min(r_final, r_out - 0.0048))
            ang = math.atan2(pin.y, pin.x)
            z_in = pin.z - 0.012 * (1.0 - s)
            pts.append(Vector((r_final * math.cos(ang), r_final * math.sin(ang), z_in)))
        rings_pts.append(pts)

    # Gentle cupped inner throat floor (soft rounded bottom, no spike!)
    throat_ring_pts = [
        Vector((0.018 * math.cos(th), 0.018 * math.sin(th), 0.722)) for th in thetas
    ]
    rings_pts.append(throat_ring_pts)
    v_throat_center = bm.verts.new((0.0, 0.0, 0.720))

    # Build bmesh vertices for all rings
    rings = [[bm.verts.new(p) for p in pts] for pts in rings_pts]

    # Measure real-world belly circumference (ring at z=0.32 m, index 13) for 1:1 metre UVs,
    # and true cumulative vertical meridian arc-length v_m from ground edge (ring 1) upward
    # over the rim and down into the inner cavity!
    belly_pts = rings_pts[13]
    circum_m = sum((belly_pts[(k + 1) % N_RAD] - belly_pts[k]).length for k in range(N_RAD))
    ring_v = [0.0] * len(rings_pts)
    for idx in range(2, len(rings_pts)):
        step_avg = sum((rings_pts[idx][k] - rings_pts[idx - 1][k]).length for k in range(N_RAD)) / N_RAD
        ring_v[idx] = ring_v[idx - 1] + step_avg

    # Stitch all rings with clean quads and seamless continuous metre UVs:
    # - Single vertical UV seam placed cleanly along the stitched +X side seam (k = 0 / N_RAD)
    # - Flat bottom strip (idx == 0) uses planar world (x, y) metre UVs so ground cap never pinches
    for idx in range(len(rings) - 1):
        r0, r1 = rings[idx], rings[idx + 1]
        for k in range(N_RAD):
            kn = (k + 1) % N_RAD
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            if idx == 0:
                for loop in f.loops:
                    p = loop.vert.co
                    loop[uv_layer].uv = (p.x + 0.40, p.y + 0.40)
            else:
                u0 = (k / N_RAD) * circum_m
                u1 = ((k + 1) / N_RAD) * circum_m
                v0 = ring_v[idx]
                v1 = ring_v[idx + 1]
                uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv

    # Flat bottom center fan (planar world metres) & soft inner throat floor fan (planar metres)
    v_top_end = ring_v[-1]
    for k in range(N_RAD):
        kn = (k + 1) % N_RAD
        fb = bm.faces.new((v_bot_center, rings[0][kn], rings[0][k]))
        fb.smooth = True
        for loop in fb.loops:
            p = loop.vert.co
            loop[uv_layer].uv = (p.x + 0.40, p.y + 0.40)

        ft = bm.faces.new((v_throat_center, rings[-1][k], rings[-1][kn]))
        ft.smooth = True
        for loop in ft.loops:
            p = loop.vert.co
            loop[uv_layer].uv = (0.5 * circum_m + p.x, v_top_end + 0.03 + p.y)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = obj_from_bm("BS_sack_body", bm, col, materials=[M("burlap")])
    for p in obj.data.polygons:
        p.use_smooth = True
    obj["bm_keep_uv"] = True
    obj["bm_uv_meters"] = True
    return obj


def _add_braided_tube(bm, uv_layer, pts, radii, closed=False,
                      twist_turns=3.0, braid_depth=0.15, frayed_end=False):
    """Sweep a helicoid-aligned 3-strand braided hemp rope with continuous real-world metre
    tube UVs (u = arc length along rope in metres, v = circumference around rope in metres,
    hidden seam placed cleanly in recessed strand groove k = 0)."""
    n_sides = 9
    m = len(pts)
    if m < 2:
        return
    tans = []
    for i in range(m):
        if closed:
            t = pts[(i + 1) % m] - pts[(i - 1) % m]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == m - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized())

    up_ref = Vector((0.0, 0.0, 1.0))
    if abs(tans[0].dot(up_ref)) > 0.92:
        up_ref = Vector((1.0, 0.0, 0.0))
    n0 = tans[0].cross(up_ref).normalized()
    b0 = tans[0].cross(n0).normalized()

    frames = [(n0, b0)]
    for i in range(1, m):
        t_prev, t_cur = tans[i - 1], tans[i]
        n_prev, b_prev = frames[-1]
        axis = t_prev.cross(t_cur)
        if axis.length > 1e-7:
            axis.normalize()
            ang = math.acos(_clamp(t_prev.dot(t_cur), -1.0, 1.0))
            ca, sa = math.cos(ang), math.sin(ang)
            n_cur = n_prev * ca + axis.cross(n_prev) * sa + axis * axis.dot(n_prev) * (1.0 - ca)
        else:
            n_cur = n_prev.copy()
        n_cur = (n_cur - t_cur * n_cur.dot(t_cur)).normalized()
        b_cur = t_cur.cross(n_cur).normalized()
        frames.append((n_cur, b_cur))

    holo = 0.0
    if closed:
        t_prev, t_cur = tans[-1], tans[0]
        n_prev = frames[-1][0]
        axis = t_prev.cross(t_cur)
        if axis.length > 1e-7:
            axis.normalize()
            ang = math.acos(_clamp(t_prev.dot(t_cur), -1.0, 1.0))
            ca, sa = math.cos(ang), math.sin(ang)
            n_end = n_prev * ca + axis.cross(n_prev) * sa + axis * axis.dot(n_prev) * (1.0 - ca)
        else:
            n_end = n_prev
        n_end = (n_end - t_cur * n_end.dot(t_cur)).normalized()
        holo = math.atan2(n_end.dot(frames[0][1]), n_end.dot(frames[0][0]))

    arc = [0.0]
    for i in range(1, m):
        arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)
    total_len = arc[-1] + ((pts[0] - pts[-1]).length if closed else 0.0)
    total_len = max(total_len, 1e-6)

    turns = round(twist_turns) if closed else twist_turns
    r_avg = (sum(radii) / len(radii)) if isinstance(radii, (list, tuple)) else radii
    circ_m = 2.0 * math.pi * r_avg

    loops = []
    for i in range(m):
        frac = arc[i] / total_len
        n_vec, b_vec = frames[i]
        rot = -holo * frac + 2.0 * math.pi * turns * frac
        cr, sr = math.cos(rot), math.sin(rot)
        nv = n_vec * cr + b_vec * sr
        bv = -n_vec * sr + b_vec * cr

        r_base = radii[i] if isinstance(radii, (list, tuple)) else radii
        depth = braid_depth
        splay = 0.0
        tip_taper = 1.0
        if frayed_end and frac > 0.78:
            splay = _smoothstep(0.78, 0.94, frac)
            if frac > 0.94:
                tip_taper = 1.0 - 0.18 * _smoothstep(0.94, 1.0, frac)

        loop = []
        for k in range(n_sides):
            phi = 2.0 * math.pi * k / n_sides
            is_groove = (k % 3 == 0)
            if is_groove:
                r_loc = r_base * tip_taper * (1.0 - depth * (1.0 + 0.75 * splay))
            else:
                r_loc = r_base * tip_taper * (1.0 + 0.60 * depth + 0.30 * splay)
            pos = pts[i] + (nv * math.cos(phi) + bv * math.sin(phi)) * r_loc
            loop.append(bm.verts.new(pos))
        loops.append(loop)

    seg_count = m if closed else (m - 1)
    fs = []
    for i in range(seg_count):
        a = loops[i]
        b = loops[(i + 1) % m]
        u0 = arc[i]
        u1 = total_len if (closed and i == m - 1) else arc[i + 1]
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            f = bm.faces.new((a[k], a[kn], b[kn], b[k]))
            f.smooth = True
            v0 = (k / n_sides) * circ_m
            v1 = ((k + 1) / n_sides) * circ_m
            uvs = ((u0, v0), (u0, v1), (u1, v1), (u1, v0))
            for lp, uv in zip(f.loops, uvs):
                lp[uv_layer].uv = uv
            fs.append(f)

    if not closed:
        r0 = radii[0] if isinstance(radii, (list, tuple)) else radii
        r1 = radii[-1] if isinstance(radii, (list, tuple)) else radii
        v_start = bm.verts.new(pts[0] - tans[0] * (r0 * 0.42))
        v_end = bm.verts.new(pts[-1] + tans[-1] * (r1 * (0.65 if frayed_end else 0.42)))
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            v0 = (k / n_sides) * circ_m
            v1 = ((k + 1) / n_sides) * circ_m
            vm = 0.5 * (v0 + v1)

            f0 = bm.faces.new((v_start, loops[0][kn], loops[0][k]))
            f0.smooth = True
            for lp, uv in zip(f0.loops, ((-r0, vm), (0.0, v1), (0.0, v0))):
                lp[uv_layer].uv = uv

            f1 = bm.faces.new((v_end, loops[-1][k], loops[-1][kn]))
            f1.smooth = True
            for lp, uv in zip(f1.loops, ((total_len + r1, vm), (total_len, v0), (total_len, v1))):
                lp[uv_layer].uv = uv
            fs.extend((f0, f1))

    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _build_rope(col):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Three taut, snug layered braided hemp coils bridging smoothly across neck pleats
    coil_specs = [
        (0.708, +0.0028, 0.72, 3.0),
        (0.725, +0.0040, 0.78, 3.0),
        (0.742, +0.0018, 0.72, 3.0),
    ]
    n_coil = 27
    for z_mid, tilt_x, embed_ratio, turns in coil_specs:
        pts = []
        for k in range(n_coil):
            th = 2.0 * math.pi * k / n_coil
            z = z_mid - tilt_x * math.cos(th) + 0.0020 * math.sin(2.0 * th)
            p_surf, n_surf = _surface_frame_body(th, z, pleat_scale=0.18)
            pts.append(p_surf + n_surf * (ROPE_RADIUS * embed_ratio))
        _add_braided_tube(bm, uv_layer, pts, ROPE_RADIUS, closed=True,
                          twist_turns=turns, braid_depth=0.15)

    # 2. Chunky tied hemp knot on front-right (+X, -Y matching ref/front.png & ref/hero_3q.png)
    knot_th = math.radians(-43.0)
    knot_z = 0.722
    p_kn, n_kn = _surface_frame_body(knot_th, knot_z, pleat_scale=0.18)
    t_kn = Vector((-n_kn.y, n_kn.x, 0.0)).normalized()
    u_kn = Vector((0.0, 0.0, 1.0))

    knot_bight_a = []
    knot_bight_b = []
    n_kb = 10
    for i in range(n_kb):
        a = 2.0 * math.pi * i / n_kb
        pa = (
            p_kn
            + n_kn * (ROPE_RADIUS * (1.26 + 0.88 * math.cos(a)))
            + t_kn * (0.015 * math.sin(a) - 0.004)
            + u_kn * (0.022 * math.sin(a) + 0.002 * math.cos(a))
        )
        knot_bight_a.append(pa)
        pb = (
            p_kn
            + n_kn * (ROPE_RADIUS * (1.36 + 0.84 * math.cos(a)))
            + t_kn * (0.020 * math.cos(a) + 0.006 * math.sin(a) + 0.005)
            + u_kn * (-0.017 * math.sin(a) + 0.006 * math.cos(a))
        )
        knot_bight_b.append(pb)

    _add_braided_tube(bm, uv_layer, knot_bight_a, ROPE_RADIUS * 1.02, closed=True,
                      twist_turns=1.0, braid_depth=0.14)
    _add_braided_tube(bm, uv_layer, knot_bight_b, ROPE_RADIUS * 0.98, closed=True,
                      twist_turns=1.0, braid_depth=0.14)

    # 3. Two organically curved braided dangling tails resting snugly on the front-right shoulder
    left_tail_tz = [
        (-52.0, 0.720),
        (-58.0, 0.702),
        (-63.5, 0.680),
        (-68.0, 0.654),
        (-71.0, 0.626),
        (-72.5, 0.596),
        (-73.0, 0.566),
        (-73.0, 0.538),
        (-72.5, 0.514),
        (-71.8, 0.502),
    ]
    right_tail_tz = [
        (-37.0, 0.718),
        (-36.5, 0.698),
        (-37.0, 0.676),
        (-38.5, 0.652),
        (-40.0, 0.628),
        (-41.5, 0.604),
        (-42.8, 0.580),
        (-43.8, 0.558),
        (-44.0, 0.542),
        (-43.5, 0.534),
    ]

    for tz_list, twist_t in ((left_tail_tz, 1.7), (right_tail_tz, 1.5)):
        n_samp = 15
        us = [i / (len(tz_list) - 1) for i in range(len(tz_list))]
        th_vals = [p[0] for p in tz_list]
        z_vals = [p[1] for p in tz_list]
        pts = []
        rads = []
        for j in range(n_samp):
            u = j / (n_samp - 1)
            th = math.radians(_pchip(u, us, th_vals))
            z = _pchip(u, us, z_vals)
            p_surf, n_surf = _surface_frame_body(th, z, pleat_scale=1.0)
            r_loc = ROPE_RADIUS * (0.98 - 0.05 * u)
            offset = r_loc * (0.86 if u < 0.12 else 0.70)
            pts.append(p_surf + n_surf * offset)
            rads.append(r_loc)
        _add_braided_tube(bm, uv_layer, pts, rads, closed=False,
                          twist_turns=twist_t, braid_depth=0.17, frayed_end=True)

    obj = obj_from_bm("BS_sack_rope", bm, col, materials=[M("rope")])
    for p in obj.data.polygons:
        p.use_smooth = True
    obj["bm_keep_uv"] = True
    obj["bm_uv_meters"] = True
    return obj


def build(sc, col=None):
    if col is None:
        col = part_coll(sc, "sack")
    _build_sack_body(col)
    _build_rope(col)
