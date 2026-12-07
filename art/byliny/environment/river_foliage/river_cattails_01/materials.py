# Layered Blender PBR materials & 3-stage Colab GPU bake config for `river_cattails_01`.
import os
import bpy
import numpy as np

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.40, name="_fm_leaf_aux"):
    """Custom riparian cattail & reed botanical helper channels (NO generic shrub twig mask!):
      R = blade/plume outer rim mask
      G = reed clump micro-AO (clean 0.78..1.0 on blades; lifted 0.94..1.0 on velvet cattail heads)
      B = longitudinal reed blade rib height + smooth cylindrical cattail head rounding
      A = velvet cattail head mask (0 on reeds/plumes, 1 on dark-chocolate cattail spikes)."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4)
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]
    opaque = alpha >= alpha_cutoff

    lin = _fm_srgb_to_linear(srgb).astype(np.float32)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

    # Isolate the 4 velvet dark-chocolate cattail heads (TL 3 heads + BR 1 head),
    # never touching shaded dark-green reed clump bases!
    v_grid = (np.arange(h, dtype=np.float32) + 0.5) / h
    u_grid = (np.arange(w, dtype=np.float32) + 0.5) / w
    uu, vv = np.meshgrid(u_grid, v_grid)
    in_head_zones = ((uu < 0.50) & (vv > 0.72)) | ((uu >= 0.50) & (vv > 0.25) & (vv < 0.50))
    head_raw = opaque & in_head_zones & (lum < 0.095) & ((srgb[..., 0] - srgb[..., 1]) > 0.028)
    head_f = head_raw.astype(np.float32)
    head_mask = np.clip(_fm_gauss_approx(head_f, 1) * 1.15, 0.0, 1.0) * opaque.astype(np.float32)

    # 1. Edge rim mask (R)
    alpha_blur_edge = _fm_gauss_approx(opaque.astype(np.float32), 2)
    rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)

    # 2. Clean reed clump micro-AO (G): gentle interior clump depth on blades, zero darkening on cattail heads!
    blade_op = (opaque & (~head_raw)).astype(np.float32)
    density = _fm_gauss_approx(blade_op, 18)
    dark_local = np.clip((0.09 - lum) / 0.08, 0.0, 1.0) * (1.0 - head_mask)
    ao_dip = (0.11 * np.clip((density - 0.48) / 0.45, 0.0, 1.0) + 0.07 * dark_local) * (1.0 - head_mask)
    sprig_ao = np.clip(1.0 - ao_dip, 0.78, 1.0)
    sprig_ao = np.where(head_mask > 0.5, np.clip(0.95 + 0.05 * _fm_gauss_approx(head_f, 4), 0.94, 1.0), sprig_ao)
    sprig_ao = fm_dilate_rgb(sprig_ao[..., None], opaque, passes=16)[..., 0]

    # 3. Longitudinal reed rib relief + silky-smooth cylindrical rounding on cattail heads (B)
    lum_bled = fm_dilate_rgb(lum[..., None], opaque, passes=12)[..., 0]
    blur_fine = _fm_gauss_approx(lum_bled, 2)
    blur_med = _fm_gauss_approx(lum_bled, 6)
    blur_wide = _fm_gauss_approx(lum_bled, 14)
    vein_sig = 1.50 * (lum_bled - blur_fine) + 0.90 * (blur_fine - blur_med) + 0.40 * (blur_med - blur_wide)
    leaf_only = opaque & (~head_raw)
    std_v = float(np.std(vein_sig[leaf_only])) if leaf_only.any() else 0.02
    vein_h = np.clip(0.5 + vein_sig / max(1e-4, 4.4 * std_v), 0.0, 1.0)
    blade_pillow = np.clip(_fm_gauss_approx(blade_op, 4), 0.0, 1.0)
    vein_h = np.clip(0.78 * vein_h + 0.22 * blade_pillow, 0.0, 1.0)

    # Smooth cylindrical dome across each cattail cigar (no harsh blocky bevel!)
    head_cyl = 0.55 * _fm_gauss_approx(head_f, 4) + 0.45 * _fm_gauss_approx(head_f, 8)
    hc_max = float(np.percentile(head_cyl[head_raw], 98)) if head_raw.any() else 1.0
    head_cyl = np.clip(head_cyl / max(1e-4, hc_max), 0.0, 1.0)
    vein_h = np.clip(vein_h * (1.0 - head_mask) + (0.20 + 0.80 * head_cyl) * head_mask, 0.0, 1.0)

    aux = bpy.data.images.get(name)
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, head_mask], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Layered PBR shader for `river_cattails_01`:
      - Warm Slavic olive-reed blades (harmonized with `bush_hazel` & terrain grass)
      - Rich dark-chocolate velvet cattail heads (protected from generic twig muddying!)
      - Soft warm cream-buff feathery reed plumes (zero glowing white blowout)."""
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
    head_mask = remap(t_aux.outputs["Alpha"], 0.15, 0.70, 0.0, 1.0)
    not_head = math_("SUBTRACT", 1.0, head_mask, clamp=True)

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_col.outputs["Color"], bw.inputs["Color"])
    is_plume = math_("MULTIPLY", remap(bw.outputs["Val"], 0.24, 0.48, 0.0, 1.0), not_head, clamp=True)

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

    nz_velvet = nt.nodes.new("ShaderNodeTexNoise")
    nz_velvet.inputs["Scale"].default_value = 240.0
    nz_velvet.inputs["Detail"].default_value = 8.0
    nz_velvet.inputs["Roughness"].default_value = 0.72
    L(uv.outputs["UV"], nz_velvet.inputs["Vector"])

    # --- Base Color ---
    # 1. Olive-reed blades harmonized to Slavic early-autumn palette under cool #b0c8c6 sky
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Hue"].default_value = float(cfg.get("hue", 0.486))
    hs.inputs["Saturation"].default_value = float(cfg.get("sat", 1.00))
    hs.inputs["Value"].default_value = float(cfg.get("val", 1.12))
    L(t_col.outputs["Color"], hs.inputs["Color"])

    # 2. Gentle warm cream-buff restraint on bright feathery reed plumes (prevents white blowout)
    hs_plume = nt.nodes.new("ShaderNodeHueSaturation")
    hs_plume.inputs["Hue"].default_value = 0.496
    hs_plume.inputs["Saturation"].default_value = 0.96
    hs_plume.inputs["Value"].default_value = 0.85
    L(hs.outputs["Color"], hs_plume.inputs["Color"])
    col_blades = mix_rgba(hs.outputs["Color"], hs_plume.outputs["Color"],
                          math_("MULTIPLY", is_plume, 0.70, clamp=True), blend="MIX")

    col_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_blades_var = mix_rgba(col_blades, col_var, 1.0, blend="MULTIPLY")

    # 3. Rich dark-chocolate velvet cattail heads (pure warm chestnut depth, ZERO muddy wash!)
    hs_head = nt.nodes.new("ShaderNodeHueSaturation")
    hs_head.inputs["Hue"].default_value = 0.496
    hs_head.inputs["Saturation"].default_value = 1.14
    hs_head.inputs["Value"].default_value = 1.32
    L(t_col.outputs["Color"], hs_head.inputs["Color"])
    velvet_var = remap(nz_velvet.outputs["Fac"], 0.20, 0.80, 0.93, 1.07)
    col_head = mix_rgba(hs_head.outputs["Color"], velvet_var, 1.0, blend="MULTIPLY")

    col_final = mix_rgba(col_blades_var, col_head, head_mask, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # --- Roughness ---
    r_lo, r_hi = cfg.get("leaf_rough", (0.60, 0.78))
    r_rim = float(cfg.get("rim_rough", 0.86))
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.04, 0.34, r_lo + 0.02, r_hi)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.055)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_blade = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_blade = remap(r_blade, max(0.25, r_lo - 0.06), min(0.98, r_hi + 0.08), r_lo, r_hi)
    r_rimmed = mix_float(r_blade, r_rim, math_("MULTIPLY", rim_mask, 0.65, clamp=True))
    r_plume = remap(nz_fine.outputs["Fac"], 0.20, 0.80, 0.80, 0.88)
    r_with_plume = mix_float(r_rimmed, r_plume, is_plume)
    r_velvet = remap(nz_velvet.outputs["Fac"], 0.20, 0.80, 0.86, 0.90)
    r_final = mix_float(r_with_plume, r_velvet, head_mask)
    L(r_final, bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0

    # --- Occlusion (baked via Emission Color) ---
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.94, 1.0)
    occ_blade = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = mix_float(occ_blade, sprig_ao, head_mask)
    occ_val = remap(occ_val, 0.72, 1.0, 0.76, 1.0)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # --- Tangent-Space Normal ---
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = float(cfg.get("vein_bump", 0.58))
    bp_vein.inputs["Distance"].default_value = 0.0034
    L(vein_h, bp_vein.inputs["Height"])

    nz_undul = nt.nodes.new("ShaderNodeTexNoise")
    nz_undul.inputs["Scale"].default_value = 15.0
    nz_undul.inputs["Detail"].default_value = 2.5
    nz_undul.inputs["Roughness"].default_value = 0.42
    L(uv.outputs["UV"], nz_undul.inputs["Vector"])

    bp_undul = nt.nodes.new("ShaderNodeBump")
    L(math_("MULTIPLY", float(cfg.get("undul_bump", 0.18)), not_head, clamp=True), bp_undul.inputs["Strength"])
    bp_undul.inputs["Distance"].default_value = 0.0050
    L(nz_undul.outputs["Fac"], bp_undul.inputs["Height"])
    L(bp_vein.outputs["Normal"], bp_undul.inputs["Normal"])

    bp_velvet = nt.nodes.new("ShaderNodeBump")
    L(math_("MULTIPLY", 0.24, head_mask, clamp=True), bp_velvet.inputs["Strength"])
    bp_velvet.inputs["Distance"].default_value = 0.0018
    L(nz_velvet.outputs["Fac"], bp_velvet.inputs["Height"])
    L(bp_undul.outputs["Normal"], bp_velvet.inputs["Normal"])

    L(bp_velvet.outputs["Normal"], bsdf.inputs["Normal"])
    return m


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "river_cattails_01.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "RCT_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "river_cattails_01_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.40,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.483,
    "sat": 1.08,
    "val": 1.15,
    "leaf_rough": (0.66, 0.82),
    "rim_rough": 0.88,
    "vein_bump": 0.58,
    "undul_bump": 0.18,
    "normal_strength": 0.60,
    "sss_weight": 0.14,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
