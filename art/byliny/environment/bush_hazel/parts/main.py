# Flagship wild hazel woodland bush (`bush_hazel_01`) for Byliny (Round 2 cohesive AAA polish):
# - BH_stems: 8 slender gnarled 4-sided hazel canes grounded at Z = 0.0 + 4 forked cleft/rear twigs
#   (~344 tris), lifted COLOR_0 ("occlusion": 0.86..1.00) to avoid double-darkening with Cycles ORM.
# - BH_foliage: ~238 sculpted 6-triangle trimmed leaf-sprig cards (~1,428 tris; total ~1,772 <= 1,800)
#   spanning 7 cohesive LOBES + stem-corridor bridge cards + 360-deg ground-hugging skirts + feathery
#   outer/apex shoots, with per-lobe dome custom split normals and balanced sunlit_gold tips.

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix


STEM_SEED = 4207
FOLIAGE_SEED = 9413


def _add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.0):
    """Build a closed, manifold, tapered organic hazel cane along 3D points `pts` with
    parallel-transport frames, clean cylindrical UVs, and triangle caps (zero ngons)."""
    vecs = [Vector(p) for p in pts]
    n_rings = len(vecs)
    if n_rings < 2:
        return []

    tangents = []
    for i in range(n_rings):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == n_rings - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    ref = Vector((0.0, 1.0, 0.0)) if abs(t0.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    side = t0.cross(ref).normalized()
    up = t0.cross(side).normalized()

    rings = []
    arc_lens = [v_start]
    for i in range(n_rings):
        if i > 0:
            arc_lens.append(arc_lens[-1] + (vecs[i] - vecs[i - 1]).length * v_scale)
            prev_t = tangents[i - 1]
            cur_t = tangents[i]
            rot_axis = prev_t.cross(cur_t)
            if rot_axis.length > 1e-6:
                angle = prev_t.angle(cur_t)
                rot = Matrix.Rotation(angle, 3, rot_axis.normalized())
                side = (rot @ side).normalized()
                up = cur_t.cross(side).normalized()

        r = radii[i]
        c = vecs[i]
        ring_verts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides + 0.35
            p = c + (side * math.cos(ang) + up * math.sin(ang)) * r
            if i == 0 and abs(c.z) < 1e-4:
                p.z = 0.0
            else:
                p.z = max(0.0, p.z)
            ring_verts.append(bm.verts.new(p))
        rings.append(ring_verts)

    created_faces = []
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = arc_lens[i], arc_lens[i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            u0 = s / sides
            u1 = (s + 1) / sides
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = 0
            f.smooth = True
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
            created_faces.append(f)

    # Bottom cap: triangle fan (zero ngons, strictly manifold)
    r_bot = rings[0]
    for s in range(1, sides - 1):
        f = bm.faces.new((r_bot[0], r_bot[s + 1], r_bot[s]))
        f.material_index = 0
        f.smooth = False
        for loop in f.loops:
            loop[uv_layer].uv = (0.5, arc_lens[0])
        created_faces.append(f)

    # Tip cap: tapered pole vertex
    tip_pos = vecs[-1] + tangents[-1] * max(0.012, radii[-1] * 2.4)
    tip_pos.z = max(0.01, tip_pos.z)
    v_tip = bm.verts.new(tip_pos)
    r_top = rings[-1]
    v_top = arc_lens[-1]
    v_end = v_top + (tip_pos - vecs[-1]).length * v_scale
    for s in range(sides):
        sn = (s + 1) % sides
        u0 = s / sides
        u1 = (s + 1) / sides
        f = bm.faces.new((r_top[s], r_top[sn], v_tip))
        f.material_index = 0
        f.smooth = True
        for loop, uv in zip(f.loops, ((u0, v_top), (u1, v_top), (0.5 * (u0 + u1), v_end))):
            loop[uv_layer].uv = uv
        created_faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return vecs


def _build_stems(col):
    """Build BH_stems: 8 slender gnarled wild hazel canes (0.014-0.019 m base -> 0.005 m tips,
    4 sides, extra bend control points) + 4 forked cleft/rear twigs (~344 tris)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 4 tall gnarled main canes (4 spans = 5 control points -> 38 tris each = 152 tris)
    tall_stems = [
        # 1. Primary central crown cane -> center_top
        (
            [(-0.01, 0.01, 0.0), (0.04, 0.03, 0.26), (-0.02, 0.05, 0.56), (0.04, 0.02, 0.86), (0.02, 0.04, 1.15)],
            [0.019, 0.015, 0.012, 0.008, 0.005],
        ),
        # 2. Left upper crooked cane arching naturally through left cleft -> left_upper
        (
            [(-0.04, 0.01, 0.0), (-0.12, 0.03, 0.20), (-0.25, 0.01, 0.40), (-0.37, 0.07, 0.57), (-0.51, 0.08, 0.74)],
            [0.018, 0.014, 0.011, 0.008, 0.005],
        ),
        # 3. Right upper crooked cane arching naturally through right cleft -> right_upper
        (
            [(0.04, 0.02, 0.0), (0.13, 0.04, 0.21), (0.26, 0.03, 0.43), (0.39, 0.09, 0.60), (0.51, 0.10, 0.77)],
            [0.018, 0.014, 0.011, 0.008, 0.005],
        ),
        # 4. Rear arching cane -> skirt_back (grounded low at Z = 0.25)
        (
            [(-0.01, 0.05, 0.0), (-0.04, 0.14, 0.14), (0.01, 0.25, 0.23), (-0.03, 0.35, 0.26), (-0.02, 0.45, 0.24)],
            [0.017, 0.014, 0.011, 0.008, 0.005],
        ),
    ]

    # 4 mid/skirt curved canes (3 spans = 4 control points -> 30 tris each = 120 tris)
    mid_stems = [
        # 5. Companion central-left cane -> center_mid / center_top
        (
            [(-0.03, -0.02, 0.0), (-0.08, -0.06, 0.28), (-0.02, -0.03, 0.58), (-0.06, 0.01, 0.88)],
            [0.016, 0.013, 0.009, 0.005],
        ),
        # 6. Lower left skirt arching cane -> skirt_left
        (
            [(-0.05, -0.04, 0.0), (-0.17, -0.13, 0.12), (-0.31, -0.22, 0.20), (-0.43, -0.29, 0.18)],
            [0.015, 0.012, 0.008, 0.005],
        ),
        # 7. Lower right skirt arching cane -> skirt_right
        (
            [(0.05, -0.04, 0.0), (0.18, -0.12, 0.13), (0.33, -0.21, 0.21), (0.45, -0.27, 0.19)],
            [0.015, 0.012, 0.008, 0.005],
        ),
        # 8. Front-mid curving cane -> center_mid
        (
            [(0.02, -0.05, 0.0), (0.05, -0.13, 0.20), (0.01, -0.17, 0.38), (0.03, -0.12, 0.54)],
            [0.014, 0.011, 0.008, 0.005],
        ),
    ]

    # 2 visible cleft forked twigs (2 spans -> 22 tris each = 44 tris)
    cleft_twigs = [
        # Fork 1: left cleft V-fork off left_upper cane
        (
            [(-0.21, 0.02, 0.34), (-0.32, -0.03, 0.50), (-0.45, -0.04, 0.67)],
            [0.010, 0.008, 0.005],
        ),
        # Fork 2: right cleft V-fork off right_upper cane
        (
            [(0.22, 0.03, 0.36), (0.34, -0.01, 0.53), (0.46, 0.00, 0.71)],
            [0.010, 0.008, 0.005],
        ),
    ]

    # 2 rear flanking twigs off skirt_back cane (1 span -> 14 tris each = 28 tris)
    rear_twigs = [
        (
            [(0.00, 0.24, 0.22), (-0.24, 0.34, 0.26)],
            [0.009, 0.005],
        ),
        (
            [(0.00, 0.24, 0.22), (0.24, 0.35, 0.27)],
            [0.009, 0.005],
        ),
    ]

    for pts, radii in tall_stems + mid_stems:
        _add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.0)
    for pts, radii in cleft_twigs + rear_twigs:
        _add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.6, v_start=0.5)

    obj = obj_from_bm("BH_stems", bm, col, materials=[M("bark")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

    # Lifted COLOR_0 ("occlusion": 0.86..1.00) so Cycles ORM AO does not double-darken canes
    col_attr = me.color_attributes.new(name="occlusion", type='BYTE_COLOR', domain='CORNER')
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")
    verts = me.vertices
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            t = max(0.0, min(1.0, co.z / 0.90))
            val = 0.86 + 0.14 * (t ** 0.80)
            r = min(1.0, val * (0.98 + 0.02 * t))
            g = min(1.0, val * (0.99 + 0.01 * t))
            b = min(1.0, val)
            col_attr.data[li].color = (r, g, b, 1.0)

    me.update()
    return obj


# 7-vertex, 6-triangle trimmed diamond/leaf-fan sprig template in normalized coords:
#   lx in [-0.5, +0.5], ly in [0.0, 1.0] (base stem at (0,0), leafy tip at (0,1))
_SPRIG_LOCAL = (
    ( 0.00, 0.00),  # 0: base stem
    (-0.50, 0.22),  # 1: lower-left
    ( 0.50, 0.22),  # 2: lower-right
    ( 0.00, 0.50),  # 3: mid-spine
    (-0.50, 0.80),  # 4: upper-left
    ( 0.50, 0.80),  # 5: upper-right
    ( 0.00, 1.00),  # 6: tip
)

_SPRIG_TRIS = (
    (0, 2, 3),
    (0, 3, 1),
    (1, 3, 4),
    (3, 2, 5),
    (3, 5, 6),
    (3, 6, 4),
)


def _make_sprig_verts(center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                      anchor_frac=0.46, min_z=0.015, min_nz_floor=0.30):
    """Build 7 world-space vertices for a sculpted 3D curved/cupped leaf-sprig card oriented
    tangentially to `up_target` (outward & upward) with shoot axis along `grow_hint`.
    Enforces upward-biased geometric normals (n.z >= min_nz_floor) and Z >= min_z."""
    up = up_target.normalized()
    if up.z < min_nz_floor + 0.08:
        up = Vector((up.x, up.y, min_nz_floor + 0.14)).normalized()

    tang = grow_hint - up * grow_hint.dot(up)
    if tang.length < 1e-4:
        tang = up.cross(Vector((0.0, 0.0, 1.0)))
        if tang.length < 1e-4:
            tang = Vector((1.0, 0.0, 0.0))
    fwd = tang.normalized()
    right = fwd.cross(up).normalized()
    up = right.cross(fwd).normalized()

    def eval_verts(cur_fwd, cur_right, cur_up):
        anchor = center_pt - cur_fwd * (anchor_frac * length)
        pts = []
        for lx, ly in _SPRIG_LOCAL:
            lz = (
                arch * length * (4.0 * ly * (1.0 - ly))
                - droop * length * (ly ** 1.75)
                + cup * width * (2.0 * abs(lx))
            )
            tw = twist * ly
            ct, st = math.cos(tw), math.sin(tw)
            rx = lx * width
            rx_t = rx * ct - lz * st
            lz_t = rx * st + lz * ct
            p = anchor + cur_fwd * (ly * length) + cur_right * rx_t + cur_up * lz_t
            pts.append(p)
        return pts

    def min_tri_nz(pts):
        mn = 1.0
        for a, b, c in _SPRIG_TRIS:
            n = (pts[b] - pts[a]).cross(pts[c] - pts[a])
            if n.length > 1e-9:
                mn = min(mn, n.normalized().z)
        return mn

    pts = eval_verts(fwd, right, up)
    for _ in range(8):
        if min_tri_nz(pts) >= min_nz_floor:
            break
        up = (up + Vector((0.0, 0.0, 0.30))).normalized()
        tang = fwd - up * fwd.dot(up)
        if tang.length < 1e-4:
            tang = Vector((1.0, 0.0, 0.0))
        fwd = tang.normalized()
        right = fwd.cross(up).normalized()
        up = right.cross(fwd).normalized()
        pts = eval_verts(fwd, right, up)

    lowest = min(p.z for p in pts)
    if lowest < min_z:
        dz = min_z - lowest
        pts = [Vector((p.x, p.y, p.z + dz)) for p in pts]

    return pts


def _pick_weighted(rng, weights):
    total = sum(w for _, w in weights)
    r = rng.random() * total
    acc = 0.0
    for key, w in weights:
        acc += w
        if r <= acc:
            return key
    return weights[-1][0]


def _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad):
    """Map unit sphere direction (ux, uy, uz) and shell radius `rad` into world position
    inside each updated cohesive lobe, loosened to merge organically without pom-pom balls."""
    px = ux * rx * rad
    py = uy * ry * rad
    pz = uz * rz * rad

    if lobe_name == "center_top":
        # Rounded organic upper crown reaching Z = 1.38 without wide square corners
        taper = 1.0 - 0.30 * max(0.0, uz) ** 1.25
        px = px * taper - 0.02
        if ux > 0.0 and uz < 0.25:
            px *= 0.76
        py = py * (1.0 - 0.16 * max(0.0, uz))
        pz = pz * 0.96 + 0.02
    elif lobe_name == "center_mid":
        px *= 0.94
        py *= 0.96
    elif lobe_name == "left_upper":
        # Organic upper-left billowing flank, loosened inner transition toward core
        px = px * 0.84 - 0.04 * uz
        if ux > 0.0 and uz > 0.05:
            px *= 0.72
            pz -= 0.03
        py *= 0.92
        pz = pz * 0.96 - 0.03 * max(0.0, -uz)
    elif lobe_name == "right_upper":
        px = px * 0.80 + 0.04 * uz
        if ux < 0.0 and uz > 0.05:
            px *= 0.68
            pz -= 0.03
        py *= 0.92
        pz = pz * 0.94 + 0.03 * max(0.0, ux) * max(0.0, -uz)
    elif lobe_name == "skirt_left":
        if uz > 0.0:
            px *= 0.80
            py *= 0.96
        else:
            px *= 0.88
            py *= 1.06
            pz *= 0.96
        px += 0.03
    elif lobe_name == "skirt_right":
        if uz > 0.0:
            px *= 0.80
            py *= 0.96
        else:
            px *= 0.88
            py *= 1.06
            pz *= 0.96
        px -= 0.03
    elif lobe_name == "skirt_back":
        # Full low ground-draping back skirt grounded flush at Z = 0.02..0.08
        if uz > 0.0:
            px *= 0.92
            py *= 1.02
        else:
            px *= 0.96
            py *= 1.08
            pz *= 0.96

    return c_vec + Vector((px, py, pz))


def _build_foliage(col):
    """Build BH_foliage: 238 sculpted 6-triangle trimmed leaf-sprig cards (1,428 tris) across:
    - 190 lobe canopy cards (loosened shells for organic cohesion)
    - 36 stem-corridor bridge & 360-deg ground-flank cards (zero pom-pom gaps, zero floating back)
    - 12 feathery outward crown/tip shoots (balanced sunlit_gold + airy_outer silhouette breaks)."""
    rng = random.Random(FOLIAGE_SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    lobe_by_name = {name: (Vector(c), (rx, ry, rz)) for name, c, rx, ry, rz in LOBES}

    # 30 + 28 + 26 + 26 + 26 + 26 + 28 = 190 main lobe sprigs
    # Balanced sunlit_gold (~0.18-0.22 on upper crowns instead of concentrated 0.44 yellow cap)
    lobe_cfg = {
        "center_top": {
            "count": 30,
            "core_frac": 0.28,
            "len_range": (0.35, 0.45),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.42, 0.82),
            "grow_z": 0.72,
            "tiles_low":  [("mid_green", 0.72), ("dense_low", 0.28)],
            "tiles_high": [("mid_green", 0.58), ("sunlit_gold", 0.20), ("airy_outer", 0.22)],
        },
        "center_mid": {
            "count": 28,
            "core_frac": 0.34,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.39),
            "r_shell": (0.38, 0.82),
            "grow_z": 0.32,
            "tiles_low":  [("dense_low", 0.62), ("mid_green", 0.38)],
            "tiles_high": [("mid_green", 0.76), ("dense_low", 0.18), ("sunlit_gold", 0.06)],
        },
        "left_upper": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.35, 0.45),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.52,
            "tiles_low":  [("mid_green", 0.66), ("dense_low", 0.34)],
            "tiles_high": [("mid_green", 0.56), ("sunlit_gold", 0.22), ("airy_outer", 0.22)],
        },
        "right_upper": {
            "count": 26,
            "core_frac": 0.28,
            "len_range": (0.35, 0.45),
            "wid_range": (0.29, 0.37),
            "r_shell": (0.40, 0.82),
            "grow_z": 0.52,
            "tiles_low":  [("mid_green", 0.66), ("dense_low", 0.34)],
            "tiles_high": [("mid_green", 0.56), ("sunlit_gold", 0.22), ("airy_outer", 0.22)],
        },
        "skirt_left": {
            "count": 26,
            "core_frac": 0.30,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.40, 0.80),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 0.74), ("mid_green", 0.26)],
            "tiles_high": [("mid_green", 0.70), ("dense_low", 0.20), ("airy_outer", 0.10)],
        },
        "skirt_right": {
            "count": 26,
            "core_frac": 0.30,
            "len_range": (0.36, 0.46),
            "wid_range": (0.30, 0.38),
            "r_shell": (0.40, 0.80),
            "grow_z": -0.24,
            "tiles_low":  [("dense_low", 0.74), ("mid_green", 0.26)],
            "tiles_high": [("mid_green", 0.70), ("dense_low", 0.20), ("airy_outer", 0.10)],
        },
        "skirt_back": {
            "count": 28,
            "core_frac": 0.30,
            "len_range": (0.36, 0.47),
            "wid_range": (0.30, 0.39),
            "r_shell": (0.40, 0.82),
            "grow_z": -0.15,
            "tiles_low":  [("dense_low", 0.72), ("mid_green", 0.28)],
            "tiles_high": [("mid_green", 0.68), ("dense_low", 0.18), ("airy_outer", 0.14)],
        },
    }

    face_meta = []
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    def add_sprig(center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                  tile_name, flip_u, c_vec, radii, sprig_jitter, anchor_frac=0.46,
                  min_z=0.015, min_nz_floor=0.30):
        u0, u1, v0, v1 = ATLAS_TILES[tile_name]
        world_pts = _make_sprig_verts(
            center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
            anchor_frac=anchor_frac, min_z=min_z, min_nz_floor=min_nz_floor,
        )
        bm_verts = [bm.verts.new(p) for p in world_pts]
        is_gold = (tile_name == "sunlit_gold")
        for tri in _SPRIG_TRIS:
            f = bm.faces.new((bm_verts[tri[0]], bm_verts[tri[1]], bm_verts[tri[2]]))
            f.material_index = 0
            f.smooth = True
            for loop, vi in zip(f.loops, tri):
                lx, ly = _SPRIG_LOCAL[vi]
                un = 0.5 + lx
                if flip_u:
                    un = 1.0 - un
                u = u0 + un * (u1 - u0)
                v = v0 + ly * (v1 - v0)
                loop[uv_layer].uv = (u, v)
            face_meta.append((c_vec, radii, sprig_jitter, is_gold))

    # -------------------------------------------------------------------------
    # 1. Main 7 billowing lobes (190 sprigs)
    # -------------------------------------------------------------------------
    for lobe_name, center_xyz, rx, ry, rz in LOBES:
        cfg = lobe_cfg[lobe_name]
        c_vec = Vector(center_xyz)
        count = cfg["count"]
        n_core = max(4, int(round(count * cfg["core_frac"])))
        is_skirt = lobe_name.startswith("skirt")

        for idx in range(count):
            is_core = idx < n_core
            sub_n = n_core if is_core else (count - n_core)
            sub_i = idx if is_core else (idx - n_core)

            if is_skirt:
                uz = 0.78 - 1.72 * (sub_i + 0.5) / sub_n
            else:
                uz = 0.94 - 1.80 * (sub_i + 0.5) / sub_n
            uz = max(-0.94, min(0.96, uz + rng.uniform(-0.08, 0.08)))
            r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
            theta = sub_i * golden_angle + rng.uniform(-0.30, 0.30)
            ux = r_xy * math.cos(theta)
            uy = r_xy * math.sin(theta)

            if is_core:
                rad = rng.uniform(0.08, 0.40)
            else:
                r0, r1 = cfg["r_shell"]
                rad = rng.uniform(r0, r1)

            center_pt = _lobe_point(lobe_name, c_vec, rx, ry, rz, ux, uy, uz, rad)

            out_dir = Vector((ux / rx, uy / ry, uz / rz))
            out_dir = out_dir.normalized() if out_dir.length > 1e-5 else Vector((0.0, 0.0, 1.0))

            # Allow ~22% of outer silhouette shoots to pitch slightly lower (min_nz >= 0.20)
            # to break the shingled profile naturally while keeping main canopy lush at 55 deg
            is_feathery = (not is_core) and (idx % 4 == 0) and (uz > -0.15)
            nz_floor = 0.20 if is_feathery else 0.30
            up_z_bias = 0.44 if is_feathery else 0.62

            up_target = Vector((
                out_dir.x * 0.66 + rng.uniform(-0.15, 0.15),
                out_dir.y * 0.66 + rng.uniform(-0.15, 0.15),
                max(out_dir.z, -0.10) * 0.44 + up_z_bias + rng.uniform(-0.08, 0.10),
            )).normalized()

            grow_hint = Vector((
                out_dir.x * 0.68 + rng.uniform(-0.35, 0.35),
                out_dir.y * 0.68 + rng.uniform(-0.35, 0.35),
                cfg["grow_z"] + rng.uniform(-0.25, 0.25),
            ))
            if lobe_name == "left_upper":
                grow_hint += Vector((-0.42, 0.0, 0.24))
            elif lobe_name == "right_upper":
                grow_hint += Vector((0.42, 0.0, 0.24))
            elif lobe_name == "skirt_left":
                grow_hint += Vector((-0.38, -0.24, -0.20))
            elif lobe_name == "skirt_right":
                grow_hint += Vector((0.38, -0.24, -0.20))
            elif lobe_name == "skirt_back":
                grow_hint += Vector((0.0, 0.42, -0.20))
            grow_hint.normalize()

            length = rng.uniform(*cfg["len_range"])
            width = rng.uniform(*cfg["wid_range"])
            if is_core:
                length *= 0.96
                width *= 1.04

            arch = rng.uniform(0.05, 0.11)
            droop = rng.uniform(0.07, 0.17) if is_skirt else rng.uniform(0.04, 0.11)
            cup_sign = 1.0 if (idx % 2 == 0) else -0.82
            cup = cup_sign * rng.uniform(0.12, 0.18)
            twist = rng.uniform(-0.22, 0.22)

            is_upper_outer = (not is_core) and (uz > 0.20 or center_pt.z > 0.86)
            tile_name = _pick_weighted(rng, cfg["tiles_high"] if is_upper_outer else cfg["tiles_low"])
            flip_u = (idx % 2 == 1)
            card_min_z = 0.015 if is_skirt else 0.045

            # Ground-draping logic applied to ALL THREE skirts (left, right, AND back!)
            if is_skirt and (not is_core) and uz < -0.22:
                center_pt.z = max(0.045, min(center_pt.z, 0.11))

            add_sprig(
                center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                tile_name, flip_u, c_vec, (rx, ry, rz), rng.uniform(0.90, 1.08),
                min_z=card_min_z, min_nz_floor=nz_floor,
            )

    # -------------------------------------------------------------------------
    # 2. Stem-corridor bridges & 360-deg ground-flank cards (36 sprigs)
    #    Eliminates bare lollipop corridors & seals back/sides/base flush at Z = 0.02..0.14
    # -------------------------------------------------------------------------
    macro_c = Vector((0.0, 0.02, 0.44))
    macro_r = (0.58, 0.56, 0.44)

    bridge_specs = [
        # Left cleft stem-corridor bridges (6): center_mid <-> left_upper / skirt_left
        ((-0.24, -0.06, 0.44), (-0.45, -0.35, 0.82), (-0.75, -0.15, 0.50), 0.39, 0.34, "mid_green"),
        ((-0.34,  0.04, 0.50), (-0.52, -0.25, 0.80), (-0.82,  0.10, 0.45), 0.38, 0.33, "dense_low"),
        ((-0.28,  0.14, 0.46), (-0.48,  0.35, 0.78), (-0.72,  0.40, 0.42), 0.40, 0.34, "mid_green"),
        ((-0.38, -0.14, 0.38), (-0.55, -0.35, 0.75), (-0.80, -0.30, 0.10), 0.40, 0.35, "dense_low"),
        ((-0.22, -0.18, 0.34), (-0.38, -0.52, 0.76), (-0.65, -0.45, 0.15), 0.38, 0.33, "dense_low"),
        ((-0.36,  0.18, 0.56), (-0.50,  0.38, 0.78), (-0.75,  0.32, 0.48), 0.37, 0.32, "mid_green"),

        # Right cleft stem-corridor bridges (6): center_mid <-> right_upper / skirt_right
        (( 0.25, -0.05, 0.46), ( 0.45, -0.35, 0.82), ( 0.75, -0.12, 0.50), 0.39, 0.34, "mid_green"),
        (( 0.35,  0.06, 0.52), ( 0.52, -0.22, 0.80), ( 0.82,  0.12, 0.45), 0.38, 0.33, "dense_low"),
        (( 0.28,  0.16, 0.48), ( 0.48,  0.35, 0.78), ( 0.72,  0.40, 0.42), 0.40, 0.34, "mid_green"),
        (( 0.39, -0.12, 0.40), ( 0.55, -0.35, 0.75), ( 0.80, -0.28, 0.10), 0.40, 0.35, "dense_low"),
        (( 0.23, -0.16, 0.36), ( 0.38, -0.52, 0.76), ( 0.65, -0.42, 0.15), 0.38, 0.33, "dense_low"),
        (( 0.36,  0.20, 0.58), ( 0.50,  0.38, 0.78), ( 0.75,  0.32, 0.48), 0.37, 0.32, "mid_green"),

        # Center-mid to center-top collar bridges (4)
        ((-0.14, -0.14, 0.72), (-0.32, -0.48, 0.82), (-0.45, -0.35, 0.72), 0.38, 0.33, "mid_green"),
        (( 0.14, -0.12, 0.74), ( 0.32, -0.48, 0.82), ( 0.45, -0.30, 0.72), 0.38, 0.33, "mid_green"),
        ((-0.14,  0.18, 0.72), (-0.32,  0.48, 0.82), (-0.40,  0.42, 0.68), 0.38, 0.33, "mid_green"),
        (( 0.15,  0.18, 0.74), ( 0.32,  0.48, 0.82), ( 0.40,  0.42, 0.68), 0.38, 0.33, "mid_green"),

        # Rear stem-corridor bridges (8): center_mid/upper flanks <-> skirt_back (Y = +0.12..+0.38)
        (( 0.00,  0.22, 0.40), ( 0.00,  0.52, 0.85), ( 0.00,  0.86, 0.30), 0.42, 0.36, "dense_low"),
        ((-0.18,  0.24, 0.38), (-0.34,  0.52, 0.78), (-0.48,  0.78, 0.25), 0.41, 0.35, "mid_green"),
        (( 0.18,  0.24, 0.38), ( 0.34,  0.52, 0.78), ( 0.48,  0.78, 0.25), 0.41, 0.35, "mid_green"),
        ((-0.34,  0.28, 0.44), (-0.52,  0.46, 0.72), (-0.68,  0.58, 0.30), 0.40, 0.34, "mid_green"),
        (( 0.34,  0.28, 0.46), ( 0.52,  0.46, 0.72), ( 0.68,  0.58, 0.30), 0.40, 0.34, "mid_green"),
        (( 0.04,  0.37, 0.50), ( 0.08,  0.52, 0.85), ( 0.12,  0.80, 0.42), 0.40, 0.35, "mid_green"),
        ((-0.24,  0.36, 0.32), (-0.42,  0.56, 0.71), (-0.55,  0.72, -0.10), 0.40, 0.35, "dense_low"),
        (( 0.24,  0.36, 0.32), ( 0.42,  0.56, 0.71), ( 0.55,  0.72, -0.10), 0.40, 0.35, "dense_low"),

        # Low front-base tuck cards (4): softly veil bare lower cane pillars (Z = 0.02..0.18)
        ((-0.20, -0.24, 0.11), (-0.32, -0.52, 0.79), (-0.52, -0.78, -0.22), 0.38, 0.33, "dense_low"),
        (( 0.20, -0.24, 0.11), ( 0.32, -0.52, 0.79), ( 0.52, -0.78, -0.22), 0.38, 0.33, "dense_low"),
        ((-0.08, -0.34, 0.12), (-0.15, -0.56, 0.81), (-0.25, -0.88, -0.18), 0.38, 0.33, "dense_low"),
        (( 0.10, -0.32, 0.15), ( 0.18, -0.56, 0.81), ( 0.28, -0.86, -0.12), 0.38, 0.33, "mid_green"),

        # Low side-flank ground perimeter cards (4): seal left/right sides between front & back skirts
        ((-0.52,  0.00, 0.12), (-0.64,  0.00, 0.77), (-0.92, -0.10, -0.24), 0.40, 0.35, "dense_low"),
        ((-0.48,  0.22, 0.12), (-0.58,  0.32, 0.75), (-0.82,  0.42, -0.24), 0.40, 0.35, "dense_low"),
        (( 0.52,  0.00, 0.12), ( 0.64,  0.00, 0.77), ( 0.92, -0.10, -0.24), 0.40, 0.35, "dense_low"),
        (( 0.48,  0.22, 0.12), ( 0.58,  0.32, 0.75), ( 0.82,  0.42, -0.24), 0.40, 0.35, "dense_low"),

        # Low rear ground-draping skirt cards (4): ground skirt_back flush at Z = 0.02..0.10
        ((-0.26,  0.54, 0.09), (-0.36,  0.56, 0.74), (-0.48,  0.80, -0.28), 0.40, 0.35, "dense_low"),
        (( 0.26,  0.54, 0.09), ( 0.36,  0.56, 0.74), ( 0.48,  0.80, -0.28), 0.40, 0.35, "dense_low"),
        ((-0.06,  0.64, 0.08), (-0.08,  0.60, 0.79), (-0.12,  0.90, -0.30), 0.42, 0.36, "dense_low"),
        (( 0.08,  0.60, 0.11), ( 0.12,  0.60, 0.79), ( 0.18,  0.88, -0.26), 0.40, 0.35, "mid_green"),
    ]

    for b_idx, (pos, up_v, grow_v, l_val, w_val, tile) in enumerate(bridge_specs):
        p = Vector(pos)
        is_low = p.z < 0.20
        add_sprig(
            p,
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            rng.uniform(0.05, 0.10),
            rng.uniform(0.08, 0.16) if is_low else rng.uniform(0.04, 0.10),
            (1.0 if b_idx % 2 == 0 else -0.82) * rng.uniform(0.12, 0.17),
            rng.uniform(-0.18, 0.18),
            tile,
            b_idx % 2 == 1,
            macro_c,
            macro_r,
            rng.uniform(0.90, 1.06),
            min_z=0.015 if is_low else 0.04,
            min_nz_floor=0.28,
        )

    # -------------------------------------------------------------------------
    # 3. Feathery outward crown & apex shoots (12 sprigs)
    #    Rounded organic center_top apex to Z = 1.37-1.38 m + balanced sunlit_gold tips
    #    across all 3 upper crowns; lower pitch floor (0.20) for airy silhouette breaks.
    # -------------------------------------------------------------------------
    ct_c, ct_r = lobe_by_name["center_top"]
    lu_c, lu_r = lobe_by_name["left_upper"]
    ru_c, ru_r = lobe_by_name["right_upper"]

    crown_shoots = [
        # center_top rounded lush apex & upper flank shoots (4)
        (ct_c, ct_r, ( 0.02, -0.02, 1.28), ( 0.12, -0.42, 0.90), ( 0.10,  0.04, 0.99), 0.34, 0.26, "sunlit_gold"),
        (ct_c, ct_r, (-0.07,  0.05, 1.23), (-0.28,  0.34, 0.90), (-0.30,  0.18, 0.92), 0.34, 0.26, "airy_outer"),
        (ct_c, ct_r, ( 0.12,  0.08, 1.15), ( 0.38,  0.32, 0.86), ( 0.46,  0.22, 0.85), 0.34, 0.25, "sunlit_gold"),
        (ct_c, ct_r, (-0.14, -0.08, 1.14), (-0.42, -0.34, 0.84), (-0.50, -0.18, 0.82), 0.34, 0.25, "airy_outer"),

        # left_upper outward-upward feathery shoots (4)
        (lu_c, lu_r, (-0.64,  0.02, 0.88), (-0.48, -0.32, 0.82), (-0.72, -0.10, 0.68), 0.35, 0.27, "sunlit_gold"),
        (lu_c, lu_r, (-0.68,  0.16, 0.82), (-0.56,  0.36, 0.74), (-0.82,  0.26, 0.50), 0.34, 0.26, "airy_outer"),
        (lu_c, lu_r, (-0.56,  0.24, 0.92), (-0.36,  0.48, 0.80), (-0.55,  0.45, 0.70), 0.34, 0.26, "sunlit_gold"),
        (lu_c, lu_r, (-0.68, -0.06, 0.72), (-0.62, -0.36, 0.70), (-0.88, -0.25, 0.35), 0.34, 0.27, "airy_outer"),

        # right_upper outward-upward feathery shoots (4)
        (ru_c, ru_r, ( 0.64,  0.04, 0.92), ( 0.48, -0.32, 0.82), ( 0.72, -0.08, 0.68), 0.35, 0.27, "sunlit_gold"),
        (ru_c, ru_r, ( 0.68,  0.18, 0.85), ( 0.56,  0.36, 0.74), ( 0.82,  0.28, 0.50), 0.34, 0.26, "airy_outer"),
        (ru_c, ru_r, ( 0.56,  0.26, 0.95), ( 0.36,  0.48, 0.80), ( 0.55,  0.45, 0.70), 0.34, 0.26, "sunlit_gold"),
        (ru_c, ru_r, ( 0.68, -0.04, 0.76), ( 0.62, -0.34, 0.70), ( 0.88, -0.22, 0.35), 0.34, 0.27, "airy_outer"),
    ]

    for s_idx, (lc, lr, pos, up_v, grow_v, l_val, w_val, tile) in enumerate(crown_shoots):
        add_sprig(
            Vector(pos),
            Vector(up_v),
            Vector(grow_v),
            l_val,
            w_val,
            0.06,
            0.05,
            (1.0 if s_idx % 2 == 0 else -0.85) * 0.14,
            0.12 if s_idx % 2 == 0 else -0.12,
            tile,
            s_idx % 2 == 1,
            lc,
            lr,
            1.04,
            anchor_frac=0.38,
            min_z=0.10,
            min_nz_floor=0.20,
        )

    obj = obj_from_bm("BH_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # CRITICAL AAA Shading Data 1: Per-lobe spherical/dome transferred custom split normals
    # 72% upward-tilted lobe dome normal + 28% local curved sprig normal
    verts = me.vertices
    loops = me.loops
    loop_normals = [None] * len(loops)

    local_vnorm = [Vector((0.0, 0.0, 0.0)) for _ in range(len(verts))]
    for poly in me.polygons:
        fn = Vector(poly.normal)
        for vi in poly.vertices:
            local_vnorm[vi] += fn
    for i, n in enumerate(local_vnorm):
        local_vnorm[i] = n.normalized() if n.length > 1e-8 else Vector((0.0, 0.0, 1.0))

    for pi, poly in enumerate(me.polygons):
        c_vec, _, _, _ = face_meta[pi]
        for li in poly.loop_indices:
            vi = loops[li].vertex_index
            co = Vector(verts[vi].co)
            out = co - c_vec
            out = out.normalized() if out.length > 1e-6 else Vector((0.0, 0.0, 1.0))
            dome_n = Vector((out.x, out.y, max(out.z, -0.15) + 0.50)).normalized()
            local_n = local_vnorm[vi]
            blended = dome_n * 0.72 + local_n * 0.28
            blended = blended.normalized() if blended.length > 1e-6 else dome_n
            loop_normals[li] = tuple(blended)

    me.normals_split_custom_set(loop_normals)

    # CRITICAL AAA Shading Data 2: Macro interior-to-exterior AO & subtle warm/cool shift
    # in vertex color attribute "occlusion" (BYTE_COLOR, CORNER -> glTF COLOR_0)
    col_attr = me.color_attributes.new(name="occlusion", type='BYTE_COLOR', domain='CORNER')
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")

    bush_core = Vector((0.0, 0.0, 0.34))
    for pi, poly in enumerate(me.polygons):
        c_vec, (rx, ry, rz), sprig_jitter, is_gold = face_meta[pi]
        for li in poly.loop_indices:
            co = Vector(verts[loops[li].vertex_index].co)
            d_lobe = math.sqrt(
                ((co.x - c_vec.x) / rx) ** 2
                + ((co.y - c_vec.y) / ry) ** 2
                + ((co.z - c_vec.z) / rz) ** 2
            )
            d_core = (co - bush_core).length / 0.82
            h_fac = max(0.0, min(1.0, (co.z - 0.04) / (TOTAL_H - 0.12)))

            outer = max(0.0, min(1.0, 0.42 * min(1.0, d_lobe) + 0.28 * min(1.0, d_core) + 0.30 * h_fac))
            base_ao = 0.46 + 0.56 * (outer ** 0.85)
            if co.z < 0.20:
                base_ao *= 0.84 + 0.16 * max(0.0, co.z / 0.20)
            val = base_ao * sprig_jitter

            warm = max(0.0, min(1.0, (outer - 0.35) / 0.65))
            if is_gold:
                warm = min(1.0, warm + 0.20)
            r = max(0.0, min(1.0, val * (0.94 + 0.09 * warm)))
            g = max(0.0, min(1.0, val * (0.98 + 0.02 * warm)))
            b = max(0.0, min(1.0, val * (1.04 - 0.12 * warm)))
            col_attr.data[li].color = (r, g, b, 1.0)

    me.update()
    return obj


def build(sc, col):
    _build_stems(col)
    _build_foliage(col)
