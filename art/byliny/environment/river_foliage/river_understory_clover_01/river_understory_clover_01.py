# Master script for Byliny river foliage asset `river_understory_clover_01`.
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\river_foliage\river_understory_clover_01"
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
    add_ruler(sc, max(1.0, TOTAL_H * 1.25), x=max(0.85, TOTAL_W * 0.75), step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))
    c_main = blockout_coll(sc, "main")
    bm = bmesh.new()
    if KIND == "shrub":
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
    else:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        rx, ry, rz = TOTAL_W * 0.48, TOTAL_D * 0.48, TOTAL_H * 0.50
        for v in res["verts"]:
            v.co = Vector((v.co.x * rx, v.co.y * ry, max(0.0, v.co.z * rz + rz)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm(f"{PREFIX}_blk_main", bm, c_main, [M("leaf")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    if stage == "blockout":
        for pid in PARTS:
            show_blockout(sc, pid)
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.65)
    for pid in PARTS:
        if os.path.exists(os.path.join(ASSET, "parts", pid + ".py")):
            build_part(sc, ASSET, pid)
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
