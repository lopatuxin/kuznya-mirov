# Shared dimensions and parts for the Byliny farmstead modular pole fence section ("Разорённый хутор").
# Measured directly from ref/front.png (sil 551x291), ref/left.png (sil 85x287), ref/back.png (sil 550x284)
# scaled to TOTAL_H = 1.50 m (ppm = 194.0 px/m -> width 2.84 m, depth 0.44 m).
# Rails mount on the FRONT (-Y) face of the posts; -X left.png shows post on image left (+Y) and rails on image right (-Y).

SCENE = "Byliny_FarmsteadFence"
SIZE = {"x": 2.84, "y": 0.44, "z": 1.50}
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
BUDGET_TRIS = 10000

TOTAL_H = 1.500             # tallest post top (291 px / 194.0)
TOTAL_W = 2.840             # rail tip-to-tip span (-1.42..+1.42 m)
TOTAL_D = 0.438             # depth in left.png (-0.219..+0.219 m)

# Post Y centerline (measured from left.png w_profile: post occupies v=0.169..0.663 -> Y=+0.145..-0.071)
POST_Y = 0.037
POST_THICK = 0.212          # rough post diameter / width (~0.21 m)

# 3 Posts: (x_bottom, x_top, height) measured from front.png
POST_SPECS = [
    (-1.062, -1.062, 1.500),  # left post
    (-0.055,  0.025, 1.485),  # center post (slight rustic rightward lean ~3 deg)
    ( 0.974,  0.974, 1.490),  # right post
]

# 3 Horizontal split-pine rails mounted on FRONT (-Y) face of posts (measured from front.png rails_z_norm)
RAIL_Y_BACK = -0.068        # flush into front face of posts (Y=-0.069)
RAIL_Y_FRONT = -0.194       # front face of split-pine rails (thickness 0.126 m)
RAIL_X0 = -1.415            # overhanging left chopped tip
RAIL_X1 = 1.415             # overhanging right tapered tip
RAIL_SPECS = [
    (0.422, 0.155),         # bottom rail (Z center, height)
    (0.760, 0.168),         # middle rail
    (1.088, 0.162),         # top rail
]

ROLE_COLOURS = {
    "log": "#7d7261",
    "log_end": "#948874",
    "plank": "#857a69",
    "timber": "#6b6153",
    "rope": "#8c7f68",
    "stone": "#6e6c65",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)


PARTS = {
    "posts": {
        "what": "three stout rough-hewn weathered vertical pine fence posts (thickness ~0.21 m, Y=+0.037 m, heights 1.50/1.485/1.49 m at X=-1.062, leaning -0.055->+0.025, and +0.974) with chipped hand-chopped irregular tops and tight clusters of 3–4 small rough grey fieldstones (Z=0..0.15 m) wedged around each post base",
        "region": {
            "front": (-1.22, 1.15, 0.00, 1.50),
            "left": (-0.09, 0.22, 0.00, 1.50),
            "back": (-1.15, 1.22, 0.00, 1.50),
        },
        "size": {"x": 2.38, "y": 0.42, "z": 1.50},
        "touches": ["rails"],
        "need": 0.88,
    },
    "rails": {
        "what": "three horizontal rough-hewn split-pine rails (Z=0.422, 0.760, 1.088 m, height ~0.16 m, Y=-0.194..-0.068 m flush against the front face of the posts, spanning X=-1.415..+1.415 m with chopped tapered overhanging ends), 3 round wooden pegs/dowels pinning the rails into the leaning center post, and 6 X-crossed twisted bast/hemp rope lashings wrapping tightly around the left and right post-rail joints",
        "region": {
            "front": (-1.42, 1.42, 0.32, 1.22),
            "left": (-0.22, -0.05, 0.32, 1.22),
            "back": (-1.42, 1.42, 0.32, 1.22),
        },
        "size": {"x": 2.84, "y": 0.38, "z": 0.90},
        "touches": ["posts"],
        "need": 0.88,
    },
}
