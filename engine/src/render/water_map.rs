use std::hash::{DefaultHasher, Hash, Hasher};

use crate::core::building;
use crate::core::game::Game;
use crate::core::model::{AlphaMode, Look, Model};
use crate::core::property;
use crate::core::terrain::Terrain;
use crate::core::value::Rotation;
use crate::core::water::{Grid, WaterField};

const TEXELS_PER_CELL: u32 = 4;
const MIN_SIDE: u32 = 64;
const MAX_SIDE: u32 = 1024;
const RANGE_PAD: f64 = 0.5;
const SHORE_REACH_CELLS: f64 = 1.25;
const COLLAR_REACH_CELLS: f64 = 0.42;
const WAKE_MIN_CELLS: f64 = 1.4;
const WAKE_MAX_CELLS: f64 = 4.2;
const WAKE_STEP_CELLS: f64 = 0.25;
const SUBMERGED_BAND: f64 = 0.26;
const EMERGENT_CONTACT: f64 = 0.08;
const BARYCENTRIC_EPS: f64 = -1e-4;

#[derive(Debug, Clone, PartialEq)]
pub struct WaterMap {
    pub key: u64,
    pub width: u32,
    pub height: u32,
    pub pixels: Vec<u8>,
}

#[derive(Clone, Copy)]
struct MapGrid {
    w: usize,
    h: usize,
    scene_w: f64,
    scene_h: f64,
    sx: f64,
    sy: f64,
    dx_cell: f64,
    dy_cell: f64,
}

impl MapGrid {
    fn new(width: u32, height: u32, scene_dims: [u32; 2]) -> Self {
        let w = width as usize;
        let h = height as usize;
        let scene_w = f64::from(scene_dims[0].max(1));
        let scene_h = f64::from(scene_dims[1].max(1));
        Self {
            w,
            h,
            scene_w,
            scene_h,
            sx: w as f64 / scene_w,
            sy: h as f64 / scene_h,
            dx_cell: scene_w / w as f64,
            dy_cell: scene_h / h as f64,
        }
    }

    fn len(&self) -> usize {
        self.w * self.h
    }
}

struct WaterObstacle<'a> {
    model_index: usize,
    model: &'a Model,
    position: [f64; 2],
    size: [f64; 2],
    center: [f64; 2],
    rotation: Rotation,
    base: f64,
    scale: f64,
}

struct StaticObstacle<'a> {
    model: &'a Model,
    center: [f64; 2],
    cos: f64,
    sin: f64,
    base: f64,
    scale: f64,
}

pub fn water_bounds(terrain: &Terrain, scene_dims: [u32; 2]) -> [f32; 4] {
    terrain.water_range().map_or([0.0; 4], |(low, high)| {
        [
            (low - RANGE_PAD) as f32,
            (high + RANGE_PAD) as f32,
            1.0 / scene_dims[0].max(1) as f32,
            1.0 / scene_dims[1].max(1) as f32,
        ]
    })
}

fn terrain_grid(game: &Game) -> Grid {
    let terrain = game.world.terrain();
    Grid {
        columns: terrain.columns(),
        rows: terrain.rows(),
        density: terrain.density(),
    }
}

fn local_water_z_range(
    field: &WaterField,
    grid: Grid,
    center: [f64; 2],
    radius: f64,
) -> Option<(f64, f64)> {
    if grid.columns == 0 || grid.rows == 0 || grid.density == 0 {
        return None;
    }
    let d = grid.density as f64;
    let pad = radius + 0.5;
    let max_c = grid.columns as isize - 1;
    let max_r = grid.rows as isize - 1;
    let raw_c0 = ((center[0] - pad) * d).floor() as isize;
    let raw_c1 = ((center[0] + pad) * d).ceil() as isize;
    let raw_r0 = ((center[1] - pad) * d).floor() as isize;
    let raw_r1 = ((center[1] + pad) * d).ceil() as isize;
    if raw_c1 < 0 || raw_c0 > max_c || raw_r1 < 0 || raw_r0 > max_r {
        return None;
    }
    let c0 = raw_c0.clamp(0, max_c) as usize;
    let c1 = raw_c1.clamp(0, max_c) as usize;
    let r0 = raw_r0.clamp(0, max_r) as usize;
    let r1 = raw_r1.clamp(0, max_r) as usize;
    let mut low = f64::INFINITY;
    let mut high = f64::NEG_INFINITY;
    for r in r0..=r1 {
        let row_base = r * grid.columns;
        for c in c0..=c1 {
            let pt = row_base + c;
            if !field.is_flooded(pt) {
                continue;
            }
            if let Some(s) = field.surface(pt) {
                low = low.min(s);
                high = high.max(s);
            }
        }
    }
    low.is_finite().then_some((low, high))
}

fn has_opaque_part(model: &Model) -> bool {
    model.parts.iter().any(|part| {
        model
            .materials
            .get(part.material)
            .is_none_or(|mat| mat.alpha_mode == AlphaMode::Opaque)
    })
}

