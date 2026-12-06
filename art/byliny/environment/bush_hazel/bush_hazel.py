# Master script for Byliny flagship wild hazel bush (`bush_hazel_01`).
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\environment\bush_hazel\bush_hazel.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\bush_hazel"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="base", tol=0.08, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_top3q", os.path.join(ASSET, "ref", "top3q.png"),
        "right", real=TOTAL_H, measure="height", anchor="bottom", tol=0.08, detail_only=True,
    )
    add_ruler(sc, 1.8, x=1.3, step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    c_main = blockout_coll(sc, "main")
    bm = bmesh.new()
    # Multi-stem base + angled branch links so every lobe attaches to the base (no floating blockout islands)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=True, segments=8,
        radius1=0.14, radius2=0.20, depth=0.38,
        matrix=Matrix.Translation((0.0, 0.0, 0.19)),
    )
    for _, (cx, cy, cz), rx, ry, rz in LOBES:
        beam(bm, (0.0, 0.0, 0.14), (cx, cy, cz), 0.05, 0.05)
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * rx + cx, v.co.y * ry + cy, max(0.01, v.co.z * rz + cz)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BH_blk_main", bm, c_main, [M("leaf")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    if stage == "blockout":
        for pid in PARTS:
            show_blockout(sc, pid)
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.75)
    for pid in PARTS:
        if os.path.exists(os.path.join(ASSET, "parts", pid + ".py")):
            build_part(sc, ASSET, pid)
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
