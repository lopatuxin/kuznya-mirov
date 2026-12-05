# Surface & export the Byliny farmstead modular pole fence ("Разорённый хутор", Заросший тракт) — Round 2 calibrated.

import bpy
import bmesh
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "farmstead", "fence")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r2")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "farmstead_fence.glb")


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _smoothstep(e0, e1, x):
    t = _clamp01((x - e0) / max(1e-5, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def fence_weather(co, n, role, raw_ao, r, g, b):
    x, y, z = co.x, co.y, co.z

    # 1. Lush woodland olive-green moss strictly on ALL THREE WOODEN POSTS (Z=0.0..0.44 m),
    #    ZERO moss or planar Y seam on fieldstones!
    if role == "log" and z < 0.48 and y > -0.072:
        t_m = 1.0 - _smoothstep(0.06, 0.44, z)
        n_moss = 0.62 + 0.38 * _clamp01(shared_materials.fbm2(x * 2.1, y * 2.1 + z * 2.6, 1103) * 0.55 + 0.52)
        moss_k = min(0.84, 0.80 * t_m * n_moss)
        ao_f = 0.56 + 0.44 * (raw_ao ** 1.0)
        moss_rgb = (0.25 * ao_f, 0.47 * ao_f, 0.11 * ao_f)
        r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
        g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
        b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k

    # 2. Clean light-cool grey field cobbles (no planar seam, neutralize Rock047 olive lichen)
    if role == "stone":
        lum = 0.30 * r + 0.58 * g + 0.12 * b
        r = min(1.0, (0.30 * r + 0.70 * lum) * 1.18)
        g = min(1.0, (0.30 * g + 0.70 * lum) * 1.17)
        b = min(1.0, (0.35 * b + 0.65 * lum) * 1.14)

    # 3. Clear rail-to-rail and post-to-rail tonal separation so fence reads crisply at game distance
    if role == "log":
        if y <= -0.072:
            # 3 horizontal rails: bottom slightly darker, middle slightly lighter, top medium
            if z < 0.58:
                mul = 0.90
            elif z < 0.92:
                mul = 1.10
            else:
                mul = 0.98
            r, g, b = min(1.0, r * mul), min(1.0, g * mul), min(1.0, b * mul)
        elif z >= 0.48:
            # Slight deterministic post-to-post tonal spread
            if x < -0.5:
                mul = 0.92
            elif x > 0.5:
                mul = 0.95
            else:
                mul = 1.04
            r, g, b = min(1.0, r * mul), min(1.0, g * mul), min(1.0, b * mul)

    # 4. Sunlit weathered post tops (Z > 1.38) & medium-wood peg faces
    if role == "log_end" and z > 1.36:
        r = min(1.0, r * 1.15)
        g = min(1.0, g * 1.14)
        b = min(1.0, b * 1.10)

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
        asset_prefix="FF",
        seed=809,
        ao_samples=64,
        ao_dist=0.9,
        ao_floor_z=0.0,
        ground_damp=None,
        weather_fn=fence_weather,
        preserve_uv_roles=("rope",),
        uv_in_meters=True,
        tint_overrides={
            "log": "#cdc5b7",
            "log_end": "#ded7c8",
            "plank": "#ccc4b6",
            "timber": "#bcb4a6",
            "rope": "#cfc4b0",
            "stone": "#dedcd4",
        },
        relief_overrides={"stone": 0.50},
        ao_floor=0.64,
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
    r_left = beauty(sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_left.png"), az=-90, el=0, px=(900, 820), lens=0, samples=16, light=LIGHT)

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
            "beauty_left": r_left,
        },
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out_summary, f, indent=2, ensure_ascii=False)
    print("RESULT_FENCE_R2", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
