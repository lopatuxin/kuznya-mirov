# Shared dimensions and parts for ancient Rus' teardrop starter shield.
# Measurements read from ref/front.png (363x740 px) and ref/back.png (369x721 px), scaled to height 0.980 m.

import math

SCENE = "Byliny_Shield_Teardrop"
SIZE = {"x": 0.490, "y": 0.132, "z": 0.980}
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
BUDGET_TRIS = 12000

SHIELD_H = 0.980
SHIELD_W = 0.490
PLANK_THICK = 0.020
RIM_OVERLAP = 0.014
RIM_OUT = 0.010
RIM_THICK = 0.026
R_CURVE = 0.720

# Symmetric outer silhouette half-width (z_m, outer_half_x_m) including leather rim
TEARDROP_PROFILE = [
    (0.000, 0.000),
    (0.008, 0.028),
    (0.020, 0.043),
    (0.049, 0.065),
    (0.098, 0.092),
    (0.147, 0.116),
    (0.196, 0.136),
    (0.245, 0.152),
    (0.294, 0.167),
    (0.343, 0.180),
    (0.392, 0.195),
    (0.441, 0.207),
    (0.490, 0.216),
    (0.539, 0.225),
    (0.588, 0.231),
    (0.637, 0.236),
    (0.686, 0.239),
    (0.735, 0.239),
    (0.784, 0.231),
    (0.833, 0.216),
    (0.882, 0.188),
    (0.920, 0.148),
    (0.945, 0.112),
    (0.964, 0.072),
    (0.975, 0.038),
    (0.980, 0.000),
]

# Plank X boundaries for 5 vertical oak planks (inside outer rim)
PLANK_XS = [-0.235, -0.142, -0.048, 0.048, 0.142, 0.235]

# Front iron boss (centered at X=0, Z=0.654 m)
BOSS_Z = 0.654
BOSS_FLANGE_R = 0.080
BOSS_DOME_R = 0.054
BOSS_DOME_H = 0.044
BOSS_RIVETS = 8

# Rear wooden battens & leather straps
BATTEN_TOP_Z = 0.718
BATTEN_TOP_H = 0.040
BATTEN_BOT_Z = 0.365
BATTEN_BOT_H = 0.036
BATTEN_THICK = 0.018

STRAP_Z0 = 0.438
STRAP_Z1 = 0.692
STRAP_W = 0.048
STRAP_LEFT_X = -0.096
STRAP_RIGHT_X = 0.086

ROLE_COLOURS = {
    "wood": "#6b4d36",
    "brace_wood": "#5d432f",
    "leather": "#522f28",
    "dark_leather": "#2f2a29",
    "iron": "#35373a",
}


def SHIELD_Y(x):
    """Front face Y coordinate for horizontal cylindrical curve (front faces -Y, center at Y=0)."""
    x_clamped = max(-R_CURVE * 0.9, min(R_CURVE * 0.9, x))
    return R_CURVE - math.sqrt(R_CURVE * R_CURVE - x_clamped * x_clamped)


def TEARDROP_HALF_W(z):
    """Interpolated outer half-width of the teardrop shield at height z (metres)."""
    if z <= TEARDROP_PROFILE[0][0]:
        return TEARDROP_PROFILE[0][1]
    if z >= TEARDROP_PROFILE[-1][0]:
        return TEARDROP_PROFILE[-1][1]
    for i in range(len(TEARDROP_PROFILE) - 1):
        z0, w0 = TEARDROP_PROFILE[i]
        z1, w1 = TEARDROP_PROFILE[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-9, z1 - z0)
            return w0 + t * (w1 - w0)
    return 0.0


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.80)


PARTS = {
    "planks": {
        "what": "5 curved vertical oak planks trimmed to teardrop outline with beveled vertical seams",
        "region": {
            "front": (-0.255, 0.255, 0.000, 0.985),
        },
        "size": {"x": 0.470, "z": 0.962},
        "touches": ["rim", "boss", "back_hardware"],
        "need": 0.90,
    },
    "rim": {
        "what": "continuous U-section stitched dark leather edging wrapping the entire curved teardrop perimeter",
        "region": {
            "front": (-0.260, 0.260, 0.000, 0.990),
        },
        "size": {"x": 0.490, "z": 0.980},
        "touches": ["planks"],
        "need": 0.90,
    },
    "boss": {
        "what": "curved forged iron flange with 8 domed rivets and hammered hemispherical central dome",
        "region": {
            "front": (-0.110, 0.110, 0.560, 0.750),
        },
        "size": {"x": 0.160, "z": 0.160},
        "touches": ["planks"],
        "need": 0.88,
    },
    "back_hardware": {
        "what": "two curved horizontal wooden cross-battens with iron rivets plus two vertical arched riveted leather straps",
        "region": {
            "front": (-0.255, 0.255, 0.340, 0.750),
        },
        "size": {"x": 0.440, "z": 0.395},
        "touches": ["planks"],
        "need": 0.88,
    },
}
