# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_fern_cluster_01`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_fern_cluster_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RFN_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_fern_cluster_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.39,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.490,
    "sat": 1.02,
    "val": 1.05,
    "leaf_rough": (0.56, 0.75),
    "rim_rough": 0.82,
    "vein_bump": 0.66,
    "undul_bump": 0.22,
    
    "normal_strength": 0.64,
    "sss_weight": 0.16,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
