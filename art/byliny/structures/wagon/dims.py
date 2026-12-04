# Shared dimensions and parts for the Byliny raided merchant wagon ("Заросший тракт").
# Measured directly from ref/front.png (231x286), ref/right.png (623x287), ref/back.png (229x285)
# scaled to TOTAL_H = 2.35 m (ppm = 121.7 px/m). Front faces -Y; +X flank matches right.png.

SCENE = "Byliny_Wagon"
SIZE = {"x": 1.90, "y": 5.10, "z": 2.35}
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
BUDGET_TRIS = 26000

# Overall extents (metres)
WAGON_W = 1.90              # hub cap to hub cap (X = -0.95..+0.95)
WAGON_L = 5.10              # front shaft tips (-2.55) to rear bumper (+2.55)
TOTAL_H = 2.35              # ground Z=0.00 to canopy hoop crests Z=2.35

# Wheels & undercarriage (from right.png & front.png)
WHEEL_R_F = 0.465           # front wheel outer radius (diam 0.93 m, top Z=0.93 m)
WHEEL_R_R = 0.480           # rear wheel outer radius (diam 0.96 m, top Z=0.96 m — matches front/back refs!)
WHEEL_RIM_W = 0.110         # wheel tire width along X
WHEEL_X = 0.788             # wheel centerline |X| (outer face 0.843 m, inner face 0.733 m)
HUB_OUT_X = 0.945           # outer tip of hub cap |X| (total span 1.890 m)
Y_WHEEL_F = -0.105          # front axle Y center
Y_WHEEL_R = 2.015           # rear axle Y center
Z_AXLE_F = WHEEL_R_F        # 0.465 m
Z_AXLE_R = WHEEL_R_R        # 0.480 m

# Twin front shafts (оглобли) resting on ground at front
Y_SHAFT_TIP = -2.545        # front shaft tip Y (right.png f=0.001)
X_SHAFT_TIP = 0.378         # front shaft tip |X| (matched directly to diff_front.png)
Z_SHAFT_TIP = 0.040         # shaft centerline Z at tip (bottom sits on Z=0.000)
Y_SHAFT_ROOT = 0.250        # where shafts tie into under-carriage cross-bar behind front axle
X_SHAFT_ROOT = 0.525        # shaft |X| at front axle/frame attachment
Z_SHAFT_ROOT = 0.615        # shaft Z at front frame bracket

# Slatted wooden wagon box (кузов)
Y_BOX_F = -0.540            # front wall of wagon box (right.png f=0.394)
Y_BOX_R = 2.535             # rear wall/tailgate of wagon box (right.png f=0.996)
Y_FOOT_F = -0.760           # projecting front footboard front edge (right.png f=0.351)
Z_BED_BOT = 0.715           # underside of bed sills/floor
Z_BED_FLOOR = 0.785         # walkable interior floor top
Z_BOX_TOP = 1.245           # top of wooden side rails (53% H)
BOX_HALF_X_BOT = 0.655      # bottom half-width of wooden box (clear of inner wheel face 0.733)
BOX_HALF_X_TOP = 0.755      # flared top half-width of wooden box (front.png z=50% span=0.801)
STANCHION_YS = [-0.50, -0.02, 0.61, 1.31, 1.96, 2.49]  # 6 outer vertical side ribs matching right.png

# Arched wooden hoops & torn canvas canopy (тент)
HOOP_YS = [-0.460, 0.450, 1.490, 2.435]   # 4 hoop crests measured directly on right.png z=99%
HOOP_Z_BASE = 1.200         # hoops socket into side rail inside box
HOOP_Z_TOP = 2.348          # peak arch height (canopy outer skin reaches 2.350 m)
CANOPY_HALF_X = 0.752       # canopy shoulder width at side rail (matched to diff_front.png)
CANOPY_HEM_Z = 1.165        # lower scalloped hem of canvas draping over side rail

ROLE_COLOURS = {
    "plank": "#7d715f",
    "timber": "#6c6152",
    "iron": "#323336",
    "canvas": "#9c8f76",
    "rope": "#8c7a5c",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)


PARTS = {
    "undercarriage": {
        "what": "4 ten-spoke wooden wheels with forged iron tires and protruding turned hubs (front R=0.46 m at Y=-0.12, rear R=0.485 m at Y=1.97, |X|=0.80 m), front and rear axles with iron straps, fifth-wheel bolster/reach beam, and twin angled front shafts reaching ground at Y=-2.545 m",
        "region": {
            "front": (-0.98, 0.98, 0.00, 0.98),
            "right": (-2.56, 2.54, 0.00, 0.98),
            "back": (-0.98, 0.98, 0.00, 0.98),
        },
        "size": {"x": 1.90, "y": 5.05, "z": 0.97},
        "touches": ["body"],
        "need": 0.85,
    },
    "body": {
        "what": "flared rough-hewn plank wagon bed and side walls (Y=-0.56..2.485 m, Z=0.715..1.245 m), projecting front driver footboard (Y=-0.775..-0.54), 6 exterior vertical stanchions per side, front wall with 2 iron straps, hinged rear tailgate with 2 tapered iron straps and corner latches, forged corner brackets, and zig-zag hemp rope lacing along both side rails",
        "region": {
            "front": (-0.82, 0.82, 0.68, 1.28),
            "right": (-0.80, 2.54, 0.68, 1.28),
            "back": (-0.82, 0.82, 0.68, 1.28),
        },
        "size": {"x": 1.56, "y": 3.28, "z": 0.56},
        "touches": ["undercarriage", "canopy"],
        "need": 0.88,
    },
    "canopy": {
        "what": "4 bent-wood arched hoops (Y=-0.475, 0.43, 1.47, 2.395 m, crest Z=2.345 m) with interior longitudinal wooden battens, thick double-walled weathered burlap canopy sagging smoothly between hoops with tension folds, parted A-frame front curtain, open rear arch with tattered left flap, and jagged hole torn on +X flank between hoops 2 and 3 exposing hoop 3 inside",
        "region": {
            "front": (-0.82, 0.82, 1.12, 2.36),
            "right": (-0.60, 2.52, 1.12, 2.36),
            "back": (-0.82, 0.82, 1.12, 2.36),
        },
        "size": {"x": 1.56, "y": 3.04, "z": 1.22},
        "touches": ["body"],
        "need": 0.90,
    },
}
