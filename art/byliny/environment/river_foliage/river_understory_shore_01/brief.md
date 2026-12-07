ASSET       river_understory_shore_01, damp Slavic waterline riverbank understory carpet (влажный береговой подшёрсток у воды), TIER prop (AAA river foliage kit following bush_hazel_01 standard)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = 0.92 m, Y = 0.88 m, Z = 0.26 m (calibrated to 1.74 m Dobrynya and 1.38 m approved bush_hazel_01)
PROPORTIONS
- overall width x depth x height: 0.92 m x 0.88 m x 0.26 m
- grounded cleanly at Z = 0.0 m with 360-deg organic silhouette so instances rotate freely on slopes & banks
- readable individual leaves/blades/fronds at 60 px/m orthographic 55-deg game camera
PARTS
- main: cohesive single-part botanical model using art/byliny/_lib/foliage_kit.py (sculpted curved/arched/domed botanical cards + custom dome/ground split normals + root-to-tip COLOR_0 occlusion)
SILHOUETTE
- low 3.5:1 damp bank-edge carpet blending dark mossy cushions, curled amber fallen autumn leaves, baby sedge shoots, tiny young fernlets, and overhanging wet-shore grass draping over clay lips and cobbles
MATERIALS
- leaf: 2x2 botanical RGBA atlas (c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_understory_shore\color.png) baked via foliage_mat.py + Colab GPU into 1024x1024 Color+Normal+ORM (alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true)
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; budget <= 380 tris
INFERRED    3D depth around Y axis so every 360-deg rotation holds full volume and grounds cleanly on riverbanks.
