# Shared dimensions and configuration for Byliny river foliage asset `river_fern_cluster_01`.
SCENE = "Byliny_RiverFern"
TIER = "prop"
ASSET_ID = "river_fern_cluster_01"
PREFIX = "RFN"
KIND = "clump"
SIZE = {"x": 1.25, "y": 1.2, "z": 0.66}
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

TOTAL_W = 1.25
TOTAL_D = 1.2
TOTAL_H = 0.66

# Tight UV bounding boxes measured automatically from foliage_fern/tiles.json (Blender V=0 bottom, V=1 top)
ATLAS_TILES = {
    "dense_low":   (0.0508, 0.4541, 0.0215, 0.4814),
    "airy_outer":  (0.5381, 0.9629, 0.0205, 0.4541),
    "mid_green":   (0.1035, 0.3975, 0.5166, 0.9834),
    "sunlit_gold": (0.6191, 0.8662, 0.5186, 0.9844),
}

FOLIAGE_ATLAS = r"c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_fern\color.png"
ROLE_COLOURS = {"leaf": "#4e6331"}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.85)


PARTS = {
    "main": {
        "what": "Slavic shaded riverbank woodland fern rosette (прибрежный папоротник)",
        "region": {"front": (-0.70, 0.70, 0.0, 0.70)},
        "size": {"x": 1.25, "y": 1.2, "z": 0.66},
        "touches": [],
        "need": 0.72,
    },
}
