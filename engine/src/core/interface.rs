//! «Интерфейс игры» → «Элемент при объекте», «Список»: раскладка элементов активного экрана по миру —
//! какие элементы есть сейчас, где они стоят в окне и какому объекту принадлежат. Рисование, попадание
//! мыши и колесо считают по одной раскладке.

use std::cmp::Ordering;

use super::input::{ButtonKey, MouseState};
use super::property::{PropertyId, PropertyTable};
use super::rules::Selector;
use super::screens::{
    Board, BoardGrid, BoardLinks, BoardView, Element, Screen, ScreenId, ScreenState, TooltipStyle,
    format_text_for,
};
use super::settings::MAX_VOLUME;
use super::world::World;
use super::world_elements::bar_fraction;

/// Сколько точек колеса сдвигают список на одну строку.
pub(crate) const SCROLL_POINTS_PER_ROW: f64 = 100.0;
/// Ширина полосы прокрутки у правого края списка, в точках.
pub(crate) const SCROLL_BAR_WIDTH: f32 = 4.0;

/// Панель, надпись или кнопка на своём месте в окне.
#[derive(Debug, Clone, Copy)]
pub struct Placed<'a> {
    pub element: &'a Element,
    /// `[x, y, ширина, высота]` в точках окна.
    pub rect: [f32; 4],
    /// Объект элемента с `for` или строки списка, которой принадлежит элемент.
    pub object: Option<u32>,
    pub key: ButtonKey,
    /// «Выбор»: кнопка заперта — в её группе `needs_choice` ничего не выбрано.
    pub locked: bool,
    /// Область обрезки в точках окна (для элементов доски — её окно); `None` — без обрезки.
    pub clip: Option<[f32; 4]>,
    /// Масштаб элемента (для элементов доски — её `zoom`, для остальных — `1.0`).
    pub scale: f32,
}

impl Placed<'_> {
    pub fn contains(&self, point: [f32; 2]) -> bool {
        self.clip.is_none_or(|clip| contains(clip, point)) && contains(self.rect, point)
    }
}

/// Что рисуется и принимает мышь на экране, в порядке рисования.
#[derive(Debug, Clone, Copy)]
pub enum Part<'a> {
    Element(Placed<'a>),
    ScrollBar {
        rect: [f32; 4],
        color: [f32; 4],
    },
    BoardArea {
        rect: [f32; 4],
    },
    BoardLine {
        rect: [f32; 4],
        angle: f32,
        color: [f32; 4],
        clip: [f32; 4],
    },
}

pub(crate) fn contains(rect: [f32; 4], point: [f32; 2]) -> bool {
    point[0] >= rect[0]
        && point[0] < rect[0] + rect[2]
        && point[1] >= rect[1]
        && point[1] < rect[1] + rect[3]
}

/// Подходящий отбору живой объект с меньшим номером.
fn lowest_match(selector: &Selector, world: &World) -> Option<u32> {
    world
        .ids()
        .find(|&id| world.has_all(id, &selector.has) && world.has_none(id, &selector.without))
}

/// Объекты строк списка по порядку: по возрастанию `sort_by` (по убыванию с `descending`), без свойства —
/// в конце, при равных и без `sort_by` — по номеру.
pub fn list_rows(
    selector: &Selector,
    sort_by: Option<PropertyId>,
    descending: bool,
    world: &World,
) -> Vec<u32> {
    let mut rows: Vec<(u32, Option<f64>)> = world
        .ids()
        .filter(|&id| world.has_all(id, &selector.has) && world.has_none(id, &selector.without))
        .map(|id| (id, sort_by.and_then(|prop| world.number_like(id, prop))))
        .collect();
    if sort_by.is_some() {
        rows.sort_by(|a, b| match (a.1, b.1) {
            (Some(x), Some(y)) => {
                let order = x.partial_cmp(&y).unwrap_or(Ordering::Equal);
                let order = if descending { order.reverse() } else { order };
                order.then(a.0.cmp(&b.0))
            }
            (Some(_), None) => Ordering::Less,
            (None, Some(_)) => Ordering::Greater,
            (None, None) => a.0.cmp(&b.0),
        });
    }
    rows.into_iter().map(|(id, _)| id).collect()
}

