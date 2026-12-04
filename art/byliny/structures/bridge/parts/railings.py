# Railings of the Byliny wooden road bridge: heavy rough-hewn wheel-guard curbs with
# forged iron U-straps, 10 chamfered square guard posts anchored into outriggers, 2 top
# rail beams terminating cleanly inside end posts, 10 miter-cut outer lateral knee braces,
# 4 longitudinal end braces with forged L-strap base shoes, and forged iron hardware.
# Shared dimensions come from dims.py.

import math
import bmesh
from mathutils import Vector

# Part-local construction dimensions (metres)
CURB_HALF_Y = 7.65          # curb spans Y = -7.65 .. +7.65 m (total 15.30 m)
CURB_NOSE_LEN = 0.24        # sloped chamfered end length at Y = +-7.65 m
CURB_NOSE_DROP = 0.105      # top drops 10.5 cm at sloped ends
CURB_SEAM_Y = 2.55          # butt-joint seams splitting each curb into 3 segments
CURB_SEAM_GAP = 0.010       # 10 mm real gap between timber segments
CURB_EMBED = 0.006          # 6 mm embed below Z_DECK_TOP so never floating
# Curb timber top sits 17 mm below Z_CURB_TOP so the 15 mm iron U-strap (+2 mm clearance)
# lands flush at Z_CURB_TOP (2.455 m) without overshooting the reference silhouette.
CURB_TIMBER_TOP_Z = Z_CURB_TOP - 0.017

POST_BOT_Z = Z_OUTRIG_BOT + 0.015   # 2.020 m: anchored solidly alongside outrigger
POST_CAP_H = 0.032                  # chamfered pyramidal cap height (3.088 .. 3.120 m)
POST_CAP_INSET = 0.032              # cap top narrows from 0.22 to 0.156 m

RAIL_THICK_X = 0.150        # narrower than POST_SIZE (0.22 m) -> 35 mm recess per side
# Terminate rails cleanly inside outer end posts (|Y| = 6.01..6.23 m), 15 mm clear of the
# longitudinal end braces that embed into the outer post face at |Y| = 6.215 m.
RAIL_END_Y = POST_YS[-1] + 0.080    # 6.200 m (recessed 30 mm inside outer post face 6.23 m)

# Outer lateral knee brace (measured outer slope from ref/front.png: (4.80, 2.21) -> (4.21, 2.89))
KNEE_THICK_Y = 0.140        # narrower than post (0.22) & outrigger (0.24)
KNEE_BOT_Z = Z_OUTRIG_TOP - 0.005   # 2.100 m: seated 5 mm into updated outrigger top (2.105 m)
KNEE_FOOT_OUT_X = 4.875     # outer toe on outrigger (OUTRIGGER_HALF_X - 0.085)
KNEE_FOOT_IN_X = 4.685      # inner heel on outrigger (0.190 m horiz -> 0.144 m perp)
KNEE_TOP_OUT_Z = 2.948      # top outer edge meeting post outer face
KNEE_TOP_IN_Z = 2.735       # top inner edge meeting post outer face
KNEE_POST_EMBED = 0.015     # seated 15 mm into post outer face

# Longitudinal end diagonal brace (matches ref/right.png slope into deck at END_BRACE_FOOT_Y)
END_BRACE_THICK_X = 0.140   # 5 mm narrower per side than top rail (0.150) -> zero coplanar
END_BRACE_BOT_Z = Z_DECK_TOP - 0.012
END_BRACE_FOOT_OUT_Y = END_BRACE_FOOT_Y
END_BRACE_FOOT_IN_Y = END_BRACE_FOOT_Y - 0.265
END_BRACE_TOP_OUT_Z = 2.895
END_BRACE_TOP_IN_Z = 2.730
END_BRACE_POST_EMBED = 0.015

# Forged iron strap & bolt hardware
STRAP_W = 0.080             # 80 mm wide forged iron band
STRAP_T = 0.015             # 15 mm thick forged iron
STRAP_CLEAR = 0.002         # 2 mm proud of timber -> zero coplanar overlap
STRAP_EMBED = 0.006         # 6 mm embed into deck planks so every strap is grounded
# 6 forged iron U-straps per side, all >= 0.51 m clear of posts; +-2.55 straps clamp butt joints
STRAP_YS = [-5.40, -2.55, -0.78, 0.78, 2.55, 5.40]

