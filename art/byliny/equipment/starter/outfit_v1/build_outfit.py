"""Master build, bake, preview-render, and 3-GLB export script for Dobrynya's starter outfit
(kosovorotka, portki, lapti) fitted directly to `games/byliny/models/dobrynya_base.glb`.

Outputs:
  - games/byliny/models/kosovorotka.glb
  - games/byliny/models/portki.glb
  - games/byliny/models/lapti.glb
  - art/byliny/equipment/starter/outfit_v1/work/outfit_baked.blend (for live Blender inspection!)
  - art/byliny/equipment/starter/outfit_v1/review/*.png (front/side/back/3q/game + walk/run pose checks!)

Run (background bake & export):
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup \
      --python art/byliny/equipment/starter/outfit_v1/build_outfit.py
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
PARTS_DIR = os.path.join(HERE, "parts")
if PARTS_DIR not in sys.path:
    sys.path.insert(0, PARTS_DIR)

import dims
import body_fit as bf
import materials as mat_mod
import kosovorotka as p_koso
import portki as p_portki
import lapti as p_lapti

WORK_DIR = os.path.join(HERE, "work")
BAKE_DIR = os.path.join(WORK_DIR, "bake")
REVIEW_DIR = os.path.join(HERE, "review")


def _clear_all():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def _import_dobrynya():
    bpy.ops.import_scene.gltf(filepath=dims.BASE_GLB)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm)
    # Reset armature strictly to rest T-pose before measuring & fitting!
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()
    return arm, body


def _mesh_quality(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    loose_v = sum(1 for v in bm.verts if not v.link_edges)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bm.free()
    unweighted = sum(1 for v in obj.data.vertices if not v.groups)
    return {
        "verts": len(obj.data.vertices),
        "tris": tris,
        "non_manifold_edges": non_manifold,
        "loose_verts": loose_v,
        "unweighted_verts": unweighted,
        "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
    }


def _export_garment_glb(scene, arm, garment_obj, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Triangulate cleanly before export so glTF writes exact MikkTSpace tangents for normal maps!
    bm = bmesh.new()
    bm.from_mesh(garment_obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(garment_obj.data)
    bm.free()
    garment_obj.data.update()

    for o in scene.objects:
        o.select_set(o in (arm, garment_obj))
    bpy.context.view_layer.objects.active = arm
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


def _setup_preview_lighting(scene):
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("OutfitPreviewWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.45, 0.50, 0.52, 1.0)
    bg.inputs["Strength"].default_value = 0.75

    sun_data = bpy.data.lights.new("PreviewSun", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.92, 0.78)
    sun_obj = bpy.data.objects.new("PreviewSun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(52), 0.0, math.radians(-38)), "XYZ")

    fill_data = bpy.data.lights.new("FillLight", type="SUN")
    fill_data.energy = 0.9
    fill_data.color = (0.76, 0.86, 0.96)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = Euler((math.radians(65), 0.0, math.radians(145)), "XYZ")


def _render_views(scene, arm, body, garments, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    _setup_preview_lighting(scene)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900

    # Hide body regions covered by all 3 garments so preview matches exact Phase 67 engine rendering!
    hidden_mats = set(dims.HIDE_MAP["kosovorotka"] + dims.HIDE_MAP["portki"] + dims.HIDE_MAP["lapti"])
    # Temporarily assign transparent-or-masked visibility? Simplest for preview: duplicate body without hidden faces
    body_preview_bm = bmesh.new()
    body_preview_bm.from_mesh(body.data)
    to_del = []
    for f in body_preview_bm.faces:
        mat = body.data.materials[f.material_index] if f.material_index < len(body.data.materials) else None
        if mat is not None and mat.name in hidden_mats:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(body_preview_bm, geom=to_del, context="FACES")
    body_preview_mesh = bpy.data.meshes.new("BodyVisiblePreview")
    body_preview_bm.to_mesh(body_preview_mesh)
    body_preview_bm.free()
    for m in body.data.materials:
        body_preview_mesh.materials.append(m)
    body_preview = bpy.data.objects.new("BodyVisiblePreview", body_preview_mesh)
    scene.collection.objects.link(body_preview)
    for vg in body.vertex_groups:
        body_preview.vertex_groups.new(name=vg.name)
    # Copy weights by matching vertex positions? Better: keep original body for pose checks, hide via mask!
    bpy.data.objects.remove(body_preview, do_unlink=True)
    bpy.data.meshes.remove(body_preview_mesh)

    # Actually: Blender's MASK modifier hides vertices cleanly in render while keeping armature active!
    vg_vis = body.vertex_groups.new(name="_preview_visible")
    hidden_v_indices = set()
    visible_v_indices = set()
    for p in body.data.polygons:
        mat = body.data.materials[p.material_index] if p.material_index < len(body.data.materials) else None
        is_hid = mat is not None and mat.name in hidden_mats
        for vi in p.vertices:
            if is_hid:
                hidden_v_indices.add(vi)
            else:
                visible_v_indices.add(vi)
    # Vertices strictly belonging to visible regions (or seam boundary) stay visible
    vg_vis.add(list(visible_v_indices), 1.0, "REPLACE")
    mask_mod = body.modifiers.new("HideCovered", "MASK")
    mask_mod.vertex_group = vg_vis.name
    mask_mod.threshold = 0.5

    def aim_cam(loc, target, ortho_scale=None):
        cam_obj.location = Vector(loc)
        direction = Vector(target) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        if ortho_scale is not None:
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = ortho_scale
        else:
            cam_data.type = "PERSP"
            cam_data.lens = 55.0

    # 1. Rest T-pose orthos + 3/4 beauty + game camera angle
    views = [
        ("tpose_front.png", (0.0, -3.5, 0.87), (0.0, 0.0, 0.87), 2.05),
        ("tpose_side.png", (3.5, 0.0, 0.87), (0.0, 0.0, 0.87), 2.05),
        ("tpose_back.png", (0.0, 3.5, 0.87), (0.0, 0.0, 0.87), 2.05),
        ("beauty_front_3q.png", (1.6, -2.5, 1.35), (0.0, 0.0, 0.88), None),
        ("beauty_back_3q.png", (-1.6, 2.5, 1.35), (0.0, 0.0, 0.88), None),
        ("closeup_torso.png", (0.55, -1.35, 1.18), (0.0, 0.0, 1.08), None),
        ("closeup_feet.png", (0.65, -1.25, 0.45), (0.0, 0.0, 0.22), None),
        ("closeup_heels_back.png", (-0.95, 0.85, 0.35), (0.0, 0.02, 0.14), None),
        ("game_angle.png", (0.0, -2.8, 4.0), (0.0, 0.0, 0.85), 2.3),
    ]
    for fname, loc, tgt, ortho in views:
        aim_cam(loc, tgt, ortho)
        scene.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)

    # 2. Animated pose checks (Walk mid-stride, Run peak stride, Idle + head-turn & heel closeups!)
    for act_name, frac, fname, cam_loc, cam_tgt in (
        ("Ходьба", 0.25, "pose_walk_3q.png", (1.6, -2.5, 1.35), (0.0, 0.0, 0.88)),
        ("Ходьба", 0.25, "pose_walk_feet.png", (0.95, -0.85, 0.32), (0.0, 0.0, 0.16)),
        ("Бег", 0.25, "pose_run_3q.png", (1.6, -2.5, 1.35), (0.0, 0.0, 0.88)),
        ("Покой", 0.50, "pose_idle_3q.png", (1.6, -2.5, 1.35), (0.0, 0.0, 0.88)),
        ("Покой", 0.50, "pose_idle_feet.png", (-0.65, -1.05, 0.30), (0.0, 0.0, 0.14)),
        ("Покой", 0.38, "pose_idle_head_left.png", (0.35, -1.05, 1.55), (0.0, 0.0, 1.44)),
        ("Покой", 0.62, "pose_idle_head_right.png", (0.35, -1.05, 1.55), (0.0, 0.0, 1.44)),
    ):
        act = bpy.data.actions.get(act_name)
        if act is None:
            continue
        if not arm.animation_data:
            arm.animation_data_create()
        arm.animation_data.action = act
        f0, f1 = act.frame_range
        scene.frame_set(int(round(f0 + (f1 - f0) * frac)))
        bpy.context.view_layer.update()
        aim_cam(cam_loc, cam_tgt, None)
        scene.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)

    # Reset back to clean T-pose and remove preview helpers before saving baked .blend
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    body.modifiers.remove(mask_mod)
    body.vertex_groups.remove(vg_vis)
    bpy.data.objects.remove(cam_obj, do_unlink=True)


def main():
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(BAKE_DIR, exist_ok=True)
    os.makedirs(REVIEW_DIR, exist_ok=True)

    _clear_all()
    scene = bpy.context.scene
    scene.name = dims.SCENE

    arm, body = _import_dobrynya()
    role_mats = mat_mod.build_role_materials(os.path.join(WORK_DIR, "proc_tex"))

    col = bf.ensure_collection(scene, "Outfit_Parts")
    koso = p_koso.build(scene, col, body, arm, role_mats["kosovorotka"])
    portki = p_portki.build(scene, col, body, arm, role_mats["portki"])
    lapti = p_lapti.build(scene, col, body, arm, role_mats["lapti"])

    garments = {
        "kosovorotka": koso,
        "portki": portki,
        "lapti": lapti,
    }

    report = {"garments": {}}
    for key, obj in garments.items():
        bake_info = mat_mod.bake_garment_in_place(scene, obj, BAKE_DIR, key, size=2048, samples=20)
        qual = _mesh_quality(obj)
        out_glb = os.path.join(dims.OUT_DIR, f"{key}.glb")
        _export_garment_glb(scene, arm, obj, out_glb)
        report["garments"][key] = {
            "glb": out_glb,
            "bake": bake_info,
            "mesh": qual,
        }

    _render_views(scene, arm, body, garments, REVIEW_DIR)

    # Save baked scene for live Blender inspection
    blend_path = os.path.join(WORK_DIR, "outfit_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    report["blend"] = blend_path
    print("OUTFIT_JSON " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