/// Сколько целых строк помещается в список высотой `height`.
pub fn visible_rows(height: f32, row_height: f32, gap: f32) -> usize {
    let rows = (f64::from(height) + f64::from(gap)) / (f64::from(row_height) + f64::from(gap));
    (rows + 1e-6).floor().max(0.0) as usize
}

/// Номер первой видимой строки при сдвиге `offset` строк: целая часть сдвига, от первой строки до
/// последних `visible`.
pub fn first_row(offset: f64, rows: usize, visible: usize) -> usize {
    (offset.trunc().max(0.0) as usize).min(rows.saturating_sub(visible))
}

/// Список под точкой окна: самый верхний по порядку элементов экрана из тех, у кого есть строки. Список
/// без строк ничего не рисует и мышь не ловит, как элемент с `for` без своего объекта.
pub fn list_under(
    screen: &Screen,
    world: &World,
    viewport: [f32; 2],
    point: [f32; 2],
) -> Option<usize> {
    screen
        .elements
        .iter()
        .enumerate()
        .rev()
        .find(|(_, element)| {
            matches!(element, Element::List { placement, for_, .. }
                if placement.contains(viewport, point) && lowest_match(for_, world).is_some())
        })
        .map(|(index, _)| index)
}

/// Доска под точкой окна: самая верхняя по порядку элементов экрана.
pub fn board_under(screen: &Screen, viewport: [f32; 2], point: [f32; 2]) -> Option<usize> {
    screen
        .elements
        .iter()
        .enumerate()
        .rev()
        .find(|(_, element)| {
            matches!(element, Element::Board(board) if board.placement.contains(viewport, point))
        })
        .map(|(index, _)| index)
}

/// Точка доски в координаты экрана (`screens.json`).
pub fn board_to_screen(point: [f32; 2], board_rect: [f32; 4], view: BoardView) -> [f32; 2] {
    let center = [
        board_rect[0] + board_rect[2] * 0.5,
        board_rect[1] + board_rect[3] * 0.5,
    ];
    [
        center[0] + (point[0] - view.pan[0]) * view.zoom,
        center[1] + (point[1] - view.pan[1]) * view.zoom,
    ]
}

/// Точка экрана (`screens.json`) в координаты доски.
pub fn screen_to_board(point: [f32; 2], board_rect: [f32; 4], view: BoardView) -> [f32; 2] {
    let center = [
        board_rect[0] + board_rect[2] * 0.5,
        board_rect[1] + board_rect[3] * 0.5,
    ];
    [
        view.pan[0] + (point[0] - center[0]) / view.zoom,
        view.pan[1] + (point[1] - center[1]) / view.zoom,
    ]
}

fn board_segment(
    mid: [f32; 2],
    len: f32,
    thickness: f32,
    angle: f32,
    color: [f32; 4],
    clip: [f32; 4],
) -> Part<'static> {
    Part::BoardLine {
        rect: [mid[0] - len * 0.5, mid[1] - thickness * 0.5, len, thickness],
        angle,
        color,
        clip,
    }
}

