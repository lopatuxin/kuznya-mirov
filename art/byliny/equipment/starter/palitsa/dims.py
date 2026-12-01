# Shared dimensions and parts for Palitsa (starter oak cudgel for Dobrynya Nikitich).
# Measurements read from ref/front.png (171x1117 px, W/H = 0.1531) scaled to length 0.680 m.

SCENE = "Byliny_Palitsa"
SIZE = {"x": 0.104, "y": 0.104, "z": 0.680}
CAMERA = {"elev": 55, "az": -35, "px_per_m": 40.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 43,
    "sun": 0.645,
    "sky": 0.56,
    "sun_color": "#ffe4b4",
    "sky_color": "#b2cbc7",
    "ground": "#687f79",
}
BUDGET_TRIS = 8000

# Shared Z landmarks (metres from butt Z = 0, refined by pixel measurements on ref/front.png)
TOTAL_H = 0.680
BUTT_CAP_Z0 = 0.000
BUTT_CAP_Z1 = 0.011
BUTT_CAP_R = 0.0205
POMMEL_PEAK_Z = 0.017
POMMEL_PEAK_R = 0.0285
GRIP_Z0 = 0.0545
GRIP_Z1 = 0.2110
GRIP_R0 = 0.0190
GRIP_R1 = 0.0206
HEAD_FACET_Z0 = 0.445
STUD_ROW1_Z = 0.500
BAND1_Z0 = 0.524
BAND1_Z1 = 0.544
STUD_ROW2_Z = 0.572
BAND2_Z0 = 0.601
BAND2_Z1 = 0.621
CROWN_Z0 = 0.628
CROWN_Z1 = 0.665
TOP_CAP_Z0 = 0.660
TOP_CAP_Z1 = 0.680
TOP_CAP_R = 0.0295

# Measured wood shaft/head radius profile (z_m, wood_radius_m) before iron bands & leather wrap
WOOD_PROFILE = [
    (0.009, 0.0205),
    (0.014, 0.0278),
    (0.019, 0.0284),
    (0.028, 0.0245),
    (0.042, 0.0205),
    (0.056, 0.0182),
    (0.135, 0.0180),
    (0.214, 0.0195),
    (0.245, 0.0200),
    (0.275, 0.0222),
    (0.325, 0.0258),
    (0.380, 0.0296),
    (0.420, 0.0348),
    (0.450, 0.0405),
    (0.475, 0.0428),
    (0.510, 0.0448),
    (0.555, 0.0468),
    (0.605, 0.0478),
    (0.628, 0.0470),
    (0.648, 0.0420),
    (0.664, 0.0305),
]

FACET_COUNT = 8

ROLE_COLOURS = {
    "wood": "#6d5039",
    "leather": "#55342b",
    "iron": "#3d3f42",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.80)


PARTS = {
    "body": {
        "what": "sculpted oak shaft with flared pommel, smooth taper, 8-faceted club head and chamfered crown",
        "region": {
            "front": (-0.060, 0.060, 0.010, 0.665),
            "right": (-0.060, 0.060, 0.010, 0.665),
        },
        "size": {"x": 0.096, "y": 0.096, "z": 0.656},
        "touches": ["grip", "ironwork"],
        "need": 0.90,
    },
    "grip": {
        "what": "overlapping dark leather grip wrap around lower handle plus forged iron butt end-cap",
        "region": {
            "front": (-0.040, 0.040, 0.000, 0.220),
            "right": (-0.040, 0.040, 0.000, 0.220),
        },
        "size": {"x": 0.044, "y": 0.044, "z": 0.216},
        "touches": ["body"],
        "need": 0.88,
    },
    "ironwork": {
        "what": "two 8-sided forged iron bands, two rings of 8 square forged studs, and domed iron top cap",
        "region": {
            "front": (-0.060, 0.060, 0.470, 0.682),
            "right": (-0.060, 0.060, 0.470, 0.682),
        },
        "size": {"x": 0.104, "y": 0.104, "z": 0.186},
        "touches": ["body"],
        "need": 0.88,
    },
}
