"""Body-surface fitting, dynamic spring-bone rigging, weight blending, and spring animation preview
for modular clothing on games/byliny/models/enemy_bandit_lean_base.glb.
"""
import math
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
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


def reset_armature_rest(arm):
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()


def add_dynamic_bones(arm, dyn_chains, scene):
    """Add all dynamic spring-bone chains from `dyn_chains` to `arm` in rest pose (idempotent)."""
    prev_scene = bpy.context.window.scene if bpy.context.window else None
    if bpy.context.window:
        bpy.context.window.scene = scene
    for o in scene.objects:
        o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm

    inv_arm = arm.matrix_world.inverted()
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    created = []
    for chain_id, cfg in dyn_chains.items():
        parent_eb = eb.get(cfg["parent"])
        if parent_eb is None:
            raise RuntimeError(f"Parent bone {cfg['parent']} not found in {arm.name}")
        pts = [inv_arm @ Vector(p) for p in cfg["pts"]]
        prev_eb = parent_eb
        for idx, bname in enumerate(cfg["bones"]):
            b = eb.get(bname)
            if b is None:
                b = eb.new(bname)
            b.head = pts[idx]
            b.tail = pts[idx + 1]
            b.roll = 0.0
            b.use_deform = True
            b.parent = prev_eb
            b.use_connect = (idx > 0)
            prev_eb = b
            created.append(bname)
    bpy.ops.object.mode_set(mode="OBJECT")
    reset_armature_rest(arm)
    if bpy.context.window and prev_scene is not None:
        bpy.context.window.scene = prev_scene
    return created


def build_bvh_filtered(body_obj, predicate=None):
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
    r_max=0.42,
    min_r=0.02,
    smooth_passes=3,
    angle_offset=0.0,
):
    raw = []
    for i in range(n_seg):
        theta = angle_offset + 2.0 * math.pi * i / n_seg
        d = axis_u * math.cos(theta) + axis_v * math.sin(theta)
        r_hit = None
        origin_in = center + d * r_max
        loc, _, _, _ = bvh.ray_cast(origin_in, -d, r_max * 1.15)
        if loc is not None:
            r_val = (loc - center).dot(d)
            if r_val > 0.0:
                r_hit = r_val
        loc2, _, _, _ = bvh.ray_cast(center, d, r_max)
        if loc2 is not None:
            r_val2 = (loc2 - center).dot(d)
            if r_hit is None or r_val2 > r_hit:
                r_hit = r_val2
        raw.append(r_hit)

    valid = [i for i, v in enumerate(raw) if v is not None]
    if not valid:
        radii = [min_r] * n_seg
    else:
        radii = [0.0] * n_seg
        for i in range(n_seg):
            if raw[i] is not None:
                radii[i] = max(min_r, raw[i])
            else:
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


def add_tube_along_curve(bm, uv_layer, points, radii, n_sides=6, mat_index=0, u_scale=1.0, v_scale=1.0, cap_ends=True):
    n = len(points)
    if n < 2:
        return []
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
    return grid


def add_ribbon_strip(bm, uv_layer, centerline, widths, thickness, side_dir, mat_index=0):
    """Build a closed thin cloth ribbon (double-sided solid with real thickness -> doubleSided: false)
    along `centerline` with given `widths` along `side_dir` and small `thickness` perpendicular to it."""
    n = len(centerline)
    rings = []
    v_coords = [0.0]
    for i in range(1, n):
        v_coords.append(v_coords[-1] + (centerline[i] - centerline[i - 1]).length * 4.0)

    sd = side_dir.normalized()
    for i in range(n):
        if i == 0:
            t = (centerline[1] - centerline[0]).normalized()
        elif i == n - 1:
            t = (centerline[-1] - centerline[-2]).normalized()
        else:
            t = (centerline[i + 1] - centerline[i - 1]).normalized()
        s_vec = (sd - t * sd.dot(t))
        if s_vec.length < 1e-6:
            s_vec = Vector((1.0, 0.0, 0.0))
        s_vec.normalize()
        n_vec = t.cross(s_vec).normalized()
        hw = 0.5 * (widths[i] if isinstance(widths, (list, tuple)) else widths)
        ht = 0.5 * thickness
        c = centerline[i]
        # 6-point rounded flat cross-section (crisp edges, smooth front/back)
        ring = [
            c - s_vec * hw,
            c - s_vec * (hw * 0.65) + n_vec * ht,
            c + s_vec * (hw * 0.65) + n_vec * ht,
            c + s_vec * hw,
            c + s_vec * (hw * 0.65) - n_vec * ht,
            c - s_vec * (hw * 0.65) - n_vec * ht,
        ]
        rings.append(ring)

    u_coords = [k / 6.0 for k in range(7)]
    grid = add_loft_rings(bm, uv_layer, rings, u_coords=u_coords, v_coords=v_coords, mat_index=mat_index, closed_u=True)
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
    return grid


