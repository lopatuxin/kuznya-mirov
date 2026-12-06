# Bake two high-detail 2048x2048 2x2 dead-matte botanical foliage atlases for the Byliny river
# ("Заросший тракт", речка у Калинового моста) using orthographic Cycles emission passes:
#
#   1. `textures/riparian_reeds/{color,normal,arm}.png` (2048x2048, 4 distinct riparian cards):
#        - Bottom-left  (0,0): Tall cattails & river reeds (sword blades + velvety brown cattail spikes)
#        - Bottom-right (1,0): Lush arching riverbank sedge & rush tussock with nodding seed plumes
#        - Top-left     (0,1): Deep damp woodland riverbank fern fronds
#        - Top-right    (1,1): Floating notched water-lily pads & muted yellow Slavic water-lily blossoms
#
#   2. `textures/riparian_canopy/{color,normal,arm}.png` (2048x2048, 4 distinct tree/shrub sprays):
#        - Bottom-left  (0,0): Silver-olive weeping riverbank willow drooping bough
#        - Bottom-right (1,0): Warm autumn olive-gold willow drooping spray
#        - Top-left     (0,1): Early-autumn Slavic birch branch spray (green-olive turning gold)
#        - Top-right    (1,1): Warm sunlit golden-ochre autumn birch crown spray
#
# Designed to run safely inside the live Blender via MCP (in dedicated temporary bake scenes,
# never resetting or touching other open scenes!) or via standalone Blender CLI.

import math
import os
import random
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else r"c:\projects\kuznya-mirov\art\byliny\environment\river_flora"
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import importlib
import dims
importlib.reload(dims)

TEX_ROOT = os.path.join(HERE, "textures")
ATLAS = 2048
CELL_M = 1.0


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


def _bleed(rgb, alpha, steps=28):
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
            y0_dst, y1_dst = max(0, dy), h + min(0, dy)
            x0_dst, x1_dst = max(0, dx), w + min(0, dx)
            y0_src, y1_src = max(0, -dy), h + min(0, -dy)
            x0_src, x1_src = max(0, -dx), w + min(0, -dx)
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


def _make_bake_material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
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


def _add_stem_tube(bm, tint_layer, ao_layer, pts, r0, r1, sides, color_lin, ao_lo=0.58, ao_hi=0.86, rough=0.92, col_hi=None):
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
        tm = 0.5 * (ta + tb)
        ao = ao_lo + (ao_hi - ao_lo) * tm
        if col_hi is not None:
            c = _lerp3(color_lin, col_hi, tm)
        else:
            c = tuple(v * (0.82 + 0.22 * tm) for v in color_lin)
        for k in range(sides):
            f = bm.faces.new([r_a[k], r_a[(k + 1) % sides], r_b[(k + 1) % sides], r_b[k]])
            f.smooth = True
            _paint_face(f, tint_layer, ao_layer, c, ao, rough)


def _add_sculpted_leaf(bm, tint_layer, ao_layer, base, fwd, side, length, width, arch, fold, col_base, col_tip, ao_base, ao_tip, rough, inside_fn, shape="oval"):
    """Add a smooth 3D curved botanical leaf with central midrib fold."""
    z_up = Vector((0.0, 0.0, 1.0))
    if shape == "lance":
        # Long slender lanceolate willow leaf
        stations = [
            (0.16, 0.34, 0.25, 0.55),
            (0.36, 0.50, 0.55, 1.00),
            (0.62, 0.38, 0.72, 0.85),
            (0.84, 0.16, 0.52, 0.45),
        ]
    elif shape == "birch":
        # Classic triangular-diamond birch leaf (widest near base, pointed tip)
        stations = [
            (0.20, 0.44, 0.28, 0.65),
            (0.38, 0.54, 0.62, 1.00),
            (0.62, 0.36, 0.82, 0.82),
            (0.84, 0.14, 0.60, 0.45),
        ]
    else:
        stations = [
            (0.18, 0.28, 0.25, 0.55),
            (0.40, 0.50, 0.58, 1.00),
            (0.64, 0.44, 0.80, 0.90),
            (0.84, 0.24, 0.62, 0.55),
        ]
    p0 = base
    p_tip = base + fwd * length + z_up * (arch * 0.20)
    rings = []
    all_pts = [p0, p_tip]
    for tf, wf, af, ff in stations:
        pc = base + fwd * (length * tf) + z_up * (arch * af)
        pl = pc - side * (width * wf) + z_up * (fold * ff)
        pr = pc + side * (width * wf) + z_up * (fold * ff)
        rings.append((pl, pc, pr, tf))
        all_pts.extend((pl, pc, pr))
    if not all(inside_fn(p) for p in all_pts):
        return

    v0 = bm.verts.new(p0)
    v_tip = bm.verts.new(p_tip)
    vr = [(bm.verts.new(pl), bm.verts.new(pc), bm.verts.new(pr), tf) for pl, pc, pr, tf in rings]

    def put(verts, tf):
        try:
            f = bm.faces.new(verts)
        except ValueError:
            return
        f.smooth = True
        _paint_face(f, tint_layer, ao_layer, _lerp3(col_base, col_tip, tf), ao_base + (ao_tip - ao_base) * tf, rough)

    put((v0, vr[0][1], vr[0][0]), 0.10)
    put((v0, vr[0][2], vr[0][1]), 0.10)
    for i in range(len(vr) - 1):
        al, ac, ar, ta = vr[i]
        bl, bc, br, tb = vr[i + 1]
        tm = 0.5 * (ta + tb)
        put((al, ac, bc, bl), tm)
        put((ac, ar, br, bc), tm)
    put((vr[-1][0], vr[-1][1], v_tip), 0.94)
    put((vr[-1][1], vr[-1][2], v_tip), 0.94)


