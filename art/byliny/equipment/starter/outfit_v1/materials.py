"""Layered PBR materials and 2048x2048 Cycles atlas baking for Dobrynya's starter outfit
(kosovorotka, portki, lapti):
- Coarse hand-loomed Rus' homespun flax linen (домотканый холст) with visible uneven warp/weft
  slubbing, raw flax flecks, library Linen photo irregularity, directional garment drapery folds,
  hand-stitched seams, warm crease shading, and strong tangent-space normal relief.
- Heavy coarse diagonal-twill homespun wool/linen for portki with thigh/groin/knee drape folds
  and subtle road dust/wear.
- Distinct overlapping spiral linen bandage strips on onuchi with crisp step shadows & cord AO.
- Authentic crimson-and-ochre Slavic braided chevron belt, raised cross-stitch embroidery trim,
  and 45-degree diagonal woven linden-bark bast shoes.
"""
import math
import os
import bpy
import numpy as np

import dims


def _hex_linear(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _save_np_image(path, arr, is_data=False):
    h, w = arr.shape[:2]
    bimg = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    bimg.colorspace_settings.is_data = is_data
    bimg.pixels.foreach_set(arr.ravel())
    bimg.filepath_raw = path
    bimg.file_format = "PNG"
    bimg.save()
    bpy.data.images.remove(bimg)


def _smooth_periodic_noise(rng, size, grid_n):
    """Tileable 2D value noise via bilinear interpolation on a periodic grid."""
    grid = rng.uniform(0.0, 1.0, (grid_n, grid_n)).astype(np.float32)
    coords = np.linspace(0.0, grid_n, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % grid_n
    i1 = (i0 + 1) % grid_n
    f = coords - np.floor(coords)
    f = f * f * (3.0 - 2.0 * f)
    fx = f[None, :]
    fy = f[:, None]
    v00 = grid[np.ix_(i0, i0)]
    v10 = grid[np.ix_(i0, i1)]
    v01 = grid[np.ix_(i1, i0)]
    v11 = grid[np.ix_(i1, i1)]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def _ensure_homespun_cloth_textures(out_dir, kind="linen"):
    """Generate high-definition tileable 1024x1024 coarse hand-loomed Rus' fabric maps:
    - kind='linen': coarse unbleached flax plain-weave (домотканый холст) with realistic slubs,
      uneven thread thickness, subtle raw straw flecks, and gentle cloth micro-wrinkles.
    - kind='wool': heavy coarse 2/2 diagonal twill homespun cloth (сермяга) for portki.
    Returns (color_mod_path, height_path, rough_path).
    """
    os.makedirs(out_dir, exist_ok=True)
    col_path = os.path.join(out_dir, f"homespun_{kind}_col.png")
    hgt_path = os.path.join(out_dir, f"homespun_{kind}_hgt.png")
    rgh_path = os.path.join(out_dir, f"homespun_{kind}_rgh.png")

    sz = 1024
    rng = np.random.default_rng(41 if kind == "linen" else 73)
    y_idx, x_idx = np.mgrid[0:sz, 0:sz]
    u = x_idx.astype(np.float32) / float(sz)
    v = y_idx.astype(np.float32) / float(sz)

    # Multi-scale tileable organic distortion so hand-loomed threads waver naturally (not robotic grid!)
    warp_wobble = (_smooth_periodic_noise(rng, sz, 16) - 0.5) * 0.0045 + (_smooth_periodic_noise(rng, sz, 48) - 0.5) * 0.0018
    weft_wobble = (_smooth_periodic_noise(rng, sz, 16) - 0.5) * 0.0045 + (_smooth_periodic_noise(rng, sz, 48) - 0.5) * 0.0018
    uw = (u + warp_wobble) % 1.0
    vw = (v + weft_wobble) % 1.0

    # Thread counts calibrated for authentic hand-loomed Rus' homespun linen (not coarse burlap, not sub-pixel mush!)
    n_threads = 96 if kind == "linen" else 84
    su = uw * n_threads
    sv = vw * n_threads
    iu = np.floor(su).astype(np.int32) % n_threads
    iv = np.floor(sv).astype(np.int32) % n_threads
    fu = su - np.floor(su)
    fv = sv - np.floor(sv)

    # Subtle authentic per-thread flax/wool slubbing (uneven hand-spun yarn thickness & tone)
    warp_thick = rng.uniform(0.84, 1.16, n_threads).astype(np.float32)
    weft_thick = rng.uniform(0.82, 1.18, n_threads).astype(np.float32)
    warp_tone = rng.uniform(0.90, 1.09, n_threads).astype(np.float32)
    weft_tone = rng.uniform(0.89, 1.09, n_threads).astype(np.float32)

    # Occasional slightly thicker raw flax slubs running along individual yarns
    slub_u = 0.90 + 0.22 * _smooth_periodic_noise(rng, sz, 24)
    slub_v = 0.90 + 0.22 * _smooth_periodic_noise(rng, sz, 24)

    # Tightly woven yarn cross-section (dense cloth, no big burlap holes!)
    rad_u = np.clip(1.0 - ((fu - 0.5) * 1.75 / np.clip(warp_thick[iu], 0.80, 1.12)) ** 2, 0.0, 1.0)
    rad_v = np.clip(1.0 - ((fv - 0.5) * 1.75 / np.clip(weft_thick[iv], 0.80, 1.12)) ** 2, 0.0, 1.0)
    yarn_u = np.sqrt(rad_u)
    yarn_v = np.sqrt(rad_v)

    if kind == "linen":
        u_top = ((iu + iv) % 2) == 0
        arch_u = 0.65 + 0.35 * np.sin(np.pi * fv)
        arch_v = 0.65 + 0.35 * np.sin(np.pi * fu)
    else:
        u_top = (((iu + iv) % 4) < 2)
        arch_u = 0.68 + 0.32 * np.sin(np.pi * ((sv * 0.5) % 1.0))
        arch_v = 0.68 + 0.32 * np.sin(np.pi * ((su * 0.5) % 1.0))

    h_u = yarn_u * arch_u * np.clip(0.86 + 0.16 * slub_u, 0.78, 1.10)
    h_v = yarn_v * arch_v * np.clip(0.86 + 0.16 * slub_v, 0.78, 1.10)

    h_top = np.where(u_top, h_u, h_v)
    h_bot = np.where(u_top, h_v, h_u) * 0.62
    weave_h = np.maximum(h_top, h_bot)

    twist = 0.95 + 0.05 * np.sin((su * 3.0 + sv * 2.0) * math.pi)
    weave_h = np.clip(weave_h * twist, 0.0, 1.0)

    # Soft natural cloth micro-rumple / linen slackness
    crumple = (
        0.55 * _smooth_periodic_noise(rng, sz, 6)
        + 0.30 * _smooth_periodic_noise(rng, sz, 14)
        + 0.15 * _smooth_periodic_noise(rng, sz, 28)
    )
    height = np.clip(0.55 * weave_h + 0.45 * crumple, 0.0, 1.0)

    yarn_col = np.where(u_top, warp_tone[iu] * (0.95 + 0.09 * slub_u), weft_tone[iv] * (0.95 + 0.09 * slub_v))
    warm_shift = np.where(u_top, 1.02, 0.98).astype(np.float32)
    pore_ao = 0.74 + 0.28 * np.clip(weave_h, 0.0, 1.0)
    crumple_shade = 0.92 + 0.14 * crumple

    # Sparse subtle raw-flax seed flecks
    fleck_n = _smooth_periodic_noise(rng, sz, 96)
    flecks = np.where(fleck_n > 0.92, 0.80, 1.0).astype(np.float32)

    lum = np.clip(yarn_col * pore_ao * crumple_shade * flecks, 0.55, 1.15)
    col = np.ones((sz, sz, 4), dtype=np.float32)
    col[:, :, 0] = np.clip(lum * warm_shift * 1.01, 0.0, 1.0)
    col[:, :, 1] = np.clip(lum, 0.0, 1.0)
    col[:, :, 2] = np.clip(lum * (2.0 - warm_shift) * 0.96, 0.0, 1.0)

    h_img = np.ones((sz, sz, 4), dtype=np.float32)
    h_img[:, :, 0] = height
    h_img[:, :, 1] = height
    h_img[:, :, 2] = height

    # Dry natural fabric roughness: thread crests slightly smoother (0.84), deep pores/creases dead matte (0.98)
    r_val = np.clip(0.98 - 0.14 * weave_h + 0.04 * (1.0 - crumple), 0.82, 0.99)
    r_img = np.ones((sz, sz, 4), dtype=np.float32)
    r_img[:, :, 0] = r_val
    r_img[:, :, 1] = r_val
    r_img[:, :, 2] = r_val

    _save_np_image(col_path, col, is_data=False)
    _save_np_image(hgt_path, h_img, is_data=True)
    _save_np_image(rgh_path, r_img, is_data=True)
    return col_path, hgt_path, rgh_path


def _ensure_slavic_trim_textures(out_dir):
    """Generate crisp tileable Kievan Rus' crimson-red geometric diamond & cross-stitch
    embroidery border (albedo + bump) stitched onto warm coarse unbleached linen."""
    os.makedirs(out_dir, exist_ok=True)
    col_path = os.path.join(out_dir, "slavic_trim_color.png")
    hgt_path = os.path.join(out_dir, "slavic_trim_height.png")

    w, h = 512, 256
    y_idx, x_idx = np.mgrid[0:h, 0:w]

    # Visible coarse linen weave ground matching kosovorotka cloth
    warp = np.sin(x_idx * 0.78)
    weft = np.sin(y_idx * 0.78)
    weave = 0.88 + 0.10 * warp * weft + 0.05 * np.sin(x_idx * 0.17)
    base_rgb = np.array([0.80, 0.74, 0.64], dtype=np.float32)
    img = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = np.clip(base_rgb[c] * weave, 0.0, 1.0)

    gx = (x_idx * 32) // w
    gy = (y_idx * 16) // h
    fx = ((x_idx * 32) % w) / float(w) - 0.5
    fy = ((y_idx * 16) % h) / float(h) - 0.5

    mx = gx % 16
    dx = np.abs(mx - 7.5)
    dy = np.abs(gy - 7.5)

    border_outer = (gy == 1) | (gy == 14)
    border_dots = ((gy == 2) | (gy == 13)) & ((mx % 2) == 0)
    diamond_ring = ((np.abs((dx + dy) - 4.0) < 0.75) | (np.abs((dx + dy) - 3.0) < 0.6)) & (gy >= 3) & (gy <= 12)
    center_cross = ((dx < 1.0) & (dy <= 1.6)) | ((dy < 1.0) & (dx <= 1.6))
    edge_dx = np.minimum(mx, 15 - mx)
    edge_diamond = (np.abs((edge_dx + dy) - 2.5) < 0.65) & (gy >= 4) & (gy <= 11)

    stitch_mask = border_outer | border_dots | diamond_ring | center_cross | edge_diamond
    x_shape = np.maximum(1.0 - np.abs(fx - fy) * 2.6, 1.0 - np.abs(fx + fy) * 2.6)
    x_shape = np.clip(x_shape, 0.0, 1.0)

    crimson_hi = np.array([0.56, 0.15, 0.12], dtype=np.float32)
    crimson_lo = np.array([0.33, 0.08, 0.07], dtype=np.float32)

    stitch_alpha = np.where(stitch_mask, 0.58 + 0.42 * x_shape, 0.0)
    for c in range(3):
        thread_c = crimson_lo[c] * (1.0 - x_shape) + crimson_hi[c] * x_shape
        img[:, :, c] = img[:, :, c] * (1.0 - stitch_alpha) + thread_c * stitch_alpha

    # Subtle stitched seam darkening right along the outer border edge (gy == 0 or 15)
    edge_seam = np.where((gy == 0) | (gy == 15), 0.86, 1.0).astype(np.float32)
    for c in range(3):
        img[:, :, c] *= edge_seam

    height = np.clip(0.28 + 0.16 * weave + 0.54 * stitch_alpha, 0.0, 1.0)
    h_img = np.ones((h, w, 4), dtype=np.float32)
    h_img[:, :, 0] = height
    h_img[:, :, 1] = height
    h_img[:, :, 2] = height

    _save_np_image(col_path, img, is_data=False)
    _save_np_image(hgt_path, h_img, is_data=True)
    return col_path, hgt_path


def _ensure_belt_weave_textures(out_dir):
    """Generate authentic Slavic woven crimson-and-ochre chevron braided belt (кушак/пояс)
    matching ref_sheet_v1.jpg."""
    os.makedirs(out_dir, exist_ok=True)
    col_path = os.path.join(out_dir, "belt_braid_color.png")
    hgt_path = os.path.join(out_dir, "belt_braid_height.png")

    w, h = 512, 256
    y_idx, x_idx = np.mgrid[0:h, 0:w]
    u = x_idx.astype(np.float32) / float(w)
    v = y_idx.astype(np.float32) / float(h)

    # Chevron herringbone woven wool sash: bold crimson edges + woven ochre/gold chevron center!
    v_sym = np.abs(v - 0.5) * 2.0  # 0 at belt center, 1 at top/bottom edge
    chev_phase = (u * 14.0 + v_sym * 2.2) % 1.0
    rib = np.sin(np.pi * chev_phase)
    strand = 0.5 + 0.5 * np.sin((u * 42.0 - v_sym * 10.0) * math.pi)

    # Crimson wool base, ochre-gold woven chevron stripes through the middle band
    is_gold = (v_sym < 0.62) & (chev_phase > 0.34) & (chev_phase < 0.68)
    is_edge_gold = (v_sym > 0.72) & (v_sym < 0.84) & (((np.floor(u * 28.0).astype(np.int32)) % 2) == 0)
    gold_m = np.where(is_gold | is_edge_gold, 0.85, 0.0).astype(np.float32)

    crimson = np.array([0.48, 0.11, 0.08], dtype=np.float32)
    ochre = np.array([0.78, 0.50, 0.21], dtype=np.float32)
    shade = 0.68 + 0.32 * rib * (0.78 + 0.22 * strand)

    img = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        base = crimson[c] * (1.0 - gold_m) + ochre[c] * gold_m
        img[:, :, c] = np.clip(base * shade, 0.0, 1.0)

    height = np.clip(0.25 + 0.55 * rib + 0.20 * strand, 0.0, 1.0)
    h_img = np.ones((h, w, 4), dtype=np.float32)
    h_img[:, :, 0] = height
    h_img[:, :, 1] = height
    h_img[:, :, 2] = height

    _save_np_image(col_path, img, is_data=False)
    _save_np_image(hgt_path, h_img, is_data=True)
    return col_path, hgt_path


def _ensure_lapti_weave_textures(out_dir):
    """Generate crisp 45-degree diagonal woven linden-bark bast strip basketweave (color + height)."""
    os.makedirs(out_dir, exist_ok=True)
    col_path = os.path.join(out_dir, "lapti_bast_color.png")
    hgt_path = os.path.join(out_dir, "lapti_bast_height.png")

    sz = 512
    y_idx, x_idx = np.mgrid[0:sz, 0:sz]
    u = x_idx / float(sz)
    v = y_idx / float(sz)

    freq = 10.0
    su = (u + v) * freq
    sv = (u - v) * freq
    iu = np.floor(su).astype(np.int32)
    iv = np.floor(sv).astype(np.int32)
    fu = su - iu
    fv = sv - iv
    u_on_top = ((iu + iv) % 2) == 0

    arch_u = np.sin(np.pi * fu)
    arch_v = np.sin(np.pi * fv)
    edge_u = np.clip(np.minimum(fu, 1.0 - fu) / 0.14, 0.0, 1.0)
    edge_v = np.clip(np.minimum(fv, 1.0 - fv) / 0.14, 0.0, 1.0)

    h_u = (0.35 + 0.55 * (arch_v ** 0.65)) * (0.25 + 0.75 * edge_u)
    h_v = (0.35 + 0.55 * (arch_u ** 0.65)) * (0.25 + 0.75 * edge_v)
    height = np.where(u_on_top, h_u, h_v)

    fib_u = 0.91 + 0.09 * np.sin(su * 24.0 + np.sin(sv * 4.0))
    fib_v = 0.91 + 0.09 * np.sin(sv * 24.0 + np.sin(su * 4.0))
    fiber = np.where(u_on_top, fib_u, fib_v)

    strip_id = np.where(u_on_top, iu * 7 + iv * 3, iv * 11 + iu * 5)
    tone_var = 0.86 + 0.24 * (np.sin(strip_id * 1.73) * 0.5 + 0.5)
    ao_weave = 0.40 + 0.60 * np.clip(height / 0.82, 0.0, 1.0)
    base_rgb = np.array([0.62, 0.44, 0.25], dtype=np.float32)

    img = np.ones((sz, sz, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = np.clip(base_rgb[c] * tone_var * fiber * ao_weave, 0.0, 1.0)

    h_img = np.ones((sz, sz, 4), dtype=np.float32)
    h_val = np.clip(height * fiber, 0.0, 1.0)
    h_img[:, :, 0] = h_val
    h_img[:, :, 1] = h_val
    h_img[:, :, 2] = h_val

    _save_np_image(col_path, img, is_data=False)
    _save_np_image(hgt_path, h_img, is_data=True)
    return col_path, hgt_path


def _new_material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf


def _load_img(path, is_data=False):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.is_data = is_data
    return img


def _math(nt, op, a=None, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    if a is not None:
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = float(a)
        else:
            nt.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            n.inputs[1].default_value = float(b)
        else:
            nt.links.new(b, n.inputs[1])
    return n.outputs[0]


def _map_range(nt, val, fmin, fmax, tmin, tmax, clamp=True):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = clamp
    n.inputs["From Min"].default_value = float(fmin)
    n.inputs["From Max"].default_value = float(fmax)
    n.inputs["To Min"].default_value = float(tmin)
    n.inputs["To Max"].default_value = float(tmax)
    nt.links.new(val, n.inputs["Value"])
    return n.outputs["Result"]


def _mix_rgba(nt, blend_type, fac, col_a, col_b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend_type
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, n.inputs[0])
    if isinstance(col_a, tuple):
        n.inputs[6].default_value = col_a
    else:
        nt.links.new(col_a, n.inputs[6])
    if isinstance(col_b, tuple):
        n.inputs[7].default_value = col_b
    else:
        nt.links.new(col_b, n.inputs[7])
    return n.outputs[2]


def _build_fold_nodes(nt, geo_pos, uv_sock, mode):
    """Build garment-specific directional drapery fold height (0..1) and warm crease shade (0..1)
    so cloth folds bake cleanly into BOTH Base Color and Tangent-Space Normal Map!"""
    L = nt.links.new
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo_pos, sep_p.inputs["Vector"])
    px, py, pz = sep_p.outputs["X"], sep_p.outputs["Y"], sep_p.outputs["Z"]

    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_sock, sep_uv.inputs["Vector"])
    u_s, v_s = sep_uv.outputs["X"], sep_uv.outputs["Y"]

    if mode == "kosovorotka":
        # 1. Organic, non-repeating vertical gather folds radiating from the belt (Z=0.99)
        # (Anisotropic distorted TexNoise -> natural irregular cloth drapery, zero zebra stripes!)
        mp_v = nt.nodes.new("ShaderNodeMapping")
        mp_v.inputs["Scale"].default_value = (9.5, 9.5, 1.5)
        L(geo_pos, mp_v.inputs["Vector"])
        nz_v = nt.nodes.new("ShaderNodeTexNoise")
        nz_v.inputs["Scale"].default_value = 1.6
        nz_v.inputs["Detail"].default_value = 3.5
        nz_v.inputs["Roughness"].default_value = 0.44
        nz_v.inputs["Distortion"].default_value = 0.45
        L(mp_v.outputs["Vector"], nz_v.inputs["Vector"])

        abs_x = _math(nt, "ABSOLUTE", px)
        torso_mask = _map_range(nt, abs_x, 0.21, 0.27, 1.0, 0.0)
        belt_dist = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", pz, dims.BELT_CENTER_Z))
        belt_env = _map_range(nt, belt_dist, 0.02, 0.36, 1.0, 0.38)
        torso_folds = _math(nt, "MULTIPLY", _map_range(nt, nz_v.outputs["Fac"], 0.28, 0.74, 0.0, 1.0), _math(nt, "MULTIPLY", torso_mask, belt_env))

        # 2. Organic sleeve bend & cuff gather creases (non-periodic stretched noise along arm!)
        mp_sl = nt.nodes.new("ShaderNodeMapping")
        mp_sl.inputs["Scale"].default_value = (4.2, 2.0, 2.0)
        L(geo_pos, mp_sl.inputs["Vector"])
        nz_sl = nt.nodes.new("ShaderNodeTexNoise")
        nz_sl.inputs["Scale"].default_value = 1.9
        nz_sl.inputs["Detail"].default_value = 3.5
        nz_sl.inputs["Roughness"].default_value = 0.45
        nz_sl.inputs["Distortion"].default_value = 0.55
        L(mp_sl.outputs["Vector"], nz_sl.inputs["Vector"])

        sleeve_mask = _map_range(nt, abs_x, 0.21, 0.27, 0.0, 1.0)
        sleeve_folds = _math(nt, "MULTIPLY", _map_range(nt, nz_sl.outputs["Fac"], 0.28, 0.74, 0.0, 1.0), sleeve_mask)

        # 3. Broad organic fabric rumple across chest/back/shoulders
        nz_broad = nt.nodes.new("ShaderNodeTexNoise")
        nz_broad.inputs["Scale"].default_value = 6.5
        nz_broad.inputs["Detail"].default_value = 4.0
        nz_broad.inputs["Roughness"].default_value = 0.50
        L(geo_pos, nz_broad.inputs["Vector"])

        fold_h = _math(nt, "ADD", _math(nt, "ADD", _math(nt, "MULTIPLY", torso_folds, 0.55), _math(nt, "MULTIPLY", sleeve_folds, 0.50)), _math(nt, "MULTIPLY", nz_broad.outputs["Fac"], 0.38), clamp=True)

        # Subtle hand-stitched armhole seam groove at |X| ≈ 0.225
        seam_d = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", abs_x, 0.225))
        seam_groove = _map_range(nt, seam_d, 0.002, 0.010, 0.0, 1.0)
        fold_h = _math(nt, "MULTIPLY", fold_h, _map_range(nt, seam_groove, 0.0, 1.0, 0.68, 1.0))

        # Warm contact shadow under the bloused waist & red belt + natural top-to-bottom light falloff
        under_belt = _map_range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", pz, 0.965)), 0.012, 0.065, 0.80, 1.0)
        top_light = _map_range(nt, pz, 0.70, 1.48, 0.90, 1.05)
        fold_shade = _math(nt, "MULTIPLY", _map_range(nt, fold_h, 0.16, 0.86, 0.76, 1.10), _math(nt, "MULTIPLY", under_belt, top_light))
        return fold_h, fold_shade

    elif mode == "portki":
        # Organic heavy wool/linen trouser drapery: vertical leg hang + irregular bunched knee folds!
        mp_leg = nt.nodes.new("ShaderNodeMapping")
        mp_leg.inputs["Scale"].default_value = (8.0, 8.0, 1.5)
        L(geo_pos, mp_leg.inputs["Vector"])
        nz_v = nt.nodes.new("ShaderNodeTexNoise")
        nz_v.inputs["Scale"].default_value = 1.6
        nz_v.inputs["Detail"].default_value = 3.5
        nz_v.inputs["Roughness"].default_value = 0.45
        nz_v.inputs["Distortion"].default_value = 0.45
        L(mp_leg.outputs["Vector"], nz_v.inputs["Vector"])

        mp_kn = nt.nodes.new("ShaderNodeMapping")
        mp_kn.inputs["Scale"].default_value = (2.4, 2.4, 7.0)
        L(geo_pos, mp_kn.inputs["Vector"])
        nz_kn = nt.nodes.new("ShaderNodeTexNoise")
        nz_kn.inputs["Scale"].default_value = 1.8
        nz_kn.inputs["Detail"].default_value = 3.5
        nz_kn.inputs["Roughness"].default_value = 0.45
        nz_kn.inputs["Distortion"].default_value = 0.50
        L(mp_kn.outputs["Vector"], nz_kn.inputs["Vector"])

        knee_mask = _map_range(nt, pz, 0.35, 0.56, 1.0, 0.25)
        fold_h = _math(nt, "ADD", _math(nt, "MULTIPLY", _map_range(nt, nz_v.outputs["Fac"], 0.26, 0.74, 0.0, 1.0), 0.58), _math(nt, "MULTIPLY", _map_range(nt, nz_kn.outputs["Fac"], 0.26, 0.74, 0.0, 1.0), _math(nt, "MULTIPLY", knee_mask, 0.52)), clamp=True)

        abs_x = _math(nt, "ABSOLUTE", px)
        inner_dark = _map_range(nt, abs_x, 0.02, 0.14, 0.80, 1.04)
        top_dark = _map_range(nt, pz, 0.65, 0.85, 1.0, 0.78)
        fold_shade = _math(nt, "MULTIPLY", _map_range(nt, fold_h, 0.18, 0.86, 0.74, 1.12), _math(nt, "MULTIPLY", inner_dark, top_dark))
        return fold_h, fold_shade

    elif mode == "onuchi":
        # Distinct overlapping helical cloth strips matching parts/lapti.py (7 turns across v_o=0..2.6, u_o=0..1.5)!
        # phase = fract(v_s * (7.0 / 2.6) + u_s * (1.0 / 1.5))
        t_v = _math(nt, "MULTIPLY", v_s, 7.0 / 2.6)
        t_u = _math(nt, "MULTIPLY", u_s, 1.0 / 1.5)
        phase_raw = _math(nt, "ADD", t_v, t_u)
        phase = _math(nt, "FRACT", phase_raw)

        # Sharp step ridge at overlap edge (phase near 0 -> tucked under dark shadow; phase near 0.92 -> raised lip!)
        step_h = _map_range(nt, phase, 0.0, 0.14, 0.0, 1.0)
        lip_h = _math(nt, "MULTIPLY", step_h, _map_range(nt, phase, 0.14, 1.0, 0.62, 1.0))

        # Per-strip warm/cool tonal variation so neighboring wrapped turns read separately!
        strip_id = _math(nt, "FLOOR", phase_raw)
        strip_var = _map_range(nt, _math(nt, "SINE", _math(nt, "MULTIPLY", strip_id, 2.3)), -1.0, 1.0, 0.90, 1.08)

        # Deep warm shadow line right under each overlapping strip hem!
        edge_ao = _map_range(nt, phase, 0.0, 0.16, 0.62, 1.04)
        fold_shade = _math(nt, "MULTIPLY", edge_ao, strip_var)
        return lip_h, fold_shade

    # Default neutral
    val = nt.nodes.new("ShaderNodeValue")
    val.outputs[0].default_value = 0.5
    val1 = nt.nodes.new("ShaderNodeValue")
    val1.outputs[0].default_value = 1.0
    return val.outputs[0], val1.outputs[0]


def _make_garment_cloth_material(
    name,
    tint_hex,
    crease_hex,
    proc_cloth,
    lib_folder,
    uv_scale=2.4,
    ao_amt=0.55,
    ao_dist=0.07,
    hem_dirt=False,
    hem_z=0.70,
    fold_mode="kosovorotka",
    weave_bump=0.72,
    fold_bump=0.85,
):
    """Build a realistic multi-layered homespun garment material combining:
    1) High-definition coarse hand-loomed flax/wool weave (color + height + matte roughness)
    2) Auto-stretched library Linen photograph for subtle natural photo irregularity
    3) Garment-specific directional drapery folds & seams (baked into Base Color + Normal Map)
    4) Cycles local AO + warm crease tinting + road-dust hem gradient.
    """
    m, nt, bsdf = _new_material(name)
    L = nt.links.new
    col_tex, hgt_tex, rgh_tex = proc_cloth

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    L(uvn.outputs["UV"], mp.inputs["Vector"])

    # 1. Primary coarse homespun weave (clearly readable at 2048!)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_img(col_tex, False)
    L(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.nodes.active = tc

    # 2. Library Linen photograph auto-stretched to its real [0.73..0.86] range at broad scale
    mp_lib = nt.nodes.new("ShaderNodeMapping")
    mp_lib.inputs["Scale"].default_value = (1.35, 1.35, 1.0)
    L(uvn.outputs["UV"], mp_lib.inputs["Vector"])
    tlib = nt.nodes.new("ShaderNodeTexImage")
    tlib.image = _load_img(os.path.join(lib_folder, "color.jpg"), False)
    L(mp_lib.outputs["Vector"], tlib.inputs["Vector"])
    lib_bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(tlib.outputs["Color"], lib_bw.inputs["Color"])
    lib_norm = _map_range(nt, lib_bw.outputs["Val"], 0.72, 0.86, 0.88, 1.12)

    # Broad warm/aged cloth mottling (natural unbleached dye / sun wear variation across the garment)
    nz_m = nt.nodes.new("ShaderNodeTexNoise")
    nz_m.inputs["Scale"].default_value = 3.2
    nz_m.inputs["Detail"].default_value = 4.0
    L(geo.outputs["Position"], nz_m.inputs["Vector"])
    mottle = _map_range(nt, nz_m.outputs["Fac"], 0.25, 0.75, 0.88, 1.10)

    # Combine tint * coarse weave * photo irregularity * mottle
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, (*_hex_linear(tint_hex), 1.0), tc.outputs["Color"])
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, col_sock, _math(nt, "MULTIPLY", lib_norm, mottle))

    # 3. Directional garment drapery folds & warm crease shading
    fold_h, fold_shade = _build_fold_nodes(nt, geo.outputs["Position"], uvn.outputs["UV"], fold_mode)
    # Mix warm crease tint into deep fold troughs (rich painterly warmth, never harsh blotches)
    crease_fac = _map_range(nt, fold_shade, 0.68, 1.02, 0.42, 0.0)
    col_sock = _mix_rgba(nt, "MIX", crease_fac, col_sock, (*_hex_linear(crease_hex), 1.0))
    # Subtle warm highlight on fold crests
    crest_boost = _map_range(nt, fold_shade, 0.96, 1.14, 1.0, 1.08)
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, col_sock, crest_boost)

    # 4. Cycles local AO into deep geometry crevices (under belt, collar, armhole, obory cords!)
    if ao_amt > 0.0:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.only_local = True
        ao.samples = 16
        ao.inputs["Distance"].default_value = ao_dist
        ao_fac = _map_range(nt, ao.outputs["AO"], 0.15, 0.95, ao_amt, 0.0)
        col_sock = _mix_rgba(nt, "MIX", ao_fac, col_sock, (*_hex_linear(crease_hex), 1.0))

    # 5. Subtle earthy road dust darkening along lower hem / cuffs / ankles
    if hem_dirt:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(geo.outputs["Position"], sep.inputs["Vector"])
        h_r = _map_range(nt, sep.outputs["Z"], hem_z, hem_z + 0.18, 0.24, 0.0)
        nz_d = nt.nodes.new("ShaderNodeTexNoise")
        nz_d.inputs["Scale"].default_value = 9.0
        nz_d.inputs["Detail"].default_value = 4.0
        L(geo.outputs["Position"], nz_d.inputs["Vector"])
        dirt_m = _math(nt, "MULTIPLY", h_r, _map_range(nt, nz_d.outputs["Fac"], 0.2, 0.8, 0.45, 1.25), clamp=True)
        col_sock = _mix_rgba(nt, "MIX", dirt_m, col_sock, (*_hex_linear("#43382B"), 1.0))

    L(col_sock, bsdf.inputs["Base Color"])

    # Dry matte fabric roughness (weave pores + fold creases dead matte, never plastic!)
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = _load_img(rgh_tex, True)
    L(mp.outputs["Vector"], tr.inputs["Vector"])
    r_bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(tr.outputs["Color"], r_bw.inputs["Color"])
    r_out = _math(nt, "ADD", r_bw.outputs["Val"], _math(nt, "MULTIPLY", crease_fac, 0.08), clamp=True)
    L(r_out, bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    # Dual-scale Tangent-Space Bump -> Normal: coarse weave threads + directional drapery folds!
    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = _load_img(hgt_tex, True)
    L(mp.outputs["Vector"], th.inputs["Vector"])

    bump_folds = nt.nodes.new("ShaderNodeBump")
    bump_folds.inputs["Strength"].default_value = fold_bump
    bump_folds.inputs["Distance"].default_value = 0.014
    L(fold_h, bump_folds.inputs["Height"])

    bump_weave = nt.nodes.new("ShaderNodeBump")
    bump_weave.inputs["Strength"].default_value = weave_bump
    bump_weave.inputs["Distance"].default_value = 0.0045
    L(th.outputs["Color"], bump_weave.inputs["Height"])
    L(bump_folds.outputs["Normal"], bump_weave.inputs["Normal"])
    L(bump_weave.outputs["Normal"], bsdf.inputs["Normal"])

    return m


def _make_simple_lib_material(name, tint_hex, lib_folder, uv_scale=3.0, rough=(0.74, 0.90), ao_amt=0.45, ao_dist=0.03, bump_strength=0.55):
    """Simple library-texture material for wooden button and dark brown obory cords."""
    m, nt, bsdf = _new_material(name)
    L = nt.links.new
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    L(uvn.outputs["UV"], mp.inputs["Vector"])

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_img(os.path.join(lib_folder, "color.jpg"), False)
    L(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.nodes.active = tc

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    L(tc.outputs["Color"], bw.inputs["Color"])
    pat = _map_range(nt, bw.outputs["Val"], 0.15, 0.85, 0.62, 1.20)
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, (*_hex_linear(tint_hex), 1.0), pat)

    if ao_amt > 0.0:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.only_local = True
        ao.samples = 12
        ao.inputs["Distance"].default_value = ao_dist
        ao_r = _map_range(nt, ao.outputs["AO"], 0.0, 1.0, 1.0 - ao_amt, 1.0)
        col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, col_sock, ao_r)

    L(col_sock, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.5 * (rough[0] + rough[1])
    bsdf.inputs["Metallic"].default_value = 0.0

    norm_path = os.path.join(lib_folder, "normal.jpg")
    if os.path.exists(norm_path):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = _load_img(norm_path, True)
        L(mp.outputs["Vector"], tn.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.uv_map = "UVMap"
        nmap.inputs["Strength"].default_value = bump_strength
        L(tn.outputs["Color"], nmap.inputs["Color"])
        L(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _make_trim_material(name, col_path, hgt_path):
    m, nt, bsdf = _new_material(name)
    L = nt.links.new
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_img(col_path, False)
    L(uvn.outputs["UV"], tc.inputs["Vector"])
    nt.nodes.active = tc

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.only_local = True
    ao.samples = 14
    ao.inputs["Distance"].default_value = 0.045
    ao_r = _map_range(nt, ao.outputs["AO"], 0.0, 1.0, 0.58, 1.0)
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, tc.outputs["Color"], ao_r)
    L(col_sock, bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Metallic"].default_value = 0.0

    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = _load_img(hgt_path, True)
    L(uvn.outputs["UV"], th.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.65
    bump.inputs["Distance"].default_value = 0.004
    L(th.outputs["Color"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _make_belt_material(name, col_path, hgt_path):
    """Authentic Slavic crimson-and-ochre woven chevron belt."""
    m, nt, bsdf = _new_material(name)
    L = nt.links.new
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_img(col_path, False)
    L(uvn.outputs["UV"], tc.inputs["Vector"])
    nt.nodes.active = tc

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.only_local = True
    ao.samples = 14
    ao.inputs["Distance"].default_value = 0.04
    ao_r = _map_range(nt, ao.outputs["AO"], 0.0, 1.0, 0.50, 1.0)
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, tc.outputs["Color"], ao_r)
    L(col_sock, bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.86
    bsdf.inputs["Metallic"].default_value = 0.0

    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = _load_img(hgt_path, True)
    L(uvn.outputs["UV"], th.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.80
    bump.inputs["Distance"].default_value = 0.005
    L(th.outputs["Color"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _make_bast_material(name, col_path, hgt_path):
    """Woven linden-bark bast shoe material combining diagonal basketweave + AO + bump."""
    m, nt, bsdf = _new_material(name)
    L = nt.links.new
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_img(col_path, False)
    L(uvn.outputs["UV"], tc.inputs["Vector"])
    nt.nodes.active = tc

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.only_local = True
    ao.samples = 14
    ao.inputs["Distance"].default_value = 0.045
    ao_r = _map_range(nt, ao.outputs["AO"], 0.0, 1.0, 0.48, 1.0)
    col_sock = _mix_rgba(nt, "MULTIPLY", 1.0, tc.outputs["Color"], ao_r)
    L(col_sock, bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.87
    bsdf.inputs["Metallic"].default_value = 0.0

    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = _load_img(hgt_path, True)
    L(uvn.outputs["UV"], th.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.78
    bump.inputs["Distance"].default_value = 0.0055
    L(th.outputs["Color"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_role_materials(tex_dir):
    linen_proc = _ensure_homespun_cloth_textures(tex_dir, kind="linen")
    wool_proc = _ensure_homespun_cloth_textures(tex_dir, kind="wool")
    trim_col, trim_hgt = _ensure_slavic_trim_textures(tex_dir)
    belt_col, belt_hgt = _ensure_belt_weave_textures(tex_dir)
    bast_col, bast_hgt = _ensure_lapti_weave_textures(tex_dir)

    linen_dir = os.path.join(dims.LIB, "Linen")
    rope_dir = os.path.join(dims.LIB, "Rope001")
    wood_dir = os.path.join(dims.LIB, "Wood059")

    kosovorotka_mats = [
        _make_garment_cloth_material(
            "Koso_Linen",
            tint_hex="#DED1BA",
            crease_hex="#7A6850",
            proc_cloth=linen_proc,
            lib_folder=linen_dir,
            uv_scale=2.7,
            ao_amt=0.55,
            ao_dist=0.075,
            hem_dirt=True,
            hem_z=dims.HEM_Z,
            fold_mode="kosovorotka",
            weave_bump=0.45,
            fold_bump=0.52,
        ),
        _make_trim_material("Koso_Trim", trim_col, trim_hgt),
        _make_belt_material("Koso_Belt", belt_col, belt_hgt),
        _make_simple_lib_material(
            "Koso_Button", "#5A3D28", wood_dir, uv_scale=2.0, rough=(0.65, 0.80),
            ao_amt=0.40, ao_dist=0.02, bump_strength=0.25,
        ),
    ]

    portki_mats = [
        _make_garment_cloth_material(
            "Portki_Linen",
            tint_hex="#695C4A",
            crease_hex="#2B241B",
            proc_cloth=wool_proc,
            lib_folder=linen_dir,
            uv_scale=2.9,
            ao_amt=0.58,
            ao_dist=0.085,
            hem_dirt=True,
            hem_z=dims.PORTKI_CUFF_Z,
            fold_mode="portki",
            weave_bump=0.52,
            fold_bump=0.58,
        ),
    ]

    lapti_mats = [
        _make_bast_material("Lapti_Bast", bast_col, bast_hgt),
        _make_garment_cloth_material(
            "Lapti_Onuchi",
            tint_hex="#C6BAAE",
            crease_hex="#5A4F40",
            proc_cloth=linen_proc,
            lib_folder=linen_dir,
            uv_scale=3.0,
            ao_amt=0.65,
            ao_dist=0.042,
            hem_dirt=True,
            hem_z=0.055,
            fold_mode="onuchi",
            weave_bump=0.48,
            fold_bump=0.72,
        ),
        _make_simple_lib_material(
            "Lapti_Obory", "#3D2B1F", rope_dir, uv_scale=3.0, rough=(0.78, 0.90),
            ao_amt=0.50, ao_dist=0.025, bump_strength=0.55,
        ),
    ]

    return {
        "kosovorotka": kosovorotka_mats,
        "portki": portki_mats,
        "lapti": lapti_mats,
    }


def _bake_emit_socket(scene, obj, img, socket_name, samples):
    undo = []
    try:
        for m in obj.data.materials:
            if m is None or not m.use_nodes:
                continue
            nt = m.node_tree
            bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
            out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
            if bsdf is None or out is None:
                continue
            em = nt.nodes.new("ShaderNodeEmission")
            src = bsdf.inputs[socket_name]
            if src.links:
                nt.links.new(src.links[0].from_socket, em.inputs["Color"])
            else:
                v = src.default_value
                em.inputs["Color"].default_value = (v, v, v, 1.0) if isinstance(v, float) else tuple(v)
            old = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            ti = nt.nodes.new("ShaderNodeTexImage")
            ti.image = img
            nt.nodes.active = ti
            undo.append((nt, em, ti, out, old))
        scene.cycles.samples = samples
        bpy.ops.object.bake(
            type="EMIT",
            use_clear=True,
            margin=max(6, img.size[0] // 96),
            margin_type="ADJACENT_FACES",
            target="IMAGE_TEXTURES",
        )
    finally:
        for nt, em, ti, out, old in undo:
            nt.nodes.remove(em)
            nt.nodes.remove(ti)
            if old is not None:
                nt.links.new(old, out.inputs["Surface"])


def _bake_normal_map(scene, obj, img):
    undo = []
    try:
        for m in obj.data.materials:
            if m is None or not m.use_nodes:
                continue
            nt = m.node_tree
            ti = nt.nodes.new("ShaderNodeTexImage")
            ti.image = img
            nt.nodes.active = ti
            undo.append((nt, ti))
        scene.cycles.samples = 6
        bpy.ops.object.bake(
            type="NORMAL",
            normal_space="TANGENT",
            use_clear=True,
            margin=max(6, img.size[0] // 96),
            margin_type="ADJACENT_FACES",
            target="IMAGE_TEXTURES",
        )
    finally:
        for nt, ti in undo:
            nt.nodes.remove(ti)


def bake_garment_in_place(scene, obj, out_dir, prefix, size=2048, samples=20):
    """Bake `obj`'s layered materials into a single crisp 2048x2048 glTF-ready PBR material
    (color + ORM + tangent-space normal) while preserving vertex groups and Armature modifier!"""
    os.makedirs(out_dir, exist_ok=True)
    me = obj.data

    arm_mods = [mod for mod in obj.modifiers if mod.type == "ARMATURE"]
    for mod in arm_mods:
        mod.show_viewport = False
        mod.show_render = False

    bake_uv = me.uv_layers.get("UVBake") or me.uv_layers.new(name="UVBake")
    me.uv_layers.active = bake_uv
    # Important: active_render stays on UVBake for tangent normal baking? Wait: Blender bakes into
    # `active`, using active UV's tangents! Keep active = bake_uv while shader nodes read "UVMap".

    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    obj.select_set(True)
    vl.objects.active = obj

    r = scene.render
    prev_engine = r.engine
    prev_dev = scene.cycles.device
    prev_samples = scene.cycles.samples

    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            island_margin=0.0,
            area_weight=0.0,
            correct_aspect=True,
            scale_to_bounds=False,
        )
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.004, shape_method="CONCAVE")
        bpy.ops.object.mode_set(mode="OBJECT")

        r.engine = "CYCLES"
        scene.cycles.device = "CPU"

        col_img = bpy.data.images.new(f"{prefix}_color", size, size, alpha=False)
        col_img.colorspace_settings.is_data = False
        _bake_emit_socket(scene, obj, col_img, "Base Color", samples)

        rgh_img = bpy.data.images.new(f"{prefix}_rough", size, size, alpha=False)
        rgh_img.colorspace_settings.is_data = True
        _bake_emit_socket(scene, obj, rgh_img, "Roughness", 1)

        nrm_img = bpy.data.images.new(f"{prefix}_normal", size, size, alpha=False)
        nrm_img.colorspace_settings.is_data = True
        _bake_normal_map(scene, obj, nrm_img)
    finally:
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        r.engine = prev_engine
        scene.cycles.device = prev_dev
        scene.cycles.samples = prev_samples

    col_path = os.path.join(out_dir, f"{prefix}_color.png")
    orm_path = os.path.join(out_dir, f"{prefix}_orm.png")
    nrm_path = os.path.join(out_dir, f"{prefix}_normal.png")

    col_img.filepath_raw = col_path
    col_img.file_format = "PNG"
    col_img.save()

    px = np.empty(size * size * 4, np.float32)
    rgh_img.pixels.foreach_get(px)
    orm = px.reshape(-1, 4).copy()
    orm[:, 1] = orm[:, 0]  # G = Roughness
    orm[:, 0] = 1.0        # R = AO (baked into Base Color)
    orm[:, 2] = 0.0        # B = Metallic = 0
    orm[:, 3] = 1.0
    bpy.data.images.remove(rgh_img)

    orm_img = bpy.data.images.new(f"{prefix}_orm", size, size, alpha=False)
    orm_img.colorspace_settings.is_data = True
    orm_img.pixels.foreach_set(orm.ravel())
    orm_img.filepath_raw = orm_path
    orm_img.file_format = "PNG"
    orm_img.save()

    nrm_img.filepath_raw = nrm_path
    nrm_img.file_format = "PNG"
    nrm_img.save()

    baked_mat, nt, bsdf = _new_material(f"{prefix}_baked")
    L = nt.links.new

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = col_img
    L(tc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.nodes.active = tc

    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = orm_img
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(to.outputs["Color"], sep.inputs["Color"])
    L(sep.outputs[1], bsdf.inputs["Roughness"])
    L(sep.outputs[2], bsdf.inputs["Metallic"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nrm_img
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    L(tn.outputs["Color"], nmap.inputs["Color"])
    L(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    me.materials.clear()
    me.materials.append(baked_mat)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))

    old_uv = me.uv_layers.get("UVMap")
    if old_uv is not None:
        me.uv_layers.remove(old_uv)
    me.uv_layers[0].name = "UVMap"
    me.uv_layers[0].active = True
    me.uv_layers[0].active_render = True

    for mod in arm_mods:
        mod.show_viewport = True
        mod.show_render = True

    return {"color": col_path, "orm": orm_path, "normal": nrm_path, "tris": sum(len(p.vertices) - 2 for p in me.polygons)}
