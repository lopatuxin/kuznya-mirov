"""Head piece for lean bandit Light Raider (rev 2 — reviewer-clean):
- Smooth organic shaggy hair dome hugging skull cleanly (no boxy crown)
- Forehead bangs & side/back locks emerging strictly UNDER the headband (zero piercing!)
- Headband positioned properly on forehead above eyebrows, lighter dusty charcoal for 40 px/m readability
- Closed manifold rear cloth knot + two flexible hanging ribbon tails on dyn_band_L/R_01..03.
"""
import math
import bmesh
from mathutils import Vector

import dims
import body_fit as bf


def _add_soft_lock(bm, uv_layer, pts, widths, thicknesses, out_dir, mat_index=0):
    n = len(pts)
    od = out_dir.normalized() if out_dir.length > 1e-6 else Vector((0.0, 1.0, 0.0))
    rings = []
    v_coords = [i / (n - 1) for i in range(n - 1)]
    for i in range(n - 1):
        t = (pts[i + 1] - pts[i]).normalized()
        side = t.cross(od)
        if side.length < 1e-5:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        nrm = side.cross(t).normalized()
        hw = 0.5 * widths[i]
        ht = 0.5 * thicknesses[i]
        c = pts[i]
        rings.append([
            c - side * hw,
            c + nrm * ht,
            c + side * hw,
            c - nrm * ht,
        ])

    grid = bf.add_loft_rings(
        bm, uv_layer, rings,
        u_coords=[0.0, 0.25, 0.5, 0.75, 1.0],
        v_coords=v_coords,
        mat_index=mat_index, closed_u=True,
    )
    try:
        fr = bm.faces.new(list(reversed(grid[0])))
        fr.smooth = True
        fr.material_index = mat_index
        for l in fr.loops:
            l[uv_layer].uv = (0.5, 0.0)
    except ValueError:
        pass
    v_tip = bm.verts.new(pts[-1])
    last = grid[-1]
    for i in range(4):
        try:
            ft = bm.faces.new((last[i], last[(i + 1) % 4], v_tip))
            ft.smooth = True
            ft.material_index = mat_index
            for l in ft.loops:
                l[uv_layer].uv = (0.5, 1.0)
        except ValueError:
            pass


