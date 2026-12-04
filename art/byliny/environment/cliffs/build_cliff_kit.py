# Build the complete 6-piece modular cliff & boulder kit for Byliny ("Заросший тракт")
# using the owner-approved `surface_v8` pipeline (2K Rock047 + matte Ground003 mossy forest
# earth + emerging bedrock slabs + 64-sample Cycles COLOR_0 AO + two-sided upward-lit 3D
# wild sedge/fern/scrub tufts, ZERO glTF extensions).
#
# Exports directly into `games/byliny/models/` + verification beauty renders into
# `art/byliny/environment/cliffs/work/kit/`:
#   1. cliff_corner_01.glb         (~13.2 x 8.0 x 6.6 m) — approved 2-tier hero promontory
#   2. cliff_wall_wide_01.glb      (~17.2 x 8.6 x 6.9 m) — wide sheer canyon wall
#   3. cliff_crag_tall_01.glb      (~11.8 x 9.2 x 7.7 m) — massive stepped crag massif
#   4. cliff_outcrop_slope_01.glb  (~11.8 x 7.8 x 4.6 m) — angled sloped grassy rock spur
#   5. cliff_ledge_mid_01.glb      (~10.6 x 6.8 x 3.9 m) — mid-height sheer shelf / lower tier
#   6. boulder_cluster_01.glb      (~ 4.8 x 3.8 x 2.1 m) — angular base & chapel-hill boulders
#
# Run:
#   blender.exe --background --factory-startup --python build_cliff_kit.py [asset_name ...]

import json
import math
import os
import random
import shutil
import sys
import bpy
import bmesh
from mathutils import Vector

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs"
if ASSET not in sys.path:
    sys.path.insert(0, ASSET)

import dims
import rock_gen
import surface_sample

REPO = r"c:\projects\kuznya-mirov"
MODELS_OUT = os.path.join(REPO, "games", "byliny", "models")
KIT_WORK = os.path.join(ASSET, "work", "kit")
DIP = (0.042, -0.022)


def _fresh_scene(name):
    sc = bpy.data.scenes.new(name)
    bpy.context.window.scene = sc
    col = coll(sc, "MODEL")
    clear(col)
    m_stone = mat(f"{name}_stone", dims.ROLE_COLOURS["stone"], rough=0.92)
    m_boulder = mat(f"{name}_boulder", dims.ROLE_COLOURS["boulder"], rough=0.92)
    m_turf = mat(f"{name}_turf", dims.ROLE_COLOURS["turf"], rough=0.96)
    return sc, col, m_stone, m_boulder, m_turf


