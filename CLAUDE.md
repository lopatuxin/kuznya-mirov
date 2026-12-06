# Project

Kuznya Mirov ("Кузня Миров") is a data-driven 2D game engine: a Rust core (`engine/`) that reads
a game's four JSON files (`game.json`, `properties.json`, `scene.json`, `rules.json`), runs a
fixed nine-stage simulation step, and renders via `wgpu`; it compiles to WebAssembly and is driven
by a browser page (`web/`, built separately). `games/snake/` and `games/arkanoid/` are demo games
made entirely of data — no engine code exists per-game.

The design for the engine and editor lives in the Obsidian vault at
`C:\projects\obsidian\Проекты\Кузня Миров\`. Use `Архитектура Кузни` for architecture,
`Фазы Кузни` for feature plans, and `Журнал Кузни` for decisions. The folder follows
`Проекты\Шаблон проекта.md`. Treat mismatches with the accepted design as code issues.

For a game task, identify its folder under `games/` and find its Obsidian
project card by the exact path. If the card lacks the path, locate it by
the game title and verify which folder it covers. Use the applicable
architecture note, phase, and accepted decisions to define and check the
required outcome. For a demo without a project card, use the relevant
engine phases and tests. If the task changes shared engine or editor
behavior, also apply the corresponding design for the engine or editor.

# Stack & Build

`engine/` is a plain Cargo crate (edition 2024); `wgpu`, `wasm-bindgen`, `web-sys`, and `bytemuck`
are `[target.wasm32-unknown-unknown.dependencies]` only — they are not compiled for the native
target, so `cargo check`/`test`/`clippy` without `--target` stay fast and do not need a GPU.

`engine/vendor/luars/` is the project's own copy of the `luars` 0.26.3 Lua runtime (MIT, author's `LICENSE`
kept); `engine/` depends on it by path, without a Cargo workspace. Upstream releases are not pulled
in: fix a runtime defect in `engine/vendor/luars/` itself, with a test in `engine/vendor/luars/src/test/`, instead of adding a
workaround in `engine/`. `cargo test` in `engine/` does not run the library's tests — run
`cargo test` in `engine/vendor/luars/` as well after changing it.

`engine/vendor/cosmic-text/` is the project's own copy of the `cosmic-text` 0.18.2 text layout library (MIT or
Apache-2.0, the author's `LICENSE-MIT` and `LICENSE-APACHE` kept); `engine/Cargo.toml` substitutes
it for the crates.io release through `[patch.crates-io]`, so `glyphon` shapes and rasterises text
with it. The copy adds the `wdth` font axis (`Attrs::stretch`) next to the library's own `wght`.
Upstream releases are not pulled in: fix a defect, or add what the engine needs, in `engine/vendor/cosmic-text/`
itself, with a test in `engine/vendor/cosmic-text/tests/`, instead of a workaround in `engine/`; run `cargo test`
in `engine/vendor/cosmic-text/` after changing it.

This machine has no MSVC toolchain, so the default `x86_64-pc-windows-msvc` Rust host cannot link.
The installed default toolchain is `stable-x86_64-pc-windows-gnu` (MinGW-w64 from WinLibs), which
does link natively — `rustup default` should stay on the gnu toolchain here. `wasm32-unknown-unknown`
itself links fine with either host toolchain (it uses `rust-lld`, not the host linker).

Build/package for the browser: `cargo build --target wasm32-unknown-unknown` from `engine/`, then
`wasm-pack build --target web --out-dir pkg`.

`web/` depends on that `pkg` output as a file dependency, and `engine/pkg` is gitignored, so it does
not exist on a fresh clone. `web/package.json` handles this itself: `predev` and `prebuild` scripts
run `node scripts/ensureEnginePkg.mjs`, which invokes the `wasm-pack` command above when
`engine/pkg` is missing or when `engine/src`, `engine/shaders`, `engine/Cargo.toml`,
`engine/Cargo.lock`, `engine/vendor/luars/src`, `engine/vendor/luars/Cargo.toml`, `engine/vendor/luars/Cargo.lock`, `engine/vendor/cosmic-text/src` or
`engine/vendor/cosmic-text/Cargo.toml` were modified more recently than `engine/pkg` was built, then `npm run dev`
or `npm run build` in `web/` continues as normal. So on a clean clone, just `npm install && npm run
build` (or `npm run dev`) in `web/` builds the engine first and the page second, with no manual
step, and editing engine, `luars` or `cosmic-text` source gets picked up by the next `npm run
dev`/`build` without deleting `pkg` by hand. In the container build (`Dockerfile`) the
`wasm-builder` stage copies `engine/`, `engine/vendor/luars/` and `engine/vendor/cosmic-text/` sources and builds `pkg`; the
`web-builder` stage only copies in that already-built `engine/pkg`, never the sources, so the mtime
check finds no source files to compare and never re-triggers `wasm-pack` in a stage that has no
`cargo`.

`importer/` is the model-image compression service (Phase 51), a separate Cargo crate without a
workspace that depends on `engine/` by path (it builds natively, no GPU). `importer watch <games dir>`
runs as the `importer` service in `docker-compose.yml` next to `web` (`./games` mounted read-write,
polls every 2 s); `importer once <games dir>` does one pass and exits, and the `Dockerfile` runs it over
its copy of `games/` before `npm run build` so the published image carries the result. For every
`.glb` of a game it writes `games/<game>/imported/` (`index.json`, light models without images,
`textures/<hash>.ktx2` in BC7/BC5 with mip levels). `games/*/imported/` is derived data, gitignored:
a clean clone gets it from the first pass of the service. Run `cargo test` in `importer/` after
changing it.

# Common Mistakes

- Do not build or edit 3D models with standalone Blender scripts in the main session (including plants, props, or environment kits inside a wider location task, even when older folders in the repo use legacy scripts) — run the `blender-modeling` skill end-to-end (reference, brief, blockout/parts, independent `blender-reviewer`). Reason: hand-scripted models without reference gates and independent review produce poor geometry and silhouettes.
- Do not author or bake Blender materials inside modeling scripts or copy legacy single-texture helpers — use the `blender-materials` skill and `blender-material-artist` exclusively for every 3D model's materials. Reason: hand-rolled shader scripts skip texture curation, multi-layer node craft, and texel-density checks, producing flat or muddy surfaces.
