ASSET       starter_outfit (kosovorotka, portki, lapti) — modular starter Slavic clothing for Dobrynya Nikitich in "За Калиновым мостом"
VIEWS       ref_sheet_v1.jpg (orthographic 3-view turnaround: front A-pose, left-facing side profile, back A-pose on shared ground line, approved by owner 2026-12-03)
SIZE        Fitted directly to Dobrynya's base body games/byliny/models/dobrynya_base.glb (height 1.740 m, T-pose wingspan 1.752 m, depth 0.355 m)
PROPORTIONS - Standing collar: Z 1.445..1.488 m (3.5 cm overlap above body_torso boundary Z=1.45 m)
            - Left-offset placket (косоворотка): X +0.032..+0.068 m, Z 1.255..1.485 m with wooden button at Z=1.435 m
            - Sleeves: shoulder cap |X| 0.21..0.45 m, tapering forearm |X| 0.45..0.628 m (2.3 cm overlap over body_hands boundary |X|=0.605 m)
            - Waist belt (пояс): Z 0.968..1.012 m, knotted at left hip (X=+0.175 m, Y=-0.06 m), two hanging tails down to Z=0.66 m
            - Kosovorotka hem (подол): Z 0.700 m (mid-upper thigh), flared cleanly outside portki, side hem slits Z 0.700..0.790 m
            - Portki trousers: waist Z 1.030 m (tucked well under shirt) down to knee-bloused cuffs at Z 0.340 m (6 cm below body_thighs boundary Z=0.40 m)
            - Onuchi (footwraps): spiral wrapped cloth from Z 0.055 m up to Z 0.415 m (overlapping inside portki cuff 0.34..0.415 m, covering body_calves boundary Z=0.40 m)
            - Lapti (bast shoes): Z 0.000..0.090 m grounded flat at Z=0.000 m, contoured around Dobrynya's feet (length ~0.30 m, width ~0.14 m)
            - Obory (criss-cross ties): 3D cords wrapping in 3 X-crosses from shoe side eyelets (Z=0.075 m) up to top knot band (Z=0.380 m)
PARTS       1. kosovorotka: surface-fitted belted tunic with standing collar, offset left placket + wooden button, fitted sleeves + cuffs, flared pleated hem with side slits, 3D braided waist belt + left-hip knot + hanging tails; hides body_torso, body_upper_arms, body_forearms
            2. portki: surface-fitted homespun trousers with tailored crotch gusset, soft thigh/knee creases, and bloused cuffs tucked into onuchi; hides body_pelvis, body_thighs
            3. lapti: contoured woven bast shoes grounded at Z=0 + layered spiral onuchi footwraps + 3D criss-cross obory ties; hides body_calves, body_feet
SILHOUETTE  1. Belted mid-thigh tunic flare with side slits and hanging braided belt tails on the left hip
            2. Crisp crimson-red geometric embroidery trim at collar, left chest slit, cuffs, and hem
            3. Moderately loose earthy portki blousing cleanly over the wrapped light-grey onuchi below the knees
            4. Woven warm-tan bast shoes with criss-crossing dark obory cords up the lower shins
MATERIALS   kosovorotka (Linen #CFC5B2 + crimson Slavic geometric embroidery #8B2621 + Rope001 red-ochre belt #8E2C22/#B5783A + Wood059 button), portki (Linen #524A3E matte coarse homespun), lapti (woven tan bark Wood033/Bark002 #8E673E + Linen onuchi #B8B0A0 + Rope001/Leather031 dark brown obory #3F2D22)
TARGET      Kuznya Mirov (wgpu/glTF .glb, Phase 67 outfit + hide), ortho camera pitch 55 deg, 40 px/m, ~3000-4500 tris per garment, baked 1024x1024 PBR atlas (albedo + ORM + normal) per garment, rigged to Dobrynya's exact mixamorig skeleton (no embedded animations)
INFERRED    Exact cloth clearance offsets over T-pose musculature (10-22 mm torso/arms, 32-48 mm flared hem, 18-34 mm portki thighs), exact woven bast-strip spacing (~16 mm diagonal bands), and smooth skirt/belt-tail skin weight blending for run/walk stride clearance.
