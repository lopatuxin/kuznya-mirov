# Materials of the starter palitsa (iron-banded oak cudgel): role recipes
# (blender-material-artist). Colours calibrated against ref/front.png and ref/right.png;
# roles match the material names created by dims.py / parts/*.py.

LIB = r"C:\projects\kuznya-mirov\art\transport\textures"
BAKE = {"size": 1024, "samples": 16, "metal": True}


def _add_forged_edge_rub(mat, edge_hex="#8a8a86", color_amt=0.35, rough_target=0.28, rough_amt=0.45):
    """Brighten and lightly polish convex forged edges/bevels via Cycles Geometry.Pointiness
    so hammered iron bands, stud tips, and cap rims bake subtle rubbed-steel highlights."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    L = nt.links.new

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    edge = nt.nodes.new("ShaderNodeMapRange")
    edge.clamp = True
    edge.inputs["From Min"].default_value = 0.515
    edge.inputs["From Max"].default_value = 0.585
    edge.inputs["To Min"].default_value = 0.0
    edge.inputs["To Max"].default_value = 1.0
    L(geo.outputs["Pointiness"], edge.inputs["Value"])

    # Mix Base Color toward rubbed forged steel on convex bevels/crests
    bc_src = bsdf.inputs["Base Color"].links[0].from_socket
    fac_c = nt.nodes.new("ShaderNodeMath")
    fac_c.operation = 'MULTIPLY'
    L(edge.outputs["Result"], fac_c.inputs[0])
    fac_c.inputs[1].default_value = float(color_amt)
    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type, mix_c.blend_type = 'RGBA', 'MIX'
    L(fac_c.outputs[0], mix_c.inputs[0])
    L(bc_src, mix_c.inputs[6])
    mix_c.inputs[7].default_value = (*hex_linear(edge_hex), 1.0)
    L(mix_c.outputs[2], bsdf.inputs["Base Color"])

    # Slightly smoother roughness on rubbed convex edges
    r_in = bsdf.inputs["Roughness"]
    if r_in.links:
        r_src = r_in.links[0].from_socket
        fac_r = nt.nodes.new("ShaderNodeMath")
        fac_r.operation = 'MULTIPLY'
        L(edge.outputs["Result"], fac_r.inputs[0])
        fac_r.inputs[1].default_value = float(rough_amt)
        mix_r = nt.nodes.new("ShaderNodeMix")
        mix_r.data_type = 'FLOAT'
        L(fac_r.outputs[0], mix_r.inputs[0])
        L(r_src, mix_r.inputs[2])
        mix_r.inputs[3].default_value = float(rough_target)
        L(mix_r.outputs[0], r_in)


def apply(sc, names):
    piece_uv(names)
    # Wood body and leather wrap are single continuous islands; keep their base tone
    # uniform (no random single-island darkening) while adding subtle per-piece variation
    # across the 20 forged iron parts (2 bands, 16 studs, top cap, butt cap).
    wood_and_wrap = [n for n in names if n in ("BP_body", "BP_grip_wrap")]
    iron_parts = [n for n in names if n not in ("BP_body", "BP_grip_wrap")]

    t_main = piece_tone(
        wood_and_wrap,
        spread=0.0,
        seed=1,
        ground=0.0,
        ground_h=0.20,
        ground_dark=0.05,
    )
    t_iron = piece_tone(
        iron_parts,
        spread=1.5,
        seed=7,
        ground=0.0,
        ground_h=0.10,
        ground_dark=0.0,
    )

    # 1. Rich oiled dark warm-brown seasoned oak shaft, flared pommel, and 8-faceted club head.
    # scale=0.1533 is exact half of piece_uv circumference (2*pi*0.0488 m) for crisp, seamless 360-deg grain.
    role_material(
        "Byliny_Palitsa_wood",
        "#5d4737",
        lib=LIB + r"\Wood059",
        scale=0.1533,
        contrast=2.0,
        rough=(0.74, 0.90),
        metal=0.0,
        ao=0.60,
        ao_dist=0.020,
        uv="grain",
    )

    # 2. Overlapping diagonal worn warm oxblood-brown leather grip wrap.
    # scale=0.1402 matches piece_uv circumference (2*pi*0.02232 m) for seamless 360-deg wrap.
    role_material(
        "Byliny_Palitsa_leather",
        "#4d3631",
        lib=LIB + r"\Leather031",
        scale=0.1402,
        contrast=0.95,
        rough=(0.50, 0.80),
        metal=0.0,
        ao=0.70,
        ao_dist=0.008,
        uv="grain",
    )

    # 3. Hand-forged charcoal-steel iron bands, 16 square pyramidal studs, top & butt caps
    iron_mat = role_material(
        "Byliny_Palitsa_iron",
        "#565552",
        lib=LIB + r"\Metal025",
        scale=0.14,
        contrast=0.80,
        rough=(0.24, 0.62),
        metal=0.55,
        ao=0.55,
        ao_dist=0.015,
        uv="box",
    )
    _add_forged_edge_rub(iron_mat, edge_hex="#8a8a86", color_amt=0.38)

    return {"main": t_main, "iron": t_iron}
