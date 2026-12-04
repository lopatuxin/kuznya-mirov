# Procedural generator for realistic dark-fantasy chiseled cliff massifs (Byliny canyon walls).
#
# v2 (realistic rock geometry upgrade):
#   - Keeps the approved monumental 2-tier vertical-pilaster canyon form (overview_v1 + Ridge Line).
#   - Breaks up flat "low-poly cartoon" planes with controlled subdivision + multi-scale craggy
#     fractured rock displacement (chipped edges, sedimentary strata steps, weathered granite
#     unevenness — never smooth blobby spheres and never ruler-flat toy bevels).
#   - Rugged undulating forest-floor terrace beds (zero smooth oval pancake domes).
#   - Strictly clipped to Z >= 0.0, closed watertight meshes for engine SolidGrid collision.

import bmesh
import math
import random
from mathutils import Vector


def _fbm2(x, y, seed=0):
    s = seed * 1.6180339
    v = 0.0
    amp = 0.5
    freq = 1.0
    for k in range(4):
        ang = s + k * 2.39996
        ca, sa = math.cos(ang), math.sin(ang)
        u = (x * ca - y * sa) * freq + k * 3.17
        w = (x * sa + y * ca) * freq - k * 1.91
        v += amp * (math.sin(u) * math.cos(w) + 0.5 * math.sin(u * 0.7 - w * 1.3))
        amp *= 0.5
        freq *= 2.07
    return v


def _fbm3(x, y, z, seed=0):
    """3D rocky crag noise with sharp ridged creases (realistic fractured stone, not blobby waves)."""
    a = _fbm2(x + z * 0.43, y - z * 0.37, seed)
    b = _fbm2(x * 1.85 - y * 0.65, z * 1.95 + x * 0.45, seed + 53)
    # Ridged component adds crisp angular rock chips & fractures
    ridge = 1.0 - 2.0 * abs(math.sin(x * 1.35 + y * 0.95 + z * 2.15 + a * 1.8))
    return a * 0.48 + b * 0.28 + ridge * 0.24


