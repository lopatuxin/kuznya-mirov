# Build calibrated `work/calib.blend` (Phase 1+2 setup + blockout) for all 12 river foliage assets.
import json
import os
import sys
import bpy

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(os.path.join(BM, "bm.py"), encoding="utf-8").read())

ROOT = r"c:\projects\kuznya-mirov\art\byliny\environment\river_foliage"
ALL_IDS = [
    "river_willow_bush_01",
    "bush_rowan_01",
    "bush_autumn_01",
    "river_cattails_01",
    "river_sedge_01",
    "river_fern_cluster_01",
    "grass_tuft_autumn",
    "weed_clump_tall",
    "river_lily_pads_01",
    "river_understory_grass_01",
    "river_understory_clover_01",
    "river_understory_shore_01",
]

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
stage = argv[0] if argv else "blockout"
ids = argv[1].split(",") if len(argv) > 1 and argv[1] != "all" else ALL_IDS

summary = {}
for aid in ids:
    master = os.path.join(ROOT, aid, f"{aid}.py")
    exec(open(master, encoding="utf-8").read())
    res = build(stage)
    summary[aid] = {
        "scene": SCENE,
        "passed": res.get("passed"),
        "size": res.get("size"),
        "tris": res.get("mesh", {}).get("tris"),
        "fail": res.get("fail", []),
        "calib": os.path.exists(os.path.join(ROOT, aid, "work", "calib.blend")),
    }
    print(f"BUILT[{stage}] {aid}: {json.dumps(summary[aid])}")

print("SUMMARY_JSON " + json.dumps(summary))
