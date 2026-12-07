# Shared dimensions and configuration for Byliny river foliage asset `weed_clump_tall`.
SCENE = "Byliny_WeedTall"
TIER = "prop"
ASSET_ID = "weed_clump_tall"
PREFIX = "WCT"
KIND = "clump"
SIZE = {"x": 1.08, "y": 1.02, "z": 0.82}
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
BUDGET_TRIS = 650
KIT_LIBS = [r"..\..\..\_lib\foliage_kit.py"]

TOTAL_W = 1.08
TOTAL_D = 1.02
TOTAL_H = 0.82

# Tight UV bounding boxes measured automatically from foliage_river_herbs/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0439, 0.4648, 0.0195, 0.4795),
    "airy_outer":  (0.5957, 0.9043, 0.0156, 0.4854),
    "mid_green":   (0.0381, 0.4629, 0.5195, 0.9805),
    "sunlit_gold": (0.6221, 0.8652, 0.5166, 0.9805),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_river_herbs\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "wild Slavic riverbank broadleaf herb & tall weed clump (прибрежное разнотравье: лопух, таволга, полынь)",
        "region": {"front": (-0.60, 0.60, 0.0, 0.87)},
        "size": {"x": 1.08, "y": 1.02, "z": 0.82},
        "touches": [],
        "need": 0.72,
    },
}