def _add_prism(bm, cx, cy, z0, z1, rx0, ry0, rx1, ry1, sides=8, phase=0.0,
               tilt_x=0.0, tilt_y=0.0, shear_x=0.0, shear_y=0.0, rng=None):
    if rng is None:
        rng = random.Random(0)
    bot_v, top_v = [], []
    for i in range(sides):
        a = phase + math.tau * i / sides + rng.uniform(-0.12, 0.12)
        j0 = rng.uniform(0.88, 1.12)
        j1 = rng.uniform(0.86, 1.14)
        bx = cx + math.cos(a) * rx0 * j0
        by = cy + math.sin(a) * ry0 * j0
        tx = cx + shear_x + math.cos(a) * rx1 * j1
        ty = cy + shear_y + math.sin(a) * ry1 * j1
        tz = z1 + (tx - cx) * tilt_x + (ty - cy) * tilt_y
        bot_v.append(bm.verts.new((bx, by, z0)))
        top_v.append(bm.verts.new((tx, ty, max(z0 + 0.15, tz))))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _bisect_solid(bm, point, normal):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    if not geom:
        return
    n = Vector(normal).normalized()
    res = bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-4,
        plane_co=Vector(point),
        plane_no=n,
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )
    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if cut_edges:
        bmesh.ops.contextual_create(bm, geom=cut_edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _subdivide_for_crag(bm, max_edge=0.55, passes=2):
    """Subdivide long edges so rock planes gain organic craggy fracture vertices AND dense
    smooth vertex-color AO in every cleft and corner, without blowing up triangle count."""
    for _ in range(passes):
        long_edges = [e for e in bm.edges if e.calc_length() > max_edge]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(
            bm,
            edges=long_edges,
            cuts=1,
            use_grid_fill=True,
            use_single_edge=True,
        )
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')


def make_cliff_column(
    center,
    rx,
    ry,
    z0,
    z1,
    seed=1,
    dip=(0.045, -0.024),
    front_dir=(0.0, -1.0),
    side_cuts=8,
    shoulder_cuts=4,
    strata_cuts=2,
    taper_top=0.95,
    bevel_width=0.032,
    crag_amp=0.085,
    max_edge=0.78,
    flat_top=True,
    mat_index=0,
):
    """Build ONE realistic fractured stone cliff column:
    planar geological cleavage + subtle chipped bevel + subdivided craggy granite displacement."""
    rng = random.Random(seed)
    bm = bmesh.new()
    cx, cy = center
    h = max(0.25, z1 - z0)
    z_mid = 0.5 * (z0 + z1)
    fx, fy = Vector(front_dir).normalized()
    lean = rng.uniform(-0.18, 0.24)
    shear_x = fx * lean + rng.uniform(-0.12, 0.12)
    shear_y = fy * lean + rng.uniform(-0.12, 0.12)

    _add_prism(
        bm,
        cx=cx,
        cy=cy,
        z0=z0,
        z1=z1,
        rx0=rx * 1.18,
        ry0=ry * 1.18,
        rx1=rx * taper_top * 1.18,
        ry1=ry * taper_top * 1.18,
        sides=7,
        phase=rng.uniform(0.0, math.tau),
        tilt_x=dip[0] + rng.uniform(-0.04, 0.04),
        tilt_y=dip[1] + rng.uniform(-0.04, 0.04),
        shear_x=shear_x,
        shear_y=shear_y,
        rng=rng,
    )

    # 1) Sheer vertical/near-vertical cleavage cuts
    front_ang = math.atan2(fy, fx)
    for i in range(side_cuts):
        ang = front_ang + (i + rng.uniform(-0.22, 0.22)) * math.tau / side_cuts
        ca, sa = math.cos(ang), math.sin(ang)
        facing_front = max(0.0, ca * fx + sa * fy)
        nz = rng.uniform(-0.12, 0.10) if facing_front > 0.3 else rng.uniform(-0.06, 0.18)
        n = Vector((ca, sa, nz)).normalized()
        r_dir = math.hypot(ca * rx, sa * ry)
        dist = r_dir * rng.uniform(0.80, 1.00)
        p = Vector((cx + shear_x * 0.5 + ca * dist, cy + shear_y * 0.5 + sa * dist, z_mid))
        _bisect_solid(bm, p, n)

    # 2) Diagonal strata fracture cuts
    for k in range(strata_cuts):
        ang = front_ang + rng.uniform(-1.1, 1.1)
        ca, sa = math.cos(ang), math.sin(ang)
        nz = rng.uniform(0.28, 0.52)
        n = Vector((ca, sa, nz)).normalized()
        r_dir = math.hypot(ca * rx, sa * ry)
        z_cut = z0 + h * rng.uniform(0.55, 0.88)
        dist = r_dir * rng.uniform(0.76, 0.96)
        p = Vector((cx + shear_x * 0.75 + ca * dist, cy + shear_y * 0.75 + sa * dist, z_cut))
        _bisect_solid(bm, p, n)

    # 3) Upper rim shoulder chamfers
    for k in range(shoulder_cuts):
        ang = front_ang + (k - 0.5 * (shoulder_cuts - 1)) * 0.85 + rng.uniform(-0.2, 0.2)
        ca, sa = math.cos(ang), math.sin(ang)
        nz = rng.uniform(0.75, 1.35)
        n = Vector((ca, sa, nz)).normalized()
        r_dir = math.hypot(ca * rx * taper_top, sa * ry * taper_top)
        dist = r_dir * rng.uniform(0.78, 0.98)
        z_top_local = z1 + (ca * dist) * dip[0] + (sa * dist) * dip[1]
        p = Vector((cx + shear_x + ca * dist, cy + shear_y + sa * dist, z_top_local - h * rng.uniform(0.03, 0.09)))
        _bisect_solid(bm, p, n)

    # 4) Top plane aligned to shared geological dip
    if flat_top:
        top_n = Vector((-dip[0] + rng.uniform(-0.03, 0.03), -dip[1] + rng.uniform(-0.03, 0.03), 1.0)).normalized()
        _bisect_solid(bm, Vector((cx + shear_x, cy + shear_y, z1)), top_n)

    # 5) Clean clip at floor_z >= 0.0
    floor_z = max(0.0, z0)
    _bisect_solid(bm, Vector((cx, cy, floor_z)), Vector((0.0, 0.0, -1.0)))

    # 6) Collapse slivers before tight rock edge chamfer
    min_dim = min(rx, ry, h)
    merge_d = max(0.025, min(0.085, min_dim * 0.06))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_d)
    bmesh.ops.dissolve_degenerate(bm, dist=merge_d * 0.85, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bw = min(bevel_width, min_dim * 0.05)
    if bw > 0.008:
        sharp_edges = [
            e for e in bm.edges
            if len(e.link_faces) == 2
            and not (e.verts[0].co.z <= floor_z + 0.03 and e.verts[1].co.z <= floor_z + 0.03)
            and e.calc_face_angle(0.0) > math.radians(28.0)
        ]
        if sharp_edges:
            bmesh.ops.bevel(
                bm,
                geom=sharp_edges,
                offset=bw,
                offset_type='OFFSET',
                segments=1,
                profile=0.5,
                affect='EDGES',
                clamp_overlap=True,
            )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.010)
    bmesh.ops.dissolve_degenerate(bm, dist=0.008, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')

    # 7) Subdivide large flat planes + apply REALISTIC CRAGGY ROCK DISPLACEMENT!
    #    This kills the "low-poly toy block" silhouette while preserving the bold vertical geology.
    _subdivide_for_crag(bm, max_edge=max_edge, passes=2)
    bm.normal_update()

    if crag_amp > 0.0:
        amp = min(crag_amp, min_dim * 0.14)
        for v in bm.verts:
            if v.co.z <= floor_z + 0.04:
                v.co.z = floor_z
                continue
            n = v.normal
            if n.length > 1e-4:
                p = v.co
                # Horizontal sedimentary bedding ledges + fractured angular rock unevenness
                strata = math.sin(p.z * 3.1 + _fbm2(p.x * 0.45, p.y * 0.45, seed + 13) * 2.6)
                crag = _fbm3(p.x * 0.72, p.y * 0.72, p.z * 0.72, seed + 31)
                fine_chip = _fbm3(p.x * 1.9, p.y * 1.9, p.z * 1.9, seed + 79)
                # Keep bottom taper clean into ground floor
                fade_bot = min(1.0, (p.z - floor_z) / 0.35)
                disp = (crag * 0.55 + strata * 0.25 + fine_chip * 0.20) * amp * fade_bot
                v.co += n * disp
                if v.co.z < floor_z:
                    v.co.z = floor_z

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Smooth micro-crag shading with crisp fractured rock ridges (> 38 deg sharp)!
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(38.0)

    return bm


def make_stacked_pilaster(
    center,
    rx,
    ry,
    total_h,
    seed=1,
    tiers=2,
    dip=(0.045, -0.024),
    front_dir=(0.0, -1.0),
    bevel_width=0.032,
    crag_amp=0.085,
    mat_index=0,
):
    rng = random.Random(seed)
    fx, fy = Vector(front_dir).normalized()

    if tiers <= 1:
        return make_cliff_column(
            center=center,
            rx=rx,
            ry=ry,
            z0=0.0,
            z1=total_h,
            seed=seed,
            dip=dip,
            front_dir=front_dir,
            bevel_width=bevel_width,
            crag_amp=crag_amp,
            mat_index=mat_index,
        )

    bm_all = bmesh.new()
    splits = [0.0]
    for t in range(1, tiers):
        splits.append(t / tiers + rng.uniform(-0.08, 0.08))
    splits.append(1.0)

    cur_cx, cur_cy = center
    cur_rx, cur_ry = rx, ry

    for t in range(tiers):
        z0 = max(0.0, splits[t] * total_h - (0.35 if t > 0 else 0.0))
        z1 = splits[t + 1] * total_h
        if t > 0:
            step = rng.uniform(0.14, 0.36) * (-1.0 if rng.random() < 0.72 else 0.45)
            cur_cx += fx * step + rng.uniform(-0.16, 0.16)
            cur_cy += fy * step + rng.uniform(-0.16, 0.16)
            cur_rx *= rng.uniform(0.88, 0.98)
            cur_ry *= rng.uniform(0.88, 0.98)

        b = make_cliff_column(
            center=(cur_cx, cur_cy),
            rx=cur_rx,
            ry=cur_ry,
            z0=z0,
            z1=z1,
            seed=seed + t * 101,
            dip=dip,
            front_dir=front_dir,
            side_cuts=8,
            shoulder_cuts=4 if t == tiers - 1 else 3,
            strata_cuts=1 if t == 0 else 2,
            taper_top=rng.uniform(0.92, 1.04) if t == tiers - 1 else rng.uniform(0.88, 0.98),
            bevel_width=bevel_width,
            crag_amp=crag_amp,
            max_edge=0.80,
            flat_top=True,
            mat_index=mat_index,
        )
        vmap = {v.index: bm_all.verts.new(v.co) for v in b.verts}
        for f in b.faces:
            try:
                nf = bm_all.faces.new([vmap[v.index] for v in f.verts])
                nf.material_index = f.material_index
                nf.smooth = f.smooth
            except ValueError:
                pass
        b.free()

    bm_all.normal_update()
    for e in bm_all.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(38.0)
    return bm_all


def make_angular_boulder(center, rx, ry, h, seed=1, dip=(0.045, -0.024), mat_index=0):
    rng = random.Random(seed)
    return make_cliff_column(
        center=center,
        rx=rx,
        ry=ry,
        z0=0.0,
        z1=h,
        seed=seed,
        dip=(dip[0] + rng.uniform(-0.14, 0.14), dip[1] + rng.uniform(-0.14, 0.14)),
        front_dir=(rng.uniform(-1, 1), rng.uniform(-1, 1)),
        side_cuts=7,
        shoulder_cuts=4,
        strata_cuts=2,
        taper_top=rng.uniform(0.66, 0.86),
        bevel_width=min(0.022, min(rx, ry, h) * 0.045),
        crag_amp=min(0.040, min(rx, ry, h) * 0.075),
        max_edge=0.40,
        flat_top=False,
        mat_index=mat_index,
    )


def make_embedded_turf_bed(
    outline_xy,
    top_z,
    embed_depth=1.8,
    dip=(0.042, -0.022),
    hummock_amp=0.14,
    edge_bevel=0.14,
    subdiv_rings=5,
    crag_amp=0.055,
    max_edge=0.58,
    seed=500,
    mat_index=0,
):
    """Build a rugged, clumpy, organically fractured forest-floor earth & moss terrace bed
    nestled flush inside the cliff rock rim — ZERO smooth rounded plastic dome!"""
    bm = bmesh.new()
    pts = [Vector((p[0], p[1])) for p in outline_xy]
    n_pts = len(pts)

    dense = []
    segs = 4
    for i in range(n_pts):
        p0 = pts[(i - 1) % n_pts]
        p1 = pts[i]
        p2 = pts[(i + 1) % n_pts]
        p3 = pts[(i + 2) % n_pts]
        for s in range(segs):
            t = s / segs
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                2.0 * p1
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            dense.append(q)

    M = len(dense)
    centroid = sum(dense, Vector((0.0, 0.0))) / M

    # Jagged irregular perimeter so the mossy earth breaks organically around rock teeth
    outer = []
    for q in dense:
        r = q - centroid
        rdir = r / max(1e-5, r.length)
        wobble = (
            _fbm2(q.x * 0.68, q.y * 0.68, seed + 19) * 0.44
            + _fbm2(q.x * 1.75, q.y * 1.75, seed + 47) * 0.18
        )
        outer.append(q + rdir * wobble)

    def _top_h(p, edge_drop=0.0):
        hum = (
            _fbm2(p.x * 0.42, p.y * 0.42, seed) * hummock_amp
            + _fbm2(p.x * 1.15, p.y * 1.15, seed + 37) * (hummock_amp * 0.55)
        )
        slope = (p.x - centroid.x) * dip[0] + (p.y - centroid.y) * dip[1]
        return max(0.10, top_z + slope + hum - edge_drop)

    ring_specs = []
    for k in range(1, subdiv_rings + 1):
        frac = k / (subdiv_rings + 0.08)
        # Tight ragged rim drop instead of a puffy curved dome lip
        roll = max(0.0, (frac - 0.80) / 0.20) ** 1.3 * edge_bevel
        ring_specs.append((frac, roll, False))
    ring_specs.append((1.00, edge_bevel * 1.5, True))
    ring_specs.append((0.90, embed_depth, True))

    v_top_c = bm.verts.new((centroid.x, centroid.y, _top_h(centroid, 0.0)))
    v_bot_c = bm.verts.new((centroid.x, centroid.y, max(0.05, top_z - embed_depth)))

    rings = []
    for frac, drop, is_skirt in ring_specs:
        rv = []
        for q in outer:
            p = centroid.lerp(q, frac)
            z = max(0.05, _top_h(p, drop))
            rv.append(bm.verts.new((p.x, p.y, z)))
        rings.append(rv)

    for i in range(M):
        j = (i + 1) % M
        f = bm.faces.new((v_top_c, rings[0][i], rings[0][j]))
        f.material_index = mat_index
        f.smooth = True

    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(M):
            j = (i + 1) % M
            f = bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
            f.material_index = mat_index
            f.smooth = True

    for i in range(M):
        j = (i + 1) % M
        f = bm.faces.new((v_bot_c, rings[-1][j], rings[-1][i]))
        f.material_index = mat_index
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')

    # Subdivide & crag-displace into uneven wild mossy forest floor (tussocks, hollows, roots, clods)
    _subdivide_for_crag(bm, max_edge=max_edge, passes=2)
    bm.normal_update()

    if crag_amp > 0.0:
        z_cut = top_z - embed_depth * 0.45
        for v in bm.verts:
            if v.co.z <= z_cut:
                continue
            p = v.co
            tussock = abs(_fbm2(p.x * 1.45, p.y * 1.45, seed + 61)) * 0.60
            hollow = _fbm2(p.x * 0.85, p.y * 0.85, seed + 29) * 0.45
            clod = _fbm3(p.x * 3.1, p.y * 3.1, p.z * 3.1, seed + 97) * 0.35
            v.co.z += (tussock + hollow + clod) * crag_amp
            # Slight horizontal crag breaks smooth geometric contours
            v.co.x += _fbm2(p.x * 2.2, p.y * 2.2, seed + 131) * (crag_amp * 0.35)
            v.co.y += _fbm2(p.x * 2.2, p.y * 2.2, seed + 157) * (crag_amp * 0.35)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = True
    # Crisp organic breaks on steeper clod steps kill smooth balloon shading
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(32.0)
    return bm


def make_top_rock_slab(center_xyz, rx, ry, protrude_h, embed=0.65, seed=600, dip=(0.042, -0.022), mat_index=0):
    """Build a fractured weathered grey stone slab / rock outcrop poking naturally through
    the mossy forest floor on top of the cliff."""
    cx, cy, base_z = center_xyz
    rng = random.Random(seed)
    return make_cliff_column(
        center=(cx, cy),
        rx=rx,
        ry=ry,
        z0=max(0.05, base_z - embed),
        z1=base_z + protrude_h,
        seed=seed,
        dip=(dip[0] + rng.uniform(-0.12, 0.12), dip[1] + rng.uniform(-0.12, 0.12)),
        front_dir=(rng.uniform(-1, 1), rng.uniform(-1, 1)),
        side_cuts=7,
        shoulder_cuts=4,
        strata_cuts=1,
        taper_top=rng.uniform(0.68, 0.88),
        bevel_width=min(0.022, min(rx, ry, protrude_h + embed) * 0.045),
        crag_amp=min(0.048, min(rx, ry) * 0.11),
        max_edge=0.38,
        flat_top=False,
        mat_index=mat_index,
    )


def make_moss_tussock(center_xyz, rx, ry, protrude_h, embed=0.32, seed=700, mat_index=0):
    """Build an irregular rough-clodded wild moss/earth hummock embedded into the cliff top."""
    cx, cy, base_z = center_xyz
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        # Flatten bottom and squash into low irregular natural earth/moss tussock
        x = v.co.x * rx
        y = v.co.y * ry
        z = v.co.z * protrude_h if v.co.z >= 0.0 else v.co.z * embed
        # Asymmetric organic warp + craggy clod roughness
        wx = _fbm3(x * 2.1, y * 2.1, z * 2.1, seed + 11)
        wy = _fbm3(x * 2.1, y * 2.1, z * 2.1, seed + 23)
        wz = _fbm3(x * 3.4, y * 3.4, z * 3.4, seed + 41)
        v.co.x = cx + x * (1.0 + wx * 0.34)
        v.co.y = cy + y * (1.0 + wy * 0.34)
        if v.co.z >= 0.0:
            v.co.z = base_z + max(0.01, z + wz * protrude_h * 0.42)
        else:
            v.co.z = max(0.05, base_z + z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = mat_index
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(30.0)
    return bm
