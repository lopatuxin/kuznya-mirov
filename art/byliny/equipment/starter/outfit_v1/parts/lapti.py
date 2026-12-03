"""Dobrynya's starter footwear: authentic low rounded woven linden-bark bast shoes (лапти)
grounded flat at Z=0, crisp spiral-wrapped linen footwraps (онучи) rising under portki cuffs,
and 3D criss-crossing dark brown cord ties (оборы) making 3 clean X-wraps below the portki hem.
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


def _measure_foot_frame(body_obj, bones, side):
    """Measure the exact rotated 2D heel-to-toe coordinate frame and extents of Dobrynya's foot."""
    mw = body_obj.matrix_world
    foot_pts = []
    for v in body_obj.data.vertices:
        p = mw @ v.co
        if (p.x * side) > 0.0 and p.z < 0.098:
            foot_pts.append(p)

    # Heel centroid: backmost 20% in +Y (z < 0.090); Toe centroid: frontmost 20% in -Y (z < 0.055)
    heel_cands = sorted([p for p in foot_pts if p.z < 0.090], key=lambda p: p.y, reverse=True)
    toe_cands = sorted([p for p in foot_pts if p.z < 0.055], key=lambda p: p.y)
    n_h = max(4, len(heel_cands) // 5)
    n_t = max(4, len(toe_cands) // 5)
    p_heel = sum((p for p in heel_cands[:n_h]), Vector((0.0, 0.0, 0.0))) / n_h
    p_toe = sum((p for p in toe_cands[:n_t]), Vector((0.0, 0.0, 0.0))) / n_t

    fwd = Vector((p_toe.x - p_heel.x, p_toe.y - p_heel.y, 0.0)).normalized()
    lat = Vector((-fwd.y, fwd.x, 0.0))
    origin = Vector((p_heel.x, p_heel.y, 0.0))

    ls = [(p - origin).dot(fwd) for p in foot_pts]
    ws = [(p - origin).dot(lat) for p in foot_pts]
    l_min, l_max = min(ls), max(ls)
    w_min, w_max = min(ws), max(ws)

    # Measure heel width specifically so heel cup hugs & encloses the real heel cleanly
    heel_ws = [
        (p - origin).dot(lat)
        for p, lv in zip(foot_pts, ls)
        if lv < l_min + 0.35 * (l_max - l_min)
    ]
    hw_heel = 0.5 * (max(heel_ws) - min(heel_ws)) if heel_ws else 0.048
    hw_fore = 0.5 * (w_max - w_min)

    # Generous sturdy woven enclosure: +22 mm behind bare heel so heel counter wraps full heel + onuchi
    l_back = l_min - 0.022
    l_front = l_max + 0.018
    c_long = 0.5 * (l_back + l_front)
    c_lat = 0.5 * (w_min + w_max)
    center_xy = origin + fwd * c_long + lat * c_lat
    hl = 0.5 * (l_front - l_back)
    hw_max = max(hw_fore + 0.015, hw_heel + 0.022)

    return {
        "origin": origin,
        "center_xy": center_xy,
        "fwd": fwd,
        "lat": lat,
        "l_min": l_min,
        "l_max": l_max,
        "l_back": l_back,
        "l_front": l_front,
        "c_long": c_long,
        "c_lat": c_lat,
        "hl": hl,
        "hw_max": hw_max,
        "heel_w_ratio": min(0.96, max(0.84, (hw_heel + 0.020) / hw_max)),
    }


def _build_onuchi_and_obory(bm, uv_layer, shin_bvh, p_leg, p_foot, foot_frame, side):
    """Build spiral linen footwraps (онучи) tucked cleanly INSIDE the bast shoe heel cup at the bottom
    (Z=0.036..0.078), rising with sculpted helical wrap ridges up to 0.408 under portki cuffs,
    plus crisp 3D obory cords starting right above the woven heel counter (Z=0.076) and anchoring
    into the left/right side rims of the bast shoe."""
    n_seg = 28
    n_z = 28
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))

    z_bot = 0.036
    z_top = 0.408
    zs = [z_bot + (z_top - z_bot) * k / (n_z - 1) for k in range(n_z)]
    onuchi_rings = []
    onuchi_radii = []
    centers = []

    origin = foot_frame["origin"]
    fwd = foot_frame["fwd"]
    lat = foot_frame["lat"]
    # Strict rear boundary inside the woven bast shoe heel cup so onuchi can NEVER poke out behind!
    l_heel_inner_limit = foot_frame["l_back"] + 0.012

    for k, z in enumerate(zs):
        c = _interp_shin_center(p_leg, p_foot, z)
        centers.append(c)
        r_body = bf.sample_ring_radii(
            shin_bvh, c, axis_u, axis_v, n_seg, r_max=0.20, min_r=0.034, smooth_passes=3
        )
        ring = []
        r_out_list = []
        t_h = k / (n_z - 1)
        # Smoothly taper wrap thickness inward inside the bast shoe cup (z < 0.088)
        t_ankle = max(0.0, min(1.0, (z - 0.056) / (0.092 - 0.056)))
        t_ankle_s = t_ankle * t_ankle * (3.0 - 2.0 * t_ankle)

        for i in range(n_seg):
            theta = 2.0 * math.pi * i / n_seg
            phase = (7.0 * t_h + side * theta / (2.0 * math.pi)) % 1.0
            wrap_ridge = t_ankle_s * (0.0042 * (1.0 - phase) + 0.0014 * math.sin(math.pi * phase))
            if z > 0.35:
                taper = 0.008
            else:
                taper = -0.001 + 0.0115 * t_ankle_s
            r = max(0.030, r_body[i] + taper + wrap_ridge)
            pt = c + axis_u * (math.cos(theta) * r) + axis_v * (math.sin(theta) * r)

            # Below ankle top (Z <= 0.086), clamp rear heel points strictly inside the bast shoe cup!
            if z < 0.088:
                rel = Vector((pt.x - origin.x, pt.y - origin.y, 0.0))
                lv = rel.dot(fwd)
                if lv < l_heel_inner_limit:
                    wv = rel.dot(lat)
                    clamped_xy = origin + fwd * l_heel_inner_limit + lat * wv
                    pt = Vector((clamped_xy.x, clamped_xy.y, z))
                    r = math.hypot(pt.x - c.x, pt.y - c.y)

            r_out_list.append(r)
            ring.append(pt)
        onuchi_rings.append(ring)
        onuchi_radii.append(r_out_list)

    u_o = [i / n_seg * 1.5 for i in range(n_seg + 1)]
    v_o = [k / (n_z - 1) * 2.6 for k in range(n_z)]
    bf.add_loft_rings(bm, uv_layer, onuchi_rings, u_coords=u_o, v_coords=v_o, mat_index=1, closed_u=True)

    def onuchi_point(z, theta, extra=0.0038):
        t = max(0.0, min(1.0, (z - z_bot) / (z_top - z_bot)))
        kf = t * (n_z - 1)
        k0 = min(n_z - 2, int(math.floor(kf)))
        k1 = k0 + 1
        fk = kf - k0

        th_norm = (theta % (2.0 * math.pi)) / (2.0 * math.pi)
        if_ = th_norm * n_seg
        i0 = int(math.floor(if_)) % n_seg
        i1 = (i0 + 1) % n_seg
        fi = if_ - math.floor(if_)

        c = centers[k0].lerp(centers[k1], fk)
        p00 = onuchi_rings[k0][i0]
        p01 = onuchi_rings[k0][i1]
        p10 = onuchi_rings[k1][i0]
        p11 = onuchi_rings[k1][i1]
        p0 = p00.lerp(p01, fi)
        p1 = p10.lerp(p11, fi)
        p = p0.lerp(p1, fk)
        rad = Vector((p.x - c.x, p.y - c.y, 0.0))
        d = rad.normalized() if rad.length > 1e-6 else Vector((math.cos(theta), math.sin(theta), 0.0))
        return Vector((p.x + d.x * extra, p.y + d.y * extra, z))

    # 3D Criss-crossing obory cords: start cleanly RIGHT ABOVE the woven heel counter (Z=0.078)
    # so cords hug the ankle snugly and never float behind the heel!
    cord_r = 0.0040
    z_start = 0.078
    z_end = 0.324
    turns = 2.25
    n_pts = 80
    for direction in (1.0, -1.0):
        theta0 = 0.0 if direction > 0 else math.pi
        pts = []
        for s in range(n_pts + 1):
            t = s / n_pts
            z = z_start + (z_end - z_start) * t
            th = theta0 + direction * turns * 2.0 * math.pi * t
            extra = 0.0032 if direction > 0 else 0.0048
            pts.append(onuchi_point(z, th, extra=extra))
        bf.add_tube_along_curve(bm, uv_layer, pts, cord_r, n_sides=7, mat_index=2, u_scale=1.0, v_scale=14.0, cap_ends=True)

    # Top horizontal binding wrap strictly below portki cuff (Z = 0.326)
    ring_pts = [onuchi_point(0.326, 2.0 * math.pi * s / 28, extra=0.0042) for s in range(29)]
    bf.add_tube_along_curve(bm, uv_layer, ring_pts, cord_r, n_sides=7, mat_index=2, u_scale=1.0, v_scale=12.0, cap_ends=False)

    # Bottom ankle collar tie right above the woven heel rim (Z = 0.078) cleanly anchoring the obory
    ank_pts = [onuchi_point(0.078, 2.0 * math.pi * s / 28, extra=0.0034) for s in range(29)]
    bf.add_tube_along_curve(bm, uv_layer, ank_pts, cord_r * 0.95, n_sides=7, mat_index=2, u_scale=1.0, v_scale=10.0, cap_ends=False)


