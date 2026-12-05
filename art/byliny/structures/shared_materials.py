# Shared PBR surfacing library for all Byliny ("Заросший тракт") structures & props.
# Uses the project's high-sharpness tiled 2K/1K library PBR maps (deduplicated by `importer/`
# into one compact KTX2 set) + grain-aligned per-piece UVs + 64-sample Cycles AO, per-piece
# tone spread, ground dampness/moss, overhang shading, and custom weathering baked into COLOR_0.
#
# Measured library orientations (2026-12-04):
#   Wood033, Wood086, Wood059, Planks012, Rope001: grain runs along U (horizontal)
#   TreeEnd005: radial end-grain rings centered at (0.5, 0.5)
#   Metal025: isotropic hammered dark forged iron
#   Linen: balanced woven coarse canvas/burlap

import bpy
import bmesh
import math
import os
import random
import numpy as np
from mathutils import Vector

REPO = r"c:\projects\kuznya-mirov"
LIB = os.path.join(REPO, "art", "transport", "textures")

# Exact games/byliny lighting & 55 deg orthographic camera
BYLINY_LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}

# Shared ensemble role specifications so every building & prop in "Заросший тракт" shares
# identical weathered timber, dark end-grain, forged iron, canvas, and rope textures.
ROLE_SPECS = {
    "log": {
        "folder": "Wood033",
        "color": "color.jpg",
        "arm": "arm_matte.jpg",
        "normal": "normal.jpg",
        "tint": "#c4b9a6",
        "tile": 1.85,
        "relief": 1.25,
        "mode": "grain",
        "metal_override": 0.0,
        "tone_lo": 0.86,
        "tone_hi": 1.12,
        "warm_span": 0.040,
    },
    "log_end": {
        "folder": "TreeEnd002",
        "color": "color_grey.jpg",
        "arm_path": os.path.join(LIB, "Wood033", "arm_matte.jpg"),
        "normal": "normal.jpg",
        "tint": "#a29a8c",
        "tile": 0.36,
        "relief": 1.30,
        "mode": "end_cap",
        "metal_override": 0.0,
        "tone_lo": 0.82,
        "tone_hi": 1.06,
        "warm_span": 0.030,
    },
    "plank": {
        "folder": "Wood059",
        "color": "color_taupe.jpg",
        "arm_path": os.path.join(LIB, "Wood033", "arm_matte.jpg"),
        "normal": "normal.jpg",
        "tint": "#dedbd5",
        "tile": 1.55,
        "relief": 0.72,
        "mode": "grain",
        "metal_override": 0.0,
        "tone_lo": 0.80,
        "tone_hi": 1.15,
        "warm_span": 0.025,
    },
    "timber": {
        "folder": "Wood059",
        "color": "color_taupe.jpg",
        "arm_path": os.path.join(LIB, "Wood033", "arm_matte.jpg"),
        "normal": "normal.jpg",
        "tint": "#aba79f",
        "tile": 1.55,
        "relief": 0.62,
        "mode": "grain",
        "metal_override": 0.0,
        "tone_lo": 0.80,
        "tone_hi": 1.10,
        "warm_span": 0.025,
    },
    "char_wood": {
        "folder": "CharredWood",
        "color": "color.jpg",
        "arm": "arm.jpg",
        "normal": "normal.jpg",
        "tint": "#ffffff",
        "tile": 0.78,
        "relief": 1.65,
        "mode": "grain",
        "metal_override": 0.0,
        "tone_lo": 0.86,
        "tone_hi": 1.14,
        "warm_span": 0.012,
    },
    "iron": {
        "folder": "Metal025",
        "color": "color_forged.jpg",
        "arm": "arm_iron.jpg",
        "normal": "normal.jpg",
        "tint": "#a8a7a4",
        "tile": 0.55,
        "relief": 0.80,
        "mode": "box",
        "metal_override": 0.45,
        "tone_lo": 0.90,
        "tone_hi": 1.08,
        "warm_span": 0.015,
    },
    "canvas": {
        "folder": "Linen",
        "color": "color_canvas_tarp.jpg",
        "arm": "arm_canvas_tarp.jpg",
        "normal": "normal_canvas_tarp.jpg",
        "tint": "#dfd2bc",
        "tile": 0.78,
        "relief": 0.85,
        "mode": "box",
        "metal_override": 0.0,
        "tone_lo": 0.94,
        "tone_hi": 1.04,
        "warm_span": 0.015,
    },
    "burlap": {
        "folder": "Linen",
        "color": "color_burlap_coarse.jpg",
        "arm": "arm_burlap_coarse.jpg",
        "normal": "normal_burlap_coarse.jpg",
        "tint": "#d6c3a4",
        "tile": 0.50,
        "relief": 0.92,
        "mode": "box",
        "metal_override": 0.0,
        "tone_lo": 0.94,
        "tone_hi": 1.04,
        "warm_span": 0.015,
    },
    "rope": {
        "folder": "Rope001",
        "color": "color.jpg",
        "arm": "arm_matte.jpg",
        "normal": "normal.jpg",
        "tint": "#c4baa6",
        "tile": 0.55,
        "relief": 0.95,
        "mode": "grain",
        "metal_override": 0.0,
        "tone_lo": 0.90,
        "tone_hi": 1.06,
        "warm_span": 0.018,
    },
    "stone": {
        "folder": "Rock047",
        "color": "color.jpg",
        "arm": "arm_matte.jpg",
        "normal": "normal.jpg",
        "tint": "#9e9a90",
        "tile": 1.40,
        "relief": 1.05,
        "mode": "box",
        "metal_override": 0.0,
        "tone_lo": 0.84,
        "tone_hi": 1.14,
        "warm_span": 0.025,
    },
}


def hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def fbm2(x, y, seed=0):
    s = seed * 1.6180339
    v, amp, freq = 0.0, 0.5, 1.0
    for k in range(4):
        ang = s + k * 2.39996
        ca, sa = math.cos(ang), math.sin(ang)
        u = (x * ca - y * sa) * freq + k * 3.17
        w = (x * sa + y * ca) * freq - k * 1.91
        v += amp * (math.sin(u) * math.cos(w) + 0.5 * math.sin(u * 0.7 - w * 1.3))
        amp *= 0.5
        freq *= 2.07
    return v


def apply_fire_scorch(r, g, b, soot, n_smoke=1.0):
    """Physically grounded 3-stage fire-scorch gradient for unburned timber transitioning into char_wood:
    - Low-to-mid soot (0.05..0.52): warm roasted mahogany/umber pyrolysis halo (wood toasted by heat!)
    - High soot (0.52..1.00): steep exponential dive to true linear jet-black carbon soot (~0.008..0.014)
      so adjacent unburned wood joins seamlessly with the alligator-char `char_wood` crust.
    """
    s = max(0.0, min(1.0, soot * n_smoke))
    if s <= 1e-4:
        return r, g, b
    # Stage 1: warm roasted-umber heat ring peaking around s = 0.36 (unmistakable fire-scorched timber!)
    pyro = math.exp(-(((s - 0.36) / 0.25) ** 2)) * min(1.0, s * 3.2)
    # Darken & warm-toast the wood inside the heat ring (keeps R stronger than G, G stronger than B)
    r_roast = r * (1.0 - 0.56 * pyro) + 0.14 * pyro * (0.4 + 0.6 * r)
    g_roast = g * (1.0 - 0.74 * pyro) + 0.042 * pyro * (0.4 + 0.6 * g)
    b_roast = b * (1.0 - 0.86 * pyro) + 0.012 * pyro * (0.4 + 0.6 * b)
    # Stage 2: steep exponential carbon-soot darkening (fixes linear-mix grey-brown washout!)
    black_t = max(0.0, min(1.0, (s - 0.12) / 0.88))
    keep = (1.0 - black_t) ** 2.35
    r_out = r_roast * keep + 0.009 * (1.0 - keep)
    g_out = g_roast * keep + 0.0085 * (1.0 - keep)
    b_out = b_roast * keep + 0.0085 * (1.0 - keep)
    return r_out, g_out, b_out


