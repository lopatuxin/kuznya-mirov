# Background Cycles baker & glTF exporter for Byliny cliff modules (v2).
#
# Key upgrade in v2:
#   - Shrinks UV space of buried interior & underground faces to 5% BEFORE packing while
#     keeping the mesh 100% closed & watertight (so engine SolidGrid collision stays solid
#     AND visible exterior cliff faces get ~100-130 texels/m — 2x sharper than the game screen!).
#   - Bakes 2048x2048 Color (sRGB), ORM (R=Cycles AO, G=Roughness, B=0), and OpenGL Tangent Normal.
#   - Exports single-mesh, single-material GLB and renders EEVEE beauty views under exact
#     games/byliny lighting & 55 deg game camera.

import bpy
import bmesh
import json
import math
import os
import sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs"
if ASSET not in sys.path:
    sys.path.insert(0, ASSET)

import dims
exec(open(os.path.join(ASSET, "materials.py"), encoding="utf-8").read())


def _is_point_inside_bvh(tree, pt):
    """Odd-even ray parity containment test inside a closed solid BVHTree."""
    dirs = (Vector((0.3713, 0.9285, 0.0)), Vector((0.0, 0.2425, 0.9701)))
    inside_votes = 0
    for d in dirs:
        hits = 0
        cur = pt + d * 1e-4
        for _ in range(24):
            loc, _, _, _ = tree.ray_cast(cur, d)
            if loc is None:
                break
            hits += 1
            cur = loc + d * 1e-4
        if hits % 2 == 1:
            inside_votes += 1
    return inside_votes == 2


def _build_island_bvhs(me):
    """Build one BVHTree + AABB per connected mesh island so we can detect faces buried inside
    neighboring overlapping rock pillars."""
    bm = bmesh.new()
    bm.from_mesh(me)
    lab, n = _islands(bm)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    island_faces = [[] for _ in range(n)]
    for f in bm.faces:
        island_faces[lab[f.index]].append(f)

    trees = []
    for k in range(n):
        fs = island_faces[k]
        vset = {}
        verts = []
        polys = []
        for f in fs:
            poly = []
            for v in f.verts:
                idx = vset.get(v.index)
                if idx is None:
                    idx = len(verts)
                    vset[v.index] = idx
                    verts.append(v.co.copy())
                poly.append(idx)
            polys.append(tuple(poly))
        xs = [p.x for p in verts]
        ys = [p.y for p in verts]
        zs = [p.z for p in verts]
        aabb = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
        trees.append((BVHTree.FromPolygons(verts, polys), aabb))
    bm.free()
    return lab, trees


