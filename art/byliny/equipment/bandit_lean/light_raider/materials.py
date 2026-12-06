"""Multi-layer weathered Slavic PBR node materials for the modular Light Raider outfit
(bandit_lean_light_raider) in "За Калиновым мостом" (Round 2 overhaul).

Uses dedicated weathered medieval Slavic seamless base textures from
`art/byliny/materials/fairytale_rus` (fairytale_leather_worn, fairytale_linen_homespun,
fairytale_wool_homespun, fairytale_rope, fairytale_log) plus Wood033 & Metal025, with low
tint_strength (`preserve_color=True`) and rich garment-specific procedural wear:
- shoulder/chest rubbed leather scuffs, deep oil stains, and cracked hide bump;
- hand-sewn pale-linen border stitches & needle grooves on leather patches;
- organic drapery fold shadows and broken high-frequency hem mud splatters on linen shirt;
- dusty front-knee/thigh wear, bloused knee-gather creases, and muddy cuffs on portki;
- forehead sweat/crease folds on weathered linen headband;
- high-contrast overlapping spiral onuchi ledges with ankle road grime;
- bold 45-degree diagonal woven linden-bark bast basketweave with muddy soles on lapti;
- burnished hammered forged iron hardware.
"""
import math
import os
import bpy

STYLE_LIB = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus"
TEX_LIB = r"c:\projects\kuznya-mirov\art\transport\textures"

BAKE = {
    "size": 1024,
    "samples": 16,
    "normal": True,
    "ao": True,
    "ao_samples": 16,
    "ao_dist": 0.45,
    "ao_floor_z": 0.0,
    "groups": "auto",
    "min_px_per_m": 300,
    "max_sets": 2,
    "backface_culling": True,
    "draft": False,
    "device": "CPU",
}


def _bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")


def _n_math(nt, op, a, b=0.0, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
        if isinstance(val, (int, float)):
            sock.default_value = float(val)
        else:
            nt.links.new(val, sock)
    return n.outputs[0]


def _n_remap(nt, val, f0, f1, t0, t1, clamp=True):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = clamp
    nt.links.new(val, n.inputs["Value"])
    n.inputs["From Min"].default_value = float(f0)
    n.inputs["From Max"].default_value = float(f1)
    n.inputs["To Min"].default_value = float(t0)
    n.inputs["To Max"].default_value = float(t1)
    return n.outputs["Result"]


def _n_mix_rgba(nt, blend, fac, a, b, clamp_result=False):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    n.clamp_factor = True
    n.clamp_result = clamp_result
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, n.inputs[0])
    for sock, val in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(val, tuple):
            sock.default_value = val
        else:
            nt.links.new(val, sock)
    return n.outputs[2]


def _insert_color_mod(m, mod_fn):
    """Intercept bsdf.inputs['Base Color'] and pass it through mod_fn(nt, cur_col_sock) -> new_sock."""
    nt = m.node_tree
    bsdf = _bsdf_of(m)
    inp = bsdf.inputs["Base Color"]
    cur = inp.links[0].from_socket if inp.links else tuple(inp.default_value)
    new_sock = mod_fn(nt, cur)
    nt.links.new(new_sock, inp)


def _insert_rough_add(m, delta_sock):
    """Add a procedural roughness offset before bsdf.inputs['Roughness'], clamped to [0.04, 0.99]."""
    nt = m.node_tree
    bsdf = _bsdf_of(m)
    inp = bsdf.inputs["Roughness"]
    cur = inp.links[0].from_socket if inp.links else float(inp.default_value)
    added = _n_math(nt, "ADD", cur, delta_sock, clamp=True)
    clamped = _n_remap(nt, added, 0.0, 1.0, 0.04, 0.99, clamp=True)
    nt.links.new(clamped, inp)


def _chain_bump(m, height_sock, strength, distance):
    """Chain an additional ShaderNodeBump onto bsdf.inputs['Normal']."""
    nt = m.node_tree
    bsdf = _bsdf_of(m)
    inp = bsdf.inputs["Normal"]
    prev_nrm = inp.links[0].from_socket if inp.links else None
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = float(strength)
    bp.inputs["Distance"].default_value = float(distance)
    nt.links.new(height_sock, bp.inputs["Height"])
    if prev_nrm is not None:
        nt.links.new(prev_nrm, bp.inputs["Normal"])
    nt.links.new(bp.outputs["Normal"], inp)


def _uv_grain(nt):
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "grain"
    return uv.outputs["UV"]


