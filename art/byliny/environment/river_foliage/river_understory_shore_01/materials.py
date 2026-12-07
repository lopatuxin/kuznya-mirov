# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_understory_shore_01`.
import os
import bpy
import numpy as np

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

_orig_fm_build_botanical_aux_image = _fm_build_botanical_aux_image


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.46, name="_fm_leaf_aux"):
    """Erase trapped un-matted white background streaks & pinpoint moss-crevice specks in memory
    (zero white flowers exist in `foliage_understory_shore`), bleed adjacent foliage RGB outward
    so zero grey/white fringe survives mipmapping, repack `src_img` in memory for both draft and
    Colab GPU baking, then build standard botanical aux channels."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4).copy()
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]

    v_grid = (np.arange(h, dtype=np.float32) + 0.5) / h
    u_grid = (np.arange(w, dtype=np.float32) + 0.5) / w
    uu, vv = np.meshgrid(u_grid, v_grid)

    ch_min = srgb.min(axis=-1)
    ch_sat = srgb.max(axis=-1) - ch_min

    # 1. Trapped white background streaks (BR overhanging grass) & pinpoint moss-crevice specks (TL/TR/BL)
    speck_core = (alpha >= 0.12) & (ch_min > 0.46) & (ch_sat < 0.24)
    # 2. Pale/grey detached dust noise hanging under the bottom-left moss base of BR
    br_dust = (alpha >= 0.12) & (uu > 0.50) & (uu < 0.74) & (vv < 0.22) & (ch_min > 0.32) & (ch_sat < 0.20)
    seed_mask = speck_core | br_dust

    if seed_mask.any():
        # 3. 1-px bright neutral fringe around erased trapped white/grey pockets
        speck_near = _fm_box_blur(seed_mask.astype(np.float32), 1) > 0.05
        speck = seed_mask | (speck_near & (alpha >= 0.12) & (ch_min > 0.36) & (ch_sat < 0.26))

        valid_fol = (alpha >= 0.55) & (~speck)
        srgb_clean = fm_dilate_rgb(srgb, valid_fol, passes=16)
        srgb = np.where(speck[..., None], srgb_clean, srgb)
        alpha = np.where(speck, 0.0, alpha)

        rgba[..., :3] = np.clip(srgb, 0.0, 1.0)
        rgba[..., 3] = np.clip(alpha, 0.0, 1.0)
        src_img.pixels.foreach_set(rgba.ravel())
        src_img.update()
        src_img.pack()

    return _orig_fm_build_botanical_aux_image(src_img, alpha_cutoff=alpha_cutoff, name=name)


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_understory_shore_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RUS_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_understory_shore_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.46,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.482,
    "sat": 0.96,
    "val": 0.96,
    "leaf_rough": (0.58, 0.78),
    "rim_rough": 0.84,
    "vein_bump": 0.62,
    "undul_bump": 0.22,
    "normal_strength": 0.56,
    "sss_weight": 0.14,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
