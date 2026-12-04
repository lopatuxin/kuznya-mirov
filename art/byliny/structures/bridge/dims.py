# Shared dimensions and parts for the Byliny wooden road bridge ("Заросший тракт").
# Vertical & front-X landmarks measured directly from ref/front.png (610 x 192 px)
# and ref/right.png (637 x 192 px) scaled to TOTAL_H = 3.12 m (ppm = 61.54 px/m),
# so deck top sits at local Z = 2.22 m (= world +0.36 m when placed at z = -1.86 m).

SCENE = "Byliny_Bridge"
SIZE = {"x": 9.92, "y": 16.00, "z": 3.12}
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
BUDGET_TRIS = 30000

# Overall extents (metres) — front.png exact aspect: 610/192 * 3.12 = 9.9125 m
BRIDGE_W_TOTAL = 9.92       # outer knee-brace outrigger tips (front.png exact 100% span)
DECK_W = 8.96               # transverse deck plank width (X = -4.48 .. +4.48)
BRIDGE_L = 16.00            # total north-south span across stream (Y = -8.00 .. +8.00)
TOTAL_H = 3.12              # pier feet Z=0.00 to post cap Z=3.12

# Vertical landmarks (from front.png & right.png row profile, frac * 3.12 m)
# Clean structural stack-up (zero interpenetration between stringers, outriggers & planks):
#   Piers/Cribs 0.000..1.765 -> Stringers 1.760..2.010 -> Cross-bearers/Outriggers 2.005..2.105 -> Planks 2.100..2.225
Z_BASE = 0.000              # lowest vertex of piers & abutments (world -1.86 m)
Z_CAP_BOT = 1.495           # top of pier pilings / bottom of pier cap beam (47.9% H)
Z_CAP_TOP = 1.765           # top of cap beam & log-crib abutments / bottom of stringers (56.6% H)
Z_STR_TOP = 2.010           # top of 7 round longitudinal stringer logs (diam 0.25 m)
Z_OUTRIG_BOT = 2.005        # bottom of transverse outriggers & intermediate cross-beams (5 mm seat on stringers)
Z_OUTRIG_TOP = 2.105        # top of transverse outriggers & intermediate cross-beams (cleanly below planks!)
Z_DECK_BOT = 2.100          # underside of main transverse deck planks (5 mm seat on cross-beams; 12.5 cm thick!)
Z_DECK_TOP = 2.225          # walkable top surface of deck planks (71.3% H -> world +0.365 m)
Z_CURB_TOP = 2.455          # top of wheel-guard curb beams (78.7% H)
Z_RAIL_BOT = 2.800          # bottom of horizontal top rail (89.7% H)
Z_RAIL_TOP = 2.960          # top of horizontal top rail (94.9% H)
Z_POST_TOP = 3.120          # top of chamfered square guard posts (100% H = +0.895 m above deck)

# Transverse X coordinates (symmetric about X = 0, read directly from front.png fracs * 9.92 m)
# front_foot_x_fracs centers: 0.123, 0.249, 0.375, 0.498, 0.625, 0.749, 0.876 -> spacing 1.245 m
PILING_XS = [-3.74, -2.49, -1.25, 0.00, 1.25, 2.49, 3.74]
PILING_R = 0.190            # round piling radius (~0.38 m diam, matches front.png ~4% W)
STRINGER_R = 0.126          # round stringer radius (~0.252 m diam, spans Z 1.760..2.012 m)
CAP_HALF_X = 4.18           # cap beam half-width = 4.18 m (total 8.36 m, front.png 84.3% W)
CAP_THICK_Y = 0.38          # cap beam thickness along Y

CURB_X = 3.845              # center X of left/right wheel-guard curb beams (measured on ref/front.png, flush with posts)
CURB_W = 0.28               # chunky curb beam width (clear roadway = 2*(3.845-0.14) = 7.41 m > 6 m road)
CURB_H = Z_CURB_TOP - Z_DECK_TOP

