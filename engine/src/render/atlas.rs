//! «Картинки» → «Атлас и отрисовка»: packs every declared image into sheets sized for the game
//! with MaxRects (biggest piece first, each into the free rectangle it fits tightest, a new sheet
//! when none has room), with a one-pixel gap between neighbors and one opaque white pixel reserved
//! for color fills, then writes the points one sheet at a time (`fill_sheet`). A piece is a whole
//! strip, or — for an image with `frame_time` or `frame_by` — one frame cut down to its opaque
//! points (`AtlasImage::grid`); `frame_atlas_rect` finds the current frame's piece at draw time and
//! `RectPaint::cropped` shrinks the drawn rectangle to the share of the frame the piece covers.
//! Also picks each image's current frame and, from `Game`'s `World`, the world's own list of things
//! to draw, by `layer`. No `wgpu`, no browser types — this is the part of «Отрисовка» plain enough
//! to run and test on any target, unlike the GPU resources built from its result (see
//! `super::gpu`, wasm32-only).

use std::cmp::Reverse;

use crate::core::clouds::Settings as CloudSettings;
use crate::core::fire::Settings as FireSettings;
use crate::core::interface::Part;
use crate::core::particles::{ParticleShape, Settings};
use crate::core::property;
use crate::core::scene::{self, CellRange, GroundLayer, LayerView, SceneConfig};
use crate::core::screens::{Element, Fill, Lit, PanelFill};
use crate::core::time::frame_index;
use crate::core::value::{ImageId, Vec2};
use crate::core::world::World;
use crate::data::load::ImageDecl;

use self::max_rects::{Sheet, Space};
use super::clouds::{Sky, Sprite as CloudSprite};
use super::fire::{Coals, Drawing as FireDrawing, FireObject, Flame, Halo};
use super::particle_shapes::{
    self, BUTTERFLY_SIZE, FLUFF_SIZE, HALO_SIZE, LEAF_SIZE, SMOKE_SIZE, SPARK_SIZE,
};
use super::particles::{Emitter, OpaqueMask, Particles, Picture, Sprite};
use super::wind::{Motion, SwayObject, swaying_frame};

mod max_rects;

/// Smallest atlas sheet; larger images grow the sheet to fit the game's own pictures.
pub const ATLAS_SIZE: u32 = 2048;

/// «Картинки» → «Атлас», требования 14, 21: the atlas is a stack of at most this many
/// sheets — `pack` fails once a set of images needs one more.
pub const MAX_SHEETS: u32 = 16;

const PADDING: u32 = 1;

/// One image's whole strip, in RGBA8 — straight from the page's `getImageData`, not premultiplied
/// by alpha. `pixels.len()` must be `width * height * 4`; `pack` checks this itself rather than
/// trusting the caller, since it crosses the wasm/JS boundary before it ever gets here. Empty
/// `pixels` — место без точек: кадр видео, его точки каждый кадр пишет видеокарта.
#[derive(Debug, Clone)]
pub struct AtlasImage {
    pub width: u32,
    pub height: u32,
    pub pixels: Vec<u8>,
    /// «Картинки» → «Атлас»: сетка кадров картинки, чьи кадры ложатся в атлас по одному без
    /// прозрачной каймы; `None` — картинка ложится целиком.
    pub grid: Option<FrameGrid>,
}

impl AtlasImage {
    /// «Картинки» → «Видео»: место кадра видео `width` × `height` точек — одного кадра, а не файла
    /// двойной высоты, — без точек: пока видео не отдало кадр, оно прозрачное.
    pub fn video_frame(width: u32, height: u32) -> AtlasImage {
        AtlasImage {
            width,
            height,
            pixels: Vec::new(),
            grid: None,
        }
    }
}

/// Сетка кадров ленты: `frames` кадров по `columns` в строке, строки слева направо, сверху вниз.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FrameGrid {
    pub frames: u32,
    pub columns: u32,
}

/// «Картинки» → «Атлас»: кадры картинки с `frame_time` или `frame_by` ложатся в атлас по одному;
/// наборы плиток земли, видео и картинки с `slice` — целиком.
pub fn frame_grid(decl: &ImageDecl) -> Option<FrameGrid> {
    let by_frame = decl.animated || decl.frame_by.is_some();
    (by_frame && !decl.video && decl.slice.is_none()).then(|| FrameGrid {
        frames: decl.frames.max(1),
        columns: decl.columns.unwrap_or(decl.frames).max(1),
    })
}

/// A rectangle inside one atlas sheet, in that sheet's own pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct AtlasRect {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
    /// «Картинки» → «Атлас», требование 14: which of the atlas's stacked sheets this rectangle
    /// lives on — below `Atlas::sheet_count`, the sheet `fill_sheet` writes it into and, on the
    /// GPU, a layer of the same `D2Array` texture (`render::gpu`).
    pub sheet: u32,
}

/// «Картинки» → «Атлас»: какую долю кадра покрывает лежащий в атласе кусок — углы куска в долях
/// ширины и высоты кадра, считая от его левого верхнего угла (до отражения `flip_x`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Crop {
    pub from: [f32; 2],
    pub to: [f32; 2],
}

impl Crop {
    /// Кусок — весь кадр.
    pub const FULL: Crop = Crop {
        from: [0.0, 0.0],
        to: [1.0, 1.0],
    };

    /// В кадре нет непрозрачных точек: куска нет, рисовать нечего.
    pub const EMPTY: Crop = Crop {
        from: [0.0, 0.0],
        to: [0.0, 0.0],
    };

    pub fn is_empty(self) -> bool {
        self.to[0] <= self.from[0] || self.to[1] <= self.from[1]
    }
}

/// «Картинки» → «Кадры»: где в атласе лежит кадр и какую его долю занимает лежащий там кусок.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct FramePlace {
    pub rect: AtlasRect,
    pub crop: Crop,
    /// Левый верхний угол куска в точках ленты картинки — откуда `fill_sheet` берёт его точки.
    source: [u32; 2],
}

impl FramePlace {
    const EMPTY: FramePlace = FramePlace {
        rect: AtlasRect {
            x: 0,
            y: 0,
            w: 0,
            h: 0,
            sheet: 0,
        },
        crop: Crop::EMPTY,
        source: [0, 0],
    };

    fn whole(rect: AtlasRect) -> FramePlace {
        FramePlace {
            rect,
            crop: Crop::FULL,
            source: [0, 0],
        }
    }
}

/// «Картинки» → «Атлас»: где в атласе лежит картинка — лентой целиком или кадрами по одному.
#[derive(Debug, Clone, PartialEq)]
pub enum ImagePlace {
    Whole(AtlasRect),
    /// Кусок каждого кадра по номеру кадра; кадр без непрозрачных точек — `FramePlace::EMPTY`.
    Frames(Vec<FramePlace>),
}

impl ImagePlace {
    /// Место ленты целиком; `None` у картинки, чьи кадры лежат по одному.
    pub fn whole(&self) -> Option<AtlasRect> {
        match self {
            ImagePlace::Whole(rect) => Some(*rect),
            ImagePlace::Frames(_) => None,
        }
    }
}

/// «Картинки» → «Атлас»: a plain color fill is this pixel, stretched over the rectangle and
/// multiplied by the color — `pack` always places it here, on the first sheet, at a fixed spot
/// every atlas has regardless of which images the game declares (including none at all).
pub const WHITE_PIXEL: AtlasRect = AtlasRect {
    x: 0,
    y: 0,
    w: 1,
    h: 1,
    sheet: 0,
};

/// «Ветер и частицы» → «Частица»: встроенные рисунки частиц, которые движок рисует сам и кладёт в
/// атлас в каждой игре, — в ряд на первом листе сразу правее белой точки; `pack` их места
/// не занимает. Место клуба дыма:
pub const SMOKE_RECT: AtlasRect = AtlasRect {
    x: WHITE_PIXEL.w + PADDING,
    y: 0,
    w: SMOKE_SIZE,
    h: SMOKE_SIZE,
    sheet: 0,
};

pub const SPARK_RECT: AtlasRect = AtlasRect {
    x: SMOKE_RECT.x + SMOKE_RECT.w + PADDING,
    y: 0,
    w: SPARK_SIZE,
    h: SPARK_SIZE,
    sheet: 0,
};

/// Кадры осеннего листа в ряд, слева направо.
pub const LEAF_RECT: AtlasRect = AtlasRect {
    x: SPARK_RECT.x + SPARK_RECT.w + PADDING,
    y: 0,
    w: LEAF_SIZE * ParticleShape::Leaf.frames(),
    h: LEAF_SIZE,
    sheet: 0,
};

/// Кадры белого листа, который окрашивает `leaf_color`.
pub const WHITE_LEAF_RECT: AtlasRect = AtlasRect {
    x: LEAF_RECT.x + LEAF_RECT.w + PADDING,
    y: 0,
    w: LEAF_SIZE * ParticleShape::WhiteLeaf.frames(),
    h: LEAF_SIZE,
    sheet: 0,
};

/// «Огонь»: ореол — белое круглое пятно, тающее к краю.
pub const HALO_RECT: AtlasRect = AtlasRect {
    x: WHITE_LEAF_RECT.x + WHITE_LEAF_RECT.w + PADDING,
    y: 0,
    w: HALO_SIZE,
    h: HALO_SIZE,
    sheet: 0,
};

/// «Ветер и частицы» → «Пух»: пушинка — мягкое ядро с тонкими лучиками.
pub const FLUFF_RECT: AtlasRect = AtlasRect {
    x: HALO_RECT.x + HALO_RECT.w + PADDING,
    y: 0,
    w: FLUFF_SIZE,
    h: FLUFF_SIZE,
    sheet: 0,
};

/// «Ветер и частицы» → «Бабочки»: кадры взмаха крыльев в ряд, слева направо.
pub const BUTTERFLY_RECT: AtlasRect = AtlasRect {
    x: FLUFF_RECT.x + FLUFF_RECT.w + PADDING,
    y: 0,
    w: BUTTERFLY_SIZE * ParticleShape::Butterfly.frames(),
    h: BUTTERFLY_SIZE,
    sheet: 0,
};

const BUILT_IN_SHAPES: [(ParticleShape, AtlasRect); 7] = [
    (ParticleShape::Smoke, SMOKE_RECT),
    (ParticleShape::Spark, SPARK_RECT),
    (ParticleShape::Leaf, LEAF_RECT),
    (ParticleShape::WhiteLeaf, WHITE_LEAF_RECT),
    (ParticleShape::Halo, HALO_RECT),
    (ParticleShape::Fluff, FLUFF_RECT),
    (ParticleShape::Butterfly, BUTTERFLY_RECT),
];

/// Место кадра `frame` встроенного рисунка `shape`; кадр больше числа кадров берётся по кругу.
fn shape_frame_rect(shape: ParticleShape, frame: u32) -> AtlasRect {
    let whole = match shape {
        ParticleShape::Smoke => SMOKE_RECT,
        ParticleShape::Spark => SPARK_RECT,
        ParticleShape::Leaf => LEAF_RECT,
        ParticleShape::WhiteLeaf => WHITE_LEAF_RECT,
        ParticleShape::Halo => HALO_RECT,
        ParticleShape::Fluff => FLUFF_RECT,
        ParticleShape::Butterfly => BUTTERFLY_RECT,
    };
    let frame_w = whole.w / shape.frames();
    AtlasRect {
        x: whole.x + frame % shape.frames() * frame_w,
        w: frame_w,
        ..whole
    }
}

/// The packed layout, without the points themselves: `rects[i]` is where the `i`-th input image
/// (its whole strip, or its frames one by one) landed, in the same order `pack` was given them, so
/// `i` doubles as that image's `ImageId`; `sheet_count` sheets hold them all. The points are written by `fill_sheet`
/// one sheet at a time into one reused buffer, uploaded and overwritten by the next — wasm memory
/// never shrinks, so holding every sheet at once would keep up to `MAX_SHEETS` sheet buffers
/// reserved for the page's whole life.
#[derive(Debug)]
pub struct Atlas {
    pub rects: Vec<ImagePlace>,
    pub sheet_count: u32,
    pub side: u32,
}

impl Atlas {
    pub fn sheet_bytes(&self) -> usize {
        self.side as usize * self.side as usize * 4
    }
}

/// Bytes of the default 2048×2048 sheet used by existing atlas tests.
pub const SHEET_BYTES: usize = ATLAS_SIZE as usize * ATLAS_SIZE as usize * 4;

fn set_pixel(pixels: &mut [u8], side: u32, x: u32, y: u32, rgba: [u8; 4]) {
    let start = ((y * side + x) * 4) as usize;
    pixels[start..start + 4].copy_from_slice(&rgba);
}

/// «Картинки» → «Сглаживание», требование 5: copies `src` into `rect` with its color channels
/// multiplied by its own alpha — so a sampled edge between an opaque point and a transparent
/// neighbor blends only the picture's own color and whatever is behind it, never a fraction of
/// black. Rounds to the nearest whole channel value (требование 6's own one-step tolerance).
/// `src` is `src_width` points wide and the copied piece starts at `origin` in it.
fn blit(
    pixels: &mut [u8],
    side: u32,
    rect: AtlasRect,
    src: &[u8],
    src_width: u32,
    origin: [u32; 2],
) {
    for row in 0..rect.h {
        let dst_row_start = (((rect.y + row) * side + rect.x) * 4) as usize;
        let src_row_start = (((origin[1] + row) * src_width + origin[0]) * 4) as usize;
        for col in 0..rect.w as usize {
            let s = src_row_start + col * 4;
            let d = dst_row_start + col * 4;
            let alpha = src[s + 3];
            let factor = alpha as f32 / 255.0;
            pixels[d] = (src[s] as f32 * factor).round() as u8;
            pixels[d + 1] = (src[s + 1] as f32 * factor).round() as u8;
            pixels[d + 2] = (src[s + 2] as f32 * factor).round() as u8;
            pixels[d + 3] = alpha;
        }
    }
}

/// Total atlas-pixel area every piece would occupy, plus the white pixel and the built-in particle
/// pictures — the "занятое место" a doesn't-fit error names next to the atlas's own `MAX_SHEETS`
/// limit.
fn occupied_area(pieces: &[Piece]) -> u64 {
    let built_in: u64 = BUILT_IN_SHAPES
        .iter()
        .map(|(_, rect)| rect.w as u64 * rect.h as u64)
        .sum();
    1 + built_in
        + pieces
            .iter()
            .map(|piece| piece.width as u64 * piece.height as u64)
            .sum::<u64>()
}

/// Прозрачная кайма вокруг непрозрачных точек кадра, которая остаётся в куске, — для сглаживания.
const FRAME_MARGIN: u32 = 1;

/// One thing `pack` lays out: an image's whole strip, or one of its frames cut down to the
/// rectangle with opaque points in it.
struct Piece {
    image: usize,
    frame: Option<usize>,
    width: u32,
    height: u32,
    /// Левый верхний угол куска в точках ленты картинки.
    source: [u32; 2],
    crop: Crop,
}

/// The frame grid of an image whose frames are cut apart: only when it has points to look at.
fn trimmed_grid(image: &AtlasImage) -> Option<FrameGrid> {
    image.grid.filter(|_| !image.pixels.is_empty())
}

fn pieces_of(index: usize, image: &AtlasImage) -> Vec<Piece> {
    let Some(grid) = trimmed_grid(image) else {
        return vec![Piece {
            image: index,
            frame: None,
            width: image.width,
            height: image.height,
            source: [0, 0],
            crop: Crop::FULL,
        }];
    };
    let columns = grid.columns.max(1);
    let rows = grid.frames.div_ceil(columns).max(1);
    let (frame_w, frame_h) = (image.width / columns, image.height / rows);
    (0..grid.frames)
        .filter_map(|frame| {
            let origin = [frame % columns * frame_w, frame / columns * frame_h];
            let [left, top, right, bottom] =
                opaque_bounds(&image.pixels, image.width, origin, [frame_w, frame_h])?;
            let left = left.saturating_sub(FRAME_MARGIN);
            let top = top.saturating_sub(FRAME_MARGIN);
            let right = (right + FRAME_MARGIN).min(frame_w);
            let bottom = (bottom + FRAME_MARGIN).min(frame_h);
            Some(Piece {
                image: index,
                frame: Some(frame as usize),
                width: right - left,
                height: bottom - top,
                source: [origin[0] + left, origin[1] + top],
                crop: Crop {
                    from: [left as f32 / frame_w as f32, top as f32 / frame_h as f32],
                    to: [
                        right as f32 / frame_w as f32,
                        bottom as f32 / frame_h as f32,
                    ],
                },
            })
        })
        .collect()
}

/// `[left, top, right, bottom]` (right and bottom exclusive, from the frame's own corner) of the
/// smallest rectangle holding every point with alpha above zero in the `size` frame at `origin` of
/// a strip `stride` points wide; `None` when the frame is fully transparent.
fn opaque_bounds(pixels: &[u8], stride: u32, origin: [u32; 2], size: [u32; 2]) -> Option<[u32; 4]> {
    let mut bounds: Option<[u32; 4]> = None;
    for row in 0..size[1] {
        let start = (((origin[1] + row) * stride + origin[0]) * 4) as usize;
        let points = pixels[start..start + size[0] as usize * 4]
            .as_chunks::<4>()
            .0;
        let (Some(first), Some(last)) = (
            points.iter().position(|point| point[3] > 0),
            points.iter().rposition(|point| point[3] > 0),
        ) else {
            continue;
        };
        let (first, last) = (first as u32, last as u32 + 1);
        bounds = Some(match bounds {
            None => [first, row, last, row + 1],
            Some([left, top, right, _]) => [left.min(first), top, right.max(last), row + 1],
        });
    }
    bounds
}

fn empty_sheet(side: u32) -> Sheet {
    Sheet::new(side + PADDING, side + PADDING)
}

/// The first sheet with the white pixel and the built-in particle pictures already on it.
fn first_sheet(side: u32) -> Sheet {
    let mut sheet = empty_sheet(side);
    let fixed = std::iter::once(WHITE_PIXEL).chain(BUILT_IN_SHAPES.iter().map(|(_, rect)| *rect));
    for rect in fixed {
        sheet.reserve(Space {
            x: rect.x,
            y: rect.y,
            w: rect.w + PADDING,
            h: rect.h + PADDING,
        });
    }
    sheet
}

/// The first sheet with room for `width` × `height` points and a gap after them, opening a new
/// one when none has; `None` once `MAX_SHEETS` are open and full. Gives the sheet and the corner.
fn find_room(
    sheets: &mut Vec<Sheet>,
    side: u32,
    width: u32,
    height: u32,
) -> Option<(usize, u32, u32)> {
    let mut index = 0;
    loop {
        if index == sheets.len() {
            if index >= MAX_SHEETS as usize {
                return None;
            }
            sheets.push(empty_sheet(side));
        }
        if let Some((x, y)) = sheets[index].take(width + PADDING, height + PADDING) {
            return Some((index, x, y));
        }
        index += 1;
    }
}