def promote_charred_faces(obj, char_score_fn, cuts=2, min_edge=0.22, max_subdiv_edges=950):
    """Promote genuinely burned wood faces (roof breach tips, collapsed charred gable logs,
    broken upper wall rims) directly to the `char_wood` material slot so they receive the real
    2K alligator-cracked charcoal normal/roughness/albedo PBR maps instead of tinted smooth wood!
    Subdivides only long edges crossing the burn boundary so the fire line stays organic & ragged
    while staying well within the asset's triangle budget.
    """
    me = obj.data
    slot_roles = [
        _role_of_material_name(s.material.name if s.material else "")
        for s in obj.material_slots
    ]
    if "char_wood" not in slot_roles:
        char_mat = bpy.data.materials.get("char_wood") or bpy.data.materials.new("char_wood")
        me.materials.append(char_mat)
        slot_roles.append("char_wood")
    char_idx = slot_roles.index("char_wood")

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Subdivide only long edges near the fire-crust boundary (0.05..0.92) on wood roles
    cand_edges = []
    for e in bm.edges:
        length = e.calc_length()
        if length < min_edge:
            continue
        roles = {
            slot_roles[min(f.material_index, len(slot_roles) - 1)]
            for f in e.link_faces
        } if slot_roles else set()
        wood_roles = roles & {"log", "plank", "timber", "log_end"}
        if not wood_roles:
            continue
        p0, p1 = e.verts[0].co, e.verts[1].co
        mid = 0.5 * (p0 + p1)
        role_probe = "plank" if "plank" in wood_roles else ("log" if "log" in wood_roles else next(iter(wood_roles)))
        s0 = char_score_fn(p0, role_probe)
        s1 = char_score_fn(p1, role_probe)
        sm = char_score_fn(mid, role_probe)
        s_lo = min(s0, s1, sm)
        s_hi = max(s0, s1, sm)
        if s_hi >= 0.30 and s_lo <= 0.85:
            cand_edges.append((length, e))

    if cand_edges:
        cand_edges.sort(key=lambda item: item[0], reverse=True)
        sel = [e for _, e in cand_edges[:max_subdiv_edges]]
        bmesh.ops.subdivide_edges(bm, edges=sel, cuts=cuts, use_grid_fill=True)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)

    bm.faces.ensure_lookup_table()
    promoted = 0
    for f in bm.faces:
        role = slot_roles[min(f.material_index, len(slot_roles) - 1)] if slot_roles else "timber"
        if role not in ("log", "plank", "timber", "log_end"):
            continue
        ctr = f.calc_center_median()
        if char_score_fn(ctr, role) >= 0.50:
            f.material_index = char_idx
            promoted += 1

    bm.normal_update()
    bm.to_mesh(me)
    me.update()
    bm.free()
    return promoted


