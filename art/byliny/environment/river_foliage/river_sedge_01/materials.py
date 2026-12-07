# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_sedge_01`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_sedge_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RSG_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_sedge_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.40,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.492,
    "sat": 0.99,
    "val": 1.08,
    "leaf_rough": (0.58, 0.76),
    "rim_rough": 0.84,
    "vein_bump": 0.62,
    "undul_bump": 0.22,
    
    "normal_strength": 0.62,
    "sss_weight": 0.15,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
