# Bake two high-detail 2048x2048 2x2 dead-matte botanical conifer bough atlases for Byliny
# ("Заросший тракт" mountain forest) using orthographic Cycles emission + AO passes:
#
#   1. `textures/spruce_bough/{color,normal,arm}.png` (2048x2048, 4 distinct dense European spruce boughs):
#        - Bottom-left  (0,0): Broad sweeping lower drooping spruce bough fan
#        - Bottom-right (1,0): Heavy asymmetric mid-tier layered spruce frond
#        - Top-left     (0,1): Dense upper-crown spruce spray with warm olive tip shoots
#        - Top-right    (1,1): Upright conical crown spire cluster (for ragged apex & saplings)
#
#   2. `textures/pine_bough/{color,normal,arm}.png` (2048x2048, 4 distinct Scots pine bough pads):
#        - Four organic forked cinnamon-brown woody sprays packed with lush paired pine needles
#          (6..8.5 cm) and occasional small woody pine cones tucked at shoot forks.
#
# Key AAA ARPG design points (60 px/m orthographic 55 deg camera):
#   - True 3D layered sub-shoots stacked slightly in Z so needles overlap into lush, bristly pads
#     instead of wispy flat sticks, with baked depth shading (darker inner base -> sunlit fresh tips).
#   - Dead-matte roughness (0.87..0.94) so foliage NEVER gets plastic specular shine in sun.
#   - Strong 24-step pixel color/normal bleed into transparent pixels so mipmaps stay rich green
#     with zero dark haloes or disappearance at medium/far distance.
#
# Run in background Blender:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/environment/forest/bake_conifer_atlases.py

import math
import os
import random
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dims

TEX_ROOT = os.path.join(HERE, "textures")
ATLAS = 2048
CELL_M = 1.0  # each 2x2 quadrant spans 1.0 x 1.0 m in orthographic bake space (total 2.0 x 2.0 m)


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _along(pts, t):
    lens = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(lens)
    if total <= 1e-6:
        return pts[0].copy(), Vector((0.0, 1.0, 0.0))
    goal = max(0.0, min(1.0, t)) * total
    for a, b, ln in zip(pts, pts[1:], lens):
        if goal <= ln or b is pts[-1]:
            k = min(1.0, goal / ln) if ln > 1e-6 else 0.0
            return a.lerp(b, k), (b - a).normalized()
        goal -= ln
    return pts[-1].copy(), (pts[-1] - pts[-2]).normalized()


