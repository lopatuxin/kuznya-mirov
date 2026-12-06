"""Authentic Rus' lapti (woven bast shoes with closed rounded toe hood), smooth anatomical linen onuchi,
and continuous criss-cross obory cords projected directly onto the actual onuchi surface:
- Closed rounded woven toe hood (головка) covering front ~45% of foot (broad rounded Russian toe silhouette!)
- Snug foot-hugging walls (+9 mm bast thickness over real foot anatomy), flat Z=0.000 sole
- Smooth rolled woven mouth rim dipping gently at mid-arch and rising smoothly around heel counter
- Seamless calf -> ankle -> instep onuchi loft (zero horizontal ankle shelf, zero heel/sidewall poke-through!)
- Two continuous obory cords anchored inside the bast side rims, crossing in a crisp unbroken X directly
  on the linen instep surface, wrapping behind the ankle, and spiralling tightly up the calves
- Unified spatial Foot/ToeBase/Leg weights across shoe + onuchi + obory for clean running & walking flex!
"""
import math
import bmesh
from mathutils import Vector

import dims
import body_fit as bf


def _leg_foot_bones(armature_obj, side):
    prefix = "mixamorig:Left" if side > 0 else "mixamorig:Right"
    mw = armature_obj.matrix_world
    bones = armature_obj.data.bones
    return {
        "leg": mw @ bones[prefix + "Leg"].head_local,
        "foot": mw @ bones[prefix + "Foot"].head_local,
        "toe": mw @ bones[prefix + "ToeBase"].head_local,
        "toe_end": mw @ bones[prefix + "Toe_End"].head_local,
    }


def _interp_shin_center(p_leg, p_foot, z):
    t = 0.0 if abs(p_leg.z - p_foot.z) < 1e-6 else max(0.0, min(1.0, (p_leg.z - z) / (p_leg.z - p_foot.z)))
    p = p_leg.lerp(p_foot, t)
    return Vector((p.x, p.y, z))