def _surface_and_export(
    sc,
    model_names,
    asset_id,
    moss_z_ranges,
    tuft_specs,
    budget_tris=40000,
    seed=77,
    has_moss=True,
):
    """Run exact approved surface_v8 pipeline on one modular kit piece, gate-check it,
    export GLB to `games/byliny/models/<asset_id>.glb`, and render 2 beauty check sheets."""
    gate = check_all(model_names, budget_tris=budget_tris, ground=True, floating=True)
    if not gate["passed"]:
        raise RuntimeError(f"{asset_id} FAILED mesh gate: {gate['fail']}")

    surf_col = coll(sc, "SURFACE")
    clear(surf_col)
    obj = export_copy(objs_of(model_names), f"{asset_id}_surfaced", surf_col)
    for n in model_names:
        o = bpy.data.objects.get(n)
        if o:
            o.hide_viewport = True
            o.hide_render = True
    obj.hide_viewport = False
    obj.hide_render = False

    # 1) Assign real-world UVs & Rock047 / Ground003 materials
    rnd = random.Random(seed)
    me = obj.data
    orig_turf_slots = {
        i for i, slot in enumerate(obj.material_slots)
        if slot.material and "turf" in slot.material.name.lower()
    }
    orig_boulder_slots = {
        i for i, slot in enumerate(obj.material_slots)
        if slot.material and "boulder" in slot.material.name.lower()
    }

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lab, n_islands = _islands(bm)

    island_uv_off = [(rnd.random(), rnd.random()) for _ in range(n_islands)]
    island_angle = [rnd.uniform(-0.18, 0.18) for _ in range(n_islands)]
    island_tone = []
    for _ in range(n_islands):
        val = rnd.uniform(0.74, 1.08)
        temp = rnd.uniform(-0.06, 0.05)
        island_tone.append((
            min(1.12, max(0.50, val * (1.0 + temp))),
            min(1.12, max(0.50, val * (1.0 + temp * 0.25))),
            min(1.12, max(0.50, val * (1.0 - temp * 1.15))),
        ))

    face_mat = [0] * len(bm.faces)
    face_uvs = {}
    face_tone = {}
    rock_meters = 2.8
    turf_meters = 1.65

    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        isl = lab[f.index]
        was_turf = f.material_index in orig_turf_slots
        was_boulder = f.material_index in orig_boulder_slots

        edge_jit = surface_sample._fbm2(c.x * 0.72, c.y * 0.72, seed + 35) * 0.15
        up_score = n.z + edge_jit

        if not has_moss:
            is_moss = False
        elif was_turf:
            is_moss = n.z > 0.45
        elif was_boulder:
            is_moss = False
        else:
            is_moss = False
            for z_lo, z_hi, min_up, x_lo, x_hi in moss_z_ranges:
                if z_lo <= c.z <= z_hi and x_lo <= c.x <= x_hi and up_score > min_up:
                    is_moss = True
                    break

        face_mat[f.index] = 1 if is_moss else 0
        face_tone[f.index] = (1.0, 1.0, 1.0) if is_moss else island_tone[isl]

        if is_moss:
            ang = 0.34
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
            ca, sa = math.cos(island_angle[isl]), math.sin(island_angle[isl])
            if abs(n.z) > 0.75:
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
                rot = math.radians(36.0) + island_angle[isl]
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

    m_rock = surface_sample._build_rock_material(f"{asset_id}_rock", tint_hex="#bac6ce", relief=1.35)
    mats = [m_rock]
    me.materials.clear()
    me.materials.append(m_rock)
    if has_moss:
        m_moss = surface_sample._build_moss_material(f"{asset_id}_moss", tint_hex="#929c76", relief=1.45, rough=0.98)
        me.materials.append(m_moss)
        mats.append(m_moss)
    me.polygons.foreach_set("material_index", face_mat)
    me.update()

    # 2) 64-sample Cycles AO + realistic weathering in COLOR_0
    surface_sample._bake_vertex_ao_and_weathering(sc, obj, face_mat, face_tone)

    # 3) Attach raycasted wild 3D grass / fern / scrub rosettes (two-sided upward-lit shells)
    m_fol = surface_sample._build_foliage_material(f"{asset_id}_foliage", cutoff=0.38, relief=0.45)
    bm_f = bmesh.new()
    uv_f = bm_f.loops.layers.uv.verify()
    col_f = bm_f.loops.layers.color.new("occlusion")
    custom_norms = []
    rnd_f = random.Random(seed + 1001)
    n_tufts = 0

    for spec in tuft_specs:
        x, y, z_start, min_z, min_nz, kind, count, spread = spec
        for _ in range(count):
            px = x + rnd_f.uniform(-spread, spread)
            py = y + rnd_f.uniform(-spread, spread)
            ok, loc, nrm, _ = obj.ray_cast(Vector((px, py, z_start)), Vector((0.0, 0.0, -1.0)))
            if not (ok and loc.z >= min_z and nrm.z >= min_nz):
                continue
            roll = rnd_f.random()
            if kind == "brink":
                if roll < 0.45:
                    tile, w, h, nc, tilt, droop = (1, 0), rnd_f.uniform(0.82, 1.22), rnd_f.uniform(0.38, 0.60), 4, 48, 0.14
                elif roll < 0.78:
                    tile, w, h, nc, tilt, droop = (0, 0), rnd_f.uniform(0.74, 1.08), rnd_f.uniform(0.40, 0.66), 4, 42, 0.08
                elif roll < 0.92:
                    tile, w, h, nc, tilt, droop = (0, 1), rnd_f.uniform(0.92, 1.30), rnd_f.uniform(0.46, 0.68), 4, 52, 0.12
                else:
                    tile, w, h, nc, tilt, droop = (1, 1), rnd_f.uniform(0.92, 1.32), rnd_f.uniform(0.54, 0.78), 4, 42, 0.06
            elif kind == "fern":
                if roll < 0.55:
                    tile, w, h, nc, tilt, droop = (0, 1), rnd_f.uniform(0.88, 1.28), rnd_f.uniform(0.46, 0.68), 4, 52, 0.12
                elif roll < 0.80:
                    tile, w, h, nc, tilt, droop = (1, 1), rnd_f.uniform(0.90, 1.30), rnd_f.uniform(0.52, 0.78), 4, 40, 0.06
                else:
                    tile, w, h, nc, tilt, droop = (0, 0), rnd_f.uniform(0.76, 1.10), rnd_f.uniform(0.42, 0.64), 4, 44, 0.08
            elif kind == "small":
                tile = (1, 0) if roll < 0.5 else (0, 0)
                w, h, nc, tilt, droop = rnd_f.uniform(0.48, 0.76), rnd_f.uniform(0.28, 0.46), 4, 46, 0.12
            else:  # "slab" / default
                if roll < 0.52:
                    tile, w, h, nc, tilt, droop = (0, 0), rnd_f.uniform(0.70, 1.05), rnd_f.uniform(0.36, 0.58), 4, 44, 0.08
                elif roll < 0.82:
                    tile, w, h, nc, tilt, droop = (1, 0), rnd_f.uniform(0.76, 1.12), rnd_f.uniform(0.36, 0.54), 4, 50, 0.14
                else:
                    tile, w, h, nc, tilt, droop = (0, 1), rnd_f.uniform(0.84, 1.20), rnd_f.uniform(0.42, 0.62), 4, 52, 0.12
            surface_sample._add_tuft_rosette(bm_f, uv_f, col_f, custom_norms, loc, tile, w, h, nc, tilt, droop, rnd_f)
            n_tufts += 1

    if n_tufts > 0:
        me_fol = bpy.data.meshes.new(f"{asset_id}_foliage_tmp")
        bm_f.to_mesh(me_fol)
        bm_f.free()
        if me_fol.uv_layers:
            me_fol.uv_layers[0].name = "UVMap"
        me_fol.materials.append(m_fol)
        if len(custom_norms) == len(me_fol.loops):
            me_fol.normals_split_custom_set([tuple(n) for n in custom_norms])
        me_fol.update()

        fol_obj = bpy.data.objects.new(f"{asset_id}_foliage_tmp", me_fol)
        surf_col.objects.link(fol_obj)
        for o in sc.objects:
            o.select_set(False)
        obj.select_set(True)
        fol_obj.select_set(True)
        sc.view_layers[0].objects.active = obj
        bpy.ops.object.join()
        for a in obj.data.color_attributes:
            if a.name == "occlusion":
                obj.data.color_attributes.active_color = a
                obj.data.color_attributes.render_color_index = obj.data.color_attributes.active_color_index
                break
        obj.data.update()
        mats.append(m_fol)
    else:
        bm_f.free()

    # 4) Export GLB into games/byliny/models/ BEFORE adding preview vertex-color multiply
    os.makedirs(MODELS_OUT, exist_ok=True)
    glb_path = os.path.join(MODELS_OUT, f"{asset_id}.glb")
    export_glb(obj, glb_path, sc, vertex_color="ACTIVE")
    rep = glb_report(glb_path)

    # 5) Wire preview & render beauty game + 3/4 check images
    surface_sample._wire_vertex_color_preview(mats, layer_name="occlusion")
    out_dir = os.path.join(KIT_WORK, asset_id)
    os.makedirs(out_dir, exist_ok=True)
    r_game = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_game.png"),
        az=0, el=55, px=(960, 760), lens=0, samples=16, light=dims.LIGHT,
    )
    r_3q = beauty(
        sc, [obj.name], os.path.join(out_dir, "beauty_3q.png"),
        az=-30, el=26, px=(960, 760), lens=50, samples=16, light=dims.LIGHT,
    )

    info = {
        "asset": asset_id,
        "glb": glb_path,
        "gate_warn": gate["warn"],
        "tris": rep["tris"],
        "size_blender": rep["size_blender"],
        "lowest_gltf_y": rep["lowest_gltf_y"],
        "images": rep["images"],
        "extensions": rep["extensions"],
        "tuft_clusters": n_tufts,
        "renders": {"game": r_game, "3q": r_3q},
    }
    print("KIT_ASSET:", json.dumps(info, ensure_ascii=False))
    return info


