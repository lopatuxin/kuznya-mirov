ASSET       river_lily_pads_01, Slavic river floating water-lily pads & yellow pond-lilies (кувшинки и кубышки), TIER prop (AAA river foliage kit following bush_hazel_01 standard)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = 1.75 m, Y = 1.45 m, Z = 0.14 m (calibrated to 1.74 m Dobrynya and 1.38 m approved bush_hazel_01)
PROPORTIONS
- overall width x depth x height: 1.75 m x 1.45 m x 0.14 m
- grounded cleanly at Z = 0.0 m with 360-deg organic silhouette so instances rotate freely on slopes & banks
- readable individual leaves/blades/fronds at 60 px/m orthographic 55-deg game camera
PARTS
- main: cohesive single-part botanical model using art/byliny/_lib/foliage_kit.py (sculpted curved/arched/domed botanical cards + custom dome/ground split normals + root-to-tip COLOR_0 occlusion)
SILHOUETTE
- natural elongated drift of cupped notched river-emerald and bronze-rimmed lily pads of varied sizes with curled rims and delicate yellow Nuphar and creamy-white Nymphaea blossoms
MATERIALS
- leaf: 2x2 botanical RGBA atlas (c:\projects\kuznya-mirov\art\byliny\materials\fairytale_rus\foliage_lily_pads\color.png) baked via foliage_mat.py + Colab GPU into 1024x1024 Color+Normal+ORM (alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true)
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; budget <= 480 tris
INFERRED    3D depth around Y axis so every 360-deg rotation holds full volume and grounds cleanly on riverbanks.
