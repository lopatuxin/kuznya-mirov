# Byliny AAA river cattails & riparian reeds (`river_cattails_01`), part `main` (Round 2 review polish).
# Single cohesive botanical object `RCT_foliage` (material [M("leaf")], <= 750 tris):
#   - Rooted cleanly at Z = 0.0 inside a compact organic footprint (r <= 0.15 m)
#   - Uses UV-preserving alpha-trimmed cupped arched ribbons (0% UV stretch/pinch, 488 tris <= 750):
#       * Layer 1 & 4: 22 bold wide-sweeping arching sword-leaf fans (`dense_low`: 14 outer + 8 inward-
#         crossing core fans, pitch 0.78..1.13 rad, length <= 0.85 m) sweeping smoothly up to Z ~ 0.74 m
#         and sealing the 55-deg/82-deg center completely while leaving open air around the cattail heads
#       * Layer 2: 7 tall upright-leaning cattail stalk cards (`mid_green`, W = 0.64..0.72 m,
#         L = 1.40..1.62 m, 5-row UV-trimmed hull) distributed isotropically around 360 deg with a
#         crossed hero twin so 5-7 bold, blunt dark-chocolate cattail cigars read clearly at 60 px/m
#       * Layer 3: 3 well-separated feathery autumn plumes (`sunlit_gold`) + 4 airy outer stalks (`airy_outer`)
#   - Per-card geometric winding aligned with upward/outward dome normals + strict `cn . fn >= 0.20`
#     hemisphere guarantee (0.0% inverted shading normals, zero razor-black slashes)
#   - Custom upward-biased dome split normals + root-to-tip COLOR_0 ("occlusion") vertex colors

import math
import random
import bmesh
from mathutils import Vector


SEED = 4219
DOME_CENTER = Vector((0.0, 0.0, 0.55))
DOME_WEIGHT = 0.76
DOME_UP_BIAS = 0.65

# UV-preserving alpha-trimmed hulls: [(vn, u_left, u_mid, u_right), ...]
# Measured directly from foliage_cattails/color.png opaque pixel bounds (+safety margin) so ZERO
# opaque texels clip and du/dx stays 1:1 constant (zero horizontal pinching of cattail cigars/plumes).
TRIM_HULLS = {
    "dense_low": [
        (0.00, 0.20, 0.50, 0.74),
        (0.36, 0.02, 0.50, 0.98),
        (0.76, 0.00, 0.50, 0.99),
        (1.00, 0.26, 0.62, 0.88),
    ],
    "mid_green": [
        (0.00, 0.28, 0.48, 0.66),
        (0.42, 0.01, 0.50, 0.98),
        (0.76, 0.03, 0.48, 0.95),
        (0.90, 0.14, 0.48, 0.80),
        (1.00, 0.16, 0.47, 0.58),
    ],
    "sunlit_gold": [
        (0.00, 0.40, 0.50, 0.60),
        (0.38, 0.02, 0.50, 0.98),
        (0.81, 0.00, 0.50, 0.98),
        (0.87, 0.52, 0.67, 0.82),
        (1.00, 0.60, 0.72, 0.83),
    ],
    "airy_outer": [
        (0.00, 0.38, 0.50, 0.60),
        (0.40, 0.04, 0.50, 0.99),
        (0.78, 0.02, 0.50, 0.94),
        (0.90, 0.08, 0.52, 0.84),
        (1.00, 0.44, 0.54, 0.64),
    ],
}


def _clamp_radial_base(x, y, max_rx=0.15, max_ry=0.14):
    r_norm = math.hypot(x / max_rx, y / max_ry)
    if r_norm > 1.0:
        x /= r_norm
        y /= r_norm
    return Vector((x, y, 0.0))


def _dome_dir(pt, c_vec=DOME_CENTER, up_bias=DOME_UP_BIAS):
    out = pt - c_vec
    out = out.normalized() if out.length > 1e-6 else Vector((0.0, 0.0, 1.0))
    return Vector((out.x, out.y, max(out.z, -0.15) + up_bias)).normalized()


