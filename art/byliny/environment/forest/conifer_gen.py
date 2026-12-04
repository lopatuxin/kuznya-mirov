# Procedural AAA isometric-ARPG 3D conifer generator for Byliny ("Заросший тракт" mountain forest).
#
# Shared architecture for all 8 mountain forest models (European spruces, Scots pines, cliff saplings,
# and weathered northern snags):
#   - Sculpted organic tapering trunks with fluted root buttresses (lowest vertex strictly Z = 0.0,
#     designed to sink 0.55..0.85 m cleanly into sloped mossy cliff tops and upper plateau terrain).
#   - Real tiled ambientCG bark (`Bark012` for spruce, `Bark014` low + `Bark015` cinnamon upper for
#     Scots pine) with matte roughness (>= 0.86) and normal maps — deduplicated across all models by
#     the engine's KTX2 importer.
#   - Sculpted 3x3 curved arched 3D bough cards (drooping lengthwise + domed crosswise, zero flat
#     paper planes) mapped to the 2048x2048 Cycles-baked dead-matte `spruce_bough` / `pine_bough`
#     atlases (`alphaMode: MASK`, `alphaCutoff: 0.38`).
#   - Smooth conical-dome + upward-biased split vertex normals so both sides of single-sided cards
#     shade as one unified 3D volume in WebGPU/WebGL2 (`cull_mode: None`) and Blender EEVEE.
#   - Deep per-vertex `COLOR_0` ("occlusion") crown ambient occlusion & subtle warm-tip / cool-core
#     boreal tinting, exported cleanly BEFORE wiring Blender preview Multiply nodes.

import math
import os
import random
import bpy
import bmesh
from mathutils import Matrix, Vector

REPO = r"c:\projects\kuznya-mirov"
TRANSPORT_TEX = os.path.join(REPO, "art", "transport", "textures")
FOREST_TEX = os.path.join(REPO, "art", "byliny", "environment", "forest", "textures")

UP = Vector((0.0, 0.0, 1.0))
DOWN = Vector((0.0, 0.0, -1.0))


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _smoothstep(e0, e1, x):
    t = _clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _along(pts, t):
    lens = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(lens)
    if total <= 1e-6:
        return pts[0].copy(), UP.copy()
    goal = _clamp(t, 0.0, 1.0) * total
    for a, b, ln in zip(pts, pts[1:], lens):
        if goal <= ln or b is pts[-1]:
            k = min(1.0, goal / ln) if ln > 1e-6 else 0.0
            return a.lerp(b, k), (b - a).normalized()
        goal -= ln
    return pts[-1].copy(), (pts[-1] - pts[-2]).normalized()


def _grow_curve(start, direction, length, rnd, steps, lift_fn, jitter):
    d = Vector(direction).normalized()
    p = Vector(start)
    pts = [p.copy()]
    step = length / max(1, steps)
    for i in range(steps):
        t = (i + 0.5) / steps
        wob = Vector((rnd.uniform(-1.0, 1.0), rnd.uniform(-1.0, 1.0), rnd.uniform(-0.7, 0.7))) * jitter
        d = (d + (UP * lift_fn(t) + wob) * step).normalized()
        p = p + d * step
        pts.append(p.copy())
    return pts


def _turn(axis, angle_from, spin, side=None):
    axis = axis.normalized()
    if side is None:
        side = axis.cross(UP)
        side = side.normalized() if side.length > 1e-4 else axis.orthogonal().normalized()
    other = axis.cross(side).normalized()
    perp = side * math.cos(spin) + other * math.sin(spin)
    return (axis * math.cos(angle_from) + perp * math.sin(angle_from)).normalized()


def _edge_noise(rnd, lo, hi, count=7):
    bumps = [rnd.uniform(lo, hi) for _ in range(count)]

    def at(a):
        x = (a % 1.0) * count
        i = int(x)
        k = x - i
        return bumps[i % count] * (1.0 - k) + bumps[(i + 1) % count] * k

    return at


