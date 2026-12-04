# Layered painterly matte chiseled stone & mossy forest turf materials for Byliny cliffs (v3).
#
# Target look (approved by owner):
#   - Form & lush continuous mossy-green forest plateaus from overview_v1.jpg
#   - Clean painterly matte cool-slate stone from Ridge Line WITHOUT black comic outlines:
#       * Broad, quiet painterly strata & mineral banding (cliff_rock + directional strata waves +
#         low-frequency painterly stone wash — ZERO Voronoi mud-crack webs, ZERO noisy gravel sand!)
#       * Per-block tone & subtle cool-slate vs warm-stone shift so every fractured column separates
#       * Subtle pale weathered bevel edge highlights (Pointiness on exposed stone ONLY)
#       * Deep cool-charcoal crevice & vertical V-cleft occlusion (two-radius Cycles AO)
#       * Seamless lush mossy-green forest turf covering upward-facing cliff tops & embedded
#         plateau beds (matched to games/byliny/materials/grass/color.jpg + rich forest moss),
#         with creeping mossy-earth streaks dripping gently down into upper cliff cracks!
#       * Damp earthy-moss grounding at meadow foot (Z = 0..1.3 m), 100% matte roughness (0.90-0.98).

import bpy
import bmesh
import math
import os
import random
import numpy as np


REPO = r"c:\projects\kuznya-mirov"
GRASS_TEX = os.path.join(REPO, "games", "byliny", "materials", "grass", "color.jpg")
ROCK_STRATA_TEX = os.path.join(REPO, "games", "byliny", "materials", "cliff_rock", "color.jpg")


