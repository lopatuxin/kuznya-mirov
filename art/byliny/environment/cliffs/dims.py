# Shared dimensions, camera, lighting and palette for the Byliny modular cliff kit
# ("Заросший тракт" canyon walls — combining the tiered forest-capped form of overview_v1.jpg
# with the chiseled matte faceted stone material of Ridge Line, without black ink outlines).

SCENE = "Byliny_Cliff_Sample"
SIZE = {"x": 12.6, "y": 8.6, "z": 6.6}

# Exact game camera of games/byliny/game.json: pitch 55 deg orthographic, view_height 18 m
# (on 1080p screen -> 60 px/m; camera looks from South (-Y in Blender) toward North (+Y)).
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}

# Exact lighting of games/byliny/game.json:
# sun_from: 68, sun_height: 34, shadow: 0.52, sun_color: "#ffe2b0", sky_color: "#b0c8c6"
# sun = shadow / sin(34 deg) = 0.52 / 0.5592 = 0.930; sky = 1 - shadow = 0.48
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#6e6f3a",
}

BUDGET_TRIS = 14000

# Calibrated matte palette (Ridge Line stone + overview_v1 / grass_raw.jpg forest turf)
PALETTE = {
    # Stone: neutral cool-grey slate with slightly lighter dusty bevels and deep charcoal crevices
    "stone_light": "#8d8a84",
    "stone_mid": "#727270",
    "stone_dark": "#56585b",
    "stone_crevice": "#24262a",
    "stone_damp_base": "#44453d",
    # Turf cap: matched directly to games/byliny/materials/grass/color.jpg + mossy cliff rim
    "turf_meadow": "#6d6e35",
    "turf_moss": "#4f642c",
    "turf_edge_soil": "#4d4635",
    "bush_moss": "#3f5728",
}

ROLE_COLOURS = {
    "stone": PALETTE["stone_mid"],
    "boulder": PALETTE["stone_mid"],
    "turf": PALETTE["turf_meadow"],
    "moss_tuft": PALETTE["bush_moss"],
}
