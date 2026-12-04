# Build the v4 showcase sample cliff ("cliff_corner_01") in live Blender scene `Byliny_Cliff_Sample`:
#   - Tall monumental vertical rock pilasters with shared geological dip & deep shadow clefts
#   - Clean continuous lush green forest plateau on top (Z ~ 6.2 m) + front-left lower green
#     terrace (Z ~ 3.1 m), with outer rocky rim bevels framing the grass cleanly without slicing
#     the grassy floor into stepping-stones (matching overview_v1.jpg!)
#   - Asymmetrical clustered angular base talus boulders
#   - Zero warnings, zero coplanar overlaps, strictly Z >= 0.0

import math
import os
import sys
import bpy

ASSET_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else r"c:\projects\kuznya-mirov\art\byliny\environment\cliffs"
if ASSET_DIR not in sys.path:
    sys.path.insert(0, ASSET_DIR)

import dims
import rock_gen


def build_sample(sc=None):
    sc = sc or scene_for(dims.SCENE)
    col = coll(sc, "MODEL")
    clear(col)

    m_stone = mat(f"{dims.SCENE}_stone", dims.ROLE_COLOURS["stone"], rough=0.92)
    m_boulder = mat(f"{dims.SCENE}_boulder", dims.ROLE_COLOURS["boulder"], rough=0.92)
    m_turf = mat(f"{dims.SCENE}_turf", dims.ROLE_COLOURS["turf"], rough=0.96)

    # Shared geological bedding dip across the massif
    DIP = (0.042, -0.022)

    created = []

    # ------------------------------------------------------------------
    # 1. MAIN UPPER CLIFF WALL (Z = 0..6.15 m)
    #    12 interlocking tall vertical rock pilasters forming a jagged
    #    promontory canyon wall. Heights carefully terraced around 5.85..6.16 m
    #    so the continuous green forest plateau sits cleanly on top while
    #    chiseled stone rims peek naturally around the jagged perimeter!
    # ------------------------------------------------------------------
    upper_specs = [
        ("BCS_col_w4",     (-5.15,  1.55), 1.38, 1.88, 5.72, 2, (-0.42, -0.91), 111),
        ("BCS_col_w3",     (-3.75,  1.10), 1.48, 2.02, 5.94, 2, (-0.28, -0.96), 112),
        ("BCS_col_w2",     (-2.45,  0.65), 1.22, 1.92, 5.98, 2, (-0.15, -0.99), 113),
        ("BCS_col_w1",     (-1.25,  0.90), 1.28, 1.98, 5.92, 3, (-0.05, -1.00), 114),
        # HERO monumental central promontory buttresses
        ("BCS_col_hero_l", ( 0.05,  0.15), 1.50, 2.25, 6.00, 2, ( 0.05, -1.00), 115),
        ("BCS_col_hero_r", ( 1.45, -0.25), 1.62, 2.30, 6.04, 2, ( 0.22, -0.98), 126),
        ("BCS_col_e1",     ( 2.75,  0.45), 1.28, 2.02, 5.96, 3, ( 0.32, -0.95), 117),
        ("BCS_col_e2",     ( 3.90,  0.90), 1.46, 1.96, 5.86, 2, ( 0.45, -0.89), 118),
        ("BCS_col_e3",     ( 5.05,  1.65), 1.36, 1.82, 5.36, 2, ( 0.58, -0.81), 129),
        # Solid rear canyon backing pillars cradling the back of the upper plateau
        ("BCS_back_w",     (-3.00,  2.75), 2.58, 1.62, 5.92, 1, (-0.15,  0.99), 120),
        ("BCS_back_c",     ( 0.20,  2.85), 2.68, 1.68, 5.96, 1, ( 0.00,  1.00), 121),
        ("BCS_back_e",     ( 3.25,  2.65), 2.42, 1.64, 5.88, 1, ( 0.20,  0.98), 122),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in upper_specs:
        bm = rock_gen.make_stacked_pilaster(
            center=xy,
            rx=rx,
            ry=ry,
            total_h=h,
            seed=seed,
            tiers=tiers,
            dip=DIP,
            front_dir=fdir,
            bevel_width=0.048,
        )
        o = obj_from_bm(name, bm, col, [m_stone])
        created.append(o.name)

    # ------------------------------------------------------------------
    # 2. LOWER FRONT-LEFT TERRACE SHELF (Z = 0..3.05 m)
    # ------------------------------------------------------------------
    lower_specs = [
        ("BCS_sh_w3", (-5.10, -0.45), 1.28, 1.48, 2.78, 2, (-0.42, -0.91), 211),
        ("BCS_sh_w2", (-3.80, -1.30), 1.40, 1.62, 2.94, 2, (-0.22, -0.98), 212),
        ("BCS_sh_w1", (-2.42, -1.62), 1.30, 1.62, 2.98, 2, (-0.06, -1.00), 213),
        ("BCS_sh_c",  (-1.18, -1.35), 1.18, 1.48, 2.86, 2, ( 0.14, -0.99), 214),
        ("BCS_sh_in", (-0.15, -1.00), 0.96, 1.16, 2.24, 1, ( 0.28, -0.96), 215),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in lower_specs:
        bm = rock_gen.make_stacked_pilaster(
            center=xy,
            rx=rx,
            ry=ry,
            total_h=h,
            seed=seed,
            tiers=tiers,
            dip=DIP,
            front_dir=fdir,
            bevel_width=0.044,
        )
        o = obj_from_bm(name, bm, col, [m_stone])
        created.append(o.name)

    # ------------------------------------------------------------------
    # 3. RIGHT STEPPED CRAG BUTTRESS (Z = 0..4.28 m -> 3.22 m -> 2.14 m)
    # ------------------------------------------------------------------
    buttress_specs = [
        ("BCS_but_1", ( 2.55, -1.35), 1.35, 1.40, 4.28, 2, ( 0.25, -0.97), 311),
        ("BCS_but_2", ( 3.90, -0.85), 1.30, 1.35, 3.22, 2, ( 0.40, -0.92), 312),
        ("BCS_but_3", ( 1.40, -2.05), 1.10, 1.05, 2.66, 1, ( 0.12, -0.99), 313),
        ("BCS_but_4", ( 4.95,  0.15), 1.15, 1.25, 2.14, 1, ( 0.62, -0.78), 314),
    ]
    for name, xy, rx, ry, h, tiers, fdir, seed in buttress_specs:
        bm = rock_gen.make_stacked_pilaster(
            center=xy,
            rx=rx,
            ry=ry,
            total_h=h,
            seed=seed,
            tiers=tiers,
            dip=DIP,
            front_dir=fdir,
            bevel_width=0.044,
        )
        o = obj_from_bm(name, bm, col, [m_stone])
        created.append(o.name)

    # ------------------------------------------------------------------
    # 4. ASYMMETRICAL CLUSTERED BASE TALUS (7 angular wedges)
    # ------------------------------------------------------------------
    boulder_specs = [
        ("BCS_talus_c1", ( 0.25, -2.40), 1.18, 0.95, 1.48, 411),
        ("BCS_talus_c2", (-0.75, -2.65), 0.62, 0.54, 0.72, 412),
        ("BCS_talus_w1", (-4.45, -2.20), 1.05, 0.85, 1.25, 413),
        ("BCS_talus_w2", (-3.40, -2.80), 0.56, 0.46, 0.54, 414),
        ("BCS_talus_e1", ( 3.15, -2.45), 0.96, 0.78, 1.12, 415),
        ("BCS_talus_e2", ( 4.45, -1.75), 0.78, 0.66, 0.88, 416),
        ("BCS_talus_e3", ( 2.25, -2.95), 0.48, 0.40, 0.44, 417),
    ]
    for name, xy, rx, ry, h, seed in boulder_specs:
        bm = rock_gen.make_angular_boulder(center=xy, rx=rx, ry=ry, h=h, seed=seed, dip=DIP)
        o = obj_from_bm(name, bm, col, [m_boulder])
        created.append(o.name)

    # ------------------------------------------------------------------
    # 5. RUGGED CRAGGY FOREST-FLOOR MOSS & EARTH TERRACES
    #    Nestled cleanly FLUSH inside the jagged rocky cliff brink (ZERO
    #    overhanging coaster lip, ZERO puffy dome!), broken by emerging
    #    weathered grey bedrock outcrops & real 3D grass/fern tufts.
    # ------------------------------------------------------------------
    upper_bed_xy = [
        (-4.80,  1.40),
        (-3.65,  0.65),
        (-2.25,  0.25),
        (-1.15,  0.45),
        ( 0.05, -0.35),
        ( 1.40, -0.75),
        ( 2.65,  0.05),
        ( 3.70,  0.75),
        ( 3.90,  2.30),
        ( 2.65,  3.30),
        ( 0.15,  3.50),
        (-2.65,  3.35),
        (-4.50,  2.45),
    ]
    bm_bed_hi = rock_gen.make_embedded_turf_bed(
        outline_xy=upper_bed_xy,
        top_z=6.03,
        embed_depth=2.0,
        dip=(0.008, -0.012),
        hummock_amp=0.08,
        edge_bevel=0.24,
        subdiv_rings=5,
        crag_amp=0.055,
        max_edge=0.58,
        seed=517,
    )
    o = obj_from_bm("BCS_turf_upper", bm_bed_hi, col, [m_turf])
    created.append(o.name)

    lower_bed_xy = [
        (-4.60, -0.65),
        (-3.65, -1.70),
        (-2.25, -1.90),
        (-1.20, -1.35),
        (-1.40, -0.20),
        (-3.15,  0.00),
        (-4.45, -0.10),
    ]
    bm_bed_lo = rock_gen.make_embedded_turf_bed(
        outline_xy=lower_bed_xy,
        top_z=2.99,
        embed_depth=1.4,
        dip=(0.012, -0.012),
        hummock_amp=0.05,
        edge_bevel=0.20,
        subdiv_rings=4,
        crag_amp=0.042,
        max_edge=0.50,
        seed=512,
    )
    o = obj_from_bm("BCS_turf_lower", bm_bed_lo, col, [m_turf])
    created.append(o.name)

    # ------------------------------------------------------------------
    # 6. EMERGING WEATHERED BEDROCK SLABS (low fractured strata poking
    #    naturally through the mossy forest soil — NOT loose round stones!)
    # ------------------------------------------------------------------
    top_slab_specs = [
        ("BCS_top_slab_1", (-2.65,  1.25, 5.96), 1.15, 0.78, 0.24, 611),
        ("BCS_top_slab_2", ( 1.80,  0.50, 5.98), 1.02, 0.72, 0.22, 612),
        ("BCS_top_slab_3", ( 0.10,  2.20, 5.97), 1.25, 0.84, 0.19, 613),
        ("BCS_top_slab_4", (-0.85,  0.55, 5.96), 0.68, 0.50, 0.16, 614),
        ("BCS_top_slab_5", ( 3.10,  1.90, 5.94), 0.92, 0.66, 0.21, 615),
        ("BCS_top_slab_6", (-3.50, -1.05, 2.95), 0.72, 0.54, 0.18, 616),
        ("BCS_top_slab_7", (-1.95, -1.50, 2.97), 0.52, 0.40, 0.14, 617),
    ]
    for name, xyz, rx, ry, ph, seed in top_slab_specs:
        bm = rock_gen.make_top_rock_slab(center_xyz=xyz, rx=rx, ry=ry, protrude_h=ph, seed=seed, dip=DIP)
        o = obj_from_bm(name, bm, col, [m_boulder])
        created.append(o.name)

    return {
        "scene": sc.name,
        "objects": created,
        "count": len(created),
        "bounds": bounds(created),
    }


if __name__ == "__main__":
    result = build_sample()
