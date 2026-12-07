# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_understory_grass_01`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_understory_grass_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RUG_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_understory_grass_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.44,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.496,
    "sat": 0.94,
    "val": 0.98,
    "leaf_rough": (0.68, 0.84),
    "rim_rough": 0.90,
    "vein_bump": 0.52,
    "undul_bump": 0.18,
    
    "normal_strength": 0.48,
    "sss_weight": 0.14,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
