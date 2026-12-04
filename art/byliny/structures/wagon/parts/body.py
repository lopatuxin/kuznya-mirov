# Wooden wagon box (body) of the Byliny raided merchant wagon ("Заросший тракт"):
# heavy under-bed sills, beveled oak floor planks, flared 4-plank side walls with recessed
# seam-backer splines (zero see-through gaps), solid top rails, 6 outer vertical stanchions per side,
# 8 interior canopy hoop-pocket cleats, projecting driver's footboard, front plank bulkhead with
# 2 iron straps, hinged rear tailgate with 2 tapered iron hinge straps and corner slide-latches,
# forged iron corner L-brackets, stanchion cap plates, hollow forged eye-hooks, and continuous
# smooth zig-zag braided hemp rope lacing with along-curve metre UVs.

import math
import random
import bpy
import bmesh
from mathutils import Vector

# Box & flare constants anchored to dims.py shared numbers
WALL_THICK = 0.030          # side/end plank nominal thickness (m)
WALL_PLANK_GAP = 0.0015     # tight 1.5 mm plank seams backed internally by dark timber splines
FOOT_PLANK_GAP = 0.003      # crisp 3 mm seam between projecting footboard planks (backed underneath)
SILL_BOT_Z = 0.712          # bottom of heavy under-bed longitudinal sills (seats onto bolsters at 0.725..0.730)
FLOOR_BOT_Z = 0.752         # bottom of longitudinal floorboards (overlaps inner sills cleanly)
SIDE_PLANK_BOT_Z = 0.782    # bottom of lowest flared side plank (12 mm embed into outer side sill 0.794)
SIDE_PLANK_TOP_Z = 1.196    # top of 4th flared side plank (10 mm embed into top rail 1.186)
RAIL_BOT_Z = 1.186          # underside of heavy outer top rail
RAIL_TOP_Z = 1.254          # top of heavy outer top rail (blocks sky slit under scalloped canopy hem)

# Side flare profile (outer face of side planks; stays clear of inner wheel face 0.733 below Z=1.01)
X_PLANK_BOT = 0.650         # outer face |X| at Z = Z_BED_FLOOR (0.785)
X_PLANK_TOP = 0.734         # outer face |X| at Z = RAIL_BOT_Z (1.186)
STANCHION_PROUD = 0.016     # stanchion projection outside side planks (m; flush with top rail outer face)
STANCHION_INSET = 0.005     # penetration into side planks for solid contact (no coplanar faces)
RAIL_OUT_X = 0.750          # outer face |X| of solid top rail (seats canopy hem at 0.753, clears rope)
RAIL_IN_X = 0.690           # inner face |X| of solid top rail

# Longitudinal profile matching right.png (subtle outward rake on front & rear end walls)
Y_FRONT_BOT = -0.540        # front bulkhead outer face at Z = 0.80 (= Y_BOX_F)
Y_FRONT_TOP = -0.568        # front bulkhead/corner post outer face at Z = 1.186
Y_REAR_BOT = 2.486          # rear tailgate outer face at Z = 0.80 (inset behind rear bumper lip)
Y_REAR_TOP = 2.512          # rear tailgate/corner post outer face at Z = 1.186
Y_BUMPER_R = 2.532          # rear bed sill / bumper cross-beam rear face (blocks proud to 2.544)
Y_RAIL_F = -0.592           # front corner bracket front edge
Y_RAIL_R = 2.534            # rear corner bracket rear edge

# Projecting front driver's footboard
Y_FOOT_BRK_F = -0.746       # lower footboard sill front tip
Y_FOOT_TOP_F = -0.768       # overhanging upper footboard plank front edge
Z_FOOT_TOP_BOT = 0.800      # underside of footboard top planks
Z_FOOT_TOP_TOP = 0.854      # top of footboard top planks

# Wall vertical spans (shared between _build_walls and _build_seam_backers; strictly offset from 0.774/0.782)
ZF_BOT, ZF_TOP = 0.779, 1.236   # front bulkhead (embeds 6 mm below floor 0.785, 5 mm off corner post 0.774)
ZR_BOT, ZR_TOP = 0.760, 1.242   # rear tailgate (all 4 course seams >= 5 mm offset from side wall courses -> 0 coplanar)

# Rope & tie-hook shared centerline constants
ROPE_R = 0.0085             # braided hemp rope radius (8.5 mm)
ROPE_Z_PEAK = 1.2380        # peak centerline Z (tucks right into scalloped canvas hem tie dips 1.215..1.252)
ROPE_Z_DIP = 1.1380         # mid-swag catenary dip Z
ROPE_X_PEAK = 0.7695        # peak centerline |X| (inner 0.7610 clears canvas hem 0.7600 cleanly)
ROPE_X_DIP_EXTRA = 0.0065   # smooth outward bow across swag (mid-swag |X|=0.7760, clears bolts/stanchions)


def _x_wall_out(z):
    t = (z - Z_BED_FLOOR) / (RAIL_BOT_Z - Z_BED_FLOOR)
    return X_PLANK_BOT + (X_PLANK_TOP - X_PLANK_BOT) * t


def _y_front(z):
    # Linear rake without lower clamp so all front planks, splines, and iron straps share one parallel plane family
    t = min(1.0, (z - 0.80) / (RAIL_BOT_Z - 0.80))
    return Y_FRONT_BOT + (Y_FRONT_TOP - Y_FRONT_BOT) * t


