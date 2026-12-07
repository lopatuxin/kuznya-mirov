# Layered Blender PBR materials & 3-stage Colab GPU bake config for `bush_rowan_01`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.42, name="_fm_leaf_aux"):
    """Rowan-specific aux channels: excludes crimson berry clusters from woody twig detection
    so berries keep bright micro-AO and crisp spherical relief instead of dark twig shading."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4)
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]
    opaque = alpha >= alpha_cutoff

    lin = _fm_srgb_to_linear(srgb).astype(np.float32)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

    r_ch, g_ch = srgb[..., 0], srgb[..., 1]
    berry_raw = opaque & (r_ch > 0.22) & ((r_ch - g_ch) > 0.14) & ((r_ch / np.maximum(g_ch, 1e-4)) > 1.95)
    twig_raw = opaque & (~berry_raw) & (lum < 0.045) & ((g_ch - r_ch) < 0.025) & ((r_ch - g_ch) < 0.085)
    twig_f = twig_raw.astype(np.float32)

    alpha_blur_edge = _fm_gauss_approx(opaque.astype(np.float32), 2)
    rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)

    twig_prox = _fm_gauss_approx(twig_f, 7)
    p98 = float(np.percentile(twig_prox[opaque], 98)) if opaque.any() else 1.0
    twig_prox = np.clip(twig_prox / max(1e-4, p98), 0.0, 1.0)
    density = _fm_gauss_approx(opaque.astype(np.float32), 18)
    dark_local = np.clip((0.11 - lum) / 0.09, 0.0, 1.0) * (~berry_raw).astype(np.float32)
    ao_dip = 0.14 * twig_prox + 0.09 * np.clip((density - 0.50) / 0.45, 0.0, 1.0) + 0.06 * dark_local
    sprig_ao = np.clip(1.0 - ao_dip, 0.72, 1.0)
    sprig_ao = np.where(berry_raw, np.maximum(sprig_ao, 0.90), sprig_ao)
    sprig_ao = fm_dilate_rgb(sprig_ao[..., None], opaque, passes=16)[..., 0]

    lum_bled = fm_dilate_rgb(lum[..., None], opaque, passes=12)[..., 0]
    blur_fine = _fm_gauss_approx(lum_bled, 2)
    blur_med = _fm_gauss_approx(lum_bled, 6)
    blur_wide = _fm_gauss_approx(lum_bled, 14)
    vein_sig = 1.60 * (lum_bled - blur_fine) + 0.95 * (blur_fine - blur_med) + 0.45 * (blur_med - blur_wide)
    leaf_only = opaque & (~twig_raw)
    std_v = float(np.std(vein_sig[leaf_only])) if leaf_only.any() else 0.02
    vein_h = np.clip(0.5 + vein_sig / max(1e-4, 4.2 * std_v), 0.0, 1.0)
    blade_pillow = np.clip(_fm_gauss_approx(opaque.astype(np.float32), 5), 0.0, 1.0)
    vein_h = np.clip(0.76 * vein_h + 0.24 * blade_pillow, 0.0, 1.0)

    twig_dome = np.clip(_fm_gauss_approx(twig_f, 2) * 1.45, 0.0, 1.0) * (~berry_raw).astype(np.float32)

    aux = bpy.data.images.get(name)
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, twig_dome], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Rowan-specific layered foliage shader: preserves crisp crimson-red waxy berry clusters
    (roughness 0.36-0.44, zero brown twig contamination) alongside warm Slavic olive/russet leaves."""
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
    twig_dome = t_aux.outputs["Alpha"]

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_col.outputs["Color"], bw.inputs["Color"])
    sep_rgb = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_col.outputs["Color"], sep_rgb.inputs["Color"])
    lr = sep_rgb.outputs["Red"]
    lg = sep_rgb.outputs["Green"]

    # Clean linear-space crimson berry detector (0 on green/russet leaves and woody twigs)
    red_ex = math_("SUBTRACT", lr, lg)
    rg_ratio = math_("DIVIDE", lr, math_("MAXIMUM", lg, 0.004))
    has_red = remap(lr, 0.025, 0.055, 0.0, 1.0)
    has_red_ex = remap(red_ex, 0.020, 0.048, 0.0, 1.0)
    is_crimson = remap(rg_ratio, 2.5, 3.8, 0.0, 1.0)
    berry_mask = math_("MULTIPLY", math_("MULTIPLY", has_red, has_red_ex, clamp=True), is_crimson, clamp=True)

    green_ex = math_("SUBTRACT", lg, lr)
    is_dark = remap(bw.outputs["Val"], 0.028, 0.055, 1.0, 0.0)
    not_green = remap(green_ex, 0.002, 0.022, 1.0, 0.0)
    not_red = remap(red_ex, 0.012, 0.028, 1.0, 0.0)
    twig_raw_m = math_("MULTIPLY", math_("MULTIPLY", is_dark, not_green, clamp=True), not_red, clamp=True)
    twig_mask = math_(
        "MULTIPLY",
        math_("MAXIMUM", twig_raw_m, remap(twig_dome, 0.18, 0.55, 0.0, 1.0), clamp=True),
        math_("SUBTRACT", 1.0, berry_mask, clamp=True),
        clamp=True,
    )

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

    # Foliage color (warm olive lower + amber-russet top matching bush_hazel & ref/front.png)
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Hue"].default_value = float(cfg.get("hue", 0.492))
    hs.inputs["Saturation"].default_value = float(cfg.get("sat", 0.99))
    hs.inputs["Value"].default_value = float(cfg.get("val", 1.03))
    L(t_col.outputs["Color"], hs.inputs["Color"])

    # Crisp crimson-red berries: lift dark shaded clusters more than already-bright top berries
    hs_berry_dark = nt.nodes.new("ShaderNodeHueSaturation")
    hs_berry_dark.inputs["Hue"].default_value = 0.500
    hs_berry_dark.inputs["Saturation"].default_value = 1.15
    hs_berry_dark.inputs["Value"].default_value = 1.38
    L(t_col.outputs["Color"], hs_berry_dark.inputs["Color"])

    hs_berry_bright = nt.nodes.new("ShaderNodeHueSaturation")
    hs_berry_bright.inputs["Hue"].default_value = 0.500
    hs_berry_bright.inputs["Saturation"].default_value = 1.08
    hs_berry_bright.inputs["Value"].default_value = 1.08
    L(t_col.outputs["Color"], hs_berry_bright.inputs["Color"])

    berry_bright_fac = remap(lr, 0.12, 0.28, 0.0, 1.0)
    berry_col = mix_rgba(hs_berry_dark.outputs["Color"], hs_berry_bright.outputs["Color"], berry_bright_fac, blend="MIX")

    col_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_leaf = mix_rgba(hs.outputs["Color"], col_var, 1.0, blend="MULTIPLY")
    col_with_berries = mix_rgba(col_leaf, berry_col, berry_mask, blend="MIX")
    twig_hex = cfg.get("twig_hex", "#4a3b2c")
    twig_col = mix_rgba(t_col.outputs["Color"], (*hex_linear(twig_hex), 1.0), 0.25, blend="MIX")
    col_final = mix_rgba(col_with_berries, twig_col, twig_mask, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # Roughness: semi-matte leaf blades (0.54-0.74), fresh waxy berries (0.36-0.45), matte twigs (0.80-0.88)
    b_lo, b_hi = cfg.get("blade_rough", (0.54, 0.74))
    r_rim = float(cfg.get("rim_rough", 0.82))
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.04, 0.34, b_lo + 0.02, b_hi)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.055)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_blade = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_blade = remap(r_blade, max(0.25, b_lo - 0.06), min(0.98, b_hi + 0.08), b_lo, b_hi)
    r_rimmed = mix_float(r_blade, r_rim, math_("MULTIPLY", rim_mask, 0.70, clamp=True))
    r_berry = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.36, 0.45)
    r_with_berries = mix_float(r_rimmed, r_berry, berry_mask)
    r_twig = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.80, 0.88)
    r_final = mix_float(r_with_berries, r_twig, twig_mask)
    L(r_final, bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0

    # Sprig-level micro-AO stored in Emission Color (kept clean >= 0.90 on crimson berries)
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.93, 1.0)
    occ_val = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = remap(occ_val, 0.68, 1.0, 0.72, 1.0)
    occ_val = mix_float(occ_val, math_("MAXIMUM", occ_val, 0.92, clamp=True), berry_mask)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # Layered Tangent-Space Normal bump stack
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = float(cfg.get("vein_bump", 0.68))
    bp_vein.inputs["Distance"].default_value = 0.0036
    L(vein_h, bp_vein.inputs["Height"])

    nz_undul = nt.nodes.new("ShaderNodeTexNoise")
    nz_undul.inputs["Scale"].default_value = 15.0
    nz_undul.inputs["Detail"].default_value = 2.5
    nz_undul.inputs["Roughness"].default_value = 0.42
    L(uv.outputs["UV"], nz_undul.inputs["Vector"])

    bp_undul = nt.nodes.new("ShaderNodeBump")
    bp_undul.inputs["Strength"].default_value = float(cfg.get("undul_bump", 0.24))
    bp_undul.inputs["Distance"].default_value = 0.0055
    L(nz_undul.outputs["Fac"], bp_undul.inputs["Height"])
    L(bp_vein.outputs["Normal"], bp_undul.inputs["Normal"])

    twig_h = math_("ADD", twig_dome, math_("MULTIPLY", nz_fine.outputs["Fac"], 0.14))
    bp_twig = nt.nodes.new("ShaderNodeBump")
    bp_twig.inputs["Strength"].default_value = 0.60
    bp_twig.inputs["Distance"].default_value = 0.0050
    L(twig_h, bp_twig.inputs["Height"])
    L(bp_undul.outputs["Normal"], bp_twig.inputs["Normal"])

    L(bp_twig.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "bush_rowan_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "BRW_foliage",
    "stems_obj": "BRW_stems",
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": f"{SCENE}_bark",
    "leaf_prefix": "bush_rowan_01_leaf",
    "bark_prefix": "bush_rowan_01_bark",
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.42,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.492,
    "sat": 0.99,
    "val": 1.03,
    "leaf_rough": (0.36, 0.74),
    "blade_rough": (0.54, 0.74),
    "rim_rough": 0.82,
    "vein_bump": 0.68,
    "undul_bump": 0.24,
    "bark_color": "#79644f",
    "bark_moss": "#4d6130",
    "bark_scale": 0.34,
    "bark_seed": 29,
    "normal_strength": 0.65,
    "sss_weight": 0.15,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