fn layout_board_grid(
    parts: &mut Vec<Part<'_>>,
    grid: BoardGrid,
    board_rect: [f32; 4],
    view: BoardView,
) {
    const MAX_GRID_LINES: i64 = 2000;
    let [bx, by, bw, bh] = board_rect;
    let min_board = screen_to_board([bx, by], board_rect, view);
    let max_board = screen_to_board([bx + bw, by + bh], board_rect, view);
    if !(min_board[0].is_finite()
        && min_board[1].is_finite()
        && max_board[0].is_finite()
        && max_board[1].is_finite())
    {
        return;
    }
    let half_lw = grid.line_width * 0.5;

    let x_start = (min_board[0] / grid.step).floor();
    let x_end = (max_board[0] / grid.step).ceil();
    if x_start.is_finite() && x_end.is_finite() {
        let first_x = x_start as i64;
        let last_x = x_end as i64;
        if first_x <= last_x && last_x.saturating_sub(first_x) <= MAX_GRID_LINES {
            for k in first_x..=last_x {
                let sx = board_to_screen([k as f32 * grid.step, 0.0], board_rect, view)[0];
                if sx + half_lw > bx && sx - half_lw < bx + bw {
                    parts.push(Part::BoardLine {
                        rect: [sx - half_lw, by, grid.line_width, bh],
                        angle: 0.0,
                        color: grid.color,
                        clip: board_rect,
                    });
                }
            }
        }
    }

    let y_start = (min_board[1] / grid.step).floor();
    let y_end = (max_board[1] / grid.step).ceil();
    if y_start.is_finite() && y_end.is_finite() {
        let first_y = y_start as i64;
        let last_y = y_end as i64;
        if first_y <= last_y && last_y.saturating_sub(first_y) <= MAX_GRID_LINES {
            for k in first_y..=last_y {
                let sy = board_to_screen([0.0, k as f32 * grid.step], board_rect, view)[1];
                if sy + half_lw > by && sy - half_lw < by + bh {
                    parts.push(Part::BoardLine {
                        rect: [bx, sy - half_lw, bw, grid.line_width],
                        angle: 0.0,
                        color: grid.color,
                        clip: board_rect,
                    });
                }
            }
        }
    }
}

fn layout_board_links(
    parts: &mut Vec<Part<'_>>,
    links: &BoardLinks,
    world: &World,
    board_rect: [f32; 4],
    view: BoardView,
) {
    const MAX_DASH_SEGMENTS: usize = 2000;
    for id in world.ids() {
        if !world.has_all(id, &links.for_.has) || !world.has_none(id, &links.for_.without) {
            continue;
        }
        let (Some(fx), Some(fy), Some(tx), Some(ty)) = (
            world.number_like(id, links.from_x),
            world.number_like(id, links.from_y),
            world.number_like(id, links.to_x),
            world.number_like(id, links.to_y),
        ) else {
            continue;
        };
        if !(fx.is_finite() && fy.is_finite() && tx.is_finite() && ty.is_finite()) {
            continue;
        }
        let from = board_to_screen([fx as f32, fy as f32], board_rect, view);
        let to = board_to_screen([tx as f32, ty as f32], board_rect, view);
        if !(from[0].is_finite() && from[1].is_finite() && to[0].is_finite() && to[1].is_finite()) {
            continue;
        }
        let dx = to[0] - from[0];
        let dy = to[1] - from[1];
        let len = dx.hypot(dy);
        if !len.is_finite() || len <= 1e-5 {
            continue;
        }
        let angle = dy.atan2(dx).to_degrees();
        let dashed = links.dashed_flag.is_some_and(|flag| world.flag(id, flag));
        if dashed {
            let ux = dx / len;
            let uy = dy / len;
            let step = (links.dash + links.gap) * view.zoom;
            let dash_len = links.dash * view.zoom;
            let thickness = links.width * 0.65 * view.zoom;
            if step.is_finite()
                && step > 1e-4
                && dash_len.is_finite()
                && dash_len > 1e-4
                && thickness.is_finite()
            {
                let mut dist = 0.0_f32;
                for _ in 0..MAX_DASH_SEGMENTS {
                    if dist >= len {
                        break;
                    }
                    let seg_len = dash_len.min(len - dist);
                    if seg_len > 1e-4 {
                        let center_dist = dist + seg_len * 0.5;
                        let mid = [from[0] + ux * center_dist, from[1] + uy * center_dist];
                        parts.push(board_segment(
                            mid,
                            seg_len,
                            thickness,
                            angle,
                            links.color_dashed,
                            board_rect,
                        ));
                    }
                    dist += step;
                }
            }
        } else {
            let mid = [from[0] + dx * 0.5, from[1] + dy * 0.5];
            if links.outline_width > 0.0 {
                parts.push(board_segment(
                    mid,
                    len,
                    (links.width + 2.0 * links.outline_width) * view.zoom,
                    angle,
                    links.outline_color,
                    board_rect,
                ));
            }
            parts.push(board_segment(
                mid,
                len,
                links.width * view.zoom,
                angle,
                links.color,
                board_rect,
            ));
        }
    }
}

