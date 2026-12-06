//! «Трёхмерная сцена» → «Отрисовка»: видеокарта для рельефа, фигур, земли и теней. Проходы одного
//! кадра (`encode`): карта теней 2048 × 2048 от солнца (фигуры и рельеф), затем рельеф с водой,
//! фигуры и плитки с плоскими объектами на земле — с буфером глубины и тенью. Надписи, полоски и
//! интерфейс рисует прежний проход без глубины — его собирает `super::gpu`. Ресурсы создаются при
//! первом кадре трёхмерной сцены, так что плоская игра их не платит вовсе. Вода рисуется после всех
//! сплошных частей и до частей `BLEND`: смешивается с тем, что под ней, и пишет глубину.

use wgpu::util::DeviceExt;

use crate::core::math3::{Frustum, IDENTITY};
use crate::core::model::AlphaMode;
use crate::core::shapes::{self, MeshVertex};
use crate::core::terrain::Cover;
use crate::core::value::Shape;
use crate::data::load::{CoverMask, MaterialDecl};

use super::atlas::webgl2_safe_layer_count;
use super::gpu_models::{self, ModelsFrame, ModelsGpu, Sided};
use super::materials::{self, COVER_TABLE_LEN, Relief};
use super::relief::{TerrainChunk, TerrainMesh};
use super::scene3d::SHADOW_MAP_SIZE;
use super::water_map::{WATER_NOISE_SIZE, WaterMap, build_water_noise_pixels};

const DEPTH_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Depth32Float;

/// Общие данные кадра: камера, солнце, тень, место камеры, свет солнца и неба. Раскладка — как
/// `Globals3d` в `scene3d.wgsl`.
#[repr(C)]
#[derive(Debug, Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Globals3d {
    pub view_proj: [[f32; 4]; 4],
    pub light_view_proj: [[f32; 4]; 4],
    pub sun: [f32; 4],
    /// `[shadow, depth_per_cell, shadow_offset, has_pictures]`; `w` выставляется в `Scene3d::upload`.
    pub shade: [f32; 4],
    /// xyz — место камеры, а при `orthographic` — направление от земли к камере, w — единица при `orthographic`.
    pub eye: [f32; 4],
    /// rgb — цвет тени моделей `picture` в линейной яркости.
    pub shade_color: [f32; 4],
    pub sun_light: [f32; 4],
    pub sky_light: [f32; 4],
    /// x — на какой глубине в клетках дна уже не видно, y — длина ряби в клетках, z — часы воды в секундах.
    pub water: [f32; 4],
    /// Границы высоты глади `[z_min, z_max, 1/width, 1/height]` для карты воды.
    pub water_bounds: [f32; 4],
}

/// Одна фигура кадра: `placement` — середина на земле и косинус с синусом поворота, `dims` —
/// ширина, глубина, высота и высота полушария капсулы, `base` — высота основания над нулём сцены.
#[repr(C)]
#[derive(Debug, Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct ShapeInstance {
    pub placement: [f32; 4],
    pub dims: [f32; 4],
    pub color: [f32; 3],
    pub base: f32,
}

/// Вершина треугольника плитки или плоского объекта на земле — те же поля, что у
/// `super::relief::SurfaceVertex`.
#[repr(C)]
#[derive(Debug, Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct GroundVertex {
    pub position: [f32; 3],
    pub normal: [f32; 3],
    pub uv: [f32; 2],
    pub color: [f32; 4],
    pub uv_min: [f32; 2],
    pub uv_max: [f32; 2],
    /// Лист атласа, признак сглаживания и признак свечения.
    pub sheet: [f32; 3],
}

// Раскладки, которые читает `scene3d.wgsl`: уникальный размер в байтах и смещения атрибутов ниже.
const _: () = assert!(std::mem::size_of::<Globals3d>() == 256);
const _: () = assert!(std::mem::size_of::<ShapeInstance>() == 48);
const _: () = assert!(std::mem::size_of::<GroundVertex>() == 76);

/// Кадр трёхмерной сцены для видеокарты; `shapes` — по видам фигур в порядке `Shape::ALL`. `terrain` —
/// сетка рельефа сцены, если в ней есть файл высот; буфер пересоздаётся, только когда сменился её
/// номер.
pub struct Scene3dFrame<'a> {
    pub globals: Globals3d,
    pub terrain: Option<&'a TerrainMesh>,
    pub water_map: Option<&'a WaterMap>,
    pub ground: &'a [GroundVertex],
    pub shapes: [&'a [ShapeInstance]; 4],
    /// Объекты моделей игры, куски дорог и перекрёстки, порядок объектов с частью `BLEND`.
    pub models: ModelsFrame<'a>,
}

struct MeshBuffers {
    vertices: wgpu::Buffer,
    indices: wgpu::Buffer,
    index_count: u32,
}

pub struct Scene3d {
    shadow_view: wgpu::TextureView,
    /// Глубина от солнца одних картин (`picture`): тени их не бросают, но ловят тени, падающие сквозь них.
    picture_shadow_view: wgpu::TextureView,
    /// Глубина от солнца картин с `shadow: true`: их тени ложатся на всё, кроме таких же картин.
    picture_caster_view: wgpu::TextureView,
    has_pictures: bool,
    has_picture_casters: bool,
    shadow_sampler: wgpu::Sampler,
    depth_view: wgpu::TextureView,
    depth_size: [u32; 2],
    water_map_texture: wgpu::Texture,
    water_map_view: wgpu::TextureView,
    water_map_size: [u32; 2],
    water_map_key: Option<u64>,
    water_noise_view: wgpu::TextureView,
    water_noise_sampler: wgpu::Sampler,
    globals_buffer: wgpu::Buffer,
    shadow_bind_group: wgpu::BindGroup,
    picture_shadow_bind_group: wgpu::BindGroup,
    main_layout: wgpu::BindGroupLayout,
    main_bind_group: wgpu::BindGroup,
    shadow_pipeline: wgpu::RenderPipeline,
    picture_shadow_pipeline: wgpu::RenderPipeline,
    picture_mask_shadow_pipeline: wgpu::RenderPipeline,
    terrain_shadow_pipeline: wgpu::RenderPipeline,
    terrain_pipeline: wgpu::RenderPipeline,
    water_pipeline: wgpu::RenderPipeline,
    shape_pipeline: wgpu::RenderPipeline,
    model_shadow_pipeline: wgpu::RenderPipeline,
    model_mask_shadow_pipeline: wgpu::RenderPipeline,
    skinned_shadow_pipeline: wgpu::RenderPipeline,
    skinned_mask_shadow_pipeline: wgpu::RenderPipeline,
    model_pipeline: wgpu::RenderPipeline,
    model_culled_pipeline: wgpu::RenderPipeline,
    model_mask_pipeline: wgpu::RenderPipeline,
    model_dissolve_pipeline: wgpu::RenderPipeline,
    model_dissolve_culled_pipeline: wgpu::RenderPipeline,
    skinned_pipeline: wgpu::RenderPipeline,
    skinned_mask_pipeline: wgpu::RenderPipeline,
    skinned_blend_pipeline: wgpu::RenderPipeline,
    model_blend_pipeline: wgpu::RenderPipeline,
    road_pipeline: wgpu::RenderPipeline,
    junction_pipeline: wgpu::RenderPipeline,
    ground_pipeline: wgpu::RenderPipeline,
    meshes: [MeshBuffers; 4],
    shape_buffer: wgpu::Buffer,
    shape_capacity: usize,
    ground_buffer: wgpu::Buffer,
    ground_capacity: usize,
    /// Сетка рельефа и воды и номер той сетки, что лежит в буфере.
    terrain: Option<TerrainBuffer>,
    camera_frustum: Frustum,
    light_frustum: Frustum,
    /// Сколько фигур каждого вида лежит в `shape_buffer`, подряд по видам.
    shape_counts: [u32; 4],
    ground_count: u32,
}

