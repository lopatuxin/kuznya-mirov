"""Body surface sampling, clean quad-tube/hem builders, and Mixamo weight transfer helpers
for modular clothing fitted directly to Dobrynya's base body (games/byliny/models/dobrynya_base.glb).
"""
import math
import bmesh
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


def clear_collection(col):
    for obj in list(col.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)


def ensure_collection(scene, name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    if col.name not in [c.name for c in scene.collection.children]:
        scene.collection.children.link(col)
    return col


def build_bvh_filtered(body_obj, predicate=None):
    """Build a world-space BVHTree of `body_obj`, optionally keeping only triangles
    whose world centroid passes `predicate(centroid)`."""
    mw = body_obj.matrix_world
    mesh = body_obj.data
    verts = [mw @ v.co for v in mesh.vertices]
    polys = []
    for p in mesh.polygons:
        if predicate is not None:
            c = sum((verts[i] for i in p.vertices), Vector()) / len(p.vertices)
            if not predicate(c):
                continue
        if len(p.vertices) == 3:
            polys.append(tuple(p.vertices))
        else:
            v0 = p.vertices[0]
            for k in range(1, len(p.vertices) - 1):
                polys.append((v0, p.vertices[k], p.vertices[k + 1]))
    return BVHTree.FromPolygons(verts, polys)


def sample_ring_radii(
    bvh,
    center,
    axis_u,
    axis_v,
    n_seg,
    r_max=0.45,
    min_r=0.02,
    smooth_passes=3,
    angle_offset=0.0,
):
    """Sample outermost body radius around `center` in plane spanned by unit vectors
    `axis_u` (angle=0) and `axis_v` (angle=pi/2), casting rays inward from `r_max`
    and outward from `center` so concave grooves never collapse inward."""
    raw = []
    for i in range(n_seg):
        theta = angle_offset + 2.0 * math.pi * i / n_seg
        d = axis_u * math.cos(theta) + axis_v * math.sin(theta)
        r_hit = None
        # Cast inward from outside to find outermost surface
        origin_in = center + d * r_max
        loc, _, _, dist = bvh.ray_cast(origin_in, -d, r_max * 1.15)
        if loc is not None:
            r_val = (loc - center).dot(d)
            if r_val > 0.0:
                r_hit = r_val
        # Also cast outward from center as safety floor
        loc2, _, _, dist2 = bvh.ray_cast(center, d, r_max)
        if loc2 is not None:
            r_val2 = (loc2 - center).dot(d)
            if r_hit is None or r_val2 > r_hit:
                r_hit = r_val2
        raw.append(r_hit)

    # Fill any missing rays by circular linear interpolation from nearest valid neighbours
    valid = [i for i, v in enumerate(raw) if v is not None]
    if not valid:
        radii = [min_r] * n_seg
    else:
        radii = [0.0] * n_seg
        for i in range(n_seg):
            if raw[i] is not None:
                radii[i] = max(min_r, raw[i])
            else:
                # Find closest left and right valid indices
                dl = 1
                while raw[(i - dl) % n_seg] is None:
                    dl += 1
                dr = 1
                while raw[(i + dr) % n_seg] is None:
                    dr += 1
                vl = raw[(i - dl) % n_seg]
                vr = raw[(i + dr) % n_seg]
                t = dl / (dl + dr)
                radii[i] = max(min_r, vl * (1.0 - t) + vr * t)

    # Smooth outward-preserving (keep at least raw body hit so cloth never sinks in)
    smoothed = list(radii)
    for _ in range(smooth_passes):
        nxt = []
        for i in range(n_seg):
            a = smoothed[(i - 1) % n_seg]
            b = smoothed[i]
            c = smoothed[(i + 1) % n_seg]
            val = 0.25 * a + 0.50 * b + 0.25 * c
            nxt.append(max(val, radii[i]))
        smoothed = nxt
    return smoothed


def add_loft_rings(
    bm,
    uv_layer,
    rings,
    u_coords=None,
    v_coords=None,
    mat_index=0,
    closed_u=True,
    flip=False,
):
    """Add a quad loft through `rings` (list of list of Vector). Returns vertex grid."""
    n_v = len(rings)
    n_u = len(rings[0])
    if u_coords is None:
        u_coords = [i / n_u for i in range(n_u + 1)]
    if v_coords is None:
        v_coords = [j / max(1, n_v - 1) for j in range(n_v)]

    grid = []
    for ring in rings:
        grid.append([bm.verts.new(p) for p in ring])

    seg_u = n_u if closed_u else n_u - 1
    for j in range(n_v - 1):
        v0, v1 = v_coords[j], v_coords[j + 1]
        for i in range(seg_u):
            i_next = (i + 1) % n_u if closed_u else i + 1
            u0, u1 = u_coords[i], u_coords[i + 1]
            a = grid[j][i]
            b = grid[j][i_next]
            c = grid[j + 1][i_next]
            d = grid[j + 1][i]
            verts = (a, d, c, b) if flip else (a, b, c, d)
            uvs = ((u0, v0), (u0, v1), (u1, v1), (u1, v0)) if flip else ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            try:
                f = bm.faces.new(verts)
                f.smooth = True
                f.material_index = mat_index
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass
    return grid


def add_tube_along_curve(bm, uv_layer, points, radii, n_sides=8, mat_index=0, u_scale=1.0, v_scale=1.0, cap_ends=True):
    """Sweep a circular tube along a 3D polyline `points` with per-point `radii`."""
    n = len(points)
    if n < 2:
        return
    rings = []
    v_coords = [0.0]
    for i in range(1, n):
        v_coords.append(v_coords[-1] + (points[i] - points[i - 1]).length * v_scale)

    prev_n = None
    for i in range(n):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        if t.length < 1e-8:
            t = Vector((0.0, 0.0, 1.0))
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            n_vec = (ref - t * ref.dot(t)).normalized()
        else:
            n_vec = prev_n - t * prev_n.dot(t)
            if n_vec.length < 1e-6:
                ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                n_vec = (ref - t * ref.dot(t)).normalized()
            else:
                n_vec.normalize()
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for s in range(n_sides):
            ang = 2.0 * math.pi * s / n_sides
            ring.append(points[i] + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * r)
        rings.append(ring)

    u_coords = [u_scale * s / n_sides for s in range(n_sides + 1)]
    grid = add_loft_rings(bm, uv_layer, rings, u_coords=u_coords, v_coords=v_coords, mat_index=mat_index, closed_u=True)
    if cap_ends and grid:
        for end_ring, rev in ((grid[0], True), (grid[-1], False)):
            verts = list(reversed(end_ring)) if rev else list(end_ring)
            try:
                f = bm.faces.new(verts)
                f.smooth = True
                f.material_index = mat_index
                for loop in f.loops:
                    loop[uv_layer].uv = (0.5, 0.5)
            except ValueError:
                pass


def create_mesh_object(name, bm, col, materials=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if materials:
        for m in materials:
            obj.data.materials.append(m)
    return obj


def transfer_weights(garment_obj, body_obj, armature_obj, scene, smooth_iters=2):
    """Transfer Mixamo vertex weights from `body_obj` to `garment_obj` using nearest-face
    interpolation, bind `garment_obj` to `armature_obj`, smooth, and normalize to <= 4 joints."""
    garment_obj.vertex_groups.clear()
    for vg in body_obj.vertex_groups:
        garment_obj.vertex_groups.new(name=vg.name)

    dt = garment_obj.modifiers.new("BodyWeights", "DATA_TRANSFER")
    dt.object = body_obj
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"

    prev_scene = bpy.context.window.scene if bpy.context.window else None
    if bpy.context.window:
        bpy.context.window.scene = scene
    for o in scene.objects:
        o.select_set(False)
    garment_obj.select_set(True)
    bpy.context.view_layer.objects.active = garment_obj
    bpy.ops.object.modifier_apply(modifier=dt.name)

    if smooth_iters > 0:
        laplacian_smooth_weights(garment_obj, iterations=smooth_iters, factor=0.45)

    limit_and_normalize_weights(garment_obj, max_influences=4)

    garment_obj.parent = armature_obj
    garment_obj.matrix_parent_inverse = armature_obj.matrix_world.inverted()
    arm_mod = garment_obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = armature_obj
    arm_mod.use_vertex_groups = True

    if prev_scene and bpy.context.window:
        bpy.context.window.scene = prev_scene


def laplacian_smooth_weights(obj, iterations=2, factor=0.5, vert_mask=None):
    """Smooth vertex group weights topologically across mesh edges without needing edit/weight mode."""
    mesh = obj.data
    n_verts = len(mesh.vertices)
    adj = [[] for _ in range(n_verts)]
    for e in mesh.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    # Read current weights as list of dicts {group_idx: weight}
    w_list = []
    for v in mesh.vertices:
        w_list.append({g.group: g.weight for g in v.groups if g.weight > 1e-6})

    for _ in range(iterations):
        nxt = []
        for i in range(n_verts):
            if vert_mask is not None and not vert_mask(mesh.vertices[i]):
                nxt.append(w_list[i])
                continue
            nbrs = adj[i]
            if not nbrs:
                nxt.append(w_list[i])
                continue
            avg = {}
            inv = 1.0 / len(nbrs)
            for nb in nbrs:
                for g, w in w_list[nb].items():
                    avg[g] = avg.get(g, 0.0) + w * inv
            merged = {}
            keys = set(w_list[i].keys()) | set(avg.keys())
            for g in keys:
                val = w_list[i].get(g, 0.0) * (1.0 - factor) + avg.get(g, 0.0) * factor
                if val > 1e-5:
                    merged[g] = val
            s = sum(merged.values())
            if s > 1e-8:
                for g in merged:
                    merged[g] /= s
            nxt.append(merged)
        w_list = nxt

    # Write back
    for vg in obj.vertex_groups:
        vg.remove(list(range(n_verts)))
    for i, wmap in enumerate(w_list):
        for g_idx, w in wmap.items():
            obj.vertex_groups[g_idx].add([i], w, "REPLACE")


def limit_and_normalize_weights(obj, max_influences=4):
    """Ensure every vertex has at most `max_influences` non-zero weights summing to 1.0."""
    mesh = obj.data
    n_verts = len(mesh.vertices)
    cleaned = []
    for v in mesh.vertices:
        items = [(g.group, g.weight) for g in v.groups if g.weight > 1e-5]
        items.sort(key=lambda pair: pair[1], reverse=True)
        items = items[:max_influences]
        total = sum(w for _, w in items)
        if total > 1e-8:
            items = [(g, w / total) for g, w in items]
        cleaned.append(items)

    for vg in obj.vertex_groups:
        vg.remove(list(range(n_verts)))
    for i, items in enumerate(cleaned):
        for g_idx, w in items:
            obj.vertex_groups[g_idx].add([i], w, "REPLACE")
