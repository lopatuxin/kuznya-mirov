//! «Трёхмерная сцена» → «Модели и движения», «Отрисовка»: где в кадре стоит каждый объект с `model`. Ни
//! видеокарты, ни браузера: `wasm::mod` переводит это в данные для `render::gpu_models`.

use std::collections::{HashMap, VecDeque};
use std::hash::{DefaultHasher, Hash, Hasher};
use std::rc::Rc;
use std::sync::Arc;

use block_compression::decode::decompress_blocks_as_rgba8;
use block_compression::{BC7Settings, CompressionVariant};

use crate::core::building;
use crate::core::camera::Camera3d;
use crate::core::climb;
use crate::core::game::Game;
use crate::core::math3::{Frustum, Mat4};
use crate::core::model::{Image, Model, ModelImage, ModelTable, PackedFormat, PackedImage};
use crate::core::property;
use crate::core::road_kinds::Junction;
use crate::core::skeleton::{GarmentSway, PoseScratch, Skeleton, Stance};
use crate::core::surface;
use crate::core::world::World;

use super::materials::{linear_to_srgb, srgb_to_linear};
use super::wind::{Motion, SwayObject3d, wind_3d_at};

/// Один объект модели в кадре: середина основания на земле с косинусом и синусом поворота, высота
/// основания, увеличение модели и растяжение вдоль её локальной оси +Y — у кусков дороги. Вершины модели уже
/// лежат серединой основания в начале.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ModelInstance {
    /// `[x, y, cos, sin]`.
    pub placement: [f32; 4],
    /// `[z, scale, stretch, tilt]`; `stretch` — единица у всего, кроме кусков дороги, `tilt` — наклон вдоль длины
    /// модели в радианах, нос выше при положительном, ноль у всего, кроме машины на подъёме.
    pub base: [f32; 4],
    /// «Здания», срез: 0 — модель рисуется целиком; положительное число — доля точек экрана, что отданы модели
    /// среза и у этой модели не рисуются; отрицательное — экземпляр модели среза, он рисует эту долю точек и тени
    /// не бросает.
    pub fade: f32,
    /// Дополнительный поворот предмета вместе с кистью; у обычных объектов единичный кватернион.
    pub attachment: [f32; 4],
    /// «Движения» → «Одежда и доспехи»: побитовая маска скрытых частей базовой модели (биты 0..32 по номеру материала).
    pub hidden_parts: u32,
    /// «Ветер и частицы» в 3D: `[lean_x, lean_y, height, flutter]` — двумерный наклон верха модели по ветру,
    /// полная высота модели в мире и сила шевеления веток; нули у неподвижных моделей.
    pub wind_sway: [f32; 4],
}

/// Объект с частью `BLEND`: номер модели и номер объекта в её списке кадра.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct BlendedDraw {
    pub model: u32,
    pub index: u32,
    /// Объект лежит в списке растворяющихся (`ModelDraws::dissolving`), а не в обычном.
    pub dissolving: bool,
}

/// Объекты каждой модели кадра по номеру модели, самая высокая точка среди них — по ней охватывается карта
/// теней, — и середины объектов, чьи модели имеют часть `BLEND`.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct ModelDraws {
    pub instances: Vec<Vec<ModelInstance>>,
    /// «Здания», срез: объекты, чьи точки делят основная модель и модель среза (`ModelInstance::fade` не ноль), по номеру
    /// модели. Рисуются конвейером с растворением; тени основной модели падают и от них.
    pub dissolving: Vec<Vec<ModelInstance>>,
    /// «Скелет и движения»: у модели со скелетом — матрицы суставов каждого её объекта в кадре, по порядку
    /// `instances`, по шестнадцать чисел на сустав, столбцами; у остальных пусто.
    pub bones: Vec<Vec<f32>>,
    pub top: f64,
    blended: Vec<(BlendedDraw, [f64; 3])>,
}

impl ModelDraws {
    /// Кладёт объект модели `model` с номером `at` в список кадра — обычный или растворяющихся; объект с частью
    /// `BLEND` встаёт ещё и в порядок смешивания по своей середине `reach`.
    fn add(&mut self, at: usize, model: &Model, instance: ModelInstance, reach: [f64; 3]) {
        let dissolving = instance.fade != 0.0;
        let list = if dissolving {
            &mut self.dissolving[at]
        } else {
            &mut self.instances[at]
        };
        if model.has_blend() {
            self.blended.push((
                BlendedDraw {
                    model: at as u32,
                    index: list.len() as u32,
                    dissolving,
                },
                reach,
            ));
        }
        list.push(instance);
    }

    /// «Свет и материалы», прозрачность: объекты с частью `BLEND` от дальнего к ближнему по середине объекта,
    /// как их рисовать; равноудалённые — в порядке моделей и объектов.
    pub fn blended_far_to_near(&self, camera: &Camera3d) -> Vec<BlendedDraw> {
        let reach = |middle: &[f64; 3]| camera.depth_key(*middle);
        let mut order: Vec<&(BlendedDraw, [f64; 3])> = self.blended.iter().collect();
        order.sort_by(|a, b| reach(&b.1).total_cmp(&reach(&a.1)));
        order.into_iter().map(|(draw, _)| *draw).collect()
    }
}

/// Куски видов дорог кадра по номеру модели и перекрёстки раскладки: сначала рисуются все куски, потом все
/// перекрёстки. Список перекрёстков общий с раскладкой и новый при каждой её пересборке.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct RoadDraws {
    pub pieces: Vec<Vec<ModelInstance>>,
    pub junctions: Rc<Vec<Junction>>,
    /// Изогнутые копии кусков дорог по дугам и склонам; рисуются теми же буферами, что перекрёстки.
    pub bent: Rc<Vec<Junction>>,
}

/// «Вид дороги»: куски раскладки `game` по моделям и её перекрёстки.
pub fn road_draws(game: &Game) -> RoadDraws {
    road_draws_culled(game, None)
}

/// То же с отсечением кусков дороги, чьи коробки не пересекают ни одну из переданных пирамид `frustums`.
pub fn road_draws_culled(game: &Game, frustums: Option<&[Frustum]>) -> RoadDraws {
    let models = game.world.models();
    let mut pieces = vec![Vec::new(); models.len()];
    let layout = game.road_kind_layout();
    for piece in layout.pieces() {
        if let Some(frustums) = frustums
            && let Some(model) = models.get(piece.model)
        {
            let (min, max) = rotated_aabb(AabbTransform {
                center: piece.center,
                base: piece.z,
                size: model.size,
                scale: piece.scale,
                stretch: piece.stretch,
                cos: piece.cos,
                sin: piece.sin,
                tilt: 0.0,
                pad_xy: 0.0,
                pad_z: 0.0,
            });
            if !frustums.iter().any(|f| f.intersects_aabb(min, max)) {
                continue;
            }
        }
        pieces[piece.model].push(ModelInstance {
            placement: [
                piece.center[0] as f32,
                piece.center[1] as f32,
                piece.cos as f32,
                piece.sin as f32,
            ],
            base: [
                piece.z as f32,
                piece.scale as f32,
                piece.stretch as f32,
                0.0,
            ],
            fade: 0.0,
            attachment: [0.0, 0.0, 0.0, 1.0],
            hidden_parts: 0,
            wind_sway: [0.0; 4],
        });
    }
    RoadDraws {
        pieces,
        junctions: Rc::clone(layout.junctions()),
        bent: Rc::clone(layout.bent_pieces()),
    }
}

/// Части перекрёстков одной модели в общих буферах: номер модели, номер её части, первый индекс и число индексов.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct JunctionRun {
    pub model: usize,
    pub part: usize,
    pub first: u32,
    pub count: u32,
}

/// Изогнутые копии частей всех перекрёстков в формате вершины модели (место, нормаль, точка картинки,
/// касательная, цвет) уже в осях мира и индексы по общему списку вершин; части одной модели лежат подряд.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct JunctionMesh {
    pub floats: Vec<f32>,
    pub indices: Vec<u32>,
    pub runs: Vec<JunctionRun>,
}

/// Числа на вершину в `JunctionMesh::floats`.
const JUNCTION_VERTEX_FLOATS: usize = 16;

/// «Вид дороги»: части `junctions` для видеокарты.
pub fn junction_mesh(junctions: &[Junction]) -> JunctionMesh {
    junction_mesh_of(&[junctions])
}

