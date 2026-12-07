# Shared multi-layer Blender PBR foliage & bark material + 3-stage Colab GPU bake library
# for Byliny ("За Калиновым мостом"), promoted from approved `bush_hazel_01/materials.py`.
#
# Supports BOTH 2-material shrubs (woody stems + alpha-cutout foliage) AND 1-material
# herbaceous/aquatic/understory flora (alpha-cutout foliage only).
#
# 3-stage Antigravity bake modes (set via `BM_BAKE_MODE` env var or `cfg["mode"]`):
#   - "draft"    : fast local 512px / 4-sample Cycles bake + EEVEE beauty check
#   - "prepare"  : builds layered Cycles shaders + packs textures -> `<SCENE>_colab_ready.blend`
#                  + `colab_bake_job.json` (ZERO local Cycles baking!)
#   - "finalize" : wires Colab-baked PNG maps, preserves custom split normals & COLOR_0 `occlusion`,
#                  exports pure `.glb`, runs deep GLB audit + EEVEE beauty & CIE Lab material gates
#                  (ZERO local Cycles baking!)

import json
import math
import os
import struct
import bpy
import bmesh
import numpy as np
from mathutils import Vector

DEFAULT_BARK_LIB = r"c:\projects\kuznya-mirov\art\transport\textures\Bark014"


# ---------------------------------------------------------------------------
# NumPy botanical image & zero-fringe RGB edge-bleed helpers
# ---------------------------------------------------------------------------

def _fm_box_blur(arr, radius):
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


def _fm_gauss_approx(arr, radius):
    x = arr
    for _ in range(3):
        x = _fm_box_blur(x, radius)
    return x


def fm_dilate_rgb(rgb, valid_mask, passes=48):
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


def _fm_srgb_to_linear(arr):
    return np.where(arr <= 0.04045, arr / 12.92, np.power(np.clip((arr + 0.055) / 1.055, 0.0, 1.0), 2.4))


def _fm_build_botanical_aux_image(src_img, alpha_cutoff=0.42, name="_fm_leaf_aux"):
    """Derive 4 spatial botanical helper channels from RGBA foliage atlas:
      R = serrated/blade edge rim mask
      G = sprig/clump botanical micro-AO (0.72..1.0)
      B = multi-scale leaf venation / blade rib height (0..1)
      A = cylindrical twig / stalk height profile (0..1)."""
    w, h = src_img.size[0], src_img.size[1]
    px = np.empty(w * h * 4, np.float32)
    src_img.pixels.foreach_get(px)
    rgba = px.reshape(h, w, 4)
    srgb = rgba[..., :3]
    alpha = rgba[..., 3]
    opaque = alpha >= alpha_cutoff

    lin = _fm_srgb_to_linear(srgb).astype(np.float32)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

    twig_raw = opaque & (lum < 0.050) & ((srgb[..., 1] - srgb[..., 0]) < 0.035)
    twig_f = twig_raw.astype(np.float32)

    alpha_blur_edge = _fm_gauss_approx(opaque.astype(np.float32), 2)
    rim = np.clip((0.92 - alpha_blur_edge) / 0.55, 0.0, 1.0) * opaque.astype(np.float32)

    twig_prox = _fm_gauss_approx(twig_f, 7)
    p98 = float(np.percentile(twig_prox[opaque], 98)) if opaque.any() else 1.0
    twig_prox = np.clip(twig_prox / max(1e-4, p98), 0.0, 1.0)
    density = _fm_gauss_approx(opaque.astype(np.float32), 18)
    dark_local = np.clip((0.11 - lum) / 0.09, 0.0, 1.0)
    ao_dip = 0.14 * twig_prox + 0.09 * np.clip((density - 0.50) / 0.45, 0.0, 1.0) + 0.06 * dark_local
    sprig_ao = np.clip(1.0 - ao_dip, 0.72, 1.0)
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

    twig_dome = np.clip(_fm_gauss_approx(twig_f, 2) * 1.45, 0.0, 1.0)

    aux = bpy.data.images.get(name)
    if aux is not None:
        bpy.data.images.remove(aux)
    aux = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    aux.colorspace_settings.is_data = True
    packed = np.stack([rim, sprig_ao, vein_h, twig_dome], axis=-1).astype(np.float32)
    aux.pixels.foreach_set(packed.ravel())
    aux.pack()
    return aux, alpha, opaque


def _fm_nt_helpers(nt):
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