def _add_blade_ribbon(bm, tint_layer, ao_layer, bx, by, bz, h, lean, w0, segs, c0, c1, ao0, ao1, rough, inside_fn, arch_z=0.025, curl=0.0):
    prev_l = prev_m = prev_r = None
    for s in range(segs + 1):
        t = s / segs
        px = bx + lean * (t ** 1.55) * h * 0.68 + curl * math.sin(math.pi * t) * 0.04
        py = by + h * (t - 0.10 * t * t)
        pz = bz + arch_z * math.sin(math.pi * t)
        w = w0 * (1.0 - 0.86 * (t ** 1.28))
        fold_z = w * 0.18
        pl = Vector((px - w * 0.5, py, pz + fold_z))
        pm = Vector((px, py, pz))
        pr = Vector((px + w * 0.5, py, pz + fold_z))
        if not (inside_fn(pl) and inside_fn(pr)):
            break
        vl = bm.verts.new(pl)
        vm = bm.verts.new(pm)
        vr = bm.verts.new(pr)
        if prev_l is not None:
            col = _lerp3(c0, c1, t)
            ao = ao0 + (ao1 - ao0) * t
            for verts in ((prev_l, prev_m, vm, vl), (prev_m, prev_r, vr, vm)):
                f = bm.faces.new(verts)
                f.smooth = True
                _paint_face(f, tint_layer, ao_layer, col, ao, rough)
        prev_l, prev_m, prev_r = vl, vm, vr


def _build_cattail_reeds_quadrant(bm, tint_layer, ao_layer, ox, oy, seed):
    """(0,0) Tall sword-leaved river reeds + iconic dark velvety brown cattail spikes."""
    rnd = random.Random(seed)
    c_root = _hex_lin(dims.PALETTE["reed_root"])
    c_mid = _hex_lin(dims.PALETTE["reed_mid"])
    c_tip = _hex_lin(dims.PALETTE["reed_tip"])
    c_dry = _hex_lin(dims.PALETTE["reed_dry"])
    c_stalk = _hex_lin(dims.PALETTE["cattail_stalk"])
    c_hdark = _hex_lin(dims.PALETTE["cattail_head_dark"])
    c_hmid = _hex_lin(dims.PALETTE["cattail_head_mid"])
    c_spike = _hex_lin(dims.PALETTE["cattail_spike"])

    def in_box(p):
        return (ox + 0.022) < p.x < (ox + CELL_M - 0.022) and (oy + 0.005) < p.y < (oy + CELL_M - 0.020)

    # 1. Dense stratified fanning broad reed / cattail sword blades (continuous lush base + graceful outer arch)
    n_blades = 74
    for k in range(n_blades):
        u = -0.34 + 0.68 * ((k + rnd.uniform(0.15, 0.85)) / n_blades)
        bx = ox + 0.50 + u
        by = oy + 0.012 + rnd.uniform(0.0, 0.022)
        bz = rnd.uniform(0.0, 0.032)
        h = rnd.uniform(0.54, 0.94) * (1.0 - 0.30 * abs(u))
        lean = u * rnd.uniform(0.75, 1.45) + rnd.uniform(-0.14, 0.14)
        w0 = rnd.uniform(0.024, 0.040)
        is_dry = rnd.random() < 0.24
        j = rnd.uniform(0.86, 1.14)
        c0 = tuple(min(1.0, v * j) for v in (c_root if not is_dry else c_mid))
        c1 = tuple(min(1.0, v * j) for v in (c_tip if not is_dry else c_dry))
        _add_blade_ribbon(
            bm, tint_layer, ao_layer, bx, by, bz, h, lean, w0, 6,
            c0, c1, 0.48, 0.94, rnd.uniform(0.88, 0.95), in_box,
            arch_z=rnd.uniform(0.016, 0.036), curl=rnd.uniform(-0.7, 0.7),
        )

    # 2. Five unmistakable velvety dark-brown cattail stalks with cylindrical flower heads!
    stalk_specs = [
        (-0.19, 0.78, -0.14),
        (-0.07, 0.88, -0.05),
        ( 0.04, 0.92,  0.04),
        ( 0.15, 0.83,  0.12),
        ( 0.24, 0.73,  0.18),
    ]
    for si, (u_off, sh, lean_s) in enumerate(stalk_specs):
        bx = ox + 0.50 + u_off + rnd.uniform(-0.015, 0.015)
        by = oy + 0.015
        bz = 0.045 + (si % 2) * 0.010
        head_start = sh * 0.67
        head_end = sh * 0.88
        tip_end = min(0.96, sh * 0.97)

        # Lower cylindrical stalk up to head
        pts_low = []
        for i in range(6):
            t = i / 5.0
            y = by + head_start * t
            x = bx + lean_s * (t ** 1.35) * 0.24
            pts_low.append(Vector((x, y, bz + 0.008 * math.sin(math.pi * t))))
        _add_stem_tube(bm, tint_layer, ao_layer, pts_low, 0.011, 0.009, 6, c_stalk, 0.54, 0.82, 0.91, col_hi=c_mid)

        # Velvety cigar-shaped dark-brown cattail head (9 stations with rounded shoulders)
        p_h0 = pts_low[-1]
        p_h1 = Vector((bx + lean_s * 0.30, by + head_end, bz + 0.012))
        n_st = 8
        head_rings = []
        z_axis = Vector((0.0, 0.0, 1.0))
        d_h = (p_h1 - p_h0).normalized()
        side_h = z_axis.cross(d_h).normalized()
        up_h = d_h.cross(side_h).normalized()
        for i in range(n_st + 1):
            t = i / n_st
            env = math.sin(math.pi * (0.08 + 0.84 * t)) ** 0.38
            rad = 0.025 * env
            pc = p_h0.lerp(p_h1, t)
            ring = []
            for k in range(8):
                ang = math.tau * k / 8.0
                ring.append(bm.verts.new(pc + (side_h * math.cos(ang) + up_h * math.sin(ang)) * rad))
            head_rings.append((ring, t))
        for i in range(n_st):
            ra, ta = head_rings[i]
            rb, tb = head_rings[i + 1]
            tm = 0.5 * (ta + tb)
            for k in range(8):
                f = bm.faces.new([ra[k], ra[(k + 1) % 8], rb[(k + 1) % 8], rb[k]])
                f.smooth = True
                # Give crisp 3D cylindrical shading along the velvety cattail spike
                nz = max(-1.0, min(1.0, f.normal.z))
                shade = 0.65 + 0.45 * (0.5 + 0.5 * nz)
                col = tuple(min(1.0, ch * shade) for ch in _lerp3(c_hdark, c_hmid, 0.35 + 0.5 * math.sin(math.pi * tm)))
                _paint_face(f, tint_layer, ao_layer, col, 0.72 + 0.16 * nz, 0.94)

        # Slender dry upper spike above the brown head
        p_tip = Vector((bx + lean_s * 0.33, by + tip_end, bz + 0.010))
        if in_box(p_tip):
            _add_stem_tube(bm, tint_layer, ao_layer, [p_h1, p_tip], 0.005, 0.0018, 5, c_spike, 0.78, 0.90, 0.93)