fn visit_water_obstacles<'a>(
    game: &'a Game,
    field: &WaterField,
    grid: Grid,
    mut visit: impl FnMut(WaterObstacle<'a>),
) {
    let world = &game.world;
    let models = world.models();
    if models.is_empty() {
        return;
    }
    for id in world.ids() {
        if world.flag(id, property::DECK)
            || world
                .number_like(id, property::SWAY)
                .is_some_and(|sway| sway > 0.0)
        {
            continue;
        }
        let Some(name) = world.text(id, property::MODEL) else {
            continue;
        };
        let Some(model_index) = models.index_of(name) else {
            continue;
        };
        let (Some(model), Some(position), Some(size)) = (
            models.get(model_index),
            world.vec2(id, property::POSITION),
            world.vec2(id, property::SIZE),
        ) else {
            continue;
        };
        if model.parts.is_empty()
            || model.skeleton.is_some()
            || model.look == Look::Picture
            || !has_opaque_part(model)
        {
            continue;
        }
        let scale = model.scale(world.number_like(id, property::HEIGHT));
        let base = world.base_z(id);
        let top = base + model.size[2] * scale;
        let center = [position[0] + size[0] / 2.0, position[1] + size[1] / 2.0];
        let footprint_r =
            (size[0].hypot(size[1]) * 0.5).max(model.size[0].hypot(model.size[1]) * scale * 0.5);
        let Some((local_low, local_high)) = local_water_z_range(field, grid, center, footprint_r)
        else {
            continue;
        };
        if base > local_high + EMERGENT_CONTACT || top < local_low - SUBMERGED_BAND {
            continue;
        }
        visit(WaterObstacle {
            model_index,
            model,
            position,
            size,
            center,
            rotation: building::view_rotation(world, id),
            base,
            scale,
        });
    }
}

pub fn water_map_key(terrain_id: u64, game: &Game) -> u64 {
    let mut hasher = DefaultHasher::new();
    terrain_id.hash(&mut hasher);
    let terrain = game.world.terrain();
    let (Some(field), Some((low, high))) = (terrain.water_field(), terrain.water_range()) else {
        0u8.hash(&mut hasher);
        return hasher.finish();
    };
    1u8.hash(&mut hasher);
    low.to_bits().hash(&mut hasher);
    high.to_bits().hash(&mut hasher);
    visit_water_obstacles(game, field, terrain_grid(game), |obs| {
        obs.model_index.hash(&mut hasher);
        obs.position[0].to_bits().hash(&mut hasher);
        obs.position[1].to_bits().hash(&mut hasher);
        obs.size[0].to_bits().hash(&mut hasher);
        obs.size[1].to_bits().hash(&mut hasher);
        obs.base.to_bits().hash(&mut hasher);
        obs.scale.to_bits().hash(&mut hasher);
        obs.rotation.angle().to_bits().hash(&mut hasher);
    });
    hasher.finish()
}

pub fn build_water_map(key: u64, game: &Game) -> Option<WaterMap> {
    let terrain = game.world.terrain();
    let field = terrain.water_field()?;
    let (low, high) = field.range()?;
    let grid = terrain_grid(game);
    let mut obstacles = Vec::new();
    visit_water_obstacles(game, field, grid, |obs| {
        let (sin, cos) = obs.rotation.sin_cos();
        obstacles.push(StaticObstacle {
            model: obs.model,
            center: obs.center,
            cos,
            sin,
            base: obs.base,
            scale: obs.scale,
        });
    });
    build_water_map_from_obstacles(
        key,
        field,
        grid,
        [game.scene.width.max(1), game.scene.height.max(1)],
        (low, high),
        &obstacles,
    )
}

