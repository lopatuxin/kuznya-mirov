"""Подготовка базовой 3D-модели врага из Tripo FBX для «За Калиновым мостом»:
сварка дублей и заделка дыр (с сохранением всех островов вроде глаз и ног),
приведение к заданному росту, опора в Z=0, разворот лицом в -Y, сжатие текстур до 2048,
перенос клипов Walk_Loop («Ходьба») и Jog_Fwd_Loop («Бег») из UAL1 при 30 fps и экспорт GLB.

Запуск:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup --python art/byliny/enemies/build_enemy.py -- --fbx <вход.fbx> --out <выход.glb> --height 1.68
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "art", "horde", "3d"))
import retarget_ual  # noqa: E402

UAL1 = os.path.join(
    ROOT,
    "art",
    "horde",
    "3d",
    "anim-packs",
    "ual1",
    "Universal Animation Library[Standard]",
    "Unity",
    "UAL1_Standard.fbx",
)
TEXTURE_SIZE = 2048


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {}
    i = 0
    while i < len(argv):
        if argv[i] in ("--fbx", "--out", "--height") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            raise SystemExit(f"unknown argument: {argv[i]}")
    if "fbx" not in opts or "out" not in opts or "height" not in opts:
        raise SystemExit("usage: build_enemy.py -- --fbx <in.fbx> --out <out.glb> --height <m>")
    return opts["fbx"], opts["out"], float(opts["height"])


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)


def apply_transform(objs, **flags):
    for o in bpy.context.scene.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(**flags)


def weld_and_fill(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=max(obj.dimensions) * 1e-6)
    uv = bm.loops.layers.uv.active
    vert_uv = {}
    if uv:
        for f in bm.faces:
            for l in f.loops:
                vert_uv.setdefault(l.vert.index, l[uv].uv.copy())
    old_faces = set(bm.faces)
    holes = sum(e.is_boundary for e in bm.edges)
    boundary = [e for e in bm.edges if e.is_boundary]
    if boundary:
        bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-6)
    left = sum(e.is_boundary for e in bm.edges)
    if left:
        bmesh.ops.triangle_fill(bm, edges=[e for e in bm.edges if e.is_boundary], use_beauty=True)
        left = sum(e.is_boundary for e in bm.edges)
    if left:
        boundary = [e for e in bm.edges if e.is_boundary]
        geom = boundary + list({v for e in boundary for v in e.verts})
        bmesh.ops.contextual_create(bm, geom=geom)
        left = sum(e.is_boundary for e in bm.edges)
    seen_faces = {}
    for f in bm.faces[:]:
        key = frozenset(v.index for v in f.verts)
        if key in seen_faces:
            bm.faces.remove(f)
        else:
            seen_faces[key] = f
    if uv:
        for f in bm.faces:
            if f not in old_faces:
                for l in f.loops:
                    if l.vert.index in vert_uv:
                        l[uv].uv = vert_uv[l.vert.index]
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    deform = bm.verts.layers.deform.active
    for e in [e for e in bm.edges if len(e.link_faces) > 2]:
        fs = e.link_faces[:]
        same = max(fs[1:], key=lambda f: fs[0].normal.dot(f.normal))
        move = [f for f in fs if f is not fs[0] and f is not same]
        new = [bm.verts.new(v.co) for v in e.verts]
        if deform:
            for src, dst in zip(e.verts, new):
                for key, weight in src[deform].items():
                    dst[deform][key] = weight
        idx = {v: i for i, v in enumerate(e.verts)}
        for f in move:
            verts = [new[idx[l.vert]] if l.vert in idx else l.vert for l in f.loops]
            uvs = [l[uv].uv.copy() for l in f.loops] if uv else []
            nf = bm.faces.new(verts)
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for l, u in zip(nf.loops, uvs):
                l[uv].uv = u + Vector((0.0005, 0.0005))
            bm.faces.remove(f)
    non_manifold = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    return {
        "holes_before_fill": holes,
        "boundary_after_fill": left,
        "non_manifold_after_fill": non_manifold,
    }


def shrink_textures():
    shrunk = []
    for image in bpy.data.images:
        w, h = image.size[0], image.size[1]
        if w > TEXTURE_SIZE or h > TEXTURE_SIZE:
            nw = min(w, TEXTURE_SIZE)
            nh = min(h, TEXTURE_SIZE)
            image.scale(nw, nh)
            shrunk.append({"name": image.name, "from": [w, h], "to": [nw, nh]})
    return shrunk


def measure_clip(arm, action_name):
    act = bpy.data.actions[action_name]
    arm.animation_data.action = act
    deps = bpy.context.evaluated_depsgraph_get()
    feet = {"left": [], "right": []}
    hips_z = []
    first, last = {}, {}
    f0 = int(act.frame_range[0])
    f1 = int(act.frame_range[1])
    for frame in range(f0, f1 + 1):
        bpy.context.scene.frame_set(frame)
        deps.update()
        ev = arm.evaluated_get(deps)
        for side, bone in (("left", "mixamorig:LeftFoot"), ("right", "mixamorig:RightFoot")):
            feet[side].append(round((ev.matrix_world @ ev.pose.bones[bone].matrix).translation.z, 4))
        hips_z.append(round((ev.matrix_world @ ev.pose.bones["mixamorig:Hips"].matrix).translation.z, 4))
        for pb in ev.pose.bones:
            q = pb.matrix.to_quaternion()
            if frame == f0:
                first[pb.name] = q
            last[pb.name] = q
    seam = {name: round(math.degrees(q.rotation_difference(last[name]).angle), 2) for name, q in first.items()}
    return {
        "frames": f1 - f0 + 1,
        "seconds": round((f1 - f0) / 30.0, 3),
        "foot_z": {side: {"min": min(z), "max": max(z)} for side, z in feet.items()},
        "hips_z": {"min": min(hips_z), "max": max(hips_z)},
        "seam_gap_deg_max": max(seam.values()),
        "seam_worst": max(seam, key=seam.get),
    }


def main():
    fbx_path, out_path, height = parse_args()
    clear()
    bpy.context.scene.render.fps = 30

    bpy.ops.import_scene.fbx(filepath=fbx_path)
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not arms or not meshes:
        raise RuntimeError("В FBX нет арматуры или меша")
    tgt = arms[0]
    if len(meshes) > 1:
        for o in bpy.context.scene.objects:
            o.select_set(o in meshes)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        mesh = bpy.context.view_layer.objects.active
    else:
        mesh = meshes[0]

    weld = weld_and_fill(mesh)

    box0 = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
    cur_h = max(p.z for p in box0) - min(p.z for p in box0)
    factor = height / cur_h
    tgt.scale = (factor, factor, factor)
    apply_transform([tgt, mesh], scale=True)

    box = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
    lo = [min(p[i] for p in box) for i in range(3)]
    hi = [max(p[i] for p in box) for i in range(3)]
    tgt.location = (-(lo[0] + hi[0]) / 2.0, -(lo[1] + hi[1]) / 2.0, -lo[2])
    apply_transform([tgt, mesh], location=True)

    bones = tgt.data.bones
    facing = tgt.matrix_world.to_3x3() @ (
        bones["mixamorig:LeftToeBase"].head_local - bones["mixamorig:LeftFoot"].head_local
    )
    rotated = False
    if facing.y > 0:
        tgt.rotation_euler = (0.0, 0.0, math.pi)
        apply_transform([tgt, mesh], rotation=True)
        rotated = True

    shrunk = shrink_textures()

    # Retarget Walk_Loop -> Ходьба and Jog_Fwd_Loop -> Бег from UAL1
    bpy.ops.import_scene.fbx(filepath=UAL1)
    src = next(a for a in bpy.context.scene.objects if a.type == "ARMATURE" and "pelvis" in a.data.bones)
    walk_clip = next(a.name for a in bpy.data.actions if a.name.endswith("Walk_Loop"))
    run_clip = next(a.name for a in bpy.data.actions if a.name.endswith("Jog_Fwd_Loop"))
    retarget_ual.retarget(src, tgt, walk_clip, "Ходьба")
    retarget_ual.retarget(src, tgt, run_clip, "Бег")

    for o in list(bpy.context.scene.objects):
        if o not in (tgt, mesh):
            bpy.data.objects.remove(o, do_unlink=True)
    for act in list(bpy.data.actions):
        if act.name not in ("Ходьба", "Бег"):
            bpy.data.actions.remove(act)

    bpy.context.scene.render.fps = 30
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o in (tgt, mesh))
    bpy.context.view_layer.objects.active = tgt
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_optimize_animation_size=False,
        export_skins=True,
        export_def_bones=False,
        export_tangents=True,
        export_image_format="AUTO",
    )

    walk_m = measure_clip(tgt, "Ходьба")
    run_m = measure_clip(tgt, "Бег")
    weighted = sum(1 for v in mesh.data.vertices if v.groups)
    print(
        "BUILD_JSON "
        + json.dumps(
            {
                "out": out_path,
                "height": round(mesh.dimensions.z, 3),
                "width": round(mesh.dimensions.x, 3),
                "depth": round(mesh.dimensions.y, 3),
                "rotated_180": rotated,
                "verts": len(mesh.data.vertices),
                "weighted_verts": weighted,
                "tris": sum(len(p.vertices) - 2 for p in mesh.data.polygons),
                "bones": len(tgt.data.bones),
                "weld": weld,
                "shrunk_textures": shrunk,
                "walk": walk_m,
                "run": run_m,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