/// Что видеокарта умеет и как рисует, от чего зависят текстуры материалов.
#[derive(Debug, Clone, Copy)]
pub struct MaterialOptions {
    /// Рисует WebGL2: число слоёв массивов идёт через `webgl2_safe_layer_count`.
    pub webgl2: bool,
    /// Видеокарта умеет анизотропную выборку (`DownlevelFlags::ANISOTROPIC_FILTERING`).
    pub anisotropic: bool,
    /// Видеокарта читает блоки BC (`Features::TEXTURE_COMPRESSION_BC`): сжатые картинки моделей ложатся на неё как
    /// есть, иначе их разжимает процессор.
    pub compressed: bool,
}

/// Карта цвета рельефа, какой её разжала страница: её слой в массиве масок собирается заново, когда
/// меняются маски покрытий.
struct TintMap {
    width: u32,
    height: u32,
    pixels: Vec<u8>,
}

/// Материалы и маски покрытий на видеокарте: два массива текстур материалов со ступенями уменьшения,
/// массив масок по четыре в слой и таблица слоёв. Байты карт и масок остаются у вызывающего и здесь не
/// держатся, кроме карты цвета.
pub struct MaterialGpu {
    covers: wgpu::Buffer,
    colors: wgpu::TextureView,
    data: wgpu::TextureView,
    mask_texture: wgpu::Texture,
    masks: wgpu::TextureView,
    /// Сторона слоя массива масок в точках и число его слоёв.
    mask_side: [u32; 2],
    mask_layers: u32,
    tint: Option<TintMap>,
    sampler: wgpu::Sampler,
}

/// Число слоёв массива под `needed` слоёв: WebGL2 не берёт любое.
fn layer_count(options: MaterialOptions, needed: usize) -> u32 {
    let needed = needed as u32;
    if options.webgl2 {
        webgl2_safe_layer_count(needed)
    } else {
        needed.max(1)
    }
}

fn array_texture(
    device: &wgpu::Device,
    label: &str,
    format: wgpu::TextureFormat,
    side: [u32; 2],
    mips: u32,
    layers: u32,
) -> wgpu::Texture {
    device.create_texture(&wgpu::TextureDescriptor {
        label: Some(label),
        size: wgpu::Extent3d {
            width: side[0],
            height: side[1],
            depth_or_array_layers: layers,
        },
        mip_level_count: mips,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    })
}

fn write_layer(
    queue: &wgpu::Queue,
    texture: &wgpu::Texture,
    layer: u32,
    mip: u32,
    side: [u32; 2],
    bytes: &[u8],
) {
    queue.write_texture(
        wgpu::TexelCopyTextureInfo {
            texture,
            mip_level: mip,
            origin: wgpu::Origin3d {
                x: 0,
                y: 0,
                z: layer,
            },
            aspect: wgpu::TextureAspect::All,
        },
        bytes,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(side[0] * 4),
            rows_per_image: Some(side[1]),
        },
        wgpu::Extent3d {
            width: side[0],
            height: side[1],
            depth_or_array_layers: 1,
        },
    );
}

fn array_view(texture: &wgpu::Texture) -> wgpu::TextureView {
    texture.create_view(&wgpu::TextureViewDescriptor {
        dimension: Some(wgpu::TextureViewDimension::D2Array),
        ..Default::default()
    })
}

fn mask_array(device: &wgpu::Device, side: [u32; 2], layers: u32) -> wgpu::Texture {
    array_texture(
        device,
        "cover_masks",
        wgpu::TextureFormat::Rgba8Unorm,
        side,
        1,
        layers,
    )
}

fn write_mask_layers(
    queue: &wgpu::Queue,
    texture: &wgpu::Texture,
    side: [u32; 2],
    layers: &[Vec<u8>],
) {
    for (layer, bytes) in layers.iter().enumerate() {
        write_layer(queue, texture, layer as u32, 0, side, bytes);
    }
}

impl MaterialGpu {
    /// «Свет и материалы», `set_covers`: таблица слоёв и массив масок под новые покрытия; текстуры
    /// материалов и карта цвета остаются. Массив масок создаётся заново, если его слой стал другого
    /// размера или слоёв стало больше, — тогда `true`: привязка, что на него ссылалась, устарела.
    #[allow(clippy::too_many_arguments)]
    pub fn set_covers(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        options: MaterialOptions,
        covers: &[Cover],
        decls: &[MaterialDecl],
        scene: [u32; 2],
        masks: &[CoverMask],
    ) -> bool {
        let tint = self.tint.as_ref().map(|tint| materials::MapView {
            width: tint.width,
            height: tint.height,
            pixels: &tint.pixels,
        });
        let update = materials::CoverUpdate::new(covers, decls, scene, masks, tint.as_ref());
        queue.write_buffer(&self.covers, 0, bytemuck::cast_slice(&update.table));
        let side = [update.masks.width, update.masks.height];
        let layers = layer_count(options, update.masks.layers.len());
        let rebuilt = side != self.mask_side || layers > self.mask_layers;
        if rebuilt {
            self.mask_texture = mask_array(device, side, layers);
            self.masks = array_view(&self.mask_texture);
            self.mask_side = side;
            self.mask_layers = layers;
        }
        write_mask_layers(queue, &self.mask_texture, side, &update.masks.layers);
        rebuilt
    }

    /// Собирает текстуры из `relief` и отправляет их на видеокарту материал за материалом; без
    /// `relief` — пустые текстуры безопасного размера, которые шейдер не читает.
    pub fn new(
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        options: MaterialOptions,
        relief: Option<&Relief<'_>>,
    ) -> MaterialGpu {
        let side = relief.map_or(1, |relief| relief.side);
        let mips = materials::level_count(side);
        let material_layers =
            layer_count(options, relief.map_or(0, |relief| relief.materials.len()));
        let colors = array_texture(
            device,
            "material_color",
            wgpu::TextureFormat::Rgba8UnormSrgb,
            [side; 2],
            mips as u32,
            material_layers,
        );
        let data = array_texture(
            device,
            "material_data",
            wgpu::TextureFormat::Rgba8Unorm,
            [side; 2],
            mips as u32,
            material_layers,
        );
        for (layer, maps) in relief.iter().flat_map(|r| &r.materials).enumerate() {
            let packed = materials::pack_material(maps);
            for (mip, (color, normals)) in packed.color.iter().zip(&packed.data).enumerate() {
                let level = [materials::level_side(side, mip); 2];
                write_layer(queue, &colors, layer as u32, mip as u32, level, color);
                write_layer(queue, &data, layer as u32, mip as u32, level, normals);
            }
        }

        let packed_masks = materials::pack_masks(
            relief.map_or(&[][..], |relief| &relief.masks),
            relief.and_then(|relief| relief.tint.as_ref()),
        );
        let mask_side = [packed_masks.width, packed_masks.height];
        let mask_layers = layer_count(options, packed_masks.layers.len());
        let mask_texture = mask_array(device, mask_side, mask_layers);
        write_mask_layers(queue, &mask_texture, mask_side, &packed_masks.layers);

        let table = relief.map_or([[0.0; 4]; COVER_TABLE_LEN], |relief| relief.table);
        MaterialGpu {
            covers: device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("cover_table"),
                contents: bytemuck::cast_slice(&table),
                usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            }),
            colors: array_view(&colors),
            data: array_view(&data),
            masks: array_view(&mask_texture),
            mask_texture,
            mask_side,
            mask_layers,
            tint: relief
                .and_then(|relief| relief.tint.as_ref())
                .map(|tint| TintMap {
                    width: tint.width,
                    height: tint.height,
                    pixels: tint.pixels.to_vec(),
                }),
            sampler: device.create_sampler(&wgpu::SamplerDescriptor {
                label: Some("material_sampler"),
                address_mode_u: wgpu::AddressMode::Repeat,
                address_mode_v: wgpu::AddressMode::Repeat,
                address_mode_w: wgpu::AddressMode::Repeat,
                mag_filter: wgpu::FilterMode::Linear,
                min_filter: wgpu::FilterMode::Linear,
                mipmap_filter: wgpu::MipmapFilterMode::Linear,
                anisotropy_clamp: if options.anisotropic { 8 } else { 1 },
                ..Default::default()
            }),
        }
    }
}