def create_mesh_object(name, bm, col, materials=None, tracked_vert_sets=None):
    # Clean any unused/loose vertices before writing mesh
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.index_update()
    resolved = None
    if tracked_vert_sets is not None:
        resolved = {k: [v.index for v in vs if v.is_valid] for k, vs in tracked_vert_sets.items()}
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if materials:
        for m in materials:
            obj.data.materials.append(m)
    return (obj, resolved) if tracked_vert_sets is not None else obj


def laplacian_smooth_weights(obj, iterations=2, factor=0.45):
    mesh = obj.data
    adj = [set() for _ in range(len(mesh.vertices))]
    for e in mesh.edges:
        a, b = e.vertices
        adj[a].add(b)
        adj[b].add(a)

    w_maps = []
    for v in mesh.vertices:
        w_maps.append({g.group: g.weight for g in v.groups if g.weight > 1e-6})

    for _ in range(iterations):
        nxt = []
        for i, wm in enumerate(w_maps):
            nbrs = adj[i]
            if not nbrs:
                nxt.append(dict(wm))
                continue
            acc = {}
            for g, w in wm.items():
                acc[g] = acc.get(g, 0.0) + (1.0 - factor) * w
            inv_n = factor / len(nbrs)
            for nb in nbrs:
                for g, w in w_maps[nb].items():
                    acc[g] = acc.get(g, 0.0) + inv_n * w
            nxt.append(acc)
        w_maps = nxt

    for vg in obj.vertex_groups:
        vg.remove(range(len(mesh.vertices)))
    vgs = {vg.index: vg for vg in obj.vertex_groups}
    for vi, wm in enumerate(w_maps):
        for g_idx, w in wm.items():
            if w > 1e-5 and g_idx in vgs:
                vgs[g_idx].add([vi], w, "REPLACE")


def limit_and_normalize_weights(obj, max_influences=4):
    mesh = obj.data
    vgs = {vg.index: vg for vg in obj.vertex_groups}
    per_v = []
    for v in mesh.vertices:
        pairs = [(g.group, g.weight) for g in v.groups if g.weight > 1e-6]
        pairs.sort(key=lambda kv: kv[1], reverse=True)
        pairs = pairs[:max_influences]
        tot = sum(w for _, w in pairs)
        if tot > 1e-8:
            pairs = [(g, w / tot) for g, w in pairs]
        per_v.append(pairs)

    for vg in obj.vertex_groups:
        vg.remove(range(len(mesh.vertices)))
    for vi, pairs in enumerate(per_v):
        for g_idx, w in pairs:
            if g_idx in vgs:
                vgs[g_idx].add([vi], w, "REPLACE")


def ensure_vertex_group(obj, name):
    vg = obj.vertex_groups.get(name)
    if vg is None:
        vg = obj.vertex_groups.new(name=name)
    return vg


def bind_to_armature(garment_obj, armature_obj):
    garment_obj.parent = armature_obj
    garment_obj.matrix_parent_inverse = armature_obj.matrix_world.inverted()
    mod = next((m for m in garment_obj.modifiers if m.type == "ARMATURE"), None)
    if mod is None:
        mod = garment_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = armature_obj


