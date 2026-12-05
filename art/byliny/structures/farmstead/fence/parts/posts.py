# Three weathered rough-hewn vertical pine fence posts with stepped/V-notched axe-chopped tops
# and varied, non-cloned base clusters of smooth low river/field cobbles for Byliny_FarmsteadFence.
# Shared coordinates and material roles come from dims.py.

import math
from mathutils import Vector

# Explicit absolute Z stations (metres) up to each post's top height h.
# Dense 4-5 cm rings through Z = 0.08, 0.18, 0.28, 0.38, 0.48 m give smooth, crisp
# vertex-colour moss climb up to Z = 0.44 m; tighter upper rings support jagged axe-cut tops.
POST_Z_LEVELS = (
    0.000, 0.040, 0.080, 0.130, 0.180, 0.230, 0.280,
    0.330, 0.380, 0.430, 0.480, 0.640, 0.820, 1.000,
    1.180, 1.300, 1.380, 1.430,
)

# 16-segment debarked round log aligned symmetrically to a 5x3 (15-quad) all-quad cap grid.
# Index 0 at -146.25 deg, step +22.5 deg CCW:
#   front (-Y) indices: 1(-123.75), 2(-101.25), 3(-78.75), 4(-56.25)
#   right (+X) indices: 5(-33.75), 6(-11.25), 7(+11.25), 8(+33.75)
#   back  (+Y) indices: 9(+56.25), 10(+78.75), 11(+101.25), 12(+123.75)
#   left  (-X) indices: 13(+146.25), 14(+168.75), 15(-168.75), 0(-146.25)
RING_N = 16
RING_ANGLES = tuple(math.radians(-146.25 + 22.5 * i) for i in range(RING_N))


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _smoothstep(e0, e1, x):
    t = _clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _post_top_z(post_idx, u_norm, v_norm, h):
    """Jagged stepped / V-notched hand-chopped oblique top height per post,
    matching ref/front.png, ref/left.png, and ref/hero_3q.png.
    u_norm in [-1, 1] along +X, v_norm in [-1, 1] along +Y."""
    # Oblique front-back axe slope matching left.png: high slightly toward front-center,
    # clean flat-hewn drop toward rear (+Y) and crisp chamfer on front rim
    fb_slope = -0.012 * max(0.0, v_norm + 0.15) - 0.009 * max(0.0, -v_norm - 0.68) / 0.32

    if post_idx == 0:
        # Left post (h = 1.500): twin-peaked chopped top with an oblique axe V-cleft left of center
        # (u ~ -0.34), splintered left horn, stepped high right crown, and chopped right shoulder.
        left_horn_drop = -0.026 * max(0.0, -u_norm - 0.56) / 0.44
        right_step = -0.036 * _smoothstep(0.46, 0.96, u_norm)
        # Oblique axe V-cleft biting deep on front-left and angling organically across the end grain
        u_c = u_norm + 0.34 - 0.18 * v_norm
        v_cleft = -0.029 * max(0.0, 1.0 - abs(u_c) / 0.24) * (0.62 + 0.38 * _clamp(-v_norm * 0.7 + 0.35, 0.0, 1.0))
        # Secondary stepped axe chip on rear-right corner
        rear_chip = -0.018 * _smoothstep(0.10, 0.70, u_norm) * _smoothstep(0.05, 0.80, v_norm)
        # Subtle split-wood step between front and back axe strokes
        axe_step = 0.005 * (1.0 - 2.0 * _smoothstep(-0.15, 0.28, u_norm + 0.20 + 0.15 * v_norm))
        dz = left_horn_drop + right_step + v_cleft + rear_chip + axe_step + fb_slope
    elif post_idx == 1:
        # Center post (h = 1.485, leaning): higher flat-chopped left plateau, sharp stepped drop +
        # oblique V-check near center (u ~ +0.06), lower middle shelf, and steep diagonal chop on right edge.
        plateau_step = -0.016 * _smoothstep(-0.08, 0.22, u_norm + 0.16 * v_norm)
        left_corner = -0.015 * max(0.0, -u_norm - 0.70) / 0.30
        right_chop = -0.032 * _smoothstep(0.45, 0.98, u_norm)
        # Oblique front-to-mid V-notch along the step crease (no straight screw-slot across rear)
        u_c = u_norm - 0.06 + 0.22 * v_norm
        v_cleft = -0.024 * max(0.0, 1.0 - abs(u_c) / 0.22) * (0.55 + 0.45 * _clamp(-v_norm * 0.8 + 0.30, 0.0, 1.0))
        # Small splinter notch at rear-left
        rear_chip = -0.016 * max(0.0, 1.0 - abs(u_norm + 0.45) / 0.32) * _smoothstep(0.10, 0.80, v_norm)
        dz = 0.003 + plateau_step + left_corner + right_chop + v_cleft + rear_chip + fb_slope
    else:
        # Right post (h = 1.490): oblique stepped axe cut rising from low chopped left shoulder
        # up to a higher right peak, split by an angled V-cleft near right-center (u ~ +0.24).
        oblique_rise = 0.022 * _smoothstep(-0.85, 0.55, u_norm - 0.12 * v_norm) - 0.020
        left_chop = -0.018 * _smoothstep(-0.42, -0.96, u_norm)
        right_corner = -0.028 * _smoothstep(0.60, 0.98, u_norm)
        # Angled V-cleft biting cleanly into front-right half and fading obliquely toward rear
        u_c = u_norm - 0.24 - 0.20 * v_norm
        v_cleft = -0.026 * max(0.0, 1.0 - abs(u_c) / 0.23) * (0.58 + 0.42 * _clamp(-v_norm * 0.75 + 0.35, 0.0, 1.0))
        # Stepped rear axe facet on left-back
        rear_chip = -0.016 * _smoothstep(-0.05, -0.70, u_norm) * _smoothstep(0.05, 0.75, v_norm)
        dz = 0.005 + oblique_rise + left_chop + right_corner + v_cleft + rear_chip + fb_slope

    return min(h, h + dz)