def _gltf_output_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        g.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def build_role_material(mat_name, role, tint_override=None, relief_override=None):
    spec = ROLE_SPECS[role]
    folder = os.path.join(LIB, spec["folder"])
    tint = tint_override or spec["tint"]
    relief = relief_override if relief_override is not None else spec["relief"]

    m = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L = nt.links.new
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_tex_path(fpath, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(fpath, check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = load_tex_path(os.path.join(folder, spec["color"]), False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*hex_lin(tint), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    arm_fpath = spec.get("arm_path") or os.path.join(folder, spec["arm"])
    t_arm = load_tex_path(arm_fpath, True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs[1], bsdf.inputs["Roughness"])
    if "metal_override" in spec:
        bsdf.inputs["Metallic"].default_value = float(spec["metal_override"])
    else:
        L(sep.outputs[2], bsdf.inputs["Metallic"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output_group()
    L(sep.outputs[0], g_occ.inputs["Occlusion"])

    t_nrm = load_tex_path(os.path.join(folder, spec["normal"]), True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    m.diffuse_color = (*hex_lin(tint), 1.0)
    return m


def wire_vc_preview(materials, layer_name="occlusion"):
    """Multiply COLOR_0 into Base Color for EEVEE/live-Blender preview ONLY (call AFTER export_glb!)."""
    for m in materials:
        nt = m.node_tree
        L = nt.links.new
        bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = layer_name
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        if src is not None:
            L(src, mul.inputs[6])
        else:
            mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
        L(vc.outputs["Color"], mul.inputs[7])
        L(mul.outputs[2], bsdf.inputs["Base Color"])


def _role_of_material_name(name):
    low = (name or "").lower()
    for role in ("log_end", "char_wood", "plank", "timber", "iron", "burlap", "canvas", "rope", "stone", "log"):
        if low.endswith("_" + role) or low == role:
            return role
    return "timber"


def _island_principal_axis(verts_co):
    """Longest principal axis of an island (points along the length of a log, plank, post, or brace)."""
    pts = np.asarray(verts_co, dtype=np.float64)
    if len(pts) < 3:
        return Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))
    c = pts.mean(axis=0)
    d = pts - c
    cov = (d.T @ d) / max(1, len(pts))
    vals, vecs = np.linalg.eigh(cov)
    # Largest eigenvector -> U (grain axis), second -> V1, smallest -> V2
    ax_u = Vector(vecs[:, 2]).normalized()
    ax_v = Vector(vecs[:, 1]).normalized()
    ax_w = ax_u.cross(ax_v).normalized()
    return ax_u, ax_v, ax_w


def _find_islands(bm):
    bm.faces.ensure_lookup_table()
    lab = [-1] * len(bm.faces)
    n = 0
    for f in bm.faces:
        if lab[f.index] >= 0:
            continue
        lab[f.index] = n
        stack = [f]
        while stack:
            g = stack.pop()
            for e in g.edges:
                for h in e.link_faces:
                    if lab[h.index] < 0:
                        lab[h.index] = n
                        stack.append(h)
        n += 1
    return lab, n


def surface_object(
    sc,
    obj,
    asset_prefix,
    seed=101,
    ao_samples=64,
    ao_dist=1.4,
    ao_floor_z=0.0,
    ground_damp=None,
    weather_fn=None,
    tint_overrides=None,
    relief_overrides=None,
    preserve_uv_roles=(),
    uv_in_meters=False,
    arch_uv_axis=None,
    ao_floor=0.56,
    cloth_ao_floor=0.38,
):
    """Assign real-size grain-aligned UVs, shared PBR library materials, and 64-sample Cycles AO +
    per-piece tone + weathering in COLOR_0 (`occlusion`) on a joined export_copy object.

    ground_damp: optional dict {"z_full": 1.30, "z_none": 1.62, "dark": 0.28, "moss": 0.42}
    weather_fn: optional callback(co, normal, role, raw_ao, r, g, b) -> (r, g, b)
    preserve_uv_roles: tuple of role names whose pre-authored active UVMap is kept intact
                       (divided by role `tile` if `uv_in_meters=True`).
    Returns (list_of_materials, stats_dict).
    """
    rnd = random.Random(seed)
    me = obj.data
    tint_overrides = tint_overrides or {}
    relief_overrides = relief_overrides or {}
    preserve_uv_set = set(preserve_uv_roles or ())
    src_uv_layer = me.uv_layers.active if (preserve_uv_set and me.uv_layers) else None
    src_face_uvs = {}
    if src_uv_layer is not None:
        for p in me.polygons:
            src_face_uvs[p.index] = [tuple(src_uv_layer.data[li].uv) for li in p.loop_indices]

    # Map original material slot indices -> canonical role names
    slot_roles = [_role_of_material_name(s.material.name if s.material else "") for s in obj.material_slots]
    used_roles = []
    for r in slot_roles:
        if r not in used_roles:
            used_roles.append(r)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    lab, n_islands = _find_islands(bm)

    # Signed geometric concavity per vertex (>0 inside concave cloth fold valleys, <0 on convex ridges)
    vert_concavity = [0.0] * len(bm.verts)
    for v in bm.verts:
        nbrs = [e.other_vert(v).co for e in v.link_edges]
        if nbrs:
            avg_p = sum(nbrs, Vector((0.0, 0.0, 0.0))) / len(nbrs)
            avg_e = sum((p - v.co).length for p in nbrs) / len(nbrs)
            if avg_e > 1e-5:
                vert_concavity[v.index] = max(-1.0, min(1.0, (avg_p - v.co).dot(v.normal) / max(0.015, avg_e)))

    # Collect vertices per island for PCA grain axis & end-cap projection
    island_verts = [[] for _ in range(n_islands)]
    island_roles = [None] * n_islands
    for f in bm.faces:
        isl = lab[f.index]
        r = slot_roles[min(f.material_index, len(slot_roles) - 1)] if slot_roles else "timber"
        if island_roles[isl] is None or r != "log_end":
            island_roles[isl] = r
        for v in f.verts:
            island_verts[isl].append(tuple(v.co))

    island_axes = [_island_principal_axis(island_verts[k]) for k in range(n_islands)]
    island_geom = []
    for k in range(n_islands):
        pts = island_verts[k]
        ax_u, ax_v, ax_w = island_axes[k]
        if pts:
            n_p = len(pts)
            ctr = Vector((
                sum(p[0] for p in pts) / n_p,
                sum(p[1] for p in pts) / n_p,
                sum(p[2] for p in pts) / n_p,
            ))
            vs = [(Vector(p) - ctr).dot(ax_v) for p in pts]
            ws = [(Vector(p) - ctr).dot(ax_w) for p in pts]
            span_v = max(vs) - min(vs)
            span_w = max(ws) - min(ws)
            r_mean = sum(math.hypot(vv, ww) for vv, ww in zip(vs, ws)) / n_p
            aspect = max(span_v, span_w) / max(1e-4, min(span_v, span_w))
            is_round = (aspect < 2.25 and min(span_v, span_w) > 0.03)
        else:
            ctr = Vector((0.0, 0.0, 0.0))
            r_mean = 0.10
            is_round = False
        island_geom.append((ctr, max(0.03, r_mean), is_round))
    island_uv_off = [(rnd.random(), rnd.random()) for _ in range(n_islands)]
    island_uv_scale = [rnd.uniform(0.90, 1.10) for _ in range(n_islands)]
    island_uv_flip = [(1.0 if rnd.random() < 0.5 else -1.0, 1.0 if rnd.random() < 0.5 else -1.0) for _ in range(n_islands)]
    island_tone = []
    for k in range(n_islands):
        role = island_roles[k] or "timber"
        sp = ROLE_SPECS[role]
        val = rnd.uniform(sp["tone_lo"], sp["tone_hi"])
        warm = rnd.uniform(-sp["warm_span"], sp["warm_span"])
        island_tone.append((
            min(1.16, max(0.55, val * (1.0 + warm))),
            min(1.16, max(0.55, val * (1.0 + warm * 0.20))),
            min(1.16, max(0.55, val * (1.0 - warm * 1.10))),
        ))

    # Group contiguous log_end faces (by shared edges within log_end only!) so EVERY circular
    # log end cap gets its own centered radial TreeEnd005 projection (radius mapped to 0..0.40).
    end_cap_id = {}
    end_cap_info = {}
    cap_seq = 0
    for f in bm.faces:
        if f.index in end_cap_id:
            continue
        r = slot_roles[min(f.material_index, len(slot_roles) - 1)] if slot_roles else "timber"
        if r != "log_end":
            continue
        comp = []
        stack = [f]
        end_cap_id[f.index] = cap_seq
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in end_cap_id:
                        hr = slot_roles[min(h.material_index, len(slot_roles) - 1)] if slot_roles else "timber"
                        if hr == "log_end" and g.normal.dot(h.normal) > 0.75:
                            end_cap_id[h.index] = cap_seq
                            stack.append(h)
        pts = [v.co for cf in comp for v in cf.verts]
        ctr = sum(pts, Vector((0.0, 0.0, 0.0))) / max(1, len(pts))
        n_avg = sum((cf.normal for cf in comp), Vector((0.0, 0.0, 0.0))).normalized()
        if n_avg.length < 1e-4:
            n_avg = Vector((0.0, 0.0, 1.0))
        ref_up = Vector((0.0, 0.0, 1.0)) if abs(n_avg.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        t1 = n_avg.cross(ref_up).normalized()
        t2 = n_avg.cross(t1).normalized()
        rmax = max(0.03, max(math.hypot((p - ctr).dot(t1), (p - ctr).dot(t2)) for p in pts))
        ang = rnd.random() * math.tau
        end_cap_info[cap_seq] = (ctr, t1, t2, rmax, math.cos(ang), math.sin(ang))
        cap_seq += 1

    face_role = []
    face_mat_idx = []
    face_uvs = {}
    face_tone = {}

    for f in bm.faces:
        isl = lab[f.index]
        r = slot_roles[min(f.material_index, len(slot_roles) - 1)] if slot_roles else "timber"
        face_role.append(r)
        face_mat_idx.append(used_roles.index(r))
        face_tone[f.index] = island_tone[isl]
        sp = ROLE_SPECS[r]
        tile = sp["tile"]
        ox, oy = island_uv_off[isl]
        n = f.normal
        ax_u, ax_v, ax_w = island_axes[isl]

        if r in preserve_uv_set and f.index in src_face_uvs:
            raw_uvs = src_face_uvs[f.index]
            if uv_in_meters:
                face_uvs[f.index] = [(u / tile, v / tile) for (u, v) in raw_uvs]
            else:
                face_uvs[f.index] = raw_uvs
        elif sp["mode"] == "end_cap":
            ctr, t1, t2, rmax, ca, sa = end_cap_info[end_cap_id[f.index]]
            uvs = []
            for lp in f.loops:
                d = lp.vert.co - ctr
                # Map log radius [0..rmax] cleanly into [0..0.40] of TreeEnd005 wood disc (skipping outer margin)
                du = d.dot(t1) / (rmax * 2.50)
                dv = d.dot(t2) / (rmax * 2.50)
                uvs.append((0.5 + du * ca - dv * sa, 0.5 + du * sa + dv * ca))
            face_uvs[f.index] = uvs
        elif sp["mode"] == "grain":
            # U runs along longest piece axis (`ax_u`).
            # Round/square logs, posts, beams & D-rails use seamless cylindrical arc-length V around (ctr, ax_u);
            # flat thin planks/boards use island-local planar V (zero normal-wobble UV jumps across edges!).
            sc_uv = tile * island_uv_scale[isl]
            fu, fv = island_uv_flip[isl]
            ctr, r_mean, is_round = island_geom[isl]
            if abs(n.dot(ax_u)) > 0.85:
                # Sawn cross-cut end face of a squared timber/plank: tight rotated cross-grain UV
                face_uvs[f.index] = [
                    ((lp.vert.co - ctr).dot(ax_w) / (sc_uv * 0.42) + ox, (lp.vert.co - ctr).dot(ax_v) / (sc_uv * 0.42) + oy)
                    for lp in f.loops
                ]
            elif is_round:
                # Continuous cylindrical unwrap around (ctr, ax_u), unwrapping per-face across the +-pi seam
                thetas = []
                for lp in f.loops:
                    rel = lp.vert.co - ctr
                    thetas.append(math.atan2(rel.dot(ax_w), rel.dot(ax_v)))
                th0 = thetas[0]
                unwrapped = []
                for th in thetas:
                    d = th - th0
                    while d > math.pi:
                        th -= math.tau
                        d -= math.tau
                    while d < -math.pi:
                        th += math.tau
                        d += math.tau
                    unwrapped.append(th)
                face_uvs[f.index] = [
                    (fu * (lp.vert.co - ctr).dot(ax_u) / sc_uv + ox, fv * (th * r_mean) / sc_uv + oy)
                    for lp, th in zip(f.loops, unwrapped)
                ]
            else:
                # Flat board/plank: pick dominant perpendicular island axis cleanly from face normal
                t_v = ax_v if abs(n.dot(ax_w)) >= abs(n.dot(ax_v)) else ax_w
                face_uvs[f.index] = [
                    (fu * (lp.vert.co - ctr).dot(ax_u) / sc_uv + ox, fv * (lp.vert.co - ctr).dot(t_v) / sc_uv + oy)
                    for lp in f.loops
                ]
        elif r == "canvas" and arch_uv_axis is not None:
            # Seamless arch-barrel unwrap (eliminates 45-deg cubic UV seams on curved wagon/tent canopies!)
            z_ctr, r_arch = arch_uv_axis
            if abs(n.y) >= 0.72:
                face_uvs[f.index] = [(lp.vert.co.x / tile, lp.vert.co.z / tile) for lp in f.loops]
            else:
                face_uvs[f.index] = [
                    (math.atan2(lp.vert.co.x, lp.vert.co.z - z_ctr) * r_arch / tile, lp.vert.co.y / tile)
                    for lp in f.loops
                ]
        else:
            # Clean world box projection (iron, canvas)
            ax = max(range(3), key=lambda i: abs(n[i]))
            ia, ib = [(1, 2), (0, 2), (0, 1)][ax]
            face_uvs[f.index] = [
                (lp.vert.co[ia] / tile + ox, lp.vert.co[ib] / tile + oy)
                for lp in f.loops
            ]

    bm.free()

    # Write clean single UVMap
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uvl = me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uvl
    uvl.active_render = True
    for p in me.polygons:
        u_list = face_uvs[p.index]
        for k, li in enumerate(p.loop_indices):
            uvl.data[li].uv = u_list[k]

    # Build & assign shared PBR materials
    mats = [
        build_role_material(
            f"{asset_prefix}_{r}",
            r,
            tint_override=tint_overrides.get(r),
            relief_override=relief_overrides.get(r),
        )
        for r in used_roles
    ]
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", face_mat_idx)
    me.update()

    # Cycles AO bake into COLOR_0 ("occlusion")
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = ao_samples
    w_ao = bpy.data.worlds.new(f"{asset_prefix}_ao_world")
    w_ao.light_settings.distance = ao_dist
    keep_world = sc.world
    sc.world = w_ao

    bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 0.0, ao_floor_z - 0.004))
    g_plane = bpy.context.active_object

    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    attr = me.color_attributes.new("occlusion", 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index

    for o in sc.objects:
        o.select_set(False)
    obj.select_set(True)
    sc.view_layers[0].objects.active = obj

    sc.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='AO')

    # Combine Cycles AO + per-piece tone + optional damp waterline/moss + custom weathering into COLOR_0
    for p in me.polygons:
        role = face_role[p.index]
        t_rgb = face_tone[p.index]
        n = p.normal
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            raw_ao = attr.data[li].color[0]

            # Warm-neutral contact AO curve (crisp crevices without crushing substructure to charcoal!)
            ao_c = raw_ao ** 1.05
            if role == "iron":
                ao_f = max(0.65, ao_floor + 0.08) + (1.0 - max(0.65, ao_floor + 0.08)) * ao_c
                r, g, b = t_rgb[0] * ao_f, t_rgb[1] * ao_f, t_rgb[2] * ao_f
            elif role == "char_wood":
                # Keep full dynamic range of the 2K CharredWood PBR maps: deeper crevice AO (0.34)
                # for pitch-black charred cavities + subtle pale-grey wood-ash dusting on upward faces
                # so charred rafters, gables & breach edges read unmistakably from the 55-deg camera!
                c_floor = 0.34
                ao_f = c_floor + (1.0 - c_floor) * ao_c
                wash = 0.88 + 0.24 * max(0.0, min(1.0, fbm2(co.x * 1.15, co.y * 1.15 + co.z * 0.95, seed + 37) * 0.5 + 0.5))
                r = t_rgb[0] * ao_f * wash
                g = t_rgb[1] * ao_f * wash
                b = t_rgb[2] * ao_f * wash
                # Patchy upward dry wood-ash frost on horizontal tops of charred beams/logs/planks
                if n.z > 0.38:
                    up_t = max(0.0, min(1.0, (n.z - 0.38) / 0.52))
                    ash_n = max(0.0, min(1.0, fbm2(co.x * 1.65, co.y * 1.65 + co.z * 1.2, seed + 149) * 0.72 + 0.44))
                    ash_lift = 0.36 * up_t * ash_n * ao_f
                    r = min(1.0, r + ash_lift * 1.00)
                    g = min(1.0, g + ash_lift * 0.98)
                    b = min(1.0, b + ash_lift * 0.94)
            else:
                if role in ("canvas", "burlap"):
                    # Clean dry-cloth shading: smooth Cycles AO + deadzoned fold-valley shadow ONLY on real
                    # deep creases (zero random noise blotches or ripple amplification on gentle curves!).
                    ao_r = cloth_ao_floor + (1.0 - cloth_ao_floor) * ao_c
                    ao_g = (cloth_ao_floor - 0.01) + (1.0 - (cloth_ao_floor - 0.01)) * ao_c
                    ao_b = (cloth_ao_floor - 0.02) + (1.0 - (cloth_ao_floor - 0.02)) * ao_c
                    conc = vert_concavity[me.loops[li].vertex_index]
                    if conc > 0.025:
                        fold_k = min(1.0, (conc - 0.025) * 1.9)
                        fr = 1.0 - 0.17 * fold_k
                        fg = 1.0 - 0.20 * fold_k
                        fb = 1.0 - 0.24 * fold_k
                    elif conc < -0.025:
                        crest_k = min(1.0, (-conc - 0.025) * 1.4)
                        fr = 1.0 + 0.04 * crest_k
                        fg = 1.0 + 0.035 * crest_k
                        fb = 1.0 + 0.025 * crest_k
                    else:
                        fr = fg = fb = 1.0
                    r = t_rgb[0] * ao_r * fr
                    g = t_rgb[1] * ao_g * fg
                    b = t_rgb[2] * ao_b * fb
                else:
                    ao_r = ao_floor + (1.0 - ao_floor) * ao_c
                    ao_g = (ao_floor + 0.01) + (1.0 - (ao_floor + 0.01)) * ao_c
                    ao_b = (ao_floor + 0.02) + (1.0 - (ao_floor + 0.02)) * ao_c
                    # Subtle sun-bleached upper face lift on upward weathered wood
                    sun_lift = 1.0 + max(0.0, n.z - 0.35) * 0.07
                    # Slightly darker sawn cross-cut ends on planks & timbers
                    end_cut = 0.86 if (role in ("plank", "timber") and abs(n.dot(island_axes[lab[p.index]][0])) > 0.85) else 1.0
                    # Subtle broad painterly weathering wash so large beams never read uniform
                    wash = 0.95 + 0.10 * max(0.0, min(1.0, fbm2(co.x * 0.45, co.y * 0.45 + co.z * 0.3, seed + 19) * 0.5 + 0.5))
                    r = t_rgb[0] * ao_r * sun_lift * wash * end_cut
                    g = t_rgb[1] * ao_g * sun_lift * wash * end_cut
                    b = t_rgb[2] * ao_b * sun_lift * wash * end_cut

                # True olive-green woodland moss & subtle dampness on lower piling/crib feet (+ optional waterline)
                if ground_damp:
                    z_full = ground_damp.get("z_full", 0.08)
                    z_none = ground_damp.get("z_none", 0.65)
                    t_d = 1.0 - max(0.0, min(1.0, (co.z - z_full) / max(0.05, z_none - z_full)))
                    t_d = t_d * t_d * (3.0 - 2.0 * t_d)
                    # Optional second subtle moss band right above game waterline (e.g. Z = 1.25..1.52 m)
                    wl_z = ground_damp.get("waterline_z")
                    t_wl = 0.0
                    if wl_z is not None:
                        t_wl = 0.55 * math.exp(-((co.z - wl_z) / 0.22) ** 2)
                    noise_m = max(0.0, min(1.0, fbm2(co.x * 1.15, co.y * 1.15 + co.z * 1.4, seed + 73) * 0.65 + 0.52))
                    wet_amt = max(t_d, t_wl)
                    dark_k = ground_damp.get("dark", 0.14) * wet_amt * (0.65 + 0.35 * noise_m)
                    moss_k = min(0.75, ground_damp.get("moss", 0.58) * wet_amt * noise_m)
                    r = r * (1.0 - dark_k)
                    g = g * (1.0 - dark_k * 0.85)
                    b = b * (1.0 - dark_k)
                    # Explicit olive-moss green shift matching ref/front.png piling feet (-6 a*, +7 b*)
                    moss_rgb = (0.44 * ao_r, 0.60 * ao_g, 0.24 * ao_b)
                    r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
                    g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
                    b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k

            if weather_fn is not None:
                r, g, b = weather_fn(co, n, role, raw_ao, r, g, b)

            attr.data[li].color = (
                max(0.0, min(1.0, r)),
                max(0.0, min(1.0, g)),
                max(0.0, min(1.0, b)),
                1.0,
            )

    bpy.data.objects.remove(g_plane, do_unlink=True)
    sc.world = keep_world
    bpy.data.worlds.remove(w_ao)
    me.update()

    # Measure true texels/m from each material's loaded baseColor texture width
    real_texels = {}
    for m, r in zip(mats, used_roles):
        img_w = 1024.0
        for node in m.node_tree.nodes:
            if node.bl_idname == "ShaderNodeTexImage" and node.image is not None and not node.image.colorspace_settings.is_data:
                if node.image.size[0] > 0:
                    img_w = float(node.image.size[0])
                break
        real_texels[r] = round(img_w / ROLE_SPECS[r]["tile"], 1)

    stats = {
        "islands": n_islands,
        "roles": used_roles,
        "texels_per_m": real_texels,
    }
    return mats, stats