/// Части всех списков `lists` для видеокарты: перекрёстки и изогнутые копии кусков дорог одним набором буферов.
pub fn junction_mesh_of(lists: &[&[Junction]]) -> JunctionMesh {
    let mut order: Vec<&Junction> = lists.iter().flat_map(|list| list.iter()).collect();
    order.sort_by_key(|junction| junction.model);
    let mut mesh = JunctionMesh::default();
    let mut bases: Vec<Vec<u32>> = Vec::with_capacity(order.len());
    for junction in &order {
        let place = |local: f32, middle: f64| (f64::from(local) + middle) as f32;
        let mut part_bases = Vec::with_capacity(junction.parts.len());
        for part in &junction.parts {
            part_bases.push((mesh.floats.len() / JUNCTION_VERTEX_FLOATS) as u32);
            for vertex in &part.vertices {
                mesh.floats.extend([
                    place(vertex.position[0], junction.center[0]),
                    place(vertex.position[1], junction.center[1]),
                    place(vertex.position[2], junction.z),
                ]);
                mesh.floats.extend(vertex.normal);
                mesh.floats.extend(vertex.uv);
                mesh.floats.extend(vertex.tangent);
                mesh.floats.extend(vertex.color);
            }
        }
        bases.push(part_bases);
    }
    let mut start = 0;
    while start < order.len() {
        let model = order[start].model;
        let end = start
            + order[start..]
                .iter()
                .take_while(|junction| junction.model == model)
                .count();
        for part in 0..order[start].parts.len() {
            let first = mesh.indices.len() as u32;
            for (junction, part_bases) in order[start..end].iter().zip(&bases[start..end]) {
                if let Some(source) = junction.parts.get(part) {
                    mesh.indices
                        .extend(source.indices.iter().map(|index| part_bases[part] + index));
                }
            }
            let count = mesh.indices.len() as u32 - first;
            if count > 0 {
                mesh.runs.push(JunctionRun {
                    model,
                    part,
                    first,
                    count,
                });
            }
        }
        start = end;
    }
    mesh
}

/// Трёхмерные объекты с `model` и свойством `sway`, для расчёта пружин ветра в [`Motion::update_3d`].
pub fn sway_objects_3d<'a>(world: &'a World) -> impl Iterator<Item = SwayObject3d> + 'a {
    let models = world.models();
    world
        .three_d()
        .then(|| world.ids())
        .into_iter()
        .flatten()
        .filter_map(move |id| {
            let sway = world.number_like(id, property::SWAY)?.max(0.0);
            let name = world.text(id, property::MODEL)?;
            let index = models.index_of(name)?;
            let model = models.get(index)?;
            if model.parts.is_empty() {
                return None;
            }
            let position = world.vec2(id, property::POSITION)?;
            let size = world.vec2(id, property::SIZE)?;
            let scale = model.scale(world.number_like(id, property::HEIGHT));
            let height = model.size[2] * scale;
            if !height.is_finite() || height <= 0.0 {
                return None;
            }
            Some(SwayObject3d {
                id,
                generation: world.generation(id),
                model: index,
                sway,
                position: [position[0] + size[0] / 2.0, position[1] + size[1] / 2.0],
                height,
            })
        })
}

/// Самая высокая точка среди всех бросающих тень объектов мира с моделями — нужна до отсечения, чтобы
/// проекция солнца охватывала тени самых высоких объектов.
pub fn caster_top(game: &Game) -> f64 {
    let world = &game.world;
    let models = world.models();
    if models.is_empty() {
        return f64::NEG_INFINITY;
    }
    let mut top = f64::NEG_INFINITY;
    let mut worn: Vec<(usize, &Model)> = Vec::new();
    for id in world.ids() {
        let Some(name) = world.text(id, property::MODEL) else {
            continue;
        };
        let Some(index) = models.index_of(name) else {
            continue;
        };
        let Some(model) = models.get(index) else {
            continue;
        };
        if model.parts.is_empty()
            || world.vec2(id, property::POSITION).is_none()
            || world.vec2(id, property::SIZE).is_none()
        {
            continue;
        }
        let scale = model.scale(world.number_like(id, property::HEIGHT));
        let base = world.base_z(id);
        if model.casts_shadow() {
            top = top.max(base + model.size[2] * scale);
        }
        if model.skeleton.is_some() {
            worn_items_of(world, models, id, &mut worn);
            for &(_, garment) in &worn {
                if garment.skeleton.is_some() && garment.casts_shadow() {
                    let h = (f64::from(garment.building.shift[2] - model.building.shift[2])
                        + garment.size[2])
                        .max(0.0);
                    top = top.max(base + h * scale);
                }
            }
            for slot in held_items_of(world, models, id).into_iter().flatten() {
                if slot.1.casts_shadow() {
                    top = top.max(base + (model.size[2] + slot.1.size[2]) * scale);
                }
            }
        }
    }
    top
}

struct AabbTransform {
    center: [f64; 2],
    base: f64,
    size: [f64; 3],
    scale: f64,
    stretch: f64,
    cos: f64,
    sin: f64,
    tilt: f64,
    pad_xy: f64,
    pad_z: f64,
}

fn rotated_aabb(t: AabbTransform) -> ([f32; 3], [f32; 3]) {
    let hx = t.size[0] * t.scale * 0.5;
    let hy = t.size[1] * t.scale * t.stretch * 0.5;
    let hz = t.size[2] * t.scale;
    let tilt_extra = if t.tilt != 0.0 {
        (hy + hz) * t.tilt.abs().sin()
    } else {
        0.0
    };
    let rx = t.cos.abs() * hx + t.sin.abs() * hy + tilt_extra + t.pad_xy;
    let ry = t.sin.abs() * hx + t.cos.abs() * hy + tilt_extra + t.pad_xy;
    (
        [
            (t.center[0] - rx) as f32,
            (t.center[1] - ry) as f32,
            (t.base - tilt_extra - t.pad_z) as f32,
        ],
        [
            (t.center[0] + rx) as f32,
            (t.center[1] + ry) as f32,
            (t.base + hz + tilt_extra + t.pad_z) as f32,
        ],
    )
}

struct CullCandidate<'a> {
    world: &'a World,
    models: &'a ModelTable,
    id: u32,
    model: &'a Model,
    middle: [f64; 2],
    base: f64,
    scale: f64,
    cos: f64,
    sin: f64,
    tilt: f64,
    wind_sway: [f32; 4],
    cutaway: Option<(usize, &'a Model, f32)>,
}

const GROUND_ALIGN_MAX_TILT_RAD: f64 = 38.0 * std::f64::consts::PI / 180.0;

fn ground_align_quaternion(world_normal: [f64; 3], factor: f32, cos: f64, sin: f64) -> [f32; 4] {
    if !factor.is_finite() || factor <= 0.0 {
        return [0.0, 0.0, 0.0, 1.0];
    }
    let [rx, ry, rz] = world_normal;
    if !rx.is_finite() || !ry.is_finite() || !rz.is_finite() {
        return [0.0, 0.0, 0.0, 1.0];
    }
    let n_len = (rx * rx + ry * ry + rz * rz).sqrt();
    if n_len < 1e-6 {
        return [0.0, 0.0, 0.0, 1.0];
    }
    let nx = rx / n_len;
    let ny = ry / n_len;
    let nz = (rz / n_len).clamp(-1.0, 1.0);
    let horiz = nx.hypot(ny);
    if horiz < 1e-6 {
        return [0.0, 0.0, 0.0, 1.0];
    }
    let full_angle = horiz.atan2(nz.max(1e-6));
    let angle = (full_angle * f64::from(factor)).min(GROUND_ALIGN_MAX_TILT_RAD);
    let (sa, ca) = angle.sin_cos();
    let dir_x = nx / horiz;
    let dir_y = ny / horiz;
    let wx = dir_x * sa;
    let wy = dir_y * sa;
    let lx = cos * wx + sin * wy;
    let ly = -sin * wx + cos * wy;
    let lz = ca;
    let qx = -ly;
    let qy = lx;
    let qw = 1.0 + lz;
    let len = (qx * qx + qy * qy + qw * qw).sqrt();
    if !len.is_finite() || len < 1e-8 {
        return [0.0, 0.0, 0.0, 1.0];
    }
    [(qx / len) as f32, (qy / len) as f32, 0.0, (qw / len) as f32]
}

