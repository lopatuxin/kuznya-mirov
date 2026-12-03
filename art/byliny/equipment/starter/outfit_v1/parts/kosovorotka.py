"""Dobrynya's starter kosovorotka (belted Kievan Rus' linen tunic with continuous shoulder yoke,
standing embroidered collar, vertical left-offset embroidered placket + wooden button,
smooth fitted sleeves + embroidered cuffs, flared pleated hem with side slits, and 3D braided
red-ochre waist belt with left-hip knot and hanging tails).
"""
import math
import bmesh
from mathutils import Vector

import dims
import body_fit as bf


def _torso_center_y(bvh, z):
    p_front, _, _, _ = bvh.ray_cast(Vector((0.0, -0.5, z)), Vector((0.0, 1.0, 0.0)), 1.0)
    p_back, _, _, _ = bvh.ray_cast(Vector((0.0, 0.5, z)), Vector((0.0, -1.0, 0.0)), 1.0)
    if p_front is not None and p_back is not None:
        return 0.5 * (p_front.y + p_back.y)
    return 0.0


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


def _build_tunic_yoke_and_collar(bm, uv_layer, torso_bvh, full_bvh, shoulder_bvh):
    """Build ONE continuous kosovorotka body from bottom hem (Z=0.700) through cinched waist
    (Z=0.990), chest, smooth trapezius shoulder yoke (using head/beard-free `shoulder_bvh`!),
    and directly into a low, flat-lying embroidered collar hugging the neck base cleanly."""
    n_seg = 48
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))

    # Clean anatomical neck opening at base of neck (below beard, centered on neck cylinder Y=+0.016)
    neck_cy = 0.016
    neck_r = []
    for i in range(n_seg):
        theta = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(theta), math.sin(theta)
        # Smooth anatomical ellipse: rx=0.092 m (sides), front -Y=0.088 m, back +Y=0.086 m
        rx = 0.092
        ry = 0.088 if st < 0 else 0.086
        r_e = (rx * ry) / math.hypot(ry * ct, rx * st)
        neck_r.append(r_e)

    # Z slices: hem -> slits -> skirt -> waist -> blouse -> chest -> sloped shoulder yoke -> standing collar!
    z_levels = [
        dims.HEM_Z,          # 0: 0.700 bottom hem
        0.720,               # 1: mid hem trim
        0.742,               # 2: top of hem trim
        0.768,               # 3: upper slit
        dims.HEM_SLIT_TOP_Z, # 4: 0.790 slit apex
        0.835,               # 5: mid skirt
        0.885,               # 6: upper hip
        0.935,               # 7: below belt
        0.968,               # 8: belt bottom cinch
        dims.BELT_CENTER_Z,  # 9: 0.990 belt center
        1.012,               # 10: belt top cinch
        1.052,               # 11: waist blouse above belt
        1.105,               # 12: lower ribs
        1.165,               # 13: mid torso
        1.225,               # 14: armpit floor / lower chest
        1.285,               # 15: mid chest
        1.345,               # 16: upper chest
        1.392,               # 17: collarbone / upper shoulder
        1.425,               # 18: trapezius slope (65% toward neck)
        1.448,               # 19: trapezius slope (90% toward neck)
        1.458,               # 20: collar base (continuous with neck!)
        1.476,               # 21: collar mid
        1.494,               # 22: collar outer top edge
        1.496,               # 23: collar rounded crest
        1.492,               # 24: collar inner top edge
        1.456,               # 25: collar inner base
    ]

    # Sample body radii for main body slices (0..17)
    base_rings = []
    centers = []
    for j in range(18):
        z = z_levels[j]
        cy = 0.0 if z < 0.88 else _torso_center_y(torso_bvh, min(z, 1.40))
        center = Vector((0.0, cy, z))
        centers.append(center)
        bvh = torso_bvh if z >= 0.90 else full_bvh
        r_raw = bf.sample_ring_radii(
            bvh, center, axis_u, axis_v, n_seg, r_max=0.45, min_r=0.05, smooth_passes=4
        )
        if z < 0.90:
            for _ in range(10):
                nxt = []
                for i in range(n_seg):
                    val = 0.25 * r_raw[(i - 1) % n_seg] + 0.5 * r_raw[i] + 0.25 * r_raw[(i + 1) % n_seg]
                    nxt.append(max(val, r_raw[i]))
                r_raw = nxt
        base_rings.append(r_raw)

    belt_r = list(base_rings[9])

    # Compute main body outer rings (0..17)
    outer_rings = []
    for j in range(18):
        z = z_levels[j]
        center = centers[j]
        r_body = base_rings[j]
        ring = []
        for i in range(n_seg):
            theta = 2.0 * math.pi * i / n_seg
            ct, st = math.cos(theta), math.sin(theta)
            rb = r_body[i]

            if z < dims.BELT_CENTER_Z:
                # Generous skirt flare clearing portki cleanly by >= 24 mm!
                t_skirt = (dims.BELT_CENTER_Z - z) / (dims.BELT_CENTER_Z - dims.HEM_Z)
                ease = 0.015 + 0.052 * (t_skirt ** 0.82)
                bell_min = belt_r[i] + 0.020 + 0.088 * t_skirt
                # Stronger organic linen pleats from waist cinch to hem
                pleat = (0.25 + 0.75 * t_skirt) * (
                    0.0075 * math.cos(6.0 * theta + 0.4)
                    + 0.0045 * math.sin(10.0 * theta - 0.8)
                    + 0.0028 * math.cos(14.0 * theta + 1.1)
                )
                r = max(rb + ease, bell_min) + pleat
                if z < dims.HEM_SLIT_TOP_Z:
                    t_slit = (dims.HEM_SLIT_TOP_Z - z) / (dims.HEM_SLIT_TOP_Z - dims.HEM_Z)
                    side_prox = max(0.0, abs(ct) - 0.94) / 0.06
                    r -= 0.006 * t_slit * side_prox
            elif z <= 1.07:
                if z <= 1.012:
                    ease = 0.012
                    fold = 0.0025 * math.cos(8.0 * theta)
                else:
                    t_bl = math.sin(math.pi * (z - 1.012) / (1.07 - 1.012))
                    ease = 0.016 + 0.024 * t_bl
                    fold = 0.0065 * t_bl * (math.cos(8.0 * theta + 0.3) + 0.5 * math.sin(12.0 * theta))
                r = rb + ease + fold
            else:
                # Chest & upper torso with subtle natural linen gather wrinkles from waist
                ease = 0.020
                t_mid = max(0.0, 1.0 - (z - 1.07) / 0.28)
                fold = 0.0045 * t_mid * math.cos(7.0 * theta + 0.5)
                r = rb + ease + fold

            ring.append(center + axis_u * (ct * r) + axis_v * (st * r))
        outer_rings.append(ring)

    # Smoothly interpolate shoulder yoke (18, 19) from ring 17 (Z=1.392) onto a mathematically
    # smooth collarbone/trapezius seam (20), then taper the embroidered neckband INWARD along
    # Dobrynya's measured neck slope so it hugs his neck cleanly with zero gaps, zero side peaks,
    # and zero back V-dip!
    ring17 = outer_rings[17]
    collar_base_ring = []
    collar_top_ring = []
    for i in range(n_seg):
        theta = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(theta), math.sin(theta)
        u_front = 0.5 * (1.0 - st)  # 1.0 at front throat, 0.5 at sides, 0.0 at back nape

        # Base of embroidered neckband (seam on collarbone/trapezius, strictly smooth):
        # Front: Z=1.434, r=0.092 | Sides: Z=1.500, r=0.130 | Back: Z=1.514, r=0.104
        z_base = 1.514 - 0.080 * (u_front ** 2.45)
        rx_b = 0.130
        ry_b = 0.092 if st < 0 else 0.104
        r_base = (rx_b * ry_b) / math.hypot(ry_b * ct, rx_b * st)
        collar_base_ring.append(Vector((ct * r_base, neck_cy + st * r_base, z_base)))

        # Top outer edge of embroidered neckband (hugs measured neck cylinder snugly, 16-20 mm band):
        # Front: Z=1.454, r=0.076 | Sides: Z=1.518, r=0.106 | Back: Z=1.528, r=0.076
        z_top = 1.528 - 0.074 * (u_front ** 2.45)
        rx_t = 0.106
        ry_t = 0.076
        r_top = (rx_t * ry_t) / math.hypot(ry_t * ct, rx_t * st)
        collar_top_ring.append(Vector((ct * r_top, neck_cy + st * r_top, z_top)))

    # Yoke transition rings 18 (u=0.45) and 19 (u=0.76), clearing shoulder_bvh smoothly
    # while NEVER spiking collar_base_ring above its smooth curve
    for j_yoke, u_blend in ((18, 0.45), (19, 0.76)):
        centers.append(Vector((0.0, neck_cy, z_levels[j_yoke])))
        ring = []
        for i in range(n_seg):
            p0 = ring17[i]
            p1 = collar_base_ring[i]
            p = p0.lerp(p1, u_blend)
            p.z += 0.010 * math.sin(math.pi * u_blend)
            hit, _, _, _ = shoulder_bvh.ray_cast(Vector((p.x, p.y, 1.65)), Vector((0.0, 0.0, -1.0)), 0.45)
            if hit is not None and hit.z < 1.516:
                p.z = max(p.z, min(hit.z + 0.011, p1.z - 0.002))
            ring.append(p)
        # Smooth yoke Z circularly so shoulders drape cleanly with zero facets
        for _ in range(2):
            zs_y = [0.25 * ring[(i - 1) % n_seg].z + 0.5 * ring[i].z + 0.25 * ring[(i + 1) % n_seg].z for i in range(n_seg)]
            for i in range(n_seg):
                ring[i].z = max(ring[i].z, zs_y[i])
        outer_rings.append(ring)

    # Low, flat-lying embroidered neckband (20..25) tapering directly from collar_base_ring
    # onto collar_top_ring (hugging Dobrynya's neck slope cleanly), then tucking inward!
    # Each spec: (t_to_top, extra_dz, extra_dr)
    collar_specs = [
        (0.00,  0.0000,  0.0000),  # 20: lower edge of embroidered neckband on yoke seam
        (0.50,  0.0010,  0.0005),  # 21: mid embroidered band curving smoothly inward
        (1.00,  0.0000,  0.0000),  # 22: top outer edge hugging neck skin
        (1.00,  0.0020, -0.0025),  # 23: soft rounded top rim
        (1.00, -0.0010, -0.0055),  # 24: inner rim lip tucked gently against neck
        (0.20, -0.0040, -0.0080),  # 25: inner neckband lining
    ]
    for j_off, (t_top, dz, dr) in enumerate(collar_specs):
        centers.append(Vector((0.0, neck_cy, z_levels[20 + j_off])))
        ring = []
        for i in range(n_seg):
            p = collar_base_ring[i].lerp(collar_top_ring[i], t_top)
            d = Vector((p.x, p.y - neck_cy, 0.0)).normalized()
            ring.append(Vector((p.x + d.x * dr, p.y + d.y * dr, p.z + dz)))
        outer_rings.append(ring)

    # Create vertices & faces
    grid = [[bm.verts.new(p) for p in ring] for ring in outer_rings]
    slit_cols = {0, n_seg // 2}
    slit_top_j = 4
    u_coords = [i / n_seg for i in range(n_seg + 1)]

    for j in range(len(outer_rings) - 1):
        is_hem_trim = j < 2              # Z 0.700..0.742 -> embroidered hem
        is_collar_trim = 20 <= j <= 24   # standing collar -> embroidered band
        mat_idx = 1 if (is_hem_trim or is_collar_trim) else 0
        for i in range(n_seg):
            if j < slit_top_j and i in slit_cols:
                continue
            i_next = (i + 1) % n_seg
            a, b, c_v, d = grid[j][i], grid[j][i_next], grid[j + 1][i_next], grid[j + 1][i]
            try:
                f = bm.faces.new((a, b, c_v, d))
                f.smooth = True
                f.material_index = mat_idx
                if is_hem_trim:
                    v0, v1 = j / 2.0, (j + 1) / 2.0
                    uvs = ((u_coords[i] * 16.0, v0), (u_coords[i + 1] * 16.0, v0),
                           (u_coords[i + 1] * 16.0, v1), (u_coords[i] * 16.0, v1))
                elif is_collar_trim:
                    # Map outer collar (j=20,21) cleanly across v=0..1, crest/inner gently
                    v_map = {20: (0.0, 0.5), 21: (0.5, 1.0), 22: (0.9, 1.0), 23: (0.9, 0.7), 24: (0.7, 0.0)}
                    v0, v1 = v_map[j]
                    uvs = ((u_coords[i] * 10.0, v0), (u_coords[i + 1] * 10.0, v0),
                           (u_coords[i + 1] * 10.0, v1), (u_coords[i] * 10.0, v1))
                else:
                    v0 = (j - 2) / 18.0 * 2.2
                    v1 = (j - 1) / 18.0 * 2.2
                    uvs = ((u_coords[i] * 2.2, v0), (u_coords[i + 1] * 2.2, v0),
                           (u_coords[i + 1] * 2.2, v1), (u_coords[i] * 2.2, v1))
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    # Turned-in inner hem thickness (5 mm inward + 3 cm upward inner lining)
    inner_bot = []
    inner_up = []
    for p in outer_rings[0]:
        radial = Vector((p.x - centers[0].x, p.y - centers[0].y, 0.0))
        d = radial.normalized() if radial.length > 1e-6 else Vector((1, 0, 0))
        inner_bot.append(bm.verts.new(p - d * 0.005 + Vector((0, 0, 0.002))))
        inner_up.append(bm.verts.new(p - d * 0.008 + Vector((0, 0, 0.032))))
    for i in range(n_seg):
        if i in slit_cols:
            continue
        i_next = (i + 1) % n_seg
        for verts, mat_idx in (
            ((grid[0][i_next], grid[0][i], inner_bot[i], inner_bot[i_next]), 1),
            ((inner_bot[i_next], inner_bot[i], inner_up[i], inner_up[i_next]), 0),
        ):
            try:
                f = bm.faces.new(verts)
                f.smooth = True
                f.material_index = mat_idx
                for loop in f.loops:
                    loop[uv_layer].uv = (0.5, 0.5)
            except ValueError:
                pass

    return outer_rings, centers, z_levels


def _build_placket_and_button(bm, uv_layer, torso_bvh, outer_rings, z_levels):
    """Build authentic vertical left-offset kosovorotka placket projected FLUSH onto the already-built
    tunic + yoke + collar front surface (using BVHTree of `bm`!), plus carved 3D wooden button."""
    from mathutils.bvhtree import BVHTree
    tunic_bvh = BVHTree.FromBMesh(bm)

    pl_half_w = 0.018
    pl_thick = 0.0040
    n_steps = 14
    # Stop placket flush at the front collar top rim (~Z=1.454 at X=PLACKET_X)
    z_top = 1.454
    z_bot = dims.PLACKET_BOT_Z
    pl_zs = [z_bot + (z_top - z_bot) * k / n_steps for k in range(n_steps + 1)]

    xs_profile = [-pl_half_w, -pl_half_w * 0.85, 0.0, pl_half_w * 0.85, pl_half_w]
    dy_profile = [0.003, -pl_thick, -pl_thick - 0.001, -pl_thick, 0.003]

    pl_rings = []
    last_y = -0.145
    for z in pl_zs:
        ring = []
        for dx, dy in zip(xs_profile, dy_profile):
            x_q = dims.PLACKET_X + dx
            loc, _, _, _ = tunic_bvh.ray_cast(Vector((x_q, -0.50, z)), Vector((0.0, 1.0, 0.0)), 0.80)
            y_surf = loc.y if loc is not None else last_y
            if abs(dx) < 1e-4 and loc is not None:
                last_y = loc.y
            ring.append(Vector((x_q, y_surf + dy, z)))
        pl_rings.append(ring)

    grid = [[bm.verts.new(p) for p in ring] for ring in pl_rings]
    v_width = [0.0, 0.06, 0.50, 0.94, 1.0]
    for j in range(n_steps):
        u0 = j / n_steps * 4.5
        u1 = (j + 1) / n_steps * 4.5
        for i in range(len(xs_profile) - 1):
            a, b, c_v, d = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
            try:
                f = bm.faces.new((a, d, c_v, b))
                f.smooth = True
                f.material_index = 1
                uvs = ((u0, v_width[i]), (u1, v_width[i]), (u1, v_width[i + 1]), (u0, v_width[i + 1]))
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    # Cap bottom and top of placket cleanly
    for cap_verts in (grid[0], list(reversed(grid[-1]))):
        try:
            f = bm.faces.new(cap_verts)
            f.smooth = False
            f.material_index = 1
            for loop in f.loops:
                loop[uv_layer].uv = (0.0, 0.5)
        except ValueError:
            pass

    # 3D carved wooden button flush on the chest right next to upper left of placket (Z=1.414)
    btn_z = 1.414
    btn_x = dims.PLACKET_X - pl_half_w - 0.007
    loc_b, _, _, _ = tunic_bvh.ray_cast(Vector((btn_x, -0.50, btn_z)), Vector((0.0, 1.0, 0.0)), 0.80)
    btn_y = loc_b.y if loc_b is not None else -0.115
    btn_center = Vector((btn_x, btn_y, btn_z))
    btn_r = 0.009
    btn_seg = 14
    btn_rings = []
    for dy, r_fac in ((0.002, 0.75), (-0.002, 1.0), (-0.006, 0.92), (-0.0078, 0.40)):
        ring = []
        for s in range(btn_seg):
            ang = 2.0 * math.pi * s / btn_seg
            ring.append(btn_center + Vector((math.cos(ang) * btn_r * r_fac, dy, math.sin(ang) * btn_r * r_fac)))
        btn_rings.append(ring)
    grid_b = bf.add_loft_rings(bm, uv_layer, btn_rings, mat_index=3, closed_u=True)
    if grid_b:
        try:
            f = bm.faces.new(grid_b[-1])
            f.smooth = True
            f.material_index = 3
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass


def _build_sleeves(bm, uv_layer, full_bvh, armature_obj):
    """Build smooth rounded raglan-like sleeves seamlessly tucked into the shoulder yoke
    (no boxy football-pad step!) tapering to embroidered wrist cuffs."""
    n_seg = 28
    for side in (1.0, -1.0):
        pts = _arm_axis(armature_obj, side)
        xs_abs = [
            0.155,  # tapered cleanly INSIDE upper torso/yoke so zero square edge!
            0.195,  # shoulder blend
            0.235,  # deltoid cap
            0.285,  # upper biceps
            0.345,  # mid biceps
            0.405,  # lower biceps
            0.455,  # elbow
            0.510,  # upper forearm
            0.562,  # mid forearm
            0.594,  # cuff trim start
            0.612,  # cuff trim mid
            dims.WRIST_CUFF_X,  # 0.628 cuff edge
        ]
        axis_u = Vector((0.0, 1.0, 0.0))
        axis_v = Vector((0.0, 0.0, 1.0))

        sleeve_rings = []
        centers = []
        for x_abs in xs_abs:
            c = _interp_arm_center(pts, side * x_abs)
            # Gently slope inner shoulder rings down so they tuck organically inside the yoke slope
            if x_abs < 0.22:
                t_in = (0.22 - x_abs) / (0.22 - 0.155)
                c = c + Vector((0.0, 0.0, -0.018 * t_in))
            centers.append(c)
            sample_x = side * max(x_abs, 0.245)
            c_sample = _interp_arm_center(pts, sample_x)
            r_body = bf.sample_ring_radii(
                full_bvh, c_sample, axis_u, axis_v, n_seg, r_max=0.22, min_r=0.032, smooth_passes=3
            )
            ring = []
            for i in range(n_seg):
                theta = 2.0 * math.pi * i / n_seg
                ct, st = math.cos(theta), math.sin(theta)
                if x_abs < 0.235:
                    # Smoothly shrink shoulder-inward rings inside torso contour so shoulder flows roundly!
                    t_in = (0.235 - x_abs) / (0.235 - 0.155)
                    ease = 0.016 * (1.0 - t_in) - 0.014 * t_in
                    # Never poke above trapezius slope on top (+Z)
                    r = max(0.035, r_body[i] + ease)
                elif x_abs < 0.455:
                    ease = 0.019 + 0.003 * (1.0 - (x_abs - 0.235) / 0.22)
                    drape = 0.009 * max(0.0, -st)
                    # Subtle cloth creases along upper sleeve / elbow
                    crease = 0.0032 * math.sin(24.0 * x_abs + 2.0 * ct)
                    r = r_body[i] + ease + drape + crease
                elif x_abs < 0.594:
                    t_fa = (x_abs - 0.455) / (0.594 - 0.455)
                    ease = 0.018 * (1.0 - t_fa) + 0.013 * t_fa
                    gather = 0.0040 * math.sin(math.pi * t_fa) * math.cos(6.0 * theta)
                    r = r_body[i] + ease + gather
                else:
                    ease = 0.012
                    r = r_body[i] + ease
                ring.append(c + axis_u * (ct * r) + axis_v * (st * r))
            sleeve_rings.append(ring)

        flip = side < 0.0
        grid = [[bm.verts.new(p) for p in ring] for ring in sleeve_rings]
        u_c = [i / n_seg for i in range(n_seg + 1)]
        for j in range(len(xs_abs) - 1):
            is_cuff = j >= 9
            mat_idx = 1 if is_cuff else 0
            for i in range(n_seg):
                i_next = (i + 1) % n_seg
                a, b, c_v, d = grid[j][i], grid[j][i_next], grid[j + 1][i_next], grid[j + 1][i]
                verts = (a, d, c_v, b) if flip else (a, b, c_v, d)
                if is_cuff:
                    v0 = (j - 9) / 2.0
                    v1 = (j - 8) / 2.0
                    uvs = ((u_c[i] * 6.0, v0), (u_c[i] * 6.0, v1), (u_c[i + 1] * 6.0, v1), (u_c[i + 1] * 6.0, v0)) if flip else \
                          ((u_c[i] * 6.0, v0), (u_c[i + 1] * 6.0, v0), (u_c[i + 1] * 6.0, v1), (u_c[i] * 6.0, v1))
                else:
                    v0, v1 = j / 9.0 * 1.6, (j + 1) / 9.0 * 1.6
                    uvs = ((u_c[i] * 1.3, v0), (u_c[i] * 1.3, v1), (u_c[i + 1] * 1.3, v1), (u_c[i + 1] * 1.3, v0)) if flip else \
                          ((u_c[i] * 1.3, v0), (u_c[i + 1] * 1.3, v0), (u_c[i + 1] * 1.3, v1), (u_c[i] * 1.3, v1))
                try:
                    f = bm.faces.new(verts)
                    f.smooth = True
                    f.material_index = mat_idx
                    for loop, uv in zip(f.loops, uvs):
                        loop[uv_layer].uv = uv
                except ValueError:
                    pass

        # Turned-in wrist cuff thickness
        c_end = centers[-1]
        in_edge = []
        in_deep = []
        for p in sleeve_rings[-1]:
            radial = Vector((0.0, p.y - c_end.y, p.z - c_end.z))
            d = radial.normalized() if radial.length > 1e-6 else Vector((0, 0, 1))
            in_edge.append(bm.verts.new(p - d * 0.004))
            in_deep.append(bm.verts.new(p - d * 0.006 - Vector((side * 0.022, 0.0, 0.0))))
        for i in range(n_seg):
            i_next = (i + 1) % n_seg
            for verts, mat_idx in (
                ((grid[-1][i], grid[-1][i_next], in_edge[i_next], in_edge[i]) if flip else
                 (grid[-1][i_next], grid[-1][i], in_edge[i], in_edge[i_next]), 1),
                ((in_edge[i], in_edge[i_next], in_deep[i_next], in_deep[i]) if flip else
                 (in_edge[i_next], in_edge[i], in_deep[i], in_deep[i_next]), 0),
            ):
                try:
                    f = bm.faces.new(verts)
                    f.smooth = True
                    f.material_index = mat_idx
                    for loop in f.loops:
                        loop[uv_layer].uv = (0.5, 0.5)
                except ValueError:
                    pass


def _build_woven_belt(bm, uv_layer, outer_rings, centers, z_levels):
    """Build 3D braided red-ochre woven Slavic waist belt + left-hip knot + hanging tails."""
    n_seg = len(outer_rings[0])
    belt_j = 9
    waist_ring = outer_rings[belt_j]
    waist_c = centers[belt_j]

    prof_z = [-0.019, -0.018, -0.008, 0.008, 0.018, 0.019, 0.015, -0.015]
    prof_r = [0.001, 0.010, 0.0135, 0.0135, 0.010, 0.001, -0.002, -0.002]
    belt_rings = []
    for dz, dr in zip(prof_z, prof_r):
        ring = []
        for p in waist_ring:
            d = Vector((p.x - waist_c.x, p.y - waist_c.y, 0.0)).normalized()
            ring.append(Vector((p.x + d.x * dr, p.y + d.y * dr, dims.BELT_CENTER_Z + dz)))
        belt_rings.append(ring)
    belt_rings.append(belt_rings[0])
    u_b = [i / n_seg * 10.0 for i in range(n_seg + 1)]
    v_b = [k / (len(belt_rings) - 1) for k in range(len(belt_rings))]
    bf.add_loft_rings(bm, uv_layer, belt_rings, u_coords=u_b, v_coords=v_b, mat_index=2, closed_u=True)

    knot_theta = math.radians(308.0)
    knot_idx = int(round((knot_theta / (2.0 * math.pi)) * n_seg)) % n_seg
    p_waist_k = waist_ring[knot_idx]
    d_k = Vector((p_waist_k.x - waist_c.x, p_waist_k.y - waist_c.y, 0.0)).normalized()
    knot_pos = Vector((p_waist_k.x + d_k.x * 0.016, p_waist_k.y + d_k.y * 0.016, dims.BELT_CENTER_Z - 0.002))
    tangent_k = Vector((-d_k.y, d_k.x, 0.0)).normalized()

    for sign in (-1.0, 1.0):
        pts_k = []
        for s in range(9):
            t = -1.0 + 2.0 * s / 8.0
            off_out = 0.011 * (1.0 - 0.65 * t * t)
            pt = knot_pos + tangent_k * (t * 0.020) + Vector((0, 0, sign * t * 0.016)) + d_k * off_out
            pts_k.append(pt)
        bf.add_tube_along_curve(bm, uv_layer, pts_k, 0.011, n_sides=8, mat_index=2, u_scale=1.0, v_scale=8.0)

    tail_specs = [
        (-3.5, 0.640, 0.011),
        (+8.5, 0.695, 0.014),
    ]
    for d_deg, z_end, out_extra in tail_specs:
        th = knot_theta + math.radians(d_deg)
        idx_f = (th / (2.0 * math.pi)) * n_seg
        i0 = int(math.floor(idx_f)) % n_seg
        i1 = (i0 + 1) % n_seg
        frac = idx_f - math.floor(idx_f)

        n_steps = 12
        tail_rings = []
        half_w = 0.0135
        half_t = 0.0040
        for s in range(n_steps + 1):
            t = s / n_steps
            z = (dims.BELT_CENTER_Z - 0.015) * (1.0 - t) + z_end * t
            j_hi = 1
            while j_hi < 10 and z_levels[j_hi] < z:
                j_hi += 1
            j_lo = max(0, j_hi - 1)
            zf = 0.0 if abs(z_levels[j_hi] - z_levels[j_lo]) < 1e-6 else max(0.0, min(1.0, (z - z_levels[j_lo]) / (z_levels[j_hi] - z_levels[j_lo])))
            p_lo = outer_rings[j_lo][i0].lerp(outer_rings[j_lo][i1], frac)
            p_hi = outer_rings[j_hi][i0].lerp(outer_rings[j_hi][i1], frac)
            p_surf = p_lo.lerp(p_hi, zf)
            c_z = centers[j_lo].lerp(centers[j_hi], zf)
            n_out = Vector((p_surf.x - c_z.x, p_surf.y - c_z.y, 0.0)).normalized()
            t_side = Vector((-n_out.y, n_out.x, 0.0)).normalized()
            center_pt = Vector((p_surf.x, p_surf.y, z)) + n_out * (out_extra + 0.007 * t) + t_side * (0.006 * t * (1.0 if d_deg > 0 else -1.0))
            w = half_w * (0.72 if s == n_steps else 1.0)
            thk = half_t * (0.45 if s == n_steps else 1.0)
            ring = [
                center_pt - t_side * w - n_out * thk,
                center_pt + t_side * w - n_out * thk,
                center_pt + t_side * (w * 1.05),
                center_pt + t_side * w + n_out * thk,
                center_pt - t_side * w + n_out * thk,
                center_pt - t_side * (w * 1.05),
            ]
            tail_rings.append(ring)

        u_t = [k / 6.0 for k in range(7)]
        v_t = [s / n_steps * 5.0 for s in range(n_steps + 1)]
        grid_t = bf.add_loft_rings(bm, uv_layer, tail_rings, u_coords=u_t, v_coords=v_t, mat_index=2, closed_u=True, flip=True)
        try:
            f = bm.faces.new(list(reversed(grid_t[-1])))
            f.smooth = False
            f.material_index = 2
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass


def build(scene, col, body_obj, armature_obj, materials):
    torso_bvh = bf.build_bvh_filtered(
        body_obj, predicate=lambda c: abs(c.x) <= 0.245 or c.z < 1.15
    )
    # Exclude Dobrynya's head & beard (front chin Y < 0.04 above Z=1.465, or upper head above Z=1.515)
    # while keeping the full back trapezius & collarbones so the back collar never clips skin!
    shoulder_bvh = bf.build_bvh_filtered(
        body_obj,
        predicate=lambda c: abs(c.x) <= 0.26
        and c.z < 1.525
        and not (c.z > 1.465 and abs(c.x) < 0.105 and c.y < 0.04)
        and not (c.z > 1.510 and abs(c.x) < 0.090),
    )
    full_bvh = bf.build_bvh_filtered(body_obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    outer_rings, centers, z_levels = _build_tunic_yoke_and_collar(bm, uv_layer, torso_bvh, full_bvh, shoulder_bvh)
    _build_placket_and_button(bm, uv_layer, torso_bvh, outer_rings, z_levels)
    _build_sleeves(bm, uv_layer, full_bvh, armature_obj)
    _build_woven_belt(bm, uv_layer, outer_rings, centers, z_levels)

    obj = bf.create_mesh_object("Byliny_Kosovorotka", bm, col, materials=materials)
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=2)

    # Match skirt thigh weights closely to portki/body thighs so legs NEVER poke through during walk/run/idle!
    _match_skirt_weights(obj)
    # Strip ALL Head/Neck weights onto Spine2 so the collar stays anchored on the chest/shoulders
    # and NEVER rotates or twists when Dobrynya turns his head!
    _pin_collar_to_torso(obj)
    bf.limit_and_normalize_weights(obj, max_influences=4)
    return obj


def _pin_collar_to_torso(obj):
    """Move 100% of any Head/HeadTop_End/Neck vertex weights onto Spine2 so the kosovorotka
    collar sits solidly on Dobrynya's torso/shoulders and never moves with head turns."""
    g_spine2 = obj.vertex_groups.find("mixamorig:Spine2")
    if g_spine2 < 0:
        return
    head_groups = {
        obj.vertex_groups.find(name)
        for name in ("mixamorig:Head", "mixamorig:HeadTop_End", "mixamorig:Neck")
    }
    head_groups.discard(-1)
    if not head_groups:
        return

    mesh = obj.data
    for v in mesh.vertices:
        moved = 0.0
        cur_spine2 = 0.0
        for g in v.groups:
            if g.group in head_groups:
                moved += g.weight
            elif g.group == g_spine2:
                cur_spine2 = g.weight
        if moved > 1e-6:
            for hg in head_groups:
                obj.vertex_groups[hg].remove([v.index])
            obj.vertex_groups[g_spine2].add([v.index], cur_spine2 + moved, "REPLACE")

    # Gentle weight smooth across upper torso/collar so Spine2 <-> Shoulder transition is seamless
    bf.laplacian_smooth_weights(obj, iterations=2, factor=0.4, vert_mask=lambda v: v.co.z > 1.38)


def _match_skirt_weights(obj):
    """Give the skirt over each thigh strong UpLeg tracking (matching portki deformation!)
    while smoothing gently only across the narrow centerline between legs (|X| < 0.05) and
    blending smoothly into Hips/Spine at the waist belt (Z = 0.94..0.99)."""
    mesh = obj.data
    g_hips = obj.vertex_groups.find("mixamorig:Hips")
    g_spine = obj.vertex_groups.find("mixamorig:Spine")
    g_lleg = obj.vertex_groups.find("mixamorig:LeftUpLeg")
    g_rleg = obj.vertex_groups.find("mixamorig:RightUpLeg")
    if min(g_hips, g_lleg, g_rleg) < 0:
        return

    for v in mesh.vertices:
        z = v.co.z
        if z >= 0.955:
            continue
        # Below Z=0.87, skirt tracks thigh strongly (up to 96% UpLeg!) so portki never clips through!
        t = max(0.0, min(1.0, (0.955 - z) / (0.955 - 0.840)))
        w_leg_total = 0.15 + 0.81 * (t ** 0.7)  # 0.15 at waist -> 0.96 over thighs/hem
        w_hips = 1.0 - w_leg_total

        # Crisp side assignment with narrow 5 cm smooth transition at X=0
        sx = max(-1.0, min(1.0, v.co.x / 0.055))
        left_share = 0.5 + 0.5 * sx
        w_l = w_leg_total * left_share
        w_r = w_leg_total * (1.0 - left_share)

        for g in obj.vertex_groups:
            g.remove([v.index])
        if w_hips > 1e-4:
            obj.vertex_groups[g_hips].add([v.index], w_hips, "REPLACE")
        if w_l > 1e-4:
            obj.vertex_groups[g_lleg].add([v.index], w_l, "REPLACE")
        if w_r > 1e-4:
            obj.vertex_groups[g_rleg].add([v.index], w_r, "REPLACE")

    # Gentle 2-pass smooth only to avoid any crease at the transition seam
    bf.laplacian_smooth_weights(obj, iterations=2, factor=0.35, vert_mask=lambda v: v.co.z < 0.965)
