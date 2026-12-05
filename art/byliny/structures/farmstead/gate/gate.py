# Master script for the Byliny farmstead wooden yard gate ("Разорённый хутор", Заросший тракт).
# Run after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\gate\gate.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\gate"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_right", os.path.join(ASSET, "ref", "right.png"),
        "right", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_back", os.path.join(ASSET, "ref", "back.png"),
        "back", real=TOTAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ruler(sc, 4.5, x=3.5, step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # 1. Frame: stone base collars + 2 tall posts + 2 diagonal braces + overhead lintel + rain cap
    c_f = blockout_coll(sc, "frame")
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        px = sx * POST_CX
        box(bm, (px, PORTAL_Y, 0.5 * STONE_H), (STONE_R_X * 2.0, STONE_R_Y * 2.0, STONE_H))
        box(bm, (px, PORTAL_Y, 0.5 * POST_Z1), (POST_W, POST_W, POST_Z1))
        beam(bm, (sx * BRACE_POST_X, PORTAL_Y, BRACE_POST_Z), (sx * BRACE_LINTEL_X, PORTAL_Y, BRACE_LINTEL_Z), 0.16, 0.18)
    # Massive lintel beam
    box(bm, (0.0, PORTAL_Y, 0.5 * (LINTEL_Z0 + LINTEL_Z1)), (LINTEL_HALF_X * 2.0, LINTEL_THICK_Y, LINTEL_Z1 - LINTEL_Z0))
    # Two-slope narrow rain cap rooflet
    x0, x1 = -CAP_HALF_X, CAP_HALF_X
    pts_l = [(x0, PORTAL_Y - CAP_HALF_Y, CAP_EAVES_Z), (x0, PORTAL_Y + CAP_HALF_Y, CAP_EAVES_Z), (x0, PORTAL_Y, CAP_PEAK_Z)]
    pts_r = [(x1, PORTAL_Y - CAP_HALF_Y, CAP_EAVES_Z), (x1, PORTAL_Y + CAP_HALF_Y, CAP_EAVES_Z), (x1, PORTAL_Y, CAP_PEAK_Z)]
    vl = [bm.verts.new(p) for p in pts_l]
    vr = [bm.verts.new(p) for p in pts_r]
    bm.faces.new(vl)
    bm.faces.new(list(reversed(vr)))
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((vl[i], vl[j], vr[j], vr[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("FG_blk_frame", bm, c_f, [M("log")])

    # 2. Leaf: swung-back battered gate wing behind left post + hinge stub on right post
    c_l = blockout_coll(sc, "leaf")
    bm = bmesh.new()
    y_mid = 0.5 * (WING_Y0 + WING_Y1)
    z_mid = 0.5 * (WING_Z0 + WING_Z1) - 0.5 * WING_SAG
    box(bm, (WING_X, y_mid, z_mid), (0.14, WING_Y1 - WING_Y0, WING_Z1 - WING_Z0))
    # Right post bent iron hinge pins
    box(bm, (POST_CX - 0.5 * POST_W - 0.06, PORTAL_Y, 1.48), (0.16, 0.08, 0.08))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("FG_blk_leaf", bm, c_l, [M("plank")])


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