/// Packs every image into sheets sized for the largest piece, starting at `ATLAS_SIZE`, with MaxRects —
/// «Картинки» → «Атлас», требования 8–11. A piece is an image's whole strip, or, for an image with
/// a `grid`, each of its frames cut down to the opaque points plus a one-point margin (a fully
/// transparent frame takes no room). Pieces go biggest first (longest side, then area, then
/// declaration order, so a set of images always lays out the same way), each into the free
/// rectangle of the first sheet that has one where it fits tightest, with a one-pixel gap after it;
/// the white pixel and the built-in particle pictures keep their places on sheet 0. `Err` names
/// the declared set needing more than `MAX_SHEETS` sheets (требование 21). A
/// frame sheet may itself be larger than a sheet: only its frames are laid out.
pub fn pack(images: &[AtlasImage]) -> Result<Atlas, String> {
    for img in images {
        let expected = img.width as usize * img.height as usize * 4;
        if !img.pixels.is_empty() && img.pixels.len() != expected {
            return Err(format!(
                "картинка {}×{}: получено {} байт точек, ожидалось {expected}",
                img.width,
                img.height,
                img.pixels.len()
            ));
        }
    }

    let mut pieces: Vec<Piece> = images
        .iter()
        .enumerate()
        .flat_map(|(index, image)| pieces_of(index, image))
        .collect();
    let largest = pieces.iter().fold(ATLAS_SIZE, |side, piece| {
        side.max(piece.width).max(piece.height)
    });
    let side = largest
        .div_ceil(64)
        .checked_mul(64)
        .ok_or_else(|| "размер листа атласа переполнен".to_string())?;
    pieces.sort_by_key(|piece| {
        (
            Reverse(piece.width.max(piece.height)),
            Reverse(piece.width * piece.height),
            piece.image,
            piece.frame,
        )
    });

    let mut rects: Vec<ImagePlace> = images
        .iter()
        .map(|image| match trimmed_grid(image) {
            Some(grid) => ImagePlace::Frames(vec![FramePlace::EMPTY; grid.frames as usize]),
            None => ImagePlace::Whole(FramePlace::EMPTY.rect),
        })
        .collect();
    let mut sheets = vec![first_sheet(side)];
    for piece in &pieces {
        let Some((sheet, x, y)) = find_room(&mut sheets, side, piece.width, piece.height) else {
            return Err(format!(
                "картинки не умещаются в атлас: предел {MAX_SHEETS} листов {side}×{side}; суммарно все картинки занимают {} точек",
                occupied_area(&pieces)
            ));
        };
        let rect = AtlasRect {
            x,
            y,
            w: piece.width,
            h: piece.height,
            sheet: sheet as u32,
        };
        match (&mut rects[piece.image], piece.frame) {
            (ImagePlace::Frames(frames), Some(frame)) => {
                frames[frame] = FramePlace {
                    rect,
                    crop: piece.crop,
                    source: piece.source,
                };
            }
            (place, _) => *place = ImagePlace::Whole(rect),
        }
    }

    Ok(Atlas {
        rects,
        sheet_count: sheets.len() as u32,
        side,
    })
}

/// «Картинки» → «Атлас», требование 14: writes sheet `sheet`'s points into `pixels`
/// (`atlas.sheet_bytes()` long, reused from one sheet to the next): cleared to transparent, the white
/// pixel and the built-in particle pictures on the first sheet, and every piece `atlas` placed on
/// this sheet, color multiplied by
/// alpha (требование 5). `images` is the same slice `pack` was given.
pub fn fill_sheet(atlas: &Atlas, images: &[AtlasImage], sheet: u32, pixels: &mut [u8]) {
    pixels.fill(0);
    if sheet == WHITE_PIXEL.sheet {
        set_pixel(
            pixels,
            atlas.side,
            WHITE_PIXEL.x,
            WHITE_PIXEL.y,
            [255, 255, 255, 255],
        );
        for (shape, rect) in BUILT_IN_SHAPES {
            blit(
                pixels,
                atlas.side,
                rect,
                &particle_shapes::draw(shape).pixels,
                rect.w,
                [0, 0],
            );
        }
    }
    for (img, place) in images.iter().zip(&atlas.rects) {
        if img.pixels.is_empty() {
            continue;
        }
        match place {
            ImagePlace::Whole(rect) if rect.sheet == sheet => {
                blit(pixels, atlas.side, *rect, &img.pixels, img.width, [0, 0]);
            }
            ImagePlace::Whole(_) => {}
            ImagePlace::Frames(frames) => {
                for frame in frames
                    .iter()
                    .filter(|frame| frame.rect.sheet == sheet && !frame.crop.is_empty())
                {
                    blit(
                        pixels,
                        atlas.side,
                        frame.rect,
                        &img.pixels,
                        img.width,
                        frame.source,
                    );
                }
            }
        }
    }
}

/// «Стек и инфраструктура» → «Ловушка WebGL2»: `wgpu-hal` 29.0.4's GLES backend turns a `D2`
/// texture of exactly one layer into a plain `TEXTURE_2D` and, when it's also square, one whose
/// layer count is a multiple of 6 into a cube map — either way `render::gpu`'s `D2Array` view stops
/// working. Called only for the WebGL2 backend (`render::gpu::Renderer::build_atlas`); WebGPU
/// allocates exactly `needed` layers. Pure and native-testable on purpose — the GPU texture itself
/// is wasm32-only (`render::gpu`, gated out of a native build), but this number has to be right
/// before any texture gets created.
pub fn webgl2_safe_layer_count(needed: u32) -> u32 {
    let mut layers = needed.max(1);
    while layers == 1 || layers.is_multiple_of(6) {
        layers += 1;
    }
    layers
}

/// «Картинки» → «Кадры»: where an image's *current* frame lies in the atlas and what share of the
/// frame that piece covers. The frame itself is picked by `frame_index` from `elapsed_steps`
/// (world steps taken, or interface time already converted to the same unit — see
/// `compose_world_paints`/`wasm::compose_ui`), then looked up in `places` — no allocation.
pub fn frame_atlas_rect(
    image: ImageId,
    elapsed_steps: f64,
    images: &[ImageDecl],
    places: &[ImagePlace],
) -> FramePlace {
    let decl = &images[image];
    // «Картинки» → «Кадры», требование 5: a frame/tile set with neither `frame_time` nor
    // `frame_by` always shows frame 0 — never cycled by elapsed time.
    let frame = if decl.animated {
        frame_index(elapsed_steps, decl.frame_steps, decl.frames)
    } else {
        0
    };
    frame_atlas_rect_at(image, frame, images, places)
}

/// «Картинки», требование 23; требования 1–3 (сетка): the place of a *given* frame number — used by
/// `frame_atlas_rect` (time-driven), `frame_by` (object-property-driven, see
/// `compose_world_paints`) and ground tiles (`compose_ground_paints`), which only differ in how
/// they arrive at `frame`. A frame packed on its own is read off `places`; a frame of a whole strip
/// is sliced out of it: without `columns` every frame lies in one row, left to right, as before;
/// with it, frame `n` lies at row `n / columns`, column `n % columns` — both slice an exact
/// whole-number fraction of the strip's own rect, checked at load time
/// (`data::load::validate_image_files`), so this never rounds.
fn frame_atlas_rect_at(
    image: ImageId,
    frame: u32,
    images: &[ImageDecl],
    places: &[ImagePlace],
) -> FramePlace {
    let decl = &images[image];
    let frame = frame.min(decl.frames.saturating_sub(1));
    let whole = match &places[image] {
        ImagePlace::Whole(whole) => *whole,
        ImagePlace::Frames(frames) => {
            return frames
                .get(frame as usize)
                .copied()
                .unwrap_or(FramePlace::EMPTY);
        }
    };
    let (frame_w, frame_h) = frame_size(decl, whole.w, whole.h);
    let rect = match decl.columns {
        None => AtlasRect {
            x: whole.x + frame * frame_w,
            y: whole.y,
            w: frame_w,
            h: frame_h,
            sheet: whole.sheet,
        },
        Some(columns) => {
            let columns = columns.max(1);
            AtlasRect {
                x: whole.x + (frame % columns) * frame_w,
                y: whole.y + (frame / columns) * frame_h,
                w: frame_w,
                h: frame_h,
                sheet: whole.sheet,
            }
        }
    };
    FramePlace::whole(rect)
}

/// Ширина и высота одного кадра ленты `width`×`height` точек картинки `decl`.
fn frame_size(decl: &ImageDecl, width: u32, height: u32) -> (u32, u32) {
    match decl.columns {
        None => (width / decl.frames.max(1), height),
        Some(columns) => {
            let columns = columns.max(1);
            let rows = decl.frames.div_ceil(columns);
            (width / columns, height / rows.max(1))
        }
    }
}

/// «Листопад»: непрозрачные точки первого кадра каждой картинки, по номеру картинки — считаются один
/// раз при загрузке картинок. `images` и `decls` идут в одном порядке. У места видео в атласе своих
/// точек нет: его первый кадр берётся из `video_frames` — имя картинки и точки RGBA кадра, как их
/// разжала страница; видео без кадра там листьев не роняет.
pub fn opaque_masks(
    images: &[AtlasImage],
    decls: &[ImageDecl],
    video_frames: &[(&str, &[u8])],
) -> Vec<OpaqueMask> {
    images
        .iter()
        .zip(decls)
        .map(|(image, decl)| {
            let pixels = if decl.video {
                video_frames
                    .iter()
                    .find(|(name, _)| *name == decl.name)
                    .map_or(&[][..], |(_, frame)| *frame)
            } else {
                &image.pixels
            };
            let (width, height) = frame_size(decl, image.width, image.height);
            OpaqueMask::of_first_frame(pixels, image.width, width, height)
        })
        .collect()
}

/// «Картинки», требование 23: `frame_by`'s own frame number — the named property, floored and
/// clamped to the strip's first/last frame; the first frame when the object doesn't carry the
/// property at all.
fn frame_by_index(world: &World, id: u32, prop: property::PropertyId, frame_count: u32) -> u32 {
    let raw = world.number_like(id, prop).unwrap_or(0.0);
    if raw <= 0.0 {
        return 0;
    }
    (raw.floor() as u64).min(frame_count.saturating_sub(1) as u64) as u32
}

/// What a `Fill` draws this frame — `fill_paint`'s result: the color to multiply the atlas rectangle
/// by, the atlas rectangle, the share of the frame that rectangle covers (`RectPaint::cropped`
/// shrinks the drawn rectangle to it), the image's own `smooth` and `glow`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct FillPaint {
    pub color: [f32; 4],
    pub atlas_rect: AtlasRect,
    pub crop: Crop,
    pub smooth: bool,
    pub glow: bool,
}

/// A `Fill`'s resolved paint for the current frame — «Картинки» → «Атлас»:
/// a color fill is the atlas's white pixel stretched and multiplied by the color, never smoothed;
/// an image fill leaves the color white (only its alpha carries `opacity`), samples the image's
/// current frame instead, and carries that image's own `smooth` (требование 3: a panel or button
/// draws an image the same way an object does). Either way the result is one draw instance, so a
/// fill and an image go out through the very same math — shared by a screen element's own `Fill`
/// (`wasm::compose_ui`) and, via a `Fill` built from a world object's `image`/`opacity`, by
/// `compose_world_paints` below.
pub fn fill_paint(
    fill: &Fill,
    elapsed_steps: f64,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> FillPaint {
    match *fill {
        Fill::Color(color) => FillPaint {
            color,
            atlas_rect: WHITE_PIXEL,
            crop: Crop::FULL,
            smooth: false,
            glow: false,
        },
        Fill::Image { image, opacity } => {
            let place = frame_atlas_rect(image, elapsed_steps, images, atlas_rects);
            FillPaint {
                color: [1.0, 1.0, 1.0, opacity],
                atlas_rect: place.rect,
                crop: place.crop,
                smooth: images[image].smooth,
                glow: images[image].glow,
            }
        }
    }
}

/// «Картинки» → «Где появляется картинка»: картинка над объектом в мире — всегда первый кадр, без
/// `frame_time` и `frame_by`; у видео — место его кадра в атласе.
pub fn first_frame_paint(
    image: ImageId,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> FillPaint {
    let place = frame_atlas_rect_at(image, 0, images, atlas_rects);
    FillPaint {
        color: [1.0; 4],
        atlas_rect: place.rect,
        crop: place.crop,
        smooth: images[image].smooth,
        glow: images[image].glow,
    }
}

/// «Картинки» → «Растягивание рамки»: один из девяти кусков картинки на экране — где он стоит и какое
/// место кадра берёт.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SlicePiece {
    pub position: [f32; 2],
    pub size: [f32; 2],
    /// `[x, y, ширина, высота]` в точках кадра.
    pub source: [u32; 4],
}

/// Отрезок вдоль одной стороны: от `start` длиной `length` на экране, место `from` длиной `span` в кадре.
#[derive(Debug, Clone, Copy)]
struct Segment {
    start: f32,
    length: f32,
    from: u32,
    span: u32,
}

/// Одна сторона прямоугольника, разрезанная полями картинки: два угла, край повторами целым числом раз
/// и середина одним куском.
struct AxisCut {
    first: Segment,
    last: Segment,
    repeats: Vec<Segment>,
    middle: Segment,
}

/// Сторона длиной `length` на экране у картинки в `image` точек с полями `before` и `after`. Углы —
/// своим размером, умноженным на `scale`; не помещаются вдвоём — сжаты в одной доле. Край между ними —
/// `n = max(1, round(длина / длина куска))` повторов, каждый растянут до `длина / n`.
fn axis_cut(start: f32, length: f32, image: u32, before: u32, after: u32, scale: f32) -> AxisCut {
    let before = before.min(image);
    let after = after.min(image - before);
    let span = image - before - after;
    let (mut head, mut tail) = (before as f32 * scale, after as f32 * scale);
    if head + tail > length {
        let shrink = length / (head + tail);
        head *= shrink;
        tail *= shrink;
    }
    let between = (length - head - tail).max(0.0);
    let piece = span as f32 * scale;
    let count = if piece > 0.0 {
        ((between / piece).round() as u32).max(1)
    } else {
        1
    };
    let middle_start = start + head;
    let repeats = (0..count)
        .map(|i| {
            let from = middle_start + between * i as f32 / count as f32;
            let to = middle_start + between * (i + 1) as f32 / count as f32;
            Segment {
                start: from,
                length: to - from,
                from: before,
                span,
            }
        })
        .collect();
    AxisCut {
        first: Segment {
            start,
            length: head,
            from: 0,
            span: before,
        },
        last: Segment {
            start: start + length - tail,
            length: tail,
            from: before + span,
            span: after,
        },
        repeats,
        middle: Segment {
            start: middle_start,
            length: between,
            from: before,
            span,
        },
    }
}

/// «Картинки» → «Растягивание рамки»: куски картинки кадра `frame` (ширина, высота) с полями `slice`
/// (`[слева, сверху, справа, снизу]`) на прямоугольнике `rect` (`[x, y, ширина, высота]`) при толщине
/// `scale`. Нулевое поле не даёт ни угла, ни края; кусок нулевого размера не рисуется.
pub fn nine_slice(rect: [f32; 4], frame: [u32; 2], slice: [u32; 4], scale: f32) -> Vec<SlicePiece> {
    let across = axis_cut(rect[0], rect[2], frame[0], slice[0], slice[2], scale);
    let down = axis_cut(rect[1], rect[3], frame[1], slice[1], slice[3], scale);
    let corners_x = [across.first, across.last];
    let corners_y = [down.first, down.last];
    let mut cells: Vec<(Segment, Segment)> = Vec::with_capacity(9);
    for y in corners_y {
        cells.extend(corners_x.iter().map(|&x| (x, y)));
        cells.extend(across.repeats.iter().map(|&x| (x, y)));
    }
    for x in corners_x {
        cells.extend(down.repeats.iter().map(|&y| (x, y)));
    }
    cells.push((across.middle, down.middle));
    cells
        .into_iter()
        .filter(|(x, y)| x.length > 0.0 && y.length > 0.0 && x.span > 0 && y.span > 0)
        .map(|(x, y)| SlicePiece {
            position: [x.start, y.start],
            size: [x.length, y.length],
            source: [x.from, y.from, x.span, y.span],
        })
        .collect()
}

/// Прямоугольник интерфейса и кадр, к краю которого прижимается его выборка: у куска рамки сглаживание
/// на стыке берёт точки соседнего места той же картинки, а не обрывается по краю куска.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct UiPaint {
    pub paint: RectPaint,
    pub frame: AtlasRect,
}

/// «Картинки» → «Растягивание рамки»: заливка элемента экрана на прямоугольнике `rect` — картинка с
/// полями `slice` девятью кусками толщиной `image_scale`, без полей и заливка цветом — одним.
pub fn ui_fill_paints(
    fill: &Fill,
    rect: [f32; 4],
    image_scale: f32,
    elapsed_steps: f64,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    out: &mut Vec<UiPaint>,
) {
    let paint = fill_paint(fill, elapsed_steps, images, atlas_rects);
    let frame = paint.atlas_rect;
    let flat = |position, size, atlas_rect| UiPaint {
        paint: RectPaint::flat(
            position,
            size,
            paint.color,
            atlas_rect,
            paint.smooth,
            paint.glow,
        ),
        frame,
    };
    let slice = match fill {
        Fill::Image { image, .. } => images[*image].slice,
        Fill::Color(_) => None,
    };
    let Some(slice) = slice else {
        let whole = flat([rect[0], rect[1]], [rect[2], rect[3]], frame);
        out.extend(
            whole
                .paint
                .cropped(paint.crop)
                .map(|paint| UiPaint { paint, ..whole }),
        );
        return;
    };
    out.extend(
        nine_slice(rect, [frame.w, frame.h], slice, image_scale)
            .into_iter()
            .map(|piece| {
                let [x, y, w, h] = piece.source;
                let source = AtlasRect {
                    x: frame.x + x,
                    y: frame.y + y,
                    w,
                    h,
                    sheet: frame.sheet,
                };
                flat(piece.position, piece.size, source)
            }),
    );
}

/// «Интерфейс игры» → «Надписи, полоски и картинки в мире»: толщина рамки картинки `fill` у полоски в мире
/// высотой `height` — такая, при которой высота картинки равна высоте полоски.
pub fn bar_image_scale(
    fill: &Fill,
    height: f32,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> f32 {
    let frame = fill_paint(fill, 0.0, images, atlas_rects).atlas_rect;
    height / frame.h.max(1) as f32
}

/// «Трёхмерная сцена», требование 19: поворот плоского прямоугольника на земле — вся заливка вместе
/// с картинкой поворачивается вокруг середины объекта на угол `rotation`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Turn {
    pub pivot: [f32; 2],
    pub sin: f32,
    pub cos: f32,
}

impl Turn {
    pub const NONE: Turn = Turn {
        pivot: [0.0, 0.0],
        sin: 0.0,
        cos: 1.0,
    };
}

/// A rectangle's resolved placement and paint, free of `bytemuck`/`wgpu` so this builds and tests
/// natively — `wasm::compose_instances` turns each into a `DrawRect` for the GPU, unchanged.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RectPaint {
    pub position: [f32; 2],
    pub size: [f32; 2],
    pub color: [f32; 4],
    pub atlas_rect: AtlasRect,
    /// «Картинки», требование 24: quarter turns (0–3) clockwise, from the object's own
    /// `rotation` — always 0 for a color fill (rotation never affects a plain color).
    pub rotation_quarters: u8,
    /// «Картинки» → «Сглаживание»: the drawn image's own `smooth` — always `false` for a color
    /// fill (требование 3: only a picture's points blend into their neighbors).
    pub smooth: bool,
    /// «Картинки» → «Отражение», требование 7: the drawn object's own `flip_x` — always `false`
    /// for a color fill (требование 12: `flip_x` changes nothing about how a color draws).
    pub flip_x: bool,
    /// Поворот на земле в трёхмерной сцене; `Turn::NONE` в плоской.
    pub turn: Turn,
    /// Объект, чей это прямоугольник; `None` у плитки земли.
    pub object: Option<u32>,
    /// «Картинки», «Таблица картинок»: картинка светится — её точки прибавляют свет к тому, что под
    /// ней; всегда `false` у заливки цветом.
    pub glow: bool,
    /// «Ветер и частицы» → «Качание», требование 14: на сколько клеток вбок ушёл верх рисунка;
    /// нижний край стоит. 0 — рисунок не качается.
    pub lean: f32,
    /// «Картинки» → «Атлас»: доли высоты рисунка, отрезанные `cropped` от него снизу и сверху, —
    /// наклон `lean` считается от низа и высоты рисунка целиком, а не одного куска; `[0, 0]` —
    /// прямоугольник и есть рисунок.
    pub lean_cut: [f32; 2],
    /// «Ветер и частицы» → «Частица», требование 13: поворот вокруг середины прямоугольника на любой
    /// угол, градусов по часовой стрелке; 0 у всего, кроме частиц.
    pub angle: f32,
    /// «Огонь»: прямоугольник — пламя или угли; шейдер рисует узор по силе (у углей — накалу), зерну и
    /// ходу узора на целую и дробную часть: `[сила, зерно, целая часть, дробная часть]`. `None` —
    /// обычный прямоугольник.
    pub fire: Option<(FireKind, [f32; 4])>,
}

