"""Dobrynya's starter portki (coarse earthy dark grey-brown homespun Rus' trousers):
snug upper pelvis/thighs tucked cleanly under kosovorotka skirt (zero poke-through!),
tailored crotch saddle, soft cloth thigh/knee creases, and clean bloused cuffs over onuchi.
"""
import math
import bmesh
from mathutils import Vector

import dims
import body_fit as bf


def _leg_axis(armature_obj, side):
    prefix = "mixamorig:Left" if side > 0 else "mixamorig:Right"
    mw = armature_obj.matrix_world
    bones = armature_obj.data.bones
    pts = []
    for suffix in ("UpLeg", "Leg", "Foot"):
        b = bones.get(prefix + suffix)
        if b is not None:
            pts.append(mw @ b.head_local)
    return pts


def _interp_leg_center(pts, z_val):
    for i in range(len(pts) - 1):
        z0, z1 = pts[i].z, pts[i + 1].z
        if z0 >= z_val >= z1 or i == len(pts) - 2:
            t = 0.0 if abs(z0 - z1) < 1e-6 else max(0.0, min(1.0, (z0 - z_val) / (z0 - z1)))
            p = pts[i].lerp(pts[i + 1], t)
            return Vector((p.x, p.y, z_val))
    p = pts[-1]
    return Vector((p.x, p.y, z_val))


def build(scene, col, body_obj, armature_obj, materials):
    full_bvh = bf.build_bvh_filtered(body_obj)
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Pelvis / upper hip section (snug +8..12 mm so it sits comfortably inside kosovorotka skirt)
    n_pelv = 40
    z_pelv = [0.835, 0.865, 0.905, 0.945, 0.990, dims.PORTKI_TOP_Z]
    pelv_rings = []
    for z in z_pelv:
        c = Vector((0.0, 0.0, z))
        r_body = bf.sample_ring_radii(
            full_bvh, c, axis_u, axis_v, n_pelv, r_max=0.40, min_r=0.06, smooth_passes=4
        )
        ease = 0.010 if z < 0.95 else 0.008
        ring = []
        for i in range(n_pelv):
            theta = 2.0 * math.pi * i / n_pelv
            r = r_body[i] + ease
            ring.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)))
        pelv_rings.append(ring)

    u_p = [i / n_pelv * 2.0 for i in range(n_pelv + 1)]
    v_p = [(z - z_pelv[0]) / (z_pelv[-1] - z_pelv[0]) * 0.6 for z in z_pelv]
    grid_p = bf.add_loft_rings(bm, uv_layer, pelv_rings, u_coords=u_p, v_coords=v_p, mat_index=0, closed_u=True)

    crotch_center = bm.verts.new(Vector((0.0, 0.01, 0.815)))
    for i in range(n_pelv):
        i_next = (i + 1) % n_pelv
        try:
            f = bm.faces.new((grid_p[0][i_next], grid_p[0][i], crotch_center))
            f.smooth = True
            f.material_index = 0
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.0)
        except ValueError:
            pass

    # 2. Left & Right trouser legs with clean bloused cuff & snug upper thighs under skirt
    n_leg = 32
    z_leg = [
        dims.PORTKI_CUFF_Z, # 0: 0.340 tucked cuff bottom
        0.355,              # 1: cuff lower curve
        0.380,              # 2: knee blouse lower
        0.415,              # 3: knee blouse peak
        0.460,              # 4: lower knee
        0.510,              # 5: knee joint
        0.575,              # 6: lower thigh
        0.645,              # 7: mid thigh
        0.705,              # 8: just at kosovorotka hem
        0.775,              # 9: upper thigh (inside kosovorotka skirt)
        0.845,              # 10: hip blend
        0.900,              # 11: tucked inside pelvis shell
    ]

    for side in (1.0, -1.0):
        leg_bvh = bf.build_bvh_filtered(
            body_obj, predicate=lambda c, s=side: (c.x * s) > -0.015 and c.z < 0.98
        )
        pts = _leg_axis(armature_obj, side)
        leg_rings = []
        leg_centers = []
        for z in z_leg:
            c = _interp_leg_center(pts, z)
            leg_centers.append(c)
            r_body = bf.sample_ring_radii(
                leg_bvh, c, axis_u, axis_v, n_leg, r_max=0.28, min_r=0.045, smooth_passes=3
            )
            ring = []
            for i in range(n_leg):
                theta = 2.0 * math.pi * i / n_leg
                ct, st = math.cos(theta), math.sin(theta)
                rb = r_body[i]

                if z <= 0.358:
                    # Clean tucked cuff hugging outside onuchi (onuchi is +12 mm -> portki cuff +19..24 mm)
                    t_c = (z - dims.PORTKI_CUFF_Z) / (0.358 - dims.PORTKI_CUFF_Z)
                    ease = 0.019 + 0.008 * t_c
                    fold = 0.0015 * math.cos(7.0 * theta)
                elif z <= 0.465:
                    # Smooth bloused knee gather matching ref_sheet_v1.jpg
                    t_b = math.sin(math.pi * (z - 0.358) / (0.465 - 0.358))
                    ease = 0.025 + 0.013 * t_b
                    fold = 0.0045 * t_b * math.cos(6.0 * theta + side * 0.7)
                elif z <= 0.670:
                    # Moderately loose homespun thighs & knees with natural horizontal/diagonal cloth creases
                    ease = 0.024
                    fold = 0.0045 * math.sin(16.0 * z + 2.0 * st) + 0.0030 * math.cos(5.0 * theta)
                else:
                    # Above Z=0.67 (under kosovorotka skirt): smoothly snugger (+9..16 mm) so portki stay inside skirt!
                    t_up = (z - 0.670) / (0.900 - 0.670)
                    ease = 0.020 * (1.0 - t_up) + 0.009 * t_up
                    fold = 0.0015 * (1.0 - t_up) * math.cos(5.0 * theta)

                r = rb + ease + fold
                px = c.x + ct * r
                if side > 0 and px < 0.004:
                    px = 0.004
                elif side < 0 and px > -0.004:
                    px = -0.004
                ring.append(Vector((px, c.y + st * r, z)))
            leg_rings.append(ring)

        u_l = [i / n_leg * 1.6 for i in range(n_leg + 1)]
        v_l = [(z - z_leg[0]) / (z_leg[-1] - z_leg[0]) * 2.0 for z in z_leg]
        grid_l = bf.add_loft_rings(bm, uv_layer, leg_rings, u_coords=u_l, v_coords=v_l, mat_index=0, closed_u=True)

        # Clean turned-in cuff rim (strictly inside outer ring, slightly higher so zero sawtooth overlap!)
        c_bot = leg_centers[0]
        in_ring = []
        for p in leg_rings[0]:
            d = Vector((p.x - c_bot.x, p.y - c_bot.y, 0.0)).normalized()
            in_ring.append(bm.verts.new(p - d * 0.009 + Vector((0.0, 0.0, 0.004))))
        for i in range(n_leg):
            i_next = (i + 1) % n_leg
            try:
                f = bm.faces.new((grid_l[0][i_next], grid_l[0][i], in_ring[i], in_ring[i_next]))
                f.smooth = True
                f.material_index = 0
                for loop in f.loops:
                    loop[uv_layer].uv = (0.5, 0.0)
            except ValueError:
                pass

    obj = bf.create_mesh_object("Byliny_Portki", bm, col, materials=materials)
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=3)
    return obj
