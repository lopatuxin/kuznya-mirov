# Build, verify, render, and export all 11 Byliny river flora & river detail models into
# `games/byliny/models/` inside dedicated scene `Byliny_River_Flora` (never touching any other
# open scene in live Blender!).
#
# Assets:
#   Botanical flora (7):
#     1. river_cattails_01      - tall cattail & river reed clump
#     2. river_sedge_01         - arching bank-edge sedge & rush tussock
#     3. river_fern_cluster_01  - shaded damp woodland riverbank fern rosette
#     4. river_lily_pads_01     - floating water-lily pads & yellow Slavic water-lilies
#     5. river_willow_bush_01   - arching riverbank willow shrub (ивняк)
#     6. river_willow_tree_01   - leaning weeping riverbank willow tree (прибрежная ива)
#     7. river_birch_01         - white-barked Slavic autumn birch (белоствольная берёза)
#   River detail props (4, Cycles-baked multi-layer Color/Normal/ORM):
#     8. river_driftwood_log_01 - fallen mossy driftwood log (~3.9 m)
#     9. river_snag_roots_01    - weathered uprooted river snag / roots (~2.2 m)
#    10. river_pebble_cluster_01- wet shoreline granite cobble cluster (~1.75 m)
#    11. river_ford_post_01     - rustic pair of leaning oak ford-marker posts bound with rope

import importlib
import json
import os
import shutil
import sys
import bpy

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\river_flora"
FOREST = r"c:\projects\kuznya-mirov\art\byliny\environment\forest"
for p in (ASSET, FOREST):
    if p not in sys.path:
        sys.path.insert(0, p)

import dims
import conifer_gen
import river_flora_gen
import river_props_gen

importlib.reload(dims)
importlib.reload(river_flora_gen)
importlib.reload(river_props_gen)

OUT_DIR = os.path.join(ASSET, "work", "kit")
GAME_MODELS_DIR = r"c:\projects\kuznya-mirov\games\byliny\models"


def _recipes():
    return [
        ("river_cattails_01", True, lambda col: river_flora_gen.build_cattails("river_cattails_01", col)),
        ("river_sedge_01", True, lambda col: river_flora_gen.build_sedge("river_sedge_01", col)),
        ("river_fern_cluster_01", True, lambda col: river_flora_gen.build_river_fern("river_fern_cluster_01", col)),
        ("river_lily_pads_01", True, lambda col: river_flora_gen.build_lily_pads("river_lily_pads_01", col)),
        ("river_willow_bush_01", True, lambda col: river_flora_gen.build_willow_bush("river_willow_bush_01", col)),
        ("river_willow_tree_01", True, lambda col: river_flora_gen.build_willow_tree("river_willow_tree_01", col)),
        ("river_birch_01", True, lambda col: river_flora_gen.build_river_birch("river_birch_01", col)),
        ("river_driftwood_log_01", False, lambda col: river_props_gen.build_driftwood_log("river_driftwood_log_01", col)),
        ("river_snag_roots_01", False, lambda col: river_props_gen.build_snag_roots("river_snag_roots_01", col)),
        ("river_pebble_cluster_01", False, lambda col: river_props_gen.build_pebble_cluster("river_pebble_cluster_01", col)),
        ("river_ford_post_01", False, lambda col: river_props_gen.build_ford_post("river_ford_post_01", col)),
    ]