fn build_water_map_from_obstacles(
    key: u64,
    field: &WaterField,
    grid: Grid,
    scene_dims: [u32; 2],
    (low, high): (f64, f64),
    obstacles: &[StaticObstacle<'_>],
) -> Option<WaterMap> {
    let width = (scene_dims[0].saturating_mul(TEXELS_PER_CELL)).clamp(MIN_SIDE, MAX_SIDE);
    let height = (scene_dims[1].saturating_mul(TEXELS_PER_CELL)).clamp(MIN_SIDE, MAX_SIDE);
    let map = MapGrid::new(width, height, scene_dims);
    let z_min = low - RANGE_PAD;
    let z_max = high + RANGE_PAD;
    let z_span = (z_max - z_min).max(1e-4);

    let mut surface = vec![f64::NEG_INFINITY; map.len()];
    let mut flooded = vec![false; map.len()];
    let mut presence = vec![0.0f32; map.len()];

    for ty in 0..map.h {
        let wy = (ty as f64 + 0.5) * map.dy_cell;
        for tx in 0..map.w {
            let wx = (tx as f64 + 0.5) * map.dx_cell;
            let idx = ty * map.w + tx;
            if let Some(s) = field.surface_at(grid, wx, wy) {
                surface[idx] = s;
                presence[idx] = 1.0;
            }
            flooded[idx] = field.is_flooded_at(grid, wx, wy);
        }
    }

    extend_shore_presence(map, &mut surface, &mut presence);

    let mut rock_mask = vec![0.0f32; map.len()];
    for obs in obstacles {
        rasterize_obstacle(obs, map, &surface, &mut rock_mask);
    }

    let mut contact = vec![0.0f32; map.len()];
    let mut wake = vec![0.0f32; map.len()];
    stamp_collars_and_wakes(
        map,
        grid,
        field,
        &flooded,
        &rock_mask,
        &mut contact,
        &mut wake,
    );

    let contact = blur_masked(&contact, &presence, map.w, map.h);
    let wake = blur_masked(&wake, &presence, map.w, map.h);

    let mut pixels = vec![0u8; map.len() * 4];
    for i in 0..map.len() {
        if presence[i] <= 0.0 || !surface[i].is_finite() {
            continue;
        }
        let p = i * 4;
        let norm = ((surface[i] - z_min) / z_span).clamp(0.0, 1.0);
        pixels[p] = (norm * 255.0).round() as u8;
        pixels[p + 1] = (presence[i].clamp(0.0, 1.0) * 255.0).round() as u8;
        pixels[p + 2] = (contact[i].clamp(0.0, 1.0) * 255.0).round() as u8;
        pixels[p + 3] = (wake[i].clamp(0.0, 1.0) * 255.0).round() as u8;
    }

    Some(WaterMap {
        key,
        width,
        height,
        pixels,
    })
}

fn is_shore_edge(map: MapGrid, base_present: &[bool], tx: usize, ty: usize) -> bool {
    let y0 = ty.saturating_sub(1);
    let y1 = (ty + 1).min(map.h - 1);
    let x0 = tx.saturating_sub(1);
    let x1 = (tx + 1).min(map.w - 1);
    for ny in y0..=y1 {
        let row = ny * map.w;
        for nx in x0..=x1 {
            if !base_present[row + nx] {
                return true;
            }
        }
    }
    false
}

fn extend_shore_presence(map: MapGrid, surface: &mut [f64], presence: &mut [f32]) {
    let rx = (SHORE_REACH_CELLS * map.sx).ceil() as isize;
    let ry = (SHORE_REACH_CELLS * map.sy).ceil() as isize;
    let base_surface = surface.to_vec();
    let base_present: Vec<bool> = presence.iter().map(|&p| p > 0.5).collect();
    let mut best_d2 = vec![SHORE_REACH_CELLS * SHORE_REACH_CELLS; map.len()];

    for ty in 0..map.h {
        let row = ty * map.w;
        for tx in 0..map.w {
            let idx = row + tx;
            if !base_present[idx] || !is_shore_edge(map, &base_present, tx, ty) {
                continue;
            }
            spread_shore_from(
                map,
                &base_present,
                [tx, ty],
                [rx, ry],
                base_surface[idx],
                &mut best_d2,
                surface,
            );
        }
    }

    let reach2 = SHORE_REACH_CELLS * SHORE_REACH_CELLS;
    for i in 0..map.len() {
        if base_present[i] || best_d2[i] >= reach2 {
            continue;
        }
        let t = 1.0 - best_d2[i].sqrt() / SHORE_REACH_CELLS;
        presence[i] = (t * t * (3.0 - 2.0 * t)) as f32;
    }
}

fn spread_shore_from(
    map: MapGrid,
    base_present: &[bool],
    origin: [usize; 2],
    reach: [isize; 2],
    src_surf: f64,
    best_d2: &mut [f64],
    surface: &mut [f64],
) {
    let [tx, ty] = origin;
    let [rx, ry] = reach;
    let y0 = (ty as isize - ry).max(0) as usize;
    let y1 = (ty as isize + ry).min(map.h as isize - 1) as usize;
    let x0 = (tx as isize - rx).max(0) as usize;
    let x1 = (tx as isize + rx).min(map.w as isize - 1) as usize;

    for ny in y0..=y1 {
        let dy = (ny as f64 - ty as f64) * map.dy_cell;
        let dy2 = dy * dy;
        let row = ny * map.w;
        for nx in x0..=x1 {
            let nidx = row + nx;
            if base_present[nidx] {
                continue;
            }
            let dx = (nx as f64 - tx as f64) * map.dx_cell;
            let d2 = dx * dx + dy2;
            if d2 < best_d2[nidx] {
                best_d2[nidx] = d2;
                surface[nidx] = src_surf;
            }
        }
    }
}

fn transform_vertex(obs: &StaticObstacle<'_>, v: [f32; 3]) -> [f64; 3] {
    let lx = f64::from(v[0]) * obs.scale;
    let ly = f64::from(v[1]) * obs.scale;
    let lz = f64::from(v[2]) * obs.scale;
    [
        obs.center[0] + obs.cos * lx - obs.sin * ly,
        obs.center[1] + obs.sin * lx + obs.cos * ly,
        obs.base + lz,
    ]
}

fn sample_surface_texel(map: MapGrid, surface: &[f64], x: f64, y: f64) -> Option<f64> {
    let tx = (x * map.sx).floor() as isize;
    let ty = (y * map.sy).floor() as isize;
    if !(0..map.w as isize).contains(&tx) || !(0..map.h as isize).contains(&ty) {
        return None;
    }
    let s = surface[ty as usize * map.w + tx as usize];
    s.is_finite().then_some(s)
}

fn stamp_segment(map: MapGrid, p0: [f64; 2], p1: [f64; 2], strength: f32, rock_mask: &mut [f32]) {
    let dx = (p1[0] - p0[0]) * map.sx;
    let dy = (p1[1] - p0[1]) * map.sy;
    let steps = (dx.hypot(dy) * 2.0).ceil().max(1.0) as usize;
    for s in 0..=steps {
        let t = s as f64 / steps as f64;
        let px = p0[0] + (p1[0] - p0[0]) * t;
        let py = p0[1] + (p1[1] - p0[1]) * t;
        let tx = (px * map.sx).floor() as isize;
        let ty = (py * map.sy).floor() as isize;
        if (0..map.w as isize).contains(&tx) && (0..map.h as isize).contains(&ty) {
            let idx = ty as usize * map.w + tx as usize;
            if strength > rock_mask[idx] {
                rock_mask[idx] = strength;
            }
        }
    }
}

fn rasterize_obstacle(
    obs: &StaticObstacle<'_>,
    map: MapGrid,
    surface: &[f64],
    rock_mask: &mut [f32],
) {
    for part in &obs.model.parts {
        if obs
            .model
            .materials
            .get(part.material)
            .is_some_and(|mat| mat.alpha_mode != AlphaMode::Opaque)
        {
            continue;
        }
        for tri in part.indices.as_chunks::<3>().0 {
            let a = transform_vertex(obs, part.vertices[tri[0] as usize].position);
            let b = transform_vertex(obs, part.vertices[tri[1] as usize].position);
            let c = transform_vertex(obs, part.vertices[tri[2] as usize].position);
            rasterize_triangle([a, b, c], map, surface, rock_mask);
        }
    }
}

fn rasterize_triangle(tri: [[f64; 3]; 3], map: MapGrid, surface: &[f64], rock_mask: &mut [f32]) {
    let [a, b, c] = tri;
    let min_x = a[0].min(b[0]).min(c[0]);
    let max_x = a[0].max(b[0]).max(c[0]);
    let min_y = a[1].min(b[1]).min(c[1]);
    let max_y = a[1].max(b[1]).max(c[1]);
    if max_x < 0.0 || min_x >= map.scene_w || max_y < 0.0 || min_y >= map.scene_h {
        return;
    }

    stamp_waterline_slice(tri, map, surface, rock_mask);
    stamp_triangle_interior(tri, [min_x, max_x, min_y, max_y], map, surface, rock_mask);
}

fn stamp_waterline_slice(
    [a, b, c]: [[f64; 3]; 3],
    map: MapGrid,
    surface: &[f64],
    rock_mask: &mut [f32],
) {
    let probes = [
        [(a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0],
        [a[0], a[1]],
        [b[0], b[1]],
        [c[0], c[1]],
    ];
    let Some(tri_ws) = probes
        .into_iter()
        .find_map(|p| sample_surface_texel(map, surface, p[0], p[1]))
    else {
        return;
    };
    let min_z = a[2].min(b[2]).min(c[2]);
    let max_z = a[2].max(b[2]).max(c[2]);
    if min_z > tri_ws + 0.04 || max_z < tri_ws - 0.04 {
        return;
    }
    let mut hits = [[0.0; 2]; 3];
    let mut hit_count = 0usize;
    for (u, v) in [(a, b), (b, c), (c, a)] {
        let du = u[2] - tri_ws;
        let dv = v[2] - tri_ws;
        if !((du <= 0.0 && dv >= 0.0) || (du >= 0.0 && dv <= 0.0)) {
            continue;
        }
        let span = dv - du;
        let t = if span.abs() > 1e-9 {
            (-du / span).clamp(0.0, 1.0)
        } else {
            0.5
        };
        if hit_count < 3 {
            hits[hit_count] = [u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t];
            hit_count += 1;
        }
    }
    if hit_count >= 2 {
        stamp_segment(map, hits[0], hits[1], 1.0, rock_mask);
        if hit_count == 3 {
            stamp_segment(map, hits[1], hits[2], 1.0, rock_mask);
        }
    }
}

fn stamp_triangle_interior(
    [a, b, c]: [[f64; 3]; 3],
    bounds: [f64; 4],
    map: MapGrid,
    surface: &[f64],
    rock_mask: &mut [f32],
) {
    let denom = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
    if denom.abs() < 1e-10 {
        return;
    }
    let inv_denom = 1.0 / denom;
    let [min_x, max_x, min_y, max_y] = bounds;
    let min_z = a[2].min(b[2]).min(c[2]);
    let max_z = a[2].max(b[2]).max(c[2]);
    let x0 = ((min_x * map.sx).floor() as isize).clamp(0, map.w as isize - 1) as usize;
    let x1 = ((max_x * map.sx).ceil() as isize).clamp(0, map.w as isize - 1) as usize;
    let y0 = ((min_y * map.sy).floor() as isize).clamp(0, map.h as isize - 1) as usize;
    let y1 = ((max_y * map.sy).ceil() as isize).clamp(0, map.h as isize - 1) as usize;

    for ty in y0..=y1 {
        let py = (ty as f64 + 0.5) * map.dy_cell;
        for tx in x0..=x1 {
            let idx = ty * map.w + tx;
            let ws = surface[idx];
            if !ws.is_finite() || max_z < ws - SUBMERGED_BAND || min_z > ws + EMERGENT_CONTACT {
                continue;
            }
            let px = (tx as f64 + 0.5) * map.dx_cell;
            let w0 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) * inv_denom;
            let w1 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) * inv_denom;
            let w2 = 1.0 - w0 - w1;
            if w0 < BARYCENTRIC_EPS || w1 < BARYCENTRIC_EPS || w2 < BARYCENTRIC_EPS {
                continue;
            }
            let pz = w0 * a[2] + w1 * b[2] + w2 * c[2];
            let strength = waterline_strength(pz, ws);
            if strength > rock_mask[idx] {
                rock_mask[idx] = strength;
            }
        }
    }
}

