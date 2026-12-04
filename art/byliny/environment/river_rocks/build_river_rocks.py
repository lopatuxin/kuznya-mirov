# Procedural generator & Cycles-AO PBR exporter for the Byliny river rock & bank-ledge kit.
#
# Builds 6 cohesive, matte sculpted 3D river rock assets in dedicated live Blender scene
# `Byliny_River_Rocks` (never touching any other scene), sharing the proven 2K `Rock047`
# (+ `Ground003` for the bank-retaining mossy ledge) textures so the engine's importer
# deduplicates textures into a single compact KTX2 set.
#
# Assets exported to `games/byliny/models/`:
#   1. river_boulder_large.glb   - Hero mid-stream / bank river boulder (~2.5 x 2.0 x 1.55 m)
#   2. river_boulder_tall.glb    - Upright chunky bank crag boulder (~2.0 x 1.7 x 2.05 m)
#   3. river_boulder_flat.glb    - Wide river-worn flat slab stone (~2.7 x 1.9 x 0.92 m)
#   4. river_boulder_cluster.glb - Interlocking 5-stone geological cluster (~3.5 x 2.6 x 1.72 m)
#   5. river_bank_ledge.glb      - Jagged rocky bank-retaining outcrop with mossy shelf (~4.4 x 2.4 x 1.85 m)
#   6. river_cascade_step.glb    - Stepped rocky cascade/weir formation (~4.0 x 2.3 x 1.38 m)

import bpy
import bmesh
import json
import math
import os
import random
import sys
from mathutils import Vector

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

REPO = r"c:\projects\kuznya-mirov"
ASSET_DIR = os.path.join(REPO, "art", "byliny", "environment", "river_rocks")
CLIFF_DIR = os.path.join(REPO, "art", "byliny", "environment", "cliffs")
ROCK_TEX_DIR = os.path.join(REPO, "art", "transport", "textures", "Rock047")
TURF_TEX_DIR = os.path.join(REPO, "art", "transport", "textures", "Ground003")
GAME_MODELS_DIR = os.path.join(REPO, "games", "byliny", "models")
OUT_WORK = os.path.join(ASSET_DIR, "work")

SCENE_NAME = "Byliny_River_Rocks"

# Exact games/byliny lighting & 55 deg orthographic camera
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _fbm2(x, y, seed=0):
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


def _fbm3(x, y, z, seed=0):
    a = _fbm2(x + z * 0.43, y - z * 0.37, seed)
    b = _fbm2(x * 1.85 - y * 0.65, z * 1.95 + x * 0.45, seed + 53)
    ridge = 1.0 - 2.0 * abs(math.sin(x * 1.25 + y * 0.92 + z * 2.05 + a * 1.7))
    return a * 0.48 + b * 0.28 + ridge * 0.24


