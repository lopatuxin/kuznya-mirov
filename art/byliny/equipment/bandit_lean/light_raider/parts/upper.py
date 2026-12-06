"""Upper garment assembly for lean bandit Light Raider (rev 2 — reviewer-clean):
1. Coarse weathered linen shirt with true visible V-neck opening, snug rolled elbow cuffs,
   narrow inverted-V side hem slits (zero wide holes / zero torn inner strips!), trimmed skirt flare,
   and blended dynamic hem chains (dyn_hem_F/B/L/R_01..02).
2. Continuous welded dark-brown leather vest (single smooth outer radius across waist->chest->shoulders->back,
   zero horizontal step shelf, clean turned-in thickness rims instead of wasted hidden inner faces),
   criss-cross chest lacing, and clearly raised front-left & back-right stitched patches (0% buried).
3. Tight spiral dark leather forearm wraps tucked seamlessly into rolled shirt cuffs.
4. Snug cylindrical waist belt (no flared cone) with forged iron buckle, hanging belt strap (dyn_belt_tail),
   broad snug front-right leather pouch attached directly to belt (dyn_pouch_01, zero floating peg),
   and front-left sheathed knife clearing both shirt hem and forearm during run & walk (dyn_sheath_01).
"""
import math
import bmesh
from mathutils import Euler, Matrix, Vector

import dims
import body_fit as bf

_body_ref = [None]


def _torso_center_y(bvh, z):
    p_front, _, _, _ = bvh.ray_cast(Vector((0.003, -0.45, z)), Vector((0.0, 1.0, 0.0)), 0.9)
    p_back, _, _, _ = bvh.ray_cast(Vector((0.003, 0.45, z)), Vector((0.0, -1.0, 0.0)), 0.9)
    if p_front is not None and p_back is not None:
        return 0.5 * (p_front.y + p_back.y)
    return 0.015


def _arm_axis(armature_obj, side):
    prefix = "mixamorig:Left" if side > 0 else "mixamorig:Right"
    mw = armature_obj.matrix_world
    bones = armature_obj.data.bones
    pts = []
    for suffix in ("Shoulder", "Arm", "ForeArm", "Hand"):
        b = bones.get(prefix + suffix)
        if b is not None:
            pts.append(mw @ b.head_local)
    return pts


def _interp_arm_center(pts, x_val):
    ax = abs(x_val)
    for i in range(len(pts) - 1):
        x0, x1 = abs(pts[i].x), abs(pts[i + 1].x)
        if x0 <= ax <= x1 or i == len(pts) - 2:
            t = 0.0 if abs(x1 - x0) < 1e-6 else max(0.0, min(1.0, (ax - x0) / (x1 - x0)))
            p = pts[i].lerp(pts[i + 1], t)
            return Vector((x_val, p.y, p.z))
    p = pts[-1]
    return Vector((x_val, p.y, p.z))


