# Build, verify, render, and export the complete 8-model Byliny mountain conifer forest kit:
#   1. spruce_tall_01     — approved hero spruce (~11.6 m)
#   2. spruce_tall_02     — ancient wide-skirted asymmetric spruce (~12.8 m)
#   3. spruce_mid_01      — dense full-skirted mid spruce (~8.6 m)
#   4. spruce_young_01    — compact cliff-edge young spruce (~5.4 m)
#   5. pine_tall_01       — tall Slavic Scots pine with cinnamon upper bark (~13.0 m)
#   6. pine_gnarled_01    — crooked wind-bent cliff Scots pine (~9.4 m)
#   7. conifer_sapling_01 — bushy cliff-rim conifer sapling/scrub (~2.55 m)
#   8. spruce_snag_01     — leaning weathered half-dead northern spruce snag (~9.2 m)
#
# Exports clean GLBs (ACTIVE COLOR_0, <= 8 images per GLB, lowest_gltf_y == 0.0, zero extensions)
# into `work/kit/` and renders per-model 3/4 + 55-deg game views plus a full 8-tree lineup sheet.
#
# Run:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/environment/forest/build_forest_kit.py

import json
import math
import os
import shutil
import sys
import bpy
from mathutils import Euler, Vector

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\forest"
if ASSET not in sys.path:
    sys.path.insert(0, ASSET)

import dims
import conifer_gen

OUT_DIR = os.path.join(ASSET, "work", "kit")
GAME_MODELS_DIR = r"c:\projects\kuznya-mirov\games\byliny\models"


def _kit_recipes():
    return [
        (
            "spruce_tall_01",
            lambda col: conifer_gen.build_spruce(
                "spruce_tall_01", col,
                seed=101, height=11.6, base_radius=2.75, trunk_r=0.23,
                crown_start=0.14, lean=0.028, whorl_step=(0.44, 0.62),
                density=1.05, asymmetry=0.22, snag_stubs=6,
                bark_tint="#8a7d70", bough_tint="#ffffff", card_scale=1.0,
            ),
        ),
        (
            "spruce_tall_02",
            lambda col: conifer_gen.build_spruce(
                "spruce_tall_02", col,
                seed=202, height=12.8, base_radius=3.15, trunk_r=0.27,
                crown_start=0.17, lean=0.042, whorl_step=(0.46, 0.66),
                density=1.00, asymmetry=0.30, snag_stubs=8,
                bark_tint="#7c7064", bough_tint="#eaf2e8", card_scale=1.04,
            ),
        ),
        (
            "spruce_mid_01",
            lambda col: conifer_gen.build_spruce(
                "spruce_mid_01", col,
                seed=303, height=8.6, base_radius=2.45, trunk_r=0.19,
                crown_start=0.11, lean=0.032, whorl_step=(0.38, 0.52),
                density=1.05, asymmetry=0.24, snag_stubs=4,
                bark_tint="#8d8072", bough_tint="#f6f9ec", card_scale=0.88,
            ),
        ),
        (
            "spruce_young_01",
            lambda col: conifer_gen.build_spruce(
                "spruce_young_01", col,
                seed=404, height=5.4, base_radius=1.75, trunk_r=0.13,
                crown_start=0.09, lean=0.045, whorl_step=(0.30, 0.42),
                density=1.04, asymmetry=0.26, snag_stubs=2,
                bark_tint="#86786b", bough_tint="#f2f8e4", card_scale=0.72,
            ),
        ),
        (
            "pine_tall_01",
            lambda col: conifer_gen.build_pine(
                "pine_tall_01", col,
                seed=505, height=13.0, base_radius=3.35, trunk_r=0.26,
                crown_start=0.56, lean=0.048, wobble=0.035, gnarled=False,
                low_bark_tint="#7c6e62", high_bark_tint="#d98d5c", bough_tint="#d4e2ca",
            ),
        ),
        (
            "pine_gnarled_01",
            lambda col: conifer_gen.build_pine(
                "pine_gnarled_01", col,
                seed=606, height=9.4, base_radius=2.85, trunk_r=0.22,
                crown_start=0.46, lean=0.11, wobble=0.055, gnarled=True,
                low_bark_tint="#76695e", high_bark_tint="#cf8456", bough_tint="#ccd9c3",
            ),
        ),
        (
            "conifer_sapling_01",
            lambda col: conifer_gen.build_sapling(
                "conifer_sapling_01", col,
                seed=707, height=2.55, base_radius=1.35,
            ),
        ),
        (
            "spruce_snag_01",
            lambda col: conifer_gen.build_spruce_snag(
                "spruce_snag_01", col,
                seed=808, height=9.2, base_radius=2.15,
            ),
        ),
    ]