fn waterline_strength(pz: f64, ws: f64) -> f32 {
    if pz < ws - SUBMERGED_BAND || pz > ws + EMERGENT_CONTACT {
        return 0.0;
    }
    if pz >= ws {
        return (1.0 - (pz - ws) / EMERGENT_CONTACT).clamp(0.0, 1.0) as f32;
    }
    if pz >= ws - 0.04 {
        return 1.0;
    }
    (((pz - (ws - SUBMERGED_BAND)) / (SUBMERGED_BAND - 0.04)).clamp(0.0, 1.0) * 0.65) as f32
}

fn is_near_flooded(map: MapGrid, flooded: &[bool], tx: usize, ty: usize) -> bool {
    if flooded[ty * map.w + tx] {
        return true;
    }
    let y0 = ty.saturating_sub(1);
    let y1 = (ty + 1).min(map.h - 1);
    let x0 = tx.saturating_sub(1);
    let x1 = (tx + 1).min(map.w - 1);
    for ny in y0..=y1 {
        let row = ny * map.w;
        for nx in x0..=x1 {
            if flooded[row + nx] {
                return true;
            }
        }
    }
    false
}

fn stamp_collars_and_wakes(
    map: MapGrid,
    grid: Grid,
    field: &WaterField,
    flooded: &[bool],
    rock_mask: &[f32],
    contact: &mut [f32],
    wake: &mut [f32],
) {
    let collar_rx = (COLLAR_REACH_CELLS * map.sx).ceil() as isize;
    let collar_ry = (COLLAR_REACH_CELLS * map.sy).ceil() as isize;

    for ty in 0..map.h {
        for tx in 0..map.w {
            let rock = rock_mask[ty * map.w + tx];
            if rock <= 0.05 || !is_near_flooded(map, flooded, tx, ty) {
                continue;
            }
            let wx = (tx as f64 + 0.5) * map.dx_cell;
            let wy = (ty as f64 + 0.5) * map.dy_cell;
            let flow = field.flow_at(grid, wx, wy);
            let speed = flow[0].hypot(flow[1]);
            let dir = (speed > 0.05).then(|| [flow[0] / speed, flow[1] / speed]);

            stamp_collar(
                map,
                flooded,
                [tx, ty],
                [collar_rx, collar_ry],
                rock,
                dir,
                contact,
            );
            if let Some(dir) = dir {
                let seed = WakeSeed {
                    start: [wx, wy],
                    dir,
                    speed,
                    rock,
                };
                stamp_wake(map, grid, field, flooded, seed, wake);
            }
        }
    }
}

