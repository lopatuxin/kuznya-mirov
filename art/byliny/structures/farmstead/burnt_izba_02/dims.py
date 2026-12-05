# Shared dimensions and parts for the Byliny second burned log izba ("Разорённый хутор", Заросший тракт).
# Measured directly from ref/front.png (sil 444x320), ref/right.png (sil 301x320), ref/back.png (sil 444x321)
# scaled to FINIAL_H = 4.90 m (ppm = 65.306 px/m).
# Front long wall faces -Y; intact +X gable faces right.png; collapsed -X gable faces hero_3q.png; +Y back wall faces back.png.

SCENE = "Byliny_BurntIzba02"
SIZE = {"x": 6.80, "y": 4.61, "z": 4.90}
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
BUDGET_TRIS = 32000

# Overall extents & heights (metres, ppm = 65.306 px/m)
FINIAL_H = 4.900            # crossed bargeboard peak on intact +X gable (320 px / 65.306)
RIDGE_H = 4.540             # intact roof ridge top (0.925 * 4.90)
EAVES_HALF_Y = 2.305        # intact roof eaves Y span -2.305..+2.305 (4.61 m)
ROOF_X_RIGHT = 3.380        # intact right eave overhang (+X); bargeboard outer face at +3.40

# Wall footprint (shifted -0.17 m in X so left wall log ends reach -3.40 and right roof overhang reaches +3.40)
FOUND_Z_BOT = 0.000
FOUND_Z_TOP = 0.250         # cobblestone plinth height (5.1% of 4.90 m)
FOUND_X0 = -3.350           # left stone plinth outer X
FOUND_X1 = 3.010            # right stone plinth outer X
FOUND_HALF_Y = 1.820        # stone plinth Y half-depth (width 3.64 m matching right.png 0.781*4.61)

WALL_X_LEFT = -3.080        # centerline of collapsed -X gable log wall
WALL_X_RIGHT = 2.740        # centerline of intact +X gable log wall
WALL_HALF_Y = 1.560         # centerlines of front (-Y) and back (+Y) long log walls
LOG_PROTRUDE_X = 0.310      # corner ends reach -3.39 m (left) and +3.05 m (right)
LOG_PROTRUDE_Y = 0.290      # corner ends reach +-1.85 m along Y (3.70 m matching right.png 0.804*4.61)
LOG_R = 0.114               # standard wall log radius (diam 0.228 m)
SILL_LOG_R = 0.125          # slightly thicker bottom sill log
COURSE_STEP = 0.218         # vertical center-to-center step (notched overlap)
WALL_COURSES = 10           # 10 horizontal courses from Z=0.25 to Z=2.45 m
WALL_TOP_Z = 2.450          # main log wall top in open burned zone
WALL_UPPER_Z = 2.780        # under-eave upper wall plate under intact right roof (meets roof underside Z=2.81)

# Intact right roof geometry (measured from right.png w_profile: slope 1.109 = 47.96 deg)
ROOF_RIDGE_Z = 4.540        # plank upper surface peak at Y=0
ROOF_EAVES_Z = 1.985        # plank upper surface at |Y| = EAVES_HALF_Y (bargeboard tips dip to 1.97 m)
ROOF_SLOPE = (ROOF_RIDGE_Z - ROOF_EAVES_Z) / EAVES_HALF_Y  # 1.1085 (47.95 deg)
ROOF_DECK_THICK = 0.046     # weathered roof board thickness
PURLIN_R = 0.088            # round purlin radius

# Intact roof cap X boundary (diagonal jagged burn-off from eave X=+0.52 to ridge X=+1.08)
ROOF_CAP_EAVES_X = 0.520
ROOF_CAP_RIDGE_X = 1.080
RIDGE_CHAR_X0 = -0.580      # snapped charred ridge pole reaches leftward to u=0.415 (-0.58 m)

# Left collapsed gable stump profile (measured from front.png top_curve u=0.02..0.38)
LEFT_GABLE_PEAK_Z = 3.960   # jagged charred peak at left gable wall X=-3.08

# Front doorway (-Y wall, right of center, under intact roof edge, 1 full log course clear below eaves)
DOOR_X0 = 0.700             # outer left jamb (matches ref/front.png ~0.72 m)
DOOR_X1 = 1.860             # outer right jamb
DOOR_OPEN_X0 = 0.860        # clear doorway left
DOOR_OPEN_X1 = 1.580        # clear doorway right (0.72 m clear; outward-ajar door leaf on right jamb)
DOOR_Z0 = 0.250             # threshold sill top
DOOR_OPEN_Z1 = 1.660        # clear doorway top (leaves 1 full log course below Z=1.985 roof eaves!)
DOOR_FRAME_Z1 = 1.840       # top of heavy lintel beam

# Front broken window (-Y wall, left of center, with 2 crooked broken shutters)
WIN_F_X0 = -1.780
WIN_F_X1 = -0.960
WIN_F_Z0 = 0.800
WIN_F_Z1 = 1.620

# Back broken window (+Y wall, left -X side matching front window half)
WIN_B_X0 = -1.960
WIN_B_X1 = -1.200
WIN_B_Z0 = 0.780
WIN_B_Z1 = 1.580

