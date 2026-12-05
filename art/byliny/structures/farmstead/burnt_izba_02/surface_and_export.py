# Surface & export the Byliny second burned log izba ("Разорённый хутор", Заросший тракт) — Round 2 calibrated.

import bpy
import bmesh
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "farmstead", "burnt_izba_02")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r3")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "burnt_izba_02.glb")


def _char_score_izba2(co, role):
    """Continuous [0..1] fire-carbonization score (>=0.50 promotes face to alligator-cracked `char_wood`)."""
    x, y, z = co.x, co.y, co.z
    jit = 0.16 * shared_materials.fbm2(x * 2.1, y * 1.9 + z * 1.6, 803)

    if role == "plank" and z > 1.95:
        t_h = _clamp01((z - ROOF_EAVES_Z) / max(0.1, ROOF_RIDGE_Z - ROOF_EAVES_Z))
        x_burn = (ROOF_CAP_EAVES_X if y < 0.0 else 0.10) + t_h * (ROOF_CAP_RIDGE_X - (ROOF_CAP_EAVES_X if y < 0.0 else 0.10))
        dist = max(0.0, x - x_burn)
        return 1.0 - _smoothstep(0.08, 0.42, dist + jit)

    if role in ("log", "timber", "log_end"):
        # Collapsed jagged left gable (-X) upper charred crest & burned upper vent rim
        if x < -2.62 and z > 1.95:
            rim_z = 2.28 + 0.22 * shared_materials.fbm2(y * 1.7, z * 1.5, 809)
            return _smoothstep(rim_z - 0.18, rim_z + 0.16, z)
        # Open burned wall rim across the roofless left/center half (k=8..9 top edge)
        if x < 0.58 and z > 2.02:
            rim_z = 2.18 + 0.12 * shared_materials.fbm2(x * 1.9, y * 1.6, 813)
            x_env = 1.0 - _smoothstep(0.15, 0.65, x)
            return _smoothstep(rim_z - 0.16, rim_z + 0.14, z) * x_env
        # Burned left tip of intact ridge cap where the snapped ridge pole meets the roof
        if z > 4.25 and abs(y) < 0.35 and x < 1.55:
            return 1.0 - _smoothstep(1.00, 1.50, x + jit)

    if role == "plank" and z < 0.55 and WALL_X_LEFT + 0.14 < x < WALL_X_RIGHT - 0.14 and abs(y) < WALL_HALF_Y - 0.14:
        rad = math.hypot((x + 0.75) / 2.10, y / 1.35)
        return 1.0 - _smoothstep(0.78, 1.15, rad + jit * 0.7)

    return 0.0