fn layout_board<'a>(
    parts: &mut Vec<Part<'a>>,
    index: usize,
    board: &'a Board,
    board_rect: [f32; 4],
    screen_id: ScreenId,
    world: &World,
    state: &ScreenState,
) {
    parts.push(Part::BoardArea { rect: board_rect });
    let view = state.board_view(screen_id, index, board);
    if let Some(grid) = board.grid {
        layout_board_grid(parts, grid, board_rect, view);
    }
    if let Some(links) = &board.links {
        layout_board_links(parts, links, world, board_rect, view);
    }
    for object in world.ids() {
        if !world.has_all(object, &board.for_.has) || !world.has_none(object, &board.for_.without) {
            continue;
        }
        let (Some(nx), Some(ny)) = (
            world.number_like(object, board.x),
            world.number_like(object, board.y),
        ) else {
            continue;
        };
        if !(nx.is_finite() && ny.is_finite()) {
            continue;
        }
        let [sx, sy] = board_to_screen([nx as f32, ny as f32], board_rect, view);
        if !(sx.is_finite() && sy.is_finite()) {
            continue;
        }
        for (inner, part) in board.item.iter().enumerate() {
            let own = part.placement();
            parts.push(Part::Element(Placed {
                element: part,
                rect: [
                    sx + own.offset[0] * view.zoom,
                    sy + own.offset[1] * view.zoom,
                    own.size[0] * view.zoom,
                    own.size[1] * view.zoom,
                ],
                object: Some(object),
                key: ButtonKey {
                    element: index,
                    object: Some(object),
                    inner,
                },
                locked: state.is_locked(part),
                clip: Some(board_rect),
                scale: view.zoom,
            }));
        }
    }
}

/// Раскладка экрана `screen_id`: элементы с `for` — только пока есть объект отбора, списки — видимыми
/// строками со своей полосой прокрутки, доски — сеткой, связями и узлами.
pub fn layout<'a>(
    screen: &'a Screen,
    screen_id: ScreenId,
    world: &World,
    state: &ScreenState,
    viewport: [f32; 2],
) -> Vec<Part<'a>> {
    let mut parts = Vec::with_capacity(screen.elements.len());
    let book = screen
        .book
        .as_ref()
        .and_then(|book| Some((book, state.visible_book_page(book)?)));
    for (index, element) in screen.elements.iter().enumerate() {
        if element
            .when_save()
            .is_some_and(|want| want != state.has_save())
        {
            continue;
        }
        let placement = element.placement();
        let [mut x, y] = placement.top_left(viewport);
        let [width, height] = placement.size;
        if let Some((book, selected)) = book
            && let Some(place) = element
                .show_on_pointer()
                .and_then(|target| screen.elements.get(target))
                .unwrap_or(element)
                .place_name()
            && book.is_left(place, selected)
        {
            x = viewport[0] - x - width;
        }
        match element {
            Element::Board(board) => {
                layout_board(
                    &mut parts,
                    index,
                    board,
                    [x, y, width, height],
                    screen_id,
                    world,
                    state,
                );
            }
            Element::List {
                for_,
                row_height,
                columns,
                gap,
                sort_by,
                descending,
                row,
                scroll_color,
                ..
            } => {
                let rows = list_rows(for_, *sort_by, *descending, world);
                let row_count = rows.len().div_ceil(*columns);
                let visible = visible_rows(height, *row_height, *gap);
                let first = first_row(state.list_offset(screen_id, index), row_count, visible);
                let column_width = width / *columns as f32;
                for (slot, &object) in rows
                    .iter()
                    .skip(first * columns)
                    .take(visible.saturating_mul(*columns))
                    .enumerate()
                {
                    let top = y + (slot / columns) as f32 * (row_height + gap);
                    let left = x + (slot % columns) as f32 * column_width;
                    for (inner, part) in row.iter().enumerate() {
                        let own = part.placement();
                        parts.push(Part::Element(Placed {
                            element: part,
                            rect: [
                                left + own.offset[0],
                                top + own.offset[1],
                                own.size[0],
                                own.size[1],
                            ],
                            object: Some(object),
                            key: ButtonKey {
                                element: index,
                                object: Some(object),
                                inner,
                            },
                            locked: state.is_locked(part),
                            clip: None,
                            scale: 1.0,
                        }));
                    }
                }
                if visible > 0 && row_count > visible {
                    let total = row_count as f32;
                    parts.push(Part::ScrollBar {
                        rect: [
                            x + width - SCROLL_BAR_WIDTH,
                            y + height * first as f32 / total,
                            SCROLL_BAR_WIDTH,
                            height * visible as f32 / total,
                        ],
                        color: *scroll_color,
                    });
                }
            }
            _ => {
                let object = match element.selector() {
                    Some(selector) => match lowest_match(selector, world) {
                        Some(id) => Some(id),
                        None => continue,
                    },
                    None => None,
                };
                parts.push(Part::Element(Placed {
                    element,
                    rect: [x, y, width, height],
                    object,
                    key: ButtonKey {
                        element: index,
                        object,
                        inner: 0,
                    },
                    locked: state.is_locked(element),
                    clip: None,
                    scale: 1.0,
                }));
            }
        }
    }
    parts
}

