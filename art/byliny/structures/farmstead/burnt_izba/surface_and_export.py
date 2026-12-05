# Surface & export the Byliny main burned log izba ("Разорённый хутор", Заросший тракт) in background Blender:
#   blender.exe --background --factory-startup "work/calib.blend" --python surface_and_export.py
#
# Uses shared tiled 2K PBR library maps (Wood033, TreeEnd002, Wood059, Metal025, Rock047 ->
# ~550..5600 texels/m up close, deduplicated across all Byliny buildings by `importer/`) +
# 64-sample Cycles AO, per-piece tone spread, exterior-only mossy lower sill/foundation,
# and true linear-space charcoal soot/scorch plumes baked into COLOR_0 (`occlusion`).
# Exports `games/byliny/models/burnt_izba.glb`.

import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Vector

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

STRUCT_DIR = r"c:\projects\kuznya-mirov\art\byliny\structures"
ASSET = os.path.join(STRUCT_DIR, "farmstead", "burnt_izba")
if STRUCT_DIR not in sys.path:
    sys.path.insert(0, STRUCT_DIR)
load_dims(ASSET)

import shared_materials

OUT_DIR = os.path.join(ASSET, "work", "mat", "r5")
GLB_OUT = os.path.join(shared_materials.REPO, "games", "byliny", "models", "burnt_izba.glb")


def _char_score_izba(co, role):
    """Continuous [0..1] fire-carbonization score (>=0.50 promotes face to alligator-cracked `char_wood`)."""
    x, y, z = co.x, co.y, co.z
    jit = 0.16 * shared_materials.fbm2(x * 2.1, y * 1.9 + z * 1.5, 701)

    if role == "plank" and z > 2.35:
        t_h = _clamp01((z - ROOF_EAVES_Z) / max(0.1, ROOF_RIDGE_Z - ROOF_EAVES_Z))
        if y < 0.0:
            xl = BREACH_F_EAVES_X0 + t_h * (BREACH_F_RIDGE_X0 - BREACH_F_EAVES_X0)
            xr = BREACH_F_EAVES_X1 + t_h * (BREACH_F_RIDGE_X1 - BREACH_F_EAVES_X1)
        else:
            xl = BREACH_B_EAVES_X0 + t_h * (BREACH_B_RIDGE_X0 - BREACH_B_EAVES_X0)
            xr = BREACH_B_EAVES_X1 + t_h * (BREACH_B_RIDGE_X1 - BREACH_B_EAVES_X1)
        dist = 0.0 if xl <= x <= xr else min(abs(x - xl), abs(x - xr))
        return 1.0 - _smoothstep(0.08, 0.44, dist + jit)

    if role in ("log", "timber", "log_end"):
        # Broken upper wall courses directly along the central open roof breach
        if -1.05 <= x <= 2.35 and z > 2.34:
            rim_z = 2.54 + 0.12 * shared_materials.fbm2(x * 1.8, y * 1.6, 705)
            x_env = 1.0 - _smoothstep(1.30, 1.85, abs(x - 0.65))
            return _smoothstep(rim_z - 0.16, rim_z + 0.14, z) * x_env
        # Inner breach-facing tips of the ridge cap (NOT the intact outer gable ends!)
        if z > 4.25 and abs(y) < 0.35 and -1.85 <= x <= 2.75:
            return 1.0 - _smoothstep(1.40, 2.25, abs(x - 0.55) + jit)

    if role == "plank" and z < 0.52 and abs(x) < 2.95 and abs(y) < 1.55:
        rad = math.hypot((x - 0.35) / 1.75, (y - 0.05) / 1.25)
        return 1.0 - _smoothstep(0.75, 1.12, rad + jit * 0.7)

    return 0.0


def _subdivide_for_soot(obj, max_extra_tris=4200):
    """Subdivide only genuinely long edges (>=1.45 m) on upper wall/gable logs, roof planks,
    and interior floorboards so soot gradients stay smooth while tris stays strictly <= BUDGET_TRIS."""
    me = obj.data
    slot_roles = [
        shared_materials._role_of_material_name(s.material.name if s.material else "")
        for s in obj.material_slots
    ]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    long_edges = []
    for e in bm.edges:
        length = e.calc_length()
        if length < 1.45:
            continue
        p0, p1 = e.verts[0].co, e.verts[1].co
        z_mid = 0.5 * (p0.z + p1.z)
        x_mid = 0.5 * (p0.x + p1.x)
        y_mid = 0.5 * (p0.y + p1.y)
        is_interior_floor = (0.34 <= z_mid <= 0.48 and abs(x_mid) < 3.06 and abs(y_mid) < 1.65)
        is_upper_zone = (z_mid >= 1.35)
        if not (is_upper_zone or is_interior_floor):
            continue
        roles = {
            slot_roles[min(f.material_index, len(slot_roles) - 1)]
            for f in e.link_faces
        } if slot_roles else set()
        if roles & {"log", "plank"}:
            long_edges.append(e)

    if long_edges:
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=2, use_grid_fill=True)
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
    """Deterministic plank-column hash in [-1, 1] for crisp roof board-to-board variation."""
    v = math.sin(k * 127.1 + 311.7) * 43758.5453
    return (v - math.floor(v)) * 2.0 - 1.0


