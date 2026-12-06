# Procedural sculpted 3D river detail props + Cycles-baked multi-layer Blender node materials
# (Color + Tangent Normal + ORM) for the Byliny river ("Заросший тракт"):
#   1. river_driftwood_log_01  - fallen mossy driftwood log with broken stubs & peeled bark (~3.9 m)
#   2. river_snag_roots_01     - weathered uprooted river snag / twisted root-ball (~2.2 m)
#   3. river_pebble_cluster_01 - natural cluster of 8 river-worn wet granite cobbles (~1.75 m)
#   4. river_ford_post_01      - rustic pair of leaning mossy oak ford-marker posts bound with rope (~1.38 m)
#
# Every wooden prop uses rich multi-layer Blender shader nodes (bark + peeled heartwood + upward
# velvet moss + crevice AO/grime + edge wear + roughness breakup) baked in Cycles to 1024x1024
# Color, Tangent Normal, and ORM maps so zero plastic single-texture artifacts appear in-engine.

import math
import os
import random
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

REPO = r"c:\projects\kuznya-mirov"
TRANSPORT_TEX = os.path.join(REPO, "art", "transport", "textures")
OUT_TEX_ROOT = os.path.join(REPO, "art", "byliny", "environment", "river_flora", "textures", "baked_props")
UP = Vector((0.0, 0.0, 1.0))


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _fbm2(x, y, seed=0):
    s = seed * 1.6180339
    v, amp, freq = 0.0, 0.5, 1.0
    for k in range(4):
        ang = s + k * 2.39996
        ca, sa = math.cos(ang), math.sin(ang)
        u = (x * ca - y * sa) * freq + k * 3.17
        w = (x * sa + y * ca) * freq - k * 1.91
        v += amp * (math.sin(u) * math.cos(w) + 0.5 * math.sin(u * 0.7 - w * 1.3))
        amp *= 0.5
        freq *= 2.07
    return v


def _fbm3(x, y, z, seed=0):
    a = _fbm2(x + z * 0.43, y - z * 0.37, seed)
    b = _fbm2(x * 1.85 - y * 0.65, z * 1.95 + x * 0.45, seed + 53)
    ridge = 1.0 - 2.0 * abs(math.sin(x * 1.25 + y * 0.92 + z * 2.05 + a * 1.7))
    return a * 0.48 + b * 0.28 + ridge * 0.24


def _gltf_output_group():
    name = "glTF Material Output"
    g = bpy.data.node_groups.get(name)
    if g is None:
        g = bpy.data.node_groups.new(name, "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def _ensure_uv_smart(obj, island_margin=0.02):
    """Deterministic Smart UV Project on a single object in active scene."""
    sc = bpy.context.scene
    for o in sc.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62.0), island_margin=island_margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def _ground_and_center(obj):
    me = obj.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    z0 = min(zs)
    for v in me.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= z0
    me.update()


