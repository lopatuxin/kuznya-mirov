# Procedural AAA isometric-ARPG 3D riparian flora generator for Byliny
# ("Заросший тракт", речка у Калинового моста):
#   1. river_cattails_01     - tall cattail & river reed clump
#   2. river_sedge_01        - arching bankside sedge & rush tussock
#   3. river_fern_cluster_01 - shaded woodland riverbank fern rosette
#   4. river_lily_pads_01    - calm-water floating water-lily pads & yellow water-lilies
#   5. river_willow_bush_01  - arching multi-stemmed riverbank willow shrub (ивняк)
#   6. river_willow_tree_01  - leaning gnarled weeping willow tree (прибрежная ива)
#   7. river_birch_01        - white-barked Slavic autumn birch tree (белоствольная берёза)
#
# All foliage cards use dead-matte 2048px Cycles-baked botanical atlases (`riparian_reeds`,
# `riparian_canopy`) and hemisphere-safe upward-biased split normals (zero black backfaces
# in both Blender EEVEE and WebGPU/WebGL2 from the 55-deg orthographic game camera).

import math
import os
import random
import sys
import bpy
from mathutils import Vector

REPO = r"c:\projects\kuznya-mirov"
FOREST_DIR = os.path.join(REPO, "art", "byliny", "environment", "forest")
if FOREST_DIR not in sys.path:
    sys.path.insert(0, FOREST_DIR)

import conifer_gen

RIVER_TEX = os.path.join(REPO, "art", "byliny", "environment", "river_flora", "textures")
TRANSPORT_TEX = os.path.join(REPO, "art", "transport", "textures")
UP = Vector((0.0, 0.0, 1.0))


