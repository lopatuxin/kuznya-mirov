# Generate clean, calm, bone-dry matte medieval Slavic woven cloth PBR texture sets
# in art/transport/textures/Linen/ from the REAL seamless Linen photograph (color.jpg + normal.jpg):
#   - ZERO cloudy noise blotches, ZERO bumpy crumple ripples, ZERO pepper speckles (zero "рябь"!).
#   - Pure even photographic coarse woven hemp/jute fibers with subtle natural yarn variation
#     and real inter-yarn weave pores.
#   - Calm weave-only normal maps calibrated to match Dobrynya's clean kosovorotka_normal.png
#     (stdXY ~ 0.068-0.082 -> tactile fabric grain with zero pixel shimmer or stucco lumps!).
#   - Dead-matte dry ARM maps: weave-pore AO in R, 0.985-1.000 roughness in G, strictly 0.000 metallic in B.
#
# Run:
#   blender.exe --background --factory-startup --python make_cloth_textures.py

import os
import bpy
import numpy as np

OUT_DIR = r"c:\projects\kuznya-mirov\art\transport\textures\Linen"
SZ = 1024


def load_rgb(path, is_data=False):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.is_data = is_data
    w, h = img.size[0], img.size[1]
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3].copy()
    bpy.data.images.remove(img)
    return arr


def save_jpg(path, rgba, is_data=False):
    h, w = rgba.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    img.colorspace_settings.is_data = is_data
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'JPEG'
    img.save()
    bpy.data.images.remove(img)


