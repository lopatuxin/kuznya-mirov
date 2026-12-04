# Master setup/blockout/assembly script for Byliny oak barrel (Byliny_Barrel).
import os, math, bpy, bmesh

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\cargo_props\barrel"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=TOTAL_H, measure="height", anchor="bottom", tol=0.08, detail_only=False,
    )
    add_ruler(sc, 1.2, x=0.7, step=0.25)
    return sc


def blockout(sc):
    c = blockout_coll(sc, "barrel")
    clear(c)
    bm = bmesh.new()
    rings = []
    n_z, n_seg = 10, 20
    for iz in range(n_z + 1):
        t = iz / n_z
        z = t * TOTAL_H
        r = R_END + (R_BELLY - R_END) * math.sin(math.pi * t) ** 0.85
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    for iz in range(n_z):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm.faces.new((rings[iz][k], rings[iz][kn], rings[iz + 1][kn], rings[iz + 1][k]))
    c_bot = bm.verts.new((0.0, 0.0, 0.0))
    c_top = bm.verts.new((0.0, 0.0, TOTAL_H))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm.faces.new((c_bot, rings[0][kn], rings[0][k]))
        bm.faces.new((c_top, rings[-1][k], rings[-1][kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BC_blk_barrel", bm, c, [M("plank")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ASSET, "work"), exist_ok=True)
    if stage == "blockout":
        show_blockout(sc, "barrel")
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.88)
    build_part(sc, ASSET, "barrel")
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