def _hex_lin(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def write_block_tones(names, seed=29, layer="tone"):
    """Assign each rock island a distinct value and subtle cool-slate vs warm-stone hue shift."""
    rng = random.Random(seed)
    stats = {}
    for o in objs_of(names):
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        lab, n = _islands(bm)
        bm.free()
        if not n:
            continue

        island_rgb = np.ones((n, 3), dtype=np.float32)
        for k in range(n):
            v = rng.uniform(0.78, 1.08)
            temp = rng.uniform(-0.050, 0.045)
            island_rgb[k, 0] = np.clip(v * (1.0 + temp), 0.54, 1.15)
            island_rgb[k, 1] = np.clip(v * (1.0 + temp * 0.25), 0.54, 1.15)
            island_rgb[k, 2] = np.clip(v * (1.0 - temp * 1.15), 0.54, 1.15)

        npoly = len(me.polygons)
        tot = np.empty(npoly, np.int64)
        me.polygons.foreach_get("loop_total", tot)
        loop_islands = np.repeat(np.array(lab, dtype=np.int64), tot)

        rgba = np.ones((len(me.loops), 4), dtype=np.float32)
        rgba[:, :3] = island_rgb[loop_islands]

        attr = me.color_attributes.get(layer)
        if attr is not None:
            me.color_attributes.remove(attr)
        attr = me.color_attributes.new(layer, 'FLOAT_COLOR', 'CORNER')
        attr.data.foreach_set("color", rgba.ravel())
        me.update()
        stats[o.name] = n
    return stats


def _clear_tree(m):
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def _mix_rgba(nt, a, b, blend='MIX', fac=1.0):
    L = nt.links.new
    x = nt.nodes.new("ShaderNodeMix")
    x.data_type = 'RGBA'
    x.blend_type = blend
    x.clamp_result = True
    if isinstance(fac, (int, float)):
        x.inputs[0].default_value = float(fac)
    else:
        L(fac, x.inputs[0])
    for sock, val in ((x.inputs[6], a), (x.inputs[7], b)):
        if isinstance(val, tuple):
            sock.default_value = val
        else:
            L(val, sock)
    return x.outputs[2]


def _math(nt, op, a, b=None, clamp=False):
    L = nt.links.new
    x = nt.nodes.new("ShaderNodeMath")
    x.operation = op
    x.use_clamp = clamp
    if isinstance(a, (int, float)):
        x.inputs[0].default_value = float(a)
    else:
        L(a, x.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            x.inputs[1].default_value = float(b)
        else:
            L(b, x.inputs[1])
    return x.outputs[0]


def _remap(nt, v, a, b, c, d, clamp=True):
    x = nt.nodes.new("ShaderNodeMapRange")
    x.clamp = clamp
    nt.links.new(v, x.inputs["Value"])
    x.inputs["From Min"].default_value = float(a)
    x.inputs["From Max"].default_value = float(b)
    x.inputs["To Min"].default_value = float(c)
    x.inputs["To Max"].default_value = float(d)
    return x.outputs[0]


def _load_img(path, is_data=False):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.is_data = is_data
    return img


def _shared_forest_turf_color(nt, geo):
    """Exact world-space mossy-green forest grass harmonizing with games/byliny/materials/grass
    and overview_v1's lush mossy cliff tops. Shared identically between stone tops & turf beds."""
    L = nt.links.new
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / 7.0, 1.0 / 7.0, 1.0 / 7.0)
    L(geo.outputs["Position"], mp.inputs["Vector"])

    tex_grass = nt.nodes.new("ShaderNodeTexImage")
    tex_grass.image = _load_img(GRASS_TEX, is_data=False)
    tex_grass.projection = 'FLAT'
    L(mp.outputs["Vector"], tex_grass.inputs["Vector"])

    nz_patch = nt.nodes.new("ShaderNodeTexNoise")
    nz_patch.inputs["Scale"].default_value = 0.48
    nz_patch.inputs["Detail"].default_value = 4.0
    nz_patch.inputs["Roughness"].default_value = 0.55
    L(geo.outputs["Position"], nz_patch.inputs["Vector"])

    # Blend valley grass with richer deep forest moss (overview_v1 cliff-edge greens!)
    moss_deep = (*_hex_lin("#3a5223"), 1.0)
    moss_mid = (*_hex_lin("#586e2d"), 1.0)
    col = _mix_rgba(nt, tex_grass.outputs["Color"], moss_mid, 'MIX', 0.34)
    col = _mix_rgba(nt, col, moss_deep, 'MIX', _remap(nt, nz_patch.outputs["Fac"], 0.36, 0.72, 0.05, 0.52))
    return col, tex_grass


def build_stone_material(name, base_hex="#636568", is_boulder=False):
    """Clean painterly matte chiseled slate stone (Ridge Line style without comic outlines)
    + lush forest moss/turf cap (overview_v1 style)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt, bsdf, _ = _clear_tree(m)
    L = nt.links.new

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_pos.inputs["Vector"])
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_nrm.inputs["Vector"])

    # --- A. Broad monolithic painterly rock strata (cliff_rock/color.jpg, desaturated!) ---
    mp_strata = nt.nodes.new("ShaderNodeMapping")
    mp_strata.inputs["Scale"].default_value = (1.0 / 5.2, 1.0 / 5.2, 1.0 / 3.8)
    mp_strata.inputs["Rotation"].default_value = (0.04, -0.05, 0.0)
    L(geo.outputs["Position"], mp_strata.inputs["Vector"])

    tex_strata = nt.nodes.new("ShaderNodeTexImage")
    tex_strata.image = _load_img(ROCK_STRATA_TEX, is_data=False)
    tex_strata.projection = 'BOX'
    tex_strata.projection_blend = 0.25
    L(mp_strata.outputs["Vector"], tex_strata.inputs["Vector"])
    nt.nodes.active = tex_strata

    bw_strata = nt.nodes.new("ShaderNodeRGBToBW")
    L(tex_strata.outputs["Color"], bw_strata.inputs["Color"])
    # Crisp readable painterly strata bands (broad horizontal fractures & quiet stone planes!)
    strata_pat = _remap(nt, bw_strata.outputs["Val"], 0.06, 0.28, 0.62, 1.26, clamp=True)

    # --- B. Directional sedimentary layering streaks (gentle horizontal-tilted wave bands!) ---
    mp_wave = nt.nodes.new("ShaderNodeMapping")
    mp_wave.inputs["Scale"].default_value = (0.28, 0.28, 1.15)
    mp_wave.inputs["Rotation"].default_value = (0.06, -0.08, 0.0)
    L(geo.outputs["Position"], mp_wave.inputs["Vector"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.wave_profile = 'SAW'
    wave.inputs["Scale"].default_value = 0.62
    wave.inputs["Distortion"].default_value = 4.2
    wave.inputs["Detail"].default_value = 3.5
    wave.inputs["Detail Scale"].default_value = 1.6
    wave.inputs["Detail Roughness"].default_value = 0.55
    L(mp_wave.outputs["Vector"], wave.inputs["Vector"])
    # Subtle stepped strata shading + occasional thin crisp horizontal bedding seam!
    wave_tone = _remap(nt, wave.outputs["Fac"], 0.0, 1.0, 0.85, 1.12, clamp=True)
    wave_seam = _remap(nt, wave.outputs["Fac"], 0.0, 0.075, 0.58, 1.0, clamp=True)

    # --- C. Painterly broad mineral brush mottling & fine stone tooth (NO gravel grain!) ---
    nz_broad = nt.nodes.new("ShaderNodeTexNoise")
    nz_broad.inputs["Scale"].default_value = 0.42
    nz_broad.inputs["Detail"].default_value = 3.5
    nz_broad.inputs["Roughness"].default_value = 0.52
    L(geo.outputs["Position"], nz_broad.inputs["Vector"])
    broad_wash = _remap(nt, nz_broad.outputs["Fac"], 0.26, 0.74, 0.84, 1.14, clamp=True)

    nz_tooth = nt.nodes.new("ShaderNodeTexNoise")
    nz_tooth.inputs["Scale"].default_value = 2.4
    nz_tooth.inputs["Detail"].default_value = 4.0
    nz_tooth.inputs["Roughness"].default_value = 0.58
    L(geo.outputs["Position"], nz_tooth.inputs["Vector"])
    tooth_pat = _remap(nt, nz_tooth.outputs["Fac"], 0.25, 0.75, 0.91, 1.08, clamp=True)

    # --- D. Subtle vertical weathering streaks (rainwash & vertical cleavage scratches) ---
    mp_vert = nt.nodes.new("ShaderNodeMapping")
    mp_vert.inputs["Scale"].default_value = (1.6, 1.6, 0.22)
    L(geo.outputs["Position"], mp_vert.inputs["Vector"])
    nz_vert = nt.nodes.new("ShaderNodeTexNoise")
    nz_vert.inputs["Scale"].default_value = 1.1
    nz_vert.inputs["Detail"].default_value = 3.0
    nz_vert.inputs["Roughness"].default_value = 0.55
    L(mp_vert.outputs["Vector"], nz_vert.inputs["Vector"])
    vert_streak = _remap(nt, nz_vert.outputs["Fac"], 0.28, 0.72, 0.86, 1.10, clamp=True)

    # --- 1. Base cool-slate stone x strata x wave layers x broad wash x vertical streaks x block tone ---
    base_rgb = (*_hex_lin(base_hex), 1.0)
    col = _mix_rgba(nt, base_rgb, strata_pat, 'MULTIPLY', 0.85)
    col = _mix_rgba(nt, col, wave_tone, 'MULTIPLY', 0.80)
    col = _mix_rgba(nt, col, wave_seam, 'MULTIPLY', 0.75)
    col = _mix_rgba(nt, col, broad_wash, 'MULTIPLY', 1.0)
    col = _mix_rgba(nt, col, vert_streak, 'MULTIPLY', 0.75)
    col = _mix_rgba(nt, col, tooth_pat, 'MULTIPLY', 0.85)

    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "tone"
    col = _mix_rgba(nt, col, ca.outputs["Color"], 'MULTIPLY', 1.0)

    # --- 2. Upward-slanted dusty stone brightness (Ridge Line upper-bevel light!) ---
    up_bevel = _remap(nt, sep_nrm.outputs["Z"], 0.25, 0.72, 0.0, 0.34, clamp=True)
    col = _mix_rgba(nt, col, (*_hex_lin("#8d8a82"), 1.0), 'MIX', up_bevel)

    # --- 3. Crisp pale weathered bevel ridge highlights (Geometry.Pointiness) ---
    edge_mask = _remap(nt, geo.outputs["Pointiness"], 0.510, 0.565, 0.0, 0.44, clamp=True)
    col = _mix_rgba(nt, col, (*_hex_lin("#a29f97"), 1.0), 'MIX', edge_mask)

    # --- 4. Two-radius Cycles Ambient Occlusion (crisp deep cool-charcoal V-clefts & undercuts!) ---
    ao_tight = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_tight.samples = 16
    ao_tight.only_local = False
    ao_tight.inputs["Distance"].default_value = 0.65
    crev_t = _remap(nt, ao_tight.outputs["AO"], 0.14, 0.90, 0.22, 1.0, clamp=True)
    col = _mix_rgba(nt, (*_hex_lin("#1c2028"), 1.0), col, 'MIX', crev_t)

    ao_broad = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_broad.samples = 16
    ao_broad.only_local = False
    ao_broad.inputs["Distance"].default_value = 2.6
    broad_ao = _remap(nt, ao_broad.outputs["AO"], 0.10, 0.96, 0.64, 1.0, clamp=True)
    col = _mix_rgba(nt, col, broad_ao, 'MULTIPLY', 1.0)

    # --- 5. SEAMLESS FOREST GRASS CAP & CREEPING MOSS OVER FLAT STONE TOPS ---
    turf_col, _ = _shared_forest_turf_color(nt, geo)

    nz_moss = nt.nodes.new("ShaderNodeTexNoise")
    nz_moss.inputs["Scale"].default_value = 0.62
    nz_moss.inputs["Detail"].default_value = 4.5
    nz_moss.inputs["Roughness"].default_value = 0.62
    L(geo.outputs["Position"], nz_moss.inputs["Vector"])
    moss_jitter = _remap(nt, nz_moss.outputs["Fac"], 0.22, 0.78, -0.16, 0.16, clamp=True)
    up_noisy = _math(nt, 'ADD', sep_nrm.outputs["Z"], moss_jitter)

    if is_boulder:
        # Base boulders: mostly bare chiseled stone with subtle mossy top caps
        turf_fac = _math(nt, 'MULTIPLY', _remap(nt, up_noisy, 0.76, 0.92, 0.0, 1.0, clamp=True), 0.50, clamp=True)
        drip_moss_fac = _math(nt, 'MULTIPLY', _remap(nt, up_noisy, 0.52, 0.76, 0.0, 1.0, clamp=True), 0.24, clamp=True)
    else:
        z_terrace = _remap(nt, sep_pos.outputs["Z"], 1.5, 2.6, 0.35, 1.0, clamp=True)
        turf_fac = _math(nt, 'MULTIPLY', _remap(nt, up_noisy, 0.66, 0.80, 0.0, 1.0, clamp=True), z_terrace, clamp=True)
        # Creeping dark forest moss hugging the cliff rim & upper vertical crevices
        rim_zone = _remap(nt, up_noisy, 0.36, 0.68, 0.0, 1.0, clamp=True)
        rim_height = _remap(nt, sep_pos.outputs["Z"], 2.0, 5.5, 0.32, 0.80, clamp=True)
        drip_moss_fac = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', rim_zone, rim_height), 0.65, clamp=True)

    moss_rim_col = _mix_rgba(nt, (*_hex_lin("#3a5022"), 1.0), (*_hex_lin("#4a4530"), 1.0), 'MIX', _remap(nt, nz_broad.outputs["Fac"], 0.3, 0.7, 0.0, 0.45))
    col = _mix_rgba(nt, col, moss_rim_col, 'MIX', drip_moss_fac)
    col = _mix_rgba(nt, col, turf_col, 'MIX', turf_fac)

    # --- 6. Damp mossy-earth grounding at cliff foot (Z = 0..1.3 m) ---
    base_h = _remap(nt, sep_pos.outputs["Z"], 0.0, 1.30, 1.0, 0.0, clamp=True)
    base_break = _remap(nt, nz_broad.outputs["Fac"], 0.25, 0.75, 0.45, 1.0, clamp=True)
    base_fac = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', base_h, base_break), 0.46, clamp=True)
    col = _mix_rgba(nt, col, (*_hex_lin("#41472e"), 1.0), 'MIX', base_fac)

    L(col, bsdf.inputs["Base Color"])

    # --- 7. Strictly matte roughness (0.90-0.98) & zero metallic ---
    rough_stone = _remap(nt, nz_tooth.outputs["Fac"], 0.2, 0.8, 0.90, 0.98, clamp=True)
    rough_final = _math(nt, 'MAXIMUM', rough_stone, _math(nt, 'MULTIPLY', turf_fac, 0.96), clamp=True)
    L(rough_final, bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    # --- 8. Clean painterly rock strata + gentle stone relief -> baked Tangent Normal Map! ---
    h_stone = _math(
        nt, 'ADD',
        _math(nt, 'ADD', _math(nt, 'MULTIPLY', bw_strata.outputs["Val"], 0.62), _math(nt, 'MULTIPLY', wave.outputs["Fac"], 0.24)),
        _math(nt, 'MULTIPLY', nz_tooth.outputs["Fac"], 0.18),
    )
    stone_bump_str = _remap(nt, turf_fac, 0.0, 1.0, 0.32, 0.10, clamp=True)
    bump = nt.nodes.new("ShaderNodeBump")
    L(stone_bump_str, bump.inputs["Strength"])
    bump.inputs["Distance"].default_value = 0.075
    L(h_stone, bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])

    m.diffuse_color = base_rgb
    return m


def build_turf_material(name):
    """Embedded forest terrace turf material matching the cliff stone top cap 1:1.
    Steep buried skirt sides (Normal.Z < 0.6) switch to dark slate stone so no vertical
    green turf ever peeks out inside a rear rock cleft."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt, bsdf, _ = _clear_tree(m)
    L = nt.links.new

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_nrm.inputs["Vector"])

    turf_col, tex_grass = _shared_forest_turf_color(nt, geo)
    nt.nodes.active = tex_grass

    # Steep skirt faces fall back cleanly to dark shadowed slate stone
    top_mask = _remap(nt, sep_nrm.outputs["Z"], 0.45, 0.72, 0.0, 1.0, clamp=True)
    col = _mix_rgba(nt, (*_hex_lin("#3a3d42"), 1.0), turf_col, 'MIX', top_mask)

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.only_local = False
    ao.inputs["Distance"].default_value = 0.75
    ao_dark = _remap(nt, ao.outputs["AO"], 0.15, 0.95, 0.68, 1.0, clamp=True)
    col = _mix_rgba(nt, col, ao_dark, 'MULTIPLY', 1.0)

    L(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.97
    bsdf.inputs["Metallic"].default_value = 0.0

    nz_tuft = nt.nodes.new("ShaderNodeTexNoise")
    nz_tuft.inputs["Scale"].default_value = 4.2
    nz_tuft.inputs["Detail"].default_value = 4.0
    L(geo.outputs["Position"], nz_tuft.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.10
    bump.inputs["Distance"].default_value = 0.04
    L(nz_tuft.outputs["Fac"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])

    m.diffuse_color = (*_hex_lin("#586e2d"), 1.0)
    return m


def apply_materials(sc, names, scene_prefix="Byliny_Cliff_Sample"):
    stone_objs = [n for n in names if "turf" not in n.lower()]
    tone_stats = write_block_tones(stone_objs, seed=29)
    build_stone_material(f"{scene_prefix}_stone", base_hex="#636568", is_boulder=False)
    build_stone_material(f"{scene_prefix}_boulder", base_hex="#5c5e61", is_boulder=True)
    build_turf_material(f"{scene_prefix}_turf")
    return tone_stats
