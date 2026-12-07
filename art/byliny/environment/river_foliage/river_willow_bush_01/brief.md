ASSET       river_willow_bush_01, wild Slavic riverbank osier willow shrub (прибрежный ивняк), TIER prop (AAA river foliage kit following bush_hazel_01 standard)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = 2.05 m, Y = 1.95 m, Z = 1.85 m (calibrated to 1.74 m Dobrynya and 1.38 m approved bush_hazel_01)
PROPORTIONS
- overall width x depth x height: 2.05 m x 1.95 m x 1.85 m
- grounded cleanly at Z = 0.0 m with 360-deg organic silhouette so instances rotate freely on slopes & banks
- readable individual leaves/blades/fronds at 60 px/m orthographic 55-deg game camera
PARTS
- main: cohesive single-part botanical model using art/byliny/_lib/foliage_kit.py (multi-stem woody canes + sculpted 6-tri trimmed sprig cards + per-lobe dome custom normals + COLOR_0 occlusion)
SILHOUETTE
- graceful cascading fountain silhouette of 6 asymmetric weeping willow lobes, narrow lance-shaped silvery-olive leaves with warm golden tips, crooked brown-olive willow canes visible in inner clefts, and 360-deg ground-draping drooping shoots
MATERIALS
- bark: layered mossy Slavic bark (512x512 Color+Normal+ORM, doubleSided: false, OPAQUE)
- leaf: 2x2 botanical RGBA atlas (c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_willow_bush\color.png) baked via foliage_mat.py + Colab GPU into 1024x1024 Color+Normal+ORM (alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true)
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; budget <= 1800 tris
INFERRED    3D depth around Y axis so every 360-deg rotation holds full volume and grounds cleanly on riverbanks.