def _build_linen_shirt(bm, uv_layer, torso_bvh, full_bvh, shoulder_bvh, armature_obj):
    n_seg = 30
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))
    cx0 = 0.0034

    z_levels = [
        dims.HEM_Z,          # 0: 0.695 bottom hem
        0.735,               # 1: lower skirt
        dims.HEM_SLIT_TOP_Z, # 2: 0.785 narrow inverted-V side slit apex
        0.840,               # 3: mid skirt
        0.895,               # 4: upper hip
        0.928,               # 5: below belt
        dims.BELT_CENTER_Z,  # 6: 0.950 belt cinch
        0.978,               # 7: above belt
        1.035,               # 8: lower torso
        1.105,               # 9: ribs
        1.180,               # 10: lower chest
        1.255,               # 11: mid chest
        1.325,               # 12: upper chest
        1.385,               # 13: collarbone
        1.425,               # 14: trapezius slope
        1.452,               # 15: neck opening rim
    ]

    base_rings = []
    centers = []
    for j in range(14):
        z = z_levels[j]
        cy = 0.015 if z < 0.88 else _torso_center_y(torso_bvh, min(z, 1.38))
        c = Vector((cx0, cy, z))
        centers.append(c)
        bvh = torso_bvh if z >= 0.89 else full_bvh
        r_raw = bf.sample_ring_radii(bvh, c, axis_u, axis_v, n_seg, r_max=0.40, min_r=0.05, smooth_passes=4)
        if z < 0.89:
            for _ in range(8):
                r_raw = [
                    max(r_raw[i], 0.25 * r_raw[(i - 1) % n_seg] + 0.5 * r_raw[i] + 0.25 * r_raw[(i + 1) % n_seg])
                    for i in range(n_seg)
                ]
        base_rings.append(r_raw)

    belt_r = list(base_rings[6])

    outer_rings = []
    outer_radii = []
    for j in range(14):
        z = z_levels[j]
        c = centers[j]
        r_body = base_rings[j]
        ring = []
        r_row = []
        for i in range(n_seg):
            theta = 2.0 * math.pi * i / n_seg
            ct, st = math.cos(theta), math.sin(theta)
            rb = r_body[i]
            z_pt = z

            if z < dims.BELT_CENTER_Z:
                t_sk = (dims.BELT_CENTER_Z - z) / (dims.BELT_CENTER_Z - dims.HEM_Z)
                # Generous clearance strictly over front thighs (-Y) only, tapering smoothly at sides so side-hip sheath stays clear!
                front_mask = max(0.0, (-st - 0.15) / 0.85)
                front_extra = 0.018 * (front_mask ** 1.3) * (0.35 + 0.65 * t_sk)
                ease = 0.018 + 0.042 * (t_sk ** 0.85) + front_extra
                bell_min = belt_r[i] + 0.018 + 0.052 * t_sk + front_extra * 0.6
                pleat = (0.25 + 0.75 * t_sk) * (
                    0.0045 * math.cos(6.0 * theta + 0.3)
                    + 0.0026 * math.sin(10.0 * theta - 0.7)
                )
                r = max(rb + ease, bell_min) + pleat
                # Narrow sculpted inverted-V notch at left (+X, i=0) & right (-X, i=n_seg//2) sides!
                side_peak = max(0.0, (abs(ct) - 0.94) / 0.06)
                if j == 0:
                    z_pt += 0.052 * (side_peak ** 1.4) + 0.0035 * math.sin(7.0 * theta + 0.5)
                elif j == 1:
                    z_pt += 0.022 * (side_peak ** 1.4) + 0.0015 * math.sin(7.0 * theta + 0.5)
            elif z <= 0.990:
                r = rb + 0.011 + 0.0015 * math.cos(8.0 * theta)
            else:
                ease = 0.015 if z < 1.30 else 0.013
                fold = 0.0028 * math.cos(7.0 * theta + z * 8.0)
                r = rb + ease + fold
                # Keep front collarbone safely ABOVE hidden body_torso boundary (Z=1.3632) -> zero chest hole!
                if j == 13:
                    front_v = max(0.0, (-st - 0.72) / 0.28)
                    z_pt -= 0.010 * (front_v ** 1.3)

            ring.append(Vector((c.x + ct * r, c.y + st * r, z_pt)))
            r_row.append(r)
        outer_rings.append(ring)
        outer_radii.append(r_row)

    # Smooth shoulder yoke (j=14, 15) into open neckline strictly overlapping body_head (>= Z=1.396 in front!)
    neck_cy = 0.014
    neck_ring = []
    for i in range(n_seg):
        theta = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(theta), math.sin(theta)
        u_front = 0.5 * (1.0 - st)
        front_v = max(0.0, (-st - 0.65) / 0.35)
        # Front center Z = 1.464 - 0.022 - 0.042 = 1.400 m (37 mm above body_torso top 1.3632 m -> zero gap!)
        z_neck = 1.464 - 0.022 * (u_front ** 1.6) - 0.042 * (front_v ** 1.4)
        rx_n = 0.094
        ry_n = 0.072 if st < 0 else 0.084
        r_n = (rx_n * ry_n) / math.hypot(ry_n * ct, rx_n * st)
        neck_ring.append(Vector((cx0 + ct * r_n, neck_cy + st * r_n, z_neck)))

    ring13 = outer_rings[13]
    yoke_mid = []
    for i in range(n_seg):
        p = ring13[i].lerp(neck_ring[i], 0.52)
        p.z -= 0.005
        hit, _, _, _ = shoulder_bvh.ray_cast(Vector((p.x, p.y, 1.62)), Vector((0.0, 0.0, -1.0)), 0.40)
        if hit is not None and hit.z < 1.440:
            p.z = max(p.z, min(hit.z + 0.004, neck_ring[i].z - 0.006))
        yoke_mid.append(p)
    outer_rings.append(yoke_mid)
    outer_rings.append(neck_ring)

    # Clean turned-in hem thickness lip (1.6 cm tucked inward) and neck rim
    hem_inner = []
    for i in range(n_seg):
        p = outer_rings[0][i]
        c = centers[0]
        d = Vector((p.x - c.x, p.y - c.y, 0.0))
        hem_inner.append(Vector((c.x + d.x * 0.94, c.y + d.y * 0.94, p.z + 0.018)))
    neck_inner = []
    for i in range(n_seg):
        p = neck_ring[i]
        d = Vector((p.x - cx0, p.y - neck_cy, 0.0))
        neck_inner.append(Vector((cx0 + d.x * 0.92, neck_cy + d.y * 0.92, p.z - 0.012)))

    all_rings = [hem_inner] + outer_rings + [neck_inner]
    grid = [[bm.verts.new(p) for p in ring] for ring in all_rings]

    u_coords = [i / n_seg * 2.4 for i in range(n_seg + 1)]
    for j in range(len(all_rings) - 1):
        v0 = j / (len(all_rings) - 1) * 2.2
        v1 = (j + 1) / (len(all_rings) - 1) * 2.2
        for i in range(n_seg):
            i_n = (i + 1) % n_seg
            a, b, c_v, d = grid[j][i], grid[j][i_n], grid[j + 1][i_n], grid[j + 1][i]
            try:
                f = bm.faces.new((a, b, c_v, d))
                f.smooth = True
                f.material_index = 0
                for loop, uv in zip(f.loops, ((u_coords[i], v0), (u_coords[i + 1], v0), (u_coords[i + 1], v1), (u_coords[i], v1))):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    hem_verts = [v for j in range(0, 6) for v in grid[j]]

    # Snug rolled elbow-length sleeves (soft bunched cloth roll, NO flared trumpet cone!)
    n_slv = 16
    for side in (1.0, -1.0):
        arm_bvh = bf.build_bvh_filtered(
            _body_ref[0],
            predicate=lambda c, s=side: (c.x * s) > 0.10 and 1.15 < c.z < 1.48,
        )
        pts = _arm_axis(armature_obj, side)
        x_abs = [0.150, 0.205, 0.265, 0.325, 0.385, 0.432, 0.452, 0.464, 0.462, 0.448]
        slv_rings = []
        ax_u = Vector((0.0, 1.0, 0.0))
        ax_v = Vector((0.0, 0.0, 1.0))
        for k, xa in enumerate(x_abs):
            xv = side * xa
            c = _interp_arm_center(pts, xv)
            r_b = bf.sample_ring_radii(arm_bvh, c, ax_u, ax_v, n_slv, r_max=0.15, min_r=0.032, smooth_passes=3)
            ring = []
            for i in range(n_slv):
                theta = 2.0 * math.pi * i / n_slv
                ct, st = math.cos(theta), math.sin(theta)
                rb = r_b[i]
                if k == 0:
                    ease = 0.010
                elif k <= 4:
                    ease = 0.016 + 0.004 * math.sin(math.pi * k / 5.0) + 0.003 * math.cos(5.0 * theta + k)
                elif k in (5, 6, 7):
                    # Subtle rounded cloth cuff roll (+10..12 mm over forearm wraps, snug!)
                    bulge = (0.008, 0.014, 0.011)[k - 5]
                    ease = 0.011 + bulge + 0.0018 * math.cos(6.0 * theta)
                elif k == 8:
                    ease = 0.010  # hugs right onto leather forearm wrap -> zero dark gap!
                else:
                    ease = 0.005
                r = rb + ease
                ring.append(Vector((xv, c.y + ct * r, c.z + st * r)))
            slv_rings.append(ring)

        u_s = [i / n_slv * 1.6 for i in range(n_slv + 1)]
        v_s = [k / (len(x_abs) - 1) * 1.5 for k in range(len(x_abs))]
        bf.add_loft_rings(bm, uv_layer, slv_rings, u_coords=u_s, v_coords=v_s, mat_index=0, closed_u=True, flip=(side < 0))

    return hem_verts, z_levels[:14], centers, outer_radii


