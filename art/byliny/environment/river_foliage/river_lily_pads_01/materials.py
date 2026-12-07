# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_lily_pads_01`.
import os
import bpy
import numpy as np

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.40, name="_fm_leaf_aux"):
    """Custom aquatic water-lily helper channels + in-memory pad-notch white-speck cleanup:
      - Removes isolated un-matted white background specks trapped inside tiny pad V-notches
        (strictly outside the real white `кувшинка` blossom+bud & yellow `кубышка` blossoms)
        and repacks `src_img` in memory so both draft and Colab GPU bakes are 100% speck-free!
      R = pad outer bronze-russet rim mask
      G = clean subtle aquatic micro-AO (0.80..1.0; zero shrub twig halos around blossoms!)
      B = radial lily-pad vein & delicate blossom petal relief height
      A = blossom mask (0 on wet lily pads, 1 on `кувшинка` & `кубышка` flowers)."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4).copy()
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]

    v_grid = (np.arange(h, dtype=np.float32) + 0.5) / h
    u_grid = (np.arange(w, dtype=np.float32) + 0.5) / w
    uu, vv = np.meshgrid(u_grid, v_grid)

    # Real flower zones (Blender UV: V=0 bottom, V=1 top)
    in_white_lily = (uu >= 0.73) & (uu <= 0.96) & (vv >= 0.23) & (vv <= 0.44)
    in_yellow_lily = (uu >= 0.62) & (uu <= 0.89) & (vv >= 0.68) & (vv <= 0.88)
    in_flowers = in_white_lily | in_yellow_lily

    # Erase isolated trapped white background specks inside lily pad V-notches (strictly outside flowers!)
    ch_min = srgb.min(axis=-1)
    ch_sat = srgb.max(axis=-1) - ch_min
    speck_core = (alpha >= 0.12) & (~in_flowers) & (ch_min > 0.50) & (ch_sat < 0.24)
    if speck_core.any():
        # Include 1-px bright neutral fringe around each trapped white notch pocket
        speck_near = _fm_box_blur(speck_core.astype(np.float32), 1) > 0.05
        speck = speck_core | (speck_near & (~in_flowers) & (ch_min > 0.40) & (ch_sat < 0.26))
        valid_pad = (alpha >= 0.55) & (~speck)
        srgb_clean = fm_dilate_rgb(srgb, valid_pad, passes=16)
        srgb = np.where(speck[..., None], srgb_clean, srgb)
        alpha = np.where(speck, 0.0, alpha)
        rgba[..., :3] = np.clip(srgb, 0.0, 1.0)
        rgba[..., 3] = np.clip(alpha, 0.0, 1.0)
        src_img.pixels.foreach_set(rgba.ravel())
        src_img.update()
        src_img.pack()

    opaque = alpha >= alpha_cutoff
    lin = _fm_srgb_to_linear(srgb).astype(np.float32)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

    # Flower mask (A): cleanly marks white `кувшинка` blossom+bud AND golden `кубышка` blossoms
    white_fl = opaque & in_white_lily & ((lum > 0.22) | (ch_min > 0.46) | ((srgb[..., 0] - srgb[..., 2]) > 0.24))
    yellow_fl = opaque & in_yellow_lily & (srgb[..., 0] > 0.36) & ((srgb[..., 0] - srgb[..., 2]) > 0.20)
    fl_raw = (white_fl | yellow_fl).astype(np.float32)
    flower_mask = np.clip(_fm_gauss_approx(fl_raw, 1) * 1.15, 0.0, 1.0) * opaque.astype(np.float32)

    # 1. Outer bronze-russet pad rim mask (R)
    alpha_blur_edge = _fm_gauss_approx(opaque.astype(np.float32), 3)
    geom_rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)
    russet_rim = np.clip(((srgb[..., 0] - srgb[..., 1]) + 0.03) / 0.10, 0.0, 1.0) * (1.0 - flower_mask) * opaque.astype(np.float32)
    rim = np.clip(np.maximum(geom_rim, 0.70 * russet_rim) * (1.0 - flower_mask), 0.0, 1.0)

    # 2. Clean subtle aquatic pad-overlap micro-AO (G): ZERO dark twig halos around blossoms!
    dark_crevice = np.clip((0.065 - lum) / 0.055, 0.0, 1.0) * (1.0 - flower_mask)
    ao_dip = 0.14 * _fm_gauss_approx(dark_crevice, 3) + 0.05 * geom_rim * (1.0 - flower_mask)
    sprig_ao = np.clip(1.0 - ao_dip, 0.80, 1.0)
    sprig_ao = np.where(flower_mask > 0.5, np.clip(0.88 + 0.12 * np.clip(lum / 0.35, 0.0, 1.0), 0.88, 1.0), sprig_ao)
    sprig_ao = fm_dilate_rgb(sprig_ao[..., None], opaque, passes=16)[..., 0]

    # 3. Crisp radial lily-pad vein relief & gentle flower petal cupping (B)
    lum_bled = fm_dilate_rgb(lum[..., None], opaque, passes=12)[..., 0]
    blur_fine = _fm_gauss_approx(lum_bled, 2)
    blur_med = _fm_gauss_approx(lum_bled, 6)
    blur_wide = _fm_gauss_approx(lum_bled, 14)
    vein_sig = 1.50 * (lum_bled - blur_fine) + 0.90 * (blur_fine - blur_med) + 0.40 * (blur_med - blur_wide)
    pads_only = opaque & (flower_mask < 0.3)
    std_v = float(np.std(vein_sig[pads_only])) if pads_only.any() else 0.02
    vein_h = np.clip(0.5 + vein_sig / max(1e-4, 4.4 * std_v), 0.0, 1.0)
    blade_pillow = np.clip(_fm_gauss_approx(opaque.astype(np.float32), 6), 0.0, 1.0)
    vein_h = np.clip(0.78 * vein_h + 0.22 * blade_pillow, 0.0, 1.0)

    aux = bpy.data.images.get(name)
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, flower_mask], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Layered PBR shader for `river_lily_pads_01`:
      - Waxy damp Slavic river-olive lily pads (roughness 0.30..0.46) catching gentle river sky sheen
      - Drier weathered bronze-russet pad rims (roughness ~0.56..0.62)
      - Crisp creamy-white `кувшинка` blossoms (velvety roughness 0.58..0.66, controlled ivory highlights)
      - Warm golden `кубышка` pond-lilies & golden stamens (rich warm honey-gold)."""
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
    flower_mask = remap(t_aux.outputs["Alpha"], 0.15, 0.70, 0.0, 1.0)
    not_flower = math_("SUBTRACT", 1.0, flower_mask, clamp=True)

    # Inside flower_mask, cleanly separate creamy-white `кувшинка` petals (high linear Blue)
    # from warm golden `кубышка` petals & golden `кувшинка` stamens (low linear Blue)
    sep_rgb = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_col.outputs["Color"], sep_rgb.inputs["Color"])
    is_white_petal = math_("MULTIPLY", flower_mask, remap(sep_rgb.outputs["Blue"], 0.14, 0.30, 0.0, 1.0), clamp=True)
    is_gold_flower = math_("MULTIPLY", flower_mask, math_("SUBTRACT", 1.0, is_white_petal, clamp=True), clamp=True)

    nz_broad = nt.nodes.new("ShaderNodeTexNoise")
    nz_broad.inputs["Scale"].default_value = 18.0
    nz_broad.inputs["Detail"].default_value = 4.0
    nz_broad.inputs["Roughness"].default_value = 0.50
    L(uv.outputs["UV"], nz_broad.inputs["Vector"])

    nz_fine = nt.nodes.new("ShaderNodeTexNoise")
    nz_fine.inputs["Scale"].default_value = 95.0
    nz_fine.inputs["Detail"].default_value = 6.0
    nz_fine.inputs["Roughness"].default_value = 0.60
    L(uv.outputs["UV"], nz_fine.inputs["Vector"])

    # --- Base Color ---
    # 1. Warm river-olive pads with bronze-russet rims (matches ref/top3q.png & bush_hazel!)
    hs_pad = nt.nodes.new("ShaderNodeHueSaturation")
    hs_pad.inputs["Hue"].default_value = float(cfg.get("hue", 0.488))
    hs_pad.inputs["Saturation"].default_value = float(cfg.get("sat", 0.98))
    hs_pad.inputs["Value"].default_value = float(cfg.get("val", 1.06))
    L(t_col.outputs["Color"], hs_pad.inputs["Color"])
    pad_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_pad = mix_rgba(hs_pad.outputs["Color"], pad_var, 1.0, blend="MULTIPLY")

    # 2. Creamy-white `кувшинка` petals: warm ivory highlight control (ZERO clipped white blowout!)
    hs_white = nt.nodes.new("ShaderNodeHueSaturation")
    hs_white.inputs["Hue"].default_value = 0.498
    hs_white.inputs["Saturation"].default_value = 1.08
    hs_white.inputs["Value"].default_value = 0.89
    L(t_col.outputs["Color"], hs_white.inputs["Color"])
    col_white = mix_rgba(hs_white.outputs["Color"], (*hex_linear("#fff4dc"), 1.0), 0.10, blend="MULTIPLY")

    # 3. Warm golden `кубышка` blossoms & golden `кувшинка` stamens
    hs_gold = nt.nodes.new("ShaderNodeHueSaturation")
    hs_gold.inputs["Hue"].default_value = 0.497
    hs_gold.inputs["Saturation"].default_value = 1.10
    hs_gold.inputs["Value"].default_value = 1.12
    L(t_col.outputs["Color"], hs_gold.inputs["Color"])

    col_step1 = mix_rgba(col_pad, hs_gold.outputs["Color"], is_gold_flower, blend="MIX")
    col_final = mix_rgba(col_step1, col_white, is_white_petal, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # --- Roughness ---
    # Waxy damp river pads (~0.30..0.46) catching gentle river sky sheen, drier bronze rims (~0.56),
    # velvety matte flower petals (0.54..0.66) so white/gold blossoms never glare plastically!
    r_lo, r_hi = cfg.get("leaf_rough", (0.30, 0.46))
    r_rim = float(cfg.get("rim_rough", 0.58))
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.03, 0.30, r_lo + 0.01, r_hi)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.050)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_pad = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_pad = remap(r_pad, max(0.20, r_lo - 0.06), min(0.95, r_hi + 0.08), r_lo, r_hi)
    r_pad_rim = mix_float(r_pad, r_rim, math_("MULTIPLY", rim_mask, 0.72, clamp=True))

    r_gold_fl = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.52, 0.60)
    r_white_fl = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.58, 0.66)
    r_step1 = mix_float(r_pad_rim, r_gold_fl, is_gold_flower)
    r_final = mix_float(r_step1, r_white_fl, is_white_petal)
    L(r_final, bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0

    # --- Occlusion (baked via Emission Color) ---
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.94, 1.0)
    occ_pad = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = mix_float(occ_pad, sprig_ao, flower_mask)
    occ_val = remap(occ_val, 0.74, 1.0, 0.78, 1.0)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # --- Tangent-Space Normal (crisp radial veins + smooth watery pad sheen undulation) ---
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = float(cfg.get("vein_bump", 0.58))
    bp_vein.inputs["Distance"].default_value = 0.0032
    L(vein_h, bp_vein.inputs["Height"])

    nz_undul = nt.nodes.new("ShaderNodeTexNoise")
    nz_undul.inputs["Scale"].default_value = 12.0
    nz_undul.inputs["Detail"].default_value = 2.0
    nz_undul.inputs["Roughness"].default_value = 0.40
    L(uv.outputs["UV"], nz_undul.inputs["Vector"])

    bp_undul = nt.nodes.new("ShaderNodeBump")
    L(math_("MULTIPLY", float(cfg.get("undul_bump", 0.14)), not_flower, clamp=True), bp_undul.inputs["Strength"])
    bp_undul.inputs["Distance"].default_value = 0.0045
    L(nz_undul.outputs["Fac"], bp_undul.inputs["Height"])
    L(bp_vein.outputs["Normal"], bp_undul.inputs["Normal"])

    L(bp_undul.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_lily_pads_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RLP_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_lily_pads_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.40,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.482,
    "sat": 1.00,
    "val": 1.07,
    "leaf_rough": (0.30, 0.46),
    "rim_rough": 0.58,
    "vein_bump": 0.58,
    "undul_bump": 0.14,
    "normal_strength": 0.64,
    "sss_weight": 0.12,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
