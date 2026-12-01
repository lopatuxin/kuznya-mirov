# Five curved vertical oak planks of the teardrop shield, trimmed cleanly to the inset
# teardrop perimeter with 2-segment beveled vertical V-groove seams and subtle per-plank
# relief. Shared dimensions come from dims.py.

import math

PERIM_INSET = 0.008       # perpendicular inset inside outer leather rim silhouette (m)
MIN_END_W = 0.0016        # minimum plank corner width at teardrop edge (eliminates stair-step)
SEAM_CHAMFER_X = 0.0024   # horizontal half-width of front/back V-groove chamfer (4.8 mm total)
SEAM_CHAMFER_Y = 0.0030   # depth of V-groove chamfer into plank thickness (m)
SEAM_OVERLAP = 0.0002     # hidden internal core overlap at seam centerline (zero light leak)
EDGE_CHAMFER_X = 0.0010   # subtle chamfer on rim-tucked outer perimeter edges
EDGE_CHAMFER_Y = 0.0012
MAX_STRAIGHT_DZ = 0.14    # max vertical span between slices on straight board runs
MIN_SLICE_DZ = 0.0012     # merge slices closer than this along Z (keeps rounded lower tip)

# Quads across each plank's curved front/back face (3 quads/plank -> <0.16 mm arc sagitta)
PLANK_NX = (3, 3, 3, 3, 3)

# Subtle per-plank front/back thickness relief (m); center plank stays flush at front for boss
PLANK_OFFSETS = (
    (-0.0004, -0.0003),   # BS_plank_1 (far left)
    ( 0.0005,  0.0004),   # BS_plank_2 (mid left)
    ( 0.0000, -0.0002),   # BS_plank_3 (center)
    ( 0.0004,  0.0005),   # BS_plank_4 (mid right)
    (-0.0005, -0.0004),   # BS_plank_5 (far right)
)