def _add_hair_strands(m):
    """High-contrast fibrous outlaw hair strands along lock V, oily dark roots (V=0), dusty tips (V=1)."""
    nt = m.node_tree
    L = nt.links.new
    uv_s = _uv_grain(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep.inputs["Vector"])

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (28.0, 2.2, 1.0)
    L(uv_s, mp.inputs["Vector"])

    nz_strand = nt.nodes.new("ShaderNodeTexNoise")
    nz_strand.inputs["Scale"].default_value = 2.6
    nz_strand.inputs["Detail"].default_value = 8.0
    nz_strand.inputs["Roughness"].default_value = 0.68
    L(mp.outputs["Vector"], nz_strand.inputs["Vector"])

    nz_fine = nt.nodes.new("ShaderNodeTexNoise")
    nz_fine.inputs["Scale"].default_value = 9.0
    nz_fine.inputs["Detail"].default_value = 6.0
    nz_fine.inputs["Roughness"].default_value = 0.72
    L(mp.outputs["Vector"], nz_fine.inputs["Vector"])

    strand_h = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", nz_strand.outputs["Fac"], 0.65),
        _n_math(nt, "MULTIPLY", nz_fine.outputs["Fac"], 0.35),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        strand_mul = _n_remap(nt_, strand_h, 0.20, 0.78, 0.58, 1.28)
        c = _n_mix_rgba(nt_, "MULTIPLY", 1.0, cur, strand_mul)
        root_mul = _n_remap(nt_, sep.outputs["Y"], 0.0, 0.38, 0.60, 1.0)
        c = _n_mix_rgba(nt_, "MULTIPLY", 1.0, c, root_mul)
        tip_fac = _n_remap(nt_, sep.outputs["Y"], 0.55, 1.0, 0.0, 0.28)
        c = _n_mix_rgba(nt_, "MIX", tip_fac, c, (*hex_linear("#554537"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _chain_bump(m, strand_h, strength=0.60, distance=0.005)


def _add_headband_wear(m):
    """Weathered dusty linen headband with forehead sweat darkening, horizontal fold creases, and fray."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    uv_s = _uv_grain(nt)
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep_uv.inputs["Vector"])

    # Horizontal cloth folds across headband width (V) modulated by irregular noise along U
    nz_u = nt.nodes.new("ShaderNodeTexNoise")
    nz_u.inputs["Scale"].default_value = 6.5
    nz_u.inputs["Detail"].default_value = 5.0
    L(geo.outputs["Position"], nz_u.inputs["Vector"])

    fold_wave = _n_math(
        nt,
        "SINE",
        _n_math(
            nt,
            "ADD",
            _n_math(nt, "MULTIPLY", sep_uv.outputs["Y"], 4.0 * math.pi),
            _n_math(nt, "MULTIPLY", nz_u.outputs["Fac"], 2.4),
        ),
    )
    fold_h = _n_remap(nt, fold_wave, -1.0, 1.0, 0.0, 1.0)

    # Sweat/grime band along bottom edge (V < 0.30) and faded dusty crown along upper fold
    sweat_fac = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, sep_uv.outputs["Y"], 0.0, 0.34, 0.45, 0.0),
        _n_remap(nt, nz_u.outputs["Fac"], 0.25, 0.78, 0.45, 1.0),
        clamp=True,
    )
    dust_fac = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, fold_h, 0.58, 1.0, 0.0, 0.22),
        _n_remap(nt, nz_u.outputs["Fac"], 0.30, 0.75, 0.35, 1.0),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        crease_fac = _n_remap(nt_, fold_h, 0.0, 0.42, 0.46, 0.0)
        c = _n_mix_rgba(nt_, "MIX", crease_fac, cur, (*hex_linear("#1E201D"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", sweat_fac, c, (*hex_linear("#1A1B18"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", dust_fac, c, (*hex_linear("#60625C"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _chain_bump(m, fold_h, strength=0.52, distance=0.005)


def _add_shirt_drapery_and_mud(m):
    """Bold linen drapery fold creases, waist-belt shadow, coarse weave slub, and splattered hem mud."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_p.inputs["Vector"])
    uv_s = _uv_grain(nt)

    # 1. Vertical gather folds radiating around waist + skirt pleats
    mp_v = nt.nodes.new("ShaderNodeMapping")
    mp_v.inputs["Scale"].default_value = (10.0, 10.0, 1.8)
    L(geo.outputs["Position"], mp_v.inputs["Vector"])
    nz_v = nt.nodes.new("ShaderNodeTexNoise")
    nz_v.inputs["Scale"].default_value = 1.7
    nz_v.inputs["Detail"].default_value = 4.5
    nz_v.inputs["Roughness"].default_value = 0.48
    nz_v.inputs["Distortion"].default_value = 0.55
    L(mp_v.outputs["Vector"], nz_v.inputs["Vector"])

    # 2. Sleeve bend & cuff creases (stretched along X on arms)
    mp_sl = nt.nodes.new("ShaderNodeMapping")
    mp_sl.inputs["Scale"].default_value = (4.5, 2.2, 2.2)
    L(geo.outputs["Position"], mp_sl.inputs["Vector"])
    nz_sl = nt.nodes.new("ShaderNodeTexNoise")
    nz_sl.inputs["Scale"].default_value = 2.2
    nz_sl.inputs["Detail"].default_value = 4.0
    nz_sl.inputs["Roughness"].default_value = 0.50
    nz_sl.inputs["Distortion"].default_value = 0.60
    L(mp_sl.outputs["Vector"], nz_sl.inputs["Vector"])

    abs_x = _n_math(nt, "ABSOLUTE", sep_p.outputs["X"])
    arm_mask = _n_remap(nt, abs_x, 0.20, 0.28, 0.0, 1.0)
    torso_mask = _n_math(nt, "SUBTRACT", 1.0, arm_mask)

    fold_h = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", nz_v.outputs["Fac"], torso_mask),
        _n_math(nt, "MULTIPLY", nz_sl.outputs["Fac"], arm_mask),
        clamp=True,
    )

    # 3. High-frequency irregular mud tide-marks & splatters along tattered lower hem (Z = 0.695..0.845)
    nz_tide = nt.nodes.new("ShaderNodeTexNoise")
    nz_tide.inputs["Scale"].default_value = 6.5
    nz_tide.inputs["Detail"].default_value = 6.0
    nz_tide.inputs["Roughness"].default_value = 0.65
    nz_tide.inputs["Distortion"].default_value = 0.45
    L(geo.outputs["Position"], nz_tide.inputs["Vector"])

    nz_splat = nt.nodes.new("ShaderNodeTexNoise")
    nz_splat.inputs["Scale"].default_value = 15.0
    nz_splat.inputs["Detail"].default_value = 8.0
    nz_splat.inputs["Roughness"].default_value = 0.72
    L(geo.outputs["Position"], nz_splat.inputs["Vector"])

    # Distort height cutoff by tide noise so grime creeps up irregularly like real dried mud!
    z_jittered = _n_math(
        nt,
        "ADD",
        sep_p.outputs["Z"],
        _n_remap(nt, nz_tide.outputs["Fac"], 0.22, 0.78, -0.055, 0.055),
    )
    hem_band = _n_remap(nt, z_jittered, 0.695, 0.845, 1.0, 0.0)
    hem_mud = _n_math(
        nt,
        "MULTIPLY",
        hem_band,
        _n_remap(nt, nz_splat.outputs["Fac"], 0.26, 0.72, 0.35, 1.0),
        clamp=True,
    )
    hem_mud_fac = _n_math(nt, "MULTIPLY", hem_mud, 0.78, clamp=True)

    # Dark wet/caked grime right on the ragged bottom rim (Z < 0.735)
    rim_grime = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, z_jittered, 0.692, 0.738, 0.58, 0.0),
        _n_remap(nt, nz_splat.outputs["Fac"], 0.30, 0.75, 0.40, 1.0),
        clamp=True,
    )

    # Warm contact shadow tucked directly under waist belt (Z = 0.895..0.955)
    belt_dist = _n_math(nt, "ABSOLUTE", _n_math(nt, "SUBTRACT", sep_p.outputs["Z"], 0.935))
    belt_sh = _n_math(nt, "MULTIPLY", _n_remap(nt, belt_dist, 0.008, 0.060, 0.42, 0.0), torso_mask, clamp=True)

    # Coarse hand-loomed yarn slub bump
    wv_u = nt.nodes.new("ShaderNodeTexWave")
    wv_u.wave_type = "BANDS"
    wv_u.bands_direction = "X"
    wv_u.inputs["Scale"].default_value = 26.0
    wv_u.inputs["Distortion"].default_value = 1.6
    wv_u.inputs["Detail"].default_value = 2.0
    L(uv_s, wv_u.inputs["Vector"])

    wv_v = nt.nodes.new("ShaderNodeTexWave")
    wv_v.wave_type = "BANDS"
    wv_v.bands_direction = "Y"
    wv_v.inputs["Scale"].default_value = 26.0
    wv_v.inputs["Distortion"].default_value = 1.6
    wv_v.inputs["Detail"].default_value = 2.0
    L(uv_s, wv_v.inputs["Vector"])
    slub_h = _n_math(nt, "MULTIPLY", wv_u.outputs["Fac"], wv_v.outputs["Fac"], clamp=True)

    def _color_mod(nt_, cur):
        # Deep warm-brown drapery fold shadows + subtle sunlit crest lift
        crease_fac = _n_remap(nt_, fold_h, 0.24, 0.58, 0.46, 0.0)
        c = _n_mix_rgba(nt_, "MIX", crease_fac, cur, (*hex_linear("#655542"), 1.0))
        crest_mul = _n_remap(nt_, fold_h, 0.56, 0.84, 1.0, 1.12)
        c = _n_mix_rgba(nt_, "MULTIPLY", 1.0, c, crest_mul)
        # Under-belt shadow
        c = _n_mix_rgba(nt_, "MIX", belt_sh, c, (*hex_linear("#4B3F31"), 1.0))
        # Mud & road-dust tide marks on lower hem
        c = _n_mix_rgba(nt_, "MIX", hem_mud_fac, c, (*hex_linear("#4D3E2D"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", rim_grime, c, (*hex_linear("#33271B"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _insert_rough_add(m, _n_math(nt, "MULTIPLY", hem_mud_fac, 0.08))
    _chain_bump(m, fold_h, strength=0.62, distance=0.012)
    _chain_bump(m, slub_h, strength=0.20, distance=0.003)


def _add_leather_vest_wear(m):
    """Rubbed tan/ochre shoulder & chest-edge scuffs, deep oil stains, belt-line wear, and hide cracks."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_p.inputs["Vector"])
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_n.inputs["Vector"])

    nz_mottle = nt.nodes.new("ShaderNodeTexNoise")
    nz_mottle.inputs["Scale"].default_value = 5.2
    nz_mottle.inputs["Detail"].default_value = 7.0
    nz_mottle.inputs["Roughness"].default_value = 0.65
    nz_mottle.inputs["Distortion"].default_value = 0.75
    L(geo.outputs["Position"], nz_mottle.inputs["Vector"])

    nz_scuff = nt.nodes.new("ShaderNodeTexNoise")
    nz_scuff.inputs["Scale"].default_value = 16.0
    nz_scuff.inputs["Detail"].default_value = 8.0
    nz_scuff.inputs["Roughness"].default_value = 0.75
    nz_scuff.inputs["Distortion"].default_value = 0.35
    L(geo.outputs["Position"], nz_scuff.inputs["Vector"])

    # 1. Rubbed lighter tan/ochre wear across shoulders (Z > 1.30 + upward normal)
    sh_z = _n_remap(nt, sep_p.outputs["Z"], 1.28, 1.44, 0.0, 1.0)
    sh_up = _n_remap(nt, sep_n.outputs["Z"], 0.15, 0.75, 0.25, 1.0)
    sh_wear = _n_math(
        nt,
        "MULTIPLY",
        _n_math(nt, "MULTIPLY", sh_z, sh_up),
        _n_remap(nt, nz_mottle.outputs["Fac"], 0.30, 0.74, 0.25, 1.0),
        clamp=True,
    )

    # 2. Chest lacing edge wear (front |X| < 0.065, Y < 0) + armhole rims (|X| > 0.16, Z > 1.15)
    abs_x = _n_math(nt, "ABSOLUTE", sep_p.outputs["X"])
    front_m = _n_remap(nt, sep_p.outputs["Y"], 0.02, -0.06, 0.0, 1.0)
    lace_band = _n_math(nt, "MULTIPLY", _n_remap(nt, abs_x, 0.015, 0.075, 1.0, 0.0), front_m)
    arm_band = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, abs_x, 0.155, 0.205, 0.0, 1.0),
        _n_remap(nt, sep_p.outputs["Z"], 1.12, 1.34, 0.0, 1.0),
    )
    edge_zone = _n_math(nt, "MAXIMUM", lace_band, arm_band, clamp=True)
    edge_scuff = _n_math(
        nt,
        "MULTIPLY",
        edge_zone,
        _n_remap(nt, nz_scuff.outputs["Fac"], 0.32, 0.72, 0.20, 1.0),
        clamp=True,
    )

    # 3. Organic scattered rubbed patches & scratches across torso/back
    body_scuff = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, nz_mottle.outputs["Fac"], 0.54, 0.80, 0.0, 1.0),
        _n_remap(nt, nz_scuff.outputs["Fac"], 0.36, 0.74, 0.20, 1.0),
        clamp=True,
    )
    total_scuff = _n_math(
        nt,
        "MAXIMUM",
        _n_math(nt, "MULTIPLY", sh_wear, 0.46),
        _n_math(
            nt,
            "MAXIMUM",
            _n_math(nt, "MULTIPLY", edge_scuff, 0.40),
            _n_math(nt, "MULTIPLY", body_scuff, 0.30),
        ),
        clamp=True,
    )

    # 4. Dark oil stains & lower waist grime (near belt Z = 0.94..1.02)
    oil_stain = _n_remap(nt, nz_mottle.outputs["Fac"], 0.18, 0.42, 0.42, 0.0)
    waist_grime = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, sep_p.outputs["Z"], 0.94, 1.03, 0.45, 0.0),
        _n_remap(nt, nz_scuff.outputs["Fac"], 0.25, 0.75, 0.45, 1.0),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        c = _n_mix_rgba(nt_, "MIX", oil_stain, cur, (*hex_linear("#1E140D"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", waist_grime, c, (*hex_linear("#1A110A"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", total_scuff, c, (*hex_linear("#8D6B4A"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    # Rubbed scuffs are drier/matte; dark oil stains slightly sleeker/oiled
    r_delta = _n_math(
        nt,
        "SUBTRACT",
        _n_math(nt, "MULTIPLY", total_scuff, 0.14),
        _n_math(nt, "MULTIPLY", oil_stain, 0.10),
    )
    _insert_rough_add(m, r_delta)
    _chain_bump(m, nz_scuff.outputs["Fac"], strength=0.42, distance=0.005)


def _add_leather_patch_stitching(m):
    """Hand-sewn pale-linen border stitches, recessed dark needle groove, and warm worn center on patches."""
    nt = m.node_tree
    L = nt.links.new
    uv_s = _uv_grain(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep.inputs["Vector"])
    u_s, v_s = sep.outputs["X"], sep.outputs["Y"]

    # Distance from nearest UV edge (patch UV spans [0, 1] x [0, 1])
    du = _n_math(nt, "MINIMUM", u_s, _n_math(nt, "SUBTRACT", 1.0, u_s))
    dv = _n_math(nt, "MINIMUM", v_s, _n_math(nt, "SUBTRACT", 1.0, v_s))
    edge_d = _n_math(nt, "MINIMUM", du, dv)

    # Recessed dark shadow bevel right along the cut border (edge_d < 0.04)
    cut_edge = _n_remap(nt, edge_d, 0.0, 0.045, 0.72, 0.0)

    # Dark needle groove band centered around edge_d = 0.085
    groove_d = _n_math(nt, "ABSOLUTE", _n_math(nt, "SUBTRACT", edge_d, 0.085))
    groove_mask = _n_remap(nt, groove_d, 0.0, 0.032, 0.55, 0.0)

    # Crisp pale-linen stitch dashes perpendicular to the border (running along u on top/bot, v on left/right)
    # Use sin(u * 14 * pi) for top/bot edges (dv < du) and sin(v * 14 * pi) for left/right edges (du <= dv)
    is_tb = _n_remap(nt, _n_math(nt, "SUBTRACT", du, dv), -0.01, 0.01, 0.0, 1.0)
    dash_u = _n_remap(nt, _n_math(nt, "SINE", _n_math(nt, "MULTIPLY", u_s, 14.0 * math.pi)), 0.15, 0.45, 0.0, 1.0)
    dash_v = _n_remap(nt, _n_math(nt, "SINE", _n_math(nt, "MULTIPLY", v_s, 14.0 * math.pi)), 0.15, 0.45, 0.0, 1.0)
    dash = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", dash_u, is_tb),
        _n_math(nt, "MULTIPLY", dash_v, _n_math(nt, "SUBTRACT", 1.0, is_tb)),
        clamp=True,
    )
    stitch_band = _n_remap(nt, groove_d, 0.0, 0.026, 1.0, 0.0)
    stitch_mask = _n_math(nt, "MULTIPLY", dash, stitch_band, clamp=True)

    # Slight rubbed lighter wear in the middle of the patch
    center_wear = _n_remap(nt, edge_d, 0.16, 0.42, 0.0, 0.24)

    def _color_mod(nt_, cur):
        c = _n_mix_rgba(nt_, "MIX", center_wear, cur, (*hex_linear("#8D6A4A"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", cut_edge, c, (*hex_linear("#1A110A"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", groove_mask, c, (*hex_linear("#1E140C"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", stitch_mask, c, (*hex_linear("#CFC3AA"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    # Bump: recessed edge & groove, raised linen stitches!
    h_stitch = _n_math(
        nt,
        "ADD",
        _n_math(nt, "SUBTRACT", 0.5, _n_math(nt, "MULTIPLY", groove_mask, 0.35)),
        _n_math(nt, "MULTIPLY", stitch_mask, 0.55),
        clamp=True,
    )
    _chain_bump(m, h_stitch, strength=0.68, distance=0.0055)


def _add_leather_gear_wear(m):
    """Burnished tan strap scuffs, worn creases, and oil-darkened recesses on belt, pouch, sheath, wraps."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    uv_s = _uv_grain(nt)
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep_uv.inputs["Vector"])

    nz_m = nt.nodes.new("ShaderNodeTexNoise")
    nz_m.inputs["Scale"].default_value = 9.0
    nz_m.inputs["Detail"].default_value = 7.0
    nz_m.inputs["Roughness"].default_value = 0.66
    nz_m.inputs["Distortion"].default_value = 0.55
    L(geo.outputs["Position"], nz_m.inputs["Vector"])

    nz_s = nt.nodes.new("ShaderNodeTexNoise")
    nz_s.inputs["Scale"].default_value = 22.0
    nz_s.inputs["Detail"].default_value = 8.0
    nz_s.inputs["Roughness"].default_value = 0.74
    L(geo.outputs["Position"], nz_s.inputs["Vector"])

    # Strap/wrap edge rubbing along V edges (fract(v) near 0 or 1)
    vf = _n_math(nt, "FRACT", sep_uv.outputs["Y"])
    v_edge_d = _n_math(nt, "MINIMUM", vf, _n_math(nt, "SUBTRACT", 1.0, vf))
    v_edge_scuff = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, v_edge_d, 0.0, 0.16, 0.52, 0.0),
        _n_remap(nt, nz_s.outputs["Fac"], 0.30, 0.74, 0.30, 1.0),
        clamp=True,
    )
    mottle_scuff = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, nz_m.outputs["Fac"], 0.50, 0.78, 0.0, 0.44),
        _n_remap(nt, nz_s.outputs["Fac"], 0.32, 0.74, 0.25, 1.0),
        clamp=True,
    )
    scuff_tot = _n_math(nt, "MAXIMUM", v_edge_scuff, mottle_scuff, clamp=True)
    dark_oil = _n_remap(nt, nz_m.outputs["Fac"], 0.18, 0.42, 0.40, 0.0)

    def _color_mod(nt_, cur):
        c = _n_mix_rgba(nt_, "MIX", dark_oil, cur, (*hex_linear("#18100A"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", scuff_tot, c, (*hex_linear("#826143"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    r_delta = _n_math(
        nt,
        "SUBTRACT",
        _n_math(nt, "MULTIPLY", scuff_tot, 0.08),
        _n_math(nt, "MULTIPLY", dark_oil, 0.10),
    )
    _insert_rough_add(m, r_delta)
    _chain_bump(m, nz_s.outputs["Fac"], strength=0.38, distance=0.0045)


def _add_portki_wear_and_folds(m):
    """Break up flat grey tubes: dusty front knees/thighs, deep bloused knee gathers, crotch AO, muddy cuffs."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_p.inputs["Vector"])
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep_n.inputs["Vector"])

    # 1. Organic vertical leg hang + bunched horizontal knee gather folds
    mp_v = nt.nodes.new("ShaderNodeMapping")
    mp_v.inputs["Scale"].default_value = (8.5, 8.5, 1.7)
    L(geo.outputs["Position"], mp_v.inputs["Vector"])
    nz_v = nt.nodes.new("ShaderNodeTexNoise")
    nz_v.inputs["Scale"].default_value = 1.8
    nz_v.inputs["Detail"].default_value = 4.5
    nz_v.inputs["Roughness"].default_value = 0.50
    nz_v.inputs["Distortion"].default_value = 0.50
    L(mp_v.outputs["Vector"], nz_v.inputs["Vector"])

    mp_kn = nt.nodes.new("ShaderNodeMapping")
    mp_kn.inputs["Scale"].default_value = (2.6, 2.6, 8.5)
    L(geo.outputs["Position"], mp_kn.inputs["Vector"])
    nz_kn = nt.nodes.new("ShaderNodeTexNoise")
    nz_kn.inputs["Scale"].default_value = 2.0
    nz_kn.inputs["Detail"].default_value = 4.0
    nz_kn.inputs["Roughness"].default_value = 0.48
    nz_kn.inputs["Distortion"].default_value = 0.55
    L(mp_kn.outputs["Vector"], nz_kn.inputs["Vector"])

    knee_gather_zone = _n_remap(nt, sep_p.outputs["Z"], 0.40, 0.54, 1.0, 0.22)
    fold_h = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", nz_v.outputs["Fac"], 0.55),
        _n_math(nt, "MULTIPLY", nz_kn.outputs["Fac"], _n_math(nt, "MULTIPLY", knee_gather_zone, 0.58)),
        clamp=True,
    )

    # 2. Dusty/scuffed lighter-taupe wear on front knees & thighs (Z = 0.47..0.72, -Y facing)
    nz_dust = nt.nodes.new("ShaderNodeTexNoise")
    nz_dust.inputs["Scale"].default_value = 7.5
    nz_dust.inputs["Detail"].default_value = 7.0
    nz_dust.inputs["Roughness"].default_value = 0.68
    L(geo.outputs["Position"], nz_dust.inputs["Vector"])

    z_knee_lo = _n_remap(nt, sep_p.outputs["Z"], 0.45, 0.54, 0.0, 1.0)
    z_knee_hi = _n_remap(nt, sep_p.outputs["Z"], 0.62, 0.76, 1.0, 0.0)
    z_knee = _n_math(nt, "MULTIPLY", z_knee_lo, z_knee_hi)
    front_face = _n_remap(nt, _n_math(nt, "MULTIPLY", sep_n.outputs["Y"], -1.0), 0.05, 0.72, 0.0, 1.0)
    knee_wear = _n_math(
        nt,
        "MULTIPLY",
        _n_math(nt, "MULTIPLY", z_knee, front_face),
        _n_remap(nt, nz_dust.outputs["Fac"], 0.28, 0.74, 0.25, 1.0),
        clamp=True,
    )
    knee_wear_fac = _n_math(nt, "MULTIPLY", knee_wear, 0.54, clamp=True)

    # 3. Deep crotch / inner-thigh fold shadow (Z = 0.75..0.90, |X| < 0.11) + bloused knee gather shadow
    abs_x = _n_math(nt, "ABSOLUTE", sep_p.outputs["X"])
    crotch_sh = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, abs_x, 0.015, 0.125, 0.52, 0.0),
        _n_remap(nt, sep_p.outputs["Z"], 0.68, 0.86, 0.0, 1.0),
        clamp=True,
    )
    blouse_sh = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, sep_p.outputs["Z"], 0.405, 0.485, 0.48, 0.0),
        _n_remap(nt, fold_h, 0.22, 0.62, 1.0, 0.15),
        clamp=True,
    )

    # 4. Muddy road dirt at bottom cuffs (Z = 0.405..0.475)
    nz_mud = nt.nodes.new("ShaderNodeTexNoise")
    nz_mud.inputs["Scale"].default_value = 12.0
    nz_mud.inputs["Detail"].default_value = 7.0
    nz_mud.inputs["Roughness"].default_value = 0.70
    L(geo.outputs["Position"], nz_mud.inputs["Vector"])
    cuff_mud = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, sep_p.outputs["Z"], 0.405, 0.475, 0.56, 0.0),
        _n_remap(nt, nz_mud.outputs["Fac"], 0.28, 0.74, 0.35, 1.0),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        crease_fac = _n_remap(nt_, fold_h, 0.22, 0.58, 0.52, 0.0)
        c = _n_mix_rgba(nt_, "MIX", crease_fac, cur, (*hex_linear("#191816"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", crotch_sh, c, (*hex_linear("#171614"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", blouse_sh, c, (*hex_linear("#1B1916"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", knee_wear_fac, c, (*hex_linear("#766D5E"), 1.0))
        c = _n_mix_rgba(nt_, "MIX", cuff_mud, c, (*hex_linear("#4B3F31"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _chain_bump(m, fold_h, strength=0.68, distance=0.012)


def _add_onuchi_spiral_wraps(m):
    """High-contrast overlapping spiral linen bandage ledges + muddy road dirt near ankles (Z < 0.175)."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_p.inputs["Vector"])

    uv_s = _uv_grain(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep.inputs["Vector"])

    phase_raw = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", sep.outputs["Y"], 2.7),
        _n_math(nt, "MULTIPLY", sep.outputs["X"], 0.5),
    )
    phase = _n_math(nt, "FRACT", phase_raw)

    # Strong step ridge & tuck shadow line under every overlapping wrap lip
    step_up = _n_remap(nt, phase, 0.0, 0.16, 0.0, 1.0)
    lip_h = _n_math(nt, "MULTIPLY", step_up, _n_remap(nt, phase, 0.16, 1.0, 0.60, 1.0))

    strip_id = _n_math(nt, "FLOOR", phase_raw)
    strip_var = _n_remap(nt, _n_math(nt, "SINE", _n_math(nt, "MULTIPLY", strip_id, 2.3)), -1.0, 1.0, 0.86, 1.10)
    edge_ao = _n_remap(nt, phase, 0.0, 0.22, 0.46, 1.05)

    # Broken high-frequency ankle mud/road-dust darkening near shoes (Z < 0.175)
    nz_mud = nt.nodes.new("ShaderNodeTexNoise")
    nz_mud.inputs["Scale"].default_value = 11.0
    nz_mud.inputs["Detail"].default_value = 7.0
    nz_mud.inputs["Roughness"].default_value = 0.70
    L(geo.outputs["Position"], nz_mud.inputs["Vector"])

    z_jit = _n_math(nt, "ADD", sep_p.outputs["Z"], _n_remap(nt, nz_mud.outputs["Fac"], 0.2, 0.8, -0.025, 0.025))
    ankle_mud = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, z_jit, 0.042, 0.175, 0.68, 0.0),
        _n_remap(nt, nz_mud.outputs["Fac"], 0.25, 0.75, 0.40, 1.0),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        c = _n_mix_rgba(nt_, "MULTIPLY", 1.0, cur, _n_math(nt_, "MULTIPLY", edge_ao, strip_var))
        c = _n_mix_rgba(nt_, "MIX", ankle_mud, c, (*hex_linear("#4B3E2F"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _chain_bump(m, lip_h, strength=0.72, distance=0.007)


def _add_lapti_bast_weave(m):
    """Bold 45-degree diagonal woven linden-bark bast basketweave + muddy bottom sole/rim (Z < 0.036)."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep_p.inputs["Vector"])

    uv_s = _uv_grain(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(uv_s, sep.inputs["Vector"])

    freq = 6.2
    su = _n_math(nt, "MULTIPLY", _n_math(nt, "ADD", sep.outputs["X"], sep.outputs["Y"]), freq)
    sv = _n_math(nt, "MULTIPLY", _n_math(nt, "SUBTRACT", sep.outputs["X"], sep.outputs["Y"]), freq)

    iu = _n_math(nt, "FLOOR", su)
    iv = _n_math(nt, "FLOOR", sv)
    fu = _n_math(nt, "FRACT", su)
    fv = _n_math(nt, "FRACT", sv)

    parity = _n_math(nt, "MODULO", _n_math(nt, "ADD", iu, iv), 2.0)
    u_top = _n_remap(nt, _n_math(nt, "ABSOLUTE", parity), 0.25, 0.75, 1.0, 0.0)

    arch_u = _n_math(nt, "SINE", _n_math(nt, "MULTIPLY", fv, math.pi), clamp=True)
    arch_v = _n_math(nt, "SINE", _n_math(nt, "MULTIPLY", fu, math.pi), clamp=True)

    edge_u = _n_remap(nt, _n_math(nt, "MINIMUM", fu, _n_math(nt, "SUBTRACT", 1.0, fu)), 0.0, 0.17, 0.16, 1.0)
    edge_v = _n_remap(nt, _n_math(nt, "MINIMUM", fv, _n_math(nt, "SUBTRACT", 1.0, fv)), 0.0, 0.17, 0.16, 1.0)

    h_u = _n_math(nt, "MULTIPLY", _n_remap(nt, arch_u, 0.0, 1.0, 0.32, 1.0), edge_u)
    h_v = _n_math(nt, "MULTIPLY", _n_remap(nt, arch_v, 0.0, 1.0, 0.32, 1.0), edge_v)

    weave_h = _n_math(
        nt,
        "ADD",
        _n_math(nt, "MULTIPLY", h_u, u_top),
        _n_math(nt, "MULTIPLY", h_v, _n_math(nt, "SUBTRACT", 1.0, u_top)),
        clamp=True,
    )

    strip_hash = _n_math(
        nt,
        "SINE",
        _n_math(nt, "ADD", _n_math(nt, "MULTIPLY", iu, 1.9), _n_math(nt, "MULTIPLY", iv, 3.1)),
    )
    strip_tone = _n_remap(nt, strip_hash, -1.0, 1.0, 0.82, 1.18)
    weave_ao = _n_remap(nt, weave_h, 0.14, 0.90, 0.42, 1.14)

    # Muddy dark sole and lower rim (Z < 0.036)
    nz_mud = nt.nodes.new("ShaderNodeTexNoise")
    nz_mud.inputs["Scale"].default_value = 14.0
    nz_mud.inputs["Detail"].default_value = 7.0
    L(geo.outputs["Position"], nz_mud.inputs["Vector"])
    sole_mud = _n_math(
        nt,
        "MULTIPLY",
        _n_remap(nt, sep_p.outputs["Z"], 0.0, 0.036, 0.72, 0.0),
        _n_remap(nt, nz_mud.outputs["Fac"], 0.25, 0.75, 0.45, 1.0),
        clamp=True,
    )

    def _color_mod(nt_, cur):
        c = _n_mix_rgba(nt_, "MULTIPLY", 1.0, cur, _n_math(nt_, "MULTIPLY", weave_ao, strip_tone))
        c = _n_mix_rgba(nt_, "MIX", sole_mud, c, (*hex_linear("#2E2218"), 1.0))
        return c

    _insert_color_mod(m, _color_mod)
    _chain_bump(m, weave_h, strength=0.85, distance=0.0065)


def _add_hammered_iron(m):
    """Hand-forged Voronoi dimples + subtle burnished high-spot metallic wear on iron hardware."""
    nt = m.node_tree
    L = nt.links.new
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 55.0
    L(geo.outputs["Position"], vor.inputs["Vector"])

    # Burnished bright steel ridges on high Voronoi edges
    ridge = _n_remap(nt, vor.outputs["Distance"], 0.35, 0.72, 0.0, 0.34)

    def _color_mod(nt_, cur):
        return _n_mix_rgba(nt_, "MIX", ridge, cur, (*hex_linear("#9EA2A6"), 1.0))

    _insert_color_mod(m, _color_mod)
    _insert_rough_add(m, _n_math(nt, "MULTIPLY", ridge, -0.14))
    _chain_bump(m, vor.outputs["Distance"], strength=0.30, distance=0.0025)


def apply(sc, names):
    # Preserve each garment's authored UVMap into "grain"
    piece_uv(names, preserve_uv="UVMap", seed=11)

    # Per-piece lightness & warmth spread; ground darkening strictly confined to sole/ankle rim
    tone = piece_tone(
        names,
        spread=3.4,
        warm_spread=0.035,
        seed=17,
        ground=0.0,
        ground_h=0.14,
        ground_dark=0.14,
    )

    # Dedicated weathered fairytale_rus Slavic base textures
    leather_worn_dir = os.path.join(STYLE_LIB, "fairytale_leather_worn")
    linen_homespun_dir = os.path.join(STYLE_LIB, "fairytale_linen_homespun")
    wool_homespun_dir = os.path.join(STYLE_LIB, "fairytale_wool_homespun")
    rope_dir = os.path.join(STYLE_LIB, "fairytale_rope")
    log_dir = os.path.join(STYLE_LIB, "fairytale_log")

    # Verified PBR sets for bast wood base & forged iron
    wood_lapti_dir = os.path.join(TEX_LIB, "Wood033")
    metal_dir = os.path.join(TEX_LIB, "Metal025")

    P = SCENE + "_"

    # 1. Hair: dark messy weathered brown outlaw hair (#2B211A)
    m_hair = role_material(
        P + "hair",
        color="#2B211A",
        lib=None,
        scale=1.0,
        contrast=1.08,
        rough=(0.72, 0.90),
        variation=0.16,
        crevice={"color": "#110C09", "amount": 0.58, "dist": 0.09, "ao_local": False, "rough_boost": 0.08},
        edge_wear={"color": "#4D3E32", "amount": 0.22, "rough_delta": 0.04},
        bump_strength=0.22,
        bump_distance=0.0035,
        rough_variation=0.08,
    )
    _add_hair_strands(m_hair)

    # 2. Headband: weathered dusty charcoal-grey coarse linen (fairytale_linen_homespun)
    m_hb = role_material(
        P + "headband",
        color="#424440",
        lib=linen_homespun_dir,
        scale=1.9,
        contrast=1.14,
        rough=(0.86, 0.98),
        preserve_color=True,
        tint_strength=0.78,
        variation=0.18,
        edge_wear={"color": "#646660", "amount": 0.24, "rough_delta": 0.02},
        crevice={"color": "#1B1C19", "amount": 0.66, "dist": 0.09, "ao_local": False, "rough_boost": 0.06},
        bump_strength=0.58,
        bump_distance=0.005,
        rough_variation=0.07,
    )
    _add_headband_wear(m_hb)

    # 3. Linen shirt: coarse dirty hand-loomed Slavic flax (fairytale_linen_homespun) + folds + mud hem
    m_shirt = role_material(
        P + "linen_shirt",
        color="#C2B8A4",
        lib=linen_homespun_dir,
        scale=0.65,
        contrast=1.08,
        rough=(0.85, 0.98),
        preserve_color=True,
        tint_strength=0.45,
        variation=0.18,
        edge_wear={"color": "#D4CCB8", "amount": 0.16, "rough_delta": 0.02},
        crevice={"color": "#4E4132", "amount": 0.62, "dist": 0.13, "ao_local": False, "rough_boost": 0.06},
        bump_strength=0.50,
        bump_distance=0.005,
        rough_variation=0.07,
    )
    _add_shirt_drapery_and_mud(m_shirt)

    # 4. Leather vest: deeply weathered dark umber cowhide (fairytale_leather_worn, low tint!)
    m_vest = role_material(
        P + "leather_vest",
        color="#433226",
        lib=leather_worn_dir,
        scale=0.85,
        contrast=1.08,
        rough=(0.55, 0.86),
        preserve_color=True,
        tint_strength=0.36,
        variation=0.20,
        edge_wear={"color": "#8A6848", "amount": 0.38, "rough_delta": 0.08, "low": 0.503, "high": 0.548},
        crevice={"color": "#150D08", "amount": 0.74, "dist": 0.12, "ao_local": False, "rough_boost": 0.14},
        bump_strength=0.78,
        bump_distance=0.0075,
        rough_variation=0.14,
    )
    _add_leather_vest_wear(m_vest)

    # 5. Leather patch: warmer weathered leather + crisp hand-sewn pale-linen border stitching
    m_patch = role_material(
        P + "leather_patch",
        color="#6A4D38",
        lib=leather_worn_dir,
        scale=2.4,
        contrast=1.06,
        rough=(0.60, 0.88),
        preserve_color=True,
        tint_strength=0.38,
        variation=0.16,
        edge_wear={"color": "#967352", "amount": 0.34, "rough_delta": 0.06},
        crevice={"color": "#1B120B", "amount": 0.68, "dist": 0.07, "ao_local": False, "rough_boost": 0.12},
        bump_strength=0.75,
        bump_distance=0.007,
        rough_variation=0.12,
    )
    _add_leather_patch_stitching(m_patch)

    # 6. Leather gear: darker oiled worn leather for belt, pouch, sheath & forearm wraps
    m_gear = role_material(
        P + "leather_gear",
        color="#3D2D21",
        lib=leather_worn_dir,
        scale=2.2,
        contrast=1.10,
        rough=(0.48, 0.78),
        preserve_color=True,
        tint_strength=0.34,
        variation=0.18,
        edge_wear={"color": "#826143", "amount": 0.45, "rough_delta": -0.06, "low": 0.503, "high": 0.545},
        crevice={"color": "#140C07", "amount": 0.74, "dist": 0.09, "ao_local": False, "rough_boost": 0.14},
        bump_strength=0.78,
        bump_distance=0.007,
        rough_variation=0.12,
    )
    _add_leather_gear_wear(m_gear)

    # 7. Iron: forged dull weathered iron with bright burnished edges & hammered dimples
    m_iron = role_material(
        P + "iron",
        color="#54575A",
        lib=metal_dir,
        scale=1.0,
        contrast=1.12,
        rough=(0.30, 0.62),
        metal=0.86,
        preserve_color=True,
        tint_strength=0.55,
        variation=0.18,
        edge_wear={"color": "#A4A8AC", "amount": 0.50, "rough_delta": -0.16, "low": 0.502, "high": 0.545},
        crevice={"color": "#1C1A18", "amount": 0.66, "dist": 0.05, "ao_local": False, "rough_boost": 0.22},
        normal_strength=1.20,
        bump_strength=0.35,
        bump_distance=0.0035,
        rough_variation=0.12,
    )
    _add_hammered_iron(m_iron)

    # 8. Wood handle: weathered cracked wooden knife grip (fairytale_log)
    role_material(
        P + "wood_handle",
        color="#72563C",
        lib=log_dir,
        scale=1.2,
        contrast=1.10,
        rough=(0.62, 0.84),
        preserve_color=True,
        tint_strength=0.42,
        variation=0.16,
        edge_wear={"color": "#9E7E5B", "amount": 0.34, "rough_delta": -0.06},
        crevice={"color": "#281B10", "amount": 0.58, "dist": 0.05, "ao_local": False, "rough_boost": 0.12},
        bump_strength=0.68,
        bump_distance=0.005,
        rough_variation=0.09,
    )

    # 9. Portki: heavy coarse charcoal-brown homespun peasant cloth (fairytale_wool_homespun) + knee dust & gathers
    m_portki = role_material(
        P + "portki",
        color="#3E3C37",
        lib=wool_homespun_dir,
        scale=0.55,
        contrast=1.10,
        rough=(0.86, 0.98),
        preserve_color=True,
        tint_strength=0.28,
        variation=0.18,
        edge_wear={"color": "#645F55", "amount": 0.30, "rough_delta": 0.02},
        crevice={"color": "#161513", "amount": 0.66, "dist": 0.15, "ao_local": False, "rough_boost": 0.06},
        bump_strength=0.72,
        bump_distance=0.006,
        rough_variation=0.07,
    )
    _add_portki_wear_and_folds(m_portki)

    # 10. Onuchi: coarse dirty light-grey linen shin wraps (fairytale_linen_homespun) + spiral shadow ledges & ankle mud
    m_onuchi = role_material(
        P + "onuchi",
        color="#A8A194",
        lib=linen_homespun_dir,
        scale=1.25,
        contrast=1.10,
        rough=(0.86, 0.98),
        preserve_color=True,
        tint_strength=0.45,
        variation=0.16,
        edge_wear={"color": "#BEB7A8", "amount": 0.18, "rough_delta": 0.02},
        crevice={"color": "#40382E", "amount": 0.68, "dist": 0.09, "ao_local": False, "rough_boost": 0.06},
        bump_strength=0.64,
        bump_distance=0.0055,
        rough_variation=0.07,
    )
    _add_onuchi_spiral_wraps(m_onuchi)

    # 11. Obory: coarse twisted bast/hemp cord tinted dark weathered brown (fairytale_rope)
    role_material(
        P + "obory",
        color="#3D2C20",
        lib=rope_dir,
        scale=2.2,
        contrast=1.15,
        rough=(0.80, 0.95),
        preserve_color=True,
        tint_strength=0.62,
        variation=0.16,
        edge_wear={"color": "#684F3A", "amount": 0.28, "rough_delta": 0.02},
        crevice={"color": "#17100B", "amount": 0.58, "dist": 0.06, "ao_local": False, "rough_boost": 0.08},
        bump_strength=0.72,
        bump_distance=0.005,
        rough_variation=0.07,
    )

    # 12. Lapti: warm woven linden-bark bast shoes with bold 45-degree basketweave & muddy sole
    m_lapti = role_material(
        P + "lapti",
        color="#846546",
        lib=wood_lapti_dir,
        scale=0.85,
        contrast=1.14,
        rough=(0.82, 0.96),
        preserve_color=True,
        tint_strength=0.80,
        variation=0.16,
        edge_wear={"color": "#AC8861", "amount": 0.26, "rough_delta": 0.02},
        crevice={"color": "#2E1F13", "amount": 0.62, "dist": 0.06, "ao_local": False, "rough_boost": 0.08},
        normal_strength=1.0,
        bump_strength=0.28,
        bump_distance=0.0045,
        rough_variation=0.08,
    )
    _add_lapti_bast_weave(m_lapti)

    return tone