struct WakeSeed {
    start: [f64; 2],
    dir: [f64; 2],
    speed: f64,
    rock: f32,
}

fn stamp_collar(
    map: MapGrid,
    flooded: &[bool],
    origin: [usize; 2],
    reach: [isize; 2],
    rock: f32,
    dir: Option<[f64; 2]>,
    contact: &mut [f32],
) {
    let [tx, ty] = origin;
    let [collar_rx, collar_ry] = reach;
    let y0 = (ty as isize - collar_ry).max(0) as usize;
    let y1 = (ty as isize + collar_ry).min(map.h as isize - 1) as usize;
    let x0 = (tx as isize - collar_rx).max(0) as usize;
    let x1 = (tx as isize + collar_rx).min(map.w as isize - 1) as usize;

    for ny in y0..=y1 {
        let d_y = (ny as f64 - ty as f64) * map.dy_cell;
        for nx in x0..=x1 {
            let target = ny * map.w + nx;
            if !flooded[target] {
                continue;
            }
            let d_x = (nx as f64 - tx as f64) * map.dx_cell;
            let dist = d_x.hypot(d_y);
            if dist >= COLLAR_REACH_CELLS {
                continue;
            }
            let dir_weight = match dir {
                Some([ux, uy]) if dist > 1e-4 => {
                    let facing = -(d_x * ux + d_y * uy) / dist;
                    (0.38 + facing * 0.62).clamp(0.12, 1.0)
                }
                _ => 0.85,
            };
            let falloff = (1.0 - dist / COLLAR_REACH_CELLS).powf(1.35);
            let value = (f64::from(rock) * falloff * dir_weight).min(1.0) as f32;
            if value > contact[target] {
                contact[target] = value;
            }
        }
    }
}

fn stamp_wake(
    map: MapGrid,
    grid: Grid,
    field: &WaterField,
    flooded: &[bool],
    seed: WakeSeed,
    wake: &mut [f32],
) {
    let wake_len = (WAKE_MIN_CELLS + seed.speed * 2.4).clamp(WAKE_MIN_CELLS, WAKE_MAX_CELLS);
    let steps = (wake_len / WAKE_STEP_CELLS).ceil().max(1.0) as usize;
    let step_len = wake_len / steps as f64;
    let mut dir = seed.dir;
    let mut cx = seed.start[0];
    let mut cy = seed.start[1];

    for step in 1..steps {
        cx += dir[0] * step_len;
        cy += dir[1] * step_len;
        let tx_w = (cx * map.sx).floor() as isize;
        let ty_w = (cy * map.sy).floor() as isize;
        if !(0..map.w as isize).contains(&tx_w) || !(0..map.h as isize).contains(&ty_w) {
            break;
        }
        if !flooded[ty_w as usize * map.w + tx_w as usize] {
            break;
        }
        let next_flow = field.flow_at(grid, cx, cy);
        let next_speed = next_flow[0].hypot(next_flow[1]);
        if next_speed > 0.05 {
            dir = [next_flow[0] / next_speed, next_flow[1] / next_speed];
        }
        let progress = step as f64 / steps as f64;
        let strength = f64::from(seed.rock) * (1.0 - progress).powf(1.4) * 0.85;
        let half_w = 0.26 + progress * 0.52;
        stamp_wake_disk(map, flooded, [cx, cy], [tx_w, ty_w], half_w, strength, wake);
    }
}

