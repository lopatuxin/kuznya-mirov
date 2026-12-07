# Reusable AAA botanical geometry library for Byliny ("За Калиновым мостом"),
# promoted from the owner-approved flagship wild hazel bush (`bush_hazel_01`).
#
# Loaded via `KIT_LIBS` in each asset's `dims.py` (exec'd into bm.py globals).
# Provides:
#   - add_curved_branch: manifold tapered 4-5 sided organic canes/stems with cylindrical UVs
#   - make_sprig_verts / add_sprig_card: 7-vert, 6-tri sculpted trimmed diamond sprig cards
#   - make_blade_ribbon_verts / add_blade_ribbon: 8-vert, 6-tri curved/arched botanical blade/frond/reed cards
#   - add_lily_pad / add_lily_flower: cupped notched botanical lily pads & 3D multi-petal blossoms
#   - apply_dome_normals: per-lobe spherical/dome custom split normals (matches scene3d.wgsl shade_foliage)
#   - apply_ground_normals: terrain-blended predominantly upward custom split normals for low understory
#   - apply_shrub_occlusion_vcol / apply_clump_occlusion_vcol / apply_stem_occlusion_vcol:
#     macro interior-to-exterior & root-to-tip COLOR_0 ("occlusion") for seamless grounding & depth

import math
import bmesh
from mathutils import Vector, Matrix


def pick_weighted(rng, weights):
    total = sum(w for _, w in weights)
    r = rng.random() * total
    acc = 0.0
    for key, w in weights:
        acc += w
        if r <= acc:
            return key
    return weights[-1][0]


