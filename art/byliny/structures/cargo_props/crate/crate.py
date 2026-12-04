# Master setup/blockout/assembly script for Byliny wooden supply crate (Byliny_Crate).
import os, math, bpy, bmesh

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\cargo_props\crate"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="bottom", tol=0.08, detail_only=False,
    )
    add_ruler(sc, 1.0, x=0.8, step=0.25)
    return sc


def blockout(sc):
    c = blockout_coll(sc, "crate")
    clear(c)
    bm = bmesh.new()
    box(bm, (0.0, 0.0, 0.5 * TOTAL_H), (CRATE_W, CRATE_D, TOTAL_H))
    obj_from_bm("BC_blk_crate", bm, c, [M("timber")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ASSET, "work"), exist_ok=True)
    if stage == "blockout":
        show_blockout(sc, "crate")
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.88)
    build_part(sc, ASSET, "crate")
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
