# Master script for the Byliny second burned log izba ("Разорённый хутор", Заросший тракт).
# Run after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\burnt_izba_02\burnt_izba_02.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\burnt_izba_02"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc, f"{SCENE}_ref_front", os.path.join(ASSET, "ref", "front.png"),
        "front", real=FINIAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_right", os.path.join(ASSET, "ref", "right.png"),
        "right", real=FINIAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ref_view(
        sc, f"{SCENE}_ref_back", os.path.join(ASSET, "ref", "back.png"),
        "back", real=FINIAL_H, measure="height", anchor="bottom", tol=0.10, detail_only=False,
    )
    add_ruler(sc, 5.2, x=4.0, step=0.5)
    return sc


def _roof_z(y_abs):
    return ROOF_RIDGE_Z - ROOF_SLOPE * y_abs


def _add_slope_panel(bm, x0_eaves, x1_eaves, x0_ridge, x1_ridge, side_sign, thick=0.14):
    y_e = side_sign * EAVES_HALF_Y
    y_r = 0.0
    z_e = _roof_z(EAVES_HALF_Y)
    z_r = ROOF_RIDGE_Z
    ny = -side_sign * ROOF_SLOPE
    nz = -1.0
    inv = 1.0 / math.hypot(ny, nz)
    dy = ny * inv * thick
    dz = nz * inv * thick
    top_pts = [(x0_eaves, y_e, z_e), (x1_eaves, y_e, z_e), (x1_ridge, y_r, z_r), (x0_ridge, y_r, z_r)]
    bot_pts = [(p[0], p[1] + dy, p[2] + dz) for p in top_pts]
    vt = [bm.verts.new(p) for p in top_pts]
    vb = [bm.verts.new(p) for p in bot_pts]
    bm.faces.new(vt)
    bm.faces.new(list(reversed(vb)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vt[i], vt[j], vb[j], vb[i]))