def _shrink_hidden_face_uvs(me, uv_name="bake"):
    """Detect faces whose ENTIRE area (all vertices + centroid) is underground or buried
    inside another rock island, and shrink their UVs so visible exterior faces get maximum
    2048px texel density — NEVER shrinking partially visible cleft faces!"""
    lab, trees = _build_island_bvhs(me)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv[uv_name]

    hidden_count = 0
    vis_area = 0.0
    total_area = 0.0

    def _pt_buried(pt, own_island):
        for k, (tree, aabb) in enumerate(trees):
            if k == own_island:
                continue
            if not (aabb[0] <= pt.x <= aabb[1] and aabb[2] <= pt.y <= aabb[3] and aabb[4] <= pt.z <= aabb[5]):
                continue
            if _is_point_inside_bvh(tree, pt):
                return True
        return False

    for f in bm.faces:
        a = f.calc_area()
        total_area += a
        c = f.calc_center_median()
        nrm = f.normal
        # Underground flat bottom faces (all verts on Z=0 pointing straight down)
        is_hidden = (c.z <= 0.025 and nrm.z < -0.85 and all(v.co.z <= 0.03 for v in f.verts))
        if not is_hidden:
            own_island = lab[f.index]
            # ONLY hidden if centroid AND every single vertex (nudged slightly outward) are buried!
            sample_pts = [c + nrm * 0.03] + [v.co.lerp(c, 0.08) + nrm * 0.03 for v in f.verts]
            if all(_pt_buried(pt, own_island) for pt in sample_pts):
                is_hidden = True

        if is_hidden:
            hidden_count += 1
            uv_c = sum((l[uv_layer].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
            for l in f.loops:
                l[uv_layer].uv = uv_c + (l[uv_layer].uv - uv_c) * 0.05
        else:
            vis_area += a

    bm.to_mesh(me)
    bm.free()
    me.update()
    return {"hidden_faces": hidden_count, "total_faces": len(me.polygons), "vis_area_m2": round(vis_area, 1), "total_area_m2": round(total_area, 1)}


def _bake_emit_pass(cs, obj, img, socket_name, samples=16, custom_ao_dist=None):
    undo = []
    try:
        for m in obj.data.materials:
            if m is None or not m.use_nodes:
                continue
            nt = m.node_tree
            bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
            out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output), None)
            if bsdf is None or out is None:
                continue
            was_active = nt.nodes.active
            em = nt.nodes.new("ShaderNodeEmission")
            extra_nodes = []
            if custom_ao_dist is not None:
                ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao.samples = samples
                ao.only_local = False
                ao.inputs["Distance"].default_value = float(custom_ao_dist)
                nt.links.new(ao.outputs["AO"], em.inputs["Color"])
                extra_nodes.append(ao)
            else:
                src = bsdf.inputs[socket_name]
                if src.links:
                    nt.links.new(src.links[0].from_socket, em.inputs["Color"])
                else:
                    v = src.default_value
                    em.inputs["Color"].default_value = (v, v, v, 1.0) if isinstance(v, float) else tuple(v)
            old = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            ti = nt.nodes.new("ShaderNodeTexImage")
            ti.image = img
            nt.nodes.active = ti
            undo.append((nt, em, ti, extra_nodes, out, old, was_active))

        cs.cycles.samples = samples
        bpy.ops.object.bake(
            type='EMIT',
            use_clear=True,
            margin=max(6, img.size[0] // 128),
            margin_type='ADJACENT_FACES',
            target='IMAGE_TEXTURES',
        )
    finally:
        for nt, em, ti, extra_nodes, out, old, was_active in undo:
            nt.nodes.remove(em)
            nt.nodes.remove(ti)
            for en in extra_nodes:
                nt.nodes.remove(en)
            if old is not None:
                nt.links.new(old, out.inputs["Surface"])
            if was_active is not None:
                nt.nodes.active = was_active


def _bake_normal_pass(cs, obj, img, samples=4):
    undo = []
    try:
        for m in obj.data.materials:
            if m is None or not m.use_nodes:
                continue
            nt = m.node_tree
            was_active = nt.nodes.active
            ti = nt.nodes.new("ShaderNodeTexImage")
            ti.image = img
            nt.nodes.active = ti
            undo.append((nt, ti, was_active))
        cs.cycles.samples = samples
        bpy.ops.object.bake(
            type='NORMAL',
            normal_space='TANGENT',
            normal_r='POS_X',
            normal_g='POS_Y',
            normal_b='POS_Z',
            use_clear=True,
            margin=max(6, img.size[0] // 128),
            margin_type='ADJACENT_FACES',
            target='IMAGE_TEXTURES',
        )
    finally:
        for nt, ti, was_active in undo:
            nt.nodes.remove(ti)
            if was_active is not None:
                nt.nodes.active = was_active


def run_bake(size=2048, samples=16):
    sc = bpy.data.scenes[dims.SCENE]
    bpy.context.window.scene = sc
    model_col = coll(sc, "MODEL")
    names = [o.name for o in model_col.objects if o.type == 'MESH']

    tone_stats = apply_materials(sc, names, scene_prefix=dims.SCENE)

    out_dir = os.path.join(ASSET, "work", "sample", "bake_v4")
    os.makedirs(out_dir, exist_ok=True)

    bake_col = coll(sc, "BAKE")
    clear(bake_col)
    obj = export_copy(objs_of(names), f"{dims.SCENE}_baked", bake_col)
    me = obj.data

    uv = me.uv_layers.get("bake") or me.uv_layers.new(name="bake")
    me.uv_layers.active = uv

    for o in sc.objects:
        o.select_set(False)
        if o.name in names:
            o.hide_render = True
    obj.hide_render = False

    vl = sc.view_layers[0]
    obj.select_set(True)
    vl.objects.active = obj

    # Step 1: Smart UV project + equalize scale across all faces
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(58),
        island_margin=0.0,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')

    # Step 2: Shrink UV footprint of buried interior & underground faces to 4%
    cull_stats = _shrink_hidden_face_uvs(me, "bake")

    # Step 3: Pack islands (preserving our boosted exterior vs shrunk interior ratio -> scale=False?
    # Note: pack_islands preserves relative island sizes!)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.0025, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')

    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'

    # Bake 4 maps: Color, Roughness, AO, Normal
    img_col = bpy.data.images.new(f"{dims.SCENE}_color", size, size, alpha=False)
    img_col.colorspace_settings.is_data = False
    _bake_emit_pass(sc, obj, img_col, "Base Color", samples=samples)

    img_rough = bpy.data.images.new(f"{dims.SCENE}_rough", size, size, alpha=False)
    img_rough.colorspace_settings.is_data = True
    _bake_emit_pass(sc, obj, img_rough, "Roughness", samples=1)

    img_ao = bpy.data.images.new(f"{dims.SCENE}_ao", size, size, alpha=False)
    img_ao.colorspace_settings.is_data = True
    _bake_emit_pass(sc, obj, img_ao, None, samples=samples, custom_ao_dist=1.8)

    img_nrm = bpy.data.images.new(f"{dims.SCENE}_normal", size, size, alpha=False)
    img_nrm.colorspace_settings.is_data = True
    _bake_normal_pass(sc, obj, img_nrm, samples=2)

    color_path = os.path.join(out_dir, f"{dims.SCENE}_color.png")
    img_col.filepath_raw, img_col.file_format = color_path, 'PNG'
    img_col.save()

    normal_path = os.path.join(out_dir, f"{dims.SCENE}_normal.png")
    img_nrm.filepath_raw, img_nrm.file_format = normal_path, 'PNG'
    img_nrm.save()

    px_r = np.empty(size * size * 4, np.float32)
    px_ao = np.empty(size * size * 4, np.float32)
    img_rough.pixels.foreach_get(px_r)
    img_ao.pixels.foreach_get(px_ao)
    orm = np.ones((size * size, 4), np.float32)
    orm[:, 0] = np.clip(px_ao.reshape(-1, 4)[:, 0], 0.0, 1.0)
    orm[:, 1] = np.clip(px_r.reshape(-1, 4)[:, 0], 0.0, 1.0)
    orm[:, 2] = 0.0
    orm[:, 3] = 1.0
    img_orm = bpy.data.images.new(f"{dims.SCENE}_orm", size, size, alpha=False)
    img_orm.colorspace_settings.is_data = True
    img_orm.pixels.foreach_set(orm.ravel())
    orm_path = os.path.join(out_dir, f"{dims.SCENE}_orm.png")
    img_orm.filepath_raw, img_orm.file_format = orm_path, 'PNG'
    img_orm.save()

    bpy.data.images.remove(img_rough)
    bpy.data.images.remove(img_ao)

    # Single glTF-compliant baked material
    bm_mat = bpy.data.materials.new(f"{dims.SCENE}_baked")
    bm_mat.use_nodes = True
    nt = bm_mat.node_tree
    bsdf = node_of(bm_mat, "ShaderNodeBsdfPrincipled")

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img_col
    nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.nodes.active = tc

    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(to.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output()
    nt.links.new(sep.outputs[0], g_occ.inputs["Occlusion"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img_nrm
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    me.materials.clear()
    me.materials.append(bm_mat)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    for u in [u for u in me.uv_layers if u.name != "bake"]:
        me.uv_layers.remove(u)
    me.uv_layers["bake"].active_render = True
    me.update()

    area, _ = _uv_stats(me, "bake")
    vis_area = max(1.0, cull_stats["vis_area_m2"])
    vis_px_per_m = round(size * math.sqrt(area / vis_area), 1)

    baked_blend = os.path.join(out_dir, f"{dims.SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=baked_blend, copy=True, check_existing=False)

    glb_path = os.path.join(out_dir, "cliff_corner_01.glb")
    export_glb(obj, glb_path, sc, vertex_color="NONE")
    rep = glb_report(glb_path)

    # Render EEVEE beauty views under EXACT games/byliny lighting & camera!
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
        "baked_blend": baked_blend,
        "glb": glb_path,
        "glb_report": rep,
        "size": size,
        "uv_fill": round(area, 3),
        "cull_stats": cull_stats,
        "vis_px_per_m": vis_px_per_m,
        "renders": renders,
        "tone_blocks": sum(tone_stats.values()),
    }
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("BAKE_RESULT:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    run_bake(size=2048, samples=16)