/// «Шкала»: доля заливки шкалы `element` у объекта `object`; `None` — не шкала, нет объекта или у него нет
/// свойства `value` или `max`: шкала не рисуется.
pub fn bar_share(element: &Element, object: Option<u32>, world: &World) -> Option<f32> {
    let Element::Bar { value, max, .. } = element else {
        return None;
    };
    bar_fraction(world, object?, *value, max)
}

/// «Шкала»: прямоугольник заливки — от левого края на долю `share`; при нуле заливки нет.
pub fn bar_fill_rect(rect: [f32; 4], share: f32) -> Option<[f32; 4]> {
    (share > 0.0).then(|| [rect[0], rect[1], rect[2] * share, rect[3]])
}

/// «Настройки на экране»: середина бегунка ползунка `rect` ходит от `left + ширина бегунка / 2` до
/// `right − ширина бегунка / 2`; громкость `volume` ставит её на свою долю этого пути.
pub fn slider_knob_center(rect: [f32; 4], knob_width: f32, volume: u8) -> f32 {
    let travel = (rect[2] - knob_width).max(0.0);
    rect[0] + knob_width / 2.0 + travel * f32::from(volume) / f32::from(MAX_VOLUME)
}

/// Громкость, которую ставит точка `x` окна на ползунок `rect`; за краями пути — крайняя.
pub fn slider_value(rect: [f32; 4], knob_width: f32, x: f32) -> u8 {
    let travel = rect[2] - knob_width;
    if travel <= 0.0 {
        return 0;
    }
    let share = ((x - rect[0] - knob_width / 2.0) / travel).clamp(0.0, 1.0);
    (share * f32::from(MAX_VOLUME)).round() as u8
}

/// Заливка ползунка — от левого края до середины бегунка — и сам бегунок, посередине по высоте.
pub fn slider_parts(rect: [f32; 4], knob_size: [f32; 2], volume: u8) -> ([f32; 4], [f32; 4]) {
    let center = slider_knob_center(rect, knob_size[0], volume);
    let fill = [rect[0], rect[1], center - rect[0], rect[3]];
    let knob = [
        center - knob_size[0] / 2.0,
        rect[1] + (rect[3] - knob_size[1]) / 2.0,
        knob_size[0],
        knob_size[1],
    ];
    (fill, knob)
}

