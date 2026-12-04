# Master setup/blockout/assembly script for Byliny burlap grain sack (Byliny_Sack).
import os, math, bpy, bmesh

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\cargo_props\sack"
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
    c = blockout_coll(sc, "sack")
    clear(c)
    bm = bmesh.new()
    # Profile (z_frac, rx_frac_of_half_w, ry_frac_of_half_d) matching front.png silhouette
    prof = [
        (0.000, 0.96, 0.85),
        (0.045, 1.00, 0.92),
        (0.140, 0.85, 0.98),
        (0.320, 0.78, 1.00),
        (0.550, 0.73, 0.92),
        (0.710, 0.56, 0.72),
        (0.785, 0.34, 0.44),
        (0.870, 0.48, 0.58),
        (0.960, 0.62, 0.65),
        (1.000, 0.56, 0.58),
    ]
    n_seg = 24
    rings = []
    for zf, xf, yf in prof:
        z = zf * TOTAL_H
        rx = xf * SACK_W * 0.5
        ry = yf * SACK_D * 0.5
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            ring.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    cb = bm.verts.new((0.0, 0.0, 0.0))
    ct = bm.verts.new((0.0, 0.0, TOTAL_H * 0.92))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm.faces.new((cb, rings[0][kn], rings[0][k]))
        bm.faces.new((ct, rings[-1][k], rings[-1][kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BC_blk_sack", bm, c, [M("canvas")])


def build(stage="parts"):
    sc = setup()
    blockout(sc)
    out = os.path.join(ASSET, "review")
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ASSET, "work"), exist_ok=True)
    if stage == "blockout":
        show_blockout(sc, "sack")
        save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
        return whole_gates(sc, out, need=0.85)
    build_part(sc, ASSET, "sack")
    save_scene_copy(sc, os.path.join(ASSET, "work", "calib.blend"))
    return whole_gates(sc, out, budget_tris=BUDGET_TRIS)
