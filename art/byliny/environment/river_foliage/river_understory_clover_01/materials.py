# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_understory_clover_01`.
import os
import bpy
import numpy as np

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

_orig_fm_build_botanical_aux_image = _fm_build_botanical_aux_image


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.46, name="_fm_leaf_aux"):
    """In-memory trapped-white-background cleanup + RGB dilation + `src_img.pack()` before
    standard botanical aux channels (proven `river_lily_pads_01/materials.py` pattern):
      - BL/BR/TL: erases trapped white background specks & 1-px bright neutral fringe in tight
        petiole/leaflet/serration gaps while preserving silvery-sage clover leaf chevrons.
      - TR (`sunlit_gold`): protects warm peach-cream wildflowers (`R > G + 0.01` & `R - B > 0.08`)
        while erasing trapped neutral-white background holes & 1-px bright neutral fringe."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4).copy()
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]

    v_grid = (np.arange(h, dtype=np.float32) + 0.5) / h
    u_grid = (np.arange(w, dtype=np.float32) + 0.5) / w
    uu, vv = np.meshgrid(u_grid, v_grid)
    in_tr = (uu > 0.50) & (vv > 0.50)
    in_other = ~in_tr

    ch_min = srgb.min(axis=-1)
    ch_sat = srgb.max(axis=-1) - ch_min

    # BL / BR: trapped white background specks (ch_min > 0.60, ch_sat < 0.20)
    # TL (`mid_green` white clover): ch_min > 0.68 protects bright silvery leaflet chevrons (~0.62)
    #   from interior pinholes while still catching 100% of trapped white background pockets (>= 0.72)
    in_tl = (uu <= 0.50) & (vv > 0.50)
    in_bl_br = vv <= 0.50
    core_other = (
        (in_bl_br & (alpha >= 0.12) & (ch_min > 0.60) & (ch_sat < 0.20))
        | (in_tl & (alpha >= 0.12) & (ch_min > 0.68) & (ch_sat < 0.20))
    )
    near_other = _fm_box_blur(core_other.astype(np.float32), 1) > 0.05
    speck_other = core_other | (near_other & in_other & (alpha >= 0.12) & (ch_min > 0.44) & (ch_sat < 0.22))

    # TR (`sunlit_gold`): protect warm peach-cream wildflowers (R > G + 0.01 & R - B > 0.08),
    # erase trapped neutral/green-tinted white background pockets & 1-px fringe
    is_warm_flower = ((srgb[..., 0] - srgb[..., 1]) > 0.01) & ((srgb[..., 0] - srgb[..., 2]) > 0.08)
    core_tr = in_tr & (~is_warm_flower) & (alpha >= 0.12) & (ch_min > 0.60) & (ch_sat < 0.20)
    near_tr = _fm_box_blur(core_tr.astype(np.float32), 1) > 0.05
    speck_tr = core_tr | (near_tr & in_tr & (~is_warm_flower) & (alpha >= 0.12) & (ch_min > 0.44) & (ch_sat < 0.20))

    speck = speck_other | speck_tr
    if speck.any():
        valid_leaf = (alpha >= 0.55) & (~speck)
        srgb_clean = fm_dilate_rgb(srgb, valid_leaf, passes=16)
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
    "glb_name": "river_understory_clover_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RUC_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_understory_clover_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.46,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.482,
    "sat": 0.98,
    "val": 0.76,
    "leaf_rough": (0.64, 0.80),
    "rim_rough": 0.86,
    "vein_bump": 0.62,
    "undul_bump": 0.22,
    
    "normal_strength": 0.56,
    "sss_weight": 0.14,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
