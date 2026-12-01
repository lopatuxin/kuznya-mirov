# shield_teardrop.py - master script for ancient Rus' teardrop starter shield.
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\equipment\starter\shield_teardrop\shield_teardrop.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import math
import os

ASSET = r"c:\projects\kuznya-mirov\art\byliny\equipment\starter\shield_teardrop"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"), "front",
                 real=SHIELD_H, measure="height", anchor="bottom", tol=0.035, depth=0.55)
    add_ref_view(sc, f"{SCENE}_ref_back", os.path.join(ASSET, "ref", "back.png"), "back",
                 real=SHIELD_H, measure="height", anchor="bottom", tol=0.035, depth=0.55, detail_only=True)
    add_ruler(sc, 1.10, x=0.38, step=0.20, width=0.015)
    return sc


def _teardrop_perimeter_pts(inset=0.0, n_side=28):
    """Closed CCW perimeter (x, z) of the teardrop shield, inset radially by `inset`."""
    zs = [SHIELD_H * (i / n_side) for i in range(1, n_side)]
    pts = []
    # bottom point
    z_bot = inset
    pts.append((0.0, z_bot))
    # right side going up
    for z in zs:
        w = max(0.0, TEARDROP_HALF_W(z) - inset)
        if w > 0.002 and z > z_bot + 0.002 and z < SHIELD_H - inset - 0.002:
            pts.append((w, z))
    # top point
    pts.append((0.0, SHIELD_H - inset))
    # left side going down
    for z in reversed(zs):
        w = max(0.0, TEARDROP_HALF_W(z) - inset)
        if w > 0.002 and z > z_bot + 0.002 and z < SHIELD_H - inset - 0.002:
            pts.append((-w, z))
    return pts


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # planks blockout: curved teardrop slab
    bm = bmesh.new()
    perim = _teardrop_perimeter_pts(inset=0.002, n_side=26)
    f_verts = [bm.verts.new((x, SHIELD_Y(x), z)) for x, z in perim]
    b_verts = [bm.verts.new((x, SHIELD_Y(x) + PLANK_THICK, z)) for x, z in perim]
    # fan from center to keep convex curvature clean
    fc = bm.verts.new((0.0, SHIELD_Y(0.0), 0.55))
    bc = bm.verts.new((0.0, SHIELD_Y(0.0) + PLANK_THICK, 0.55))
    n = len(perim)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((fc, f_verts[j], f_verts[i]))
        bm.faces.new((bc, b_verts[i], b_verts[j]))
        bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BS_blk_planks", bm, blockout_coll(sc, "planks"), [M("wood")])

    # rim blockout: thin border tube around perimeter
    bm = bmesh.new()
    outer = _teardrop_perimeter_pts(inset=0.0, n_side=26)
    inner = _teardrop_perimeter_pts(inset=0.016, n_side=26)
    m = min(len(outer), len(inner))
    # simple solid ring
    ring_f_out = [bm.verts.new((x, SHIELD_Y(x) - 0.003, z)) for x, z in outer[:m]]
    ring_b_out = [bm.verts.new((x, SHIELD_Y(x) + PLANK_THICK + 0.003, z)) for x, z in outer[:m]]
    ring_f_in = [bm.verts.new((x, SHIELD_Y(x) - 0.003, z)) for x, z in inner[:m]]
    ring_b_in = [bm.verts.new((x, SHIELD_Y(x) + PLANK_THICK + 0.003, z)) for x, z in inner[:m]]
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((ring_f_out[i], ring_f_out[j], ring_b_out[j], ring_b_out[i]))
        bm.faces.new((ring_f_in[j], ring_f_in[i], ring_b_in[i], ring_b_in[j]))
        bm.faces.new((ring_f_out[j], ring_f_out[i], ring_f_in[i], ring_f_in[j]))
        bm.faces.new((ring_b_out[i], ring_b_out[j], ring_b_in[j], ring_b_in[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BS_blk_rim", bm, blockout_coll(sc, "rim"), [M("leather")])

    # boss blockout: simple front dome + flange
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=BOSS_DOME_R)
    for v in bm.verts:
        if v.co.y > 0:
            v.co.y *= 0.25
        else:
            v.co.y *= (BOSS_DOME_H / BOSS_DOME_R)
        v.co.z += BOSS_Z
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BS_blk_boss", bm, blockout_coll(sc, "boss"), [M("iron")])

    # back hardware blockout: two horizontal bars + two vertical strap loops
    bm = bmesh.new()
    for bz, bh in ((BATTEN_TOP_Z, BATTEN_TOP_H), (BATTEN_BOT_Z, BATTEN_BOT_H)):
        hw = TEARDROP_HALF_W(bz) - 0.020
        box(bm, (0.0, SHIELD_Y(0.0) + PLANK_THICK + BATTEN_THICK * 0.5, bz), (hw * 1.9, BATTEN_THICK, bh))
    for sx in (STRAP_LEFT_X, STRAP_RIGHT_X):
        box(bm, (sx, SHIELD_Y(sx) + PLANK_THICK + 0.032, (STRAP_Z0 + STRAP_Z1) * 0.5),
            (STRAP_W, 0.060, STRAP_Z1 - STRAP_Z0))
    obj_from_bm("BS_blk_back", bm, blockout_coll(sc, "back_hardware"), [M("brace_wood")])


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
