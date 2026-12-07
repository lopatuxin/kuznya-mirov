# Local zero-Cycles finalizer for all 12 Byliny river foliage assets after Colab GPU baking.
#
# Usage:
#   blender --background --factory-startup --python art/byliny/environment/river_foliage/run_finalize.py -- all
#   blender --background --factory-startup --python art/byliny/environment/river_foliage/run_finalize.py -- bush_rowan_01,bush_autumn_01
#
# For each asset:
#   1. Opens `work/mat/r1/<SCENE>_colab_ready.blend` (preserving exact Colab-baked stem UVs!)
#   2. Runs `materials.py` with `BM_BAKE_MODE=finalize` (ZERO local Cycles baking)
#   3. Writes `work/mat/r1/result.json` + pure `<asset_id>.glb` + EEVEE beauty/game renders
#   4. Copies verified `<asset_id>.glb` into `games/byliny/models/` when `--install` is passed
#   5. Updates `art/byliny/environment/river_foliage/manifest.json` with exact measured GLB sizes.

import json
import os
import shutil
import sys
import bpy

BM = r"c:\projects\kuznya-mirov\.agents\plugins\blender-modeling\scripts"
exec(open(os.path.join(BM, "bm.py"), encoding="utf-8").read())

ROOT = r"c:\projects\kuznya-mirov\art\byliny\environment\river_foliage"
GAME_MODELS = r"c:\projects\kuznya-mirov\games\byliny\models"
MANIFEST_PATH = os.path.join(ROOT, "manifest.json")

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
do_install = "--install" in argv
pos_args = [a for a in argv if not a.startswith("--")]
ids = pos_args[0].split(",") if pos_args and pos_args[0] != "all" else ALL_IDS

os.environ["BM_BAKE_MODE"] = "finalize"

manifest = {}
if os.path.exists(MANIFEST_PATH):
    try:
        manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    except Exception:
        manifest = {}

# Also record approved bush_hazel_01 dimensions if present
hazel_audit = r"c:\projects\kuznya-mirov\art\byliny\environment\bush_hazel\work\final\review\baked_audit.json"
if os.path.exists(hazel_audit):
    ha = json.load(open(hazel_audit, encoding="utf-8"))
    hr = ha.get("glb_report", ha)
    manifest["bush_hazel_01"] = {
        "glb": os.path.join(GAME_MODELS, "bush_hazel_01.glb"),
        "size": hr.get("size_blender") or hr.get("size"),
        "tris": hr.get("tris"),
        "images": hr.get("images"),
        "lowest_gltf_y": hr.get("lowest_gltf_y"),
    }

summary = {}
for aid in ids:
    asset_dir = os.path.join(ROOT, aid)
    out_dir = os.path.join(asset_dir, "work", "mat", "r1")
    job_path = os.path.join(out_dir, "colab_bake_job.json")
    if not os.path.exists(job_path):
        raise FileNotFoundError(f"Missing {job_path} — run prepare first")
    job = json.load(open(job_path, encoding="utf-8"))
    ready_blend = os.path.join(out_dir, job["blend"])
    if not os.path.exists(ready_blend):
        raise FileNotFoundError(f"Missing {ready_blend}")

    bpy.ops.wm.open_mainfile(filepath=ready_blend)
    ASSET = asset_dir
    OUT = out_dir
    load_dims(ASSET)
    sc = bpy.data.scenes[SCENE]
    bpy.context.window.scene = sc
    names = model_names(sc)

    mat_script = os.path.join(ASSET, "materials.py")
    if "_mat_path" in globals():
        del globals()["_mat_path"]
    result = None
    exec(compile(open(mat_script, encoding="utf-8").read(), mat_script, "exec"), globals())

    res_path = os.path.join(OUT, "result.json")
    with open(res_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)

    audit = result.get("glb_audit") or {}
    size_b = audit.get("size_blender") or audit.get("size")
    summary[aid] = {
        "passed": result.get("passed"),
        "fail": result.get("fail", []),
        "size": size_b,
        "tris": audit.get("tris"),
        "images": audit.get("images"),
        "file_mb": audit.get("file_mb"),
        "vram_bc_mb": audit.get("vram_bc_mb"),
        "lowest_gltf_y": audit.get("lowest_gltf_y"),
    }
    print(f"FINALIZED {aid}: {json.dumps(summary[aid])}")

    if result.get("passed") and audit:
        glb_src = result["glb"]
        glb_dst = os.path.join(GAME_MODELS, os.path.basename(glb_src))
        if do_install:
            shutil.copy2(glb_src, glb_dst)
        manifest[aid] = {
            "glb": glb_dst,
            "size": size_b,
            "tris": audit.get("tris"),
            "images": audit.get("images"),
            "lowest_gltf_y": audit.get("lowest_gltf_y"),
            "materials": audit.get("materials_detail"),
            "file_mb": audit.get("file_mb"),
            "vram_bc_mb": audit.get("vram_bc_mb"),
        }

with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
    json.dump(manifest, fh, indent=2)

print("FINALIZE_SUMMARY " + json.dumps(summary))