def _cap_quad_grid_16(bm, outer_loop, inner_coords, mid_rows, flip, mat_index):
    """Close a 16-vertex loop using 16 inset quads + 5x3 (15) center quads. Zero ngons."""
    inner = [bm.verts.new(p) for p in inner_coords]
    m0 = [bm.verts.new(p) for p in mid_rows[0]]
    m1 = [bm.verts.new(p) for p in mid_rows[1]]

    for i in range(RING_N):
        j = (i + 1) % RING_N
        quad = (outer_loop[i], outer_loop[j], inner[j], inner[i])
        if flip:
            quad = tuple(reversed(quad))
        bm.faces.new(quad).material_index = mat_index

    # 6x4 vertex grid mapping inner[0..15] around perimeter and 4x2 interior vertices (m0, m1)
    grid = [
        [inner[0],  inner[1],  inner[2],  inner[3],  inner[4],  inner[5]],
        [inner[15], m0[0],     m0[1],     m0[2],     m0[3],     inner[6]],
        [inner[14], m1[0],     m1[1],     m1[2],     m1[3],     inner[7]],
        [inner[13], inner[12], inner[11], inner[10], inner[9],  inner[8]],
    ]
    for r in range(3):
        for c in range(5):
            quad = (grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])
            if flip:
                quad = tuple(reversed(quad))
            bm.faces.new(quad).material_index = mat_index