# ==============================================================================
# 1. cliff_corner_01 — copy our exact approved surface_v8 showcase GLB & renders!
# ==============================================================================
def build_cliff_corner_01():
    src_glb = os.path.join(ASSET, "work", "sample", "surface_v8", "cliff_corner_01.glb")
    os.makedirs(MODELS_OUT, exist_ok=True)
    dst_glb = os.path.join(MODELS_OUT, "cliff_corner_01.glb")
    shutil.copy2(src_glb, dst_glb)
    rep = glb_report(dst_glb)
    out_dir = os.path.join(KIT_WORK, "cliff_corner_01")
    os.makedirs(out_dir, exist_ok=True)
    for fn in ("beauty_game.png", "beauty_3q.png"):
        shutil.copy2(os.path.join(ASSET, "work", "sample", "surface_v8", fn), os.path.join(out_dir, fn))
    info = {
        "asset": "cliff_corner_01",
        "glb": dst_glb,
        "gate_warn": [],
        "tris": rep["tris"],
        "size_blender": rep["size_blender"],
        "lowest_gltf_y": rep["lowest_gltf_y"],
        "images": rep["images"],
        "extensions": rep["extensions"],
        "tuft_clusters": 69,
        "renders": {
            "game": os.path.join(out_dir, "beauty_game.png"),
            "3q": os.path.join(out_dir, "beauty_3q.png"),
        },
    }
    print("KIT_ASSET:", json.dumps(info, ensure_ascii=False))
    return info