fn object_in_frustums(c: &CullCandidate<'_>, frustums: &[Frustum]) -> bool {
    let mut pad_xy = 0.0;
    let mut pad_z = 0.0;
    if c.model.align_ground > 0.0 && c.model.skeleton.is_none() && c.model.building.solid.is_none()
    {
        let hx = c.model.size[0] * c.scale * 0.5;
        let hy = c.model.size[1] * c.scale * 0.5;
        let radius_xy = hx.hypot(hy);
        let height = c.model.size[2] * c.scale;
        let sin_max = GROUND_ALIGN_MAX_TILT_RAD.sin();
        pad_xy += height * sin_max + (radius_xy - hx.min(hy));
        pad_z += radius_xy * sin_max;
    }
    if c.wind_sway[2] > 0.0 {
        pad_xy += f64::from(c.wind_sway[0].abs().max(c.wind_sway[1].abs()))
            + f64::from(c.wind_sway[3]) * 0.35
            + 0.25;
        pad_z += f64::from(c.wind_sway[3]) * 0.15 + 0.25;
    }
    if c.model.skeleton.is_some() {
        let held_extra = held_items_of(c.world, c.models, c.id)
            .into_iter()
            .flatten()
            .map(|(_, item)| item.size[0].max(item.size[1]).max(item.size[2]) * c.scale)
            .fold(0.0, f64::max);
        let reach =
            c.model.size[0].max(c.model.size[1]).max(c.model.size[2]) * c.scale + held_extra + 2.0;
        pad_xy += reach;
        pad_z += reach;
    }
    let (min, max) = rotated_aabb(AabbTransform {
        center: c.middle,
        base: c.base,
        size: c.model.size,
        scale: c.scale,
        stretch: 1.0,
        cos: c.cos,
        sin: c.sin,
        tilt: c.tilt,
        pad_xy,
        pad_z,
    });
    if frustums.iter().any(|f| f.intersects_aabb(min, max)) {
        return true;
    }
    if let Some((_, cut, _)) = c.cutaway {
        let dx = f64::from(cut.building.shift[0] - c.model.building.shift[0]) * c.scale;
        let dy = f64::from(cut.building.shift[1] - c.model.building.shift[1]) * c.scale;
        let cut_center = [
            c.middle[0] + c.cos * dx - c.sin * dy,
            c.middle[1] + c.sin * dx + c.cos * dy,
        ];
        let cut_base =
            c.base + f64::from(cut.building.shift[2] - c.model.building.shift[2]) * c.scale;
        let (cmin, cmax) = rotated_aabb(AabbTransform {
            center: cut_center,
            base: cut_base,
            size: cut.size,
            scale: c.scale,
            stretch: 1.0,
            cos: c.cos,
            sin: c.sin,
            tilt: 0.0,
            pad_xy: 0.0,
            pad_z: 0.0,
        });
        return frustums.iter().any(|f| f.intersects_aabb(cmin, cmax));
    }
    false
}

/// Объекты мира с `model`, `position` и `size`, разложенные по моделям. Модель без частей не рисуется.
pub fn model_draws(game: &Game) -> ModelDraws {
    model_draws_culled(game, None, None)
}

/// То же с качанием моделей по ветру из часов движения `motion`.
pub fn model_draws_with_motion(game: &Game, motion: Option<&Motion>) -> ModelDraws {
    model_draws_culled(game, motion, None)
}

/// То же с качанием по ветру и отсечением объектов, чьи коробки (включая ветер, срез, одежду и
/// предметы в руках) не пересекают ни одну из переданных пирамид `frustums`.
pub fn model_draws_culled(
    game: &Game,
    motion: Option<&Motion>,
    frustums: Option<&[Frustum]>,
) -> ModelDraws {
    let world = &game.world;
    let models = world.models();
    let mut draws = ModelDraws {
        instances: vec![Vec::new(); models.len()],
        dissolving: vec![Vec::new(); models.len()],
        bones: vec![Vec::new(); models.len()],
        top: f64::NEG_INFINITY,
        blended: Vec::new(),
    };
    if models.is_empty() {
        return draws;
    }
    let mut posing = Posing::default();
    let mut worn: Vec<(usize, &Model)> = Vec::new();
    let mut worn_refs: Vec<&Model> = Vec::new();
    for id in world.ids() {
        let Some(name) = world.text(id, property::MODEL) else {
            continue;
        };
        let Some(index) = models.index_of(name) else {
            continue;
        };
        let (Some(model), Some(position), Some(size)) = (
            models.get(index),
            world.vec2(id, property::POSITION),
            world.vec2(id, property::SIZE),
        ) else {
            continue;
        };
        if model.parts.is_empty() {
            continue;
        }
        let scale = model.scale(world.number_like(id, property::HEIGHT));
        let (sin, cos) = building::view_rotation(world, id).sin_cos();
        let base = world.base_z(id);
        let middle = [position[0] + size[0] / 2.0, position[1] + size[1] / 2.0];
        let cutaway = cutaway_of(world, models, id, model);
        let world_height = model.size[2] * scale;
        let tilt = world.tilt(id);
        let wind_sway = motion
            .filter(|_| {
                cutaway.is_none()
                    && world.number_like(id, property::SWAY).is_some()
                    && world_height > 0.0
            })
            .map_or([0.0; 4], |motion| {
                let (lean, flutter) = motion.sway_3d(id, world.generation(id));
                if lean == [0.0, 0.0] && flutter == 0.0 {
                    [0.0; 4]
                } else {
                    [lean[0], lean[1], world_height as f32, flutter]
                }
            });
        if let Some(frustums) = frustums
            && !object_in_frustums(
                &CullCandidate {
                    world,
                    models,
                    id,
                    model,
                    middle,
                    base,
                    scale,
                    cos,
                    sin,
                    tilt,
                    wind_sway,
                    cutaway,
                },
                frustums,
            )
        {
            continue;
        }
        if model.casts_shadow() {
            draws.top = draws.top.max(base + model.size[2] * scale);
        }
        let stance = Stance {
            place: middle,
            cos,
            sin,
            scale,
            base,
        };
        let held = held_items_of(world, models, id);
        let held_refs = held.map(|entry| entry.map(|(_, item)| item));
        let hidden_parts = if model.skeleton.is_some() {
            worn_items_of(world, models, id, &mut worn);
            worn_refs.clear();
            worn_refs.extend(
                worn.iter()
                    .filter(|(_, garment)| garment.skeleton.is_some())
                    .map(|&(_, garment)| garment),
            );
            model.hidden_parts_mask(&worn_refs)
        } else {
            worn.clear();
            0
        };
        let hands = model
            .skeleton
            .as_ref()
            .map(|skeleton| {
                posing.pose(
                    game,
                    id,
                    skeleton,
                    &stance,
                    &held_refs,
                    &mut draws.bones[index],
                )
            })
            .unwrap_or([None, None]);
        let attachment = if cutaway.is_none()
            && model.align_ground > 0.0
            && model.skeleton.is_none()
            && model.building.solid.is_none()
            && tilt == 0.0
        {
            let normal = world.terrain().normal_at(middle[0], middle[1]);
            ground_align_quaternion(normal, model.align_ground, cos, sin)
        } else {
            [0.0, 0.0, 0.0, 1.0]
        };
        let instance = ModelInstance {
            placement: [middle[0] as f32, middle[1] as f32, cos as f32, sin as f32],
            base: [base as f32, scale as f32, 1.0, tilt as f32],
            fade: cutaway.map_or(0.0, |(_, _, share)| share),
            attachment,
            hidden_parts,
            wind_sway,
        };
        let reach = [middle[0], middle[1], base + model.size[2] * scale / 2.0];
        draws.add(index, model, instance, reach);
        if !worn.is_empty()
            && let Some(wearer_skeleton) = model.skeleton.as_ref()
        {
            let sway = garment_sway_of(game, id, middle, (cos, sin), motion);
            for &(w_idx, garment) in &worn {
                let Some(garment_skeleton) = garment.skeleton.as_ref() else {
                    continue;
                };
                wearer_skeleton.worn_skin_matrices_with_sway(
                    &mut posing.scratch,
                    garment_skeleton,
                    &sway,
                    &mut posing.matrices,
                );
                draws.bones[w_idx].extend(posing.matrices.iter().flatten().flatten());
                if garment.casts_shadow() {
                    let top = (f64::from(garment.building.shift[2] - model.building.shift[2])
                        + garment.size[2])
                        .max(0.0);
                    draws.top = draws.top.max(base + top * scale);
                }
                let worn_instance = ModelInstance {
                    hidden_parts: 0,
                    ..instance
                };
                draws.add(w_idx, garment, worn_instance, reach);
            }
        }
        if let Some((at, cut, share)) = cutaway {
            push_cutaway(&mut draws, (at, cut, share), model, instance, (sin, cos));
        }
        for (item_entry, hand) in held.into_iter().zip(hands) {
            if let (Some((at, item)), Some(hand)) = (item_entry, hand) {
                let instance = held_instance(item, &hand, &stance);
                let base = f64::from(instance.base[0]);
                let scale = f64::from(instance.base[1]);
                if item.casts_shadow() {
                    draws.top = draws.top.max(base + item.size[2] * scale);
                }
                let reach = [
                    f64::from(instance.placement[0]),
                    f64::from(instance.placement[1]),
                    base + item.size[2] * scale / 2.0,
                ];
                draws.add(at, item, instance, reach);
            }
        }
    }
    draws
}

