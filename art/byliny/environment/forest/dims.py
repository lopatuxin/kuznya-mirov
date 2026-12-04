# Shared dimensions, camera, lighting and boreal palette for the Byliny mountain conifer forest kit
# ("Заросший тракт" upper cliff plateaus — matching the approved modular cliffs in `environment/cliffs`
# and the dark Slavic boreal forest of `overview_v1.jpg` & `gameplay_ref_v1.jpg`, dead matte, zero outlines).

SCENE = "Byliny_Mountain_Forest"

# Exact game camera of games/byliny/game.json: pitch 55 deg orthographic, view_height 18 m
# (on 1080p screen -> 60 px/m; camera looks from South (-Y in Blender) toward North (+Y)).
CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}

# Exact lighting of games/byliny/game.json:
# sun_from: 68, sun_height: 34, shadow: 0.52, sun_color: "#ffe2b0", sky_color: "#b0c8c6"
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}

# Calibrated dead-matte boreal conifer palette harmonizing with:
#   - games/byliny/materials/grass/color.jpg (valley meadow)
#   - art/byliny/environment/cliffs (mossy rock rim #4f642c / #3a5223)
#   - art/byliny/locations/solovey_01_trakt/overview_v1.jpg & gameplay_ref_v1.jpg
PALETTE = {
    # European spruce (deep taiga pine-emerald with sunlit olive tips)
    "spruce_deep": "#1b3324",
    "spruce_mid": "#26442d",
    "spruce_rich": "#2f5133",
    "spruce_tip": "#3f6239",
    "spruce_fresh": "#4d6d3e",
    "spruce_twig": "#4c3626",
    "spruce_bark_tint": "#8a7d70",
    # Scots pine (slightly warmer sage-olive green needles, dark lower / cinnamon upper bark)
    "pine_deep": "#263f2c",
    "pine_mid": "#335035",
    "pine_rich": "#415f3b",
    "pine_tip": "#526e41",
    "pine_twig": "#5f402a",
    "pine_cone": "#5b412e",
    "pine_bark_low_tint": "#7c6e62",
    "pine_bark_high_tint": "#d98d5c",
    # Dead weathered snag / lower dry stubs
    "dead_wood_tint": "#7a7066",
    "dead_needle": "#584c36",
}

# Target kit specs (all sizes in metres, lowest root vertex at Z = 0.0; placed with sink = 0.55..0.85 m)
KIT_SPECS = {
    "spruce_tall_01": {
        "label": "Высокая статная ель",
        "height": 11.6,
        "radius": 2.75,
        "sway": 0.24,
        "budget_tris": 10000,
    },
    "spruce_tall_02": {
        "label": "Старая раскидистая ель",
        "height": 12.8,
        "radius": 3.15,
        "sway": 0.22,
        "budget_tris": 11000,
    },
    "spruce_mid_01": {
        "label": "Густая средняя ель",
        "height": 8.6,
        "radius": 2.45,
        "sway": 0.28,
        "budget_tris": 9000,
    },
    "spruce_young_01": {
        "label": "Молодая ель у кромки",
        "height": 5.4,
        "radius": 1.75,
        "sway": 0.34,
        "budget_tris": 6500,
    },
    "pine_tall_01": {
        "label": "Высокая корабельная сосна",
        "height": 13.0,
        "radius": 3.40,
        "sway": 0.20,
        "budget_tris": 10000,
    },
    "pine_gnarled_01": {
        "label": "Кряжистая скальная сосна",
        "height": 9.4,
        "radius": 2.85,
        "sway": 0.24,
        "budget_tris": 9000,
    },
    "conifer_sapling_01": {
        "label": "Хвойный подлесок на скале",
        "height": 2.5,
        "radius": 1.35,
        "sway": 0.40,
        "budget_tris": 4500,
    },
    "spruce_snag_01": {
        "label": "Сухая покосившаяся ель",
        "height": 9.2,
        "radius": 1.90,
        "sway": 0.08,
        "budget_tris": 6000,
    },
}