def _subdivide_for_soot(obj):
    """Surgical subdivision ONLY inside soot plumes, lower moss courses, and roof burn edge
    so final shipped GLB stays strictly <= BUDGET_TRIS (32,000) with ultra-smooth vertex color gradients."""
    me = obj.data
    slot_roles = [
        shared_materials._role_of_material_name(s.material.name if s.material else "")
        for s in obj.material_slots
    ]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    plume_edges = []
    moss_edges = []
    for e in bm.edges:
        length = e.calc_length()
        if length < 0.85:
            continue
        p0, p1 = e.verts[0].co, e.verts[1].co
        x_mid = 0.5 * (p0.x + p1.x)
        y_mid = 0.5 * (p0.y + p1.y)
        z_mid = 0.5 * (p0.z + p1.z)
        roles = {
            slot_roles[min(f.material_index, len(slot_roles) - 1)]
            for f in e.link_faces
        } if slot_roles else set()
        if "log" in roles and abs(y_mid) > 1.38 and 0.24 <= z_mid <= 0.96 and length >= 1.25:
            moss_edges.append(e)
        elif "log" in roles and abs(y_mid) > 1.38 and -3.10 <= x_mid <= 1.25 and 1.20 <= z_mid <= 2.65:
            plume_edges.append(e)
        elif "plank" in roles and z_mid > 1.98 and -0.45 <= x_mid <= 2.05 and length >= 1.20:
            moss_edges.append(e)

    if plume_edges:
        bmesh.ops.subdivide_edges(bm, edges=plume_edges, cuts=5, use_grid_fill=True)
    if moss_edges:
        bmesh.ops.subdivide_edges(bm, edges=moss_edges, cuts=2, use_grid_fill=True)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()
    bm.to_mesh(me)
    me.update()
    bm.free()


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _smoothstep(e0, e1, x):
    t = _clamp01((x - e0) / max(1e-5, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def _hash_col(k):
    v = math.sin(k * 127.1 + 311.7) * 43758.5453
    return (v - math.floor(v)) * 2.0 - 1.0


def izba2_weather(co, n, role, raw_ao, r, g, b):
    x, y, z = co.x, co.y, co.z
    n_smoke = 0.78 + 0.22 * _clamp01(shared_materials.fbm2(x * 0.95, y * 0.95 + z * 1.10, 811) * 0.5 + 0.5)
    is_interior_box = (WALL_X_LEFT + 0.12 < x < WALL_X_RIGHT - 0.12 and abs(y) < WALL_HALF_Y - 0.12 and z < 2.85)
    inward_wall = (
        WALL_X_LEFT - 0.02 < x < WALL_X_RIGHT + 0.02 and abs(y) < WALL_HALF_Y + 0.02 and z < 2.95
        and (
            (abs(y) > 1.25 and y * n.y < -0.25)
            or (x < WALL_X_LEFT + 0.35 and n.x > 0.25)
            or (x > WALL_X_RIGHT - 0.35 and n.x < -0.25)
        )
    )

    # 1. Clean cool light-grey cobblestone plinth (NO green moss blanket!) & dry pale ash interior hearth
    if role == "stone":
        lum = 0.30 * r + 0.58 * g + 0.12 * b
        if is_interior_box:
            # Pale dry fire-baked ash masonry on interior hearth ring
            r = min(1.0, (0.20 * r + 0.80 * lum) * 1.42)
            g = min(1.0, (0.20 * g + 0.80 * lum) * 1.38)
            b = min(1.0, (0.25 * b + 0.75 * lum) * 1.30)
        else:
            r = min(1.0, (0.28 * r + 0.72 * lum) * 1.24)
            g = min(1.0, (0.28 * g + 0.72 * lum) * 1.23)
            b = min(1.0, (0.34 * b + 0.66 * lum) * 1.19)

    # 2. Lush olive-green moss strictly on EXTERIOR lowest 2-3 log courses (Z=0.24..0.96 m)
    if (not is_interior_box) and (not inward_wall) and role == "log" and 0.20 < z < 1.00:
        t_m = 1.0 - _smoothstep(0.28, 0.96, z)
        if y < -1.45 and DOOR_X0 - 0.05 <= x <= DOOR_X1 + 0.05 and z < 0.42:
            t_m *= 0.20
        n_moss = 0.58 + 0.42 * _clamp01(shared_materials.fbm2(x * 1.25, y * 1.25 + z * 1.45, 827) * 0.60 + 0.54)
        moss_k = min(0.76, 0.72 * t_m * n_moss)
        ao_f = 0.56 + 0.44 * (raw_ao ** 1.0)
        moss_rgb = (0.26 * ao_f, 0.47 * ao_f, 0.12 * ao_f)
        r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
        g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
        b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k

    # 3. Overhang shade under intact right roof eaves
    if (not inward_wall) and role in ("log", "timber", "plank") and x > 0.48 and 1.85 < z < 2.50 and (abs(y) > 1.38 or x > 2.58):
        sh = 1.0 - 0.10 * _smoothstep(1.85, 2.38, z)
        r, g, b = r * sh, g * sh, b * sh

    # 4. Jet-black charcoal soot plume + warm roasted-umber heat halo above front broken window (-1.37)
    if (not inward_wall) and role in ("log", "timber", "plank") and y < -1.10 and z > 0.95 and z < 3.40:
        dx1 = (x + 1.37) / 0.86
        dz1 = (z - 1.96) / 0.68
        blob1 = math.exp(-(dx1 * dx1 + dz1 * dz1))
        shutter_char = 0.0
        if role == "plank" and 0.78 <= z <= 1.66 and (-2.05 <= x <= -0.68):
            dist_win = min(abs(x - WIN_F_X0), abs(x - WIN_F_X1))
            shutter_char = 0.90 * (1.0 - _smoothstep(0.0, 0.34, dist_win))
        rim = _smoothstep(1.88, 2.34, z) * (1.0 - _smoothstep(0.10, 0.82, x))
        soot = _clamp01(max(blob1 * 0.98, rim * 0.98, shutter_char))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 5. Jet-black charcoal soot plume + warm roasted-umber heat halo above back broken window (-1.58)
    if (not inward_wall) and role in ("log", "timber", "plank") and y > 1.10 and z > 0.95 and z < 3.40:
        dx1 = (x + 1.58) / 0.88
        dz1 = (z - 1.96) / 0.68
        blob1 = math.exp(-(dx1 * dx1 + dz1 * dz1))
        rim = _smoothstep(1.88, 2.34, z) * (1.0 - _smoothstep(0.05, 0.75, x))
        soot = _clamp01(max(blob1 * 0.98, rim * 0.98))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 6. Collapsed left gable (-X) roasted-umber heat transition below the alligator-charred crest
    if role in ("log", "timber", "log_end") and x < -2.62 and z > 1.35:
        z_t = _smoothstep(1.40, 2.48, z)
        soot = _clamp01(0.96 * (z_t ** 0.85))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 7. Intact right roof planks: crisp board-to-board variation + seamless charcoal/umber burn halo
    if role == "plank" and z > 1.95:
        col_id = int(math.floor((x - 0.30) / 0.214)) + (100 if y > 0.0 else 0)
        board_var = 1.0 + 0.16 * _hash_col(col_id)
        r = min(1.0, r * board_var)
        g = min(1.0, g * board_var)
        b = min(1.0, b * board_var)

        t_h = _clamp01((z - ROOF_EAVES_Z) / max(0.1, ROOF_RIDGE_Z - ROOF_EAVES_Z))
        x_burn = (ROOF_CAP_EAVES_X if y < 0.0 else 0.10) + t_h * (ROOF_CAP_RIDGE_X - (ROOF_CAP_EAVES_X if y < 0.0 else 0.10))
        dist = max(0.0, x - x_burn)
        # Jet-black soot collar past the char_wood boundary (~0.35 m), then warm roasted-umber heat halo out to 1.55 m
        edge_t = 1.0 - _smoothstep(0.42, 1.55, dist)
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.99 * (edge_t ** 0.90), n_smoke)

    # Ridge cap scorch transition right next to charred left tip
    if role in ("log", "timber") and z > 4.25 and abs(y) < 0.42 and x < 2.25:
        cap_t = 1.0 - _smoothstep(1.25, 2.20, x)
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.96 * cap_t, n_smoke)

    # 8. Heavily charred interior log walls & smooth radial charred floor with dry pale wood-ash contrast
    if inward_wall and role in ("log", "timber"):
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.94, n_smoke)

    if is_interior_box and role == "plank" and z < 0.55:
        rad = math.hypot((x + 0.45) / 1.85, y / 1.35)
        floor_char = _clamp01((1.0 - _smoothstep(0.20, 1.35, rad)) * 0.94 + 0.42)
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, floor_char, n_smoke)
        ash_n = _clamp01(shared_materials.fbm2(x * 1.55, y * 1.55, 853) * 0.65 + 0.44)
        ash_ring = math.exp(-(((rad - 0.68) / 0.40) ** 2)) * 0.44 * ash_n
        r = r * (1.0 - ash_ring) + 0.36 * ash_ring
        g = g * (1.0 - ash_ring) + 0.35 * ash_ring
        b = b * (1.0 - ash_ring) + 0.33 * ash_ring
    elif is_interior_box and role == "char_wood" and z < 0.62 and n.z > 0.45:
        ash_n = _clamp01(shared_materials.fbm2(x * 1.8, y * 1.8, 863) * 0.65 + 0.45)
        lift = 0.28 * ash_n
        r, g, b = min(1.0, r + lift), min(1.0, g + lift * 0.98), min(1.0, b + lift * 0.94)

    # 9. Cool-neutral slight tone lift on front door planks (no warm orange shift!)
    if role == "plank" and 1.35 <= x <= 2.10 and -2.15 <= y <= -1.62 and 0.25 <= z <= 1.85:
        r = min(1.0, r * 1.06)
        g = min(1.0, g * 1.06)
        b = min(1.0, b * 1.08)

    return r, g, b


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)

    sc = bpy.data.scenes[SCENE]
    bpy.context.window.scene = sc

    for pid in PARTS:
        build_part(sc, ASSET, pid)

    names = model_names(sc)
    surf_col = coll(sc, "BAKED")
    clear(surf_col)
    baked_obj = export_copy(objs_of(names), f"{SCENE}_baked", surf_col)
    _subdivide_for_soot(baked_obj)
    n_char_faces = shared_materials.promote_charred_faces(baked_obj, _char_score_izba2, cuts=1, min_edge=0.34, max_subdiv_edges=140)
    print(f"Promoted {n_char_faces} burned faces on burnt_izba_02 to CharredWood")

    for o in objs_of(names):
        o.hide_viewport = True
        o.hide_render = True
    for o in coll(sc, "REF").objects:
        o.hide_viewport = True
        o.hide_render = True
    baked_obj.hide_viewport = False
    baked_obj.hide_render = False

    mats, stats = shared_materials.surface_object(
        sc,
        baked_obj,
        asset_prefix="BI2",
        seed=641,
        ao_samples=64,
        ao_dist=1.6,
        ao_floor_z=0.0,
        ground_damp=None,
        weather_fn=izba2_weather,
        tint_overrides={
            "log": "#cbc2b4",
            "log_end": "#d0c9bc",
            "plank": "#e2e2de",
            "timber": "#bfb8ac",
            "char_wood": "#ffffff",
            "iron": "#686a6e",
            "stone": "#dad8d0",
        },
        relief_overrides={"stone": 0.65},
        ao_floor=0.60,
    )

    export_glb(baked_obj, GLB_OUT, sc, vertex_color="ACTIVE")
    rep = glb_report(GLB_OUT)
    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    blend_out = os.path.join(OUT_DIR, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    r_3q = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"), az=-38, el=30, px=(1280, 800), lens=45, samples=16, light=LIGHT)
    r_back = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"), az=142, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT)
    r_game = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_game.png"), az=0, el=55, px=(1280, 800), lens=0, samples=16, light=LIGHT)
    r_front = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_front.png"), az=0, el=0, px=(1100, 760), lens=0, samples=16, light=LIGHT)
    r_right = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_right.png"), az=90, el=0, px=(900, 820), lens=0, samples=16, light=LIGHT)

    out_summary = {
        "glb": GLB_OUT,
        "blend": blend_out,
        "stats": stats,
        "glb_report": rep,
        "renders": {
            "beauty_3q": r_3q,
            "beauty_back": r_back,
            "beauty_game": r_game,
            "beauty_front": r_front,
            "beauty_right": r_right,
        },
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out_summary, f, indent=2, ensure_ascii=False)
    print("RESULT_BI2_R2", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
