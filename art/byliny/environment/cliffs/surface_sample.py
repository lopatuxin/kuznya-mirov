# Realistic tiled-PBR surfacing, Cycles vertex-color AO & wild 3D cliff-tuft foliage exporter
# for Byliny cliff modules (`surface_v5`).
#
# Three clean, engine-native glTF materials (ZERO extensions!):
#   0. `rock`    (OPAQUE): 2K photographed cliff slate/granite (`Rock047`: color + normal + arm_matte)
#                          at 2.8 m/tile (~731 px/m) + Cycles 64-sample COLOR_0 crevice AO.
#   1. `moss`    (OPAQUE): Neutral-earthy photographed forest moss/soil (`Ground003`: color + normal)
#                          at 1.65 m/tile (~310 px/m), dead-matte (roughness 0.98) + deep Cycles AO
#                          & smooth mottled spruce-moss / dark-peat / dry-duff vertex colors.
#   2. `foliage` (MASK):   1024px Cycles-baked 2x2 botanical tuft atlas (`textures/cliff_tuft`:
#                          wild sedge grass, overhanging cliff grass, woodland fern, low forest scrub)
#                          with alphaCutoff=0.4, doubleSided=true, flared arched rosettes rooted by
#                          raycast along cliff brinks, around emerging bedrock slabs, and in crevices.
#
# Run in headless Blender:
#   blender.exe --background --factory-startup <calib.blend> --python surface_sample.py

import bpy
import bmesh
import json
import math
import os
import random
import sys
import numpy as np
from mathutils import Vector

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs"
if ASSET not in sys.path:
    sys.path.insert(0, ASSET)

import dims

REPO = r"c:\projects\kuznya-mirov"
ROCK_DIR = os.path.join(REPO, "art", "transport", "textures", "Rock047")
TURF_DIR = os.path.join(REPO, "art", "transport", "textures", "Ground003")
TUFT_DIR = os.path.join(ASSET, "textures", "cliff_tuft")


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


