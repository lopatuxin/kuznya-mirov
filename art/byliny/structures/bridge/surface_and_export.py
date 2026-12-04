# Surface & export the Byliny wooden road bridge ("Заросший тракт") in background Blender:
#   blender.exe --background --factory-startup "work/calib.blend" --python surface_and_export.py
#
# Uses shared tiled PBR library maps (Wood033, Wood086, TreeEnd005, Metal025 -> ~550..5000 texels/m
# up close, deduplicated across all Byliny buildings by `importer/`) + 64-sample Cycles AO, per-piece
# tone spread, worn earthy wagon tracks along the roadway, and damp mossy waterline on piers/cribs
# baked into COLOR_0 (`occlusion`). Exports `games/byliny/models/wooden_bridge.glb`.

import bpy
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "bridge")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r2")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "wooden_bridge.glb")


def bridge_weather(co, n, role, raw_ao, r, g, b):
    """Bridge-specific weathering: worn dusty-earth wagon wheel ruts along the deck roadway
    and subtle shade under the overhanging deck."""
    # Gentle shade on piers & stringers directly beneath the overhanging deck (Z < Z_DECK_BOT)
    if co.z < Z_DECK_BOT - 0.01 and abs(co.x) < 4.5:
        under_t = max(0.0, min(1.0, (co.z - 1.20) / (Z_DECK_BOT - 1.20)))
        sh = 1.0 - 0.10 * under_t
        r, g, b = r * sh, g * sh, b * sh

    # Worn earthy mud & wheel tracks on upward deck planks (requires subdivided interior plank verts!)
    if role == "plank" and co.z > Z_DECK_BOT + 0.06 and n.z > 0.70 and abs(co.x) < 3.65:
        rut_l = math.exp(-((co.x + 1.18) / 0.58) ** 2)
        rut_r = math.exp(-((co.x - 1.18) / 0.58) ** 2)
        mid_wear = 0.40 * math.exp(-(co.x / 1.75) ** 2)
        end_dust = 0.38 * max(0.0, (abs(co.y) - 5.2) / 2.8)
        n_var = 0.70 + 0.30 * max(0.0, min(1.0, shared_materials.fbm2(co.x * 0.85, co.y * 0.40, 311) * 0.5 + 0.5))
        dirt = min(0.72, (0.64 * max(rut_l, rut_r) + 0.24 * mid_wear + end_dust) * n_var)
        # Warm dark-earth mud/dust blend along wheel ruts (matching games/byliny/materials/road/color.jpg)
        mud_r, mud_g, mud_b = 0.56, 0.44, 0.30
        r = r * (1.0 - 0.52 * dirt) + mud_r * (0.52 * dirt)
        g = g * (1.0 - 0.55 * dirt) + mud_g * (0.55 * dirt)
        b = b * (1.0 - 0.62 * dirt) + mud_b * (0.62 * dirt)

    return r, g, b


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)

    sc = bpy.data.scenes[SCENE]
    bpy.context.window.scene = sc

    # Rebuild all 4 parts cleanly inside this background copy
    for pid in PARTS:
        build_part(sc, ASSET, pid)

    names = model_names(sc)
    surf_col = coll(sc, "BAKED")
    clear(surf_col)
    baked_obj = export_copy(objs_of(names), f"{SCENE}_baked", surf_col)

    # Hide part masters AND ref collection so Cycles AO and renders see ONLY the surfaced copy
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
        asset_prefix="BB",
        seed=407,
        ao_samples=64,
        ao_dist=1.5,
        ao_floor_z=0.0,
        # Clear olive-green moss on piling/crib feet (Z 0.0..0.62 m) + subtle game waterline band (Z ~1.38 m)
        ground_damp={"z_full": 0.08, "z_none": 0.68, "waterline_z": 1.38, "dark": 0.14, "moss": 0.62},
        weather_fn=bridge_weather,
    )

    # Export GLB with ACTIVE vertex color BEFORE adding Blender viewport preview Multiply!
    export_glb(baked_obj, GLB_OUT, sc, vertex_color="ACTIVE")
    rep = glb_report(GLB_OUT)

    # Wire VC preview Multiply so EEVEE & live Blender show exact in-game COLOR_0 weathering
    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    # Save surfaced blend for live Blender `show_baked` & reviewer
    blend_out = os.path.join(OUT_DIR, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    # Beauty renders under exact Byliny game lighting
    r_3q = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"),
        az=-32, el=30, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_back = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"),
        az=148, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_game = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_game.png"),
        az=0, el=55, px=(1280, 800), lens=0, samples=16, light=LIGHT,
    )
    r_side = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_side.png"),
        az=90, el=12, px=(1280, 600), lens=0, samples=16, light=LIGHT,
    )

    # Close-up beauty shots (deck/curb/iron straps/post & mossy pier/log-crib/stringers) under exact LIGHT
    def close_shot(fname, target, az_deg, el_deg, dist):
        from mathutils import Vector
        sun_az = math.radians(LIGHT["sun_az"])
        sun_el = math.radians(LIGHT["sun_el"])
        sd = Vector((math.cos(sun_el) * math.sin(sun_az), -math.cos(sun_el) * math.cos(sun_az), math.sin(sun_el)))
        ld = bpy.data.lights.new("_cu_sun", 'SUN')
        ld.energy = LIGHT["sun"] * 3.14159
        ld.color = shared_materials.hex_lin(LIGHT["sun_color"])
        sun_o = bpy.data.objects.new("_cu_sun", ld)
        sun_o.rotation_euler = (-sd).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(sun_o)

        w_old = sc.world
        w = bpy.data.worlds.new("_cu_world")
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background") or next(n for n in w.node_tree.nodes if n.bl_idname == "ShaderNodeBackground")
        bg.inputs[0].default_value = (*shared_materials.hex_lin(LIGHT["sky_color"]), 1.0)
        bg.inputs[1].default_value = LIGHT["sky"] * 1.1
        sc.world = w

        cam = _camera(sc, "BM_CU_CAM")
        cam.data.type = 'PERSP'
        cam.data.lens = 55
        cam.data.clip_start = 0.05
        cam.data.clip_end = 100.0
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        t = Vector(target)
        pos = t + Vector((
            dist * math.cos(el) * math.sin(az),
            -dist * math.cos(el) * math.cos(az),
            dist * math.sin(el),
        ))
        cam.location = pos
        cam.rotation_euler = (t - pos).to_track_quat('-Z', 'Y').to_euler()

        prev_cam = sc.camera
        prev_eng = sc.render.engine
        sc.camera = cam
        sc.render.engine = 'BLENDER_EEVEE'
        sc.eevee.taa_render_samples = 16
        sc.eevee.use_raytracing = False
        sc.eevee.shadow_resolution_scale = 0.5
        sc.render.resolution_x, sc.render.resolution_y = 960, 720
        sc.render.filepath = os.path.join(OUT_DIR, fname)
        bpy.ops.render.render(write_still=True, scene=sc.name)

        sc.camera = prev_cam
        sc.render.engine = prev_eng
        sc.world = w_old
        bpy.data.objects.remove(sun_o, do_unlink=True)
        bpy.data.lights.remove(ld)
        bpy.data.worlds.remove(w)
        return sc.render.filepath

    r_cu1 = close_shot("closeup_deck_rail.png", (3.65, -3.06, 2.48), az_deg=-42, el_deg=26, dist=3.2)
    r_cu2 = close_shot("closeup_pier_abut.png", (-2.90, -4.60, 1.30), az_deg=-38, el_deg=14, dist=5.4)
    r_cu3 = close_shot("closeup_end_brace.png", (3.95, -6.70, 2.55), az_deg=-48, el_deg=22, dist=2.8)

    out_summary = {
        "glb": GLB_OUT,
        "blend": blend_out,
        "stats": stats,
        "glb_report": rep,
        "renders": {
            "beauty_3q": r_3q,
            "beauty_back": r_back,
            "beauty_game": r_game,
            "beauty_side": r_side,
            "closeup_deck_rail": r_cu1,
            "closeup_pier_abut": r_cu2,
            "closeup_end_brace": r_cu3,
        },
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out_summary, f, indent=2, ensure_ascii=False)
    print("RESULT", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
