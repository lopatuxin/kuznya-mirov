# Materials of the ancient Rus' teardrop shield (shield_teardrop): role recipes
# (blender-material-artist). Colours calibrated against ref/front.png and ref/back.png;
# roles match the active materials in dims.py / calib.blend.

LIB = r"C:\projects\kuznya-mirov\art\transport\textures"
BAKE = {"size": 1024, "samples": 32}


def apply(sc, names):
    planks = [n for n in names if n.startswith("BS_plank_")]
    battens = [n for n in names if n.startswith("BS_back_batten_")]

    piece_uv(planks + battens)
    tone_planks = piece_tone(
        planks,
        spread=6.0,
        seed=51,
        ground=0.0,
        ground_h=0.38,
        ground_dark=0.18,
        shade_from=(),
        shade_dark=0.0,
    )
    tone_battens = piece_tone(
        battens,
        spread=1.8,
        seed=7,
        ground=0.0,
        ground_h=0.2,
        ground_dark=0.0,
        shade_from=(),
        shade_dark=0.0,
    )

    role_material(
        "Byliny_Shield_Teardrop_wood",
        "#896a51",
        lib=LIB + r"\Wood059",
        scale=0.60,
        contrast=1.35,
        rough=(0.78, 0.92),
        metal=0.0,
        tone="tone",
        ao=0.70,
        ao_dist=0.018,
        uv="grain",
    )
    role_material(
        "Byliny_Shield_Teardrop_brace_wood",
        "#876a4f",
        lib=LIB + r"\Wood086",
        scale=0.55,
        contrast=1.25,
        rough=(0.78, 0.93),
        metal=0.0,
        tone="tone",
        ao=0.38,
        ao_dist=0.035,
        uv="grain",
    )
    role_material(
        "Byliny_Shield_Teardrop_leather",
        "#533c36",
        lib=LIB + r"\Leather031",
        scale=0.22,
        contrast=0.80,
        rough=(0.62, 0.84),
        metal=0.0,
        tone=None,
        ao=0.60,
        ao_dist=0.012,
        uv="box",
    )
    role_material(
        "Byliny_Shield_Teardrop_iron",
        "#4e4944",
        lib=LIB + r"\Metal025",
        scale=0.28,
        contrast=0.38,
        rough=(0.30, 0.68),
        metal=0.76,
        tone=None,
        ao=0.55,
        ao_dist=0.015,
        uv="box",
    )

    return {"planks": tone_planks, "battens": tone_battens}