def _build_sedge_quadrant(bm, tint_layer, ao_layer, ox, oy, seed):
    """(1,0) Dense lush arching dark-emerald & olive riverbank sedge tussock."""
    rnd = random.Random(seed)
    c_deep = _hex_lin(dims.PALETTE["sedge_deep"])
    c_mid = _hex_lin(dims.PALETTE["sedge_mid"])
    c_light = _hex_lin(dims.PALETTE["sedge_light"])
    c_dry = _hex_lin(dims.PALETTE["sedge_dry"])
    c_plume = _hex_lin(dims.PALETTE["sedge_plume"])

    def in_box(p):
        return (ox + 0.020) < p.x < (ox + CELL_M - 0.020) and (oy + 0.005) < p.y < (oy + CELL_M - 0.020)

    # 105 arching lush sedge blades fanning outward like a waterfall of damp grass
    for k in range(105):
        u = rnd.uniform(-0.34, 0.34)
        bx = ox + 0.50 + u
        by = oy + 0.010 + rnd.uniform(0.0, 0.025)
        bz = rnd.uniform(0.0, 0.036)
        h = rnd.uniform(0.42, 0.86) * (1.0 - 0.32 * abs(u))
        lean = u * rnd.uniform(0.75, 1.55) + rnd.uniform(-0.16, 0.16)
        w0 = rnd.uniform(0.017, 0.030)
        r_pick = rnd.random()
        if r_pick < 0.55:
            c0, c1 = c_deep, c_mid
        elif r_pick < 0.84:
            c0, c1 = c_mid, c_light
        else:
            c0, c1 = c_mid, c_dry
        j = rnd.uniform(0.86, 1.14)
        c0 = tuple(min(1.0, v * j) for v in c0)
        c1 = tuple(min(1.0, v * j) for v in c1)
        _add_blade_ribbon(
            bm, tint_layer, ao_layer, bx, by, bz, h, lean, w0, 6,
            c0, c1, 0.46, 0.94, rnd.uniform(0.87, 0.94), in_box,
            arch_z=rnd.uniform(0.018, 0.038), curl=rnd.uniform(-0.6, 0.6),
        )
        # Occasional nodding brownish-tan sedge seed spikelet
        if k % 8 == 0 and h > 0.62:
            tip = Vector((bx + lean * h * 0.64, by + h * 0.84, bz + 0.030))
            for m in range(5):
                sp = tip + Vector((rnd.uniform(-0.020, 0.020), m * 0.015, rnd.uniform(-0.003, 0.008)))
                if not in_box(sp):
                    continue
                _add_sculpted_leaf(
                    bm, tint_layer, ao_layer, sp,
                    Vector((rnd.uniform(-0.4, 0.4), 1.0, 0.05)).normalized(),
                    Vector((1.0, 0.0, 0.0)), 0.028, 0.013, 0.005, 0.004,
                    c_plume, c_dry, 0.72, 0.90, 0.92, in_box,
                )


