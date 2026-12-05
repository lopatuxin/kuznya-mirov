# Master script for the Byliny main burned log izba ("Разорённый хутор", Заросший тракт):
# Phase 1 calibration, Phase 2 blockout, Phase 3 assembly of parts.
# Run in live Blender after loading bm.py:
#   exec(open(r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\burnt_izba\burnt_izba.py", encoding="utf-8").read())
#   result = build("blockout")  # or build("parts")

import os
import math
import bpy
import bmesh
from mathutils import Vector

ASSET = r"c:\projects\kuznya-mirov\art\byliny\structures\farmstead\burnt_izba"
load_dims(ASSET)


def setup():
    sc = scene_for(SCENE)
    clear(coll(sc, "REF"))
    add_ref_view(
        sc,
        f"{SCENE}_ref_front",
        os.path.join(ASSET, "ref", "front.png"),
        "front",
        real=RIDGE_H,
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
        real=FINIAL_H,
        measure="height",
        anchor="bottom",
        tol=0.10,
        detail_only=False,
    )
    add_ref_view(
        sc,
        f"{SCENE}_ref_back",
        os.path.join(ASSET, "ref", "back.png"),
        "back",
        real=RIDGE_H,
        measure="height",
        anchor="bottom",
        tol=0.10,
        detail_only=False,
    )
    add_ruler(sc, 5.5, x=4.6, step=0.5)
    return sc


def _roof_z(y_abs):
    return ROOF_RIDGE_Z - ROOF_SLOPE * y_abs


