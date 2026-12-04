# Bake a 1024x1024 2x2 RGBA/Normal/ARM botanical tuft atlas for Byliny cliffs:
#   - Bottom-left  (0,0): wild forest sedge & tussock grass (green/olive + dry straw tips)
#   - Bottom-right (1,0): overhanging ragged cliff-edge grass & moss shoots
#   - Top-left     (0,1): woodland fern fronds (from CC0 LeafSet001 leaflets)
#   - Top-right    (1,1): low rocky-ledge bilberry/forest scrub sprig (woody stems + LeafSet001)
#
# Modeled directly on `art/transport/models/trees.py` (`bake_twig`):
#   - Orthographic Cycles render with transparent background + pixel bleed into transparent
#     regions so mipmaps never get dark haloes.
#   - Dead-matte roughness (0.86..0.94) so foliage cards never look like plastic!
#
# Run:
#   blender.exe --background --factory-startup --python bake_tuft_atlas.py

import math
import os
import random
import bpy
import bmesh
import numpy as np
from mathutils import Vector

REPO = r"c:\projects\kuznya-mirov"
LEAF_DIR = os.path.join(REPO, "art", "transport", "textures", "LeafSet001")
OUT_DIR = os.path.join(REPO, "art", "byliny", "environment", "cliffs", "textures", "cliff_tuft")
ATLAS = 1024