def _build_river_fern_quadrant(bm, tint_layer, ao_layer, ox, oy, seed):
    """(0,1) Lush damp shaded woodland riverbank fern fronds."""
    rnd = random.Random(seed)
    c_deep = _hex_lin(dims.PALETTE["fern_deep"])
    c_mid = _hex_lin(dims.PALETTE["fern_mid"])
    c_tip = _hex_lin(dims.PALETTE["fern_tip"])
    c_rach = _hex_lin(dims.PALETTE["fern_rachis"])

    def in_box(p):
        return (ox + 0.022) < p.x < (ox + CELL_M - 0.022) and (oy + 0.008) < p.y < (oy + CELL_M - 0.022)

    cx = ox + 0.50
    by = oy + 0.014
    for i in range(9):
        ang = math.pi / 2 + math.radians(-50.0 + 100.0 * (i / 8.0) + rnd.uniform(-5.0, 5.0))
        flen = rnd.uniform(0.56, 0.88)
        z_l = (i % 3) * 0.016
        pts = [Vector((cx + rnd.uniform(-0.05, 0.05), by, z_l))]
        a = ang
        curve = -0.055 if ang > math.pi / 2 else 0.055
        for _ in range(7):
            a += curve
            nxt = pts[-1] + Vector((math.cos(a) * (flen / 7), math.sin(a) * (flen / 7), 0.003))
            if not in_box(nxt):
                break
            pts.append(nxt)
        if len(pts) < 3:
            continue
        _add_stem_tube(bm, tint_layer, ao_layer, pts, 0.0055, 0.0015, 4, c_rach, 0.48, 0.80, 0.91)
        n_pinnae = 16
        for k in range(n_pinnae):
            t = 0.12 + 0.86 * (k / (n_pinnae - 1))
            p, d = _along(pts, t)
            env = math.sin(math.pi * (0.10 + 0.90 * (1.0 - t * 0.84))) * (1.0 - 0.30 * t)
            ll = 0.140 * env * rnd.uniform(0.88, 1.12)
            lw = ll * 0.38
            if ll < 0.022:
                continue
            ba = math.atan2(d.y, d.x)
            for sgn in (-1.0, 1.0):
                la = ba + sgn * math.radians(64.0)
                lf = Vector((math.cos(la), math.sin(la), 0.06)).normalized()
                ls = Vector((-lf.y, lf.x, 0.0)).normalized()
                j = rnd.uniform(0.86, 1.14)
                c0 = tuple(min(1.0, ch * j) for ch in _lerp3(c_deep, c_mid, t))
                c1 = tuple(min(1.0, ch * j) for ch in _lerp3(c_mid, c_tip, t))
                _add_sculpted_leaf(
                    bm, tint_layer, ao_layer, p + Vector((0.0, 0.0, 0.005)), lf, ls, ll, lw,
                    arch=0.008, fold=0.005, col_base=c0, col_tip=c1,
                    ao_base=0.50 + 0.32 * t, ao_tip=0.70 + 0.25 * t, rough=rnd.uniform(0.86, 0.93), inside_fn=in_box,
                )


def _add_lily_pad(bm, tint_layer, ao_layer, center, radius, notch_ang, z_base, rnd):
    """Add a smooth, organically shaded notched floating water-lily pad with subtle radial veins & rim."""
    c_deep = _hex_lin(dims.PALETTE["lily_deep"])
    c_mid = _hex_lin(dims.PALETTE["lily_mid"])
    c_edge = _hex_lin(dims.PALETTE["lily_edge"])
    c_bronze = _hex_lin(dims.PALETTE["lily_bronze"])
    c_vein = _hex_lin(dims.PALETTE["lily_vein"])

    j = rnd.uniform(0.86, 1.12)
    bronze_mix = rnd.uniform(0.18, 0.52)
    c_rim = _lerp3(c_edge, c_bronze, bronze_mix)

    n_seg = 40
    notch_half = math.radians(rnd.uniform(14.0, 21.0))
    span = math.tau - 2.0 * notch_half
    asp = rnd.uniform(0.92, 1.07)
    r_fracs = (0.28, 0.58, 0.84, 1.00)
    z_offs = (0.002, 0.004, 0.007, 0.012)

    v_ctr = bm.verts.new(Vector((center[0], center[1], z_base + 0.001)))
    rings = [[] for _ in r_fracs]
    angs = []
    for i in range(n_seg + 1):
        f = i / n_seg
        ang = notch_ang + notch_half + span * f
        angs.append(ang)
        wob = 1.0 + 0.025 * math.sin(ang * 5.0 + notch_ang) + 0.016 * math.cos(ang * 8.0 - notch_ang)
        notch_taper = 1.0 - 0.16 * math.exp(-((min(f, 1.0 - f) / 0.09) ** 2))
        rx = radius * wob * notch_taper
        ry = radius * asp * wob * notch_taper
        ca, sa = math.cos(ang), math.sin(ang)
        for ri, (rf, zo) in enumerate(zip(r_fracs, z_offs)):
            rings[ri].append(bm.verts.new(Vector((center[0] + ca * rx * rf, center[1] + sa * ry * rf, z_base + zo))))

    def pad_col(rf, ang):
        # Smooth radial transition: deep center -> lush emerald-olive body -> soft bronze-olive outer lip
        if rf < 0.62:
            base = _lerp3(c_deep, c_mid, rf / 0.62)
        else:
            base = _lerp3(c_mid, c_rim, ((rf - 0.62) / 0.38) ** 1.35)
        # Soft radiating veins + organic blotch modulation
        vein = (0.5 + 0.5 * math.cos((ang - notch_ang) * 11.0)) ** 6
        blotch = 0.5 + 0.5 * math.sin(ang * 3.0 + rf * 5.0 + notch_ang)
        col = _lerp3(base, c_vein, vein * 0.24 * (1.0 - 0.45 * rf))
        mul = j * (0.91 + 0.16 * blotch)
        return tuple(min(1.0, ch * mul) for ch in col)

    def paint_smooth_face(face, vert_params):
        face.smooth = True
        for lp, (rf, ang) in zip(face.loops, vert_params):
            c = pad_col(rf, ang)
            ao = 0.68 + 0.24 * rf
            lp[tint_layer] = (c[0], c[1], c[2], 1.0)
            lp[ao_layer] = (ao, 0.76 + 0.06 * rf, 0.0, 1.0)

    for i in range(n_seg):
        a0, a1 = angs[i], angs[i + 1]
        am = 0.5 * (a0 + a1)
        f0 = bm.faces.new((v_ctr, rings[0][i], rings[0][i + 1]))
        paint_smooth_face(f0, ((0.0, am), (r_fracs[0], a0), (r_fracs[0], a1)))
        for ri in range(len(r_fracs) - 1):
            f = bm.faces.new((rings[ri][i], rings[ri + 1][i], rings[ri + 1][i + 1], rings[ri][i + 1]))
            paint_smooth_face(
                f,
                ((r_fracs[ri], a0), (r_fracs[ri + 1], a0), (r_fracs[ri + 1], a1), (r_fracs[ri], a1)),
            )


