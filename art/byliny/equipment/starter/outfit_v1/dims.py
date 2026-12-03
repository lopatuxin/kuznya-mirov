# Shared measurements and configuration for Dobrynya's starter outfit
# (kosovorotka, portki, lapti) fitted directly to games/byliny/models/dobrynya_base.glb.

SCENE = "Byliny_Starter_Outfit"
BASE_GLB = r"c:\projects\kuznya-mirov\games\byliny\models\dobrynya_base.glb"
OUT_DIR = r"c:\projects\kuznya-mirov\games\byliny\models"
LIB = r"c:\projects\kuznya-mirov\art\transport\textures"

# Game camera & light from games/byliny/game.json
CAMERA = {"elev": 55, "az": 0, "px_per_m": 40.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.52 / 0.5592,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#5d7470",
}

# Body landmark heights in Blender Z-up (matching dobrynya_base.glb, height 1.740 m)
HEIGHT = 1.740
COLLAR_BOT_Z = 1.445
COLLAR_TOP_Z = 1.488
PLACKET_BOT_Z = 1.255
PLACKET_X = 0.046          # character's left chest (+X in Blender, facing -Y)
SHOULDER_Z = 1.387
WRIST_CUFF_X = 0.628       # overlaps body_hands boundary (0.605) cleanly
BELT_CENTER_Z = 0.990
BELT_HALF_H = 0.022
HEM_Z = 0.700
HEM_SLIT_TOP_Z = 0.790

PORTKI_TOP_Z = 1.030       # tucked well inside kosovorotka
PORTKI_CROTCH_Z = 0.840
PORTKI_CUFF_Z = 0.340      # 6 cm below body_thighs boundary (0.40)

ONUCHI_BOT_Z = 0.055
ONUCHI_TOP_Z = 0.415       # tucked 7.5 cm inside portki cuff, above body_calves boundary (0.40)
LAPTI_SOLE_Z = 0.000
LAPTI_RIM_Z = 0.082
OBORY_TOP_Z = 0.382

# Hide lists matching art/byliny/hero/split_body_regions.mjs
HIDE_MAP = {
    "kosovorotka": ["body_torso", "body_upper_arms", "body_forearms"],
    "portki": ["body_pelvis", "body_thighs"],
    "lapti": ["body_calves", "body_feet"],
}