def _build_lapot_shoe(bm, uv_layer, foot_frame, side):
    """Build authentic low, broad, smoothly rounded woven linden-bark bast shoe (лапоть)
    aligned along Dobrynya's real heel-to-toe foot axis, with a full enclosing heel counter
    cupping the heel + tucked-in onuchi cleanly and grounded flat at Z=0."""
    center_xy = foot_frame["center_xy"]
    fwd = foot_frame["fwd"]
    lat = foot_frame["lat"]
    hl = foot_frame["hl"]
    hw_max = foot_frame["hw_max"]
    heel_w_ratio = foot_frame["heel_w_ratio"]

    def footprint_xy(phi, inset=0.0, vamp_shrink=1.0):
        """Smooth super-ellipse Rus' bast shoe in rotated (fwd, lat) frame:
        phi = +pi/2 -> heel (-fwd), phi = -pi/2 -> toe (+fwd).
        Uses metric `inset` around the heel & sides so the heel counter NEVER pulls forward off the heel!"""
        c = math.cos(phi)
        s = math.sin(phi)  # +1 at heel, -1 at toe
        n_exp = 2.3 if s < 0 else 2.1
        sc = math.copysign(abs(c) ** (2.0 / n_exp), c)
        ss = math.copysign(abs(s) ** (2.0 / n_exp), s)
        t_long = 0.5 * (1.0 - s)  # 0 at heel, 1 at toe

        width_scale = heel_w_ratio + (1.03 - heel_w_ratio) * math.sin(math.pi * min(1.0, t_long * 1.12))
        rx = max(0.012, hw_max * width_scale + inset)
        ry = max(0.025, hl + inset)

        # Only pull inward strongly on the forefoot (t_long > 0.42) to dome the woven toe vamp
        if vamp_shrink < 1.0:
            v_blend = max(0.0, min(1.0, (t_long - 0.38) / 0.35))
            v_blend = v_blend * v_blend * (3.0 - 2.0 * v_blend)
            s_eff = 1.0 - (1.0 - vamp_shrink) * v_blend
            rx *= s_eff
            # Pull toe tip back slightly to close the domed vamp, while keeping heel counter firmly in place
            long_off = (-ss * ry) * (1.0 - 0.28 * (1.0 - vamp_shrink) * v_blend)
        else:
            long_off = -ss * ry

        lat_off = sc * rx
        p = center_xy + fwd * long_off + lat * lat_off
        return p.x, p.y, t_long

    n_perim = 40

    def wall_top_z(t_long):
        # Full sturdy heel counter (76 mm) sloping smoothly down to midfoot (56 mm) and rounded toe vamp
        if t_long < 0.38:
            u = t_long / 0.38
            return 0.076 - 0.020 * (u * u * (3.0 - 2.0 * u))
        elif t_long < 0.72:
            return 0.056 + 0.008 * math.sin(math.pi * (t_long - 0.38) / 0.34)
        else:
            u = (t_long - 0.72) / 0.28
            return 0.056 * (1.0 - 0.28 * u * u)

    # Ring sequence with metric `inset` (m): heel counter stays strictly behind the heel!
    ring_specs = [
        # (h_frac, inset_m, vamp_shrink, dome_toe_lift, inner_drop)
        (0.00, -0.008, 1.00, 0.000, 0.000),  # 0: flat grounded sole perimeter (Z=0.000)
        (0.08, -0.002, 1.00, 0.000, 0.000),  # 1: sole outer corner bevel
        (0.32,  0.003, 1.00, 0.000, 0.000),  # 2: sturdy lower woven belly
        (0.64,  0.002, 1.00, 0.000, 0.000),  # 3: mid woven side & heel wall
        (0.88, -0.001, 1.00, 0.000, 0.000),  # 4: upper side & heel counter wall
        (1.00, -0.005, 0.94, 0.003, 0.000),  # 5: rolled top woven welt crest
        (0.95, -0.011, 0.76, 0.009, 0.006),  # 6: inner welt / rounded toe vamp dome
        (0.88, -0.014, 0.54, 0.011, 0.016),  # 7: inner woven toe hood / heel lining
        (0.62, -0.016, 0.38, 0.000, 0.022),  # 8: tucked interior insole edge under onuchi
    ]

    shoe_rings = []
    for li, (hf, inset_m, v_sh, dlift, idrop) in enumerate(ring_specs):
        ring = []
        for i in range(n_perim):
            phi = 2.0 * math.pi * i / n_perim
            x, y, t_long = footprint_xy(phi, inset=inset_m, vamp_shrink=v_sh)
            z_sole = 0.0 if t_long < 0.86 else 0.006 * (((t_long - 0.86) / 0.14) ** 2)
            z_top = wall_top_z(t_long)
            z = z_sole + (z_top - z_sole) * hf
            # Dome front toe vamp up smoothly; tuck back heel lining slightly downward inside cup
            if li >= 5 and t_long > 0.45:
                u_v = math.sin(0.5 * math.pi * min(1.0, (t_long - 0.45) / 0.45))
                z += dlift * u_v
            elif idrop > 0.0 and t_long < 0.42:
                u_h = 1.0 - t_long / 0.42
                z -= idrop * u_h
            z = max(0.0, z)
            ring.append(Vector((x, y, z)))
        shoe_rings.append(ring)

    u_s = [i / n_perim * 3.0 for i in range(n_perim + 1)]
    v_s = [li / (len(ring_specs) - 1) * 1.1 for li in range(len(ring_specs))]
    grid_s = bf.add_loft_rings(bm, uv_layer, shoe_rings, u_coords=u_s, v_coords=v_s, mat_index=0, closed_u=True)

    # Cap flat grounded sole at Z=0.000
    sole_center = bm.verts.new(Vector((center_xy.x, center_xy.y, 0.0)))
    for i in range(n_perim):
        i_next = (i + 1) % n_perim
        try:
            f = bm.faces.new((grid_s[0][i_next], grid_s[0][i], sole_center))
            f.smooth = False
            f.material_index = 0
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass

    # Cap smooth interior insole deep inside the shoe cup (with planar woven UV so no flat patch ever shows!)
    top_center_xy = center_xy + fwd * 0.008
    top_center = bm.verts.new(Vector((top_center_xy.x, top_center_xy.y, 0.036)))
    for i in range(n_perim):
        i_next = (i + 1) % n_perim
        try:
            f = bm.faces.new((grid_s[-1][i], grid_s[-1][i_next], top_center))
            f.smooth = True
            f.material_index = 0
            for loop in f.loops:
                rel = loop.vert.co - Vector((center_xy.x, center_xy.y, 0.0))
                loop[uv_layer].uv = (rel.dot(lat) * 6.0 + 0.5, rel.dot(fwd) * 6.0 + 0.5)
        except ValueError:
            pass

    # Clean diagonal instep tie cords crossing smoothly over the foot vamp in the rotated foot frame!
    instep_c = center_xy - fwd * 0.010
    for sign in (-1.0, 1.0):
        pts_in = []
        for s in range(11):
            t = s / 10.0
            ang = math.pi * t
            p_xy = instep_c + lat * (math.cos(ang) * (hw_max * 0.90)) + fwd * (sign * (t - 0.5) * 0.045)
            pts_in.append(Vector((p_xy.x, p_xy.y, 0.054 + math.sin(ang) * 0.024)))
        bf.add_tube_along_curve(bm, uv_layer, pts_in, 0.0038, n_sides=7, mat_index=2, u_scale=1.0, v_scale=10.0, cap_ends=True)