fn held_items_of<'a>(
    world: &World,
    models: &'a ModelTable,
    id: u32,
) -> [Option<(usize, &'a Model)>; 2] {
    let explicit = world.held_models(id);
    if explicit.iter().any(Option::is_some) {
        return explicit.map(|slot| {
            let at = slot?;
            let item = models.get(at)?;
            (!item.parts.is_empty()).then_some((at, item))
        });
    }
    let Some(items) = world.hold(id, property::HOLD) else {
        return [None, None];
    };
    let mut slots = [None, None];
    for name in items {
        if let Some(at) = models.index_of(name)
            && let Some(item) = models.get(at).filter(|item| !item.parts.is_empty())
        {
            let slot = match item.held_hand {
                crate::core::model::HeldHand::Left => 0,
                crate::core::model::HeldHand::Right => 1,
            };
            slots[slot] = Some((at, item));
        }
    }
    slots
}

fn garment_sway_of(
    game: &Game,
    id: u32,
    middle: [f64; 2],
    (cos, sin): (f64, f64),
    motion: Option<&Motion>,
) -> GarmentSway {
    let (anim_time, anim_speed) = game.world.motion(id).sway_drive();
    let t = match motion {
        Some(m) if m.clock_steps() > 0.0 => m.clock_steps() / 60.0,
        _ if anim_speed > 0.0 => f64::from(anim_time),
        _ => return GarmentSway::REST,
    };
    let wind_w = if motion.is_some() {
        wind_3d_at(game.wind(), middle, t)
    } else {
        game.wind()
    };
    let local_x = (cos * wind_w[0] + sin * wind_w[1]) as f32;
    let local_y = (-sin * wind_w[0] + cos * wind_w[1]) as f32;
    GarmentSway {
        time: t as f32,
        wind_local: [local_x, local_y],
        speed: anim_speed,
        seed: (id as f32) * 1.73,
    }
}

fn worn_items_of<'a>(
    world: &World,
    models: &'a ModelTable,
    id: u32,
    out: &mut Vec<(usize, &'a Model)>,
) {
    out.clear();
    let explicit = world.worn_models(id);
    if !explicit.is_empty() {
        for &at in explicit {
            if let Some(garment) = models.get(at).filter(|g| !g.parts.is_empty()) {
                out.push((at, garment));
            }
        }
        return;
    }
    let Some(items) = world.outfit(id, property::OUTFIT) else {
        return;
    };
    for name in items {
        if let Some(at) = models.index_of(name)
            && let Some(garment) = models.get(at).filter(|g| !g.parts.is_empty())
        {
            out.push((at, garment));
        }
    }
}

fn held_instance(item: &Model, hand: &Mat4, stance: &Stance) -> ModelInstance {
    let shifted: [f32; 3] = std::array::from_fn(|row| {
        (0..3)
            .map(|k| hand[k][row] * item.building.shift[k])
            .sum::<f32>()
    });
    let origin: [f32; 3] = std::array::from_fn(|axis| hand[3][axis] + shifted[axis]);
    let place = stance.world(origin);
    ModelInstance {
        placement: [
            place[0] as f32,
            place[1] as f32,
            stance.cos as f32,
            stance.sin as f32,
        ],
        base: [
            (stance.base + stance.scale * f64::from(origin[2])) as f32,
            stance.scale as f32,
            1.0,
            0.0,
        ],
        fade: 0.0,
        attachment: rotation_quaternion(hand),
        hidden_parts: 0,
        wind_sway: [0.0; 4],
    }
}

fn rotation_quaternion(matrix: &Mat4) -> [f32; 4] {
    let unit = |column: usize| {
        let v = matrix[column];
        let length = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt().max(1e-20);
        [v[0] / length, v[1] / length, v[2] / length]
    };
    let (x, y, z) = (unit(0), unit(1), unit(2));
    let trace = x[0] + y[1] + z[2];
    if trace > 0.0 {
        let s = (trace + 1.0).sqrt() * 2.0;
        [
            (y[2] - z[1]) / s,
            (z[0] - x[2]) / s,
            (x[1] - y[0]) / s,
            0.25 * s,
        ]
    } else if x[0] > y[1] && x[0] > z[2] {
        let s = (1.0 + x[0] - y[1] - z[2]).sqrt() * 2.0;
        [
            0.25 * s,
            (y[0] + x[1]) / s,
            (z[0] + x[2]) / s,
            (y[2] - z[1]) / s,
        ]
    } else if y[1] > z[2] {
        let s = (1.0 + y[1] - x[0] - z[2]).sqrt() * 2.0;
        [
            (y[0] + x[1]) / s,
            0.25 * s,
            (z[1] + y[2]) / s,
            (z[0] - x[2]) / s,
        ]
    } else {
        let s = (1.0 + z[2] - x[0] - y[1]).sqrt() * 2.0;
        [
            (z[0] + x[2]) / s,
            (z[1] + y[2]) / s,
            0.25 * s,
            (x[1] - y[0]) / s,
        ]
    }
}

/// «Здания»: модель среза объекта `id` и доля точек, отданных ей, пока эта доля больше нуля. Срез со скелетом не
/// рисуется: ряды матриц суставов считаются по моделям с объектами.
fn cutaway_of<'a>(
    world: &World,
    models: &'a ModelTable,
    id: u32,
    model: &Model,
) -> Option<(usize, &'a Model, f32)> {
    let at = model.building.cutaway?;
    let cut = models.get(at)?;
    let share = building::dissolve_share(world, id);
    let drawable = !cut.parts.is_empty() && cut.skeleton.is_none() && model.skeleton.is_none();
    (share > 0.0 && drawable).then_some((at, cut, share))
}

/// «Здания»: экземпляр модели среза на месте основного `instance` `main`: файлы обеих моделей лежат в одних осях, поэтому
/// срез сдвигается на разницу точек, что легли у них в начало осей, и тот же размер. Тени он не бросает.
fn push_cutaway(
    draws: &mut ModelDraws,
    (at, cut, share): (usize, &Model, f32),
    main: &Model,
    instance: ModelInstance,
    (sin, cos): (f64, f64),
) {
    let shift: [f64; 3] =
        std::array::from_fn(|axis| f64::from(cut.building.shift[axis] - main.building.shift[axis]));
    let scale = f64::from(instance.base[1]);
    let (dx, dy) = (shift[0] * scale, shift[1] * scale);
    let place = [
        f64::from(instance.placement[0]) + cos * dx - sin * dy,
        f64::from(instance.placement[1]) + sin * dx + cos * dy,
    ];
    let base = f64::from(instance.base[0]) + shift[2] * scale;
    let reach = [place[0], place[1], base + cut.size[2] * scale / 2.0];
    let cutaway = ModelInstance {
        placement: [
            place[0] as f32,
            place[1] as f32,
            instance.placement[2],
            instance.placement[3],
        ],
        base: [base as f32, instance.base[1], 1.0, 0.0],
        fade: -share,
        attachment: [0.0, 0.0, 0.0, 1.0],
        hidden_parts: 0,
        wind_sway: [0.0; 4],
    };
    draws.add(at, cut, cutaway, reach);
}