def _build_post(bm, bw_layer, post_idx, xb, xt, h):
    """Loft one 16-sided smooth-shaded weathered pine post with dense moss-zone Z rings,
    subtle organic root flare, grain wobble, and jagged stepped/V-notched axe-chopped top."""
    # Cross-section radii calibrated to ~0.212..0.218 m and left.png Y = -0.076..+0.141
    rx_base = POST_THICK * 0.514
    ry_front = POST_THICK * 0.538   # reaches Y ~ POST_Y - 0.114 = -0.077 (solid contact into RAIL_Y_BACK = -0.068)
    ry_back = POST_THICK * 0.480    # reaches Y ~ POST_Y + 0.102 = +0.139 (tight match to left.png y_max = +0.141)

    # Gentle debarked trunk ovality & organic irregularity (smooth, < 35 deg dihedral everywhere)
    p2 = 0.6 + 1.9 * post_idx
    p3 = 1.2 + 2.3 * post_idx
    wob_p = 0.6 + 2.1 * post_idx

    # Localized upper V-split / weathered check vertex indices (16-gon):
    # Left post: index 2 (-101.25 deg, front-left of center); Center post: index 3 (-78.75 deg);
    # Right post: index 4 (-56.25 deg, front-right of center).
    split_specs = (
        (2, 9),
        (3, 12),
        (4, 11),
    )
    main_split_i, sec_split_i = split_specs[post_idx]

    z_levels = POST_Z_LEVELS + (h,)
    loops = []
    for z_nom in z_levels:
        t = z_nom / h
        # Natural subtle root-buttress / moss flare below Z = 0.34 m
        flare = 1.0 + 0.075 * (1.0 - _smoothstep(0.03, 0.25, t))
        # Subtle organic timber waist & gentle bark irregularity along height
        waist = 1.0 - 0.015 * math.sin(math.pi * t) + 0.008 * math.sin(2.0 * math.pi * t + post_idx)
        scale_r = flare * waist

        # Centerline strictly follows POST_SPECS at bottom & top, subtle rustic wobble mid-span
        env = math.sin(math.pi * t)
        cx = xb + (xt - xb) * t + 0.0035 * env * math.sin(2.0 * math.pi * t + wob_p)
        cy = POST_Y + 0.0012 * env * math.cos(1.5 * math.pi * t + wob_p)
        cy += 0.004 * (1.0 - _smoothstep(0.04, 0.22, t))

        ring_verts = []
        for i, th in enumerate(RING_ANGLES):
            # Subtle smooth debarked timber irregularity (strictly vertical grain, no spiral)
            mod = (
                1.0
                + 0.026 * math.cos(2.0 * th + p2)
                + 0.016 * math.cos(3.0 * th + p3)
                + 0.005 * math.sin(2.0 * math.pi * t + post_idx) * math.cos(th + p2)
            )

            # Carved vertical weathered split groove leading into the top V-cleft (kept smooth-shaded)
            if i == main_split_i:
                mod *= (1.0 - 0.13 * _smoothstep(0.80, 1.0, t))
            elif i == sec_split_i:
                mod *= (1.0 - 0.08 * _smoothstep(0.86, 1.0, t))

            ct, st = math.cos(th), math.sin(th)
            ry_dir = ry_back if st >= 0.0 else ry_front
            dx = rx_base * scale_r * mod * ct
            dy = ry_dir * scale_r * mod * st
            u_n = _clamp(dx / max(1e-5, rx_base), -1.0, 1.0)
            v_n = _clamp(dy / max(1e-5, 0.5 * (ry_front + ry_back)), -1.0, 1.0)

            if z_nom <= 0.0:
                z = 0.0
            elif z_nom >= 1.36:
                blend = _smoothstep(1.36, h, z_nom)
                z_top = _post_top_z(post_idx, u_n, v_n, h)
                z = z_nom * (1.0 - blend) + (z_top - (h - z_nom)) * blend
                if z_nom >= h - 1e-6:
                    z = z_top
            else:
                z = z_nom

            ring_verts.append(bm.verts.new((cx + dx, cy + dy, max(0.0, z))))
        loops.append(ring_verts)

    # Loft shaft quads (M("log") = slot 0)
    for lo, hi in zip(loops, loops[1:]):
        for i in range(RING_N):
            j = (i + 1) % RING_N
            bm.faces.new((lo[i], lo[j], hi[j], hi[i])).material_index = 0

    # Bottom cap strictly flat on Z = 0.000 (M("log") = slot 0, all quads)
    bot_c = Vector((xb, POST_Y + 0.004, 0.0))
    ry_avg = 0.5 * (ry_front + ry_back)
    bot_in = [
        (bot_c.x + (v.co.x - bot_c.x) * 0.62, bot_c.y + (v.co.y - bot_c.y) * 0.62, 0.0)
        for v in loops[0]
    ]
    bot_mids = [
        [(bot_c.x + fx * rx_base, bot_c.y + fy * ry_avg, 0.0) for fx in (-0.36, -0.12, 0.12, 0.36)]
        for fy in (-0.18, 0.18)
    ]
    _cap_quad_grid_16(bm, loops[0], bot_in, bot_mids, flip=True, mat_index=0)

    # Top jagged axe-chopped end-grain cap (M("log_end") = slot 1, all quads, stepped planes)
    top_c = Vector((xt, POST_Y, h))
    top_in = []
    for v in loops[-1]:
        dx = (v.co.x - top_c.x) * 0.62
        dy = (v.co.y - top_c.y) * 0.62
        u_n = _clamp(dx / max(1e-5, rx_base), -1.0, 1.0)
        v_n = _clamp(dy / max(1e-5, ry_avg), -1.0, 1.0)
        zt = _post_top_z(post_idx, u_n, v_n, h)
        top_in.append((top_c.x + dx, top_c.y + dy, min(h, zt)))

    top_mids = []
    for fy in (-0.18, 0.18):
        row = []
        for fx in (-0.36, -0.12, 0.12, 0.36):
            dx = fx * rx_base
            dy = fy * ry_avg
            u_n = _clamp(dx / max(1e-5, rx_base), -1.0, 1.0)
            v_n = _clamp(dy / max(1e-5, ry_avg), -1.0, 1.0)
            zt = _post_top_z(post_idx, u_n, v_n, h)
            row.append((top_c.x + dx, top_c.y + dy, min(h, zt)))
        top_mids.append(row)

    _cap_quad_grid_16(bm, loops[-1], top_in, top_mids, flip=False, mat_index=1)

    # Mark ONLY the closed valence-4 top rim loop for a tight crisp worn-wood bevel (0 ngons)
    top_ring = loops[-1]
    for i in range(RING_N):
        j = (i + 1) % RING_N
        e = bm.edges.get((top_ring[i], top_ring[j]))
        if e is not None:
            e[bw_layer] = 1.0