def _fix_lapti_heel_weights(obj, foot_frames):
    """Lock the woven bast shoe shell (mat 0) and tucked-in lower onuchi (Z <= 0.068) strictly
    to Foot/ToeBase (zero Leg shear inside the shoe!) and blend Foot->Leg smoothly across the
    ankle (Z=0.068..0.118) so the onuchi heel can NEVER pull out of the bast shoe during animation."""
    mesh = obj.data
    shoe_verts = set()
    for p in mesh.polygons:
        if p.material_index == 0:
            for vi in p.vertices:
                shoe_verts.add(vi)

    for side, prefix in ((1.0, "mixamorig:Left"), (-1.0, "mixamorig:Right")):
        leg_vg = obj.vertex_groups.get(prefix + "Leg")
        foot_vg = obj.vertex_groups.get(prefix + "Foot")
        toe_vg = obj.vertex_groups.get(prefix + "ToeBase")
        if not (leg_vg and foot_vg):
            continue
        leg_idx, foot_idx = leg_vg.index, foot_vg.index
        toe_idx = toe_vg.index if toe_vg else -1
        ff = foot_frames[side]
        origin = ff["origin"]
        fwd = ff["fwd"]
        l_ball = ff["l_min"] + 0.62 * (ff["l_max"] - ff["l_min"])

        for v in mesh.vertices:
            if (v.co.x * side) <= 0.0:
                continue
            z = v.co.z
            is_shoe = v.index in shoe_verts

            # Read current weights on this vertex
            w_map = {g.group: g.weight for g in v.groups if g.weight > 1e-6}
            if is_shoe or z <= 0.068:
                # Woven bast shoe & tucked-in onuchi bottom: 0% Leg weight! Rigidly follow Foot/ToeBase!
                moved = w_map.pop(leg_idx, 0.0)
                if moved > 0.0:
                    w_map[foot_idx] = w_map.get(foot_idx, 0.0) + moved
                # Also keep rear/midfoot (behind ball of foot) 100% Foot (no ToeBase pull on heel)
                lv = Vector((v.co.x - origin.x, v.co.y - origin.y, 0.0)).dot(fwd)
                if lv < l_ball and toe_idx in w_map:
                    t_moved = w_map.pop(toe_idx, 0.0)
                    w_map[foot_idx] = w_map.get(foot_idx, 0.0) + t_moved
                if not w_map:
                    w_map[foot_idx] = 1.0
            elif z < 0.118:
                # Smooth monotonic Foot -> Leg transition across the ankle joint
                t = (z - 0.068) / (0.118 - 0.068)
                t_s = t * t * (3.0 - 2.0 * t)
                fl_sum = w_map.get(foot_idx, 0.0) + w_map.get(leg_idx, 0.0)
                if fl_sum > 1e-5:
                    w_map[leg_idx] = fl_sum * t_s
                    w_map[foot_idx] = fl_sum * (1.0 - t_s)

            # Re-normalize and write back
            total = sum(w_map.values())
            if total > 1e-6:
                for g_idx in list(w_map.keys()):
                    w_map[g_idx] /= total
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([v.index])
            for g_idx, w in w_map.items():
                if w > 1e-4:
                    obj.vertex_groups[g_idx].add([v.index], w, "REPLACE")


def build(scene, col, body_obj, armature_obj, materials):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    foot_frames = {}

    for side in (1.0, -1.0):
        bones = _leg_foot_bones(armature_obj, side)
        foot_frame = _measure_foot_frame(body_obj, bones, side)
        foot_frames[side] = foot_frame
        shin_bvh = bf.build_bvh_filtered(
            body_obj, predicate=lambda c, s=side: (c.x * s) > 0.0 and c.z < 0.52
        )
        _build_onuchi_and_obory(bm, uv_layer, shin_bvh, bones["leg"], bones["foot"], foot_frame, side)
        _build_lapot_shoe(bm, uv_layer, foot_frame, side)

    obj = bf.create_mesh_object("Byliny_Lapti", bm, col, materials=materials)
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=2)
    _fix_lapti_heel_weights(obj, foot_frames)
    return obj