/// Рабочие буферы поз, общие на все объекты кадра.
#[derive(Default)]
struct Posing {
    scratch: PoseScratch,
    matrices: Vec<Mat4>,
}

impl Posing {
    /// Дописывает в `out` матрицы суставов объекта `id`: поза его движения, а у модели со ступнями — ещё и ступни на
    /// земле, настилах и ступеньках под ними; у лезущего по лестнице кисти и ступни — на перекладинах, а пол под ступнями
    /// не ищется: на краю настила он то наверху, то на земле, и таз прыгал бы.
    fn pose(
        &mut self,
        game: &Game,
        id: u32,
        skeleton: &Skeleton,
        stance: &Stance,
        held: &[Option<&Model>; 2],
        out: &mut Vec<f32>,
    ) -> [Option<Mat4>; 2] {
        let world = &game.world;
        skeleton.pose(&world.motion(id).blend(skeleton), &mut self.scratch);
        let grip = climb::grip(world, id);
        if skeleton.legs.is_some() && grip.is_none() {
            let scene = [f64::from(game.scene.width), f64::from(game.scene.height)];
            let inside = |point: [f64; 2]| {
                (0.0..=scene[0]).contains(&point[0]) && (0.0..=scene[1]).contains(&point[1])
            };
            skeleton.plant_feet(
                stance,
                |point| inside(point).then(|| surface::ground_at(world, id, point, stance.base)),
                &mut self.scratch,
            );
        }
        if let Some(grip) = &grip {
            skeleton.grip_ladder(stance, grip, &mut self.scratch);
        }
        let reach_support = grip.is_none() && held.iter().flatten().count() == 1;
        let hands = held.map(|slot| {
            slot.and_then(|item| skeleton.hold_item(item, reach_support, &mut self.scratch))
        });
        skeleton.skin_matrices(&self.scratch, &mut self.matrices);
        out.extend(self.matrices.iter().flatten().flatten());
        hands
    }
}

/// Одна ступень уменьшения картинки модели: четыре байта на точку.
#[derive(Debug, Clone, PartialEq)]
pub struct MipLevel {
    pub width: u32,
    pub height: u32,
    pub pixels: Vec<u8>,
}

/// Ступени уменьшения картинки до одной точки, с первой, которая влезает в `max_side`. Цвет `srgb`
/// усредняется в линейной яркости, остальные карты — как есть.
///
/// У картинки цвета с прозрачностью цвет прозрачных точек не виден, но выборка с краю и уменьшение смешивают его с
/// краем рисунка: фон, на котором рисунок нарисован, ложится каймой по силуэту. Поэтому прозрачные точки берут
/// цвет ближайшей непрозрачной, а уменьшение усредняет цвет с весом прозрачности. У остальных карт четвёртый канал
/// не прозрачность, их это не касается.
pub fn mip_chain(image: &Image, srgb: bool, max_side: u32) -> Vec<MipLevel> {
    let mut level = MipLevel {
        width: image.width,
        height: image.height,
        pixels: image.pixels.clone(),
    };
    let cutout = srgb
        && level
            .pixels
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| pixel[3] < 255);
    if cutout {
        bleed_into_transparent(&mut level);
    }
    let mut chain = Vec::new();
    loop {
        let last = level.width <= 1 && level.height <= 1;
        let next = (!last).then(|| shrink(&level, srgb, cutout));
        if level.width <= max_side && level.height <= max_side {
            chain.push(level);
        }
        match next {
            Some(next) => level = next,
            None => return chain,
        }
    }
}

/// Цвет каждой полностью прозрачной точки — цвет ближайшей по шагам точки с прозрачностью больше нуля; сама
/// прозрачность не меняется. Картинка без единой видимой точки остаётся как есть.
fn bleed_into_transparent(level: &mut MipLevel) {
    let (width, height) = (level.width as usize, level.height as usize);
    let pixels = &mut level.pixels;
    let mut filled: Vec<bool> = pixels
        .as_chunks::<4>()
        .0
        .iter()
        .map(|pixel| pixel[3] > 0)
        .collect();
    let mut queue: VecDeque<usize> = (0..filled.len()).filter(|&i| filled[i]).collect();
    while let Some(from) = queue.pop_front() {
        let (x, y) = (from % width, from / width);
        let neighbours = [
            (x > 0).then(|| from - 1),
            (x + 1 < width).then(|| from + 1),
            (y > 0).then(|| from - width),
            (y + 1 < height).then(|| from + width),
        ];
        for to in neighbours.into_iter().flatten() {
            if !filled[to] {
                filled[to] = true;
                pixels.copy_within(from * 4..from * 4 + 3, to * 4);
                queue.push_back(to);
            }
        }
    }
}

/// Вдвое меньше по каждой стороне (не меньше точки): каждая новая точка — среднее до четырёх старых. С
/// `cutout` цвет усредняется с весом прозрачности: прозрачные точки в цвет не входят.
fn shrink(level: &MipLevel, srgb: bool, cutout: bool) -> MipLevel {
    let (width, height) = ((level.width / 2).max(1), (level.height / 2).max(1));
    let mut pixels = Vec::with_capacity(width as usize * height as usize * 4);
    let at = |x: u32, y: u32| (y as usize * level.width as usize + x as usize) * 4;
    for y in 0..height {
        for x in 0..width {
            let sources = [
                (2 * x, 2 * y),
                ((2 * x + 1).min(level.width - 1), 2 * y),
                (2 * x, (2 * y + 1).min(level.height - 1)),
                (
                    (2 * x + 1).min(level.width - 1),
                    (2 * y + 1).min(level.height - 1),
                ),
            ];
            let weights = sources.map(|(sx, sy)| {
                if cutout {
                    f32::from(level.pixels[at(sx, sy) + 3])
                } else {
                    1.0
                }
            });
            let total: f32 = weights.iter().sum();
            let weights = if total > 0.0 { weights } else { [1.0; 4] };
            for channel in 0..4 {
                let weighted = channel < 3;
                let (sum, count) = sources.iter().zip(weights).fold(
                    (0.0, 0.0),
                    |(sum, count), (&(sx, sy), weight)| {
                        let byte = level.pixels[at(sx, sy) + channel];
                        let value = if srgb && channel < 3 {
                            srgb_to_linear(byte)
                        } else {
                            f32::from(byte) / 255.0
                        };
                        let weight = if weighted { weight } else { 1.0 };
                        (sum + value * weight, count + weight)
                    },
                );
                let mean: f32 = sum / count;
                pixels.push(if srgb && channel < 3 {
                    linear_to_srgb(mean)
                } else {
                    (mean * 255.0).round() as u8
                });
            }
        }
    }
    MipLevel {
        width,
        height,
        pixels,
    }
}

/// Картинка модели, как она ляжет в текстуру видеокарты: все ступени уменьшения подряд от самой крупной.
#[derive(Debug, Clone, PartialEq)]
pub struct TextureUpload {
    pub format: PackedFormat,
    pub width: u32,
    pub height: u32,
    pub levels: u32,
    pub data: Vec<u8>,
}

/// Точки, что разжала страница, со ступенями уменьшения до одной точки, начиная с первой, что влезает в `max_side`.
pub fn pixels_upload(image: &Image, srgb: bool, max_side: u32) -> TextureUpload {
    let chain = mip_chain(image, srgb, max_side);
    let (width, height) = chain.first().map_or((1, 1), |top| (top.width, top.height));
    TextureUpload {
        format: if srgb {
            PackedFormat::Rgba8Srgb
        } else {
            PackedFormat::Rgba8
        },
        width,
        height,
        levels: chain.len().max(1) as u32,
        data: chain.into_iter().flat_map(|level| level.pixels).collect(),
    }
}