def _add_water_lily_flower(bm, tint_layer, ao_layer, center, radius, z_base, rnd):
    """Delicate multi-layered muted cream-yellow Slavic кубышка / кувшинка blossom."""
    c_out = _hex_lin(dims.PALETTE["flower_outer"])
    c_in = _hex_lin(dims.PALETTE["flower_inner"])
    c_ctr = _hex_lin(dims.PALETTE["flower_center"])

    def dummy_in(_p):
        return True

    for ring_i, (n_pet, len_mul, w_mul, z_off, col0, col1) in enumerate([
        (8, 1.00, 0.44, 0.004, c_out, c_in),
        (8, 0.80, 0.40, 0.012, c_out, c_in),
        (6, 0.56, 0.36, 0.020, c_in, c_in),
    ]):
        for k in range(n_pet):
            ang = math.tau * k / n_pet + ring_i * 0.38 + rnd.uniform(-0.10, 0.10)
            fwd = Vector((math.cos(ang), math.sin(ang), 0.24 + ring_i * 0.24)).normalized()
            side = Vector((-fwd.y, fwd.x, 0.0)).normalized()
            _add_sculpted_leaf(
                bm, tint_layer, ao_layer,
                Vector((center[0], center[1], z_base + z_off)),
                fwd, side, radius * len_mul, radius * w_mul * len_mul,
                arch=0.014, fold=0.008, col_base=col0, col_tip=col1,
                ao_base=0.72 + 0.06 * ring_i, ao_tip=0.96, rough=0.84, inside_fn=dummy_in,
            )
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius * 0.24)
    for v in res["verts"]:
        v.co.z *= 0.65
        v.co += Vector((center[0], center[1], z_base + 0.026))
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.smooth = True
        _paint_face(f, tint_layer, ao_layer, c_ctr, 0.88, 0.85)


def _build_water_lilies_quadrant(bm, tint_layer, ao_layer, ox, oy, seed):
    """(1,1) Cluster of floating notched water-lily pads + 2 muted yellow Slavic water-lilies."""
    rnd = random.Random(seed)
    pads = [
        (0.30, 0.34, 0.165, 0.6),
        (0.56, 0.28, 0.145, 2.4),
        (0.74, 0.46, 0.155, 4.1),
        (0.46, 0.54, 0.180, 1.3),
        (0.24, 0.62, 0.140, 5.2),
        (0.66, 0.72, 0.160, 3.0),
        (0.42, 0.78, 0.135, 0.2),
        (0.80, 0.26, 0.105, 3.8),
        (0.22, 0.20, 0.095, 1.9),
    ]
    for idx, (u, v, rad, nang) in enumerate(pads):
        _add_lily_pad(bm, tint_layer, ao_layer, (ox + u, oy + v), rad, nang, idx * 0.003, rnd)
    _add_water_lily_flower(bm, tint_layer, ao_layer, (ox + 0.49, oy + 0.48), 0.088, 0.034, rnd)
    _add_water_lily_flower(bm, tint_layer, ao_layer, (ox + 0.67, oy + 0.67), 0.072, 0.036, rnd)