/// «Подсказка»: что показать — текст и прямоугольник элемента, над которым он всплывает.
#[derive(Debug, Clone, PartialEq)]
pub struct TooltipShow {
    pub text: String,
    pub element_rect: [f32; 4],
}

/// «Подсказка»: над каким элементом курсор и с какого времени окна; нажатие прячет подсказку, пока
/// курсор не уйдёт с элемента. Не входит в запись партии — это не ввод.
#[derive(Debug, Clone, Copy, Default)]
pub struct TooltipHover {
    target: Option<(ScreenId, ButtonKey)>,
    /// Место элемента под курсором: кнопка, которую щелчок подменил другой на том же месте (синяя
    /// табличка — кремовой), остаётся тем же элементом, и курсор с неё не уходил. Другой элемент на том же
    /// месте без щелчка — строки списка прокрутили, табличку сменила клавиша — снова ждёт задержку.
    rect: Option<[f32; 4]>,
    since: f64,
    presses: u32,
    releases: u32,
    hidden: bool,
}

impl TooltipHover {
    /// Подсказка этого кадра. `pointer` — курсор в точках `screens.json` (`None`, пока мышь не
    /// двигалась), `mouse` — счёт нажатий и отпусканий, `now` — секунды времени окна, которое идёт и на
    /// паузе. Команда кнопки выполняется при отпускании в том же кадре, поэтому кнопка, которую она сменила,
    /// встаёт на место в кадре, где счёт отпусканий изменился.
    #[allow(clippy::too_many_arguments)]
    pub fn show(
        &mut self,
        parts: &[Part<'_>],
        screen: ScreenId,
        pointer: Option<[f32; 2]>,
        mouse: &MouseState,
        now: f64,
        style: &TooltipStyle,
        world: &World,
        properties: &PropertyTable,
    ) -> Option<TooltipShow> {
        let placed = pointer.and_then(|point| tooltip_under(parts, point, world));
        let target = placed.map(|placed| (screen, placed.key));
        let rect = placed.map(|placed| placed.rect);
        let pressed = mouse.presses != self.presses;
        let clicked = pressed || mouse.releases != self.releases;
        let swapped_by_click = clicked && rect.is_some() && rect == self.rect;
        if target != self.target && !swapped_by_click {
            *self = TooltipHover {
                target,
                rect,
                since: now,
                presses: mouse.presses,
                releases: mouse.releases,
                hidden: false,
            };
        } else {
            self.target = target;
            self.rect = rect;
            self.releases = mouse.releases;
            if pressed {
                self.presses = mouse.presses;
                self.hidden = true;
            }
        }
        let placed = placed?;
        if self.hidden || now - self.since < style.delay {
            return None;
        }
        let text = format_text_for(placed.element.tooltip()?, world, properties, placed.object);
        (!text.is_empty()).then_some(TooltipShow {
            text,
            element_rect: placed.rect,
        })
    }
}

/// Элемент с подсказкой под точкой: верхний по порядку рисования из тех, у кого она есть, — значок без
/// подсказки поверх кнопки её не заслоняет. Шкала, которую не рисуют (у объекта нет `value` или `max`),
/// подсказки не даёт.
fn tooltip_under<'a>(parts: &[Part<'a>], point: [f32; 2], world: &World) -> Option<Placed<'a>> {
    let mut blocking_overlay: Option<usize> = None;
    for part in parts.iter().rev() {
        match part {
            Part::BoardArea { rect } if contains(*rect, point) => return None,
            Part::Element(placed) if placed.contains(point) => {
                if placed.clip.is_some()
                    && blocking_overlay.is_some_and(|el| el > placed.key.element)
                {
                    continue;
                }
                if placed.element.tooltip().is_some()
                    && (!matches!(placed.element, Element::Bar { .. })
                        || bar_share(placed.element, placed.object, world).is_some())
                {
                    return Some(*placed);
                }
                if placed.element.blocks_board_below() {
                    blocking_overlay.get_or_insert(placed.key.element);
                }
            }
            _ => {}
        }
    }
    None
}