# LeafSet001 UV boxes (x0, y0, x1, y1 with y from top)
LEAF_BOXES = (
    (0.0645, 0.0361, 0.2383, 0.4551),
    (0.6904, 0.0947, 0.8525, 0.4580),
    (0.3857, 0.1387, 0.5195, 0.3691),
    (0.4014, 0.5537, 0.5752, 0.9482),
    (0.0732, 0.5605, 0.2344, 0.9229),
    (0.7305, 0.5674, 0.8818, 0.9355),
)


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _bleed(rgb, alpha, steps=10):
    """Dilate RGB into transparent pixels so mipmaps keep clean natural edges."""
    out = rgb.copy()
    filled = alpha > 0.05
    for _ in range(steps):
        if filled.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(filled.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sh_f = np.roll(np.roll(filled, dy, axis=0), dx, axis=1)
            sh_c = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += sh_c * sh_f[:, :, None]
            cnt += sh_f.astype(np.float32)
        grow = (~filled) & (cnt > 0)
        if not grow.any():
            break
        out[grow] = acc[grow] / cnt[grow, None]
        filled[grow] = True
    return out


def _make_vertex_emit_mat(name, roughness=0.90):
    """Material that outputs vertex color (color), normal in card space (normal), or ARM (arm)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "tint"

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vec_mul = nt.nodes.new("ShaderNodeVectorMath")
    vec_mul.operation = 'SCALE'
    vec_mul.inputs[3].default_value = 0.5
    nt.links.new(geo.outputs["Normal"], vec_mul.inputs[0])
    vec_add = nt.nodes.new("ShaderNodeVectorMath")
    vec_add.operation = 'ADD'
    vec_add.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(vec_mul.outputs[0], vec_add.inputs[0])

    arm_val = nt.nodes.new("ShaderNodeCombineColor")
    arm_val.inputs[0].default_value = 1.0
    arm_val.inputs[1].default_value = roughness
    arm_val.inputs[2].default_value = 0.0

    def switch(kind):
        for lk in list(em.inputs["Color"].links):
            nt.links.remove(lk)
        if kind == "color":
            nt.links.new(vc.outputs["Color"], em.inputs["Color"])
        elif kind == "normal":
            nt.links.new(vec_add.outputs[0], em.inputs["Color"])
        else:
            nt.links.new(arm_val.outputs[0], em.inputs["Color"])

    return m, switch


def _make_leaf_emit_mat(name, tint_hex="#929c64", roughness=0.88):
    """Textured CC0 LeafSet001 leaflet material with transparent cutout."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(transp.outputs[0], mix_sh.inputs[1])
    nt.links.new(em.outputs[0], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs[0], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = bpy.data.images.load(os.path.join(LEAF_DIR, "color.png"), check_existing=True)
    nt.links.new(tc.outputs["Alpha"], mix_sh.inputs[0])

    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "tint"

    mul1 = nt.nodes.new("ShaderNodeMix")
    mul1.data_type, mul1.blend_type = 'RGBA', 'MULTIPLY'
    mul1.inputs[0].default_value = 1.0
    nt.links.new(tc.outputs["Color"], mul1.inputs[6])
    mul1.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)

    mul2 = nt.nodes.new("ShaderNodeMix")
    mul2.data_type, mul2.blend_type = 'RGBA', 'MULTIPLY'
    mul2.inputs[0].default_value = 1.0
    nt.links.new(mul1.outputs[2], mul2.inputs[6])
    nt.links.new(vc.outputs["Color"], mul2.inputs[7])

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vec_mul = nt.nodes.new("ShaderNodeVectorMath")
    vec_mul.operation = 'SCALE'
    vec_mul.inputs[3].default_value = 0.5
    nt.links.new(geo.outputs["Normal"], vec_mul.inputs[0])
    vec_add = nt.nodes.new("ShaderNodeVectorMath")
    vec_add.operation = 'ADD'
    vec_add.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(vec_mul.outputs[0], vec_add.inputs[0])

    arm_val = nt.nodes.new("ShaderNodeCombineColor")
    arm_val.inputs[0].default_value = 1.0
    arm_val.inputs[1].default_value = roughness
    arm_val.inputs[2].default_value = 0.0

    def switch(kind):
        for lk in list(em.inputs["Color"].links):
            nt.links.remove(lk)
        if kind == "color":
            nt.links.new(mul2.outputs[2], em.inputs["Color"])
        elif kind == "normal":
            nt.links.new(vec_add.outputs[0], em.inputs["Color"])
        else:
            nt.links.new(arm_val.outputs[0], em.inputs["Color"])

    return m, switch


def _lerp_c(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, 1.0)


def _add_grass_blade(bm, col_layer, x0, y0, length, width, bend, lean_ang, z_off, c_root, c_mid, c_tip, bounds, mat_idx=0, segs=7):
    """Build one gracefully arching tapered 3D grass/sedge blade strictly inside `bounds`."""
    bx0, by0, bx1, by1 = bounds
    pts = []
    px, py = x0, y0
    step_l = length / segs
    for i in range(segs + 1):
        t = i / segs
        ang = lean_ang + bend * (t ** 1.45)
        if i > 0:
            px += math.sin(ang) * step_l
            py += math.cos(ang) * step_l
        cpx = max(bx0, min(bx1, px))
        cpy = max(by0, min(by1, py))
        pz = z_off + 0.014 * math.sin(t * math.pi)
        w = width * (1.0 - 0.90 * (t ** 1.25))
        tx = math.sin(ang)
        ty = math.cos(ang)
        nx, ny = ty, -tx
        vl = bm.verts.new((max(bx0, min(bx1, cpx - nx * w * 0.5)), max(by0, min(by1, cpy - ny * w * 0.5)), pz - w * 0.14))
        vc = bm.verts.new((cpx, cpy, pz + w * 0.16))
        vr = bm.verts.new((max(bx0, min(bx1, cpx + nx * w * 0.5)), max(by0, min(by1, cpy + ny * w * 0.5)), pz - w * 0.14))
        c = _lerp_c(c_root, c_mid, t * 2.0) if t < 0.5 else _lerp_c(c_mid, c_tip, (t - 0.5) * 2.0)
        pts.append((vl, vc, vr, c))

    for i in range(segs):
        vl0, vc0, vr0, c0 = pts[i]
        vl1, vc1, vr1, c1 = pts[i + 1]
        for quad, cols in (
            ((vl0, vc0, vc1, vl1), (c0, c0, c1, c1)),
            ((vc0, vr0, vr1, vc1), (c0, c0, c1, c1)),
        ):
            try:
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                f.smooth = True
                for lp, col in zip(f.loops, cols):
                    lp[col_layer] = col
            except ValueError:
                pass


def _add_leaf_quad(bm, uv_layer, col_layer, pos, angle, size, z_off, tint_rgba, rnd, mat_idx=1):
    """Place one real CC0 LeafSet001 leaflet quad oriented along `angle`."""
    bx0, by0, bx1, by1 = rnd.choice(LEAF_BOXES)
    aspect = (bx1 - bx0) / max(1e-4, by1 - by0)
    h = size
    w = size * aspect
    dx, dy = math.cos(angle), math.sin(angle)
    px, py = -dy, dx
    p0 = Vector((pos[0], pos[1], z_off))
    p_tip = p0 + Vector((dx * h, dy * h, rnd.uniform(-0.004, 0.008)))
    v0 = bm.verts.new(p0 - Vector((px * w * 0.5, py * w * 0.5, 0.003)))
    v1 = bm.verts.new(p0 + Vector((px * w * 0.5, py * w * 0.5, 0.003)))
    v2 = bm.verts.new(p_tip + Vector((px * w * 0.5, py * w * 0.5, -0.002)))
    v3 = bm.verts.new(p_tip - Vector((px * w * 0.5, py * w * 0.5, -0.002)))
    try:
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx
        f.smooth = True
        uvs = (
            (bx0, 1.0 - by1),
            (bx1, 1.0 - by1),
            (bx1, 1.0 - by0),
            (bx0, 1.0 - by0),
        )
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv
            lp[col_layer] = tint_rgba
    except ValueError:
        pass


def _add_stem(bm, col_layer, pts, r0, r1, col_rgba, mat_idx=0):
    """Thin woody stem ribbon along `pts`."""
    n = len(pts)
    pairs = []
    for i, p in enumerate(pts):
        t = i / max(1, n - 1)
        r = r0 + (r1 - r0) * t
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        perp = Vector((-d.y, d.x, 0.0))
        vl = bm.verts.new(p - perp * r)
        vr = bm.verts.new(p + perp * r)
        pairs.append((vl, vr))
    for i in range(n - 1):
        try:
            f = bm.faces.new((pairs[i][0], pairs[i][1], pairs[i + 1][1], pairs[i + 1][0]))
            f.material_index = mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = col_rgba
        except ValueError:
            pass


def _build_grass_tile(bm, col_layer, ox, oy, tile_s, seed, drooping=False):
    """Build dense realistic forest sedge / tussock grass clump strictly inside tile bounds."""
    rnd = random.Random(seed)
    c_roots = [_hex_lin("#3d4222"), _hex_lin("#474a26"), _hex_lin("#4f4828")]
    c_mids = [_hex_lin("#607234"), _hex_lin("#6e7e3a"), _hex_lin("#7a7a3e"), _hex_lin("#867841")]
    c_tips = [_hex_lin("#7f8f45"), _hex_lin("#9c8f4f"), _hex_lin("#b09a56"), _hex_lin("#758540")]

    pad = tile_s * 0.055
    bounds = (ox + pad, oy + tile_s * 0.03, ox + tile_s - pad, oy + tile_s - pad)
    cx = ox + tile_s * 0.5
    base_y = oy + tile_s * 0.04
    n_blades = 82 if not drooping else 72

    for k in range(n_blades):
        u = rnd.uniform(-1.0, 1.0)
        bx = cx + u * tile_s * 0.16 + rnd.uniform(-0.015, 0.015)
        by = base_y + rnd.uniform(0.0, tile_s * 0.04)
        max_len = tile_s * (0.76 if not drooping else 0.70)
        length = rnd.uniform(0.30, 0.90) * max_len * (1.0 - 0.30 * abs(u))
        width = rnd.uniform(0.014, 0.030) * tile_s
        lean = u * (0.45 if not drooping else 0.62) + rnd.uniform(-0.18, 0.18)
        bend = (u * 0.85 + rnd.uniform(-0.32, 0.32)) * (1.35 if drooping else 0.95)
        z_off = rnd.uniform(0.0, 0.04)

        is_dry = rnd.random() < 0.24
        cr = rnd.choice(c_roots)
        cm = _hex_lin("#6c5931") if is_dry else rnd.choice(c_mids)
        ct = _hex_lin("#988046") if is_dry else rnd.choice(c_tips)
        _add_grass_blade(bm, col_layer, bx, by, length, width, bend, lean, z_off, cr, cm, ct, bounds, mat_idx=0, segs=7)


def _build_fern_tile(bm, uv_layer, col_layer, ox, oy, tile_s, seed):
    """Build natural woodland fern & wild grass spray inside tile."""
    rnd = random.Random(seed)
    cx = ox + tile_s * 0.5
    base_y = oy + tile_s * 0.05
    stem_c = (*_hex_lin("#3b3a1e"), 1.0)

    # 5 arching fern fronds
    for idx, lean_deg in enumerate((-42, -20, 2, 24, 44)):
        lean = math.radians(lean_deg + rnd.uniform(-5, 5))
        bend = math.radians(lean_deg * 0.45 + rnd.uniform(-8, 8))
        flen = tile_s * rnd.uniform(0.58, 0.80) * (1.0 - 0.14 * abs(idx - 2))
        pts = []
        steps = 10
        for i in range(steps + 1):
            t = i / steps
            a = lean + bend * (t ** 1.5)
            px = cx + math.sin(lean) * flen * t + math.sin(a) * flen * 0.18 * t * t
            py = base_y + math.cos(lean) * flen * t * (1.0 - 0.10 * t)
            pz = 0.015 + 0.012 * idx * 0.2 + 0.008 * math.sin(t * math.pi)
            pts.append(Vector((px, py, pz)))
        _add_stem(bm, col_layer, pts, 0.006 * tile_s, 0.002 * tile_s, stem_c, mat_idx=0)
        # Paired pinnae along frond
        for i in range(2, steps):
            t = i / steps
            p = pts[i]
            d = (pts[i + 1] - pts[i - 1]).normalized()
            ang = math.atan2(d.y, d.x)
            sz = tile_s * 0.135 * math.sin(math.pi * (0.18 + 0.82 * t))
            shade = 0.72 + 0.32 * t
            tint = (shade * 0.92, shade * 1.0, shade * 0.82, 1.0)
            for side in (-1, 1):
                la = ang + side * math.radians(rnd.uniform(52, 68))
                _add_leaf_quad(bm, uv_layer, col_layer, (p.x, p.y), la, sz, p.z + 0.002, tint, rnd, mat_idx=1)
        # Tip pinna
        tip_d = (pts[-1] - pts[-2]).normalized()
        _add_leaf_quad(bm, uv_layer, col_layer, (pts[-1].x, pts[-1].y), math.atan2(tip_d.y, tip_d.x),
                       tile_s * 0.07, pts[-1].z + 0.002, (0.95, 1.0, 0.85, 1.0), rnd, mat_idx=1)

    # A handful of fine sedge blades around the fern base so it looks wild
    c_r, c_m, c_t = _hex_lin("#282c16"), _hex_lin("#4e5a28"), _hex_lin("#7d733b")
    f_bounds = (ox + tile_s * 0.05, oy + tile_s * 0.03, ox + tile_s * 0.95, oy + tile_s * 0.95)
    for _ in range(22):
        u = rnd.uniform(-1.0, 1.0)
        _add_grass_blade(
            bm, col_layer,
            cx + u * tile_s * 0.12, base_y,
            rnd.uniform(0.26, 0.50) * tile_s,
            rnd.uniform(0.010, 0.020) * tile_s,
            u * 0.6, u * 0.5, rnd.uniform(0.0, 0.012),
            c_r, c_m, c_t, f_bounds, mat_idx=0, segs=5,
        )


def _build_scrub_tile(bm, uv_layer, col_layer, ox, oy, tile_s, seed):
    """Build low rocky-ledge forest scrub / bilberry / heather bush sprig."""
    rnd = random.Random(seed)
    cx = ox + tile_s * 0.5
    base_y = oy + tile_s * 0.05
    wood_c = (*_hex_lin("#3d3124"), 1.0)

    for b_idx in range(6):
        u = (b_idx / 5.0) * 2.0 - 1.0
        lean = u * 0.65 + rnd.uniform(-0.14, 0.14)
        blen = tile_s * rnd.uniform(0.52, 0.78) * (1.0 - 0.16 * abs(u))
        pts = [Vector((cx + u * tile_s * 0.08, base_y, 0.01 + b_idx * 0.003))]
        cur_a = lean
        for s in range(7):
            cur_a += rnd.uniform(-0.18, 0.18)
            p = pts[-1] + Vector((math.sin(cur_a), math.cos(cur_a), 0.0)) * (blen / 7.0)
            p.x = max(ox + tile_s * 0.08, min(ox + tile_s * 0.92, p.x))
            p.y = min(oy + tile_s * 0.92, p.y)
            pts.append(p)
        _add_stem(bm, col_layer, pts, 0.008 * tile_s, 0.0025 * tile_s, wood_c, mat_idx=0)
        for i in range(1, len(pts)):
            p = pts[i]
            d = (pts[i] - pts[i - 1]).normalized()
            ang = math.atan2(d.y, d.x)
            for _ in range(rnd.randint(2, 3)):
                side = rnd.choice((-1, 1))
                la = ang + side * math.radians(rnd.uniform(25, 78))
                sz = tile_s * rnd.uniform(0.085, 0.145)
                # Subtle mix of deep forest green & muted russet-olive autumn leaves
                if rnd.random() < 0.22:
                    tint = (0.95, 0.72, 0.45, 1.0)
                else:
                    sh = rnd.uniform(0.68, 1.02)
                    tint = (sh * 0.88, sh * 1.0, sh * 0.78, 1.0)
                _add_leaf_quad(bm, uv_layer, col_layer, (p.x, p.y), la, sz, p.z + rnd.uniform(0.001, 0.008), tint, rnd, mat_idx=1)


def bake_atlas():
    os.makedirs(OUT_DIR, exist_ok=True)
    sc = bpy.data.scenes.new("CliffTuftBake")
    bpy.context.window.scene = sc
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.cycles.transparent_max_bounces = 32
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = ATLAS
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '8'
    sc.display_settings.display_device = 'sRGB'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0

    m_blade, sw_blade = _make_vertex_emit_mat("tuft_blade", roughness=0.92)
    m_leaf, sw_leaf = _make_leaf_emit_mat("tuft_leaf", tint_hex="#bcc886", roughness=0.90)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.float_color.new("tint")

    tile = 0.5
    _build_grass_tile(bm, col_layer, 0.0,  0.0,  tile, seed=101, drooping=False)
    _build_grass_tile(bm, col_layer, 0.5,  0.0,  tile, seed=202, drooping=True)
    _build_fern_tile(bm, uv_layer, col_layer, 0.0,  0.5,  tile, seed=303)
    _build_scrub_tile(bm, uv_layer, col_layer, 0.5, 0.5,  tile, seed=404)

    me = bpy.data.meshes.new("CliffTuftGeo")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m_blade)
    me.materials.append(m_leaf)
    obj = bpy.data.objects.new("CliffTuftGeo", me)
    sc.collection.objects.link(obj)

    cam = bpy.data.cameras.new("TuftCam")
    cam.type = 'ORTHO'
    cam.ortho_scale = 1.0
    cam_obj = bpy.data.objects.new("TuftCam", cam)
    cam_obj.location = (0.5, 0.5, 2.0)
    sc.collection.objects.link(cam_obj)
    sc.camera = cam_obj

    w = bpy.data.worlds.new("TuftWorld")
    sc.world = w

    raw = {}
    for kind in ("color", "normal", "arm"):
        sc.view_settings.view_transform = 'Standard' if kind == "color" else 'Raw'
        sw_blade(kind)
        sw_leaf(kind)
        raw[kind] = os.path.join(OUT_DIR, f"_{kind}.png")
        sc.render.filepath = raw[kind]
        bpy.ops.render.render(write_still=True, scene=sc.name)

    alpha = None
    for kind in ("color", "normal", "arm"):
        img = bpy.data.images.load(raw[kind])
        img.colorspace_settings.name = 'Non-Color'
        px = np.empty(ATLAS * ATLAS * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape((ATLAS, ATLAS, 4))
        bpy.data.images.remove(img)
        os.remove(raw[kind])
        if alpha is None:
            alpha = px[:, :, 3].copy()
        rgb = _bleed(px[:, :, :3], alpha, steps=14)
        # Fill far transparent pixels cleanly so mipmaps never pull black into normal/ARM
        empty = (alpha <= 0.05) & (rgb.sum(axis=2) < 0.01)
        if kind == "normal":
            rgb[empty] = (0.5, 0.5, 1.0)
        elif kind == "arm":
            rgb[empty] = (1.0, 0.90, 0.0)
        out_arr = np.concatenate([rgb, (alpha if kind == "color" else np.ones_like(alpha))[:, :, None]], axis=2)
        out_img = bpy.data.images.new(f"cliff_tuft_{kind}", ATLAS, ATLAS, alpha=(kind == "color"))
        out_img.colorspace_settings.name = 'sRGB' if kind == "color" else 'Non-Color'
        out_img.pixels.foreach_set(out_arr.ravel())
        out_img.filepath_raw = os.path.join(OUT_DIR, f"{kind}.png")
        out_img.file_format = 'PNG'
        out_img.save()
        bpy.data.images.remove(out_img)

    print("TUFT_ATLAS_DONE:", OUT_DIR)


if __name__ == "__main__":
    bake_atlas()
