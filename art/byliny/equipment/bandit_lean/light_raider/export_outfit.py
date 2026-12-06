"""Bake each of the 4 skinned Light Raider garments individually (preserving exact Mixamo + dyn_*
skeleton & weights), export 4 game-ready GLB files, render final beauty & motion checks on the
lean bandit body, and save work/raider_baked_rigged.blend for live Blender playback!

Run:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup \
      art/byliny/equipment/bandit_lean/light_raider/work/calib.blend \
      --python art/byliny/equipment/bandit_lean/light_raider/export_outfit.py
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\equipment\bandit_lean\light_raider"
BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
for p in (ASSET, os.path.join(ASSET, "parts")):
    if p not in sys.path:
        sys.path.insert(0, p)

# Load bm helpers & dims globals so materials.py (SCENE, role_material, piece_uv, piece_tone) works identically
exec(open(os.path.join(BM, "bm.py"), encoding="utf-8").read(), globals())
load_dims(ASSET)

import dims
import body_fit as bf

WORK_DIR = os.path.join(ASSET, "work")
BAKE_DIR = os.path.join(WORK_DIR, "bake_garments")
REVIEW_DIR = os.path.join(ASSET, "review")

GARMENT_SPECS = [
    ("head",   "BLR_head",   512,  "bandit_lean_raider_head.glb"),
    ("upper",  "BLR_upper",  1024, "bandit_lean_raider_upper.glb"),
    ("portki", "BLR_portki", 1024, "bandit_lean_raider_portki.glb"),
    ("lapti",  "BLR_lapti",  1024, "bandit_lean_raider_lapti.glb"),
]


def _setup_cycles_cpu(sc, samples=16):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.render.bake.use_pass_direct = False
    sc.render.bake.use_pass_indirect = False
    sc.render.bake.use_pass_color = True
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True


def _add_temp_image_node(mat, img):
    nt = mat.node_tree
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = img
    node.name = "_BM_BAKE_TARGET"
    for n in nt.nodes:
        n.select = False
    node.select = True
    nt.nodes.active = node
    return node


def _remove_temp_image_nodes(mats):
    for m in mats:
        if not m or not m.use_nodes:
            continue
        for n in list(m.node_tree.nodes):
            if n.name.startswith("_BM_BAKE_TARGET"):
                m.node_tree.nodes.remove(n)


def _bake_one_channel(sc, obj, mats, img, bake_type, samples=16, normal_space="TANGENT"):
    sc.cycles.samples = samples
    nodes = [_add_temp_image_node(m, img) for m in mats if m and m.use_nodes]
    for o in sc.objects:
        o.select_set(o == obj)
    bpy.context.view_layer.objects.active = obj
    if bake_type == "NORMAL":
        bpy.ops.object.bake(type="NORMAL", normal_space=normal_space)
    else:
        bpy.ops.object.bake(type=bake_type)
    _remove_temp_image_nodes(mats)
    return np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)


def _bake_metallic_via_emit(sc, obj, mats, img):
    """Temporarily route Principled Metallic into Emission to bake exact metallic map cleanly."""
    saved = []
    for m in mats:
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
        bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
        if not out or not bsdf:
            continue
        old_links = [(l.from_socket, l.to_socket) for l in out.inputs["Surface"].links]
        emit = nt.nodes.new("ShaderNodeEmission")
        met_in = bsdf.inputs["Metallic"]
        if met_in.is_linked:
            src_sock = met_in.links[0].from_socket
            nt.links.new(src_sock, emit.inputs["Color"])
        else:
            v = met_in.default_value
            emit.inputs["Color"].default_value = (v, v, v, 1.0)
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        saved.append((nt, out, emit, old_links))

    px = _bake_one_channel(sc, obj, mats, img, "EMIT", samples=4)

    for nt, out, emit, old_links in saved:
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.nodes.remove(emit)
        for f_s, t_s in old_links:
            nt.links.new(f_s, t_s)
    return px


def _save_png(path, arr, is_data=False):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    im.colorspace_settings.is_data = is_data
    im.pixels.foreach_set(arr.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def _make_baked_pbr_material(name, col_path, nrm_path, orm_path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Color
    t_col = nt.nodes.new("ShaderNodeTexImage")
    im_col = bpy.data.images.load(col_path, check_existing=False)
    im_col.colorspace_settings.name = "sRGB"
    t_col.image = im_col
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])

    # Normal (OpenGL tangent space)
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    im_nrm = bpy.data.images.load(nrm_path, check_existing=False)
    im_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = im_nrm
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # ORM (R=AO -> glTF Material Output Occlusion, G=Roughness, B=Metallic)
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    im_orm = bpy.data.images.load(orm_path, check_existing=False)
    im_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = im_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Standard Blender glTF Material Output node group so exporter writes occlusionTexture!
    grp = bpy.data.node_groups.get("glTF Material Output")
    if grp is None:
        grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    ao_node = nt.nodes.new("ShaderNodeGroup")
    ao_node.node_tree = grp
    nt.links.new(sep.outputs["Red"], ao_node.inputs["Occlusion"])

    return m


def _bake_single_garment(sc, obj, size, out_prefix, all_garments):
    os.makedirs(os.path.dirname(out_prefix), exist_ok=True)
    # Hide everything except the 4 garments during AO bake (keep body hidden so inside doesn't black out cloth)
    hidden_prev = {}
    for o in sc.objects:
        hidden_prev[o.name] = o.hide_render
        if o.type == "MESH":
            o.hide_render = o not in all_garments

    # Temporarily disable Armature modifier so bake happens cleanly in rest T-pose
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    for m in arm_mods:
        m.show_viewport = False
        m.show_render = False

    # Create clean non-overlapping UV map "bake" while keeping "grain"/"UVMap" active_render for procedural shaders
    uvs = obj.data.uv_layers
    bake_uv = uvs.get("bake") or uvs.new(name="bake")
    uvs.active = bake_uv
    bake_uv.active = True
    for o in sc.objects:
        o.select_set(o == obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.005, area_weight=0.0, correct_aspect=True)
    try:
        bpy.ops.uv.pack_islands(margin=0.006, rotate=True)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")

    # Re-fetch UV layers after Edit mode (Blender invalidates RNA refs on mode switch!)
    uvs = obj.data.uv_layers
    uvs.active = uvs["bake"]
    uvs["bake"].active = True
    if "grain" in uvs:
        uvs["grain"].active_render = True
    elif "UVMap" in uvs:
        uvs["UVMap"].active_render = True

    mats = [m for m in obj.data.materials if m is not None]
    _setup_cycles_cpu(sc, samples=16)

    im_col = bpy.data.images.new("_tmp_col", size, size, alpha=False)
    im_col.colorspace_settings.name = "sRGB"
    im_dat = bpy.data.images.new("_tmp_dat", size, size, alpha=False)
    im_dat.colorspace_settings.name = "Non-Color"

    px_col = _bake_one_channel(sc, obj, mats, im_col, "DIFFUSE", samples=12)
    px_nrm = _bake_one_channel(sc, obj, mats, im_dat, "NORMAL", samples=8)
    px_rgh = _bake_one_channel(sc, obj, mats, im_dat, "ROUGHNESS", samples=8)
    px_ao = _bake_one_channel(sc, obj, mats, im_dat, "AO", samples=16)
    px_met = _bake_metallic_via_emit(sc, obj, mats, im_dat)

    # Pack ORM: R = AO (lifted slightly so creases stay rich, never pitch black), G = Roughness, B = Metallic
    px_orm = np.ones((size, size, 4), dtype=np.float32)
    px_orm[:, :, 0] = np.clip(0.18 + 0.82 * px_ao[:, :, 0], 0.0, 1.0)
    px_orm[:, :, 1] = np.clip(px_rgh[:, :, 0], 0.04, 1.0)
    px_orm[:, :, 2] = np.clip(px_met[:, :, 0], 0.0, 1.0)

    col_path = out_prefix + "_color.png"
    nrm_path = out_prefix + "_normal.png"
    orm_path = out_prefix + "_orm.png"
    _save_png(col_path, px_col, is_data=False)
    _save_png(nrm_path, px_nrm, is_data=True)
    _save_png(orm_path, px_orm, is_data=True)

    bpy.data.images.remove(im_col)
    bpy.data.images.remove(im_dat)

    # Replace materials with single clean baked PBR material and keep ONLY "bake" UV (no color attributes!)
    baked_mat = _make_baked_pbr_material(f"{obj.name}_baked", col_path, nrm_path, orm_path)
    obj.data.materials.clear()
    obj.data.materials.append(baked_mat)
    for uv in list(obj.data.uv_layers):
        if uv.name != "bake":
            obj.data.uv_layers.remove(uv)
    obj.data.uv_layers[0].name = "UVMap"
    obj.data.uv_layers[0].active = True
    obj.data.uv_layers[0].active_render = True
    # Remove any temporary vertex color attribute ("tone") so glTF exports cleanly without COLOR_0
    for ca in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(ca)

    # Triangulate cleanly for exact glTF MikkTSpace tangents
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Re-enable Armature & restore render visibility
    for m in arm_mods:
        m.show_viewport = True
        m.show_render = True
    for o in sc.objects:
        if o.name in hidden_prev:
            o.hide_render = hidden_prev[o.name]

    return {"size": size, "color": col_path, "normal": nrm_path, "orm": orm_path}


def _export_skinned_glb(sc, arm, garment_obj, garment_key, out_path):
    """Export one skinned garment GLB carrying ONLY Mixamo base bones + dynamic chains belonging to
    `garment_key` (so portki/lapti export pure 65 Mixamo bones, head exports Mixamo + dyn_band_*,
    upper exports Mixamo + dyn_belt/hem/pouch/sheath!)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Build a temporary trimmed armature copy with only this garment's needed dyn_* chains
    needed_dyn = {bn for cfg in dims.DYN_CHAINS.values() if cfg["garment"] == garment_key for bn in cfg["bones"]}
    arm_copy = arm.copy()
    arm_copy.data = arm.data.copy()
    arm_copy.name = arm.name + "_export"
    sc.collection.objects.link(arm_copy)
    for o in sc.objects:
        o.select_set(o == arm_copy)
    bpy.context.view_layer.objects.active = arm_copy
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_copy.data.edit_bones
    for b in list(eb):
        if b.name.startswith("dyn_") and b.name not in needed_dyn:
            eb.remove(b)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Point garment temporarily to trimmed armature for clean export, then restore original armature
    old_parent = garment_obj.parent
    old_mpi = garment_obj.matrix_parent_inverse.copy()
    arm_mod = next((m for m in garment_obj.modifiers if m.type == "ARMATURE"), None)
    garment_obj.parent = arm_copy
    garment_obj.matrix_parent_inverse = arm_copy.matrix_world.inverted()
    if arm_mod:
        arm_mod.object = arm_copy

    for o in sc.objects:
        o.select_set(o in (arm_copy, garment_obj))
    bpy.context.view_layer.objects.active = arm_copy
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        use_active_scene=True,
        export_format="GLB",
        export_yup=True,
        export_animations=False,
        export_skins=True,
        export_def_bones=False,
        export_tangents=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_vertex_color="NONE",
    )

    garment_obj.parent = old_parent
    garment_obj.matrix_parent_inverse = old_mpi
    if arm_mod:
        arm_mod.object = arm
    arm_data = arm_copy.data
    bpy.data.objects.remove(arm_copy, do_unlink=True)
    bpy.data.armatures.remove(arm_data)
    return glb_report(out_path)


