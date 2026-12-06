# Layered Blender PBR materials, foliage-preserving bake (1024px leaf atlas + 512px bark),
# pure GLB export (preserving custom dome split normals & COLOR_0 occlusion), and EEVEE beauty
# renders for the Byliny flagship wild hazel woodland bush (`bush_hazel_01`).
#
# Run via background Blender:
#   blender --background --factory-startup work/calib.blend --python <scripts>/run_parts.py --
#           <asset_dir> <out_dir> all <asset_dir>/materials.py

import json
import math
import os
import struct
import bpy
import bmesh
import numpy as np
from mathutils import Vector

FOLIAGE_SRC = FOLIAGE_ATLAS  # from dims.py: .../fairytale_rus/foliage_hazel/color.png
BARK_LIB = r"c:\projects\kuznya-mirov\art\transport\textures\Bark014"

LEAF_SIZE = 1024
BARK_SIZE = 512
LEAF_ALPHA_CUTOFF = 0.42

BAKE = {
    "leaf_size": LEAF_SIZE,
    "bark_size": BARK_SIZE,
    "samples": 16,
    "ao_samples": 16,
    "ao_dist": 0.55,
    "ao_floor_z": 0.0,
    "normal": True,
    "ao": True,
    "device": "CPU",
}


# ---------------------------------------------------------------------------
# Image & botanical signal helpers (NumPy — used only for spatial convolutions
# & clean zero-fringe RGB edge bleeding around alpha cutouts)
# ---------------------------------------------------------------------------

def _box_blur(arr, radius):
    """Fast separable box blur on 2D float32 array (H, W) with edge clamping."""
    if radius <= 0:
        return arr.astype(np.float32, copy=True)
    k = 2 * radius + 1
    out = arr.astype(np.float32, copy=True)
    for axis in (0, 1):
        pad_w = [(radius, radius), (0, 0)] if axis == 0 else [(0, 0), (radius, radius)]
        p = np.pad(out, pad_w, mode="edge")
        cs = np.cumsum(p, axis=axis, dtype=np.float64)
        if axis == 0:
            z = np.zeros((1, out.shape[1]), dtype=np.float64)
            cs = np.concatenate([z, cs], axis=0)
            out = ((cs[k:] - cs[:-k]) / k).astype(np.float32)
        else:
            z = np.zeros((out.shape[0], 1), dtype=np.float64)
            cs = np.concatenate([z, cs], axis=1)
            out = ((cs[:, k:] - cs[:, :-k]) / k).astype(np.float32)
    return out


def _gauss_approx(arr, radius):
    """3-pass separable box blur approximating a clean Gaussian kernel."""
    x = arr
    for _ in range(3):
        x = _box_blur(x, radius)
    return x


def _dilate_rgb(rgb, valid_mask, passes=48):
    """Iterative 8-neighbor average RGB bleed outward from `valid_mask` (H, W) into all invalid
    pixels so mipmaps and bilinear filtering around alpha edges have zero bright/white fringe."""
    out = rgb.astype(np.float32, copy=True)
    known = valid_mask.astype(bool, copy=True)
    h, w = known.shape
    offsets = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    weights = (1.0, 1.0, 1.0, 1.0, 0.707, 0.707, 0.707, 0.707)

    for _ in range(passes):
        if known.all():
            break
        acc = np.zeros_like(out)
        wsum = np.zeros((h, w), dtype=np.float32)
        for (dy, dx), wt in zip(offsets, weights):
            src_y0 = max(0, -dy)
            src_y1 = h - max(0, dy)
            src_x0 = max(0, -dx)
            src_x1 = w - max(0, dx)
            dst_y0 = max(0, dy)
            dst_y1 = h - max(0, -dy)
            dst_x0 = max(0, dx)
            dst_x1 = w - max(0, -dx)
            mk = known[src_y0:src_y1, src_x0:src_x1]
            m_f = mk.astype(np.float32) * wt
            acc[dst_y0:dst_y1, dst_x0:dst_x1] += out[src_y0:src_y1, src_x0:src_x1] * m_f[..., None]
            wsum[dst_y0:dst_y1, dst_x0:dst_x1] += m_f
        fill = (~known) & (wsum > 1e-6)
        if not fill.any():
            break
        out[fill] = acc[fill] / wsum[fill, None]
        known[fill] = True

    if (~known).any() and known.any():
        out[~known] = out[known].mean(axis=0)
    return out