def _bisect_solid(bm, point, normal):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    if not geom:
        return
    n = Vector(normal).normalized()
    res = bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-4,
        plane_co=Vector(point),
        plane_no=n,
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )
    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if cut_edges:
        bmesh.ops.contextual_create(bm, geom=cut_edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _subdivide_for_crag(bm, max_edge=0.38, passes=2):
    for _ in range(passes):
        long_edges = [e for e in bm.edges if e.calc_length() > max_edge]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(
            bm,
            edges=long_edges,
            cuts=1,
            use_grid_fill=True,
            use_single_edge=True,
        )
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')


def make_river_boulder_bm(
    center=(0.0, 0.0),
    rx=1.1,
    ry=0.9,
    h=1.4,
    z0=0.0,
    seed=1,
    rounded=0.45,
    flat_top=False,
    taper_top=0.72,
    dip=(0.06, -0.04),
    crag_amp=0.065,
    max_edge=0.38,
    mat_index=0,
):
    """Build one realistic water-worn yet fractured granite river boulder.
    `rounded` in 0..1 controls how much river-water rounding vs sharp geological cleavage."""
    rng = random.Random(seed)
    bm = bmesh.new()
    cx, cy = center
    z1 = z0 + max(0.25, h)
    z_mid = 0.5 * (z0 + z1)

    sides = 9
    phase = rng.uniform(0.0, math.tau)
    lean_x = rng.uniform(-0.14, 0.14) * rx
    lean_y = rng.uniform(-0.14, 0.14) * ry

    bot_v, mid_v, top_v = [], [], []
    for i in range(sides):
        a = phase + math.tau * i / sides + rng.uniform(-0.10, 0.10)
        ca, sa = math.cos(a), math.sin(a)
        jb = rng.uniform(0.88, 1.12)
        jm = rng.uniform(0.92, 1.15)
        jt = rng.uniform(0.82, 1.10)
        bx = cx + ca * rx * 1.12 * jb
        by = cy + sa * ry * 1.12 * jb
        mx = cx + lean_x * 0.45 + ca * rx * 1.18 * jm
        my = cy + lean_y * 0.45 + sa * ry * 1.18 * jm
        tx = cx + lean_x + ca * rx * taper_top * 1.12 * jt
        ty = cy + lean_y + sa * ry * taper_top * 1.12 * jt
        mz = z0 + h * rng.uniform(0.42, 0.58)
        tz = z1 + (tx - cx) * dip[0] + (ty - cy) * dip[1]
        bot_v.append(bm.verts.new((bx, by, z0)))
        mid_v.append(bm.verts.new((mx, my, mz)))
        top_v.append(bm.verts.new((tx, ty, max(mz + 0.10, tz))))

    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((bot_v[i], bot_v[j], mid_v[j], mid_v[i]))
        bm.faces.new((mid_v[i], mid_v[j], top_v[j], top_v[i]))
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # 1) Planar side cleavage cuts (give real rock faces instead of blobby spheres)
    n_side_cuts = 7 if rounded < 0.6 else 8
    for i in range(n_side_cuts):
        ang = phase + (i + rng.uniform(-0.22, 0.22)) * math.tau / n_side_cuts
        ca, sa = math.cos(ang), math.sin(ang)
        nz = rng.uniform(-0.08, 0.28)
        n = Vector((ca, sa, nz)).normalized()
        r_dir = math.hypot(ca * rx, sa * ry)
        dist = r_dir * rng.uniform(0.84, 1.02)
        p = Vector((cx + lean_x * 0.35 + ca * dist, cy + lean_y * 0.35 + sa * dist, z_mid))
        _bisect_solid(bm, p, n)

    # 2) River-worn upper shoulder bevel planes
    n_shoulders = 5 if rounded > 0.35 else 4
    for i in range(n_shoulders):
        ang = phase + 0.4 + (i + rng.uniform(-0.25, 0.25)) * math.tau / n_shoulders
        ca, sa = math.cos(ang), math.sin(ang)
        nz = rng.uniform(0.62, 1.30)
        n = Vector((ca, sa, nz)).normalized()
        r_dir = math.hypot(ca * rx, sa * ry)
        dist = r_dir * rng.uniform(0.74, 0.96)
        zc = z0 + h * rng.uniform(0.74, 0.94)
        p = Vector((cx + lean_x * 0.8 + ca * dist, cy + lean_y * 0.8 + sa * dist, zc))
        _bisect_solid(bm, p, n)

    # 3) Optional flat water-worn top shelf or tilted rocky crown
    if flat_top:
        top_n = Vector((-dip[0], -dip[1], 1.0)).normalized()
        _bisect_solid(bm, Vector((cx + lean_x, cy + lean_y, z1 * 0.96)), top_n)
    else:
        for _ in range(2):
            ang = rng.uniform(0.0, math.tau)
            n = Vector((math.cos(ang) * 0.38, math.sin(ang) * 0.38, 1.0)).normalized()
            _bisect_solid(bm, Vector((cx + lean_x, cy + lean_y, z0 + h * rng.uniform(0.90, 1.00))), n)

    # 4) Clean flat anchor base at z0 >= 0.0
    floor_z = max(0.0, z0)
    _bisect_solid(bm, Vector((cx, cy, floor_z)), Vector((0.0, 0.0, -1.0)))

    min_dim = min(rx, ry, h)
    merge_d = max(0.018, min(0.06, min_dim * 0.055))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_d)
    bmesh.ops.dissolve_degenerate(bm, dist=merge_d * 0.85, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Water-worn edge chamfer (slightly wider on rounded river boulders, tighter on jagged crags)
    bw = min_dim * (0.045 + 0.055 * rounded)
    bw = max(0.016, min(0.095, bw))
    sharp_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2
        and not (e.verts[0].co.z <= floor_z + 0.03 and e.verts[1].co.z <= floor_z + 0.03)
        and e.calc_face_angle(0.0) > math.radians(26.0)
    ]
    if sharp_edges:
        bmesh.ops.bevel(
            bm,
            geom=sharp_edges,
            offset=bw,
            offset_type='OFFSET',
            segments=2 if rounded > 0.45 else 1,
            profile=0.55 if rounded > 0.45 else 0.45,
            affect='EDGES',
            clamp_overlap=True,
        )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.010)
    bmesh.ops.dissolve_degenerate(bm, dist=0.008, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')

    _subdivide_for_crag(bm, max_edge=max_edge, passes=2)
    bm.normal_update()

    # Multi-scale natural granite fracture & water-worn micro-relief
    amp = min(crag_amp, min_dim * 0.11)
    for v in bm.verts:
        if v.co.z <= floor_z + 0.035:
            v.co.z = floor_z
            continue
        n = v.normal
        if n.length > 1e-4:
            p = v.co
            strata = math.sin(p.z * 3.4 + _fbm2(p.x * 0.55, p.y * 0.55, seed + 17) * 2.4)
            crag = _fbm3(p.x * 0.95, p.y * 0.95, p.z * 0.95, seed + 37)
            chip = _fbm3(p.x * 2.2, p.y * 2.2, p.z * 2.2, seed + 83)
            fade_bot = min(1.0, (p.z - floor_z) / 0.28)
            disp = (crag * 0.56 + strata * (0.24 * (1.0 - 0.5 * rounded)) + chip * 0.20) * amp * fade_bot
            v.co += n * disp
            if v.co.z < floor_z:
                v.co.z = floor_z

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp_deg = 44.0 if rounded > 0.45 else 36.0
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(sharp_deg)
    return bm


def _merge_bms(bm_list):
    bm_all = bmesh.new()
    for b in bm_list:
        vmap = {v.index: bm_all.verts.new(v.co) for v in b.verts}
        for f in b.faces:
            try:
                nf = bm_all.faces.new([vmap[v.index] for v in f.verts])
                nf.material_index = f.material_index
                nf.smooth = f.smooth
            except ValueError:
                pass
        b.free()
    bm_all.normal_update()
    for e in bm_all.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(40.0)
    return bm_all


def _build_rock_material(name, tint_hex="#cdd2c8", relief=1.30):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    L = nt.links.new

    def img_node(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(ROCK_TEX_DIR, fname), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img_node("color.jpg", False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    t_arm = img_node("arm_matte.jpg", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_arm.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs[1], bsdf.inputs["Roughness"])
    L(sep.outputs[2], bsdf.inputs["Metallic"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output()
    L(sep.outputs[0], g_occ.inputs["Occlusion"])

    t_nrm = img_node("normal.jpg", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _build_moss_material(name, tint_hex="#889668", relief=1.40, rough=0.98):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    L = nt.links.new

    def img_node(fname, is_data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TURF_TEX_DIR, fname), check_existing=True)
        t.image.colorspace_settings.is_data = is_data
        return t

    tc = img_node("color.jpg", False)
    nt.nodes.active = tc
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    L(tc.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*_hex_lin(tint_hex), 1.0)
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = float(rough)
    bsdf.inputs["Metallic"].default_value = 0.0

    t_nrm = img_node("normal.jpg", True)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = float(relief)
    L(t_nrm.outputs["Color"], nrm.inputs["Color"])
    L(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _wire_vc_preview(materials, layer_name="occlusion"):
    for m in materials:
        nt = m.node_tree
        L = nt.links.new
        bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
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


def _assign_uvs_and_surface(sc, obj, has_moss_shelf=False, moss_strength=0.45, seed=101):
    """Real-world triplanar-style UVs (~890 px/m on Rock047) + Cycles 64-sample AO +
    natural per-stone warm/cool variation & subtle woodland moss cap in COLOR_0."""
    rnd = random.Random(seed)
    me = obj.data
    rock_meters = 2.30
    turf_meters = 1.50

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lab, n_islands = _islands(bm)

    island_uv_off = [(rnd.random(), rnd.random()) for _ in range(n_islands)]
    island_angle = [rnd.uniform(-0.35, 0.35) for _ in range(n_islands)]
    island_tone = []
    for _ in range(n_islands):
        val = rnd.uniform(0.92, 1.15)
        warm = rnd.uniform(-0.04, 0.07)
        island_tone.append((
            min(1.18, max(0.76, val * (1.0 + warm))),
            min(1.18, max(0.76, val * (1.0 + warm * 0.25))),
            min(1.18, max(0.76, val * (1.0 - warm * 0.90))),
        ))

    face_mat = [0] * len(bm.faces)
    face_uvs = {}
    face_tone = {}

    for f in bm.faces:
        n = f.normal
        isl = lab[f.index]
        is_moss = has_moss_shelf and f.material_index == 1
        face_mat[f.index] = 1 if is_moss else 0
        face_tone[f.index] = (1.0, 1.0, 1.0) if is_moss else island_tone[isl]

        if is_moss:
            ang = 0.28
            ca, sa = math.cos(ang), math.sin(ang)
            face_uvs[f.index] = [
                (
                    (lp.vert.co.x * ca - lp.vert.co.y * sa) / turf_meters,
                    (lp.vert.co.x * sa + lp.vert.co.y * ca) / turf_meters,
                )
                for lp in f.loops
            ]
        else:
            ox, oy = island_uv_off[isl]
            ca = math.cos(island_angle[isl])
            sa = math.sin(island_angle[isl])
            if abs(n.z) > 0.70:
                face_uvs[f.index] = [
                    (
                        (lp.vert.co.x * ca - lp.vert.co.y * sa) / rock_meters + ox,
                        (lp.vert.co.x * sa + lp.vert.co.y * ca) / rock_meters + oy,
                    )
                    for lp in f.loops
                ]
            else:
                t1 = Vector((0.0, 0.0, 1.0)).cross(n)
                t1 = t1.normalized() if t1.length > 0.1 else Vector((1.0, 0.0, 0.0))
                t2 = n.cross(t1).normalized()
                rot = math.radians(24.0) + island_angle[isl]
                cr, sr = math.cos(rot), math.sin(rot)
                uvs_here = []
                for lp in f.loops:
                    u0 = lp.vert.co.dot(t1) / rock_meters
                    v0 = lp.vert.co.dot(t2) / rock_meters
                    uvs_here.append((u0 * cr - v0 * sr + ox, u0 * sr + v0 * cr + oy))
                face_uvs[f.index] = uvs_here

    bm.free()

    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uvl = me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uvl
    me.uv_layers["UVMap"].active_render = True
    for p in me.polygons:
        u_list = face_uvs[p.index]
        for k, li in enumerate(p.loop_indices):
            uvl.data[li].uv = u_list[k]

    m_rock = _build_rock_material(f"{obj.name}_rock", tint_hex="#fbf8f0", relief=1.35)
    mats = [m_rock]
    me.materials.clear()
    me.materials.append(m_rock)
    if has_moss_shelf:
        m_moss = _build_moss_material(f"{obj.name}_moss", tint_hex="#849562", relief=1.40, rough=0.98)
        mats.append(m_moss)
        me.materials.append(m_moss)
    me.polygons.foreach_set("material_index", face_mat)
    me.update()

    # Cycles 64-sample AO bake into COLOR_0 ("occlusion")
    zs = [v.co.z for v in me.vertices]
    base_z = min(zs)
    top_z = max(zs)
    span_z = max(0.3, top_z - base_z)

    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 48
    w_ao = bpy.data.worlds.new(f"{obj.name}_ao_world")
    w_ao.light_settings.distance = 1.6
    keep_world = sc.world
    sc.world = w_ao

    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, base_z - 0.004))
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

    for p in me.polygons:
        is_moss = (face_mat[p.index] == 1)
        t_rgb = face_tone.get(p.index, (1.0, 1.0, 1.0))
        n = p.normal
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            raw_ao = attr.data[li].color[0]
            h_rel = max(0.0, min(1.0, (co.z - base_z) / span_z))

            if is_moss:
                ao_f = 0.42 + 0.58 * (raw_ao ** 1.15)
                patch_a = _fbm2(co.x * 0.55, co.y * 0.55, seed + 91)
                patch_b = _fbm2(co.x * 1.45, co.y * 1.45, seed + 137)
                damp_moss = max(0.0, min(1.0, (patch_a * 0.6 + patch_b * 0.4 + 0.35) * 0.85))
                luma = 0.84 + 0.24 * max(0.0, min(1.0, patch_b * 0.5 + 0.5))
                r = ao_f * luma * (0.88 - 0.20 * damp_moss)
                g = ao_f * luma * (0.96 - 0.04 * damp_moss)
                b = ao_f * luma * (0.76 - 0.22 * damp_moss)
            else:
                ao_curve = raw_ao ** 1.15
                ao_r = 0.48 + 0.52 * ao_curve
                ao_g = 0.49 + 0.51 * ao_curve
                ao_b = 0.51 + 0.49 * ao_curve

                # Subtle lichen/sun-bleached highlight on upper exposed shoulders
                sun_dust = 1.0 + max(0.0, n.z - 0.25) * 0.18 * h_rel

                # Delicate woodland moss patches on sheltered upper stone pockets (keep stone pale sunlit granite!)
                moss_h = max(0.0, min(1.0, (h_rel - 0.42) / 0.40))
                moss_n = max(0.0, min(1.0, (n.z - 0.46) / 0.42))
                moss_patch = max(0.0, min(1.0, _fbm2(co.x * 1.15, co.y * 1.15, seed + 67) * 0.85 + 0.36))
                m_amt = moss_strength * 0.68 * moss_h * moss_n * moss_patch

                r = t_rgb[0] * ao_r * sun_dust * (1.0 - 0.24 * m_amt)
                g = t_rgb[1] * ao_g * sun_dust * (1.0 - 0.04 * m_amt)
                b = t_rgb[2] * ao_b * sun_dust * (1.0 - 0.30 * m_amt)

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
    return mats


def build_specs():
    """Construct all 6 river rock BMesh formations with wide-shouldered, asymmetrical,
    sculptural river-granite silhouettes (zero barrel/muffin shapes, zero turf cushions)."""
    specs = []

    # 1. Hero large river boulder (wide-shouldered asymmetrical mid-stream & shoreline boulder)
    bm1 = make_river_boulder_bm(
        center=(0.0, 0.0), rx=1.45, ry=1.08, h=1.28, seed=711,
        rounded=0.52, flat_top=False, taper_top=0.56, dip=(0.14, -0.09), crag_amp=0.075, max_edge=0.34,
    )
    specs.append(("river_boulder_large", bm1, False, 0.42, 711))

    # 2. Rugged asymmetrical bank crag boulder (flared wide base, dramatic leaning crown + wedged buttress)
    bm2 = _merge_bms([
        make_river_boulder_bm(
            center=(-0.10, 0.05), rx=1.24, ry=1.02, h=1.68, seed=721,
            rounded=0.28, flat_top=False, taper_top=0.54, dip=(-0.16, -0.10), crag_amp=0.082, max_edge=0.36,
        ),
        make_river_boulder_bm(
            center=(0.78, -0.30), rx=0.72, ry=0.62, h=0.88, seed=722,
            rounded=0.45, flat_top=False, taper_top=0.64, dip=(0.10, -0.08), crag_amp=0.052, max_edge=0.30,
        ),
    ])
    specs.append(("river_boulder_tall", bm2, False, 0.46, 721))

    # 3. Wide flat-topped river slab (broad sprawling stepped granite shelf for riffles & ford flanks)
    bm3 = _merge_bms([
        make_river_boulder_bm(
            center=(0.0, 0.0), rx=1.52, ry=1.08, h=0.84, seed=731,
            rounded=0.62, flat_top=True, taper_top=0.72, dip=(0.08, -0.05), crag_amp=0.054, max_edge=0.34,
        ),
        make_river_boulder_bm(
            center=(-0.92, -0.35), rx=0.62, ry=0.50, h=0.48, seed=732,
            rounded=0.65, flat_top=True, taper_top=0.75, dip=(0.05, -0.04), crag_amp=0.036, max_edge=0.28,
        ),
    ])
    specs.append(("river_boulder_flat", bm3, False, 0.36, 731))

    # 4. Interlocking 5-stone geological boulder cluster (banks & mid-river islands!)
    bm4 = _merge_bms([
        make_river_boulder_bm((-0.25,  0.15), 1.24, 1.02, 1.64, seed=741, rounded=0.40, taper_top=0.62, dip=(0.10, -0.08), crag_amp=0.072, max_edge=0.36),
        make_river_boulder_bm(( 0.88, -0.22), 0.82, 0.70, 1.04, seed=742, rounded=0.52, taper_top=0.66, dip=(-0.08, -0.06), crag_amp=0.056, max_edge=0.34),
        make_river_boulder_bm((-1.08, -0.45), 0.72, 0.60, 0.82, seed=743, rounded=0.48, flat_top=True, taper_top=0.72, crag_amp=0.048, max_edge=0.32),
        make_river_boulder_bm(( 0.20, -0.84), 0.56, 0.46, 0.50, seed=744, rounded=0.62, taper_top=0.68, crag_amp=0.036, max_edge=0.28),
        make_river_boulder_bm((-0.55,  0.88), 0.58, 0.48, 0.62, seed=745, rounded=0.58, taper_top=0.70, crag_amp=0.040, max_edge=0.28),
    ])
    specs.append(("river_boulder_cluster", bm4, False, 0.52, 704))

    # 5. Pure sculpted rocky bank-retaining outcrop (7 interlocking stepped angular stones, NO floating turf cap!)
    bm5 = _merge_bms([
        make_river_boulder_bm((-1.55,  0.05), 1.02, 0.86, 1.48, seed=751, rounded=0.26, flat_top=True, taper_top=0.74, dip=(0.06, -0.10), crag_amp=0.072, max_edge=0.36),
        make_river_boulder_bm((-0.42, -0.22), 1.12, 0.94, 1.72, seed=752, rounded=0.22, flat_top=False, taper_top=0.68, dip=(-0.08, -0.12), crag_amp=0.078, max_edge=0.36),
        make_river_boulder_bm(( 0.74, -0.12), 1.04, 0.88, 1.56, seed=753, rounded=0.28, flat_top=True, taper_top=0.72, dip=(0.08, -0.09), crag_amp=0.070, max_edge=0.36),
        make_river_boulder_bm(( 1.68,  0.22), 0.86, 0.74, 1.14, seed=754, rounded=0.36, flat_top=True, taper_top=0.72, dip=(0.12, -0.06), crag_amp=0.058, max_edge=0.34),
        # Lower wet foot stones stepping out into the water edge (-Y)
        make_river_boulder_bm((-1.02, -0.82), 0.66, 0.54, 0.70, seed=755, rounded=0.52, taper_top=0.68, crag_amp=0.042, max_edge=0.30),
        make_river_boulder_bm(( 0.28, -0.94), 0.74, 0.58, 0.78, seed=756, rounded=0.48, flat_top=True, taper_top=0.72, crag_amp=0.046, max_edge=0.30),
        make_river_boulder_bm(( 1.24, -0.68), 0.58, 0.46, 0.56, seed=757, rounded=0.58, taper_top=0.70, crag_amp=0.036, max_edge=0.28),
    ])
    specs.append(("river_bank_ledge", bm5, False, 0.56, 705))

    # 6. Stepped rocky cascade / weir formation (water pours over & between these rocks!)
    bm6 = _merge_bms([
        make_river_boulder_bm((-1.32,  0.22), 1.06, 0.84, 1.34, seed=761, rounded=0.46, flat_top=True, taper_top=0.74, dip=(0.08, -0.08), crag_amp=0.058, max_edge=0.36),
        make_river_boulder_bm(( 0.04,  0.04), 0.98, 0.80, 0.88, seed=762, rounded=0.60, flat_top=True, taper_top=0.78, dip=(0.02, -0.10), crag_amp=0.046, max_edge=0.34),
        make_river_boulder_bm(( 1.34,  0.18), 1.04, 0.84, 1.26, seed=763, rounded=0.46, flat_top=True, taper_top=0.72, dip=(-0.08, -0.08), crag_amp=0.058, max_edge=0.36),
        make_river_boulder_bm((-0.68, -0.68), 0.74, 0.60, 0.60, seed=764, rounded=0.64, flat_top=True, taper_top=0.74, crag_amp=0.038, max_edge=0.30),
        make_river_boulder_bm(( 0.74, -0.64), 0.68, 0.54, 0.56, seed=765, rounded=0.62, flat_top=True, taper_top=0.74, crag_amp=0.038, max_edge=0.30),
    ])
    specs.append(("river_cascade_step", bm6, False, 0.34, 706))

    return specs


def build_all():
    os.makedirs(OUT_WORK, exist_ok=True)
    os.makedirs(GAME_MODELS_DIR, exist_ok=True)

    sc = scene_for(SCENE_NAME)
    prev_scene = bpy.context.window.scene if bpy.context.window else None
    if bpy.context.window:
        bpy.context.window.scene = sc

    col = coll(sc, "ROCKS")
    clear(col)

    reports = {}
    built_objs = []

    for name, bm, has_moss, moss_strength, seed in build_specs():
        obj = obj_from_bm(name, bm, col, [])
        mats = _assign_uvs_and_surface(sc, obj, has_moss_shelf=has_moss, moss_strength=moss_strength, seed=seed)

        # Export GLB with ACTIVE vertex color BEFORE adding Blender viewport preview Multiply!
        glb_path = os.path.join(GAME_MODELS_DIR, f"{name}.glb")
        export_glb(obj, glb_path, sc, vertex_color="ACTIVE")
        reports[name] = glb_report(glb_path)

        # Wire preview Multiply so live Blender & EEVEE beauty render match the game 1:1
        _wire_vc_preview(mats, layer_name="occlusion")
        built_objs.append(obj)

    # Arrange a showcase row for visual inspection render (does NOT affect already-exported GLBs!)
    offsets_x = [-7.0, -4.0, -1.0, 2.5, 6.8, 11.4]
    for obj, ox in zip(built_objs, offsets_x):
        obj.location = (ox, 0.0, 0.0)

    shot_game = beauty(
        sc,
        [o.name for o in built_objs],
        os.path.join(OUT_WORK, "river_rocks_game_sheet.png"),
        az=0,
        el=55,
        px=(1500, 620),
        lens=0,
        samples=16,
        light=LIGHT,
    )
    shot_3q = beauty(
        sc,
        [o.name for o in built_objs],
        os.path.join(OUT_WORK, "river_rocks_3q_sheet.png"),
        az=-24,
        el=28,
        px=(1500, 620),
        lens=45,
        samples=16,
        light=LIGHT,
    )

    blend_path = os.path.join(OUT_WORK, "river_rocks_kit.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

    if prev_scene and prev_scene.name in bpy.data.scenes:
        bpy.context.window.scene = prev_scene

    summary = {
        "scene": SCENE_NAME,
        "blend": blend_path,
        "renders": {"game": shot_game, "front_3q": shot_3q},
        "reports": reports,
    }
    with open(os.path.join(OUT_WORK, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    return summary


if __name__ == "__main__":
    result = build_all()