# Forged iron bent L-strap base shoes anchoring the 4 longitudinal end-brace feet onto the deck
SHOE_W_X = 0.104            # |X| = 4.048 .. 4.152 m (63 mm clear of curb at 3.985 m, flush on brace)
SHOE_T = 0.013              # 13 mm proud forged plate thickness
SHOE_SLOPE_EMBED = 0.003    # 3 mm seated into brace upper sloped face -> zero air gap
SHOE_DECK_EMBED = 0.005     # 5 mm seated below Z_DECK_TOP -> zero air gap over plank jitter
SHOE_LEN_SLOPE = 0.210      # length up the upper sloped face of the end brace
SHOE_LEN_DECK = 0.150       # length outward flat along the deck plank


def _add_quads_loft(bm, sections, mat_index=0):
    """Loft closed 4-vertex quad rings and cap both ends with quads (zero ngons)."""
    loops = [[bm.verts.new(p) for p in sec] for sec in sections]
    n = len(sections[0])
    faces = []
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index
            faces.append(f)
    f0 = bm.faces.new(list(reversed(loops[0])))
    f1 = bm.faces.new(loops[-1])
    f0.material_index = mat_index
    f1.material_index = mat_index
    faces.extend((f0, f1))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _rect_ring_y(cx, y, hx, z0, z1):
    return [
        (cx - hx, y, z0),
        (cx + hx, y, z0),
        (cx + hx, y, z1),
        (cx - hx, y, z1),
    ]


def _rect_ring_z(cx, cy, hx, hy, z):
    return [
        (cx - hx, cy - hy, z),
        (cx + hx, cy - hy, z),
        (cx + hx, cy + hy, z),
        (cx - hx, cy + hy, z),
    ]