def _build_willow_quadrant(bm, tint_layer, ao_layer, ox, oy, warm_variant, seed):
    """Graceful slender weeping willow shoots densely lined with narrow lance-shaped leaves."""
    rnd = random.Random(seed)
    c_twig = _hex_lin(dims.PALETTE["willow_twig"])
    c_shoot = _hex_lin(dims.PALETTE["willow_shoot"])
    c_deep = _hex_lin(dims.PALETTE["willow_deep"])
    c_mid = _hex_lin(dims.PALETTE["willow_mid"])
    c_silv = _hex_lin(dims.PALETTE["willow_silver"])
    c_gold = _hex_lin(dims.PALETTE["willow_gold"])

    def in_stem(p):
        return (ox + 0.08) < p.x < (ox + CELL_M - 0.08) and (oy + 0.015) < p.y < (oy + CELL_M - 0.06)

    def in_leaf(p):
        return (ox + 0.025) < p.x < (ox + CELL_M - 0.025) and (oy + 0.010) < p.y < (oy + CELL_M - 0.025)

    def populate_willow_leaves(pts, z_layer):
        total = sum((b - a).length for a, b in zip(pts, pts[1:]))
        if total < 0.04:
            return
        count = max(10, int(total * 78))
        for k in range(count):
            t = 0.08 + 0.90 * (k + rnd.uniform(0.1, 0.85)) / count
            p, d = _along(pts, min(1.0, t))
            sgn = 1.0 if (k % 2 == 0) else -1.0
            # Narrow acute angle along the drooping shoot (iconic willow silhouette!)
            ang = math.atan2(d.y, d.x) + sgn * math.radians(rnd.uniform(16.0, 44.0))
            fwd = Vector((math.cos(ang), math.sin(ang), rnd.uniform(-0.10, 0.18))).normalized()
            side = Vector((-fwd.y, fwd.x, 0.0)).normalized()
            l_len = rnd.uniform(0.105, 0.165) * (1.0 - 0.22 * t)
            l_w = l_len * rnd.uniform(0.22, 0.30)
            r = rnd.random()
            if warm_variant:
                if r < 0.32:
                    c0, c1 = c_mid, c_silv
                elif r < 0.78:
                    c0, c1 = c_mid, c_gold
                else:
                    c0, c1 = c_silv, c_gold
            else:
                if r < 0.42:
                    c0, c1 = c_deep, c_mid
                elif r < 0.84:
                    c0, c1 = c_mid, c_silv
                else:
                    c0, c1 = c_mid, c_gold
            j = rnd.uniform(0.86, 1.14)
            c0 = tuple(min(1.0, ch * j * (0.80 + 0.22 * z_layer)) for ch in c0)
            c1 = tuple(min(1.0, ch * j * (0.86 + 0.18 * z_layer)) for ch in c1)
            ao_b = max(0.50, min(0.95, 0.56 + 0.24 * z_layer + 0.14 * t))
            _add_sculpted_leaf(
                bm, tint_layer, ao_layer,
                p + Vector((0.0, 0.0, rnd.uniform(0.002, 0.014))),
                fwd, side, l_len, l_w,
                arch=rnd.uniform(0.006, 0.016), fold=rnd.uniform(0.004, 0.010),
                col_base=c0, col_tip=c1, ao_base=ao_b, ao_tip=min(1.0, ao_b + 0.14),
                rough=rnd.uniform(0.84, 0.92), inside_fn=in_leaf, shape="lance",
            )

    def grow_shoot(start, angle, length, r0, depth, z_layer):
        steps = max(5, int(length / 0.055))
        pts = [start.copy()]
        a = angle
        drift = rnd.uniform(-0.07, 0.07)
        for _ in range(steps):
            a += drift + math.radians(rnd.uniform(-5.5, 5.5))
            nxt = pts[-1] + Vector((math.cos(a) * (length / steps), math.sin(a) * (length / steps), 0.003))
            if not in_stem(nxt):
                break
            pts.append(nxt)
        if len(pts) < 2:
            return
        real_len = sum((b - a_).length for a_, b in zip(pts, pts[1:]))
        _add_stem_tube(
            bm, tint_layer, ao_layer,
            [p - Vector((0.0, 0.0, 0.005)) for p in pts],
            r0, max(0.0014, r0 * 0.32), 4, c_twig if depth == 0 else c_shoot,
            ao_lo=0.52 + 0.15 * z_layer, ao_hi=0.80 + 0.12 * z_layer, rough=0.92,
        )
        populate_willow_leaves(pts, z_layer)
        if depth == 0:
            for i in range(8):
                ts = 0.12 + 0.72 * (i / 7.0)
                p, d = _along(pts, ts)
                ba = math.atan2(d.y, d.x)
                sgn = 1 if (i % 2 == 0) else -1
                sub_len = real_len * 0.56 * (1.0 - 0.25 * ts) * rnd.uniform(0.85, 1.15)
                grow_shoot(
                    p + Vector((0.0, 0.0, 0.008)),
                    ba + sgn * math.radians(rnd.uniform(18.0, 34.0)),
                    sub_len, r0 * 0.58, 1, min(1.0, z_layer + 0.28),
                )

    cx = ox + 0.50 * CELL_M
    by = oy + 0.028 * CELL_M
    grow_shoot(Vector((cx - 0.02, by, 0.000)), math.pi / 2 + math.radians(-11.0), 0.86, 0.0075, 0, 0.18)
    grow_shoot(Vector((cx + 0.02, by, 0.026)), math.pi / 2 + math.radians(10.0), 0.88, 0.0078, 0, 0.58)
    grow_shoot(Vector((cx, by, 0.044)), math.pi / 2 + math.radians(-1.5), 0.90, 0.0068, 0, 0.78)


