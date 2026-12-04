# Surface & export one Byliny cargo prop (barrel, crate, or sack) in background Blender:
#   blender.exe --background --factory-startup "<prop>/work/calib.blend" --python surface_cargo_prop.py -- <prop>

import bpy
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
import shared_materials

PROP_CFG = {
    "barrel": {
        "prefix": "BO",
        "glb": "oak_barrel.glb",
        "seed": 601,
        "damp": {"z_full": 0.03, "z_none": 0.25, "dark": 0.22, "moss": 0.58},
    },
    "crate": {
        "prefix": "BC",
        "glb": "wooden_crate.glb",
        "seed": 607,
        "damp": {"z_full": 0.02, "z_none": 0.20, "dark": 0.16, "moss": 0.10},
    },
    "sack": {
        "prefix": "BS",
        "glb": "burlap_sack.glb",
        "seed": 613,
        "damp": {"z_full": 0.02, "z_none": 0.22, "dark": 0.20, "moss": 0.06},
    },
}


def prop_weather(prop_name):
    def _fn(co, n, role, raw_ao, r, g, b):
        if prop_name == "sack" and role in ("canvas", "burlap"):
            # Deeply shade the inner flared mouth cavity (Z > 0.70 m, inward-facing normals or throat core)
            radial_dot = n.x * co.x + n.y * co.y
            r_xy = math.hypot(co.x, co.y)
            if co.z > 0.705 and (radial_dot < -0.01 or r_xy < 0.085):
                depth_t = max(0.0, min(1.0, (co.z - 0.71) / 0.20))
                cav_sh = 0.22 + 0.30 * (depth_t ** 1.2)
                return r * cav_sh, g * cav_sh * 0.95, b * cav_sh * 0.88
            # Clean intentional gradients ONLY (zero mottled noise blotches!):
            # subtle darkened lip hem, smooth lower grounded floor dust, gentle warm belly lift
            rim_wear = max(0.0, min(1.0, (co.z - 0.860) / 0.055)) * 0.09
            lower_dust = max(0.0, min(1.0, (0.26 - co.z) / 0.24)) ** 1.35 * 0.22
            belly_lift = math.exp(-((co.z - 0.42) / 0.18) ** 2) * 0.06
            gr = min(0.30, lower_dust + rim_wear)
            r = (r * (1.0 + belly_lift)) * (1.0 - gr) + 0.40 * gr
            g = (g * (1.0 + belly_lift * 0.95)) * (1.0 - gr) + 0.33 * gr
            b = (b * (1.0 + belly_lift * 0.86)) * (1.0 - gr) + 0.22 * gr
            return r, g, b
        if prop_name == "barrel" and role == "plank" and co.z < 0.30:
            # Distinct olive-green damp woodland moss patina matching cargo_sheet_v1.jpg lower staves
            t = max(0.0, min(1.0, (0.29 - co.z) / 0.24))
            t = t * t * (3.0 - 2.0 * t)
            nv = 0.45 + 0.55 * max(0.0, min(1.0, shared_materials.fbm2(co.x * 7.0, co.y * 7.0 + co.z * 3.5, 907) * 0.65 + 0.52))
            m = min(0.82, 0.78 * t * nv)
            return r * (1.0 - m) + 0.20 * m, g * (1.0 - m) + 0.30 * m, b * (1.0 - m) + 0.10 * m
        return r, g, b
    return _fn


def main():
    argv = sys.argv
    prop = argv[argv.index("--") + 1] if "--" in argv else "barrel"
    cfg = PROP_CFG[prop]
    asset = os.path.join(STRUCT_DIR, "cargo_props", prop)
    load_dims(asset)

    out_dir = os.path.join(asset, "work", "mat", "r5" if prop == "sack" else "r3")
    os.makedirs(out_dir, exist_ok=True)
    glb_out = os.path.join(shared_materials.REPO, "games", "byliny", "models", cfg["glb"])
    os.makedirs(os.path.dirname(glb_out), exist_ok=True)

    sc = bpy.data.scenes[SCENE]
    bpy.context.window.scene = sc

    for pid in PARTS:
        build_part(sc, asset, pid)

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
        asset_prefix=cfg["prefix"],
        seed=cfg["seed"],
        ao_samples=64,
        ao_dist=0.65,
        ao_floor_z=0.0,
        ground_damp=cfg["damp"],
        weather_fn=prop_weather(prop),
        tint_overrides={"burlap": "#dfcda8"} if prop == "sack" else None,
        preserve_uv_roles=("canvas", "burlap", "rope") if prop == "sack" else (),
        uv_in_meters=(prop == "sack"),
        cloth_ao_floor=0.44,
    )

    export_glb(baked_obj, glb_out, sc, vertex_color="ACTIVE")
    rep = glb_report(glb_out)

    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    blend_out = os.path.join(out_dir, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    r_front = beauty(
        sc, [baked_obj.name], os.path.join(out_dir, "beauty_front.png"),
        az=0, el=4, px=(800, 800), lens=0, samples=16, light=LIGHT,
    )
    r_3q = beauty(
        sc, [baked_obj.name], os.path.join(out_dir, "beauty_3q.png"),
        az=-35, el=34, px=(800, 800), lens=45, samples=16, light=LIGHT,
    )
    r_back = beauty(
        sc, [baked_obj.name], os.path.join(out_dir, "beauty_back.png"),
        az=145, el=30, px=(800, 800), lens=45, samples=16, light=LIGHT,
    )
    r_game = beauty(
        sc, [baked_obj.name], os.path.join(out_dir, "beauty_game.png"),
        az=0, el=55, px=(800, 800), lens=0, samples=16, light=LIGHT,
    )

    summary = {
        "prop": prop,
        "glb": glb_out,
        "blend": blend_out,
        "stats": stats,
        "glb_report": rep,
        "renders": {
            "beauty_front": r_front,
            "beauty_3q": r_3q,
            "beauty_back": r_back,
            "beauty_game": r_game,
        },
    }
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("RESULT", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