/// «Огонь»: что шейдер считает формулой вместо картинки из атласа.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FireKind {
    Flame,
    Coals,
}

impl FireKind {
    /// Признак экземпляра для шейдера: 1 — пламя, 2 — угли.
    pub fn flag(self) -> f32 {
        match self {
            FireKind::Flame => 1.0,
            FireKind::Coals => 2.0,
        }
    }
}

impl RectPaint {
    /// Прямоугольник без поворота, отражения и наклона — панель, кнопка, плитка земли, полоска в мире.
    pub fn flat(
        position: [f32; 2],
        size: [f32; 2],
        color: [f32; 4],
        atlas_rect: AtlasRect,
        smooth: bool,
        glow: bool,
    ) -> RectPaint {
        RectPaint {
            position,
            size,
            color,
            atlas_rect,
            rotation_quarters: 0,
            smooth,
            flip_x: false,
            turn: Turn::NONE,
            object: None,
            glow,
            lean: 0.0,
            lean_cut: [0.0, 0.0],
            angle: 0.0,
            fire: None,
        }
    }

    /// «Картинки» → «Атлас», требования 3–5: the rectangle shrunk to the share of the frame the
    /// atlas piece `crop` covers — the piece lands exactly where it would inside the whole frame.
    /// `position`/`size` are the whole frame's rectangle as drawn; the share is traced through
    /// the same mapping the shader samples by: the frame's axes are mirrored by `flip_x` and then
    /// turned by `rotation_quarters`. `None` — the frame has no opaque points, nothing to draw.
    pub fn cropped(mut self, crop: Crop) -> Option<RectPaint> {
        if crop.is_empty() {
            return None;
        }
        if crop == Crop::FULL {
            return Some(self);
        }
        let mirrored = |range: [f32; 2]| [1.0 - range[1], 1.0 - range[0]];
        let across = [crop.from[0], crop.to[0]];
        let down = [crop.from[1], crop.to[1]];
        let across = if self.flip_x {
            mirrored(across)
        } else {
            across
        };
        let (x, y) = match self.rotation_quarters % 4 {
            0 => (across, down),
            1 => (mirrored(down), across),
            2 => (mirrored(across), mirrored(down)),
            _ => (down, mirrored(across)),
        };
        let [width, height] = self.size;
        self.position = [
            self.position[0] + x[0] * width,
            self.position[1] + y[0] * height,
        ];
        self.size = [(x[1] - x[0]) * width, (y[1] - y[0]) * height];
        self.lean_cut = [1.0 - y[1], y[0]];
        Some(self)
    }
}

/// «Картинки» → «Кадры»: the world's own frame is picked by `motion`'s clock (steps taken, frozen
/// exactly when the world stops stepping — paused, or on the outcome screen; outside a partiya in
/// the editor, the editor's own clock); «Исполнение игры»:
/// rendering never changes the world, this just reads it. Every object with `position`, `size`
/// and a `color` or `image` sorts into one list by «Порядок рисования» (`scene::draw_order`) — a
/// color fill and an image fill mixed in the same order — «Картинки» → «Атлас и отрисовка»: a
/// color fill is the atlas's white pixel, an image fill samples its current frame, so the two
/// interleave exactly as if both were images. «Слои глубины», требования 4, 10–15: каждый рисунок
/// сдвинут на сдвиг слоя объекта, у `repeat_x` на его месте в порядке рисования идут и копии.
pub fn compose_world_paints(
    world: &World,
    scene: &SceneConfig,
    ids: impl Iterator<Item = u32>,
    motion: &Motion,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    layers: &LayerView,
) -> Vec<RectPaint> {
    let three_d = world.three_d();
    // «Трёхмерная сцена», требование 19: фигуры рисует свой проход, плоскими прямоугольниками на земле
    // остаются только объекты без фигуры. «Ветер и частицы» → «Источник»: источник без картинки и цвета
    // тоже стоит в порядке рисования — после него рисуются его частицы.
    let mut ordered: Vec<u32> = ids
        .filter(|&id| {
            world.vec2(id, property::POSITION).is_some()
                && world.vec2(id, property::SIZE).is_some()
                && (object_fill(world, id).is_some()
                    || (!three_d
                        && (Settings::read(world, id).any_runs()
                            || carries_clouds(world, id)
                            || motion.fires().is_burning(id, world.generation(id)))))
                && !(three_d && world.shape(id, property::SHAPE).is_some())
        })
        .collect();
    ordered.sort_by(|&a, &b| scene::draw_order(world, scene, a, b));
    let camera_middle = scene.width as f64 / 2.0 + layers.shift[0];
    let window = [
        camera_middle - layers.window_cells / 2.0,
        camera_middle + layers.window_cells / 2.0,
    ];

    let particles = motion.particles();
    let clouds = motion.clouds();
    let fires = motion.fires();
    let to_paint = |sprite: &Sprite| particle_paint(sprite, layers);
    let to_cloud_paint =
        |sprite: &CloudSprite| cloud_paint(sprite, images, atlas_rects, layers, window);
    // «Облака»: облака уходящего неба лежат рядом с частицами ушедших источников; облака — под ними.
    let mut orphans: Vec<(i32, RectPaint)> = clouds
        .orphan_sprites()
        .filter_map(|(layer, sprite)| Some((layer, to_cloud_paint(&sprite)?)))
        .chain(
            particles
                .orphan_sprites()
                .map(|(layer, sprite)| (layer, to_paint(&sprite))),
        )
        .collect();
    orphans.sort_by_key(|(layer, _)| *layer);
    let mut orphans = orphans.into_iter().peekable();

    let mut paints = Vec::with_capacity(ordered.len());
    for id in ordered {
        // «Источник», требование 15: частицы ушедшего источника лежат после всех объектов своего слоя.
        let layer = world.layer(id, property::LAYER).unwrap_or(0);
        while let Some((_, paint)) = orphans.next_if(|(orphan_layer, _)| *orphan_layer < layer) {
            paints.push(paint);
        }
        if let Some(fill) = object_fill(world, id) {
            let p = world.vec2(id, property::POSITION).expect("filtered above");
            let s = world.vec2(id, property::SIZE).expect("filtered above");
            let FillPaint {
                color,
                mut atlas_rect,
                mut crop,
                smooth,
                glow,
            } = fill_paint(&fill, motion.clock_steps(), images, atlas_rects);
            let generation = world.generation(id);
            // «Кадры качающегося объекта», требования 20–22: объект с `sway` считает кадры по
            // своим часам, а не по общим.
            if let Fill::Image { image, .. } = fill
                && images[image].animated
                && let Some(clock) = motion.frame_clock(id, generation)
            {
                let decl = &images[image];
                let frame = swaying_frame(id, clock, decl.frames, decl.frame_seconds);
                let place = frame_atlas_rect_at(image, frame, images, atlas_rects);
                (atlas_rect, crop) = (place.rect, place.crop);
            }
            // «Картинки», требование 23: `frame_by` overrides the time-driven frame `fill_paint`
            // already picked — the object's own property decides instead.
            if let Fill::Image { image, .. } = fill
                && let Some(frame_by) = images[image].frame_by
            {
                let frame = frame_by_index(world, id, frame_by, images[image].frames);
                let place = frame_atlas_rect_at(image, frame, images, atlas_rects);
                (atlas_rect, crop) = (place.rect, place.crop);
            }
            let image = match fill {
                Fill::Image { image, .. } => Some(image),
                Fill::Color(_) => None,
            };
            let drawn = drawn_rect(world, id, p, s, image, images);
            let turn = match world.rotation(id, property::ROTATION) {
                Some(rotation) if three_d => {
                    let (sin, cos) = rotation.sin_cos();
                    Turn {
                        pivot: [(p[0] + s[0] / 2.0) as f32, (p[1] + s[1] / 2.0) as f32],
                        sin: sin as f32,
                        cos: cos as f32,
                    }
                }
                _ => Turn::NONE,
            };
            let paint = RectPaint {
                position: drawn.position,
                size: drawn.size,
                color,
                atlas_rect,
                rotation_quarters: drawn.rotation_quarters,
                smooth,
                flip_x: drawn.flip_x,
                turn,
                object: Some(id),
                glow,
                lean: motion.lean(id, generation) as f32,
                lean_cut: [0.0, 0.0],
                angle: 0.0,
                fire: None,
            };
            if let Some(paint) = paint.cropped(crop) {
                paints.extend(layered_paints(world, id, paint, s[0], layers, window));
            }
        }
        // «Огонь», требования 17, 20: ореол, пламя и угли — сразу после объекта, до его дыма и искр.
        if let Some(drawing) = fires.drawing(id, world.generation(id)) {
            let shift = layers.displacement(scene::parallax(world, id));
            paints.extend(fire_paints(&drawing, shift, window).into_iter().flatten());
        }
        // «Облака», требование 22: облака неба — сразу после него и всех его копий, от дальних к ближним.
        paints.extend(
            clouds
                .live_sprites(id, world.generation(id))
                .filter_map(|sprite| to_cloud_paint(&sprite)),
        );
        // «Источник», требование 15: частицы живого источника — сразу после него, от старших к младшим.
        for sprite in particles.live_sprites(id, world.generation(id)) {
            paints.push(to_paint(&sprite));
        }
    }
    paints.extend(orphans.map(|(_, paint)| paint));
    paints
}

/// «Облака», требование 22: прямоугольник облака — его середина со сдвигом слоя глубины по `parallax`
/// облака, первый кадр картинки с её `smooth` и свечением, отражённый, как выпало облаку. `None`,
/// если облако целиком вне окна (`window` — его края в клетках сцены; пустое окно ничего не отсеивает).
fn cloud_paint(
    sprite: &CloudSprite,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    layers: &LayerView,
    window: [f64; 2],
) -> Option<RectPaint> {
    let decl = images.get(sprite.image)?;
    let shift = layers.displacement(sprite.parallax);
    let middle = [sprite.center[0] + shift[0], sprite.center[1] + shift[1]];
    let half = [sprite.size[0] / 2.0, sprite.size[1] / 2.0];
    if window[1] > window[0]
        && (middle[0] + half[0] <= window[0] || middle[0] - half[0] >= window[1])
    {
        return None;
    }
    Some(RectPaint {
        flip_x: sprite.mirrored,
        ..RectPaint::flat(
            [(middle[0] - half[0]) as f32, (middle[1] - half[1]) as f32],
            sprite.size.map(|side| side as f32),
            [1.0, 1.0, 1.0, sprite.opacity as f32],
            frame_atlas_rect_at(sprite.image, 0, images, atlas_rects).rect,
            decl.smooth,
            decl.glow,
        )
    })
}

/// «Облака»: объект плоской сцены с `repeat_x` и хоть одним из свойств облаков — небо; в трёхмерной
/// сцене неба нет.
fn carries_clouds(world: &World, id: u32) -> bool {
    !world.three_d()
        && world.flag(id, property::REPEAT_X)
        && (world.has(id, property::CLOUDS) || world.has(id, property::CLOUD_IMAGES))
}

/// «Облака», требования 3, 20: небеса мира — объекты с `position`, `size`, `repeat_x` и свойствами
/// облаков, со слоем, `parallax`, `clouds` и списком картинок.
pub fn cloud_skies(world: &World) -> impl Iterator<Item = Sky<'_>> + '_ {
    let slots = if world.three_d() {
        0
    } else {
        world.slot_count() as u32
    };
    (0..slots).filter_map(move |id| {
        if !world.is_alive(id) || !carries_clouds(world, id) {
            return None;
        }
        let rect = world
            .vec2(id, property::POSITION)
            .zip(world.vec2(id, property::SIZE))?;
        let settings = CloudSettings::read(world, id);
        Some(Sky {
            id,
            generation: world.generation(id),
            rect,
            layer: world.layer(id, property::LAYER).unwrap_or(0),
            parallax: scene::parallax(world, id),
            clouds: settings.clouds,
            images: settings.images,
        })
    })
}

/// «Облака», требование 7: основной размер картинки облака в клетках — её `size`, без него точки первого
/// кадра, делённые на `cell_pixels`; `None` у видео и там, где нет ни `size`, ни `cell_pixels`. `images`
/// и `decls` идут в одном порядке.
pub fn cloud_base_sizes(
    images: &[AtlasImage],
    decls: &[ImageDecl],
    cell_pixels: Option<f64>,
) -> Vec<Option<Vec2>> {
    images
        .iter()
        .zip(decls)
        .map(|(image, decl)| {
            if decl.video {
                return None;
            }
            decl.size.or_else(|| {
                let (width, height) = frame_size(decl, image.width, image.height);
                let points = cell_pixels?;
                Some([f64::from(width) / points, f64::from(height) / points])
            })
        })
        .collect()
}

/// Чем объект заливает свой прямоугольник: картинкой с `opacity` или цветом; `None` — ничем.
fn object_fill(world: &World, id: u32) -> Option<Fill> {
    match world.image(id, property::IMAGE) {
        Some(image) => {
            // «Картинки»: `opacity` is checked to be within 0..=1 at load time, but a
            // rule can still push it out of range at runtime (`["add", "opacity", 5]`) —
            // clamped here rather than re-validated, since drawing never rejects data.
            let opacity = world
                .number_like(id, property::OPACITY)
                .unwrap_or(1.0)
                .clamp(0.0, 1.0) as f32;
            Some(Fill::Image { image, opacity })
        }
        None => world.color(id, property::COLOR).map(Fill::Color),
    }
}

/// «Огонь», требования 14, 17, 20–21: ореол — квадрат вокруг середины пламени, тающее пятно цвета огня, —
/// пламя — прямоугольник на нижнем крае огня с наклоном верха — и угли — прямоугольник кучи на том же
/// крае. Ореол и пламя светятся, угли закрывают. Все сдвинуты на `shift` слоя глубины; каждый, что
/// целиком вне окна `window` (его края в клетках сцены; пустое окно ничего не отсеивает) или не виден
/// (ореол без яркости, пламя и угли без размера), пропущен. Ореол идёт первым, угли последними.
fn fire_paints(drawing: &FireDrawing, shift: Vec2, window: [f64; 2]) -> [Option<RectPaint>; 3] {
    [
        drawing
            .blaze
            .and_then(|blaze| halo_paint(&blaze.halo, shift, window)),
        drawing
            .blaze
            .and_then(|blaze| flame_paint(&blaze.flame, shift, window)),
        drawing
            .coals
            .and_then(|coals| coals_paint(&coals, shift, window)),
    ]
}

fn fire_in_window(window: [f64; 2], middle: f64, half: f64) -> bool {
    window[1] <= window[0] || (middle + half > window[0] && middle - half < window[1])
}

fn halo_paint(halo: &Halo, shift: Vec2, window: [f64; 2]) -> Option<RectPaint> {
    let half = halo.diameter / 2.0;
    (halo.brightness > 0.0 && fire_in_window(window, halo.center[0] + shift[0], half)).then(|| {
        RectPaint::flat(
            [
                (halo.center[0] + shift[0] - half) as f32,
                (halo.center[1] + shift[1] - half) as f32,
            ],
            [halo.diameter as f32; 2],
            [
                halo.color[0],
                halo.color[1],
                halo.color[2],
                halo.brightness as f32,
            ],
            HALO_RECT,
            true,
            true,
        )
    })
}

fn flame_paint(flame: &Flame, shift: Vec2, window: [f64; 2]) -> Option<RectPaint> {
    let [width, height] = flame.size;
    let reach = width / 2.0 + flame.lean.abs();
    (width > 0.0
        && height > 0.0
        && fire_in_window(window, flame.position[0] + width / 2.0 + shift[0], reach))
    .then(|| RectPaint {
        lean: flame.lean as f32,
        fire: Some((
            FireKind::Flame,
            [
                flame.strength as f32,
                flame.seed,
                flame.scroll_whole,
                flame.scroll_fraction,
            ],
        )),
        ..RectPaint::flat(
            [
                (flame.position[0] + shift[0]) as f32,
                (flame.position[1] + shift[1]) as f32,
            ],
            [width as f32, height as f32],
            [flame.color[0], flame.color[1], flame.color[2], 1.0],
            WHITE_PIXEL,
            false,
            true,
        )
    })
}

fn coals_paint(coals: &Coals, shift: Vec2, window: [f64; 2]) -> Option<RectPaint> {
    let [width, height] = coals.size;
    (width > 0.0
        && height > 0.0
        && fire_in_window(
            window,
            coals.position[0] + width / 2.0 + shift[0],
            width / 2.0,
        ))
    .then(|| RectPaint {
        fire: Some((
            FireKind::Coals,
            [
                coals.heat as f32,
                coals.seed,
                coals.scroll_whole,
                coals.scroll_fraction,
            ],
        )),
        ..RectPaint::flat(
            [
                (coals.position[0] + shift[0]) as f32,
                (coals.position[1] + shift[1]) as f32,
            ],
            [width as f32, height as f32],
            [coals.color[0], coals.color[1], coals.color[2], 1.0],
            WHITE_PIXEL,
            false,
            false,
        )
    })
}

/// «Огонь», требование 19: объекты плоской сцены с записанным прямоугольником — с тем, что у них записано
/// про огонь. Объект без огня тоже отдаётся: огонь, у которого `fire` снят, гаснет сам, а у удалённого
/// объекта или объекта без прямоугольника пропадает сразу. В трёхмерной сцене огня нет.
pub fn fire_objects(world: &World) -> impl Iterator<Item = FireObject> + '_ {
    let slots = if world.three_d() {
        0
    } else {
        world.slot_count() as u32
    };
    (0..slots).filter_map(move |id| {
        if !world.is_alive(id) {
            return None;
        }
        let rect = world
            .vec2(id, property::POSITION)
            .zip(world.vec2(id, property::SIZE))?;
        Some(FireObject {
            id,
            generation: world.generation(id),
            rect,
            settings: FireSettings::read(world, id),
        })
    })
}

/// «Ветер и частицы» → «Частица»: прямоугольник частицы — её середина со сдвигом слоя
/// глубины источника, ширина рисунка и высота по пропорциям кадра картинки, поворот вокруг середины.
fn particle_paint(sprite: &Sprite, layers: &LayerView) -> RectPaint {
    let atlas_rect = shape_frame_rect(sprite.shape, sprite.frame);
    let width = sprite.width as f32;
    let height = width * atlas_rect.h as f32 / atlas_rect.w.max(1) as f32;
    let shift = layers.displacement(sprite.parallax);
    let middle = [
        (sprite.center[0] + shift[0]) as f32,
        (sprite.center[1] + shift[1]) as f32,
    ];
    RectPaint {
        angle: sprite.angle as f32,
        flip_x: sprite.flip_x,
        ..RectPaint::flat(
            [middle[0] - width / 2.0, middle[1] - height / 2.0],
            [width, height],
            [
                sprite.color[0],
                sprite.color[1],
                sprite.color[2],
                sprite.opacity as f32,
            ],
            atlas_rect,
            true,
            matches!(sprite.shape, ParticleShape::Spark | ParticleShape::Fluff),
        )
    }
}