def _sample_shirt_r(z_levels, centers, outer_radii, z, theta):
    n_seg = len(outer_radii[0])
    if z <= z_levels[0]:
        j0, j1, tz = 0, 0, 0.0
    elif z >= z_levels[-1]:
        j0, j1, tz = len(z_levels) - 1, len(z_levels) - 1, 0.0
    else:
        j0 = 0
        while j0 < len(z_levels) - 2 and z_levels[j0 + 1] < z:
            j0 += 1
        j1 = j0 + 1
        tz = (z - z_levels[j0]) / max(1e-6, z_levels[j1] - z_levels[j0])

    a = (theta % (2.0 * math.pi)) / (2.0 * math.pi) * n_seg
    i0 = int(a) % n_seg
    i1 = (i0 + 1) % n_seg
    ta = a - int(a)
    r0 = outer_radii[j0][i0] * (1.0 - ta) + outer_radii[j0][i1] * ta
    r1 = outer_radii[j1][i0] * (1.0 - ta) + outer_radii[j1][i1] * ta
    return centers[j0].lerp(centers[j1], tz), r0 * (1.0 - tz) + r1 * tz


def _build_leather_vest(bm, uv_layer, z_levels, centers, outer_radii, shoulder_bvh):
    """Build ONE continuous, welded dark-brown leather jerkin with a uniform radial offset (VEST_DR=0.0145)
    from waist through chest/back to arched shoulder straps — zero horizontal step shelf, zero hidden
    double-sided interior bloat, crisp turned-in thickness rims along all exposed edges, criss-cross chest
    lacing, and raised stitched patches sitting strictly +4.5 mm OUTSIDE the vest."""
    VEST_DR = 0.0145
    RIM_IN = 0.0045  # turned-in edge thickness (10 mm leather thickness rim)

    def _add_single_panel_with_rims(pts_out, pts_in, mat_idx=1,
                                    rim_u0=False, rim_u1=False, rim_v0=False, rim_v1=False,
                                    u_rep=1.0, v_rep=1.2):
        nv, nu = len(pts_out), len(pts_out[0])
        vo = [[bm.verts.new(p) for p in r] for r in pts_out]
        for j in range(nv - 1):
            v0, v1 = j / (nv - 1) * v_rep, (j + 1) / (nv - 1) * v_rep
            for i in range(nu - 1):
                u0, u1 = i / (nu - 1) * u_rep, (i + 1) / (nu - 1) * u_rep
                try:
                    f = bm.faces.new((vo[j][i], vo[j][i + 1], vo[j + 1][i + 1], vo[j + 1][i]))
                    f.smooth = True; f.material_index = mat_idx
                    for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        l[uv_layer].uv = uv
                except ValueError:
                    pass
        # Turn in ONLY exposed edges to give solid leather rim thickness without doubling hidden interior tris!
        if rim_u0:
            vi_col = [bm.verts.new(pts_in[j][0]) for j in range(nv)]
            for j in range(nv - 1):
                try:
                    fe = bm.faces.new((vo[j][0], vo[j + 1][0], vi_col[j + 1], vi_col[j]))
                    fe.smooth = True; fe.material_index = mat_idx
                    for l in fe.loops: l[uv_layer].uv = (0.0, 0.5)
                except ValueError: pass
        if rim_u1:
            vi_col = [bm.verts.new(pts_in[j][-1]) for j in range(nv)]
            for j in range(nv - 1):
                try:
                    fe = bm.faces.new((vo[j + 1][-1], vo[j][-1], vi_col[j], vi_col[j + 1]))
                    fe.smooth = True; fe.material_index = mat_idx
                    for l in fe.loops: l[uv_layer].uv = (1.0, 0.5)
                except ValueError: pass
        if rim_v0:
            vi_row = [bm.verts.new(pts_in[0][i]) for i in range(nu)]
            for i in range(nu - 1):
                try:
                    fe = bm.faces.new((vo[0][i + 1], vo[0][i], vi_row[i], vi_row[i + 1]))
                    fe.smooth = True; fe.material_index = mat_idx
                    for l in fe.loops: l[uv_layer].uv = (0.5, 0.0)
                except ValueError: pass
        if rim_v1:
            vi_row = [bm.verts.new(pts_in[-1][i]) for i in range(nu)]
            for i in range(nu - 1):
                try:
                    fe = bm.faces.new((vo[-1][i], vo[-1][i + 1], vi_row[i + 1], vi_row[i]))
                    fe.smooth = True; fe.material_index = mat_idx
                    for l in fe.loops: l[uv_layer].uv = (0.5, 1.0)
                except ValueError: pass
        return vo

    def _vest_pt(z, th, dr_extra=0.0):
        ct, st = math.cos(th), math.sin(th)
        c, r_sh = _sample_shirt_r(z_levels, centers, outer_radii, min(z, z_levels[-1]), th)
        t_col = max(0.0, (z - 1.36) / (1.43 - 1.36))
        r_use = r_sh * (1.0 - 0.03 * t_col)
        seam_ridge = 0.0020 if abs(th - 0.5 * math.pi) < 0.07 else 0.0
        p_o = Vector((c.x + ct * (r_use + VEST_DR + seam_ridge + dr_extra),
                      c.y + st * (r_use + VEST_DR + seam_ridge + dr_extra), z))
        p_i = Vector((c.x + ct * (r_use + RIM_IN), c.y + st * (r_use + RIM_IN), z))
        return p_o, p_i

    # Shared angular partition at armpit level Z=1.225 so lower torso welds 1-to-1 with upper chest & back!
    # Angle sweep from -pi/2 + 0.09 (left chest slit) -> +pi/2 (back) -> +3pi/2 - 0.09 (right chest slit):
    #   Left front chest:   7 cols  [-pi/2 + 0.090 .. -pi/2 + 1.420]
    #   Left armpit floor:  2 cols  [-pi/2 + 1.420 .. +pi/2 - 1.420]
    #   Upper back:        13 cols  [+pi/2 - 1.420 .. +pi/2 + 1.420]
    #   Right armpit floor: 2 cols  [+pi/2 + 1.420 .. +3pi/2 - 1.420]
    #   Right front chest:  7 cols  [+3pi/2 - 1.420 .. +3pi/2 - 0.090]
    def _linspace(a, b, n):
        return [a + (b - a) * (i / (n - 1)) for i in range(n)]

    th_lf = _linspace(-0.5 * math.pi + 0.090, -0.5 * math.pi + 1.420, 7)
    th_la = _linspace(-0.5 * math.pi + 1.420,  0.5 * math.pi - 1.420, 3)[1:-1]
    th_bk = _linspace( 0.5 * math.pi - 1.420,  0.5 * math.pi + 1.420, 13)
    th_ra = _linspace( 0.5 * math.pi + 1.420,  1.5 * math.pi - 1.420, 3)[1:-1]
    th_rf = _linspace( 1.5 * math.pi - 1.420,  1.5 * math.pi - 0.090, 7)
    th_all = th_lf + th_la + th_bk + th_ra + th_rf

    bm.verts.ensure_lookup_table()
    vest_v0 = len(bm.verts)

    # A. Lower torso (Z=0.945..1.225) — bottom ends cleanly under waist belt, top meets upper panels vertex-for-vertex!
    z_low = [0.945, 0.995, 1.060, 1.135, 1.225]
    low_o, low_i = [], []
    for z in z_low:
        ro, ri = [], []
        for th in th_all:
            po, pi = _vest_pt(z, th)
            ro.append(po); ri.append(pi)
        low_o.append(ro); low_i.append(ri)
    _add_single_panel_with_rims(low_o, low_i, mat_idx=1, rim_u0=True, rim_u1=True, rim_v0=True, rim_v1=False, u_rep=2.2, v_rep=0.8)

    # Turn in only the tiny armpit-floor notch edges at top of low_o
    for idx_start, idx_end in ((6, 8), (20, 22)):
        for k in range(idx_start, idx_end):
            vo0, vo1 = bm.verts.new(low_o[-1][k]), bm.verts.new(low_o[-1][k + 1])
            vi0, vi1 = bm.verts.new(low_i[-1][k]), bm.verts.new(low_i[-1][k + 1])
            try:
                fe = bm.faces.new((vo0, vo1, vi1, vi0))
                fe.smooth = True; fe.material_index = 1
                for l in fe.loops: l[uv_layer].uv = (0.5, 0.5)
            except ValueError: pass

    # B. Upper front chest panels (Z=1.225..1.428) — exact same vertices at Z=1.225 -> seamless weld!
    z_up = [1.225, 1.268, 1.312, 1.355, 1.395, 1.428]
    front_top_o, front_top_i = {}, {}
    for side in (1.0, -1.0):
        po_grid, pi_grid = [], []
        for j, z in enumerate(z_up):
            t = j / (len(z_up) - 1)
            t_v = max(0.0, (z - 1.29) / (1.428 - 1.29))
            th_in = -0.5 * math.pi + side * (0.090 + 0.34 * (t_v ** 1.35))
            arm_sweep = 1.420 - 0.42 * (math.sin(0.5 * math.pi * t) ** 0.85)
            th_out = -0.5 * math.pi + side * arm_sweep
            ths = _linspace(th_in, th_out, 7) if side > 0 else _linspace(th_out, th_in, 7)
            if side < 0:
                ths = [a + 2.0 * math.pi if a < -0.5 * math.pi else a for a in ths]
            ro, ri = [], []
            for th in ths:
                po, pi = _vest_pt(z, th)
                ro.append(po); ri.append(pi)
            po_grid.append(ro); pi_grid.append(ri)
        _add_single_panel_with_rims(po_grid, pi_grid, mat_idx=1, rim_u0=True, rim_u1=True, rim_v0=False, rim_v1=False, u_rep=0.7, v_rep=0.7)
        front_top_o[side] = po_grid[-1]
        front_top_i[side] = pi_grid[-1]

    # C. Upper back panel (Z=1.225..1.430) — exact same 13 columns at Z=1.225 -> seamless weld!
    bk_o, bk_i = [], []
    for j, z in enumerate(z_up):
        t = j / (len(z_up) - 1)
        span = 1.420 - 0.40 * (math.sin(0.5 * math.pi * t) ** 0.85)
        ths = _linspace(0.5 * math.pi - span, 0.5 * math.pi + span, 13)
        ro, ri = [], []
        for i, th in enumerate(ths):
            po, pi = _vest_pt(z, th)
            u = i / 12.0
            if t > 0.55:
                dz = 0.008 * (1.0 - abs(2.0 * u - 1.0)) * ((t - 0.55) / 0.45)
                po.z += dz; pi.z += dz
            ro.append(po); ri.append(pi)
        bk_o.append(ro); bk_i.append(ri)
    _add_single_panel_with_rims(bk_o, bk_i, mat_idx=1, rim_u0=True, rim_u1=True, rim_v0=False, rim_v1=True, u_rep=1.4, v_rep=0.7)

    # D. Welded arched shoulder straps bridging front chest top rows 1-to-1 onto back shoulder top rows!
    for side in (1.0, -1.0):
        f_o = list(front_top_o[side])
        f_i = list(front_top_i[side])
        if side > 0:
            # Left shoulder (+X): f_o goes inner->outer; back indices 4..0 go inner->outer
            b_src_o = [bk_o[-1][k] for k in range(4, -1, -1)]
            b_src_i = [bk_i[-1][k] for k in range(4, -1, -1)]
        else:
            # Right shoulder (-X): f_o goes outer->inner; back indices 12..8 go outer->inner
            b_src_o = [bk_o[-1][k] for k in range(12, 7, -1)]
            b_src_i = [bk_i[-1][k] for k in range(12, 7, -1)]

        def _resamp(arr, n):
            out = []
            for k in range(n):
                u = k / (n - 1) * (len(arr) - 1)
                i0 = min(len(arr) - 2, int(u))
                out.append(arr[i0].lerp(arr[i0 + 1], u - i0))
            return out

        b_o = _resamp(b_src_o, 7)
        b_i = _resamp(b_src_i, 7)
        sh_o, sh_i = [], []
        n_arc = 5
        for a_idx in range(n_arc):
            ta = a_idx / (n_arc - 1)
            arch_z = 0.032 * math.sin(math.pi * ta) + 0.008 * (1.0 - ta) * math.sin(math.pi * ta)
            ro, ri = [], []
            for k in range(7):
                po = f_o[k].lerp(b_o[k], ta)
                pi = f_i[k].lerp(b_i[k], ta)
                po.z += arch_z; pi.z += arch_z
                hit, _, _, _ = shoulder_bvh.ray_cast(Vector((po.x, po.y, 1.65)), Vector((0.0, 0.0, -1.0)), 0.42)
                if hit is not None and 0.05 < ta < 0.95:
                    po.z = max(po.z, hit.z + 0.025)
                    pi.z = max(pi.z, hit.z + 0.015)
                ro.append(po); ri.append(pi)
            sh_o.append(ro); sh_i.append(ri)
        _add_single_panel_with_rims(sh_o, sh_i, mat_idx=1, rim_u0=True, rim_u1=True, rim_v0=False, rim_v1=False, u_rep=0.5, v_rep=0.5)

    # Weld shared seam vertices across lower torso / upper chest / upper back / shoulder straps!
    bm.verts.ensure_lookup_table()
    vest_verts = bm.verts[vest_v0:]
    bmesh.ops.remove_doubles(bm, verts=vest_verts, dist=0.0025)

    # Front chest criss-cross leather lacing (5 X-crosses from Z=1.02 to Z=1.32)
    z_lace = [1.025, 1.085, 1.145, 1.205, 1.265, 1.322]
    eye_L, eye_R = [], []
    for zl in z_lace:
        t_v = max(0.0, (zl - 1.29) / (1.428 - 1.29))
        hg = 0.095 + 0.34 * (t_v ** 1.35)
        for sign, lst in ((1.0, eye_L), (-1.0, eye_R)):
            th = -0.5 * math.pi + sign * (hg + 0.05)
            po, _ = _vest_pt(zl, th, dr_extra=0.003)
            lst.append(po)
    for k in range(len(z_lace) - 1):
        for a, b, lift in ((eye_L[k], eye_R[k + 1], 0.003), (eye_R[k], eye_L[k + 1], 0.0065)):
            mid = a.lerp(b, 0.5) + Vector((0.0, -lift, 0.0))
            bf.add_tube_along_curve(bm, uv_layer, [a, mid, b], 0.0034, n_sides=4, mat_index=3, u_scale=1.0, v_scale=4.0)

    # Clearly raised stitched leather patches sitting strictly +4.5 mm OUTSIDE vest surface (0% buried!)
    def _add_vest_patch(theta_center, theta_span, z_lo, z_hi, mat_idx=2):
        nu, nv = 4, 4
        po_g, pi_g = [], []
        for j in range(nv):
            z = z_lo + (z_hi - z_lo) * (j / (nv - 1))
            ro, ri = [], []
            for i in range(nu):
                th = theta_center + theta_span * (i / (nu - 1) - 0.5)
                po, _ = _vest_pt(z, th, dr_extra=0.0048)
                pi, _ = _vest_pt(z, th, dr_extra=-0.0010)
                ro.append(po); ri.append(pi)
            po_g.append(ro); pi_g.append(ri)
        _add_single_panel_with_rims(po_g, pi_g, mat_idx=mat_idx, rim_u0=True, rim_u1=True, rim_v0=True, rim_v1=True, u_rep=1.0, v_rep=1.0)

    _add_vest_patch(theta_center=-0.5 * math.pi + 0.55, theta_span=0.44, z_lo=1.000, z_hi=1.095, mat_idx=2)
    _add_vest_patch(theta_center=0.5 * math.pi + 0.42, theta_span=0.40, z_lo=1.015, z_hi=1.095, mat_idx=2)