def add_curved_branch(bm, uv_layer, pts, radii, sides=4, v_scale=2.4, v_start=0.0, mat_index=0):
    """Build a closed, manifold, tapered organic woody cane along 3D points `pts` with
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
            f.material_index = mat_index
            f.smooth = True
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv
            created_faces.append(f)

    # Bottom cap: triangle fan (zero ngons, strictly manifold)
    r_bot = rings[0]
    for s in range(1, sides - 1):
        f = bm.faces.new((r_bot[0], r_bot[s + 1], r_bot[s]))
        f.material_index = mat_index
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
        f.material_index = mat_index
        f.smooth = True
        for loop, uv in zip(f.loops, ((u0, v_top), (u1, v_top), (0.5 * (u0 + u1), v_end))):
            loop[uv_layer].uv = uv
        created_faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return vecs


# 7-vertex, 6-triangle trimmed diamond/leaf-fan sprig template (exact bush_hazel_01 craft)
SPRIG_LOCAL = (
    ( 0.00, 0.00),  # 0: base stem
    (-0.50, 0.22),  # 1: lower-left
    ( 0.50, 0.22),  # 2: lower-right
    ( 0.00, 0.50),  # 3: mid-spine
    (-0.50, 0.80),  # 4: upper-left
    ( 0.50, 0.80),  # 5: upper-right
    ( 0.00, 1.00),  # 6: tip
)

SPRIG_TRIS = (
    (0, 2, 3),
    (0, 3, 1),
    (1, 3, 4),
    (3, 2, 5),
    (3, 5, 6),
    (3, 6, 4),
)


def make_sprig_verts(center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
                     anchor_frac=0.46, min_z=0.015, min_nz_floor=0.30):
    """Build 7 world-space vertices for a sculpted 3D curved/cupped leaf-sprig card oriented
    tangentially to `up_target` with shoot axis along `grow_hint`."""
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
        for lx, ly in SPRIG_LOCAL:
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
        for a, b, c in SPRIG_TRIS:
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


def add_sprig_card(bm, uv_layer, face_meta, atlas_tiles, center_pt, up_target, grow_hint,
                   length, width, arch, droop, cup, twist, tile_name, flip_u, meta_tuple,
                   anchor_frac=0.46, min_z=0.015, min_nz_floor=0.30, mat_index=0):
    u0, u1, v0, v1 = atlas_tiles[tile_name]
    world_pts = make_sprig_verts(
        center_pt, up_target, grow_hint, length, width, arch, droop, cup, twist,
        anchor_frac=anchor_frac, min_z=min_z, min_nz_floor=min_nz_floor,
    )
    bm_verts = [bm.verts.new(p) for p in world_pts]
    for tri in SPRIG_TRIS:
        f = bm.faces.new((bm_verts[tri[0]], bm_verts[tri[1]], bm_verts[tri[2]]))
        f.material_index = mat_index
        f.smooth = True
        for loop, vi in zip(f.loops, tri):
            lx, ly = SPRIG_LOCAL[vi]
            un = 0.5 + lx
            if flip_u:
                un = 1.0 - un
            u = u0 + un * (u1 - u0)
            v = v0 + ly * (v1 - v0)
            loop[uv_layer].uv = (u, v)
        face_meta.append(meta_tuple)


def add_arched_card(bm, uv_layer, face_meta, atlas_tiles, base_pt, yaw, pitch_base,
                    length, width, bend_deg=42.0, cup=0.08, twist_deg=0.0,
                    tile_name="mid", flip_u=False, meta_tuple=None,
                    segs=3, width_profile=None, min_z=0.0, mat_index=0):
    """Build a sculpted curved/arched botanical card (grass clump, sedge fan, fern frond,
    reed spray, wild herb, or low ground-cover tuft) rooted at `base_pt` and curving smoothly
    outward along `yaw` from initial elevation `pitch_base` (radians from horizontal, e.g. 1.25
    nearly vertical -> drooping downward by `bend_deg` along its length).
    Uses a clean spine-ribbed cross-section (3 verts per row -> subtle V-cup) or flat 2-vert rows
    so cards stay strictly low-poly (6..10 tris/card) while curving gracefully in 3D!"""
    u0, u1, v0, v1 = atlas_tiles[tile_name]
    if width_profile is None:
        # Organic botanical taper: slightly narrower at root, widest mid-blade, gently tapered tip
        width_profile = [0.78, 1.02, 0.96, 0.72]
    n_rows = len(width_profile)
    segs = n_rows - 1

    dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    right_xy = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
    bend_rad = math.radians(bend_deg)
    twist_rad = math.radians(twist_deg)

    # Integrate spine curve so total arc length matches `length` accurately
    ds = length / segs
    spine = [Vector(base_pt)]
    for i in range(1, n_rows):
        t_mid = (i - 0.5) / segs
        ang = pitch_base - bend_rad * (t_mid ** 1.25)
        step = dir_xy * (math.cos(ang) * ds) + Vector((0.0, 0.0, math.sin(ang) * ds))
        spine.append(spine[-1] + step)

    # Use 3-column cupped cross-section when cup is noticeable, or 2-column for ultra-lightweight blades
    use_mid = abs(cup) > 1e-4 and segs <= 3
    rows = []
    uv_rows = []
    for i in range(n_rows):
        t = i / segs
        w_half = 0.5 * width * width_profile[i]
        ang = pitch_base - bend_rad * (t ** 1.25)
        tang = (dir_xy * math.cos(ang) + Vector((0.0, 0.0, math.sin(ang)))).normalized()
        up_n = right_xy.cross(tang).normalized()
        tw = twist_rad * t
        ct, st = math.cos(tw), math.sin(tw)
        r_vec = right_xy * ct + up_n * st
        u_vec = -right_xy * st + up_n * ct

        c_pt = spine[i]
        v_coord = v0 + t * (v1 - v0)
        if use_mid:
            # 3 points across width: left, center (cupped), right
            cup_off = cup * width * math.sin(math.pi * max(0.12, min(0.88, t)))
            p_l = c_pt - r_vec * w_half + u_vec * cup_off
            p_m = c_pt - u_vec * (cup_off * 0.45)
            p_r = c_pt + r_vec * w_half + u_vec * cup_off
            pts = [p_l, p_m, p_r]
            us = [0.0, 0.5, 1.0]
        else:
            p_l = c_pt - r_vec * w_half
            p_r = c_pt + r_vec * w_half
            pts = [p_l, p_r]
            us = [0.0, 1.0]

        if i == 0:
            for p in pts:
                p.z = max(min_z, p.z)
        else:
            for p in pts:
                p.z = max(min_z, p.z)

        row_verts = [bm.verts.new(p) for p in pts]
        row_uvs = [(u0 + ((1.0 - un) if flip_u else un) * (u1 - u0), v_coord) for un in us]
        rows.append(row_verts)
        uv_rows.append(row_uvs)

    for i in range(segs):
        r0, r1 = rows[i], rows[i + 1]
        uv0, uv1 = uv_rows[i], uv_rows[i + 1]
        cols = len(r0) - 1
        for c in range(cols):
            # Split quad cleanly into 2 triangles (zero ngons, crisp tangent interpolation)
            for tri_idx in (
                ((r0[c], uv0[c]), (r0[c + 1], uv0[c + 1]), (r1[c + 1], uv1[c + 1])),
                ((r0[c], uv0[c]), (r1[c + 1], uv1[c + 1]), (r1[c], uv1[c])),
            ):
                f = bm.faces.new((tri_idx[0][0], tri_idx[1][0], tri_idx[2][0]))
                f.material_index = mat_index
                f.smooth = True
                for lp, (_, uv_pt) in zip(f.loops, tri_idx):
                    lp[uv_layer].uv = uv_pt
                if face_meta is not None:
                    face_meta.append(meta_tuple)


def apply_stem_occlusion_vcol(me, z_top=0.90, min_val=0.86):
    """Apply lifted COLOR_0 ('occlusion': min_val..1.00) on woody stems so Cycles ORM AO
    does not double-darken bark canes."""
    col_attr = me.color_attributes.get("occlusion") or me.color_attributes.new(
        name="occlusion", type='BYTE_COLOR', domain='CORNER'
    )
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")
    verts = me.vertices
    span = 1.0 - min_val
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            t = max(0.0, min(1.0, co.z / max(0.05, z_top)))
            val = min_val + span * (t ** 0.80)
            r = min(1.0, val * (0.98 + 0.02 * t))
            g = min(1.0, val * (0.99 + 0.01 * t))
            b = min(1.0, val)
            col_attr.data[li].color = (r, g, b, 1.0)
    me.update()


def apply_dome_normals(me, face_meta, dome_weight=0.72, up_bias=0.50):
    """Apply per-lobe spherical/dome custom split normals (72% upward-tilted dome + 28% local).
    `face_meta[pi]` must start with `(c_vec, ...)` where `c_vec` is the lobe center Vector."""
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

    lw = 1.0 - dome_weight
    for pi, poly in enumerate(me.polygons):
        c_vec = face_meta[pi][0]
        for li in poly.loop_indices:
            vi = loops[li].vertex_index
            co = Vector(verts[vi].co)
            out = co - c_vec
            out = out.normalized() if out.length > 1e-6 else Vector((0.0, 0.0, 1.0))
            dome_n = Vector((out.x, out.y, max(out.z, -0.15) + up_bias)).normalized()
            local_n = local_vnorm[vi]
            blended = dome_n * dome_weight + local_n * lw
            blended = blended.normalized() if blended.length > 1e-6 else dome_n
            loop_normals[li] = tuple(blended)

    me.normals_split_custom_set(loop_normals)
    me.update()


def apply_ground_normals(me, center_z=0.02, up_weight=0.84, radial_weight=0.16):
    """Apply terrain-blended predominantly upward (+Z) custom split normals for low grass,
    sedge, ferns, and ground-cover understory so blades light smoothly like velvet terrain."""
    verts = me.vertices
    loops = me.loops
    loop_normals = [None] * len(loops)
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = Vector(verts[loops[li].vertex_index].co)
            rad = Vector((co.x, co.y, max(0.0, co.z - center_z) * 0.4))
            if rad.length > 1e-5:
                rad.normalize()
            else:
                rad = Vector((0.0, 0.0, 1.0))
            n = Vector((rad.x * radial_weight, rad.y * radial_weight, up_weight + rad.z * radial_weight))
            n.normalize()
            loop_normals[li] = tuple(n)
    me.normals_split_custom_set(loop_normals)
    me.update()


def apply_shrub_occlusion_vcol(me, face_meta, total_h, bush_core=(0.0, 0.0, 0.34),
                               core_rad=0.82, min_ao=0.46, low_z_cut=0.20):
    """Apply macro interior-to-exterior AO & warm-tip/cool-interior tint in COLOR_0 ('occlusion').
    `face_meta[pi]` = `(c_vec, (rx, ry, rz), sprig_jitter, is_warm_accent)`."""
    col_attr = me.color_attributes.get("occlusion") or me.color_attributes.new(
        name="occlusion", type='BYTE_COLOR', domain='CORNER'
    )
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")

    verts = me.vertices
    loops = me.loops
    core_v = Vector(bush_core)
    for pi, poly in enumerate(me.polygons):
        c_vec, (rx, ry, rz), sprig_jitter, is_warm = face_meta[pi]
        for li in poly.loop_indices:
            co = Vector(verts[loops[li].vertex_index].co)
            d_lobe = math.sqrt(
                ((co.x - c_vec.x) / max(0.05, rx)) ** 2
                + ((co.y - c_vec.y) / max(0.05, ry)) ** 2
                + ((co.z - c_vec.z) / max(0.05, rz)) ** 2
            )
            d_core = (co - core_v).length / max(0.1, core_rad)
            h_fac = max(0.0, min(1.0, (co.z - 0.04) / max(0.1, total_h - 0.12)))

            outer = max(0.0, min(1.0, 0.42 * min(1.0, d_lobe) + 0.28 * min(1.0, d_core) + 0.30 * h_fac))
            base_ao = min_ao + (1.02 - min_ao) * (outer ** 0.85)
            if co.z < low_z_cut:
                base_ao *= 0.84 + 0.16 * max(0.0, co.z / max(0.01, low_z_cut))
            val = base_ao * sprig_jitter

            warm = max(0.0, min(1.0, (outer - 0.35) / 0.65))
            if is_warm:
                warm = min(1.0, warm + 0.20)
            r = max(0.0, min(1.0, val * (0.94 + 0.09 * warm)))
            g = max(0.0, min(1.0, val * (0.98 + 0.02 * warm)))
            b = max(0.0, min(1.0, val * (1.04 - 0.12 * warm)))
            col_attr.data[li].color = (r, g, b, 1.0)
    me.update()


def apply_clump_occlusion_vcol(me, face_meta, max_h, max_r, root_ao=0.58,
                               tip_warm=0.07, root_cool=0.05):
    """Apply root-to-tip & center-to-outer grounding AO in COLOR_0 ('occlusion') for grass,
    sedge, ferns, reeds, herbs, and low understory carpets.
    `face_meta[pi]` = `(center_vec, card_jitter, warm_boost)` (optional: pass None for uniform jitter 1.0)."""
    col_attr = me.color_attributes.get("occlusion") or me.color_attributes.new(
        name="occlusion", type='BYTE_COLOR', domain='CORNER'
    )
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = me.color_attributes.find("occlusion")

    verts = me.vertices
    loops = me.loops
    for pi, poly in enumerate(me.polygons):
        if face_meta is not None and pi < len(face_meta) and face_meta[pi] is not None:
            meta = face_meta[pi]
            jitter = meta[1] if len(meta) > 1 else 1.0
            warm_boost = meta[2] if len(meta) > 2 else 0.0
        else:
            jitter, warm_boost = 1.0, 0.0
        for li in poly.loop_indices:
            co = Vector(verts[loops[li].vertex_index].co)
            h_t = max(0.0, min(1.0, co.z / max(0.04, max_h)))
            r_t = max(0.0, min(1.0, math.hypot(co.x, co.y) / max(0.10, max_r)))
            # Smooth vertical root grounding + subtle outer edge lift
            t = max(0.0, min(1.0, 0.72 * (h_t ** 0.75) + 0.28 * r_t))
            val = (root_ao + (1.02 - root_ao) * t) * jitter
            warm = max(0.0, min(1.0, (h_t - 0.25) / 0.75 + warm_boost))
            r = max(0.0, min(1.0, val * (0.96 + tip_warm * warm)))
            g = max(0.0, min(1.0, val * (0.99 + 0.02 * warm)))
            b = max(0.0, min(1.0, val * (1.0 + root_cool * (1.0 - h_t) - 0.10 * warm)))
            col_attr.data[li].color = (r, g, b, 1.0)
    me.update()
