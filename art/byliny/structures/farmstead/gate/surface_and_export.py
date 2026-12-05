# Surface & export the Byliny farmstead wooden yard gate ("Разорённый хутор", Заросший тракт) — Round 2 calibrated.

import bpy
import bmesh
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "farmstead", "gate")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r2")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "farmstead_gate.glb")


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _smoothstep(e0, e1, x):
    t = _clamp01((x - e0) / max(1e-5, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def gate_weather(co, n, role, raw_ao, r, g, b):
    x, y, z = co.x, co.y, co.z
    n_smoke = 0.78 + 0.22 * _clamp01(shared_materials.fbm2(x * 1.15, y * 1.15 + z * 1.25, 1009) * 0.5 + 0.5)

    # 1. Lush woodland olive-green moss climbing the exposed lower timber posts (Z=0.38..1.25 m)
    #    Keep fieldstone base collars clean light-cool grey (tiny crevice tint only when raw_ao < 0.72)!
    if role == "log" and z < 1.32 and abs(y - PORTAL_Y) < 0.34:
        t_m = 1.0 - _smoothstep(0.42, 1.24, z)
        n_moss = 0.58 + 0.42 * _clamp01(shared_materials.fbm2(x * 1.45, y * 1.45 + z * 1.75, 1021) * 0.60 + 0.55)
        moss_k = min(0.80, 0.76 * t_m * n_moss)
        ao_f = 0.56 + 0.44 * (raw_ao ** 1.0)
        moss_rgb = (0.28 * ao_f, 0.46 * ao_f, 0.13 * ao_f)
        r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
        g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
        b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k
    elif role == "stone":
        # Clean light-cool grey cobbles (neutralize Rock047 greenish-brown cast; keep subtle crevice AO moss)
        lum = 0.30 * r + 0.58 * g + 0.12 * b
        r = min(1.0, (0.35 * r + 0.65 * lum) * 1.16)
        g = min(1.0, (0.35 * g + 0.65 * lum) * 1.16)
        b = min(1.0, (0.40 * b + 0.60 * lum) * 1.14)
        if raw_ao < 0.72:
            crev = (0.72 - raw_ao) / 0.72 * 0.30
            r = r * (1.0 - crev) + 0.24 * crev
            g = g * (1.0 - crev) + 0.36 * crev
            b = b * (1.0 - crev) + 0.14 * crev

    # 2. Right rain-cap fire scorch (X=+1.1..+2.2) + adjacent olive rain-cap moss streak (X=+2.1..+2.85)
    if role in ("plank", "timber", "log") and z > 3.68:
        dx_s = (x - 1.62) / 0.68
        dz_s = (z - 4.02) / 0.34
        soot = _clamp01(0.86 * math.exp(-(dx_s * dx_s + dz_s * dz_s)) * n_smoke)
        r = r * (1.0 - soot) + 0.022 * soot
        g = g * (1.0 - soot) + 0.020 * soot
        b = b * (1.0 - soot) + 0.018 * soot

        dx_m = (x - 2.38) / 0.55
        dz_m = (z - 3.96) / 0.28
        cap_m = _clamp01(0.55 * math.exp(-(dx_m * dx_m + dz_m * dz_m)) * n_smoke)
        r = r * (1.0 - cap_m) + 0.26 * cap_m
        g = g * (1.0 - cap_m) + 0.42 * cap_m
        b = b * (1.0 - cap_m) + 0.14 * cap_m

    # 3. Subtle dark weather smudge on front center-right lintel (matches ref/front.png)
    if role == "log" and 3.40 <= z <= 3.85 and y < PORTAL_Y:
        dx_l = (x - 0.62) / 0.48
        sm = _clamp01(0.32 * math.exp(-(dx_l * dx_l)) * n_smoke)
        r *= (1.0 - sm)
        g *= (1.0 - sm)
        b *= (1.0 - sm)

    # 4. Gentle cool-neutral lift on gate wing pickets so black forged-iron straps pop even in shade
    #    (NO fixed Y grid hash -> shared_materials per-island tone colors each of the 9 pickets seamlessly!)
    if role == "plank" and y > PORTAL_Y + 0.15 and z < 2.15:
        r = min(1.0, r * 1.12)
        g = min(1.0, g * 1.11)
        b = min(1.0, b * 1.09)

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
        asset_prefix="FG",
        seed=761,
        ao_samples=64,
        ao_dist=1.4,
        ao_floor_z=0.0,
        ground_damp=None,
        weather_fn=gate_weather,
        tint_overrides={
            "log": "#c6bfb3",
            "log_end": "#cdc7ba",
            "plank": "#dcd9d2",
            "timber": "#c6c0b4",
            "char_wood": "#3c3734",
            "iron": "#686a6e",
            "stone": "#dad8d0",
        },
        relief_overrides={"stone": 0.70},
        ao_floor=0.62,
    )

    export_glb(baked_obj, GLB_OUT, sc, vertex_color="ACTIVE")
    rep = glb_report(GLB_OUT)
    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    blend_out = os.path.join(OUT_DIR, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    r_3q = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"), az=-35, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT)
    r_back = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"), az=145, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT)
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
    print("RESULT_GATE_R2", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
