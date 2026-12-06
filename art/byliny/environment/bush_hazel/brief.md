ASSET       bush_hazel_01, natural woodland shrub (wild hazel / орешник), TIER prop (with independent blender-reviewer pass since it establishes the new AAA foliage standard for Byliny)
VIEWS       ref/front.png (orthographic front elevation, primary silhouette reference); ref/top3q.png (elevated 3/4 view, detail_only=True)
SIZE        X = 1.72 m, Y = 1.62 m, Z = 1.38 m (waist-to-chest height beside 1.74 m Dobrynya; matches lush woodland shrub scale in Byliny)
PROPORTIONS
- overall width-to-height ratio: ~1.25 : 1 (1.72 m wide x 1.38 m tall)
- base stem cluster footprint at Z = 0: radius ~0.16 m (multi-stem cluster of 7-9 crooked woody stems emerging from Z = 0)
- lower ground-draping skirt lobes (left-front, right-front, back): span Z = 0.03..0.58 m, reaching outward to R = 0.72..0.86 m so foliage kisses the terrain cleanly with no bare floating gap
- mid central body lobe: spans Z = 0.30..0.92 m, R = 0.48 m
- tall central crown lobe: rises to Z = 1.38 m (width ~0.58 m, slightly asymmetrical)
- left-upper flanking lobe: rises to Z = 1.02 m at X ~ -0.58 m
- right-upper flanking lobe: rises to Z = 1.05 m at X ~ +0.58 m
- inner dark woody stems visible naturally in small negative-space gaps between the upper flanking lobes and central crown
PARTS
- main: whole wild hazel bush (single cohesive part per prop tier): crooked multi-stem woody framework (single-sided opaque tubes, 4-5 sides, ~320-440 tris) + sculpted 3D bent/cupped trimmed leaf-sprig cards arranged in 5 asymmetric billowing sub-lobes + ground-hugging lower skirt (~900-1,250 tris) with per-lobe spherical/dome transferred custom normals and macro interior-to-exterior AO/warmth in COLOR_0
SILHOUETTE
- 5 distinct asymmetric billowing lobes (tall center, two angled upper flanks, fuller ground-hugging lower skirt) — NOT one uniform sphere or starburst
- readable serrated hazel leaves (~9-13 cm world size, 6-8 px on 60 px/m camera) with real airy negative space between shoots
- dark crooked woody stems subtly visible inside clefts between lobes
- delicate golden-ochre tipped outer shoots breaking the upper silhouette organically
MATERIALS
- bark: dark mossy Slavic woodland hazel bark (layered procedural bark + moss base via blender-materials, baked 512x512 Color + Normal + ORM, doubleSided: false)
- leaf: 2x2 botanical wild hazel sprig atlas (`art/byliny/materials/fairytale_rus/foliage_hazel/color.png`, 1024x1024 RGBA) processed via blender-materials into layered PBR leaf shader (vein/midrib tangent normal map, varied waxy/matte roughness 0.50-0.80, subtle leaf-layer AO) baked at 1024x1024 Color + Normal + ORM with alphaMode: MASK, alphaCutoff: 0.42, doubleSided: true
TARGET      Kuznya Mirov WebGPU/WebGL2 glTF 2.0 (.glb), orthographic camera elev 55 deg, px_per_m 60.0; repeated environment bush (20-60 instances); budget <= 1,800 tris total (~1,300-1,700 tris target), 1x1024 foliage atlas + 1x512 bark set (~1.6 MB compressed BC7/BC5 VRAM total, 2 instanced draw calls)
INFERRED    3D depth around Y axis (reference shows front + elevated 3/4): asymmetric 3D lobe arrangement matching the 5-lobe balance from all 360 degrees so bushes can be freely rotated on the map without a flat back side; subtle low-hugging back/side skirt lobes so the bush grounds cleanly on gentle riverbank slopes.