struct TerrainBuffer {
    id: u64,
    buffer: wgpu::Buffer,
    land_indices: wgpu::Buffer,
    vertex_capacity: u32,
    land_index_count: u32,
    land_chunks: Vec<TerrainChunk>,
    water_chunks: Vec<TerrainChunk>,
}

fn water_noise_resources(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
) -> (wgpu::TextureView, wgpu::Sampler) {
    let pixels = build_water_noise_pixels();
    let view = device
        .create_texture_with_data(
            queue,
            &wgpu::TextureDescriptor {
                label: Some("water_noise"),
                size: wgpu::Extent3d {
                    width: WATER_NOISE_SIZE,
                    height: WATER_NOISE_SIZE,
                    depth_or_array_layers: 1,
                },
                mip_level_count: 1,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::Rgba8Unorm,
                usage: wgpu::TextureUsages::TEXTURE_BINDING,
                view_formats: &[],
            },
            wgpu::util::TextureDataOrder::LayerMajor,
            &pixels,
        )
        .create_view(&wgpu::TextureViewDescriptor::default());
    let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
        label: Some("water_noise_sampler"),
        address_mode_u: wgpu::AddressMode::Repeat,
        address_mode_v: wgpu::AddressMode::Repeat,
        address_mode_w: wgpu::AddressMode::Repeat,
        mag_filter: wgpu::FilterMode::Linear,
        min_filter: wgpu::FilterMode::Linear,
        mipmap_filter: wgpu::MipmapFilterMode::Nearest,
        anisotropy_clamp: 1,
        ..Default::default()
    });
    (view, sampler)
}

fn culled_primitive(front_face: wgpu::FrontFace) -> wgpu::PrimitiveState {
    wgpu::PrimitiveState {
        front_face,
        cull_mode: Some(wgpu::Face::Back),
        ..wgpu::PrimitiveState::default()
    }
}

fn draw_visible_chunks(chunks: &[TerrainChunk], frustum: &Frustum, mut emit: impl FnMut(u32, u32)) {
    let mut run: Option<(u32, u32)> = None;
    for chunk in chunks {
        if chunk.count == 0 || !frustum.intersects_aabb(chunk.min, chunk.max) {
            continue;
        }
        match &mut run {
            Some((_, end)) if *end == chunk.first => {
                *end = chunk.first + chunk.count;
            }
            Some((start, end)) => {
                emit(*start, *end);
                run = Some((chunk.first, chunk.first + chunk.count));
            }
            None => run = Some((chunk.first, chunk.first + chunk.count)),
        }
    }
    if let Some((start, end)) = run {
        emit(start, end);
    }
}

fn water_map_texture(device: &wgpu::Device, size: [u32; 2]) -> (wgpu::Texture, wgpu::TextureView) {
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("water_map"),
        size: wgpu::Extent3d {
            width: size[0].max(1),
            height: size[1].max(1),
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Rgba8Unorm,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    });
    let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
    (texture, view)
}

#[allow(clippy::too_many_arguments)]
fn build_main_bind_group(
    device: &wgpu::Device,
    layout: &wgpu::BindGroupLayout,
    globals_buffer: &wgpu::Buffer,
    atlas_view: &wgpu::TextureView,
    atlas_sampler: &wgpu::Sampler,
    shadow_view: &wgpu::TextureView,
    shadow_sampler: &wgpu::Sampler,
    materials: &MaterialGpu,
    picture_shadow_view: &wgpu::TextureView,
    picture_caster_view: &wgpu::TextureView,
    water_map_view: &wgpu::TextureView,
    water_noise_view: &wgpu::TextureView,
    water_noise_sampler: &wgpu::Sampler,
) -> wgpu::BindGroup {
    device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("scene3d_bind_group"),
        layout,
        entries: &[
            wgpu::BindGroupEntry {
                binding: 0,
                resource: globals_buffer.as_entire_binding(),
            },
            wgpu::BindGroupEntry {
                binding: 1,
                resource: wgpu::BindingResource::TextureView(atlas_view),
            },
            wgpu::BindGroupEntry {
                binding: 2,
                resource: wgpu::BindingResource::Sampler(atlas_sampler),
            },
            wgpu::BindGroupEntry {
                binding: 3,
                resource: wgpu::BindingResource::TextureView(shadow_view),
            },
            wgpu::BindGroupEntry {
                binding: 4,
                resource: wgpu::BindingResource::Sampler(shadow_sampler),
            },
            wgpu::BindGroupEntry {
                binding: 5,
                resource: materials.covers.as_entire_binding(),
            },
            wgpu::BindGroupEntry {
                binding: 6,
                resource: wgpu::BindingResource::TextureView(&materials.colors),
            },
            wgpu::BindGroupEntry {
                binding: 7,
                resource: wgpu::BindingResource::TextureView(&materials.data),
            },
            wgpu::BindGroupEntry {
                binding: 8,
                resource: wgpu::BindingResource::TextureView(&materials.masks),
            },
            wgpu::BindGroupEntry {
                binding: 9,
                resource: wgpu::BindingResource::Sampler(&materials.sampler),
            },
            wgpu::BindGroupEntry {
                binding: 10,
                resource: wgpu::BindingResource::TextureView(picture_shadow_view),
            },
            wgpu::BindGroupEntry {
                binding: 11,
                resource: wgpu::BindingResource::TextureView(picture_caster_view),
            },
            wgpu::BindGroupEntry {
                binding: 12,
                resource: wgpu::BindingResource::TextureView(water_map_view),
            },
            wgpu::BindGroupEntry {
                binding: 13,
                resource: wgpu::BindingResource::TextureView(water_noise_view),
            },
            wgpu::BindGroupEntry {
                binding: 14,
                resource: wgpu::BindingResource::Sampler(water_noise_sampler),
            },
        ],
    })
}

fn depth_texture_view(
    device: &wgpu::Device,
    size: [u32; 2],
    label: &str,
    sampled: bool,
) -> wgpu::TextureView {
    let usage = if sampled {
        wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::TEXTURE_BINDING
    } else {
        wgpu::TextureUsages::RENDER_ATTACHMENT
    };
    device
        .create_texture(&wgpu::TextureDescriptor {
            label: Some(label),
            size: wgpu::Extent3d {
                width: size[0].max(1),
                height: size[1].max(1),
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH_FORMAT,
            usage,
            view_formats: &[],
        })
        .create_view(&wgpu::TextureViewDescriptor::default())
}

/// Проход одной глубины от солнца в `view`: `clear` — очищенной до дальней, иначе поверх записанной.
fn depth_pass<'e>(
    encoder: &'e mut wgpu::CommandEncoder,
    view: &wgpu::TextureView,
    label: &str,
    clear: bool,
) -> wgpu::RenderPass<'e> {
    encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
        label: Some(label),
        color_attachments: &[],
        depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
            view,
            depth_ops: Some(wgpu::Operations {
                load: if clear {
                    wgpu::LoadOp::Clear(1.0)
                } else {
                    wgpu::LoadOp::Load
                },
                store: wgpu::StoreOp::Store,
            }),
            stencil_ops: None,
        }),
        timestamp_writes: None,
        occlusion_query_set: None,
        multiview_mask: None,
    })
}