def _build_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(GAME_MODELS_DIR, exist_ok=True)

    sc = bpy.data.scenes.new(dims.SCENE)
    bpy.context.window.scene = sc

    kit_col = coll(sc, "KIT")
    clear(kit_col)

    manifest = {}
    built_objs = []
    wired_mats = set()

    for name, builder in _kit_recipes():
        # Clear previous objects temporarily hidden so each export is isolated & pristine
        for prev in built_objs:
            prev.hide_viewport = True
            prev.hide_render = True

        obj, mats = builder(kit_col)
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        b = bounds([obj.name])

        glb_out = os.path.join(OUT_DIR, f"{name}.glb")
        export_glb(obj, glb_out, sc, vertex_color="ACTIVE")
        rep = glb_report(glb_out)

        # Gate assertions (never export broken assets!)
        if rep["images"] > 8:
            raise RuntimeError(f"{name}: image count {rep['images']} > 8 (byliny_game.rs limit)")
        if rep["extensions"]:
            raise RuntimeError(f"{name}: unsupported glTF extensions {rep['extensions']}")
        if abs(rep["lowest_gltf_y"]) > 0.01:
            raise RuntimeError(f"{name}: lowest_gltf_y={rep['lowest_gltf_y']} != 0")

        shutil.copy2(glb_out, os.path.join(GAME_MODELS_DIR, f"{name}.glb"))

        # Wire COLOR_0 preview Multiply AFTER GLB export for accurate EEVEE beauty renders
        fresh_mats = [m for m in mats if m.name not in wired_mats]
        if fresh_mats:
            conifer_gen.wire_vertex_color_preview(fresh_mats, layer_name="occlusion")
            for m in fresh_mats:
                wired_mats.add(m.name)

        # Render individual 3/4 and 55-deg game previews for every non-sample tree
        r_3q = os.path.join(OUT_DIR, f"{name}_3q.png")
        r_game = os.path.join(OUT_DIR, f"{name}_game.png")
        beauty(sc, [obj.name], r_3q, az=-30, el=22, px=(800, 880), lens=50, samples=12, light=dims.LIGHT)
        beauty(sc, [obj.name], r_game, az=0, el=55, px=(800, 800), lens=0, samples=12, light=dims.LIGHT)

        size_kb = round(os.path.getsize(glb_out) / 1024.0, 1)
        spec = dims.KIT_SPECS[name]
        manifest[name] = {
            "label": spec["label"],
            "tris": tris,
            "budget_tris": spec["budget_tris"],
            "size": [round(v, 3) for v in b["size"]],
            "min_z": round(b["min"][2], 4),
            "sway": spec["sway"],
            "glb": glb_out,
            "images": rep["images"],
            "primitives": rep["primitives"],
            "size_kb": size_kb,
            "renders": {"3q": r_3q, "game": r_game},
        }
        print(f"BUILT {name}: {tris} tris, size={manifest[name]['size']}, images={rep['images']}, {size_kb} KB")
        built_objs.append(obj)

    # Full 8-model family lineup render (3/4 and 55 deg game camera)
    lineup_x = -24.5
    lineup_names = []
    for obj in built_objs:
        obj.hide_viewport = False
        obj.hide_render = False
        w = max(2.6, obj.dimensions.x)
        obj.location = Vector((lineup_x + w * 0.5, 0.0, 0.0))
        lineup_x += w + 1.4
        lineup_names.append(obj.name)

    lineup_3q = os.path.join(OUT_DIR, "kit_lineup_3q.png")
    lineup_game = os.path.join(OUT_DIR, "kit_lineup_game.png")
    beauty(sc, lineup_names, lineup_3q, az=-18, el=22, px=(1600, 720), lens=50, samples=16, light=dims.LIGHT)
    beauty(sc, lineup_names, lineup_game, az=0, el=55, px=(1600, 760), lens=0, samples=16, light=dims.LIGHT)

    blend_path = os.path.join(OUT_DIR, "Byliny_Mountain_Forest_kit.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print("KIT_MANIFEST:", manifest_path)


if __name__ == "__main__":
    _build_all()