def _render_final_showcase(sc, arm, body, garments, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.eevee.taa_samples = 8
    sc.view_settings.view_transform = "AgX"

    # Hide reference planes from renders
    ref_col = bpy.data.collections.get(f"{dims.SCENE}_REF")
    if ref_col:
        ref_col.hide_render = True
        ref_col.hide_viewport = True

    # Setup lighting matching games/byliny/game.json
    world = bpy.data.worlds.get(f"{dims.SCENE}_World") or bpy.data.worlds.new(f"{dims.SCENE}_World")
    sc.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.48, 0.56, 0.55, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    # Apply game hide-mask matching base material name before any Blender ".001" suffix!
    hidden_mats = set()
    for regs in dims.HIDE_MAP.values():
        hidden_mats.update(regs)
    vg_vis = body.vertex_groups.get("_preview_visible") or body.vertex_groups.new(name="_preview_visible")
    vis = set()
    for p in body.data.polygons:
        m = body.data.materials[p.material_index] if p.material_index < len(body.data.materials) else None
        base_m = m.name.split(".")[0] if m is not None else ""
        if not base_m or base_m not in hidden_mats:
            for vi in p.vertices:
                vis.add(vi)
    vg_vis.add(list(vis), 1.0, "REPLACE")
    mask_mod = next((m for m in body.modifiers if m.name == "HideCovered"), None)
    if mask_mod is None:
        mask_mod = body.modifiers.new("HideCovered", "MASK")
    mask_mod.vertex_group = vg_vis.name
    mask_mod.threshold = 0.5

    cam_d = bpy.data.cameras.new("FinalCam")
    cam_o = bpy.data.objects.new("FinalCam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.resolution_x = 1024
    sc.render.resolution_y = 1024

    def aim(loc, tgt, ortho=None, lens=55.0):
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        if ortho is not None:
            cam_d.type = "ORTHO"
            cam_d.ortho_scale = ortho
        else:
            cam_d.type = "PERSP"
            cam_d.lens = lens

    # 1. Rest T-pose beauty renders (front 3/4, back 3/4, close-up, game camera 55 deg)
    bf.reset_armature_rest(arm)
    saved_paths = {}
    for key, loc, tgt, ortho, lens in (
        ("beauty_front_3q", (1.45, -2.35, 1.32), (0.0, 0.0, 0.88), None, 55.0),
        ("beauty_back_3q",  (-1.45, 2.35, 1.32), (0.0, 0.0, 0.88), None, 55.0),
        ("beauty_closeup",  (0.45, -1.25, 1.32), (0.0, 0.0, 1.18), None, 65.0),
        ("beauty_game",     (0.0, -2.5, 3.57),   (0.0, 0.0, 0.86), 2.35, 50.0),
    ):
        aim(loc, tgt, ortho, lens)
        p = os.path.join(out_dir, f"{key}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        saved_paths[key] = p

    # 2. Motion renders with live simulated dynamic spring bones (Run & Walk)
    for act_name, frac, key, loc, tgt in (
        ("Бег",    0.20, "motion_run_front",  (1.55, -2.25, 1.28), (0.0, 0.0, 0.88)),
        ("Бег",    0.65, "motion_run_back",   (-1.45, 2.15, 1.34), (0.0, 0.0, 0.94)),
        ("Ходьба", 0.30, "motion_walk_side",  (2.15, -0.55, 1.22), (0.0, 0.0, 0.90)),
    ):
        act = bpy.data.actions.get(act_name)
        if act is None:
            continue
        if not arm.animation_data:
            arm.animation_data_create()
        arm.animation_data.action = act
        f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
        sc.frame_set(int(round(f0 + (f1 - f0) * frac)))
        bpy.context.view_layer.update()
        aim(loc, tgt, None, 55.0)
        p = os.path.join(out_dir, f"{key}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        saved_paths[key] = p

    # Leave the "Бег" action active in the saved inspection .blend so pressing Space in live Blender plays immediately!
    act_run = bpy.data.actions.get("Бег")
    if act_run:
        arm.animation_data.action = act_run
        sc.frame_start = int(act_run.frame_range[0])
        sc.frame_end = int(act_run.frame_range[1])
        sc.frame_set(sc.frame_start)
        bpy.context.view_layer.update()

    bpy.data.objects.remove(cam_o, do_unlink=True)
    return saved_paths


def main():
    sc = bpy.data.scenes[dims.SCENE]
    bpy.context.window.scene = sc

    arm = bpy.data.objects["BLR_Armature"]
    body = bpy.data.objects["BLR_Body_Base"]
    garment_objs = [bpy.data.objects[obj_name] for _, obj_name, _, _ in GARMENT_SPECS]
    garment_names = [o.name for o in garment_objs]

    # Reset rest pose before applying materials and baking
    bf.reset_armature_rest(arm)

    # Apply the artist-authored multi-layer Blender node materials (from materials.py)
    mat_path = os.path.join(ASSET, "materials.py")
    globals()["MODEL_NAMES"] = garment_names
    exec(compile(open(mat_path, encoding="utf-8").read(), mat_path, "exec"), globals())
    tone_rep = apply(sc, garment_names)

    # Bake & export each of the 4 modular skinned garments individually
    report = {"tone": tone_rep, "garments": {}}
    for key, obj_name, tex_sz, glb_name in GARMENT_SPECS:
        obj = bpy.data.objects[obj_name]
        bake_prefix = os.path.join(BAKE_DIR, key)
        bake_info = _bake_single_garment(sc, obj, tex_sz, bake_prefix, garment_objs)
        out_glb = os.path.join(dims.OUT_DIR, glb_name)
        glb_rep = _export_skinned_glb(sc, arm, obj, key, out_glb)
        report["garments"][key] = {
            "glb": out_glb,
            "bake": bake_info,
            "glb_report": glb_rep,
        }

    # Ensure Ходьба and Бег actions are present & preserved with fake user before spring simulation!
    if "Бег" not in bpy.data.actions or "Ходьба" not in bpy.data.actions:
        old_objs = set(sc.objects)
        bpy.ops.import_scene.gltf(filepath=dims.BASE_GLB)
        for o in list(sc.objects):
            if o not in old_objs:
                bpy.data.objects.remove(o, do_unlink=True)
    for act in bpy.data.actions:
        if act.name in ("Ходьба", "Бег"):
            act.use_fake_user = True

    # Re-run spring simulation onto Бег / Ходьба so inspection .blend has smooth playback ready
    report["sim_walk"] = bf.simulate_spring_bones_on_action(sc, arm, "Ходьба", dims.DYN_CHAINS)
    report["sim_run"] = bf.simulate_spring_bones_on_action(sc, arm, "Бег", dims.DYN_CHAINS)

    # Render final beauty & motion checks on the lean bandit body
    report["renders"] = _render_final_showcase(sc, arm, body, garment_objs, REVIEW_DIR)

    # Save baked & rigged blend file (with HideCovered active and Бег ready to play!)
    out_blend = os.path.join(WORK_DIR, "raider_baked_rigged.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    report["blend"] = out_blend
    print("EXPORT_OUTFIT_JSON " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
