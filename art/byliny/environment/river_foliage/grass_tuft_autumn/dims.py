# Shared dimensions and configuration for Byliny river foliage asset `grass_tuft_autumn`.
SCENE = "Byliny_GrassAutumn"
TIER = "prop"
ASSET_ID = "grass_tuft_autumn"
PREFIX = "GTA"
KIND = "clump"
SIZE = {"x": 0.95, "y": 0.9, "z": 0.54}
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
BUDGET_TRIS = 500
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 0.95
TOTAL_D = 0.9
TOTAL_H = 0.54

# Tight UV bounding boxes measured automatically from foliage_meadow_grass/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0186, 0.4834, 0.0439, 0.4385),
    "airy_outer":  (0.5195, 0.9805, 0.043, 0.4707),
    "mid_green":   (0.0234, 0.4648, 0.5303, 0.9551),
    "sunlit_gold": (0.543, 0.958, 0.5303, 0.9736),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_meadow_grass\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "Slavic early-autumn riverside meadow grass clump (осенняя луговая трава)",
        "region": {"front": (-0.53, 0.53, 0.0, 0.57)},
        "size": {"x": 0.95, "y": 0.9, "z": 0.54},
        "touches": [],
        "need": 0.72,
    },
}
