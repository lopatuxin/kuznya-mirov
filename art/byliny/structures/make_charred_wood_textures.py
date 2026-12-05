# Generate an authentic, organic 2048x2048 PBR texture set of fire-charred pine timber
# in `art/transport/textures/CharredWood/` (color.jpg, normal.jpg, arm.jpg):
#   - Organic irregular longitudinal wood-fiber fissures (variable widths, pinching open/shut,
#     jagged high-frequency edges — ZERO uniform brick rows or cobblestone polygons!)
#   - Staggered jagged perpendicular thermal cross-cracks ("alligator checking") breaking the
#     blistered carbon crust into rough elongated wood-char chunks
#   - Heavy real-photo Bark014 + Bark002 + Wood033 fibrous wood/bark embossing
#   - Calibrated for `scene3d.wgsl` GGX lighting & 55-deg isometric readability:
#     pitch-black splits (sRGB 0.02), faceted jet-graphite charcoal blocks (sRGB 0.11..0.22,
#     vitreous satin roughness 0.24..0.42 catching crisp sunlit carbon glints!), and patchy
#     dry pale-grey wood-ash dusting (sRGB 0.46..0.66, matte roughness 0.96).
#
# Run:
#   blender.exe --background --factory-startup --python make_charred_wood_textures.py

import os
import bpy
import numpy as np

REPO = r"c:\projects\kuznya-mirov"
TEX_LIB = os.path.join(REPO, "art", "transport", "textures")
OUT_DIR = os.path.join(TEX_LIB, "CharredWood")
os.makedirs(OUT_DIR, exist_ok=True)

N = 2048