def _y_rear(z):
    # Linear rake without lower clamp so all rear planks, splines, and hinge straps share one parallel plane family
    t = min(1.0, (z - 0.80) / (RAIL_BOT_Z - 0.80))
    return Y_REAR_BOT + (Y_REAR_TOP - Y_REAR_BOT) * t


def _subdiv_quad_prism(bm, ring_fn, stations, mat_index=0):
    """Loft a 4-point cross-section across `stations` values with quad caps (0 ngons)."""
    loops = []
    for s in stations:
        pts = ring_fn(s)
        loops.append([bm.verts.new(p) for p in pts])
    fs = []
    for a, b in zip(loops, loops[1:]):
        for i in range(4):
            j = (i + 1) % 4
            fs.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    fs.append(bm.faces.new(list(reversed(loops[0]))))
    fs.append(bm.faces.new(loops[-1]))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _subdiv_box(bm, x0, x1, y0, y1, z0, z1, nx=1, ny=1, nz=1, mat_index=0):
    """Axis-aligned solid box subdivided along its longest requested axis (pure quads)."""
    if ny >= nx and ny >= nz:
        ts = [y0 + (y1 - y0) * i / ny for i in range(ny + 1)]
        return _subdiv_quad_prism(
            bm,
            lambda y: [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)],
            ts,
            mat_index=mat_index,
        )
    elif nx >= nz:
        ts = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
        return _subdiv_quad_prism(
            bm,
            lambda x: [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)],
            ts,
            mat_index=mat_index,
        )
    else:
        ts = [z0 + (z1 - z0) * i / nz for i in range(nz + 1)]
        return _subdiv_quad_prism(
            bm,
            lambda z: [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)],
            ts,
            mat_index=mat_index,
        )


def _ortho_frame(axis):
    ax = Vector(axis).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(ax.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u).normalized()
    return ax, u, v