def _build_forearm_wraps(bm, uv_layer, body_obj, armature_obj):
    n_seg = 14
    n_x = 14
    ax_u = Vector((0.0, 1.0, 0.0))
    ax_v = Vector((0.0, 0.0, 1.0))

    for side in (1.0, -1.0):
        fa_bvh = bf.build_bvh_filtered(
            body_obj,
            predicate=lambda c, s=side: 0.36 < (c.x * s) < 0.70 and 1.15 < c.z < 1.42,
        )
        pts = _arm_axis(armature_obj, side)
        xs = [dims.WRAP_START_X + (dims.WRAP_END_X - dims.WRAP_START_X) * k / (n_x - 1) for k in range(n_x)]
        rings = []
        for k, xa in enumerate(xs):
            xv = side * xa
            c = _interp_arm_center(pts, xv)
            r_b = bf.sample_ring_radii(fa_bvh, c, ax_u, ax_v, n_seg, r_max=0.10, min_r=0.025, smooth_passes=3)
            ring = []
            for i in range(n_seg):
                theta = 2.0 * math.pi * i / n_seg
                phase = (xa * 32.0 + (theta / (2.0 * math.pi)) * side) % 1.0
                ledge = 0.0040 * (1.0 - phase) if phase < 0.85 else 0.0008
                ease = 0.0065 + ledge
                if k == 0 or k == n_x - 1:
                    ease *= 0.65
                r = r_b[i] + ease
                ring.append(Vector((xv, c.y + math.cos(theta) * r, c.z + math.sin(theta) * r)))
            rings.append(ring)

        u_w = [i / n_seg * 1.5 for i in range(n_seg + 1)]
        v_w = [k / (n_x - 1) * 3.0 for k in range(n_x)]
        grid = bf.add_loft_rings(bm, uv_layer, rings, u_coords=u_w, v_coords=v_w, mat_index=3, closed_u=True, flip=(side < 0))
        for idx, rev in ((0, side > 0), (-1, side < 0)):
            v_c = bm.verts.new(_interp_arm_center(pts, side * xs[idx]))
            for i in range(n_seg):
                i_n = (i + 1) % n_seg
                tri = (grid[idx][i_n], grid[idx][i], v_c) if rev else (grid[idx][i], grid[idx][i_n], v_c)
                try:
                    f = bm.faces.new(tri)
                    f.material_index = 3
                    for l in f.loops: l[uv_layer].uv = (0.5, 0.5)
                except ValueError: pass