def transfer_weights(garment_obj, body_obj, armature_obj, scene, smooth_iters=2):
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
    bind_to_armature(garment_obj, armature_obj)
    if bpy.context.window and prev_scene is not None:
        bpy.context.window.scene = prev_scene


def blend_vertex_into_group(obj, vi, group_name, blend_alpha):
    """Mix `blend_alpha` (0..1) of `group_name` into vertex `vi`, scaling existing weights by (1-alpha)."""
    blend_alpha = max(0.0, min(1.0, blend_alpha))
    if blend_alpha <= 1e-6:
        return
    vg_target = ensure_vertex_group(obj, group_name)
    v = obj.data.vertices[vi]
    existing = {g.group: g.weight for g in v.groups if g.weight > 1e-6}
    for g_idx in list(existing.keys()):
        obj.vertex_groups[g_idx].remove([vi])
    if blend_alpha >= 0.999:
        vg_target.add([vi], 1.0, "REPLACE")
        return
    new_map = {}
    for g_idx, w in existing.items():
        new_map[g_idx] = w * (1.0 - blend_alpha)
    new_map[vg_target.index] = new_map.get(vg_target.index, 0.0) + blend_alpha
    # Keep top 4 and normalize
    pairs = sorted(new_map.items(), key=lambda kv: kv[1], reverse=True)[:4]
    tot = sum(w for _, w in pairs)
    if tot > 1e-8:
        for g_idx, w in pairs:
            obj.vertex_groups[g_idx].add([vi], w / tot, "REPLACE")