/// Сжатый файл со своими ступенями из файла, начиная с первой, что влезает в `max_side`. Видеокарта читает BC
/// (`bc`) — блоки ложатся как есть; нет — каждая ступень разжимается на процессоре в четыре байта на точку.
pub fn packed_upload(image: &PackedImage, bc: bool, max_side: u32) -> TextureUpload {
    let kept: Vec<(u32, u32, &Vec<u8>)> = image
        .levels
        .iter()
        .enumerate()
        .map(|(level, data)| {
            let side = |full: u32| (full >> level).max(1);
            (side(image.width), side(image.height), data)
        })
        .filter(|&(width, height, _)| width <= max_side && height <= max_side)
        .collect();
    let (width, height) = kept
        .first()
        .map_or((1, 1), |&(width, height, _)| (width, height));
    let unpack = image.format.is_block() && !bc;
    let format = match (unpack, image.format.is_srgb()) {
        (false, _) => image.format,
        (true, true) => PackedFormat::Rgba8Srgb,
        (true, false) => PackedFormat::Rgba8,
    };
    let data = kept
        .iter()
        .flat_map(|&(width, height, data)| {
            if unpack {
                unpack_level(image.format, width, height, data)
            } else {
                data.clone()
            }
        })
        .collect();
    TextureUpload {
        format,
        width,
        height,
        levels: kept.len().max(1) as u32,
        data,
    }
}

/// Блоки одной ступени BC в четыре байта на точку; у BC5 синий и прозрачность нули. Ступень, чьи стороны не кратны
/// четырём, разжимается до целых блоков и обрезается.
fn unpack_level(format: PackedFormat, width: u32, height: u32, blocks: &[u8]) -> Vec<u8> {
    let (padded_width, padded_height) = (width.next_multiple_of(4), height.next_multiple_of(4));
    let variant = match format {
        PackedFormat::Bc5 => CompressionVariant::BC5,
        _ => CompressionVariant::BC7(BC7Settings::alpha_basic()),
    };
    let mut padded = vec![0u8; padded_width as usize * padded_height as usize * 4];
    decompress_blocks_as_rgba8(variant, padded_width, padded_height, blocks, &mut padded);
    if padded_width == width && padded_height == height {
        return padded;
    }
    let row = width as usize * 4;
    padded
        .chunks_exact(padded_width as usize * 4)
        .take(height as usize)
        .flat_map(|line| &line[..row])
        .copied()
        .collect()
}

/// Что ляжет в текстуру видеокарты для `image` в роли `srgb`: сжатый файл — со своим форматом, остальное — точки.
pub fn image_upload(image: &ModelImage, srgb: bool, bc: bool, max_side: u32) -> TextureUpload {
    match image {
        ModelImage::Pixels(image) => pixels_upload(image, srgb, max_side),
        ModelImage::Packed(image) => packed_upload(image, bc, max_side),
    }
}

/// Ширина, высота, роль цвета и хеш точек: по ним ищутся одинаковые картинки страницы.
type PixelsKey = (u32, u32, bool, u64);

/// Номера текстур картинок моделей игры: сжатый файл — одна текстура, сколько бы моделей и материалов на него ни
/// ссылалось, а одинаковые точки в одной роли цвета (sRGB или нет) — тоже одна.
#[derive(Default)]
pub struct ImageSlots<'a> {
    /// Картинка, уже названная по адресу в таблице моделей и роли: её точки второй раз не хешируются.
    visited: HashMap<(usize, bool), usize>,
    packed: HashMap<usize, usize>,
    pixels: HashMap<PixelsKey, Vec<(&'a Image, usize)>>,
    count: usize,
}

impl<'a> ImageSlots<'a> {
    /// Номер текстуры картинки `image` в роли `srgb` и признак, что номер новый — текстуру под него ещё не создавали.
    pub fn slot(&mut self, image: &'a ModelImage, srgb: bool) -> (usize, bool) {
        let address = (std::ptr::from_ref(image) as usize, srgb);
        if let Some(&slot) = self.visited.get(&address) {
            return (slot, false);
        }
        let known = match image {
            ModelImage::Packed(file) => self.packed.get(&(Arc::as_ptr(file) as usize)).copied(),
            ModelImage::Pixels(pixels) => self
                .pixels
                .get(&pixels_key(pixels, srgb))
                .and_then(|same| same.iter().find(|(other, _)| *other == pixels))
                .map(|&(_, slot)| slot),
        };
        let slot = known.unwrap_or(self.count);
        if known.is_none() {
            self.count += 1;
            match image {
                ModelImage::Packed(file) => {
                    self.packed.insert(Arc::as_ptr(file) as usize, slot);
                }
                ModelImage::Pixels(pixels) => self
                    .pixels
                    .entry(pixels_key(pixels, srgb))
                    .or_default()
                    .push((pixels, slot)),
            }
        }
        self.visited.insert(address, slot);
        (slot, known.is_none())
    }
}

fn pixels_key(image: &Image, srgb: bool) -> PixelsKey {
    let mut hasher = DefaultHasher::new();
    image.pixels.hash(&mut hasher);
    (image.width, image.height, srgb, hasher.finish())
}

/// Сколько текстур картинок моделей на видеокарте и сколько байт они занимают со всеми ступенями уменьшения.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct ImageStats {
    pub textures: usize,
    pub bytes: u64,
}

