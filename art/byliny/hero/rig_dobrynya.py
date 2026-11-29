"""Риг Добрыни и ходьба на стенд: скелет Tripo (имена Mixamo) сохраняется при экспорте,
клип Walk_Loop набора UAL переносится на него расчётом retarget_ual Орды.

Запускать Blender без окна: blender --background --factory-startup --python rig_dobrynya.py -- rig|walk|run.
rig — чистка меша с весами, рост 1.74, экспорт GLB со скином; walk — перенос ходьбы, экспорт с клипом,
проверка шва цикла и опоры стоп, рендеры сбоку; run — перенос бега (Jog_Fwd_Loop) вторым клипом
и повторный перенос ходьбы из UAL1 (импорт GLB сжимает её темп и рвёт шов), проверка обоих клипов.
Отчёт строкой RIG_JSON / WALK_JSON / RUN_JSON в stdout.
После rig|walk — node art/byliny/hero/fit_walk/hem.mjs games/byliny/models/dobrynya.glb (веса подола,
иначе штанины выходят сквозь кафтан в шаге). Бег в готовую модель прививается без переэкспорта ходьбы
и подола: node art/byliny/hero/merge_run_clip.mjs <текущая.glb> <run-сборка.glb> <выход.glb>,
затем fit_run_arms.py пересчитывает поправки бега.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "art", "horde", "3d"))
import build_dobrynya as bd
import retarget_ual

UAL1 = os.path.join(ROOT, "art", "horde", "3d", "anim-packs", "ual1",
                    "Universal Animation Library[Standard]", "Unity", "UAL1_Standard.fbx")
RENDER_DIR = bd.RENDER_DIR


def tail():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def clear():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)


def arms():
    return [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]


def apply_transform(objs, **flags):
    for o in bpy.context.scene.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(**flags)


def export_glb(objs, animations):
    for o in bpy.context.scene.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=bd.OUT, use_selection=True, export_format="GLB", export_yup=True,
        export_animations=animations, export_animation_mode="ACTIONS",
        export_force_sampling=True, export_optimize_animation_size=False,
        export_skins=True, export_def_bones=False, export_tangents=True,
        export_image_format="AUTO")


def rig():
    clear()
    bpy.ops.import_scene.fbx(filepath=bd.RAW)
    arm = arms()[0]
    mesh = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    weld = bd.weld_and_fill(mesh)
    factor = bd.HEIGHT / mesh.dimensions.z
    arm.scale = (factor, factor, factor)
    apply_transform([arm, mesh], scale=True)
    box = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
    lo = [min(p[i] for p in box) for i in range(3)]
    hi = [max(p[i] for p in box) for i in range(3)]
    arm.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
    apply_transform([arm, mesh], location=True)
    bones = arm.data.bones
    facing = arm.matrix_world.to_3x3() @ (bones["mixamorig:LeftToeBase"].head_local
                                          - bones["mixamorig:LeftFoot"].head_local)
    if facing.y > 0:
        arm.rotation_euler = (0.0, 0.0, math.pi)
        apply_transform([arm, mesh], rotation=True)
    bd.shrink_textures()
    export_glb([arm, mesh], False)
    weighted = sum(1 for v in mesh.data.vertices if v.groups)
    print("RIG_JSON " + json.dumps({
        "weld": weld, "bones": len(bones), "weighted_verts": weighted,
        "verts": len(mesh.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in mesh.data.polygons),
        "height": round(mesh.dimensions.z, 3),
        "facing_y": round(facing.y, 3),
    }))


def pose_bone_world(arm, name):
    return arm.matrix_world @ arm.pose.bones[name].matrix


def walk():
    clear()
    bpy.ops.import_scene.gltf(filepath=bd.OUT)
    tgt = next(a for a in arms() if "mixamorig:Hips" in a.data.bones)
    bpy.ops.import_scene.fbx(filepath=UAL1)
    src = next(a for a in arms() if "pelvis" in a.data.bones)
    clip = next(a.name for a in bpy.data.actions if a.name.endswith("Walk_Loop"))
    action, start, end = retarget_ual.retarget(src, tgt, clip, "Ходьба")
    bpy.context.scene.render.fps = 30
    for o in list(bpy.context.scene.objects):
        if o not in (tgt, next(m for m in bpy.context.scene.objects
                               if m.type == "MESH" and m.parent == tgt)):
            bpy.data.objects.remove(o, do_unlink=True)
    for act in list(bpy.data.actions):
        if act != action:
            bpy.data.actions.remove(act)
    export_glb([tgt, tgt.children[0]], True)
    check("Ходьба", "walk")


def run():
    clear()
    bpy.ops.import_scene.gltf(filepath=bd.OUT)
    tgt = next(a for a in arms() if "mixamorig:Hips" in a.data.bones)
    bpy.ops.import_scene.fbx(filepath=UAL1)
    src = next(a for a in arms() if "pelvis" in a.data.bones)
    # Импорт GLB кладёт секунды клипа на сетку 24 fps, и повторный экспорт с force sampling
    # сжимает темп ходьбы и рвёт шов петли; поэтому ходьба переносится из UAL1 заново.
    for act in list(bpy.data.actions):
        if act.name in ("Ходьба", "Бег"):
            bpy.data.actions.remove(act)
    walk_clip = next(a.name for a in bpy.data.actions if a.name.endswith("Walk_Loop"))
    retarget_ual.retarget(src, tgt, walk_clip, "Ходьба")
    clip = next(a.name for a in bpy.data.actions if a.name.endswith("Jog_Fwd_Loop"))
    action, start, end = retarget_ual.retarget(src, tgt, clip, "Бег")
    bpy.context.scene.render.fps = 30
    mesh = next(m for m in bpy.context.scene.objects if m.type == "MESH" and m.parent == tgt)
    for o in list(bpy.context.scene.objects):
        if o not in (tgt, mesh):
            bpy.data.objects.remove(o, do_unlink=True)
    for act in list(bpy.data.actions):
        if act.name not in ("Ходьба", "Бег"):
            bpy.data.actions.remove(act)
    export_glb([tgt, mesh], True)
    check("Ходьба", "walk")
    check("Бег", "run")


def check(action_name, prefix):
    clear()
    bpy.ops.import_scene.gltf(filepath=bd.OUT)
    arm = arms()[0]
    act = bpy.data.actions[action_name]
    arm.animation_data.action = act
    deps = bpy.context.evaluated_depsgraph_get()
    feet = {"left": [], "right": []}
    hips_z = []
    seam = {}
    first, last = {}, {}
    for frame in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        bpy.context.scene.frame_set(frame)
        deps.update()
        ev = arm.evaluated_get(deps)
        for side, bone in (("left", "mixamorig:LeftFoot"), ("right", "mixamorig:RightFoot")):
            feet[side].append(round((ev.matrix_world @ ev.pose.bones[bone].matrix).translation.z, 4))
        hips_z.append(round((ev.matrix_world @ ev.pose.bones["mixamorig:Hips"].matrix).translation.z, 4))
        for pb in ev.pose.bones:
            q = pb.matrix.to_quaternion()
            if frame == int(act.frame_range[0]):
                first[pb.name] = q
            last[pb.name] = q
    for name, q in first.items():
        seam[name] = round(math.degrees(q.rotation_difference(last[name]).angle), 2)
    report = {
        "frames": int(act.frame_range[1] - act.frame_range[0]) + 1,
        "seconds": round((act.frame_range[1] - act.frame_range[0]) / 30, 3),
        "foot_z": {side: {"min": min(z), "max": max(z)} for side, z in feet.items()},
        "hips_z": {"min": min(hips_z), "max": max(hips_z)},
        "seam_gap_deg_max": max(seam.values()),
        "seam_worst": max(seam, key=seam.get),
    }
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.light = "STUDIO"
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    cam = bpy.data.cameras.new("check")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.1
    eye = bpy.data.objects.new("check", cam)
    scene.collection.objects.link(eye)
    scene.camera = eye
    n = int(act.frame_range[1] - act.frame_range[0])
    for i, phase in enumerate((0.0, 0.25, 0.5, 0.75)):
        bpy.context.scene.frame_set(int(act.frame_range[0]) + round(n * phase))
        eye.location = (4.0, 0.0, 0.95)
        eye.rotation_euler = (math.pi / 2, 0.0, math.pi / 2)
        scene.render.filepath = os.path.join(RENDER_DIR, f"{prefix}_side_{i}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(eye, do_unlink=True)
    print(prefix.upper() + "_JSON " + json.dumps(report))


stage = tail()[0] if tail() else "rig"
if stage == "rig":
    rig()
elif stage == "walk":
    walk()
elif stage == "run":
    run()
else:
    raise SystemExit("unknown stage: " + stage)