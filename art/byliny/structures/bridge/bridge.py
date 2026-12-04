# Master script for the Byliny wooden road bridge ("Заросший тракт"):
# Phase 1 calibration, Phase 2 blockout, Phase 3 assembly of parts.
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\bridge\bridge.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os, math, bpy, bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\bridge"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc,
        f"{SCENE}_ref_front",
        os.path.join(ASSET, "ref", "front.png"),
        "front",
        real=TOTAL_H,
        measure="height",
        anchor="bottom",
        tol=0.10,
        detail_only=False,
    )
    add_ref_view(
        sc,
        f"{SCENE}_ref_right",
        os.path.join(ASSET, "ref", "right.png"),
        "right",
        real=TOTAL_H,
        measure="height",
        anchor="bottom",
        tol=0.10,
        detail_only=True,
    )
    add_ruler(sc, 3.5, x=5.8, step=0.5)
    return sc


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # 1. Abutments (twin left/right log-crib bank wings + braced center frame matching hero_3q.png)
    c_ab = blockout_coll(sc, "abutments")
    bm = bmesh.new()
    ab_len = ABUT_Y_OUT - ABUT_Y_IN
    ab_yc = 0.5 * (ABUT_Y_OUT + ABUT_Y_IN)
    wing_w = ABUT_WING_X_OUT - ABUT_WING_X_IN
    wing_xc = 0.5 * (ABUT_WING_X_OUT + ABUT_WING_X_IN)
    for sy in (-1.0, 1.0):
        for sx in (-1.0, 1.0):
            box(bm, (sx * wing_xc, sy * ab_yc, 0.5 * Z_CAP_TOP), (wing_w, ab_len, Z_CAP_TOP))
        # Upper tie cap spanning across center between wings
        box(bm, (0.0, sy * ab_yc, 0.5 * (Z_CAP_BOT + Z_CAP_TOP)), (ABUT_WING_X_IN * 2.0 + 0.1, 0.38, Z_CAP_TOP - Z_CAP_BOT))
    obj_from_bm("BB_blk_abutments", bm, c_ab, [M("log")])

    # 2. Piers (two mid-stream pile bents + cap beams + front/back offset X-bracing)
    c_pr = blockout_coll(sc, "piers")
    bm = bmesh.new()
    for py in PIER_YS:
        for px in PILING_XS:
            cylinder(bm, (px, py, 0.0), (px, py, Z_CAP_BOT), PILING_R, PILING_R, segments=10)
        box(bm, (0.0, py, 0.5 * (Z_CAP_BOT + Z_CAP_TOP)), (CAP_HALF_X * 2.0, CAP_THICK_Y, Z_CAP_TOP - Z_CAP_BOT))
        for i0, i1 in ((0, 2), (2, 4), (4, 6)):
            x0, x1 = PILING_XS[i0], PILING_XS[i1]
            # Offset opposite diagonals on front/back faces of pilings (no coplanar z-fighting!)
            beam(bm, (x0, py - 0.13, 0.16), (x1, py - 0.13, Z_CAP_BOT - 0.10), 0.10, 0.18, side=(0, 1, 0))
            beam(bm, (x1, py + 0.13, 0.16), (x0, py + 0.13, Z_CAP_BOT - 0.10), 0.10, 0.18, side=(0, 1, 0))
    obj_from_bm("BB_blk_piers", bm, c_pr, [M("log")])

    # 3. Deck (7 round stringers + 5 outrigger cross-bearers cleanly under plank top + deck slab)
    c_dk = blockout_coll(sc, "deck")
    bm = bmesh.new()
    str_z = 0.5 * (Z_CAP_TOP + Z_STR_TOP)
    for sx in PILING_XS:
        cylinder(bm, (sx, -ABUT_Y_OUT + 0.12, str_z), (sx, ABUT_Y_OUT - 0.12, str_z), STRINGER_R, STRINGER_R, segments=10)
    for py in POST_YS:
        box(bm, (0.0, py, 0.5 * (Z_OUTRIG_BOT + Z_OUTRIG_TOP)), (OUTRIGGER_HALF_X * 2.0, OUTRIGGER_W, Z_OUTRIG_TOP - Z_OUTRIG_BOT))
    box(bm, (0.0, 0.0, 0.5 * (Z_DECK_BOT + Z_DECK_TOP)), (DECK_W, BRIDGE_L, Z_DECK_TOP - Z_DECK_BOT))
    obj_from_bm("BB_blk_deck", bm, c_dk, [M("plank")])

    # 4. Railings (curb beams + 10 posts + 2 top rails + 10 lateral knee braces + 4 end braces)
    c_rl = blockout_coll(sc, "railings")
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        box(bm, (sx * CURB_X, 0.0, 0.5 * (Z_DECK_TOP + Z_CURB_TOP)), (CURB_W, BRIDGE_L - 0.8, CURB_H))
        box(bm, (sx * POST_X, 0.0, 0.5 * (Z_RAIL_BOT + Z_RAIL_TOP)), (0.18, POST_YS[-1] - POST_YS[0] + POST_SIZE, Z_RAIL_TOP - Z_RAIL_BOT))
        for py in POST_YS:
            box(bm, (sx * POST_X, py, 0.5 * (Z_DECK_TOP + Z_POST_TOP)), (POST_SIZE, POST_SIZE, Z_POST_TOP - Z_DECK_TOP))
            beam(
                bm,
                (sx * (OUTRIGGER_HALF_X - 0.10), py, Z_OUTRIG_TOP - 0.02),
                (sx * (POST_X + POST_SIZE * 0.40), py, Z_RAIL_TOP),
                0.15, 0.15,
            )
        for sy in (-1.0, 1.0):
            beam(
                bm,
                (sx * POST_X, sy * END_BRACE_FOOT_Y, Z_DECK_TOP),
                (sx * POST_X, sy * POST_YS[-1], Z_RAIL_TOP),
                0.16, 0.16,
            )
    obj_from_bm("BB_blk_railings", bm, c_rl, [M("timber")])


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
