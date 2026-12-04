# Surface & export the Byliny raided merchant wagon ("Заросший тракт") in background Blender:
#   blender.exe --background --factory-startup "work/calib.blend" --python surface_and_export.py

import bpy
import json
import math
import os
import sys

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "wagon")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r7")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "merchant_wagon.glb")


def wagon_weather(co, n, role, raw_ao, r, g, b):
    """Wagon-specific weathering:
    - Clean, calm, bone-dry weathered hemp tarpaulin with subtle sewn 3-panel seams,
      sun-warmed hoop crests vs gently shaded mid-bay troughs, smooth dusty lower hem,
      subtly darkened tear border, and deep interior shade (ZERO noisy blotches or ripples!).
    - Gentle road dust on lower wheel rims."""
    if co.z < 0.34 and role in ("timber", "iron"):
        t = max(0.0, min(1.0, (0.34 - co.z) / 0.32))
        nv = 0.65 + 0.35 * max(0.0, min(1.0, shared_materials.fbm2(co.x * 2.5, co.y * 2.5, 521) * 0.5 + 0.5))
        mud = 0.32 * (t ** 1.4) * nv
        r = r * (1.0 - mud) + 0.50 * mud
        g = g * (1.0 - mud) + 0.44 * mud
        b = b * (1.0 - mud) + 0.34 * mud

    if role == "canvas":
        inward = -(n.x * co.x + n.z * (co.z - 1.55))
        if inward > 0.12:
            sh = 0.36
            r, g, b = r * sh, g * sh * 0.95, b * sh * 0.88
        else:
            # 1. Very subtle tone difference across the 3 sewn canvas strips + clean stitched seam line over Hoops 2 & 3
            if co.y < HOOP_YS[1]:
                pm = 0.99
            elif co.y < HOOP_YS[2]:
                pm = 1.02
            else:
                pm = 0.97
            r, g, b = r * pm, g * pm, b * pm

            d_seam = min(abs(co.y - HOOP_YS[1]), abs(co.y - HOOP_YS[2]))
            if d_seam < 0.028:
                sm = (1.0 - d_seam / 0.028) ** 1.6
                r *= (1.0 - 0.11 * sm)
                g *= (1.0 - 0.12 * sm)
                b *= (1.0 - 0.14 * sm)

            # 2. Smooth structural drapery shading: gently brighter hoop crests, slightly deeper sagging bays
            d_hoop = min(abs(co.y - hy) for hy in HOOP_YS)
            bay_shade = 0.10 * min(1.0, d_hoop / 0.44)
            crown_lift = 0.05 * max(0.0, min(1.0, (co.z - 2.02) / 0.32)) * (1.0 - min(1.0, d_hoop / 0.36))
            r *= (1.0 + crown_lift)
            g *= (1.0 + crown_lift * 0.95)
            b *= (1.0 + crown_lift * 0.88)

            # 3. Smooth gradual lower-hem road dust & subtle frayed tear border (ZERO random blotchy noise!)
            hem_t = max(0.0, min(1.0, (1.48 - co.z) / 0.26))
            tear_d = math.hypot(co.y - 1.35, co.z - 1.92) if co.x > 0.35 else 9.0
            tear_edge = max(0.0, 1.0 - tear_d / 0.36) ** 2.0 * 0.22
            front_hem = max(0.0, min(1.0, (1.42 - co.z) / 0.18)) if co.y < -0.45 else 0.0

            grime = min(0.32, 0.16 * (hem_t ** 1.3) + bay_shade + tear_edge + 0.10 * front_hem)
            r = r * (1.0 - grime) + 0.46 * grime
            g = g * (1.0 - grime) + 0.38 * grime
            b = b * (1.0 - grime) + 0.28 * grime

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
        asset_prefix="BW",
        seed=509,
        ao_samples=64,
        ao_dist=1.0,
        ao_floor_z=0.0,
        ground_damp={"z_full": 0.02, "z_none": 0.28, "dark": 0.12, "moss": 0.02},
        weather_fn=wagon_weather,
        tint_overrides={"canvas": "#e6d8be", "plank": "#e4e0d8", "timber": "#9d9991", "iron": "#aba9a6", "rope": "#c4baa6"},
        preserve_uv_roles=("rope",),
        uv_in_meters=True,
        arch_uv_axis=(1.20, 0.78),
        ao_floor=0.66,
        cloth_ao_floor=0.44,
    )

    export_glb(baked_obj, GLB_OUT, sc, vertex_color="ACTIVE")
    rep = glb_report(GLB_OUT)

    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    blend_out = os.path.join(OUT_DIR, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    # Beauty renders under exact Byliny game lighting
    r_3q = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"),
        az=40, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_back = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"),
        az=-145, el=25, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_game = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_game.png"),
        az=35, el=55, px=(1280, 800), lens=0, samples=16, light=LIGHT,
    )
    r_side = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_side.png"),
        az=90, el=6, px=(1280, 640), lens=0, samples=16, light=LIGHT,
    )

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
        cam.data.clip_start = 0.02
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

    r_cu1 = close_shot("closeup_tear_rope.png", (0.72, 1.20, 1.62), az_deg=75, el_deg=18, dist=1.9)
    r_cu2 = close_shot("closeup_wheel_tailgate.png", (0.45, 2.25, 0.88), az_deg=142, el_deg=18, dist=2.2)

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
            "closeup_tear_rope": r_cu1,
            "closeup_wheel_tailgate": r_cu2,
        },
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out_summary, f, indent=2, ensure_ascii=False)
    print("RESULT", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