def _measure_foot_profile(body_obj, side):
    """Measure the exact bare-foot longitudinal profile (centerline, width, top height) on `side`."""
    mw = body_obj.matrix_world
    foot_pts = [mw @ v.co for v in body_obj.data.vertices if (mw @ v.co).x * side > 0.02 and (mw @ v.co).z < 0.115]
    low_pts = [p for p in foot_pts if p.z < 0.085]

    heel_cands = sorted([p for p in low_pts if p.z < 0.075], key=lambda p: p.y, reverse=True)
    toe_cands = sorted([p for p in low_pts if p.z < 0.045], key=lambda p: p.y)
    n_h = max(4, len(heel_cands) // 5)
    n_t = max(4, len(toe_cands) // 5)
    p_heel = sum((p for p in heel_cands[:n_h]), Vector((0.0, 0.0, 0.0))) / n_h
    p_toe = sum((p for p in toe_cands[:n_t]), Vector((0.0, 0.0, 0.0))) / n_t

    fwd = Vector((p_toe.x - p_heel.x, p_toe.y - p_heel.y, 0.0)).normalized()
    lat = Vector((-fwd.y, fwd.x, 0.0))
    origin = Vector((p_heel.x, p_heel.y, 0.0))

    ls = [(p - origin).dot(fwd) for p in low_pts]
    ws = [(p - origin).dot(lat) for p in low_pts]
    l_raw_min, l_raw_max = min(ls), max(ls)

    l_back = l_raw_min - 0.011
    l_front = l_raw_max + 0.012
    foot_len = l_front - l_back

    n_st = 13
    w_mid_arr, hw_arr, ztop_arr = [], [], []
    all_l = [(p - origin).dot(fwd) for p in foot_pts]
    all_w = [(p - origin).dot(lat) for p in foot_pts]
    for k in range(n_st):
        s = k / (n_st - 1)
        l_val = l_back + s * foot_len
        band = [
            (w, p.z)
            for p, lv, w in zip(foot_pts, all_l, all_w)
            if abs(lv - l_val) <= 0.028 and p.z <= (0.095 if s > 0.35 else 0.085)
        ]
        if band:
            w_lo = min(w for w, _ in band)
            w_hi = max(w for w, _ in band)
            w_mid_arr.append(0.5 * (w_lo + w_hi))
            hw_arr.append(0.5 * (w_hi - w_lo) + 0.010)
            ztop_arr.append(max(z for _, z in band))
        else:
            w_mid_arr.append(0.5 * (min(ws) + max(ws)))
            hw_arr.append(0.045)
            ztop_arr.append(0.045)

    for _ in range(3):
        w_mid_arr = [w_mid_arr[0]] + [0.25 * w_mid_arr[i - 1] + 0.5 * w_mid_arr[i] + 0.25 * w_mid_arr[i + 1] for i in range(1, n_st - 1)] + [w_mid_arr[-1]]
        hw_arr = [hw_arr[0]] + [0.25 * hw_arr[i - 1] + 0.5 * hw_arr[i] + 0.25 * hw_arr[i + 1] for i in range(1, n_st - 1)] + [hw_arr[-1]]
        ztop_arr = [ztop_arr[0]] + [0.25 * ztop_arr[i - 1] + 0.5 * ztop_arr[i] + 0.25 * ztop_arr[i + 1] for i in range(1, n_st - 1)] + [ztop_arr[-1]]

    # Keep broad rounded Russian bast shoe toe & snug heel width
    hw_arr[0] = max(0.042, min(hw_arr[0], hw_arr[1] * 0.90))
    hw_arr[-1] = max(0.046, hw_arr[-2] * 0.90)

    def sample(s):
        s_c = max(0.0, min(1.0, s))
        f = s_c * (n_st - 1)
        i0 = min(n_st - 2, int(f))
        t = f - i0
        wm = w_mid_arr[i0] * (1.0 - t) + w_mid_arr[i0 + 1] * t
        hw = hw_arr[i0] * (1.0 - t) + hw_arr[i0 + 1] * t
        zt = ztop_arr[i0] * (1.0 - t) + ztop_arr[i0 + 1] * t
        return wm, hw, zt

    def to_world(s, w_off, z):
        l_val = l_back + s * foot_len
        wm, _, _ = sample(s)
        return origin + fwd * l_val + lat * (wm + w_off) + Vector((0.0, 0.0, z))

    return {
        "origin": origin,
        "fwd": fwd,
        "lat": lat,
        "l_back": l_back,
        "l_front": l_front,
        "foot_len": foot_len,
        "sample": sample,
        "to_world": to_world,
    }


def _shoe_planform_pt(fp, alpha):
    """Broad rounded Russian bast shoe outer outline (no pointy tip!) for polar angle `alpha`."""
    s_c = 0.30
    ca, sa = math.cos(alpha), math.sin(alpha)
    # Smooth ellipse-like longitudinal progress with broad rounded toe (superellipse exponent ~0.92)
    if ca >= 0.0:
        s_out = s_c + (1.0 - s_c) * (ca ** 0.90)
    else:
        s_out = s_c - s_c * ((-ca) ** 0.92)
    _, hw, _ = fp["sample"](s_out)
    # Slightly squarer-rounded toe box (exponent 0.72 on |sin| near toe so nose is broad & round like ref/front.png!)
    exp_w = 0.72 if ca > 0.0 else 0.84
    w_out = (1.0 if sa >= 0.0 else -1.0) * hw * (abs(sa) ** exp_w)
    return s_out, w_out


def _shoe_mouth_pt(fp, alpha):
    """Smooth C2-continuous oval mouth opening (вырез) in rear ~55% of shoe; front ~45% is closed woven toe hood."""
    s_c = 0.30
    ca, sa = math.cos(alpha), math.sin(alpha)
    s_m = s_c + (0.24 * ca if ca >= 0.0 else 0.22 * ca)
    _, hw_m, zt_m = fp["sample"](s_m)
    w_frac = 0.78 if ca <= 0.0 else (0.78 - 0.10 * ca)
    w_m = hw_m * w_frac * sa

    # Smooth U-shaped rim height with zero corners: arched over instep throat, low mid-arch, raised heel cup
    z_throat = min(0.068, max(0.060, zt_m + 0.006))
    if ca >= 0.0:
        z_m = 0.044 + (z_throat - 0.044) * (ca * ca)
    else:
        z_m = 0.044 + (0.064 - 0.044) * (ca * ca)
    return s_m, w_m, z_m


def _build_bast_shoe(bm, uv_layer, fp, side):
    """Build ONE watertight, closed-toe Russian bast shoe (лапоть) with rounded woven toe hood,
    thick rolled rim, snug walls, heel cup, and flat Z=0.000 sole."""
    n_u = 24
    sample = fp["sample"]
    to_world = fp["to_world"]

    ring_specs = [
        ("in_lip",  -0.06),
        ("rim",      0.00),
        ("hood_1",   0.28),
        ("hood_2",   0.56),
        ("hood_3",   0.82),
        ("belly",    1.00),
        ("low_wall", 1.00),
        ("sole_bev", 0.96),
        ("sole_0",   0.86),
    ]

    rings = [[] for _ in ring_specs]
    for i in range(n_u):
        alpha = 2.0 * math.pi * i / n_u
        ca, sa = math.cos(alpha), math.sin(alpha)
        s_m, w_m, z_m = _shoe_mouth_pt(fp, alpha)
        s_o, w_o = _shoe_planform_pt(fp, alpha)
        # C2-smooth front blend so toe hood transitions seamlessly into sidewalls with zero corner peaks
        front_blend = (0.5 * (1.0 + ca)) ** 2.2

        for r_idx, (r_name, t_r) in enumerate(ring_specs):
            if r_name == "in_lip":
                s_v = s_m - (s_o - s_m) * 0.06
                w_v = w_m * 0.91
                z_v = z_m - 0.011
            elif r_name == "rim":
                s_v, w_v, z_v = s_m, w_m, z_m
            elif r_name in ("hood_1", "hood_2", "hood_3"):
                t_w = t_r ** 0.80
                s_v = s_m + (s_o - s_m) * t_r
                w_v = w_m + (w_o - w_m) * t_w
                _, _, zt = sample(s_v)
                z_wall = z_m * (1.0 - 0.58 * t_r) + 0.025 * (0.58 * t_r) + 0.003 * math.sin(math.pi * t_r)
                z_dome_top = max(0.029, zt + 0.010)
                z_hood = z_m * (1.0 - t_r) + 0.028 * t_r + 0.012 * math.sin(math.pi * t_r)
                z_hood = max(z_hood, z_dome_top * (1.0 - 0.22 * (t_r ** 3)))
                z_v = z_wall * (1.0 - front_blend) + z_hood * front_blend
            elif r_name == "belly":
                s_v = s_o
                w_v = w_o * 1.02
                z_v = 0.025 + 0.005 * max(0.0, -ca)
            elif r_name == "low_wall":
                s_v = 0.30 + (s_o - 0.30) * 0.995
                w_v = w_o * 1.00
                z_v = 0.013
            elif r_name == "sole_bev":
                s_v = 0.30 + (s_o - 0.30) * 0.96
                w_v = w_o * 0.94
                z_v = 0.005
            else:
                s_v = 0.30 + (s_o - 0.30) * 0.89
                w_v = w_o * 0.84
                z_v = 0.000
            rings[r_idx].append(to_world(s_v, w_v, z_v))

    belly_r = rings[5]
    u_coords = [0.0]
    for i in range(n_u):
        u_coords.append(u_coords[-1] + (belly_r[(i + 1) % n_u] - belly_r[i]).length * 3.8)

    grid = [[bm.verts.new(p) for p in ring] for ring in rings]
    v_merid = []
    for i in range(n_u):
        col_v = [0.0]
        for j in range(1, len(rings)):
            col_v.append(col_v[-1] + (rings[j][i] - rings[j - 1][i]).length * 3.8)
        v_merid.append(col_v)

    for j in range(len(rings) - 1):
        for i in range(n_u):
            i_n = (i + 1) % n_u
            a, b, c_v, d = grid[j][i], grid[j][i_n], grid[j + 1][i_n], grid[j + 1][i]
            try:
                f = bm.faces.new((a, b, c_v, d))
                f.smooth = True
                f.material_index = 0
                uvs = (
                    (u_coords[i], v_merid[i][j]),
                    (u_coords[i + 1], v_merid[i_n][j]),
                    (u_coords[i + 1], v_merid[i_n][j + 1]),
                    (u_coords[i], v_merid[i][j + 1]),
                )
                for l, uv in zip(f.loops, uvs):
                    l[uv_layer].uv = uv
            except ValueError:
                pass

    v_sole = bm.verts.new(to_world(0.45, 0.0, 0.000))
    for i in range(n_u):
        i_n = (i + 1) % n_u
        try:
            fs = bm.faces.new((grid[-1][i], grid[-1][i_n], v_sole))
            fs.smooth = False
            fs.material_index = 0
            for l in fs.loops:
                l[uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass

    v_in = bm.verts.new(to_world(0.30, 0.0, 0.032))
    for i in range(n_u):
        i_n = (i + 1) % n_u
        try:
            fi = bm.faces.new((grid[0][i_n], grid[0][i], v_in))
            fi.smooth = True
            fi.material_index = 1
            for l in fi.loops:
                l[uv_layer].uv = (0.5, 0.1)
        except ValueError:
            pass


def _build_onuchi_and_obory(bm, uv_layer, shin_bvh, p_leg, p_foot, fp, side):
    """Build smooth continuous linen onuchi (zero ankle shelf, zero bast wall poke-through!)
    and project both criss-cross obory cords directly onto the actual onuchi surface."""
    n_seg = 16
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))

    # A. Calf & upper ankle wrap starting at z=0.118 (above ankle flare -> zero sharp horizontal shelf!)
    z_shin_lo = 0.118
    z_top = dims.ONUCHI_TOP_Z
    n_z = 11
    zs = [z_shin_lo + (z_top - z_shin_lo) * k / (n_z - 1) for k in range(n_z)]
    calf_rings = []

    for k, z in enumerate(zs):
        c = _interp_shin_center(p_leg, p_foot, z)
        r_body = bf.sample_ring_radii(
            shin_bvh, c, axis_u, axis_v, n_seg, r_max=0.15, min_r=0.026, smooth_passes=3
        )
        t_z = (z - z_shin_lo) / (z_top - z_shin_lo)
        ring = []
        for i in range(n_seg):
            theta = 2.0 * math.pi * i / n_seg
            ct, st = math.cos(theta), math.sin(theta)
            phase = (z * 19.0 + (theta / (2.0 * math.pi)) * side) % 1.0
            ledge = 0.0028 * (1.0 - phase) if phase < 0.85 else 0.0007
            ease = 0.0055 + 0.0020 * math.sin(math.pi * t_z)
            r = r_body[i] + ease + ledge
            ring.append(Vector((c.x + ct * r, c.y + st * r, z)))
        calf_rings.append(ring)

    # B. Smooth ankle -> instep -> inside-toe-hood rings (interpolated cleanly from calf_rings[0]!)
    to_world = fp["to_world"]
    sample = fp["sample"]
    fwd = fp["fwd"]
    lat = fp["lat"]

    def _instep_ring(s_b, s_f, w_sc, z_b, z_f):
        s_mid = 0.5 * (s_b + s_f)
        ds = 0.5 * (s_f - s_b)
        ring = []
        for i in range(n_seg):
            theta = 2.0 * math.pi * i / n_seg
            d_xy = Vector((math.cos(theta), math.sin(theta), 0.0))
            df = d_xy.dot(fwd)
            dl = d_xy.dot(lat)
            s_v = s_mid + ds * df
            _, hw, zt = sample(s_v)
            w_v = dl * hw * w_sc
            u_f = 0.5 * (1.0 + df)
            z_v = z_b * (1.0 - u_f) + z_f * u_f
            if df > 0.0 and s_v > 0.48:
                z_v = min(z_v, max(0.030, zt + 0.004))
            ring.append(to_world(s_v, w_v, z_v))
        return ring

    # Deep inside toe hood (ring 0), throat mouth (ring 1), mid instep (ring 2), smooth ankle blend (ring 3)
    r_toe_in = _instep_ring(0.14, 0.68, 0.62, 0.036, 0.044)
    r_throat = _instep_ring(0.11, 0.56, 0.68, 0.056, 0.064)
    r_instep = _instep_ring(0.11, 0.44, 0.70, 0.078, 0.084)
    # Blend ring seamlessly between r_instep and calf_rings[0] so ankle transition has ZERO crease!
    r_ankle_mid = [r_instep[i].lerp(calf_rings[0][i], 0.50) for i in range(n_seg)]

    all_rings = [r_toe_in, r_throat, r_instep, r_ankle_mid] + calf_rings
    n_all = len(all_rings)
    ring_centers = [sum(r, Vector()) / n_seg for r in all_rings]

    u_o = [i / n_seg * 2.0 for i in range(n_seg + 1)]
    v_o = [k / (n_all - 1) * 3.0 for k in range(n_all)]
    grid_o = bf.add_loft_rings(bm, uv_layer, all_rings, u_coords=u_o, v_coords=v_o, mat_index=1, closed_u=True)

    v_bot = bm.verts.new(to_world(0.42, 0.0, 0.036))
    v_top = bm.verts.new(ring_centers[-1])
    for i in range(n_seg):
        i_n = (i + 1) % n_seg
        try:
            f = bm.faces.new((grid_o[0][i_n], grid_o[0][i], v_bot))
            f.material_index = 1
            for l in f.loops: l[uv_layer].uv = (0.5, 0.0)
        except ValueError: pass
        try:
            f = bm.faces.new((grid_o[-1][i], grid_o[-1][i_n], v_top))
            f.material_index = 1
            for l in f.loops: l[uv_layer].uv = (0.5, 1.0)
        except ValueError: pass

    def _onuchi_grid_pt(k_float, theta_val, out_offset=0.0024):
        """Sample the EXACT 3D surface of `all_rings` at continuous ring index `k_float` in [0..n_all-1]
        and azimuth `theta_val`, pushed strictly outward by `out_offset` so cords NEVER sink inside cloth!"""
        kc = max(0.0, min(n_all - 1.0001, k_float))
        k0 = int(kc)
        k1 = min(n_all - 1, k0 + 1)
        tk = kc - k0

        a_norm = (theta_val % (2.0 * math.pi)) / (2.0 * math.pi) * n_seg
        i0 = int(a_norm) % n_seg
        i1 = (i0 + 1) % n_seg
        ta = a_norm - int(a_norm)

        p0 = all_rings[k0][i0].lerp(all_rings[k0][i1], ta)
        p1 = all_rings[k1][i0].lerp(all_rings[k1][i1], ta)
        p = p0.lerp(p1, tk)

        # True local outward surface normal from tangent around ring x tangent along leg
        p_prev = all_rings[k0][(i0 - 1) % n_seg].lerp(all_rings[k1][(i0 - 1) % n_seg], tk)
        p_next = all_rings[k0][(i1 + 1) % n_seg].lerp(all_rings[k1][(i1 + 1) % n_seg], tk)
        t_u = (p_next - p_prev)
        t_v = (p1 - p0) if k1 > k0 else Vector((0.0, 0.0, 1.0))
        nrm = t_u.cross(t_v)
        c_mid = ring_centers[k0].lerp(ring_centers[k1], tk)
        if nrm.length < 1e-6:
            nrm = (p - c_mid)
        else:
            nrm.normalize()
            if nrm.dot(p - c_mid) < 0.0:
                nrm = -nrm
        return p + nrm * out_offset

    # Find ring index corresponding to z_cord_top = 0.398 (just below portki cuff Z=0.405)
    z_cord_top = 0.398
    t_top_shin = max(0.0, min(1.0, (z_cord_top - z_shin_lo) / (z_top - z_shin_lo)))
    k_top = 4.0 + t_top_shin * (n_z - 1)

    # C. Two continuous unbroken obory cords projected directly onto the onuchi mesh!
    # Forward direction angle in world XY (around -pi/2)
    th_fwd = math.atan2(fwd.y, fwd.x)
    th_lat_pos = math.atan2(lat.y, lat.x)  # +lat side (approx 0 = +X)

    for dir_sign in (1.0, -1.0):
        # Continuous 32-point curve directly on the actual onuchi surface from deep inside bast rim (k=0.75)
        # crossing cleanly across the front instep (th_fwd, k≈1.9) in a crisp X and spiralling up calf to k_top!
        extra_r = 0.0032 if dir_sign > 0 else 0.0020
        th_start = th_fwd + dir_sign * (0.44 * math.pi)
        sweep = -dir_sign
        n_c = 32
        total_sweep = 3.75 * math.pi
        surf_pts = []
        for idx in range(n_c):
            t = idx / (n_c - 1)
            k_f = 0.85 + (k_top - 0.85) * (t ** 1.04)
            th_v = th_start + sweep * (total_sweep * t)
            surf_pts.append(_onuchi_grid_pt(k_f, th_v, out_offset=extra_r))

        # Anchor tail smoothly downward into the bast rim directly along the cord's tangent (zero kink!)
        t_entry = (surf_pts[0] - surf_pts[1]).normalized()
        p_anchor = surf_pts[0] + t_entry * 0.014 + Vector((0.0, 0.0, -0.010))
        pts = [p_anchor] + surf_pts
        bf.add_tube_along_curve(bm, uv_layer, pts, 0.0034, n_sides=4, mat_index=2, u_scale=1.0, v_scale=5.0, cap_ends=True)

    # Top horizontal binding ring tucked cleanly below portki cuff
    band_pts = [_onuchi_grid_pt(k_top, 2.0 * math.pi * s / 18.0, out_offset=0.0026) for s in range(19)]
    bf.add_tube_along_curve(bm, uv_layer, band_pts, 0.0035, n_sides=4, mat_index=2, u_scale=1.0, v_scale=5.0, cap_ends=True)


def build(scene, col, body_obj, armature_obj, materials=None):
    if materials is None:
        materials = [dims.M("lapti"), dims.M("onuchi"), dims.M("obory")]

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    for side in (1.0, -1.0):
        bones = _leg_foot_bones(armature_obj, side)
        shin_bvh = bf.build_bvh_filtered(
            body_obj, predicate=lambda c, s=side: (c.x * s) > 0.0 and c.z < 0.54
        )
        fp = _measure_foot_profile(body_obj, side)
        _build_bast_shoe(bm, uv_layer, fp, side)
        _build_onuchi_and_obory(bm, uv_layer, shin_bvh, bones["leg"], bones["foot"], fp, side)

    obj = bf.create_mesh_object("BLR_lapti", bm, col, materials=materials)
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=2)

    # Unified spatial weights across bast shoe + inner onuchi + obory cords below Z=0.150
    # so ankle & toe flex in exact lockstep during Бег & Ходьба!
    for v in obj.data.vertices:
        p = v.co
        if p.z < 0.150:
            pref = "mixamorig:Left" if p.x >= 0.0 else "mixamorig:Right"
            vg_foot = bf.ensure_vertex_group(obj, pref + "Foot")
            vg_leg = bf.ensure_vertex_group(obj, pref + "Leg")
            vg_toe = bf.ensure_vertex_group(obj, pref + "ToeBase")
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([v.index])
            if p.z <= 0.088:
                t_toe = max(0.0, min(0.85, (-p.y - 0.045) / 0.065))
                if t_toe > 0.02:
                    vg_foot.add([v.index], 1.0 - t_toe, "REPLACE")
                    vg_toe.add([v.index], t_toe, "REPLACE")
                else:
                    vg_foot.add([v.index], 1.0, "REPLACE")
            else:
                t_leg = (p.z - 0.088) / (0.150 - 0.088)
                vg_foot.add([v.index], 1.0 - t_leg, "REPLACE")
                vg_leg.add([v.index], t_leg, "REPLACE")

    bf.limit_and_normalize_weights(obj, max_influences=4)
    bf.bind_to_armature(obj, armature_obj)
    return obj
