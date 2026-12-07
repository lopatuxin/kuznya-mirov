ASSET       river_understory_clover_01, low creeping Slavic riverbank clover & broadleaf groundcover understory (прибрежный подшёрсток с клевером и мать-и-мачехой), TIER prop (AAA river foliage kit following bush_hazel_01 standard)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = 0.96 m, Y = 0.92 m, Z = 0.2 m (calibrated to 1.74 m Dobrynya and 1.38 m approved bush_hazel_01)
PROPORTIONS
- overall width x depth x height: 0.96 m x 0.92 m x 0.2 m
- grounded cleanly at Z = 0.0 m with 360-deg organic silhouette so instances rotate freely on slopes & banks
- readable individual leaves/blades/fronds at 60 px/m orthographic 55-deg game camera
PARTS
- main: cohesive single-part botanical model using art/byliny/_lib/foliage_kit.py (sculpted curved/arched/domed botanical cards + custom dome/ground split normals + root-to-tip COLOR_0 occlusion)
SILHOUETTE
- irregular 5:1 ground-hugging mat of overlapping three-leaf clover, wood-sorrel, coltsfoot/strawberry leaves, creeping ground-ivy, and sparse tiny muted creamy-ochre wildflowers nesting around bush roots and boulders
MATERIALS
- leaf: 2x2 botanical RGBA atlas (c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_understory_clover\color.png) baked via foliage_mat.py + Colab GPU into 1024x1024 Color+Normal+ORM (alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true)
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; budget <= 380 tris
INFERRED    3D depth around Y axis so every 360-deg rotation holds full volume and grounds cleanly on riverbanks.