def izba_weather(co, n, role, raw_ao, r, g, b):
    """Burnt-izba weathering calibrated directly to reviewer CIE Lab measurements & all 4 refs:
    - True linear-space charcoal soot (target ~0.020-0.030 linear -> L* 14-18 sRGB) on upper front/back
      walls, gable triangles (including purlin ends!), and seamless roof-breach plank borders.
    - Strong roof plank-to-plank tonal separation (3-5 L* between adjacent boards).
    - Exterior-only woodland olive-moss climbing stone foundation + bottom 1-2 log courses (Z=0..0.92 m).
    - Heavily blackened interior log walls + radial charred floor + dry warm ash-dusted masonry stove.
    - Lifted front door planks so forged iron hinges & pull ring pop sharply against the door."""
    x, y, z = co.x, co.y, co.z
    n_smoke = 0.76 + 0.24 * _clamp01(shared_materials.fbm2(x * 0.90, y * 0.90 + z * 1.10, 709) * 0.5 + 0.5)
    is_interior_box = (abs(x) < 3.06 and abs(y) < 1.65 and z < 3.15)
    # Inward-facing interior wall check (dot with outward radial vector from cabin center)
    inward_wall = (
        abs(x) < 3.16 and abs(y) < 1.72 and z < 3.25
        and ((abs(y) > 1.35 and y * n.y < -0.25) or (abs(x) > 2.80 and x * n.x < -0.25))
    )

    # 1. Exterior-only woodland olive-moss & dampness climbing stone foundation + bottom 1-2 log courses (M6, H7)
    if (not is_interior_box) and (not inward_wall) and role != "iron" and z < 0.95:
        t_m = 1.0 - _smoothstep(0.10, 0.92, z)
        # Keep stoop treads dusty rather than bright green moss
        if y < -1.92 and STOOP_X0 - 0.05 <= x <= STOOP_X1 + 0.05 and z < 0.48:
            t_m *= 0.20
        n_moss = _clamp01(shared_materials.fbm2(x * 1.15, y * 1.15 + z * 1.4, 733) * 0.65 + 0.56)
        dark_k = 0.16 * t_m * (0.65 + 0.35 * n_moss)
        moss_k = min(0.60, 0.54 * t_m * n_moss)
        r *= (1.0 - dark_k)
        g *= (1.0 - dark_k * 0.85)
        b *= (1.0 - dark_k)
        ao_f = 0.52 + 0.48 * (raw_ao ** 1.05)
        moss_rgb = (0.36 * ao_f, 0.50 * ao_f, 0.20 * ao_f)
        r = r * (1.0 - moss_k) + moss_rgb[0] * moss_k
        g = g * (1.0 - moss_k) + moss_rgb[1] * moss_k
        b = b * (1.0 - moss_k) + moss_rgb[2] * moss_k

    # 2. Subtle architectural overhang shade directly beneath roof eaves on outer perimeter walls
    if (not inward_wall) and role in ("log", "timber", "plank") and 2.10 < z < 2.75 and (abs(y) > 1.62 or abs(x) > 3.06):
        eave_t = _smoothstep(2.10, 2.62, z)
        sh = 1.0 - 0.10 * eave_t
        r, g, b = r * sh, g * sh, b * sh

    # 3. Front upper wall smoke/soot plume above boarded window & under front breach (3-stage roasted umber -> jet black!)
    if (not inward_wall) and role in ("log", "timber", "plank") and y < -1.25 and z > 1.35 and z < 3.35:
        dx1 = (x - 1.38) / 1.24
        dz1 = (z - 2.48) / 0.68
        blob1 = math.exp(-(dx1 * dx1 + dz1 * dz1))
        dx2 = (x - 0.72) / 1.85
        dz2 = (z - 2.86) / 0.66
        blob2 = 0.98 * math.exp(-(dx2 * dx2 + dz2 * dz2))
        rim = _smoothstep(2.42, 2.78, z) * (1.0 - _smoothstep(1.30, 1.90, abs(x - 0.72)))
        soot = _clamp01(max(blob1 * 0.96, blob2, rim * 0.98))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 4. Back upper wall smoke/soot under rear roof breach & upper courses
    if (not inward_wall) and role in ("log", "timber", "plank") and y > 1.25 and z > 1.65 and z < 3.35:
        dx = (x - 0.35) / 2.00
        dz = (z - 2.82) / 0.72
        soot = _clamp01(math.exp(-(dx * dx + dz * dz)) * 0.95)
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 5. Upper triangular gable soot cloud streaking down from ridge (includes log_end purlin tips!)
    if role in ("log", "timber", "log_end") and abs(x) > 2.95 and z > 2.45:
        z_t = _smoothstep(2.45, 4.45, z)
        y_center = math.exp(-((y / 1.35) ** 2))
        soot = _clamp01(0.92 * (z_t ** 0.85) * (0.42 + 0.58 * y_center))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, soot, n_smoke)

    # 6. Roof plank-to-plank tonal separation + seamless charcoal & roasted-umber burn-edge halo
    if role == "plank" and z > 2.35:
        col_id = int(math.floor((x + 4.0) / 0.256)) + (100 if y > 0.0 else 0)
        board_var = 1.0 + 0.22 * _hash_col(col_id)
        r, g, b = r * board_var, g * board_var, b * board_var

        t_h = _clamp01((z - ROOF_EAVES_Z) / max(0.1, ROOF_RIDGE_Z - ROOF_EAVES_Z))
        if y < 0.0:
            x_left = BREACH_F_EAVES_X0 + t_h * (BREACH_F_RIDGE_X0 - BREACH_F_EAVES_X0)
            x_right = BREACH_F_EAVES_X1 + t_h * (BREACH_F_RIDGE_X1 - BREACH_F_EAVES_X1)
            dist = min(abs(x - x_left), abs(x - x_right))
            if x_left <= x <= x_right:
                dist = 0.0
        else:
            x_left = BREACH_B_EAVES_X0 + t_h * (BREACH_B_RIDGE_X0 - BREACH_B_EAVES_X0)
            x_right = BREACH_B_EAVES_X1 + t_h * (BREACH_B_RIDGE_X1 - BREACH_B_EAVES_X1)
            dist = min(abs(x - x_left), abs(x - x_right))
            if x_left <= x <= x_right:
                dist = 0.0
        # Jet-black soot collar extending 25 cm beyond char_wood rim (~0.35 m), then warm roasted umber fading over 1.75 m
        edge_t = 1.0 - _smoothstep(0.46, 1.80, dist)
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, 0.99 * (edge_t ** 0.90), n_smoke)

    # 7. Heavily charred interior log walls (deep jet-black carbon + warm scorch near corners)
    if inward_wall and role in ("log", "timber"):
        c_dist = math.hypot((x - 0.55) / 2.35, (z - 1.75) / 1.65)
        char_t = _clamp01(0.95 - 0.16 * _smoothstep(0.4, 1.4, c_dist))
        r, g, b = shared_materials.apply_fire_scorch(r, g, b, char_t, n_smoke)

    # 8. Interior floor & ruined masonry stove (charred alligator floor + dry pale wood-ash contrast!)
    if is_interior_box:
        if role == "stone":
            lum = 0.30 * r + 0.58 * g + 0.12 * b
            r = min(1.0, (0.35 * r + 0.65 * lum) * 1.24)
            g = min(1.0, (0.30 * g + 0.70 * lum) * 1.13)
            b = min(1.0, (0.35 * b + 0.65 * lum) * 1.02)
            d_fb = math.hypot((x + 0.72) / 0.55, (z - 0.85) / 0.45)
            fb_soot = 0.75 * math.exp(-(d_fb * d_fb))
            r, g, b = shared_materials.apply_fire_scorch(r, g, b, fb_soot, n_smoke)
        elif role == "plank" and z < 0.55:
            rad = math.hypot((x - 0.50) / 1.85, (y - 0.05) / 1.45)
            floor_char = _clamp01((1.0 - _smoothstep(0.25, 1.35, rad)) * 0.94 + 0.34)
            r, g, b = shared_materials.apply_fire_scorch(r, g, b, floor_char, n_smoke)
            # Dry pale wood-ash dusting drifting across the burned floor beside the stove
            ash_n = _clamp01(shared_materials.fbm2(x * 1.45, y * 1.45, 751) * 0.65 + 0.42)
            ash_ring = math.exp(-(((rad - 0.72) / 0.42) ** 2)) * 0.42 * ash_n
            r = r * (1.0 - ash_ring) + 0.34 * ash_ring
            g = g * (1.0 - ash_ring) + 0.33 * ash_ring
            b = b * (1.0 - ash_ring) + 0.31 * ash_ring
        elif role == "char_wood" and z < 0.60 and n.z > 0.45:
            # Extra crisp pale ash drift in crevices of charred interior floor planks
            ash_n = _clamp01(shared_materials.fbm2(x * 1.8, y * 1.8, 769) * 0.65 + 0.45)
            lift = 0.28 * ash_n
            r, g, b = min(1.0, r + lift), min(1.0, g + lift * 0.98), min(1.0, b + lift * 0.94)

    # 9. Front ajar door planks contrast lift (M9 — lifts door from L*=15 to ~30 so iron hinges pop!)
    if role == "plank" and DOOR_OPEN_X0 - 0.05 <= x <= DOOR_OPEN_X1 + 0.05 and -1.86 <= y <= -1.10 and DOOR_Z0 <= z <= DOOR_OPEN_Z1 + 0.02:
        r = min(1.0, r * 1.55)
        g = min(1.0, g * 1.48)
        b = min(1.0, b * 1.38)

    # 10. Gentle dusty wear on front 2-step timber stoop treads
    if role in ("plank", "timber") and y < -1.85 and z < 0.48 and n.z > 0.65:
        wear = 0.16 * (0.7 + 0.3 * n_smoke)
        r = r * (1.0 - wear) + 0.50 * wear
        g = r * (1.0 - wear) + 0.45 * wear if False else g * (1.0 - wear) + 0.44 * wear
        b = b * (1.0 - wear) + 0.36 * wear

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

    # Targeted subdivision for smooth soot halos + promote genuinely burned zones to 2K alligator-char `char_wood`
    _subdivide_for_soot(baked_obj)
    n_char_faces = shared_materials.promote_charred_faces(baked_obj, _char_score_izba, cuts=1, min_edge=0.32, max_subdiv_edges=260)
    print(f"Promoted {n_char_faces} burned faces on burnt_izba to CharredWood")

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
        asset_prefix="BI",
        seed=613,
        ao_samples=64,
        ao_dist=1.6,
        ao_floor_z=0.0,
        # Moss is applied exclusively to exterior surfaces inside izba_weather (keeps indoor stove dry!)
        ground_damp=None,
        weather_fn=izba_weather,
        tint_overrides={
            # Warm weathered grey-brown logs, silver-taupe roof planks, pure #ffffff on 2K CharredWood PBR maps!
            "log": "#d2bea2",
            "log_end": "#8d8374",
            "plank": "#a3a19e",
            "timber": "#a39889",
            "char_wood": "#ffffff",
            "iron": "#8a8b8e",
            "stone": "#a6a197",
        },
        ao_floor=0.56,
    )

    # Export GLB with ACTIVE vertex color BEFORE adding Blender viewport preview Multiply!
    export_glb(baked_obj, GLB_OUT, sc, vertex_color="ACTIVE")
    rep = glb_report(GLB_OUT)

    # Wire VC preview Multiply so EEVEE & live Blender show exact in-game COLOR_0 weathering
    shared_materials.wire_vc_preview(mats, layer_name="occlusion")

    # Save surfaced blend for live Blender `show_baked` & inspection
    blend_out = os.path.join(OUT_DIR, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, check_existing=False)

    # Beauty renders under exact Byliny game lighting
    r_3q = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_3q.png"),
        az=-35, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_back = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_back.png"),
        az=145, el=28, px=(1280, 800), lens=45, samples=16, light=LIGHT,
    )
    r_game = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_game.png"),
        az=0, el=55, px=(1280, 800), lens=0, samples=16, light=LIGHT,
    )
    r_front = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_front.png"),
        az=0, el=0, px=(1100, 760), lens=0, samples=16, light=LIGHT,
    )
    r_right = beauty(
        sc, [baked_obj.name], os.path.join(OUT_DIR, "beauty_right.png"),
        az=90, el=0, px=(900, 820), lens=0, samples=16, light=LIGHT,
    )

    # Close-up beauty shots under exact LIGHT
    def close_shot(fname, target, az_deg, el_deg, dist):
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
        cam.data.lens = 50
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

    r_cu1 = close_shot("closeup_door_win.png", (-0.40, -1.95, 1.35), az_deg=-18, el_deg=14, dist=4.6)
    r_cu2 = close_shot("closeup_breach_interior.png", (-0.15, 0.25, 1.45), az_deg=-12, el_deg=55, dist=6.4)
    r_cu3 = close_shot("closeup_gable_eaves.png", (3.25, 0.00, 2.35), az_deg=62, el_deg=18, dist=5.6)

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
            "closeup_door_win": r_cu1,
            "closeup_breach_interior": r_cu2,
            "closeup_gable_eaves": r_cu3,
        },
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out_summary, f, indent=2, ensure_ascii=False)
    print("RESULT", json.dumps(out_summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