def _gltf_output_group():
    name = "glTF Material Output"
    g = bpy.data.node_groups.get(name)
    if g is None:
        g = bpy.data.node_groups.new(name, "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def make_bark_material(name, folder_name, tint_hex="#8a7d70", relief=1.15, min_rough=0.88, use_arm=True):
    """Matte tiled bark material from `art/transport/textures/<folder_name>` (color + normal + optional arm)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    folder = os.path.join(TRANSPORT_TEX, folder_name)

    def img(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(folder, fname), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img("color.jpg", False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    arm_path = os.path.join(folder, "arm.jpg")
    if use_arm and os.path.exists(arm_path):
        t_arm = img("arm.jpg", True)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        L(t_arm.outputs["Color"], sep.inputs["Color"])
        # Keep bark strictly matte (no wet-plastic shine)
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.clamp = True
        r_map.inputs["From Min"].default_value = 0.0
        r_map.inputs["From Max"].default_value = 1.0
        r_map.inputs["To Min"].default_value = float(min_rough)
        r_map.inputs["To Max"].default_value = 0.98
        L(sep.outputs["Green"], r_map.inputs["Value"])
        L(r_map.outputs["Result"], bsdf.inputs["Roughness"])

        g_occ = nt.nodes.new("ShaderNodeGroup")
        g_occ.node_tree = _gltf_output_group()
        L(sep.outputs["Red"], g_occ.inputs["Occlusion"])
    else:
        bsdf.inputs["Roughness"].default_value = max(0.90, float(min_rough))

    nrm_path = os.path.join(folder, "normal.jpg")
    if os.path.exists(nrm_path):
        t_nrm = img("normal.jpg", True)
        nrm = nt.nodes.new("ShaderNodeNormalMap")
        nrm.inputs["Strength"].default_value = float(relief)
        L(t_nrm.outputs["Color"], nrm.inputs["Color"])
        L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    m.use_backface_culling = True
    return m


def make_bough_material(name, atlas_folder, cutoff=0.38, relief=0.60, tint_hex="#ffffff"):
    """Alpha-cutout MASK conifer bough material using our 2048px Cycles-baked matte bough atlas."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    folder = os.path.join(FOREST_TEX, atlas_folder)

    def img(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(folder, fname), check_existing=True)
        t.image.reload()
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img("color.png", False)
    nt.nodes.active = tc
    if tint_hex.lower() != "#ffffff":
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        L(tc.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
        L(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        L(tc.outputs["Color"], bsdf.inputs["Base Color"])

    # glTF exporter recognizes GREATER_THAN on Alpha -> alphaMode: MASK with alphaCutoff
    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = float(cutoff)
    L(tc.outputs["Alpha"], cut.inputs[0])
    L(cut.outputs["Value"], bsdf.inputs["Alpha"])

    t_arm = img("arm.png", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs["Green"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output_group()
    L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

    t_nrm = img("normal.png", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    return m


def wire_vertex_color_preview(materials, layer_name="occlusion"):
    """Multiply COLOR_0 into Base Color AFTER GLB export so EEVEE beauty renders & live viewport
    match exact engine/shaders/scene3d.wgsl (`in.color.rgb * base_sample.rgb`)."""
    for m in materials:
        nt = m.node_tree
        L = nt.links.new
        bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = layer_name
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        if src is not None:
            L(src, mul.inputs[6])
        else:
            mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
        L(vc.outputs["Color"], mul.inputs[7])
        L(mul.outputs[2], bsdf.inputs["Base Color"])


class ConiferBuilder:
    """Mesh builder for 3D conifers: fluted root-flared trunks, curved branches, and 3x3 arched
    bough cards with custom crown normals and per-vertex boreal occlusion."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.verify()
        self.materials = []
        self.tiles = {}
        # Track foliage card faces with metadata for smooth crown-volume shading:
        #   card_meta[face] = (card_up_normal, bough_tone_mul, tip_t_per_vert_dict)
        self.card_faces = {}
        self.wood_tone = {}

    def add_mat(self, material, tile_meters=1.0):
        idx = len(self.materials)
        self.materials.append(material)
        self.tiles[idx] = tile_meters
        return idx

    def trunk_tube(self, pts, radii, sides, mat_fn, root_flutes=6, flare_h=1.35, flare_amp=0.58,
                   phase=0.0, cap_ends=True):
        """Trunk tube with organic root buttress fluting at base (Z = 0..flare_h)."""
        pick = mat_fn if callable(mat_fn) else (lambda z, a, t: mat_fn)
        n = len(pts)
        d0 = (pts[1] - pts[0]).normalized()
        e1 = d0.orthogonal().normalized()
        rings = []
        length = 0.0
        z0 = pts[0].z
        for i, p in enumerate(pts):
            t = i / (n - 1)
            d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            e1 = (e1 - d * e1.dot(d)).normalized()
            e2 = d.cross(e1).normalized()
            if i:
                length += (p - pts[i - 1]).length
            h_above = max(0.0, p.z - z0)
            flare = math.exp(-h_above / max(0.15, flare_h * 0.42))
            ring = []
            for k in range(sides):
                ang = math.tau * k / sides
                flute = 1.0 + flare * flare_amp * (0.55 + 0.45 * math.cos(root_flutes * ang + phase))
                r = radii[i] * flute
                v = self.bm.verts.new(p + (e1 * math.cos(ang) + e2 * math.sin(ang)) * r)
                ring.append((v, r))
            rings.append((ring, length, t, p.z))

        for i in range(n - 1):
            r0, l0, t0, z_a = rings[i]
            r1, l1, t1, _ = rings[i + 1]
            for k in range(sides):
                k1 = (k + 1) % sides
                v00, rad00 = r0[k]
                v01, rad01 = r0[k1]
                v11, rad11 = r1[k1]
                v10, rad10 = r1[k]
                f = self.bm.faces.new([v00, v01, v11, v10])
                mi = pick(z_a, k / sides, t0)
                f.material_index = mi
                f.smooth = True
                meters = self.tiles.get(mi, 1.0)
                u_step = math.tau / sides / meters
                uvs = [
                    (k * u_step * rad00, l0 / meters),
                    ((k + 1) * u_step * rad01, l0 / meters),
                    ((k + 1) * u_step * rad11, l1 / meters),
                    (k * u_step * rad10, l1 / meters),
                ]
                for lp, uv_val in zip(f.loops, uvs):
                    lp[self.uv].uv = uv_val
                self.wood_tone[f] = 1.0

        if cap_ends and sides >= 3:
            # Bottom cap (outward normal -Z) & top cap (+Z) so trunk is watertight for mesh gates
            bot_verts = [vr[0] for vr in reversed(rings[0][0])]
            f_bot = self.bm.faces.new(bot_verts)
            f_bot.material_index = pick(rings[0][3], 0.0, 0.0)
            for lp in f_bot.loops:
                lp[self.uv].uv = (0.5, 0.5)
            self.wood_tone[f_bot] = 0.65

            top_verts = [vr[0] for vr in rings[-1][0]]
            f_top = self.bm.faces.new(top_verts)
            f_top.material_index = pick(rings[-1][3], 0.0, 1.0)
            for lp in f_top.loops:
                lp[self.uv].uv = (0.5, 0.5)
            self.wood_tone[f_top] = 0.85

    def branch_tube(self, pts, radii, sides, mat_fn, uv_shift=(0.0, 0.0), tone=1.0):
        pick = mat_fn if callable(mat_fn) else (lambda z, a, t: mat_fn)
        n = len(pts)
        d0 = (pts[1] - pts[0]).normalized()
        e1 = d0.orthogonal().normalized()
        rings = []
        length = 0.0
        for i, p in enumerate(pts):
            t = i / (n - 1)
            d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            e1 = (e1 - d * e1.dot(d)).normalized()
            e2 = d.cross(e1).normalized()
            if i:
                length += (p - pts[i - 1]).length
            ring = [
                self.bm.verts.new(p + (e1 * math.cos(math.tau * k / sides) + e2 * math.sin(math.tau * k / sides)) * radii[i])
                for k in range(sides)
            ]
            rings.append((ring, length, t, p.z))

        for i in range(n - 1):
            r0, l0, t0, z_a = rings[i]
            r1, l1, t1, _ = rings[i + 1]
            for k in range(sides):
                k1 = (k + 1) % sides
                f = self.bm.faces.new([r0[k], r0[k1], r1[k1], r1[k]])
                mi = pick(z_a, k / sides, t0)
                f.material_index = mi
                f.smooth = True
                meters = self.tiles.get(mi, 1.0)
                u0 = math.tau * radii[i] * k / sides / meters + uv_shift[0]
                u1 = math.tau * radii[i] * (k + 1) / sides / meters + uv_shift[0]
                for lp, uv_val in zip(f.loops, ((u0, l0 / meters + uv_shift[1]), (u1, l0 / meters + uv_shift[1]),
                                                (u1, l1 / meters + uv_shift[1]), (u0, l1 / meters + uv_shift[1]))):
                    lp[self.uv].uv = uv_val
                self.wood_tone[f] = tone

        # Cap tip cleanly
        if sides >= 3:
            f_tip = self.bm.faces.new(rings[-1][0])
            f_tip.material_index = pick(rings[-1][3], 0.0, 1.0)
            for lp in f_tip.loops:
                lp[self.uv].uv = (0.5, 0.5)
            self.wood_tone[f_tip] = tone

    def bough_card(self, base, axis, up_hint, length, width, tile_xy, mi,
                   droop=0.16, tip_lift=0.05, dome=0.22, tone=1.0, flip_u=False):
        """Sculpted 3x3 curved 3D conifer bough frond (4 quads = 8 tris):
          - Arches along `axis` with natural weight `droop` and subtle upward `tip_lift` at end
          - Domes crosswise by `dome` so lateral shoots drape downward like a real spruce bough
          - Maps cleanly into quadrant `tile_xy` = (qx, qy) in {0,1}x{0,1} of the 2048px 2x2 atlas
        """
        v = axis.normalized()
        n = up_hint - v * up_hint.dot(v)
        n = n.normalized() if n.length > 1e-4 else v.orthogonal().normalized()
        u = v.cross(n).normalized()

        # 3 rows along length (t = 0.0, 0.52, 1.0) x 3 cols across width (s = -0.5, 0.0, +0.5)
        ts = (0.0, 0.52, 1.0)
        ss = (-0.5, 0.0, 0.5)
        grid = []
        for t in ts:
            # Smooth sag in middle + gentle spruce tip curl upward at t=1
            arch_z = -droop * length * (t * (1.0 - 0.35 * t)) + tip_lift * length * (t ** 2.6)
            center = base + v * (length * t) + n * arch_z
            row = []
            # Taper crosswise width slightly at stem root so cards tuck neatly onto branches
            row_w = width * (0.78 + 0.22 * math.sin(math.pi * (0.15 + 0.85 * t)))
            for s in ss:
                # Crosswise dome: edges hang downward along -n proportional to s^2 and t
                edge_drop = -dome * row_w * (s * s * 4.0) * (0.28 + 0.72 * t)
                p = center + u * (s * row_w) + n * edge_drop
                row.append((self.bm.verts.new(p), t, abs(s) * 2.0))
            grid.append(row)

        qx, qy = tile_xy
        pad = 0.004
        u_lo = qx * 0.5 + pad
        u_hi = (qx + 1) * 0.5 - pad
        v_lo = qy * 0.5 + pad
        v_hi = (qy + 1) * 0.5 - pad
        u_cols = (u_hi, 0.5 * (u_lo + u_hi), u_lo) if flip_u else (u_lo, 0.5 * (u_lo + u_hi), u_hi)
        v_rows = (v_lo, v_lo + (v_hi - v_lo) * 0.52, v_hi)

        for ri in range(2):
            for ci in range(2):
                v00, t00, e00 = grid[ri][ci]
                v01, t01, e01 = grid[ri][ci + 1]
                v11, t11, e11 = grid[ri + 1][ci + 1]
                v10, t10, e10 = grid[ri + 1][ci]
                f = self.bm.faces.new([v00, v01, v11, v10])
                f.material_index = mi
                f.smooth = True
                uvs = (
                    (u_cols[ci], v_rows[ri]),
                    (u_cols[ci + 1], v_rows[ri]),
                    (u_cols[ci + 1], v_rows[ri + 1]),
                    (u_cols[ci], v_rows[ri + 1]),
                )
                tips = (t00, t01, t11, t10)
                edges = (e00, e01, e11, e10)
                for lp, uv_val in zip(f.loops, uvs):
                    lp[self.uv].uv = uv_val
                self.card_faces[f] = (n.copy(), tone, tips, edges)

    def finish(self, collection, crown_normal_blend=0.58, up_bias=0.48,
               core_ao=0.38, tip_boost=1.08, crown_shape="cone"):
        """Finalize mesh: shift lowest vertex strictly to Z=0.0, compute smooth crown-volume split
        normals & per-vertex boreal occlusion `COLOR_0` ("occlusion"), and link object to collection."""
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()

        min_z = min(v.co.z for v in self.bm.verts)
        if abs(min_z) > 1e-6:
            shift = Vector((0.0, 0.0, -min_z))
            for v in self.bm.verts:
                v.co += shift

        self.bm.normal_update()
        self.bm.faces.index_update()

        # Map face indices to metadata before transferring bmesh -> Mesh
        card_info = {}
        wood_info = {}
        card_pts = []
        for f, info in self.card_faces.items():
            card_info[f.index] = info
            for v in f.verts:
                card_pts.append(v.co.copy())
        for f, tval in self.wood_tone.items():
            wood_info[f.index] = tval

        if card_pts:
            c_lo = Vector((min(p.x for p in card_pts), min(p.y for p in card_pts), min(p.z for p in card_pts)))
            c_hi = Vector((max(p.x for p in card_pts), max(p.y for p in card_pts), max(p.z for p in card_pts)))
        else:
            all_pts = [v.co for v in self.bm.verts]
            c_lo = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
            c_hi = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))

        c_center = (c_lo + c_hi) * 0.5
        c_axes = Vector((
            max(0.5, (c_hi.x - c_lo.x) * 0.5),
            max(0.5, (c_hi.y - c_lo.y) * 0.5),
            max(0.5, (c_hi.z - c_lo.z) * 0.5),
        ))
        tree_h = max(1.0, max(v.co.z for v in self.bm.verts))

        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.materials:
            me.materials.append(m)

        # Build custom split normals & rich boreal vertex colors (`COLOR_0`)
        loop_normals = []
        attr = me.color_attributes.new("occlusion", "BYTE_COLOR", "CORNER")

        for poly in me.polygons:
            is_card = poly.index in card_info
            if is_card:
                card_up, bough_tone, tips, edges = card_info[poly.index]
            else:
                w_tone = wood_info.get(poly.index, 1.0)

            for k_local, li in enumerate(poly.loop_indices):
                vert = me.vertices[me.loops[li].vertex_index]
                co = vert.co
                h_rel = _clamp((co.z - c_lo.z) / max(0.5, c_hi.z - c_lo.z), 0.0, 1.0)
                if crown_shape == "umbrella":
                    # Scots pine dome/umbrella: broad flat top, shaded underside
                    env_r = max(0.45, c_axes.x * (0.58 + 0.42 * math.sin(math.pi * (0.15 + 0.72 * h_rel))))
                else:
                    # Conical radial distance relative to spruce crown envelope at this height
                    env_r = max(0.35, c_axes.x * (1.0 - 0.72 * h_rel))
                rad = math.hypot(co.x - c_center.x, co.y - c_center.y)
                rad_rel = _clamp(rad / env_r, 0.0, 1.35)

                if is_card:
                    tip_t = tips[k_local]
                    edge_t = edges[k_local]
                    # Outward conical/dome normal so the whole tree reads as a sculpted sunlit volume
                    out_xy = Vector((co.x - c_center.x, co.y - c_center.y, 0.0))
                    if out_xy.length > 1e-4:
                        out_xy.normalize()
                    else:
                        out_xy = Vector((0.0, -1.0, 0.0))
                    if crown_shape == "umbrella":
                        crown_n = (out_xy * 0.68 + UP * (0.45 + 0.65 * h_rel)).normalized()
                    else:
                        crown_n = (out_xy * 0.85 + UP * (0.35 + 0.45 * h_rel)).normalized()
                    side_n = card_up if card_up.dot(crown_n) >= -0.1 else -card_up
                    blended = (crown_n * crown_normal_blend + side_n * (1.0 - crown_normal_blend) + UP * up_bias).normalized()
                    loop_normals.append(tuple(blended))

                    # Deep boreal interior occlusion -> bright warm-lifted sunlit outer tips!
                    if crown_shape == "umbrella":
                        top_open = _smoothstep(0.52, 0.92, h_rel)
                        eff_core_ao = core_ao + (0.90 - core_ao) * top_open
                        radial_ao = eff_core_ao + (1.0 - eff_core_ao) * _smoothstep(0.15, 0.95, rad_rel)
                        tip_ao = 0.78 + 0.22 * (0.65 * tip_t + 0.35 * edge_t)
                        height_ao = 0.64 + 0.36 * _smoothstep(0.0, 0.85, h_rel)
                        ground_ao = 1.0
                    else:
                        # Near the open spire apex (h_rel > 0.76), the crown is exposed to full sky — never darken the tip!
                        apex_open = _smoothstep(0.74, 0.94, h_rel)
                        eff_core_ao = core_ao + (0.94 - core_ao) * apex_open
                        radial_ao = eff_core_ao + (1.0 - eff_core_ao) * _smoothstep(0.10, 0.92, rad_rel)
                        tip_ao = 0.76 + 0.24 * (0.65 * tip_t + 0.35 * edge_t)
                        height_ao = 0.72 + 0.28 * _smoothstep(0.0, 0.82, h_rel)
                        ground_ao = 0.76 + 0.24 * _smoothstep(0.0, 1.5, co.z)
                    ao = _clamp(radial_ao * tip_ao * height_ao * ground_ao * bough_tone, 0.30, tip_boost)

                    # Subtle color temperature shift: cool shadow inside crown, warm sunlit needles outside/top
                    warmth = _smoothstep(0.32, 0.96, 0.50 * rad_rel + 0.50 * h_rel)
                    r_col = _clamp(ao * (0.88 + 0.20 * warmth), 0.22, 1.0)
                    g_col = _clamp(ao * (0.96 + 0.08 * warmth), 0.24, 1.0)
                    b_col = _clamp(ao * (1.04 - 0.16 * warmth), 0.20, 1.0)
                    attr.data[li].color = (r_col, g_col, b_col, 1.0)
                else:
                    # Smooth wood normal (zero vector preserves Blender smooth auto-normal)
                    loop_normals.append(tuple(vert.normal))
                    # Trunk & inner branches darken richly inside the crown and at damp mossy base
                    g_damp = 0.56 + 0.44 * _smoothstep(0.0, 1.4, co.z)
                    in_crown = _smoothstep(c_lo.z - 0.5, c_lo.z + 1.5, co.z)
                    crown_shade = 1.0 - 0.38 * in_crown * (1.0 - _smoothstep(0.15, 0.85, rad_rel))
                    v_col = _clamp(g_damp * crown_shade * w_tone, 0.34, 1.0)
                    attr.data[li].color = (v_col, v_col * 0.99, v_col * 0.96, 1.0)

        me.normals_split_custom_set(loop_normals)
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
        me.update()

        obj = bpy.data.objects.new(self.name, me)
        collection.objects.link(obj)
        return obj


def build_spruce(name, collection, seed=101, height=11.6, base_radius=2.75, trunk_r=0.23,
                 crown_start=0.14, lean=0.028, whorl_step=(0.44, 0.62), density=1.0,
                 asymmetry=0.22, snag_stubs=6, bark_tint="#8a7d70", bough_tint="#ffffff",
                 card_scale=1.0):
    """Build a sculpted European mountain spruce (`spruce_tall_01/02`, `spruce_mid_01`, `spruce_young_01`)."""
    rnd = random.Random(seed)
    cb = ConiferBuilder(name)

    m_bark = make_bark_material(f"{name}_bark", "Bark012", tint_hex=bark_tint, relief=1.20, min_rough=0.88)
    m_bough = make_bough_material(f"{name}_bough", "spruce_bough", cutoff=0.38, relief=0.58, tint_hex=bough_tint)
    mi_bark = cb.add_mat(m_bark, tile_meters=0.78)
    mi_bough = cb.add_mat(m_bough, tile_meters=1.0)

    # 1) Organic tapering trunk with fluted root buttresses (root starts at Z=0.0)
    lean_dir = Vector((rnd.uniform(-lean, lean), rnd.uniform(-lean, lean), 1.0)).normalized()
    trunk_steps = max(14, int(height / 0.55))
    trunk = _grow_curve(Vector((0.0, 0.0, 0.0)), lean_dir, height * 0.96, rnd, trunk_steps, lambda t: 0.0, 0.018)
    trunk_radii = [
        max(0.022, trunk_r * ((1.0 - (i / trunk_steps)) ** 1.08) + 0.012)
        for i in range(trunk_steps + 1)
    ]
    cb.trunk_tube(
        trunk, trunk_radii, sides=10, mat_fn=mi_bark,
        root_flutes=rnd.randint(5, 6), flare_h=min(1.45, height * 0.14),
        flare_amp=0.55, phase=rnd.uniform(0.0, math.tau),
    )

    # 2) Weathered dead lower branch stubs below live crown skirt
    skirt_z = height * crown_start
    for k in range(snag_stubs):
        z_s = rnd.uniform(max(0.75, skirt_z * 0.48), skirt_z + 0.85)
        t_s = _clamp(z_s / (height * 0.96), 0.06, 0.30)
        p0, _ = _along(trunk, t_s)
        ang = k * 2.39996 + rnd.uniform(-0.4, 0.4)
        out = Vector((math.cos(ang), math.sin(ang), 0.0))
        s_dir = (out * 0.88 + DOWN * rnd.uniform(0.28, 0.52)).normalized()
        s_len = rnd.uniform(0.45, 1.05) * (base_radius / 2.75)
        stub_pts = _grow_curve(p0, s_dir, s_len, rnd, 3, lambda s: -0.25 + 0.4 * s, 0.22)
        r_s = trunk_r * rnd.uniform(0.16, 0.24)
        cb.branch_tube(stub_pts, [r_s, r_s * 0.68, r_s * 0.42, 0.012], sides=4, mat_fn=mi_bark, tone=0.72)

    # 3) Multi-tier irregular spiral whorls with sweeping wooden limbs + plush 3D draped spruce boughs
    phase_a = rnd.uniform(0.0, math.tau)
    phase_b = rnd.uniform(0.0, math.tau)
    z = skirt_z
    whorl = 0
    z_top = height * 0.94

    while z < z_top:
        rel = _clamp((z - skirt_z) / max(1.0, z_top - skirt_z), 0.0, 1.0)
        # Concave-flared conifer profile: broad lush skirt, rhythmic tier ledges, crisp pointed spire!
        base_env = ((1.0 - rel) ** 0.90) * (0.96 + 0.14 * math.sin(rel * math.pi))
        tier_wave = 1.0 + asymmetry * (0.60 * math.sin(rel * 16.0 + phase_a) + 0.40 * math.cos(rel * 27.0 + phase_b))
        # Taper cleanly down to 0.18 m at top whorls so side silhouette forms a sharp pointed spire
        whorl_reach = max(0.18, base_radius * base_env * tier_wave)

        # Keep upper whorls full enough (at least 4 limbs) so side profile never looks sparse!
        n_limbs = int(round((6.0 - 1.7 * rel) * density))
        n_limbs = max(4, min(7, n_limbs + rnd.randint(-1, 1)))

        for k in range(n_limbs):
            spin = whorl * 0.72 + (math.tau * k / n_limbs) + rnd.uniform(-0.30, 0.30)
            out = Vector((math.cos(spin), math.sin(spin), 0.0))
            p0, _ = _along(trunk, _clamp(z / (height * 0.96), 0.04, 0.98))

            # Lower boughs sag gracefully then sweep up at ends; upper shoots angle upward while draping fronds
            tilt_deg = 104.0 - 46.0 * (rel ** 1.15) + rnd.uniform(-6.0, 6.0)
            tilt = math.radians(tilt_deg)
            b_dir = (UP * math.cos(tilt) + out * math.sin(tilt)).normalized()
            b_len = whorl_reach * rnd.uniform(0.82, 1.16)
            droop_amt = 0.62 * (1.0 - rel)

            b_pts = _grow_curve(
                p0, b_dir, b_len, rnd, 4,
                lambda s, d=droop_amt, r=rel: (-0.50 * d + 1.00 * s * s * (0.55 + 0.45 * d)) if r < 0.78 else (0.28 * s),
                0.08,
            )
            # Slender darkened branch tubes sit slightly under the lush needle carpet (never poking above!)
            r0 = max(0.012, trunk_r * (0.19 * (1.0 - 0.68 * rel) + 0.035))
            under_pts = [
                b_pts[0] - UP * 0.04,
                b_pts[2] - UP * 0.06,
                b_pts[4] - UP * 0.05,
            ]
            cb.branch_tube(
                under_pts,
                [r0, r0 * 0.52, max(0.006, r0 * 0.20)],
                sides=4 if rel < 0.45 else 3,
                mat_fn=mi_bark,
                uv_shift=(rnd.random(), rnd.random()),
                tone=0.56,
            )

            limb_tone = rnd.uniform(0.90, 1.11)

            def pick_tile(is_tip=False):
                if rel > 0.76:
                    return (1, 1) if (is_tip or rnd.random() < 0.60) else (0, 1)
                if rel > 0.40:
                    return rnd.choice([(1, 0), (0, 1), (0, 1)])
                return rnd.choice([(0, 0), (1, 0), (0, 0)])

            # 1) Lateral flanking sprays with 3D tent/drape roll (28..44 deg) so BOTH 55 deg isometric
            #    AND 15 deg close-up side views see thick hanging conifer curtains, NEVER flat slices!
            n_pairs = max(1, int(round((b_len / max(0.38, 0.78 * card_scale)) * density)))
            for j in range(n_pairs):
                s_pos = 0.14 + 0.68 * (j + rnd.uniform(0.0, 0.30)) / max(1, n_pairs)
                s_pos = min(0.84, s_pos)
                bp, bd = _along(b_pts, s_pos)
                card_len = (0.42 + 0.84 * ((1.0 - rel) ** 0.85)) * card_scale * (1.0 - 0.18 * s_pos) * rnd.uniform(0.88, 1.12)
                card_w = card_len * (rnd.uniform(0.82, 0.96) if rel < 0.72 else rnd.uniform(0.64, 0.78))
                flat_d = Vector((bd.x, bd.y, 0.0))
                flat_d = flat_d.normalized() if flat_d.length > 1e-4 else out
                for sign in (-1, 1):
                    side_ang = sign * math.radians(rnd.uniform(34.0, 58.0))
                    ca, sa = math.cos(side_ang), math.sin(side_ang)
                    lat_xy = Vector((flat_d.x * ca - flat_d.y * sa, flat_d.x * sa + flat_d.y * ca, 0.0))
                    pitch_z = -0.30 * (1.0 - 0.55 * rel) + 0.14 * rel + rnd.uniform(-0.08, 0.06)
                    c_axis = (lat_xy + UP * pitch_z).normalized()
                    # Roll outward along branch axis (26..42 deg) so side silhouette is lush and 3D!
                    drape_roll = sign * math.radians(rnd.uniform(26.0, 44.0))
                    base_up = (UP * 1.15 + lat_xy * 0.52).normalized()
                    up_h = Matrix.Rotation(drape_roll, 3, c_axis) @ base_up
                    cb.bough_card(
                        bp + UP * 0.04 - c_axis * (0.10 * card_scale),
                        c_axis,
                        up_h,
                        card_len,
                        card_w,
                        pick_tile(False),
                        mi_bough,
                        droop=0.24 * (1.0 - 0.38 * rel),
                        tip_lift=0.06 * (1.0 - 0.4 * rel),
                        dome=0.30,
                        tone=limb_tone * rnd.uniform(0.93, 1.07),
                        flip_u=(sign < 0),
                    )

            # 2) Central upper spine mantle frond blanketing the woody branch spine cleanly from above
            mid_p, mid_d = _along(b_pts, 0.24)
            mid_flat = Vector((mid_d.x, mid_d.y, 0.0))
            mid_flat = mid_flat.normalized() if mid_flat.length > 1e-4 else out
            mantle_axis = (mid_flat + UP * (-0.22 * (1.0 - rel) + 0.16 * rel)).normalized()
            mantle_len = max(0.68 * card_scale, b_len * 0.74) * rnd.uniform(0.90, 1.08)
            mantle_up = Matrix.Rotation(math.radians(rnd.uniform(-16.0, 16.0)), 3, mantle_axis) @ (UP * 1.25 + mid_flat * 0.45).normalized()
            cb.bough_card(
                mid_p + UP * 0.07,
                mantle_axis,
                mantle_up,
                mantle_len,
                mantle_len * 0.84,
                pick_tile(False),
                mi_bough,
                droop=0.22 * (1.0 - 0.45 * rel),
                tip_lift=0.05,
                dome=0.32,
                tone=limb_tone * rnd.uniform(0.95, 1.06),
                flip_u=rnd.random() < 0.5,
            )

            # 3) Outer hero tip frond extending past branch end with slight downward-draped side volume
            tip_p, tip_d = _along(b_pts, 0.78)
            tip_flat = Vector((tip_d.x, tip_d.y, 0.0))
            tip_flat = tip_flat.normalized() if tip_flat.length > 1e-4 else out
            tip_axis = (tip_flat + UP * (-0.16 * (1.0 - rel) + 0.28 * rel)).normalized()
            tip_len = (0.48 + 0.80 * ((1.0 - rel) ** 0.85)) * card_scale * rnd.uniform(0.88, 1.12)
            tip_w = tip_len * (0.86 if rel < 0.70 else 0.66)
            tip_up = Matrix.Rotation(math.radians(rnd.uniform(-22.0, 22.0)), 3, tip_axis) @ (UP * 1.22 + tip_flat * 0.52).normalized()
            cb.bough_card(
                tip_p + UP * 0.04,
                tip_axis,
                tip_up,
                tip_len,
                tip_w,
                pick_tile(True),
                mi_bough,
                droop=0.18 * (1.0 - 0.42 * rel),
                tip_lift=0.08,
                dome=0.28,
                tone=limb_tone * rnd.uniform(0.96, 1.09),
                flip_u=rnd.random() < 0.5,
            )

        # Tighter vertical spacing in upper crown so top 40% is plush from EVERY camera elevation!
        step_z = rnd.uniform(*whorl_step) * (1.00 - 0.42 * rel)
        z += max(0.24, step_z)
        whorl += 1

    # 4) Sharp conical taiga spire apex: 3 tight tapering spiral rings + pointed vertical leader tip
    top_p, _ = _along(trunk, 0.94)
    scale_top = (height / 11.6) ** 0.45
    for ring_i, (z_off, n_f, spread, flen, w_ratio) in enumerate((
        (-0.85, 5, 0.56, 0.88, 0.72),
        (-0.34, 4, 0.30, 0.78, 0.60),
        ( 0.08, 3, 0.14, 0.72, 0.48),
        ( 0.40, 2, 0.05, 0.64, 0.38),
    )):
        for k in range(n_f):
            ang = ring_i * 0.85 + k * math.tau / n_f + rnd.uniform(-0.20, 0.20)
            out = Vector((math.cos(ang), math.sin(ang), 0.0))
            c_axis = (UP * (1.25 + 0.55 * ring_i) + out * spread).normalized()
            c_up = (out * 0.92 + UP * 0.48).normalized()
            c_len = flen * scale_top * rnd.uniform(0.92, 1.08)
            cb.bough_card(
                top_p + Vector((0.0, 0.0, z_off * scale_top)) + out * 0.02,
                c_axis,
                c_up,
                c_len,
                c_len * w_ratio,
                (1, 1) if ring_i >= 1 else (0, 1),
                mi_bough,
                droop=0.06,
                tip_lift=0.02,
                dome=0.24,
                tone=rnd.uniform(0.97, 1.08),
                flip_u=(k % 2 == 0),
            )

    obj = cb.finish(collection)
    return obj, [m_bark, m_bough]


def build_pine(name, collection, seed=505, height=13.0, base_radius=3.40, trunk_r=0.25,
               crown_start=0.50, lean=0.055, wobble=0.038, gnarled=False,
               low_bark_tint="#7c6e62", high_bark_tint="#d98d5c", bough_tint="#ffffff"):
    """Build a sculpted Scots mountain pine (`pine_tall_01`, `pine_gnarled_01`):
    tall gnarled trunk (dark rough lower bark transitioning organically to warm cinnamon flaking
    upper bark), weathered dead lower stubs, spreading twisted upper limbs, and lush flat-topped
    olive-emerald needle cloud pads high up (matching gameplay_ref_v1.jpg right edge!)."""
    rnd = random.Random(seed)
    cb = ConiferBuilder(name)

    m_low = make_bark_material(f"{name}_bark_low", "Bark014", tint_hex=low_bark_tint, relief=1.30, min_rough=0.90, use_arm=True)
    # Keep total images per GLB <= 8 (3 low bark + 2 high bark + 3 pine bough = 8): upper flaking pine bark is flat matte 0.90
    m_high = make_bark_material(f"{name}_bark_high", "Bark015", tint_hex=high_bark_tint, relief=1.10, min_rough=0.90, use_arm=False)
    m_bough = make_bough_material(f"{name}_bough", "pine_bough", cutoff=0.38, relief=0.58, tint_hex=bough_tint)
    mi_low = cb.add_mat(m_low, tile_meters=0.88)
    mi_high = cb.add_mat(m_high, tile_meters=0.72)
    mi_bough = cb.add_mat(m_bough, tile_meters=1.0)

    # 1) Tall organic trunk with irregular bark-color transition at 30..44% height
    trunk_h = height * 0.88
    lean_vec = Vector((rnd.uniform(-lean, lean), rnd.uniform(-lean, lean), 1.0)).normalized()
    steps = max(16, int(trunk_h / 0.55))
    trunk = _grow_curve(
        Vector((0.0, 0.0, 0.0)), lean_vec, trunk_h, rnd, steps,
        lambda t: 0.0, wobble * (1.45 if gnarled else 1.0),
    )
    trunk_radii = [
        max(0.038, trunk_r * ((1.0 - 0.82 * (i / steps)) ** 1.05))
        for i in range(steps + 1)
    ]
    bark_edge = _edge_noise(rnd, height * 0.30, height * 0.45)
    cb.trunk_tube(
        trunk, trunk_radii, sides=10,
        mat_fn=lambda z, a, t: mi_low if z < bark_edge(a) else mi_high,
        root_flutes=5, flare_h=1.45, flare_amp=0.62, phase=rnd.uniform(0.0, math.tau),
    )

    # 2) Weathered dead stubs along bare lower/mid trunk
    for k in range(8 if not gnarled else 6):
        z_s = rnd.uniform(height * 0.20, height * (crown_start - 0.02))
        p0, _ = _along(trunk, _clamp(z_s / trunk_h, 0.15, 0.72))
        ang = k * 2.39996 + rnd.uniform(-0.45, 0.45)
        out = Vector((math.cos(ang), math.sin(ang), 0.0))
        s_dir = (out * 0.90 + DOWN * rnd.uniform(0.18, 0.42)).normalized()
        s_len = rnd.uniform(0.42, 0.95)
        pts = _grow_curve(p0, s_dir, s_len, rnd, 3, lambda s: -0.22, 0.25)
        cb.branch_tube(pts, [0.042, 0.028, 0.018, 0.010], sides=4, mat_fn=mi_low, tone=0.78)

    # 3) Sculpted spreading gnarled upper limbs carrying rich 3D domed Scots pine needle clouds
    def add_pine_cloud(center, direction, scale, tone, pad_cards=7):
        flat = Vector((direction.x, direction.y, 0.0))
        flat = flat.normalized() if flat.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        # Outer ring of domed/rolled pine fans so cloud has lush 3D thickness from both 55° & 15°
        for j in range(pad_cards):
            ang = (math.tau * j / pad_cards) + rnd.uniform(-0.26, 0.26)
            out = Vector((math.cos(ang), math.sin(ang), 0.0))
            is_upper = (j % 3 == 0)
            pitch = rnd.uniform(0.20, 0.42) if is_upper else rnd.uniform(-0.10, 0.16)
            c_axis = (out * 0.90 + UP * pitch).normalized()
            roll = math.radians(rnd.uniform(-22.0, 22.0))
            base_up = (UP * 1.25 + out * (0.28 if is_upper else 0.52)).normalized()
            c_up = Matrix.Rotation(roll, 3, c_axis) @ base_up
            c_len = scale * rnd.uniform(0.95, 1.26)
            c_w = c_len * rnd.uniform(0.92, 1.10)
            tile = (rnd.randint(0, 1), rnd.randint(0, 1))
            offset = out * (scale * 0.05) + UP * (rnd.uniform(0.05, 0.22) if is_upper else rnd.uniform(-0.16, 0.06))
            cb.bough_card(
                center + offset - c_axis * (scale * 0.24),
                c_axis,
                c_up,
                c_len,
                c_w,
                tile,
                mi_bough,
                droop=0.18 if not is_upper else 0.12,
                tip_lift=0.06,
                dome=0.32,
                tone=tone * (rnd.uniform(0.96, 1.08) if is_upper else rnd.uniform(0.84, 0.98)),
                flip_u=(j % 2 == 0),
            )
        # Two raised cross-overlapping crown pillow caps blanketing the central hub (zero brown rosette holes!)
        for ci in range(2):
            c_ang = rnd.uniform(0.0, math.tau) + ci * math.pi * 0.55
            c_out = Vector((math.cos(c_ang), math.sin(c_ang), 0.0))
            c_axis = (c_out * 0.95 + UP * rnd.uniform(0.06, 0.18)).normalized()
            c_up = (UP * 1.45 + c_out * 0.18).normalized()
            c_len = scale * rnd.uniform(0.92, 1.12)
            cb.bough_card(
                center - c_axis * (c_len * 0.56) + UP * (0.14 + ci * 0.10),
                c_axis,
                c_up,
                c_len,
                c_len * 0.96,
                (rnd.randint(0, 1), rnd.randint(0, 1)),
                mi_bough,
                droop=0.10,
                tip_lift=0.04,
                dome=0.34,
                tone=tone * rnd.uniform(0.98, 1.08),
                flip_u=(ci == 1),
            )

    z = height * crown_start
    tier = 0
    while z < trunk_h - 0.25:
        rel = _clamp((z - height * crown_start) / max(0.8, trunk_h - height * crown_start), 0.0, 1.0)
        n_limbs = rnd.randint(3, 5)
        for k in range(n_limbs):
            spin = tier * 0.95 + (math.tau * k / n_limbs) + rnd.uniform(-0.42, 0.42)
            out = Vector((math.cos(spin), math.sin(spin), 0.0))
            p0, _ = _along(trunk, _clamp(z / trunk_h, 0.35, 0.98))
            tilt = math.radians(82.0 - 38.0 * rel + rnd.uniform(-10.0, 10.0))
            b_dir = (UP * math.cos(tilt) + out * math.sin(tilt)).normalized()
            b_len = base_radius * (0.55 + 0.55 * math.sin(math.pi * (0.20 + 0.65 * rel))) * rnd.uniform(0.76, 1.16)
            b_pts = _grow_curve(p0, b_dir, b_len, rnd, 5, lambda s: 0.26 - 0.38 * s, 0.26 if gnarled else 0.18)
            r0 = max(0.032, trunk_r * (0.34 * (1.0 - 0.45 * rel)))
            cb.branch_tube(
                b_pts, [r0 + (0.018 - r0) * (j / 5.0) for j in range(6)],
                sides=5, mat_fn=lambda zz, a, s: mi_high if s < 0.65 else mi_low,
                uv_shift=(rnd.random(), rnd.random()), tone=0.88,
            )
            l_tone = rnd.uniform(0.92, 1.08)

            # Secondary spreading forks with lush canopy clouds at their ends
            for fi in range(rnd.randint(1, 2)):
                s_f = rnd.uniform(0.36, 0.68)
                fp, fd = _along(b_pts, s_f)
                f_dir = _turn(fd, math.radians(rnd.uniform(28.0, 52.0)), (1 if fi == 0 else -1) * math.radians(rnd.uniform(55.0, 115.0)))
                f_len = b_len * (1.0 - s_f) * rnd.uniform(0.65, 0.95)
                f_pts = _grow_curve(fp, f_dir, f_len, rnd, 3, lambda u: 0.25, 0.22)
                cb.branch_tube(f_pts, [r0 * 0.55, r0 * 0.38, r0 * 0.25, 0.014], sides=4, mat_fn=mi_high, tone=0.85)
                add_pine_cloud(f_pts[-1] + UP * 0.08, f_pts[-1] - f_pts[-2], 1.02 + 0.28 * (1.0 - rel), l_tone, pad_cards=6)

            add_pine_cloud(b_pts[-1] + UP * 0.10, b_pts[-1] - b_pts[-2], 1.15 + 0.34 * (1.0 - rel), l_tone, pad_cards=7)
        z += rnd.uniform(0.62, 0.96)
        tier += 1

    # Broad sculpted pine umbrella crown cap at top of trunk
    top_p, _ = _along(trunk, 1.0)
    add_pine_cloud(top_p + UP * 0.22, UP, 1.38, 1.05, pad_cards=9)
    add_pine_cloud(top_p + Vector((0.72, -0.48, -0.10)), Vector((1.0, -0.5, 0.2)), 1.14, 0.98, pad_cards=7)
    add_pine_cloud(top_p + Vector((-0.68, 0.54, -0.08)), Vector((-1.0, 0.5, 0.2)), 1.14, 1.00, pad_cards=7)
    add_pine_cloud(top_p + Vector((-0.45, -0.62, -0.14)), Vector((-0.6, -0.8, 0.2)), 1.08, 0.96, pad_cards=6)

    obj = cb.finish(collection, crown_normal_blend=0.62, up_bias=0.52, core_ao=0.44, tip_boost=1.08, crown_shape="umbrella")
    return obj, [m_low, m_high, m_bough]


def build_sapling(name, collection, seed=707, height=2.55, base_radius=1.35):
    """Compact bushy cliff-rim conifer sapling / mountain spruce scrub bridging mossy rock and tall trees."""
    return build_spruce(
        name, collection, seed=seed,
        height=height, base_radius=base_radius, trunk_r=0.075,
        crown_start=0.06, lean=0.055, whorl_step=(0.24, 0.34),
        density=1.10, asymmetry=0.28, snag_stubs=0,
        bark_tint="#807368", bough_tint="#d4dfd0",
        card_scale=0.52,
    )


def build_spruce_snag(name, collection, seed=808, height=9.2, base_radius=2.15):
    """Weathered leaning half-dead northern spruce snag (for north edge approaching Fallen Forest):
    crooked grey-brown trunk, broken snapped crown top, gnarled drooping skeletal dead ribs,
    and tattered dark olive-russet conifer bough clusters clinging unevenly to one wind-sheltered side."""
    rnd = random.Random(seed)
    cb = ConiferBuilder(name)

    m_bark = make_bark_material(f"{name}_bark", "Bark014", tint_hex="#72685f", relief=1.35, min_rough=0.92)
    m_bough = make_bough_material(f"{name}_bough", "spruce_bough", cutoff=0.38, relief=0.55, tint_hex="#8b8a64")
    mi_bark = cb.add_mat(m_bark, tile_meters=0.80)
    mi_bough = cb.add_mat(m_bough, tile_meters=1.0)

    lean_vec = Vector((0.16, 0.06, 1.0)).normalized()
    steps = 16
    trunk = _grow_curve(Vector((0.0, 0.0, 0.0)), lean_vec, height, rnd, steps, lambda t: -0.07 * t, 0.055)
    radii = [max(0.052, 0.25 * ((1.0 - 0.74 * (i / steps)) ** 1.0)) for i in range(steps + 1)]
    cb.trunk_tube(trunk, radii, sides=9, mat_fn=mi_bark, root_flutes=5, flare_h=1.35, flare_amp=0.65)

    # Snapped jagged splinter spikes at top of broken trunk
    top_p, top_d = _along(trunk, 1.0)
    for si in range(3):
        sa = si * math.tau / 3.0 + rnd.uniform(-0.3, 0.3)
        s_dir = (top_d * 0.90 + Vector((math.cos(sa), math.sin(sa), 0.0)) * 0.38).normalized()
        s_len = rnd.uniform(0.35, 0.78)
        s_pts = [top_p - top_d * 0.08, top_p + s_dir * (s_len * 0.55), top_p + s_dir * s_len]
        cb.branch_tube(s_pts, [0.038, 0.022, 0.006], sides=4, mat_fn=mi_bark, tone=0.68)

    # Gnarled broken skeletal drooping dead boughs + multi-forked twigs along the whole leaning trunk
    for k in range(32):
        rel = 0.14 + 0.80 * (k / 31.0)
        p0, _ = _along(trunk, rel)
        spin = k * 2.39996 + rnd.uniform(-0.35, 0.35)
        out = Vector((math.cos(spin), math.sin(spin), 0.0))
        b_dir = (out * 0.88 + DOWN * rnd.uniform(0.28, 0.58)).normalized()
        b_len = base_radius * (1.0 - 0.55 * rel) * rnd.uniform(0.62, 1.18)
        b_pts = _grow_curve(p0, b_dir, b_len, rnd, 4, lambda s: -0.34 + 0.62 * s * s, 0.28)
        r0 = 0.072 * (1.0 - 0.45 * rel)
        cb.branch_tube(b_pts, [r0, r0 * 0.70, r0 * 0.46, r0 * 0.26, 0.011], sides=5, mat_fn=mi_bark, tone=0.74)

        # Pair of gnarled secondary dry forks on most dead ribs
        for fi in range(2 if rnd.random() < 0.72 else 1):
            s_f = rnd.uniform(0.32, 0.66)
            fp, fd = _along(b_pts, s_f)
            f_dir = _turn(fd, math.radians(rnd.uniform(32.0, 60.0)), (1 if fi == 0 else -1) * rnd.uniform(0.6, 2.2))
            f_pts = _grow_curve(fp, f_dir, b_len * rnd.uniform(0.38, 0.58), rnd, 2, lambda s: -0.26, 0.28)
            cb.branch_tube(f_pts, [r0 * 0.48, r0 * 0.26, 0.009], sides=3, mat_fn=mi_bark, tone=0.70)

        # Tattered surviving dark olive-russet bough clusters clinging unevenly to leeward mid/upper limbs
        if rel > 0.26 and rel < 0.88 and (out.x > -0.30) and rnd.random() < 0.56:
            for ti, s_t in enumerate((0.45, 0.78)):
                if ti == 0 and rnd.random() < 0.35:
                    continue
                tp, td = _along(b_pts, s_t)
                flat_d = Vector((td.x, td.y, 0.0))
                flat_d = flat_d.normalized() if flat_d.length > 1e-4 else out
                c_axis = (flat_d + DOWN * rnd.uniform(0.18, 0.36)).normalized()
                drape = Matrix.Rotation(math.radians(rnd.uniform(-34.0, 34.0)), 3, c_axis)
                c_up = drape @ (UP * 1.22 + flat_d * 0.46).normalized()
                c_len = rnd.uniform(0.75, 1.18) * (1.0 - 0.32 * rel)
                cb.bough_card(
                    tp + UP * 0.03, c_axis, c_up, c_len, c_len * 0.84,
                    rnd.choice([(0, 0), (1, 0), (0, 1)]),
                    mi_bough, droop=0.30, tip_lift=0.02, dome=0.30,
                    tone=rnd.uniform(0.72, 0.92), flip_u=rnd.random() < 0.5,
                )

    obj = cb.finish(collection, crown_normal_blend=0.55, up_bias=0.45, core_ao=0.45, tip_boost=1.02)
    return obj, [m_bark, m_bough]