def _catmull_rom(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _inset_teardrop_profile(inset=PERIM_INSET):
    """Smooth perpendicular inward offset of TEARDROP_PROFILE by `inset` metres, as [(z, half_w)]."""
    # Upsample TEARDROP_PROFILE smoothly with Catmull-Rom before offsetting so top arch & tip stay smooth
    base = list(TEARDROP_PROFILE)
    nb = len(base)
    dense = []
    for i in range(nb - 1):
        p0 = base[max(0, i - 1)]
        p1 = base[i]
        p2 = base[i + 1]
        p3 = base[min(nb - 1, i + 2)]
        # More subdivisions on tight curves (wider bottom tip & upper arch)
        sub = 4 if (p1[0] < 0.06 or p2[0] > 0.90) else 2
        for s in range(sub):
            t = s / sub
            z = _catmull_rom(p0[0], p1[0], p2[0], p3[0], t)
            w = max(0.0, _catmull_rom(p0[1], p1[1], p2[1], p3[1], t))
            dense.append((z, w))
    dense.append(base[-1])

    nd = len(dense)
    raw = []
    for i in range(1, nd - 1):
        z_prev, w_prev = dense[i - 1]
        z_curr, w_curr = dense[i]
        z_next, w_next = dense[i + 1]
        dz = z_next - z_prev
        dw = w_next - w_prev
        ln = math.hypot(dw, dz)
        if ln < 1e-9:
            continue
        nw = -dz / ln
        nz = dw / ln
        w_in = w_curr + inset * nw
        z_in = z_curr + inset * nz
        if w_in > 0.0005 and inset < z_in < SHIELD_H - inset:
            raw.append((z_in, w_in))
    raw.sort(key=lambda p: p[0])

    # Keep strictly increasing z with smooth endpoints tucked 8 mm inside outer tip & arch
    clean = [(inset, 0.0)]
    for z, w in raw:
        if z > clean[-1][0] + 1e-4 and z < SHIELD_H - inset - 1e-4:
            clean.append((z, w))
    clean.append((SHIELD_H - inset, 0.0))
    return clean


def _eval_profile(profile, z):
    if z <= profile[0][0]:
        return profile[0][1]
    if z >= profile[-1][0]:
        return profile[-1][1]
    for i in range(len(profile) - 1):
        z0, w0 = profile[i]
        z1, w1 = profile[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-9, z1 - z0)
            return w0 + t * (w1 - w0)
    return 0.0


def _solve_profile_z(profile, target_w):
    """Return (z_low, z_high) where profile half-width equals `target_w`, or None."""
    hits = []
    for i in range(len(profile) - 1):
        z0, w0 = profile[i]
        z1, w1 = profile[i + 1]
        if (w0 - target_w) * (w1 - target_w) <= 0.0:
            if abs(w1 - w0) < 1e-9:
                if abs(w0 - target_w) < 1e-9:
                    hits.append(0.5 * (z0 + z1))
            else:
                t = (target_w - w0) / (w1 - w0)
                if 0.0 <= t <= 1.0:
                    hits.append(z0 + t * (z1 - z0))
    if len(hits) < 2:
        return None
    return min(hits), max(hits)


def _plank_z_slices(profile, x_nom_l, x_nom_r):
    """Sorted Z slices for one plank covering exact teardrop curves and seam transitions."""
    if x_nom_l < 0.0 < x_nom_r:
        rng = _solve_profile_z(profile, MIN_END_W * 0.5)
    elif x_nom_l >= 0.0:
        rng = _solve_profile_z(profile, x_nom_l + MIN_END_W)
    else:
        rng = _solve_profile_z(profile, abs(x_nom_r) + MIN_END_W)
    if rng is None:
        return []
    z_bot, z_top = rng

    key_zs = {z_bot, z_top}
    for xb in (abs(x_nom_l), abs(x_nom_r)):
        if xb > 1e-5:
            cr = _solve_profile_z(profile, xb)
            if cr is not None:
                for zc in cr:
                    if z_bot + 1e-4 < zc < z_top - 1e-4:
                        key_zs.add(zc)

    # Sample curved teardrop spans by 2D arc length so rounded lower tip & top arch stay smooth
    cand_zs = set(key_zs)
    prev_kept = None
    for zp, wp in profile:
        if z_bot < zp < z_top:
            if (-wp > x_nom_l + 1e-5) or (wp < x_nom_r - 1e-5):
                # Denser along tight top/bottom curves, coarser along gentle mid-sides
                arc_step = 0.008 if (zp < 0.08 or zp > 0.88) else 0.045
                if prev_kept is None or math.hypot(zp - prev_kept[0], wp - prev_kept[1]) >= arc_step:
                    cand_zs.add(zp)
                    prev_kept = (zp, wp)

    ordered = sorted(cand_zs)
    filtered = [ordered[0]]
    for z in ordered[1:-1]:
        is_key = z in key_zs
        if z - filtered[-1] >= MIN_SLICE_DZ:
            filtered.append(z)
        elif is_key and filtered[-1] not in key_zs:
            filtered[-1] = z
    if ordered[-1] - filtered[-1] < MIN_SLICE_DZ and len(filtered) > 1 and filtered[-1] not in key_zs:
        filtered[-1] = ordered[-1]
    elif ordered[-1] > filtered[-1] + 1e-4:
        filtered.append(ordered[-1])

    final_zs = [filtered[0]]
    for z_next in filtered[1:]:
        z_prev = final_zs[-1]
        span = z_next - z_prev
        if span > MAX_STRAIGHT_DZ:
            steps = int(math.ceil(span / MAX_STRAIGHT_DZ))
            for s in range(1, steps):
                final_zs.append(z_prev + span * (s / steps))
        final_zs.append(z_next)
    return final_zs


def _slice_loop(z, profile, x_nom_l, x_nom_r, has_seam_l, has_seam_r, nx, df, db):
    """(2*nx + 10)-point CCW cross-section loop in XY at height z (front -Y, back +Y)."""
    hw = _eval_profile(profile, z)
    x_l = max(x_nom_l, -hw)
    x_r = min(x_nom_r, hw)
    w = max(1e-4, x_r - x_l)

    seam_l = has_seam_l and (x_nom_l >= -hw - 1e-4)
    seam_r = has_seam_r and (x_nom_r <= hw + 1e-4)

    ch_xl = min(SEAM_CHAMFER_X if seam_l else EDGE_CHAMFER_X, w * 0.25)
    ch_xr = min(SEAM_CHAMFER_X if seam_r else EDGE_CHAMFER_X, w * 0.25)
    ch_yl = SEAM_CHAMFER_Y if seam_l else EDGE_CHAMFER_Y
    ch_yr = SEAM_CHAMFER_Y if seam_r else EDGE_CHAMFER_Y

    x_el = x_l - (SEAM_OVERLAP if seam_l else 0.0)
    x_er = x_r + (SEAM_OVERLAP if seam_r else 0.0)
    x_fl = x_l + ch_xl
    x_fr = x_r - ch_xr

    def yf(x):
        return SHIELD_Y(x) + df

    def yb(x):
        return SHIELD_Y(x) + PLANK_THICK + db

    front = []
    for i in range(nx + 1):
        t = i / nx
        x = x_fl + t * (x_fr - x_fl)
        front.append((x, yf(x), z))

    x_sr = x_fr + 0.35 * (x_er - x_fr)
    right = [
        (x_sr, yf(x_sr) + 0.14 * ch_yr, z),
        (x_er, yf(x_er) + ch_yr, z),
        (x_er, yb(x_er) - ch_yr, z),
        (x_sr, yb(x_sr) - 0.14 * ch_yr, z),
    ]

    back = []
    for i in range(nx, -1, -1):
        t = i / nx
        x = x_fl + t * (x_fr - x_fl)
        back.append((x, yb(x), z))

    x_sl = x_fl + 0.35 * (x_el - x_fl)
    left = [
        (x_sl, yb(x_sl) - 0.14 * ch_yl, z),
        (x_el, yb(x_el) - ch_yl, z),
        (x_el, yf(x_el) + ch_yl, z),
        (x_sl, yf(x_sl) + 0.14 * ch_yl, z),
    ]

    return front + right + back + left


def _cap_loop_quads(bm, loop, nx, flip=False):
    """Cap a (2*nx + 10)-vertex plank loop with (nx + 4) pure quads (zero ngons, zero tris)."""
    nf = nx + 1
    # Indices in loop:
    # front: 0 .. nf-1
    # right: nf (rf1), nf+1 (rf2), nf+2 (rb2), nf+3 (rb1)
    # back:  nf+4 .. 2*nf+3 (going right-to-left)
    # left:  2*nf+4 (lb1), 2*nf+5 (lb2), 2*nf+6 (lf2), 2*nf+7 (lf1)
    r0 = nf
    b0 = nf + 4
    l0 = 2 * nf + 4
    f_row = [loop[l0 + 2], loop[l0 + 3]] + loop[0:nf] + [loop[r0], loop[r0 + 1]]
    b_row = [loop[l0 + 1], loop[l0]] + list(reversed(loop[b0:b0 + nf])) + [loop[r0 + 3], loop[r0 + 2]]
    for i in range(len(f_row) - 1):
        verts = (f_row[i], f_row[i + 1], b_row[i + 1], b_row[i])
        if flip:
            verts = tuple(reversed(verts))
        f = bm.faces.new(verts)
        f.material_index = 0


def _build_one_plank(idx, profile, col, wood_mat):
    x_nom_l = PLANK_XS[idx]
    x_nom_r = PLANK_XS[idx + 1]
    has_seam_l = idx > 0
    has_seam_r = idx < len(PLANK_XS) - 2
    nx = PLANK_NX[idx]
    df, db = PLANK_OFFSETS[idx]

    zs = _plank_z_slices(profile, x_nom_l, x_nom_r)
    sections = [
        _slice_loop(z, profile, x_nom_l, x_nom_r, has_seam_l, has_seam_r, nx, df, db)
        for z in zs
    ]

    bm = bmesh.new()
    loops = [[bm.verts.new(p) for p in sec] for sec in sections]
    n = len(loops[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 0

    _cap_loop_quads(bm, loops[0], nx, flip=True)
    _cap_loop_quads(bm, loops[-1], nx, flip=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    name = f"BS_plank_{idx + 1}"
    obj = obj_from_bm(name, bm, col, materials=[wood_mat])
    finish_shading(obj, angle_deg=28)
    uv_box(obj, tile=1.0)
    return obj


def build(sc, col):
    wood_mat = M("wood")
    profile = _inset_teardrop_profile(PERIM_INSET)
    for idx in range(len(PLANK_XS) - 1):
        _build_one_plank(idx, profile, col, wood_mat)