fn make_mesh_buffers(device: &wgpu::Device, shape: Shape) -> MeshBuffers {
    let mesh = shapes::unit_mesh(shape);
    let floats: Vec<f32> = mesh
        .vertices
        .iter()
        .flat_map(|v: &MeshVertex| v.position.into_iter().chain(v.normal).chain(v.cap))
        .collect();
    MeshBuffers {
        vertices: device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("shape_vertices"),
            contents: bytemuck::cast_slice(&floats),
            usage: wgpu::BufferUsages::VERTEX,
        }),
        indices: device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("shape_indices"),
            contents: bytemuck::cast_slice(&mesh.indices),
            usage: wgpu::BufferUsages::INDEX,
        }),
        index_count: mesh.indices.len() as u32,
    }
}

fn make_instance_buffer<T>(device: &wgpu::Device, label: &str, capacity: usize) -> wgpu::Buffer {
    device.create_buffer(&wgpu::BufferDescriptor {
        label: Some(label),
        size: (capacity * std::mem::size_of::<T>()) as u64,
        usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    })
}

const SHAPE_ATTRIBUTES: [wgpu::VertexAttribute; 3] = [
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 0,
        shader_location: 0,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 12,
        shader_location: 1,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x2,
        offset: 24,
        shader_location: 2,
    },
];

const SHAPE_INSTANCE_ATTRIBUTES: [wgpu::VertexAttribute; 3] = [
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x4,
        offset: 0,
        shader_location: 3,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x4,
        offset: 16,
        shader_location: 4,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x4,
        offset: 32,
        shader_location: 5,
    },
];

const TERRAIN_ATTRIBUTES: [wgpu::VertexAttribute; 4] = [
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 0,
        shader_location: 0,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 12,
        shader_location: 1,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 24,
        shader_location: 2,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x4,
        offset: 36,
        shader_location: 3,
    },
];

/// Байт на вершину сетки рельефа: место, нормаль, цвет и четыре числа `extra`.
const TERRAIN_STRIDE: u64 = 52;

const GROUND_ATTRIBUTES: [wgpu::VertexAttribute; 7] = [
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 0,
        shader_location: 0,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 12,
        shader_location: 1,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x2,
        offset: 24,
        shader_location: 2,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x4,
        offset: 32,
        shader_location: 3,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x2,
        offset: 48,
        shader_location: 4,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x2,
        offset: 56,
        shader_location: 5,
    },
    wgpu::VertexAttribute {
        format: wgpu::VertexFormat::Float32x3,
        offset: 64,
        shader_location: 6,
    },
];

fn layout_entry(
    binding: u32,
    visibility: wgpu::ShaderStages,
    ty: wgpu::BindingType,
) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty,
        count: None,
    }
}

fn array_layout_entry(binding: u32) -> wgpu::BindGroupLayoutEntry {
    layout_entry(
        binding,
        wgpu::ShaderStages::FRAGMENT,
        wgpu::BindingType::Texture {
            sample_type: wgpu::TextureSampleType::Float { filterable: true },
            view_dimension: wgpu::TextureViewDimension::D2Array,
            multisampled: false,
        },
    )
}

