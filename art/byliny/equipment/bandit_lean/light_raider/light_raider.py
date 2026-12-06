"""Master build, calibration, spring-motion check, and live-Blender assembly script
for the lean bandit Light Raider modular outfit (head, upper, portki, lapti).

Run in live Blender (after loading BM helpers) OR standalone via blender --background:
  exec(open(r"c:\projects\kuznya-mirov\art\byliny\equipment\bandit_lean\light_raider\light_raider.py", encoding="utf-8").read())
  result = build("parts")
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\equipment\bandit_lean\light_raider"
BM_SCRIPTS = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
for p in (ASSET, os.path.join(ASSET, "parts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import importlib
import dims
import body_fit as bf
import head as p_head
import upper as p_upper
import portki as p_portki
import lapti as p_lapti

for m in (dims, bf, p_head, p_upper, p_portki, p_lapti):
    importlib.reload(m)

WORK_DIR = os.path.join(ASSET, "work")
REVIEW_DIR = os.path.join(ASSET, "review")


def _ensure_scene(name):
    sc = bpy.data.scenes.get(name)
    if sc is None:
        sc = bpy.data.scenes.new(name)
    return sc


def _clear_scene_collections(sc):
    for o in list(sc.objects):
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Armature):
                bpy.data.armatures.remove(data)
            elif isinstance(data, bpy.types.Camera):
                bpy.data.cameras.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)


def _import_base_bandit(sc):
    prev_sc = bpy.context.window.scene if bpy.context.window else None
    if bpy.context.window:
        bpy.context.window.scene = sc
    bpy.ops.import_scene.gltf(filepath=dims.BASE_GLB)
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    body = next(o for o in sc.objects if o.type == "MESH" and o.parent == arm)
    arm.name = "BLR_Armature"
    body.name = "BLR_Body_Base"
    # Move body + armature into a dedicated base collection
    base_col = bf.ensure_collection(sc, f"{dims.SCENE}_BASE")
    for o in (arm, body):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        base_col.objects.link(o)
    bf.reset_armature_rest(arm)
    # Add dynamic spring-bone chains (dyn_band_L/R, dyn_belt_tail, dyn_hem_F/B/L/R, dyn_pouch, dyn_sheath)
    dyn_bones = bf.add_dynamic_bones(arm, dims.DYN_CHAINS, sc)
    if bpy.context.window and prev_sc is not None:
        bpy.context.window.scene = prev_sc
    return arm, body, dyn_bones


def _mesh_report(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bm.free()
    unweighted = sum(1 for v in obj.data.vertices if not v.groups)
    dyn_v = sum(
        1 for v in obj.data.vertices
        if any(obj.vertex_groups[g.group].name.startswith("dyn_") and g.weight > 0.01 for g in v.groups)
    )
    return {
        "verts": len(obj.data.vertices),
        "tris": tris,
        "non_manifold_edges": non_manifold,
        "loose_verts": loose,
        "unweighted_verts": unweighted,
        "dyn_weighted_verts": dyn_v,
        "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
    }


def _apply_body_hide_mask(body_obj):
    hidden_mats = set()
    for regs in dims.HIDE_MAP.values():
        hidden_mats.update(regs)
    vg = body_obj.vertex_groups.get("_preview_visible") or body_obj.vertex_groups.new(name="_preview_visible")
    vis = set()
    for p in body_obj.data.polygons:
        m = body_obj.data.materials[p.material_index] if p.material_index < len(body_obj.data.materials) else None
        base_m = m.name.split(".")[0] if m is not None else ""
        if not base_m or base_m not in hidden_mats:
            for vi in p.vertices:
                vis.add(vi)
    vg.add(list(vis), 1.0, "REPLACE")
    mod = next((m for m in body_obj.modifiers if m.name == "HideCovered"), None)
    if mod is None:
        mod = body_obj.modifiers.new("HideCovered", "MASK")
    mod.vertex_group = vg.name
    mod.threshold = 0.5
    return mod, vg


def _setup_lighting(sc):
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.eevee.taa_samples = 8
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.get(f"{dims.SCENE}_World") or bpy.data.worlds.new(f"{dims.SCENE}_World")
    sc.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.48, 0.54, 0.55, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    lcol = bf.ensure_collection(sc, f"{dims.SCENE}_LIGHT")
    bf.clear_collection(lcol)
    sun_d = bpy.data.lights.new(f"{dims.SCENE}_Sun", type="SUN")
    sun_d.energy = 3.1
    sun_d.color = (1.0, 0.90, 0.74)
    sun_o = bpy.data.objects.new(f"{dims.SCENE}_Sun", sun_d)
    lcol.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(56), 0.0, math.radians(-38)), "XYZ")

    fill_d = bpy.data.lights.new(f"{dims.SCENE}_Fill", type="SUN")
    fill_d.energy = 0.95
    fill_d.color = (0.76, 0.86, 0.95)
    fill_o = bpy.data.objects.new(f"{dims.SCENE}_Fill", fill_d)
    lcol.objects.link(fill_o)
    fill_o.rotation_euler = Euler((math.radians(65), 0.0, math.radians(145)), "XYZ")


def render_geometry_check(sc, arm, body, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    _setup_lighting(sc)
    cam_d = bpy.data.cameras.new(f"{dims.SCENE}_CheckCam")
    cam_o = bpy.data.objects.new(f"{dims.SCENE}_CheckCam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.resolution_x = 800
    sc.render.resolution_y = 800

    mod, vg = _apply_body_hide_mask(body)

    def aim(loc, tgt, ortho=None):
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        if ortho is not None:
            cam_d.type = "ORTHO"
            cam_d.ortho_scale = ortho
        else:
            cam_d.type = "PERSP"
            cam_d.lens = 55.0

    # 1. Rest T-pose check views
    bf.reset_armature_rest(arm)
    for fname, loc, tgt, ortho in (
        ("geo_front.png", (0.0, -3.5, 0.88), (0.0, 0.0, 0.88), 2.02),
        ("geo_right.png", (3.5, 0.0, 0.88), (0.0, 0.0, 0.88), 2.02),
        ("geo_back.png", (0.0, 3.5, 0.88), (0.0, 0.0, 0.88), 2.02),
        ("geo_3q_front.png", (1.45, -2.35, 1.32), (0.0, 0.0, 0.88), None),
        ("geo_3q_back.png", (-1.45, 2.35, 1.32), (0.0, 0.0, 0.88), None),
        ("geo_head_back.png", (-0.45, 0.95, 1.58), (0.0, 0.05, 1.54), None),
    ):
        aim(loc, tgt, ortho)
        sc.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True, scene=sc.name)

    # 2. Simulate spring bones on Ходьба and Бег, render run-motion frames to verify ribbon/hem motion!
    sim_walk = bf.simulate_spring_bones_on_action(sc, arm, "Ходьба", dims.DYN_CHAINS)
    sim_run = bf.simulate_spring_bones_on_action(sc, arm, "Бег", dims.DYN_CHAINS)

    act_run = bpy.data.actions.get("Бег")
    if act_run:
        arm.animation_data.action = act_run
        f0, f1 = int(act_run.frame_range[0]), int(act_run.frame_range[1])
        for frac, fname, loc, tgt in (
            (0.20, "geo_run_3q_a.png", (1.6, -2.3, 1.28), (0.0, 0.0, 0.88)),
            (0.65, "geo_run_3q_b.png", (-1.55, 2.25, 1.32), (0.0, 0.0, 0.90)),
        ):
            sc.frame_set(int(round(f0 + (f1 - f0) * frac)))
            bpy.context.view_layer.update()
            aim(loc, tgt, None)
            sc.render.filepath = os.path.join(out_dir, fname)
            bpy.ops.render.render(write_still=True, scene=sc.name)

    bf.reset_armature_rest(arm)
    body.modifiers.remove(mod)
    body.vertex_groups.remove(vg)
    bpy.data.objects.remove(cam_o, do_unlink=True)
    return {"walk_sim": sim_walk, "run_sim": sim_run}


def build(stage="parts"):
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(REVIEW_DIR, exist_ok=True)

    sc = _ensure_scene(dims.SCENE)
    prev_sc = bpy.context.window.scene if bpy.context.window else None
    if bpy.context.window:
        bpy.context.window.scene = sc

    _clear_scene_collections(sc)
    arm, body, dyn_bones = _import_base_bandit(sc)

    col_head = bf.ensure_collection(sc, f"{dims.SCENE}_part_head")
    col_upper = bf.ensure_collection(sc, f"{dims.SCENE}_part_upper")
    col_portki = bf.ensure_collection(sc, f"{dims.SCENE}_part_portki")
    col_lapti = bf.ensure_collection(sc, f"{dims.SCENE}_part_lapti")

    o_head = p_head.build(sc, col_head, body, arm)
    o_upper = p_upper.build(sc, col_upper, body, arm)
    o_portki = p_portki.build(sc, col_portki, body, arm)
    o_lapti = p_lapti.build(sc, col_lapti, body, arm)

    garments = {
        "head": o_head,
        "upper": o_upper,
        "portki": o_portki,
        "lapti": o_lapti,
    }
    mesh_rep = {k: _mesh_report(o) for k, o in garments.items()}
    total_tris = sum(v["tris"] for v in mesh_rep.values())

    sim_rep = render_geometry_check(sc, arm, body, os.path.join(WORK_DIR, "geo_check"))

    # Register orthographic reference planes in <SCENE>_REF for materials_pass / blender-reviewer
    if "add_ref_view" in globals():
        ref_dir = os.path.join(ASSET, "ref")
        add_ref_view(sc, f"{dims.SCENE}_ref_front", os.path.join(ref_dir, "front.png"), "front", real=1.755)
        add_ref_view(sc, f"{dims.SCENE}_ref_right", os.path.join(ref_dir, "right.png"), "right", real=1.755, detail_only=True)
        add_ref_view(sc, f"{dims.SCENE}_ref_back", os.path.join(ref_dir, "back.png"), "back", real=1.755, detail_only=True)

    for act in bpy.data.actions:
        if act.name in ("Ходьба", "Бег"):
            act.use_fake_user = True

    # Save calib.blend with clean rest-pose garments + rigged armature (and simulated actions embedded!)
    calib_path = os.path.join(WORK_DIR, "calib.blend")
    bpy.ops.wm.save_as_mainfile(filepath=calib_path, copy=True)

    if bpy.context.window and prev_sc is not None:
        bpy.context.window.scene = prev_sc

    return {
        "scene": sc.name,
        "calib": calib_path,
        "dyn_bones_count": len(dyn_bones),
        "dyn_bones": dyn_bones,
        "total_tris": total_tris,
        "budget_tris": dims.BUDGET_TRIS,
        "garments": mesh_rep,
        "spring_sim": sim_rep,
    }