def build_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(GAME_MODELS_DIR, exist_ok=True)

    prev_scene = bpy.context.window.scene if bpy.context.window else None

    # Rebuild ONLY our dedicated scene `Byliny_River_Flora`, never touching any other scene!
    if dims.SCENE in bpy.data.scenes:
        old_sc = bpy.data.scenes[dims.SCENE]
        if bpy.context.window and bpy.context.window.scene == old_sc:
            other = [s for s in bpy.data.scenes if s != old_sc]
            if other:
                bpy.context.window.scene = other[0]
        bpy.data.scenes.remove(old_sc)

    sc = bpy.data.scenes.new(dims.SCENE)
    if bpy.context.window:
        bpy.context.window.scene = sc

    manifest = {}
    built_objs = []
    for name, has_vcol, fn in _recipes():
        col = bpy.data.collections.new(f"Col_{name}")
        sc.collection.children.link(col)
        obj = fn(col)

        glb_work = os.path.join(OUT_DIR, f"{name}.glb")
        glb_game = os.path.join(GAME_MODELS_DIR, f"{name}.glb")
        export_glb(obj, glb_work, sc, vertex_color=("ACTIVE" if has_vcol else "NONE"))
        shutil.copy2(glb_work, glb_game)
        rep = glb_report(glb_game)

        if has_vcol:
            conifer_gen.wire_vertex_color_preview(list(obj.data.materials), layer_name="occlusion")

        r_3q = beauty(sc, [obj.name], os.path.join(OUT_DIR, f"{name}_3q.png"), az=-35, el=24, px=(680, 600), lens=45, samples=16, light=dims.LIGHT)
        r_game = beauty(sc, [obj.name], os.path.join(OUT_DIR, f"{name}_game.png"), az=0, el=55, px=(680, 600), lens=0, samples=16, light=dims.LIGHT)

        b = bounds([obj.name])
        manifest[name] = {
            "glb": glb_game,
            "size": [round(s, 3) for s in b["size"]],
            "min": [round(v, 3) for v in b["min"]],
            "max": [round(v, 3) for v in b["max"]],
            "tris": rep["tris"],
            "images": rep["images"],
            "lowest_gltf_y": round(rep["lowest_gltf_y"], 4),
            "renders": {"3q": r_3q, "game": r_game},
        }
        print(f"BUILT {name}: size={manifest[name]['size']} tris={rep['tris']} images={rep['images']} lowY={rep['lowest_gltf_y']:.4f}")
        obj.hide_viewport = True
        obj.hide_render = True
        built_objs.append((name, obj, b["size"]))

    # Arrange a clean lineup sheet of all 11 models (two rows: small/props front, trees/bush back)
    # Row 1 (ground flora & river props): cattails, sedge, fern, lilies, pebble, ford_post, snag, driftwood
    # Row 2 (shrub & trees): willow_bush, willow_tree, birch
    row1 = ["river_cattails_01", "river_sedge_01", "river_fern_cluster_01", "river_lily_pads_01",
            "river_pebble_cluster_01", "river_ford_post_01", "river_snag_roots_01", "river_driftwood_log_01"]
    row2 = ["river_willow_bush_01", "river_willow_tree_01", "river_birch_01"]
    obj_map = {n: (o, sz) for n, o, sz in built_objs}

    x = -9.5
    names_r1 = []
    for n in row1:
        o, sz = obj_map[n]
        o.hide_viewport = False
        o.hide_render = False
        o.location = (x + sz[0] * 0.5, 0.0, 0.0)
        x += max(1.6, sz[0]) + 0.9
        names_r1.append(o.name)

    r1_game = beauty(sc, names_r1, os.path.join(OUT_DIR, "lineup_ground_props_game.png"), az=0, el=55, px=(1600, 720), lens=0, samples=16, light=dims.LIGHT)
    r1_3q = beauty(sc, names_r1, os.path.join(OUT_DIR, "lineup_ground_props_3q.png"), az=-24, el=26, px=(1600, 720), lens=45, samples=16, light=dims.LIGHT)

    for n in row1:
        o, _ = obj_map[n]
        o.hide_viewport = True
        o.hide_render = True

    x = -7.0
    names_r2 = []
    for n in row2:
        o, sz = obj_map[n]
        o.hide_viewport = False
        o.hide_render = False
        o.location = (x + sz[0] * 0.5, 0.0, 0.0)
        x += max(2.8, sz[0]) + 1.4
        names_r2.append(o.name)

    r2_game = beauty(sc, names_r2, os.path.join(OUT_DIR, "lineup_trees_game.png"), az=0, el=55, px=(1600, 800), lens=0, samples=16, light=dims.LIGHT)
    r2_3q = beauty(sc, names_r2, os.path.join(OUT_DIR, "lineup_trees_3q.png"), az=-24, el=24, px=(1600, 800), lens=45, samples=16, light=dims.LIGHT)

    # Restore all models to visible lineup in our scene (in case owner opens Byliny_River_Flora)
    for n in row1:
        o, _ = obj_map[n]
        o.hide_viewport = False
        o.hide_render = False
        o.location.y = 6.0

    # Restore previous active scene if it still exists
    if bpy.context.window and prev_scene and prev_scene.name in bpy.data.scenes:
        bpy.context.window.scene = prev_scene

    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return {
        "count": len(manifest),
        "manifest": manifest,
        "sheets": {
            "ground_props_game": r1_game,
            "ground_props_3q": r1_3q,
            "trees_game": r2_game,
            "trees_3q": r2_3q,
        },
    }