impl Scene3d {
    /// Собирает ресурсы: карту теней, буфер глубины под `surface_size`, сетки фигур, конвейеры и две
    /// раскладки — теневая видит только общие данные (карта теней в ней — цель записи, а не
    /// текстура), основная — общие данные, атлас, его выборку, тень со сравнением и материалы.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        color_format: wgpu::TextureFormat,
        atlas_view: &wgpu::TextureView,
        atlas_sampler: &wgpu::Sampler,
        materials: &MaterialGpu,
        models: &ModelsGpu,
        surface_size: [u32; 2],
    ) -> Scene3d {
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("scene3d"),
            source: wgpu::ShaderSource::Wgsl(include_str!("../../shaders/scene3d.wgsl").into()),
        });

        let has_pictures = models.has_pictures();
        let has_picture_casters = models.has_picture_casters();
        let shadow_view = depth_texture_view(device, [SHADOW_MAP_SIZE; 2], "shadow_map", true);
        let picture_shadow_size = if has_pictures {
            [SHADOW_MAP_SIZE; 2]
        } else {
            [1, 1]
        };
        let picture_caster_size = if has_picture_casters {
            [SHADOW_MAP_SIZE; 2]
        } else {
            [1, 1]
        };
        let picture_shadow_view =
            depth_texture_view(device, picture_shadow_size, "picture_shadow_map", true);
        let picture_caster_view =
            depth_texture_view(device, picture_caster_size, "picture_caster_map", true);
        let depth_view = depth_texture_view(device, surface_size, "scene_depth", false);
        let water_map_size = [1, 1];
        let (water_map_texture, water_map_view) = water_map_texture(device, water_map_size);
        let (water_noise_view, water_noise_sampler) = water_noise_resources(device, queue);
        let shadow_sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("shadow_sampler"),
            address_mode_u: wgpu::AddressMode::ClampToEdge,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            address_mode_w: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            mipmap_filter: wgpu::MipmapFilterMode::Nearest,
            compare: Some(wgpu::CompareFunction::LessEqual),
            ..Default::default()
        });

        let globals_buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("scene3d_globals"),
            size: std::mem::size_of::<Globals3d>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });

        let globals_entry = |visibility| {
            layout_entry(
                0,
                visibility,
                wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Uniform,
                    has_dynamic_offset: false,
                    min_binding_size: None,
                },
            )
        };
        let shadow_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("shadow_layout"),
            entries: &[globals_entry(wgpu::ShaderStages::VERTEX)],
        });
        let shadow_map_entry = || {
            layout_entry(
                3,
                wgpu::ShaderStages::FRAGMENT,
                wgpu::BindingType::Texture {
                    sample_type: wgpu::TextureSampleType::Depth,
                    view_dimension: wgpu::TextureViewDimension::D2,
                    multisampled: false,
                },
            )
        };
        let shadow_sampler_entry = || {
            layout_entry(
                4,
                wgpu::ShaderStages::FRAGMENT,
                wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Comparison),
            )
        };
        // Глубина картин сверяет каждую точку картины с картой теней: та в этом проходе уже текстура.
        let picture_shadow_layout =
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("picture_shadow_layout"),
                entries: &[
                    globals_entry(wgpu::ShaderStages::VERTEX),
                    shadow_map_entry(),
                    shadow_sampler_entry(),
                ],
            });
        let main_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("scene3d_layout"),
            entries: &[
                globals_entry(wgpu::ShaderStages::VERTEX_FRAGMENT),
                layout_entry(
                    1,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D2Array,
                        multisampled: false,
                    },
                ),
                layout_entry(
                    2,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                ),
                shadow_map_entry(),
                shadow_sampler_entry(),
                layout_entry(
                    5,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Buffer {
                        ty: wgpu::BufferBindingType::Uniform,
                        has_dynamic_offset: false,
                        min_binding_size: None,
                    },
                ),
                array_layout_entry(6),
                array_layout_entry(7),
                array_layout_entry(8),
                layout_entry(
                    9,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                ),
                layout_entry(
                    10,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Depth,
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                ),
                layout_entry(
                    11,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Depth,
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                ),
                layout_entry(
                    12,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                ),
                layout_entry(
                    13,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                ),
                layout_entry(
                    14,
                    wgpu::ShaderStages::FRAGMENT,
                    wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                ),
            ],
        });

        let shadow_bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("shadow_bind_group"),
            layout: &shadow_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: globals_buffer.as_entire_binding(),
            }],
        });
        let picture_shadow_bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("picture_shadow_bind_group"),
            layout: &picture_shadow_layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: globals_buffer.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: wgpu::BindingResource::TextureView(&shadow_view),
                },
                wgpu::BindGroupEntry {
                    binding: 4,
                    resource: wgpu::BindingResource::Sampler(&shadow_sampler),
                },
            ],
        });
        let main_bind_group = build_main_bind_group(
            device,
            &main_layout,
            &globals_buffer,
            atlas_view,
            atlas_sampler,
            &shadow_view,
            &shadow_sampler,
            materials,
            &picture_shadow_view,
            &picture_caster_view,
            &water_map_view,
            &water_noise_view,
            &water_noise_sampler,
        );

        let shadow_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("shadow_pipeline_layout"),
                bind_group_layouts: &[Some(&shadow_layout)],
                immediate_size: 0,
            });
        let main_pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("scene3d_pipeline_layout"),
            bind_group_layouts: &[Some(&main_layout)],
            immediate_size: 0,
        });

        let shape_buffers = [
            wgpu::VertexBufferLayout {
                array_stride: 32,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &SHAPE_ATTRIBUTES,
            },
            wgpu::VertexBufferLayout {
                array_stride: std::mem::size_of::<ShapeInstance>() as wgpu::BufferAddress,
                step_mode: wgpu::VertexStepMode::Instance,
                attributes: &SHAPE_INSTANCE_ATTRIBUTES,
            },
        ];
        let model_buffers = [
            wgpu::VertexBufferLayout {
                array_stride: gpu_models::VERTEX_STRIDE,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &gpu_models::VERTEX_ATTRIBUTES,
            },
            wgpu::VertexBufferLayout {
                array_stride: gpu_models::INSTANCE_STRIDE,
                step_mode: wgpu::VertexStepMode::Instance,
                attributes: &gpu_models::INSTANCE_ATTRIBUTES,
            },
        ];
        let skinned_buffers = [
            model_buffers[0].clone(),
            model_buffers[1].clone(),
            wgpu::VertexBufferLayout {
                array_stride: gpu_models::SKIN_STRIDE,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &gpu_models::SKIN_ATTRIBUTES,
            },
        ];
        let model_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("model_pipeline_layout"),
                bind_group_layouts: &[Some(&main_layout), Some(models.material_layout())],
                immediate_size: 0,
            });
        // Модель со скелетом: к материалам частей добавлена текстура матриц суставов.
        let skinned_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("skinned_pipeline_layout"),
                bind_group_layouts: &[
                    Some(&main_layout),
                    Some(models.material_layout()),
                    Some(models.bones_layout()),
                ],
                immediate_size: 0,
            });
        let skinned_shadow_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("skinned_shadow_pipeline_layout"),
                bind_group_layouts: &[
                    Some(&shadow_layout),
                    Some(models.material_layout()),
                    Some(models.bones_layout()),
                ],
                immediate_size: 0,
            });
        // Тень части `MASK` читает прозрачность из материала части.
        let model_mask_shadow_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("model_mask_shadow_pipeline_layout"),
                bind_group_layouts: &[Some(&shadow_layout), Some(models.material_layout())],
                immediate_size: 0,
            });
        let picture_shadow_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("picture_shadow_pipeline_layout"),
                bind_group_layouts: &[Some(&picture_shadow_layout)],
                immediate_size: 0,
            });
        let picture_mask_shadow_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("picture_mask_shadow_pipeline_layout"),
                bind_group_layouts: &[Some(&picture_shadow_layout), Some(models.material_layout())],
                immediate_size: 0,
            });
        let terrain_buffers = [wgpu::VertexBufferLayout {
            array_stride: TERRAIN_STRIDE,
            step_mode: wgpu::VertexStepMode::Vertex,
            attributes: &TERRAIN_ATTRIBUTES,
        }];
        let ground_buffers = [wgpu::VertexBufferLayout {
            array_stride: std::mem::size_of::<GroundVertex>() as wgpu::BufferAddress,
            step_mode: wgpu::VertexStepMode::Vertex,
            attributes: &GROUND_ATTRIBUTES,
        }];
        let depth_state = |write: bool, compare: wgpu::CompareFunction| wgpu::DepthStencilState {
            format: DEPTH_FORMAT,
            depth_write_enabled: Some(write),
            depth_compare: Some(compare),
            stencil: wgpu::StencilState::default(),
            bias: wgpu::DepthBiasState::default(),
        };
        let color_target = |blend| {
            [Some(wgpu::ColorTargetState {
                format: color_format,
                blend: Some(blend),
                write_mask: wgpu::ColorWrites::ALL,
            })]
        };

        let shadow_pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("shadow_pipeline"),
            layout: Some(&shadow_pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_shadow"),
                buffers: &shape_buffers,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            },
            fragment: None,
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
            multisample: wgpu::MultisampleState::default(),
            multiview_mask: None,
            cache: None,
        });
        let model_shadow_pipeline =
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("model_shadow_pipeline"),
                layout: Some(&shadow_pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_shadow_model"),
                    buffers: &model_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: None,
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            });
        let model_mask_shadow_pipeline =
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("model_mask_shadow_pipeline"),
                layout: Some(&model_mask_shadow_pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_shadow_model_mask"),
                    buffers: &model_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some("fs_shadow_model_mask"),
                    targets: &[],
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                }),
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            });
        let picture_shadow = |label: &str, layout: &wgpu::PipelineLayout, fragment: &str| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(label),
                layout: Some(layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_shadow_model_mask"),
                    buffers: &model_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some(fragment),
                    targets: &[],
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                }),
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            })
        };
        let picture_shadow_pipeline = picture_shadow(
            "picture_shadow_pipeline",
            &picture_shadow_pipeline_layout,
            "fs_picture_shadow",
        );
        let picture_mask_shadow_pipeline = picture_shadow(
            "picture_mask_shadow_pipeline",
            &picture_mask_shadow_pipeline_layout,
            "fs_picture_shadow_mask",
        );
        let skinned_shadow = |label: &str, vertex_entry: &str, fragment: Option<&str>| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(label),
                layout: Some(&skinned_shadow_pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some(vertex_entry),
                    buffers: &skinned_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: fragment.map(|entry| wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some(entry),
                    targets: &[],
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                }),
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            })
        };
        let skinned_shadow_pipeline =
            skinned_shadow("skinned_shadow_pipeline", "vs_shadow_model_skinned", None);
        let skinned_mask_shadow_pipeline = skinned_shadow(
            "skinned_mask_shadow_pipeline",
            "vs_shadow_model_mask_skinned",
            Some("fs_shadow_model_mask"),
        );
        let shape_targets = color_target(wgpu::BlendState::REPLACE);
        let terrain_shadow_pipeline =
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("terrain_shadow_pipeline"),
                layout: Some(&shadow_pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_shadow_terrain"),
                    buffers: &terrain_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: None,
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            });
        let terrain_surface_pipeline =
            |label: &str,
             vertex_entry: &str,
             fragment_entry: &str,
             targets: &[Option<wgpu::ColorTargetState>],
             primitive: wgpu::PrimitiveState| {
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&main_pipeline_layout),
                    vertex: wgpu::VertexState {
                        module: &shader,
                        entry_point: Some(vertex_entry),
                        buffers: &terrain_buffers,
                        compilation_options: wgpu::PipelineCompilationOptions::default(),
                    },
                    fragment: Some(wgpu::FragmentState {
                        module: &shader,
                        entry_point: Some(fragment_entry),
                        targets,
                        compilation_options: wgpu::PipelineCompilationOptions::default(),
                    }),
                    primitive,
                    depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
                    multisample: wgpu::MultisampleState::default(),
                    multiview_mask: None,
                    cache: None,
                })
            };
        let terrain_pipeline = terrain_surface_pipeline(
            "terrain_pipeline",
            "vs_terrain",
            "fs_terrain",
            &shape_targets,
            culled_primitive(wgpu::FrontFace::Cw),
        );
        // Вода смешивается с тем, что под ней: фрагмент отдаёт цвет, уже умноженный на свою долю.
        let water_targets = color_target(wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING);
        let water_pipeline = terrain_surface_pipeline(
            "water_pipeline",
            "vs_water",
            "fs_water",
            &water_targets,
            wgpu::PrimitiveState::default(),
        );
        let shape_pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("shape_pipeline"),
            layout: Some(&main_pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_shape"),
                buffers: &shape_buffers,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_shape"),
                targets: &shape_targets,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            }),
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(depth_state(true, wgpu::CompareFunction::Less)),
            multisample: wgpu::MultisampleState::default(),
            multiview_mask: None,
            cache: None,
        });
        let model_surface_pipeline =
            |label: &str,
             fragment_entry: &str,
             targets: &[Option<wgpu::ColorTargetState>],
             depth: wgpu::DepthStencilState,
             primitive: wgpu::PrimitiveState| {
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&model_pipeline_layout),
                    vertex: wgpu::VertexState {
                        module: &shader,
                        entry_point: Some("vs_model"),
                        buffers: &model_buffers,
                        compilation_options: wgpu::PipelineCompilationOptions::default(),
                    },
                    fragment: Some(wgpu::FragmentState {
                        module: &shader,
                        entry_point: Some(fragment_entry),
                        targets,
                        compilation_options: wgpu::PipelineCompilationOptions::default(),
                    }),
                    primitive,
                    depth_stencil: Some(depth),
                    multisample: wgpu::MultisampleState::default(),
                    multiview_mask: None,
                    cache: None,
                })
            };
        let solid_depth = depth_state(true, wgpu::CompareFunction::Less);
        let skinned_surface = |label: &str,
                               fragment_entry: &str,
                               targets: &[Option<wgpu::ColorTargetState>],
                               depth: wgpu::DepthStencilState| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(label),
                layout: Some(&skinned_pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs_model_skinned"),
                    buffers: &skinned_buffers,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some(fragment_entry),
                    targets,
                    compilation_options: wgpu::PipelineCompilationOptions::default(),
                }),
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: Some(depth),
                multisample: wgpu::MultisampleState::default(),
                multiview_mask: None,
                cache: None,
            })
        };
        let culled_ccw = culled_primitive(wgpu::FrontFace::Ccw);
        let unculled = wgpu::PrimitiveState::default();
        let skinned_pipeline = skinned_surface(
            "skinned_pipeline",
            "fs_model",
            &shape_targets,
            solid_depth.clone(),
        );
        let skinned_mask_pipeline = skinned_surface(
            "skinned_mask_pipeline",
            "fs_model_mask",
            &shape_targets,
            solid_depth.clone(),
        );
        let model_pipeline = model_surface_pipeline(
            "model_pipeline",
            "fs_model",
            &shape_targets,
            solid_depth.clone(),
            unculled,
        );
        let model_culled_pipeline = model_surface_pipeline(
            "model_culled_pipeline",
            "fs_model",
            &shape_targets,
            solid_depth.clone(),
            culled_ccw,
        );
        let model_dissolve_pipeline = model_surface_pipeline(
            "model_dissolve_pipeline",
            "fs_model_dissolve",
            &shape_targets,
            solid_depth.clone(),
            unculled,
        );
        let model_dissolve_culled_pipeline = model_surface_pipeline(
            "model_dissolve_culled_pipeline",
            "fs_model_dissolve",
            &shape_targets,
            solid_depth.clone(),
            culled_ccw,
        );
        let model_mask_pipeline = model_surface_pipeline(
            "model_mask_pipeline",
            "fs_model_mask",
            &shape_targets,
            solid_depth,
            unculled,
        );
        // Части `BLEND` смешиваются с нарисованным, глубины не пишут и тем не закрывают то, что дальше них.
        let blend_targets = color_target(wgpu::BlendState::ALPHA_BLENDING);
        let model_blend_pipeline = model_surface_pipeline(
            "model_blend_pipeline",
            "fs_model_blend",
            &blend_targets,
            depth_state(false, wgpu::CompareFunction::Less),
            unculled,
        );
        let skinned_blend_pipeline = skinned_surface(
            "skinned_blend_pipeline",
            "fs_model_blend",
            &blend_targets,
            depth_state(false, wgpu::CompareFunction::Less),
        );
        // Плитки и плоские объекты лежат на поверхности рельефа или настила: без сдвига к камере
        // их глубина спорила бы с глубиной поверхности под ними. Куски дорог и перекрёстки лежат так же.
        let ground_depth = wgpu::DepthStencilState {
            bias: wgpu::DepthBiasState {
                constant: -2,
                slope_scale: -2.0,
                clamp: 0.0,
            },
            ..depth_state(false, wgpu::CompareFunction::LessEqual)
        };
        let road_pipeline = model_surface_pipeline(
            "road_pipeline",
            "fs_model_blend",
            &blend_targets,
            ground_depth.clone(),
            unculled,
        );
        // Перекрёсток — изогнутая копия частей модели без экземпляров: вершины уже в осях сцены, а прозрачность по
        // материалу части, как у кусков.
        let junction_pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("junction_pipeline"),
            layout: Some(&model_pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_junction"),
                buffers: &model_buffers[..1],
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_model_blend"),
                targets: &blend_targets,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            }),
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(ground_depth.clone()),
            multisample: wgpu::MultisampleState::default(),
            multiview_mask: None,
            cache: None,
        });
        let ground_targets = color_target(wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING);
        let ground_pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("ground_pipeline"),
            layout: Some(&main_pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_ground"),
                buffers: &ground_buffers,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_ground"),
                targets: &ground_targets,
                compilation_options: wgpu::PipelineCompilationOptions::default(),
            }),
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(ground_depth),
            multisample: wgpu::MultisampleState::default(),
            multiview_mask: None,
            cache: None,
        });

        let shape_capacity = 256;
        let ground_capacity = 8192;
        Scene3d {
            shadow_view,
            picture_shadow_view,
            picture_caster_view,
            has_pictures,
            has_picture_casters,
            shadow_sampler,
            depth_view,
            depth_size: surface_size,
            water_map_texture,
            water_map_view,
            water_map_size,
            water_map_key: None,
            water_noise_view,
            water_noise_sampler,
            globals_buffer,
            shadow_bind_group,
            picture_shadow_bind_group,
            main_layout,
            main_bind_group,
            shadow_pipeline,
            picture_shadow_pipeline,
            picture_mask_shadow_pipeline,
            terrain_shadow_pipeline,
            terrain_pipeline,
            water_pipeline,
            shape_pipeline,
            model_shadow_pipeline,
            model_mask_shadow_pipeline,
            skinned_shadow_pipeline,
            skinned_mask_shadow_pipeline,
            model_pipeline,
            model_culled_pipeline,
            model_mask_pipeline,
            model_dissolve_pipeline,
            model_dissolve_culled_pipeline,
            skinned_pipeline,
            skinned_mask_pipeline,
            model_blend_pipeline,
            skinned_blend_pipeline,
            road_pipeline,
            junction_pipeline,
            ground_pipeline,
            meshes: Shape::ALL.map(|shape| make_mesh_buffers(device, shape)),
            shape_buffer: make_instance_buffer::<ShapeInstance>(
                device,
                "shape_instances",
                shape_capacity,
            ),
            shape_capacity,
            ground_buffer: make_instance_buffer::<GroundVertex>(
                device,
                "ground_vertices",
                ground_capacity,
            ),
            ground_capacity,
            terrain: None,
            camera_frustum: Frustum::from_mat4(&IDENTITY),
            light_frustum: Frustum::from_mat4(&IDENTITY),
            shape_counts: [0; 4],
            ground_count: 0,
        }
    }

    /// Буфер глубины следует за размером холста.
    fn fit_depth(&mut self, device: &wgpu::Device, surface_size: [u32; 2]) {
        if self.depth_size != surface_size {
            self.depth_view = depth_texture_view(device, surface_size, "scene_depth", false);
            self.depth_size = surface_size;
        }
    }

    /// Пишет данные кадра в буферы, при нужде увеличивая их.
    #[allow(clippy::too_many_arguments)]
    pub fn upload(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        surface_size: [u32; 2],
        atlas_view: &wgpu::TextureView,
        atlas_sampler: &wgpu::Sampler,
        materials: &MaterialGpu,
        frame: &Scene3dFrame<'_>,
    ) {
        self.fit_depth(device, surface_size);
        self.camera_frustum = Frustum::from_mat4(&frame.globals.view_proj);
        self.light_frustum = Frustum::from_mat4(&frame.globals.light_view_proj);
        let mut globals = frame.globals;
        globals.shade[3] = if self.has_pictures { 1.0 } else { 0.0 };
        queue.write_buffer(&self.globals_buffer, 0, bytemuck::bytes_of(&globals));

        let shape_total: usize = frame.shapes.iter().map(|s| s.len()).sum();
        if shape_total > self.shape_capacity {
            self.shape_capacity = shape_total.next_power_of_two();
            self.shape_buffer = make_instance_buffer::<ShapeInstance>(
                device,
                "shape_instances",
                self.shape_capacity,
            );
        }
        let mut offset = 0u64;
        for (count, instances) in self.shape_counts.iter_mut().zip(frame.shapes) {
            *count = instances.len() as u32;
            if !instances.is_empty() {
                queue.write_buffer(&self.shape_buffer, offset, bytemuck::cast_slice(instances));
            }
            offset += std::mem::size_of_val(instances) as u64;
        }

        if frame.ground.len() > self.ground_capacity {
            self.ground_capacity = frame.ground.len().next_power_of_two();
            self.ground_buffer = make_instance_buffer::<GroundVertex>(
                device,
                "ground_vertices",
                self.ground_capacity,
            );
        }
        self.ground_count = frame.ground.len() as u32;
        if !frame.ground.is_empty() {
            queue.write_buffer(&self.ground_buffer, 0, bytemuck::cast_slice(frame.ground));
        }

        self.sync_terrain(device, queue, frame.terrain);
        self.sync_water_map(
            device,
            queue,
            atlas_view,
            atlas_sampler,
            materials,
            frame.water_map,
        );
    }

    fn resize_water_map(
        &mut self,
        device: &wgpu::Device,
        target_size: [u32; 2],
        atlas_view: &wgpu::TextureView,
        atlas_sampler: &wgpu::Sampler,
        materials: &MaterialGpu,
    ) {
        if self.water_map_size == target_size {
            return;
        }
        let (texture, view) = water_map_texture(device, target_size);
        self.water_map_texture = texture;
        self.water_map_view = view;
        self.water_map_size = target_size;
        self.main_bind_group = build_main_bind_group(
            device,
            &self.main_layout,
            &self.globals_buffer,
            atlas_view,
            atlas_sampler,
            &self.shadow_view,
            &self.shadow_sampler,
            materials,
            &self.picture_shadow_view,
            &self.picture_caster_view,
            &self.water_map_view,
            &self.water_noise_view,
            &self.water_noise_sampler,
        );
    }

    fn sync_water_map(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        atlas_view: &wgpu::TextureView,
        atlas_sampler: &wgpu::Sampler,
        materials: &MaterialGpu,
        water_map: Option<&WaterMap>,
    ) {
        let Some(map) = water_map else {
            if self.water_map_key.take().is_some() {
                self.resize_water_map(device, [1, 1], atlas_view, atlas_sampler, materials);
                queue.write_texture(
                    self.water_map_texture.as_image_copy(),
                    &[0, 0, 0, 0],
                    wgpu::TexelCopyBufferLayout {
                        offset: 0,
                        bytes_per_row: Some(4),
                        rows_per_image: Some(1),
                    },
                    wgpu::Extent3d {
                        width: 1,
                        height: 1,
                        depth_or_array_layers: 1,
                    },
                );
            }
            return;
        };
        let target_size = [map.width, map.height];
        if self.water_map_key == Some(map.key) && self.water_map_size == target_size {
            return;
        }
        self.resize_water_map(device, target_size, atlas_view, atlas_sampler, materials);
        queue.write_texture(
            self.water_map_texture.as_image_copy(),
            &map.pixels,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(map.width * 4),
                rows_per_image: Some(map.height),
            },
            wgpu::Extent3d {
                width: map.width,
                height: map.height,
                depth_or_array_layers: 1,
            },
        );
        self.water_map_key = Some(map.key);
    }

    /// Держит в буфере сетку `mesh`: пишет её заново, только когда сменился номер; при том же числе
    /// вершин — поверх прежнего буфера, без новой памяти в каждом кадре мазка кисти.
    fn sync_terrain(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        mesh: Option<&TerrainMesh>,
    ) {
        let Some(mesh) = mesh else {
            self.terrain = None;
            return;
        };
        if self.terrain.as_ref().is_some_and(|held| held.id == mesh.id) {
            return;
        }
        let floats: Vec<f32> = mesh
            .vertices
            .iter()
            .flat_map(|v| {
                v.position
                    .into_iter()
                    .chain(v.normal)
                    .chain(v.color)
                    .chain(v.extra)
            })
            .collect();
        let total_vertices = mesh.vertices.len() as u32;
        let land_index_count = mesh.land_indices.len() as u32;
        if let Some(held) = self.terrain.as_mut() {
            if total_vertices > held.vertex_capacity {
                held.buffer.destroy();
                held.vertex_capacity = total_vertices.next_power_of_two();
                held.buffer = device.create_buffer(&wgpu::BufferDescriptor {
                    label: Some("terrain_vertices"),
                    size: u64::from(held.vertex_capacity) * TERRAIN_STRIDE,
                    usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                    mapped_at_creation: false,
                });
            }
            if !floats.is_empty() {
                queue.write_buffer(&held.buffer, 0, bytemuck::cast_slice(&floats));
            }
            if held.land_index_count != land_index_count {
                held.land_indices.destroy();
                held.land_indices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                    label: Some("terrain_indices"),
                    contents: bytemuck::cast_slice(&mesh.land_indices),
                    usage: wgpu::BufferUsages::INDEX | wgpu::BufferUsages::COPY_DST,
                });
                held.land_index_count = land_index_count;
            }
            held.id = mesh.id;
            held.land_chunks = mesh.land_chunks.clone();
            held.water_chunks = mesh.water_chunks.clone();
            return;
        }
        let vertex_capacity = total_vertices.max(1).next_power_of_two();
        let buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("terrain_vertices"),
            size: u64::from(vertex_capacity) * TERRAIN_STRIDE,
            usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        if !floats.is_empty() {
            queue.write_buffer(&buffer, 0, bytemuck::cast_slice(&floats));
        }
        self.terrain = Some(TerrainBuffer {
            id: mesh.id,
            buffer,
            land_indices: device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("terrain_indices"),
                contents: bytemuck::cast_slice(&mesh.land_indices),
                usage: wgpu::BufferUsages::INDEX | wgpu::BufferUsages::COPY_DST,
            }),
            vertex_capacity,
            land_index_count,
            land_chunks: mesh.land_chunks.clone(),
            water_chunks: mesh.water_chunks.clone(),
        });
    }

    /// Рисует фигуры каждого вида одной командой: сетка вида и его экземпляры подряд в буфере.
    fn draw_shapes(&self, pass: &mut wgpu::RenderPass<'_>) {
        let mut first_byte = 0u64;
        for (mesh, &count) in self.meshes.iter().zip(&self.shape_counts) {
            let bytes = count as u64 * std::mem::size_of::<ShapeInstance>() as u64;
            if count > 0 {
                pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                pass.set_vertex_buffer(1, self.shape_buffer.slice(first_byte..first_byte + bytes));
                pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint16);
                pass.draw_indexed(0..mesh.index_count, 0, 0..count);
            }
            first_byte += bytes;
        }
    }

    /// Проход теней фигур и моделей, глубина картин, тени картин, тени рельефа и основной проход: рельеф, фигуры, сплошные части
    /// моделей, куски дорог с перекрёстками, затем плитки и плоские объекты — они лежат на поверхностях, которые уже
    /// записали глубину, — затем вода и в конце части `BLEND` от дальней к ближней. Цвет очищается фоном сцены;
    /// следующий за ними проход интерфейса берёт цвет как есть.
    pub fn encode(
        &self,
        encoder: &mut wgpu::CommandEncoder,
        color_view: &wgpu::TextureView,
        background: [f32; 4],
        models: &ModelsGpu,
    ) {
        {
            let mut pass = depth_pass(encoder, &self.shadow_view, "shadow", true);
            pass.set_pipeline(&self.shadow_pipeline);
            pass.set_bind_group(0, &self.shadow_bind_group, &[]);
            self.draw_shapes(&mut pass);
            pass.set_pipeline(&self.model_shadow_pipeline);
            models.draw_casters(&mut pass, AlphaMode::Opaque, false);
            pass.set_pipeline(&self.model_mask_shadow_pipeline);
            models.draw_casters(&mut pass, AlphaMode::Mask, true);
            pass.set_pipeline(&self.skinned_shadow_pipeline);
            models.draw_skinned_casters(&mut pass, AlphaMode::Opaque);
            pass.set_pipeline(&self.skinned_mask_shadow_pipeline);
            models.draw_skinned_casters(&mut pass, AlphaMode::Mask);
        }
        // Глубина картин сверяется с тенями фигур и моделей до рельефа: картина в тени холма тень холма не ловит,
        // иначе земля за ней светлела бы посреди тени. Пропускается в сценах без моделей `picture`.
        if self.has_pictures {
            {
                let mut pass =
                    depth_pass(encoder, &self.picture_shadow_view, "picture_shadow", true);
                pass.set_bind_group(0, &self.picture_shadow_bind_group, &[]);
                pass.set_pipeline(&self.picture_shadow_pipeline);
                models.draw_pictures(&mut pass, AlphaMode::Opaque, false);
                pass.set_pipeline(&self.picture_mask_shadow_pipeline);
                models.draw_pictures(&mut pass, AlphaMode::Mask, true);
            }
            {
                let mut pass =
                    depth_pass(encoder, &self.picture_caster_view, "picture_caster", true);
                if self.has_picture_casters {
                    pass.set_bind_group(0, &self.shadow_bind_group, &[]);
                    pass.set_pipeline(&self.model_shadow_pipeline);
                    models.draw_picture_casters(&mut pass, AlphaMode::Opaque, false);
                    pass.set_pipeline(&self.model_mask_shadow_pipeline);
                    models.draw_picture_casters(&mut pass, AlphaMode::Mask, true);
                    pass.set_pipeline(&self.skinned_shadow_pipeline);
                    models.draw_skinned_picture_casters(&mut pass, AlphaMode::Opaque);
                    pass.set_pipeline(&self.skinned_mask_shadow_pipeline);
                    models.draw_skinned_picture_casters(&mut pass, AlphaMode::Mask);
                }
            }
        }
        if let Some(terrain) = &self.terrain {
            let mut pass = depth_pass(encoder, &self.shadow_view, "terrain_shadow", false);
            pass.set_bind_group(0, &self.shadow_bind_group, &[]);
            pass.set_pipeline(&self.terrain_shadow_pipeline);
            pass.set_vertex_buffer(0, terrain.buffer.slice(..));
            pass.set_index_buffer(terrain.land_indices.slice(..), wgpu::IndexFormat::Uint32);
            draw_visible_chunks(&terrain.land_chunks, &self.light_frustum, |start, end| {
                pass.draw_indexed(start..end, 0, 0..1);
            });
        }

        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: Some("scene3d"),
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view: color_view,
                depth_slice: None,
                resolve_target: None,
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Clear(wgpu::Color {
                        r: background[0] as f64,
                        g: background[1] as f64,
                        b: background[2] as f64,
                        a: background[3] as f64,
                    }),
                    store: wgpu::StoreOp::Store,
                },
            })],
            depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                view: &self.depth_view,
                depth_ops: Some(wgpu::Operations {
                    load: wgpu::LoadOp::Clear(1.0),
                    store: wgpu::StoreOp::Store,
                }),
                stencil_ops: None,
            }),
            timestamp_writes: None,
            occlusion_query_set: None,
            multiview_mask: None,
        });
        pass.set_bind_group(0, &self.main_bind_group, &[]);
        if let Some(terrain) = &self.terrain {
            pass.set_vertex_buffer(0, terrain.buffer.slice(..));
            pass.set_index_buffer(terrain.land_indices.slice(..), wgpu::IndexFormat::Uint32);
            pass.set_pipeline(&self.terrain_pipeline);
            draw_visible_chunks(&terrain.land_chunks, &self.camera_frustum, |start, end| {
                pass.draw_indexed(start..end, 0, 0..1);
            });
        }
        pass.set_pipeline(&self.shape_pipeline);
        self.draw_shapes(&mut pass);
        pass.set_pipeline(&self.model_culled_pipeline);
        models.draw(&mut pass, AlphaMode::Opaque, true, Sided::Single);
        pass.set_pipeline(&self.model_pipeline);
        models.draw(&mut pass, AlphaMode::Opaque, true, Sided::Double);
        pass.set_pipeline(&self.model_mask_pipeline);
        models.draw(&mut pass, AlphaMode::Mask, true, Sided::Any);
        pass.set_pipeline(&self.model_dissolve_culled_pipeline);
        models.draw_dissolving(&mut pass, AlphaMode::Opaque, Sided::Single);
        pass.set_pipeline(&self.model_dissolve_pipeline);
        models.draw_dissolving(&mut pass, AlphaMode::Opaque, Sided::Double);
        pass.set_pipeline(&self.model_mask_pipeline);
        models.draw_dissolving(&mut pass, AlphaMode::Mask, Sided::Any);
        pass.set_pipeline(&self.skinned_pipeline);
        models.draw_skinned(&mut pass, AlphaMode::Opaque);
        pass.set_pipeline(&self.skinned_mask_pipeline);
        models.draw_skinned(&mut pass, AlphaMode::Mask);
        pass.set_pipeline(&self.road_pipeline);
        models.draw_road_pieces(&mut pass);
        pass.set_pipeline(&self.junction_pipeline);
        models.draw_junctions(&mut pass);
        if self.ground_count > 0 {
            pass.set_pipeline(&self.ground_pipeline);
            pass.set_vertex_buffer(0, self.ground_buffer.slice(..));
            pass.draw(0..self.ground_count, 0..1);
        }
        if let Some(terrain) = self.terrain.as_ref().filter(|t| !t.water_chunks.is_empty()) {
            pass.set_vertex_buffer(0, terrain.buffer.slice(..));
            pass.set_pipeline(&self.water_pipeline);
            draw_visible_chunks(&terrain.water_chunks, &self.camera_frustum, |start, end| {
                pass.draw(start..end, 0..1);
            });
        }
        models.draw_blended(
            &mut pass,
            &self.model_blend_pipeline,
            &self.skinned_blend_pipeline,
        );
    }
}