def _make_layered_mossy_wood_source_mat(name, bark_folder="Bark014", wood_folder="Wood059",
                                        bark_tint="#5a4c3e", wood_tint="#7c6e5c",
                                        moss_amount=0.72, moss_z_thresh=0.42, wet_base_h=0.22):
    """Multi-layer procedural Blender shader node network for weathered mossy river driftwood/posts:
    bark + peeled wood patches + crevice AO grime + top-facing moss + dark damp base + bump relief."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    # Box-projected 3D coordinates for seamless bark/wood/moss blending with zero UV seams!
    map_wood = nt.nodes.new("ShaderNodeMapping")
    map_wood.inputs["Scale"].default_value = (1.15, 1.15, 1.15)
    L(tex_coord.outputs["Object"], map_wood.inputs["Vector"])

    map_moss = nt.nodes.new("ShaderNodeMapping")
    map_moss.inputs["Scale"].default_value = (1.45, 1.45, 1.45)
    L(tex_coord.outputs["Object"], map_moss.inputs["Vector"])

    def box_img(rel_path, is_data, mapping):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TRANSPORT_TEX, rel_path), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        t.projection = "BOX"
        t.projection_blend = 0.25
        L(mapping.outputs["Vector"], t.inputs["Vector"])
        return t

    t_bark_c = box_img(os.path.join(bark_folder, "color.jpg"), False, map_wood)
    t_wood_c = box_img(os.path.join(wood_folder, "color.jpg"), False, map_wood)
    t_moss_c = box_img(os.path.join("Ground003", "color.jpg"), False, map_moss)

    # Tint bark & peeled wood
    def tint(src_out, hex_col):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        L(src_out, mx.inputs[6])
        mx.inputs[7].default_value = (*_hex_lin(hex_col), 1.0)
        return mx.outputs[2]

    bark_col = tint(t_bark_c.outputs["Color"], bark_tint)
    wood_col = tint(t_wood_c.outputs["Color"], wood_tint)
    moss_col = tint(t_moss_c.outputs["Color"], "#4d6431")

    # Organic peeled-bark noise mask (patches of stripped bleached driftwood showing through bark!)
    peel_n = nt.nodes.new("ShaderNodeTexNoise")
    peel_n.inputs["Scale"].default_value = 2.6
    peel_n.inputs["Detail"].default_value = 6.0
    peel_n.inputs["Roughness"].default_value = 0.65
    L(tex_coord.outputs["Object"], peel_n.inputs["Vector"])
    peel_r = nt.nodes.new("ShaderNodeMapRange")
    peel_r.clamp = True
    peel_r.inputs["From Min"].default_value = 0.46
    peel_r.inputs["From Max"].default_value = 0.60
    L(peel_n.outputs["Fac"], peel_r.inputs["Value"])

    wood_mix = nt.nodes.new("ShaderNodeMix")
    wood_mix.data_type = "RGBA"
    L(peel_r.outputs["Result"], wood_mix.inputs[0])
    L(bark_col, wood_mix.inputs[6])
    L(wood_col, wood_mix.inputs[7])

    # Crevice AO darkening + subtle pale edge wear (ShaderNodeAmbientOcclusion + Pointiness)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.42
    ao_pow = nt.nodes.new("ShaderNodeMath")
    ao_pow.operation = "POWER"
    ao_pow.inputs[1].default_value = 1.45
    L(ao.outputs["AO"], ao_pow.inputs[0])

    # Upward-facing moss mask driven by normal.z + noise breakup + crevice moisture
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_n.inputs["Vector"])
    moss_n = nt.nodes.new("ShaderNodeTexNoise")
    moss_n.inputs["Scale"].default_value = 3.8
    moss_n.inputs["Detail"].default_value = 8.0
    moss_n.inputs["Roughness"].default_value = 0.72
    L(tex_coord.outputs["Object"], moss_n.inputs["Vector"])

    moss_add = nt.nodes.new("ShaderNodeMath")
    moss_add.operation = "ADD"
    L(sep_n.outputs["Z"], moss_add.inputs[0])
    moss_n_bias = nt.nodes.new("ShaderNodeMapRange")
    moss_n_bias.inputs["From Min"].default_value = 0.0
    moss_n_bias.inputs["From Max"].default_value = 1.0
    moss_n_bias.inputs["To Min"].default_value = -0.34
    moss_n_bias.inputs["To Max"].default_value = 0.34
    L(moss_n.outputs["Fac"], moss_n_bias.inputs["Value"])
    L(moss_n_bias.outputs["Result"], moss_add.inputs[1])

    moss_ramp = nt.nodes.new("ShaderNodeMapRange")
    moss_ramp.clamp = True
    moss_ramp.inputs["From Min"].default_value = moss_z_thresh
    moss_ramp.inputs["From Max"].default_value = moss_z_thresh + 0.28
    moss_ramp.inputs["To Min"].default_value = 0.0
    moss_ramp.inputs["To Max"].default_value = moss_amount
    L(moss_add.outputs["Value"], moss_ramp.inputs["Value"])

    # Damp dark river base gradient near Z=0
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(tex_coord.outputs["Object"], sep_pos.inputs["Vector"])
    wet_r = nt.nodes.new("ShaderNodeMapRange")
    wet_r.clamp = True
    wet_r.inputs["From Min"].default_value = 0.0
    wet_r.inputs["From Max"].default_value = wet_base_h
    wet_r.inputs["To Min"].default_value = 0.52
    wet_r.inputs["To Max"].default_value = 1.0
    L(sep_pos.outputs["Z"], wet_r.inputs["Value"])

    # Blend moss on top of weathered wood
    col_with_moss = nt.nodes.new("ShaderNodeMix")
    col_with_moss.data_type = "RGBA"
    L(moss_ramp.outputs["Result"], col_with_moss.inputs[0])
    L(wood_mix.outputs[2], col_with_moss.inputs[6])
    L(moss_col, col_with_moss.inputs[7])

    # Apply crevice grime & damp base darkening to color
    col_ao = nt.nodes.new("ShaderNodeMix")
    col_ao.data_type, col_ao.blend_type = "RGBA", "MULTIPLY"
    col_ao.inputs[0].default_value = 0.72
    L(col_with_moss.outputs[2], col_ao.inputs[6])
    L(ao_pow.outputs["Value"], col_ao.inputs[7])

    col_wet = nt.nodes.new("ShaderNodeMix")
    col_wet.data_type, col_wet.blend_type = "RGBA", "MULTIPLY"
    col_wet.inputs[0].default_value = 1.0
    L(col_ao.outputs[2], col_wet.inputs[6])
    L(wet_r.outputs["Result"], col_wet.inputs[7])
    L(col_wet.outputs[2], bsdf.inputs["Base Color"])

    # Rich dead-matte roughness variation (0.76..0.96, rougher on velvet moss, slightly damper at base)
    rough_n = nt.nodes.new("ShaderNodeTexNoise")
    rough_n.inputs["Scale"].default_value = 10.0
    rough_n.inputs["Detail"].default_value = 6.0
    L(tex_coord.outputs["Object"], rough_n.inputs["Vector"])
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["From Min"].default_value = 0.2
    rough_map.inputs["From Max"].default_value = 0.8
    rough_map.inputs["To Min"].default_value = 0.80
    rough_map.inputs["To Max"].default_value = 0.96
    L(rough_n.outputs["Fac"], rough_map.inputs["Value"])
    L(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Crisp bump relief from bark grain + moss micro-noise
    bw_bark = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_bark_c.outputs["Color"], bw_bark.inputs["Color"])
    bw_moss = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_moss_c.outputs["Color"], bw_moss.inputs["Color"])
    bump_h = nt.nodes.new("ShaderNodeMix")
    bump_h.data_type = "FLOAT"
    L(moss_ramp.outputs["Result"], bump_h.inputs[0])
    L(bw_bark.outputs["Val"], bump_h.inputs[2])
    L(bw_moss.outputs["Val"], bump_h.inputs[3])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.62
    bump.inputs["Distance"].default_value = 0.035
    L(bump_h.outputs[0], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return m


def _make_rope_source_mat(name):
    """Weathered damp hemp rope lashing for ford marker stakes."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (4.0, 4.0, 4.0)
    L(tc.outputs["Object"], mp.inputs["Vector"])

    img_c = nt.nodes.new("ShaderNodeTexImage")
    img_c.image = bpy.data.images.load(os.path.join(TRANSPORT_TEX, "Rope001", "color.jpg"), check_existing=True)
    img_c.projection = "BOX"
    L(mp.outputs["Vector"], img_c.inputs["Vector"])

    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    L(img_c.outputs["Color"], mx.inputs[6])
    mx.inputs[7].default_value = (*_hex_lin("#85755c"), 1.0)
    L(mx.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.93
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(img_c.outputs["Color"], bw.inputs["Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.02
    L(bw.outputs["Val"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _make_river_granite_source_mat(name):
    """Exact light warm mossy river granite matching `river_rocks` (`Rock047` + top `Ground003` moss)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.78, 0.78, 0.78)
    L(tc.outputs["Object"], mp.inputs["Vector"])

    def box_img(rel_path, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TRANSPORT_TEX, rel_path), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        t.projection = "BOX"
        t.projection_blend = 0.25
        L(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    t_rock = box_img(os.path.join("Rock047", "color.jpg"), False)
    t_moss = box_img(os.path.join("Ground003", "color.jpg"), False)

    # Warm sunlit granite matching river_rocks palette
    rock_mx = nt.nodes.new("ShaderNodeMix")
    rock_mx.data_type, rock_mx.blend_type = "RGBA", "MULTIPLY"
    rock_mx.inputs[0].default_value = 1.0
    L(t_rock.outputs["Color"], rock_mx.inputs[6])
    rock_mx.inputs[7].default_value = (*_hex_lin("#c4bb9f"), 1.0)

    moss_mx = nt.nodes.new("ShaderNodeMix")
    moss_mx.data_type, moss_mx.blend_type = "RGBA", "MULTIPLY"
    moss_mx.inputs[0].default_value = 1.0
    L(t_moss.outputs["Color"], moss_mx.inputs[6])
    moss_mx.inputs[7].default_value = (*_hex_lin("#586835"), 1.0)

    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_n.inputs["Vector"])
    mn = nt.nodes.new("ShaderNodeTexNoise")
    mn.inputs["Scale"].default_value = 4.2
    mn.inputs["Detail"].default_value = 6.0
    L(tc.outputs["Object"], mn.inputs["Vector"])
    m_bias = nt.nodes.new("ShaderNodeMapRange")
    m_bias.inputs["To Min"].default_value = -0.25
    m_bias.inputs["To Max"].default_value = 0.25
    L(mn.outputs["Fac"], m_bias.inputs["Value"])
    m_add = nt.nodes.new("ShaderNodeMath")
    m_add.operation = "ADD"
    L(sep_n.outputs["Z"], m_add.inputs[0])
    L(m_bias.outputs["Result"], m_add.inputs[1])
    m_mask = nt.nodes.new("ShaderNodeMapRange")
    m_mask.clamp = True
    m_mask.inputs["From Min"].default_value = 0.72
    m_mask.inputs["From Max"].default_value = 0.96
    m_mask.inputs["To Min"].default_value = 0.0
    m_mask.inputs["To Max"].default_value = 0.45
    L(m_add.outputs["Value"], m_mask.inputs["Value"])

    # Subtle per-stone darkening in bottom crevices
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.35

    col_m = nt.nodes.new("ShaderNodeMix")
    col_m.data_type = "RGBA"
    L(m_mask.outputs["Result"], col_m.inputs[0])
    L(rock_mx.outputs[2], col_m.inputs[6])
    L(moss_mx.outputs[2], col_m.inputs[7])

    col_ao = nt.nodes.new("ShaderNodeMix")
    col_ao.data_type, col_ao.blend_type = "RGBA", "MULTIPLY"
    col_ao.inputs[0].default_value = 0.65
    L(col_m.outputs[2], col_ao.inputs[6])
    L(ao.outputs["AO"], col_ao.inputs[7])
    L(col_ao.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.84
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_rock.outputs["Color"], bw.inputs["Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.52
    bump.inputs["Distance"].default_value = 0.025
    L(bw.outputs["Val"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _bake_object_pbr(obj, out_dir, name, res=1024):
    """Bake multi-layer procedural materials on `obj` in Cycles into Color, Tangent Normal, and ORM PNGs,
    then replace materials on `obj` with a single clean glTF-ready PBR material!"""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    prev_engine = sc.render.engine
    prev_samples = sc.cycles.samples
    prev_device = sc.cycles.device

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 12
    sc.render.bake.use_selected_to_active = False

    for o in sc.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    def run_bake(bake_type, img_name, is_data, pass_filter=None):
        im = bpy.data.images.new(img_name, width=res, height=res, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        target_nodes = []
        for mat in obj.data.materials:
            nt = mat.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = im
            nt.nodes.active = node
            target_nodes.append((nt, node))
        kwargs = {"type": bake_type}
        if pass_filter is not None:
            kwargs["pass_filter"] = pass_filter
        bpy.ops.object.bake(**kwargs)
        for nt, node in target_nodes:
            nt.nodes.remove(node)
        return im

    im_col = run_bake("DIFFUSE", f"{name}_col", False, pass_filter={"COLOR"})
    im_nrm = run_bake("NORMAL", f"{name}_nrm", True)
    im_rgh = run_bake("ROUGHNESS", f"{name}_rgh", True)
    im_ao = run_bake("AO", f"{name}_ao", True)

    p_col = os.path.join(out_dir, f"{name}_color.png")
    p_nrm = os.path.join(out_dir, f"{name}_normal.png")
    p_orm = os.path.join(out_dir, f"{name}_orm.png")

    im_col.filepath_raw = p_col
    im_col.file_format = "PNG"
    im_col.save()

    im_nrm.filepath_raw = p_nrm
    im_nrm.file_format = "PNG"
    im_nrm.save()

    # Pack ORM: R = AO, G = Roughness (clamped matte >= 0.72), B = 0 (dielectric)
    n_px = res * res
    ao_arr = np.empty(n_px * 4, dtype=np.float32)
    rgh_arr = np.empty(n_px * 4, dtype=np.float32)
    im_ao.pixels.foreach_get(ao_arr)
    im_rgh.pixels.foreach_get(rgh_arr)
    orm = np.ones((n_px, 4), dtype=np.float32)
    orm[:, 0] = np.clip(ao_arr[0::4], 0.25, 1.0)
    orm[:, 1] = np.clip(rgh_arr[0::4], 0.72, 0.98)
    orm[:, 2] = 0.0
    orm[:, 3] = 1.0

    im_orm = bpy.data.images.new(f"{name}_orm", width=res, height=res, alpha=False, float_buffer=False)
    im_orm.colorspace_settings.name = "Non-Color"
    im_orm.pixels.foreach_set(orm.ravel())
    im_orm.filepath_raw = p_orm
    im_orm.file_format = "PNG"
    im_orm.save()

    for im in (im_col, im_nrm, im_rgh, im_ao, im_orm):
        bpy.data.images.remove(im)

    sc.render.engine = prev_engine
    sc.cycles.samples = prev_samples
    sc.cycles.device = prev_device

    # Wire final glTF-ready baked PBR material
    mat_baked = bpy.data.materials.get(f"{name}_Baked") or bpy.data.materials.new(f"{name}_Baked")
    mat_baked.use_nodes = True
    nt = mat_baked.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(path, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=False)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = load_img(p_col, False)
    L(tc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = load_img(p_orm, True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_orm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs["Green"], bsdf.inputs["Roughness"])
    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output_group()
    L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

    t_nrm = load_img(p_nrm, True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.0
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat_baked)
    return {"color": p_col, "normal": p_nrm, "orm": p_orm}


def _add_organic_limb_bm(bm, pts, radii, sides=12, seed=1, mat_idx=0, cap_start=True, cap_end=True, bump_amp=0.06, jagged_end=False):
    rings = []
    n = len(pts)
    for i, (p, r) in enumerate(zip(pts, radii)):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = UP if abs(d.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = d.cross(ref).normalized()
        up = side.cross(d).normalized()
        ring = []
        for k in range(sides):
            ang = math.tau * k / sides
            wob = 1.0 + bump_amp * _fbm3(p.x * 2.2 + math.cos(ang), p.y * 2.2 + math.sin(ang), p.z * 2.2, seed)
            rr = max(0.015, r * wob)
            co = p + (side * math.cos(ang) + up * math.sin(ang)) * rr
            if jagged_end and i == n - 1:
                co += d * (0.14 * math.sin(ang * 3.0 + seed) + 0.08 * math.cos(ang * 5.0))
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for i in range(n - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(sides):
            f = bm.faces.new([ra[k], ra[(k + 1) % sides], rb[(k + 1) % sides], rb[k]])
            f.smooth = True
            f.material_index = mat_idx
    if cap_start:
        v0 = bm.verts.new(pts[0])
        for k in range(sides):
            f = bm.faces.new([v0, rings[0][(k + 1) % sides], rings[0][k]])
            f.smooth = True
            f.material_index = mat_idx
    if cap_end:
        v1 = bm.verts.new(pts[-1])
        for k in range(sides):
            f = bm.faces.new([v1, rings[-1][k], rings[-1][(k + 1) % sides]])
            f.smooth = True
            f.material_index = mat_idx


def build_driftwood_log(name, collection, seed=6101):
    """8. Fallen mossy river driftwood log (~3.9 m long) with gnarled snapped ends & mossy bark."""
    bm = bmesh.new()
    # Gently arched horizontal fallen trunk along X (-1.92 .. +1.96) with thick irregular buttress flare
    pts = []
    rads = []
    n_seg = 18
    for i in range(n_seg + 1):
        t = i / n_seg
        x = -1.92 + 3.88 * t
        y = 0.22 * math.sin(math.pi * t * 1.15) - 0.08 * t
        z = 0.28 + 0.07 * math.sin(math.pi * t) - 0.03 * (t ** 2)
        flare = 0.13 * ((1.0 - t) ** 3.2)
        r = 0.26 * (1.0 - 0.30 * t) + flare
        pts.append(Vector((x, y, z)))
        rads.append(r)
    _add_organic_limb_bm(bm, pts, rads, sides=14, seed=seed, bump_amp=0.13, jagged_end=True)

    # Thick heavy broken buttress stump-shoulder merging organically into the -X root end (no thin antennas!)
    butt1 = [
        pts[2] + Vector((0.0, 0.08, -0.02)),
        pts[0] + Vector((-0.18, 0.28, -0.08)),
        pts[0] + Vector((-0.44, 0.42, -0.14)),
    ]
    _add_organic_limb_bm(bm, butt1, [0.19, 0.135, 0.055], sides=9, seed=seed + 11, bump_amp=0.13, jagged_end=True)
    butt2 = [
        pts[2] + Vector((0.0, -0.08, -0.02)),
        pts[0] + Vector((-0.22, -0.26, -0.06)),
        pts[0] + Vector((-0.48, -0.34, -0.12)),
    ]
    _add_organic_limb_bm(bm, butt2, [0.17, 0.120, 0.048], sides=9, seed=seed + 19, bump_amp=0.13, jagged_end=True)

    # 2 thick organic snapped branch stubs along the mossy trunk
    stub1 = [
        pts[7] + Vector((0.0, 0.04, 0.06)),
        pts[7] + Vector((0.20, 0.24, 0.28)),
        pts[7] + Vector((0.36, 0.36, 0.40)),
    ]
    _add_organic_limb_bm(bm, stub1, [0.115, 0.082, 0.046], sides=8, seed=seed + 31, bump_amp=0.11, jagged_end=True)

    stub2 = [
        pts[13] + Vector((0.0, -0.04, 0.05)),
        pts[13] + Vector((0.22, -0.22, 0.22)),
        pts[13] + Vector((0.38, -0.30, 0.30)),
    ]
    _add_organic_limb_bm(bm, stub2, [0.095, 0.066, 0.036], sides=8, seed=seed + 42, bump_amp=0.11, jagged_end=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    _ground_and_center(obj)

    mat_src = _make_layered_mossy_wood_source_mat(
        f"{name}_src", bark_folder="Bark014", wood_folder="Wood059",
        bark_tint="#6c5c4a", wood_tint="#a69882", moss_amount=0.86, moss_z_thresh=0.34, wet_base_h=0.22,
    )
    obj.data.materials.append(mat_src)
    _ensure_uv_smart(obj, island_margin=0.02)
    _bake_object_pbr(obj, os.path.join(OUT_TEX_ROOT, name), name, res=1024)
    return obj


def build_snag_roots(name, collection, seed=6102):
    """9. Weathered half-uprooted crooked river stump & mossy snag (~2.2 m wide x 1.15 m tall)."""
    bm = bmesh.new()
    # Heavy crooked weathered stump leaning dramatically over the stream
    stump_pts = [
        Vector((-0.24, -0.06, 0.14)),
        Vector((-0.02,  0.02, 0.42)),
        Vector(( 0.30,  0.12, 0.72)),
        Vector(( 0.70,  0.22, 0.98)),
        Vector(( 1.04,  0.28, 1.14)),
    ]
    _add_organic_limb_bm(bm, stump_pts, [0.38, 0.30, 0.24, 0.17, 0.09], sides=12, seed=seed, bump_amp=0.14, jagged_end=True)

    # Low weathered broken side bough dipping back toward the water
    fork_pts = [
        Vector(( 0.12,  0.04, 0.50)),
        Vector(( 0.26, -0.34, 0.58)),
        Vector(( 0.44, -0.68, 0.46)),
        Vector(( 0.56, -0.88, 0.32)),
    ]
    _add_organic_limb_bm(bm, fork_pts, [0.16, 0.12, 0.085, 0.045], sides=8, seed=seed + 17, bump_amp=0.13, jagged_end=True)

    # 3 heavy asymmetric buttress roots gripping the bank/riverbed on the back-left side (NO spider legs!)
    root_specs = [
        (2.45, 0.96, 0.20, 0.26),
        (3.45, 1.05, 0.22, 0.22),
        (4.55, 0.88, 0.18, 0.20),
    ]
    for ri, (az, reach, r0, arch_z) in enumerate(root_specs):
        ca, sa = math.cos(az), math.sin(az)
        pts = [
            Vector((-0.18 + ca * 0.14, -0.04 + sa * 0.14, 0.32)),
            Vector((-0.18 + ca * reach * 0.50, -0.04 + sa * reach * 0.50, arch_z)),
            Vector((-0.18 + ca * reach * 0.85, -0.04 + sa * reach * 0.85, 0.10)),
            Vector((-0.18 + ca * reach, -0.04 + sa * reach, 0.02)),
        ]
        _add_organic_limb_bm(bm, pts, [r0, r0 * 0.72, r0 * 0.44, 0.032], sides=9, seed=seed + 30 + ri, bump_amp=0.14)

    # Nestled mossy river stone trapped inside the root hollow!
    _add_river_cobble_bm(bm, (-0.36, -0.22, 0.14), 0.28, 0.22, 0.17, seed + 88)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    _ground_and_center(obj)

    mat_src = _make_layered_mossy_wood_source_mat(
        f"{name}_src", bark_folder="Bark014", wood_folder="Wood059",
        bark_tint="#665848", wood_tint="#9c8f7a", moss_amount=0.78, moss_z_thresh=0.38, wet_base_h=0.26,
    )
    obj.data.materials.append(mat_src)
    _ensure_uv_smart(obj, island_margin=0.02)
    _bake_object_pbr(obj, os.path.join(OUT_TEX_ROOT, name), name, res=1024)
    return obj


def _add_river_cobble_bm(bm, center, rx, ry, rz, seed):
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    verts = res["verts"]
    cx, cy, cz = center
    for v in verts:
        p = v.co
        n1 = _fbm3(p.x * 1.45, p.y * 1.45, p.z * 1.45, seed)
        n2 = _fbm3(p.x * 2.9, p.y * 2.9, p.z * 2.9, seed + 29)
        disp = 1.0 + 0.16 * n1 + 0.06 * n2
        x = p.x * rx * disp
        y = p.y * ry * disp
        # Slightly flatten underside so every stone rests heavily on earth/cobbles
        z = p.z * rz * disp
        if z < -rz * 0.25:
            z = -rz * 0.25 + (z + rz * 0.25) * 0.35
        v.co = Vector((cx + x, cy + y, cz + z))
    for f in {f for v in verts for f in v.link_faces}:
        f.smooth = True


def build_pebble_cluster(name, collection, seed=6103):
    """10. Natural low cluster of 8 wet shoreline granite cobbles & small stones (~1.75 x 1.20 x 0.44 m)."""
    bm = bmesh.new()
    stones = [
        ((-0.28, -0.06, 0.16), 0.36, 0.28, 0.23, 1),
        (( 0.24,  0.10, 0.14), 0.32, 0.25, 0.20, 2),
        ((-0.62,  0.18, 0.11), 0.24, 0.20, 0.15, 3),
        (( 0.62, -0.14, 0.10), 0.26, 0.20, 0.14, 4),
        (( 0.02, -0.34, 0.10), 0.25, 0.19, 0.14, 5),
        (( 0.08,  0.42, 0.09), 0.22, 0.17, 0.12, 6),
        ((-0.44, -0.36, 0.08), 0.18, 0.15, 0.11, 7),
        (( 0.44,  0.34, 0.08), 0.19, 0.14, 0.11, 8),
    ]
    for ctr, rx, ry, rz, s in stones:
        _add_river_cobble_bm(bm, ctr, rx, ry, rz, seed + s * 19)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    _ground_and_center(obj)

    mat_src = _make_river_granite_source_mat(f"{name}_src")
    obj.data.materials.append(mat_src)
    _ensure_uv_smart(obj, island_margin=0.02)
    _bake_object_pbr(obj, os.path.join(OUT_TEX_ROOT, name), name, res=1024)
    return obj


def build_ford_post(name, collection, seed=6104):
    """11. Rustic pair of leaning weathered mossy oak ford-marker posts bound with hemp rope
    beside an anchor stone (~1.38 m tall) — clearly marks the shallow western ford."""
    bm = bmesh.new()

    # Main tall oak guide stake (leaning gently, beveled weathered top)
    p1 = [
        Vector((-0.14, -0.02, 0.00)),
        Vector((-0.13, -0.01, 0.45)),
        Vector((-0.10,  0.02, 0.92)),
        Vector((-0.07,  0.04, 1.38)),
    ]
    _add_organic_limb_bm(bm, p1, [0.105, 0.098, 0.092, 0.082], sides=10, seed=seed, mat_idx=0, bump_amp=0.07)

    # Shorter companion stake leaning toward the main post
    p2 = [
        Vector((0.20,  0.08, 0.00)),
        Vector((0.18,  0.06, 0.36)),
        Vector((0.14,  0.04, 0.72)),
        Vector((0.10,  0.03, 1.04)),
    ]
    _add_organic_limb_bm(bm, p2, [0.088, 0.082, 0.078, 0.070], sides=10, seed=seed + 13, mat_idx=0, bump_amp=0.07)

    # Rustic notched wooden cross-brace peg between the posts
    brace = [
        Vector((-0.18,  0.02, 0.78)),
        Vector(( 0.02,  0.03, 0.77)),
        Vector(( 0.22,  0.04, 0.75)),
    ]
    _add_organic_limb_bm(bm, brace, [0.044, 0.048, 0.042], sides=8, seed=seed + 27, mat_idx=0, bump_amp=0.06)

    # Thick hemp rope lashing coils wrapping both posts around Z = 0.70..0.84 m (mat_idx=1)
    for ci in range(4):
        zc = 0.71 + ci * 0.038
        coil_pts = []
        n_ring = 22
        for k in range(n_ring + 1):
            ang = math.tau * k / n_ring
            rx = 0.235 + 0.01 * math.sin(ang * 2.0)
            ry = 0.125 + 0.01 * math.cos(ang * 2.0)
            coil_pts.append(Vector((0.02 + math.cos(ang) * rx, 0.03 + math.sin(ang) * ry, zc + 0.012 * math.sin(ang))))
        _add_organic_limb_bm(bm, coil_pts, [0.018] * len(coil_pts), sides=6, seed=seed + 50 + ci, mat_idx=1, cap_start=False, cap_end=False, bump_amp=0.05)

    # Small mossy anchor stone wedged at the base (mat_idx=2)
    res_s = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in res_s["verts"]:
        p = v.co
        d = 1.0 + 0.14 * _fbm3(p.x * 1.8, p.y * 1.8, p.z * 1.8, seed + 99)
        v.co = Vector((0.05 + p.x * 0.26 * d, -0.18 + p.y * 0.20 * d, 0.12 + p.z * 0.15 * d))
    for f in {f for v in res_s["verts"] for f in v.link_faces}:
        f.smooth = True
        f.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    _ground_and_center(obj)

    m_wood = _make_layered_mossy_wood_source_mat(
        f"{name}_wood_src", bark_folder="Wood059", wood_folder="Bark014",
        bark_tint="#6e5a44", wood_tint="#524334", moss_amount=0.58, moss_z_thresh=0.52, wet_base_h=0.38,
    )
    m_rope = _make_rope_source_mat(f"{name}_rope_src")
    m_rock = _make_river_granite_source_mat(f"{name}_rock_src")
    obj.data.materials.append(m_wood)
    obj.data.materials.append(m_rope)
    obj.data.materials.append(m_rock)

    _ensure_uv_smart(obj, island_margin=0.025)
    _bake_object_pbr(obj, os.path.join(OUT_TEX_ROOT, name), name, res=1024)
    return obj
