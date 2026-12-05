# Master script for the Byliny farmstead modular pole fence section ("Разорённый хутор").
# Run after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\fence\fence.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\fence"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_left", os.path.join(ASSET, "ref", "left.png"),
        "left", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_back", os.path.join(ASSET, "ref", "back.png"),
        "back", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ruler(sc, 1.8, x=1.9, step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # 1. Posts + base stone clusters (keep bottom strictly >= Z=0.000)
    c_p = blockout_coll(sc, "posts")
    bm = bmesh.new()
    for xb, xt, h in POST_SPECS:
        beam(bm, (xb, POST_Y, 0.015), (xt, POST_Y, h), POST_THICK, POST_THICK)
        box(bm, (xb, 0.0, 0.070), (0.38, 0.42, 0.14))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("FF_blk_posts", bm, c_p, [M("log")])

    # 2. 3 horizontal rails mounted on front (-Y) face of posts
    c_r = blockout_coll(sc, "rails")
    bm = bmesh.new()
    y_mid = 0.5 * (RAIL_Y_BACK + RAIL_Y_FRONT)
    y_th = RAIL_Y_BACK - RAIL_Y_FRONT
    for rz, rh in RAIL_SPECS:
        box(bm, (0.0, y_mid, rz), (RAIL_X1 - RAIL_X0, y_th, rh))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("FF_blk_rails", bm, c_r, [M("log")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ASSET, "work"), exist_ok=True)

    if stage == "blockout":
        for pid in PARTS:
            show_blockout(sc, pid)
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.85)

    for pid in PARTS:
        pfile = os.path.join(ASSET, "parts", pid + ".py")
        if os.path.exists(pfile):
            build_part(sc, ASSET, pid)
        else:
            show_blockout(sc, pid)
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