def _add_trimmed_arched_card(bm, uv_layer, face_meta, atlas_tiles, base_pt, yaw, pitch_base,
                             length, width, bend_deg, cup, twist_deg, tile_name, flip_u,
                             meta_tuple, hull_rows, min_z=0.0, mat_index=0):
    """Build a multi-row cupped arched botanical ribbon whose vertex X-positions and U-coordinates
    co-vary 1:1 along the tile's opaque UV hull (zero UV stretch/pinching, minimal transparent sky
    overdraw) and align card winding positively with the upward/outward dome normals."""
    u0, u1, v0, v1 = atlas_tiles[tile_name]
    n_rows = len(hull_rows)
    segs = n_rows - 1

    dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    right_xy = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
    bend_rad = math.radians(bend_deg)
    twist_rad = math.radians(twist_deg)

    # Integrate spine along exact row v-stations so total arc length matches `length`
    spine = [Vector(base_pt)]
    for i in range(1, n_rows):
        vn_prev = hull_rows[i - 1][0]
        vn_cur = hull_rows[i][0]
        ds = (vn_cur - vn_prev) * length
        t_mid = 0.5 * (vn_prev + vn_cur)
        ang = pitch_base - bend_rad * (t_mid ** 1.25)
        step = dir_xy * (math.cos(ang) * ds) + Vector((0.0, 0.0, math.sin(ang) * ds))
        spine.append(spine[-1] + step)

    rows = []
    uv_rows = []
    for i, (vn, ul, um, ur) in enumerate(hull_rows):
        ang = pitch_base - bend_rad * (vn ** 1.25)
        tang = (dir_xy * math.cos(ang) + Vector((0.0, 0.0, math.sin(ang)))).normalized()
        up_n = right_xy.cross(tang).normalized()
        tw = twist_rad * vn
        ct, st = math.cos(tw), math.sin(tw)
        r_vec = right_xy * ct + up_n * st
        u_vec = -right_xy * st + up_n * ct

        c_pt = spine[i]
        v_coord = v0 + vn * (v1 - v0)
        cup_off = cup * width * math.sin(math.pi * max(0.12, min(0.88, vn)))

        if flip_u:
            u_spatial = (1.0 - ur, 1.0 - um, 1.0 - ul)
            u_tex_norm = (ur, um, ul)
        else:
            u_spatial = (ul, um, ur)
            u_tex_norm = (ul, um, ur)

        pts = []
        for col_i, usp in enumerate(u_spatial):
            rx = (usp - 0.5) * width
            cu = (-0.45 * cup_off) if col_i == 1 else cup_off
            p = c_pt + r_vec * rx + u_vec * cu
            p.z = max(min_z, p.z)
            pts.append(p)

        row_verts = [bm.verts.new(p) for p in pts]
        row_uvs = [(u0 + un * (u1 - u0), v_coord) for un in u_tex_norm]
        rows.append(row_verts)
        uv_rows.append(row_uvs)

    f_start = len(bm.faces)
    for i in range(segs):
        r0, r1 = rows[i], rows[i + 1]
        uv0, uv1 = uv_rows[i], uv_rows[i + 1]
        for c in range(2):
            for tri_idx in (
                ((r0[c], uv0[c]), (r0[c + 1], uv0[c + 1]), (r1[c + 1], uv1[c + 1])),
                ((r0[c], uv0[c]), (r1[c + 1], uv1[c + 1]), (r1[c], uv1[c])),
            ):
                f = bm.faces.new((tri_idx[0][0], tri_idx[1][0], tri_idx[2][0]))
                f.material_index = mat_index
                f.smooth = True
                for lp, (_, uv_pt) in zip(f.loops, tri_idx):
                    lp[uv_layer].uv = uv_pt
                face_meta.append(meta_tuple)

    bm.faces.ensure_lookup_table()
    card_faces = list(bm.faces)[f_start:]
    for f in card_faces:
        f.normal_update()
    # Align card winding positively with dome normals so geometric faces and dome normals agree
    align_sum = sum(f.normal.dot(_dome_dir(f.calc_center_median())) for f in card_faces)
    if align_sum < 0.0:
        bmesh.ops.reverse_faces(bm, faces=card_faces)


