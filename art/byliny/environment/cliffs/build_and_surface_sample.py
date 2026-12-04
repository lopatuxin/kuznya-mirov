# One-command reproducible builder + gate check + surface_v5 exporter for the showcase sample cliff.
import json
import os
import sys
import bpy

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(BM + "/bm.py", encoding="utf-8").read())

ASSET = r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs"
if ASSET not in sys.path:
    sys.path.insert(0, ASSET)

import dims
import rock_gen

sc = scene_for(dims.SCENE)
bpy.context.window.scene = sc

exec(open(os.path.join(ASSET, "sample_cliff.py"), encoding="utf-8").read())
res = build_sample(sc)

gate = check_all(res["objects"], budget_tris=35000, ground=True, floating=True)
print("GATE_RESULT:", json.dumps({
    "count": res["count"],
    "bounds": res["bounds"],
    "passed": gate["passed"],
    "fail": gate["fail"],
    "warn": gate["warn"],
    "tris_total": gate["tris_total"],
    "floating": gate["floating"],
    "coplanar": gate["coplanar"],
    "below": gate["below"],
}, ensure_ascii=False))

calib_path = os.path.join(ASSET, "work", "sample", "calib_crag.blend")
os.makedirs(os.path.dirname(calib_path), exist_ok=True)
save_scene_copy(sc, calib_path)

import surface_sample
surface_sample.run_surface()
