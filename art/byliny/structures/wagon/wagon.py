# Master script for the Byliny raided merchant wagon ("Заросший тракт"):
# Phase 1 calibration, Phase 2 blockout, Phase 3 assembly of parts.
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\wagon\wagon.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os, math, bpy, bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\wagon"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    for vname in ("front", "right", "back"):
        add_ref_view(
            sc,
            f"{SCENE}_ref_{vname}",
            os.path.join(ASSET, "ref", f"{vname}.png"),
            vname,
            real=TOTAL_H,
            measure="height",
            anchor="bottom",
            tol=0.10,
            detail_only=False,
        )
    add_ruler(sc, 2.5, x=1.5, step=0.5)
    return sc


def _arch_profile(half_x, z_bot, z_shoulder, z_top, n_arc=12):
    """Cross-section of arched wagon canopy from right hem up over arch to left hem."""
    pts = [(half_x, z_bot), (half_x, z_shoulder)]
    rx = half_x
    rz = z_top - z_shoulder
    for i in range(1, n_arc):
        ang = math.pi * i / n_arc
        pts.append((rx * math.cos(ang), z_shoulder + rz * math.sin(ang)))
    pts.append((-half_x, z_shoulder))
    pts.append((-half_x, z_bot))
    return pts


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    # 1. Undercarriage (4 wheels + hubs + axles + reach + twin shafts)
    c_u = blockout_coll(sc, "undercarriage")
    bm = bmesh.new()
    for yw, r in ((Y_WHEEL_F, WHEEL_R_F), (Y_WHEEL_R, WHEEL_R_R)):
        zc = r
        # Axle beam
        box(bm, (0.0, yw, zc), (WHEEL_X * 2.0, 0.13, 0.13))
        for sx in (-1.0, 1.0):
            # Wheel disk (outer tire ring approximation via cylinder + hub)
            x_in = sx * (WHEEL_X - WHEEL_RIM_W * 0.5)
            x_out = sx * (WHEEL_X + WHEEL_RIM_W * 0.5)
            cylinder(bm, (x_in, yw, zc), (x_out, yw, zc), r, r, segments=20)
            # Protruding hub cap
            cylinder(bm, (x_out, yw, zc), (sx * HUB_OUT_X, yw, zc), 0.11, 0.06, segments=12)
    # Longitudinal reach beam connecting front & rear axles (high, tucked under bolsters)
    box(bm, (0.0, 0.5 * (Y_WHEEL_F + Y_WHEEL_R), 0.58), (0.14, Y_WHEEL_R - Y_WHEEL_F - 0.14, 0.10))
    # Bolsters supporting bed
    for yw, zc in ((Y_WHEEL_F, Z_AXLE_F), (Y_WHEEL_R, Z_AXLE_R)):
        h = Z_BED_BOT - zc - 0.05
        box(bm, (0.0, yw, zc + 0.065 + 0.5 * h), (BOX_HALF_X_BOT * 1.9, 0.16, h))
    # Twin angled front shafts
    for sx in (-1.0, 1.0):
        beam(
            bm,
            (sx * X_SHAFT_TIP, Y_SHAFT_TIP, Z_SHAFT_TIP),
            (sx * X_SHAFT_ROOT, Y_SHAFT_ROOT, Z_SHAFT_ROOT),
            0.075, 0.080,
        )
    obj_from_bm("BW_blk_undercarriage", bm, c_u, [M("timber")])

    # 2. Wooden wagon box (flared trapezoid body + projecting front footboard)
    c_b = blockout_coll(sc, "body")
    bm = bmesh.new()
    # Flared box via lofted cross-section along Y
    b_prof = [
        (BOX_HALF_X_BOT, Z_BED_BOT),
        (BOX_HALF_X_TOP, Z_BOX_TOP),
        (-BOX_HALF_X_TOP, Z_BOX_TOP),
        (-BOX_HALF_X_BOT, Z_BED_BOT),
    ]
    rings = []
    for yy in (Y_BOX_F, Y_BOX_R):
        rings.append([bm.verts.new((px, yy, pz)) for (px, pz) in b_prof])
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[1]))
    # Projecting front driver footboard
    box(bm, (0.0, 0.5 * (Y_FOOT_F + Y_BOX_F), 0.78), (BOX_HALF_X_BOT * 2.0, Y_BOX_F - Y_FOOT_F + 0.04, 0.12))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BW_blk_body", bm, c_b, [M("plank")])

    # 3. Arched canvas canopy shell (4 hoop crests with subtle sag between)
    c_c = blockout_coll(sc, "canopy")
    bm = bmesh.new()
    y_stations = [
        (Y_BOX_F - 0.005, 0.985),
        (HOOP_YS[0], 1.000),
        (0.5 * (HOOP_YS[0] + HOOP_YS[1]), 0.952),
        (HOOP_YS[1], 1.000),
        (0.5 * (HOOP_YS[1] + HOOP_YS[2]), 0.946),
        (HOOP_YS[2], 1.000),
        (0.5 * (HOOP_YS[2] + HOOP_YS[3]), 0.950),
        (HOOP_YS[3], 1.000),
        (Y_BOX_R - 0.005, 0.985),
    ]
    z_shoulder = 1.50
    outer_rings, inner_rings = [], []
    thick = 0.045
    for yy, scale_z in y_stations:
        zt = CANOPY_HEM_Z + (HOOP_Z_TOP - CANOPY_HEM_Z) * scale_z
        op = _arch_profile(CANOPY_HALF_X, CANOPY_HEM_Z, z_shoulder, zt, n_arc=14)
        ip = _arch_profile(CANOPY_HALF_X - thick, CANOPY_HEM_Z, z_shoulder, zt - thick, n_arc=14)
        outer_rings.append([bm.verts.new((px, yy, pz)) for (px, pz) in op])
        inner_rings.append([bm.verts.new((px, yy, pz)) for (px, pz) in ip])
    n_p = len(outer_rings[0])
    for r in range(len(y_stations) - 1):
        for i in range(n_p - 1):
            bm.faces.new((outer_rings[r][i], outer_rings[r][i + 1], outer_rings[r + 1][i + 1], outer_rings[r + 1][i]))
            bm.faces.new((inner_rings[r][i + 1], inner_rings[r][i], inner_rings[r + 1][i], inner_rings[r + 1][i + 1]))
        # Bottom hems
        bm.faces.new((outer_rings[r][0], outer_rings[r + 1][0], inner_rings[r + 1][0], inner_rings[r][0]))
        bm.faces.new((inner_rings[r][-1], inner_rings[r + 1][-1], outer_rings[r + 1][-1], outer_rings[r][-1]))
    # Front and rear arch rim caps (leaving arch opening hollow as in front/back refs!)
    for i in range(n_p - 1):
        bm.faces.new((outer_rings[0][i + 1], outer_rings[0][i], inner_rings[0][i], inner_rings[0][i + 1]))
        bm.faces.new((outer_rings[-1][i], outer_rings[-1][i + 1], inner_rings[-1][i + 1], inner_rings[-1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BW_blk_canopy", bm, c_c, [M("canvas")])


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