fn stamp_wake_disk(
    map: MapGrid,
    flooded: &[bool],
    center: [f64; 2],
    texel: [isize; 2],
    half_w: f64,
    strength: f64,
    wake: &mut [f32],
) {
    let wrx = (half_w * map.sx).ceil() as isize;
    let wry = (half_w * map.sy).ceil() as isize;
    let wy0 = (texel[1] - wry).max(0) as usize;
    let wy1 = (texel[1] + wry).min(map.h as isize - 1) as usize;
    let wx0 = (texel[0] - wrx).max(0) as usize;
    let wx1 = (texel[0] + wrx).min(map.w as isize - 1) as usize;
    let inv_hw2 = 1.0 / (half_w * half_w);

    for ny in wy0..=wy1 {
        let dy_m = (ny as f64 + 0.5) * map.dy_cell - center[1];
        let dy2 = dy_m * dy_m;
        let row = ny * map.w;
        for nx in wx0..=wx1 {
            let target = row + nx;
            if !flooded[target] {
                continue;
            }
            let dx_m = (nx as f64 + 0.5) * map.dx_cell - center[0];
            let radial2 = (dx_m * dx_m + dy2) * inv_hw2;
            if radial2 >= 1.0 {
                continue;
            }
            let val = (strength * (1.0 - radial2)) as f32;
            if val > wake[target] {
                wake[target] = val;
            }
        }
    }
}

fn blur_masked(src: &[f32], mask: &[f32], w: usize, h: usize) -> Vec<f32> {
    let mut out = vec![0.0f32; w * h];
    for y in 0..h {
        let y0 = y.saturating_sub(1);
        let y1 = (y + 1).min(h - 1);
        for x in 0..w {
            let idx = y * w + x;
            if mask[idx] <= 0.0 {
                continue;
            }
            let x0 = x.saturating_sub(1);
            let x1 = (x + 1).min(w - 1);
            let mut sum = 0.0f32;
            let mut weight = 0.0f32;
            for ny in y0..=y1 {
                for nx in x0..=x1 {
                    let k = if nx == x && ny == y {
                        4.0
                    } else if nx == x || ny == y {
                        2.0
                    } else {
                        1.0
                    };
                    sum += src[ny * w + nx] * k;
                    weight += k;
                }
            }
            out[idx] = sum / weight;
        }
    }
    out
}

/// Сторона квадратной бесшовной текстуры периодического шума воды.
pub const WATER_NOISE_SIZE: u32 = 256;

const WATER_NOISE_PERIOD: i32 = 16;

fn noise_hash_u32(mut value: u32) -> u32 {
    value = (value ^ (value >> 16)).wrapping_mul(0x7feb_352d);
    value = (value ^ (value >> 15)).wrapping_mul(0x846c_a68b);
    value ^ (value >> 16)
}

fn periodic_cell_value(x: i32, y: i32) -> f32 {
    let cx = x.rem_euclid(WATER_NOISE_PERIOD) as u32;
    let cy = y.rem_euclid(WATER_NOISE_PERIOD) as u32;
    let a = noise_hash_u32(cx.wrapping_add(0x9e37_79b9));
    let b = noise_hash_u32(a ^ cy);
    (b >> 8) as f32 / 16_777_216.0
}

fn periodic_value_noise(px: f32, py: f32) -> [f32; 3] {
    let ix = px.floor() as i32;
    let iy = py.floor() as i32;
    let fx = px - ix as f32;
    let fy = py - iy as f32;
    let ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0);
    let uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0);
    let dux = 30.0 * fx * fx * (fx * (fx - 2.0) + 1.0);
    let duy = 30.0 * fy * fy * (fy * (fy - 2.0) + 1.0);
    let a = periodic_cell_value(ix, iy);
    let b = periodic_cell_value(ix + 1, iy);
    let c = periodic_cell_value(ix, iy + 1);
    let d = periodic_cell_value(ix + 1, iy + 1);
    let k = a - b - c + d;
    let value = a + (b - a) * ux + (c - a) * uy + k * ux * uy;
    let dx = dux * ((b - a) + k * uy);
    let dy = duy * ((c - a) + k * ux);
    [value, dx, dy]
}