def _bleed(rgb, alpha, steps=24):
    """Dilate opaque RGB/normal values into transparent regions WITHOUT edge wrap-around,
    so mipmaps stay rich green and quadrant edges never bleed across image borders."""
    h, w = alpha.shape
    known = alpha > 0.04
    out = rgb.copy()
    out[~known] = 0.0
    for _ in range(steps):
        if known.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(known.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            y0_dst = max(0, dy)
            y1_dst = h + min(0, dy)
            x0_dst = max(0, dx)
            x1_dst = w + min(0, dx)
            y0_src = max(0, -dy)
            y1_src = h + min(0, -dy)
            x0_src = max(0, -dx)
            x1_src = w + min(0, -dx)
            sk = known[y0_src:y1_src, x0_src:x1_src]
            sc = out[y0_src:y1_src, x0_src:x1_src]
            acc[y0_dst:y1_dst, x0_dst:x1_dst] += sc * sk[:, :, None]
            cnt[y0_dst:y1_dst, x0_dst:x1_dst] += sk.astype(np.float32)
        grow = (~known) & (cnt > 0)
        if not grow.any():
            break
        out[grow] = acc[grow] / cnt[grow, None]
        known[grow] = True
    if (~known).any() and known.any():
        out[~known] = out[known].mean(axis=0)
    return out


def _make_bake_material(name, roughness=0.90):
    """Material switching cleanly between vertex-color albedo, tangent-space normal, and ARM."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "tint"

    ao_attr = nt.nodes.new("ShaderNodeAttribute")
    ao_attr.attribute_name = "ao_pack"

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vec_mul = nt.nodes.new("ShaderNodeVectorMath")
    vec_mul.operation = "MULTIPLY_ADD"
    vec_mul.inputs[1].default_value = (0.5, 0.5, 0.5)
    vec_mul.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(geo.outputs["Normal"], vec_mul.inputs[0])

    # ARM: R = baked micro-AO from `ao_pack.R`, G = matte roughness from `ao_pack.G`, B = 0 metallic
    sep_ao = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(ao_attr.outputs["Color"], sep_ao.inputs["Color"])
    comb_arm = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_ao.outputs["Red"], comb_arm.inputs["Red"])
    nt.links.new(sep_ao.outputs["Green"], comb_arm.inputs["Green"])
    comb_arm.inputs["Blue"].default_value = 0.0

    def switch(kind):
        for lk in list(em.inputs["Color"].links):
            nt.links.remove(lk)
        if kind == "color":
            nt.links.new(vc.outputs["Color"], em.inputs["Color"])
        elif kind == "normal":
            nt.links.new(vec_mul.outputs[0], em.inputs["Color"])
        else:
            nt.links.new(comb_arm.outputs["Color"], em.inputs["Color"])

    return m, switch


def _paint_face(face, tint_layer, ao_layer, rgb, ao_val, rough_val):
    for lp in face.loops:
        lp[tint_layer] = (rgb[0], rgb[1], rgb[2], 1.0)
        lp[ao_layer] = (ao_val, rough_val, 0.0, 1.0)


def _add_stem_tube(bm, tint_layer, ao_layer, pts, r0, r1, sides, color_lin, ao_lo=0.65, ao_hi=0.88, rough=0.92):
    n = len(pts)
    if n < 2:
        return
    z_axis = Vector((0.0, 0.0, 1.0))
    rings = []
    for i, p in enumerate(pts):
        t = i / (n - 1)
        r = r0 + (r1 - r0) * t
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = z_axis.cross(d)
        side = side.normalized() if side.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        up = d.cross(side).normalized()
        ring = []
        for k in range(sides):
            ang = math.tau * k / sides
            ring.append(bm.verts.new(p + (side * math.cos(ang) + up * math.sin(ang)) * r))
        rings.append((ring, t))
    for i in range(n - 1):
        r_a, ta = rings[i]
        r_b, tb = rings[i + 1]
        ao = ao_lo + (ao_hi - ao_lo) * 0.5 * (ta + tb)
        # Shade slightly darker toward stem base so inner twigs sit quietly under lush needles
        c = tuple(v * (0.78 + 0.28 * ta) for v in color_lin)
        for k in range(sides):
            f = bm.faces.new([r_a[k], r_a[(k + 1) % sides], r_b[(k + 1) % sides], r_b[k]])
            f.smooth = True
            _paint_face(f, tint_layer, ao_layer, c, ao, rough)


def _build_spruce_quadrant(bm, tint_layer, ao_layer, ox, oy, variant, seed):
    """Build one ultra-lush 3D layered European spruce bough inside [ox, ox+1] x [oy, oy+1].
    Stem root enters at (ox + 0.5, oy + 0.02), shoots fan outward & upward in layered Z."""
    rnd = random.Random(seed)
    c_deep = _hex_lin(dims.PALETTE["spruce_deep"])
    c_mid = _hex_lin(dims.PALETTE["spruce_mid"])
    c_rich = _hex_lin(dims.PALETTE["spruce_rich"])
    c_tip = _hex_lin(dims.PALETTE["spruce_tip"])
    c_fresh = _hex_lin(dims.PALETTE["spruce_fresh"])
    c_twig = _hex_lin(dims.PALETTE["spruce_twig"])
    c_dead = _hex_lin(dims.PALETTE["dead_needle"])

    stem_margin = 0.095
    needle_margin = 0.036

    def inside_stem(p):
        return (ox + stem_margin) < p.x < (ox + CELL_M - stem_margin) and (oy + 0.015) < p.y < (oy + CELL_M - stem_margin)

    def inside(p):
        return (ox + needle_margin) < p.x < (ox + CELL_M - needle_margin) and (oy + 0.010) < p.y < (oy + CELL_M - needle_margin)

    def add_spruce_needles(pts, depth, z_layer):
        total_len = sum((b - a).length for a, b in zip(pts, pts[1:]))
        if total_len < 0.02:
            return
        # Dense bristly needles: ~1850/m on tertiary shoots, ~1400/m on main/secondary
        density = 1850 if depth >= 1 else 1350
        n_count = max(12, int(total_len * density))
        z_up = Vector((0.0, 0.0, 1.0))

        for _ in range(n_count):
            t = rnd.uniform(0.02, 1.0)
            p, d = _along(pts, t)
            side = Vector((-d.y, d.x, 0.0))
            side = side.normalized() if side.length > 1e-4 else Vector((1.0, 0.0, 0.0))

            # Spruce needles brush forward along the shoot at 35..74 deg, fanning around shoot top & sides
            ang_fwd = math.radians(rnd.uniform(34.0, 74.0))
            # Bias needles predominantly out to left/right and slightly upward (+Z) so camera sees full volume
            roll = rnd.choice((-1.0, 1.0)) * math.radians(rnd.uniform(-18.0, 62.0))
            if rnd.random() < 0.28:
                roll = math.radians(rnd.uniform(45.0, 135.0))  # upper crest needles

            radial = side * math.cos(roll) + z_up * math.sin(roll)
            out = (d * math.cos(ang_fwd) + radial * math.sin(ang_fwd)).normalized()

            # Slightly bolder needle width (2.8..3.8 mm) reads crisply at 60 px/m AND holds through mipmaps
            n_len = rnd.uniform(0.024, 0.040) * (1.0 - 0.25 * t * t)
            n_w = rnd.uniform(0.0030, 0.0044)

            # Orient quad face mostly upward toward +Z camera, tilted subtly by shoot angle for rich normals
            perp = out.cross(z_up)
            perp = perp.normalized() if perp.length > 1e-3 else side
            # Add tiny normal twist across needle for rich normal-map texture
            tilt_n = (z_up + perp * rnd.uniform(-0.35, 0.35) + out * rnd.uniform(-0.22, 0.28)).normalized()
            perp_t = out.cross(tilt_n).normalized()

            base = p + Vector((0.0, 0.0, rnd.uniform(-0.004, 0.006)))
            tip = base + out * n_len
            q = [
                base - perp_t * (n_w * 0.52),
                base + perp_t * (n_w * 0.52),
                tip + perp_t * (n_w * 0.14),
                tip - perp_t * (n_w * 0.14),
            ]
            if not all(inside(v) for v in q):
                continue

            f = bm.faces.new([bm.verts.new(v) for v in q])
            f.smooth = False

            # Natural color gradient: darker deep emerald near inner stem/lower Z layer -> fresh olive tips!
            tip_factor = min(1.0, max(0.0, 0.45 * t + 0.35 * (depth / 2.0) + 0.20 * z_layer))
            if variant == 2:
                tip_factor = min(1.0, tip_factor + 0.14)  # upper crown fresh growth
            elif variant == 0:
                tip_factor = max(0.0, tip_factor - 0.06)  # deeper mature lower bough

            roll_c = rnd.random()
            if roll_c < 0.035 and t < 0.45:
                col = c_dead
            elif tip_factor < 0.35:
                col = _lerp3(c_deep, c_mid, tip_factor / 0.35)
            elif tip_factor < 0.72:
                col = _lerp3(c_mid, c_rich, (tip_factor - 0.35) / 0.37)
            else:
                col = _lerp3(c_rich, c_fresh if rnd.random() < 0.45 else c_tip, (tip_factor - 0.72) / 0.28)

            jitter = rnd.uniform(0.84, 1.15)
            col = tuple(min(1.0, v * jitter) for v in col)

            # Micro-AO darker on deeper layer & inner shoot base, bright at tips; dead-matte roughness 0.87..0.94
            ao_val = max(0.45, min(1.0, 0.58 + 0.26 * z_layer + 0.20 * t))
            rough_val = rnd.uniform(0.87, 0.94)
            _paint_face(f, tint_layer, ao_layer, col, ao_val, rough_val)

    def grow_shoot(start, angle, length, r0, depth, z_layer):
        steps = max(4, int(length / 0.048))
        pts = [start.copy()]
        a = angle
        curve_bias = rnd.uniform(-0.07, 0.07)
        for s in range(steps):
            a += curve_bias + math.radians(rnd.uniform(-4.5, 4.5))
            dz = (0.008 if depth == 0 else 0.006) * (1.0 - s / steps)
            nxt = pts[-1] + Vector((math.cos(a) * (length / steps), math.sin(a) * (length / steps), dz))
            if not inside_stem(nxt):
                break
            pts.append(nxt)
        if len(pts) < 3:
            return
        real_len = sum((b - a_).length for a_, b in zip(pts, pts[1:]))
        _add_stem_tube(
            bm, tint_layer, ao_layer,
            [p - Vector((0.0, 0.0, 0.005)) for p in pts],
            r0, max(0.0014, r0 * 0.32), 5 if depth == 0 else 4,
            c_twig, ao_lo=0.52 + 0.15 * z_layer, ao_hi=0.78 + 0.15 * z_layer, rough=0.93,
        )
        add_spruce_needles(pts, depth, z_layer)

        if depth < 2:
            if depth == 0:
                # Variant shapes:
                # 0 = broad sweeping lower fan; 1 = asymmetric heavy frond; 2 = dense upper spray; 3 = narrow centered spire
                n_lat = (14 if variant in (0, 1) else (12 if variant == 2 else 11))
                spread_deg = (56.0 if variant == 0 else (52.0 if variant == 1 else (46.0 if variant == 2 else 34.0)))
                len_scale = (0.48 if variant == 0 else (0.45 if variant == 1 else (0.41 if variant == 2 else 0.31)))
            else:
                n_lat = rnd.randint(3, 5)
                spread_deg = 42.0
                len_scale = 0.42

            for i in range(n_lat):
                ts = (0.08 if depth == 0 else 0.15) + 0.78 * (i + rnd.uniform(0.1, 0.7)) / n_lat
                ts = min(0.90, ts)
                p, dir_ = _along(pts, ts)
                base_ang = math.atan2(dir_.y, dir_.x)
                for sign in (-1, 1) if (depth == 0 and i % 2 == 0) else (1 if i % 2 else -1,):
                    # Taper naturally to a feathery pointed bough tip (never hitting the quadrant ceiling!)
                    envelope = math.sin(math.pi * (0.14 + 0.86 * (1.0 - ts * 0.82))) ** 0.90 * (1.0 - 0.32 * ts)
                    asym = 1.0
                    if variant == 1 and sign > 0:
                        asym = 1.12
                    elif variant == 1 and sign < 0:
                        asym = 0.88
                    sub_len = real_len * len_scale * envelope * asym * rnd.uniform(0.82, 1.14)
                    if sub_len < 0.07:
                        continue
                    sub_ang = base_ang + sign * math.radians(spread_deg * rnd.uniform(0.78, 1.15))
                    sub_z = z_layer + (0.28 if depth == 0 else 0.18)
                    grow_shoot(
                        p + Vector((0.0, 0.0, 0.008 * (1 if sign > 0 else 0.5))),
                        sub_ang,
                        sub_len,
                        r0 * 0.58,
                        depth + 1,
                        min(1.0, sub_z),
                    )

    # Start both layered sprays from the EXACT same stem root so bough enters cleanly as one branch
    cx = ox + 0.50 * CELL_M
    base_y = oy + 0.032 * CELL_M
    main_len = (0.83 if variant != 3 else 0.82) * CELL_M
    lean = math.radians(rnd.uniform(-2.5, 2.5))
    if variant == 1:
        lean = math.radians(3.0)
    elif variant == 3:
        lean = math.radians(rnd.uniform(-1.2, 1.2))

    # Backing layer slightly shorter & deeper at z = 0.0
    grow_shoot(Vector((cx, base_y, 0.0)), math.pi / 2 + lean * 0.6, main_len * 0.86, 0.0065, 0, 0.10)
    # Hero upper layer at z = 0.028
    grow_shoot(Vector((cx, base_y, 0.028)), math.pi / 2 + lean, main_len, 0.0075, 0, 0.55)


def _build_pine_quadrant(bm, tint_layer, ao_layer, ox, oy, variant, seed):
    """Build one dense Scots pine bough pad inside [ox, ox+1] x [oy, oy+1]:
    forked warm cinnamon-brown twigs bursting into bushy spherical fans of 6..8.5 cm paired needles
    and small woody pine cones."""
    rnd = random.Random(seed)
    c_deep = _hex_lin(dims.PALETTE["pine_deep"])
    c_mid = _hex_lin(dims.PALETTE["pine_mid"])
    c_rich = _hex_lin(dims.PALETTE["pine_rich"])
    c_tip = _hex_lin(dims.PALETTE["pine_tip"])
    c_twig = _hex_lin(dims.PALETTE["pine_twig"])
    c_cone = _hex_lin(dims.PALETTE["pine_cone"])

    stem_margin = 0.145
    needle_margin = 0.038

    def inside_stem(p):
        return (ox + stem_margin) < p.x < (ox + CELL_M - stem_margin) and (oy + 0.02) < p.y < (oy + CELL_M - stem_margin)

    def inside(p):
        return (ox + needle_margin) < p.x < (ox + CELL_M - needle_margin) and (oy + 0.012) < p.y < (oy + CELL_M - needle_margin)

    def add_cone(pos, angle):
        # Small sculpted ovoid pine cone (~3.5 cm) nestled at woody forks
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        d = Vector((math.cos(angle), math.sin(angle), 0.15)).normalized()
        s = Vector((-d.y, d.x, 0.0)).normalized()
        u = d.cross(s).normalized()
        r_lat = rnd.uniform(0.011, 0.015)
        r_len = rnd.uniform(0.018, 0.025)
        for v in res["verts"]:
            p = pos + d * (v.co.y * r_len) + s * (v.co.x * r_lat) + u * (v.co.z * r_lat)
            v.co = p
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.smooth = True
            jit = rnd.uniform(0.82, 1.12)
            _paint_face(f, tint_layer, ao_layer, tuple(min(1.0, c * jit) for c in c_cone), 0.72, 0.92)

    def add_pine_tuft(pts, z_layer):
        total_len = sum((b - a).length for a, b in zip(pts, pts[1:]))
        if total_len < 0.03:
            return
        # Pine needles concentrate in dense pom-pom clusters along the outer 68% of each twig!
        n_count = max(35, int(total_len * 2200))
        z_up = Vector((0.0, 0.0, 1.0))
        for _ in range(n_count):
            t = rnd.uniform(0.24, 1.0)
            p, d = _along(pts, t)
            side = Vector((-d.y, d.x, 0.0))
            side = side.normalized() if side.length > 1e-4 else Vector((1.0, 0.0, 0.0))

            # At twig tip (t > 0.8), needles fan out radially in a lush starburst!
            ang_fwd = math.radians(rnd.uniform(16.0, 68.0) if t < 0.85 else rnd.uniform(8.0, 82.0))
            roll = rnd.uniform(-math.pi * 0.45, math.pi * 1.45)
            radial = side * math.cos(roll) + z_up * math.sin(roll)
            out = (d * math.cos(ang_fwd) + radial * math.sin(ang_fwd)).normalized()

            n_len = rnd.uniform(0.055, 0.088)
            n_w = rnd.uniform(0.0024, 0.0034)
            tilt_n = (z_up + side * rnd.uniform(-0.35, 0.35) + out * rnd.uniform(-0.20, 0.25)).normalized()
            perp = out.cross(tilt_n)
            perp = perp.normalized() if perp.length > 1e-3 else side

            base = p + Vector((0.0, 0.0, rnd.uniform(-0.004, 0.008)))
            tip = base + out * n_len
            q = [
                base - perp * (n_w * 0.50),
                base + perp * (n_w * 0.50),
                tip + perp * (n_w * 0.14),
                tip - perp * (n_w * 0.14),
            ]
            if not all(inside(v) for v in q):
                continue

            f = bm.faces.new([bm.verts.new(v) for v in q])
            f.smooth = False
            tip_f = min(1.0, max(0.0, 0.55 * t + 0.45 * z_layer))
            if tip_f < 0.38:
                col = _lerp3(c_deep, c_mid, tip_f / 0.38)
            elif tip_f < 0.72:
                col = _lerp3(c_mid, c_rich, (tip_f - 0.38) / 0.34)
            else:
                col = _lerp3(c_rich, c_tip, (tip_f - 0.72) / 0.28)
            jit = rnd.uniform(0.84, 1.14)
            col = tuple(min(1.0, v * jit) for v in col)
            ao_val = max(0.48, min(1.0, 0.60 + 0.24 * z_layer + 0.18 * t))
            _paint_face(f, tint_layer, ao_layer, col, ao_val, rnd.uniform(0.86, 0.93))

    def grow_twig(start, angle, length, r0, depth, z_layer):
        steps = max(4, int(length / 0.055))
        pts = [start.copy()]
        a = angle
        for s in range(steps):
            a += math.radians(rnd.uniform(-7.0, 7.0))
            nxt = pts[-1] + Vector((math.cos(a) * (length / steps), math.sin(a) * (length / steps), 0.006))
            if not inside_stem(nxt):
                break
            pts.append(nxt)
        if len(pts) < 3:
            return
        real_len = sum((b - a_).length for a_, b in zip(pts, pts[1:]))
        _add_stem_tube(
            bm, tint_layer, ao_layer,
            [p - Vector((0.0, 0.0, 0.005)) for p in pts],
            r0, max(0.0018, r0 * 0.42), 5 if depth == 0 else 4,
            c_twig, ao_lo=0.58, ao_hi=0.84, rough=0.92,
        )
        if depth >= 1 or real_len < 0.35:
            add_pine_tuft(pts, z_layer)

        if depth < 2:
            n_sub = rnd.randint(6, 8) if depth == 0 else rnd.randint(2, 4)
            for i in range(n_sub):
                ts = 0.18 + 0.72 * (i + rnd.uniform(0.0, 0.60)) / n_sub
                p, dir_ = _along(pts, min(0.92, ts))
                base_a = math.atan2(dir_.y, dir_.x)
                sign = 1 if i % 2 else -1
                sub_a = base_a + sign * math.radians(rnd.uniform(28.0, 56.0))
                envelope = 1.0 - 0.38 * ts
                sub_len = real_len * (0.46 if depth == 0 else 0.48) * envelope * rnd.uniform(0.78, 1.12)
                if sub_len < 0.08:
                    continue
                if depth == 0 and rnd.random() < 0.22:
                    add_cone(p + Vector((0.0, 0.0, 0.008)), sub_a + math.radians(25.0 * sign))
                grow_twig(
                    p + Vector((0.0, 0.0, 0.007)),
                    sub_a, sub_len, r0 * 0.62, depth + 1, min(1.0, z_layer + 0.28),
                )

    cx = ox + 0.50 * CELL_M
    base_y = oy + 0.032 * CELL_M
    lean = math.radians(rnd.uniform(-4.5, 4.5))
    # Single unified root stem forking organically into two layered pine cloud fans (zero double-stick base!)
    root_pts = [Vector((cx, base_y, 0.010)), Vector((cx + math.sin(lean) * 0.11, base_y + 0.11, 0.014))]
    _add_stem_tube(bm, tint_layer, ao_layer, root_pts, 0.010, 0.0085, 5, c_twig, ao_lo=0.58, ao_hi=0.72, rough=0.92)
    fork_p = root_pts[-1]
    grow_twig(fork_p + Vector((0.0, 0.0, -0.008)), math.pi / 2 + lean - 0.18, 0.62 * CELL_M, 0.0075, 0, 0.15)
    grow_twig(fork_p + Vector((0.0, 0.0,  0.014)), math.pi / 2 + lean + 0.14, 0.66 * CELL_M, 0.0080, 0, 0.55)


def bake_atlas(name, builder_fn, seeds):
    out_dir = os.path.join(TEX_ROOT, name)
    os.makedirs(out_dir, exist_ok=True)

    sc = bpy.data.scenes.new(f"Bake_{name}")
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.cycles.transparent_max_bounces = 32
    sc.render.film_transparent = True
    sc.render.resolution_x = ATLAS
    sc.render.resolution_y = ATLAS
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.display_settings.display_device = "sRGB"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0

    world = bpy.data.worlds.new(f"World_{name}")
    world.use_nodes = True
    sc.world = world

    mat, switch = _make_bake_material(f"Mat_{name}")
    bm = bmesh.new()
    tint_layer = bm.loops.layers.float_color.new("tint")
    ao_layer = bm.loops.layers.float_color.new("ao_pack")

    quads = [(0, 0, 0), (1, 0, 1), (0, 1, 2), (1, 1, 3)]
    for qx, qy, var in quads:
        builder_fn(bm, tint_layer, ao_layer, qx * CELL_M, qy * CELL_M, var, seeds[var])

    me = bpy.data.meshes.new(f"Mesh_{name}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)

    obj = bpy.data.objects.new(f"Obj_{name}", me)
    sc.collection.objects.link(obj)

    cam = bpy.data.cameras.new(f"Cam_{name}")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.0 * CELL_M
    cam_obj = bpy.data.objects.new(f"CamObj_{name}", cam)
    cam_obj.location = (CELL_M, CELL_M, 2.0)
    sc.collection.objects.link(cam_obj)
    sc.camera = cam_obj

    raw = {}
    for kind in ("color", "normal", "arm"):
        sc.view_settings.view_transform = "Standard" if kind == "color" else "Raw"
        switch(kind)
        raw[kind] = os.path.join(out_dir, f"_raw_{kind}.png")
        sc.render.filepath = raw[kind]
        bpy.ops.render.render(write_still=True, scene=sc.name)

    alpha = None
    stats = {}
    for kind in ("color", "normal", "arm"):
        img = bpy.data.images.load(raw[kind])
        img.colorspace_settings.name = "Non-Color"
        px = np.empty(ATLAS * ATLAS * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(ATLAS, ATLAS, 4)
        bpy.data.images.remove(img)
        os.remove(raw[kind])
        if alpha is None:
            alpha = px[:, :, 3].copy()
            stats["opaque_coverage"] = round(float((alpha > 0.38).mean()), 4)
        rgb = _bleed(px[:, :, :3], alpha, steps=28)
        if kind == "arm":
            # Clamp green roughness strictly matte [0.85..0.96] and zero metallic
            rgb[:, :, 1] = np.clip(rgb[:, :, 1], 0.85, 0.96)
            rgb[:, :, 2] = 0.0
            stats["mean_roughness"] = round(float(rgb[:, :, 1][alpha > 0.38].mean()), 3)
            stats["mean_ao"] = round(float(rgb[:, :, 0][alpha > 0.38].mean()), 3)
        elif kind == "normal":
            # Remove systematic XY tilt bias over opaque needles so shading stays balanced from every angle
            m = alpha > 0.38
            nx = rgb[:, :, 0] * 2.0 - 1.0
            ny = rgb[:, :, 1] * 2.0 - 1.0
            mx = float(nx[m].mean())
            my = float(ny[m].mean())
            nx = np.clip(nx - mx, -0.95, 0.95)
            ny = np.clip(ny - my, -0.95, 0.95)
            nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.05, 1.0))
            inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
            rgb[:, :, 0] = (nx * inv_l) * 0.5 + 0.5
            rgb[:, :, 1] = (ny * inv_l) * 0.5 + 0.5
            rgb[:, :, 2] = (nz * inv_l) * 0.5 + 0.5
            stats["normal_xy_mean"] = [
                round(float((rgb[:, :, 0][m] * 2.0 - 1.0).mean()), 4),
                round(float((rgb[:, :, 1][m] * 2.0 - 1.0).mean()), 4),
            ]
        out_arr = np.concatenate(
            [rgb, (alpha if kind == "color" else np.ones_like(alpha))[:, :, None]],
            axis=2,
        )
        out_img = bpy.data.images.new(f"Out_{name}_{kind}", ATLAS, ATLAS, alpha=(kind == "color"))
        out_img.colorspace_settings.name = "Non-Color"
        out_img.pixels.foreach_set(out_arr.ravel())
        out_img.filepath_raw = os.path.join(out_dir, f"{kind}.png")
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)

    bpy.data.objects.remove(obj)
    bpy.data.objects.remove(cam_obj)
    bpy.data.scenes.remove(sc)
    print(f"BAKED {name}:", stats)


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    if not only or "spruce" in only:
        bake_atlas("spruce_bough", _build_spruce_quadrant, seeds=(101, 202, 303, 404))
    if not only or "pine" in only:
        bake_atlas("pine_bough", _build_pine_quadrant, seeds=(505, 606, 707, 808))


if __name__ == "__main__":
    main()