def build(scene, col, body_obj, armature_obj, materials=None):
    if materials is None:
        materials = [dims.M("hair"), dims.M("headband")]

    head_bvh = bf.build_bvh_filtered(body_obj, predicate=lambda c: c.z >= 1.44)
    hx, hy = 0.0034, 0.0040

    def _skull_r(z, ct, st):
        center = Vector((hx, hy, min(z, 1.702)))
        d = Vector((ct, st, 0.0))
        loc, _, _, _ = head_bvh.ray_cast(center + d * 0.24, -d, 0.28)
        r = (loc - center).dot(d) if loc is not None else 0.084
        if z > 1.702:
            top_f = max(0.0, 1.0 - ((z - 1.702) / 0.036) ** 1.65)
            r = min(r, 0.070 * math.sqrt(top_f) + 0.012)
        return r

    def _band_center_z(st):
        # Forehead (-Y, st=-1): Z=1.654 (cleanly ABOVE eyebrows!), back (+Y, st=+1): Z=1.620
        u_front = 0.5 * (1.0 - st)
        return 1.620 + 0.034 * u_front

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Rounded organic hair dome hugging bare scalp (snug under headband, softly layered on crown)
    n_u = 28
    n_lat = 8
    z_crown = dims.HEAD_TOP_Z + 0.017  # 1.737 m (natural hair lift, not boxy!)
    cap_rings = []
    for j in range(n_lat):
        t_lat = j / (n_lat - 1)
        ring = []
        for i in range(n_u):
            theta = 2.0 * math.pi * i / n_u
            ct, st = math.cos(theta), math.sin(theta)
            u_front = 0.5 * (1.0 - st)
            # Bottom hairline: high above brows in front (1.646), dipping at sides/nape (1.515)
            z_bot = 1.515 + 0.132 * (u_front ** 1.6)
            z = z_bot + (z_crown - z_bot) * (t_lat ** 0.86)

            r_sk = _skull_r(z, ct, st)
            bz = _band_center_z(st)
            # Strictly tucked inside headband band zone so hair NEVER pierces headband!
            band_pinch = 1.0 - 0.45 * math.exp(-((z - bz) / 0.024) ** 2)
            base_t = (0.011 + 0.008 * math.sin(math.pi * t_lat) + 0.003 * (1.0 - u_front)) * band_pinch
            # Gentle rounded strand waves on upper crown (above headband only)
            above_band = max(0.0, min(1.0, (z - (bz + 0.016)) / 0.025))
            wave = above_band * (0.0042 * math.cos(11.0 * theta + 1.1 * t_lat)
                                 + 0.0024 * math.sin(17.0 * theta - 0.9 * t_lat))
            r = max(0.010, r_sk + base_t + wave)
            ring.append(Vector((hx + ct * r, hy + st * r, z)))
        cap_rings.append(ring)

    grid_cap = bf.add_loft_rings(
        bm, uv_layer, cap_rings,
        u_coords=[i / n_u * 2.0 for i in range(n_u + 1)],
        v_coords=[j / (n_lat - 1) for j in range(n_lat)],
        mat_index=0, closed_u=True,
    )
    v_crown = bm.verts.new(Vector((hx, hy, z_crown + 0.005)))
    v_inner = bm.verts.new(Vector((hx, hy, 1.575)))
    for i in range(n_u):
        i_n = (i + 1) % n_u
        try:
            f = bm.faces.new((grid_cap[-1][i], grid_cap[-1][i_n], v_crown))
            f.smooth = True; f.material_index = 0
            for l in f.loops: l[uv_layer].uv = (0.5, 1.0)
        except ValueError: pass
        try:
            f = bm.faces.new((grid_cap[0][i_n], grid_cap[0][i], v_inner))
            f.smooth = True; f.material_index = 0
            for l in f.loops: l[uv_layer].uv = (0.5, 0.0)
        except ValueError: pass

    # 2. Soft low-profile tousled upper locks lying snugly on the rounded crown ABOVE the headband
    for k in range(10):
        ang = 2.0 * math.pi * k / 10.0 + 0.25
        ct, st = math.cos(ang), math.sin(ang)
        bz = _band_center_z(st)
        p0 = Vector((hx + ct * 0.022, hy + st * 0.022, z_crown))
        r1 = _skull_r(1.708, ct, st) + 0.016
        p1 = Vector((hx + ct * r1, hy + st * r1, 1.714 + 0.004 * (k % 2)))
        z2 = max(bz + 0.024, 1.676)
        r2 = _skull_r(z2, ct, st) + 0.017
        p2 = Vector((hx + ct * r2, hy + st * r2, z2))
        # Soft wispy flicked tip stopping just above the top rim of the headband
        z3 = bz + 0.016 + 0.004 * (k % 2)
        r3 = r2 + 0.009
        p3 = Vector((hx + ct * r3, hy + st * r3, z3))
        _add_soft_lock(bm, uv_layer, [p0, p1, p2, p3],
                       widths=[0.032, 0.036, 0.024], thicknesses=[0.008, 0.009, 0.006],
                       out_dir=Vector((ct, st, 0.70)), mat_index=0)

    # 3. Subtle forehead wisps emerging STRICTLY from underneath the bottom rim of the headband (staying above brows!)
    for k in range(4):
        frac = (k - 1.5) / 1.5
        ang = -0.5 * math.pi + frac * 0.48
        ct, st = math.cos(ang), math.sin(ang)
        bz = _band_center_z(st)
        r0 = _skull_r(bz - 0.012, ct, st) + 0.006  # strictly inside headband inner radius!
        p0 = Vector((hx + ct * r0, hy + st * r0, bz - 0.008))
        p1 = Vector((hx + ct * (r0 + 0.004), hy + st * (r0 + 0.004), bz - 0.020))
        p2 = Vector((hx + ct * (r0 + 0.003) + frac * 0.004, hy + st * (r0 + 0.003), bz - 0.030 - 0.004 * (k % 2)))
        _add_soft_lock(bm, uv_layer, [p0, p1, p2],
                       widths=[0.018, 0.014], thicknesses=[0.005, 0.004],
                       out_dir=Vector((ct, st, 0.0)), mat_index=0)

    # 4. Overlapping shaggy side & nape locks starting cleanly UNDER the headband bottom rim (zero piercing!)
    for k in range(14):
        ang = -0.10 * math.pi + 1.20 * math.pi * (k / 13.0)
        ct, st = math.cos(ang), math.sin(ang)
        bz = _band_center_z(st)
        # Root tucked cleanly inside the bottom edge of headband
        r0 = _skull_r(bz - 0.012, ct, st) + 0.008
        r1 = _skull_r(1.565, ct, st) + 0.016 + (0.006 if abs(ct) > 0.72 else 0.002)
        z_drop = 0.095 + 0.022 * ((k % 3) / 2.0)
        p0 = Vector((hx + ct * r0, hy + st * r0, bz - 0.008))
        p1 = Vector((hx + ct * r1, hy + st * r1, bz - 0.042))
        p2 = Vector((hx + ct * (r1 + 0.006), hy + st * (r1 + 0.006), bz - 0.075))
        p3 = Vector((hx + ct * (r1 + 0.010), hy + st * (r1 + 0.010), bz - z_drop))
        _add_soft_lock(bm, uv_layer, [p0, p1, p2, p3],
                       widths=[0.036, 0.032, 0.020], thicknesses=[0.011, 0.010, 0.007],
                       out_dir=Vector((ct, st, 0.0)), mat_index=0)

    # 5. Weathered cloth headband wrapping cleanly over forehead & above ears (outer radius strictly outside hair!)
    n_hb = 28
    prof = [
        (-1.00, 0.000),
        (-1.00, 0.009),
        (-0.30, 0.0125),
        (0.30, 0.0125),
        (1.00, 0.009),
        (1.00, 0.000),
    ]
    hb_rings = []
    for p_z, p_dr in prof:
        ring = []
        for i in range(n_hb):
            theta = 2.0 * math.pi * i / n_hb
            ct, st = math.cos(theta), math.sin(theta)
            u_front = 0.5 * (1.0 - st)
            zc = _band_center_z(st)
            half_h = 0.0165 + 0.0014 * math.sin(4.0 * theta)
            z = zc + p_z * half_h
            r_b = _skull_r(zc, ct, st)
            r_base = r_b + 0.014 + 0.004 * (1.0 - u_front)
            fold = 0.0014 * math.sin(6.0 * theta + p_z * 2.0)
            r = r_base + p_dr + fold
            ring.append(Vector((hx + ct * r, hy + st * r, z)))
        hb_rings.append(ring)

    hb_grid = [[bm.verts.new(p) for p in ring] for ring in hb_rings]
    n_p = len(prof)
    for pj in range(n_p):
        pj_n = (pj + 1) % n_p
        for i in range(n_hb):
            i_n = (i + 1) % n_hb
            try:
                f = bm.faces.new((hb_grid[pj][i], hb_grid[pj][i_n], hb_grid[pj_n][i_n], hb_grid[pj_n][i]))
                f.smooth = True
                f.material_index = 1
                u0, u1 = i / n_hb * 4.0, (i + 1) / n_hb * 4.0
                v0, v1 = pj / n_p, (pj + 1) / n_p
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    # 6. Prominent closed manifold cloth knot at back of head (zero open boundary edges!)
    knot_c = Vector((hx, 0.118, 1.620))
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.020)
    k_verts = ret["verts"]
    for v in k_verts:
        v.co.x = knot_c.x + v.co.x * 1.15
        v.co.y = knot_c.y + v.co.y * 0.80
        v.co.z = knot_c.z + v.co.z * 0.90
    k_set = set(k_verts)
    for f in bm.faces:
        if all(v in k_set for v in f.verts):
            f.smooth = True
            f.material_index = 1
            for l in f.loops:
                p = l.vert.co - knot_c
                l[uv_layer].uv = (0.5 + p.x * 12.0, 0.5 + p.z * 12.0)

    # 7. Two flexible hanging headband ribbon tails (dyn_band_L_01..03 and dyn_band_R_01..03)
    ribbon_vert_sets = {"dyn_band_L": [], "dyn_band_R": []}
    for cid, side_sign in (("dyn_band_L", 1.0), ("dyn_band_R", -1.0)):
        cfg = dims.DYN_CHAINS[cid]
        c_pts = [Vector(p) for p in cfg["pts"]]
        samples, widths = [], []
        n_samp = 9
        for s in range(n_samp):
            u = s / (n_samp - 1)
            seg_f = u * (len(c_pts) - 1)
            idx = min(len(c_pts) - 2, int(seg_f))
            p = c_pts[idx].lerp(c_pts[idx + 1], seg_f - idx)
            p.y += 0.004 * math.sin(u * math.pi * 2.0)
            p.x += side_sign * 0.003 * math.sin(u * math.pi)
            samples.append(p)
            w = 0.017 + 0.015 * (u ** 0.75)
            if s == n_samp - 1:
                w *= 0.84
            widths.append(w)

        bm.verts.ensure_lookup_table()
        v_before = len(bm.verts)
        side_dir = Vector((0.96, -0.28 * side_sign, 0.0))
        bf.add_ribbon_strip(bm, uv_layer, samples, widths, thickness=0.0040, side_dir=side_dir, mat_index=1)
        bm.verts.ensure_lookup_table()
        ribbon_vert_sets[cid] = list(range(v_before, len(bm.verts)))

    obj = bf.create_mesh_object("BLR_head", bm, col, materials=materials)

    vg_head = bf.ensure_vertex_group(obj, "mixamorig:Head")
    vg_head.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    for cid in ("dyn_band_L", "dyn_band_R"):
        cfg = dims.DYN_CHAINS[cid]
        bf.assign_chain_weights(
            obj, ribbon_vert_sets[cid],
            parent_bone=cfg["parent"], chain_bones=cfg["bones"], chain_pts=cfg["pts"], root_blend=0.0,
        )

    bf.limit_and_normalize_weights(obj, max_influences=4)
    bf.bind_to_armature(obj, armature_obj)
    return obj