def _forged_rivet(bm, base_center, normal, radius=0.011, height=0.007, embed=0.003, mat_index=0):
    """Closed manifold forged pyramid/dome wrought-iron bolt head (6 tris, 0 ngons)."""
    n, u, v = _ortho_frame(normal)
    c = Vector(base_center)
    phase = math.pi * 0.25
    r0 = [
        bm.verts.new(
            c - n * embed
            + (u * math.cos(phase + 2 * math.pi * i / 4) + v * math.sin(phase + 2 * math.pi * i / 4)) * radius
        )
        for i in range(4)
    ]
    v_top = bm.verts.new(c + n * height)
    fs = [bm.faces.new((r0[3], r0[2], r0[1], r0[0]))]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((r0[i], r0[j], v_top)))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _capped_cylinder(bm, p0, p1, r0, r1=None, segs=6, mat_index=0):
    """Tapered cylinder with pole-triangulated end caps (0 ngons, closed manifold)."""
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    ax, u, v = _ortho_frame(p1 - p0)
    a = [
        bm.verts.new(p0 + (u * math.cos(2 * math.pi * i / segs) + v * math.sin(2 * math.pi * i / segs)) * r0)
        for i in range(segs)
    ]
    b = [
        bm.verts.new(p1 + (u * math.cos(2 * math.pi * i / segs) + v * math.sin(2 * math.pi * i / segs)) * r1)
        for i in range(segs)
    ]
    va = bm.verts.new(p0)
    vb = bm.verts.new(p1)
    fs = []
    for i in range(segs):
        j = (i + 1) % segs
        fs.append(bm.faces.new((a[i], a[j], b[j], b[i])))
        fs.append(bm.faces.new((a[j], a[i], va)))
        fs.append(bm.faces.new((b[i], b[j], vb)))
    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _tube_along_path(bm, pts, radius=0.011, segs=6, mat_index=0, uv_layer=None):
    """Smooth closed tube swept along 3D polyline with parallel-transport frames, clean caps (0 ngons),
    and optional continuous along-curve metre UVs (u = arc-length in m, v = circumference in m)."""
    vecs = [Vector(p) for p in pts]
    n_pts = len(vecs)
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == n_pts - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        tangents.append(t)

    s_arc = [0.0]
    for a, b in zip(vecs, vecs[1:]):
        s_arc.append(s_arc[-1] + (b - a).length)
    circ = 2.0 * math.pi * radius

    _, u, v = _ortho_frame(tangents[0])
    loops = []
    for i, (p, t) in enumerate(zip(vecs, tangents)):
        if i > 0:
            u = u - t * u.dot(t)
            if u.length < 1e-6:
                _, u, v = _ortho_frame(t)
            else:
                u.normalize()
                v = t.cross(u).normalized()
        ring_v = [
            bm.verts.new(
                p + (u * math.cos(2 * math.pi * k / segs) + v * math.sin(2 * math.pi * k / segs)) * radius
            )
            for k in range(segs)
        ]
        loops.append(ring_v)

    fs = []
    for i in range(n_pts - 1):
        a, b = loops[i], loops[i + 1]
        u0, u1 = s_arc[i], s_arc[i + 1]
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((a[k], a[k2], b[k2], b[k]))
            if uv_layer is not None:
                v0 = circ * k / segs
                v1 = circ * (k + 1) / segs
                for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                    lp[uv_layer].uv = uv
            fs.append(f)

    if segs == 3:
        fs.append(bm.faces.new((loops[0][2], loops[0][1], loops[0][0])))
        fs.append(bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2])))
    elif segs == 4:
        fs.append(bm.faces.new((loops[0][3], loops[0][2], loops[0][1], loops[0][0])))
        fs.append(bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2], loops[-1][3])))
    else:
        v0 = bm.verts.new(vecs[0])
        v1 = bm.verts.new(vecs[-1])
        u_end = s_arc[-1]
        for k in range(segs):
            k2 = (k + 1) % segs
            f0 = bm.faces.new((loops[0][k2], loops[0][k], v0))
            f1 = bm.faces.new((loops[-1][k], loops[-1][k2], v1))
            if uv_layer is not None:
                va = circ * k / segs
                vb = circ * (k + 1) / segs
                for lp, uv in zip(f0.loops, ((0.0, vb), (0.0, va), (-radius, circ * 0.5))):
                    lp[uv_layer].uv = uv
                for lp, uv in zip(f1.loops, ((u_end, va), (u_end, vb), (u_end + radius, circ * 0.5))):
                    lp[uv_layer].uv = uv
            fs.append(f0)
            fs.append(f1)

    for f in fs:
        f.material_index = mat_index
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def _build_frame(col):
    """Heavy under-bed sills, end beams, top rails, 12 stanchions, 4 corner posts, and 8 hoop-pocket cleats."""
    bm = bmesh.new()

    # 1. Two main under-bed longitudinal chassis sills (project proud through front footboard apron to -0.750,
    #    seat cleanly onto undercarriage bolsters at Z=0.725..0.730).
    for sx in (-1.0, 1.0):
        xc = sx * 0.525
        _subdiv_box(bm, xc - 0.038, xc + 0.038, Y_FOOT_BRK_F - 0.004, 2.465, SILL_BOT_Z, 0.770, ny=3)

    # 2. Two heavy outer side bed sills (4 stations along length; mortise cleanly into front & rear cross-sills)
    for sx in (-1.0, 1.0):
        x_in = sx * 0.585
        x_out = sx * 0.666
        xa, xb = (x_in, x_out) if sx > 0 else (x_out, x_in)
        _subdiv_box(bm, xa, xb, -0.565, 2.465, SILL_BOT_Z + 0.006, 0.794, ny=4)

    # 3. Exposed front & rear wide transverse cross-sills + rear bumper sill blocks (0 coplanar)
    _subdiv_box(bm, -0.682, 0.682, -0.602, -0.498, 0.706, 0.774, nx=1)
    _subdiv_box(bm, -0.680, 0.680, 2.448, Y_BUMPER_R, 0.706, 0.780, nx=1)
    n_blocks = 5
    bw_tot = 1.336
    bgap = 0.012
    bw = (bw_tot - bgap * (n_blocks - 1)) / n_blocks
    for k in range(n_blocks):
        bx0 = -bw_tot * 0.5 + k * (bw + bgap)
        bx1 = bx0 + bw
        _subdiv_box(bm, bx0, bx1, Y_BUMPER_R - 0.008, Y_BUMPER_R + 0.012, 0.714, 0.774, nx=1)

    # 4. Exposed projecting front footboard apron beam
    _subdiv_box(bm, -0.606, 0.606, Y_FOOT_BRK_F + 0.004, -0.676, 0.722, 0.794, nx=2)

    # 5. Solid outer top rail beams (4 stations along length for clean Cycles AO baking)
    for sx in (-1.0, 1.0):
        xa, xb = (RAIL_IN_X, RAIL_OUT_X) if sx > 0 else (-RAIL_OUT_X, -RAIL_IN_X)
        _subdiv_box(bm, xa, xb, Y_RAIL_F + 0.008, Y_RAIL_R - 0.008, RAIL_BOT_Z, RAIL_TOP_Z, ny=4)

    # 6. Six vertical chamfered outer side stanchions per side at STANCHION_YS
    z_st = [0.772, 1.202]
    for sx in (-1.0, 1.0):
        for idx, ys in enumerate(STANCHION_YS):
            is_front = idx == 0
            is_rear = idx == len(STANCHION_YS) - 1
            half_w = 0.036 if (is_front or is_rear) else 0.034

            def _st_ring(z, sx=sx, ys=ys, is_front=is_front, is_rear=is_rear, half_w=half_w):
                xo = _x_wall_out(z) + STANCHION_PROUD
                xi = _x_wall_out(z) - STANCHION_INSET
                if is_front:
                    yf = _y_front(z)
                    y0, y1 = yf, yf + 2.0 * half_w
                elif is_rear:
                    yr = _y_rear(z)
                    y0, y1 = yr - 2.0 * half_w, yr
                else:
                    y0, y1 = ys - half_w, ys + half_w
                x0, x1 = (xi, xo) if sx > 0 else (-xo, -xi)
                return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]

            _subdiv_quad_prism(bm, _st_ring, z_st)

    # 7. Four interior corner posts tying floor, side planks, and end bulkheads cleanly inside
    z_in = [0.774, 1.198]
    for sx in (-1.0, 1.0):
        for is_front in (True, False):
            def _in_ring(z, sx=sx, is_front=is_front):
                xw = _x_wall_out(z) - WALL_THICK
                x_in = xw - 0.036
                x_out = xw + 0.008
                if is_front:
                    yb = _y_front(z) + WALL_THICK
                    y0, y1 = yb - 0.002, yb + 0.044
                else:
                    yb = _y_rear(z) - WALL_THICK
                    y0, y1 = yb - 0.044, yb + 0.002
                x0, x1 = (x_in, x_out) if sx > 0 else (-x_out, -x_in)
                return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]

            _subdiv_quad_prism(bm, _in_ring, z_in)

    # 8. Eight interior wooden hoop-pocket cleats at HOOP_YS (56 x 40 x 96 mm, Z = 1.124..1.220)
    #    Seats each canopy bent-wood hoop foot (Z=1.135..1.250, |X|=0.667..0.720, width 38 mm)
    #    inside a visible chamfered oak carpentry socket on the inner side wall (0 coplanar with corner posts).
    z_hp = [1.124, 1.220]
    for sx in (-1.0, 1.0):
        for hy in (HOOP_YS[0], HOOP_YS[1], HOOP_YS[2], 2.390):
            def _hp_ring(z, sx=sx, hy=hy):
                xw = _x_wall_out(z) - WALL_THICK
                x_in = xw - 0.044   # 14 mm wooden cheek inside hoop inner face (0.667), 8 mm clear of corner post
                x_out = xw + 0.005  # embeds 5 mm cleanly into side plank inner face
                y0, y1 = hy - 0.028, hy + 0.028  # 56 mm wide (9 mm cheek on each side of 38 mm hoop)
                x0, x1 = (x_in, x_out) if sx > 0 else (-x_out, -x_in)
                return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]

            _subdiv_quad_prism(bm, _hp_ring, z_hp)

    o = obj_from_bm("BW_body_frame", bm, col, [M("timber")])
    add_bevel(o, width=0.005, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _build_seam_backers(col):
    """Recessed dark timber seam-backer splines behind ALL floor & wall seams + hidden under-bed cross-sills."""
    bm = bmesh.new()

    # 0. Hidden under-bed transverse cross-sills & footboard under-brackets (cleanly offset >= 4 mm from sills)
    for yc in (Y_WHEEL_F, 0.95, Y_WHEEL_R):
        _subdiv_box(bm, -0.580, 0.580, yc - 0.052, yc + 0.052, 0.716, 0.756, nx=1)
    for sx in (-1.0, 1.0):
        xc = sx * 0.562
        _subdiv_box(bm, xc - 0.032, xc + 0.032, Y_FOOT_BRK_F + 0.014, -0.530, 0.764, 0.804, ny=1)

    # 1. Six recessed sub-floor seam backer tongues under the 6 floorboard joints
    n_fl = 7
    fl_span = 1.196
    fl_gap = 0.002
    fl_pw = (fl_span - fl_gap * (n_fl - 1)) / n_fl
    for k in range(n_fl - 1):
        xc = -fl_span * 0.5 + (k + 1) * fl_pw + (k + 0.5) * fl_gap
        _subdiv_box(bm, xc - 0.010, xc + 0.010, Y_FRONT_BOT + 0.022, Y_REAR_BOT - 0.018, 0.759, 0.771, ny=1)

    # 2. Six recessed side-wall spline strips (3 horizontal seams x 2 sides), 4 mm thick centered inside plank walls
    n_courses = 4
    z_span = SIDE_PLANK_TOP_Z - SIDE_PLANK_BOT_Z
    ch = (z_span - WALL_PLANK_GAP * (n_courses - 1)) / n_courses
    for sx in (-1.0, 1.0):
        for k in range(n_courses - 1):
            z_seam = SIDE_PLANK_BOT_Z + (k + 1) * ch + (k + 0.5) * WALL_PLANK_GAP
            za, zb = z_seam - 0.012, z_seam + 0.012
            yf = _y_front(z_seam) + 0.014
            yr = _y_rear(z_seam) - 0.014
            xa_out, xb_out = _x_wall_out(za) - 0.013, _x_wall_out(zb) - 0.013
            xa_in, xb_in = xa_out - 0.004, xb_out - 0.004

            def _side_spline(y, sx=sx, xa_in=xa_in, xa_out=xa_out, xb_in=xb_in, xb_out=xb_out, za=za, zb=zb):
                if sx > 0:
                    return [(xa_in, y, za), (xa_out, y, za), (xb_out, y, zb), (xb_in, y, zb)]
                else:
                    return [(-xa_out, y, za), (-xa_in, y, za), (-xb_in, y, zb), (-xb_out, y, zb)]

            _subdiv_quad_prism(bm, _side_spline, [yf, yr])

    # 3. Three recessed front-bulkhead spline strips (3 horizontal seams), 4 mm thick centered inside planks
    fh = (ZF_TOP - ZF_BOT - WALL_PLANK_GAP * 3) / 4.0
    for k in range(3):
        z_seam = ZF_BOT + (k + 1) * fh + (k + 0.5) * WALL_PLANK_GAP
        za, zb = z_seam - 0.012, z_seam + 0.012
        half_x = _x_wall_out(z_seam) - WALL_THICK + 0.018
        ya_out, yb_out = _y_front(za) + 0.008 + 0.010, _y_front(zb) + 0.008 + 0.010
        ya_in, yb_in = ya_out + 0.004, yb_out + 0.004

        def _front_spline(x, ya_out=ya_out, ya_in=ya_in, yb_out=yb_out, yb_in=yb_in, za=za, zb=zb):
            return [(x, ya_out, za), (x, ya_in, za), (x, yb_in, zb), (x, yb_out, zb)]

        _subdiv_quad_prism(bm, _front_spline, [-half_x, half_x])

    # 4. Three recessed rear-tailgate spline strips (3 horizontal seams), 4 mm thick centered inside planks
    rh = (ZR_TOP - ZR_BOT - WALL_PLANK_GAP * 3) / 4.0
    for k in range(3):
        z_seam = ZR_BOT + (k + 1) * rh + (k + 0.5) * WALL_PLANK_GAP
        za, zb = z_seam - 0.012, z_seam + 0.012
        half_x = _x_wall_out(z_seam) - WALL_THICK + 0.018
        ya_out, yb_out = _y_rear(za) - 0.006 - 0.013, _y_rear(zb) - 0.006 - 0.013
        ya_in, yb_in = ya_out - 0.004, yb_out - 0.004

        def _rear_spline(x, ya_in=ya_in, ya_out=ya_out, yb_in=yb_in, yb_out=yb_out, za=za, zb=zb):
            return [(x, ya_in, za), (x, ya_out, za), (x, yb_out, zb), (x, yb_in, zb)]

        _subdiv_quad_prism(bm, _rear_spline, [-half_x, half_x])

    # 5. One recessed spline under the single 3 mm seam between the two driver's footboard planks
    y_fb_mid = 0.5 * (Y_FOOT_TOP_F + (Y_FRONT_BOT + 0.012))
    _subdiv_box(bm, -0.606, 0.606, y_fb_mid - 0.012, y_fb_mid + 0.012, 0.818, 0.824, nx=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm("BW_body_seam_backers", bm, col, [M("timber")])
    finish_shading(o, angle_deg=35)
    return o


def _build_floor(col):
    """7 individual wide beveled longitudinal oak floor planks inside bed sills (4 stations along length)."""
    bm = bmesh.new()
    rnd = random.Random(101)
    n_planks = 7
    x_span = 1.196              # embeds 13 mm into outer side sills (0.585) -> 0 perimeter gaps after bevels
    floor_gap = 0.002           # crisp 2 mm seam backed underneath by recessed dark timber tongues
    pw = (x_span - floor_gap * (n_planks - 1)) / n_planks
    y0 = Y_FRONT_BOT + 0.014
    y1 = Y_REAR_BOT - 0.010
    for k in range(n_planks):
        x0 = -x_span * 0.5 + k * (pw + floor_gap)
        x1 = x0 + pw
        dz = rnd.uniform(-0.002, 0.002)
        _subdiv_box(bm, x0, x1, y0, y1, FLOOR_BOT_Z, Z_BED_FLOOR + dz, ny=4)

    o = obj_from_bm("BW_body_floor", bm, col, [M("plank")])
    add_bevel(o, width=0.004, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _build_walls(col):
    """Flared 4-plank side walls, front plank bulkhead, projecting footboard planks, rear tailgate."""
    bm = bmesh.new()
    rnd = random.Random(202)

    # 1. Left & right flared side walls: 4 horizontal beveled oak planks per side (1.5 mm backed seams)
    n_courses = 4
    z_span = SIDE_PLANK_TOP_Z - SIDE_PLANK_BOT_Z
    ch = (z_span - WALL_PLANK_GAP * (n_courses - 1)) / n_courses
    y_stations_frac = [0.0, 0.25, 0.50, 0.75, 1.0]

    for sx in (-1.0, 1.0):
        for k in range(n_courses):
            za = SIDE_PLANK_BOT_Z + k * (ch + WALL_PLANK_GAP)
            zb = za + ch
            dt = rnd.uniform(-0.002, 0.003)
            th = WALL_THICK + dt
            zm = 0.5 * (za + zb)
            yf = _y_front(zm) + 0.008
            yr = _y_rear(zm) - 0.008
            ys = [yf + (yr - yf) * f for f in y_stations_frac]

            xa_out, xb_out = _x_wall_out(za) + dt * 0.5, _x_wall_out(zb) + dt * 0.5
            xa_in, xb_in = xa_out - th, xb_out - th

            def _side_ring(y, sx=sx, xa_in=xa_in, xa_out=xa_out, xb_in=xb_in, xb_out=xb_out, za=za, zb=zb):
                if sx > 0:
                    return [(xa_in, y, za), (xa_out, y, za), (xb_out, y, zb), (xb_in, y, zb)]
                else:
                    return [(-xa_out, y, za), (-xa_in, y, za), (-xb_in, y, zb), (-xb_out, y, zb)]

            _subdiv_quad_prism(bm, _side_ring, ys)

    # 2. Front plank bulkhead wall: 4 horizontal beveled planks (1.5 mm backed seams, solid floor overlap)
    fh = (ZF_TOP - ZF_BOT - WALL_PLANK_GAP * 3) / 4.0
    x_fracs = [-1.0, -1.0 / 3.0, 1.0 / 3.0, 1.0]
    for k in range(4):
        za = ZF_BOT + k * (fh + WALL_PLANK_GAP)
        zb = za + fh
        dt = rnd.uniform(-0.002, 0.002)
        th = WALL_THICK + dt
        zm = 0.5 * (za + zb)
        half_x = _x_wall_out(zm) - WALL_THICK + 0.016
        ya_out, yb_out = _y_front(za) + 0.008, _y_front(zb) + 0.008
        ya_in, yb_in = ya_out + th, yb_out + th
        xs = [half_x * f for f in x_fracs]

        def _front_ring(x, ya_out=ya_out, ya_in=ya_in, yb_out=yb_out, yb_in=yb_in, za=za, zb=zb):
            return [(x, ya_out, za), (x, ya_in, za), (x, yb_in, zb), (x, yb_out, zb)]

        _subdiv_quad_prism(bm, _front_ring, xs)

    # 3. Projecting front driver's footboard: 2 wide beveled transverse planks (3 mm backed seam)
    y_fb_span = (Y_FRONT_BOT + 0.012) - Y_FOOT_TOP_F
    fb_w = (y_fb_span - FOOT_PLANK_GAP) * 0.5
    for k in range(2):
        ya = Y_FOOT_TOP_F + k * (fb_w + FOOT_PLANK_GAP)
        yb = ya + fb_w
        dz = rnd.uniform(-0.002, 0.002)
        _subdiv_box(bm, -0.618, 0.618, ya, yb, Z_FOOT_TOP_BOT, Z_FOOT_TOP_TOP + dz, nx=3)

    # 4. Rear plank tailgate: 4 horizontal beveled planks (1.5 mm backed seams, solid bumper/floor overlap)
    rh = (ZR_TOP - ZR_BOT - WALL_PLANK_GAP * 3) / 4.0
    for k in range(4):
        za = ZR_BOT + k * (rh + WALL_PLANK_GAP)
        zb = za + rh
        dt = rnd.uniform(-0.002, 0.002)
        th = WALL_THICK + dt
        zm = 0.5 * (za + zb)
        half_x = _x_wall_out(zm) - WALL_THICK + 0.016
        ya_out, yb_out = _y_rear(za) - 0.006, _y_rear(zb) - 0.006
        ya_in, yb_in = ya_out - th, yb_out - th
        xs = [half_x * f for f in x_fracs]

        def _rear_ring(x, ya_in=ya_in, ya_out=ya_out, yb_in=yb_in, yb_out=yb_out, za=za, zb=zb):
            return [(x, ya_in, za), (x, ya_out, za), (x, yb_out, zb), (x, yb_in, zb)]

        _subdiv_quad_prism(bm, _rear_ring, xs)

    o = obj_from_bm("BW_body_walls", bm, col, [M("plank")])
    add_bevel(o, width=0.004, segments=1, limit='ANGLE', angle_deg=35)
    finish_shading(o, angle_deg=35)
    return o


def _rope_peak_ys():
    """7 tie-hook Y stations along each side rail (unified with canopy.py _TIE_YS, clear of iron plates)."""
    return [-0.460, 0.040, 0.450, 0.990, 1.490, 2.020, 2.410]


def _build_iron(col):
    """Forged iron straps, brackets, hinge leaves, and slide-latches (pure quads -> 0 ngons after bevel)."""
    bm = bmesh.new()
    plate_t = 0.006
    corner_top_z = 1.244        # sits flush to top rail bevel, strictly 4 mm below end hem (1.248)
    cap_top_z = 1.241           # strictly 3 mm below scalloped hem dip (1.244) -> zero cloth clipping

    # 1. Four upper corner forged iron L-brackets wrapping top rail ends (side + end return arms, 0 coplanar)
    for sx in (-1.0, 1.0):
        for is_front in (True, False):
            x_in = sx * (RAIL_OUT_X - 0.004)
            x_out = sx * (RAIL_OUT_X + plate_t)
            xa, xb = (x_in, x_out) if sx > 0 else (x_out, x_in)
            if is_front:
                ya, yb = Y_RAIL_F, Y_RAIL_F + 0.092
                ye0, ye1 = Y_RAIL_F - 0.005, Y_RAIL_F + 0.004
            else:
                ya, yb = Y_RAIL_R - 0.092, Y_RAIL_R
                ye0, ye1 = Y_RAIL_R - 0.004, Y_RAIL_R + 0.005
            _subdiv_box(bm, xa, xb, ya, yb, RAIL_BOT_Z - 0.002, corner_top_z, ny=1)

            xe_in = sx * (RAIL_OUT_X - 0.096)
            xe_out = sx * (RAIL_OUT_X + 0.002)
            xe0, xe1 = (xe_in, xe_out) if sx > 0 else (xe_out, xe_in)
            _subdiv_box(bm, xe0, xe1, ye0, ye1, RAIL_BOT_Z + 0.001, corner_top_z - 0.001, nx=1)

    # 2. Eight interior stanchion top cap plates (4 interior stanchions x 2 sides, cleanly below canvas hem)
    for sx in (-1.0, 1.0):
        x_in = sx * (RAIL_OUT_X - 0.004)
        x_out = sx * (RAIL_OUT_X + plate_t)
        xa, xb = (x_in, x_out) if sx > 0 else (x_out, x_in)
        for ys in STANCHION_YS[1:-1]:
            _subdiv_box(bm, xa, xb, ys - 0.040, ys + 0.040, RAIL_BOT_Z + 0.002, cap_top_z, ny=1)

    # 3. Front bulkhead 2 vertical forged iron strap bars (matching front.png & hero_3q.png)
    z_fstrap = [0.845, 1.225]
    for sx in (-1.0, 1.0):
        xc = sx * 0.310
        hw = 0.036

        def _fstrap_ring(z, xc=xc, hw=hw):
            yo = _y_front(z) + 0.008
            return [
                (xc - hw, yo - 0.012, z),
                (xc + hw, yo - 0.012, z),
                (xc + hw, yo + 0.004, z),
                (xc - hw, yo + 0.004, z),
            ]

        _subdiv_quad_prism(bm, _fstrap_ring, z_fstrap)

    # 4. Rear tailgate 2 tapered vertical forged iron hinge straps (integrated knuckle neck) & lower sill plates
    rstrap_st = [
        (0.796, 0.052, _y_rear(0.796) - 0.012, Y_BUMPER_R + 0.016),
        (0.822, 0.052, _y_rear(0.822) - 0.010, _y_rear(0.822) + 0.008),
        (1.172, 0.025, _y_rear(1.172) - 0.010, _y_rear(1.172) + 0.008),
        (1.200, 0.012, _y_rear(1.200) - 0.010, _y_rear(1.200) + 0.008),
    ]
    for sx in (-1.0, 1.0):
        xc = sx * 0.365
        _subdiv_box(bm, xc - 0.064, xc + 0.064, Y_BUMPER_R + 0.004, Y_BUMPER_R + 0.022, 0.720, 0.794, nx=1)

        def _rstrap_ring(st, xc=xc):
            z, hw, y_in, y_out = st
            return [
                (xc - hw, y_in, z),
                (xc + hw, y_in, z),
                (xc + hw, y_out, z),
                (xc - hw, y_out, z),
            ]

        _subdiv_quad_prism(bm, _rstrap_ring, rstrap_st)

    # 5. Rear upper corner iron slide-latch bars & vertical corner keeper straps (matching back.png)
    z_lkeep = [1.005, 1.225]
    for sx in (-1.0, 1.0):
        def _lkeep_ring(z, sx=sx):
            xc = sx * (_x_wall_out(z) - 0.036)
            yo = _y_rear(z)
            return [
                (xc - 0.022, yo - 0.004, z),
                (xc + 0.022, yo - 0.004, z),
                (xc + 0.022, yo + 0.014, z),
                (xc - 0.022, yo + 0.014, z),
            ]

        _subdiv_quad_prism(bm, _lkeep_ring, z_lkeep)

        yo_bar = _y_rear(1.182) - 0.002
        x_outer = sx * (_x_wall_out(1.182) - 0.006)
        x_neck = sx * 0.460
        x_tip = sx * 0.422
        latch_st = [
            (x_outer, 0.018, 0.020),
            (x_neck, 0.019, 0.022),
            (x_tip, 0.013, 0.025),
        ]
        if sx < 0:
            latch_st = list(reversed(latch_st))

        def _latch_ring(st, yo_bar=yo_bar):
            xx, hz, dy = st
            return [
                (xx, yo_bar, 1.181 - hz),
                (xx, yo_bar + dy, 1.181 - hz),
                (xx, yo_bar + dy, 1.181 + hz),
                (xx, yo_bar, 1.181 + hz),
            ]

        _subdiv_quad_prism(bm, _latch_ring, latch_st)
        x_st = sx * 0.550
        _subdiv_box(bm, x_st - 0.016, x_st + 0.016, yo_bar - 0.006, yo_bar + 0.032, 1.152, 1.210, nz=1)

    o = obj_from_bm("BW_body_iron", bm, col, [M("iron")])
    add_bevel(o, width=0.002, segments=1, limit='ANGLE', angle_deg=40)
    finish_shading(o, angle_deg=40)
    return o


def _build_iron_fasteners(col):
    """Forged iron bolt/rivet heads, rear hinge knuckles, and open-eye forged tie-hooks: 0 ngons, 0 rope clipping."""
    bm = bmesh.new()
    plate_t = 0.006
    z_corner_mid = 0.5 * (RAIL_BOT_Z + 1.244)
    z_cap_mid = 0.5 * (RAIL_BOT_Z + 1.241)

    # 1. Corner L-bracket forged bolt heads (2 per corner = 8)
    for sx in (-1.0, 1.0):
        x_out = sx * (RAIL_OUT_X + plate_t)
        for ya, yb in ((Y_RAIL_F, Y_RAIL_F + 0.092), (Y_RAIL_R - 0.092, Y_RAIL_R)):
            for fy in (0.30, 0.72):
                yr = ya + (yb - ya) * fy
                _forged_rivet(bm, (x_out, yr, z_corner_mid), (sx, 0.0, 0.0), radius=0.0080, height=0.0038)

    # 2. Interior stanchion top cap plate forged bolt heads (2 per plate = 16; tip |X|=0.7595 clears rope)
    for sx in (-1.0, 1.0):
        x_out = sx * (RAIL_OUT_X + plate_t)
        for ys in STANCHION_YS[1:-1]:
            for dy in (-0.020, 0.020):
                _forged_rivet(bm, (x_out, ys + dy, z_cap_mid), (sx, 0.0, 0.0), radius=0.0072, height=0.0035)

    # 3. Front vertical strap dome rivets (3 per strap = 6)
    for sx in (-1.0, 1.0):
        xc = sx * 0.310
        for zr in (0.890, 1.015, 1.145):
            yo = _y_front(zr) + 0.008 - 0.012
            _forged_rivet(bm, (xc, yo, zr), (0.0, -1.0, 0.0), radius=0.012, height=0.007)

    # 4. Rear hinge cylindrical knuckles (2) + strap & sill base plate rivets (5 per hinge = 10)
    for sx in (-1.0, 1.0):
        xc = sx * 0.365
        _capped_cylinder(
            bm,
            (xc - 0.074, Y_BUMPER_R + 0.014, 0.806),
            (xc + 0.074, Y_BUMPER_R + 0.014, 0.806),
            0.018, 0.018, segs=6,
        )
        for zr in (0.895, 1.035, 1.150):
            yo = _y_rear(zr) + 0.008
            _forged_rivet(bm, (xc, yo, zr), (0.0, 1.0, 0.0), radius=0.012, height=0.007)
        for dx in (-0.036, 0.036):
            _forged_rivet(bm, (xc + dx, Y_BUMPER_R + 0.022, 0.758), (0.0, 1.0, 0.0), radius=0.010, height=0.006)

    # 5. Rear corner slide-latch pivot bolts (2)
    for sx in (-1.0, 1.0):
        yo_bar = _y_rear(1.182) - 0.002 + 0.020
        _forged_rivet(bm, (sx * 0.655, yo_bar, 1.181), (0.0, 1.0, 0.0), radius=0.011, height=0.007)

    # 6. Forged open-eye iron tie-hooks along BOTH upper side rails (7 per side = 14)
    #    Stem anchors 14 mm deep into wooden top rail strictly below canvas hem (Z=1.235), then curves
    #    in the XZ plane around the bottom, outer, and top of the 8.5 mm rope peak with 1.8 mm open radial
    #    clearance (0 solid intersections with rope or canvas cloth, < 3.0 mm so floating_parts holds rope).
    wire_r = 0.0028
    ring_r = ROPE_R + wire_r + 0.0025   # 0.0138 m -> chord midpoint clears 8.5 mm rope by >= 1.0 mm (0 intersections, < 3 mm floating tol)
    arc_degs = (-90.0, -35.0, 15.0, 65.0, 115.0)
    for sx in (-1.0, 1.0):
        for py in _rope_peak_ys():
            pts_hook = [(sx * (RAIL_OUT_X - 0.014), py, ROPE_Z_PEAK - ring_r)]
            for deg in arc_degs:
                ang = math.radians(deg)
                xx = ROPE_X_PEAK + ring_r * math.cos(ang)
                zz = ROPE_Z_PEAK + ring_r * math.sin(ang)
                pts_hook.append((sx * xx, py, zz))
            _tube_along_path(bm, pts_hook, radius=wire_r, segs=4)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm("BW_body_iron_fasteners", bm, col, [M("iron")])
    finish_shading(o, angle_deg=45)
    return o


def _build_rope(col):
    """Continuous smooth zig-zag braided hemp rope lacing (12 segs/swag, 0 clipping, continuous metre UVs)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    peaks = _rope_peak_ys()
    segs_per_swag = 12

    for sx in (-1.0, 1.0):
        pts = []
        # Short front hanging knotted tail outside first tie-hook (strictly clear of rail 0.750 & corner L-bracket)
        pts.append((sx * (ROPE_X_PEAK + 0.002), peaks[0] - 0.024, ROPE_Z_PEAK - 0.024))
        for i in range(len(peaks) - 1):
            y0, y1 = peaks[i], peaks[i + 1]
            span = y1 - y0
            for k in range(segs_per_swag):
                f = k / segs_per_swag
                yy = y0 + span * f
                # Smooth catenary swag Z and smooth outward bow X (zero piecewise kinks; clears all stanchions & bolts)
                s = math.sin(math.pi * f)
                zz = ROPE_Z_PEAK - (ROPE_Z_PEAK - ROPE_Z_DIP) * (s ** 1.18)
                xx = ROPE_X_PEAK + ROPE_X_DIP_EXTRA * (s ** 0.45)
                pts.append((sx * xx, yy, zz))
        # Final peak + short rear hanging knotted tail clear of rear corner bracket & rail
        pts.append((sx * ROPE_X_PEAK, peaks[-1], ROPE_Z_PEAK))
        pts.append((sx * (ROPE_X_PEAK + 0.002), peaks[-1] + 0.024, ROPE_Z_PEAK - 0.024))

        _tube_along_path(bm, pts, radius=ROPE_R, segs=6, uv_layer=uv_layer)

    o = obj_from_bm("BW_body_rope", bm, col, [M("rope")])
    for p in o.data.polygons:
        p.use_smooth = True
    o["bm_keep_uv"] = True
    o["bm_uv_meters"] = True
    return o


def build(sc, col=None):
    if col is None:
        col = part_coll(sc, "body")
    _build_frame(col)
    _build_seam_backers(col)
    _build_floor(col)
    _build_walls(col)
    _build_iron(col)
    _build_iron_fasteners(col)
    _build_rope(col)
