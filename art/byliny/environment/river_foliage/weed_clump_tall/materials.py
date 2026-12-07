# Layered Blender PBR materials & 3-stage Colab GPU bake config for `weed_clump_tall`.
import os

_MAT_LIB = r"c:\projects\kuznya-mirov\art\byliny\_lib\foliage_mat.py"
exec(open(_MAT_LIB, encoding="utf-8").read())

_base_build_leaf_source_material = _fm_build_leaf_source_material


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Extend shared botanical Cycles shader for `weed_clump_tall`:
      1. Gently tame bright near-white meadowsweet flower highlights so plumes read as soft
         pale cream-straw (zero bright white glow!) without darkening olive burdock leaves.
      2. Add subtle warm russet-ochre edge kiss along outer green burdock leaf rims.
      3. Dial down herbaceous false-positive dark-shadow twig bump on broadleaf clusters."""
    m = _base_build_leaf_source_material(src_img, aux_img, cfg)
    nt = m.node_tree
    bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
    L, math_, remap, mix_rgba, _ = _fm_nt_helpers(nt)

    t_col = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image == src_img)
    t_aux = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image == aux_img)
    col_in = bsdf.inputs["Base Color"].links[0].from_socket

    sep_src = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_col.outputs["Color"], sep_src.inputs["Color"])
    bw_src = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_col.outputs["Color"], bw_src.inputs["Color"])

    sep_aux = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_aux.outputs["Color"], sep_aux.inputs["Color"])
    rim_mask = sep_aux.outputs["Red"]

    green_ex = math_("SUBTRACT", sep_src.outputs["Green"], sep_src.outputs["Red"])

    # 1. Soft cream-straw meadowsweet plume highlight control (linear lum > 0.28 & low green excess)
    is_bright = remap(bw_src.outputs["Val"], 0.24, 0.58, 0.0, 1.0)
    is_cream = remap(green_ex, -0.02, 0.045, 1.0, 0.0)
    plume_mask = math_("MULTIPLY", is_bright, is_cream, clamp=True)

    hs_plume = nt.nodes.new("ShaderNodeHueSaturation")
    hs_plume.inputs["Hue"].default_value = 0.494
    hs_plume.inputs["Saturation"].default_value = 1.18
    hs_plume.inputs["Value"].default_value = 0.74
    L(col_in, hs_plume.inputs["Color"])
    plume_straw = mix_rgba(hs_plume.outputs["Color"], (*hex_linear("#bfa776"), 1.0), 0.16, blend="MIX")
    col_no_glow = mix_rgba(col_in, plume_straw, plume_mask, blend="MIX")

    # 2. Subtle warm russet-ochre edge kiss on outer green burdock leaf rims
    is_green_leaf = remap(green_ex, 0.010, 0.045, 0.0, 1.0)
    russet_rim = math_("MULTIPLY", math_("MULTIPLY", rim_mask, is_green_leaf, clamp=True), 0.26, clamp=True)
    col_final = mix_rgba(col_no_glow, (*hex_linear("#9c7b42"), 1.0), russet_rim, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # 3. Tone down false-positive woody twig bump on herbaceous shadow cavities
    if bsdf.inputs["Normal"].links:
        bp_twig = bsdf.inputs["Normal"].links[0].from_node
        if bp_twig.bl_idname == "ShaderNodeBump":
            bp_twig.inputs["Strength"].default_value = 0.14

    return m


MAT_CFG = {
    "scene": SCENE,
    "asset_id": ASSET_ID,
    "glb_name": "weed_clump_tall.glb",
    "foliage_src_path": FOLIAGE_ATLAS,
    "foliage_obj": "WCT_foliage",
    "stems_obj": None,
    "leaf_mat_name": f"{SCENE}_leaf",
    "bark_mat_name": None,
    "leaf_prefix": "weed_clump_tall_leaf",
    "bark_prefix": None,
    "leaf_size": 1024,
    "bark_size": 512,
    "alpha_cutoff": 0.40,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "budget_tris": BUDGET_TRIS,
    "hue": 0.486,
    "sat": 1.00,
    "val": 0.98,
    "leaf_rough": (0.64, 0.82),
    "rim_rough": 0.88,
    "vein_bump": 0.68,
    "undul_bump": 0.24,

    "normal_strength": 0.64,
    "sss_weight": 0.14,
}

if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_materials(sc, names, OUT, MAT_CFG)
