# Headless GPU Cycles batch baker for Byliny botanical foliage & bark assets on Google Colab.
#
# Run inside Colab for a single job folder:
#   /content/blender/blender --background --factory-startup <job_dir>/<SCENE>_colab_ready.blend \
#       --python /content/colab_foliage_bake.py -- <job_dir>/colab_bake_job.json <out_dir>
#
# Bakes:
#   - 1024x1024 foliage atlas Color (RGBA with 48-pass zero-fringe RGB edge bleed!),
#     OpenGL Tangent Normal, and packed ORM (R=sprig AO, G=Roughness, B=0)
#   - 512x512 bark Color, OpenGL Tangent Normal, and packed ORM (R=Cycles canopy+ground AO,
#     G=Roughness, B=0) when `stems_bake_obj` is present.

import json
import os
import sys
import time
import bpy
import bmesh
import numpy as np


def dilate_rgb(rgb, valid_mask, passes=48):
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


def configure_gpu(scene):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    cprefs = bpy.context.preferences.addons['cycles'].preferences
    types = {d[0] for d in cprefs.get_device_types(bpy.context)}
    cprefs.compute_device_type = 'OPTIX' if 'OPTIX' in types else ('CUDA' if 'CUDA' in types else 'NONE')
    cprefs.get_devices()
    enabled = []
    for dev in cprefs.devices:
        use = dev.type in ('OPTIX', 'CUDA')
        dev.use = use
        if use:
            enabled.append(dev.name)
    if not enabled:
        scene.cycles.device = 'CPU'
        return "CPU"
    return f"GPU({cprefs.compute_device_type}:{','.join(enabled)})"


def node_of(mat, bl_idname):
    return next((n for n in mat.node_tree.nodes if n.bl_idname == bl_idname), None)


def bake_socket_emit(scene, obj, img, socket_name, samples):
    """Bake any Principled BSDF input socket via Emission (exact match to bm_mat._bake_pass)."""
    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = node_of(mat, "ShaderNodeBsdfPrincipled")
    out_n = node_of(mat, "ShaderNodeOutputMaterial")
    orig_surf = out_n.inputs["Surface"].links[0].from_socket

    em = nt.nodes.new("ShaderNodeEmission")
    sock = bsdf.inputs[socket_name]
    if sock.links:
        nt.links.new(sock.links[0].from_socket, em.inputs["Color"])
    else:
        dv = sock.default_value
        if isinstance(dv, (int, float)):
            em.inputs["Color"].default_value = (float(dv), float(dv), float(dv), 1.0)
        else:
            em.inputs["Color"].default_value = tuple(dv)
    nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])

    tgt = nt.nodes.new("ShaderNodeTexImage")
    tgt.image = img
    for n in nt.nodes:
        n.select = False
    tgt.select = True
    nt.nodes.active = tgt

    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 4
    try:
        bpy.ops.object.bake(type='EMIT')
    finally:
        nt.links.new(orig_surf, out_n.inputs["Surface"])
        nt.nodes.remove(em)
        nt.nodes.remove(tgt)