def assign_chain_weights(obj, vert_indices, parent_bone, chain_bones, chain_pts, root_blend=0.0):
    """Assign smooth multi-bone chain weights along polyline `chain_pts` for vertices in `vert_indices`.
    If `root_blend > 0`, root blends smoothly with existing weights instead of hard-replacing."""
    n_bones = len(chain_bones)
    pts = [Vector(p) for p in chain_pts]
    seg_lens = [(pts[i + 1] - pts[i]).length for i in range(n_bones)]
    cum = [0.0]
    for sl in seg_lens:
        cum.append(cum[-1] + sl)
    total_len = max(cum[-1], 1e-6)

    for bn in [parent_bone] + list(chain_bones):
        ensure_vertex_group(obj, bn)

    mw = obj.matrix_world
    for vi in vert_indices:
        p = mw @ obj.data.vertices[vi].co
        # Project p onto chain polyline to compute parameter s in [0, 1]
        best_d2 = 1e9
        best_s = 0.0
        for i in range(n_bones):
            a, b = pts[i], pts[i + 1]
            ab = b - a
            ab2 = ab.length_squared
            t = 0.0 if ab2 < 1e-10 else max(0.0, min(1.0, (p - a).dot(ab) / ab2))
            proj = a + ab * t
            d2 = (p - proj).length_squared
            if d2 < best_d2:
                best_d2 = d2
                best_s = (cum[i] + t * seg_lens[i]) / total_len

        # Map s in [0, 1] smoothly across [parent_bone, bone_0, bone_1, ...]
        # Root (s=0): 75% parent + 25% bone_0; Tip (s=1): 100% last bone
        u = best_s * n_bones
        if u <= 0.35:
            t_r = u / 0.35
            w_list = [(parent_bone, 0.75 * (1.0 - t_r)), (chain_bones[0], 0.25 + 0.75 * t_r)]
        else:
            idx = min(n_bones - 1, int(u))
            frac = u - idx
            if idx < n_bones - 1 and frac > 0.55:
                t_b = (frac - 0.55) / 0.45
                w_list = [(chain_bones[idx], 1.0 - 0.5 * t_b), (chain_bones[idx + 1], 0.5 * t_b)]
            elif idx > 0 and frac < 0.45:
                t_b = (0.45 - frac) / 0.45
                w_list = [(chain_bones[idx], 1.0 - 0.5 * t_b), (chain_bones[idx - 1], 0.5 * t_b)]
            else:
                w_list = [(chain_bones[idx], 1.0)]

        if root_blend > 0.0:
            # Blend dynamically into existing Mixamo weights (used for shirt hem!)
            alpha = root_blend * (best_s ** 0.75)
            v = obj.data.vertices[vi]
            existing = {g.group: g.weight for g in v.groups if g.weight > 1e-6}
            for g_idx in list(existing.keys()):
                obj.vertex_groups[g_idx].remove([vi])
            new_map = {g_idx: w * (1.0 - alpha) for g_idx, w in existing.items()}
            for bn, wb in w_list:
                gi = obj.vertex_groups[bn].index
                new_map[gi] = new_map.get(gi, 0.0) + alpha * wb
            pairs = sorted(new_map.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(w for _, w in pairs)
            for gi, w in pairs:
                obj.vertex_groups[gi].add([vi], w / tot, "REPLACE")
        else:
            v = obj.data.vertices[vi]
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([vi])
            tot = sum(w for _, w in w_list)
            for bn, wb in w_list:
                if wb > 1e-5:
                    obj.vertex_groups[bn].add([vi], wb / tot, "REPLACE")


def simulate_spring_bones_on_action(scene, arm, action_name, dyn_chains, fps=30.0, wind_dir=(0.45, 0.85, 0.12)):
    """Bake realistic cyclic spring-pendulum secondary motion onto `dyn_*` pose bones for a given
    action (`Ходьба` or `Бег`). Runs a 1-cycle warm-up pass so loop seam is completely seamless!"""
    act = bpy.data.actions.get(action_name)
    if act is None:
        return {"action": action_name, "skipped": True}
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = act

    f0 = int(round(act.frame_range[0]))
    f1 = int(round(act.frame_range[1]))
    n_frames = max(1, f1 - f0)
    dt = 1.0 / fps
    w_vec = Vector(wind_dir).normalized()

    # Pre-clear any old keys on dyn_* bones inside this action
    dyn_names = {bn for cfg in dyn_chains.values() for bn in cfg["bones"]}
    for pb in arm.pose.bones:
        if pb.name in dyn_names:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

    # Track per-bone tip world position and velocity across frames
    state = {}
    rest_dirs_local = {}
    bone_lens = {}
    for chain_id, cfg in dyn_chains.items():
        for bn in cfg["bones"]:
            db = arm.data.bones[bn]
            bone_lens[bn] = max((db.tail_local - db.head_local).length, 0.02)
            rest_dirs_local[bn] = Vector((0.0, 1.0, 0.0))  # bone's own +Y points head->tail

    # Two passes: pass 0 warms up velocity for seamless loop; pass 1 writes keyframes
    recorded = {bn: {} for bn in dyn_names}
    max_swing = {cid: 0.0 for cid in dyn_chains}

    for pass_idx in range(2):
        for step in range(n_frames + 1):
            frame = f0 + (step % n_frames) if step < n_frames else f1
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            t_sec = (pass_idx * n_frames + step) * dt
            # Subtle organic breeze gust + run airflow backward (+Y in Blender, since character faces -Y)
            is_run = "бег" in action_name.lower() or "run" in action_name.lower()
            run_drag = Vector((0.0, 1.55 if is_run else 0.55, 0.0))
            gust = w_vec * (0.38 + 0.30 * math.sin(2.0 * math.pi * (step / n_frames) + 0.5))

            for chain_id, cfg in dyn_chains.items():
                stiff = cfg["stiffness"]
                damp = cfg["damping"]
                wind_k = cfg["wind"]
                max_rad = math.radians(cfg["max_deg"])
                # Slight phase asymmetry between L/R ribbons so they flutter organically
                phase_off = 0.8 if chain_id.endswith("_R") else 0.0
                gust_c = Vector((
                    gust.x * (0.85 + 0.35 * math.sin(2.0 * math.pi * (step / n_frames) + phase_off)),
                    gust.y,
                    gust.z,
                ))

                for bi, bn in enumerate(cfg["bones"]):
                    pb = arm.pose.bones[bn]
                    # Compute parent world matrix at current frame (including already-solved parent dyn bone)
                    bpy.context.view_layer.update()
                    head_w = arm.matrix_world @ pb.head
                    # Rest tail world position (if this bone had identity local rotation)
                    pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                    bpy.context.view_layer.update()
                    rest_mat_w = arm.matrix_world @ pb.matrix
                    rest_dir_w = (rest_mat_w.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
                    blen = bone_lens[bn]
                    rest_tip_w = head_w + rest_dir_w * blen

                    if bn not in state:
                        state[bn] = [rest_tip_w.copy(), Vector((0.0, 0.0, 0.0))]

                    tip_pos, tip_vel = state[bn]
                    # Spring pull back toward rest tip + wind/airflow drag + gentle gravity
                    depth_gain = 1.0 + 0.25 * bi
                    force = (rest_tip_w - tip_pos) * stiff + (run_drag + gust_c) * (wind_k * depth_gain)
                    # Add slight downward gravity pull
                    force += Vector((0.0, 0.0, -0.6 * wind_k))
                    tip_vel = (tip_vel + force * dt) * math.exp(-damp * dt)
                    tip_pos = tip_pos + tip_vel * dt

                    # Constrain tip onto sphere of radius `blen` around head_w
                    cur_vec = tip_pos - head_w
                    if cur_vec.length < 1e-6:
                        cur_dir = rest_dir_w
                    else:
                        cur_dir = cur_vec.normalized()

                    # Prevent backward/inward penetration into body:
                    # Ribbon tails: never swing forward past rest Y (keep outside nape)
                    if chain_id.startswith("dyn_band"):
                        if cur_dir.y < rest_dir_w.y - 0.08:
                            cur_dir.y = rest_dir_w.y - 0.08
                            cur_dir.normalize()
                    elif chain_id == "dyn_hem_F":
                        # Never swing backward into thighs; keep front hem slightly forward-clear during run!
                        if cur_dir.y > rest_dir_w.y - 0.02:
                            cur_dir.y = rest_dir_w.y - 0.02
                            cur_dir.normalize()
                    elif chain_id == "dyn_hem_B":
                        if cur_dir.y < rest_dir_w.y - 0.05:
                            cur_dir.y = rest_dir_w.y - 0.05
                            cur_dir.normalize()
                    elif chain_id == "dyn_belt_tail":
                        if cur_dir.y > rest_dir_w.y - 0.02:
                            cur_dir.y = rest_dir_w.y - 0.02
                            cur_dir.normalize()
                    elif chain_id == "dyn_sheath":
                        # Never swing inward (-X) into hip/hem!
                        if cur_dir.x < rest_dir_w.x:
                            cur_dir.x = rest_dir_w.x
                            cur_dir.normalize()

                    # Clamp angular deflection to max_rad
                    ang = rest_dir_w.angle(cur_dir)
                    if ang > max_rad:
                        axis = rest_dir_w.cross(cur_dir)
                        if axis.length > 1e-6:
                            cur_dir = (Quaternion(axis.normalized(), max_rad) @ rest_dir_w).normalized()
                            ang = max_rad

                    tip_pos = head_w + cur_dir * blen
                    state[bn] = [tip_pos, tip_vel]

                    # Compute local bone rotation from rest_dir_w -> cur_dir in rest_mat_w space
                    inv_r = rest_mat_w.to_3x3().inverted()
                    cur_dir_local = (inv_r @ cur_dir).normalized()
                    q_local = Vector((0.0, 1.0, 0.0)).rotation_difference(cur_dir_local)
                    pb.rotation_quaternion = q_local

                    if pass_idx == 1:
                        recorded[bn][frame] = q_local.copy()
                        max_swing[chain_id] = max(max_swing[chain_id], math.degrees(ang))

    # Write keyframes seamlessly (force frame f1 == frame f0 for perfect loop!)
    for bn, frames_map in recorded.items():
        pb = arm.pose.bones[bn]
        q0 = frames_map[f0]
        frames_map[f1] = q0
        for fr in sorted(frames_map.keys()):
            pb.rotation_quaternion = frames_map[fr]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)

    return {
        "action": action_name,
        "frames": [f0, f1],
        "max_swing_deg": {k: round(v, 1) for k, v in max_swing.items()},
    }