# ==============================================================================
# 2. cliff_wall_wide_01 — monumental 17 m sheer canyon wall with jagged pilasters
# ==============================================================================
def build_cliff_wall_wide_01():
    sc, col, m_stone, m_boulder, m_turf = _fresh_scene("cliff_wall_wide_01")
    created = []

    front_cols = [
        ("CWW_c1", (-7.15,  0.55), 1.55, 2.05, 6.08, 2, (-0.30, -0.95), 1101),
        ("CWW_c2", (-5.50, -0.15), 1.60, 2.15, 6.26, 2, (-0.16, -0.99), 1102),
        ("CWW_c3", (-3.80,  0.30), 1.48, 2.10, 6.18, 3, (-0.06, -1.00), 1103),
        ("CWW_c4", (-2.15, -0.45), 1.65, 2.25, 6.38, 2, ( 0.04, -1.00), 1104),
        ("CWW_c5", (-0.35,  0.15), 1.55, 2.15, 6.22, 3, ( 0.08, -1.00), 1105),
        ("CWW_c6", ( 1.40, -0.55), 1.68, 2.30, 6.42, 2, ( 0.14, -0.99), 1106),
        ("CWW_c7", ( 3.15,  0.10), 1.52, 2.12, 6.28, 2, ( 0.18, -0.98), 1107),
        ("CWW_c8", ( 4.90, -0.25), 1.62, 2.18, 6.16, 3, ( 0.25, -0.97), 1108),
        ("CWW_c9", ( 6.75,  0.45), 1.58, 2.05, 5.96, 2, ( 0.36, -0.93), 1109),
        # Rear canyon backing pillars
        ("CWW_b1", (-5.20,  2.65), 2.75, 1.75, 6.18, 1, (-0.10,  0.99), 1110),
        ("CWW_b2", (-1.65,  2.80), 2.85, 1.80, 6.26, 1, ( 0.00,  1.00), 1111),
        ("CWW_b3", ( 2.05,  2.75), 2.85, 1.78, 6.24, 1, ( 0.05,  1.00), 1112),
        ("CWW_b4", ( 5.45,  2.55), 2.60, 1.72, 6.10, 1, ( 0.15,  0.99), 1113),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in front_cols:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.048)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    # Low rock buttresses along foot
    butt = [
        ("CWW_bt1", (-4.45, -1.85), 1.25, 1.25, 2.65, 1, (-0.15, -0.99), 1121),
        ("CWW_bt2", ( 0.35, -1.95), 1.30, 1.28, 3.15, 2, ( 0.08, -1.00), 1122),
        ("CWW_bt3", ( 3.95, -1.75), 1.20, 1.22, 2.48, 1, ( 0.22, -0.98), 1123),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in butt:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.044)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    # Clustered talus boulders at foot (tall enough to remain sturdy rocks when cliff sinks 0.9m into terrain)
    boulders = [
        ("CWW_t1", (-6.15, -1.95), 1.18, 0.96, 1.78, 1131),
        ("CWW_t2", (-2.60, -2.35), 1.16, 0.94, 1.72, 1132),
        ("CWW_t3", (-1.35, -2.55), 0.98, 0.82, 1.48, 1139),
        ("CWW_t4", ( 2.25, -2.35), 1.24, 0.98, 1.88, 1134),
        ("CWW_t5", ( 5.55, -1.90), 1.12, 0.90, 1.66, 1135),
        ("CWW_t6", ( 6.55, -1.25), 0.96, 0.82, 1.50, 1136),
    ]
    for name, xy, rx, ry, h, seed in boulders:
        bm = rock_gen.make_angular_boulder(xy, rx, ry, h, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    # Continuous craggy forest-floor mossy top tucked cleanly inside rim
    bed_xy = [
        (-6.60,  0.55), (-4.70, -0.35), (-2.15, -0.80), ( 0.05, -0.25),
        ( 1.75, -0.85), ( 4.45, -0.45), ( 6.30,  0.45), ( 6.45,  2.50),
        ( 4.40,  3.50), ( 0.00,  3.65), (-4.50,  3.50), (-6.50,  2.55),
    ]
    bm_bed = rock_gen.make_embedded_turf_bed(bed_xy, top_z=6.28, embed_depth=2.0, dip=(0.006, -0.010), hummock_amp=0.09, edge_bevel=0.26, subdiv_rings=5, crag_amp=0.06, max_edge=0.65, seed=1141)
    created.append(obj_from_bm("CWW_turf", bm_bed, col, [m_turf]).name)

    # Emerging bedrock slabs on top
    slabs = [
        ("CWW_sl1", (-4.80, 1.45, 6.24), 1.25, 0.82, 0.25, 1151),
        ("CWW_sl2", (-1.55, 0.95, 6.26), 1.10, 0.76, 0.23, 1152),
        ("CWW_sl3", ( 1.95, 1.85, 6.25), 1.30, 0.85, 0.24, 1153),
        ("CWW_sl4", ( 4.75, 1.10, 6.20), 1.05, 0.72, 0.22, 1154),
        ("CWW_sl5", (-0.10, 2.55, 6.24), 0.95, 0.68, 0.19, 1155),
    ]
    for name, xyz, rx, ry, ph, seed in slabs:
        bm = rock_gen.make_top_rock_slab(xyz, rx, ry, ph, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    tufts = [
        # Brink grass & ferns
        (-6.2,  0.3, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        (-4.6, -0.4, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        (-3.0, -0.3, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        (-1.4, -0.5, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        ( 0.2, -0.2, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        ( 1.7, -0.7, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        ( 3.2, -0.2, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        ( 4.8, -0.4, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        ( 6.1,  0.3, 8.5, 5.7, 0.72, "brink", 2, 0.35),
        # Rear edge
        (-5.2,  3.1, 8.5, 5.7, 0.72, "fern",  2, 0.45),
        (-1.8,  3.3, 8.5, 5.7, 0.72, "fern",  2, 0.45),
        ( 2.2,  3.2, 8.5, 5.7, 0.72, "fern",  2, 0.45),
        ( 5.2,  2.9, 8.5, 5.7, 0.72, "fern",  2, 0.45),
        # Around top slabs & interior
        (-4.8,  1.4, 8.5, 5.8, 0.72, "slab",  4, 1.15),
        (-1.5,  1.0, 8.5, 5.8, 0.72, "slab",  4, 1.05),
        ( 2.0,  1.8, 8.5, 5.8, 0.72, "slab",  4, 1.15),
        ( 4.7,  1.1, 8.5, 5.8, 0.72, "slab",  4, 1.00),
        ( 0.0,  1.6, 8.5, 5.8, 0.75, "fern",  4, 1.30),
        # Lower buttress accents
        ( 0.35, -1.9, 4.5, 2.6, 0.72, "small", 2, 0.45),
        (-4.45, -1.8, 4.0, 2.2, 0.72, "small", 2, 0.45),
    ]
    return _surface_and_export(
        sc, created, "cliff_wall_wide_01",
        moss_z_ranges=[(5.45, 7.0, 0.74, -10.0, 10.0)],
        tuft_specs=tufts, budget_tris=42000, seed=1199, has_moss=True,
    )


# ==============================================================================
# 3. cliff_crag_tall_01 — dramatic stepped rocky crag massif (Ridge Line center-right!)
# ==============================================================================
def build_cliff_crag_tall_01():
    sc, col, m_stone, m_boulder, m_turf = _fresh_scene("cliff_crag_tall_01")
    created = []

    # High crown core (Z = 6.6..7.4 m)
    crown = [
        ("CCT_hi1", (-1.85,  1.35), 1.65, 2.15, 7.12, 3, (-0.18, -0.98), 1201),
        ("CCT_hi2", ( 0.10,  1.05), 1.85, 2.35, 7.42, 3, ( 0.04, -1.00), 1202),
        ("CCT_hi3", ( 2.05,  1.45), 1.65, 2.10, 6.95, 3, ( 0.25, -0.97), 1203),
        ("CCT_hi4", (-3.55,  2.15), 1.55, 1.85, 6.38, 2, (-0.42, -0.91), 1204),
        ("CCT_hi5", ( 3.65,  2.10), 1.50, 1.80, 6.18, 2, ( 0.48, -0.88), 1205),
        ("CCT_bk1", (-1.65,  3.20), 2.55, 1.65, 6.82, 1, (-0.12,  0.99), 1206),
        ("CCT_bk2", ( 1.65,  3.15), 2.55, 1.65, 6.72, 1, ( 0.14,  0.99), 1207),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in crown:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.048)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    # Mid-tier stepped rock shoulders cascading down the front (Z = 4.2..5.5 m)
    mid = [
        ("CCT_m1", (-3.30,  0.15), 1.45, 1.60, 4.95, 2, (-0.34, -0.94), 1211),
        ("CCT_m2", (-1.45, -0.75), 1.50, 1.65, 5.42, 2, (-0.12, -0.99), 1212),
        ("CCT_m3", ( 0.65, -0.95), 1.55, 1.70, 5.18, 2, ( 0.10, -0.99), 1213),
        ("CCT_m4", ( 2.65, -0.35), 1.45, 1.55, 4.68, 2, ( 0.32, -0.95), 1214),
        ("CCT_m5", ( 4.35,  0.65), 1.32, 1.45, 3.85, 2, ( 0.56, -0.83), 1215),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in mid:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.045)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    # Low front crag ledges (Z = 2.2..3.4 m)
    low = [
        ("CCT_l1", (-4.35, -0.85), 1.20, 1.30, 3.15, 2, (-0.45, -0.89), 1221),
        ("CCT_l2", (-2.35, -2.05), 1.35, 1.35, 3.42, 2, (-0.18, -0.98), 1222),
        ("CCT_l3", (-0.35, -2.35), 1.32, 1.35, 2.96, 1, ( 0.02, -1.00), 1223),
        ("CCT_l4", ( 1.75, -2.15), 1.28, 1.30, 3.24, 2, ( 0.24, -0.97), 1224),
        ("CCT_l5", ( 3.45, -1.45), 1.18, 1.22, 2.38, 1, ( 0.44, -0.90), 1225),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in low:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.042)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    # Base talus rubble (sturdy height >= 1.5m so sinking 0.95m into grass never leaves thin slivers)
    boulders = [
        ("CCT_t1", (-3.45, -2.65), 1.18, 0.96, 1.78, 1231),
        ("CCT_t2", (-1.15, -3.15), 1.28, 1.02, 1.92, 1232),
        ("CCT_t3", ( 0.45, -3.10), 1.04, 0.86, 1.56, 1233),
        ("CCT_t4", ( 2.45, -2.85), 1.16, 0.94, 1.74, 1234),
        ("CCT_t5", ( 4.10, -1.85), 1.06, 0.88, 1.58, 1235),
    ]
    for name, xy, rx, ry, h, seed in boulders:
        bm = rock_gen.make_angular_boulder(xy, rx, ry, h, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    # Mossy cap tucked into the high crown + emerging stone slabs
    bed_xy = [
        (-2.60, 1.20), (-0.80, 0.65), ( 1.20, 0.75), ( 2.75, 1.45),
        ( 2.65, 3.25), ( 0.05, 3.70), (-2.55, 3.30),
    ]
    bm_bed = rock_gen.make_embedded_turf_bed(bed_xy, top_z=7.12, embed_depth=2.0, dip=(0.008, -0.014), hummock_amp=0.10, edge_bevel=0.28, subdiv_rings=5, crag_amp=0.06, max_edge=0.58, seed=1241)
    created.append(obj_from_bm("CCT_turf", bm_bed, col, [m_turf]).name)

    slabs = [
        ("CCT_sl1", (-1.10, 1.85, 7.08), 1.15, 0.82, 0.30, 1251),
        ("CCT_sl2", ( 1.25, 2.25, 7.04), 1.05, 0.75, 0.26, 1252),
    ]
    for name, xyz, rx, ry, ph, seed in slabs:
        bm = rock_gen.make_top_rock_slab(xyz, rx, ry, ph, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    tufts = [
        # High mossy crest
        (-2.2,  1.2, 9.5, 6.4, 0.70, "brink", 2, 0.40),
        ( 0.0,  0.8, 9.5, 6.4, 0.70, "brink", 2, 0.40),
        ( 2.1,  1.3, 9.5, 6.4, 0.70, "brink", 2, 0.40),
        (-0.8,  2.4, 9.5, 6.4, 0.72, "fern",  3, 0.90),
        ( 1.2,  2.5, 9.5, 6.4, 0.72, "fern",  3, 0.90),
        (-1.1,  1.8, 9.5, 6.4, 0.72, "slab",  3, 1.05),
        # Stepped mid & low crag shelves (like Ridge Line!)
        (-3.2,  0.1, 6.2, 4.2, 0.70, "small", 2, 0.55),
        (-1.4, -0.7, 6.5, 4.5, 0.70, "small", 2, 0.55),
        ( 0.6, -0.9, 6.5, 4.4, 0.70, "small", 2, 0.55),
        ( 2.6, -0.3, 6.0, 4.0, 0.70, "small", 2, 0.55),
        (-2.3, -2.0, 4.5, 2.8, 0.70, "small", 2, 0.50),
        ( 1.7, -2.1, 4.5, 2.7, 0.70, "small", 2, 0.50),
    ]
    return _surface_and_export(
        sc, created, "cliff_crag_tall_01",
        moss_z_ranges=[
            (6.25, 8.0, 0.74, -6.0, 6.0),
            (4.40, 5.65, 0.78, -5.0, 5.0),
        ],
        tuft_specs=tufts, budget_tris=44000, seed=1299, has_moss=True,
    )


# ==============================================================================
# 4. cliff_outcrop_slope_01 — angled sloped grassy rock shoulder (Ridge Line bottom-left!)
# ==============================================================================
def build_cliff_outcrop_slope_01():
    sc, col, m_stone, m_boulder, m_turf = _fresh_scene("cliff_outcrop_slope_01")
    created = []

    # High on the left (-X), stepping gracefully down toward right (+X) and front (-Y)
    slope_dip = (-0.22, 0.04)
    cols = [
        ("COS_c1", (-4.15,  1.15), 1.60, 2.10, 4.25, 2, (-0.30, -0.95), 1301),
        ("COS_c2", (-2.40,  0.55), 1.65, 2.25, 3.88, 2, (-0.12, -0.99), 1302),
        ("COS_c3", (-0.55,  0.25), 1.65, 2.20, 3.35, 2, ( 0.08, -1.00), 1303),
        ("COS_c4", ( 1.35,  0.15), 1.60, 2.05, 2.72, 2, ( 0.25, -0.97), 1304),
        ("COS_c5", ( 3.15,  0.30), 1.55, 1.90, 2.02, 1, ( 0.42, -0.91), 1305),
        ("COS_c6", ( 4.75,  0.65), 1.35, 1.65, 1.36, 1, ( 0.60, -0.80), 1306),
        ("COS_b1", (-2.55,  2.55), 2.55, 1.55, 4.05, 1, (-0.10,  0.99), 1307),
        ("COS_b2", ( 0.65,  2.40), 2.65, 1.55, 3.05, 1, ( 0.15,  0.99), 1308),
        ("COS_b3", ( 3.45,  2.05), 2.10, 1.40, 1.88, 1, ( 0.35,  0.94), 1309),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in cols:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=slope_dip, front_dir=fdir, bevel_width=0.044)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    boulders = [
        ("COS_t1", (-3.20, -1.65), 1.18, 0.94, 1.62, 1321),
        ("COS_t2", (-1.10, -1.90), 1.08, 0.86, 1.44, 1322),
        ("COS_t3", ( 1.80, -1.65), 1.00, 0.82, 1.32, 1323),
        ("COS_t4", ( 5.15, -0.35), 0.96, 0.78, 1.24, 1324),
    ]
    for name, xy, rx, ry, h, seed in boulders:
        bm = rock_gen.make_angular_boulder(xy, rx, ry, h, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    # Sloped mossy forest carpet running smoothly across the inclined rock back (covering inner column joints!)
    bed_xy = [
        (-4.55,  0.90), (-2.65, -0.35), (-0.15, -0.65), ( 2.30, -0.45),
        ( 4.35,  0.30), ( 4.55,  2.15), ( 1.45,  3.35), (-2.70,  3.45), (-4.55,  2.45),
    ]
    bm_bed = rock_gen.make_embedded_turf_bed(bed_xy, top_z=3.42, embed_depth=1.45, dip=(-0.29, 0.035), hummock_amp=0.07, edge_bevel=0.20, subdiv_rings=5, crag_amp=0.045, max_edge=0.56, seed=1341)
    created.append(obj_from_bm("COS_turf", bm_bed, col, [m_turf]).name)

    slabs = [
        ("COS_sl1", (-2.65, 1.35, 4.18), 1.08, 0.76, 0.24, 1351),
        ("COS_sl2", ( 0.35, 1.25, 3.34), 1.04, 0.72, 0.22, 1352),
        ("COS_sl3", ( 2.85, 1.10, 2.58), 0.92, 0.64, 0.20, 1353),
    ]
    for name, xyz, rx, ry, ph, seed in slabs:
        bm = rock_gen.make_top_rock_slab(xyz, rx, ry, ph, seed=seed, dip=slope_dip)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    tufts = [
        (-4.0,  0.7, 6.5, 3.2, 0.62, "brink", 2, 0.40),
        (-2.3, -0.2, 6.5, 2.9, 0.62, "brink", 3, 0.42),
        (-0.3, -0.4, 6.0, 2.4, 0.62, "brink", 3, 0.42),
        ( 1.6, -0.3, 5.5, 1.9, 0.62, "brink", 3, 0.42),
        ( 3.5,  0.3, 5.0, 1.3, 0.62, "brink", 2, 0.40),
        (-2.6,  1.4, 6.5, 3.2, 0.65, "slab",  4, 1.05),
        ( 0.4,  1.3, 6.0, 2.5, 0.65, "slab",  4, 1.05),
        ( 2.8,  1.1, 5.0, 1.7, 0.65, "slab",  4, 0.95),
        (-1.2,  2.2, 6.5, 2.9, 0.65, "fern",  4, 1.15),
        ( 1.8,  2.0, 5.5, 1.9, 0.65, "fern",  4, 1.05),
    ]
    return _surface_and_export(
        sc, created, "cliff_outcrop_slope_01",
        moss_z_ranges=[(1.25, 4.8, 0.66, -6.0, 5.2)],
        tuft_specs=tufts, budget_tris=34000, seed=1399, has_moss=True,
    )


# ==============================================================================
# 5. cliff_ledge_mid_01 — crisp mid-height sheer grassy ledge (3.6 m tall)
# ==============================================================================
def build_cliff_ledge_mid_01():
    sc, col, m_stone, m_boulder, m_turf = _fresh_scene("cliff_ledge_mid_01")
    created = []

    cols = [
        ("CLM_c1", (-3.85,  0.45), 1.42, 1.75, 3.25, 2, (-0.34, -0.94), 1401),
        ("CLM_c2", (-2.30, -0.15), 1.48, 1.92, 3.52, 2, (-0.16, -0.99), 1402),
        ("CLM_c3", (-0.65, -0.45), 1.52, 1.98, 3.64, 2, ( 0.02, -1.00), 1403),
        ("CLM_c4", ( 1.05, -0.25), 1.48, 1.92, 3.56, 2, ( 0.16, -0.99), 1404),
        ("CLM_c5", ( 2.65,  0.20), 1.44, 1.82, 3.38, 2, ( 0.30, -0.95), 1405),
        ("CLM_c6", ( 4.05,  0.75), 1.32, 1.65, 2.98, 1, ( 0.48, -0.88), 1406),
        ("CLM_b1", (-2.05,  1.95), 2.35, 1.45, 3.46, 1, (-0.12,  0.99), 1407),
        ("CLM_b2", ( 1.45,  1.95), 2.40, 1.45, 3.42, 1, ( 0.14,  0.99), 1408),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in cols:
        bm = rock_gen.make_stacked_pilaster(xy, rx, ry, h, seed=seed, tiers=tiers, dip=DIP, front_dir=fdir, bevel_width=0.044)
        created.append(obj_from_bm(name, bm, col, [m_stone]).name)

    boulders = [
        ("CLM_t1", (-3.10, -1.55), 1.06, 0.86, 1.44, 1421),
        ("CLM_t2", ( 0.25, -1.90), 1.14, 0.92, 1.56, 1422),
        ("CLM_t3", ( 1.30, -1.95), 0.92, 0.76, 1.26, 1423),
        ("CLM_t4", ( 3.35, -1.20), 0.98, 0.80, 1.32, 1424),
    ]
    for name, xy, rx, ry, h, seed in boulders:
        bm = rock_gen.make_angular_boulder(xy, rx, ry, h, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    bed_xy = [
        (-3.85,  0.35), (-2.25, -0.55), (-0.45, -0.85), ( 1.45, -0.60),
        ( 3.20,  0.25), ( 3.30,  2.05), ( 1.45,  2.75), (-1.95,  2.75), (-3.75, 1.85),
    ]
    bm_bed = rock_gen.make_embedded_turf_bed(bed_xy, top_z=3.52, embed_depth=1.5, dip=(0.008, -0.012), hummock_amp=0.07, edge_bevel=0.22, subdiv_rings=5, crag_amp=0.05, max_edge=0.55, seed=1441)
    created.append(obj_from_bm("CLM_turf", bm_bed, col, [m_turf]).name)

    slabs = [
        ("CLM_sl1", (-1.85, 0.95, 3.48), 0.98, 0.68, 0.20, 1451),
        ("CLM_sl2", ( 1.35, 0.85, 3.48), 1.02, 0.72, 0.22, 1452),
    ]
    for name, xyz, rx, ry, ph, seed in slabs:
        bm = rock_gen.make_top_rock_slab(xyz, rx, ry, ph, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    tufts = [
        (-3.5,  0.2, 5.2, 3.0, 0.72, "brink", 2, 0.35),
        (-1.8, -0.5, 5.2, 3.0, 0.72, "brink", 2, 0.35),
        (-0.2, -0.7, 5.2, 3.0, 0.72, "brink", 2, 0.35),
        ( 1.5, -0.5, 5.2, 3.0, 0.72, "brink", 2, 0.35),
        ( 3.1,  0.2, 5.2, 2.9, 0.72, "brink", 2, 0.35),
        (-1.8,  1.0, 5.2, 3.1, 0.72, "slab",  4, 0.95),
        ( 1.3,  0.9, 5.2, 3.1, 0.72, "slab",  4, 0.95),
        ( 0.0,  1.8, 5.2, 3.1, 0.74, "fern",  4, 1.15),
    ]
    return _surface_and_export(
        sc, created, "cliff_ledge_mid_01",
        moss_z_ranges=[(2.95, 4.2, 0.74, -6.0, 6.0)],
        tuft_specs=tufts, budget_tris=30000, seed=1499, has_moss=True,
    )


# ==============================================================================
# 6. boulder_cluster_01 — scattered weathered angular boulders + crevice grass
# ==============================================================================
def build_boulder_cluster_01():
    sc, col, m_stone, m_boulder, m_turf = _fresh_scene("boulder_cluster_01")
    created = []

    boulders = [
        ("BC_1", (-0.55,  0.25), 1.45, 1.15, 1.92, 1501),
        ("BC_2", ( 1.05, -0.15), 1.18, 0.96, 1.38, 1502),
        ("BC_3", (-1.75, -0.55), 0.92, 0.78, 1.04, 1503),
        ("BC_4", ( 0.35, -1.15), 0.85, 0.72, 0.88, 1504),
        ("BC_5", (-0.85,  1.25), 0.76, 0.64, 0.78, 1505),
        ("BC_6", ( 1.95,  0.65), 0.62, 0.54, 0.64, 1506),
        ("BC_7", (-1.35, -1.35), 0.48, 0.42, 0.46, 1507),
    ]
    for name, xy, rx, ry, h, seed in boulders:
        bm = rock_gen.make_angular_boulder(xy, rx, ry, h, seed=seed, dip=DIP)
        created.append(obj_from_bm(name, bm, col, [m_boulder]).name)

    # Small hardy wild grass & fern tufts tucked into crevices between boulders
    tufts = [
        ( 0.25,  0.15, 3.0, 0.30, 0.62, "small", 2, 0.35),
        (-1.15, -0.35, 3.0, 0.30, 0.62, "small", 2, 0.35),
        ( 0.95, -0.65, 3.0, 0.25, 0.62, "small", 2, 0.35),
        (-0.20,  0.95, 3.0, 0.30, 0.62, "small", 2, 0.35),
    ]
    return _surface_and_export(
        sc, created, "boulder_cluster_01",
        moss_z_ranges=[],
        tuft_specs=tufts, budget_tris=12000, seed=1599, has_moss=False,
    )


BUILDERS = {
    "cliff_corner_01": build_cliff_corner_01,
    "cliff_wall_wide_01": build_cliff_wall_wide_01,
    "cliff_crag_tall_01": build_cliff_crag_tall_01,
    "cliff_outcrop_slope_01": build_cliff_outcrop_slope_01,
    "cliff_ledge_mid_01": build_cliff_ledge_mid_01,
    "boulder_cluster_01": build_boulder_cluster_01,
}


def main():
    os.makedirs(KIT_WORK, exist_ok=True)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    targets = argv if argv else list(BUILDERS.keys())
    manifest_path = os.path.join(KIT_WORK, "manifest.json")
    manifest = {}
    if os.path.isfile(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    for name in targets:
        if name not in BUILDERS:
            raise ValueError(f"Unknown kit asset: {name}")
        manifest[name] = BUILDERS[name]()
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print("KIT_COMPLETE:", json.dumps(list(manifest.keys())))


if __name__ == "__main__":
    main()