def make_river_foliage_material(name, atlas_folder, cutoff=0.33, relief=0.46, tint_hex="#ffffff", backface_cull=False):
    """Alpha-cutout MASK foliage material pointing to `river_flora/textures/<atlas_folder>`."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    folder = os.path.join(RIVER_TEX, atlas_folder)

    def img(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(folder, fname), check_existing=True)
        t.image.reload()
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img("color.png", False)
    nt.nodes.active = tc
    if tint_hex.lower() != "#ffffff":
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        L(tc.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (*conifer_gen._hex_lin(tint_hex), 1.0)
        L(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        L(tc.outputs["Color"], bsdf.inputs["Base Color"])

    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = float(cutoff)
    L(tc.outputs["Alpha"], cut.inputs[0])
    L(cut.outputs["Value"], bsdf.inputs["Alpha"])

    t_arm = img("arm.png", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs["Green"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = conifer_gen._gltf_output_group()
    L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

    t_nrm = img("normal.png", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    m.surface_render_method = "DITHERED"
    m.use_backface_culling = backface_cull
    return m


def make_birch_bark_material(name, tint_hex="#e6dfd1", relief=0.65):
    """Matte white Slavic birch bark using `art/transport/textures/birch_bark/color.jpg`
    paired with subtle Bark014 normal & high matte roughness."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def img(rel_path, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TRANSPORT_TEX, rel_path), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img(os.path.join("birch_bark", "color.jpg"), False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*conifer_gen._hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    t_arm = img(os.path.join("Bark014", "arm.jpg"), True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.0
    r_map.inputs["From Max"].default_value = 1.0
    r_map.inputs["To Min"].default_value = 0.86
    r_map.inputs["To Max"].default_value = 0.96
    L(sep.outputs["Green"], r_map.inputs["Value"])
    L(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = conifer_gen._gltf_output_group()
    L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

    t_nrm = img(os.path.join("Bark014", "normal.jpg"), True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _safe_up_card(cb, base, axis, length, width, tile, mi,
                  droop=0.14, tip_lift=0.02, dome=0.18, tone=1.0, flip_u=False, roll_rad=0.0):
    v = axis.normalized()
    if abs(v.z) > 0.88:
        v = Vector((v.x if abs(v.x) > 0.05 else 0.35, v.y, 0.85 if v.z >= 0 else -0.85)).normalized()
    up_h = UP.copy()
    if abs(roll_rad) > 1e-4:
        side = v.cross(UP).normalized()
        up_h = (UP * math.cos(roll_rad) + side * math.sin(roll_rad)).normalized()
        if up_h.z < 0.45:
            up_h = (UP * 0.85 + side * math.sin(roll_rad) * 0.35).normalized()
    cb.bough_card(
        base, v, up_h, length, width, tile, mi,
        droop=droop, tip_lift=tip_lift, dome=dome, tone=tone, flip_u=flip_u,
    )


def _scatter_crown_cluster(cb, center, radius, n_cards, tiles, mi_leaf, rnd,
                           card_len=(0.68, 1.05), card_w=(0.62, 0.96), droop=0.16, dome=0.20,
                           z_lo=-0.22, z_hi=0.56):
    ga = 2.3999632
    for i in range(n_cards):
        f = (i + 0.5) / n_cards
        z_u = z_lo + (z_hi - z_lo) * f
        r_xy = math.sqrt(max(0.18, 1.0 - z_u * z_u))
        ang = i * ga + rnd.uniform(-0.35, 0.35)
        d = Vector((r_xy * math.cos(ang), r_xy * math.sin(ang), z_u)).normalized()
        z_off = (f - 0.42) * radius * 0.72
        r_off = radius * rnd.uniform(0.05, 0.48) * (1.0 - 0.35 * abs(f - 0.5))
        base = center + Vector((math.cos(ang) * r_off, math.sin(ang) * r_off, z_off))
        cl = rnd.uniform(*card_len)
        cw = rnd.uniform(*card_w)
        tile = rnd.choice(tiles)
        tone = rnd.uniform(0.86, 1.12)
        _safe_up_card(
            cb, base, d, cl, cw, tile, mi_leaf,
            droop=droop, dome=dome, tone=tone, flip_u=(i % 2 == 1),
            roll_rad=rnd.uniform(-0.36, 0.36),
        )


def _apply_hemisphere_safe_normals(obj, sky_weight=0.40):
    """Blend face normal with upward sky normal strictly inside each face's positive hemisphere
    so dot(N_split, N_geom) > +0.50 -> ZERO dark/black cards in EEVEE & WebGPU."""
    me = obj.data
    nrms = [None] * len(me.loops)
    for poly in me.polygons:
        ng = poly.normal
        ns = (ng * (1.0 - sky_weight) + UP * sky_weight).normalized()
        for li in poly.loop_indices:
            nrms[li] = tuple(ns)
    me.normals_split_custom_set(nrms)
    me.update()


def _add_twin_upright_card(cb, mi, cx, cy, z0, yaw, h_card, w_card, lean_out, tile, tone, flip_u, droop_amt=0.08):
    fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    axis = (UP * math.cos(lean_out) + fwd * math.sin(lean_out)).normalized()
    n_card = UP * math.sin(lean_out) - fwd * math.cos(lean_out)
    if n_card.z < 0.0:
        n_card = -n_card
    n_card.normalize()
    cb.bough_card(
        Vector((cx, cy, z0)) + n_card * 0.0015, axis, n_card, h_card, w_card, tile, mi,
        droop=-droop_amt, tip_lift=-0.03, dome=0.06, tone=tone, flip_u=flip_u,
    )
    cb.bough_card(
        Vector((cx, cy, z0)) - n_card * 0.0015, axis, -n_card, h_card, w_card, tile, mi,
        droop=droop_amt, tip_lift=0.03, dome=-0.06, tone=tone, flip_u=not flip_u,
    )


def build_cattails(name, collection, seed=5301, height=1.62, radius=0.62):
    """1. Tall emergent cattail & river reed clump (dense full silhouette from 55 deg camera)."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_reed = make_river_foliage_material(f"{name}_mat", "riparian_reeds", cutoff=0.30, relief=0.34, backface_cull=True)
    mi = cb.add_mat(m_reed, tile_meters=1.0)

    # Tall inner cattail fans (crossing angles so zero paper-thin edges from any azimuth)
    for k in range(6):
        yaw = math.pi * k / 6.0 + rnd.uniform(-0.18, 0.18)
        _add_twin_upright_card(
            cb, mi, rnd.uniform(-0.07, 0.07), rnd.uniform(-0.07, 0.07), 0.0, yaw,
            height * rnd.uniform(0.86, 1.06), radius * rnd.uniform(1.10, 1.38),
            lean_out=rnd.uniform(0.06, 0.18), tile=(0, 0), tone=rnd.uniform(0.90, 1.10),
            flip_u=(k % 2 == 1), droop_amt=0.06,
        )
    # Outer flaring cattail + lower sedge skirt hugging the water/bank transition
    for k in range(10):
        az = math.tau * k / 10.0 + rnd.uniform(-0.16, 0.16)
        r_off = rnd.uniform(0.08, radius * 0.34)
        is_cattail = (k % 3 == 0)
        tile = (0, 0) if is_cattail else (1, 0)
        ch = height * (rnd.uniform(0.68, 0.88) if is_cattail else rnd.uniform(0.42, 0.58))
        cw = radius * rnd.uniform(0.92, 1.18)
        _add_twin_upright_card(
            cb, mi, math.cos(az) * r_off, math.sin(az) * r_off, 0.0, az,
            ch, cw, lean_out=rnd.uniform(0.22, 0.44), tile=tile,
            tone=rnd.uniform(0.86, 1.12), flip_u=(k % 2 == 0), droop_amt=0.11,
        )

    obj = cb.finish(collection, crown_normal_blend=0.0, up_bias=0.0, core_ao=0.70, tip_boost=1.08, crown_shape="umbrella")
    _apply_hemisphere_safe_normals(obj, sky_weight=0.40)
    return obj


def build_sedge(name, collection, seed=5302, height=0.72, radius=0.62):
    """2. Lush arching bank-edge sedge & rush tussock draping over cut banks and rock bases."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_sedge = make_river_foliage_material(f"{name}_mat", "riparian_reeds", cutoff=0.28, relief=0.34, backface_cull=True)
    mi = cb.add_mat(m_sedge, tile_meters=1.0)

    # Full inner core
    for k in range(6):
        yaw = math.pi * k / 6.0 + rnd.uniform(-0.18, 0.18)
        _add_twin_upright_card(
            cb, mi, rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), 0.0, yaw,
            height * rnd.uniform(0.84, 1.08), radius * rnd.uniform(1.00, 1.28),
            lean_out=rnd.uniform(0.14, 0.28), tile=(1, 0), tone=rnd.uniform(0.90, 1.12),
            flip_u=(k % 2 == 1), droop_amt=0.10,
        )
    # Cascading outward rosette
    for k in range(10):
        az = math.tau * k / 10.0 + rnd.uniform(-0.16, 0.16)
        r_off = rnd.uniform(0.06, radius * 0.28)
        tile = (1, 0) if k % 4 != 0 else (0, 1)
        _add_twin_upright_card(
            cb, mi, math.cos(az) * r_off, math.sin(az) * r_off, 0.0, az,
            height * rnd.uniform(0.64, 0.88), radius * rnd.uniform(0.84, 1.12),
            lean_out=rnd.uniform(0.32, 0.56), tile=tile, tone=rnd.uniform(0.86, 1.10),
            flip_u=(k % 2 == 0), droop_amt=0.15,
        )

    obj = cb.finish(collection, crown_normal_blend=0.0, up_bias=0.0, core_ao=0.72, tip_boost=1.08, crown_shape="umbrella")
    _apply_hemisphere_safe_normals(obj, sky_weight=0.42)
    return obj


def build_river_fern(name, collection, seed=5303, height=0.66, radius=0.68):
    """3. Shaded damp woodland riverbank fern rosette hugging mossy rocks & bridge corners."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_fern = make_river_foliage_material(f"{name}_mat", "riparian_reeds", cutoff=0.30, relief=0.36, backface_cull=True)
    mi = cb.add_mat(m_fern, tile_meters=1.0)

    # Outer spreading low fern ring (twin-sided upward cards -> zero dark cup shadow!)
    n_out = 9
    for k in range(n_out):
        az = math.tau * k / n_out + rnd.uniform(-0.18, 0.18)
        _add_twin_upright_card(
            cb, mi, math.cos(az) * 0.08, math.sin(az) * 0.08, 0.0, az,
            radius * rnd.uniform(0.95, 1.22), radius * rnd.uniform(0.84, 1.06),
            lean_out=rnd.uniform(0.68, 0.92), tile=(0, 1), tone=rnd.uniform(0.88, 1.12),
            flip_u=(k % 2 == 1), droop_amt=0.14,
        )
    # Taller arching inner fern crown filling the center lushly
    n_in = 7
    for k in range(n_in):
        az = math.tau * (k + 0.5) / n_in + rnd.uniform(-0.20, 0.20)
        _add_twin_upright_card(
            cb, mi, math.cos(az) * 0.04, math.sin(az) * 0.04, 0.0, az,
            height * rnd.uniform(0.92, 1.16), radius * rnd.uniform(0.76, 0.96),
            lean_out=rnd.uniform(0.32, 0.52), tile=(0, 1), tone=rnd.uniform(0.92, 1.14),
            flip_u=(k % 2 == 0), droop_amt=0.10,
        )

    obj = cb.finish(collection, crown_normal_blend=0.0, up_bias=0.0, core_ao=0.74, tip_boost=1.08, crown_shape="umbrella")
    _apply_hemisphere_safe_normals(obj, sky_weight=0.45)
    return obj


def build_lily_pads(name, collection, seed=5304, radius=0.85):
    """4. Floating calm-water lily pad & yellow water-lily cluster resting smoothly on the water."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_lily = make_river_foliage_material(f"{name}_mat", "riparian_reeds", cutoff=0.34, relief=0.28, backface_cull=True)
    mi = cb.add_mat(m_lily, tile_meters=1.0)

    # Three gently overlapping horizontal pad-cluster cards at slightly staggered millimeter heights
    # (zero Z-fighting, strictly upward +Z normals so pads catch sky/sun cleanly over dark water!)
    patches = [
        (0.00, 0.00, 0.002, 1.12, 1.06, 0.15, 1.02),
        (0.46, 0.28, 0.010, 0.78, 0.74, 2.15, 0.94),
        (-0.42, -0.22, 0.016, 0.72, 0.68, 4.35, 0.98),
    ]
    for cx, cy, z0, sx, sy, yaw, tone in patches:
        fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        base = Vector((cx, cy, z0)) - fwd * (sx * 0.5)
        cb.bough_card(
            base, fwd, UP, sx, sy, (1, 1), mi,
            droop=-0.012, tip_lift=0.004, dome=0.014, tone=tone, flip_u=(yaw > 2.5),
        )

    obj = cb.finish(collection, crown_normal_blend=0.0, up_bias=0.0, core_ao=0.92, tip_boost=1.04, crown_shape="umbrella")
    # Force pure clean upward normals (+Z) so floating pads shade evenly without seams
    me = obj.data
    me.normals_split_custom_set([(0.0, 0.0, 1.0)] * len(me.loops))
    me.update()
    return obj


def build_willow_bush(name, collection, seed=5305, height=2.25, radius=1.45):
    """5. Multi-stemmed arching riverbank willow / osier shrub (ивняк) cascading over water."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_bark = conifer_gen.make_bark_material(f"{name}_bark", "Bark014", tint_hex="#5e523f", relief=1.05, min_rough=0.90)
    m_leaf = make_river_foliage_material(f"{name}_leaf", "riparian_canopy", cutoff=0.33, relief=0.45)
    mi_bark = cb.add_mat(m_bark, tile_meters=0.55)
    mi_leaf = cb.add_mat(m_leaf, tile_meters=1.0)

    tiles = [(0, 0), (0, 0), (1, 0)]
    n_stems = 10
    for i in range(n_stems):
        az = math.tau * i / n_stems + rnd.uniform(-0.22, 0.22)
        spread = rnd.uniform(0.24, 0.46)
        d0 = Vector((math.cos(az) * spread, math.sin(az) * spread, rnd.uniform(0.80, 0.96))).normalized()
        s_len = height * rnd.uniform(0.72, 0.98)
        base_p = Vector((math.cos(az) * rnd.uniform(0.04, 0.12), math.sin(az) * rnd.uniform(0.04, 0.12), 0.0))
        # Arch upward then droop gracefully outward like wild osier willow
        pts = conifer_gen._grow_curve(base_p, d0, s_len, rnd, 6, lambda t: 0.10 - 0.56 * t, 0.07)
        rads = [max(0.008, 0.036 * (1.0 - 0.78 * (k / 6.0))) for k in range(7)]
        cb.branch_tube(pts, rads, sides=5, mat_fn=mi_bark, tone=0.88)

        # Draped weeping foliage along the outer arched stem
        for k in range(8):
            t = 0.22 + 0.74 * (k / 7.0)
            p, d = conifer_gen._along(pts, t)
            out_az = az + rnd.uniform(-0.75, 0.75)
            out_dir = Vector((math.cos(out_az), math.sin(out_az), rnd.uniform(-0.18, 0.34))).normalized()
            cl = radius * rnd.uniform(0.36, 0.56) * (1.0 - 0.14 * t)
            cw = cl * rnd.uniform(0.72, 0.94)
            _safe_up_card(
                cb, p, out_dir, cl, cw, rnd.choice(tiles), mi_leaf,
                droop=0.20, tip_lift=-0.04, dome=0.20, tone=rnd.uniform(0.84, 1.12),
                flip_u=(k % 2 == 1), roll_rad=rnd.uniform(-0.34, 0.34),
            )

    # Full lush arching top crown dome (zero hollow center from 55 deg camera)
    _scatter_crown_cluster(
        cb, Vector((0.0, 0.0, height * 0.56)), radius * 0.54, 28, tiles, mi_leaf, rnd,
        card_len=(radius * 0.36, radius * 0.54), card_w=(radius * 0.32, radius * 0.48),
        droop=0.18, dome=0.22, z_lo=-0.24, z_hi=0.50,
    )

    return cb.finish(collection, crown_normal_blend=0.76, up_bias=0.64, core_ao=0.52, tip_boost=1.08, crown_shape="umbrella")


def build_willow_tree(name, collection, seed=5306, height=6.80):
    """6. Iconic leaning gnarled riverbank willow tree (прибрежная ива) overhanging the water."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)
    m_bark = conifer_gen.make_bark_material(f"{name}_bark", "Bark014", tint_hex="#5c5142", relief=1.30, min_rough=0.90)
    m_leaf = make_river_foliage_material(f"{name}_leaf", "riparian_canopy", cutoff=0.33, relief=0.45)
    mi_bark = cb.add_mat(m_bark, tile_meters=0.72)
    mi_leaf = cb.add_mat(m_leaf, tile_meters=1.0)

    # 1. Gnarled dark furrowed trunk leaning gently toward +Y (organic root flutes anchor cleanly into bank)
    fork_h = height * 0.34
    lean_d = Vector((0.06, 0.24, 1.0)).normalized()
    trunk_pts = conifer_gen._grow_curve(Vector((0.0, 0.0, 0.0)), lean_d, fork_h, rnd, 8, lambda t: -0.08 * t, 0.05)
    trunk_r = [0.35 - 0.09 * (i / 8.0) for i in range(9)]
    cb.trunk_tube(trunk_pts, trunk_r, sides=10, mat_fn=mi_bark, root_flutes=7, flare_h=1.35, flare_amp=0.66, phase=0.2)

    fork_pt = trunk_pts[-1]
    tiles_cool = [(0, 0), (0, 0), (1, 0)]
    tiles_warm = [(0, 0), (1, 0), (1, 0)]

    # 5 overarching weeping willow main limbs (longer overhanging +Y toward water)
    limb_specs = [
        ( 1.25, 0.56, height * 0.54, 0.175, 1.18, tiles_cool),
        ( 1.92, 0.58, height * 0.52, 0.170, 1.15, tiles_warm),
        ( 0.25, 0.46, height * 0.46, 0.155, 1.06, tiles_cool),
        ( 3.00, 0.46, height * 0.46, 0.155, 1.06, tiles_warm),
        ( 4.65, 0.36, height * 0.48, 0.150, 1.04, tiles_cool),
    ]
    for li, (az, spread, l_len, r0, cl_r, tiles) in enumerate(limb_specs):
        d0 = Vector((math.cos(az) * spread, math.sin(az) * spread, 0.78)).normalized()
        pts = conifer_gen._grow_curve(fork_pt - Vector((0.0, 0.0, 0.10)), d0, l_len, rnd, 8, lambda t: 0.22 - 0.68 * t, 0.07)
        rads = [r0 * ((1.0 - 0.74 * (i / 8.0)) ** 0.95) for i in range(9)]
        cb.branch_tube(pts, rads, sides=7, mat_fn=mi_bark, uv_shift=(li * 0.19, 0.0), tone=0.90)

        for si in range(2):
            ts = 0.42 + 0.30 * si
            bp, bd = conifer_gen._along(pts, ts)
            sd = conifer_gen._turn(bd, math.radians(rnd.uniform(28.0, 48.0)), rnd.uniform(0.0, math.tau))
            s_pts = conifer_gen._grow_curve(bp, sd, l_len * 0.48, rnd, 5, lambda t: 0.08 - 0.52 * t, 0.06)
            s_rads = [r0 * 0.54 * (1.0 - 0.68 * (k / 5.0)) for k in range(6)]
            cb.branch_tube(s_pts, s_rads, sides=5, mat_fn=mi_bark, tone=0.86)
            _scatter_crown_cluster(
                cb, s_pts[-1], cl_r * 0.76, 22, tiles, mi_leaf, rnd,
                card_len=(0.95, 1.45), card_w=(0.74, 1.08), droop=0.26, dome=0.22, z_lo=-0.32, z_hi=0.45,
            )

        _scatter_crown_cluster(
            cb, pts[-1], cl_r * 0.94, 30, tiles, mi_leaf, rnd,
            card_len=(1.05, 1.58), card_w=(0.80, 1.14), droop=0.28, dome=0.22, z_lo=-0.34, z_hi=0.46,
        )

        # Hanging willow curtain tails cascading gently below the outer drooping tips
        tip_p = pts[-1]
        for ci in range(4):
            c_az = az + (ci - 1.5) * 0.45
            c_base = tip_p + Vector((math.cos(c_az) * 0.35, math.sin(c_az) * 0.35, -0.15))
            c_dir = Vector((math.cos(c_az) * 0.62, math.sin(c_az) * 0.62, -0.78)).normalized()
            _safe_up_card(
                cb, c_base, c_dir, rnd.uniform(1.35, 1.95), rnd.uniform(0.75, 1.05),
                rnd.choice(tiles), mi_leaf, droop=0.14, tip_lift=-0.04, dome=0.18,
                tone=rnd.uniform(0.84, 1.06), flip_u=(ci % 2 == 1), roll_rad=rnd.uniform(-0.26, 0.26),
            )

    # Lush rounded canopy cap filling the crown apex
    apex_c = fork_pt + Vector((0.06, 0.40, height * 0.44))
    _scatter_crown_cluster(
        cb, apex_c, 1.40, 34, tiles_warm, mi_leaf, rnd,
        card_len=(0.95, 1.42), card_w=(0.78, 1.12), droop=0.22, dome=0.24, z_lo=-0.24, z_hi=0.52,
    )

    return cb.finish(collection, crown_normal_blend=0.74, up_bias=0.62, core_ao=0.50, tip_boost=1.08, crown_shape="umbrella")


def build_river_birch(name, collection, seed=5307, height=8.60):
    """7. Slender white-barked Slavic autumn birch (белоствольная берёза) with dark fissured base
    and airy golden-olive autumn foliage."""
    rnd = random.Random(seed)
    cb = conifer_gen.ConiferBuilder(name)

    m_base = conifer_gen.make_bark_material(f"{name}_base_bark", "Bark014", tint_hex="#3a3530", relief=1.35, min_rough=0.92)
    m_white = make_birch_bark_material(f"{name}_white_bark", tint_hex="#ece6d8", relief=0.62)
    m_leaf = make_river_foliage_material(f"{name}_leaf", "riparian_canopy", cutoff=0.33, relief=0.46)
    mi_base = cb.add_mat(m_base, tile_meters=0.65)
    mi_white = cb.add_mat(m_white, tile_meters=0.92)
    mi_leaf = cb.add_mat(m_leaf, tile_meters=1.0)

    # Slender graceful trunk with classic Russian birch dark fissured base -> prominent bright white upper bark
    lean_d = Vector((rnd.uniform(-0.07, 0.07), rnd.uniform(-0.07, 0.07), 1.0)).normalized()
    trunk_pts = conifer_gen._grow_curve(Vector((0.0, 0.0, 0.0)), lean_d, height * 0.90, rnd, 18, lambda t: 0.0, 0.04)
    trunk_r = [0.22 * ((1.0 - 0.82 * (i / 18.0)) ** 0.92) for i in range(19)]
    cb.trunk_tube(
        trunk_pts, trunk_r, sides=10,
        mat_fn=lambda _z, _a, t: mi_base if t < 0.085 else mi_white,
        root_flutes=5, flare_h=0.80, flare_amp=0.40, phase=0.5,
    )

    tiles_lower = [(0, 1), (0, 1), (1, 1)]
    tiles_upper = [(0, 1), (1, 1), (1, 1)]

    # Graceful ascending-then-nodding birch branches starting at 42% trunk height so white trunk shines from 55 deg camera!
    n_branches = 11
    ga = 2.3999632
    for bi in range(n_branches):
        tb = 0.42 + 0.50 * (bi / (n_branches - 1))
        bp, bd = conifer_gen._along(trunk_pts, tb)
        az = bi * ga + rnd.uniform(-0.28, 0.28)
        env = math.sin(math.pi * (0.14 + 0.86 * (1.0 - (tb - 0.42) / 0.58)))
        b_len = height * (0.16 + 0.20 * env) * rnd.uniform(0.86, 1.14)
        d0 = Vector((math.cos(az) * 0.72, math.sin(az) * 0.72, 0.68)).normalized()
        pts = conifer_gen._grow_curve(bp, d0, b_len, rnd, 6, lambda t: 0.16 - 0.62 * t, 0.07)
        r0 = 0.068 * (1.0 - 0.52 * ((tb - 0.42) / 0.58))
        rads = [max(0.010, r0 * (1.0 - 0.78 * (k / 6.0))) for k in range(7)]
        cb.branch_tube(pts, rads, sides=6, mat_fn=mi_white if tb < 0.76 else mi_base, uv_shift=(bi * 0.17, 0.0), tone=0.94)

        tiles = tiles_lower if tb < 0.64 else tiles_upper
        _scatter_crown_cluster(
            cb, pts[-1], 0.82 + 0.26 * env, 18, tiles, mi_leaf, rnd,
            card_len=(0.74, 1.08), card_w=(0.68, 0.98), droop=0.18, dome=0.20, z_lo=-0.18, z_hi=0.48,
        )
        mp, _ = conifer_gen._along(pts, 0.56)
        _scatter_crown_cluster(
            cb, mp, 0.66 + 0.18 * env, 11, tiles, mi_leaf, rnd,
            card_len=(0.64, 0.94), card_w=(0.60, 0.88), droop=0.16, dome=0.18, z_lo=-0.16, z_hi=0.48,
        )

    # Graceful golden crown spire top
    _scatter_crown_cluster(
        cb, trunk_pts[-1] + Vector((0.0, 0.0, 0.35)), 1.02, 24, tiles_upper, mi_leaf, rnd,
        card_len=(0.72, 1.06), card_w=(0.66, 0.96), droop=0.16, dome=0.22, z_lo=-0.14, z_hi=0.56,
    )

    return cb.finish(collection, crown_normal_blend=0.76, up_bias=0.68, core_ao=0.58, tip_boost=1.08, crown_shape="umbrella")