def _add_box_bevel(bm, uv_layer, center, size_xyz, rot_euler=(0.0, 0.0, 0.0), bevel_w=0.004, mat_index=3):
    v0 = len(bm.verts)
    m_rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4() if any(rot_euler) else Matrix.Identity(4)
    mat = Matrix.Translation(center) @ m_rot @ Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=1, affect="EDGES", clamp_overlap=True)
    bm.verts.ensure_lookup_table()
    new_vs = list(range(v0, len(bm.verts)))
    new_set = set(bm.verts[i] for i in new_vs)
    for f in bm.faces:
        if all(v in new_set for v in f.verts):
            f.material_index = mat_index
            f.smooth = True
            for l in f.loops:
                p = l.vert.co - center
                l[uv_layer].uv = (0.5 + p.x * 5.0 + p.y * 3.0, 0.5 + p.z * 5.0)
    return new_vs


def _build_belt_and_gear(bm, uv_layer, z_levels, centers, outer_radii):
    n_b = 30
    zc = dims.BELT_CENTER_Z
    z0 = zc - dims.BELT_HALF_H
    z1 = zc + dims.BELT_HALF_H

    # 1. Snug cylindrical waist belt (sample uniform radius at belt center zc so belt NEVER flares like a cone!)
    prev_belt_vs = set(bm.verts)
    c_mid, _ = _sample_shirt_r(z_levels, centers, outer_radii, zc, 0.0)
    r_belt_ring = [_sample_shirt_r(z_levels, centers, outer_radii, zc, 2.0 * math.pi * i / n_b)[1] for i in range(n_b)]
    prof = [
        (z0, 0.010),
        (z0, 0.022),
        (z0 + 0.005, 0.026),
        (z1 - 0.005, 0.026),
        (z1, 0.022),
        (z1, 0.010),
    ]
    b_rings = []
    for pz, p_dr in prof:
        ring = []
        for i in range(n_b):
            th = 2.0 * math.pi * i / n_b
            r = r_belt_ring[i] + p_dr
            ring.append(Vector((c_mid.x + math.cos(th) * r, c_mid.y + math.sin(th) * r, pz)))
        b_rings.append(ring)

    bg = [[bm.verts.new(p) for p in ring] for ring in b_rings]
    np_b = len(prof)
    for pj in range(np_b):
        pj_n = (pj + 1) % np_b
        for i in range(n_b):
            i_n = (i + 1) % n_b
            try:
                f = bm.faces.new((bg[pj][i], bg[pj][i_n], bg[pj_n][i_n], bg[pj_n][i]))
                f.smooth = True; f.material_index = 3
                for l, uv in zip(f.loops, ((i / n_b * 5.0, pj / np_b), ((i + 1) / n_b * 5.0, pj / np_b),
                                           ((i + 1) / n_b * 5.0, (pj + 1) / np_b), (i / n_b * 5.0, (pj + 1) / np_b))):
                    l[uv_layer].uv = uv
            except ValueError: pass

    # 2. Snug forged iron belt buckle seated flush on front belt (-Y)
    c_f, r_f = _sample_shirt_r(z_levels, centers, outer_radii, zc, -0.5 * math.pi)
    b_front_y = c_f.y - (r_f + 0.026)
    bk_c = Vector((c_f.x, b_front_y - 0.003, zc))
    _add_box_bevel(bm, uv_layer, bk_c + Vector((0.0, 0.0, 0.024)), (0.054, 0.008, 0.007), bevel_w=0.0015, mat_index=4)
    _add_box_bevel(bm, uv_layer, bk_c + Vector((0.0, 0.0, -0.024)), (0.054, 0.008, 0.007), bevel_w=0.0015, mat_index=4)
    _add_box_bevel(bm, uv_layer, bk_c + Vector((-0.024, 0.0, 0.0)), (0.008, 0.008, 0.054), bevel_w=0.0015, mat_index=4)
    _add_box_bevel(bm, uv_layer, bk_c + Vector((0.024, 0.0, 0.0)), (0.008, 0.008, 0.054), bevel_w=0.0015, mat_index=4)
    _add_box_bevel(bm, uv_layer, bk_c + Vector((-0.005, -0.003, 0.0)), (0.030, 0.005, 0.005), bevel_w=0.001, mat_index=4)
    belt_verts = [v for v in bm.verts if v not in prev_belt_vs]

    # 3. Hanging front belt strap folding out cleanly through the buckle (dyn_belt_tail_01..02)
    t_pts = [
        Vector((c_f.x - 0.006, b_front_y - 0.005, zc + 0.004)),
        Vector((c_f.x - 0.016, b_front_y - 0.015, 0.865)),
        Vector((c_f.x - 0.024, b_front_y - 0.022, dims.BELT_TAIL_BOT_Z)),
    ]
    tail_samples, tail_widths = [], []
    for k in range(8):
        u = k / 7.0
        p = t_pts[0].lerp(t_pts[1], u * 2.0) if u < 0.5 else t_pts[1].lerp(t_pts[2], (u - 0.5) * 2.0)
        tail_samples.append(p)
        tail_widths.append(0.035 if u < 0.80 else 0.035 * (1.0 - (u - 0.80) / 0.20 * 0.72))

    prev_vs = set(bm.verts)
    bf.add_ribbon_strip(bm, uv_layer, tail_samples, tail_widths, thickness=0.006, side_dir=Vector((1.0, 0.0, 0.0)), mat_index=3)
    belt_tail_verts = [v for v in bm.verts if v not in prev_vs]

    # 4. Broad snug right-side hip pouch hung directly from belt with wrapped leather belt loops
    p_th = -0.5 * math.pi - 1.08  # side-front right hip so raised thigh passes cleanly beneath/in front!
    c_p, r_p_belt = _sample_shirt_r(z_levels, centers, outer_radii, zc, p_th)
    _, r_p_hip = _sample_shirt_r(z_levels, centers, outer_radii, 0.880, p_th)
    pouch_dir = Vector((math.cos(p_th), math.sin(p_th), 0.0))
    pouch_yaw = math.atan2(pouch_dir.y, pouch_dir.x) + 0.5 * math.pi
    pouch_c = Vector((c_p.x, c_p.y, 0.885)) + pouch_dir * (max(r_p_belt + 0.026, r_p_hip + 0.020))

    prev_vs = set(bm.verts)
    _add_box_bevel(bm, uv_layer, pouch_c, (0.106, 0.036, 0.082), rot_euler=(0.0, 0.0, pouch_yaw), bevel_w=0.009, mat_index=3)
    _add_box_bevel(bm, uv_layer, pouch_c + Vector((0.0, 0.0, 0.016)) + pouch_dir * 0.008,
                   (0.110, 0.034, 0.050), rot_euler=(0.0, 0.0, pouch_yaw), bevel_w=0.006, mat_index=2)
    _add_box_bevel(bm, uv_layer, pouch_c + Vector((0.0, 0.0, -0.008)) + pouch_dir * 0.024,
                   (0.016, 0.008, 0.018), rot_euler=(0.0, 0.0, pouch_yaw), bevel_w=0.002, mat_index=4)
    pouch_body_verts = [v for v in bm.verts if v not in prev_vs]

    # Two continuous leather straps hugging the EXACT curved belt surface at p_th +/- d_th and anchoring into pouch
    prev_vs = set(bm.verts)
    p_lat = Vector((-pouch_dir.y, pouch_dir.x, 0.0))
    for s_lat in (-0.026, 0.026):
        d_th = s_lat / max(0.14, r_p_belt + 0.026)
        th_l = p_th + d_th
        c_l, r_l = _sample_shirt_r(z_levels, centers, outer_radii, zc, th_l)
        l_dir = Vector((math.cos(th_l), math.sin(th_l), 0.0))
        l_lat = Vector((-l_dir.y, l_dir.x, 0.0))
        p_off = p_lat * s_lat
        loop_pts = [
            Vector((c_l.x, c_l.y, zc + 0.004)) + l_dir * (r_l + 0.015),
            Vector((c_l.x, c_l.y, z1 + 0.002)) + l_dir * (r_l + 0.020),
            Vector((c_l.x, c_l.y, z1 - 0.005)) + l_dir * (r_l + 0.0275),
            Vector((c_l.x, c_l.y, z0 + 0.004)) + l_dir * (r_l + 0.0285),
            Vector((pouch_c.x, pouch_c.y, 0.916)) - pouch_dir * 0.007 + p_off,
            Vector((pouch_c.x, pouch_c.y, 0.896)) - pouch_dir * 0.002 + p_off,
        ]
        bf.add_ribbon_strip(bm, uv_layer, loop_pts, 0.015, thickness=0.006, side_dir=l_lat, mat_index=3)
    pouch_loop_verts = [v for v in bm.verts if v not in prev_vs]

    # 5. Side-left sheathed outlaw knife (hung on outer left hip, clearing shirt skirt & leg on EVERY frame!)
    s_th = -0.5 * math.pi + 1.48  # outer left hip (+X)
    c_s, r_s_belt = _sample_shirt_r(z_levels, centers, outer_radii, zc, s_th)
    _, r_s_hem = _sample_shirt_r(z_levels, centers, outer_radii, 0.76, s_th)
    s_dir = Vector((math.cos(s_th), math.sin(s_th), 0.0))
    sheath_top = Vector((c_s.x, c_s.y, 0.924)) + s_dir * (r_s_belt + 0.050)
    sheath_bot = Vector((c_s.x, c_s.y, 0.735)) + s_dir * (r_s_hem + 0.068) + Vector((0.015, 0.036, 0.0))
    sh_axis = (sheath_bot - sheath_top).normalized()
    sh_side = Vector((-s_dir.y, s_dir.x, 0.0)).normalized()
    sh_out = sh_side.cross(-sh_axis).normalized()

    prev_vs = set(bm.verts)
    sh_rings = []
    sh_specs = [
        (0.00, 0.022, 0.011),
        (0.05, 0.021, 0.011),
        (0.11, 0.018, 0.010),
        (0.16, 0.014, 0.008),
        (0.195, 0.009, 0.006),
        (0.212, 0.004, 0.003),
    ]
    for dist, hw, ht in sh_specs:
        c_pt = sheath_top + sh_axis * dist
        sh_rings.append([
            c_pt - sh_side * hw,
            c_pt - sh_side * (hw * 0.6) + sh_out * ht,
            c_pt + sh_side * (hw * 0.6) + sh_out * ht,
            c_pt + sh_side * hw,
            c_pt + sh_side * (hw * 0.6) - sh_out * ht,
            c_pt - sh_side * (hw * 0.6) - sh_out * ht,
        ])
    g_sh = bf.add_loft_rings(bm, uv_layer, sh_rings, mat_index=3, closed_u=True)
    for ring_end, rev in ((g_sh[0], True), (g_sh[-1], False)):
        try:
            f = bm.faces.new(list(reversed(ring_end)) if rev else list(ring_end))
            f.material_index = 3
            for l in f.loops: l[uv_layer].uv = (0.5, 0.5)
        except ValueError: pass

    # Compact guard + birch handle (82 mm so forearm clears it cleanly during walk/run!)
    handle_base = sheath_top - sh_axis * 0.005
    bf.add_tube_along_curve(bm, uv_layer, [handle_base - sh_side * 0.026, handle_base + sh_side * 0.026], 0.0075, n_sides=6, mat_index=4)
    grip_pts = [handle_base - sh_axis * d for d in (0.005, 0.032, 0.062, 0.084)]
    bf.add_tube_along_curve(bm, uv_layer, grip_pts, [0.0105, 0.0125, 0.0120, 0.0132], n_sides=8, mat_index=5)
    bf.add_tube_along_curve(bm, uv_layer, [handle_base - sh_axis * 0.084, handle_base - sh_axis * 0.095], [0.0135, 0.009], n_sides=8, mat_index=4)
    sheath_body_verts = [v for v in bm.verts if v not in prev_vs]

    # Belt hanger strap wrapping flush OVER the waist belt and anchoring firmly into the upper sheath
    prev_vs = set(bm.verts)
    sh_loop_pts = [
        Vector((c_s.x, c_s.y, zc + 0.004)) + s_dir * (r_s_belt + 0.015),
        Vector((c_s.x, c_s.y, z1 + 0.002)) + s_dir * (r_s_belt + 0.020),
        Vector((c_s.x, c_s.y, z1 - 0.005)) + s_dir * (r_s_belt + 0.0275),
        Vector((c_s.x, c_s.y, z0 + 0.005)) + s_dir * (r_s_belt + 0.031),
        sheath_top - sh_out * 0.006,
        sheath_top + sh_axis * 0.022 - sh_out * 0.004,
    ]
    bf.add_ribbon_strip(bm, uv_layer, sh_loop_pts, 0.019, thickness=0.006, side_dir=sh_side, mat_index=3)
    sheath_loop_verts = [v for v in bm.verts if v not in prev_vs]

    return (
        belt_verts, belt_tail_verts,
        pouch_body_verts, pouch_loop_verts,
        sheath_body_verts, sheath_loop_verts,
        t_pts, pouch_c, sheath_top, sheath_bot,
    )