def _add_slope_panel(bm, x0_eaves, x1_eaves, x0_ridge, x1_ridge, side_sign, thick=0.16):
    """Build a closed sloped roof prism on front (side_sign=-1) or back (side_sign=+1)."""
    y_e = side_sign * EAVES_HALF_Y
    y_r = 0.0
    z_e = _roof_z(EAVES_HALF_Y)
    z_r = ROOF_RIDGE_Z
    # Normal pointing downward/inward perpendicular to slope
    ny = -side_sign * ROOF_SLOPE
    nz = -1.0
    inv = 1.0 / math.hypot(ny, nz)
    dy = ny * inv * thick
    dz = nz * inv * thick

    top_pts = [
        (x0_eaves, y_e, z_e),
        (x1_eaves, y_e, z_e),
        (x1_ridge, y_r, z_r),
        (x0_ridge, y_r, z_r),
    ]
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

    # 1. Walls: stone foundation + main log cabin volume + two triangular gables
    c_w = blockout_coll(sc, "walls")
    bm = bmesh.new()
    # Stone foundation base
    box(bm, (0.0, 0.0, 0.5 * FOUND_Z_TOP), (FOUND_HALF_X * 2.0, FOUND_HALF_Y * 2.0, FOUND_Z_TOP))
    # Main srub perimeter volume (outer protruding corner silhouette)
    wall_h = WALL_TOP_Z - FOUND_Z_TOP
    box(
        bm,
        (0.0, 0.0, FOUND_Z_TOP + 0.5 * wall_h),
        ((WALL_HALF_X + LOG_PROTRUDE_X) * 2.0, (WALL_HALF_Y + LOG_PROTRUDE_Y) * 2.0, wall_h),
    )
    # Slightly wider bottom sill course protruding slightly at X/Y corners
    box(
        bm,
        (0.0, 0.0, FOUND_Z_TOP + SILL_LOG_R),
        ((WALL_HALF_X + LOG_PROTRUDE_X + 0.08) * 2.0, (WALL_HALF_Y + LOG_PROTRUDE_Y + 0.05) * 2.0, SILL_LOG_R * 2.0),
    )
    # Triangular gables at X = +-WALL_HALF_X rising cleanly under the 42.1-deg roof underside
    for sx in (-1.0, 1.0):
        x0 = sx * WALL_HALF_X - LOG_R
        x1 = sx * WALL_HALF_X + LOG_R
        z_peak = ROOF_RIDGE_Z - 0.10
        z_base = WALL_TOP_Z - 0.05
        half_y_g = (z_peak - z_base) / ROOF_SLOPE
        tri0 = [
            bm.verts.new((x0, -half_y_g, z_base)),
            bm.verts.new((x0, half_y_g, z_base)),
            bm.verts.new((x0, 0.0, z_peak)),
        ]
        tri1 = [
            bm.verts.new((x1, -half_y_g, z_base)),
            bm.verts.new((x1, half_y_g, z_base)),
            bm.verts.new((x1, 0.0, z_peak)),
        ]
        bm.faces.new(tri0)
        bm.faces.new(list(reversed(tri1)))
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((tri0[i], tri0[j], tri1[j], tri1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI_blk_walls", bm, c_w, [M("log")])

    # 2. Openings: front 2-step stoop + doorway frame + 3 window frames (all intersecting walls)
    c_o = blockout_coll(sc, "openings")
    bm = bmesh.new()
    stoop_cx = 0.5 * (STOOP_X0 + STOOP_X1)
    stoop_w = STOOP_X1 - STOOP_X0
    # Lower and upper stoop steps (exact Z=0.000 bottom)
    box(bm, (stoop_cx, -2.21, 0.1125), (stoop_w, 0.52, 0.225))
    box(bm, (stoop_cx, -2.06, 0.3375), (stoop_w - 0.08, 0.38, 0.225))
    # Front doorway frame proud of front wall and seated into it
    door_cx = 0.5 * (DOOR_X0 + DOOR_X1)
    box(bm, (door_cx, -WALL_HALF_Y - 0.16, 0.5 * (DOOR_Z0 + DOOR_FRAME_Z1)), (DOOR_X1 - DOOR_X0, 0.50, DOOR_FRAME_Z1 - DOOR_Z0))
    # Front boarded window frame seated into wall
    box(bm, (0.5 * (WIN_F_X0 + WIN_F_X1), -WALL_HALF_Y - 0.16, 0.5 * (WIN_F_Z0 + WIN_F_Z1)), (WIN_F_X1 - WIN_F_X0, 0.50, WIN_F_Z1 - WIN_F_Z0))
    # Right gable window frame seated into wall
    box(bm, (WALL_HALF_X + 0.16, 0.5 * (WIN_R_Y0 + WIN_R_Y1), 0.5 * (WIN_R_Z0 + WIN_R_Z1)), (0.50, WIN_R_Y1 - WIN_R_Y0, WIN_R_Z1 - WIN_R_Z0))
    # Back window frame seated into wall
    box(bm, (0.5 * (WIN_B_X0 + WIN_B_X1), WALL_HALF_Y + 0.16, 0.5 * (WIN_B_Z0 + WIN_B_Z1)), (WIN_B_X1 - WIN_B_X0, 0.50, WIN_B_Z1 - WIN_B_Z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI_blk_openings", bm, c_o, [M("timber")])

    # 3. Interior: floor slab + corner stove base
    c_i = blockout_coll(sc, "interior")
    bm = bmesh.new()
    box(bm, (0.0, 0.0, 0.5 * (FOUND_Z_TOP + FLOOR_Z)), (WALL_HALF_X * 1.9, WALL_HALF_Y * 1.8, FLOOR_Z - FOUND_Z_TOP))
    box(bm, (-2.15, 0.85, FLOOR_Z + 0.55), (1.35, 1.15, 1.10))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI_blk_interior", bm, c_i, [M("char_wood")])

    # 4. Roof: front and back intact burned slope caps + connected purlins/rafters across central breach
    c_r = blockout_coll(sc, "roof")
    bm = bmesh.new()
    # Front slope (-Y): left cap and right cap
    _add_slope_panel(bm, -EAVES_HALF_X, BREACH_F_EAVES_X0, -EAVES_HALF_X, BREACH_F_RIDGE_X0, -1.0, thick=0.22)
    _add_slope_panel(bm, BREACH_F_EAVES_X1, EAVES_HALF_X, BREACH_F_RIDGE_X1, EAVES_HALF_X, -1.0, thick=0.22)
    # Back slope (+Y): left (-X) cap and right (+X) cap
    _add_slope_panel(bm, -EAVES_HALF_X, BREACH_B_EAVES_X0, -EAVES_HALF_X, BREACH_B_RIDGE_X0, +1.0, thick=0.22)
    _add_slope_panel(bm, BREACH_B_EAVES_X1, EAVES_HALF_X, BREACH_B_RIDGE_X1, EAVES_HALF_X, +1.0, thick=0.22)
    # Ridge pole caps on intact ends (top Z = 5.06 m)
    cylinder(bm, (-EAVES_HALF_X - 0.02, 0.0, ROOF_RIDGE_Z + 0.01), (BREACH_F_RIDGE_X0 + 0.15, 0.0, ROOF_RIDGE_Z + 0.01), 0.09, 0.08, segments=10)
    cylinder(bm, (BREACH_F_RIDGE_X1 - 0.15, 0.0, ROOF_RIDGE_Z + 0.01), (EAVES_HALF_X + 0.02, 0.0, ROOF_RIDGE_Z + 0.01), 0.09, 0.08, segments=10)
    # Charred purlins anchored deep into intact roof caps/gables
    for yp, zp in PURLIN_STATIONS[1:5]:
        cylinder(bm, (-3.30, yp, zp), (0.65, yp, zp), 0.08, 0.065, segments=8)
        cylinder(bm, (0.95, yp, zp), (3.30, yp, zp), 0.065, 0.08, segments=8)
    # Charred rafters across breach anchored into wall top plate and purlins
    beam(bm, (-0.82, -WALL_HALF_Y, WALL_TOP_Z - 0.06), (-0.75, 0.0, ROOF_RIDGE_Z - 0.06), 0.12, 0.12)
    beam(bm, (0.55, -WALL_HALF_Y, WALL_TOP_Z - 0.06), (0.05, 0.0, ROOF_RIDGE_Z - 0.06), 0.12, 0.12)
    beam(bm, (0.02, WALL_HALF_Y, WALL_TOP_Z - 0.06), (0.02, 0.0, ROOF_RIDGE_Z - 0.06), 0.12, 0.12)
    beam(bm, (-0.80, WALL_HALF_Y, WALL_TOP_Z - 0.06), (-0.80, 0.0, ROOF_RIDGE_Z - 0.06), 0.12, 0.12)
    # Crossed bargeboard finial tips just outside slope X (+-3.935) to avoid coplanar overlap
    for sx in (-1.0, 1.0):
        xx = sx * (EAVES_HALF_X + 0.025)
        beam(bm, (xx, -EAVES_HALF_Y, ROOF_EAVES_Z - 0.06), (xx, 0.08, FINIAL_H - 0.07), 0.06, 0.16)
        beam(bm, (xx, EAVES_HALF_Y, ROOF_EAVES_Z - 0.06), (xx, -0.08, FINIAL_H - 0.07), 0.06, 0.16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj_from_bm("BI_blk_roof", bm, c_r, [M("plank")])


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