/// «Ветер и частицы» → «На экране»: прямоугольник частицы экрана в точках `screens.json` — клетки
/// частицы, умноженные на клетку экрана `cell_pixels`; слоёв глубины на экране нет.
pub fn screen_particle_paint(sprite: &Sprite, cell_pixels: f64) -> RectPaint {
    let cell = cell_pixels as f32;
    let paint = particle_paint(sprite, &LayerView::default());
    RectPaint {
        position: paint.position.map(|axis| axis * cell),
        size: paint.size.map(|side| side * cell),
        ..paint
    }
}

/// «Ветер и частицы» → «На экране», требование 10: частицы панелей экрана с номером той части раскладки
/// `parts`, после которой их рисовать, — сразу после панели, до следующего элемента списка. Частицы
/// панели с `show_on_hover`, пока не горит её место `lit`, не рисуются, как и сама панель.
pub fn screen_particle_paints<'a>(
    parts: &'a [Part<'a>],
    lit: &'a Lit,
    particles: &'a Particles,
    cell_pixels: f64,
) -> impl Iterator<Item = (usize, RectPaint)> + 'a {
    parts
        .iter()
        .enumerate()
        .filter_map(move |(index, part)| {
            let Part::Element(placed) = part else {
                return None;
            };
            (placed.element.particles().is_some() && placed.element.visible_over(lit))
                .then_some((index, placed.key.element))
        })
        .flat_map(move |(index, element)| {
            particles
                .live_sprites(element as u32, 0)
                .map(move |sprite| (index, screen_particle_paint(&sprite, cell_pixels)))
        })
}

/// «Ветер и частицы» → «На экране»: панели активного экрана со свойствами частиц, у которых идёт хоть
/// один эффект, — источники экрана. Номер элемента — номер источника; прямоугольник панели из точек
/// `screens.json` переводится в клетки экрана делением на `cell_pixels`. Листья рвутся из
/// непрозрачных точек первого кадра картинки панели, у панели с цветом — из любой точки. Слоя глубины
/// на экране нет, и источник стоит на месте.
pub fn screen_emitters<'a>(
    parts: &'a [Part<'a>],
    cell_pixels: f64,
) -> impl Iterator<Item = Emitter> + 'a {
    parts.iter().filter_map(move |part| {
        let Part::Element(placed) = part else {
            return None;
        };
        let Element::Panel {
            fill,
            particles: Some(settings),
            ..
        } = placed.element
        else {
            return None;
        };
        if !settings.any_runs() {
            return None;
        }
        let [x, y, width, height] = placed.rect.map(f64::from);
        let rect = (
            [x / cell_pixels, y / cell_pixels],
            [width / cell_pixels, height / cell_pixels],
        );
        let picture = match fill {
            PanelFill::Fixed(Fill::Image { image, .. }) if settings.leaf_fall > 0.0 => {
                Some(Picture {
                    image: *image,
                    area: rect.1[0] * rect.1[1],
                    origin: rect.0,
                    across: [rect.1[0], 0.0],
                    down: [0.0, rect.1[1]],
                })
            }
            _ => None,
        };
        Some(Emitter {
            id: placed.key.element as u32,
            generation: 0,
            rect: Some(rect),
            layer: 0,
            parallax: 1.0,
            settings: *settings,
            picture,
        })
    })
}

/// «Ветер и частицы» → «Частицы»: объекты плоской сцены, у которых идёт хоть один эффект, — с
/// настройками, записанным прямоугольником, слоем, `parallax` и, для листопада, местом первого кадра
/// картинки; в трёхмерной сцене их нет.
pub fn particle_emitters<'a>(
    world: &'a World,
    images: &'a [ImageDecl],
) -> impl Iterator<Item = Emitter> + 'a {
    let slots = if world.three_d() {
        0
    } else {
        world.slot_count() as u32
    };
    (0..slots).filter_map(move |id| {
        let settings = Settings::read(world, id);
        if !settings.any_runs() {
            return None;
        }
        let rect = world
            .vec2(id, property::POSITION)
            .zip(world.vec2(id, property::SIZE));
        Some(Emitter {
            id,
            generation: world.generation(id),
            rect,
            layer: world.layer(id, property::LAYER).unwrap_or(0),
            parallax: scene::parallax(world, id),
            settings,
            picture: rect
                .filter(|_| settings.leaf_fall > 0.0)
                .and_then(|(position, size)| leaf_picture(world, id, position, size, images)),
        })
    })
}

/// «Листопад»: где нарисован первый кадр картинки объекта `id` — с учётом `size`, `anchor`, `offset`,
/// `flip_x` и поворота; `None` у заливки цветом. Качание объекта не учитывается.
fn leaf_picture(
    world: &World,
    id: u32,
    position: Vec2,
    size: Vec2,
    images: &[ImageDecl],
) -> Option<Picture> {
    let image = world.image(id, property::IMAGE)?;
    let drawn = drawn_rect(world, id, position, size, Some(image), images);
    let [width, height] = if drawn.rotation_quarters % 2 == 1 {
        [drawn.size[1], drawn.size[0]]
    } else {
        drawn.size
    };
    let middle = [
        drawn.position[0] + drawn.size[0] / 2.0,
        drawn.position[1] + drawn.size[1] / 2.0,
    ];
    let across = rotate_quarter(
        [if drawn.flip_x { -width } else { width }, 0.0],
        drawn.rotation_quarters,
    );
    let down = rotate_quarter([0.0, height], drawn.rotation_quarters);
    Some(Picture {
        image,
        area: f64::from(width) * f64::from(height),
        origin: [0, 1].map(|axis| f64::from(middle[axis] - across[axis] / 2.0 - down[axis] / 2.0)),
        across: across.map(f64::from),
        down: down.map(f64::from),
    })
}

/// Нарисованный прямоугольник объекта и то, как он повёрнут и отражён, — для рисования и для
/// высоты рисунка качающегося объекта.
struct DrawnRect {
    position: [f32; 2],
    size: [f32; 2],
    rotation_quarters: u8,
    flip_x: bool,
}

/// «Картинки» → «Картинка своего размера», требования 8–10: own-size placement (and, with a nonzero
/// rotation, требование 9's rigid rotation around the object's own middle) replaces the object's
/// own rectangle `p`/`s` only for drawing — every filter/sort in `compose_world_paints` runs
/// against `p`/`s` unchanged. «Картинки», требование 24: заливка цветом (`image` — `None`) поворот
/// не видит; требование 12: и отражение тоже.
fn drawn_rect(
    world: &World,
    id: u32,
    p: Vec2,
    s: Vec2,
    image: Option<ImageId>,
    images: &[ImageDecl],
) -> DrawnRect {
    let rotation_quarters = if image.is_some() && !world.three_d() {
        world
            .rotation(id, property::ROTATION)
            .map_or(0, |r| r.quarters())
    } else {
        0
    };
    let flip_x = image.is_some() && world.flag(id, property::FLIP_X);
    let own =
        image.and_then(|image| own_size_rect(&images[image], p, s, rotation_quarters, flip_x));
    let (position, size) = own.unwrap_or(([p[0] as f32, p[1] as f32], [s[0] as f32, s[1] as f32]));
    DrawnRect {
        position,
        size,
        rotation_quarters,
        flip_x,
    }
}

/// «Качание», требования 9–11: объекты плоской сцены с `sway`, которые рисуются, — с серединой
/// нижнего края записанного прямоугольника и высотой нарисованного рисунка. `sway` меньше нуля
/// считается нулём; объект с нулём тоже отдаётся — `Motion` доведёт его наклон до нуля пружиной.
pub fn sway_objects<'a>(
    world: &'a World,
    images: &'a [ImageDecl],
) -> impl Iterator<Item = SwayObject> + 'a {
    let slots = if world.three_d() {
        0
    } else {
        world.slot_count() as u32
    };
    (0..slots).filter_map(move |id| {
        let sway = world.number_like(id, property::SWAY)?.max(0.0);
        let p = world.vec2(id, property::POSITION)?;
        let s = world.vec2(id, property::SIZE)?;
        let image = world.image(id, property::IMAGE);
        if image.is_none() && world.color(id, property::COLOR).is_none() {
            return None;
        }
        let drawn = drawn_rect(world, id, p, s, image, images);
        Some(SwayObject {
            id,
            generation: world.generation(id),
            image,
            sway,
            x: p[0] + s[0] / 2.0,
            height: f64::from(drawn.size[1]),
            parallax: scene::parallax(world, id),
        })
    })
}

/// «Слои глубины», требования 4, 10–14: рисунок объекта сдвинут на сдвиг слоя; у `repeat_x` к нему
/// добавлены копии через `size.x` объекта — каждая, чей нарисованный прямоугольник хоть частью
/// попадает в окно по ширине (`window` — его края в клетках сцены); верх качающегося рисунка уходит
/// вбок на наклон, поэтому окно для отсева шире на него в обе стороны. Копии идут слева направо, сам
/// объект — на своём месте среди них, а вне окна — первым.
fn layered_paints(
    world: &World,
    id: u32,
    mut paint: RectPaint,
    size_x: f64,
    layers: &LayerView,
    window: [f64; 2],
) -> impl Iterator<Item = RectPaint> {
    let shift = layers.displacement(scene::parallax(world, id));
    paint.position[0] += shift[0] as f32;
    paint.position[1] += shift[1] as f32;
    let repeats = size_x > 0.0 && window[1] > window[0] && world.flag(id, property::REPEAT_X);
    let (first, last) = if repeats {
        let (left, width) = (paint.position[0] as f64, paint.size[0] as f64);
        let lean = f64::from(paint.lean.abs());
        (
            ((window[0] - lean - left - width) / size_x).floor() as i64 + 1,
            ((window[1] + lean - left) / size_x).ceil() as i64 - 1,
        )
    } else {
        (0, -1)
    };
    let own_is_outside = !(first..=last).contains(&0);
    own_is_outside
        .then_some(0)
        .into_iter()
        .chain(first..=last)
        .map(move |copy| {
            let mut painted = paint;
            painted.position[0] += (copy as f64 * size_x) as f32;
            painted
        })
}

/// «Картинки» → «Картинка своего размера», требование 9: rotates `v` by `quarters` (0–3)
/// clockwise, in scene cells (`y` down) — the same direction «Картинки», требование 24 rotates a
/// frame's sampled corners in.
fn rotate_quarter(v: [f32; 2], quarters: u8) -> [f32; 2] {
    match quarters % 4 {
        0 => v,
        1 => [-v[1], v[0]],
        2 => [-v[0], -v[1]],
        _ => [v[1], -v[0]],
    }
}

/// «Картинки» → «Картинка своего размера», требования 6, 8–9: `decl.size`'s own drawn rectangle —
/// `None` without one (требование 7: the object's own rectangle draws unchanged). `anchor`'s own
/// point on the image's rectangle coincides with the same point on the object's rectangle,
/// shifted by `offset` (требование 8); a nonzero `rotation_quarters` then rotates that whole
/// rectangle, as a rigid body, around the object's own middle (требование 9) — width/height swap
/// on an odd quarter turn, since only a swap keeps an axis-aligned rectangle axis-aligned after a
/// quarter turn around a point other than its own center. «Картинки» → «Отражение», требование 8:
/// `flip_x` mirrors left and right before any of that — the anchor's own left/right point swaps
/// (`Anchor::flip_x`) and `offset.x` negates — so the same math places the mirrored rectangle, and
/// требование 9's rotation then turns that already-mirrored rectangle exactly as it would any
/// other.
fn own_size_rect(
    decl: &ImageDecl,
    obj_position: Vec2,
    obj_size: Vec2,
    rotation_quarters: u8,
    flip_x: bool,
) -> Option<([f32; 2], [f32; 2])> {
    let size = decl.size?;
    let obj_pos = [obj_position[0] as f32, obj_position[1] as f32];
    let obj_size = [obj_size[0] as f32, obj_size[1] as f32];
    let img_size = [size[0] as f32, size[1] as f32];
    let mut offset = [decl.offset[0] as f32, decl.offset[1] as f32];
    let anchor = if flip_x {
        offset[0] = -offset[0];
        decl.anchor.flip_x()
    } else {
        decl.anchor
    };

    let anchor_point = anchor.point_on(obj_pos, obj_size);
    let target = [anchor_point[0] + offset[0], anchor_point[1] + offset[1]];
    let own_anchor = anchor.point_on([0.0, 0.0], img_size);
    let top_left = [target[0] - own_anchor[0], target[1] - own_anchor[1]];

    if rotation_quarters == 0 {
        return Some((top_left, img_size));
    }
    let pivot = [
        obj_pos[0] + obj_size[0] / 2.0,
        obj_pos[1] + obj_size[1] / 2.0,
    ];
    let center = [
        top_left[0] + img_size[0] / 2.0,
        top_left[1] + img_size[1] / 2.0,
    ];
    let rotated = rotate_quarter(
        [center[0] - pivot[0], center[1] - pivot[1]],
        rotation_quarters,
    );
    let new_center = [pivot[0] + rotated[0], pivot[1] + rotated[1]];
    let new_size = if rotation_quarters % 2 == 1 {
        [img_size[1], img_size[0]]
    } else {
        img_size
    };
    let new_top_left = [
        new_center[0] - new_size[0] / 2.0,
        new_center[1] - new_size[1] / 2.0,
    ];
    Some((new_top_left, new_size))
}

