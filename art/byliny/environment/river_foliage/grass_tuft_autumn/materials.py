# Layered Blender PBR materials & 3-stage Colab GPU bake config for `grass_tuft_autumn`.
import os
import bpy
import numpy as np

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.38, name="_fm_leaf_aux"):
    """Custom early-autumn meadow grass botanical helper channels + in-memory atlas cleanup:
      - Erases trapped white background crevices fused between blades across all 4 tiles while
        preserving warm golden wheat plumes (`R - B > 0.18`), dilates clean blade RGB 16 passes,
        and repacks `src_img` in memory so both draft and Colab GPU bakes have 0 trapped specks.
      - Trims the painted flat green oval turf-pad at the bottom of the TL `mid_green` tile so
        only clean vertical grass stems emerge at the base.
      R = fine grass-blade rim mask
      G = soft tuft micro-AO (0.78..1.0; keeps lower olive base lush instead of charcoal!)
      B = longitudinal blade rib & seed-plume relief height
      A = golden wheat-plume mask (0 on olive blades, 1 on upper dry wheat seed heads)."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4).copy()
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]

    v_grid = (np.arange(h, dtype=np.float32) + 0.5) / h
    u_grid = (np.arange(w, dtype=np.float32) + 0.5) / w
    uu, vv = np.meshgrid(u_grid, v_grid)

    # 0a. Erase trapped neutral/frosty white background crevices across all 4 quadrants
    #     while keeping warm golden wheat plumes (`(R - B) > 0.18` & `ch_min < 0.80`) intact.
    ch_min = srgb.min(axis=-1)
    ch_sat = srgb.max(axis=-1) - ch_min
    r_minus_b = srgb[..., 0] - srgb[..., 2]
    warm_wheat_floret = (r_minus_b > 0.18) & (ch_min < 0.80)

    speck_core = (alpha >= 0.12) & (ch_min > 0.48) & (ch_sat < 0.22) & (~warm_wheat_floret)
    speck_near = _fm_box_blur(speck_core.astype(np.float32), 1) > 0.05
    speck = (
        speck_core
        | (speck_near & (alpha >= 0.10) & (ch_min > 0.38) & (ch_sat < 0.25) & (~warm_wheat_floret))
        | ((alpha >= 0.12) & (ch_min > 0.58) & (ch_sat < 0.18))
    )

    # 0b. Trim painted flat green oval turf-pad at bottom of TL `mid_green` tile
    tl_q = (uu < 0.50) & (vv >= 0.50)
    t_pad = np.clip((vv - 0.546) / 0.014, 0.0, 1.0)
    u_lo_stem = 0.218 - 0.012 * t_pad
    u_hi_stem = 0.278 + 0.008 * t_pad
    tl_turf_disc = tl_q & (
        (vv < 0.548) | ((vv <= 0.562) & ((uu < u_lo_stem) | (uu > u_hi_stem)))
    )

    erase = speck | tl_turf_disc
    if erase.any():
        valid_grass = (alpha >= 0.55) & (~erase)
        srgb_clean = fm_dilate_rgb(srgb, valid_grass, passes=16)
        srgb = np.where(erase[..., None], srgb_clean, srgb)
        alpha = np.where(erase, 0.0, alpha)
        rgba[..., :3] = np.clip(srgb, 0.0, 1.0)
        rgba[..., 3] = np.clip(alpha, 0.0, 1.0)
        src_img.pixels.foreach_set(rgba.ravel())
        src_img.update()
        src_img.pack()

    opaque = alpha >= alpha_cutoff

    lin = _fm_srgb_to_linear(srgb).astype(np.float32)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

    # 1. Edge rim mask (R)
    alpha_blur_edge = _fm_gauss_approx(opaque.astype(np.float32), 2)
    rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)

    # 2. Gentle tuft-density micro-AO (G): zero woody twig blotch at clump base
    density = _fm_gauss_approx(opaque.astype(np.float32), 18)
    dark_local = np.clip((0.08 - lum) / 0.07, 0.0, 1.0)
    ao_dip = 0.12 * np.clip((density - 0.50) / 0.45, 0.0, 1.0) + 0.07 * dark_local
    sprig_ao = np.clip(1.0 - ao_dip, 0.78, 1.0)
    sprig_ao = fm_dilate_rgb(sprig_ao[..., None], opaque, passes=16)[..., 0]

    # 3. Longitudinal grass-blade rib & feathery seed-head height (B)
    lum_bled = fm_dilate_rgb(lum[..., None], opaque, passes=12)[..., 0]
    blur_fine = _fm_gauss_approx(lum_bled, 2)
    blur_med = _fm_gauss_approx(lum_bled, 6)
    blur_wide = _fm_gauss_approx(lum_bled, 14)
    vein_sig = 1.55 * (lum_bled - blur_fine) + 0.90 * (blur_fine - blur_med) + 0.40 * (blur_med - blur_wide)
    std_v = float(np.std(vein_sig[opaque])) if opaque.any() else 0.02
    vein_h = np.clip(0.5 + vein_sig / max(1e-4, 4.4 * std_v), 0.0, 1.0)
    blade_pillow = np.clip(_fm_gauss_approx(opaque.astype(np.float32), 4), 0.0, 1.0)
    vein_h = np.clip(0.80 * vein_h + 0.20 * blade_pillow, 0.0, 1.0)

    # 4. Warm wheat-gold plume mask (A): bright dry golden tips & plumes
    plume_raw = np.clip((lum - 0.22) / 0.26, 0.0, 1.0) * opaque.astype(np.float32)
    plume_mask = np.clip(_fm_gauss_approx(plume_raw, 2), 0.0, 1.0) * opaque.astype(np.float32)

    aux = bpy.data.images.get(name)
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, plume_mask], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Layered PBR shader for `grass_tuft_autumn`:
      - Slavic early-autumn olive-green base harmonized with `bush_hazel` & terrain `grass/color.jpg`
      - Warm honey-wheat golden plumes (rich warm ochre without pale straw blowout)
      - Crisp fine tips with matte papery roughness and clean rib relief."""
    m = bpy.data.materials.get("_FM_leaf_bake_src") or bpy.data.materials.new("_FM_leaf_bake_src")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L, math_, remap, mix_rgba, mix_float = _fm_nt_helpers(nt)
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    t_col = nt.nodes.new("ShaderNodeTexImage")
    t_col.image = src_img
    t_col.extension = 'EXTEND'
    L(uv.outputs["UV"], t_col.inputs["Vector"])

    t_aux = nt.nodes.new("ShaderNodeTexImage")
    t_aux.image = aux_img
    t_aux.extension = 'EXTEND'
    L(uv.outputs["UV"], t_aux.inputs["Vector"])

    sep_aux = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_aux.outputs["Color"], sep_aux.inputs["Color"])
    rim_mask = sep_aux.outputs["Red"]
    sprig_ao = sep_aux.outputs["Green"]
    vein_h = sep_aux.outputs["Blue"]
    plume_mask = remap(t_aux.outputs["Alpha"], 0.12, 0.72, 0.0, 1.0)

    nz_broad = nt.nodes.new("ShaderNodeTexNoise")
    nz_broad.inputs["Scale"].default_value = 18.0
    nz_broad.inputs["Detail"].default_value = 4.0
    nz_broad.inputs["Roughness"].default_value = 0.50
    L(uv.outputs["UV"], nz_broad.inputs["Vector"])

    nz_fine = nt.nodes.new("ShaderNodeTexNoise")
    nz_fine.inputs["Scale"].default_value = 85.0
    nz_fine.inputs["Detail"].default_value = 6.0
    nz_fine.inputs["Roughness"].default_value = 0.62
    L(uv.outputs["UV"], nz_fine.inputs["Vector"])

    # --- Base Color ---
    # 1. Warm Slavic early-autumn olive-green blades matching bush_hazel & grass/color.jpg
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Hue"].default_value = float(cfg.get("hue", 0.487))
    hs.inputs["Saturation"].default_value = float(cfg.get("sat", 1.06))
    hs.inputs["Value"].default_value = float(cfg.get("val", 1.02))
    L(t_col.outputs["Color"], hs.inputs["Color"])

    # 2. Warm honey-wheat gold compression on bright upper plumes (no pale bleached straw!)
    hs_wheat = nt.nodes.new("ShaderNodeHueSaturation")
    hs_wheat.inputs["Hue"].default_value = 0.496
    hs_wheat.inputs["Saturation"].default_value = 1.12
    hs_wheat.inputs["Value"].default_value = 0.84
    L(hs.outputs["Color"], hs_wheat.inputs["Color"])
    col_bal = mix_rgba(hs.outputs["Color"], hs_wheat.outputs["Color"],
                       math_("MULTIPLY", plume_mask, 0.72, clamp=True), blend="MIX")

    col_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_final = mix_rgba(col_bal, col_var, 1.0, blend="MULTIPLY")
    L(col_final, bsdf.inputs["Base Color"])

    # --- Roughness ---
    r_lo, r_hi = cfg.get("leaf_rough", (0.64, 0.80))
    r_rim = float(cfg.get("rim_rough", 0.87))
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.04, 0.34, r_lo + 0.02, r_hi)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.055)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_blade = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_blade = remap(r_blade, max(0.25, r_lo - 0.06), min(0.98, r_hi + 0.08), r_lo, r_hi)
    r_rimmed = mix_float(r_blade, r_rim, math_("MULTIPLY", rim_mask, 0.65, clamp=True))
    r_plume = remap(nz_fine.outputs["Fac"], 0.20, 0.80, 0.80, 0.88)
    r_final = mix_float(r_rimmed, r_plume, plume_mask)
    L(r_final, bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0

    # --- Occlusion (baked via Emission Color) ---
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.94, 1.0)
    occ_val = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = remap(occ_val, 0.72, 1.0, 0.76, 1.0)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # --- Tangent-Space Normal (clean blade ribs + gentle undulation, ZERO base twig blob) ---
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = float(cfg.get("vein_bump", 0.52))
    bp_vein.inputs["Distance"].default_value = 0.0032
    L(vein_h, bp_vein.inputs["Height"])

    nz_undul = nt.nodes.new("ShaderNodeTexNoise")
    nz_undul.inputs["Scale"].default_value = 15.0
    nz_undul.inputs["Detail"].default_value = 2.5
    nz_undul.inputs["Roughness"].default_value = 0.42
    L(uv.outputs["UV"], nz_undul.inputs["Vector"])

    bp_undul = nt.nodes.new("ShaderNodeBump")
    bp_undul.inputs["Strength"].default_value = float(cfg.get("undul_bump", 0.16))
    bp_undul.inputs["Distance"].default_value = 0.0048
    L(nz_undul.outputs["Fac"], bp_undul.inputs["Height"])
    L(bp_vein.outputs["Normal"], bp_undul.inputs["Normal"])

    L(bp_undul.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "grass_tuft_autumn.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "GTA_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "grass_tuft_autumn_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.38,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.488,
    "sat": 1.06,
    "val": 0.83,
    "leaf_rough": (0.68, 0.84),
    "rim_rough": 0.88,
    "vein_bump": 0.52,
    "undul_bump": 0.16,
    "normal_strength": 0.54,
    "sss_weight": 0.15,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