def _enforce_positive_cn_fn(me, min_dot=0.20):
    """Ensure every custom split loop normal lies cleanly in the front hemisphere of its
    geometric polygon normal (`cn . fn >= min_dot`), eliminating dark terminator slashes."""
    loops = me.loops
    loop_normals = [Vector(lp.normal) for lp in loops]
    changed = False
    for poly in me.polygons:
        fn = Vector(poly.normal)
        if fn.length < 1e-8:
            continue
        fn.normalize()
        for li in poly.loop_indices:
            cn = loop_normals[li]
            d = cn.dot(fn)
            if d < min_dot:
                tang = cn - fn * d
                t_len = tang.length
                if t_len > 1e-6:
                    scale = math.sqrt(max(0.0, 1.0 - min_dot * min_dot))
                    cn = (tang * (scale / t_len) + fn * min_dot).normalized()
                else:
                    cn = fn
                loop_normals[li] = cn
                changed = True
    if changed:
        me.normals_split_custom_set([tuple(n) for n in loop_normals])
        me.update()


def build(sc, col):
    rng = random.Random(SEED)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    face_meta = []

    def emit_card(base_xy, yaw_deg, pitch_base, length, width, bend_deg, cup,
                  twist_deg, tile_name, flip_u, warm_boost=0.0):
        base_pt = _clamp_radial_base(base_xy[0], base_xy[1])
        jitter = rng.uniform(0.92, 1.06)
        _add_trimmed_arched_card(
            bm,
            uv_layer,
            face_meta,
            ATLAS_TILES,
            base_pt=base_pt,
            yaw=math.radians(yaw_deg),
            pitch_base=pitch_base,
            length=length,
            width=width,
            bend_deg=bend_deg,
            cup=cup,
            twist_deg=twist_deg,
            tile_name=tile_name,
            flip_u=flip_u,
            meta_tuple=(DOME_CENTER, jitter, warm_boost),
            hull_rows=TRIM_HULLS[tile_name],
            min_z=0.0,
            mat_index=0,
        )

    # -------------------------------------------------------------------------
    # Layer 1: 14 bolder, wider-sweeping outer arching sword-leaf fans (`dense_low`)
    #   - 8 low-sweeping skirt blades (pitch 0.84..0.95, bend 40..47, L 0.50..0.55 m)
    #   - 6 mid-arching fountain fans (pitch 1.07..1.14, bend 28..34, L 0.77..0.84 m <= 0.85 m)
    #   Bridges smoothly up to Z ~ 0.68..0.74 m on X = 1.15 m, Y = 1.10 m while
    #   keeping Z = 0.85..1.62 m open negative space around every velvety cattail cigar!
    # -------------------------------------------------------------------------
    low_outer_az = [6.0, 52.0, 96.0, 142.0, 186.0, 232.0, 276.0, 322.0]
    for idx, az in enumerate(low_outer_az):
        yaw = az + rng.uniform(-4.0, 4.0)
        rad_y = math.radians(yaw)
        ell = 0.94 + 0.06 * abs(math.cos(rad_y))
        r_base = rng.uniform(0.05, 0.08) * ell
        bx, by = r_base * math.cos(rad_y), r_base * math.sin(rad_y)
        pitch = rng.uniform(0.84, 0.95)
        bend = rng.uniform(40.0, 47.0)
        length = rng.uniform(0.50, 0.55) * ell
        width = rng.uniform(0.50, 0.58)
        cup = (1.0 if idx % 2 == 0 else -0.88) * rng.uniform(0.07, 0.10)
        twist = rng.uniform(-9.0, 9.0)
        emit_card(
            (bx, by), yaw, pitch, length, width, bend, cup, twist,
            "dense_low", idx % 2 == 1, warm_boost=0.0,
        )

    mid_outer_az = [28.0, 88.0, 148.0, 208.0, 268.0, 328.0]
    for idx, az in enumerate(mid_outer_az):
        yaw = az + rng.uniform(-4.0, 4.0)
        rad_y = math.radians(yaw)
        ell = 0.94 + 0.04 * abs(math.cos(rad_y))
        r_base = rng.uniform(0.03, 0.06) * ell
        bx, by = r_base * math.cos(rad_y), r_base * math.sin(rad_y)
        pitch = rng.uniform(1.09, 1.15)
        bend = rng.uniform(28.0, 34.0)
        length = rng.uniform(0.76, 0.83) * ell
        width = rng.uniform(0.54, 0.62)
        cup = (-1.0 if idx % 2 == 0 else 0.88) * rng.uniform(0.06, 0.09)
        twist = rng.uniform(-10.0, 10.0)
        emit_card(
            (bx, by), yaw, pitch, length, width, bend, cup, twist,
            "dense_low", idx % 2 == 0, warm_boost=0.02,
        )

    # -------------------------------------------------------------------------
    # Layer 2: 7 tall upright-leaning cattail stalk cards (`mid_green`)
    #   Natural tile aspect (W = 0.64..0.72 m on L = 1.40..1.62 m) with 5-row
    #   UV-preserving trimmed hull (ZERO cigar pinching!) so bold dark-chocolate
    #   velvety cattail cigars (~4.8-5.5 cm wide) read clearly at 60 px/m.
    #   Isotropic 360-deg yaws (-94, -22, -142, -54, +134, +84, +174) with a ~72-deg
    #   crossed hero core pair ensure 5-7 plump cigars from EVERY viewing angle!
    # -------------------------------------------------------------------------
    cattail_specs = [
        # (base_xy, yaw_deg, pitch_base, length, width, bend_deg, cup, twist_deg, flip_u)
        # 1. Hero tallest central spire (broad face to front game camera az=0, Z ~ 1.62 m)
        ((-0.03, -0.02),  -94.0, 1.535, 1.62, 0.70,  9.5,  0.060,   7.0, False),
        # 2. Crossed ~72-deg hero twin spire (broad face to side/3q views, Z ~ 1.56 m)
        (( 0.02,  0.02),  -22.0, 1.520, 1.57, 0.68, 11.0, -0.065,  -8.0, True),
        # 3. Front-left oblique cattail trio (Z ~ 1.48 m)
        ((-0.05, -0.04), -142.0, 1.485, 1.50, 0.68, 13.0,  0.070,  10.0, False),
        # 4. Front-right oblique cattail trio (Z ~ 1.40 m)
        (( 0.03, -0.05),  -54.0, 1.475, 1.42, 0.66, 14.0, -0.065,  -9.0, True),
        # 5. Rear-left upright cattail trio (Z ~ 1.50 m)
        ((-0.05,  0.05),  134.0, 1.495, 1.52, 0.68, 12.5,  0.065,   8.0, False),
        # 6. Rear-center upright cattail trio (broad face to rear view, Z ~ 1.44 m)
        ((-0.01,  0.06),   84.0, 1.475, 1.46, 0.66, 14.0, -0.070, -10.0, True),
        # 7. Left-flank leaning cattail trio (broad face to side views, Z ~ 1.38 m)
        ((-0.06,  0.01),  174.0, 1.455, 1.41, 0.64, 15.0,  0.070,  11.0, False),
    ]
    for base_xy, yaw, pitch, length, width, bend, cup, twist, flip_u in cattail_specs:
        emit_card(
            base_xy, yaw, pitch, length, width, bend, cup, twist,
            "mid_green", flip_u, warm_boost=0.04,
        )

    # -------------------------------------------------------------------------
    # Layer 3a: 3 well-separated feathery autumn reed plumes (`sunlit_gold`)
    #   Secondary tan accents framing the right-upper silhouette plus a shorter
    #   rear-left balance plume — never overpowering the dark cattail cigars.
    # -------------------------------------------------------------------------
    plume_specs = [
        # 1. Hero upper-right feathery plume (Z ~ 1.50 m)
        (( 0.05,  0.02),   46.0, 1.480, 1.52, 0.66, 14.0,  0.070,   9.0, False),
        # 2. Companion front-right arching plume (Z ~ 1.36 m)
        (( 0.06, -0.05),  -34.0, 1.430, 1.40, 0.64, 18.5, -0.075, -10.0, True),
        # 3. Rear-left subtle secondary plume accent (Z ~ 1.24 m)
        ((-0.05,  0.05),  118.0, 1.405, 1.27, 0.60, 20.0,  0.065,   9.0, False),
    ]
    for base_xy, yaw, pitch, length, width, bend, cup, twist, flip_u in plume_specs:
        emit_card(
            base_xy, yaw, pitch, length, width, bend, cup, twist,
            "sunlit_gold", flip_u, warm_boost=0.14,
        )

    # -------------------------------------------------------------------------
    # Layer 3b: 4 airy outer stalks & stray leaning cattails (`airy_outer`)
    #   Calibrated to stay inside X = ±0.57 m, Y = ±0.54 m with plump single heads.
    # -------------------------------------------------------------------------
    airy_specs = [
        # 1. Far-right leaning stray cattail (x ~ +0.52, Z ~ 1.28 m)
        (( 0.06, -0.02),  -22.0, 1.410, 1.32, 0.62, 19.5,  0.075,   8.0, False),
        # 2. Outer-left leaning stray cattail (x ~ -0.46, Z ~ 1.18 m)
        ((-0.06,  0.03),  158.0, 1.400, 1.22, 0.60, 20.5, -0.075,  -9.0, True),
        # 3. Front-mid airy reed spray (y ~ -0.46, Z ~ 1.12 m)
        (( 0.00, -0.06),  -78.0, 1.385, 1.16, 0.58, 21.0,  0.075,   7.0, False),
        # 4. Rear-mid airy reed spray (y ~ +0.48, Z ~ 1.08 m)
        (( 0.01,  0.06),   74.0, 1.360, 1.13, 0.60, 22.5, -0.075,  -7.0, True),
    ]
    for base_xy, yaw, pitch, length, width, bend, cup, twist, flip_u in airy_specs:
        emit_card(
            base_xy, yaw, pitch, length, width, bend, cup, twist,
            "airy_outer", flip_u, warm_boost=0.06,
        )

    # -------------------------------------------------------------------------
    # Layer 4: 8 wider low-pitched inward-crossing core sword-blade cards (`dense_low`)
    #   Total dense_low = 14 + 8 = 22 cards. Rooted tight around center (r = 0.04..0.09 m)
    #   and crossing directly through (0, 0) so 55-deg and 82-deg top-down views have
    #   ZERO central gap without crowding into a dense broom-ball.
    # -------------------------------------------------------------------------
    for idx in range(8):
        theta_deg = idx * 45.0 + 18.0 + rng.uniform(-5.0, 5.0)
        theta = math.radians(theta_deg)
        r_base = rng.uniform(0.04, 0.09)
        bx, by = r_base * math.cos(theta), r_base * math.sin(theta)
        yaw = theta_deg + 180.0 + rng.uniform(-8.0, 8.0)
        if idx % 2 == 0:
            pitch = rng.uniform(0.76, 0.88)
            length = rng.uniform(0.48, 0.56)
        else:
            pitch = rng.uniform(0.94, 1.06)
            length = rng.uniform(0.58, 0.68)
        bend = rng.uniform(34.0, 46.0)
        width = rng.uniform(0.54, 0.64)
        cup = (1.0 if idx % 2 == 0 else -0.85) * rng.uniform(0.07, 0.10)
        twist = rng.uniform(-10.0, 10.0)
        emit_card(
            (bx, by), yaw, pitch, length, width, bend, cup, twist,
            "dense_low", idx % 2 == 1, warm_boost=0.0,
        )

    obj = obj_from_bm("RCT_foliage", bm, col, materials=[M("leaf")])
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    # Soft upward-biased dome split normals + strict cn . fn >= 0.20 + grounding occlusion COLOR_0
    apply_dome_normals(me, face_meta, dome_weight=DOME_WEIGHT, up_bias=DOME_UP_BIAS)
    _enforce_positive_cn_fn(me, min_dot=0.20)
    apply_clump_occlusion_vcol(me, face_meta, TOTAL_H, 0.58, root_ao=0.52, tip_warm=0.08)
    return obj