def periodic_1d_band(rng, size, grid_n):
    g = rng.uniform(0.0, 1.0, grid_n).astype(np.float32)
    c = np.linspace(0.0, grid_n, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(c).astype(np.int32) % grid_n
    i1 = (i0 + 1) % grid_n
    f = c - np.floor(c)
    f = f * f * (3.0 - 2.0 * f)
    return g[i0] * (1.0 - f) + g[i1] * f


def grad_xy(field, stride=1):
    dx = (np.roll(field, -stride, axis=1) - np.roll(field, stride, axis=1)) / (2.0 * stride)
    dy = (np.roll(field, -stride, axis=0) - np.roll(field, stride, axis=0)) / (2.0 * stride)
    return dx, dy


def box_blur_periodic(field, radius):
    out = field.astype(np.float32)
    k = 2 * radius + 1
    for _ in range(2):
        acc = out.copy()
        for d in range(1, radius + 1):
            acc += np.roll(out, d, axis=1) + np.roll(out, -d, axis=1)
        out = acc / k
        acc = out.copy()
        for d in range(1, radius + 1):
            acc += np.roll(out, d, axis=0) + np.roll(out, -d, axis=0)
        out = acc / k
    return out


def tileable_2x_photo_zoom(arr):
    """Seamlessly tileable 1024x1024 2x zoomed crop of the real cloth photo."""
    h, w = arr.shape[:2]

    def upsample_patch(src, x0, y0):
        coords = np.linspace(0.0, 512.0, SZ, endpoint=False, dtype=np.float32)
        cx = (coords + x0) % w
        cy = (coords + y0) % h
        ix0 = np.floor(cx).astype(np.int32) % w
        ix1 = (ix0 + 1) % w
        iy0 = np.floor(cy).astype(np.int32) % h
        iy1 = (iy0 + 1) % h
        fx = (cx - np.floor(cx))[None, :, None]
        fy = (cy - np.floor(cy))[:, None, None]
        p00 = src[np.ix_(iy0, ix0)]
        p10 = src[np.ix_(iy0, ix1)]
        p01 = src[np.ix_(iy1, ix0)]
        p11 = src[np.ix_(iy1, ix1)]
        return (p00 * (1.0 - fx) + p10 * fx) * (1.0 - fy) + (p01 * (1.0 - fx) + p11 * fx) * fy

    u = np.linspace(0.0, 1.0, SZ, endpoint=False, dtype=np.float32)
    wx0 = (np.sin(np.pi * u) ** 2)[None, :, None]
    wx1 = (np.cos(np.pi * u) ** 2)[None, :, None]
    wy0 = (np.sin(np.pi * u) ** 2)[:, None, None]
    wy1 = (np.cos(np.pi * u) ** 2)[:, None, None]
    return (
        upsample_patch(arr, 0, 0) * (wy0 * wx0)
        + upsample_patch(arr, 512, 0) * (wy0 * wx1)
        + upsample_patch(arr, 0, 512) * (wy1 * wx0)
        + upsample_patch(arr, 512, 512) * (wy1 * wx1)
    )


def compose_normal(tx, ty):
    scale = 1.0 / np.sqrt(1.0 + tx * tx + ty * ty)
    out = np.ones((tx.shape[0], tx.shape[1], 4), dtype=np.float32)
    out[:, :, 0] = np.clip(tx * scale * 0.5 + 0.5, 0.0, 1.0)
    out[:, :, 1] = np.clip(ty * scale * 0.5 + 0.5, 0.0, 1.0)
    out[:, :, 2] = np.clip(scale * 0.5 + 0.5, 0.0, 1.0)
    return out


def make_clean_woven_set(photo_col, photo_nrm, photo_2x, nrm_2x, hp_1x, hp_2x,
                         seed, w2x, contrast, nrm_gain_2x, nrm_gain_1x, grad_gain,
                         ao_floor, base_val, out_suffix):
    rng = np.random.default_rng(seed)

    # Pure photographic weave signal (zero cloud noise, zero crumple lumps, zero dark dots!)
    sig = w2x * (hp_2x / max(1e-5, float(hp_2x.std()))) + (1.0 - w2x) * (hp_1x / max(1e-5, float(hp_1x.std())))
    weave = np.clip(0.62 + contrast * sig, 0.16, 1.0)

    # Subtle authentic natural thread-batch tone streak along warp & weft ONLY (+-4%, zero blotches!)
    y_u = 0.96 + 0.08 * periodic_1d_band(rng, SZ, 56)
    y_v = 0.96 + 0.08 * periodic_1d_band(rng, SZ, 56)
    yarn_bands = 0.5 * (y_u[None, :] + y_v[:, None])

    # Clean, calm, even woven cloth albedo (warm raw unbleached hemp/jute)
    val = np.clip(base_val * (0.58 + 0.50 * weave) * yarn_bands, 0.24, 0.96)
    warm = (weave - 0.62) * 0.05
    col = np.ones((SZ, SZ, 4), dtype=np.float32)
    col[:, :, 0] = np.clip(val * (1.04 + warm), 0.0, 1.0)
    col[:, :, 1] = np.clip(val * (1.00 + warm * 0.25), 0.0, 1.0)
    col[:, :, 2] = np.clip(val * (0.90 - warm * 0.55), 0.0, 1.0)

    # Calm weave-only tangent-space normal map (matching kosovorotka_normal.png ~0.07-0.085 stdXY!)
    gx, gy = grad_xy(weave, stride=1)
    tx = (nrm_2x[:, :, 0] * 2.0 - 1.0) * nrm_gain_2x + (photo_nrm[:, :, 0] * 2.0 - 1.0) * nrm_gain_1x - gx * grad_gain
    ty = (nrm_2x[:, :, 1] * 2.0 - 1.0) * nrm_gain_2x + (photo_nrm[:, :, 1] * 2.0 - 1.0) * nrm_gain_1x - gy * grad_gain
    nrm = compose_normal(tx, ty)

    # Dead-matte bone-dry cloth ARM: R = gentle weave-pore AO, G = 0.985-1.000 matte, B = 0.000 metallic!
    arm = np.ones((SZ, SZ, 4), dtype=np.float32)
    arm[:, :, 0] = np.clip(ao_floor + (1.0 - ao_floor) * weave, ao_floor, 1.0)
    arm[:, :, 1] = np.clip(1.00 - 0.015 * weave, 0.985, 1.0)
    arm[:, :, 2] = 0.0

    save_jpg(os.path.join(OUT_DIR, f"color_{out_suffix}.jpg"), col, is_data=False)
    save_jpg(os.path.join(OUT_DIR, f"normal_{out_suffix}.jpg"), nrm, is_data=True)
    save_jpg(os.path.join(OUT_DIR, f"arm_{out_suffix}.jpg"), arm, is_data=True)
    print(f"{out_suffix}:",
          "col", round(float(col[:, :, :3].mean()), 3), "std", round(float(col[:, :, :3].std()), 3),
          "nrmXY std", round(float(nrm[:, :, 0].std()), 3), round(float(nrm[:, :, 1].std()), 3),
          "arm RGB", round(float(arm[:, :, 0].mean()), 3), round(float(arm[:, :, 1].mean()), 3), round(float(arm[:, :, 2].mean()), 3))


def main():
    photo_col = load_rgb(os.path.join(OUT_DIR, "color.jpg"), is_data=False)
    photo_nrm = load_rgb(os.path.join(OUT_DIR, "normal.jpg"), is_data=True)
    photo_2x = tileable_2x_photo_zoom(photo_col)
    nrm_2x = tileable_2x_photo_zoom(photo_nrm)

    lum_1x = 0.299 * photo_col[:, :, 0] + 0.587 * photo_col[:, :, 1] + 0.114 * photo_col[:, :, 2]
    lum_2x = 0.299 * photo_2x[:, :, 0] + 0.587 * photo_2x[:, :, 1] + 0.114 * photo_2x[:, :, 2]
    hp_1x = lum_1x - box_blur_periodic(lum_1x, 12)
    hp_2x = lum_2x - box_blur_periodic(lum_2x, 16)

    # 1. Coarse jute burlap for sacks (clear woven jute grain, calm normal std ~0.082, ZERO blotches!)
    make_clean_woven_set(
        photo_col, photo_nrm, photo_2x, nrm_2x, hp_1x, hp_2x,
        seed=4021, w2x=0.76, contrast=0.18,
        nrm_gain_2x=1.05, nrm_gain_1x=0.45, grad_gain=1.35,
        ao_floor=0.72, base_val=0.76, out_suffix="burlap_coarse",
    )

    # 2. Heavy weathered hemp canvas for wagon canopy & tents (clean woven sailcloth, calm normal std ~0.068, ZERO ripples!)
    make_clean_woven_set(
        photo_col, photo_nrm, photo_2x, nrm_2x, hp_1x, hp_2x,
        seed=7193, w2x=0.68, contrast=0.14,
        nrm_gain_2x=0.82, nrm_gain_1x=0.42, grad_gain=1.05,
        ao_floor=0.78, base_val=0.78, out_suffix="canvas_tarp",
    )


if __name__ == "__main__":
    main()