def rebuild_subset(names):
    """Rebuild only a subset of models in live Blender (fast!) and refresh manifest.json across all 11 GLBs."""
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(GAME_MODELS_DIR, exist_ok=True)
    prev_scene = bpy.context.window.scene if bpy.context.window else None

    sc = bpy.data.scenes.get(dims.SCENE) or bpy.data.scenes.new(dims.SCENE)
    if bpy.context.window:
        bpy.context.window.scene = sc

    recipe_map = {n: (hv, fn) for n, hv, fn in _recipes()}
    updated = {}
    for name in names:
        has_vcol, fn = recipe_map[name]
        # Remove old collection/object for this asset only
        col_name = f"Col_{name}"
        if col_name in bpy.data.collections:
            old_col = bpy.data.collections[col_name]
            for o in list(old_col.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(old_col)
        col = bpy.data.collections.new(col_name)
        sc.collection.children.link(col)
        obj = fn(col)

        glb_work = os.path.join(OUT_DIR, f"{name}.glb")
        glb_game = os.path.join(GAME_MODELS_DIR, f"{name}.glb")
        export_glb(obj, glb_work, sc, vertex_color=("ACTIVE" if has_vcol else "NONE"))
        shutil.copy2(glb_work, glb_game)
        rep = glb_report(glb_game)
        if has_vcol:
            conifer_gen.wire_vertex_color_preview(list(obj.data.materials), layer_name="occlusion")

        # Hide all other objects during single-model render
        for o in sc.objects:
            if o != obj and o.type == "MESH":
                o.hide_render = True
        obj.hide_viewport = False
        obj.hide_render = False
        r_3q = beauty(sc, [obj.name], os.path.join(OUT_DIR, f"{name}_3q.png"), az=-35, el=24, px=(680, 600), lens=45, samples=16, light=dims.LIGHT)
        r_game = beauty(sc, [obj.name], os.path.join(OUT_DIR, f"{name}_game.png"), az=0, el=55, px=(680, 600), lens=0, samples=16, light=dims.LIGHT)
        updated[name] = {
            "tris": rep["tris"],
            "images": rep["images"],
            "size_blender": rep["size_blender"],
            "lowest_gltf_y": rep["lowest_gltf_y"],
            "renders": {"3q": r_3q, "game": r_game},
        }
        print(f"REBUILT {name}: size={rep['size_blender']} tris={rep['tris']} images={rep['images']} lowY={rep['lowest_gltf_y']}")

    # Refresh complete manifest.json directly from all 11 exported GLBs in games/byliny/models/
    manifest = {}
    for name, _, _ in _recipes():
        glb_game = os.path.join(GAME_MODELS_DIR, f"{name}.glb")
        rep = glb_report(glb_game)
        manifest[name] = {
            "glb": glb_game,
            "size": rep["size_blender"],
            "tris": rep["tris"],
            "images": rep["images"],
            "lowest_gltf_y": rep["lowest_gltf_y"],
            "materials": rep["materials"],
            "extensions": rep["extensions"],
        }
    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    if bpy.context.window and prev_scene and prev_scene.name in bpy.data.scenes:
        bpy.context.window.scene = prev_scene

    return {"updated": updated, "manifest_count": len(manifest), "manifest": manifest}


if __name__ == "__main__":
    build_all()