def _build_rock_material(name, tint_hex="#bac6ce", relief=1.35):
    """Tiled 2K photographed cliff slate/granite (`Rock047`: color + normal + arm_matte)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    L = nt.links.new

    def img_node(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(ROCK_DIR, fname), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img_node("color.jpg", False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    t_arm = img_node("arm_matte.jpg", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs[1], bsdf.inputs["Roughness"])
    L(sep.outputs[2], bsdf.inputs["Metallic"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output()
    L(sep.outputs[0], g_occ.inputs["Occlusion"])

    t_nrm = img_node("normal.jpg", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _build_moss_material(name, tint_hex="#949880", relief=1.45, rough=0.98):
    """Dead-matte tiled photographed mossy forest earth (`Ground003`: color + normal).
    Neutral earthy tint preserves real brown soil, gravel specks & wild moss tufts."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    L = nt.links.new

    def img_node(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TURF_DIR, fname), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img_node("color.jpg", False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = float(rough)
    bsdf.inputs["Metallic"].default_value = 0.0

    t_nrm = img_node("normal.jpg", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _build_foliage_material(name, cutoff=0.38, relief=0.45):
    """Alpha-cutout MASK wild grass / fern / scrub tuft material (matching trees.py exactly)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    L = nt.links.new

    def img_node(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TUFT_DIR, fname), check_existing=True)
        t.image.reload()
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img_node("color.png", False)
    nt.nodes.active = tc
    L(tc.outputs["Color"], bsdf.inputs["Base Color"])

    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = 'GREATER_THAN'
    cut.inputs[1].default_value = float(cutoff)
    L(tc.outputs["Alpha"], cut.inputs[0])
    L(cut.outputs["Value"], bsdf.inputs["Alpha"])

    t_arm = img_node("arm.png", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs[1], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    t_nrm = img_node("normal.png", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    m.surface_render_method = 'DITHERED'
    m.use_backface_culling = True
    return m


def _wire_vertex_color_preview(materials, layer_name="occlusion"):
    """Multiply COLOR_0 into Base Color for Blender viewport & EEVEE beauty renders,
    matching exact glTF / engine/shaders/scene3d.wgsl behavior."""
    for m in materials:
        nt = m.node_tree
        L = nt.links.new
        bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
        src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = layer_name
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        if src is not None:
            L(src, mul.inputs[6])
        else:
            mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
        L(vc.outputs["Color"], mul.inputs[7])
        L(mul.outputs[2], bsdf.inputs["Base Color"])


def _assign_materials_and_real_uvs(obj, rock_meters=2.8, turf_meters=1.65, seed=42):
    """Assign each opaque face to `rock` (0) or `moss` (1) with clean real-world UVs."""
    rnd = random.Random(seed)
    me = obj.data

    orig_turf_slots = {
        i for i, slot in enumerate(obj.material_slots)
        if slot.material and "turf" in slot.material.name.lower()
    }
    orig_boulder_slots = {
        i for i, slot in enumerate(obj.material_slots)
        if slot.material and "boulder" in slot.material.name.lower()
    }

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lab, n_islands = _islands(bm)

    island_uv_off = [(rnd.random(), rnd.random()) for _ in range(n_islands)]
    island_angle = [rnd.uniform(-0.18, 0.18) for _ in range(n_islands)]
    island_tone = []
    for k in range(n_islands):
        val = rnd.uniform(0.74, 1.08)
        temp = rnd.uniform(-0.06, 0.05)
        island_tone.append((
            min(1.12, max(0.50, val * (1.0 + temp))),
            min(1.12, max(0.50, val * (1.0 + temp * 0.25))),
            min(1.12, max(0.50, val * (1.0 - temp * 1.15))),
        ))

    face_mat = [0] * len(bm.faces)
    face_uvs = {}
    face_tone = {}

    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        isl = lab[f.index]
        was_turf = f.material_index in orig_turf_slots
        was_boulder = f.material_index in orig_boulder_slots

        edge_jit = _fbm2(c.x * 0.72, c.y * 0.72, 77) * 0.15
        up_score = n.z + edge_jit

        if was_turf:
            is_moss = n.z > 0.45
        elif was_boulder:
            # Base talus boulders & protruding top bedrock slabs stay bare weathered grey stone (0)
            is_moss = False
        else:
            # Cliff pillars: upward sheltered terrace tops pick up mossy earth; steep edges & outer
            # rock shoulders stay fractured cool-grey stone!
            on_upper = c.z > 5.20 and up_score > 0.74
            on_lower = (2.40 < c.z < 3.35) and (c.x < -0.5) and (c.y < 0.2) and up_score > 0.74
            is_moss = on_upper or on_lower

        face_mat[f.index] = 1 if is_moss else 0
        face_tone[f.index] = (1.0, 1.0, 1.0) if is_moss else island_tone[isl]

        if is_moss:
            ang = 0.34
            ca, sa = math.cos(ang), math.sin(ang)
            face_uvs[f.index] = [
                (
                    (lp.vert.co.x * ca - lp.vert.co.y * sa) / turf_meters,
                    (lp.vert.co.x * sa + lp.vert.co.y * ca) / turf_meters,
                )
                for lp in f.loops
            ]
        else:
            ox, oy = island_uv_off[isl]
            ca = math.cos(island_angle[isl])
            sa = math.sin(island_angle[isl])
            if abs(n.z) > 0.75:
                face_uvs[f.index] = [
                    (
                        (lp.vert.co.x * ca - lp.vert.co.y * sa) / rock_meters + ox,
                        (lp.vert.co.x * sa + lp.vert.co.y * ca) / rock_meters + oy,
                    )
                    for lp in f.loops
                ]
            else:
                t1 = Vector((0.0, 0.0, 1.0)).cross(n)
                t1 = t1.normalized() if t1.length > 0.1 else Vector((1.0, 0.0, 0.0))
                t2 = n.cross(t1).normalized()
                rot = math.radians(36.0) + island_angle[isl]
                cr, sr = math.cos(rot), math.sin(rot)
                uvs_here = []
                for lp in f.loops:
                    u0 = lp.vert.co.dot(t1) / rock_meters
                    v0 = lp.vert.co.dot(t2) / rock_meters
                    uvs_here.append((u0 * cr - v0 * sr + ox, u0 * sr + v0 * cr + oy))
                face_uvs[f.index] = uvs_here

    bm.free()

    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uvl = me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uvl
    me.uv_layers["UVMap"].active_render = True
    for p in me.polygons:
        u_list = face_uvs[p.index]
        for k, li in enumerate(p.loop_indices):
            uvl.data[li].uv = u_list[k]

    m_rock = _build_rock_material(f"{dims.SCENE}_rock", tint_hex="#bac6ce", relief=1.35)
    m_moss = _build_moss_material(f"{dims.SCENE}_moss", tint_hex="#929c76", relief=1.45, rough=0.98)
    me.materials.clear()
    me.materials.append(m_rock)
    me.materials.append(m_moss)
    me.polygons.foreach_set("material_index", face_mat)
    me.update()
    return [m_rock, m_moss], face_mat, face_tone


def _bake_vertex_ao_and_weathering(sc, obj, face_mat, face_tone):
    """Bake 64-sample Cycles AO + natural stone & mossy-forest-earth weathering into COLOR_0."""
    me = obj.data
    base_z = min(v.co.z for v in me.vertices)

    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 64
    w_ao = bpy.data.worlds.new("cliff_ao_world")
    w_ao.light_settings.distance = 2.4
    keep_world = sc.world
    sc.world = w_ao

    bpy.ops.mesh.primitive_plane_add(size=200.0, location=(0.0, 0.0, base_z - 0.004))
    g_plane = bpy.context.active_object

    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    attr = me.color_attributes.new("occlusion", 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index

    for o in sc.objects:
        o.select_set(False)
    obj.select_set(True)
    sc.view_layers[0].objects.active = obj

    sc.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='AO')

    for p in me.polygons:
        is_moss = (face_mat[p.index] == 1)
        t_rgb = face_tone.get(p.index, (1.0, 1.0, 1.0))
        n = p.normal
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            raw_ao = attr.data[li].color[0]

            if is_moss:
                # Deep organic Cycles AO around emerging bedrock slabs & hollows + smooth
                # mottling between damp spruce moss, dark peat & warm dry autumn pine duff!
                ao_f = 0.42 + 0.58 * (raw_ao ** 1.18)
                patch_a = _fbm2(co.x * 0.36, co.y * 0.36, 91)
                patch_b = _fbm2(co.x * 1.10, co.y * 1.10, 137)
                patch_c = _fbm2(co.x * 2.40, co.y * 2.40, 211)
                damp_moss = max(0.0, min(1.0, (patch_a * 0.6 + patch_b * 0.4 + 0.28) * 0.80))
                dry_duff = max(0.0, min(1.0, (-patch_a * 0.55 + patch_c * 0.45 + 0.12) * 0.72))
                luma_var = 0.80 + 0.30 * max(0.0, min(1.0, patch_b * 0.5 + patch_c * 0.5 + 0.5))
                peat = max(0.0, min(1.0, (0.76 - raw_ao) / 0.48))
                r = ao_f * luma_var * (0.94 - 0.18 * damp_moss + 0.14 * dry_duff) * (1.0 - 0.18 * peat)
                g = ao_f * luma_var * (0.97 - 0.06 * damp_moss + 0.03 * dry_duff) * (1.0 - 0.25 * peat)
                b = ao_f * luma_var * (0.85 - 0.20 * damp_moss - 0.10 * dry_duff) * (1.0 - 0.24 * peat)
            else:
                # Stone: IDENTICAL to approved surface_v3 ("камень огонь")
                ao_curve = raw_ao ** 1.25
                ao_r = 0.29 + 0.71 * ao_curve
                ao_g = 0.30 + 0.70 * ao_curve
                ao_b = 0.33 + 0.67 * ao_curve

                h_foot = max(0.0, min(1.0, (co.z - base_z) / 1.4))
                h_sm = h_foot * h_foot * (3.0 - 2.0 * h_foot)
                foot_noise = 0.65 + 0.35 * max(0.0, min(1.0, _fbm2(co.x * 0.6, co.y * 0.6, 44) + 0.5))
                damp = 1.0 - (1.0 - h_sm) * 0.34 * foot_noise

                near_upper = max(0.0, min(1.0, 1.0 - abs(co.z - 5.95) / 0.85))
                near_lower = max(0.0, min(1.0, 1.0 - abs(co.z - 2.95) / 0.55)) * (1.0 if co.x < 0.0 else 0.2)
                rim_moss = max(near_upper, near_lower) * max(0.0, min(1.0, (n.z + 0.35) * 0.85))
                rim_noise = max(0.0, min(1.0, _fbm2(co.x * 0.85, co.y * 0.85, 63) + 0.55))
                m_amt = rim_moss * rim_noise * 0.48

                dust = 1.0 + max(0.0, n.z - 0.35) * 0.16

                r = t_rgb[0] * ao_r * damp * dust * (1.0 - 0.32 * m_amt)
                g = t_rgb[1] * ao_g * damp * dust * (1.0 - 0.06 * m_amt)
                b = t_rgb[2] * ao_b * damp * dust * (1.0 - 0.38 * m_amt)

            attr.data[li].color = (
                max(0.0, min(1.0, r)),
                max(0.0, min(1.0, g)),
                max(0.0, min(1.0, b)),
                1.0,
            )

    bpy.data.objects.remove(g_plane, do_unlink=True)
    sc.world = keep_world
    bpy.data.worlds.remove(w_ao)
    me.update()


def _add_tuft_rosette(bm, uv_layer, col_layer, custom_norms, center, tile_xy, width, height, n_cards, tilt_deg, droop_bias, rnd):
    """Build one lush 3D flared-card tuft rosette with soft upward-biased custom normals so
    NO card ever turns pitch-black and tufts read full & sprawling from the 55 deg game camera!"""
    tx, ty = tile_xy
    u0, u1 = tx * 0.5 + 0.008, (tx + 1) * 0.5 - 0.008
    v0, v1 = ty * 0.5 + 0.008, (ty + 1) * 0.5 - 0.008

    # Natural lively forest-olive / dry-sedge variation (bright enough to read cleanly in sun & shade!)
    tone_v = rnd.uniform(0.92, 1.15)
    warm = rnd.uniform(-0.06, 0.09)
    c_tip = (
        min(1.0, tone_v * (1.0 + warm)),
        min(1.0, tone_v * (1.0 + warm * 0.15)),
        min(1.0, tone_v * (1.0 - warm * 0.75)),
        1.0,
    )
    c_mid = (min(1.0, c_tip[0] * 0.88), min(1.0, c_tip[1] * 0.90), min(1.0, c_tip[2] * 0.82), 1.0)
    c_root = (c_tip[0] * 0.58, c_tip[1] * 0.62, c_tip[2] * 0.52, 1.0)

    base_yaw = rnd.uniform(0.0, math.tau)
    for k in range(n_cards):
        yaw = base_yaw + (k * math.tau / n_cards) + rnd.uniform(-0.28, 0.28)
        dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        side_xy = Vector((-dir_xy.y, dir_xy.x, 0.0))
        cw = width * rnd.uniform(0.86, 1.16)
        ch = height * rnd.uniform(0.84, 1.16)
        tilt = math.radians(tilt_deg + rnd.uniform(-6.0, 8.0))

        # Build BOTH front (upward-facing) and back (outward/underside-facing) shells offset by 4 mm,
        # BOTH carrying upward-biased volumetric normals so NEITHER side ever flips black at low camera angles!
        card_out = (dir_xy * math.cos(tilt) - Vector((0.0, 0.0, math.sin(tilt)))).normalized()
        row_cols = (c_root, c_mid, c_tip)

        for is_back in (False, True):
            rows = []
            off_v = card_out * 0.004 if is_back else Vector((0.0, 0.0, 0.0))
            shade_k = 0.86 if is_back else 1.0
            for r_i, tv in enumerate((0.0, 0.50, 1.0)):
                arch = math.sin(tilt) * ch * (tv ** 1.12)
                z_h = math.cos(tilt) * ch * tv - 0.045 - droop_bias * ch * (tv ** 2.0)
                row_v = []
                for c_i, tu in enumerate((0.0, 0.5, 1.0)):
                    sx = (tu - 0.5) * cw * (1.0 + 0.18 * tv)
                    cup = -0.09 * cw * ((tu - 0.5) * 2.0) ** 2 * tv
                    p = center + dir_xy * (arch + cup + 0.02 * (1.0 - tv)) + side_xy * sx + Vector((0.0, 0.0, z_h)) + off_v
                    if is_back:
                        v_nrm = (dir_xy * 0.42 + side_xy * ((tu - 0.5) * 0.20) + Vector((0.0, 0.0, 0.90))).normalized()
                    else:
                        v_nrm = (dir_xy * (0.28 * tv) + side_xy * ((tu - 0.5) * 0.22) + Vector((0.0, 0.0, 1.0))).normalized()
                    row_v.append((bm.verts.new(p), u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv, v_nrm))
                rows.append(row_v)

            for r_i in range(2):
                for c_i in range(2):
                    v00, u00, w00, n00 = rows[r_i][c_i]
                    v10, u10, w10, n10 = rows[r_i][c_i + 1]
                    v11, u11, w11, n11 = rows[r_i + 1][c_i + 1]
                    v01, u01, w01, n01 = rows[r_i + 1][c_i]
                    c_lo = (row_cols[r_i][0] * shade_k, row_cols[r_i][1] * shade_k, row_cols[r_i][2] * shade_k, 1.0)
                    c_hi = (row_cols[r_i + 1][0] * shade_k, row_cols[r_i + 1][1] * shade_k, row_cols[r_i + 1][2] * shade_k, 1.0)
                    try:
                        if not is_back:
                            f = bm.faces.new((v00, v01, v11, v10))
                            uvs = ((u00, w00), (u01, w01), (u11, w11), (u10, w10))
                            cols = (c_lo, c_hi, c_hi, c_lo)
                            norms = (n00, n01, n11, n10)
                        else:
                            f = bm.faces.new((v00, v10, v11, v01))
                            uvs = ((u00, w00), (u10, w10), (u11, w11), (u01, w01))
                            cols = (c_lo, c_lo, c_hi, c_hi)
                            norms = (n00, n10, n11, n01)
                        f.material_index = 0
                        f.smooth = True
                        for lp, uv, col, vn in zip(f.loops, uvs, cols, norms):
                            lp[uv_layer].uv = uv
                            lp[col_layer] = col
                            custom_norms.append(vn)
                    except ValueError:
                        pass


def _attach_wild_cliff_foliage(sc, surf_col, obj, seed=77):
    """Raycast real 3D wild grass, drooping brink sedge, woodland fern & low scrub rosettes
    strictly onto flat/gentle top surfaces (ZERO steep-wall strays!) with upward custom normals."""
    rnd = random.Random(seed)
    m_fol = _build_foliage_material(f"{dims.SCENE}_foliage", cutoff=0.38, relief=0.45)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.new("occlusion")
    custom_norms = []

    def ray_surface(x, y, z_start=8.0, min_z=5.55, min_nz=0.72):
        ok, loc, nrm, face_idx = obj.ray_cast(Vector((x, y, z_start)), Vector((0.0, 0.0, -1.0)))
        if ok and loc.z >= min_z and nrm.z >= min_nz:
            return loc, nrm, obj.data.polygons[face_idx].material_index
        return None

    placed = 0

    # 1) JAGGED UPPER CLIFF BRINK (sprawling flared sedge & woodland ferns softening the rim!)
    brink_pts = [
        (-4.85, 1.35), (-4.25, 0.70), (-3.55, 0.35), (-2.80, 0.15),
        (-2.10, 0.10), (-1.35, 0.25), (-0.60, -0.15), ( 0.15, -0.50),
        ( 0.85, -0.70), ( 1.50, -0.80), ( 2.20, -0.35), ( 2.85,  0.05),
        ( 3.55,  0.45), ( 4.10,  1.05),
        # Rear edges
        (-4.50, 2.30), (-3.40, 3.20), (-1.60, 3.45), ( 0.40, 3.50),
        ( 2.30, 3.25), ( 3.70, 2.35),
    ]
    for bx, by in brink_pts:
        for sub in range(rnd.randint(1, 2)):
            px = bx + rnd.uniform(-0.30, 0.30)
            py = by + rnd.uniform(-0.28, 0.28)
            hit = ray_surface(px, py, z_start=8.0, min_z=5.55, min_nz=0.72)
            if not hit:
                continue
            loc, _, _ = hit
            roll = rnd.random()
            if roll < 0.45:
                tile, w, h, nc, tilt, droop = (1, 0), rnd.uniform(0.85, 1.25), rnd.uniform(0.40, 0.62), 4, 48, 0.14
            elif roll < 0.75:
                tile, w, h, nc, tilt, droop = (0, 0), rnd.uniform(0.75, 1.10), rnd.uniform(0.42, 0.68), 4, 42, 0.08
            elif roll < 0.90:
                tile, w, h, nc, tilt, droop = (0, 1), rnd.uniform(0.95, 1.35), rnd.uniform(0.48, 0.70), 4, 52, 0.12
            else:
                tile, w, h, nc, tilt, droop = (1, 1), rnd.uniform(0.95, 1.35), rnd.uniform(0.55, 0.80), 4, 42, 0.06
            _add_tuft_rosette(bm, uv_layer, col_layer, custom_norms, loc, tile, w, h, nc, tilt, droop, rnd)
            placed += 1

    # 2) HUGGING THE BASES OF ALL 7 EMERGING GREY BEDROCK SLABS
    slab_centers = [
        (-2.65,  1.25, 1.12, 0.78, 8.0, 5.55),
        ( 1.80,  0.50, 1.02, 0.72, 8.0, 5.55),
        ( 0.10,  2.20, 1.22, 0.84, 8.0, 5.55),
        (-0.85,  0.55, 0.70, 0.52, 8.0, 5.55),
        ( 3.10,  1.90, 0.92, 0.66, 8.0, 5.55),
        (-3.50, -1.05, 0.72, 0.54, 4.2, 2.70),
        (-1.95, -1.50, 0.54, 0.42, 4.2, 2.70),
    ]
    for sx, sy, rx, ry, zs, mz in slab_centers:
        for k in range(rnd.randint(3, 4)):
            ang = rnd.uniform(0.0, math.tau)
            px = sx + math.cos(ang) * rx * rnd.uniform(0.88, 1.18)
            py = sy + math.sin(ang) * ry * rnd.uniform(0.88, 1.18)
            hit = ray_surface(px, py, z_start=zs, min_z=mz, min_nz=0.72)
            if not hit:
                continue
            loc, _, _ = hit
            roll = rnd.random()
            if roll < 0.50:
                tile, w, h, tilt, droop = (0, 0), rnd.uniform(0.72, 1.05), rnd.uniform(0.38, 0.60), 44, 0.08
            elif roll < 0.80:
                tile, w, h, tilt, droop = (1, 0), rnd.uniform(0.78, 1.12), rnd.uniform(0.36, 0.54), 50, 0.14
            else:
                tile, w, h, tilt, droop = (0, 1), rnd.uniform(0.86, 1.22), rnd.uniform(0.44, 0.64), 52, 0.12
            _add_tuft_rosette(bm, uv_layer, col_layer, custom_norms, loc, tile, w, h, 4, tilt, droop, rnd)
            placed += 1

    # 3) LOWER FRONT-LEFT SHELF BRINK & POCKETS + RIGHT STEPPED LEDGE ACCENTS
    lower_pts = [
        (-4.75, -0.55, 4.5, 2.65), (-4.15, -1.35, 4.5, 2.65), (-3.25, -1.90, 4.5, 2.65),
        (-2.35, -2.00, 4.5, 2.65), (-1.45, -1.50, 4.5, 2.65), (-2.60, -0.75, 4.5, 2.65),
        (-4.00, -0.25, 4.5, 2.65),
        ( 2.45, -1.30, 5.2, 3.80), ( 3.85, -0.80, 4.2, 2.85),
    ]
    for lx, ly, zs, mz in lower_pts:
        hit = ray_surface(lx + rnd.uniform(-0.20, 0.20), ly + rnd.uniform(-0.20, 0.20), z_start=zs, min_z=mz, min_nz=0.72)
        if not hit:
            continue
        loc, _, _ = hit
        tile = rnd.choice([(1, 0), (0, 0), (0, 1)])
        w = rnd.uniform(0.70, 1.08)
        h = rnd.uniform(0.36, 0.58)
        _add_tuft_rosette(bm, uv_layer, col_layer, custom_norms, loc, tile, w, h, 4, 48, 0.14, rnd)
        placed += 1

    # 4) SCATTERED INTERIOR WOODLAND FERNS & LOW FOREST SCRUB
    interior_pts = [
        (-3.65, 2.05), (-1.55, 2.35), ( 0.90, 1.35), ( 2.55, 2.60),
        (-0.35, 1.25), ( 1.45, 2.95), (-2.95, 2.65), ( 3.45, 1.15),
        (-4.15, 1.45), ( 0.55, 0.15),
    ]
    for ix, iy in interior_pts:
        hit = ray_surface(ix + rnd.uniform(-0.22, 0.22), iy + rnd.uniform(-0.22, 0.22), z_start=8.0, min_z=5.65, min_nz=0.75)
        if not hit:
            continue
        loc, _, _ = hit
        roll = rnd.random()
        if roll < 0.35:
            tile, w, h, tilt, droop = (1, 1), rnd.uniform(0.95, 1.38), rnd.uniform(0.56, 0.84), 40, 0.06
        elif roll < 0.72:
            tile, w, h, tilt, droop = (0, 1), rnd.uniform(0.95, 1.35), rnd.uniform(0.48, 0.72), 52, 0.12
        else:
            tile, w, h, tilt, droop = (0, 0), rnd.uniform(0.80, 1.15), rnd.uniform(0.44, 0.68), 44, 0.08
        _add_tuft_rosette(bm, uv_layer, col_layer, custom_norms, loc, tile, w, h, 4, tilt, droop, rnd)
        placed += 1

    me_fol = bpy.data.meshes.new(f"{dims.SCENE}_foliage_tmp")
    bm.to_mesh(me_fol)
    bm.free()

    if me_fol.uv_layers:
        me_fol.uv_layers[0].name = "UVMap"
    me_fol.materials.append(m_fol)

    # Apply smooth upward-biased split normals (Blender 5.2 API) so cards NEVER shade black!
    if len(custom_norms) == len(me_fol.loops):
        me_fol.normals_split_custom_set([tuple(n) for n in custom_norms])
    me_fol.update()

    fol_obj = bpy.data.objects.new(f"{dims.SCENE}_foliage_tmp", me_fol)
    surf_col.objects.link(fol_obj)

    for o in sc.objects:
        o.select_set(False)
    obj.select_set(True)
    fol_obj.select_set(True)
    sc.view_layers[0].objects.active = obj
    bpy.ops.object.join()

    for a in obj.data.color_attributes:
        if a.name == "occlusion":
            obj.data.color_attributes.active_color = a
            obj.data.color_attributes.render_color_index = obj.data.color_attributes.active_color_index
            break
    obj.data.update()
    return m_fol, placed


def run_surface():
    sc = bpy.data.scenes[dims.SCENE]
    bpy.context.window.scene = sc
    model_col = coll(sc, "MODEL")
    names = [o.name for o in model_col.objects if o.type == 'MESH']

    out_dir = os.path.join(ASSET, "work", "sample", "surface_v8")
    os.makedirs(out_dir, exist_ok=True)

    surf_col = coll(sc, "SURFACE")
    clear(surf_col)
    obj = export_copy(objs_of(names), f"{dims.SCENE}_surfaced", surf_col)

    for o in sc.objects:
        if o.name in names:
            o.hide_render = True
            o.hide_viewport = True
    obj.hide_render = False
    obj.hide_viewport = False

    mats, face_mat, face_tone = _assign_materials_and_real_uvs(obj, rock_meters=2.8, turf_meters=1.65)
    _bake_vertex_ao_and_weathering(sc, obj, face_mat, face_tone)

    # Attach real raycasted 3D wild grass, fern & scrub tufts AFTER ground AO baking
    m_fol, n_tufts = _attach_wild_cliff_foliage(sc, surf_col, obj, seed=77)
    mats.append(m_fol)

    # Export GLB with ACTIVE vertex colors (`COLOR_0`), BEFORE adding preview Multiply node!
    glb_path = os.path.join(out_dir, "cliff_corner_01.glb")
    export_glb(obj, glb_path, sc, vertex_color="ACTIVE")
    rep = glb_report(glb_path)

    # Wire COLOR_0 Multiply into Blender materials so live Blender & EEVEE beauty renders match game 1:1
    _wire_vertex_color_preview(mats, layer_name="occlusion")

    surf_blend = os.path.join(out_dir, f"{dims.SCENE}_surfaced.blend")
    bpy.ops.wm.save_as_mainfile(filepath=surf_blend, copy=True, check_existing=False)

    # Render EEVEE beauty views under EXACT games/byliny lighting & 55 deg game camera!
    renders = {}
    renders["game"] = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_game.png"),
        az=0, el=55, px=(1100, 860), lens=0, samples=16, light=dims.LIGHT,
    )
    renders["game_3q"] = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_game_3q.png"),
        az=-32, el=48, px=(1100, 860), lens=0, samples=16, light=dims.LIGHT,
    )
    renders["front_3q"] = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_3q.png"),
        az=-30, el=24, px=(1100, 860), lens=50, samples=16, light=dims.LIGHT,
    )
    renders["right_3q"] = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_right_3q.png"),
        az=38, el=28, px=(1100, 860), lens=50, samples=16, light=dims.LIGHT,
    )
    renders["back_3q"] = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_back.png"),
        az=145, el=30, px=(1000, 800), lens=50, samples=16, light=dims.LIGHT,
    )

    summary = {
        "surfaced_blend": surf_blend,
        "glb": glb_path,
        "glb_report": rep,
        "tuft_clusters": n_tufts,
        "rock_px_per_m": round(2048 / 2.8, 1),
        "moss_px_per_m": round(512 / 1.65, 1),
        "renders": renders,
    }
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("SURFACE_RESULT:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    run_surface()