def tileable_fbm(res, base_freq_x, base_freq_y, octaves=5, seed=42, persistence=0.54):
    rng = np.random.default_rng(seed)
    out = np.zeros((res, res), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    fx, fy = base_freq_x, base_freq_y
    ys = np.arange(res, dtype=np.float32)
    xs = np.arange(res, dtype=np.float32)
    for _ in range(octaves):
        grid = rng.uniform(0.0, 1.0, size=(fy, fx)).astype(np.float32)
        u = xs * (fx / res)
        v = ys * (fy / res)
        x0 = np.floor(u).astype(np.int32) % fx
        y0 = np.floor(v).astype(np.int32) % fy
        x1 = (x0 + 1) % fx
        y1 = (y0 + 1) % fy
        tx = u - np.floor(u)
        ty = v - np.floor(v)
        sx = tx * tx * (3.0 - 2.0 * tx)
        sy = ty * ty * (3.0 - 2.0 * ty)
        c00 = grid[np.ix_(y0, x0)]
        c10 = grid[np.ix_(y0, x1)]
        c01 = grid[np.ix_(y1, x0)]
        c11 = grid[np.ix_(y1, x1)]
        top = c00 * (1.0 - sx[None, :]) + c10 * sx[None, :]
        bot = c01 * (1.0 - sx[None, :]) + c11 * sx[None, :]
        out += amp * (top * (1.0 - sy[:, None]) + bot * sy[:, None])
        norm += amp
        amp *= persistence
        fx *= 2
        fy *= 2
    return out / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / np.maximum(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def load_gray(rel_path, rotate90=False):
    im = bpy.data.images.load(os.path.join(TEX_LIB, rel_path), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size[0], im.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    bpy.data.images.remove(im)
    arr = arr.reshape(h, w, 4)[::-1]
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    if rotate90:
        gray = np.rot90(gray)
    if gray.shape != (N, N):
        gh, gw = gray.shape
        ys = np.linspace(0, gh - 1, N, dtype=np.float32)
        xs = np.linspace(0, gw - 1, N, dtype=np.float32)
        y0 = np.floor(ys).astype(np.int32)
        x0 = np.floor(xs).astype(np.int32)
        y1 = np.minimum(gh - 1, y0 + 1)
        x1 = np.minimum(gw - 1, x0 + 1)
        ty = (ys - y0)[:, None]
        tx = (xs - x0)[None, :]
        gray = (
            gray[np.ix_(y0, x0)] * (1 - tx) * (1 - ty)
            + gray[np.ix_(y0, x1)] * tx * (1 - ty)
            + gray[np.ix_(y1, x0)] * (1 - tx) * ty
            + gray[np.ix_(y1, x1)] * tx * ty
        )
    return np.clip((gray - gray.mean()) / max(1e-4, gray.std()) * 0.24 + 0.5, 0.0, 1.0)


def save_rgb_jpg(rgb01, out_path):
    h, w, _ = rgb01.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb01[::-1], 0.0, 1.0)
    img = bpy.data.images.new(os.path.basename(out_path), width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = out_path
    img.file_format = 'JPEG'
    img.save()
    bpy.data.images.remove(img)


def organic_char_layer(res, n_strips_y, n_cuts_x, seed=101, warp_y=None, warp_x=None, jagged=None, crack_w_y=0.14, crack_w_x=0.10):
    """Organic irregular wood-fiber char checking:
    - Non-uniform strip widths (varying ~0.55x..1.75x via monotonic periodic LUT!)
    - Discontinuous variable-depth splits (some deep chasms, some pinched shut)
    - High-frequency jagged edges along every crack!
    """
    rng = np.random.default_rng(seed)
    u01 = np.arange(res, dtype=np.float32)[None, :] / res
    v01 = np.arange(res, dtype=np.float32)[:, None] / res

    strip_weights = rng.uniform(0.55, 1.70, size=(n_strips_y,)).astype(np.float32)
    edges_y = np.concatenate([[0.0], np.cumsum(strip_weights)]) / strip_weights.sum()

    v_warped = v01.copy()
    if warp_y is not None:
        v_warped = (v_warped + warp_y / n_strips_y) % 1.0

    row_id = np.searchsorted(edges_y[1:], v_warped, side='right')
    row_id = np.clip(row_id, 0, n_strips_y - 1)
    y0 = edges_y[row_id]
    y1 = edges_y[row_id + 1]
    strip_w = np.maximum(1e-4, y1 - y0)
    v_frac = (v_warped - y0) / strip_w
    mean_w = 1.0 / n_strips_y
    dist_y = np.minimum(v_warped - y0, y1 - v_warped) * (2.0 / mean_w)

    split_open = tileable_fbm(res, 3, n_strips_y, octaves=3, seed=seed + 19)
    split_strength = smoothstep(0.18, 0.62, split_open)

    row_phase = rng.uniform(0.0, 1.0, size=(n_strips_y,)).astype(np.float32)
    u_shifted = (u01 * n_cuts_x + row_phase[row_id]) % n_cuts_x
    if warp_x is not None:
        u_shifted = (u_shifted + warp_x) % n_cuts_x

    cut_jit = rng.uniform(-0.32, 0.32, size=(n_strips_y, n_cuts_x)).astype(np.float32)
    cut_present = (rng.uniform(0.0, 1.0, size=(n_strips_y, n_cuts_x)) > 0.18).astype(np.float32)

    col_base = np.floor(u_shifted).astype(np.int32) % n_cuts_x
    col_prev = (col_base - 1) % n_cuts_x
    col_next = (col_base + 1) % n_cuts_x
    pos_prev = (col_base - 1).astype(np.float32) + cut_jit[row_id, col_prev]
    pos_curr = col_base.astype(np.float32) + cut_jit[row_id, col_base]
    pos_next = (col_base + 1).astype(np.float32) + cut_jit[row_id, col_next]
    pos_next2 = (col_base + 2).astype(np.float32) + cut_jit[row_id, (col_base + 2) % n_cuts_x]

    in_prev = u_shifted < pos_curr
    in_next = u_shifted >= pos_next
    left_cut = np.where(in_prev, pos_prev, np.where(in_next, pos_next, pos_curr))
    right_cut = np.where(in_prev, pos_curr, np.where(in_next, pos_next2, pos_next))
    left_col = np.where(in_prev, col_prev, np.where(in_next, col_next, col_base)) % n_cuts_x
    right_col = (left_col + 1) % n_cuts_x
    block_col = left_col

    dl = u_shifted - left_cut
    dr = right_cut - u_shifted
    dl_eff = np.where(cut_present[row_id, left_col] > 0.5, dl, 1.0)
    dr_eff = np.where(cut_present[row_id, right_col] > 0.5, dr, 1.0)
    dist_x = np.minimum(dl_eff, dr_eff) * 2.0

    if jagged is not None:
        dist_y = dist_y + (jagged - 0.5) * 0.14
        dist_x = dist_x + (jagged - 0.5) * 0.12

    blk_val = rng.uniform(0.0, 1.0, size=(n_strips_y, n_cuts_x)).astype(np.float32)
    blk_h = rng.uniform(0.66, 1.05, size=(n_strips_y, n_cuts_x)).astype(np.float32)
    blk_chipped = (rng.uniform(0.0, 1.0, size=(n_strips_y, n_cuts_x)) < 0.15).astype(np.float32)
    blk_h = blk_h * (1.0 - 0.36 * blk_chipped)
    blk_tu = rng.uniform(-1.0, 1.0, size=(n_strips_y, n_cuts_x)).astype(np.float32)
    blk_tv = rng.uniform(-1.0, 1.0, size=(n_strips_y, n_cuts_x)).astype(np.float32)

    span = np.maximum(0.25, right_cut - left_cut)
    u_frac = np.clip((u_shifted - left_cut) / span, 0.0, 1.0)

    b_val = blk_val[row_id, block_col]
    b_h = blk_h[row_id, block_col]
    b_tu = blk_tu[row_id, block_col] * (u_frac - 0.5)
    b_tv = blk_tv[row_id, block_col] * (v_frac - 0.5)

    split_y_raw = smoothstep(crack_w_y * 0.16, crack_w_y * 1.40, dist_y)
    split_y = 1.0 - (1.0 - split_y_raw) * (0.35 + 0.65 * split_strength)
    cut_x = smoothstep(crack_w_x * 0.15, crack_w_x * 1.30, dist_x)
    plate = split_y * cut_x
    return plate, b_val, b_h, b_tu, b_tv, split_y, cut_x


def main():
    print("Loading library Bark014 + Bark002 + Wood033 photo maps...")
    wood_grain = load_gray(os.path.join("Wood033", "color.jpg"), rotate90=False)
    bark_coarse = load_gray(os.path.join("Bark014", "color.jpg"), rotate90=True)
    bark_fine = load_gray(os.path.join("Bark002", "color.jpg"), rotate90=True)

    print("Generating multi-scale warps, jagged fissures, and wood-fiber noise...")
    warp_y1 = (tileable_fbm(N, 3, 8, octaves=4, seed=17) - 0.5) * 0.85
    warp_x1 = (tileable_fbm(N, 6, 14, octaves=4, seed=29) - 0.5) * 0.42
    warp_y2 = (tileable_fbm(N, 5, 16, octaves=4, seed=43) - 0.5) * 0.65
    warp_x2 = (tileable_fbm(N, 12, 24, octaves=4, seed=59) - 0.5) * 0.36

    jagged = tileable_fbm(N, 32, 64, octaves=4, seed=67, persistence=0.58)
    fibers = tileable_fbm(N, 5, 88, octaves=4, seed=71, persistence=0.56)
    blister = tileable_fbm(N, 14, 28, octaves=4, seed=89, persistence=0.55)
    deep_splits = tileable_fbm(N, 2, 16, octaves=4, seed=83, persistence=0.52)
    ash_macro = tileable_fbm(N, 3, 6, octaves=5, seed=113, persistence=0.58)
    ash_detail = tileable_fbm(N, 18, 36, octaves=4, seed=127, persistence=0.55)

    print("Building organic variable-width charred pine crust...")
    p1, val1, h1, tu1, tv1, sy1, cx1 = organic_char_layer(
        N, n_strips_y=18, n_cuts_x=8, seed=139,
        warp_y=warp_y1, warp_x=warp_x1, jagged=jagged,
        crack_w_y=0.20, crack_w_x=0.115,
    )
    p2, val2, h2, tu2, tv2, sy2, cx2 = organic_char_layer(
        N, n_strips_y=40, n_cuts_x=18, seed=257,
        warp_y=warp_y2, warp_x=warp_x2, jagged=jagged,
        crack_w_y=0.14, crack_w_x=0.09,
    )

    chasm = smoothstep(0.16, 0.34, deep_splits + (jagged - 0.5) * 0.08)

    chunk_h = p1 * h1 * (0.68 + 0.32 * p2) * (0.58 + 0.42 * chasm)
    facet = np.clip(0.5 + 0.24 * tu1 + 0.20 * tv1 + 0.10 * tu2, 0.12, 0.88)
    height = (
        chunk_h * (0.74 + 0.36 * (facet - 0.5))
        + (bark_coarse - 0.5) * 0.30 * p1
        + (bark_fine - 0.5) * 0.20 * p1
        + (fibers - 0.5) * 0.18 * p1
        + (wood_grain - 0.5) * 0.10 * p1
        + (blister - 0.5) * 0.14 * p1 * p2
    )
    height = np.clip(height, 0.0, 1.0).astype(np.float32)

    print("Computing tangent-space normal map...")
    strength = 16.5
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx_n = -gx
    ny_n = gy
    nz_n = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx_n * nx_n + ny_n * ny_n + nz_n * nz_n + 1e-8)
    nrm_rgb = np.stack([
        (nx_n * inv_len) * 0.5 + 0.5,
        (ny_n * inv_len) * 0.5 + 0.5,
        (nz_n * inv_len) * 0.5 + 0.5,
    ], axis=-1)
    save_rgb_jpg(nrm_rgb, os.path.join(OUT_DIR, "normal.jpg"))

    print("Computing high-contrast carbon + ash albedo & vitreous charcoal ARM maps...")
    ridge_hi = smoothstep(0.42, 0.84, 0.55 * fibers + 0.45 * bark_coarse) * p1 * p2
    plate_lum = (
        0.075
        + 0.075 * p1 * (0.30 + 0.70 * val1)
        + 0.055 * ridge_hi
        + 0.040 * p1 * np.clip(bark_coarse - 0.35, 0.0, 1.0)
        + 0.025 * p1 * np.clip(blister - 0.45, 0.0, 1.0)
    )
    plate_lum *= (0.12 + 0.88 * p1) * (0.28 + 0.72 * p2) * (0.26 + 0.74 * chasm)
    plate_lum = np.clip(plate_lum, 0.014, 0.25)

    col_r = plate_lum * 0.99
    col_g = plate_lum * 0.99
    col_b = plate_lum * 1.02

    ash_zone = smoothstep(0.42, 0.78, ash_macro)
    ash_crust = (
        ash_zone * smoothstep(0.40, 0.80, ash_detail) * ridge_hi * 0.65
        + smoothstep(0.46, 0.80, ash_macro) * (1.0 - p2) * p1 * smoothstep(0.32, 0.70, jagged) * 0.58
        + smoothstep(0.58, 0.86, ash_macro) * p1 * smoothstep(0.50, 0.82, bark_coarse) * 0.42
    )
    ash_k = np.clip(ash_crust, 0.0, 0.78)

    col_r = col_r * (1.0 - ash_k) + 0.64 * ash_k
    col_g = col_g * (1.0 - ash_k) + 0.63 * ash_k
    col_b = col_b * (1.0 - ash_k) + 0.61 * ash_k

    col_rgb = np.stack([col_r, col_g, col_b], axis=-1)
    save_rgb_jpg(col_rgb, os.path.join(OUT_DIR, "color.jpg"))

    ao = np.clip(0.06 + 0.94 * (p1 ** 0.75) * (0.35 + 0.65 * p2) * (0.40 + 0.60 * chasm), 0.05, 1.0)
    carbon_rough = 0.24 + 0.20 * (1.0 - val1) + 0.16 * (1.0 - bark_coarse) + 0.10 * (1.0 - fibers)
    rough = np.clip(carbon_rough * (p1 * p2) + 0.96 * (1.0 - p1 * p2), 0.22, 0.98)
    rough = np.clip(rough * (1.0 - ash_k * 1.40) + 0.97 * np.clip(ash_k * 1.40, 0.0, 1.0), 0.22, 0.98)
    metal = np.zeros_like(ao)

    arm_rgb = np.stack([ao, rough, metal], axis=-1)
    save_rgb_jpg(arm_rgb, os.path.join(OUT_DIR, "arm.jpg"))

    print(f"Saved organic 2K CharredWood PBR maps to {OUT_DIR}")
    print(f"  color sRGB mean={col_rgb.mean(axis=(0,1)).round(3)} p10={np.percentile(col_rgb,10):.3f} p90={np.percentile(col_rgb,90):.3f}")
    print(f"  roughness  mean={rough.mean():.3f} p10={np.percentile(rough,10):.3f} p90={np.percentile(rough,90):.3f}")
    print(f"  ao         mean={ao.mean():.3f} p10={np.percentile(ao,10):.3f} p90={np.percentile(ao,90):.3f}")


if __name__ == "__main__":
    main()
