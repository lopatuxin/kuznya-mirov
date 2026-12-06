"""Portki (dark charcoal-grey homespun trousers) for lean bandit Light Raider:
fitted directly to games/byliny/models/enemy_bandit_lean_base.glb.
Snug pelvis/upper thigh tucked safely under shirt hem, soft natural folds at thighs/knees,
and bloused knee cuffs stepping cleanly over onuchi footwraps.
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


def build(scene, col, body_obj, armature_obj, materials=None):
    if materials is None:
        materials = [dims.M("portki")]

    full_bvh = bf.build_bvh_filtered(body_obj)
    axis_u = Vector((1.0, 0.0, 0.0))
    axis_v = Vector((0.0, 1.0, 0.0))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Pelvis / upper hip section (snug +8..11 mm inside shirt hem)
    n_pelv = 28
    z_pelv = [0.835, 0.875, 0.920, 0.962, dims.PORTKI_TOP_Z]
    pelv_rings = []
    for z in z_pelv:
        c = Vector((0.003, 0.015, z))
        r_body = bf.sample_ring_radii(
            full_bvh, c, axis_u, axis_v, n_pelv, r_max=0.36, min_r=0.055, smooth_passes=4
        )
        ease = 0.011 if z < 0.94 else 0.008
        ring = []
        for i in range(n_pelv):
            theta = 2.0 * math.pi * i / n_pelv
            r = r_body[i] + ease
            ring.append(Vector((c.x + math.cos(theta) * r, c.y + math.sin(theta) * r, z)))
        pelv_rings.append(ring)

    u_p = [i / n_pelv * 2.0 for i in range(n_pelv + 1)]
    v_p = [(z - z_pelv[0]) / (z_pelv[-1] - z_pelv[0]) * 0.6 for z in z_pelv]
    grid_p = bf.add_loft_rings(bm, uv_layer, pelv_rings, u_coords=u_p, v_coords=v_p, mat_index=0, closed_u=True)

    # Close crotch bottom & top waist rim so mesh is closed/manifold
    crotch_center = bm.verts.new(Vector((0.003, 0.018, 0.818)))
    waist_center = bm.verts.new(Vector((0.003, 0.015, dims.PORTKI_TOP_Z)))
    for i in range(n_pelv):
        i_next = (i + 1) % n_pelv
        try:
            f = bm.faces.new((grid_p[0][i_next], grid_p[0][i], crotch_center))
            f.smooth = True
            f.material_index = 0
            for l in f.loops:
                l[uv_layer].uv = (0.5, 0.0)
        except ValueError:
            pass
        try:
            ft = bm.faces.new((grid_p[-1][i], grid_p[-1][i_next], waist_center))
            ft.smooth = True
            ft.material_index = 0
            for l in ft.loops:
                l[uv_layer].uv = (0.5, 0.6)
        except ValueError:
            pass

    # 2. Left & Right trouser legs with bloused cuffs over onuchi
    n_leg = 22
    z_leg = [
        dims.PORTKI_CUFF_Z,  # 0: 0.405 tucked cuff bottom
        0.422,               # 1: cuff lower curve
        0.452,               # 2: bloused knee gather peak
        0.495,               # 3: knee joint
        0.555,               # 4: lower thigh
        0.625,               # 5: mid thigh
        0.695,               # 6: right at shirt hem
        0.770,               # 7: upper thigh (inside shirt)
        0.840,               # 8: hip blend
        0.895,               # 9: tucked inside pelvis shell
    ]

    for side in (1.0, -1.0):
        leg_bvh = bf.build_bvh_filtered(
            body_obj, predicate=lambda c, s=side: (c.x * s) > -0.012 and c.z < 0.96
        )
        pts = _leg_axis(armature_obj, side)
        leg_rings = []
        leg_centers = []
        for z in z_leg:
            c = _interp_leg_center(pts, z)
            leg_centers.append(c)
            r_body = bf.sample_ring_radii(
                leg_bvh, c, axis_u, axis_v, n_leg, r_max=0.25, min_r=0.040, smooth_passes=3
            )
            ring = []
            for i in range(n_leg):
                theta = 2.0 * math.pi * i / n_leg
                ct, st = math.cos(theta), math.sin(theta)
                rb = r_body[i]

                if z <= 0.425:
                    t_c = (z - dims.PORTKI_CUFF_Z) / (0.425 - dims.PORTKI_CUFF_Z)
                    ease = 0.018 + 0.015 * t_c
                    fold = 0.0020 * math.cos(6.0 * theta)
                elif z <= 0.560:
                    # Pronounced bloused knee puff clearly reading over onuchi even at 55-deg game view!
                    t_b = math.sin(math.pi * (z - 0.415) / (0.560 - 0.415))
                    ease = 0.022 + 0.028 * max(0.0, t_b)
                    fold = 0.0055 * max(0.0, t_b) * math.cos(5.0 * theta + 0.6 * side)
                elif z <= 0.675:
                    # Smooth taper above knee back to snug upper thigh under shirt hem!
                    t_m = (z - 0.560) / (0.675 - 0.560)
                    ease = 0.022 * (1.0 - t_m) + 0.010 * t_m
                    fold = 0.0035 * (1.0 - t_m) * math.sin(6.0 * theta + z * 16.0)
                else:
                    # Strictly snug inside shirt skirt (Z >= 0.68) so thighs NEVER poke through shirt in high run stride!
                    ease = 0.0085
                    fold = 0.0008 * math.cos(5.0 * theta)

                # Slight inner-thigh clamp to prevent left/right leg interpenetration
                r = rb + ease + fold
                p = Vector((c.x + ct * r, c.y + st * r, z))
                if side > 0 and p.x < 0.006 and z < 0.80:
                    p.x = 0.006
                elif side < 0 and p.x > 0.000 and z < 0.80:
                    p.x = 0.000
                ring.append(p)
            leg_rings.append(ring)

        u_l = [i / n_leg * 1.4 for i in range(n_leg + 1)]
        v_l = [(z - z_leg[0]) / (z_leg[-1] - z_leg[0]) * 1.8 for z in z_leg]
        grid_l = bf.add_loft_rings(bm, uv_layer, leg_rings, u_coords=u_l, v_coords=v_l, mat_index=0, closed_u=True)

        # Tuck cuff lip inward to seal bottom opening cleanly against onuchi
        cuff_inner = []
        c0 = leg_centers[0]
        for i in range(n_leg):
            p_out = leg_rings[0][i]
            d = Vector((p_out.x - c0.x, p_out.y - c0.y, 0.0))
            cuff_inner.append(bm.verts.new(Vector((c0.x + d.x * 0.70, c0.y + d.y * 0.70, dims.PORTKI_CUFF_Z + 0.018))))
        for i in range(n_leg):
            i_next = (i + 1) % n_leg
            try:
                f = bm.faces.new((grid_l[0][i_next], grid_l[0][i], cuff_inner[i], cuff_inner[i_next]))
                f.smooth = True
                f.material_index = 0
                for l in f.loops:
                    l[uv_layer].uv = (0.5, 0.0)
            except ValueError:
                pass
        # Cap hidden inner cuff & hidden top thigh inside pelvis for watertightness
        v_bot_cap = bm.verts.new(Vector((c0.x, c0.y, dims.PORTKI_CUFF_Z + 0.022)))
        v_top_cap = bm.verts.new(Vector((leg_centers[-1].x, leg_centers[-1].y, z_leg[-1])))
        for i in range(n_leg):
            i_next = (i + 1) % n_leg
            try:
                f = bm.faces.new((cuff_inner[i_next], cuff_inner[i], v_bot_cap))
                f.material_index = 0
                for l in f.loops:
                    l[uv_layer].uv = (0.5, 0.0)
            except ValueError:
                pass
            try:
                f = bm.faces.new((grid_l[-1][i], grid_l[-1][i_next], v_top_cap))
                f.material_index = 0
                for l in f.loops:
                    l[uv_layer].uv = (0.5, 1.0)
            except ValueError:
                pass

    obj = bf.create_mesh_object("BLR_portki", bm, col, materials=materials)
    bf.transfer_weights(obj, body_obj, armature_obj, scene, smooth_iters=2)
    return obj