def _add_cobble(bm, center_xy, radii, yaw_deg, lean_xy=(0.0, 0.0), flatness=0.0, seed=0, mat_index=0):
    """Build one watertight smooth-rounded river/field cobble seated strictly flat on Z = 0.000.
    Uses a 12-sided 5-ring smooth dome-on-flat-base (zero ngons, organic ovoid rounding,
    zero sharp cliff-rock facets, naturally settled into the soil)."""
    cx, cy = center_xy
    rx, ry, rz = radii
    yaw = math.radians(yaw_deg)
    ca, sa = math.cos(yaw), math.sin(yaw)

    n_ang = 12
    # Smooth river-cobble elevation profile: broad settled base tapering smoothly to a gentle crown.
    # `flatness` (0..1) flattens the top slightly like a water-worn flat river stone.
    f = _clamp(flatness, 0.0, 1.0)
    lat_rings = (
        (0.93, 0.000),
        (1.00, 0.180 + 0.04 * f),
        (0.92, 0.480 + 0.08 * f),
        (0.71, 0.780 + 0.07 * f),
        (0.39 + 0.08 * f, 0.945 + 0.025 * f),
    )

    p1 = 0.7 + 1.9 * seed
    p2 = 1.8 + 2.7 * seed
    p3 = 0.4 + 3.3 * seed

    def cobble_pt(r_frac, h_frac, th):
        # Gentle organic river-worn ovoid asymmetry (no harsh planar cuts or sharp corners)
        ang_mod = (
            1.0
            + 0.075 * math.cos(2.0 * th + p1)
            + 0.045 * math.sin(3.0 * th + p2)
            + 0.018 * math.cos(th + p3)
        )
        lx = rx * r_frac * ang_mod * math.cos(th)
        ly = ry * r_frac * ang_mod * math.sin(th)
        z_mod = 1.0 + 0.055 * math.cos(th + p2) * h_frac + 0.025 * math.sin(2.0 * th + p1) * h_frac
        lz = rz * h_frac * (z_mod if h_frac > 0.0 else 1.0)

        wx = cx + (lx * ca - ly * sa) + lean_xy[0] * h_frac
        wy = cy + (lx * sa + ly * ca) + lean_xy[1] * h_frac
        wz = max(0.0, lz)
        return (wx, wy, wz)

    loops = []
    for r_frac, h_frac in lat_rings:
        ring_v = []
        for i in range(n_ang):
            th = 2.0 * math.pi * i / n_ang
            ring_v.append(bm.verts.new(cobble_pt(r_frac, h_frac, th)))
        loops.append(ring_v)

    for lo, hi in zip(loops, loops[1:]):
        for i in range(n_ang):
            j = (i + 1) % n_ang
            bm.faces.new((lo[i], lo[j], hi[j], hi[i])).material_index = mat_index

    v_bot = bm.verts.new((cx, cy, 0.0))
    for i in range(n_ang):
        j = (i + 1) % n_ang
        bm.faces.new((loops[0][j], loops[0][i], v_bot)).material_index = mat_index

    top_x = cx + lean_xy[0] + 0.06 * rx * math.cos(p1)
    top_y = cy + lean_xy[1] + 0.06 * ry * math.sin(p1)
    v_top = bm.verts.new((top_x, top_y, rz))
    for i in range(n_ang):
        j = (i + 1) % n_ang
        bm.faces.new((loops[-1][i], loops[-1][j], v_top)).material_index = mat_index


