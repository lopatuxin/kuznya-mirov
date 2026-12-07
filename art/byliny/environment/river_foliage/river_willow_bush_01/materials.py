# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_willow_bush_01`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_willow_bush_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RWB_foliage",
    "stems_obj": "RWB_stems",
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": f"{SCENE}_bark",
    "leaf_prefix": "river_willow_bush_01_leaf",
    "bark_prefix": "river_willow_bush_01_bark",
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.42,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.491,
    "sat": 1.06,
    "val": 0.96,
    "leaf_rough": (0.58, 0.76),
    "rim_rough": 0.84,
    "vein_bump": 0.64,
    "undul_bump": 0.24,
    "bark_color": "#7a6852",
    "bark_moss": "#4b612f",
    "bark_scale": 0.34,
    "bark_seed": 21,
    "normal_strength": 0.65,
    "sss_weight": 0.16,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
