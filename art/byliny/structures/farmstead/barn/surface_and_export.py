# Surface & export the Byliny farmstead wooden barn ("Разорённый хутор", Заросший тракт) — Round 2 calibrated.

import bpy
import bmesh
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "farmstead", "barn")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r3")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "farmstead_barn.glb")


def _char_score_barn(co, role):
    """Continuous [0..1] fire-carbonization score (>=0.50 promotes face to alligator-cracked `char_wood`)."""
    x, y, z = co.x, co.y, co.z
    jit = 0.14 * shared_materials.fbm2(x * 2.0, y * 1.8 + z * 2.0, 901)

    if role == "plank" and z > 2.05:
        is_gable_plank = (abs(abs(x) - WALL_HALF_X) < 0.22 and abs(y) < WALL_HALF_Y + 0.15)
        if is_gable_plank:
            return 0.0
        if y < 0.0:
            dx = (x - 1.38) / 1.34
            dz = (z - 3.60) / 1.20
            d_ell = math.hypot(dx, dz)
            return (1.0 - _smoothstep(0.88, 1.18, d_ell + jit)) * _smoothstep(2.05, 2.28, z)
        elif z > 3.85:
            dx = (x - 1.24) / 0.72
            dz = (z - 4.52) / 0.48
            d_n = math.hypot(dx, dz)
            return 1.0 - _smoothstep(0.75, 1.05, d_n + jit)
    return 0.0


def _subdivide_for_soot(obj):
    """Surgical subdivision strictly around roof breach, back ridge notch, and lower moss logs
    so final GLB stays strictly <= BUDGET_TRIS (32,000) while soot halos & moss read crisply."""
    me = obj.data
    slot_roles = [
        shared_materials._role_of_material_name(s.material.name if s.material else "")
        for s in obj.material_slots
    ]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    breach_edges = []
    moss_edges = []
    for e in bm.edges:
        length = e.calc_length()
        if length < 0.90:
            continue
        p0, p1 = e.verts[0].co, e.verts[1].co
        x_mid = 0.5 * (p0.x + p1.x)
        y_mid = 0.5 * (p0.y + p1.y)
        z_mid = 0.5 * (p0.z + p1.z)
        roles = {
            slot_roles[min(f.material_index, len(slot_roles) - 1)]
            for f in e.link_faces
        } if slot_roles else set()
        if "plank" in roles and z_mid > 2.05 and -0.45 <= x_mid <= 3.05:
            if y_mid < 0.0 or (y_mid > 0.0 and z_mid > 3.10):
                breach_edges.append(e)
        elif "log" in roles and abs(y_mid) > 1.80 and 0.26 <= z_mid <= 0.98 and length >= 1.30:
            moss_edges.append(e)
        elif "log" in roles and x_mid < -2.95 and z_mid < 2.40 and length >= 2.00:
            moss_edges.append(e)

    if breach_edges:
        bmesh.ops.subdivide_edges(bm, edges=breach_edges, cuts=3, use_grid_fill=True)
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


