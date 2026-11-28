"""Проверка и починка меша Добрыни, скачанного из Tripo: дыры, нормали, дубли, лишние полигоны.

Запускать Blender без окна: blender --background --factory-startup --python build_dobrynya.py -- analyze.
Отчёт печатается строкой REPORT_JSON в stdout. Исходник лежит рядом: tripo_convert_ba776d5b-3585-4256-aeb0-4d4d9462baa8.fbx.
"""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
RAW = os.path.join(HERE, "tripo_convert_ba776d5b-3585-4256-aeb0-4d4d9462baa8.fbx")
HORDE_HERO = os.path.join(ROOT, "games", "horde", "models", "hero.glb")
OUT = os.path.join(ROOT, "games", "byliny", "models", "dobrynya.glb")
RENDER_DIR = r"C:\Users\lopat\.qwen\tmp\byliny-mesh"
TARGET_TRIS = 25000
TEXTURE_SIZE = 2048
HEIGHT = 1.74


def tail():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def clear():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def load(path):
    if path.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(meshes) > 1:
        for other in bpy.context.scene.objects:
            other.select_set(other in meshes)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        meshes = [bpy.context.view_layer.objects.active]
    return meshes


def boundary_loops(bm, world):
    edges = [e for e in bm.edges if e.is_boundary]
    by_vert = {}
    for e in edges:
        for v in e.verts:
            by_vert.setdefault(v, []).append(e)
    seen = set()
    loops = []
    for start in edges:
        if start in seen:
            continue
        stack, comp = [start], set()
        while stack:
            e = stack.pop()
            if e in seen:
                continue
            seen.add(e)
            comp.add(e)
            for v in e.verts:
                stack.extend(n for n in by_vert[v] if n not in seen)
        pts = [world @ v.co for e in comp for v in e.verts]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        loops.append({"edges": len(comp),
                      "center": [round((lo[i] + hi[i]) / 2, 3) for i in range(3)],
                      "size": [round(hi[i] - lo[i], 3) for i in range(3)]})
    return loops


def mesh_report(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    world = obj.matrix_world
    coords = [tuple(round(c, 5) for c in v.co) for v in bm.verts]
    report = {
        "object": obj.name,
        "verts": len(bm.verts),
        "tris": sum(len(f.verts) - 2 for f in bm.faces),
        "boundary_edges": sum(e.is_boundary for e in bm.edges),
        "boundary_loops": boundary_loops(bm, world),
        "non_manifold_edges": sum(not e.is_manifold and not e.is_boundary for e in bm.edges),
        "flipped_edges": sum(not e.is_contiguous for e in bm.edges if len(e.link_faces) == 2),
        "loose_verts": sum(not v.link_edges for v in bm.verts),
        "loose_edges": sum(not e.link_faces for e in bm.edges),
        "degenerate_faces": sum(f.calc_area() < 1e-10 for f in bm.faces),
        "duplicate_verts": len(coords) - len(set(coords)),
        "signed_volume": round(bm.calc_volume(signed=True), 4),
        "uv_layers": list(bm.loops.layers.uv.keys()),
        "dimensions": [round(d, 3) for d in obj.dimensions],
        "materials": [],
    }
    for slot in obj.material_slots:
        images = []
        if slot.material and slot.material.use_nodes:
            for node in slot.material.node_tree.nodes:
                if node.bl_idname == "ShaderNodeTexImage" and node.image:
                    images.append({"name": node.image.name, "size": list(node.image.size)})
        report["materials"].append({"name": slot.material.name if slot.material else None,
                                    "images": images})
    bm.free()
    return report


def analyze():
    clear()
    raw = [mesh_report(o) for o in load(RAW)]
    clear()
    reference = [{"object": o.name, "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
                  "dimensions": [round(d, 3) for d in o.dimensions]} for o in load(HORDE_HERO)]
    print("REPORT_JSON " + json.dumps({"raw": raw, "horde_hero": reference}))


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
    return {"holes_before_fill": holes, "boundary_after_fill": left,
            "non_manifold_after_fill": non_manifold}


def island_count(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    seen = set()
    count = 0
    for start in bm.verts:
        if start in seen:
            continue
        count += 1
        stack = [start]
        while stack:
            v = stack.pop()
            if v in seen:
                continue
            seen.add(v)
            stack.extend(e.other_vert(v) for e in v.link_edges)
    bm.free()
    return count


def decimate(obj, target):
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if tris <= target:
        return tris
    mod = obj.modifiers.new("decimate", "DECIMATE")
    mod.ratio = min(1.0, target / tris)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return tris


def normalize(obj):
    factor = HEIGHT / obj.dimensions.z
    obj.scale = (factor, factor, factor)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    box = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = [min(p[i] for p in box) for i in range(3)]
    hi = [max(p[i] for p in box) for i in range(3)]
    obj.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
    bpy.ops.object.transform_apply(location=True)


def shrink_textures():
    for image in bpy.data.images:
        if image.size[0] > TEXTURE_SIZE:
            image.scale(TEXTURE_SIZE, TEXTURE_SIZE)


def export(obj):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format="GLB",
                              export_yup=True, export_apply=True, export_animations=False,
                              export_skins=False, export_tangents=True, export_image_format="AUTO")


def render(path, center, width):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.light = "STUDIO"
    scene.render.resolution_x = width
    scene.render.resolution_y = width
    cam = bpy.data.cameras.new("check")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.0 if width > 1000 else 0.45
    eye = bpy.data.objects.new("check", cam)
    scene.collection.objects.link(eye)
    eye.location = (center[0], -4.0, center[2])
    eye.rotation_euler = (1.5707963, 0.0, 0.0)
    scene.camera = eye
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(eye, do_unlink=True)


def fix():
    clear()
    objs = load(RAW)
    obj = objs[0]
    weld = weld_and_fill(obj)
    islands = island_count(obj)
    before = decimate(obj, TARGET_TRIS)
    normalize(obj)
    shrink_textures()
    export(obj)
    clear()
    check = []
    for o in load(OUT):
        unwelded = mesh_report(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=max(o.dimensions) * 1e-6)
        bm.to_mesh(o.data)
        bm.free()
        welded = mesh_report(o)
        welded["non_manifold_edges"] = unwelded["non_manifold_edges"]
        check.append(welded)
    render(os.path.join(RENDER_DIR, "fixed_front.png"), (0.0, 0.0, HEIGHT / 2), 1200)
    render(os.path.join(RENDER_DIR, "fixed_buckle.png"), (0.0, 0.0, 1.08), 900)
    print("FIX_JSON " + json.dumps({"weld": weld, "islands": islands, "tris_before": before,
                                    "exported": check}))


if __name__ == "__main__":
    stage = tail()[0] if tail() else "analyze"
    if stage == "analyze":
        analyze()
    elif stage == "fix":
        fix()
    else:
        raise SystemExit("unknown stage: " + stage)