# Three genuinely distinct, non-cloned asymmetric clusters of smaller, flatter, smooth river cobbles
# calibrated to ref/front.png, ref/left.png, ref/back.png, and ref/hero_3q.png.
# Each entry: (dx_from_post, y_center, (rx, ry, rz), yaw_deg, (lean_x, lean_y), flatness, seed)
# Front pebbles ~5.5-7.5 cm tall, varied low flank cobbles ~6.5-11.8 cm; every stone sits strictly
# flat at Z = 0.000 and overlaps its post base by 3-5 cm (zero floating, zero coplanar).
STONE_CLUSTERS = (
    # Post 0 (Left post, xb = -1.062): wide flat front river cobble, tiny left pebble,
    # medium sloped right-front flank cobble, off-center low rear cobble (4 stones)
    (
        (-0.120,  0.032, (0.068, 0.072, 0.074),  22.0, ( 0.018, -0.006), 0.35, 11),  # small low left pebble
        (-0.008, -0.112, (0.094, 0.088, 0.068), -11.0, ( 0.004,  0.015), 0.65, 12),  # wide flat front river stone
        ( 0.130, -0.098, (0.084, 0.106, 0.118), -18.0, (-0.026,  0.022), 0.25, 13),  # medium sloped right-front cobble
        (-0.024,  0.146, (0.082, 0.070, 0.070),  15.0, ( 0.008, -0.014), 0.50, 14),  # low rear-left cobble
    ),
    # Post 1 (Center post, xb = -0.055): tiny left cheek pebble, small low front-right pebble,
    # compact mid-right brace cobble, tucked front-left nub, rear-right flat stone (5 stones)
    (
        (-0.124, -0.005, (0.064, 0.068, 0.066), -26.0, ( 0.016,  0.004), 0.45, 21),  # tiny low left pebble
        ( 0.042, -0.118, (0.074, 0.078, 0.060),  19.0, (-0.006,  0.012), 0.70, 22),  # small flat front-right pebble
        ( 0.128, -0.050, (0.080, 0.096, 0.112),  12.0, (-0.025,  0.016), 0.28, 23),  # compact right brace cobble
        (-0.078, -0.086, (0.052, 0.054, 0.050), -35.0, ( 0.010,  0.012), 0.55, 24),  # tiny front-left pebble
        ( 0.026,  0.144, (0.078, 0.072, 0.072), -14.0, (-0.006, -0.014), 0.45, 25),  # low rear-right cobble
    ),
    # Post 2 (Right post, xb = +0.974): all-low cluster — tiny inner-left pebble, pair of low
    # staggered front cobbles, modest outer-right oval stone, centered flat rear stone (5 stones)
    (
        (-0.108,  0.020, (0.060, 0.066, 0.068),  31.0, ( 0.014, -0.006), 0.40, 31),  # tiny inner-left pebble
        (-0.045, -0.096, (0.054, 0.056, 0.052),  17.0, ( 0.008,  0.014), 0.60, 32),  # tiny front-left pebble
        ( 0.048, -0.114, (0.078, 0.078, 0.066), -14.0, (-0.008,  0.014), 0.65, 33),  # smooth flat front-right cobble
        ( 0.126, -0.028, (0.074, 0.084, 0.094), -24.0, (-0.020,  0.012), 0.35, 34),  # modest outer-right cobble
        (-0.010,  0.144, (0.080, 0.070, 0.068),  21.0, ( 0.004, -0.014), 0.55, 35),  # flat rear cobble
    ),
)


def build(sc, col):
    # 1. Three smooth-shaded weathered vertical pine posts with jagged axe-chopped tops
    bm_posts = bmesh.new()
    bw_layer = bm_posts.edges.layers.float.new("bevel_weight_edge")
    for idx, (xb, xt, h) in enumerate(POST_SPECS):
        _build_post(bm_posts, bw_layer, idx, xb, xt, h)
    bmesh.ops.recalc_face_normals(bm_posts, faces=bm_posts.faces)
    obj_posts = obj_from_bm("FF_posts", bm_posts, col, materials=[M("log"), M("log_end")])
    # Tight weight-limited bevel strictly on the closed top rim loop (0 ngons, crisp chopped lip)
    add_bevel(obj_posts, width=0.0045, segments=2, limit='WEIGHT')
    # 65 deg keeps every vertical shaft seam 100% smooth while keeping crisp chopped top-rim edges
    finish_shading(obj_posts, angle_deg=65)

    # 2. Varied, non-cloned base clusters of smooth low river/field cobbles
    bm_stones = bmesh.new()
    for (xb, _, _), cluster in zip(POST_SPECS, STONE_CLUSTERS):
        for dx, cy, radii, yaw, lean, flatness, seed in cluster:
            _add_cobble(
                bm_stones, (xb + dx, cy), radii, yaw,
                lean_xy=lean, flatness=flatness, seed=seed, mat_index=0,
            )
    bmesh.ops.recalc_face_normals(bm_stones, faces=bm_stones.faces)
    obj_stones = obj_from_bm("FF_stones", bm_stones, col, materials=[M("stone")])
    # 72 deg smooth-shades all cobble domes cleanly (zero cliff-rock creases; flat Z=0 base stays crisp)
    finish_shading(obj_stones, angle_deg=72)