impl ImageStats {
    /// Строка консоли браузера после загрузки игры: «картинки моделей: 47 на видеокарте, 212 МБ».
    pub fn line(&self) -> String {
        let megabytes = self.bytes as f64 / (1024.0 * 1024.0);
        let size = if megabytes < 10.0 {
            format!("{megabytes:.1}").replace('.', ",")
        } else {
            format!("{}", megabytes.round() as u64)
        };
        format!(
            "картинки моделей: {} на видеокарте, {size} МБ",
            self.textures
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::model::{ModelVertex, Part};
    use block_compression::encode::compress_rgba8;

    fn image(width: u32, height: u32, pixel: [u8; 4]) -> Image {
        Image {
            width,
            height,
            pixels: pixel.repeat((width * height) as usize),
        }
    }

    /// Перекрёсток модели `model` из двух частей: квадрат со стороной 1 и один треугольник; вершины лежат
    /// относительно середины в `[at, 0]`.
    fn junction(model: usize, z: f64, at: f64) -> Junction {
        let vertex = |x: f32, y: f32| ModelVertex {
            position: [x, y, 0.0],
            normal: [0.0, 0.0, 1.0],
            uv: [x / 2.0, y / 2.0],
            tangent: [1.0, 0.0, 0.0, -1.0],
            color: [1.0, 1.0, 1.0, 0.5],
        };
        let square = Part {
            vertices: vec![
                vertex(0.0, 0.0),
                vertex(1.0, 0.0),
                vertex(1.0, 1.0),
                vertex(0.0, 1.0),
            ],
            indices: vec![0, 1, 2, 0, 2, 3],
            material: 0,
        };
        let triangle = Part {
            vertices: vec![vertex(0.0, 0.0), vertex(2.0, 0.0), vertex(0.0, 2.0)],
            indices: vec![0, 1, 2],
            material: 1,
        };
        Junction {
            model,
            center: [at, 3.0],
            width: 1.0,
            z,
            scale: 1.0,
            mirrored: false,
            arms: Vec::new(),
            parts: vec![square, triangle],
        }
    }

    #[test]
    fn junction_meshes_put_the_curved_vertices_in_the_world_and_keep_every_vertex_attribute() {
        let mesh = junction_mesh(&[junction(3, 0.75, 4.0)]);
        assert_eq!(mesh.floats.len(), 7 * JUNCTION_VERTEX_FLOATS);
        let third = &mesh.floats[2 * JUNCTION_VERTEX_FLOATS..3 * JUNCTION_VERTEX_FLOATS];
        assert_eq!(
            third,
            [
                5.0, 4.0,
                0.75, // место: середина перекрёстка и высота основания
                0.0, 0.0, 1.0, // нормаль
                0.5, 0.5, // точка картинки
                1.0, 0.0, 0.0, -1.0, // касательная
                1.0, 1.0, 1.0, 0.5, // цвет
            ]
        );
        assert_eq!(mesh.indices, [0, 1, 2, 0, 2, 3, 4, 5, 6]);
        assert_eq!(
            mesh.runs,
            [
                JunctionRun {
                    model: 3,
                    part: 0,
                    first: 0,
                    count: 6
                },
                JunctionRun {
                    model: 3,
                    part: 1,
                    first: 6,
                    count: 3
                }
            ]
        );
    }

    #[test]
    fn junctions_of_one_model_lie_together_part_by_part_with_indices_into_the_shared_vertices() {
        let mesh = junction_mesh(&[
            junction(5, 0.0, 0.0),
            junction(2, 0.0, 10.0),
            junction(5, 0.0, 20.0),
        ]);
        let runs: Vec<(usize, usize, u32)> = mesh
            .runs
            .iter()
            .map(|run| (run.model, run.part, run.count))
            .collect();
        assert_eq!(runs, [(2, 0, 6), (2, 1, 3), (5, 0, 12), (5, 1, 6)]);
        assert_eq!(
            &mesh.indices[9..12],
            [7, 8, 9],
            "вершины первого перекрёстка модели 5 идут за семью вершинами модели 2"
        );
        let second_part = &mesh.runs[3];
        assert_eq!(
            &mesh.indices[second_part.first as usize..],
            [11, 12, 13, 18, 19, 20]
        );
        assert!(junction_mesh(&[]).indices.is_empty());
    }

    #[test]
    fn the_chain_goes_down_to_one_point_and_halves_every_side() {
        let chain = mip_chain(&image(8, 4, [10, 20, 30, 255]), false, 64);
        let sides: Vec<(u32, u32)> = chain.iter().map(|l| (l.width, l.height)).collect();
        assert_eq!(sides, [(8, 4), (4, 2), (2, 1), (1, 1)]);
        assert!(
            chain
                .iter()
                .all(|l| l.pixels == [10, 20, 30, 255].repeat((l.width * l.height) as usize))
        );
    }

    #[test]
    fn levels_that_do_not_fit_the_limit_are_dropped_from_the_top() {
        let chain = mip_chain(&image(16, 16, [1; 4]), false, 4);
        assert_eq!((chain[0].width, chain[0].height), (4, 4));
        assert_eq!(chain.len(), 3);
    }

    #[test]
    fn a_colour_is_averaged_in_linear_light_and_a_data_map_as_it_is() {
        let mut pixels = [0, 0, 0, 255].repeat(2);
        pixels.extend([255, 255, 255, 255].repeat(2));
        let source = Image {
            width: 2,
            height: 2,
            pixels,
        };
        let colour = &mip_chain(&source, true, 8)[1];
        // Среднее чёрного и белого в линейной яркости — 0,5, а это около 188 в sRGB.
        assert!(
            (i32::from(colour.pixels[0]) - 188).abs() <= 1,
            "{:?}",
            colour.pixels
        );
        let data = &mip_chain(&source, false, 8)[1];
        assert_eq!(data.pixels[0], 128);
    }

    #[test]
    fn transparent_points_take_the_colour_of_the_nearest_visible_one() {
        // Красная точка слева, справа три прозрачные точки белого фона, на котором рисунок нарисован.
        let mut pixels = vec![200, 0, 0, 255];
        pixels.extend([255, 255, 255, 0].repeat(3));
        let source = Image {
            width: 4,
            height: 1,
            pixels,
        };
        let top = &mip_chain(&source, true, 8)[0];
        let mut expected = vec![200, 0, 0, 255];
        expected.extend([200, 0, 0, 0].repeat(3));
        assert_eq!(top.pixels, expected);
    }

    #[test]
    fn a_smaller_level_weighs_colour_by_transparency() {
        // Половина рисунка — непрозрачный чёрный, половина — белый с половинной прозрачностью.
        let source = Image {
            width: 2,
            height: 2,
            pixels: [
                [0, 0, 0, 255],
                [255, 255, 255, 128],
                [0, 0, 0, 255],
                [255, 255, 255, 128],
            ]
            .concat(),
        };
        let small = &mip_chain(&source, true, 8)[1];
        // Белый весит 128 из 383: в линейной яркости 0,334, это около 156 в sRGB; без веса вышло бы 188.
        assert!(
            (i32::from(small.pixels[0]) - 156).abs() <= 1,
            "{:?}",
            small.pixels
        );
        assert_eq!(small.pixels[3], 192);
    }

    #[test]
    fn a_data_map_keeps_the_colour_of_points_with_zero_in_the_fourth_channel() {
        let source = Image {
            width: 2,
            height: 1,
            pixels: [[200, 0, 0, 255], [10, 20, 30, 0]].concat(),
        };
        assert_eq!(mip_chain(&source, false, 8)[0].pixels, source.pixels);
    }

    #[test]
    fn an_opaque_picture_is_averaged_as_before() {
        let mut pixels = [0, 0, 0, 255].repeat(2);
        pixels.extend([255, 255, 255, 255].repeat(2));
        let source = Image {
            width: 2,
            height: 2,
            pixels,
        };
        assert_eq!(mip_chain(&source, false, 8)[1].pixels, [128, 128, 128, 255]);
    }

    #[test]
    fn odd_sides_do_not_read_past_the_edge() {
        let chain = mip_chain(&image(3, 5, [200; 4]), false, 64);
        assert_eq!(chain.last().map(|l| (l.width, l.height)), Some((1, 1)));
    }
    /// Рисунок с плавным переходом по обеим осям: красный и зелёный идут в разные стороны.
    fn gradient(width: u32, height: u32) -> Image {
        let mut pixels = Vec::new();
        for y in 0..height {
            for x in 0..width {
                pixels.extend([
                    (x * 255 / (width - 1).max(1)) as u8,
                    (y * 255 / (height - 1).max(1)) as u8,
                    128,
                    255,
                ]);
            }
        }
        Image {
            width,
            height,
            pixels,
        }
    }

    /// Сжатый файл из `image`: каждая ступень `mip_chain` сжимается отдельно, меньшие блока — целым блоком с краем.
    fn pack(image: &Image, format: PackedFormat) -> PackedImage {
        let variant = if format == PackedFormat::Bc5 {
            CompressionVariant::BC5
        } else {
            CompressionVariant::BC7(BC7Settings::opaque_basic())
        };
        let levels = mip_chain(image, format.is_srgb(), 1 << 16)
            .into_iter()
            .map(|level| {
                let width = level.width.next_multiple_of(4);
                let height = level.height.next_multiple_of(4);
                let mut padded = Vec::new();
                for y in 0..height {
                    for x in 0..width {
                        let (sx, sy) = (x.min(level.width - 1), y.min(level.height - 1));
                        let at = (sy * level.width + sx) as usize * 4;
                        padded.extend(&level.pixels[at..at + 4]);
                    }
                }
                let mut blocks = vec![0u8; variant.blocks_byte_size(width, height)];
                compress_rgba8(variant, &padded, &mut blocks, width, height, width * 4);
                blocks
            })
            .collect();
        PackedImage {
            format,
            width: image.width,
            height: image.height,
            levels,
        }
    }

    #[test]
    fn a_card_that_reads_bc_gets_the_blocks_of_the_file_as_they_are() {
        let packed = pack(&gradient(16, 8), PackedFormat::Bc7);
        let upload = packed_upload(&packed, true, 64);
        assert_eq!(upload.format, PackedFormat::Bc7);
        assert_eq!((upload.width, upload.height, upload.levels), (16, 8, 5));
        assert_eq!(upload.data, packed.levels.concat());
        assert_eq!(upload.data.len(), (4 * 2 + 2 + 1 + 1 + 1) * 16);
    }

    #[test]
    fn levels_that_do_not_fit_the_limit_are_dropped_from_the_top_of_a_packed_file() {
        let packed = pack(&gradient(16, 8), PackedFormat::Bc7Srgb);
        let upload = packed_upload(&packed, true, 8);
        assert_eq!((upload.width, upload.height, upload.levels), (8, 4, 4));
        assert_eq!(upload.data, packed.levels[1..].concat());
    }

    #[test]
    fn without_bc_every_level_is_unpacked_to_four_bytes_a_point_close_to_the_source() {
        let source = gradient(16, 8);
        let packed = pack(&source, PackedFormat::Bc7);
        let upload = packed_upload(&packed, false, 64);
        assert_eq!(upload.format, PackedFormat::Rgba8);
        assert_eq!((upload.width, upload.height, upload.levels), (16, 8, 5));
        let expected = pixels_upload(&source, false, 64);
        assert_eq!(
            upload.data.len(),
            expected.data.len(),
            "16×8, 8×4, 4×2, 2×1, 1×1"
        );
        let worst = upload
            .data
            .iter()
            .zip(&expected.data)
            .map(|(a, b)| a.abs_diff(*b))
            .max()
            .unwrap_or(0);
        assert!(worst <= 8, "BC7 отличается от исходной на {worst}");
    }

    #[test]
    fn an_unpacked_colour_keeps_its_srgb_role_and_a_bc5_map_its_two_channels() {
        let colour = packed_upload(&pack(&gradient(8, 8), PackedFormat::Bc7Srgb), false, 64);
        assert_eq!(colour.format, PackedFormat::Rgba8Srgb);
        let source = gradient(8, 8);
        let normal = packed_upload(&pack(&source, PackedFormat::Bc5), false, 64);
        assert_eq!(normal.format, PackedFormat::Rgba8);
        let top = &normal.data[..8 * 8 * 4];
        for (point, original) in top.chunks(4).zip(source.pixels.chunks(4)) {
            assert!(
                point[0].abs_diff(original[0]) <= 8 && point[1].abs_diff(original[1]) <= 8,
                "{point:?} {original:?}"
            );
        }
    }

    #[test]
    fn a_file_with_uncompressed_levels_is_not_touched_with_or_without_bc() {
        let source = gradient(5, 3);
        let levels: Vec<Vec<u8>> = mip_chain(&source, false, 64)
            .into_iter()
            .map(|level| level.pixels)
            .collect();
        let packed = PackedImage {
            format: PackedFormat::Rgba8,
            width: 5,
            height: 3,
            levels,
        };
        for bc in [true, false] {
            let upload = packed_upload(&packed, bc, 64);
            assert_eq!(upload.format, PackedFormat::Rgba8);
            assert_eq!(upload.data, packed.levels.concat());
        }
    }

    #[test]
    fn page_pixels_get_the_chain_of_the_engine_and_their_role() {
        let source = gradient(4, 4);
        let upload = image_upload(&ModelImage::Pixels(source.clone()), true, true, 64);
        assert_eq!(upload, pixels_upload(&source, true, 64));
        assert_eq!(upload.format, PackedFormat::Rgba8Srgb);
        assert_eq!(upload.levels, 3);
    }

    fn packed_image() -> ModelImage {
        ModelImage::Packed(Arc::new(pack(&gradient(4, 4), PackedFormat::Bc7)))
    }

    #[test]
    fn one_packed_file_is_one_texture_however_many_materials_name_it() {
        let file = packed_image();
        let other = packed_image();
        let mut slots = ImageSlots::default();
        assert_eq!(slots.slot(&file, true), (0, true));
        assert_eq!(slots.slot(&file, true), (0, false));
        assert_eq!(
            slots.slot(&file, false),
            (0, false),
            "роль у сжатого файла своя, в нём"
        );
        assert_eq!(
            slots.slot(&other, true),
            (1, true),
            "другой файл — другая текстура"
        );
    }

    #[test]
    fn equal_page_pixels_in_one_role_are_one_texture_and_a_new_role_or_point_is_another() {
        let one = ModelImage::Pixels(gradient(4, 4));
        let same = ModelImage::Pixels(gradient(4, 4));
        let mut changed = gradient(4, 4);
        changed.pixels[0] ^= 1;
        let changed = ModelImage::Pixels(changed);
        let mut slots = ImageSlots::default();
        assert_eq!(slots.slot(&one, true), (0, true));
        assert_eq!(slots.slot(&same, true), (0, false));
        assert_eq!(
            slots.slot(&one, false),
            (1, true),
            "цвет и данные — две текстуры"
        );
        assert_eq!(slots.slot(&changed, true), (2, true));
        assert_eq!(slots.slot(&same, false), (1, false));
    }

    #[test]
    fn the_console_line_counts_textures_and_megabytes_of_the_card() {
        let line = |textures, bytes| ImageStats { textures, bytes }.line();
        assert_eq!(
            line(47, 212 * 1024 * 1024 + 300_000),
            "картинки моделей: 47 на видеокарте, 212 МБ"
        );
        assert_eq!(
            line(1, 5_872_025),
            "картинки моделей: 1 на видеокарте, 5,6 МБ"
        );
        assert_eq!(line(0, 0), "картинки моделей: 0 на видеокарте, 0,0 МБ");
    }

    fn apply_shader_turn_and_yaw(v: [f64; 3], q: [f32; 4], cos: f64, sin: f64) -> [f64; 3] {
        let qx = f64::from(q[0]);
        let qy = f64::from(q[1]);
        let qz = f64::from(q[2]);
        let qw = f64::from(q[3]);
        let tx = qy * v[2] - qz * v[1] + qw * v[0];
        let ty = qz * v[0] - qx * v[2] + qw * v[1];
        let tz = qx * v[1] - qy * v[0] + qw * v[2];
        let lx = v[0] + 2.0 * (qy * tz - qz * ty);
        let ly = v[1] + 2.0 * (qz * tx - qx * tz);
        let lz = v[2] + 2.0 * (qx * ty - qy * tx);
        [cos * lx - sin * ly, sin * lx + cos * ly, lz]
    }

    #[test]
    fn ground_align_quaternion_matches_terrain_normal_for_every_yaw_and_clamps_cliffs() {
        assert_eq!(
            ground_align_quaternion([0.0, 0.0, 1.0], 0.85, 1.0, 0.0),
            [0.0, 0.0, 0.0, 1.0]
        );
        assert_eq!(
            ground_align_quaternion([0.5, 0.0, 0.8660254], 0.0, 1.0, 0.0),
            [0.0, 0.0, 0.0, 1.0]
        );

        let slope_rad = 24.0_f64.to_radians();
        let az = 35.0_f64.to_radians();
        let world_n = [
            slope_rad.sin() * az.cos(),
            slope_rad.sin() * az.sin(),
            slope_rad.cos(),
        ];
        for yaw_deg in [0.0_f64, 47.0, 90.0, 180.0, 237.0] {
            let (sin, cos) = yaw_deg.to_radians().sin_cos();
            let q = ground_align_quaternion(world_n, 1.0, cos, sin);
            let up = apply_shader_turn_and_yaw([0.0, 0.0, 1.0], q, cos, sin);
            for axis in 0..3 {
                assert!(
                    (up[axis] - world_n[axis]).abs() < 1e-5,
                    "yaw={yaw_deg}: up={up:?} != world_n={world_n:?}"
                );
            }
            let edge = apply_shader_turn_and_yaw([1.0, 0.0, 0.0], q, cos, sin);
            let dot = edge[0] * world_n[0] + edge[1] * world_n[1] + edge[2] * world_n[2];
            assert!(
                dot.abs() < 1e-5,
                "yaw={yaw_deg}: tilted ground edge must stay perpendicular to terrain normal, dot={dot}"
            );
        }

        let cliff_n = [0.95_f64, 0.0, (1.0 - 0.95_f64 * 0.95).sqrt()];
        let q_clamped = ground_align_quaternion(cliff_n, 1.0, 1.0, 0.0);
        let up_clamped = apply_shader_turn_and_yaw([0.0, 0.0, 1.0], q_clamped, 1.0, 0.0);
        let clamped_deg = up_clamped[0]
            .hypot(up_clamped[1])
            .atan2(up_clamped[2])
            .to_degrees();
        assert!(
            (clamped_deg - 38.0).abs() < 0.05,
            "expected 38 deg clamp, got {clamped_deg}"
        );

        let q_half = ground_align_quaternion(world_n, 0.5, 1.0, 0.0);
        let up_half = apply_shader_turn_and_yaw([0.0, 0.0, 1.0], q_half, 1.0, 0.0);
        let half_deg = up_half[0].hypot(up_half[1]).atan2(up_half[2]).to_degrees();
        assert!(
            (half_deg - 12.0).abs() < 0.05,
            "expected 12 deg, got {half_deg}"
        );

        let q_unnorm = ground_align_quaternion([2.0, 0.0, 2.0], 0.5, 1.0, 0.0);
        let up_unnorm = apply_shader_turn_and_yaw([0.0, 0.0, 1.0], q_unnorm, 1.0, 0.0);
        let unnorm_deg = up_unnorm[0]
            .hypot(up_unnorm[1])
            .atan2(up_unnorm[2])
            .to_degrees();
        assert!(
            (unnorm_deg - 22.5).abs() < 0.05,
            "expected 22.5 deg, got {unnorm_deg}"
        );

        assert_eq!(
            ground_align_quaternion([f64::NAN, 0.0, 1.0], 1.0, 1.0, 0.0),
            [0.0, 0.0, 0.0, 1.0]
        );
        assert_eq!(
            ground_align_quaternion([0.0, 0.0, 0.0], 1.0, 1.0, 0.0),
            [0.0, 0.0, 0.0, 1.0]
        );
    }
}
