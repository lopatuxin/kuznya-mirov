# Shared dimensions and configuration for Byliny flagship wild hazel woodland bush (`bush_hazel_01`).
# Proportions read from ref/front.png (orthographic elevation) and ref/top3q.png (elevated 3/4).

SCENE = "Byliny_BushHazel"
TIER = "prop"
SIZE = {"x": 1.72, "y": 1.62, "z": 1.38}
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}
BUDGET_TRIS = 1800

TOTAL_H = 1.38
TOTAL_W = 1.72
TOTAL_D = 1.62

# 7 cohesive asymmetric billowing foliage sub-lobes: (name, center_xyz, rx, ry, rz)
# Pulled closer into the core and grounded 360 deg (including skirt_back) per blender-reviewer findings.
LOBES = [
    ("center_top",  ( 0.03,  0.03, 0.96), 0.28, 0.30, 0.40),
    ("center_mid",  ( 0.01, -0.06, 0.50), 0.38, 0.42, 0.34),
    ("left_upper",  (-0.50,  0.08, 0.72), 0.32, 0.34, 0.30),
    ("right_upper", ( 0.50,  0.10, 0.75), 0.32, 0.34, 0.30),
    ("skirt_left",  (-0.38, -0.28, 0.22), 0.38, 0.42, 0.21),
    ("skirt_right", ( 0.40, -0.26, 0.23), 0.38, 0.42, 0.21),
    ("skirt_back",  (-0.02,  0.40, 0.25), 0.42, 0.38, 0.24),
]

# Tight UV bounding boxes measured from foliage_hazel/color.png (Blender V=0 bottom, V=1 top)
# (0,0): dense mossy lower/interior cluster
# (1,0): airy delicate outer shoot
# (0,1): lush mid-crown green sprig
# (1,1): sunlit golden-ochre tipped upper crown sprig
ATLAS_TILES = {
    "dense_low":   (0.050, 0.450, 0.018, 0.480),
    "airy_outer":  (0.555, 0.945, 0.015, 0.485),
    "mid_green":   (0.050, 0.450, 0.515, 0.985),
    "sunlit_gold": (0.590, 0.912, 0.518, 0.985),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_hazel\color.png"

ROLE_COLOURS = {
    "bark": "#4a3b2c",
    "leaf": "#4e6331",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "whole wild hazel woodland bush: crooked multi-stem woody framework + sculpted trimmed 3D leaf-sprig cards in 5 asymmetric billowing lobes with per-lobe dome normals and macro interior AO",
        "region": {"front": (-0.92, 0.92, 0.0, 1.44)},
        "size": {"x": 1.72, "y": 1.62, "z": 1.38},
        "touches": [],
        "need": 0.78,
    },
}