def _build_birch_quadrant(bm, tint_layer, ao_layer, ox, oy, golden_variant, seed):
    """Airy Slavic autumn birch branch spray with fine dark twigs & diamond-shaped gold/olive leaves."""
    rnd = random.Random(seed)
    c_twig = _hex_lin(dims.PALETTE["birch_twig"])
    c_deep = _hex_lin(dims.PALETTE["birch_deep"])
    c_mid = _hex_lin(dims.PALETTE["birch_mid"])
    c_gold = _hex_lin(dims.PALETTE["birch_gold"])
    c_ochre = _hex_lin(dims.PALETTE["birch_ochre"])
    c_russet = _hex_lin(dims.PALETTE["birch_russet"])

    def in_stem(p):
        return (ox + 0.09) < p.x < (ox + CELL_M - 0.09) and (oy + 0.015) < p.y < (oy + CELL_M - 0.08)

    def in_leaf(p):
        return (ox + 0.026) < p.x < (ox + CELL_M - 0.026) and (oy + 0.012) < p.y < (oy + CELL_M - 0.026)

    def populate_birch_leaves(pts, depth, z_layer):
        total = sum((b - a).length for a, b in zip(pts, pts[1:]))
        if total < 0.03:
            return
        density = 64 if depth >= 1 else 42
        count = max(6, int(total * density))
        for k in range(count):
            t = 0.12 + 0.86 * (k + rnd.uniform(0.1, 0.85)) / count
            p, d = _along(pts, min(1.0, t))
            sgn = 1.0 if (k % 2 == 0) else -1.0
            ang = math.atan2(d.y, d.x) + sgn * math.radians(rnd.uniform(24.0, 68.0))
            if t > 0.88:
                ang = math.atan2(d.y, d.x) + math.radians(rnd.uniform(-22.0, 22.0))
            fwd = Vector((math.cos(ang), math.sin(ang), rnd.uniform(-0.12, 0.22))).normalized()
            side = Vector((-fwd.y, fwd.x, 0.0)).normalized()
            l_len = rnd.uniform(0.068, 0.108) * (1.0 - 0.16 * t)
            l_w = l_len * rnd.uniform(0.72, 0.88)
            r = rnd.random()
            if golden_variant:
                if r < 0.22:
                    c0, c1 = c_mid, c_gold
                elif r < 0.76:
                    c0, c1 = c_gold, c_ochre
                else:
                    c0, c1 = c_ochre, c_russet
            else:
                if r < 0.36:
                    c0, c1 = c_deep, c_mid
                elif r < 0.78:
                    c0, c1 = c_mid, c_gold
                else:
                    c0, c1 = c_gold, c_ochre
            j = rnd.uniform(0.86, 1.14)
            c0 = tuple(min(1.0, ch * j * (0.80 + 0.22 * z_layer)) for ch in c0)
            c1 = tuple(min(1.0, ch * j * (0.88 + 0.18 * z_layer)) for ch in c1)
            ao_b = max(0.50, min(0.95, 0.58 + 0.24 * z_layer + 0.12 * t))
            _add_sculpted_leaf(
                bm, tint_layer, ao_layer,
                p + Vector((0.0, 0.0, rnd.uniform(0.002, 0.014))),
                fwd, side, l_len, l_w,
                arch=rnd.uniform(0.006, 0.016), fold=rnd.uniform(0.005, 0.012),
                col_base=c0, col_tip=c1, ao_base=ao_b, ao_tip=min(1.0, ao_b + 0.14),
                rough=rnd.uniform(0.85, 0.93), inside_fn=in_leaf, shape="birch",
            )

    def grow(start, angle, length, r0, depth, z_layer):
        steps = max(4, int(length / 0.055))
        pts = [start.copy()]
        a = angle
        bend = rnd.uniform(-0.08, 0.08)
        for _ in range(steps):
            a += bend + math.radians(rnd.uniform(-7.0, 7.0))
            nxt = pts[-1] + Vector((math.cos(a) * (length / steps), math.sin(a) * (length / steps), 0.004))
            if not in_stem(nxt):
                break
            pts.append(nxt)
        if len(pts) < 2:
            return
        real_len = sum((b - a_).length for a_, b in zip(pts, pts[1:]))
        _add_stem_tube(
            bm, tint_layer, ao_layer,
            [p - Vector((0.0, 0.0, 0.005)) for p in pts],
            r0, max(0.0014, r0 * 0.34), 4, c_twig,
            ao_lo=0.52 + 0.15 * z_layer, ao_hi=0.80 + 0.12 * z_layer, rough=0.92,
        )
        populate_birch_leaves(pts, depth, z_layer)
        if depth < 2:
            n_sub = 8 if depth == 0 else 3
            for i in range(n_sub):
                ts = 0.16 + 0.72 * (i + rnd.uniform(0.15, 0.8)) / n_sub
                p, d = _along(pts, min(0.92, ts))
                ba = math.atan2(d.y, d.x)
                sgn = 1 if (i % 2 == 0) else -1
                sub_len = real_len * (0.48 if depth == 0 else 0.44) * (1.0 - 0.28 * ts) * rnd.uniform(0.84, 1.15)
                if sub_len < 0.08:
                    continue
                grow(
                    p + Vector((0.0, 0.0, 0.008)),
                    ba + sgn * math.radians(rnd.uniform(30.0, 54.0)),
                    sub_len, r0 * 0.56, depth + 1, min(1.0, z_layer + 0.25),
                )

    cx = ox + 0.50 * CELL_M
    by = oy + 0.030 * CELL_M
    grow(Vector((cx, by, 0.0)), math.pi / 2 + math.radians(-4.5), 0.82, 0.0072, 0, 0.18)
    grow(Vector((cx, by, 0.028)), math.pi / 2 + math.radians(4.0), 0.86, 0.0076, 0, 0.58)