POST_X = 4.10               # center X of guard posts (measured on ref/front.png: |X| = 3.99..4.21 m)
POST_SIZE = 0.22            # sturdy chamfered square post 0.22 x 0.22 m
OUTRIGGER_HALF_X = 4.96     # outrigger cross-bearer ends at X = +-4.96 m (9.92 m total)
OUTRIGGER_W = 0.24          # outrigger beam width along Y

# Longitudinal Y coordinates (symmetric about Y = 0)
ABUT_Y_OUT = 7.98           # outer face of north/south log-crib abutments
ABUT_Y_IN = 5.26            # inner river-facing wall of log-crib abutments (length 2.72 m each)
# Twin bank log-crib wings (matching hero_3q.png & keeping open center channel visible in front view)
ABUT_WING_X_IN = 1.68       # inner face of left/right log-crib wings
ABUT_WING_X_OUT = 3.92      # outer log wall centerline (protruding ends reach ~4.10 m inside CAP_HALF_X)

PIER_YS = [-2.18, 2.18]     # Y centers of the two mid-stream timber trestle piers
POST_YS = [-6.12, -3.06, 0.00, 3.06, 6.12]   # 5 guard post stations per side (right.png rhythm)
END_BRACE_FOOT_Y = 7.42     # where end longitudinal diagonal braces land on the deck/curb

ROLE_COLOURS = {
    "log": "#6c6152",
    "log_end": "#4e4438",
    "plank": "#7d715f",
    "timber": "#756856",
    "iron": "#323336",
}


def M(role):
    return mat(f"{SCENE}_{role}", ROLE_COLOURS.get(role, "#808080"), 0.88)


PARTS = {
    "abutments": {
        "what": "north and south notched round-log crib bank abutments (twin left/right log cribs with flush top Y-wall sill plate up to Z=1.765 m, outer overhangs <= +-3.93 m, timber/log infill, X-braced center bay)",
        "region": {
            "front": (-4.30, 4.30, 0.00, 1.80),
        },
        "size": {"x": 7.86, "y": 16.00, "z": 1.765},
        "touches": ["deck"],
        "need": 0.88,
    },
    "piers": {
        "what": "two mid-stream timber pile-bent piers at Y=+-2.18 m: 7 round vertical pilings each, heavy horizontal cap beam Z=1.495..1.765 m, 3 bays of front/back offset diagonal X-bracing timbers, forged iron bolts",
        "region": {
            "front": (-4.30, 4.30, 0.00, 1.80),
        },
        "size": {"x": 8.36, "y": 4.90, "z": 1.765},
        "touches": ["deck"],
        "need": 0.88,
    },
    "deck": {
        "what": "7 massive round longitudinal stringer logs (Z=1.760..2.010 m), 5 transverse outrigger cross-bearers (Z=2.005..2.105 m, width 9.92 m) + 12 intermediate cross-bearers, 56 subdivided rough-hewn beveled transverse oak deck planks (Z=2.100..2.225 m, width 8.96 m, 8 mm seams, natural jitter) and short beveled approach lips at Y=+-8.0 m",
        "region": {
            "front": (-5.00, 5.00, 1.74, 2.26),
        },
        "size": {"x": 9.92, "y": 16.00, "z": 0.46},
        "touches": ["abutments", "piers", "railings"],
        "need": 0.90,
    },
    "railings": {
        "what": "left/right heavy wheel-guard curb beams with post-clear forged iron U-straps and bolt heads (Z=2.225..2.455 m), 10 chamfered square guard posts (Z=2.020..3.120 m at X=+-4.10 m), 2 horizontal top rail beams cleanly mortised into end posts (Z=2.800..2.960 m), 10 outer lateral knee braces to outrigger ends X=+-4.88 m, and 4 longitudinal end braces with bent L-strap base shoes",
        "region": {
            "front": (-5.00, 5.00, 2.26, 3.16),
        },
        "size": {"x": 9.80, "y": 15.20, "z": 1.13},
        "touches": ["deck"],
        "need": 0.88,
    },
}
