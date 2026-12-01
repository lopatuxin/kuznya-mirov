# palitsa.py - master script for starter oak palitsa (cudgel).
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\equipment\starter\palitsa\palitsa.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import math
import os

ASSET = r"c:\projects\kuznya-mirov\art\byliny\equipment\starter\palitsa"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"), "front",
                 real=TOTAL_H, measure="height", anchor="bottom", tol=0.025, depth=0.45)
    add_ref_view(sc, f"{SCENE}_ref_right", os.path.join(ASSET, "ref", "right.png"), "right",
                 real=TOTAL_H, measure="height", anchor="bottom", tol=0.025, depth=0.45)
    add_ruler(sc, 0.80, x=0.22, step=0.10, width=0.010)
    return sc


def _ring_pts(r, z, n=16):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # body blockout: revolved profile along WOOD_PROFILE
    bm = bmesh.new()
    sections = [_ring_pts(r, z, 16) for z, r in WOOD_PROFILE]
    loft(sections, bm=bm)
    obj_from_bm("BP_blk_body", bm, blockout_coll(sc, "body"), [M("wood")])

    # grip blockout: cylinder wrap + butt cap
    bm = bmesh.new()
    loft([
        _ring_pts(BUTT_CAP_R * 0.82, BUTT_CAP_Z0, 16),
        _ring_pts(BUTT_CAP_R, BUTT_CAP_Z0 + 0.005, 16),
        _ring_pts(BUTT_CAP_R, BUTT_CAP_Z1, 16),
    ], bm=bm)
    loft([
        _ring_pts(GRIP_R0 + 0.0018, GRIP_Z0, 16),
        _ring_pts(GRIP_R1 + 0.0018, GRIP_Z1, 16),
    ], bm=bm)
    obj_from_bm("BP_blk_grip", bm, blockout_coll(sc, "grip"), [M("leather")])

    # ironwork blockout: two bands + top cap
    bm = bmesh.new()
    loft([_ring_pts(0.0495, BAND1_Z0, 16), _ring_pts(0.0505, BAND1_Z1, 16)], bm=bm)
    loft([_ring_pts(0.0518, BAND2_Z0, 16), _ring_pts(0.0518, BAND2_Z1, 16)], bm=bm)
    loft([
        _ring_pts(TOP_CAP_R, TOP_CAP_Z0, 16),
        _ring_pts(TOP_CAP_R * 0.85, TOP_CAP_Z1 - 0.004, 16),
        _ring_pts(TOP_CAP_R * 0.35, TOP_CAP_Z1, 16),
    ], bm=bm)
    obj_from_bm("BP_blk_ironwork", bm, blockout_coll(sc, "ironwork"), [M("iron")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    os.makedirs(out, exist_ok=True)
    if stage == "blockout":
        for pid in PARTS:
            show_blockout(sc, pid)
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.85)
    for pid in PARTS:
        if os.path.exists(os.path.join(ASSET, "parts", pid + ".py")):
            build_part(sc, ASSET, pid)
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