/// Бесшовная RGBA8-таблица периодического шума воды `256×256` на период 16: `R` — значение,
/// `G` и `B` — производные в диапазоне `[-2, +2]` со сдвигом `+0.5`, `A` — 255.
pub fn build_water_noise_pixels() -> Vec<u8> {
    let mut pixels = Vec::with_capacity((WATER_NOISE_SIZE * WATER_NOISE_SIZE * 4) as usize);
    let step = WATER_NOISE_PERIOD as f32 / WATER_NOISE_SIZE as f32;
    for y in 0..WATER_NOISE_SIZE {
        let py = (y as f32 + 0.5) * step;
        for x in 0..WATER_NOISE_SIZE {
            let px = (x as f32 + 0.5) * step;
            let [value, dx, dy] = periodic_value_noise(px, py);
            pixels.push((value.clamp(0.0, 1.0) * 255.0).round() as u8);
            pixels.push(((dx * 0.25 + 0.5).clamp(0.0, 1.0) * 255.0).round() as u8);
            pixels.push(((dy * 0.25 + 0.5).clamp(0.0, 1.0) * 255.0).round() as u8);
            pixels.push(255);
        }
    }
    pixels
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::model::{Material, ModelTable, ModelVertex, Part};
    use crate::data::load::load_game_from_texts_with_terrain;

    fn boulder_model() -> Model {
        let corners = [
            [-0.8, -0.8, 0.0],
            [0.8, -0.8, 0.0],
            [0.8, 0.8, 0.0],
            [-0.8, 0.8, 0.0],
            [-0.6, -0.6, 1.4],
            [0.6, -0.6, 1.4],
            [0.6, 0.6, 1.4],
            [-0.6, 0.6, 1.4],
        ];
        let vertices = corners
            .into_iter()
            .map(|position| ModelVertex {
                position,
                normal: [0.0, 0.0, 1.0],
                uv: [0.0, 0.0],
                tangent: [1.0, 0.0, 0.0, 1.0],
                color: [1.0; 4],
            })
            .collect();
        let indices = vec![
            0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7, 4, 5, 6, 4, 6,
            7,
        ];
        Model {
            parts: vec![Part {
                vertices,
                indices,
                material: 0,
            }],
            materials: vec![Material::plain()],
            size: [1.6, 1.6, 1.4],
            ..Model::placeholder("boulder")
        }
    }

    fn river_game(objects: &str) -> Game {
        let game_json = r##"{"name":"T","scene":{"width":24,"height":12,"background":"#000000","view_height":12,"camera":{"pitch":55}},"random_seed":1,"start_screen":"main","max_objects":100,"files":{"properties":"properties.json","scene":"scene.json","rules":"rules.json","screens":"screens.json","fonts":{},"terrain":"terrain.json"}}"##;
        let props = r#"{"properties":{"hero":"flag"}}"#;
        let screens = r#"{"screens":[{"name":"main","world_runs":true,"elements":[]}]}"#;
        let rules = r#"{"rules":[]}"#;
        let cols = 49;
        let rows = 25;
        let mut h_rows = Vec::with_capacity(rows);
        for r in 0..rows {
            let y = r as f64 / 2.0;
            let mut row = Vec::with_capacity(cols);
            for _ in 0..cols {
                let z = if (y - 6.0).abs() <= 2.5 { -1.0 } else { 0.8 };
                row.push(format!("{z}"));
            }
            h_rows.push(format!("[{}]", row.join(",")));
        }
        let terrain = format!(
            r##"{{"water":{{"color":"#2c4246","clarity":0.9,"ripple":0.6,"rivers":[{{"points":[[0,6,-0.2,10],[24,6,-0.5,10]]}}]}},"heights":[{}]}}"##,
            h_rows.join(",")
        );
        let scene = format!(r#"{{"objects":[{objects}]}}"#);
        load_game_from_texts_with_terrain(
            game_json,
            props,
            &scene,
            rules,
            screens,
            None,
            &[],
            Some(&terrain),
        )
        .expect("test river game loads")
        .0
    }

    fn sample_rgba(map: &WaterMap, scene_w: f64, scene_h: f64, x: f64, y: f64) -> [u8; 4] {
        let tx = ((x / scene_w) * map.width as f64)
            .floor()
            .clamp(0.0, (map.width - 1) as f64) as usize;
        let ty = ((y / scene_h) * map.height as f64)
            .floor()
            .clamp(0.0, (map.height - 1) as f64) as usize;
        let p = (ty * map.width as usize + tx) * 4;
        [
            map.pixels[p],
            map.pixels[p + 1],
            map.pixels[p + 2],
            map.pixels[p + 3],
        ]
    }

    #[test]
    fn emergent_boulder_produces_contact_foam_and_downstream_wake_only() {
        let game = river_game("");
        let terrain = game.world.terrain();
        let field = terrain.water_field().expect("water field");
        let range = field.range().expect("water range");
        let model = boulder_model();
        let obstacles = [StaticObstacle {
            model: &model,
            center: [10.0, 6.0],
            cos: 1.0,
            sin: 0.0,
            base: -1.0,
            scale: 1.0,
        }];
        let map = build_water_map_from_obstacles(
            1,
            field,
            terrain_grid(&game),
            [24, 12],
            range,
            &obstacles,
        )
        .expect("water map built");
        let at_upstream_edge = sample_rgba(&map, 24.0, 12.0, 9.20, 6.0);
        let at_lee_edge = sample_rgba(&map, 24.0, 12.0, 10.80, 6.0);
        assert!(
            at_upstream_edge[1] > 200,
            "water presence recorded at rock edge"
        );
        assert!(
            at_upstream_edge[2] > 75,
            "contact splash present at upstream rock waterline: {at_upstream_edge:?}"
        );
        assert!(
            at_upstream_edge[2] > at_lee_edge[2] + 20,
            "upstream contact splash ({at_upstream_edge:?}) must clearly exceed lee side ({at_lee_edge:?})"
        );

        let downstream = sample_rgba(&map, 24.0, 12.0, 11.8, 6.0);
        let upstream = sample_rgba(&map, 24.0, 12.0, 7.5, 6.0);
        assert!(
            downstream[3] > 60,
            "downstream wake present behind rock: {downstream:?}"
        );
        assert_eq!(upstream[3], 0, "no wake upstream of rock: {upstream:?}");
    }

    #[test]
    fn overhanging_object_above_water_creates_no_foam_or_wake() {
        let game = river_game("");
        let terrain = game.world.terrain();
        let field = terrain.water_field().expect("water field");
        let range = field.range().expect("water range");
        let model = boulder_model();
        // Local water at x=10 is ~-0.325; base=-0.02 hovers 0.30 cells above water.
        let obstacles = [StaticObstacle {
            model: &model,
            center: [10.0, 6.0],
            cos: 1.0,
            sin: 0.0,
            base: -0.02,
            scale: 1.0,
        }];
        let map = build_water_map_from_obstacles(
            1,
            field,
            terrain_grid(&game),
            [24, 12],
            range,
            &obstacles,
        )
        .expect("water map built");
        let at_bridge = sample_rgba(&map, 24.0, 12.0, 10.0, 6.0);
        let downstream = sample_rgba(&map, 24.0, 12.0, 12.0, 6.0);
        assert_eq!(at_bridge[2], 0, "low overhang creates no contact foam");
        assert_eq!(downstream[3], 0, "low overhang creates no wake");
    }

    #[test]
    fn moving_dry_land_model_does_not_invalidate_water_map_key() {
        let mut game = river_game("");
        game.properties
            .set_models(ModelTable::new(vec![boulder_model()]));
        game.world = crate::core::world::World::new(&game.properties);
        let cart = game.world.create();
        game.world
            .set_text(cart, property::MODEL, "boulder".to_string());
        game.world.set_vec2(cart, property::POSITION, [4.0, 0.2]);
        game.world.set_vec2(cart, property::SIZE, [1.6, 1.6]);
        game.world.set_base_z(cart, -0.3);

        let dry_before = water_map_key(7, &game);
        game.world.set_vec2(cart, property::POSITION, [14.0, 0.2]);
        let dry_after = water_map_key(7, &game);
        assert_eq!(
            dry_before, dry_after,
            "moving dry-land model outside water XY footprint must not change water_map_key"
        );

        game.world.set_vec2(cart, property::POSITION, [9.2, 5.2]);
        game.world.set_base_z(cart, -1.0);
        let wet_key = water_map_key(7, &game);
        assert_ne!(
            dry_after, wet_key,
            "moving model into the river must invalidate water_map_key"
        );
    }

    #[test]
    fn swaying_and_alpha_cutout_aquatic_flora_create_no_foam_or_wake() {
        let mut game = river_game("");
        let mut cutout_mat = Material::plain();
        cutout_mat.alpha_mode = AlphaMode::Mask;
        let mut reed_model = boulder_model();
        reed_model.name = "reeds".to_string();
        reed_model.materials = vec![cutout_mat];
        let mut sway_model = boulder_model();
        sway_model.name = "willow".to_string();
        game.properties
            .set_models(ModelTable::new(vec![reed_model, sway_model]));
        game.world = crate::core::world::World::new(&game.properties);

        let lily = game.world.create();
        game.world
            .set_text(lily, property::MODEL, "reeds".to_string());
        game.world.set_vec2(lily, property::POSITION, [9.2, 5.2]);
        game.world.set_vec2(lily, property::SIZE, [1.6, 1.6]);
        game.world.set_base_z(lily, -1.0);

        let willow = game.world.create();
        game.world
            .set_text(willow, property::MODEL, "willow".to_string());
        game.world.set_vec2(willow, property::POSITION, [15.2, 5.2]);
        game.world.set_vec2(willow, property::SIZE, [1.6, 1.6]);
        game.world.set_base_z(willow, -1.0);
        game.world.set_number(willow, property::SWAY, 0.5);

        let map = build_water_map(1, &game).expect("water map built");
        for (label, x) in [
            ("cutout reeds", 9.2),
            ("cutout wake", 11.8),
            ("sway plant", 15.2),
            ("sway wake", 17.8),
        ] {
            let px = sample_rgba(&map, 24.0, 12.0, x, 6.0);
            assert_eq!(px[2], 0, "{label} should not stamp contact foam: {px:?}");
            assert_eq!(px[3], 0, "{label} should not stamp wake: {px:?}");
        }
    }

    #[test]
    fn dry_scene_returns_no_water_map() {
        let game_json = r##"{"name":"T","scene":{"width":8,"height":8,"background":"#000000","view_height":8,"camera":{"pitch":55}},"random_seed":1,"start_screen":"main","max_objects":10,"files":{"properties":"properties.json","scene":"scene.json","rules":"rules.json","screens":"screens.json","fonts":{}}}"##;
        let props = r#"{"properties":{}}"#;
        let screens = r#"{"screens":[{"name":"main","world_runs":true,"elements":[]}]}"#;
        let rules = r#"{"rules":[]}"#;
        let (game, _, _) = load_game_from_texts_with_terrain(
            game_json,
            props,
            r#"{"objects":[]}"#,
            rules,
            screens,
            None,
            &[],
            None,
        )
        .expect("dry game loads");
        assert!(build_water_map(1, &game).is_none());
    }

    #[test]
    fn water_noise_texture_matches_periodic_value_noise_and_wraps_seamlessly() {
        let pixels = build_water_noise_pixels();
        assert_eq!(
            pixels.len(),
            (WATER_NOISE_SIZE * WATER_NOISE_SIZE * 4) as usize
        );
        let step = WATER_NOISE_PERIOD as f32 / WATER_NOISE_SIZE as f32;
        for (x, y) in [(0, 0), (17, 42), (128, 255), (255, 255)] {
            let at = ((y * WATER_NOISE_SIZE + x) * 4) as usize;
            let [val, dx, dy] =
                periodic_value_noise((x as f32 + 0.5) * step, (y as f32 + 0.5) * step);
            let got_v = f32::from(pixels[at]) / 255.0;
            let got_dx = (f32::from(pixels[at + 1]) / 255.0 - 0.5) * 4.0;
            let got_dy = (f32::from(pixels[at + 2]) / 255.0 - 0.5) * 4.0;
            assert!((got_v - val).abs() < 0.01, "{got_v} vs {val}");
            assert!((got_dx - dx).abs() < 0.025, "{got_dx} vs {dx}");
            assert!((got_dy - dy).abs() < 0.025, "{got_dy} vs {dy}");
            assert_eq!(pixels[at + 3], 255);
        }
        let left = periodic_value_noise(0.0, 5.25);
        let right = periodic_value_noise(WATER_NOISE_PERIOD as f32, 5.25);
        for (a, b) in left.iter().zip(right) {
            assert!((a - b).abs() < 1e-6, "{left:?} vs {right:?}");
        }
    }
}