def blockout(sc):
    for pid in PARTS:
        clear(blockout_coll(sc, pid))

    wall_cx = 0.5 * (WALL_X_LEFT + WALL_X_RIGHT)
    wall_len_x = (WALL_X_RIGHT - WALL_X_LEFT) + 2.0 * LOG_PROTRUDE_X
    wall_len_y = (WALL_HALF_Y + LOG_PROTRUDE_Y) * 2.0

    # 1. Walls: cobblestone plinth + main log cabin volume + intact +X gable + collapsed jagged -X gable
    c_w = blockout_coll(sc, "walls")
    bm = bmesh.new()
    box(bm, (0.5 * (FOUND_X0 + FOUND_X1), 0.0, 0.5 * FOUND_Z_TOP), (FOUND_X1 - FOUND_X0, FOUND_HALF_Y * 2.0, FOUND_Z_TOP))
    wall_h = WALL_TOP_Z - FOUND_Z_TOP
    box(bm, (wall_cx, 0.0, FOUND_Z_TOP + 0.5 * wall_h), (wall_len_x, wall_len_y, wall_h))
    # Intact +X triangular gable under roof
    x0, x1 = WALL_X_RIGHT - LOG_R, WALL_X_RIGHT + LOG_R
    z_peak = ROOF_RIDGE_Z - 0.12
    z_base = WALL_TOP_Z - 0.04
    half_y_g = (z_peak - z_base) / ROOF_SLOPE
    tri0 = [bm.verts.new((x0, -half_y_g, z_base)), bm.verts.new((x0, half_y_g, z_base)), bm.verts.new((x0, 0.0, z_peak))]
    tri1 = [bm.verts.new((x1, -half_y_g, z_base)), bm.verts.new((x1, half_y_g, z_base)), bm.verts.new((x1, 0.0, z_peak))]
    bm.faces.new(tri0)
    bm.faces.new(list(reversed(tri1)))
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((tri0[i], tri0[j], tri1[j], tri1[i]))
    # Collapsed burned-down -X gable stump tapering from Z=3.92 at X=-3.08 down toward X=-1.55
    for k, (lx0, lx1, top_z) in enumerate([
        (-3.26, -2.85, 3.88),
        (-2.85, -2.35, 3.32),
        (-2.35, -1.75, 2.92),
        (-1.75, -1.10, 2.68),
    ]):
        h_seg = top_z - (WALL_TOP_Z - 0.04)
        half_y_s = max(0.35, min(WALL_HALF_Y, (ROOF_RIDGE_Z - 0.15 - (WALL_TOP_Z + 0.5 * h_seg)) / ROOF_SLOPE))
        box(bm, (0.5 * (lx0 + lx1), 0.0, WALL_TOP_Z - 0.04 + 0.5 * h_seg), (lx1 - lx0, half_y_s * 2.0, h_seg))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI2_blk_walls", bm, c_w, [M("log")])

    # 2. Openings: doorway + low sill + ajar door + windows
    c_o = blockout_coll(sc, "openings")
    bm = bmesh.new()
    box(bm, (0.5 * (DOOR_X0 + DOOR_X1), -WALL_HALF_Y - 0.14, 0.5 * (DOOR_Z0 + DOOR_FRAME_Z1)), (DOOR_X1 - DOOR_X0, 0.42, DOOR_FRAME_Z1 - DOOR_Z0))
    box(bm, (0.5 * (DOOR_X0 + DOOR_X1), -WALL_HALF_Y - 0.24, 0.125), (DOOR_X1 - DOOR_X0 + 0.14, 0.36, 0.25))
    box(bm, (0.5 * (WIN_F_X0 + WIN_F_X1), -WALL_HALF_Y - 0.14, 0.5 * (WIN_F_Z0 + WIN_F_Z1)), (WIN_F_X1 - WIN_F_X0, 0.36, WIN_F_Z1 - WIN_F_Z0))
    box(bm, (WALL_X_RIGHT + 0.14, 0.0, 0.5 * (WIN_R_Z0 + WIN_R_Z1)), (0.36, WIN_R_Y1 - WIN_R_Y0, WIN_R_Z1 - WIN_R_Z0))
    box(bm, (0.5 * (WIN_B_X0 + WIN_B_X1), WALL_HALF_Y + 0.14, 0.5 * (WIN_B_Z0 + WIN_B_Z1)), (WIN_B_X1 - WIN_B_X0, 0.36, WIN_B_Z1 - WIN_B_Z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI2_blk_openings", bm, c_o, [M("timber")])

    # 3. Interior: floor + low stone hearth ring
    c_i = blockout_coll(sc, "interior")
    bm = bmesh.new()
    box(bm, (wall_cx, 0.0, 0.5 * (FOUND_Z_TOP + FLOOR_Z)), (5.50, 2.86, FLOOR_Z - FOUND_Z_TOP))
    box(bm, (-0.18, -0.22, FLOOR_Z + 0.38), (0.95, 0.85, 0.76))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI2_blk_interior", bm, c_i, [M("char_wood")])

    # 4. Roof: intact right slope caps + crossed bargeboards + exposed charred ridge/rafters
    c_r = blockout_coll(sc, "roof")
    bm = bmesh.new()
    _add_slope_panel(bm, ROOF_CAP_EAVES_X, ROOF_X_RIGHT, ROOF_CAP_RIDGE_X, ROOF_X_RIGHT, -1.0, thick=0.18)
    _add_slope_panel(bm, ROOF_CAP_EAVES_X, ROOF_X_RIGHT, ROOF_CAP_RIDGE_X, ROOF_X_RIGHT, +1.0, thick=0.18)
    # Intact ridge cap + exposed charred ridge stub leftward to X=-0.58
    cylinder(bm, (RIDGE_CHAR_X0, 0.0, ROOF_RIDGE_Z - 0.14), (ROOF_X_RIGHT + 0.01, 0.0, ROOF_RIDGE_Z - 0.02), 0.085, 0.09, segments=10)
    # Charred exposed rafters spanning central breach
    for rx in (-0.30, 0.20, 0.72):
        beam(bm, (rx, -WALL_HALF_Y, WALL_TOP_Z - 0.04), (rx + 0.08, 0.0, ROOF_RIDGE_Z - 0.14), 0.11, 0.11)
        beam(bm, (rx, WALL_HALF_Y, WALL_TOP_Z - 0.04), (rx + 0.08, 0.0, ROOF_RIDGE_Z - 0.14), 0.11, 0.11)
    # Crossed bargeboards on intact right gable (+X) reaching FINIAL_H = 4.90
    xx = ROOF_X_RIGHT - 0.01
    beam(bm, (xx, -EAVES_HALF_Y, ROOF_EAVES_Z - 0.02), (xx, 0.30, FINIAL_H - 0.04), 0.08, 0.16)
    beam(bm, (xx, EAVES_HALF_Y, ROOF_EAVES_Z - 0.02), (xx, -0.30, FINIAL_H - 0.04), 0.08, 0.16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI2_blk_roof", bm, c_r, [M("plank")])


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