def _build_curbs(col, mat_timber):
    bm = bmesh.new()
    hw = CURB_W * 0.5
    z_bot = Z_DECK_TOP - CURB_EMBED
    z_top = CURB_TIMBER_TOP_Z
    g = CURB_SEAM_GAP * 0.5

    # 3 heavy rough-hewn timber segments per side with sloped outer noses & 10 mm butt joints
    segments = [
        (-CURB_HALF_Y, -CURB_SEAM_Y - g, True, False),
        (-CURB_SEAM_Y + g, CURB_SEAM_Y - g, False, False),
        (CURB_SEAM_Y + g, CURB_HALF_Y, False, True),
    ]
    # Subdivide along Y at every U-strap and every post station for crisp Cycles vertex AO
    subdiv_ys = sorted({round(y, 4) for y in (list(STRAP_YS) + list(POST_YS))})

    for sx in (-1.0, 1.0):
        cx = sx * CURB_X
        for y0, y1, slope_lo, slope_hi in segments:
            y_flat_lo = y0 + CURB_NOSE_LEN if slope_lo else y0
            y_flat_hi = y1 - CURB_NOSE_LEN if slope_hi else y1

            secs = []
            if slope_lo:
                secs.append(_rect_ring_y(cx, y0, hw - 0.008, z_bot, z_top - CURB_NOSE_DROP))
                secs.append(_rect_ring_y(cx, y_flat_lo, hw, z_bot, z_top))
            else:
                secs.append(_rect_ring_y(cx, y0, hw, z_bot, z_top))

            for ys in subdiv_ys:
                if y_flat_lo + 0.05 < ys < y_flat_hi - 0.05:
                    secs.append(_rect_ring_y(cx, ys, hw, z_bot, z_top))

            if slope_hi:
                secs.append(_rect_ring_y(cx, y_flat_hi, hw, z_bot, z_top))
                secs.append(_rect_ring_y(cx, y1, hw - 0.008, z_bot, z_top - CURB_NOSE_DROP))
            else:
                secs.append(_rect_ring_y(cx, y1, hw, z_bot, z_top))

            _add_quads_loft(bm, secs)

    obj = obj_from_bm("BB_rail_curbs", bm, col, [mat_timber])
    add_bevel(obj, width=0.016, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def _build_posts(col, mat_timber):
    bm = bmesh.new()
    hs = POST_SIZE * 0.5
    z_cap_base = Z_POST_TOP - POST_CAP_H
    # Explicit Z rings so buried AO stops dead at Z_DECK_TOP and contact AO forms at every joint
    z_shaft_rings = [
        POST_BOT_Z,
        Z_DECK_TOP,
        Z_CURB_TOP,
        Z_RAIL_BOT,
        Z_RAIL_TOP,
        z_cap_base,
    ]

    for sx in (-1.0, 1.0):
        px = sx * POST_X
        for py in POST_YS:
            secs = [_rect_ring_z(px, py, hs, hs, z) for z in z_shaft_rings]
            secs.append(_rect_ring_z(px, py, hs - POST_CAP_INSET, hs - POST_CAP_INSET, Z_POST_TOP))
            _add_quads_loft(bm, secs)

    obj = obj_from_bm("BB_rail_posts", bm, col, [mat_timber])
    add_bevel(obj, width=0.009, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def _build_rails(col, mat_timber):
    bm = bmesh.new()
    hx = RAIL_THICK_X * 0.5
    hs = POST_SIZE * 0.5

    # Subdivide along Y at every post face (py +- 0.11 m) and every bay midpoint
    ys = {-RAIL_END_Y, RAIL_END_Y}
    for py in POST_YS:
        for yf in (py - hs, py + hs):
            if -RAIL_END_Y + 0.05 < yf < RAIL_END_Y - 0.05:
                ys.add(round(yf, 4))
    for i in range(len(POST_YS) - 1):
        ys.add(round(0.5 * (POST_YS[i] + POST_YS[i + 1]), 4))
    rail_ys = sorted(ys)

    for sx in (-1.0, 1.0):
        rx = sx * POST_X
        secs = [_rect_ring_y(rx, y, hx, Z_RAIL_BOT, Z_RAIL_TOP) for y in rail_ys]
        _add_quads_loft(bm, secs)

    obj = obj_from_bm("BB_rail_rails", bm, col, [mat_timber])
    add_bevel(obj, width=0.009, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def _brace_ring_xz(x_in, z_in, x_out, z_out, yc, hy):
    return [
        (x_in, yc - hy, z_in),
        (x_out, yc - hy, z_out),
        (x_out, yc + hy, z_out),
        (x_in, yc + hy, z_in),
    ]


def _brace_ring_yz(y_in, z_in, y_out, z_out, xc, hx):
    return [
        (xc - hx, y_in, z_in),
        (xc - hx, y_out, z_out),
        (xc + hx, y_out, z_out),
        (xc + hx, y_in, z_in),
    ]


def _build_braces(col, mat_timber):
    bm = bmesh.new()
    hs = POST_SIZE * 0.5
    x_post_face = POST_X + hs
    x_post_embed = x_post_face - KNEE_POST_EMBED
    y_post_face = POST_YS[-1] + hs
    y_post_embed = y_post_face - END_BRACE_POST_EMBED

    # 10 outer lateral diagonal knee braces (bottom seated 5 mm into updated Z_OUTRIG_TOP=2.105 m)
    # with midpoint AO subdivision ring so buried ends fade cleanly into bright center timber.
    hy_k = KNEE_THICK_Y * 0.5
    xk_out_mid = 0.5 * (KNEE_FOOT_OUT_X + x_post_embed)
    xk_in_mid = 0.5 * (KNEE_FOOT_IN_X + x_post_embed)
    zk_out_mid = 0.5 * (KNEE_BOT_Z + KNEE_TOP_OUT_Z)
    zk_in_mid = 0.5 * (KNEE_BOT_Z + KNEE_TOP_IN_Z)

    for sx in (-1.0, 1.0):
        for py in POST_YS:
            secs = [
                _brace_ring_xz(sx * KNEE_FOOT_IN_X, KNEE_BOT_Z, sx * KNEE_FOOT_OUT_X, KNEE_BOT_Z, py, hy_k),
                _brace_ring_xz(sx * xk_in_mid, zk_in_mid, sx * xk_out_mid, zk_out_mid, py, hy_k),
                _brace_ring_xz(sx * x_post_embed, KNEE_TOP_IN_Z, sx * x_post_embed, KNEE_TOP_OUT_Z, py, hy_k),
            ]
            _add_quads_loft(bm, secs)

    # 4 longitudinal end diagonal braces with midpoint AO subdivision ring
    # (enter outer end-post faces at |Y| = 6.23 m, embedded to 6.215 m -> 15 mm clear of rails!)
    hx_e = END_BRACE_THICK_X * 0.5
    ye_out_mid = 0.5 * (END_BRACE_FOOT_OUT_Y + y_post_embed)
    ye_in_mid = 0.5 * (END_BRACE_FOOT_IN_Y + y_post_embed)
    ze_out_mid = 0.5 * (END_BRACE_BOT_Z + END_BRACE_TOP_OUT_Z)
    ze_in_mid = 0.5 * (END_BRACE_BOT_Z + END_BRACE_TOP_IN_Z)

    for sx in (-1.0, 1.0):
        rx = sx * POST_X
        for sy in (-1.0, 1.0):
            secs = [
                _brace_ring_yz(sy * END_BRACE_FOOT_IN_Y, END_BRACE_BOT_Z, sy * END_BRACE_FOOT_OUT_Y, END_BRACE_BOT_Z, rx, hx_e),
                _brace_ring_yz(sy * ye_in_mid, ze_in_mid, sy * ye_out_mid, ze_out_mid, rx, hx_e),
                _brace_ring_yz(sy * y_post_embed, END_BRACE_TOP_IN_Z, sy * y_post_embed, END_BRACE_TOP_OUT_Z, rx, hx_e),
            ]
            _add_quads_loft(bm, secs)

    obj = obj_from_bm("BB_rail_braces", bm, col, [mat_timber])
    add_bevel(obj, width=0.008, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(obj, angle_deg=35)
    return obj


def _add_extruded_band_xz(bm, pts_in, pts_out, y_center, width_y, mat_index=0):
    """Build a closed quad strip extruded along Y from matching inner & outer 2D XZ curves."""
    y0 = y_center - width_y * 0.5
    y1 = y_center + width_y * 0.5
    n = len(pts_in)
    v_in0 = [bm.verts.new((x, y0, z)) for x, z in pts_in]
    v_out0 = [bm.verts.new((x, y0, z)) for x, z in pts_out]
    v_in1 = [bm.verts.new((x, y1, z)) for x, z in pts_in]
    v_out1 = [bm.verts.new((x, y1, z)) for x, z in pts_out]
    faces = []
    for i in range(n - 1):
        faces.append(bm.faces.new((v_in0[i], v_in1[i], v_in1[i + 1], v_in0[i + 1])))
        faces.append(bm.faces.new((v_out0[i], v_out0[i + 1], v_out1[i + 1], v_out1[i])))
        faces.append(bm.faces.new((v_in0[i], v_in0[i + 1], v_out0[i + 1], v_out0[i])))
        faces.append(bm.faces.new((v_in1[i], v_out1[i], v_out1[i + 1], v_in1[i + 1])))
    faces.append(bm.faces.new((v_in0[0], v_out0[0], v_out1[0], v_in1[0])))
    faces.append(bm.faces.new((v_in0[-1], v_in1[-1], v_out1[-1], v_out0[-1])))
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_extruded_band_yz(bm, pts_in, pts_out, x_center, width_x, mat_index=0):
    """Build a closed quad strip extruded along X from matching inner & outer 2D YZ curves."""
    x0 = x_center - width_x * 0.5
    x1 = x_center + width_x * 0.5
    n = len(pts_in)
    v_in0 = [bm.verts.new((x0, y, z)) for y, z in pts_in]
    v_out0 = [bm.verts.new((x0, y, z)) for y, z in pts_out]
    v_in1 = [bm.verts.new((x1, y, z)) for y, z in pts_in]
    v_out1 = [bm.verts.new((x1, y, z)) for y, z in pts_out]
    faces = []
    for i in range(n - 1):
        faces.append(bm.faces.new((v_in0[i], v_in1[i], v_in1[i + 1], v_in0[i + 1])))
        faces.append(bm.faces.new((v_out0[i], v_out0[i + 1], v_out1[i + 1], v_out1[i])))
        faces.append(bm.faces.new((v_in0[i], v_in0[i + 1], v_out0[i + 1], v_out0[i])))
        faces.append(bm.faces.new((v_in1[i], v_out1[i], v_out1[i + 1], v_in1[i + 1])))
    faces.append(bm.faces.new((v_in0[0], v_out0[0], v_out1[0], v_in1[0])))
    faces.append(bm.faces.new((v_in0[-1], v_in1[-1], v_out1[-1], v_out0[-1])))
    for f in faces:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def _add_chamfered_plate(bm, base_pos, normal, u_axis, len_u, len_v, proud, embed=0.003, bevel_in=0.003, mat_index=0):
    """Hand-forged beveled iron plate (12 tris): base seated `embed` into timber, top proud & chamfered."""
    n = Vector(normal).normalized()
    u = (Vector(u_axis) - n * Vector(u_axis).dot(n)).normalized()
    v = n.cross(u).normalized()
    p0 = Vector(base_pos) - n * embed
    p1 = Vector(base_pos) + n * proud
    hu0, hv0 = len_u * 0.5, len_v * 0.5
    hu1, hv1 = max(0.004, hu0 - bevel_in), max(0.004, hv0 - bevel_in)

    def _ring(c, hu, hv):
        return [
            c - u * hu - v * hv,
            c + u * hu - v * hv,
            c + u * hu + v * hv,
            c - u * hu + v * hv,
        ]

    _add_quads_loft(bm, [_ring(p0, hu0, hv0), _ring(p1, hu1, hv1)], mat_index=mat_index)


def _add_bolt_head(bm, base_pos, normal, size=0.026, height=0.013, embed=0.004, mat_index=0):
    """Hand-forged rose-head square pyramid bolt oriented along `normal` (6 tris, closed manifold)."""
    n = Vector(normal).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()
    p0 = Vector(base_pos) - n * embed
    apex = Vector(base_pos) + n * height
    h0 = size * 0.5
    vs = [bm.verts.new(p) for p in (
        p0 - u * h0 - v * h0,
        p0 + u * h0 - v * h0,
        p0 + u * h0 + v * h0,
        p0 - u * h0 + v * h0,
    )]
    vt = bm.verts.new(apex)
    fs = [
        bm.faces.new((vs[3], vs[2], vs[1], vs[0])),
        bm.faces.new((vs[0], vs[1], vt)),
        bm.faces.new((vs[1], vs[2], vt)),
        bm.faces.new((vs[2], vs[3], vt)),
        bm.faces.new((vs[3], vs[0], vt)),
    ]
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _add_square_bolt(bm, base_pos, normal, size=0.028, height=0.015, embed=0.004, mat_index=0):
    """Chunky flat-crowned forged square bolt head for prominent joints (12 tris)."""
    n = Vector(normal).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()
    p0 = Vector(base_pos) - n * embed
    p1 = Vector(base_pos) + n * height
    h0 = size * 0.5
    h1 = size * 0.34

    def _ring(c, h):
        return [c - u * h - v * h, c + u * h - v * h, c + u * h + v * h, c - u * h + v * h]

    _add_quads_loft(bm, [_ring(p0, h0), _ring(p1, h1)], mat_index=mat_index)


def _build_iron(col, mat_iron):
    bm_straps = bmesh.new()
    bm_bolts = bmesh.new()

    hw = CURB_W * 0.5
    cl = STRAP_CLEAR
    t = STRAP_T
    z_bot = Z_DECK_TOP - STRAP_EMBED
    z_top = CURB_TIMBER_TOP_Z

    # 1. 6 forged iron inverted U-straps per side (12 total), all >= 0.51 m clear of posts,
    #    snug (2 mm proud) with forged chamfered top corners hugging the beveled curb.
    #    Straps at Y = +-2.55 m directly straddle & clamp the 10 mm curb butt-joint seams.
    ch_in = 0.013
    ch_out = 0.020
    for sx in (-1.0, 1.0):
        cx = sx * CURB_X
        xi_lo = cx - hw - cl
        xi_hi = cx + hw + cl
        xo_lo = xi_lo - t
        xo_hi = xi_hi + t
        z_in_top = z_top + cl
        z_out_top = z_in_top + t
        in_dir = -sx

        pts_in = [
            (xi_lo, z_bot),
            (xi_lo, z_in_top - ch_in),
            (xi_lo + ch_in, z_in_top),
            (xi_hi - ch_in, z_in_top),
            (xi_hi, z_in_top - ch_in),
            (xi_hi, z_bot),
        ]
        pts_out = [
            (xo_lo, z_bot),
            (xo_lo, z_out_top - ch_out),
            (xo_lo + ch_out, z_out_top),
            (xo_hi - ch_out, z_out_top),
            (xo_hi, z_out_top - ch_out),
            (xo_hi, z_bot),
        ]

        x_in_face = xo_hi if sx < 0 else xo_lo
        x_out_face = xo_lo if sx < 0 else xo_hi
        z_side_bolt = 0.5 * (Z_DECK_TOP + z_top)

        for py in STRAP_YS:
            _add_extruded_band_xz(bm_straps, pts_in, pts_out, py, STRAP_W)
            if abs(abs(py) - CURB_SEAM_Y) < 0.01:
                # Butt-joint clamping strap: twin bolts straddling the 10 mm seam
                for dy_b in (-0.020, 0.020):
                    _add_bolt_head(bm_bolts, (cx, py + dy_b, z_out_top), (0, 0, 1), size=0.024, height=0.007)
                    _add_bolt_head(bm_bolts, (x_in_face, py + dy_b, z_side_bolt), (in_dir, 0, 0), size=0.022, height=0.010)
                    _add_bolt_head(bm_bolts, (x_out_face, py + dy_b, z_side_bolt), (sx, 0, 0), size=0.022, height=0.010)
            else:
                _add_bolt_head(bm_bolts, (cx, py, z_out_top), (0, 0, 1), size=0.026, height=0.007)
                _add_bolt_head(bm_bolts, (x_in_face, py, z_side_bolt), (in_dir, 0, 0), size=0.024, height=0.011)
                _add_bolt_head(bm_bolts, (x_out_face, py, z_side_bolt), (sx, 0, 0), size=0.024, height=0.011)

    # 2. Forged iron rail-to-post through-bolt washers & square heads on INNER face of all 10 posts
    z_rail_mid = 0.5 * (Z_RAIL_BOT + Z_RAIL_TOP)
    for sx in (-1.0, 1.0):
        px = sx * POST_X
        in_dir = -sx
        fx = px + in_dir * (POST_SIZE * 0.5)
        for py in POST_YS:
            _add_chamfered_plate(
                bm_straps,
                (fx, py, z_rail_mid),
                (in_dir, 0, 0),
                (0, 1, 0),
                0.072,
                0.072,
                proud=0.010,
                embed=0.003,
                bevel_in=0.004,
            )
            _add_square_bolt(bm_bolts, (fx + in_dir * 0.010, py, z_rail_mid), (in_dir, 0, 0), size=0.030, height=0.016)

    # 3. Forged iron bolt plates & foot clamps on all 10 lateral knee braces
    dx_k = KNEE_FOOT_OUT_X - (POST_X + POST_SIZE * 0.5 - KNEE_POST_EMBED)
    dz_k = KNEE_TOP_OUT_Z - KNEE_BOT_Z
    for sx in (-1.0, 1.0):
        x_pf = sx * (POST_X + POST_SIZE * 0.5)
        n_out = Vector((sx * dz_k, 0.0, dx_k)).normalized()
        t_dn = Vector((sx * dx_k, 0.0, -dz_k)).normalized()
        for py in POST_YS:
            z_on_slope = KNEE_TOP_OUT_Z - ((0.065 + KNEE_POST_EMBED) / dx_k) * dz_k
            p_hi = Vector((x_pf + sx * 0.065, py, z_on_slope))
            _add_chamfered_plate(
                bm_straps,
                p_hi,
                n_out,
                t_dn,
                0.110,
                0.080,
                proud=0.011,
                embed=0.003,
                bevel_in=0.004,
            )
            _add_square_bolt(bm_bolts, p_hi + n_out * 0.011, n_out, size=0.026, height=0.013)

            # Foot clamp seated cleanly on updated Z_OUTRIG_TOP = 2.105 m
            x_toe = sx * KNEE_FOOT_OUT_X
            z_ou = Z_OUTRIG_TOP
            _add_chamfered_plate(
                bm_straps,
                (x_toe + sx * 0.012, py, z_ou),
                (0, 0, 1),
                (1, 0, 0),
                0.058,
                KNEE_THICK_Y + 0.064,
                proud=0.012,
                embed=0.003,
                bevel_in=0.003,
            )
            for sy_b in (-1.0, 1.0):
                _add_bolt_head(
                    bm_bolts,
                    (x_toe + sx * 0.016, py + sy_b * (KNEE_THICK_Y * 0.5 + 0.016), z_ou + 0.012),
                    (0, 0, 1),
                    size=0.024,
                    height=0.012,
                )

    # 4. Forged iron bent L-strap base shoes bolted snugly onto the upper sloped face of the
    #    4 longitudinal end braces and flat onto the deck plank (|X| = 4.048..4.152 m,
    #    63 mm clear of curb at 3.985 m, ZERO air gap, ZERO corner overhang).
    y_post_embed = POST_YS[-1] + POST_SIZE * 0.5 - END_BRACE_POST_EMBED
    dy_e = END_BRACE_FOOT_OUT_Y - y_post_embed
    dz_e = END_BRACE_TOP_OUT_Z - END_BRACE_BOT_Z
    len_e = math.hypot(dy_e, dz_e)
    uy_e, uz_e = -dy_e / len_e, dz_e / len_e      # unit vector UP the brace upper sloped face
    ny_e, nz_e = dz_e / len_e, dy_e / len_e       # outward normal of brace upper sloped face
    y_toe = END_BRACE_FOOT_OUT_Y - (Z_DECK_TOP - END_BRACE_BOT_Z) * (dy_e / dz_e)

    z_deck_in = Z_DECK_TOP - SHOE_DECK_EMBED
    z_deck_out = Z_DECK_TOP + SHOE_T
    y_deck_end = y_toe + SHOE_LEN_DECK
    y_deck_sh = y_deck_end - 0.016

    s_bend_in = (z_deck_in - Z_DECK_TOP + SHOE_SLOPE_EMBED * nz_e) / uz_e
    s_bend_out = (z_deck_out - Z_DECK_TOP - SHOE_T * nz_e) / uz_e

    def _slope_pt(s, offset_n):
        return (y_toe + s * uy_e + offset_n * ny_e, Z_DECK_TOP + s * uz_e + offset_n * nz_e)

    s_top = SHOE_LEN_SLOPE
    s_top_sh = SHOE_LEN_SLOPE - 0.016
    pts_in_pos = [
        _slope_pt(s_top, -SHOE_SLOPE_EMBED),
        _slope_pt(s_top_sh, -SHOE_SLOPE_EMBED),
        _slope_pt(s_bend_in, -SHOE_SLOPE_EMBED),
        (y_deck_sh, z_deck_in),
        (y_deck_end, z_deck_in),
    ]
    pts_out_pos = [
        _slope_pt(s_top, 0.005),
        _slope_pt(s_top_sh, SHOE_T),
        _slope_pt(s_bend_out, SHOE_T),
        (y_deck_sh, z_deck_out),
        (y_deck_end, Z_DECK_TOP + 0.005),
    ]
    p_bolt_slope = _slope_pt(0.110, SHOE_T)
    y_bolt_deck = y_toe + 0.078

    for sx in (-1.0, 1.0):
        rx = sx * POST_X
        for sy in (-1.0, 1.0):
            pts_in = [(sy * y, z) for y, z in pts_in_pos]
            pts_out = [(sy * y, z) for y, z in pts_out_pos]
            _add_extruded_band_yz(bm_straps, pts_in, pts_out, rx, SHOE_W_X)
            n_eb = Vector((0.0, sy * ny_e, nz_e)).normalized()
            _add_square_bolt(bm_bolts, (rx, sy * p_bolt_slope[0], p_bolt_slope[1]), n_eb, size=0.026, height=0.013)
            _add_square_bolt(bm_bolts, (rx, sy * y_bolt_deck, z_deck_out), (0, 0, 1), size=0.026, height=0.013)

    obj_straps = obj_from_bm("BB_rail_iron_straps", bm_straps, col, [mat_iron])
    finish_shading(obj_straps, angle_deg=35)

    obj_bolts = obj_from_bm("BB_rail_iron_bolts", bm_bolts, col, [mat_iron])
    finish_shading(obj_bolts, angle_deg=35)
    return obj_straps, obj_bolts


def build(sc, col):
    mat_timber = M("timber")
    mat_iron = M("iron")
    _build_curbs(col, mat_timber)
    _build_posts(col, mat_timber)
    _build_rails(col, mat_timber)
    _build_braces(col, mat_timber)
    _build_iron(col, mat_iron)