def _render_atlas(folder_name, build_fn):
    out_dir = os.path.join(TEX_ROOT, folder_name)
    os.makedirs(out_dir, exist_ok=True)

    sc_name = f"Bake_{folder_name}"
    if sc_name in bpy.data.scenes:
        bpy.data.scenes.remove(bpy.data.scenes[sc_name])
    sc = bpy.data.scenes.new(sc_name)

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.render.resolution_x = ATLAS
    sc.render.resolution_y = ATLAS
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    bm = bmesh.new()
    tint_layer = bm.loops.layers.float_color.new("tint")
    ao_layer = bm.loops.layers.float_color.new("ao_pack")
    build_fn(bm, tint_layer, ao_layer)
    bm.normal_update()

    me = bpy.data.meshes.new(f"Mesh_{folder_name}")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(f"Obj_{folder_name}", me)
    sc.collection.objects.link(obj)
    mat, switch = _make_bake_material(f"Mat_{folder_name}")
    me.materials.append(mat)

    cam_d = bpy.data.cameras.new(f"Cam_{folder_name}")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.0 * CELL_M
    cam_d.clip_start = 0.01
    cam_d.clip_end = 10.0
    cam = bpy.data.objects.new(f"Cam_{folder_name}", cam_d)
    cam.location = (CELL_M, CELL_M, 2.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    sc.collection.objects.link(cam)
    sc.camera = cam

    def render_pass(kind, tmp_path):
        sc.view_settings.view_transform = "Standard" if kind == "color" else "Raw"
        switch(kind)
        sc.render.filepath = tmp_path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        im = bpy.data.images.load(tmp_path, check_existing=False)
        im.colorspace_settings.name = "Non-Color"
        w, h = im.size[0], im.size[1]
        arr = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        return arr.reshape(h, w, 4)

    def save_rgba(arr, out_path, has_alpha):
        h, w, _ = arr.shape
        im = bpy.data.images.new(os.path.basename(out_path), width=w, height=h, alpha=has_alpha, float_buffer=False)
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
        im.filepath_raw = out_path
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)

    tmp_c = os.path.join(out_dir, "_tmp_color.png")
    tmp_n = os.path.join(out_dir, "_tmp_normal.png")
    tmp_a = os.path.join(out_dir, "_tmp_arm.png")

    arr_c = render_pass("color", tmp_c)
    alpha = arr_c[:, :, 3].copy()
    arr_c[:, :, :3] = _bleed(arr_c[:, :, :3], alpha, steps=28)
    save_rgba(arr_c, os.path.join(out_dir, "color.png"), True)

    arr_n = render_pass("normal", tmp_n)
    arr_n[:, :, :3] = _bleed(arr_n[:, :, :3], alpha, steps=28)
    m = alpha > 0.35
    nx = arr_n[:, :, 0][m].mean() * 2.0 - 1.0 if m.any() else 0.0
    ny = arr_n[:, :, 1][m].mean() * 2.0 - 1.0 if m.any() else 0.0
    arr_n[:, :, 3] = 1.0
    save_rgba(arr_n, os.path.join(out_dir, "normal.png"), False)

    arr_a = render_pass("arm", tmp_a)
    arr_a[:, :, :3] = _bleed(arr_a[:, :, :3], alpha, steps=28)
    rough_mean = float(arr_a[:, :, 1][m].mean()) if m.any() else 0.9
    ao_mean = float(arr_a[:, :, 0][m].mean()) if m.any() else 0.7
    arr_a[:, :, 3] = 1.0
    save_rgba(arr_a, os.path.join(out_dir, "arm.png"), False)

    for p in (tmp_c, tmp_n, tmp_a):
        if os.path.exists(p):
            os.remove(p)

    # Clean up temporary bake scene & datablocks (leave all other live Blender scenes untouched!)
    bpy.data.scenes.remove(sc)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.meshes.remove(me)
    bpy.data.cameras.remove(cam_d)

    cov = float((alpha > 0.35).mean())
    return {
        "folder": out_dir,
        "coverage": round(cov, 3),
        "mean_nx": round(float(nx), 4),
        "mean_ny": round(float(ny), 4),
        "rough_mean": round(rough_mean, 3),
        "ao_mean": round(ao_mean, 3),
    }


def bake_all():
    res = {}

    def build_reeds(bm, tint, ao):
        _build_cattail_reeds_quadrant(bm, tint, ao, 0.0, 0.0, seed=5101)
        _build_sedge_quadrant(bm, tint, ao, 1.0, 0.0, seed=5102)
        _build_river_fern_quadrant(bm, tint, ao, 0.0, 1.0, seed=5103)
        _build_water_lilies_quadrant(bm, tint, ao, 1.0, 1.0, seed=5104)

    def build_canopy(bm, tint, ao):
        _build_willow_quadrant(bm, tint, ao, 0.0, 0.0, warm_variant=False, seed=5201)
        _build_willow_quadrant(bm, tint, ao, 1.0, 0.0, warm_variant=True, seed=5202)
        _build_birch_quadrant(bm, tint, ao, 0.0, 1.0, golden_variant=False, seed=5203)
        _build_birch_quadrant(bm, tint, ao, 1.0, 1.0, golden_variant=True, seed=5204)

    res["riparian_reeds"] = _render_atlas("riparian_reeds", build_reeds)
    res["riparian_canopy"] = _render_atlas("riparian_canopy", build_canopy)
    print("RIVER_ATLASES_BAKED", res)
    return res


if __name__ == "__main__":
    bake_all()