/// «Подсказка»: плашка под текст шириной `text_width` и строкой высотой `line_height` — посередине над
/// элементом, низом на `gap` выше его верха; сверху не помещается в окно `viewport` — под элементом на
/// том же `gap`; по ширине прижата внутрь окна.
pub fn tooltip_rect(
    element: [f32; 4],
    text_width: f32,
    line_height: f32,
    style: &TooltipStyle,
    viewport: [f32; 2],
) -> [f32; 4] {
    let width = text_width + 2.0 * style.padding[0];
    let height = line_height + 2.0 * style.padding[1];
    let centered = element[0] + (element[2] - width) / 2.0;
    let x = centered.min(viewport[0] - width).max(0.0);
    let above = element[1] - style.gap - height;
    let y = if above >= 0.0 {
        above
    } else {
        element[1] + element[3] + style.gap
    };
    [x, y, width, height]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rows_fit_whole_and_the_gap_counts_between_them() {
        assert_eq!(visible_rows(300.0, 64.0, 4.0), 4);
        assert_eq!(visible_rows(68.0, 64.0, 4.0), 1);
        assert_eq!(visible_rows(63.0, 64.0, 4.0), 0);
        assert_eq!(visible_rows(136.0, 64.0, 8.0), 2);
    }

    #[test]
    fn the_first_row_stays_between_the_start_and_the_last_screenful() {
        assert_eq!(first_row(0.0, 7, 4), 0);
        assert_eq!(first_row(2.0, 7, 4), 2);
        assert_eq!(first_row(9.0, 7, 4), 3);
        assert_eq!(first_row(1.0, 3, 4), 0);
        assert_eq!(first_row(-2.0, 7, 4), 0);
    }

    #[test]
    fn the_knob_centre_travels_between_half_a_knob_in_from_each_edge() {
        let rect = [100.0, 20.0, 400.0, 56.0];
        assert_eq!(slider_knob_center(rect, 40.0, 0), 120.0);
        assert_eq!(slider_knob_center(rect, 40.0, 50), 300.0);
        assert_eq!(slider_knob_center(rect, 40.0, 100), 480.0);
    }

    #[test]
    fn a_point_sets_the_volume_whose_knob_centre_it_is_and_the_edges_clamp() {
        let rect = [100.0, 20.0, 400.0, 56.0];
        assert_eq!(slider_value(rect, 40.0, 300.0), 50);
        assert_eq!(slider_value(rect, 40.0, 120.0), 0);
        assert_eq!(slider_value(rect, 40.0, 480.0), 100);
        assert_eq!(slider_value(rect, 40.0, -900.0), 0);
        assert_eq!(slider_value(rect, 40.0, 9000.0), 100);
        assert_eq!(slider_value(rect, 40.0, 120.0 + 3.6 * 7.0), 7);
    }

    #[test]
    fn a_knob_as_wide_as_the_slider_has_no_travel() {
        let rect = [0.0, 0.0, 40.0, 40.0];
        assert_eq!(slider_value(rect, 40.0, 20.0), 0);
        assert_eq!(slider_knob_center(rect, 40.0, 100), 20.0);
    }

    #[test]
    fn the_fill_ends_at_the_knob_centre_and_the_knob_sits_in_the_middle_of_the_height() {
        let (fill, knob) = slider_parts([100.0, 20.0, 400.0, 56.0], [40.0, 30.0], 50);
        assert_eq!(fill, [100.0, 20.0, 200.0, 56.0]);
        assert_eq!(knob, [280.0, 33.0, 40.0, 30.0]);
    }

    #[test]
    fn a_row_moves_only_after_a_whole_hundred_points_of_the_wheel() {
        let offset = |points: f64| points / SCROLL_POINTS_PER_ROW;
        assert_eq!(first_row(offset(60.0), 7, 4), 0);
        assert_eq!(first_row(offset(99.0), 7, 4), 0);
        assert_eq!(first_row(offset(100.0), 7, 4), 1);
        assert_eq!(first_row(offset(160.0), 7, 4), 1);
    }
}