def build(scene, col, body_obj, armature_obj, materials=None):
    if materials is None:
        materials = [
            dims.M("linen_shirt"),
            dims.M("leather_vest"),
            dims.M("leather_patch"),
            dims.M("leather_gear"),
            dims.M("iron"),
            dims.M("wood_handle"),
        ]

    _body_ref[0] = body_obj
    full_bvh = bf.build_bvh_filtered(body_obj)
    torso_bvh = bf.build_bvh_filtered(body_obj, predicate=lambda c: abs(c.x) < 0.21 and 0.84 <= c.z <= 1.48)
    shoulder_bvh = bf.build_bvh_filtered(body_obj, predicate=lambda c: abs(c.x) < 0.23 and 1.28 <= c.z <= 1.48)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    hem_verts, z_levels, centers, outer_radii = _build_linen_shirt(
        bm, uv_layer, torso_bvh, full_bvh, shoulder_bvh, armature_obj
    )
    _build_leather_vest(bm, uv_layer, z_levels, centers, outer_radii, shoulder_bvh)
    _build_forearm_wraps(bm, uv_layer, body_obj, armature_obj)
    (
        belt_verts, belt_tail_verts,
        pouch_body_verts, pouch_loop_verts,
        sheath_body_verts, sheath_loop_verts,
        t_pts, pouch_c, sheath_top, sheath_bot,
    ) = _build_belt_and_gear(bm, uv_layer, z_levels, centers, outer_radii)

    obj, tracked = bf.create_mesh_object(
        "BLR_upper", bm, col, materials=materials,
        tracked_vert_sets={
            "hem": hem_verts,
            "belt": belt_verts,
            "tail": belt_tail_verts,
            "pouch_body": pouch_body_verts,
            "pouch_loop": pouch_loop_verts,
            "sheath_body": sheath_body_verts,
            "sheath_loop": sheath_loop_verts,
        },
    )
    hem_vert_indices = tracked["hem"]
    belt_verts = tracked["belt"]
    belt_tail_verts = tracked["tail"]
    pouch_body_verts = tracked["pouch_body"]
    pouch_loop_verts = tracked["pouch_loop"]
    sheath_body_verts = tracked["sheath_body"]
    sheath_loop_verts = tracked["sheath_loop"]
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=2)

    # Strip spurious thigh (UpLeg) bleed from waist/torso of shirt & vest above Z=0.88 so waist stays anchored
    # to Hips under the belt while lower shirt skirt (Z<=0.88) keeps full thigh tracking!
    vg_hips = bf.ensure_vertex_group(obj, "mixamorig:Hips")
    upleg_idxs = {
        vg.index for vg in obj.vertex_groups
        if vg.name in ("mixamorig:LeftUpLeg", "mixamorig:RightUpLeg")
    }
    gear_set = set(belt_verts) | set(belt_tail_verts) | set(pouch_body_verts) | set(pouch_loop_verts) | set(sheath_body_verts) | set(sheath_loop_verts)
    for v in obj.data.vertices:
        if v.index in gear_set or v.co.z <= 0.885:
            continue
        t_clean = min(1.0, (v.co.z - 0.885) / (0.940 - 0.885))
        moved = 0.0
        for g in list(v.groups):
            if g.group in upleg_idxs and g.weight > 1e-5:
                take = g.weight * t_clean
                rem = g.weight - take
                if rem <= 1e-5:
                    obj.vertex_groups[g.group].remove([v.index])
                else:
                    obj.vertex_groups[g.group].add([v.index], rem, "REPLACE")
                moved += take
        if moved > 1e-5:
            cur_h = next((g.weight for g in v.groups if g.group == vg_hips.index), 0.0)
            vg_hips.add([v.index], cur_h + moved, "REPLACE")

    # Lock waist belt + buckle 100% to mixamorig:Hips so belt never warps upward with running thighs
    # and stays mathematically glued to dyn_pouch, dyn_sheath, and dyn_belt_tail!
    for vi in belt_verts:
        if vi < len(obj.data.vertices):
            for g in list(obj.data.vertices[vi].groups):
                obj.vertex_groups[g.group].remove([vi])
            vg_hips.add([vi], 1.0, "REPLACE")

    # Blend flexible hem edges into 4 dynamic hem chains:
    # Keep front hem tightly driven by Mixamo thighs (only 16% dyn_hem_F at very bottom edge) so raised
    # running knees NEVER pierce shirt skirt! Rear & side hems swing freely (42% dyn_hem_B, 28% L/R).
    hem_buckets = {"dyn_hem_F": [], "dyn_hem_B": [], "dyn_hem_L": [], "dyn_hem_R": []}
    for vi in hem_vert_indices:
        if vi >= len(obj.data.vertices):
            continue
        p = obj.data.vertices[vi].co
        dx, dy = p.x - 0.0034, p.y - 0.015
        if abs(dy) >= abs(dx):
            key = "dyn_hem_F" if dy < 0 else "dyn_hem_B"
        else:
            key = "dyn_hem_L" if dx >= 0 else "dyn_hem_R"
        hem_buckets[key].append(vi)

    hem_blends = {"dyn_hem_F": 0.16, "dyn_hem_B": 0.44, "dyn_hem_L": 0.28, "dyn_hem_R": 0.28}
    for cid, vlist in hem_buckets.items():
        cfg = dims.DYN_CHAINS[cid]
        bf.assign_chain_weights(
            obj, vlist,
            parent_bone=cfg["parent"], chain_bones=cfg["bones"], chain_pts=cfg["pts"], root_blend=hem_blends[cid],
        )

    cfg_t = dims.DYN_CHAINS["dyn_belt_tail"]
    bf.assign_chain_weights(
        obj, belt_tail_verts,
        parent_bone=cfg_t["parent"], chain_bones=cfg_t["bones"], chain_pts=t_pts, root_blend=0.0,
    )

    # Pouch body & knife+sheath body: 100% rigid on their dyn_* bone (never shear or split!).
    # Belt-wrapping loops: upper collar locked 100% to mixamorig:Hips (glued to belt!), smooth hinge down to dyn_*.
    vg_pouch = bf.ensure_vertex_group(obj, "dyn_pouch_01")
    for vi in pouch_body_verts:
        if vi < len(obj.data.vertices):
            for g in list(obj.data.vertices[vi].groups):
                obj.vertex_groups[g.group].remove([vi])
            vg_pouch.add([vi], 1.0, "REPLACE")
    for vi in pouch_loop_verts:
        if vi < len(obj.data.vertices):
            for g in list(obj.data.vertices[vi].groups):
                obj.vertex_groups[g.group].remove([vi])
            z = obj.data.vertices[vi].co.z
            if z >= 0.930:
                vg_hips.add([vi], 1.0, "REPLACE")
            elif z <= 0.908:
                vg_pouch.add([vi], 1.0, "REPLACE")
            else:
                w_p = (0.930 - z) / (0.930 - 0.908)
                vg_hips.add([vi], 1.0 - w_p, "REPLACE")
                vg_pouch.add([vi], w_p, "REPLACE")

    vg_sheath = bf.ensure_vertex_group(obj, "dyn_sheath_01")
    for vi in sheath_body_verts:
        if vi < len(obj.data.vertices):
            for g in list(obj.data.vertices[vi].groups):
                obj.vertex_groups[g.group].remove([vi])
            vg_sheath.add([vi], 1.0, "REPLACE")
    for vi in sheath_loop_verts:
        if vi < len(obj.data.vertices):
            for g in list(obj.data.vertices[vi].groups):
                obj.vertex_groups[g.group].remove([vi])
            z = obj.data.vertices[vi].co.z
            if z >= 0.935:
                vg_hips.add([vi], 1.0, "REPLACE")
            elif z <= 0.918:
                vg_sheath.add([vi], 1.0, "REPLACE")
            else:
                w_s = (0.935 - z) / (0.935 - 0.918)
                vg_hips.add([vi], 1.0 - w_s, "REPLACE")
                vg_sheath.add([vi], w_s, "REPLACE")

    bf.limit_and_normalize_weights(obj, max_influences=4)
    bf.bind_to_armature(obj, armature_obj)
    return obj
