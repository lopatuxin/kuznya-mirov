# Build & verify the showcase hero spruce (`spruce_tall_01`) for Byliny ("Заросший тракт"):
#   - Builds `spruce_tall_01` (~11.6 m tall) via `conifer_gen.build_spruce`
#   - Checks bounds & GLB structure (`glb_report`), exports `work/sample/spruce_tall_01.glb`
#   - Wires COLOR_0 preview Multiply so EEVEE matches engine/shaders/scene3d.wgsl 1:1
#   - Renders standalone close-up 3/4, game-camera 55 deg ortho, back 3/4, and side views
#   - Also imports the approved `cliff_corner_01` surfaced blend and places 3 varied hero spruces
#     directly on its mossy upper plateau to render a true game-camera diorama (`diorama_game.png`
#     and `diorama_3q.png`) checking scale, color harmony, root sinking and cast shadows!
#
# Run:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/byliny/environment/forest/sample_spruce.py

import json
import math
import os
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

CLIFF_BLEND = r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs\work\sample\surface_v8\Byliny_Cliff_Sample_surfaced.blend"
OUT_DIR = os.path.join(ASSET, "work", "sample", "spruce_v3")


def _build_and_render():
    os.makedirs(OUT_DIR, exist_ok=True)
    sc = bpy.data.scenes.new(dims.SCENE)
    bpy.context.window.scene = sc

    col = coll(sc, "MODEL")
    clear(col)

    obj, mats = conifer_gen.build_spruce(
        "spruce_tall_01",
        col,
        seed=101,
        height=11.6,
        base_radius=2.75,
        trunk_r=0.23,
        crown_start=0.14,
        lean=0.028,
        whorl_step=(0.44, 0.62),
        density=1.05,
        asymmetry=0.22,
        snag_stubs=6,
    )

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    b = bounds([obj.name])

    # Export GLB with ACTIVE vertex colors BEFORE wiring Blender preview Multiply node!
    glb_path = os.path.join(OUT_DIR, "spruce_tall_01.glb")
    export_glb(obj, glb_path, sc, vertex_color="ACTIVE")
    rep = glb_report(glb_path)

    # Now wire COLOR_0 Multiply into Blender materials so EEVEE matches engine 1:1
    conifer_gen.wire_vertex_color_preview(mats, layer_name="occlusion")

    blend_path = os.path.join(OUT_DIR, "spruce_tall_01_sample.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

    renders = {}
    renders["game_55"] = beauty(
        sc, [obj.name], os.path.join(OUT_DIR, "beauty_game.png"),
        az=0, el=55, px=(1000, 1000), lens=0, samples=16, light=dims.LIGHT,
    )
    renders["front_3q"] = beauty(
        sc, [obj.name], os.path.join(OUT_DIR, "beauty_3q.png"),
        az=-32, el=20, px=(1000, 1080), lens=50, samples=16, light=dims.LIGHT,
    )
    renders["closeup_boughs"] = beauty(
        sc, [obj.name], os.path.join(OUT_DIR, "beauty_side.png"),
        az=60, el=12, px=(960, 1080), lens=55, samples=16, light=dims.LIGHT,
    )
    renders["back_3q"] = beauty(
        sc, [obj.name], os.path.join(OUT_DIR, "beauty_back.png"),
        az=145, el=28, px=(960, 1020), lens=50, samples=16, light=dims.LIGHT,
    )

    # Diorama: append the approved cliff_corner_01 and perch 3 hero spruces on its mossy plateau
    if os.path.exists(CLIFF_BLEND):
        d_col = coll(sc, "DIORAMA")
        clear(d_col)
        with bpy.data.libraries.load(CLIFF_BLEND, link=False) as (data_from, data_to):
            data_to.objects = [n for n in data_from.objects if "surfaced" in n.lower()]
        cliff_objs = []
        for co in data_to.objects:
            if co is not None:
                d_col.objects.link(co)
                co.hide_viewport = False
                co.hide_render = False
                cliff_objs.append(co)

        # Place 3 instances of spruce_tall_01 (varied yaw & scale) sunk ~0.65 m into the mossy cliff top
        placements = [
            ("d_spruce_l", (-2.6, 1.5, 5.35), 25.0, 0.96),
            ("d_spruce_c", ( 0.4, 2.3, 5.45), 148.0, 1.06),
            ("d_spruce_r", ( 2.9, 1.4, 5.20), 262.0, 0.84),
        ]
        dio_names = [co.name for co in cliff_objs]
        for pname, loc, yaw_deg, sc_val in placements:
            inst = bpy.data.objects.new(pname, obj.data)
            inst.location = Vector(loc)
            inst.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
            inst.scale = Vector((sc_val, sc_val, sc_val))
            d_col.objects.link(inst)
            dio_names.append(inst.name)

        obj.hide_render = True
        renders["diorama_game"] = beauty(
            sc, dio_names, os.path.join(OUT_DIR, "diorama_game.png"),
            az=0, el=55, px=(1200, 1040), lens=0, samples=16, light=dims.LIGHT,
        )
        renders["diorama_3q"] = beauty(
            sc, dio_names, os.path.join(OUT_DIR, "diorama_3q.png"),
            az=-28, el=30, px=(1200, 1000), lens=50, samples=16, light=dims.LIGHT,
        )
        obj.hide_render = False

    summary = {
        "asset": "spruce_tall_01",
        "tris": tris,
        "bounds": b,
        "glb": glb_path,
        "glb_report": rep,
        "renders": renders,
    }
    with open(os.path.join(OUT_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("SAMPLE_RESULT:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    _build_and_render()