def _build_botanical_aux_image(src_img):
    """Derive 3 spatial botanical helper channels from `foliage_hazel/color.png` for the Blender
    Cycles leaf shader node tree (Non-Color RGBA image):
      R = serrated leaf-edge rim / twig distance mask (0 interior .. 1 outer rim)
      G = sprig-level botanical micro-AO (0.72..1.0: shaded twig junctions/leaf bases, bright blades)
      B = multi-scale normalized leaf venation & midrib height (0.0 recessed .. 1.0 raised vein/blade)
      A = cylindrical twig height profile (0 outside twig .. 1 twig centerline)."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4)
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]
    opaque = alpha >= LEAF_ALPHA_CUTOFF

    lin = _srgb_to_linear(srgb).astype(np.float32)
    lum = (lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))

    # Identify woody twigs & petioles: dark brown (low linear lum, low green excess)
    twig_raw = opaque & (lum < 0.050) & ((srgb[..., 1] - srgb[..., 0]) < 0.035)
    twig_f = twig_raw.astype(np.float32)

    # 1. Edge rim mask (R): how close a leaf pixel sits to transparent space (serrated margins)
    alpha_blur_edge = _gauss_approx(opaque.astype(np.float32), 2)
    rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)

    # 2. Sprig-level micro-AO (G): shaded near twig junctions, petiole bases & dense inner overlaps
    twig_prox = _gauss_approx(twig_f, 7)
    twig_prox = np.clip(twig_prox / max(1e-4, np.percentile(twig_prox[opaque], 98)), 0.0, 1.0)
    density = _gauss_approx(opaque.astype(np.float32), 18)
    # Deep interior of a dense cluster + near twigs -> darker; airy blade tips -> 1.0
    dark_local = np.clip((0.11 - lum) / 0.09, 0.0, 1.0)
    ao_dip = 0.16 * twig_prox + 0.09 * np.clip((density - 0.50) / 0.45, 0.0, 1.0) + 0.06 * dark_local
    sprig_ao = np.clip(1.0 - ao_dip, 0.72, 1.0)
    sprig_ao = _dilate_rgb(sprig_ao[..., None], opaque, passes=16)[..., 0]

    # 3. Crisp leaf venation & midrib height (B): multi-scale high-pass on bled luminance
    # Bleed luminance first so alpha boundaries NEVER create fake edge halos in the high-pass!
    lum_bled = _dilate_rgb(lum[..., None], opaque, passes=12)[..., 0]
    blur_fine = _gauss_approx(lum_bled, 2)
    blur_med = _gauss_approx(lum_bled, 6)
    blur_wide = _gauss_approx(lum_bled, 14)
    # In hazel leaves, midribs & lateral veins appear as crisp lighter/darker tonal grooves across blades
    hp_fine = lum_bled - blur_fine
    hp_med = blur_fine - blur_med
    hp_wide = blur_med - blur_wide
    vein_sig = 1.60 * hp_fine + 0.95 * hp_med + 0.45 * hp_wide
    # Normalize robustly against opaque blade standard deviation
    leaf_only = opaque & (~twig_raw)
    std_v = float(np.std(vein_sig[leaf_only])) if leaf_only.any() else 0.02
    vein_h = np.clip(0.5 + vein_sig / max(1e-4, 4.2 * std_v), 0.0, 1.0)
    # Slight smooth pillowing across each individual leaf blade from edge inward
    blade_pillow = np.clip(_gauss_approx(opaque.astype(np.float32), 5), 0.0, 1.0)
    vein_h = np.clip(0.76 * vein_h + 0.24 * blade_pillow, 0.0, 1.0)

    # 4. Cylindrical twig profile (A): smooth rounded dome across twig widths
    twig_dome = np.clip(_gauss_approx(twig_f, 2) * 1.45, 0.0, 1.0)

    aux = bpy.data.images.get("_bh_leaf_aux")
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new("_bh_leaf_aux", w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, twig_dome], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


# ---------------------------------------------------------------------------
# Layered Blender node materials (source shaders before Cycles bake)
# ---------------------------------------------------------------------------

def _nt_helpers(nt):
    L = nt.links.new

    def math_(op, a, b=0.0, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
            if isinstance(val, (int, float)):
                sock.default_value = float(val)
            else:
                L(val, sock)
        return n.outputs[0]

    def remap(v, a, b, c, d, clamp=True):
        n = nt.nodes.new("ShaderNodeMapRange")
        n.clamp = clamp
        if isinstance(v, (int, float)):
            n.inputs["Value"].default_value = float(v)
        else:
            L(v, n.inputs["Value"])
        n.inputs["From Min"].default_value = float(a)
        n.inputs["From Max"].default_value = float(b)
        n.inputs["To Min"].default_value = float(c)
        n.inputs["To Max"].default_value = float(d)
        return n.outputs[0]

    def mix_rgba(a, b, fac, blend="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        n.clamp_factor = True
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = float(fac)
        else:
            L(fac, n.inputs[0])
        for sock, val in ((n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(val, tuple):
                sock.default_value = val
            else:
                L(val, sock)
        return n.outputs[2]

    def mix_float(a, b, fac):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        n.clamp_factor = True
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = float(fac)
        else:
            L(fac, n.inputs[0])
        for sock, val in ((n.inputs[2], a), (n.inputs[3], b)):
            if isinstance(val, (int, float)):
                sock.default_value = float(val)
            else:
                L(val, sock)
        return n.outputs[0]

    return L, math_, remap, mix_rgba, mix_float


def _build_leaf_source_material(src_img, aux_img):
    """Build layered procedural+botanical Blender node material on the 1x1 bake plane to bake
    1024x1024 Color, Tangent Normal, and ORM maps for `Byliny_BushHazel_leaf`."""
    m = bpy.data.materials.get("_BH_leaf_bake_src") or bpy.data.materials.new("_BH_leaf_bake_src")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L, math_, remap, mix_rgba, mix_float = _nt_helpers(nt)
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

    # Detect woody twigs in shader nodes: dark luminance + low green excess
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(t_col.outputs["Color"], bw.inputs["Color"])
    sep_rgb = nt.nodes.new("ShaderNodeSeparateColor")
    L(t_col.outputs["Color"], sep_rgb.inputs["Color"])
    green_ex = math_("SUBTRACT", sep_rgb.outputs["Green"], sep_rgb.outputs["Red"])
    is_dark = remap(bw.outputs["Val"], 0.032, 0.062, 1.0, 0.0)
    not_green = remap(green_ex, 0.002, 0.025, 1.0, 0.0)
    twig_mask = math_("MAXIMUM", math_("MULTIPLY", is_dark, not_green, clamp=True),
                      remap(twig_dome, 0.18, 0.55, 0.0, 1.0), clamp=True)

    # Organic multi-scale 2D noise for subtle botanical color & waxy sheen breakup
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

    # --- Base Color: preserve rich multi-tone hazel greens & ochre tips, tuned subtly to
    #     muted Slavic early-autumn woodland olive-green (matching ref/front.png under cool sky LIGHT) ---
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Hue"].default_value = 0.487        # gentle warm olive shift so cool #b0c8c6 sky keeps lush green
    hs.inputs["Saturation"].default_value = 0.96  # rich natural woodland saturation without neon
    hs.inputs["Value"].default_value = 1.08       # balanced lift to pair cleanly with COLOR_0 interior AO
    L(t_col.outputs["Color"], hs.inputs["Color"])

    # Slightly tone down brightest warm orange tips so crown ochre reads golden-olive, not peach
    is_gold_tip = math_("MULTIPLY", remap(sep_rgb.outputs["Red"], 0.22, 0.48, 0.0, 1.0),
                        remap(green_ex, -0.15, 0.02, 1.0, 0.0), clamp=True)
    hs_gold = nt.nodes.new("ShaderNodeHueSaturation")
    hs_gold.inputs["Hue"].default_value = 0.512
    hs_gold.inputs["Saturation"].default_value = 0.88
    hs_gold.inputs["Value"].default_value = 0.94
    L(hs.outputs["Color"], hs_gold.inputs["Color"])
    col_bal = mix_rgba(hs.outputs["Color"], hs_gold.outputs["Color"],
                       math_("MULTIPLY", is_gold_tip, 0.55, clamp=True), blend="MIX")

    # Very subtle organic painterly tonal micro-variation (±3.5%)
    col_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_tuned = mix_rgba(col_bal, col_var, 1.0, blend="MULTIPLY")
    # Preserve natural dark woody twigs slightly warmer/deeper
    twig_col = mix_rgba(t_col.outputs["Color"], (*hex_linear("#4a3b2c"), 1.0), 0.28, blend="MIX")
    col_final = mix_rgba(col_tuned, twig_col, twig_mask, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # --- Roughness (G of ORM): waxy semi-matte leaf blades (0.55-0.71), rougher veins (~0.71),
    #     drier serrated rims (0.78-0.84), matte woody twigs (0.80-0.88) ---
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.04, 0.34, 0.57, 0.71)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.055)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_blade = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_blade = remap(r_blade, 0.50, 0.78, 0.55, 0.71)
    # Drier serrated leaf rims
    r_rimmed = mix_float(r_blade, 0.82, math_("MULTIPLY", rim_mask, 0.72, clamp=True))
    # Matte barky twigs
    r_twig = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.80, 0.88)
    r_final = mix_float(r_rimmed, r_twig, twig_mask)
    L(r_final, bsdf.inputs["Roughness"])

    # --- Metallic (B of ORM): strictly 0.0 ---
    bsdf.inputs["Metallic"].default_value = 0.0

    # --- Occlusion (R of ORM, stored temporarily in Emission for clean Cycles EMIT pass):
    #     sprig-level micro-AO (0.72-1.0) + subtle micro-vein trough occlusion ---
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.93, 1.0)
    occ_val = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = remap(occ_val, 0.68, 1.0, 0.72, 1.0)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # --- Tangent-Space Normal: layered Blender Bump stack ---
    # 1. Crisp leaf venation & midrib relief
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = 0.68
    bp_vein.inputs["Distance"].default_value = 0.0036
    L(vein_h, bp_vein.inputs["Height"])

    # 2. Gentle organic leaf-blade undulation (catches soft sunlight across canopy at 60 px/m without grazing glare)
    nz_undul = nt.nodes.new("ShaderNodeTexNoise")
    nz_undul.inputs["Scale"].default_value = 15.0
    nz_undul.inputs["Detail"].default_value = 2.5
    nz_undul.inputs["Roughness"].default_value = 0.42
    L(uv.outputs["UV"], nz_undul.inputs["Vector"])

    bp_undul = nt.nodes.new("ShaderNodeBump")
    bp_undul.inputs["Strength"].default_value = 0.26
    bp_undul.inputs["Distance"].default_value = 0.0055
    L(nz_undul.outputs["Fac"], bp_undul.inputs["Height"])
    L(bp_vein.outputs["Normal"], bp_undul.inputs["Normal"])

    # 3. Rounded cylindrical twig / petiole relief + subtle twig bark grain
    twig_h = math_("ADD", twig_dome, math_("MULTIPLY", nz_fine.outputs["Fac"], 0.14))
    bp_twig = nt.nodes.new("ShaderNodeBump")
    bp_twig.inputs["Strength"].default_value = 0.65
    bp_twig.inputs["Distance"].default_value = 0.0050
    L(twig_h, bp_twig.inputs["Height"])
    L(bp_undul.outputs["Normal"], bp_twig.inputs["Normal"])

    L(bp_twig.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _build_bark_source_material(stems_obj):
    """Build layered dark mossy Slavic woodland hazel bark on `BH_stems` via `role_material()`
    plus subtle wild-hazel horizontal lenticel flecks and fine longitudinal bark fissures."""
    # Per-stem cylindrical grain UVs + per-stem tonal/warmth spread (preserving BH_stems's `occlusion`)
    piece_uv([stems_obj.name], layer="grain", seed=17)
    tone_info = piece_tone(
        [stems_obj.name],
        spread=4.2,
        warm_spread=0.038,
        seed=19,
        ground=0.0,
        ground_h=0.25,
        ground_dark=0.05,   # light base darkening (BH_stems carries lifted COLOR_0 0.85..1.00)
        layer="tone",
    )

    m = role_material(
        "Byliny_BushHazel_bark",
        color="#a48c6e",    # warm mid-dark brown woodland hazel bark (targets L* ~ 22-28 under game light)
        lib=BARK_LIB,
        scale=0.34,         # fine-fissured scale suited to 1.5-6 cm hazel stems
        contrast=1.04,
        rough=(0.78, 0.94),
        metal=0.0,
        tone="tone",
        ao=0.14,
        ao_dist=0.24,
        ao_local=False,
        ground=0.0,
        uv="grain",
        names=[stems_obj.name],
        preserve_color=True,
        tint_strength=0.68,
        variation=0.14,
        crevice={"color": "#544533", "amount": 0.16, "dist": 0.22, "local": False, "rough_boost": 0.06},
        edge_wear={"color": "#bda485", "amount": 0.24, "rough_delta": -0.04, "low": 0.506, "high": 0.562},
        moss={
            "color": "#586d34",
            "height": 0.25,
            "up_weight": 0.30,
            "crevice_weight": 0.22,
            "amount": 0.58,
            "rough": 0.94,
        },
        normal_strength=1.22,
        bump_strength=0.26,
        bump_distance=0.0045,
        rough_variation=0.06,
    )

    # Extend node tree with characteristic fine horizontal wild-hazel bark lenticel flecks
    nt = m.node_tree
    bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
    L, math_, remap, mix_rgba, mix_float = _nt_helpers(nt)

    col_in = bsdf.inputs["Base Color"].links[0].from_socket
    nrm_in = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else None

    um = nt.nodes.new("ShaderNodeUVMap")
    um.uv_map = "grain"
    mp_lent = nt.nodes.new("ShaderNodeMapping")
    # Stretched across stem circumference (V), tight along stem length (U) -> subtle hazel lenticels
    mp_lent.inputs["Scale"].default_value = (42.0, 5.5, 1.0)
    L(um.outputs["UV"], mp_lent.inputs["Vector"])

    nz_lent = nt.nodes.new("ShaderNodeTexNoise")
    nz_lent.inputs["Scale"].default_value = 1.6
    nz_lent.inputs["Detail"].default_value = 3.0
    nz_lent.inputs["Roughness"].default_value = 0.55
    L(mp_lent.outputs["Vector"], nz_lent.inputs["Vector"])

    lent_mask = remap(nz_lent.outputs["Fac"], 0.66, 0.79, 0.0, 0.24)
    col_with_lent = mix_rgba(col_in, (*hex_linear("#bda78a"), 1.0), lent_mask, blend="MIX")
    L(col_with_lent, bsdf.inputs["Base Color"])

    if nrm_in is not None:
        bp_lent = nt.nodes.new("ShaderNodeBump")
        bp_lent.inputs["Strength"].default_value = 0.16
        bp_lent.inputs["Distance"].default_value = 0.0025
        L(lent_mask, bp_lent.inputs["Height"])
        L(nrm_in, bp_lent.inputs["Normal"])
        L(bp_lent.outputs["Normal"], bsdf.inputs["Normal"])

    return m, tone_info


def apply(sc, names):
    """Build layered source materials for `BH_stems` and `BH_foliage` (for standard pipeline compatibility)."""
    by_name = {o.name: o for o in objs_of(names)}
    stems = by_name["BH_stems"]
    _, tone_info = _build_bark_source_material(stems)
    return tone_info


# ---------------------------------------------------------------------------
# Cycles Baking (1024px leaf atlas plane + 512px bark stems)
# ---------------------------------------------------------------------------

def _bake_leaf_atlas(sc, out_dir, samples=16, device="auto"):
    """Bake 1024x1024 PBR leaf atlas maps (Color RGBA with zero-fringe RGB bleed, OpenGL Tangent
    Normal, and packed ORM) via Cycles on a clean 1x1 orthographic plane."""
    os.makedirs(out_dir, exist_ok=True)
    src_img = bpy.data.images.load(FOLIAGE_SRC, check_existing=True)
    src_img.colorspace_settings.is_data = False
    aux_img, src_alpha, opaque_mask = _build_botanical_aux_image(src_img)
    src_mat = _build_leaf_source_material(src_img, aux_img)

    # Create clean 1x1 quad plane in XY facing +Z (tangent = +X, bitangent = +Y, normal = +Z)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((0.0, 0.0, 0.0))
    v1 = bm.verts.new((1.0, 0.0, 0.0))
    v2 = bm.verts.new((1.0, 1.0, 0.0))
    v3 = bm.verts.new((0.0, 1.0, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, uv_pt in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv_pt
    me = bpy.data.meshes.new("_bh_leaf_plane_me")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(src_mat)
    me.uv_layers["UVMap"].active = True
    me.uv_layers["UVMap"].active_render = True
    plane = bpy.data.objects.new("_bh_leaf_plane", me)
    cs, vl = bpy.context.scene, bpy.context.view_layer
    cs.collection.objects.link(plane)
    r = cs.render
    keep = dict(engine=r.engine, device=cs.cycles.device, samples=cs.cycles.samples)
    prev_hide = {o: o.hide_render for o in cs.objects}

    paths = {
        "color": os.path.join(out_dir, "bush_hazel_leaf_color.png"),
        "normal": os.path.join(out_dir, "bush_hazel_leaf_normal.png"),
        "orm": os.path.join(out_dir, "bush_hazel_leaf_orm.png"),
    }
    used_device = "CPU"
    try:
        for o in cs.objects:
            o.hide_render = (o is not plane)
        for o in vl.objects:
            o.select_set(False)
        plane.select_set(True)
        vl.objects.active = plane

        r.engine = 'CYCLES'
        used_device = _configure_cycles_device(cs, device)

        def _run(fn, *args):
            nonlocal used_device
            try:
                fn(*args)
            except RuntimeError:
                if cs.cycles.device == 'GPU':
                    cs.cycles.device = 'CPU'
                    used_device = "CPU(fallback)"
                    fn(*args)
                else:
                    raise

        c_img = bpy.data.images.new("_bh_leaf_col_raw", LEAF_SIZE, LEAF_SIZE, alpha=False)
        c_img.colorspace_settings.is_data = False
        _run(_bake_pass, cs, plane, c_img, "Base Color", samples)

        r_img = bpy.data.images.new("_bh_leaf_rgh_raw", LEAF_SIZE, LEAF_SIZE, alpha=False)
        r_img.colorspace_settings.is_data = True
        _run(_bake_pass, cs, plane, r_img, "Roughness", max(4, samples // 2))

        o_raw = bpy.data.images.new("_bh_leaf_occ_raw", LEAF_SIZE, LEAF_SIZE, alpha=False)
        o_raw.colorspace_settings.is_data = True
        _run(_bake_pass, cs, plane, o_raw, "Emission Color", max(4, samples // 2))

        n_img = bpy.data.images.new("_bh_leaf_nrm_raw", LEAF_SIZE, LEAF_SIZE, alpha=False)
        n_img.colorspace_settings.is_data = True
        _run(_bake_native_pass, cs, plane, n_img, 'NORMAL', max(4, samples // 2))

        # --- Post-process Color RGBA: keep exact source Alpha + clean RGB edge bleed ---
        c_px = np.empty(LEAF_SIZE * LEAF_SIZE * 4, np.float32)
        c_img.pixels.foreach_get(c_px)
        c_rgb = c_px.reshape(LEAF_SIZE, LEAF_SIZE, 4)[..., :3]
        # Bleed from firmly opaque pixels (alpha >= 0.55) first so semi-transparent boundary pixels
        # never pull any stale background hue into adjacent transparent texels
        firm_mask = src_alpha >= 0.55
        c_bled = _dilate_rgb(c_rgb, firm_mask, passes=48)
        # Keep genuine shaded pixels inside >= 0.42, bled colors outside
        c_final_rgb = np.where(opaque_mask[..., None], c_rgb, c_bled)
        c_rgba = np.concatenate([np.clip(c_final_rgb, 0.0, 1.0), src_alpha[..., None]], axis=-1)

        out_col = bpy.data.images.new("bush_hazel_leaf_color", LEAF_SIZE, LEAF_SIZE, alpha=True)
        out_col.colorspace_settings.is_data = False
        out_col.pixels.foreach_set(c_rgba.ravel())
        out_col.filepath_raw, out_col.file_format = paths["color"], 'PNG'
        out_col.save()

        # --- Post-process Normal: bleed valid opaque normals outward to prevent mip edge dark seams ---
        n_px = np.empty(LEAF_SIZE * LEAF_SIZE * 4, np.float32)
        n_img.pixels.foreach_get(n_px)
        n_rgb = n_px.reshape(LEAF_SIZE, LEAF_SIZE, 4)[..., :3]
        n_bled = _dilate_rgb(n_rgb, firm_mask, passes=24)
        n_final = np.where(opaque_mask[..., None], n_rgb, n_bled)
        # Renormalize tangent vectors to unit length in [0,1] encoding
        nv = n_final * 2.0 - 1.0
        nlen = np.linalg.norm(nv, axis=-1, keepdims=True)
        nv = np.where(nlen > 1e-4, nv / np.maximum(nlen, 1e-4), np.array([0.0, 0.0, 1.0], np.float32))
        n_rgba = np.ones((LEAF_SIZE, LEAF_SIZE, 4), np.float32)
        n_rgba[..., :3] = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)

        out_nrm = bpy.data.images.new("bush_hazel_leaf_normal", LEAF_SIZE, LEAF_SIZE, alpha=False)
        out_nrm.colorspace_settings.is_data = True
        out_nrm.pixels.foreach_set(n_rgba.ravel())
        out_nrm.filepath_raw, out_nrm.file_format = paths["normal"], 'PNG'
        out_nrm.save()

        # --- Post-process ORM: R=Occlusion (0.72-1.0), G=Roughness (0.55-0.88), B=0.0 ---
        r_px = np.empty(LEAF_SIZE * LEAF_SIZE * 4, np.float32)
        r_img.pixels.foreach_get(r_px)
        r_val = np.clip(r_px.reshape(LEAF_SIZE, LEAF_SIZE, 4)[..., 0], 0.55, 0.88)

        o_px = np.empty(LEAF_SIZE * LEAF_SIZE * 4, np.float32)
        o_raw.pixels.foreach_get(o_px)
        o_val = np.clip(o_px.reshape(LEAF_SIZE, LEAF_SIZE, 4)[..., 0], 0.72, 1.0)

        orm_rgb = np.stack([o_val, r_val, np.zeros_like(r_val)], axis=-1)
        orm_bled = _dilate_rgb(orm_rgb, firm_mask, passes=24)
        orm_final = np.where(opaque_mask[..., None], orm_rgb, orm_bled)
        orm_final[..., 2] = 0.0
        orm_rgba = np.ones((LEAF_SIZE, LEAF_SIZE, 4), np.float32)
        orm_rgba[..., :3] = np.clip(orm_final, 0.0, 1.0)

        out_orm = bpy.data.images.new("bush_hazel_leaf_orm", LEAF_SIZE, LEAF_SIZE, alpha=False)
        out_orm.colorspace_settings.is_data = True
        out_orm.pixels.foreach_set(orm_rgba.ravel())
        out_orm.filepath_raw, out_orm.file_format = paths["orm"], 'PNG'
        out_orm.save()

        # Compute quantitative diagnostics on opaque pixels
        nv_op = nv[opaque_mask]
        tilt_deg = np.degrees(np.arccos(np.clip(nv_op[:, 2], -1.0, 1.0)))
        stats = {
            "size": LEAF_SIZE,
            "device": used_device,
            "opaque_mean_srgb": [round(float(x), 3) for x in c_final_rgb[opaque_mask].mean(axis=0)],
            "transparent_max_srgb": [round(float(x), 3) for x in c_final_rgb[~opaque_mask].max(axis=0)],
            "ao_min_mean_max": [
                round(float(o_val[opaque_mask].min()), 3),
                round(float(o_val[opaque_mask].mean()), 3),
                round(float(o_val[opaque_mask].max()), 3),
            ],
            "rough_p05_mean_p95": [
                round(float(np.percentile(r_val[opaque_mask], 5)), 3),
                round(float(r_val[opaque_mask].mean()), 3),
                round(float(np.percentile(r_val[opaque_mask], 95)), 3),
            ],
            "normal_mean_tilt_deg": round(float(tilt_deg.mean()), 2),
            "normal_p95_tilt_deg": round(float(np.percentile(tilt_deg, 95)), 2),
            "paths": paths,
        }

        for tmp_img in (c_img, r_img, o_raw, n_img, aux_img):
            if tmp_img is not None and tmp_img.users == 0:
                bpy.data.images.remove(tmp_img)
    finally:
        r.engine, cs.cycles.device, cs.cycles.samples = keep["engine"], keep["device"], keep["samples"]
        for o, was_h in prev_hide.items():
            try:
                o.hide_render = was_h
            except ReferenceError:
                pass
        bpy.data.objects.remove(plane, do_unlink=True)
        bpy.data.meshes.remove(me)
        if src_mat.users == 0:
            bpy.data.materials.remove(src_mat)

    return out_col, out_nrm, out_orm, stats


def _make_wired_leaf_material(col_img, nrm_img, orm_img, name="Byliny_BushHazel_leaf"):
    """Wire clean glTF-ready PBR material for `BH_foliage`:
      Base Color <- bush_hazel_leaf_color.png (Color)
      Alpha      <- ShaderNodeMath(GREATER_THAN, 0.42) from Color Alpha (glTF alphaMode: MASK)
      Roughness  <- SeparateColor.Green from ORM
      Metallic   <- SeparateColor.Blue  from ORM (0.0 -> shares single ORM texture cleanly in glTF!)
      Occlusion  <- SeparateColor.Red   from ORM via `glTF Material Output`
      Normal     <- ShaderNodeNormalMap(Strength=0.65) from Tangent Normal
      surface_render_method = 'DITHERED', use_backface_culling = False (`doubleSided: true`)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = 'DITHERED'
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    L = nt.links.new
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = col_img
    nt.nodes.active = tc
    L(tc.outputs["Color"], bsdf.inputs["Base Color"])

    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = 'GREATER_THAN'
    L(tc.outputs["Alpha"], gt.inputs[0])
    gt.inputs[1].default_value = float(LEAF_ALPHA_CUTOFF)
    L(gt.outputs["Value"], bsdf.inputs["Alpha"])

    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = orm_img
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(to.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs["Green"], bsdf.inputs["Roughness"])
    L(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    g_occ = nt.nodes.new("ShaderNodeGroup")
    g_occ.node_tree = _gltf_output()
    L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nrm_img
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.space = 'TANGENT'
    nm.inputs["Strength"].default_value = 0.65
    L(tn.outputs["Color"], nm.inputs["Color"])
    L(nm.outputs["Normal"], bsdf.inputs["Normal"])

    m["bm_role"] = True
    return m


def _bake_bark_stems(sc, stems_src, foliage_occluder, out_dir, samples=16, ao_samples=16,
                     ao_dist=0.55, device="auto"):
    """Bake `BH_stems` into a clean baked mesh object with packed 512x512 UVs and 512x512
    Color + Tangent Normal + ORM maps (`doubleSided: false`), using `foliage_occluder` + ground
    plane for authentic Cycles canopy & root-cluster AO."""
    os.makedirs(out_dir, exist_ok=True)
    # Build source layered bark shader on `stems_src`
    _, tone_info = _build_bark_source_material(stems_src)

    # Clone `stems_src` preserving its `occlusion` vertex color attribute (and all geometry)
    me = stems_src.data.copy()
    me.name = "BH_stems_baked_mesh"
    baked_stems = bpy.data.objects.new("BH_stems_baked_tmp", me)
    baked_stems.matrix_world = stems_src.matrix_world.copy()

    cs, vl = bpy.context.scene, bpy.context.view_layer
    cs.collection.objects.link(baked_stems)
    linked_occ_in_cs = False
    if foliage_occluder is not None and foliage_occluder.name not in cs.collection.objects:
        cs.collection.objects.link(foliage_occluder)
        linked_occ_in_cs = True
    r = cs.render
    keep = dict(engine=r.engine, device=cs.cycles.device, samples=cs.cycles.samples, world=cs.world)
    prev_hide = {o: o.hide_render for o in cs.objects}

    paths = {
        "color": os.path.join(out_dir, "bush_hazel_bark_color.png"),
        "normal": os.path.join(out_dir, "bush_hazel_bark_normal.png"),
        "orm": os.path.join(out_dir, "bush_hazel_bark_orm.png"),
    }
    used_device = "CPU"
    w_ao = None
    g_plane = None
    try:
        # Pack clean non-overlapping "bake" UV map on `baked_stems` (keep "grain" for source shader sampling)
        for o in vl.objects:
            o.select_set(False)
        baked_stems.select_set(True)
        vl.objects.active = baked_stems
        bake_uv = me.uv_layers.get("bake") or me.uv_layers.new(name="bake")
        me.uv_layers.active = bake_uv

        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
            correct_aspect=True, scale_to_bounds=False,
        )
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.006, shape_method='CONCAVE')
        bpy.ops.object.mode_set(mode='OBJECT')

        uv_area, world_area = _uv_stats(me, "bake")
        ppm = round(BARK_SIZE * math.sqrt(uv_area / max(1e-6, world_area)), 1)

        # Hide everything except `baked_stems`, `foliage_occluder` (alpha-masked canopy!), and ground plane
        for o in cs.objects:
            o.hide_render = True
        baked_stems.hide_render = False
        if foliage_occluder is not None:
            foliage_occluder.hide_render = False

        # Ground plane for root-cluster contact AO
        pm = bpy.data.meshes.new("_bh_ao_floor")
        bm_f = bmesh.new()
        bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=20.0)
        for v in bm_f.verts:
            v.co.z = -0.004
        bm_f.to_mesh(pm)
        bm_f.free()
        g_plane = bpy.data.objects.new("_bh_ao_floor", pm)
        cs.collection.objects.link(g_plane)
        g_plane.hide_render = False

        w_ao = bpy.data.worlds.new("_bh_bark_ao_world")
        w_ao.use_nodes = True
        bg = next((n for n in w_ao.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"), None)
        if bg is not None:
            bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            bg.inputs["Strength"].default_value = 1.0
        w_ao.light_settings.distance = float(ao_dist)

        r.engine = 'CYCLES'
        used_device = _configure_cycles_device(cs, device)

        def _run(fn, *args):
            nonlocal used_device
            try:
                fn(*args)
            except RuntimeError:
                if cs.cycles.device == 'GPU':
                    cs.cycles.device = 'CPU'
                    used_device = "CPU(fallback)"
                    fn(*args)
                else:
                    raise

        c_img = bpy.data.images.new("bush_hazel_bark_color", BARK_SIZE, BARK_SIZE, alpha=False)
        c_img.colorspace_settings.is_data = False
        _run(_bake_pass, cs, baked_stems, c_img, "Base Color", samples)
        c_img.filepath_raw, c_img.file_format = paths["color"], 'PNG'
        c_img.save()

        r_img = bpy.data.images.new("_bh_bark_rgh_raw", BARK_SIZE, BARK_SIZE, alpha=False)
        r_img.colorspace_settings.is_data = True
        _run(_bake_pass, cs, baked_stems, r_img, "Roughness", max(4, samples // 2))

        n_img = bpy.data.images.new("bush_hazel_bark_normal", BARK_SIZE, BARK_SIZE, alpha=False)
        n_img.colorspace_settings.is_data = True
        _run(_bake_native_pass, cs, baked_stems, n_img, 'NORMAL', max(4, samples // 2))
        n_img.filepath_raw, n_img.file_format = paths["normal"], 'PNG'
        n_img.save()

        prev_w = cs.world
        cs.world = w_ao
        a_img = bpy.data.images.new("_bh_bark_ao_raw", BARK_SIZE, BARK_SIZE, alpha=False)
        a_img.colorspace_settings.is_data = True
        _run(_bake_native_pass, cs, baked_stems, a_img, 'AO', ao_samples)
        cs.world = prev_w

        # Pack ORM: R = Cycles AO (floored cleanly at 0.66 so stems read warm mid-dark brown L* ~ 22-28),
        #           G = Roughness (0.78-0.94), B = 0.0
        r_px = np.empty(BARK_SIZE * BARK_SIZE * 4, np.float32)
        r_img.pixels.foreach_get(r_px)
        r_arr = np.clip(r_px.reshape(-1, 4)[:, 0], 0.78, 0.94)

        a_px = np.empty(BARK_SIZE * BARK_SIZE * 4, np.float32)
        a_img.pixels.foreach_get(a_px)
        a_arr = np.clip(0.66 + 0.34 * np.clip(a_px.reshape(-1, 4)[:, 0], 0.0, 1.0), 0.0, 1.0)

        orm = np.ones((BARK_SIZE * BARK_SIZE, 4), np.float32)
        orm[:, 0] = a_arr
        orm[:, 1] = r_arr
        orm[:, 2] = 0.0
        o_img = bpy.data.images.new("bush_hazel_bark_orm", BARK_SIZE, BARK_SIZE, alpha=False)
        o_img.colorspace_settings.is_data = True
        o_img.pixels.foreach_set(orm.ravel())
        o_img.filepath_raw, o_img.file_format = paths["orm"], 'PNG'
        o_img.save()

        bpy.data.images.remove(r_img)
        bpy.data.images.remove(a_img)

        # Clean baked mesh attributes: keep ONLY "UVMap" (renamed from "bake") and "occlusion"
        for a in list(me.color_attributes):
            if a.name != "occlusion":
                me.color_attributes.remove(a)
        if "occlusion" in me.color_attributes:
            occ_a = me.color_attributes["occlusion"]
            me.color_attributes.active_color = occ_a
            me.color_attributes.render_color_index = me.color_attributes.find("occlusion")

        for u in list(me.uv_layers):
            if u.name != "bake":
                me.uv_layers.remove(u)
        me.uv_layers["bake"].name = "UVMap"
        me.uv_layers["UVMap"].active = True
        me.uv_layers["UVMap"].active_render = True

        # Clean baked glTF material for `BH_stems` (`doubleSided: false`, opaque)
        bark_mat = bpy.data.materials.new("Byliny_BushHazel_bark_baked_tmp")
        bark_mat.use_nodes = True
        bark_mat.use_backface_culling = True
        nt = bark_mat.node_tree
        bsdf = node_of(bark_mat, "ShaderNodeBsdfPrincipled")
        L = nt.links.new

        tc = nt.nodes.new("ShaderNodeTexImage")
        tc.image = c_img
        nt.nodes.active = tc
        L(tc.outputs["Color"], bsdf.inputs["Base Color"])

        to = nt.nodes.new("ShaderNodeTexImage")
        to.image = o_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        L(to.outputs["Color"], sep.inputs["Color"])
        L(sep.outputs["Green"], bsdf.inputs["Roughness"])
        L(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        g_occ = nt.nodes.new("ShaderNodeGroup")
        g_occ.node_tree = _gltf_output()
        L(sep.outputs["Red"], g_occ.inputs["Occlusion"])

        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = n_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = 'TANGENT'
        nm.inputs["Strength"].default_value = 1.0
        L(tn.outputs["Color"], nm.inputs["Color"])
        L(nm.outputs["Normal"], bsdf.inputs["Normal"])

        me.materials.clear()
        me.materials.append(bark_mat)
        me.update()

        stats = {
            "size": BARK_SIZE,
            "uv_fill": round(uv_area, 3),
            "world_m2": round(world_area, 3),
            "px_per_m": ppm,
            "device": used_device,
            "tone": tone_info,
            "ao_mean": round(float(a_arr.mean()), 3),
            "rough_p05_mean_p95": [
                round(float(np.percentile(r_arr, 5)), 3),
                round(float(r_arr.mean()), 3),
                round(float(np.percentile(r_arr, 95)), 3),
            ],
            "paths": paths,
        }
    finally:
        r.engine, cs.cycles.device, cs.cycles.samples, cs.world = (
            keep["engine"], keep["device"], keep["samples"], keep["world"]
        )
        for o, was_h in prev_hide.items():
            try:
                o.hide_render = was_h
            except ReferenceError:
                pass
        if g_plane is not None:
            pm_ = g_plane.data
            bpy.data.objects.remove(g_plane, do_unlink=True)
            bpy.data.meshes.remove(pm_)
        if w_ao is not None:
            bpy.data.worlds.remove(w_ao)
        if linked_occ_in_cs and foliage_occluder is not None and foliage_occluder.name in cs.collection.objects:
            cs.collection.objects.unlink(foliage_occluder)
        if baked_stems.name in cs.collection.objects:
            cs.collection.objects.unlink(baked_stems)
        sc.collection.objects.link(baked_stems)

    return baked_stems, bark_mat, stats


# ---------------------------------------------------------------------------
# Deep GLB Audit (extends bm_glb.glb_report with material flags, image sizes,
# custom normal preservation check, and VRAM estimate)
# ---------------------------------------------------------------------------

def _png_size(blob):
    if len(blob) >= 24 and blob[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", blob[16:24])
    return None


def _audit_glb(path):
    rep = glb_report(path)
    data = open(path, "rb").read()
    off, js, bin_chunk = 12, None, b""
    while off < len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        chunk = data[off + 8:off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(chunk)
        elif ctype == 0x004E4942:
            bin_chunk = chunk
        off += 8 + clen

    # Detailed material inspection (alphaMode, alphaCutoff, doubleSided, texture image sizes)
    bvs = js.get("bufferViews", [])
    imgs = js.get("images", [])
    texs = js.get("textures", [])
    img_info = []
    for idx, im in enumerate(imgs):
        sz = None
        nbytes = 0
        if "bufferView" in im:
            bv = bvs[im["bufferView"]]
            bo = bv.get("byteOffset", 0)
            bl = bv["byteLength"]
            nbytes = bl
            sz = _png_size(bin_chunk[bo:bo + bl])
        img_info.append({
            "index": idx,
            "name": im.get("name", ""),
            "mime": im.get("mimeType", ""),
            "size": list(sz) if sz else None,
            "kb": round(nbytes / 1024.0, 1),
        })

    detailed_mats = []
    for m in js.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        maps = {}
        for k in ("baseColorTexture", "metallicRoughnessTexture"):
            if k in pbr:
                src_i = texs[pbr[k]["index"]]["source"]
                maps[k] = img_info[src_i]["size"]
        for k in ("normalTexture", "occlusionTexture"):
            if k in m:
                src_i = texs[m[k]["index"]]["source"]
                maps[k] = img_info[src_i]["size"]
        detailed_mats.append({
            "name": m.get("name", ""),
            "alphaMode": m.get("alphaMode", "OPAQUE"),
            "alphaCutoff": m.get("alphaCutoff"),
            "doubleSided": bool(m.get("doubleSided", False)),
            "metallicFactor": pbr.get("metallicFactor"),
            "roughnessFactor": pbr.get("roughnessFactor"),
            "normalScale": m.get("normalTexture", {}).get("scale"),
            "maps": sorted(maps.keys()),
            "map_sizes": maps,
        })

    # Inspect exported mesh primitives & verify custom dome normals on foliage
    accs = js.get("accessors", [])
    prim_info = []
    for mesh in js.get("meshes", []):
        for pi, prim in enumerate(mesh.get("primitives", [])):
            n_acc = accs[prim["attributes"]["NORMAL"]]
            bv = bvs[n_acc["bufferView"]]
            bo = bv.get("byteOffset", 0) + n_acc.get("byteOffset", 0)
            cnt = n_acc["count"]
            n_arr = np.frombuffer(bin_chunk, dtype=np.float32, count=cnt * 3, offset=bo).reshape(cnt, 3)
            # In glTF Y-up, Blender +Z is glTF +Y
            prim_info.append({
                "mesh": mesh.get("name", ""),
                "material": js["materials"][prim["material"]].get("name", "") if "material" in prim else None,
                "attributes": sorted(prim["attributes"].keys()),
                "verts": cnt,
                "tris": accs[prim["indices"]]["count"] // 3 if "indices" in prim else cnt // 3,
                "normal_y_up_mean": round(float(n_arr[:, 1].mean()), 3),
                "normal_y_up_min": round(float(n_arr[:, 1].min()), 3),
            })

    # VRAM estimate: RGBA uncompressed+mipmaps AND BC7/BC5 compressed+mipmaps
    rgba_bytes = 0.0
    bc_bytes = 0.0
    for im in img_info:
        if im["size"]:
            w, h = im["size"]
            rgba_bytes += w * h * 4 * 1.333
            # BC7 / BC5 = 1 byte per pixel (8 bpp) * 1.333 mipmaps
            bc_bytes += w * h * 1.0 * 1.333

    rep["file_kb"] = round(len(data) / 1024.0, 1)
    rep["materials_detail"] = detailed_mats
    rep["images_detail"] = img_info
    rep["primitives_detail"] = prim_info
    rep["vram_rgba_mb"] = round(rgba_bytes / (1024 * 1024), 2)
    rep["vram_bc_mb"] = round(bc_bytes / (1024 * 1024), 2)
    return rep


# ---------------------------------------------------------------------------
# EEVEE preview wiring (post-export ONLY!) & front color/Lab comparison
# ---------------------------------------------------------------------------

def _wire_eevee_preview(materials, leaf_mat_name="Byliny_BushHazel_leaf", sss_weight=0.16):
    """Multiply VertexColor('occlusion') into Base Color on the in-memory render materials
    (matching scene3d.wgsl `in.color.rgb * base_sample.rgb`) and add subtle EEVEE translucency
    on foliage. NEVER call before exporting GLB or saving the pure baked .blend!"""
    for m in materials:
        nt = m.node_tree
        L = nt.links.new
        bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
        src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "occlusion"
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        if src is not None:
            L(src, mul.inputs[6])
        L(vc.outputs["Color"], mul.inputs[7])
        L(mul.outputs[2], bsdf.inputs["Base Color"])
        if m.name == leaf_mat_name and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = float(sss_weight)
            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.012


def _render_eevee_camera(sc, objs, cam, size, out_path, light=None, unlit=False, transparent=True, samples=16):
    """Render `objs` from exact camera `cam` in EEVEE (alpha-cutout faithful!), either lit with
    `light` or unlit pure albedo via temporary Emission swap."""
    r, ee, vs = sc.render, sc.eevee, sc.view_settings
    keep = dict(
        engine=r.engine, x=r.resolution_x, y=r.resolution_y, pct=r.resolution_percentage,
        film=r.film_transparent, fp=r.filepath, ff=r.image_settings.file_format,
        cm=r.image_settings.color_mode, cam=sc.camera, world=sc.world,
        vt=vs.view_transform, look=vs.look, ex=vs.exposure, gam=vs.gamma, curve=vs.use_curve_mapping,
    )
    keep_ee = {k: getattr(ee, k) for k in ("taa_render_samples", "use_raytracing", "shadow_resolution_scale") if hasattr(ee, k)}
    hide = {o.name: o.hide_render for o in sc.objects}
    names_set = {o.name for o in objs}
    made, w, undo_unlit = [], None, []
    try:
        if unlit:
            # Swap Principled -> Emission + Alpha-clip transparent BSDF so unlit albedo preserves exact alpha cutout!
            for o in objs:
                for m in o.data.materials:
                    if m is None or not m.use_nodes or any(u[0] is m for u in undo_unlit):
                        continue
                    nt = m.node_tree
                    L = nt.links.new
                    bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
                    out_n = node_of(m, "ShaderNodeOutputMaterial")
                    old_surf = out_n.inputs["Surface"].links[0].from_socket if out_n.inputs["Surface"].links else None
                    em = nt.nodes.new("ShaderNodeEmission")
                    if bsdf.inputs["Base Color"].links:
                        L(bsdf.inputs["Base Color"].links[0].from_socket, em.inputs["Color"])
                    else:
                        em.inputs["Color"].default_value = bsdf.inputs["Base Color"].default_value
                    added = [em]
                    if bsdf.inputs["Alpha"].links:
                        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                        mx = nt.nodes.new("ShaderNodeMixShader")
                        L(bsdf.inputs["Alpha"].links[0].from_socket, mx.inputs["Fac"])
                        L(tr.outputs["BSDF"], mx.inputs[1])
                        L(em.outputs["Emission"], mx.inputs[2])
                        L(mx.outputs["Shader"], out_n.inputs["Surface"])
                        added += [tr, mx]
                    else:
                        L(em.outputs["Emission"], out_n.inputs["Surface"])
                    undo_unlit.append((m, nt, out_n, old_surf, added))
        else:
            sun_az = light.get("sun_az", -68) if light else -35
            sun_el = light.get("sun_el", 34) if light else 48
            sun = bpy.data.objects.new("_BH_CMP_SUN", bpy.data.lights.new("_BH_CMP_SUN", 'SUN'))
            t = _tint(light.get("sun_color", "#ffffff")) if light else np.ones(3)
            sun.data.color = tuple(t / t.max())
            sun.data.energy = (light.get("sun", 0.93) if light else 0.7) * math.pi * float(t.max())
            sun.data.angle = math.radians(2.0)
            sun.rotation_mode = 'QUATERNION'
            sun.rotation_quaternion = (-_dirv(sun_az, sun_el)).to_track_quat("-Z", "Y")
            sc.collection.objects.link(sun)
            made.append(sun)

            w = bpy.data.worlds.new("_BH_CMP_SKY")
            w.use_nodes = True
            bg = node_of(w, "ShaderNodeBackground")
            nt = w.node_tree
            tc = nt.nodes.new("ShaderNodeTexCoord")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
            up = nt.nodes.new("ShaderNodeMapRange")
            nt.links.new(sep.outputs["Z"], up.inputs["Value"])
            up.inputs["From Min"].default_value, up.inputs["From Max"].default_value = -0.02, 0.02
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = 'RGBA'
            nt.links.new(up.outputs["Result"], mx.inputs[0])
            mx.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
            sky_col = _tint(light.get("sky_color", "#b0c8c6")) * (light.get("sky", 0.48) if light else 0.5)
            mx.inputs[7].default_value = (*sky_col, 1.0)
            if not transparent:
                lp = nt.nodes.new("ShaderNodeLightPath")
                seen = nt.nodes.new("ShaderNodeMix")
                seen.data_type = 'RGBA'
                nt.links.new(lp.outputs["Is Camera Ray"], seen.inputs[0])
                nt.links.new(mx.outputs[2], seen.inputs[6])
                seen.inputs[7].default_value = (*hex_linear("#c9d3dc"), 1.0)
                nt.links.new(seen.outputs[2], bg.inputs["Color"])
            else:
                nt.links.new(mx.outputs[2], bg.inputs["Color"])
            bg.inputs["Strength"].default_value = 1.0
            sc.world = w

        vs.view_transform, vs.look, vs.exposure, vs.gamma = 'Standard', 'None', 0.0, 1.0
        vs.use_curve_mapping = False
        for o in sc.objects:
            if o.type in _RENDERABLE:
                o.hide_render = o.name not in names_set
        r.engine = 'BLENDER_EEVEE'
        if "taa_render_samples" in keep_ee:
            ee.taa_render_samples = samples
        if "use_raytracing" in keep_ee:
            ee.use_raytracing = False
        if "shadow_resolution_scale" in keep_ee:
            ee.shadow_resolution_scale = 0.5
        r.resolution_x, r.resolution_y, r.resolution_percentage = size[0], size[1], 100
        r.film_transparent = transparent
        r.image_settings.file_format = 'PNG'
        r.image_settings.color_mode = 'RGBA'
        r.filepath = out_path
        sc.camera = cam
        bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        for _, nt, out_n, old_surf, added in undo_unlit:
            if old_surf is not None:
                nt.links.new(old_surf, out_n.inputs["Surface"])
            for n in added:
                nt.nodes.remove(n)
        r.engine, r.resolution_x, r.resolution_y = keep["engine"], keep["x"], keep["y"]
        r.resolution_percentage, r.film_transparent, r.filepath = keep["pct"], keep["film"], keep["fp"]
        r.image_settings.file_format, r.image_settings.color_mode = keep["ff"], keep["cm"]
        sc.camera, sc.world = keep["cam"], keep["world"]
        vs.view_transform, vs.look, vs.exposure, vs.gamma = keep["vt"], keep["look"], keep["ex"], keep["gam"]
        vs.use_curve_mapping = keep["curve"]
        for k, v in keep_ee.items():
            setattr(ee, k, v)
        for n, v in hide.items():
            o = sc.objects.get(n)
            if o:
                o.hide_render = v
        for o in made:
            d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if isinstance(d, bpy.types.Light):
                bpy.data.lights.remove(d)
        if w is not None and w.users == 0:
            bpy.data.worlds.remove(w)
    return out_path


def _eevee_material_gates(sc, objs, out_dir, light, game_px_per_m=60.0, game_elev=55.0):
    """Alpha-cutout-accurate EEVEE front comparison (`matcompare_front.png`) + CIE Lab color &
    game-scale spread metrics against `ref/front.png`."""
    out = {"views": {}, "fail": [], "warn": []}
    ref_empties = [o for o in sc.objects if o.get("bm_view") and not o.get("bm_detail_only")]
    for e in ref_empties:
        view = e["bm_view"]
        cam, (w, h) = frame_camera(sc, e, 1024)
        lit_p = _render_eevee_camera(sc, objs, cam, (w, h), os.path.join(out_dir, f"lit_{view}.png"),
                                     light=light, unlit=False, transparent=True, samples=16)
        alb_p = _render_eevee_camera(sc, objs, cam, (w, h), os.path.join(out_dir, f"albedo_{view}.png"),
                                     light=light, unlit=True, transparent=True, samples=8)
        # Render bark-only & leaf-only masks in EEVEE (alpha-cutout accurate!)
        bark_objs = [o for o in objs if "stems" in o.name.lower()]
        leaf_objs = [o for o in objs if "foliage" in o.name.lower()]
        leaf_a = load_rgba(_render_eevee_camera(sc, leaf_objs, cam, (w, h),
                                                os.path.join(out_dir, f"_mask_leaf_{view}.png"),
                                                light=light, unlit=True, transparent=True, samples=4))[..., 3] > 0.5
        bark_a = load_rgba(_render_eevee_camera(sc, bark_objs, cam, (w, h),
                                                os.path.join(out_dir, f"_mask_bark_{view}.png"),
                                                light=light, unlit=True, transparent=True, samples=4))[..., 3] > 0.5
        for p_tmp in (os.path.join(out_dir, f"_mask_leaf_{view}.png"), os.path.join(out_dir, f"_mask_bark_{view}.png")):
            if os.path.exists(p_tmp):
                os.remove(p_tmp)

        lit = load_rgba(lit_p)
        alb = load_rgba(alb_p)
        ref = resize_nearest(load_rgba(e["bm_image"]), w, h)
        refmask = resize_nearest(load_rgba(e["bm_mask"])[..., 0] < 0.5, w, h)

        k = max(1, int(round((w / e["bm_w"]) / game_px_per_m)))
        kv = max(1, int(round(k / math.cos(math.radians(game_elev)))))
        lab_ref, lab_alb, lab_lit = to_lab(ref[..., :3]), to_lab(alb[..., :3]), to_lab(lit[..., :3])
        whole = refmask & (lit[..., 3] > 0.5)

        roles = {}
        if whole.sum() >= 300:
            base_ref, base_lit = lab_ref[..., 0][whole].mean(), lab_lit[..., 0][whole].mean()
            role_masks = {
                "Byliny_BushHazel_leaf": leaf_a & whole,
                "Byliny_BushHazel_bark": bark_a & (~leaf_a) & whole,
            }
            for role, mk in role_masks.items():
                if mk.sum() < 150:
                    continue
                r_ab = lab_ref[mk][:, 1:].mean(0)
                l_ab = lab_lit[mk][:, 1:].mean(0)
                a_ab = lab_alb[mk][:, 1:].mean(0)
                rel = (lab_lit[..., 0][mk].mean() - base_lit) - (lab_ref[..., 0][mk].mean() - base_ref)
                sr = _game_blocks(lab_ref[..., 0], mk, kv, k)
                sm = _game_blocks(lab_lit[..., 0], mk, kv, k)
                ratio = float(sm.std() / sr.std()) if len(sr) > 3 and sr.std() > 0.5 else None
                d_ab_lit = round(float(np.hypot(*(l_ab - r_ab))), 2)
                d_ab_alb = round(float(np.hypot(*(a_ab - r_ab))), 2)
                row = {
                    "px": int(mk.sum()),
                    "ref_hex": _hex(ref[..., :3][mk].mean(0)),
                    "lit_hex": _hex(lit[..., :3][mk].mean(0)),
                    "model_hex": _hex(alb[..., :3][mk].mean(0)),
                    "d_ab": d_ab_lit,
                    "d_ab_albedo": d_ab_alb,
                    "rel_l": round(float(rel), 2),
                    "ref_L": round(float(lab_ref[..., 0][mk].mean()), 2),
                    "lit_L": round(float(lab_lit[..., 0][mk].mean()), 2),
                    "ref_ab": [round(float(x), 1) for x in r_ab],
                    "lit_ab": [round(float(x), 1) for x in l_ab],
                    "model_ab": [round(float(x), 1) for x in a_ab],
                    "spread_ratio": round(ratio, 2) if ratio is not None else None,
                    "ref_spread_l": round(float(sr.std()), 2) if len(sr) else None,
                    "model_spread_l": round(float(sm.std()), 2) if len(sm) else None,
                }
                roles[role] = row
                if d_ab_lit > 6.5:
                    out["fail"].append(f"{view} {role}: lit hue/sat off by {d_ab_lit} (lit {row['lit_ab']} vs ref {row['ref_ab']})")
                if abs(rel) > 8.0:
                    out["fail"].append(f"{view} {role}: rel_l off by {rel:.1f} L*")
                if ratio is not None and not (0.55 <= ratio <= 1.65):
                    out["warn"].append(f"{view} {role}: spread_ratio {ratio:.2f}")

        # Match ref/front.png light neutral backdrop (~0.80 grey) for crystal-clear visual comparison!
        bg_col = np.array([0.82, 0.82, 0.80], np.float32)

        def flat_bg(im):
            return im[..., :3] * im[..., 3:] + bg_col * (1.0 - im[..., 3:])

        gut = np.full((h, 8, 3), 0.18, np.float32)
        comp = np.concatenate([ref[..., :3], gut, flat_bg(lit), gut, flat_bg(alb)], axis=1)
        comp_path = save_rgba(comp.astype(np.float32), os.path.join(out_dir, f"matcompare_{view}.png"))
        out["views"][view] = {"roles": roles, "game_px_block": [kv, k], "compare": comp_path}

    out["passed"] = not out["fail"]
    return out


# ---------------------------------------------------------------------------
# Full foliage-preserving material bake, GLB export & EEVEE beauty pipeline
# ---------------------------------------------------------------------------

def run_foliage_material_pipeline(sc, names, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    by_name = {o.name: o for o in objs_of(names)}
    stems_src = by_name["BH_stems"]
    foliage_src = by_name["BH_foliage"]

    # 1. Bake 1024x1024 foliage atlas PBR maps via Cycles on clean orthographic plane
    leaf_col_img, leaf_nrm_img, leaf_orm_img, leaf_stats = _bake_leaf_atlas(
        sc, out_dir, samples=BAKE["samples"], device=BAKE["device"]
    )
    leaf_mat = _make_wired_leaf_material(leaf_col_img, leaf_nrm_img, leaf_orm_img, name="Byliny_BushHazel_leaf")

    # 2. Clone `BH_foliage` WITHOUT touching UVMap, custom dome split normals, or COLOR_0 `occlusion`!
    fol_me = foliage_src.data.copy()
    fol_me.name = "BH_foliage_baked_mesh"
    fol_me.materials.clear()
    fol_me.materials.append(leaf_mat)
    # Ensure exact single UVMap & active occlusion color attribute
    if "occlusion" in fol_me.color_attributes:
        occ_f = fol_me.color_attributes["occlusion"]
        fol_me.color_attributes.active_color = occ_f
        fol_me.color_attributes.render_color_index = fol_me.color_attributes.find("occlusion")
    fol_me.uv_layers["UVMap"].active = True
    fol_me.uv_layers["UVMap"].active_render = True
    fol_me.update()
    baked_foliage = bpy.data.objects.new("BH_foliage_baked_tmp", fol_me)
    baked_foliage.matrix_world = foliage_src.matrix_world.copy()
    sc.collection.objects.link(baked_foliage)

    # 3. Bake 512x512 bark maps on `BH_stems` with alpha-masked `baked_foliage` as Cycles canopy occluder!
    baked_stems, bark_mat, bark_stats = _bake_bark_stems(
        sc, stems_src, baked_foliage, out_dir,
        samples=BAKE["samples"], ao_samples=BAKE["ao_samples"],
        ao_dist=BAKE["ao_dist"], device=BAKE["device"],
    )

    # 4. Assemble clean `Byliny_BushHazel_baked` collection with canonical object & material names
    baked_col = bpy.data.collections.get("Byliny_BushHazel_baked") or bpy.data.collections.new("Byliny_BushHazel_baked")
    if baked_col.name not in sc.collection.children:
        sc.collection.children.link(baked_col)
    clear(baked_col)

    # Rename source part objects & mesh datablocks cleanly so baked collection owns exact names (no .001!)
    stems_src.name = "BH_stems_src"
    stems_src.data.name = "BH_stems_src_mesh"
    foliage_src.name = "BH_foliage_src"
    foliage_src.data.name = "BH_foliage_src_mesh"
    old_bark_src = bpy.data.materials.get("Byliny_BushHazel_bark")
    if old_bark_src is not None and old_bark_src is not bark_mat:
        old_bark_src.name = "Byliny_BushHazel_bark_src"
    bark_mat.name = "Byliny_BushHazel_bark"

    for obj, cname in ((baked_stems, "BH_stems"), (baked_foliage, "BH_foliage")):
        if obj.name in sc.collection.objects:
            sc.collection.objects.unlink(obj)
        obj.name = cname
        obj.data.name = cname
        baked_col.objects.link(obj)

    # Hide source part & blockout collections in the saved baked .blend
    for c in sc.collection.children:
        if c.name in (f"{SCENE}_part_main", f"{SCENE}_blk_main"):
            c.hide_viewport = True
            c.hide_render = True
    baked_col.hide_viewport = False
    baked_col.hide_render = False

    # Verify custom dome split normals & occlusion survived intact before saving/exporting!
    assert baked_foliage.data.has_custom_normals, "CRITICAL: BH_foliage lost custom dome split normals!"
    assert "occlusion" in baked_foliage.data.color_attributes, "CRITICAL: BH_foliage lost occlusion COLOR_0!"
    assert "UVMap" in baked_foliage.data.uv_layers and len(baked_foliage.data.uv_layers) == 1

    # 5. Save clean baked `.blend` BEFORE EEVEE vertex-color preview wiring!
    blend_path = os.path.join(out_dir, f"{SCENE}_baked.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

    # 6. Export pure GLB (`bush_hazel_01.glb`) BEFORE EEVEE preview wiring!
    glb_path = os.path.join(out_dir, "bush_hazel_01.glb")
    tmp_sc = bpy.data.scenes.new("_bh_export_scene")
    try:
        tmp_sc.collection.objects.link(baked_stems)
        tmp_sc.collection.objects.link(baked_foliage)
        with bpy.context.temp_override(scene=tmp_sc, view_layer=tmp_sc.view_layers[0]):
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format='GLB',
                use_active_scene=True,
                export_yup=True,
                export_apply=True,
                export_normals=True,
                export_texcoords=True,
                export_vertex_color='ACTIVE',
                export_all_vertex_colors=False,
                export_materials='EXPORT',
                export_image_format='AUTO',
            )
    finally:
        bpy.data.scenes.remove(tmp_sc)

    glb_audit = _audit_glb(glb_path)

    # 7. NOW wire EEVEE preview nodes (VertexColor("occlusion") * Base Color + subtle foliage SSS)
    #    so every EEVEE beauty render accurately reflects scene3d.wgsl `in.color.rgb * base_sample.rgb`!
    _wire_eevee_preview([bark_mat, leaf_mat], leaf_mat_name="Byliny_BushHazel_leaf", sss_weight=0.16)

    baked_names = [baked_stems.name, baked_foliage.name]
    cam_cfg = globals().get("CAMERA", {"az": 0, "elev": 55, "px_per_m": 60.0})
    light_cfg = globals().get("LIGHT")
    az = cam_cfg.get("az", 0)
    el = cam_cfg.get("elev", 55)
    ppm = cam_cfg.get("px_per_m", 60.0)

    # 8. EEVEE Beauty Renders matching game LIGHT & CAMERA
    p_3q = beauty(sc, baked_names, os.path.join(out_dir, "beauty_3q.png"),
                  az=-35, el=22, px=(1280, 960), lens=50, samples=24, light=light_cfg)
    p_back = beauty(sc, baked_names, os.path.join(out_dir, "beauty_back.png"),
                    az=145, el=22, px=(1280, 960), lens=50, samples=24, light=light_cfg)
    p_game = beauty(sc, baked_names, os.path.join(out_dir, "beauty_game.png"),
                    az=az, el=el, px=(1024, 1024), lens=0, samples=24, light=light_cfg)

    # Exact 60 px/m game render + 2.5x enlarged crisp inspection
    p_game_act = beauty(sc, baked_names, os.path.join(out_dir, "game_actual.png"),
                        az=az, el=el, samples=16, light=light_cfg, px_per_m=ppm)
    sm = load_rgba(p_game_act)
    nh, nw = int(round(sm.shape[0] * 2.5)), int(round(sm.shape[1] * 2.5))
    ys = np.clip((np.arange(nh) / 2.5).astype(np.int32), 0, sm.shape[0] - 1)
    xs = np.clip((np.arange(nw) / 2.5).astype(np.int32), 0, sm.shape[1] - 1)
    big = sm[ys][:, xs]
    big[..., 3] = 1.0
    p_game_big = save_rgba(big, os.path.join(out_dir, "game_enlarged.png"))

    # True tight close-up focused on leaves + visible woody stems in the left/center cleft
    # (inspect crisp leaf venation, waxy roughness variation, mossy bark fissures, and zero white fringe!)
    c_cam = _camera(sc, "BM_CLOSEUP_CAM")
    c_dir = _dirv(-18, 14)
    c_tgt = Vector((-0.14, -0.18, 0.48))
    c_cam.rotation_mode = 'QUATERNION'
    c_cam.rotation_quaternion = (-c_dir).to_track_quat("-Z", "Y")
    c_cam.data.type = 'PERSP'
    c_cam.data.lens = 85.0
    c_cam.data.sensor_fit = 'HORIZONTAL'
    c_cam.data.sensor_width = 36.0
    c_cam.location = c_tgt + c_dir * 1.45
    c_cam.data.clip_start, c_cam.data.clip_end = 0.05, 50.0
    p_close = _render_eevee_camera(sc, [baked_stems, baked_foliage], c_cam, (1024, 1024),
                                   os.path.join(out_dir, "beauty_closeup.png"),
                                   light=light_cfg, unlit=False, transparent=False, samples=24)

    # 9. Alpha-cutout-accurate EEVEE front comparison & CIE Lab material gates against ref/front.png
    gates = _eevee_material_gates(sc, [baked_stems, baked_foliage], out_dir, light_cfg,
                                  game_px_per_m=ppm, game_elev=el)

    # 10. Validate all required GLB checks
    warns = []
    fails = list(gates.get("fail", []))
    if glb_audit["tris"] > BUDGET_TRIS:
        fails.append(f"tris {glb_audit['tris']} exceeds budget {BUDGET_TRIS}")
    if glb_audit["lowest_gltf_y"] < -0.002:
        fails.append(f"lowest_gltf_y {glb_audit['lowest_gltf_y']} < 0")
    if glb_audit.get("extensions"):
        fails.append(f"unexpected glTF extensions: {glb_audit['extensions']}")
    for req_attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
        if req_attr not in glb_audit.get("attributes", []):
            fails.append(f"missing vertex attribute {req_attr}")
    for md in glb_audit.get("materials_detail", []):
        for req_map in ("baseColorTexture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture"):
            if req_map not in md["maps"]:
                fails.append(f"material {md['name']} missing {req_map}")
        if md["name"] == "Byliny_BushHazel_leaf":
            if md["alphaMode"] != "MASK":
                fails.append(f"leaf alphaMode is {md['alphaMode']}, expected MASK")
            if not md["doubleSided"]:
                fails.append("leaf doubleSided is False, expected True")
        elif md["name"] == "Byliny_BushHazel_bark":
            if md["alphaMode"] != "OPAQUE":
                fails.append(f"bark alphaMode is {md['alphaMode']}, expected OPAQUE")
            if md["doubleSided"]:
                fails.append("bark doubleSided is True, expected False")

    return {
        "passed": len(fails) == 0,
        "fail": fails,
        "warn": warns + gates.get("warn", []),
        "bake": {
            "leaf": leaf_stats,
            "bark": bark_stats,
            "blend": blend_path,
            "glb": glb_path,
            "vram_rgba_mb": glb_audit["vram_rgba_mb"],
            "vram_bc_mb": glb_audit["vram_bc_mb"],
            "tris": glb_audit["tris"],
        },
        "glb": glb_audit,
        "gates": gates,
        "beauty": {
            "beauty_3q": p_3q,
            "beauty_back": p_back,
            "beauty_game": p_game,
            "beauty_closeup": p_close,
            "game_actual": p_game_act,
            "game_enlarged": p_game_big,
            "matcompare_front": gates["views"].get("front", {}).get("compare"),
        },
    }


if "OUT" in globals() and OUT and "_mat_path" not in globals():
    result = run_foliage_material_pipeline(sc, names, OUT)