def barn_weather(co, n, role, raw_ao, r, g, b):
    x, y, z = co.x, co.y, co.z
    n_smoke = 0.78 + 0.22 * _clamp01(shared_materials.fbm2(x * 0.92, y * 0.92 + z * 1.08, 907) * 0.5 + 0.5)
    is_interior_box = (abs(x) < WALL_HALF_X - 0.14 and abs(y) < WALL_HALF_Y - 0.14 and z < 4.35)
    inward_wall = (
        abs(x) < WALL_HALF_X + 0.02 and abs(y) < WALL_HALF_Y + 0.02 and z < 4.45
        and ((abs(y) > 1.75 and y * n.y < -0.25) or (abs(x) > 2.85 and x * n.x < -0.25))
    )

    # 1. Clean medium-light cool grey cobblestone plinth (NO dark green moss blanket!)
    if role == "stone":
        lum = 0.30 * r + 0.58 * g + 0.12 * b
        r = min(1.0, (0.28 * r + 0.72 * lum) * 1.24)
        g = min(1.0, (0.28 * g + 0.72 * lum) * 1.23)
        b = min(1.0, (0.34 * b + 0.66 * lum) * 1.19)

    # 2. Lush olive-green moss strictly on EXTERIOR bottom 2-3 log courses (Z=0.26..1.00 m)
    if (not is_interior_box) and (not inward_wall) and role == "log" and 0.24 < z < 1.02:
        t_m = 1.0 - _smoothstep(0.30, 0.98, z)
        if x > WALL_HALF_X - 0.10 and DOOR_Y0 - 0.10 <= y <= DOOR_Y1 + 0.10:
            t_m *= 0.10
        n_moss = 0.58 + 0.42 * _clamp01(shared_materials.fbm2(x * 1.20, y * 1.20 + z * 1.40, 919) * 0.60 + 0.54)
        moss_k = min(0.76, 0.72 * t_m * n_moss)
        ao_f = 0.56 + 0.44 * (raw_ao ** 1.0)
        moss_rgb = (0.26 * ao_f, 0.47 * ao_f, 0.12 * ao_f)
        r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
        g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
        b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k

    # 3. Overhang shade beneath roof eaves on long log walls
    if (not inward_wall) and role in ("log", "timber") and 1.85 < z < 2.40 and (abs(y) > 1.85 or abs(x) > 2.95):
        sh = 1.0 - 0.11 * _smoothstep(1.85, 2.34, z)
        r, g, b = r * sh, g * sh, b * sh

    # 4. Cool silver-grey roof planks with strong board-to-board variation + jet-black breach & ridge-notch soot halos
    if role == "plank" and z > 1.98:
        is_gable_plank = (abs(abs(x) - WALL_HALF_X) < 0.22 and abs(n.x) > 0.65)
        if is_gable_plank:
            # Slightly warmer/darker weathered vertical gable boards vs cool silver-grey roof
            r *= 0.84
            g *= 0.81
            b *= 0.76
        else:
            # Strong board-to-board variation on silver-grey roof planks (27 planks across 7.30 m -> 0.270 m pitch)
            col_id = int(math.floor((x + 3.65) / 0.2704)) + (100 if y > 0.0 else 0)
            bvar = 1.0 + 0.16 * _hash_col(col_id)
            r, g, b = min(1.0, r * bvar), min(1.0, g * bvar), min(1.0, b * bvar)

            if y < 0.0:
                dx = (x - 1.38) / 1.56
                dz = (z - 3.62) / 1.38
                d_ell = math.hypot(dx, dz)
                # Jet-black soot collar past the char_wood breach rim (~1.05), then warm roasted-umber heat halo out to ~1.70
                halo = 1.0 - _smoothstep(1.06, 1.72, d_ell)
                in_band = (1.0 - _smoothstep(1.10, 2.05, abs(x - 1.38))) * _smoothstep(2.15, 3.60, z)
                soot = _clamp01(max(halo, in_band * 0.90))
                r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.99 * (soot ** 0.88), n_smoke)
            else:
                dx = (x - 1.24) / 1.15
                dz = (z - 4.48) / 0.92
                d_n = math.hypot(dx, dz)
                halo = 1.0 - _smoothstep(0.68, 1.48, d_n)
                r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.98 * (halo ** 0.90), n_smoke)

    # 5. Upper-wall scorch directly under the front eave breach notch
    if (not inward_wall) and role == "log" and y < -1.75 and 0.25 < x < 2.55 and z > 1.55:
        dx = (x - 1.48) / 0.86
        dz = (z - 2.34) / 0.56
        soot = _clamp01(0.88 * math.exp(-(dx * dx + dz * dz)))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 6. Deep shadowed barn interior (darkens rear -X wall & loft so open doorway & hayloft read deep dark L* ~ 10!)
    if is_interior_box or inward_wall:
        if role in ("log", "timber", "plank"):
            char_t = 0.95 if inward_wall else _clamp01(0.92 * n_smoke)
            r = r * (1.0 - char_t) + 0.011 * char_t
            g = g * (1.0 - char_t) + 0.010 * char_t
            b = b * (1.0 - char_t) + 0.009 * char_t

    # 7. Swung-open barn doors & crooked hayloft shutter (cutoff X > 3.28 strictly excludes +X gable planks at 3.22!)
    if role == "plank" and x > WALL_HALF_X + 0.12 and abs(y) < 1.65 and 0.14 <= z <= 3.70:
        r = min(1.0, r * 0.90)
        g = min(1.0, g * 0.88)
        b = min(1.0, b * 0.84)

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
    n_char_faces = shared_materials.promote_charred_faces(baked_obj, _char_score_barn, cuts=1, min_edge=0.28, max_subdiv_edges=320)
    print(f"Promoted {n_char_faces} burned faces on farmstead_barn to CharredWood")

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
        asset_prefix="BN",
        seed=719,
        ao_samples=64,
        ao_dist=1.6,
        ao_floor_z=0.0,
        ground_damp=None,
        weather_fn=barn_weather,
        tint_overrides={
            "log": "#cbc2b4",
            "log_end": "#d0c9bc",
            "plank": "#e4e4e0",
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

    r_3q = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"), az=36, el=30, px=(1280, 800), lens=45, samples=16, light=LIGHT)
    r_back = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"), az=-142, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT)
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
    print("RESULT_BARN_R2", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