/// «Мир на экране» → «Земля», требования 17–22: one rect per scene cell at least partly inside
/// `visible` (`SceneConfig::visible_cell_range` — требование 20), layer by layer in `ground`'s own
/// list order (требование 18: every one of these ends up first in the caller's own draw list, so
/// every object — even one with a negative `layer` — always draws on top). `-1` (требование 16)
/// and any row/column `cells` doesn't reach (never happens once loaded — checked at load time)
/// both just draw nothing.
pub fn compose_ground_paints(
    ground: &[GroundLayer],
    visible: CellRange,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> Vec<RectPaint> {
    let cols = (visible.x1 - visible.x0) as usize;
    let rows = (visible.y1 - visible.y0) as usize;
    let mut out = Vec::with_capacity(cols * rows * ground.len());
    for layer in ground {
        for y in visible.y0..visible.y1 {
            let Some(row) = layer.cells.get(y as usize) else {
                continue;
            };
            for x in visible.x0..visible.x1 {
                let Some(&n) = row.get(x as usize) else {
                    continue;
                };
                if n < 0 {
                    continue;
                }
                out.push(RectPaint::flat(
                    [x as f32, y as f32],
                    [1.0, 1.0],
                    [1.0, 1.0, 1.0, 1.0],
                    frame_atlas_rect_at(layer.image, n as u32, images, atlas_rects).rect,
                    images[layer.image].smooth,
                    images[layer.image].glow,
                ));
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn test_scene() -> SceneConfig {
        SceneConfig {
            width: 100,
            height: 100,
            background: [0.0; 4],
            view_height: None,
            view_width: None,
            y_sort: false,
            camera: None,
            light: Default::default(),
            cell_pixels: None,
            player_camera: None,
        }
    }

    fn img(w: u32, h: u32) -> AtlasImage {
        AtlasImage {
            width: w,
            height: h,
            pixels: vec![7u8; (w * h * 4) as usize],
            grid: None,
        }
    }

    fn rect(atlas: &Atlas, index: usize) -> AtlasRect {
        atlas.rects[index]
            .whole()
            .expect("картинка лежит лентой целиком")
    }

    /// Every rectangle the atlas lays out for the images: whole strips and the pieces of frames
    /// packed on their own, empty frames left out.
    fn all_rects(atlas: &Atlas) -> Vec<AtlasRect> {
        atlas
            .rects
            .iter()
            .flat_map(|place| match place {
                ImagePlace::Whole(rect) => vec![*rect],
                ImagePlace::Frames(frames) => frames
                    .iter()
                    .filter(|frame| !frame.crop.is_empty())
                    .map(|frame| frame.rect)
                    .collect(),
            })
            .collect()
    }

    fn places(rects: &[AtlasRect]) -> Vec<ImagePlace> {
        rects.iter().copied().map(ImagePlace::Whole).collect()
    }

    fn overlap(a: AtlasRect, b: AtlasRect) -> bool {
        !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y)
    }

    fn sheet_pixels(atlas: &Atlas, images: &[AtlasImage], sheet: u32) -> Vec<u8> {
        let mut pixels = vec![0u8; atlas.sheet_bytes()];
        fill_sheet(atlas, images, sheet, &mut pixels);
        pixels
    }

    fn pixel_at(pixels: &[u8], x: u32, y: u32) -> &[u8] {
        let start = ((y * ATLAS_SIZE + x) * 4) as usize;
        &pixels[start..start + 4]
    }

    #[test]
    fn empty_input_still_places_the_white_pixel() {
        let atlas = pack(&[]).expect("пустой набор — не ошибка");
        assert!(atlas.rects.is_empty());
        assert_eq!(atlas.sheet_count, 1, "игра без картинок — один лист");
        let sheet = sheet_pixels(&atlas, &[], 0);
        assert_eq!(
            pixel_at(&sheet, WHITE_PIXEL.x, WHITE_PIXEL.y),
            &[255, 255, 255, 255]
        );
    }

    /// «Огонь»: ореол лежит на первом листе правее белой точки, листьев и дыма, не задевает их и
    /// картинки игры.
    #[test]
    fn the_halo_has_its_own_place_among_the_built_in_pictures() {
        let rects = [
            WHITE_PIXEL,
            SMOKE_RECT,
            SPARK_RECT,
            LEAF_RECT,
            WHITE_LEAF_RECT,
            HALO_RECT,
            FLUFF_RECT,
            BUTTERFLY_RECT,
        ];
        for (i, a) in rects.iter().enumerate() {
            for b in &rects[i + 1..] {
                assert!(!overlap(*a, *b), "{a:?} задевает {b:?}");
            }
        }
        let first = rect(&pack(&[img(4, 4)]).expect("умещается"), 0);
        for built_in in rects {
            assert!(!overlap(first, built_in), "{first:?} задевает {built_in:?}");
        }
        let sheet = sheet_pixels(&pack(&[]).unwrap(), &[], 0);
        let middle = pixel_at(
            &sheet,
            HALO_RECT.x + HALO_RECT.w / 2,
            HALO_RECT.y + HALO_RECT.h / 2,
        );
        assert!(middle[3] > 240, "{middle:?}");
    }

    #[test]
    fn the_fluff_and_the_butterfly_frames_are_drawn_into_their_places_in_the_atlas() {
        let sheet = sheet_pixels(&pack(&[]).unwrap(), &[], 0);
        let fluff = pixel_at(
            &sheet,
            FLUFF_RECT.x + FLUFF_RECT.w / 2,
            FLUFF_RECT.y + FLUFF_RECT.h / 2,
        );
        assert!(fluff[3] > 200, "ядро пушинки: {fluff:?}");
        let frame = BUTTERFLY_RECT.w / ParticleShape::Butterfly.frames();
        for index in 0..ParticleShape::Butterfly.frames() {
            let rect = shape_frame_rect(ParticleShape::Butterfly, index);
            assert_eq!(
                (rect.x, rect.w, rect.h),
                (BUTTERFLY_RECT.x + index * frame, frame, frame)
            );
            let body = pixel_at(&sheet, rect.x + rect.w / 2, rect.y + rect.h * 64 / 100);
            assert!(body[3] > 200, "тельце в кадре {index}: {body:?}");
        }
    }

    /// Один буфер на все листы: лист, заполненный поверх прежнего, не хранит его картинок — только
    /// свои.
    #[test]
    fn a_sheet_filled_over_a_reused_buffer_keeps_nothing_of_the_previous_sheet() {
        let images = vec![
            AtlasImage {
                width: 1200,
                height: 1100,
                pixels: [9u8, 9, 9, 255].repeat(1200 * 1100),
                grid: None,
            },
            AtlasImage {
                width: 10,
                height: 1100,
                pixels: [5u8, 5, 5, 255].repeat(10 * 1100),
                grid: None,
            },
            AtlasImage {
                width: 1200,
                height: 1100,
                pixels: [3u8, 3, 3, 255].repeat(1200 * 1100),
                grid: None,
            },
        ];
        let atlas = pack(&images).unwrap();
        let first = rect(&atlas, 0);
        let last = rect(&atlas, 2);
        assert_ne!(first.sheet, last.sheet, "{:?}", atlas.rects);

        let mut pixels = vec![0u8; atlas.sheet_bytes()];
        fill_sheet(&atlas, &images, first.sheet, &mut pixels);
        assert_eq!(pixel_at(&pixels, first.x, first.y), &[9, 9, 9, 255]);
        fill_sheet(&atlas, &images, last.sheet, &mut pixels);
        assert_eq!(pixel_at(&pixels, last.x, last.y), &[3, 3, 3, 255]);
        let foreign = pixels
            .as_chunks::<4>()
            .0
            .iter()
            .find(|px| **px != [0, 0, 0, 0] && **px != [3, 3, 3, 255]);
        assert_eq!(foreign, None, "на втором листе остались точки первого");
    }

    #[test]
    fn three_images_of_different_heights_fit_without_overlapping_and_with_a_one_pixel_gap() {
        let images = vec![img(10, 40), img(15, 5), img(8, 20)];
        let atlas = pack(&images).expect("три разных картинки должны уместиться");
        assert_eq!(atlas.rects.len(), 3);
        let pieces = all_rects(&atlas);
        let mut all = pieces.clone();
        all.push(WHITE_PIXEL);
        for i in 0..all.len() {
            for j in (i + 1)..all.len() {
                assert!(!overlap(all[i], all[j]), "{:?} vs {:?}", all[i], all[j]);
            }
        }
        // The one-pixel gap: every rect's left edge is either 0 or at least one pixel past
        // every other rect it shares a row with.
        for &r in &pieces {
            for &other in &all {
                if r == other || r.y != other.y {
                    continue;
                }
                if other.x < r.x {
                    assert!(r.x >= other.x + other.w + PADDING, "{r:?} vs {other:?}");
                }
            }
        }
    }

    /// Опаque points don't change under premultiplication (требование 6) — «unmodified» here
    /// means an opaque source pixel, not any pixel: a translucent one is scaled down, checked
    /// separately in `blit_multiplies_color_by_alpha_and_leaves_opaque_and_transparent_points`.
    #[test]
    fn blitted_pixels_land_at_their_own_rect_unmodified() {
        let images = vec![AtlasImage {
            width: 4,
            height: 3,
            pixels: [7u8, 7, 7, 255].repeat(4 * 3),
            grid: None,
        }];
        let atlas = pack(&images).unwrap();
        let rect = rect(&atlas, 0);
        let sheet = sheet_pixels(&atlas, &images, rect.sheet);
        for row in 0..rect.h {
            let start = (((rect.y + row) * ATLAS_SIZE + rect.x) * 4) as usize;
            let len = (rect.w * 4) as usize;
            assert!(
                sheet[start..start + len]
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .all(|px| *px == [7, 7, 7, 255])
            );
        }
    }

    #[test]
    fn an_image_wider_than_the_default_sheet_grows_the_atlas() {
        let images = vec![img(ATLAS_SIZE + 1, 10)];
        let atlas = pack(&images).expect("лист вырастает под картинку");
        assert_eq!(atlas.side, 2112);
        let rect = rect(&atlas, 0);
        let sheet = sheet_pixels(&atlas, &images, rect.sheet);
        let last = ((rect.y * atlas.side + rect.x + ATLAS_SIZE) * 4) as usize;
        assert_eq!(&sheet[last..last + 4], &[0, 0, 0, 7]);
    }

    #[test]
    fn an_image_taller_than_the_default_sheet_grows_the_atlas() {
        let images = vec![img(10, ATLAS_SIZE + 1)];
        let atlas = pack(&images).expect("лист вырастает под картинку");
        assert_eq!(atlas.side, 2112);
        assert_eq!(rect(&atlas, 0).h, ATLAS_SIZE + 1);
    }

    /// «Картинки» → «Атлас», требование 21: 17 картинок 2048×2048 нужны 17+ листов (белая точка
    /// на первом сдвигает даже первую картинку на второй) — больше предела `MAX_SHEETS`, ошибка
    /// называет и предел, и суммарно занятые точки.
    #[test]
    fn seventeen_full_sheet_images_exceed_the_sheet_limit() {
        let images: Vec<AtlasImage> = (0..17).map(|_| img(ATLAS_SIZE, ATLAS_SIZE)).collect();
        let err = pack(&images).expect_err("17 листов 2048×2048 — ошибка предела листов");
        assert!(err.contains(&MAX_SHEETS.to_string()), "{err}");
        assert!(err.contains(&ATLAS_SIZE.to_string()), "{err}");
    }

    /// «Крайние случаи»: «Две картинки 1200×1100 … каждая на своём листе, игра запускается» —
    /// раньше (одно полотно) это была ошибка нехватки полок; с листами каждая просто уходит на
    /// свой собственный лист.
    #[test]
    fn two_images_that_do_not_share_a_sheet_land_on_separate_sheets() {
        let images = vec![img(1200, 1100), img(1200, 1100)];
        let atlas = pack(&images).expect("каждая картинка получает свой лист");
        assert_ne!(
            rect(&atlas, 0).sheet,
            rect(&atlas, 1).sheet,
            "{:?}",
            atlas.rects
        );
        assert_eq!(atlas.sheet_count, 2);
    }

    /// «Крайние случаи»: «Одна картинка ровно 2048×2048: на первом листе ей мешает белая точка,
    /// она целиком ложится на второй лист.»
    #[test]
    fn one_full_sheet_image_lands_entirely_on_the_second_sheet() {
        let images = vec![img(ATLAS_SIZE, ATLAS_SIZE)];
        let atlas = pack(&images).expect("одна картинка ровно с лист — не ошибка");
        assert_eq!(rect(&atlas, 0).sheet, 1);
        assert_eq!(
            rect(&atlas, 0),
            AtlasRect {
                x: 0,
                y: 0,
                w: ATLAS_SIZE,
                h: ATLAS_SIZE,
                sheet: 1,
            }
        );
        assert_eq!(atlas.sheet_count, 2);
    }

    /// «Картинки» → «Атлас», требования 14, 16: картинки суммарно больше одного листа ложатся на
    /// два, ни одна не пересекает другую и край своего листа, у каждой свой номер листа.
    #[test]
    fn images_that_overflow_one_sheet_spread_across_two_without_crossing_edges() {
        let images: Vec<AtlasImage> = (0..4).map(|_| img(1100, 1100)).collect();
        let atlas = pack(&images).expect("должно уместиться на нескольких листах");
        assert!(atlas.sheet_count >= 2, "{:?}", atlas.rects);
        let pieces = all_rects(&atlas);
        for r in &pieces {
            assert!(r.x + r.w <= ATLAS_SIZE && r.y + r.h <= ATLAS_SIZE, "{r:?}");
        }
        for i in 0..pieces.len() {
            for j in (i + 1)..pieces.len() {
                let a = pieces[i];
                let b = pieces[j];
                if a.sheet != b.sheet {
                    continue;
                }
                assert!(!overlap(a, b), "{a:?} vs {b:?}");
            }
        }
    }

    /// «Картинки» → «Сглаживание», требования 5–6: атлас хранит цвет, умноженный на прозрачность
    /// — `(200, 100, 50, 128)` → `(100, 50, 25, 128)`, непрозрачная точка не меняется, прозрачная
    /// становится `(0, 0, 0, 0)`.
    #[test]
    fn blit_multiplies_color_by_alpha_and_leaves_opaque_and_transparent_points() {
        let images = vec![AtlasImage {
            width: 3,
            height: 1,
            pixels: vec![
                200, 100, 50, 128, // полупрозрачная
                10, 20, 30, 255, // непрозрачная
                255, 255, 255, 0, // полностью прозрачная
            ],
            grid: None,
        }];
        let atlas = pack(&images).unwrap();
        let rect = rect(&atlas, 0);
        let sheet = sheet_pixels(&atlas, &images, rect.sheet);
        let px = |col: u32| pixel_at(&sheet, rect.x + col, rect.y);
        assert_eq!(px(0), [100, 50, 25, 128]);
        assert_eq!(px(1), [10, 20, 30, 255]);
        assert_eq!(px(2), [0, 0, 0, 0]);
    }

    /// «Стек и инфраструктура» → «Ловушка WebGL2»: 1 и число, кратное 6, поднимаются до
    /// ближайшего безопасного значения; всё остальное остаётся как есть.
    #[test]
    fn webgl2_safe_layer_count_avoids_one_and_multiples_of_six() {
        for (needed, expected) in [(1, 2), (6, 7), (12, 13), (2, 2)] {
            assert_eq!(webgl2_safe_layer_count(needed), expected, "needed={needed}");
        }
    }

    #[test]
    fn shaders_read_the_current_atlas_size() {
        for shader in [
            include_str!("../../shaders/rect.wgsl"),
            include_str!("../../shaders/scene3d.wgsl"),
        ] {
            assert!(shader.contains("textureDimensions(atlas_texture)"));
            assert!(!shader.contains("const ATLAS_SIZE"));
        }
    }

    /// `smooth` is a WGSL reserved word — naga rejects an instance field with that name, but only
    /// wasm32-side (`include_str!` is opaque to a native build), so this is checked on the source
    /// text instead, same as the atlas-size shader check above.
    #[test]
    fn rect_wgsl_does_not_declare_a_reserved_smooth_field() {
        let shader = include_str!("../../shaders/rect.wgsl");
        assert!(
            !shader.contains("smooth: f32"),
            "поле smooth — зарезервированное слово WGSL"
        );
        assert!(
            shader.contains("smooth_flag"),
            "должно называться smooth_flag"
        );
    }

    /// «Стек и инфраструктура» → «Ловушка WebGL2»: naga's GLSL writer refuses to sample one
    /// texture through two samplers (`ImageMultipleSamplers`) — the shader must bind at most one.
    #[test]
    fn rect_wgsl_binds_the_atlas_texture_to_at_most_one_sampler() {
        let shader = include_str!("../../shaders/rect.wgsl");
        let sampler_bindings = shader.matches(": sampler;").count();
        assert_eq!(sampler_bindings, 1, "{shader}");
    }

    /// «Картинки» → «Таблица картинок», `glow`: светящийся экземпляр отдаёт `(цвет, 0)` — смешивание
    /// `PREMULTIPLIED_ALPHA_BLENDING` прибавляет цвет к тому, что под ним; наклон гнёт вершины по дуге.
    #[test]
    fn rect_wgsl_adds_the_glowing_colour_and_bends_the_vertices() {
        let shader = include_str!("../../shaders/rect.wgsl");
        assert!(shader.contains("@location(10) glow_flag: f32"), "{shader}");
        assert!(
            shader.contains("@location(11) lean_angle: vec2<f32>"),
            "{shader}"
        );
        assert!(
            shader.contains("@location(12) lean_cut: vec2<f32>"),
            "{shader}"
        );
        assert!(shader.contains("painted.a * (1.0 - in.glow)"), "{shader}");
        assert!(
            shader.contains("instance.lean_angle.x * along * along"),
            "{shader}"
        );
    }

    /// «Картинки» → «Сглаживание», требование 5: `PREMULTIPLIED_ALPHA_BLENDING` (`render::gpu`)
    /// expects the fragment's whole output premultiplied, not just the atlas's own points — a
    /// color fill's own alpha (opacity, translucent panels) must be premultiplied too.
    #[test]
    fn rect_wgsl_premultiplies_the_instance_color_by_its_own_alpha() {
        let shader = include_str!("../../shaders/rect.wgsl");
        assert!(
            shader.contains("instance.color.rgb * instance.color.a"),
            "{shader}"
        );
    }

    #[test]
    fn wrong_pixel_buffer_length_is_rejected() {
        let broken = AtlasImage {
            width: 4,
            height: 4,
            pixels: vec![0u8; 10],
            grid: None,
        };
        assert!(pack(&[broken]).is_err());
    }

    #[test]
    fn rects_are_indexed_the_same_as_the_input_order_not_the_packing_order() {
        // Sorted tallest-first internally, but `rects[i]` must still answer for `images[i]`.
        let images = vec![img(5, 1), img(5, 100), img(5, 50)];
        let atlas = pack(&images).unwrap();
        assert_eq!(rect(&atlas, 0).h, 1);
        assert_eq!(rect(&atlas, 1).h, 100);
        assert_eq!(rect(&atlas, 2).h, 50);
    }

    use crate::core::input::{ButtonKey, MouseState};
    use crate::core::property::PropertyTable;
    use crate::core::screens::{Anchor, button_fill};

    fn motion_at(steps: u64) -> Motion {
        let mut motion = Motion::default();
        motion.tick(Some(steps), 0.0);
        motion
    }

    fn one_frame_image() -> ImageDecl {
        ImageDecl {
            name: "x".to_string(),
            path: "x.png".to_string(),
            frames: 1,
            frame_steps: 1,
            animated: false,
            columns: None,
            size: None,
            anchor: Anchor::Center,
            offset: [0.0, 0.0],
            frame_by: None,
            frame_by_name: None,
            smooth: false,
            glow: false,
            frame_seconds: 0.0,
            video: false,
            reverse: None,
            slice: None,
        }
    }

    /// Фаза 44: картинка над объектом в мире не листает кадры — ни по времени, ни по свойству.
    #[test]
    fn a_world_icon_always_shows_the_first_frame() {
        let strip = ImageDecl {
            frames: 3,
            animated: true,
            frame_steps: 1,
            smooth: true,
            ..one_frame_image()
        };
        let rect = AtlasRect {
            x: 4,
            y: 8,
            w: 30,
            h: 10,
            sheet: 0,
        };
        let later = fill_paint(
            &Fill::Image {
                image: 0,
                opacity: 1.0,
            },
            1.0,
            std::slice::from_ref(&strip),
            &[ImagePlace::Whole(rect)],
        );
        assert_eq!(
            later.atlas_rect.x,
            rect.x + 10,
            "картинка объекта листает кадры"
        );

        let paint = first_frame_paint(0, std::slice::from_ref(&strip), &[ImagePlace::Whole(rect)]);
        assert_eq!(paint.atlas_rect, AtlasRect { w: 10, ..rect });
        assert_eq!(paint.color, [1.0; 4]);
        assert!(paint.smooth);
    }

    /// «Ветер и частицы» → «Листопад»: у места видео в атласе своих точек нет — листья берут
    /// непрозрачные точки первого кадра, который разжала страница; без кадра листьев нет.
    #[test]
    fn a_video_mask_comes_from_the_pages_first_frame() {
        let video = ImageDecl {
            name: "grass".to_string(),
            path: "grass.mp4".to_string(),
            video: true,
            ..one_frame_image()
        };
        let place = AtlasImage::video_frame(2, 1);
        let frame = [0, 0, 0, 0, 10, 20, 30, 255];
        let with_frame = opaque_masks(
            std::slice::from_ref(&place),
            std::slice::from_ref(&video),
            &[("grass", &frame)],
        );
        assert_eq!(with_frame[0], OpaqueMask::of_first_frame(&frame, 2, 2, 1));
        let without_frame = opaque_masks(&[place], &[video], &[]);
        assert_eq!(without_frame[0], OpaqueMask::of_first_frame(&[], 2, 2, 1));
        assert_ne!(with_frame[0], without_frame[0]);
    }

    /// «Картинки»: план фазы 04 — «объект с color и объект с image попадают в один список
    /// отрисовки в порядке layer, у первого прямоугольник атласа — белая точка».
    #[test]
    fn color_and_image_objects_share_one_list_ordered_by_layer() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);

        let image_obj = world.create();
        world.set_vec2(image_obj, property::POSITION, [2.0, 2.0]);
        world.set_vec2(image_obj, property::SIZE, [3.0, 3.0]);
        world.set_image(image_obj, property::IMAGE, 0);
        world.set_layer(image_obj, property::LAYER, 1);

        let color_obj = world.create();
        world.set_vec2(color_obj, property::POSITION, [0.0, 0.0]);
        world.set_vec2(color_obj, property::SIZE, [1.0, 1.0]);
        world.set_color(color_obj, property::COLOR, [1.0, 0.0, 0.0, 1.0]);
        world.set_layer(color_obj, property::LAYER, 0);

        let images = vec![one_frame_image()];
        let atlas_rects = vec![AtlasRect {
            x: 10,
            y: 20,
            w: 30,
            h: 40,
            sheet: 0,
        }];

        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(paints.len(), 2, "{paints:?}");
        assert_eq!(paints[0].color, [1.0, 0.0, 0.0, 1.0]);
        assert_eq!(paints[0].atlas_rect, WHITE_PIXEL);
        assert_eq!(paints[1].atlas_rect, atlas_rects[0]);
        assert_eq!(paints[1].color, [1.0, 1.0, 1.0, 1.0]);
    }

    /// «Картинки» → «Сглаживание», требование 3: `smooth` доходит от описания картинки до списка
    /// рисования у объекта мира — заливка цветом никогда не сглажена, что бы ни стояло у самого
    /// объекта.
    #[test]
    fn smooth_reaches_the_draw_list_for_a_world_object_but_never_for_a_color_fill() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);

        let mut smooth_image = one_frame_image();
        smooth_image.smooth = true;
        let images = vec![smooth_image, one_frame_image()];
        let atlas_rects = vec![
            AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
            AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
        ];

        let smooth_obj = world.create();
        world.set_vec2(smooth_obj, property::POSITION, [0.0, 0.0]);
        world.set_vec2(smooth_obj, property::SIZE, [1.0, 1.0]);
        world.set_image(smooth_obj, property::IMAGE, 0);

        let crisp_obj = world.create();
        world.set_vec2(crisp_obj, property::POSITION, [0.0, 0.0]);
        world.set_vec2(crisp_obj, property::SIZE, [1.0, 1.0]);
        world.set_image(crisp_obj, property::IMAGE, 1);

        let color_obj = world.create();
        world.set_vec2(color_obj, property::POSITION, [0.0, 0.0]);
        world.set_vec2(color_obj, property::SIZE, [1.0, 1.0]);
        world.set_color(color_obj, property::COLOR, [1.0, 1.0, 1.0, 1.0]);

        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        let smooth: Vec<bool> = paints.iter().map(|p| p.smooth).collect();
        assert_eq!(smooth, vec![true, false, false], "{paints:?}");
    }

    /// «Картинки»: план фазы 04 — «opacity 0.5 умножает прозрачность, opacity 1 и его отсутствие
    /// дают одно и то же»; a rule can still push it out of range at runtime, clamped to 0..=1.
    #[test]
    fn opacity_multiplies_alpha_and_clamps_to_the_valid_range() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        let images = vec![one_frame_image()];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 8,
            h: 8,
            sheet: 0,
        }];

        let mut object = |opacity: Option<f64>| {
            let id = world.create();
            world.set_vec2(id, property::POSITION, [0.0, 0.0]);
            world.set_vec2(id, property::SIZE, [1.0, 1.0]);
            world.set_image(id, property::IMAGE, 0);
            if let Some(o) = opacity {
                world.set_number(id, property::OPACITY, o);
            }
            id
        };
        object(Some(0.5));
        object(Some(1.0));
        object(None);
        object(Some(5.0));
        object(Some(-1.0));

        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        let alpha: Vec<f32> = paints.iter().map(|p| p.color[3]).collect();
        assert_eq!(alpha, vec![0.5, 1.0, 1.0, 1.0, 0.0], "{alpha:?}");
    }

    /// «Картинки»: план фазы 04 — «кнопка без image_hover под курсором показывает image, с
    /// image_hover — его», доведённое до самого атласного прямоугольника.
    #[test]
    fn button_hover_without_its_own_image_keeps_showing_the_base_image() {
        let images = vec![one_frame_image()];
        let atlas_rects = vec![AtlasRect {
            x: 5,
            y: 5,
            w: 20,
            h: 20,
            sheet: 0,
        }];
        let base = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: None,
            ..Default::default()
        };

        let chosen = button_fill(&base, &base, &base, ButtonKey::plain(0), &mouse);
        let atlas_rect = fill_paint(chosen, 0.0, &images, &places(&atlas_rects)).atlas_rect;
        assert_eq!(atlas_rect, atlas_rects[0]);
    }

    #[test]
    fn button_hover_with_its_own_image_shows_that_image() {
        let images = vec![one_frame_image(), one_frame_image()];
        let atlas_rects = vec![
            AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
            AtlasRect {
                x: 50,
                y: 50,
                w: 10,
                h: 10,
                sheet: 0,
            },
        ];
        let base = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        let hover = Fill::Image {
            image: 1,
            opacity: 1.0,
        };
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: None,
            ..Default::default()
        };

        let chosen = button_fill(&base, &hover, &base, ButtonKey::plain(0), &mouse);
        let atlas_rect = fill_paint(chosen, 0.0, &images, &places(&atlas_rects)).atlas_rect;
        assert_eq!(atlas_rect, atlas_rects[1]);
    }

    /// «Картинки» → «Сглаживание», требование 3: панель или кнопка рисует картинку так же, как
    /// объект — `fill_paint` доносит `smooth` до самого результата; заливка цветом — всегда
    /// `false`.
    #[test]
    fn fill_paint_carries_the_images_own_smooth_but_never_for_a_color_fill() {
        let mut smooth_image = one_frame_image();
        smooth_image.smooth = true;
        let images = vec![smooth_image];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let image_fill = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        let smooth = fill_paint(&image_fill, 0.0, &images, &places(&atlas_rects)).smooth;
        assert!(smooth);
        let color_fill = Fill::Color([1.0, 0.0, 0.0, 1.0]);
        let smooth = fill_paint(&color_fill, 0.0, &images, &places(&atlas_rects)).smooth;
        assert!(!smooth);
    }

    /// «Картинки», требование 23: `frame_by` picks the frame from the object's own property,
    /// floored and clamped to the strip's first/last frame — the first frame when the object
    /// doesn't carry the property at all — ignoring `elapsed_steps` entirely.
    #[test]
    fn frame_by_overrides_the_time_driven_frame_with_the_objects_own_property() {
        let mut properties = PropertyTable::new();
        let hits = properties
            .declare_author("hits", crate::core::value::PropKind::Number)
            .unwrap();
        let mut world = World::new(&properties);

        let images = vec![ImageDecl {
            name: "strip".to_string(),
            path: "strip.png".to_string(),
            frames: 3,
            frame_steps: 1,
            animated: false,
            columns: None,
            size: None,
            anchor: Anchor::Center,
            offset: [0.0, 0.0],
            frame_by: Some(hits),
            frame_by_name: None,
            smooth: false,
            glow: false,
            frame_seconds: 0.0,
            video: false,
            reverse: None,
            slice: None,
        }];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 30,
            h: 10,
            sheet: 0,
        }];

        let no_hits = world.create();
        world.set_vec2(no_hits, property::POSITION, [0.0, 0.0]);
        world.set_vec2(no_hits, property::SIZE, [1.0, 1.0]);
        world.set_image(no_hits, property::IMAGE, 0);

        let mid = world.create();
        world.set_vec2(mid, property::POSITION, [0.0, 0.0]);
        world.set_vec2(mid, property::SIZE, [1.0, 1.0]);
        world.set_image(mid, property::IMAGE, 0);
        world.set_number(mid, hits, 1.7);

        let past_end = world.create();
        world.set_vec2(past_end, property::POSITION, [0.0, 0.0]);
        world.set_vec2(past_end, property::SIZE, [1.0, 1.0]);
        world.set_image(past_end, property::IMAGE, 0);
        world.set_number(past_end, hits, 50.0);

        // `elapsed_steps` is nonzero on purpose: frame_by must ignore it entirely.
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &motion_at(999),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(
            paints[0].atlas_rect,
            AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
            "нет свойства — первый кадр"
        );
        assert_eq!(
            paints[1].atlas_rect,
            AtlasRect {
                x: 10,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
            "1.7 округляется вниз до 1"
        );
        assert_eq!(
            paints[2].atlas_rect,
            AtlasRect {
                x: 20,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            },
            "за концом — последний кадр"
        );
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 13 — кадры сеткой
    // -----------------------------------------------------------------------------------------

    fn grid_image(frames: u32, columns: Option<u32>) -> ImageDecl {
        ImageDecl {
            name: "grid".to_string(),
            path: "grid.png".to_string(),
            frames,
            frame_steps: 1,
            animated: false,
            columns,
            size: None,
            anchor: Anchor::Center,
            offset: [0.0, 0.0],
            frame_by: None,
            frame_by_name: None,
            smooth: false,
            glow: false,
            frame_seconds: 0.0,
            video: false,
            reverse: None,
            slice: None,
        }
    }

    /// «Картинки», требования 1–2: `frames: 7, columns: 3` — три строки по три кадра, последняя
    /// неполная; кадр `n` лежит в строке `n / 3`, столбце `n % 3` — прямоугольник кадров 0, 2, 3,
    /// 6 (300×140 whole rect: 3 столбца по 100, три строки по ceil(7/3)=3, каждая 140/3 — но чтобы
    /// делить нацело, целое полотно 300×140 не подходит; берём 300×90, три строки по 30).
    #[test]
    fn grid_frame_rects_at_frames_0_2_3_6_for_seven_frames_three_columns() {
        let images = vec![grid_image(7, Some(3))];
        let whole = AtlasRect {
            x: 10,
            y: 20,
            w: 300,
            h: 90,
            sheet: 0,
        };
        let atlas_rects = vec![whole];
        let rect_of =
            |frame: u32| frame_atlas_rect_at(0, frame, &images, &places(&atlas_rects)).rect;
        assert_eq!(
            rect_of(0),
            AtlasRect {
                x: 10,
                y: 20,
                w: 100,
                h: 30,
                sheet: 0,
            }
        );
        assert_eq!(
            rect_of(2),
            AtlasRect {
                x: 210,
                y: 20,
                w: 100,
                h: 30,
                sheet: 0,
            },
            "строка 0, столбец 2"
        );
        assert_eq!(
            rect_of(3),
            AtlasRect {
                x: 10,
                y: 50,
                w: 100,
                h: 30,
                sheet: 0,
            },
            "строка 1, столбец 0"
        );
        assert_eq!(
            rect_of(6),
            AtlasRect {
                x: 10,
                y: 80,
                w: 100,
                h: 30,
                sheet: 0,
            },
            "последняя, неполная строка — столбец 0"
        );
    }

    /// «Картинки», требование 2: `columns` равно `frames` — одна строка, то же, что лента.
    #[test]
    fn columns_equal_to_frames_behaves_like_a_single_row() {
        let with_columns = vec![grid_image(4, Some(4))];
        let without_columns = vec![grid_image(4, None)];
        let whole = AtlasRect {
            x: 0,
            y: 0,
            w: 400,
            h: 50,
            sheet: 0,
        };
        let atlas_rects = vec![whole];
        for frame in 0..4 {
            assert_eq!(
                frame_atlas_rect_at(0, frame, &with_columns, &places(&atlas_rects)).rect,
                frame_atlas_rect_at(0, frame, &without_columns, &places(&atlas_rects)).rect,
                "кадр {frame}"
            );
        }
    }

    /// «Картинки», требование 4: `frame_time`/`frame_by` выбирают номер кадра как обычно; сетка
    /// меняет только то, где этот кадр лежит в файле.
    #[test]
    fn frame_time_picks_the_same_frame_number_whether_gridded_or_not() {
        let mut decl = grid_image(6, Some(3));
        decl.animated = true;
        decl.frame_steps = 10;
        let images = vec![decl];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 300,
            h: 20,
            sheet: 0,
        }];
        // 25 шагов / 10 на кадр = кадр 2 (строка 0, столбец 2).
        let rect = frame_atlas_rect(0, 25.0, &images, &places(&atlas_rects)).rect;
        assert_eq!(
            rect,
            AtlasRect {
                x: 200,
                y: 0,
                w: 100,
                h: 10,
                sheet: 0,
            }
        );
    }

    /// «Картинки», требование 5: `frames` без `frame_time` и без `frame_by` — набор кадров:
    /// объект показывает кадр 0 всегда, сколько бы шагов ни прошло.
    #[test]
    fn a_frame_set_without_frame_time_or_frame_by_always_shows_frame_zero() {
        let images = vec![grid_image(5, None)];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 50,
            h: 10,
            sheet: 0,
        }];
        for elapsed in [0.0, 1.0, 500.0] {
            assert_eq!(
                frame_atlas_rect(0, elapsed, &images, &places(&atlas_rects)).rect,
                AtlasRect {
                    x: 0,
                    y: 0,
                    w: 10,
                    h: 10,
                    sheet: 0,
                },
                "elapsed_steps = {elapsed}"
            );
        }
    }

    /// «Картинки», требование 23: at every `columns`/`frames` combination this test tries, no two
    /// frames' atlas rects overlap and each stays fully inside the whole strip's own rect — the
    /// slicing math never bleeds a neighboring frame's points into this one's.
    #[test]
    fn grid_frames_tile_the_whole_rect_exactly_with_no_overlap() {
        let whole = AtlasRect {
            x: 5,
            y: 7,
            w: 360,
            h: 240,
            sheet: 0,
        };
        for (frames, columns) in [(7, Some(3)), (12, Some(4)), (5, Some(1)), (9, None)] {
            let images = vec![grid_image(frames, columns)];
            let atlas_rects = vec![whole];
            let rects: Vec<AtlasRect> = (0..frames)
                .map(|f| frame_atlas_rect_at(0, f, &images, &places(&atlas_rects)).rect)
                .collect();
            for &r in &rects {
                assert!(
                    r.x >= whole.x
                        && r.y >= whole.y
                        && r.x + r.w <= whole.x + whole.w
                        && r.y + r.h <= whole.y + whole.h,
                    "{r:?} выходит за {whole:?} ({frames}, {columns:?})"
                );
            }
            for i in 0..rects.len() {
                for j in (i + 1)..rects.len() {
                    assert!(
                        !overlap(rects[i], rects[j]),
                        "{:?} и {:?} пересекаются ({frames}, {columns:?})",
                        rects[i],
                        rects[j]
                    );
                }
            }
        }
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 13 — картинка своего размера
    // -----------------------------------------------------------------------------------------

    fn sized_image(size: [f64; 2], anchor: Anchor, offset: [f64; 2]) -> ImageDecl {
        ImageDecl {
            name: "sized".to_string(),
            path: "sized.png".to_string(),
            frames: 1,
            frame_steps: 1,
            animated: false,
            columns: None,
            size: Some(size),
            anchor,
            offset,
            frame_by: None,
            frame_by_name: None,
            smooth: false,
            glow: false,
            frame_seconds: 0.0,
            video: false,
            reverse: None,
            slice: None,
        }
    }

    fn one_sized_object(
        world: &mut World,
        position: [f64; 2],
        size: [f64; 2],
        rotation: Option<u16>,
    ) -> u32 {
        let id = world.create();
        world.set_vec2(id, property::POSITION, position);
        world.set_vec2(id, property::SIZE, size);
        world.set_image(id, property::IMAGE, 0);
        if let Some(degrees) = rotation {
            world.set_rotation(
                id,
                property::ROTATION,
                crate::core::value::Rotation::from_degrees_exact(degrees as f64).unwrap(),
            );
        }
        id
    }

    /// «Картинки», требование 8 — числовой пример плана: объект `position [10, 5], size [1,
    /// 1.5]`; картинка `size [2, 2], anchor bottom, offset [0, 0.1]` — прямоугольник рисования от
    /// `(9.5, 4.6)` до `(11.5, 6.6)`.
    #[test]
    fn own_size_placement_matches_the_plans_own_worked_example() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        let id = one_sized_object(&mut world, [10.0, 5.0], [1.0, 1.5], None);

        let images = vec![sized_image([2.0, 2.0], Anchor::Bottom, [0.0, 0.1])];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(paints.len(), 1);
        assert!((paints[0].position[0] - 9.5).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].position[1] - 4.6).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].size[0] - 2.0).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].size[1] - 2.0).abs() < 1e-5, "{paints:?}");
        let _ = id;
    }

    /// «Картинки», требование 6: all nine anchors place the same 2×2 image around a 1×1 object at
    /// `[0, 0]`, no `offset` — the anchor's own point of the image coincides with the same point
    /// of the object.
    #[test]
    fn every_anchor_places_the_own_size_image_at_the_matching_point() {
        let properties = PropertyTable::new();
        let cases: [(Anchor, [f32; 2]); 9] = [
            (Anchor::TopLeft, [0.0, 0.0]),
            (Anchor::Top, [-0.5, 0.0]),
            (Anchor::TopRight, [-1.0, 0.0]),
            (Anchor::Left, [0.0, -0.5]),
            (Anchor::Center, [-0.5, -0.5]),
            (Anchor::Right, [-1.0, -0.5]),
            (Anchor::BottomLeft, [0.0, -1.0]),
            (Anchor::Bottom, [-0.5, -1.0]),
            (Anchor::BottomRight, [-1.0, -1.0]),
        ];
        for (anchor, expected_top_left) in cases {
            let mut world = World::new(&properties);
            one_sized_object(&mut world, [0.0, 0.0], [1.0, 1.0], None);
            let images = vec![sized_image([2.0, 2.0], anchor, [0.0, 0.0])];
            let atlas_rects = vec![AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            }];
            let scene = test_scene();
            let paints = compose_world_paints(
                &world,
                &scene,
                world.ids(),
                &Motion::default(),
                &images,
                &places(&atlas_rects),
                &LayerView::default(),
            );
            assert!(
                (paints[0].position[0] - expected_top_left[0]).abs() < 1e-5
                    && (paints[0].position[1] - expected_top_left[1]).abs() < 1e-5,
                "{anchor:?}: {:?} != {expected_top_left:?}",
                paints[0].position
            );
        }
    }

    /// «Картинки», требование 7: без `size` картинка растягивается на прямоугольник объекта, как
    /// раньше — `own_size_rect` не подменяет ни позицию, ни размер.
    #[test]
    fn without_size_the_image_still_draws_over_the_objects_own_rectangle() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        one_sized_object(&mut world, [3.0, 4.0], [2.0, 5.0], None);
        let images = vec![one_frame_image()];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(paints[0].position, [3.0, 4.0]);
        assert_eq!(paints[0].size, [2.0, 5.0]);
    }

    /// «Картинки», требование 9: `rotation` 90/180/270 rotates the own-size rectangle as a rigid
    /// body around the *object's* own middle — width/height swap on the odd quarter turns.
    #[test]
    fn rotation_rotates_the_own_size_rectangle_around_the_objects_middle() {
        let properties = PropertyTable::new();
        let images = vec![sized_image([1.0, 3.0], Anchor::TopLeft, [0.0, 0.0])];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        // Object [0,0]..[4,2], middle (2,1). Unrotated image rect at the object's top-left,
        // 1×3: [0,0]..[1,3].
        let expectations = [
            (0u16, [0.0f32, 0.0], [1.0f32, 3.0]),
            (90, [0.0, -1.0], [3.0, 1.0]),
            (180, [3.0, -1.0], [1.0, 3.0]),
            (270, [1.0, 2.0], [3.0, 1.0]),
        ];
        for (degrees, expected_pos, expected_size) in expectations {
            let mut world = World::new(&properties);
            one_sized_object(&mut world, [0.0, 0.0], [4.0, 2.0], Some(degrees));
            let paints = compose_world_paints(
                &world,
                &scene,
                world.ids(),
                &Motion::default(),
                &images,
                &places(&atlas_rects),
                &LayerView::default(),
            );
            assert!(
                (paints[0].position[0] - expected_pos[0]).abs() < 1e-4
                    && (paints[0].position[1] - expected_pos[1]).abs() < 1e-4,
                "{degrees}°: позиция {:?} != {expected_pos:?}",
                paints[0].position
            );
            assert!(
                (paints[0].size[0] - expected_size[0]).abs() < 1e-4
                    && (paints[0].size[1] - expected_size[1]).abs() < 1e-4,
                "{degrees}°: размер {:?} != {expected_size:?}",
                paints[0].size
            );
        }
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 14 — отражение
    // -----------------------------------------------------------------------------------------

    fn one_flipped_sized_object(
        world: &mut World,
        position: [f64; 2],
        size: [f64; 2],
        rotation: Option<u16>,
    ) -> u32 {
        let id = one_sized_object(world, position, size, rotation);
        world.set_flag(id, property::FLIP_X, true);
        id
    }

    /// «Картинки», требование 8 — тот же числовой пример, что и без отражения, но с `flip_x`:
    /// линия отражения `x = 10.5` (середина объекта), прямоугольник от `(8.5, 4.5)` до
    /// `(10.5, 6.5)`.
    #[test]
    fn flip_x_mirrors_the_own_size_placement_from_the_plans_worked_example() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        one_flipped_sized_object(&mut world, [10.0, 5.0], [1.0, 1.5], None);

        let images = vec![sized_image([2.0, 2.0], Anchor::BottomLeft, [0.5, 0.0])];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(paints.len(), 1);
        assert!((paints[0].position[0] - 8.5).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].position[1] - 4.5).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].size[0] - 2.0).abs() < 1e-5, "{paints:?}");
        assert!((paints[0].size[1] - 2.0).abs() < 1e-5, "{paints:?}");
        assert!(paints[0].flip_x);
    }

    /// «Картинки», требование 8: `flip_x` mirrors each of the nine anchors left/right before
    /// placing — an anchor's flipped result matches the *unflipped* result of its mirror anchor
    /// (`every_anchor_places_the_own_size_image_at_the_matching_point`).
    #[test]
    fn flip_x_swaps_each_anchors_placement_with_its_mirror() {
        let properties = PropertyTable::new();
        let cases: [(Anchor, [f32; 2]); 9] = [
            (Anchor::TopLeft, [-1.0, 0.0]),
            (Anchor::Top, [-0.5, 0.0]),
            (Anchor::TopRight, [0.0, 0.0]),
            (Anchor::Left, [-1.0, -0.5]),
            (Anchor::Center, [-0.5, -0.5]),
            (Anchor::Right, [0.0, -0.5]),
            (Anchor::BottomLeft, [-1.0, -1.0]),
            (Anchor::Bottom, [-0.5, -1.0]),
            (Anchor::BottomRight, [0.0, -1.0]),
        ];
        for (anchor, expected_top_left) in cases {
            let mut world = World::new(&properties);
            one_flipped_sized_object(&mut world, [0.0, 0.0], [1.0, 1.0], None);
            let images = vec![sized_image([2.0, 2.0], anchor, [0.0, 0.0])];
            let atlas_rects = vec![AtlasRect {
                x: 0,
                y: 0,
                w: 10,
                h: 10,
                sheet: 0,
            }];
            let scene = test_scene();
            let paints = compose_world_paints(
                &world,
                &scene,
                world.ids(),
                &Motion::default(),
                &images,
                &places(&atlas_rects),
                &LayerView::default(),
            );
            assert!(
                (paints[0].position[0] - expected_top_left[0]).abs() < 1e-5
                    && (paints[0].position[1] - expected_top_left[1]).abs() < 1e-5,
                "{anchor:?}: {:?} != {expected_top_left:?}",
                paints[0].position
            );
        }
    }

    /// «Картинки», требование 9 — тот же поворот на 90°, что и
    /// `rotation_rotates_the_own_size_rectangle_around_the_objects_middle`, но с `flip_x`:
    /// картинка сначала отражается в своих осях (искомый прямоугольник до поворота сдвигается с
    /// `[0,0]..[1,3]` на `[3,0]..[4,3]`), затем поворачивается вокруг середины объекта как обычно
    /// — результат отличается от простого поворота без отражения.
    #[test]
    fn flip_x_mirrors_before_rotation_rotates_around_the_objects_middle() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        one_flipped_sized_object(&mut world, [0.0, 0.0], [4.0, 2.0], Some(90));
        let images = vec![sized_image([1.0, 3.0], Anchor::TopLeft, [0.0, 0.0])];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert!((paints[0].position[0] - 0.0).abs() < 1e-4, "{paints:?}");
        assert!((paints[0].position[1] - 2.0).abs() < 1e-4, "{paints:?}");
        assert!((paints[0].size[0] - 3.0).abs() < 1e-4, "{paints:?}");
        assert!((paints[0].size[1] - 1.0).abs() < 1e-4, "{paints:?}");
        assert!(paints[0].flip_x);
    }

    /// «Картинки», требование 8: без `size` `flip_x` не двигает прямоугольник (он остаётся
    /// прямоугольником объекта, как и без отражения) — признак отражения всё равно попадает в
    /// список рисования, чтобы шейдер зеркалил саму выборку.
    #[test]
    fn flip_x_without_size_keeps_the_objects_own_rectangle_but_still_flags_the_draw() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        one_flipped_sized_object(&mut world, [3.0, 4.0], [2.0, 5.0], None);
        let images = vec![one_frame_image()];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        );
        assert_eq!(paints[0].position, [3.0, 4.0]);
        assert_eq!(paints[0].size, [2.0, 5.0]);
        assert!(paints[0].flip_x);
    }

    /// «Картинки», требование 12: `flip_x` у объекта с заливкой цветом ничего не меняет в
    /// рисовании.
    #[test]
    fn flip_x_has_no_effect_on_a_color_fill() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        let id = world.create();
        world.set_vec2(id, property::POSITION, [1.0, 1.0]);
        world.set_vec2(id, property::SIZE, [2.0, 2.0]);
        world.set_color(id, property::COLOR, [1.0, 0.0, 0.0, 1.0]);
        world.set_flag(id, property::FLIP_X, true);

        let scene = test_scene();
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &[],
            &[],
            &LayerView::default(),
        );
        assert_eq!(paints.len(), 1);
        assert!(!paints[0].flip_x, "{paints:?}");
        assert_eq!(paints[0].position, [1.0, 1.0]);
        assert_eq!(paints[0].size, [2.0, 2.0]);
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 28 — слои глубины
    // -----------------------------------------------------------------------------------------

    /// «Слои глубины», требование 11: копия `repeat_x` — тот же рисунок целиком: картинка своего
    /// размера с `anchor`, `offset` и `flip_x` сдвинута на столько клеток, на сколько копия от
    /// объекта; копии идут через `size.x` объекта, а не через ширину картинки.
    #[test]
    fn repeat_x_copies_of_a_sized_flipped_image_move_as_a_whole() {
        let properties = PropertyTable::new();
        let images = vec![sized_image([6.0, 3.0], Anchor::Bottom, [0.5, 0.0])];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let scene = test_scene();
        let mut single = World::new(&properties);
        one_flipped_sized_object(&mut single, [0.0, 0.0], [4.0, 2.0], None);
        let baseline = compose_world_paints(
            &single,
            &scene,
            single.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &LayerView::default(),
        )[0];
        assert_eq!(baseline.position, [-1.5, -1.0]);

        let mut world = World::new(&properties);
        let id = one_flipped_sized_object(&mut world, [0.0, 0.0], [4.0, 2.0], None);
        world.set_flag(id, property::REPEAT_X, true);
        // Середина камеры на x = 3, окно в 12 клеток — от −3 до 9.
        let layers = LayerView {
            shift: [-47.0, 0.0],
            window_cells: 12.0,
        };
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &images,
            &places(&atlas_rects),
            &layers,
        );
        let expected: Vec<RectPaint> = [-1.0f32, 0.0, 1.0, 2.0]
            .iter()
            .map(|copy| RectPaint {
                position: [baseline.position[0] + copy * 4.0, baseline.position[1]],
                ..baseline
            })
            .collect();
        assert_eq!(paints, expected);
        assert!(paints.iter().all(|paint| paint.flip_x));
    }

    /// «Слои глубины», требование 10: объект вне окна всё равно рисуется своим местом, а копии —
    /// только те, что попали в окно, и копий у такого объекта может не оказаться вовсе.
    #[test]
    fn an_object_outside_the_window_keeps_its_own_draw_and_gains_only_visible_copies() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        let id = world.create();
        world.set_vec2(id, property::POSITION, [90.0, 0.0]);
        world.set_vec2(id, property::SIZE, [2.0, 2.0]);
        world.set_color(id, property::COLOR, [1.0, 0.0, 0.0, 1.0]);
        world.set_flag(id, property::REPEAT_X, true);
        let scene = test_scene();
        // Окно от 0 до 7 клеток: копии через 2 клетки — с x 0, 2, 4, 6; сам объект на 90.
        let layers = LayerView {
            shift: [-46.5, 0.0],
            window_cells: 7.0,
        };
        let paints = compose_world_paints(
            &world,
            &scene,
            world.ids(),
            &Motion::default(),
            &[],
            &[],
            &layers,
        );
        let xs: Vec<f32> = paints.iter().map(|paint| paint.position[0]).collect();
        assert_eq!(xs, vec![90.0, 0.0, 2.0, 4.0, 6.0]);
    }

    /// «Качание», «Слои глубины»: копия, у которой без наклона нет ни клетки в окне, а с наклоном
    /// верх заходит в окно, рисуется — справа от окна при наклоне влево, слева от него при наклоне
    /// вправо.
    #[test]
    fn a_repeat_copy_whose_leaning_top_enters_the_window_is_drawn() {
        let properties = PropertyTable::new();
        let mut world = World::new(&properties);
        let id = world.create();
        world.set_flag(id, property::REPEAT_X, true);
        let still = RectPaint::flat([0.0, 0.0], [2.0, 2.0], [1.0; 4], WHITE_PIXEL, false, false);
        let copies = |lean: f32, window: [f64; 2]| -> Vec<f32> {
            let paint = RectPaint { lean, ..still };
            layered_paints(&world, id, paint, 2.0, &LayerView::default(), window)
                .map(|copy| copy.position[0])
                .collect()
        };
        assert_eq!(copies(0.0, [5.5, 12.0]), vec![0.0, 4.0, 6.0, 8.0, 10.0]);
        assert!(
            copies(1.8, [5.5, 12.0]).contains(&2.0),
            "верх копии на 2 уходит вправо на 1,8 и заходит в окно"
        );
        assert!(
            copies(-1.8, [5.5, 12.0]).contains(&12.0),
            "верх копии на 12 уходит влево на 1,8 и заходит в окно"
        );
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 13 — земля из плиток
    // -----------------------------------------------------------------------------------------

    fn tileset(frames: u32, columns: Option<u32>) -> ImageDecl {
        grid_image(frames, columns)
    }

    /// «Картинки» → «Сглаживание», требование 3: `smooth` набора плиток доходит до списка
    /// рисования земли так же, как у объекта.
    #[test]
    fn smooth_reaches_the_draw_list_for_a_ground_tile() {
        let mut smooth_tileset = tileset(1, None);
        smooth_tileset.smooth = true;
        let images = vec![smooth_tileset];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let ground = vec![GroundLayer {
            image: 0,
            cells: vec![vec![0]],
        }];
        let visible = CellRange {
            x0: 0,
            y0: 0,
            x1: 1,
            y1: 1,
        };
        let paints = compose_ground_paints(&ground, visible, &images, &places(&atlas_rects));
        assert_eq!(paints.len(), 1);
        assert!(paints[0].smooth);
    }

    /// «Мир на экране» → «Земля», требования 16–18: плитки в своих клетках с кадрами набора по
    /// сетке; `-1` пусто; слои рисуются в порядке списка.
    #[test]
    fn ground_tiles_land_in_their_own_cells_in_layer_order() {
        let images = vec![tileset(4, Some(2))];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 20,
            h: 20,
            sheet: 0,
        }];
        let ground = vec![
            GroundLayer {
                image: 0,
                cells: vec![vec![0, -1], vec![-1, 2]],
            },
            GroundLayer {
                image: 0,
                cells: vec![vec![-1, -1], vec![3, -1]],
            },
        ];
        let visible = CellRange {
            x0: 0,
            y0: 0,
            x1: 2,
            y1: 2,
        };
        let paints = compose_ground_paints(&ground, visible, &images, &places(&atlas_rects));
        // Layer 0: (0,0)=tile 0, (1,1)=tile 2. Layer 1: (0,1)=tile 3. Layer 0 entries come first.
        assert_eq!(paints.len(), 3);
        assert_eq!(paints[0].position, [0.0, 0.0]);
        assert_eq!(
            paints[0].atlas_rect,
            frame_atlas_rect_at(0, 0, &images, &places(&atlas_rects)).rect
        );
        assert_eq!(paints[1].position, [1.0, 1.0]);
        assert_eq!(
            paints[1].atlas_rect,
            frame_atlas_rect_at(0, 2, &images, &places(&atlas_rects)).rect
        );
        assert_eq!(paints[2].position, [0.0, 1.0]);
        assert_eq!(
            paints[2].atlas_rect,
            frame_atlas_rect_at(0, 3, &images, &places(&atlas_rects)).rect
        );
        for p in &paints {
            assert_eq!(p.size, [1.0, 1.0]);
        }
    }

    /// «Мир на экране» → «Земля», требование 20: only cells inside `visible` are drawn.
    #[test]
    fn ground_tiles_outside_the_visible_range_are_skipped() {
        let images = vec![tileset(1, None)];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let ground = vec![GroundLayer {
            image: 0,
            cells: vec![vec![0, 0, 0], vec![0, 0, 0], vec![0, 0, 0]],
        }];
        let visible = CellRange {
            x0: 1,
            y0: 1,
            x1: 2,
            y1: 2,
        };
        let paints = compose_ground_paints(&ground, visible, &images, &places(&atlas_rects));
        assert_eq!(paints.len(), 1);
        assert_eq!(paints[0].position, [1.0, 1.0]);
    }

    /// A layer whose cells are all `-1` draws nothing.
    #[test]
    fn a_layer_of_all_minus_one_draws_nothing() {
        let images = vec![tileset(1, None)];
        let atlas_rects = vec![AtlasRect {
            x: 0,
            y: 0,
            w: 10,
            h: 10,
            sheet: 0,
        }];
        let ground = vec![GroundLayer {
            image: 0,
            cells: vec![vec![-1, -1], vec![-1, -1]],
        }];
        let visible = CellRange {
            x0: 0,
            y0: 0,
            x1: 2,
            y1: 2,
        };
        assert!(compose_ground_paints(&ground, visible, &images, &places(&atlas_rects)).is_empty());
    }

    fn close(a: f32, b: f32) -> bool {
        (a - b).abs() < 1e-3
    }

    /// Куски одной строки девяти кусков сверху вниз: те, что начинаются на высоте `y`, слева направо.
    fn pieces_at_y(pieces: &[SlicePiece], y: f32) -> Vec<SlicePiece> {
        let mut row: Vec<SlicePiece> = pieces
            .iter()
            .copied()
            .filter(|piece| close(piece.position[1], y))
            .collect();
        row.sort_by(|a, b| a.position[0].total_cmp(&b.position[0]));
        row
    }

    /// Фаза 47, требование 3: окно шириной 353 из `panel.png` 609 × 618 с полями 90 при толщине 0,38 —
    /// углы 34,2, верхний край двумя повторами по 142,3, середина одним куском.
    #[test]
    fn the_window_frame_of_requirement_3_repeats_its_top_edge_twice() {
        let pieces = nine_slice([10.0, 20.0, 353.0, 200.0], [609, 618], [90; 4], 0.38);
        let top = pieces_at_y(&pieces, 20.0);
        let widths: Vec<f32> = top.iter().map(|piece| piece.size[0]).collect();
        assert_eq!(widths.len(), 4, "угол, два повтора края, угол: {widths:?}");
        assert!(
            close(widths[0], 34.2) && close(widths[3], 34.2),
            "{widths:?}"
        );
        assert!(
            close(widths[1], 142.3) && close(widths[2], 142.3),
            "{widths:?}"
        );
        assert!(top.iter().all(|piece| close(piece.size[1], 34.2)));
        assert_eq!(top[0].source, [0, 0, 90, 90]);
        assert_eq!(top[1].source, [90, 0, 429, 90]);
        assert_eq!(top[2].source, [90, 0, 429, 90]);
        assert_eq!(top[3].source, [519, 0, 90, 90]);
        assert!(close(top[3].position[0] + top[3].size[0], 363.0));

        // По высоте между углами 200 − 68,4 = 131,6, кусок края 438 · 0,38 = 166,4: round(0,79) = 1.
        let middle_row = pieces_at_y(&pieces, 20.0 + 34.2);
        assert_eq!(middle_row.len(), 3, "левый край, середина, правый край");
        let centre = middle_row[1];
        assert_eq!(centre.source, [90, 90, 429, 438]);
        assert!(close(centre.size[0], 284.6) && close(centre.size[1], 131.6));
        assert_eq!(pieces.len(), 4 + 2 * 2 + 2 + 1);
    }

    /// Фаза 47, требование 5: кнопка 60 × 52 с полями 88 при толщине 0,35 — углы 30,8 не помещаются,
    /// по ширине сжаты до 30, по высоте до 26; краёв и середины нет.
    #[test]
    fn corners_of_a_small_button_shrink_in_one_share_and_meet() {
        let pieces = nine_slice([0.0, 0.0, 60.0, 52.0], [300, 300], [88; 4], 0.35);
        assert_eq!(pieces.len(), 4, "{pieces:?}");
        for piece in &pieces {
            assert!(close(piece.size[0], 30.0), "{piece:?}");
            assert!(close(piece.size[1], 26.0), "{piece:?}");
        }
    }

    #[test]
    fn a_zero_margin_gives_neither_corner_nor_edge_on_its_side() {
        // Слева и справа полей нет: только верхний и нижний края во всю ширину и середина.
        let pieces = nine_slice([0.0, 0.0, 100.0, 40.0], [20, 30], [0, 10, 0, 10], 1.0);
        assert!(
            pieces.iter().all(|piece| piece.source[2] == 20),
            "{pieces:?}"
        );
        let top = pieces_at_y(&pieces, 0.0);
        assert_eq!(top.len(), 5, "round(100 / 20) = 5 повторов верхнего края");
        assert!(top.iter().all(|piece| close(piece.size[0], 20.0)));
        assert_eq!(pieces_at_y(&pieces, 10.0).len(), 1, "только середина");
    }

    #[test]
    fn edge_repeats_follow_round_with_at_least_one() {
        let count = |width: f32| {
            pieces_at_y(
                &nine_slice([0.0, 0.0, width, 30.0], [30, 30], [10; 4], 1.0),
                0.0,
            )
            .len()
                - 2
        };
        // Между углами `width − 20`, кусок края 10.
        assert_eq!(count(24.0), 1, "0,4 — всё равно один повтор");
        assert_eq!(count(34.0), 1, "1,4 → 1");
        assert_eq!(count(36.0), 2, "1,6 → 2");
        assert_eq!(count(45.0), 3, "2,5 → 3");
    }

    /// Фаза 47, требование 7: кусок рамки прижимает выборку к краю всей картинки, а не своему.
    #[test]
    fn a_framed_panel_samples_every_piece_inside_the_whole_image() {
        let images = vec![ImageDecl {
            slice: Some([4, 4, 4, 4]),
            smooth: true,
            ..one_frame_image()
        }];
        let whole = AtlasRect {
            x: 100,
            y: 50,
            w: 16,
            h: 16,
            sheet: 2,
        };
        let mut out = Vec::new();
        let fill = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        ui_fill_paints(
            &fill,
            [0.0, 0.0, 64.0, 64.0],
            1.0,
            0.0,
            &images,
            &[ImagePlace::Whole(whole)],
            &mut out,
        );
        assert_eq!(
            out.len(),
            4 + 7 * 4 + 1,
            "четыре края по 56 / 8 = 7 повторов"
        );
        assert!(out.iter().all(|paint| paint.frame == whole));
        assert!(out.iter().all(|paint| paint.paint.smooth));
        let corner = out
            .iter()
            .find(|paint| paint.paint.position == [0.0, 0.0])
            .expect("левый верхний угол");
        assert_eq!(
            corner.paint.atlas_rect,
            AtlasRect {
                x: 100,
                y: 50,
                w: 4,
                h: 4,
                sheet: 2
            }
        );

        let plain = vec![one_frame_image()];
        out.clear();
        ui_fill_paints(
            &fill,
            [0.0, 0.0, 64.0, 64.0],
            1.0,
            0.0,
            &plain,
            &[ImagePlace::Whole(whole)],
            &mut out,
        );
        assert_eq!(out.len(), 1, "картинка без полей тянется целиком");
        assert_eq!(out[0].paint.atlas_rect, whole);
    }

    /// Фаза 66: у полоски в мире углы картинки с полями — в масштабе, при котором высота картинки равна высоте
    /// полоски.
    #[test]
    fn a_world_bar_image_is_cut_at_the_scale_of_the_bar_height() {
        let images = vec![ImageDecl {
            slice: Some([4, 0, 6, 0]),
            ..one_frame_image()
        }];
        let whole = AtlasRect {
            x: 0,
            y: 0,
            w: 60,
            h: 12,
            sheet: 0,
        };
        let places = [ImagePlace::Whole(whole)];
        let fill = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        let height = 0.12;
        let scale = bar_image_scale(&fill, height, &images, &places);
        assert!(
            close(scale, 0.01),
            "высота 12 точек картинки ложится на 0,12 клетки"
        );
        let mut out = Vec::new();
        ui_fill_paints(
            &fill,
            [1.0, 2.0, 0.5, height],
            scale,
            0.0,
            &images,
            &places,
            &mut out,
        );
        let left = out
            .iter()
            .find(|paint| paint.paint.position == [1.0, 2.0])
            .expect("левый угол");
        assert!(close(left.paint.size[0], 0.04) && close(left.paint.size[1], height));
        let right = out
            .iter()
            .find(|paint| paint.paint.atlas_rect.x == 54)
            .expect("правый угол");
        assert!(close(right.paint.position[0], 1.0 + 0.5 - 0.06));
        assert!(close(right.paint.size[0], 0.06));
        assert_eq!(
            bar_image_scale(&Fill::Color([1.0; 4]), height, &images, &places),
            height,
            "у цвета кадр — одна точка"
        );
    }

    // -----------------------------------------------------------------------------------------
    // Фаза 62 — плотный атлас
    // -----------------------------------------------------------------------------------------

    /// Лента кадров `frame` точек, `columns` кадров в строке; в кадре `n` непрозрачен прямоугольник
    /// `opaque[n]` (`[левый, верхний, правый, нижний]`, правый и нижний края не входят), остальное
    /// прозрачно.
    fn painted_strip(frame: [u32; 2], columns: u32, opaque: &[Option<[u32; 4]>]) -> AtlasImage {
        let frames = opaque.len() as u32;
        let (width, height) = (frame[0] * columns, frame[1] * frames.div_ceil(columns));
        let mut pixels = vec![0u8; (width * height * 4) as usize];
        for (n, rect) in opaque.iter().enumerate() {
            let Some([left, top, right, bottom]) = *rect else {
                continue;
            };
            let origin = [n as u32 % columns * frame[0], n as u32 / columns * frame[1]];
            for y in top..bottom {
                for x in left..right {
                    let at = (((origin[1] + y) * width + origin[0] + x) * 4) as usize;
                    pixels[at..at + 4].copy_from_slice(&[10 + n as u8, 20, 30, 255]);
                }
            }
        }
        AtlasImage {
            width,
            height,
            pixels,
            grid: Some(FrameGrid { frames, columns }),
        }
    }

    fn framed_image(frames: u32, columns: u32) -> ImageDecl {
        ImageDecl {
            frames,
            columns: Some(columns),
            animated: true,
            ..one_frame_image()
        }
    }

    fn frames_of(atlas: &Atlas, image: usize) -> &[FramePlace] {
        let ImagePlace::Frames(frames) = &atlas.rects[image] else {
            panic!("кадры картинки {image} лежат по одному");
        };
        frames
    }

    const HERO_FRAME: [u32; 2] = [336, 288];
    /// Непрозрачное в кадре 336 × 288 из плана фазы: по x 120–219, по y 80–284.
    const HERO_BODY: [u32; 4] = [120, 80, 220, 285];
    /// Кусок этого кадра: x 119–220 и y 79–285, то есть от 119/336 до 221/336 и от 79/288 до 286/288.
    const HERO_CROP: Crop = Crop {
        from: [119.0 / 336.0, 79.0 / 288.0],
        to: [221.0 / 336.0, 286.0 / 288.0],
    };

    #[test]
    fn a_frame_sheet_wider_than_a_sheet_packs_when_each_frame_fits() {
        // Лист вылезания зомби Ямы: 13 кадров 329 × 194 в ряд — 4277 точек в ширину.
        let images = [painted_strip(
            [329, 194],
            13,
            &[Some([10, 10, 300, 180]); 13],
        )];
        let atlas = pack(&images).unwrap();
        let frames = frames_of(&atlas, 0);
        assert_eq!(frames.len(), 13);
        assert!(
            frames
                .iter()
                .all(|piece| (piece.rect.w, piece.rect.h) == (292, 172))
        );
    }

    #[test]
    fn a_frame_wider_than_the_default_sheet_grows_the_atlas() {
        let images = [painted_strip([2100, 10], 1, &[Some([0, 0, 2060, 5])])];
        let atlas = pack(&images).expect("обрезанный кадр помещается на выросший лист");
        assert_eq!(atlas.side, 2112);
        assert_eq!(frames_of(&atlas, 0)[0].rect.w, 2061);
    }

    #[test]
    fn a_frame_is_cut_down_to_its_opaque_points_and_one_point_around_them() {
        let images = [painted_strip(HERO_FRAME, 1, &[Some(HERO_BODY)])];
        let atlas = pack(&images).unwrap();
        let piece = frames_of(&atlas, 0)[0];
        assert_eq!((piece.rect.w, piece.rect.h), (102, 207));
        assert_eq!(piece.crop, HERO_CROP);

        let sheet = sheet_pixels(&atlas, &images, piece.rect.sheet);
        let at = |x: u32, y: u32| pixel_at(&sheet, piece.rect.x + x, piece.rect.y + y);
        assert_eq!(at(0, 0), [0, 0, 0, 0], "кайма в одну точку");
        assert_eq!(at(1, 1), [10, 20, 30, 255]);
        assert_eq!(at(100, 205), [10, 20, 30, 255]);
        assert_eq!(at(101, 206), [0, 0, 0, 0]);
    }

    #[test]
    fn an_opaque_frame_keeps_its_size_and_one_point_in_a_corner_gives_two_by_two() {
        let images = [painted_strip(
            [8, 6],
            2,
            &[Some([0, 0, 8, 6]), Some([7, 5, 8, 6])],
        )];
        let atlas = pack(&images).unwrap();
        let [whole, corner] = frames_of(&atlas, 0) else {
            panic!("два кадра");
        };
        assert_eq!((whole.rect.w, whole.rect.h), (8, 6));
        assert_eq!(whole.crop, Crop::FULL);
        assert_eq!((corner.rect.w, corner.rect.h), (2, 2));
        assert_eq!(
            corner.crop,
            Crop {
                from: [6.0 / 8.0, 4.0 / 6.0],
                to: [1.0, 1.0]
            }
        );
    }

    #[test]
    fn a_frame_without_opaque_points_takes_no_room() {
        let images = [painted_strip(
            [20, 20],
            3,
            &[Some([5, 5, 10, 10]), None, Some([0, 0, 20, 20])],
        )];
        let atlas = pack(&images).unwrap();
        assert_eq!(all_rects(&atlas).len(), 2);
        assert!(frames_of(&atlas, 0)[1].crop.is_empty());
        let sheet = sheet_pixels(&atlas, &images, 0);
        let painted = sheet
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|point| point[3] > 0)
            .count();
        let builtin = sheet_pixels(&pack(&[]).unwrap(), &[], 0)
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|point| point[3] > 0)
            .count();
        assert_eq!(painted - builtin, 5 * 5 + 20 * 20);
    }

    #[test]
    fn an_empty_frame_draws_nothing_in_the_world_and_on_a_panel() {
        let mut properties = PropertyTable::new();
        let hits = properties
            .declare_author("hits", crate::core::value::PropKind::Number)
            .unwrap();
        let mut world = World::new(&properties);
        for frame in [0.0, 1.0, 2.0] {
            let id = world.create();
            world.set_vec2(id, property::POSITION, [0.0, 0.0]);
            world.set_vec2(id, property::SIZE, [1.0, 1.0]);
            world.set_image(id, property::IMAGE, 0);
            world.set_number(id, hits, frame);
        }
        let images = [painted_strip(
            [20, 20],
            3,
            &[Some([5, 5, 10, 10]), None, Some([0, 0, 20, 20])],
        )];
        let atlas = pack(&images).unwrap();
        let by_property = [ImageDecl {
            animated: false,
            frame_by: Some(hits),
            ..framed_image(3, 3)
        }];
        let paints = compose_world_paints(
            &world,
            &test_scene(),
            world.ids(),
            &motion_at(0),
            &by_property,
            &atlas.rects,
            &LayerView::default(),
        );
        assert_eq!(paints.len(), 2, "кадр 1 пуст: {paints:?}");
        assert_eq!(paints[1].atlas_rect, frames_of(&atlas, 0)[2].rect);

        let timed = [framed_image(3, 3)];
        let fill = Fill::Image {
            image: 0,
            opacity: 1.0,
        };
        let mut out = Vec::new();
        for (elapsed, drawn) in [(0.0, 1), (1.0, 0), (2.0, 1)] {
            out.clear();
            ui_fill_paints(
                &fill,
                [0.0, 0.0, 30.0, 30.0],
                1.0,
                elapsed,
                &timed,
                &atlas.rects,
                &mut out,
            );
            assert_eq!(out.len(), drawn, "шаг {elapsed}");
        }
    }

    #[test]
    fn a_trimmed_panel_frame_is_drawn_in_its_share_of_the_panel() {
        let images = [painted_strip(HERO_FRAME, 1, &[Some(HERO_BODY)])];
        let atlas = pack(&images).unwrap();
        let mut out = Vec::new();
        ui_fill_paints(
            &Fill::Image {
                image: 0,
                opacity: 1.0,
            },
            [100.0, 50.0, 336.0, 288.0],
            1.0,
            0.0,
            &[framed_image(1, 1)],
            &atlas.rects,
            &mut out,
        );
        let [panel] = out.as_slice() else {
            panic!("один кусок: {out:?}");
        };
        assert!(close(panel.paint.position[0], 219.0) && close(panel.paint.position[1], 129.0));
        assert!(close(panel.paint.size[0], 102.0) && close(panel.paint.size[1], 207.0));
        assert_eq!(panel.frame, panel.paint.atlas_rect, "прижим к краю куска");
    }

    /// Выборка шейдера: точка прямоугольника `unit` → точка кадра в долях, после поворота на
    /// `quarters` четвертей и отражения.
    fn sampled(unit: [f32; 2], quarters: u8, flip: bool) -> [f32; 2] {
        let turned = match quarters {
            0 => unit,
            1 => [unit[1], 1.0 - unit[0]],
            2 => [1.0 - unit[0], 1.0 - unit[1]],
            _ => [1.0 - unit[1], unit[0]],
        };
        if flip {
            [1.0 - turned[0], turned[1]]
        } else {
            turned
        }
    }

    #[test]
    fn a_cropped_rectangle_shows_the_same_frame_points_in_every_turn_and_mirror() {
        let frame = HERO_FRAME.map(|side| side as f32);
        let piece = [102.0, 207.0];
        for quarters in 0..4 {
            for flip in [false, true] {
                let whole = RectPaint {
                    rotation_quarters: quarters,
                    flip_x: flip,
                    ..RectPaint::flat(
                        [10.0, 20.0],
                        [3.5, 3.0],
                        [1.0; 4],
                        WHITE_PIXEL,
                        false,
                        false,
                    )
                };
                let cropped = whole.cropped(HERO_CROP).expect("есть что рисовать");
                for unit in [[0.0, 0.0], [1.0, 1.0], [0.3, 0.8], [0.5, 0.25]] {
                    let screen = [
                        cropped.position[0] + unit[0] * cropped.size[0],
                        cropped.position[1] + unit[1] * cropped.size[1],
                    ];
                    let in_whole = [
                        (screen[0] - whole.position[0]) / whole.size[0],
                        (screen[1] - whole.position[1]) / whole.size[1],
                    ];
                    let expected = sampled(in_whole, quarters, flip);
                    let cut = sampled(unit, quarters, flip);
                    for axis in 0..2 {
                        let at_piece = HERO_CROP.from[axis] * frame[axis] + cut[axis] * piece[axis];
                        assert!(
                            close(expected[axis] * frame[axis], at_piece),
                            "четверти {quarters}, отражение {flip}, точка {unit:?}, ось {axis}"
                        );
                    }
                    let along = cropped.lean_cut[0]
                        + (1.0 - unit[1]) * (1.0 - cropped.lean_cut[0] - cropped.lean_cut[1]);
                    assert!(close(along, 1.0 - in_whole[1]), "наклон от низа целого");
                }
            }
        }
    }

    /// Объект 1 × 1 в `[10, 5]`, картинка героя `size [3.5, 3]`, `anchor bottom`; кадр выбирает
    /// свойство. Прямоугольник рисунка целого кадра — от `(8.75, 3)`, 3,5 × 3 клетки.
    fn hero_paints(mirrored: bool) -> (RectPaint, RectPaint) {
        let mut properties = PropertyTable::new();
        let pose = properties
            .declare_author("pose", crate::core::value::PropKind::Number)
            .unwrap();
        let mut world = World::new(&properties);
        let id = world.create();
        world.set_vec2(id, property::POSITION, [10.0, 5.0]);
        world.set_vec2(id, property::SIZE, [1.0, 1.0]);
        world.set_image(id, property::IMAGE, 0);
        world.set_number(id, pose, 1.0);
        world.set_flag(id, property::FLIP_X, mirrored);
        let images = [ImageDecl {
            animated: false,
            frame_by: Some(pose),
            size: Some([3.5, 3.0]),
            anchor: Anchor::Bottom,
            ..framed_image(2, 2)
        }];
        let strip = painted_strip(HERO_FRAME, 2, &[None, Some(HERO_BODY)]);
        let whole_frame = AtlasRect {
            x: 0,
            y: 0,
            w: strip.width,
            h: strip.height,
            sheet: 0,
        };
        let compose = |places: &[ImagePlace]| {
            compose_world_paints(
                &world,
                &test_scene(),
                world.ids(),
                &motion_at(0),
                &images,
                places,
                &LayerView::default(),
            )[0]
        };
        let atlas = pack(&[strip]).unwrap();
        (
            compose(&[ImagePlace::Whole(whole_frame)]),
            compose(&atlas.rects),
        )
    }

    #[test]
    fn a_trimmed_frame_lands_where_and_as_big_as_the_whole_frame_would() {
        let (whole, cut) = hero_paints(false);
        assert_eq!((whole.position, whole.size), ([8.75, 3.0], [3.5, 3.0]));
        assert_eq!((cut.atlas_rect.w, cut.atlas_rect.h), (102, 207));
        let [x, y] = [8.75 + 3.5 * 119.0 / 336.0, 3.0 + 3.0 * 79.0 / 288.0];
        assert!(
            close(cut.position[0], x) && close(cut.position[1], y),
            "{cut:?}"
        );
        assert!(close(cut.size[0], 3.5 * 102.0 / 336.0), "{cut:?}");
        assert!(close(cut.size[1], 3.0 * 207.0 / 288.0), "{cut:?}");
    }

    #[test]
    fn a_trimmed_frame_with_flip_x_takes_the_mirrored_share() {
        let (whole, cut) = hero_paints(true);
        assert_eq!((whole.position, whole.size), ([8.75, 3.0], [3.5, 3.0]));
        assert!(cut.flip_x);
        assert!(
            close(cut.position[0], 8.75 + 3.5 * (336.0 - 221.0) / 336.0),
            "{cut:?}"
        );
        assert!(close(cut.size[0], 3.5 * 102.0 / 336.0), "{cut:?}");
        assert!(close(cut.position[1], 3.0 + 3.0 * 79.0 / 288.0), "{cut:?}");
    }

    #[test]
    fn only_frames_by_time_or_property_are_cut_apart() {
        let mut properties = PropertyTable::new();
        let pose = properties
            .declare_author("pose", crate::core::value::PropKind::Number)
            .unwrap();
        assert_eq!(
            frame_grid(&framed_image(4, 2)),
            Some(FrameGrid {
                frames: 4,
                columns: 2
            })
        );
        let one_row = ImageDecl {
            columns: None,
            ..framed_image(3, 1)
        };
        assert_eq!(
            frame_grid(&one_row),
            Some(FrameGrid {
                frames: 3,
                columns: 3
            })
        );
        let by_property = ImageDecl {
            animated: false,
            frame_by: Some(pose),
            ..framed_image(5, 5)
        };
        assert_eq!(frame_grid(&by_property).map(|grid| grid.frames), Some(5));

        let tile_set = ImageDecl {
            animated: false,
            ..framed_image(4, 2)
        };
        let video = ImageDecl {
            video: true,
            ..framed_image(1, 1)
        };
        let framed = ImageDecl {
            slice: Some([1, 1, 1, 1]),
            ..one_frame_image()
        };
        for decl in [tile_set, video, framed, one_frame_image()] {
            assert_eq!(frame_grid(&decl), None, "{decl:?}");
        }
    }

    /// Набор картинок разных размеров: ленты кадров с разным непрозрачным и целые картинки.
    fn mixed_images() -> Vec<AtlasImage> {
        let mut seed = 12345u32;
        let mut next = |below: u32| {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            (seed >> 8) % below
        };
        let mut images = Vec::new();
        for _ in 0..6 {
            let frame = [60 + next(140), 60 + next(140)];
            let opaque: Vec<Option<[u32; 4]>> = (0..7)
                .map(|_| {
                    let (left, top) = (next(frame[0] / 2), next(frame[1] / 2));
                    (next(5) > 0).then(|| {
                        [
                            left,
                            top,
                            left + 1 + next(frame[0] - left),
                            top + 1 + next(frame[1] - top),
                        ]
                    })
                })
                .collect();
            images.push(painted_strip(frame, 3, &opaque));
        }
        for _ in 0..12 {
            images.push(img(10 + next(300), 10 + next(300)));
        }
        images
    }

    fn apart(a: AtlasRect, b: AtlasRect) -> bool {
        a.sheet != b.sheet
            || a.x + a.w + PADDING <= b.x
            || b.x + b.w + PADDING <= a.x
            || a.y + a.h + PADDING <= b.y
            || b.y + b.h + PADDING <= a.y
    }

    #[test]
    fn pieces_keep_apart_by_a_point_and_inside_their_sheets_and_off_the_built_in_pictures() {
        let images = mixed_images();
        let atlas = pack(&images).unwrap();
        let pieces = all_rects(&atlas);
        assert!(pieces.len() > 30, "{}", pieces.len());
        let fixed: Vec<AtlasRect> = std::iter::once(WHITE_PIXEL)
            .chain(BUILT_IN_SHAPES.iter().map(|(_, rect)| *rect))
            .collect();
        for (index, piece) in pieces.iter().enumerate() {
            assert!(piece.sheet < atlas.sheet_count, "{piece:?}");
            assert!(piece.x + piece.w <= ATLAS_SIZE, "{piece:?}");
            assert!(piece.y + piece.h <= ATLAS_SIZE, "{piece:?}");
            for other in &pieces[index + 1..] {
                assert!(apart(*piece, *other), "{piece:?} и {other:?}");
            }
            for built_in in &fixed {
                assert!(apart(*piece, *built_in), "{piece:?} и {built_in:?}");
            }
        }
    }

    #[test]
    fn every_piece_carries_the_points_of_its_own_frame() {
        let images = mixed_images();
        let atlas = pack(&images).unwrap();
        let sheets: Vec<Vec<u8>> = (0..atlas.sheet_count)
            .map(|sheet| sheet_pixels(&atlas, &images, sheet))
            .collect();
        let mut checked = 0;
        for (image, place) in images.iter().zip(&atlas.rects) {
            let ImagePlace::Frames(frames) = place else {
                continue;
            };
            for frame in frames.iter().filter(|frame| !frame.crop.is_empty()) {
                for (dx, dy) in [(0, 0), (frame.rect.w - 1, frame.rect.h - 1)] {
                    let from = (((frame.source[1] + dy) * image.width + frame.source[0] + dx) * 4)
                        as usize;
                    assert_eq!(
                        pixel_at(
                            &sheets[frame.rect.sheet as usize],
                            frame.rect.x + dx,
                            frame.rect.y + dy
                        ),
                        &image.pixels[from..from + 4]
                    );
                    checked += 1;
                }
            }
        }
        assert!(checked > 40, "{checked}");
    }

    #[test]
    fn the_same_images_lay_out_the_same_way_every_time() {
        let images = mixed_images();
        assert_eq!(
            pack(&images).unwrap().rects,
            pack(&images.clone()).unwrap().rects
        );
    }

    #[test]
    fn of_two_equal_pictures_the_one_declared_first_gets_the_first_sheet() {
        let atlas = pack(&[img(1200, 1100), img(1200, 1100)]).unwrap();
        assert_eq!(rect(&atlas, 0).sheet, 0);
        assert_eq!(rect(&atlas, 1).sheet, 1);
    }

    #[test]
    fn a_big_frame_with_little_in_it_no_longer_takes_a_whole_sheet() {
        let mut strip = painted_strip(
            [ATLAS_SIZE, ATLAS_SIZE],
            1,
            &[Some([1000, 1000, 1010, 1010])],
        );
        let trimmed = pack(std::slice::from_ref(&strip)).unwrap();
        assert_eq!(trimmed.sheet_count, 1);
        let piece = frames_of(&trimmed, 0)[0].rect;
        assert_eq!((piece.sheet, piece.w, piece.h), (0, 12, 12));

        strip.grid = None;
        assert_eq!(pack(&[strip]).unwrap().sheet_count, 2);
    }

    /// «Не уместилось в лист — следующий лист; листов не больше 16, сообщение о переполнении
    /// называет предел и сколько точек занимают все картинки после обрезки».
    #[test]
    fn the_overflow_message_counts_the_area_after_trimming() {
        let mut images: Vec<AtlasImage> = (0..16)
            .map(|_| AtlasImage::video_frame(ATLAS_SIZE, ATLAS_SIZE))
            .collect();
        images.push(painted_strip([100, 100], 1, &[Some([40, 40, 60, 60])]));
        let error = pack(&images).expect_err("17 листов не бывает");
        let built_in: u64 = BUILT_IN_SHAPES
            .iter()
            .map(|(_, rect)| u64::from(rect.w) * u64::from(rect.h))
            .sum();
        let area = 1 + built_in + 16 * u64::from(ATLAS_SIZE).pow(2) + 22 * 22;
        assert!(error.contains("предел 16 листов 2048×2048"), "{error}");
        assert!(error.contains(&format!("{area} точек")), "{error}");
    }
}