# Right intact gable (+X wall, centered boarded window + small square attic vent)
WIN_R_Y0 = -0.460
WIN_R_Y1 = 0.460
WIN_R_Z0 = 0.820
WIN_R_Z1 = 1.640
VENT_R_Y0 = -0.170
VENT_R_Y1 = 0.170
VENT_R_Z0 = 3.160
VENT_R_Z1 = 3.520

# Left collapsed gable (-X wall, boarded window + small charred upper vent visible in hero_3q.png)
WIN_L_Y0 = -0.440
WIN_L_Y1 = 0.440
WIN_L_Z0 = 0.800
WIN_L_Z1 = 1.560

# Interior floor level
FLOOR_Z = 0.420

ROLE_COLOURS = {
    "log": "#7d7261",
    "log_end": "#948874",
    "plank": "#857a69",
    "timber": "#6b6153",
    "char_wood": "#292624",
    "iron": "#323336",
    "stone": "#6e6c65",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)


PARTS = {
    "walls": {
        "what": "cobblestone plinth foundation (Z=0..0.25, X=-3.35..+3.01, Y=-1.82..+1.82), 10 courses of notched round horizontal logs (WALL_X_LEFT=-3.08, WALL_X_RIGHT=+2.74, WALL_HALF_Y=1.56, protruding corner ends to -3.39/+3.05 and +-1.85) cleanly split around front doorway, front/back broken windows, and both gable windows, with upper plate courses reaching Z=2.78 under the intact right roof (X>0.40) and ragged charred upper rim on the burned left/center section; intact stepped triangular round-log gable at +X rising to Z=4.44 (with square attic vent cutout Y=-0.17..+0.17, Z=3.16..3.52); heavily burned, asymmetrically collapsed jagged triangular log gable at -X peaking around Z=3.96 near the ridge and stepping down sharply with charred snapped ends (plus small charred upper vent cutout visible in hero_3q.png)",
        "region": {
            "front": (-3.42, 3.08, 0.00, 2.50),
            "right": (-1.90, 1.90, 0.00, 4.50),
            "back": (-3.08, 3.42, 0.00, 2.50),
        },
        "size": {"x": 6.46, "y": 3.72, "z": 4.46},
        "touches": ["openings", "interior", "roof"],
        "need": 0.90,
    },
    "openings": {
        "what": "front heavy timber doorway frame (X=0.60..1.88, Z=0.25..2.14) with low rough stone threshold sill projecting at Y=-1.85 (no tall porch stairs) and battered weathered plank door with iron strap hinges & ring handle swung ~62 deg outward on the right jamb; front broken window frame (X=-1.78..-0.96, Z=0.80..1.62) with shattered charred mullions and two crooked charred shutters hanging on left & right; right gable boarded window (Y=-0.46..+0.46, Z=0.82..1.64) with 3 nailed crooked horizontal planks + attic vent frame; left gable boarded window (Y=-0.44..+0.44, Z=0.80..1.56); back charred broken window frame (X=-1.96..-1.20, Z=0.78..1.58)",
        "region": {
            "front": (0.55, 1.95, 0.00, 2.20),
            "right": (-0.50, 0.50, 0.78, 1.70),
            "back": (1.15, 2.00, 0.75, 1.62),
        },
        "size": {"x": 5.95, "y": 3.85, "z": 3.55},
        "touches": ["walls", "interior"],
        "need": 0.85,
    },
    "interior": {
        "what": "charred timber plank floor on joists (Z=0.42 inside X=-2.96..+2.62, Y=-1.44..+1.44) plus sealed dark charred crawlspace subfloor below Z=0.28 so zero sky/ground holes appear anywhere; low circular/polygonal ruined rough cobblestone hearth ring/stove base (X=-0.65..+0.30, Y=-0.70..+0.20, Z=0.42..1.18, matching hero_3q.png); fallen diagonal charred rafters, beams and broken plank debris resting inside the dark burned hollow cavity",
        "region": {},
        "size": {"x": 5.58, "y": 2.88, "z": 1.75},
        "touches": ["walls", "openings"],
        "need": 0.0,
    },
    "roof": {
        "what": "asymmetric steep 48-deg gable roof on the intact right third (X=+0.52..+3.38 eaves, X=+1.08..+3.38 ridge, Y=-2.305..+2.305, Z=1.985..4.540): weathered vertical roof planks with jagged charred burn-off edges along the central breach, heavy crossed gable bargeboards at +X (X=+3.36) crossing to finial peak Z=4.90 m, intact ridge pole and purlins projecting out of the intact roof into the central void to X=-0.58 m (Z=4.35 m) supported by 4–5 blackened charred broken rafters and cross-laths matching front.png, back.png and hero_3q.png",
        "region": {
            "front": (-0.65, 3.42, 1.96, 4.92),
            "right": (-2.34, 2.34, 1.96, 4.92),
            "back": (-3.42, 0.65, 1.96, 4.92),
        },
        "size": {"x": 4.02, "y": 4.62, "z": 2.95},
        "touches": ["walls"],
        "need": 0.88,
    },
}