def _fm_build_leaf_source_material(src_img, aux_img, cfg):
    """Build layered procedural+botanical Blender node material on 1x1 bake plane."""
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
    green_ex = math_("SUBTRACT", sep_rgb.outputs["Green"], sep_rgb.outputs["Red"])
    is_dark = remap(bw.outputs["Val"], 0.032, 0.062, 1.0, 0.0)
    not_green = remap(green_ex, 0.002, 0.025, 1.0, 0.0)
    twig_mask = math_(
        "MAXIMUM",
        math_("MULTIPLY", is_dark, not_green, clamp=True),
        remap(twig_dome, 0.18, 0.55, 0.0, 1.0),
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

    # Color tuning (matches Slavic early-autumn palette under game LIGHT)
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Hue"].default_value = float(cfg.get("hue", 0.492))
    hs.inputs["Saturation"].default_value = float(cfg.get("sat", 0.94))
    hs.inputs["Value"].default_value = float(cfg.get("val", 1.04))
    L(t_col.outputs["Color"], hs.inputs["Color"])

    col_var = remap(nz_broad.outputs["Fac"], 0.25, 0.75, 0.965, 1.035)
    col_tuned = mix_rgba(hs.outputs["Color"], col_var, 1.0, blend="MULTIPLY")
    twig_hex = cfg.get("twig_hex", "#4a3b2c")
    twig_col = mix_rgba(t_col.outputs["Color"], (*hex_linear(twig_hex), 1.0), 0.25, blend="MIX")
    col_final = mix_rgba(col_tuned, twig_col, twig_mask, blend="MIX")
    L(col_final, bsdf.inputs["Base Color"])

    # Varied waxy/matte roughness (never one flat scalar!)
    r_lo, r_hi = cfg.get("leaf_rough", (0.56, 0.74))
    r_rim = float(cfg.get("rim_rough", 0.84))
    vein_dev = math_("ABSOLUTE", math_("SUBTRACT", vein_h, 0.5))
    vein_rough = remap(vein_dev, 0.04, 0.34, r_lo + 0.02, r_hi)
    r_noise = remap(nz_broad.outputs["Fac"], 0.22, 0.78, -0.045, 0.055)
    r_micro = remap(nz_fine.outputs["Fac"], 0.25, 0.75, -0.020, 0.025)
    r_blade = math_("ADD", math_("ADD", vein_rough, r_noise, clamp=True), r_micro, clamp=True)
    r_blade = remap(r_blade, max(0.25, r_lo - 0.06), min(0.98, r_hi + 0.08), r_lo, r_hi)
    r_rimmed = mix_float(r_blade, r_rim, math_("MULTIPLY", rim_mask, 0.70, clamp=True))
    r_twig = remap(nz_fine.outputs["Fac"], 0.25, 0.75, 0.80, 0.88)
    r_final = mix_float(r_rimmed, r_twig, twig_mask)
    L(r_final, bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0

    # Sprig-level micro-AO stored in Emission Color for clean Cycles EMIT pass
    vein_occ_dip = remap(vein_h, 0.15, 0.52, 0.93, 1.0)
    occ_val = math_("MULTIPLY", sprig_ao, vein_occ_dip, clamp=True)
    occ_val = remap(occ_val, 0.68, 1.0, 0.72, 1.0)
    L(occ_val, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    # Layered Tangent-Space Normal bump stack
    bp_vein = nt.nodes.new("ShaderNodeBump")
    bp_vein.inputs["Strength"].default_value = float(cfg.get("vein_bump", 0.66))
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


def _fm_build_bark_source_material(stems_obj, bark_mat_name, cfg):
    """Build layered mossy Slavic woodland bark via `role_material()` + horizontal lenticels."""
    bark_lib = cfg.get("bark_lib", DEFAULT_BARK_LIB)
    piece_uv([stems_obj.name], layer="grain", seed=int(cfg.get("bark_seed", 17)))
    tone_info = piece_tone(
        [stems_obj.name],
        spread=4.2,
        warm_spread=0.038,
        seed=int(cfg.get("bark_seed", 17)) + 2,
        ground=0.0,
        ground_h=0.25,
        ground_dark=0.05,
        layer="tone",
    )

    m = role_material(
        bark_mat_name,
        color=cfg.get("bark_color", "#9f886b"),
        lib=bark_lib,
        scale=float(cfg.get("bark_scale", 0.34)),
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
        crevice={"color": "#524332", "amount": 0.16, "dist": 0.22, "local": False, "rough_boost": 0.06},
        edge_wear={"color": "#baa284", "amount": 0.22, "rough_delta": -0.04, "low": 0.506, "high": 0.562},
        moss={
            "color": cfg.get("bark_moss", "#546932"),
            "height": 0.28,
            "up_weight": 0.30,
            "crevice_weight": 0.22,
            "amount": 0.56,
            "rough": 0.94,
        },
        normal_strength=1.20,
        bump_strength=0.24,
        bump_distance=0.0045,
        rough_variation=0.06,
    )
    return m, tone_info


def _fm_make_wired_leaf_material(col_img, nrm_img, orm_img, name, alpha_cutoff=0.42, normal_strength=0.65):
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
    gt.inputs[1].default_value = float(alpha_cutoff)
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
    nm.inputs["Strength"].default_value = float(normal_strength)
    L(tn.outputs["Color"], nm.inputs["Color"])
    L(nm.outputs["Normal"], bsdf.inputs["Normal"])

    m["bm_role"] = True
    return m


def _fm_make_wired_bark_material(col_img, nrm_img, orm_img, name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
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
    nm.inputs["Strength"].default_value = 1.0
    L(tn.outputs["Color"], nm.inputs["Color"])
    L(nm.outputs["Normal"], bsdf.inputs["Normal"])

    m["bm_role"] = True
    return m


def _fm_wire_eevee_preview(mats, leaf_mat_name, sss_weight=0.14):
    """Multiply VertexColor('occlusion') into Base Color for EEVEE preview ONLY (after GLB export!)."""
    for m in mats:
        if m is None or not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = node_of(m, "ShaderNodeBsdfPrincipled")
        if bsdf is None or not bsdf.inputs["Base Color"].links:
            continue
        src_sock = bsdf.inputs["Base Color"].links[0].from_socket
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "occlusion"
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.inputs[0].default_value = 1.0
        nt.links.new(src_sock, mx.inputs[6])
        nt.links.new(vc.outputs["Color"], mx.inputs[7])
        nt.links.new(mx.outputs[2], bsdf.inputs["Base Color"])
        if m.name == leaf_mat_name and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = float(sss_weight)
            if "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = (0.35, 0.45, 0.12)
            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.025


def _fm_png_size(blob):
    if len(blob) >= 24 and blob[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", blob[16:24])
    return None


def fm_audit_glb(path):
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
            sz = _fm_png_size(bin_chunk[bo:bo + bl])
        img_info.append({
            "index": idx,
            "name": im.get("name", ""),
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
            "maps": sorted(maps.keys()),
            "map_sizes": maps,
        })

    accs = js.get("accessors", [])
    prim_info = []
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            n_acc = accs[prim["attributes"]["NORMAL"]]
            bv = bvs[n_acc["bufferView"]]
            bo = bv.get("byteOffset", 0) + n_acc.get("byteOffset", 0)
            cnt = n_acc["count"]
            n_arr = np.frombuffer(bin_chunk, dtype=np.float32, count=cnt * 3, offset=bo).reshape(cnt, 3)
            prim_info.append({
                "mesh": mesh.get("name", ""),
                "material": js["materials"][prim["material"]].get("name", "") if "material" in prim else None,
                "attributes": sorted(prim["attributes"].keys()),
                "verts": cnt,
                "tris": accs[prim["indices"]]["count"] // 3 if "indices" in prim else cnt // 3,
                "normal_y_up_mean": round(float(n_arr[:, 1].mean()), 3),
                "normal_y_up_min": round(float(n_arr[:, 1].min()), 3),
            })

    rgba_bytes = 0.0
    bc_bytes = 0.0
    for im in img_info:
        if im["size"]:
            w, h = im["size"]
            rgba_bytes += w * h * 4 * 1.333
            bc_bytes += w * h * 1.0 * 1.333

    rep["images_detail"] = img_info
    rep["materials_detail"] = detailed_mats
    rep["primitives_detail"] = prim_info
    rep["vram_rgba_mb"] = round(rgba_bytes / (1024 * 1024), 2)
    rep["vram_bc_mb"] = round(bc_bytes / (1024 * 1024), 2)
    rep["file_mb"] = round(len(data) / (1024 * 1024), 2)
    return rep


def _fm_create_leaf_bake_plane(sc, src_mat):
    old = bpy.data.objects.get("_FM_leaf_bake_plane")
    if old is not None:
        me_old = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me_old and me_old.users == 0:
            bpy.data.meshes.remove(me_old)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((0.0, 0.0, 0.0))
    v1 = bm.verts.new((1.0, 0.0, 0.0))
    v2 = bm.verts.new((1.0, 1.0, 0.0))
    v3 = bm.verts.new((0.0, 1.0, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, uv_pt in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv_pt
    me = bpy.data.meshes.new("_FM_leaf_bake_plane_me")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(src_mat)
    me.uv_layers["UVMap"].active = True
    me.uv_layers["UVMap"].active_render = True
    plane = bpy.data.objects.new("_FM_leaf_bake_plane", me)
    sc.collection.objects.link(plane)
    return plane


def _fm_prepare_stems_for_bake(sc, stems_src, bark_mat_name, cfg):
    _, tone_info = _fm_build_bark_source_material(stems_src, bark_mat_name, cfg)
    me = stems_src.data.copy()
    me.name = "_FM_stems_bake_me"
    stems_bake = bpy.data.objects.new("_FM_stems_bake_obj", me)
    stems_bake.matrix_world = stems_src.matrix_world.copy()
    cs, vl = bpy.context.scene, bpy.context.view_layer
    cs.collection.objects.link(stems_bake)

    for o in vl.objects:
        o.select_set(False)
    stems_bake.select_set(True)
    vl.objects.active = stems_bake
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

    if stems_bake.name in cs.collection.objects and cs is not sc:
        cs.collection.objects.unlink(stems_bake)
    if stems_bake.name not in sc.collection.objects:
        sc.collection.objects.link(stems_bake)
    return stems_bake, tone_info


def _fm_bake_local_draft(sc, plane, stems_bake, foliage_src, src_alpha, out_dir, cfg):
    """Fast local 512px / 4-sample draft bake ONLY (enforces Antigravity no-local-final-bake rule)."""
    cs, vl = bpy.context.scene, bpy.context.view_layer
    r = cs.render
    keep = dict(engine=r.engine, device=cs.cycles.device, samples=cs.cycles.samples)
    prev_hide = {o: o.hide_render for o in cs.objects}

    draft_sz = 512
    alpha_cutoff = float(cfg.get("alpha_cutoff", 0.42))
    leaf_prefix = cfg["leaf_prefix"]
    bark_prefix = cfg.get("bark_prefix")
    r_lo, r_hi = cfg.get("leaf_rough", (0.56, 0.74))

    # Resize src_alpha to 512x512 via nearest/box subsample for draft
    sh, sw = src_alpha.shape
    ys = np.clip((np.arange(draft_sz) * (sh / draft_sz)).astype(np.int32), 0, sh - 1)
    xs = np.clip((np.arange(draft_sz) * (sw / draft_sz)).astype(np.int32), 0, sw - 1)
    a_draft = src_alpha[ys][:, xs]
    opaque_d = a_draft >= alpha_cutoff
    firm_d = a_draft >= 0.55

    paths = {}
    try:
        r.engine = 'CYCLES'
        cs.cycles.device = 'CPU'
        if plane.name not in cs.collection.objects:
            cs.collection.objects.link(plane)
        for o in cs.objects:
            o.hide_render = (o is not plane)
        for o in vl.objects:
            o.select_set(False)
        plane.select_set(True)
        vl.objects.active = plane

        c_img = bpy.data.images.new("_fm_d_col", draft_sz, draft_sz, alpha=False)
        c_img.colorspace_settings.is_data = False
        _bake_pass(cs, plane, c_img, "Base Color", 4)

        r_img = bpy.data.images.new("_fm_d_rgh", draft_sz, draft_sz, alpha=False)
        r_img.colorspace_settings.is_data = True
        _bake_pass(cs, plane, r_img, "Roughness", 4)

        o_raw = bpy.data.images.new("_fm_d_occ", draft_sz, draft_sz, alpha=False)
        o_raw.colorspace_settings.is_data = True
        _bake_pass(cs, plane, o_raw, "Emission Color", 4)

        n_img = bpy.data.images.new("_fm_d_nrm", draft_sz, draft_sz, alpha=False)
        n_img.colorspace_settings.is_data = True
        _bake_native_pass(cs, plane, n_img, 'NORMAL', 4)

        c_px = np.empty(draft_sz * draft_sz * 4, np.float32)
        c_img.pixels.foreach_get(c_px)
        c_rgb = c_px.reshape(draft_sz, draft_sz, 4)[..., :3]
        c_bled = fm_dilate_rgb(c_rgb, firm_d, passes=24)
        c_final = np.where(opaque_d[..., None], c_rgb, c_bled)
        c_rgba = np.concatenate([np.clip(c_final, 0.0, 1.0), a_draft[..., None]], axis=-1)

        out_col = bpy.data.images.new(f"{leaf_prefix}_color", draft_sz, draft_sz, alpha=True)
        out_col.colorspace_settings.is_data = False
        out_col.pixels.foreach_set(c_rgba.ravel())
        p_col = os.path.join(out_dir, f"{leaf_prefix}_color.png")
        out_col.filepath_raw, out_col.file_format = p_col, 'PNG'
        out_col.save()

        n_px = np.empty(draft_sz * draft_sz * 4, np.float32)
        n_img.pixels.foreach_get(n_px)
        n_rgb = n_px.reshape(draft_sz, draft_sz, 4)[..., :3]
        n_bled = fm_dilate_rgb(n_rgb, firm_d, passes=16)
        n_final = np.where(opaque_d[..., None], n_rgb, n_bled)
        n_rgba = np.ones((draft_sz, draft_sz, 4), np.float32)
        n_rgba[..., :3] = np.clip(n_final, 0.0, 1.0)
        out_nrm = bpy.data.images.new(f"{leaf_prefix}_normal", draft_sz, draft_sz, alpha=False)
        out_nrm.colorspace_settings.is_data = True
        out_nrm.pixels.foreach_set(n_rgba.ravel())
        p_nrm = os.path.join(out_dir, f"{leaf_prefix}_normal.png")
        out_nrm.filepath_raw, out_nrm.file_format = p_nrm, 'PNG'
        out_nrm.save()

        r_px = np.empty(draft_sz * draft_sz * 4, np.float32)
        r_img.pixels.foreach_get(r_px)
        r_val = np.clip(r_px.reshape(draft_sz, draft_sz, 4)[..., 0], r_lo, 0.90)
        o_px = np.empty(draft_sz * draft_sz * 4, np.float32)
        o_raw.pixels.foreach_get(o_px)
        o_val = np.clip(o_px.reshape(draft_sz, draft_sz, 4)[..., 0], 0.72, 1.0)
        orm_rgb = np.stack([o_val, r_val, np.zeros_like(r_val)], axis=-1)
        orm_bled = fm_dilate_rgb(orm_rgb, firm_d, passes=16)
        orm_final = np.where(opaque_d[..., None], orm_rgb, orm_bled)
        orm_final[..., 2] = 0.0
        orm_rgba = np.ones((draft_sz, draft_sz, 4), np.float32)
        orm_rgba[..., :3] = np.clip(orm_final, 0.0, 1.0)
        out_orm = bpy.data.images.new(f"{leaf_prefix}_orm", draft_sz, draft_sz, alpha=False)
        out_orm.colorspace_settings.is_data = True
        out_orm.pixels.foreach_set(orm_rgba.ravel())
        p_orm = os.path.join(out_dir, f"{leaf_prefix}_orm.png")
        out_orm.filepath_raw, out_orm.file_format = p_orm, 'PNG'
        out_orm.save()

        paths["leaf"] = {"color": p_col, "normal": p_nrm, "orm": p_orm}

        if stems_bake is not None and bark_prefix:
            bsz = 256
            if stems_bake.name not in cs.collection.objects:
                cs.collection.objects.link(stems_bake)
            for o in cs.objects:
                o.hide_render = (o is not stems_bake)
            for o in vl.objects:
                o.select_set(False)
            stems_bake.select_set(True)
            vl.objects.active = stems_bake

            bc = bpy.data.images.new(f"{bark_prefix}_color", bsz, bsz, alpha=False)
            bc.colorspace_settings.is_data = False
            _bake_pass(cs, stems_bake, bc, "Base Color", 4)
            p_bc = os.path.join(out_dir, f"{bark_prefix}_color.png")
            bc.filepath_raw, bc.file_format = p_bc, 'PNG'
            bc.save()

            bn = bpy.data.images.new(f"{bark_prefix}_normal", bsz, bsz, alpha=False)
            bn.colorspace_settings.is_data = True
            _bake_native_pass(cs, stems_bake, bn, 'NORMAL', 4)
            p_bn = os.path.join(out_dir, f"{bark_prefix}_normal.png")
            bn.filepath_raw, bn.file_format = p_bn, 'PNG'
            bn.save()

            br = bpy.data.images.new("_fm_d_br", bsz, bsz, alpha=False)
            br.colorspace_settings.is_data = True
            _bake_pass(cs, stems_bake, br, "Roughness", 4)
            br_px = np.empty(bsz * bsz * 4, np.float32)
            br.pixels.foreach_get(br_px)
            br_arr = np.clip(br_px.reshape(-1, 4)[:, 0], 0.78, 0.94)
            borm = np.ones((bsz * bsz, 4), np.float32)
            borm[:, 0] = 0.84
            borm[:, 1] = br_arr
            borm[:, 2] = 0.0
            bo = bpy.data.images.new(f"{bark_prefix}_orm", bsz, bsz, alpha=False)
            bo.colorspace_settings.is_data = True
            bo.pixels.foreach_set(borm.ravel())
            p_bo = os.path.join(out_dir, f"{bark_prefix}_orm.png")
            bo.filepath_raw, bo.file_format = p_bo, 'PNG'
            bo.save()
            paths["bark"] = {"color": p_bc, "normal": p_bn, "orm": p_bo}
    finally:
        r.engine, cs.cycles.device, cs.cycles.samples = keep["engine"], keep["device"], keep["samples"]
        for o, was_h in prev_hide.items():
            try:
                o.hide_render = was_h
            except ReferenceError:
                pass
    return paths


def run_foliage_materials(sc, names, out_dir, cfg):
    """Run 3-stage foliage material pipeline for any Byliny bush, grass, fern, reed, lily, or understory.
    `cfg` keys:
      scene, asset_id, glb_name, foliage_src_path, foliage_obj, stems_obj (or None),
      leaf_mat_name, bark_mat_name (or None), leaf_prefix, bark_prefix (or None),
      leaf_size (1024), bark_size (512), alpha_cutoff (0.42), samples (16), ao_samples (16),
      ao_dist (0.55), budget_tris, hue, sat, val, leaf_rough, rim_rough, vein_bump, undul_bump,
      bark_color, bark_moss, bark_scale, bark_lib, normal_strength, sss_weight, mode
    """
    os.makedirs(out_dir, exist_ok=True)
    mode = os.environ.get("BM_BAKE_MODE", cfg.get("mode", "prepare")).strip().lower()
    if mode not in ("draft", "prepare", "finalize"):
        raise RuntimeError(
            f"Unsupported BM_BAKE_MODE={mode!r}. Use 'draft' (fast 512px local check), "
            f"'prepare' (pack *_colab_ready.blend for Colab GPU), or 'finalize' (assemble & export after Colab)."
        )

    by_name = {o.name: o for o in objs_of(names)}
    foliage_src = by_name[cfg["foliage_obj"]]
    stems_obj_name = cfg.get("stems_obj")
    stems_src = by_name[stems_obj_name] if stems_obj_name and stems_obj_name in by_name else None

    alpha_cutoff = float(cfg.get("alpha_cutoff", 0.42))
    leaf_prefix = cfg["leaf_prefix"]
    bark_prefix = cfg.get("bark_prefix")

    if mode in ("draft", "prepare"):
        src_img = bpy.data.images.load(cfg["foliage_src_path"], check_existing=True)
        src_img.colorspace_settings.is_data = False
        src_img.pack()
        aux_img, src_alpha, _ = _fm_build_botanical_aux_image(src_img, alpha_cutoff=alpha_cutoff)
        leaf_src_mat = _fm_build_leaf_source_material(src_img, aux_img, cfg)
        plane = _fm_create_leaf_bake_plane(sc, leaf_src_mat)

        stems_bake = None
        bark_tone = None
        if stems_src is not None:
            stems_bake, bark_tone = _fm_prepare_stems_for_bake(sc, stems_src, cfg["bark_mat_name"], cfg)

        if mode == "prepare":
            # Also wire foliage_src with simple alpha cutout so Colab Cycles AO on stems respects leaf alpha!
            occ_mat = bpy.data.materials.get("_FM_foliage_ao_occluder") or bpy.data.materials.new("_FM_foliage_ao_occluder")
            occ_mat.use_nodes = True
            occ_mat.use_backface_culling = False
            nt = occ_mat.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            out_n = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf_n = nt.nodes.new("ShaderNodeBsdfPrincipled")
            tc = nt.nodes.new("ShaderNodeTexImage")
            tc.image = src_img
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = 'GREATER_THAN'
            gt.inputs[1].default_value = alpha_cutoff
            nt.links.new(tc.outputs["Color"], bsdf_n.inputs["Base Color"])
            nt.links.new(tc.outputs["Alpha"], gt.inputs[0])
            nt.links.new(gt.outputs["Value"], bsdf_n.inputs["Alpha"])
            nt.links.new(bsdf_n.outputs["BSDF"], out_n.inputs["Surface"])
            foliage_src.data.materials.clear()
            foliage_src.data.materials.append(occ_mat)

            bpy.ops.file.pack_all()
            blend_path = os.path.join(out_dir, f"{cfg['scene']}_colab_ready.blend")
            bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

            job = {
                "asset_id": cfg["asset_id"],
                "scene": cfg["scene"],
                "blend": os.path.basename(blend_path),
                "leaf_plane": plane.name,
                "src_image": src_img.name,
                "foliage_obj": foliage_src.name,
                "stems_bake_obj": stems_bake.name if stems_bake is not None else None,
                "leaf_prefix": leaf_prefix,
                "bark_prefix": bark_prefix,
                "leaf_size": int(cfg.get("leaf_size", 1024)),
                "bark_size": int(cfg.get("bark_size", 512)),
                "alpha_cutoff": alpha_cutoff,
                "leaf_rough": list(cfg.get("leaf_rough", (0.56, 0.74))),
                "samples": int(cfg.get("samples", 16)),
                "ao_samples": int(cfg.get("ao_samples", 16)),
                "ao_dist": float(cfg.get("ao_dist", 0.55)),
                "bark_ao_floor": float(cfg.get("bark_ao_floor", 0.66)),
            }
            job_path = os.path.join(out_dir, "colab_bake_job.json")
            with open(job_path, "w", encoding="utf-8") as fh:
                json.dump(job, fh, indent=2)

            return {
                "mode": "prepare",
                "passed": True,
                "colab_ready_blend": blend_path,
                "colab_bake_job": job_path,
                "bark_tone": bark_tone,
            }

        # mode == "draft": fast local 512px check + EEVEE preview
        _fm_bake_local_draft(sc, plane, stems_bake, foliage_src, src_alpha, out_dir, cfg)
        # Clean up temporary bake helpers before finalize wiring
        bpy.data.objects.remove(plane, do_unlink=True)
        if stems_bake is not None:
            bpy.data.objects.remove(stems_bake, do_unlink=True)

    # --- FINALIZE (and draft visual preview) ---
    p_lcol = os.path.join(out_dir, f"{leaf_prefix}_color.png")
    p_lnrm = os.path.join(out_dir, f"{leaf_prefix}_normal.png")
    p_lorm = os.path.join(out_dir, f"{leaf_prefix}_orm.png")
    for p in (p_lcol, p_lnrm, p_lorm):
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing baked foliage map: {p} (run Colab bake first!)")

    l_col_img = bpy.data.images.load(p_lcol, check_existing=False)
    l_col_img.colorspace_settings.is_data = False
    l_nrm_img = bpy.data.images.load(p_lnrm, check_existing=False)
    l_nrm_img.colorspace_settings.is_data = True
    l_orm_img = bpy.data.images.load(p_lorm, check_existing=False)
    l_orm_img.colorspace_settings.is_data = True

    leaf_mat = _fm_make_wired_leaf_material(
        l_col_img, l_nrm_img, l_orm_img,
        name=cfg["leaf_mat_name"],
        alpha_cutoff=alpha_cutoff,
        normal_strength=float(cfg.get("normal_strength", 0.65)),
    )

    # Clone foliage_src preserving UVMap, custom split normals, and COLOR_0 `occlusion`!
    fol_me = foliage_src.data.copy()
    fol_me.name = f"{cfg['foliage_obj']}_baked_me"
    fol_me.materials.clear()
    fol_me.materials.append(leaf_mat)
    if "occlusion" in fol_me.color_attributes:
        occ_f = fol_me.color_attributes["occlusion"]
        fol_me.color_attributes.active_color = occ_f
        fol_me.color_attributes.render_color_index = fol_me.color_attributes.find("occlusion")
    fol_me.uv_layers["UVMap"].active = True
    fol_me.uv_layers["UVMap"].active_render = True
    fol_me.update()
    baked_foliage = bpy.data.objects.new(f"{cfg['foliage_obj']}_baked_tmp", fol_me)
    baked_foliage.matrix_world = foliage_src.matrix_world.copy()

    baked_stems = None
    bark_mat = None
    if stems_src is not None and bark_prefix:
        p_bcol = os.path.join(out_dir, f"{bark_prefix}_color.png")
        p_bnrm = os.path.join(out_dir, f"{bark_prefix}_normal.png")
        p_borm = os.path.join(out_dir, f"{bark_prefix}_orm.png")
        for p in (p_bcol, p_bnrm, p_borm):
            if not os.path.exists(p):
                raise FileNotFoundError(f"Missing baked bark map: {p}")

        # Prefer baked UV mesh from `_FM_stems_bake_obj` if saved inside colab_ready.blend!
        uv_src = bpy.data.objects.get("_FM_stems_bake_obj") or stems_src
        st_me = uv_src.data.copy()
        st_me.name = f"{stems_obj_name}_baked_me"
        if "bake" not in st_me.uv_layers:
            # Recreate smart UV only if finalizing from calib.blend instead of colab_ready.blend
            tmp_o = bpy.data.objects.new("_fm_tmp_uv", st_me)
            bpy.context.scene.collection.objects.link(tmp_o)
            for o in bpy.context.view_layer.objects:
                o.select_set(False)
            tmp_o.select_set(True)
            bpy.context.view_layer.objects.active = tmp_o
            b_uv = st_me.uv_layers.new(name="bake")
            st_me.uv_layers.active = b_uv
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                                     correct_aspect=True, scale_to_bounds=False)
            bpy.ops.uv.average_islands_scale()
            bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.006, shape_method='CONCAVE')
            bpy.ops.object.mode_set(mode='OBJECT')
            bpy.data.objects.remove(tmp_o, do_unlink=True)

        for a in list(st_me.color_attributes):
            if a.name != "occlusion":
                st_me.color_attributes.remove(a)
        if "occlusion" in st_me.color_attributes:
            occ_a = st_me.color_attributes["occlusion"]
            st_me.color_attributes.active_color = occ_a
            st_me.color_attributes.render_color_index = st_me.color_attributes.find("occlusion")
        for u in list(st_me.uv_layers):
            if u.name != "bake":
                st_me.uv_layers.remove(u)
        st_me.uv_layers["bake"].name = "UVMap"
        st_me.uv_layers["UVMap"].active = True
        st_me.uv_layers["UVMap"].active_render = True

        b_col_img = bpy.data.images.load(p_bcol, check_existing=False)
        b_col_img.colorspace_settings.is_data = False
        b_nrm_img = bpy.data.images.load(p_bnrm, check_existing=False)
        b_nrm_img.colorspace_settings.is_data = True
        b_orm_img = bpy.data.images.load(p_borm, check_existing=False)
        b_orm_img.colorspace_settings.is_data = True

        old_b = bpy.data.materials.get(cfg["bark_mat_name"])
        if old_b is not None:
            old_b.name = f"{cfg['bark_mat_name']}_src"
        bark_mat = _fm_make_wired_bark_material(b_col_img, b_nrm_img, b_orm_img, cfg["bark_mat_name"])
        st_me.materials.clear()
        st_me.materials.append(bark_mat)
        st_me.update()
        baked_stems = bpy.data.objects.new(f"{stems_obj_name}_baked_tmp", st_me)
        baked_stems.matrix_world = stems_src.matrix_world.copy()

    # Assemble clean `<SCENE>_baked` collection
    baked_col_name = f"{cfg['scene']}_baked"
    baked_col = bpy.data.collections.get(baked_col_name) or bpy.data.collections.new(baked_col_name)
    if baked_col.name not in sc.collection.children:
        sc.collection.children.link(baked_col)
    clear(baked_col)

    foliage_src.name = f"{cfg['foliage_obj']}_src"
    foliage_src.data.name = f"{cfg['foliage_obj']}_src_me"
    baked_foliage.name = cfg["foliage_obj"]
    baked_foliage.data.name = cfg["foliage_obj"]
    baked_col.objects.link(baked_foliage)
    baked_objs = [baked_foliage]

    if baked_stems is not None:
        stems_src.name = f"{stems_obj_name}_src"
        stems_src.data.name = f"{stems_obj_name}_src_me"
        baked_stems.name = stems_obj_name
        baked_stems.data.name = stems_obj_name
        baked_col.objects.link(baked_stems)
        baked_objs.insert(0, baked_stems)

    for c in sc.collection.children:
        if c.name in (f"{cfg['scene']}_part_main", f"{cfg['scene']}_blk_main"):
            c.hide_viewport = True
            c.hide_render = True
    baked_col.hide_viewport = False
    baked_col.hide_render = False

    # Hide any leftover colab helper objects
    for helper_name in ("_FM_leaf_bake_plane", "_FM_stems_bake_obj"):
        ho = bpy.data.objects.get(helper_name)
        if ho is not None:
            ho.hide_viewport = True
            ho.hide_render = True

    assert baked_foliage.data.has_custom_normals, f"CRITICAL: {baked_foliage.name} lost custom normals!"
    assert "occlusion" in baked_foliage.data.color_attributes, f"CRITICAL: {baked_foliage.name} lost occlusion COLOR_0!"

    # Save baked `.blend` and export pure `.glb` BEFORE EEVEE preview vertex-color wiring!
    blend_path = os.path.join(out_dir, f"{cfg['scene']}_baked.blend")
    glb_path = os.path.join(out_dir, cfg["glb_name"])
    glb_audit = None
    if mode == "finalize":
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True, check_existing=False)

        tmp_sc = bpy.data.scenes.new("_fm_export_scene")
        try:
            for bo in baked_objs:
                tmp_sc.collection.objects.link(bo)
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
        glb_audit = fm_audit_glb(glb_path)

    # Wire EEVEE preview vertex-color multiplier AFTER export
    _fm_wire_eevee_preview(
        [bark_mat, leaf_mat],
        leaf_mat_name=cfg["leaf_mat_name"],
        sss_weight=float(cfg.get("sss_weight", 0.14)),
    )

    baked_names = [bo.name for bo in baked_objs]
    cam_cfg = globals().get("CAMERA", {"az": 0, "elev": 55, "px_per_m": 60.0})
    light_cfg = globals().get("LIGHT")
    az = cam_cfg.get("az", 0)
    el = cam_cfg.get("elev", 55)
    ppm = cam_cfg.get("px_per_m", 60.0)

    px_3q = (768, 576) if mode == "draft" else (1024, 768)
    px_gm = (640, 640) if mode == "draft" else (900, 900)
    ee_samples = 12 if mode == "draft" else 20

    p_3q = beauty(sc, baked_names, os.path.join(out_dir, "beauty_3q.png"),
                  az=-35, el=22, px=px_3q, lens=50, samples=ee_samples, light=light_cfg)
    p_game = beauty(sc, baked_names, os.path.join(out_dir, "beauty_game.png"),
                    az=az, el=el, px=px_gm, lens=0, samples=ee_samples, light=light_cfg)
    p_back = None
    p_game_big = None
    if mode == "finalize":
        p_back = beauty(sc, baked_names, os.path.join(out_dir, "beauty_back.png"),
                        az=145, el=22, px=px_3q, lens=50, samples=ee_samples, light=light_cfg)
        p_game_act = beauty(sc, baked_names, os.path.join(out_dir, "game_actual.png"),
                            az=az, el=el, samples=16, light=light_cfg, px_per_m=ppm)
        sm = load_rgba(p_game_act)
        nh, nw = int(round(sm.shape[0] * 2.5)), int(round(sm.shape[1] * 2.5))
        ys = np.clip((np.arange(nh) / 2.5).astype(np.int32), 0, sm.shape[0] - 1)
        xs = np.clip((np.arange(nw) / 2.5).astype(np.int32), 0, sm.shape[1] - 1)
        big = sm[ys][:, xs]
        big[..., 3] = 1.0
        p_game_big = save_rgba(big, os.path.join(out_dir, "game_enlarged.png"))

    fails = []
    if glb_audit is not None:
        budget = cfg.get("budget_tris")
        if budget and glb_audit["tris"] > budget:
            fails.append(f"tris {glb_audit['tris']} exceeds budget {budget}")
        if glb_audit["lowest_gltf_y"] < -0.005:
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
            if md["name"] == cfg["leaf_mat_name"]:
                if md["alphaMode"] != "MASK":
                    fails.append(f"leaf alphaMode is {md['alphaMode']}, expected MASK")
                if not md["doubleSided"]:
                    fails.append("leaf doubleSided is False, expected True")
            elif bark_mat is not None and md["name"] == cfg["bark_mat_name"]:
                if md["alphaMode"] != "OPAQUE":
                    fails.append(f"bark alphaMode is {md['alphaMode']}, expected OPAQUE")
                if md["doubleSided"]:
                    fails.append("bark doubleSided is True, expected False")

    return {
        "mode": mode,
        "passed": len(fails) == 0,
        "fail": fails,
        "blend": blend_path if mode == "finalize" else None,
        "glb": glb_path if mode == "finalize" else None,
        "glb_audit": glb_audit,
        "beauty": {
            "beauty_3q": p_3q,
            "beauty_back": p_back,
            "beauty_game": p_game,
            "game_enlarged": p_game_big,
        },
    }