def bake_native(scene, obj, img, bake_type, samples):
    mat = obj.data.materials[0]
    nt = mat.node_tree
    tgt = nt.nodes.new("ShaderNodeTexImage")
    tgt.image = img
    for n in nt.nodes:
        n.select = False
    tgt.select = True
    nt.nodes.active = tgt

    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 4
    if bake_type == 'NORMAL':
        scene.render.bake.normal_space = 'TANGENT'
        scene.render.bake.normal_r = 'POS_X'
        scene.render.bake.normal_g = 'POS_Y'
        scene.render.bake.normal_b = 'POS_Z'
    try:
        bpy.ops.object.bake(type=bake_type)
    finally:
        nt.nodes.remove(tgt)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    job_path, out_dir = argv[0], argv[1]
    os.makedirs(out_dir, exist_ok=True)
    job = json.load(open(job_path, encoding="utf-8"))
    t0 = time.time()

    sc = bpy.data.scenes[job["scene"]]
    bpy.context.window.scene = sc
    vl = bpy.context.view_layer
    device_str = configure_gpu(sc)

    leaf_sz = int(job["leaf_size"])
    alpha_cutoff = float(job["alpha_cutoff"])
    r_lo, r_hi = job["leaf_rough"]
    samples = int(job["samples"])
    leaf_prefix = job["leaf_prefix"]

    src_img = bpy.data.images[job["src_image"]]
    sw, sh = src_img.size[0], src_img.size[1]
    spx = np.empty(sw * sh * 4, np.float32)
    src_img.pixels.foreach_get(spx)
    src_alpha = spx.reshape(sh, sw, 4)[..., 3]
    if sw != leaf_sz or sh != leaf_sz:
        ys = np.clip((np.arange(leaf_sz) * (sh / leaf_sz)).astype(np.int32), 0, sh - 1)
        xs = np.clip((np.arange(leaf_sz) * (sw / leaf_sz)).astype(np.int32), 0, sw - 1)
        src_alpha = src_alpha[ys][:, xs]
    opaque = src_alpha >= alpha_cutoff
    firm = src_alpha >= 0.55

    # 1) Bake 1024x1024 foliage atlas maps on `_FM_leaf_bake_plane`
    plane = bpy.data.objects[job["leaf_plane"]]
    if plane.name not in sc.collection.objects:
        sc.collection.objects.link(plane)
    for o in sc.objects:
        o.hide_render = (o is not plane)
    for o in vl.objects:
        o.select_set(False)
    plane.hide_viewport = False
    plane.select_set(True)
    vl.objects.active = plane

    c_img = bpy.data.images.new("_cb_leaf_col", leaf_sz, leaf_sz, alpha=False)
    c_img.colorspace_settings.is_data = False
    bake_socket_emit(sc, plane, c_img, "Base Color", samples)

    r_img = bpy.data.images.new("_cb_leaf_rgh", leaf_sz, leaf_sz, alpha=False)
    r_img.colorspace_settings.is_data = True
    bake_socket_emit(sc, plane, r_img, "Roughness", max(4, samples // 2))

    o_img = bpy.data.images.new("_cb_leaf_occ", leaf_sz, leaf_sz, alpha=False)
    o_img.colorspace_settings.is_data = True
    bake_socket_emit(sc, plane, o_img, "Emission Color", max(4, samples // 2))

    n_img = bpy.data.images.new("_cb_leaf_nrm", leaf_sz, leaf_sz, alpha=False)
    n_img.colorspace_settings.is_data = True
    bake_native(sc, plane, n_img, 'NORMAL', max(4, samples // 2))

    # Color RGBA + 48-pass zero-fringe RGB edge bleed
    c_px = np.empty(leaf_sz * leaf_sz * 4, np.float32)
    c_img.pixels.foreach_get(c_px)
    c_rgb = c_px.reshape(leaf_sz, leaf_sz, 4)[..., :3]
    c_bled = dilate_rgb(c_rgb, firm, passes=48)
    c_final = np.where(opaque[..., None], c_rgb, c_bled)
    c_rgba = np.concatenate([np.clip(c_final, 0.0, 1.0), src_alpha[..., None]], axis=-1)
    p_lcol = os.path.join(out_dir, f"{leaf_prefix}_color.png")
    out_col = bpy.data.images.new(f"{leaf_prefix}_color", leaf_sz, leaf_sz, alpha=True)
    out_col.colorspace_settings.is_data = False
    out_col.pixels.foreach_set(c_rgba.ravel())
    out_col.filepath_raw, out_col.file_format = p_lcol, 'PNG'
    out_col.save()

    # Tangent Normal + 24-pass edge bleed + unit renormalization
    n_px = np.empty(leaf_sz * leaf_sz * 4, np.float32)
    n_img.pixels.foreach_get(n_px)
    n_rgb = n_px.reshape(leaf_sz, leaf_sz, 4)[..., :3]
    n_bled = dilate_rgb(n_rgb, firm, passes=24)
    n_final = np.where(opaque[..., None], n_rgb, n_bled)
    nv = n_final * 2.0 - 1.0
    nlen = np.linalg.norm(nv, axis=-1, keepdims=True)
    nv = np.where(nlen > 1e-4, nv / np.maximum(nlen, 1e-4), np.array([0.0, 0.0, 1.0], np.float32))
    n_rgba = np.ones((leaf_sz, leaf_sz, 4), np.float32)
    n_rgba[..., :3] = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    p_lnrm = os.path.join(out_dir, f"{leaf_prefix}_normal.png")
    out_nrm = bpy.data.images.new(f"{leaf_prefix}_normal", leaf_sz, leaf_sz, alpha=False)
    out_nrm.colorspace_settings.is_data = True
    out_nrm.pixels.foreach_set(n_rgba.ravel())
    out_nrm.filepath_raw, out_nrm.file_format = p_lnrm, 'PNG'
    out_nrm.save()

    # ORM (R=sprig AO, G=Roughness, B=0) + 24-pass edge bleed
    r_px = np.empty(leaf_sz * leaf_sz * 4, np.float32)
    r_img.pixels.foreach_get(r_px)
    r_val = np.clip(r_px.reshape(leaf_sz, leaf_sz, 4)[..., 0], r_lo, 0.90)
    o_px = np.empty(leaf_sz * leaf_sz * 4, np.float32)
    o_img.pixels.foreach_get(o_px)
    o_val = np.clip(o_px.reshape(leaf_sz, leaf_sz, 4)[..., 0], 0.72, 1.0)
    orm_rgb = np.stack([o_val, r_val, np.zeros_like(r_val)], axis=-1)
    orm_bled = dilate_rgb(orm_rgb, firm, passes=24)
    orm_final = np.where(opaque[..., None], orm_rgb, orm_bled)
    orm_final[..., 2] = 0.0
    orm_rgba = np.ones((leaf_sz, leaf_sz, 4), np.float32)
    orm_rgba[..., :3] = np.clip(orm_final, 0.0, 1.0)
    p_lorm = os.path.join(out_dir, f"{leaf_prefix}_orm.png")
    out_orm = bpy.data.images.new(f"{leaf_prefix}_orm", leaf_sz, leaf_sz, alpha=False)
    out_orm.colorspace_settings.is_data = True
    out_orm.pixels.foreach_set(orm_rgba.ravel())
    out_orm.filepath_raw, out_orm.file_format = p_lorm, 'PNG'
    out_orm.save()

    bark_stats = None
    if job.get("stems_bake_obj") and job.get("bark_prefix"):
        bsz = int(job["bark_size"])
        bark_prefix = job["bark_prefix"]
        stems = bpy.data.objects[job["stems_bake_obj"]]
        foliage = bpy.data.objects[job["foliage_obj"]]

        # Ground plane for root-cluster contact AO
        pm = bpy.data.meshes.new("_cb_ao_floor")
        bm_f = bmesh.new()
        bmesh.ops.create_grid(bm_f, x_segments=1, y_segments=1, size=20.0)
        for v in bm_f.verts:
            v.co.z = -0.004
        bm_f.to_mesh(pm)
        bm_f.free()
        g_plane = bpy.data.objects.new("_cb_ao_floor", pm)
        sc.collection.objects.link(g_plane)

        for o in sc.objects:
            o.hide_render = True
        stems.hide_viewport = False
        stems.hide_render = False
        foliage.hide_render = False
        g_plane.hide_render = False

        for o in vl.objects:
            o.select_set(False)
        stems.select_set(True)
        vl.objects.active = stems
        stems.data.uv_layers["bake"].active = True

        bc = bpy.data.images.new(f"{bark_prefix}_color", bsz, bsz, alpha=False)
        bc.colorspace_settings.is_data = False
        bake_socket_emit(sc, stems, bc, "Base Color", samples)
        p_bcol = os.path.join(out_dir, f"{bark_prefix}_color.png")
        bc.filepath_raw, bc.file_format = p_bcol, 'PNG'
        bc.save()

        br = bpy.data.images.new("_cb_bark_rgh", bsz, bsz, alpha=False)
        br.colorspace_settings.is_data = True
        bake_socket_emit(sc, stems, br, "Roughness", max(4, samples // 2))

        bn = bpy.data.images.new(f"{bark_prefix}_normal", bsz, bsz, alpha=False)
        bn.colorspace_settings.is_data = True
        bake_native(sc, stems, bn, 'NORMAL', max(4, samples // 2))
        p_bnrm = os.path.join(out_dir, f"{bark_prefix}_normal.png")
        bn.filepath_raw, bn.file_format = p_bnrm, 'PNG'
        bn.save()

        w_ao = bpy.data.worlds.new("_cb_ao_world")
        w_ao.use_nodes = True
        bg = next((n for n in w_ao.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"), None)
        if bg:
            bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            bg.inputs["Strength"].default_value = 1.0
        w_ao.light_settings.distance = float(job.get("ao_dist", 0.55))
        sc.world = w_ao
        ba = bpy.data.images.new("_cb_bark_ao", bsz, bsz, alpha=False)
        ba.colorspace_settings.is_data = True
        bake_native(sc, stems, ba, 'AO', int(job.get("ao_samples", 16)))

        br_px = np.empty(bsz * bsz * 4, np.float32)
        br.pixels.foreach_get(br_px)
        r_arr = np.clip(br_px.reshape(-1, 4)[:, 0], 0.78, 0.94)
        ba_px = np.empty(bsz * bsz * 4, np.float32)
        ba.pixels.foreach_get(ba_px)
        floor_ao = float(job.get("bark_ao_floor", 0.66))
        a_arr = np.clip(floor_ao + (1.0 - floor_ao) * np.clip(ba_px.reshape(-1, 4)[:, 0], 0.0, 1.0), 0.0, 1.0)
        borm = np.ones((bsz * bsz, 4), np.float32)
        borm[:, 0] = a_arr
        borm[:, 1] = r_arr
        borm[:, 2] = 0.0
        bo = bpy.data.images.new(f"{bark_prefix}_orm", bsz, bsz, alpha=False)
        bo.colorspace_settings.is_data = True
        bo.pixels.foreach_set(borm.ravel())
        p_borm = os.path.join(out_dir, f"{bark_prefix}_orm.png")
        bo.filepath_raw, bo.file_format = p_borm, 'PNG'
        bo.save()
        bark_stats = {"size": bsz, "ao_mean": round(float(a_arr.mean()), 3), "rough_mean": round(float(r_arr.mean()), 3)}

    nv_op = nv[opaque]
    tilt = np.degrees(np.arccos(np.clip(nv_op[:, 2], -1.0, 1.0)))
    res = {
        "asset_id": job["asset_id"],
        "device": device_str,
        "elapsed_s": round(time.time() - t0, 2),
        "leaf": {
            "size": leaf_sz,
            "rough_mean": round(float(r_val[opaque].mean()), 3),
            "ao_mean": round(float(o_val[opaque].mean()), 3),
            "normal_mean_tilt_deg": round(float(tilt.mean()), 2),
        },
        "bark": bark_stats,
    }
    with open(os.path.join(out_dir, "bake_result.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    print("COLAB_BAKE_DONE", json.dumps(res))


if __name__ == "__main__":
    main()
