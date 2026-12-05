# Master script for the Byliny farmstead wooden barn ("Разорённый хутор", Заросший тракт).
# Run after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\barn\barn.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\barn"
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
    add_ruler(sc, 5.4, x=4.4, step=0.5)
    return sc


def _roof_z(y_abs):
    return ROOF_RIDGE_Z - ROOF_SLOPE * y_abs


def _add_slope_panel(bm, x0, x1, y_near, y_far, side_sign, thick=0.14):
    y0, y1 = side_sign * y_near, side_sign * y_far
    z0, z1 = _roof_z(y_near), _roof_z(y_far)
    ny = -side_sign * ROOF_SLOPE
    nz = -1.0
    inv = 1.0 / math.hypot(ny, nz)
    dy, dz = ny * inv * thick, nz * inv * thick
    top_pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)]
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

    # 1. Walls: stone foundation + log cabin volume + two triangular gables
    c_w = blockout_coll(sc, "walls")
    bm = bmesh.new()
    box(bm, (0.0, 0.0, 0.5 * FOUND_Z_TOP), (FOUND_HALF_X * 2.0, FOUND_HALF_Y * 2.0, FOUND_Z_TOP))
    wall_h = WALL_TOP_Z - FOUND_Z_TOP
    box(bm, (0.0, 0.0, FOUND_Z_TOP + 0.5 * wall_h), ((WALL_HALF_X + LOG_PROTRUDE_X) * 2.0, (WALL_HALF_Y + LOG_PROTRUDE_Y) * 2.0, wall_h))
    for sx in (-1.0, 1.0):
        x0, x1 = sx * WALL_HALF_X - 0.12, sx * WALL_HALF_X + 0.12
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
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BN_blk_walls", bm, c_w, [M("log")])

    # 2. Openings: wide double barn doorway frame + loft hatch frame
    c_o = blockout_coll(sc, "openings")
    bm = bmesh.new()
    box(bm, (WALL_HALF_X + 0.12, 0.0, 0.5 * (DOOR_Z0 + DOOR_FRAME_Z1)), (0.38, DOOR_Y1 - DOOR_Y0, DOOR_FRAME_Z1 - DOOR_Z0))
    box(bm, (WALL_HALF_X + 0.10, 0.0, 0.5 * (LOFT_Z0 + LOFT_Z1)), (0.30, LOFT_Y1 - LOFT_Y0, LOFT_Z1 - LOFT_Z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BN_blk_openings", bm, c_o, [M("timber")])

    # 3. Interior: floor slab + loft tie beam seated into walls
    c_i = blockout_coll(sc, "interior")
    bm = bmesh.new()
    box(bm, (0.0, 0.0, 0.5 * (FOUND_Z_TOP + FLOOR_Z)), (6.30, 4.04, FLOOR_Z - FOUND_Z_TOP))
    box(bm, (0.0, 0.0, LOFT_FLOOR_Z), (6.30, 4.04, 0.14))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BN_blk_interior", bm, c_i, [M("char_wood")])

    # 4. Roof: full slopes with burned hole cut in front slope & notch on back ridge + crossed bargeboards
    c_r = blockout_coll(sc, "roof")
    bm = bmesh.new()
    # Front slope (-Y): left solid, right solid, lower sill strip under hole
    _add_slope_panel(bm, -EAVES_HALF_X, HOLE_F_X0, 0.0, EAVES_HALF_Y, -1.0, thick=0.16)
    _add_slope_panel(bm, HOLE_F_X1, EAVES_HALF_X, 0.0, EAVES_HALF_Y, -1.0, thick=0.16)
    _add_slope_panel(bm, HOLE_F_X0, 1.25, 2.05, EAVES_HALF_Y, -1.0, thick=0.16)
    _add_slope_panel(bm, 1.75, HOLE_F_X1, 2.05, EAVES_HALF_Y, -1.0, thick=0.16)
    # Back slope (+Y): left solid, right solid, lower slope under ridge notch
    _add_slope_panel(bm, -EAVES_HALF_X, NOTCH_B_X0, 0.0, EAVES_HALF_Y, +1.0, thick=0.16)
    _add_slope_panel(bm, NOTCH_B_X1, EAVES_HALF_X, 0.0, EAVES_HALF_Y, +1.0, thick=0.16)
    _add_slope_panel(bm, NOTCH_B_X0, NOTCH_B_X1, 0.56, EAVES_HALF_Y, +1.0, thick=0.16)
    # Ridge pole & charred purlins crossing front hole
    cylinder(bm, (-EAVES_HALF_X, 0.0, ROOF_RIDGE_Z - 0.02), (EAVES_HALF_X, 0.0, ROOF_RIDGE_Z - 0.02), 0.09, 0.09, segments=10)
    for y_p in (-0.65, -1.35, -1.95):
        cylinder(bm, (HOLE_F_X0 - 0.30, y_p, _roof_z(abs(y_p)) - 0.14), (HOLE_F_X1 + 0.30, y_p, _roof_z(abs(y_p)) - 0.14), 0.075, 0.075, segments=8)
    # Crossed bargeboards at both -X and +X gable peaks reaching FINIAL_H = 5.10
    for sx in (-1.0, 1.0):
        xx = sx * (EAVES_HALF_X + 0.015)
        beam(bm, (xx, -EAVES_HALF_Y, ROOF_EAVES_Z - 0.02), (xx, 0.36, FINIAL_H - 0.03), 0.07, 0.16)
        beam(bm, (xx, EAVES_HALF_Y, ROOF_EAVES_Z - 0.02), (xx, -0.36, FINIAL_H - 0.03), 0.07, 0.16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BN_blk_roof", bm, c_r, [M("plank")])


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
