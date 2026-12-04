# Raided Merchant Wagon (`merchant_wagon.glb`) — Byliny ("Заросший тракт")

## SUBJECT
A raided Slavic merchant covered wagon (`купеческая телега / кибитка`) from the convoy ambushed along "Заросший тракт" (`P1 Обоз`), matching approved 4-view reference sheet `ref/wagon_sheet_v1.jpg` (`front.png`, `right.png`, `back.png`, `hero_3q.png`).

## REAL SIZE
- Width X: `1.90 m` (wheel hub cap to wheel hub cap; outer tires `1.69 m`, canopy `1.50 m`)
- Length Y: `5.10 m` (front shaft tips resting on ground at `Y = -2.55 m` to rear tailgate/bumper at `Y = +2.55 m`; wagon box & canopy `3.04 m`, `Y = -0.56..+2.48 m`)
- Height Z: `2.35 m` (wheel treads & shaft tips at `Z = 0.000 m` to hoop canopy crests at `Z = 2.350 m`)
- Facing: `-Y` (front shafts point toward `-Y`, matching `front.png`; `+X` flank matches `right.png` with the jagged side tear exposing hoop 3; `+Y` matches `back.png`).

## SILHOUETTE & LANDMARKS (measured from ortho views)
- Undercarriage & 4 spoked wheels: front wheels (`R = 0.455 m`, `Y = -0.12 m`), slightly larger rear wheels (`R = 0.485 m`, `Y = +1.97 m`), wheel centers at `|X| = 0.80 m`, protruding turned wooden hubs with forged iron bands out to `|X| = 0.95 m`, 10 tapered wooden spokes per wheel, wooden felloes wrapped in forged iron tires. Heavy front & rear wooden axles with bolster blocks, longitudinal reach beam (`дрожина`), and twin wooden horse shafts (`оглобли`) angling down from front axle/bolster (`Z = 0.47 m`) to ground tips (`Y = -2.52 m, X = ±0.415 m, Z = 0.00 m`).
- Slatted wooden wagon box (`кузов`): flared plank body (`Y = -0.56..+2.48 m`, bottom `Z = 0.72 m`, top rail `Z = 1.24 m`, flared from `|X| = 0.65 m` bottom to `|X| = 0.76 m` top) with 5 vertical outer side stanchions per side, projecting front driver's footboard/seat bench (`Y = -0.77..-0.54 m`), front board with 2 vertical iron straps, hinged rear tailgate with 2 tapered iron hinge straps and corner iron latches, heavy iron corner brackets.
- Hooped torn canvas canopy (`тент`): 4 arched bent-wood hoops (`Y = -0.47, +0.43, +1.47, +2.40 m`, crest `Z = 2.33..2.35 m`), longitudinal wooden stringer battens visible inside, thick-edged draped weathered burlap/linen canopy sagging between hoops (`Z = 2.26..2.28 m`) with natural fabric tension folds, parted front curtain opening, open tattered rear arch showing hoops inside, and a dramatic jagged tear on the `+X` flank between Hoops 2 and 3 exposing Hoop 3's bent wood rib.
- Hemp rope lacing: continuous zig-zag braided hemp rope lacing the lower canopy hem to iron eye-hooks along both wooden side rails (`Z = 1.13..1.25 m`).

## MATERIALS (shared ensemble library `shared_materials.py`)
- `plank` (weathered rough-hewn oak body planks & floorboards)
- `timber` (darker weathered grey-brown axles, shafts, stanchions, wheel felloes/spokes, bent hoops)
- `iron` (dark matte hand-forged wheel tires, hub bands, corner brackets, tailgate hinges, front straps, bolts)
- `canvas` (coarse matte beige-brown weathered hemp/linen canopy cloth with inner dark-shaded lining)
- `rope` (coarse braided hemp rope lacing along lower canopy hem)

## GAME USE
Static solid cover obstacle (`solid: true, walkable: false`, placed in 3 instances with distinct yaw rotations in the raided convoy zone `P1 Обоз`, keeping `>= 4 m` walkable paths around every wagon). No vertices below `Z = 0.000 m`.
