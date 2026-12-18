//! «Экраны и состояние» + «Интерфейс игры»: screens, their elements, and the mouse-driven state
//! machine that moves between them. The engine itself knows nothing about "menu" or "pause" —
//! only a screen's name, whether the world runs on it, and its list of elements.

use std::collections::{HashMap, HashSet};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

use super::game::Game;
use super::input::{
    BoardPanCapture, ButtonKey, DragCapture, MouseEvent, MouseState, UiEvent, UiQueue,
};
use super::interface::{self, Part, Placed, SCROLL_POINTS_PER_ROW};
use super::particles::Settings;
use super::property::{self, PropertyId, PropertyTable};
use super::rules::{Outcome, Selector};
use super::settings::{PlayerSettings, Toggle, Volume, key_name};
use super::value::{ImageId, PropKind, Value};
use super::world::World;

pub type ScreenId = usize;
pub type FontId = usize;
/// Index into `files.music`, in declaration order — «Звук»: a screen's `music`
/// field resolves its name to one of these at load time, the same way `font` resolves to `FontId`.
pub type MusicId = usize;

/// «Картинки» → «Где появляется картинка»: a panel or button's own fill is exactly one of these,
/// never both — checked at load time. Image and color are drawn the same way further down the
/// pipeline (a color fill is the atlas's white pixel, stretched and multiplied by the color), but
/// the data itself keeps them apart: a color fill's own alpha already carries opacity
/// (`#rrggbbaa`), so `opacity` only ever appears on the image side.
#[derive(Debug, Clone, Copy)]
pub enum Fill {
    Color([f32; 4]),
    Image { image: ImageId, opacity: f32 },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Anchor {
    TopLeft,
    Top,
    TopRight,
    Left,
    Center,
    Right,
    BottomLeft,
    Bottom,
    BottomRight,
}

impl Anchor {
    /// `(fx, fy)`: the fractional point on the window this anchor names — 0 for an edge on the
    /// near side, 1 for the far side, 0.5 for the midline. «Интерфейс игры» → «Раскладка». Also
    /// used by `core::world_elements` for the same nine points on an *object's* rectangle instead
    /// of the window's.
    pub(crate) fn fractions(self) -> (f32, f32) {
        match self {
            Anchor::TopLeft => (0.0, 0.0),
            Anchor::Top => (0.5, 0.0),
            Anchor::TopRight => (1.0, 0.0),
            Anchor::Left => (0.0, 0.5),
            Anchor::Center => (0.5, 0.5),
            Anchor::Right => (1.0, 0.5),
            Anchor::BottomLeft => (0.0, 1.0),
            Anchor::Bottom => (0.5, 1.0),
            Anchor::BottomRight => (1.0, 1.0),
        }
    }

    /// This anchor's own point on a rectangle at `position`/`size` — shared by
    /// `world_elements::element_top_left` (the point on an *object's* rectangle a world element
    /// centers on) and `render::atlas` (both the object's own anchor point and, at `position:
    /// [0, 0]`, the same fractional point on an own-size image's rectangle — «Картинки»,
    /// требования 8–9).
    pub(crate) fn point_on(self, position: [f32; 2], size: [f32; 2]) -> [f32; 2] {
        let (fx, fy) = self.fractions();
        [position[0] + fx * size[0], position[1] + fy * size[1]]
    }

    pub fn parse(s: &str) -> Option<Anchor> {
        Some(match s {
            "top_left" => Anchor::TopLeft,
            "top" => Anchor::Top,
            "top_right" => Anchor::TopRight,
            "left" => Anchor::Left,
            "center" => Anchor::Center,
            "right" => Anchor::Right,
            "bottom_left" => Anchor::BottomLeft,
            "bottom" => Anchor::Bottom,
            "bottom_right" => Anchor::BottomRight,
            _ => return None,
        })
    }

    /// «Картинки», требование 8: mirrors left and right, leaves an anchor on the vertical midline
    /// (`Top`/`Center`/`Bottom`) unchanged — `render::atlas::own_size_rect` uses this together with
    /// negating `offset.x` to place a `flip_x` object's own-size image.
    pub(crate) fn flip_x(self) -> Anchor {
        match self {
            Anchor::TopLeft => Anchor::TopRight,
            Anchor::TopRight => Anchor::TopLeft,
            Anchor::Left => Anchor::Right,
            Anchor::Right => Anchor::Left,
            Anchor::BottomLeft => Anchor::BottomRight,
            Anchor::BottomRight => Anchor::BottomLeft,
            other => other,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Align {
    Left,
    Center,
    Right,
}

impl Align {
    pub fn parse(s: &str) -> Option<Align> {
        Some(match s {
            "left" => Align::Left,
            "center" => Align::Center,
            "right" => Align::Right,
            _ => return None,
        })
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Placement {
    pub anchor: Anchor,
    pub offset: [f32; 2],
    pub size: [f32; 2],
}

impl Placement {
    /// The element's top-left corner in window pixels, given the window's current size.
    /// «Интерфейс игры» → «Раскладка».
    pub fn top_left(&self, viewport: [f32; 2]) -> [f32; 2] {
        let (fx, fy) = self.anchor.fractions();
        let x = if fx == 0.0 {
            self.offset[0]
        } else if fx == 1.0 {
            viewport[0] - self.size[0] - self.offset[0]
        } else {
            (viewport[0] - self.size[0]) / 2.0 + self.offset[0]
        };
        let y = if fy == 0.0 {
            self.offset[1]
        } else if fy == 1.0 {
            viewport[1] - self.size[1] - self.offset[1]
        } else {
            (viewport[1] - self.size[1]) / 2.0 + self.offset[1]
        };
        [x, y]
    }

    pub fn contains(&self, viewport: [f32; 2], point: [f32; 2]) -> bool {
        let [x, y] = self.top_left(viewport);
        point[0] >= x && point[0] < x + self.size[0] && point[1] >= y && point[1] < y + self.size[1]
    }
}

/// One piece of a `text` field after parsing: literal characters, or a `{object.prop}`
/// substitution naming an object by its `name` property and one of its properties.
#[derive(Debug, Clone)]
pub enum TextPart {
    Literal(String),
    Value {
        object_name: String,
        prop: PropertyId,
    },
    /// «Интерфейс игры» → «Элемент при объекте»: `{свойство}` без имени объекта — свойство объекта
    /// элемента с `for` или строки списка.
    Own(PropertyId),
    /// «Выбор»: `{choice:<таблица>}` или `{choice:<таблица>.<поле>}`.
    Choice(ChoiceRef),
    /// «Настройки на экране»: `{setting:music_volume}` и `{setting:sound_volume}` — громкость числом.
    Setting(Volume),
}

/// «Интерфейс игры» → «Выбор»: что выбранное в группе подставляется — имя места или поле его строки в таблице.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChoiceRef {
    pub group: String,
    pub field: Option<String>,
}

/// «Выбор»: строки таблицы данных группы по ключу, а в строке — поля, уже записанные текстом.
pub type ChoiceTable = HashMap<String, HashMap<String, String>>;

/// «Выбор»: выбранные места групп на странице и таблицы, по которым подставляются поля их строк.
#[derive(Debug, Clone, Copy)]
pub struct Choices<'a> {
    tables: &'a HashMap<String, ChoiceTable>,
    chosen: &'a HashMap<String, String>,
    preview: Option<(&'a str, &'a str)>,
    /// Подстановка `{setting:…}` берёт громкость отсюда.
    settings: &'a PlayerSettings,
}

impl<'a> Choices<'a> {
    #[cfg(target_arch = "wasm32")]
    pub(crate) fn with_preview(self, group: &'a str, place: &'a str) -> Self {
        Self {
            preview: Some((group, place)),
            ..self
        }
    }

    /// «Настройки на экране»: громкость для подстановки `{setting:…}`.
    pub fn volume(&self, volume: Volume) -> u8 {
        self.settings.volume(volume)
    }

    /// Имя выбранного места группы или поле его строки; `None` — ничего не выбрано или у строки нет поля.
    pub fn text(&self, choice: &ChoiceRef) -> Option<&'a str> {
        let place = match self.preview {
            Some((group, place)) if group == choice.group => place,
            _ => self.chosen.get(&choice.group)?,
        };
        match &choice.field {
            None => Some(place),
            Some(field) => self
                .tables
                .get(&choice.group)?
                .get(place)?
                .get(field)
                .map(String::as_str),
        }
    }

    /// Номер картинки из `names`, которую называет подстановка; нет выбора, поле пусто или картинки с
    /// таким именем нет — `None`.
    pub fn image(&self, choice: &ChoiceRef, names: &[String]) -> Option<ImageId> {
        let name = self.text(choice).filter(|name| !name.is_empty())?;
        names.iter().position(|declared| declared == name)
    }
}

/// «Выбор»: места экрана, которые горят, как под курсором, — то, над чем курсор, и выбранные.
#[derive(Debug, Clone, Default)]
pub struct Lit {
    hover: Option<usize>,
    chosen: Vec<usize>,
}

impl Lit {
    /// Горит только место под курсором, выбранных нет.
    pub fn over(hover: Option<usize>) -> Lit {
        Lit {
            hover,
            chosen: Vec::new(),
        }
    }

    pub fn contains(&self, place: usize) -> bool {
        self.hover == Some(place) || self.chosen.contains(&place)
    }

    /// Место выбрано: оно горит и без курсора.
    pub fn is_held(&self, place: usize) -> bool {
        self.chosen.contains(&place)
    }
}

/// «Интерфейс игры» → «Текст»: resolves every `{object.prop}` substitution against `world`,
/// finding the object by its `name` property (the one with the lowest id wins if several share
/// a name) — literal text passes through unchanged. A named object that doesn't currently exist
/// substitutes empty, not an error: it can legitimately have been deleted mid-partie.
pub fn format_text(parts: &[TextPart], world: &World, properties: &PropertyTable) -> String {
    format_text_for(parts, world, properties, None)
}

/// То же для элемента при объекте `own`: `{свойство}` без имени берёт свойство этого объекта.
pub fn format_text_for(
    parts: &[TextPart],
    world: &World,
    properties: &PropertyTable,
    own: Option<u32>,
) -> String {
    format_text_with(parts, world, properties, own, None)
}

/// То же с выбором страницы: `{choice:…}` подставляется из `choices`, без него — пусто.
pub fn format_text_with(
    parts: &[TextPart],
    world: &World,
    properties: &PropertyTable,
    own: Option<u32>,
    choices: Option<Choices<'_>>,
) -> String {
    let mut out = String::new();
    for part in parts {
        match part {
            TextPart::Literal(s) => out.push_str(s),
            TextPart::Value { object_name, prop } => {
                if let Some(id) = find_named_object(world, object_name) {
                    out.push_str(&format_property(world, id, *prop, properties));
                }
            }
            TextPart::Own(prop) => {
                if let Some(id) = own {
                    out.push_str(&format_property(world, id, *prop, properties));
                }
            }
            TextPart::Choice(choice) => {
                if let Some(text) = choices.and_then(|choices| choices.text(choice)) {
                    out.push_str(text);
                }
            }
            TextPart::Setting(volume) => {
                if let Some(choices) = choices {
                    out.push_str(&choices.volume(*volume).to_string());
                }
            }
        }
    }
    out
}

fn find_named_object(world: &World, name: &str) -> Option<u32> {
    world
        .ids()
        .find(|&id| world.text(id, property::NAME) == Some(name))
}

/// «Числа печатаются как есть» — целые без дробной части, дробные со своей. `{}` на `f64`
/// already omits a trailing `.0`, so no special-casing is needed here. `pub(crate)` — «Надписи и
/// полоски в мире», требование 9: `core::world_elements` formats a label's own substitution with
/// this exact function, not a second copy of it.
pub(crate) fn format_property(
    world: &World,
    id: u32,
    prop: PropertyId,
    properties: &PropertyTable,
) -> String {
    match properties.kind(prop) {
        PropKind::Number => world
            .number_like(id, prop)
            .map(|n| format!("{n}"))
            .unwrap_or_default(),
        // «Значение свойства вида "время" подставляется в секундах» — переведено обратно из
        // шагов, в которых оно хранится внутри движка.
        PropKind::Time => world
            .time(id, prop)
            .map(|steps| format!("{}", steps as f64 / 60.0))
            .unwrap_or_default(),
        PropKind::Timer => world
            .timer(id, prop)
            .map(|steps| format!("{}", steps as f64 / 60.0))
            .unwrap_or_default(),
        PropKind::Rotation => world
            .rotation(id, prop)
            .map(|r| format!("{}", r.angle()))
            .unwrap_or_default(),
        PropKind::Shape => world
            .shape(id, prop)
            .map(|shape| shape.as_str().to_string())
            .unwrap_or_default(),
        PropKind::Flag => {
            if world.flag(id, prop) {
                "да".to_string()
            } else {
                String::new()
            }
        }
        PropKind::Text => world.text(id, prop).unwrap_or_default().to_string(),
        PropKind::Vec2
        | PropKind::Color
        | PropKind::Layer
        | PropKind::Grid
        | PropKind::Keys
        | PropKind::Image
        | PropKind::ImageList
        | PropKind::FollowMouse
        | PropKind::OnClick
        | PropKind::Hold
        | PropKind::Outfit => String::new(),
    }
}

/// «Начальные значения у new_game»: значение из файла или подстановка выбора, строка целиком.
#[derive(Debug, Clone, PartialEq)]
pub enum InitialValue {
    Fixed(Value),
    /// «Выбор»: имя выбранного места или поле его строки; ничего не выбрано — значение не пишется.
    Choice(ChoiceRef),
}

/// Index into `ScreensConfig::initial_values` — «Экраны и состояние» → «Начальные значения у
/// new_game», требование 29: `new_game`'s optional third element, one set per distinct list a
/// button or a screen key declares.
pub type InitialValuesId = usize;

/// Номер вызова функции кода в `ScreensConfig::runs`.
pub type RunId = usize;

/// `["run", "<функция>"]` кнопки или клавиши экрана: какую функцию кода вызвать и как назвать место в
/// ошибке — «экран "main", кнопка "Взять"».
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RunCall {
    pub function: String,
    pub origin: String,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum ButtonCommand {
    ShowScreen(ScreenId),
    NewGame(ScreenId, Option<InitialValuesId>),
    Resume,
    Quit,
    /// «Звук» → «Два вида звука»: touches no world property, so it needs
    /// none of `apply_command`'s screen-switching machinery — just flips `ScreenState`'s own
    /// `sound_enabled`.
    ToggleSound,
    /// «Экраны и состояние» → «Команды»: вызывает функцию кода игры с объектом кнопки.
    Run(RunId),
    /// «Экраны и состояние» → «Команды»: выход из игры — мир уничтожается, страница уходит к списку игр
    /// (в редакторе партия останавливается, как «Стоп»).
    Exit,
    /// «Настройки игрока»: убирает все замены клавиш игрока.
    ResetKeys,
    /// Масштабирует доску `element` на активном экране в `factor` раз вокруг середины.
    BoardZoom {
        element: usize,
        factor: f32,
    },
    /// Сбрасывает доску `element` на активном экране в начальные `default_pan` и `default_zoom`.
    BoardReset {
        element: usize,
    },
}

/// Сетка фона доски в её координатах.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BoardGrid {
    pub step: f32,
    pub color: [f32; 4],
    pub line_width: f32,
}

/// Связи между точками на доске по отбору объектов.
#[derive(Debug, Clone)]
pub struct BoardLinks {
    pub for_: Selector,
    pub from_x: PropertyId,
    pub from_y: PropertyId,
    pub to_x: PropertyId,
    pub to_y: PropertyId,
    pub width: f32,
    pub outline_width: f32,
    pub outline_color: [f32; 4],
    pub color: [f32; 4],
    pub color_dashed: [f32; 4],
    pub dashed_flag: Option<PropertyId>,
    pub dash: f32,
    pub gap: f32,
}

/// Текущее положение и масштаб доски: координата доски в середине её окна и масштаб.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BoardView {
    pub pan: [f32; 2],
    pub zoom: f32,
}

/// Двумерная доска с перетаскиванием и масштабированием: сетка, связи и узлы по отбору `for_`.
#[derive(Debug, Clone)]
pub struct Board {
    pub name: Option<String>,
    pub placement: Placement,
    pub zoom: [f32; 2],
    pub default_zoom: f32,
    pub default_pan: [f32; 2],
    pub pan_bounds: Option<[f32; 4]>,
    pub grid: Option<BoardGrid>,
    pub links: Option<BoardLinks>,
    pub for_: Selector,
    pub x: PropertyId,
    pub y: PropertyId,
    pub item: Vec<Element>,
}

impl Board {
    pub fn clamp_zoom(&self, zoom: f32) -> f32 {
        zoom.clamp(self.zoom[0], self.zoom[1])
    }

    pub fn clamp_pan(&self, pan: [f32; 2]) -> [f32; 2] {
        match self.pan_bounds {
            Some([min_x, min_y, max_x, max_y]) => {
                [pan[0].clamp(min_x, max_x), pan[1].clamp(min_y, max_y)]
            }
            None => pan,
        }
    }

    pub fn default_view(&self) -> BoardView {
        BoardView {
            pan: self.clamp_pan(self.default_pan),
            zoom: self.clamp_zoom(self.default_zoom),
        }
    }
}

#[derive(Debug, Clone)]
pub struct ButtonDrag {
    pub image: ImageRef,
    pub size: [f32; 2],
    pub targets: Vec<(usize, RunId)>,
}

/// Элемент экрана. Панель, надпись и кнопка вне строки списка могут иметь отбор `for_` — «Элемент при
/// объекте»: пока объекта отбора нет, элемента нет. Внутри `row` списка `for_` пуст, а `placement` —
/// сдвиг и размер от левого верхнего угла строки.
#[derive(Debug, Clone)]
pub enum Element {
    Panel {
        placement: Placement,
        fill: PanelFill,
        /// «Картинки» → «Растягивание рамки»: толщина рамки картинки с полями `slice` на экране.
        image_scale: f32,
        /// «Подсказка»: текст, всплывающий над элементом.
        tooltip: Option<Vec<TextPart>>,
        for_: Option<Selector>,
        /// «Наведение»: имя места наведения.
        name: Option<String>,
        /// «Выбор»: группа, в которой щелчок по панели выбирает её место.
        choose: Option<String>,
        /// «Наведение»: номер элемента экрана — места, пока курсор над которым панель рисуется.
        show_on_hover: Option<usize>,
        /// «Наведение», «Видео на панели»: номер места, пока курсор над которым видео панели идёт вперёд.
        play_on_hover: Option<usize>,
        /// «Видео на панели»: секунда ролика, где поза та же, что на последнем кадре; `None` — назад играет весь ролик.
        rest_at: Option<f32>,
        /// «Видео на панели»: ролик покоя — видео по кругу, которое панель показывает вместо своего, пока то стоит
        /// на первом кадре без курсора.
        idle: Option<ImageId>,
        /// «Ветер и частицы» → «На экране»: свойства частиц панели; `Some` — панель названа источником,
        /// даже если ни один эффект не включён.
        particles: Option<Settings>,
        when_save: Option<bool>,
    },
    Label {
        placement: Placement,
        text: Vec<TextPart>,
        font: FontId,
        font_size: f32,
        color: [f32; 4],
        align: Align,
        /// «Текст»: перенос по словам по ширине элемента, строки сверху.
        wrap: bool,
        for_: Option<Selector>,
        /// «Наведение»: номер элемента экрана — места, пока курсор над которым надпись рисуется.
        show_on_hover: Option<usize>,
        show_on_pointer: Option<usize>,
        when_save: Option<bool>,
    },
    Button {
        placement: Placement,
        text: Vec<TextPart>,
        font: FontId,
        font_size: f32,
        text_color: [f32; 4],
        fill: Fill,
        fill_hover: Fill,
        fill_pressed: Fill,
        /// Одна на все три вида кнопки.
        image_scale: f32,
        tooltip: Option<Vec<TextPart>>,
        on_click: ButtonCommand,
        on_hover: Option<RunId>,
        on_leave: Option<RunId>,
        drag: Option<Box<ButtonDrag>>,
        for_: Option<Selector>,
        /// «Наведение»: имя места наведения.
        name: Option<String>,
        /// «Выбор»: группа, в которой щелчок по кнопке выбирает её место.
        choose: Option<String>,
        /// «Выбор»: группа, пока в которой ничего не выбрано, кнопка заперта.
        needs_choice: Option<String>,
        /// «Выбор»: цвет подписи запертой кнопки; без него — `text_color` с прозрачностью 45 %.
        text_color_disabled: Option<[f32; 4]>,
        when_save: Option<bool>,
    },
    /// «Шкала»: подложка на весь прямоугольник и заливка от левого края на долю `value / max`
    /// объекта элемента — объекта отбора `for_` или строки списка.
    Bar {
        placement: Placement,
        value: PropertyId,
        max: MaxSpec,
        fill: Fill,
        back: Option<Fill>,
        /// «Шкала» → «След потери»: вид следа, `None` — следа нет.
        trail: Option<Fill>,
        image_scale: f32,
        tooltip: Option<Vec<TextPart>>,
        for_: Option<Selector>,
    },
    /// «Список»: строка `row` на каждый живой объект отбора `for_`.
    List {
        placement: Placement,
        for_: Selector,
        row_height: f32,
        columns: usize,
        gap: f32,
        sort_by: Option<PropertyId>,
        descending: bool,
        row: Vec<Element>,
        scroll_color: [f32; 4],
    },
    /// Двумерная доска с перетаскиванием и масштабированием.
    Board(Box<Board>),
    /// «Настройки на экране»: ползунок громкости — полоса, заливка до середины бегунка и бегунок.
    Slider {
        placement: Placement,
        setting: Volume,
        track: Option<Fill>,
        fill: Option<Fill>,
        knob: Fill,
        knob_size: [f32; 2],
        /// Толщина рамки картинок полосы и заливки.
        image_scale: f32,
        /// «Наведение»: имя места наведения.
        name: Option<String>,
    },
    /// «Настройки на экране»: переключатель настройки, рисует `on` или `off` по её значению.
    Switch {
        placement: Placement,
        setting: Toggle,
        on: Fill,
        off: Fill,
        name: Option<String>,
    },
    /// «Настройки на экране»: клавиша игры и название клавиши игрока, которая на ней стоит.
    Key {
        placement: Placement,
        key: String,
        font: FontId,
        font_size: f32,
        text_color: [f32; 4],
        waiting_text: String,
        /// Цвет `waiting_text`; без него — `text_color`.
        waiting_color: Option<[f32; 4]>,
        fill: Option<Fill>,
        name: Option<String>,
    },
}

impl Element {
    pub fn placement(&self) -> &Placement {
        match self {
            Element::Panel { placement, .. }
            | Element::Label { placement, .. }
            | Element::Button { placement, .. }
            | Element::Bar { placement, .. }
            | Element::List { placement, .. }
            | Element::Slider { placement, .. }
            | Element::Switch { placement, .. }
            | Element::Key { placement, .. } => placement,
            Element::Board(board) => &board.placement,
        }
    }

    /// «Подсказка»: текст подсказки панели, кнопки или шкалы; у надписи, списка и доски её нет.
    pub fn tooltip(&self) -> Option<&[TextPart]> {
        match self {
            Element::Panel { tooltip, .. }
            | Element::Button { tooltip, .. }
            | Element::Bar { tooltip, .. } => tooltip.as_deref(),
            Element::Label { .. }
            | Element::List { .. }
            | Element::Board(_)
            | Element::Slider { .. }
            | Element::Switch { .. }
            | Element::Key { .. } => None,
        }
    }

    /// Панели, надписи и кнопки элемента: он сам или элементы строки списка / узла доски.
    pub fn leaves(&self) -> impl Iterator<Item = &Element> {
        let (single, row) = match self {
            Element::List { row, .. } => (None, row.as_slice()),
            Element::Board(board) => (None, board.item.as_slice()),
            other => (Some(other), &[][..]),
        };
        single.into_iter().chain(row)
    }

    /// Имя доски, если элемент — `Element::Board` с `name`.
    pub fn board_name(&self) -> Option<&str> {
        match self {
            Element::Board(board) => board.name.as_deref(),
            _ => None,
        }
    }

    /// «Наведение»: имя места наведения панели, кнопки, ползунка, переключателя или клавиши.
    pub fn place_name(&self) -> Option<&str> {
        match self {
            Element::Panel { name, .. }
            | Element::Button { name, .. }
            | Element::Slider { name, .. }
            | Element::Switch { name, .. }
            | Element::Key { name, .. } => name.as_deref(),
            _ => None,
        }
    }

    /// «Наведение»: место, пока курсор над которым панель или надпись рисуется; без него рисуется всегда.
    pub fn show_on_hover(&self) -> Option<usize> {
        match self {
            Element::Panel { show_on_hover, .. } | Element::Label { show_on_hover, .. } => {
                *show_on_hover
            }
            _ => None,
        }
    }

    pub fn show_on_pointer(&self) -> Option<usize> {
        match self {
            Element::Label {
                show_on_pointer, ..
            } => *show_on_pointer,
            _ => None,
        }
    }

    /// «Выбор»: группа, в которой щелчок по панели или кнопке выбирает её место.
    pub fn choose(&self) -> Option<&str> {
        match self {
            Element::Panel { choose, .. } | Element::Button { choose, .. } => choose.as_deref(),
            _ => None,
        }
    }

    /// «Выбор»: группа, пока в которой ничего не выбрано, кнопка заперта.
    pub fn needs_choice(&self) -> Option<&str> {
        match self {
            Element::Button { needs_choice, .. } => needs_choice.as_deref(),
            _ => None,
        }
    }

    /// «Наведение», «Выбор»: рисуется ли элемент при текущем наведении и выборе.
    pub fn visible_over(&self, lit: &Lit) -> bool {
        if let Some(target) = self.show_on_pointer() {
            return lit.hover == Some(target);
        }
        self.show_on_hover()
            .is_none_or(|target| lit.contains(target))
    }

    /// «Наведение», «Видео на панели»: место, пока курсор над которым видео панели идёт вперёд.
    pub fn play_on_hover(&self) -> Option<usize> {
        match self {
            Element::Panel { play_on_hover, .. } => *play_on_hover,
            _ => None,
        }
    }

    /// «Ветер и частицы» → «На экране»: свойства частиц панели-источника.
    pub fn particles(&self) -> Option<&Settings> {
        match self {
            Element::Panel { particles, .. } => particles.as_ref(),
            _ => None,
        }
    }

    /// «Интерфейс игры» → «Мышь»: панель-источник частиц без `name` прозрачна для мыши — туча пуха не
    /// отнимает курсор у героев под ней. С `name` панель — место наведения, как всякая.
    pub fn passes_mouse(&self) -> bool {
        self.particles().is_some() && self.place_name().is_none()
    }

    pub(crate) fn blocks_board_below(&self) -> bool {
        matches!(
            self,
            Element::Button { .. }
                | Element::Slider { .. }
                | Element::Switch { .. }
                | Element::Key { .. }
        ) || matches!(
            self,
            Element::Panel {
                show_on_hover: None,
                ..
            } if !self.passes_mouse()
        )
    }

    /// Отбор `for` элемента при объекте; у списка свой отбор строк, он не в счёт.
    pub fn selector(&self) -> Option<&Selector> {
        match self {
            Element::Panel { for_, .. }
            | Element::Label { for_, .. }
            | Element::Button { for_, .. }
            | Element::Bar { for_, .. } => for_.as_ref(),
            Element::List { .. }
            | Element::Board(_)
            | Element::Slider { .. }
            | Element::Switch { .. }
            | Element::Key { .. } => None,
        }
    }

    pub fn when_save(&self) -> Option<bool> {
        match self {
            Element::Panel { when_save, .. }
            | Element::Label { when_save, .. }
            | Element::Button { when_save, .. } => *when_save,
            Element::Bar { .. }
            | Element::List { .. }
            | Element::Board(_)
            | Element::Slider { .. }
            | Element::Switch { .. }
            | Element::Key { .. } => None,
        }
    }
}

/// «Экраны и состояние» → «Клавиши экрана»: name-to-command, the same five commands as
/// `on_click`. A key named here never reaches the world, on either press or release.
pub type ScreenKeyTable = HashMap<String, ButtonCommand>;

#[derive(Debug, Clone)]
pub struct Book {
    pub group: String,
    pub binding: ImageId,
    pub tabs: ImageId,
    pub tab_area: Placement,
    pub spine: f32,
    pub leaf: Placement,
    pub bookmarks: Vec<Bookmark>,
}

#[derive(Debug, Clone)]
pub struct Bookmark {
    pub place: String,
    pub spread: ImageId,
}

impl Book {
    pub fn selected(&self, state: &ScreenState) -> Option<usize> {
        state.chosen(&self.group).and_then(|place| {
            self.bookmarks
                .iter()
                .position(|bookmark| bookmark.place == place)
        })
    }

    pub(crate) fn is_left(&self, place: &str, selected: usize) -> bool {
        self.bookmarks[..selected]
            .iter()
            .any(|bookmark| bookmark.place == place)
    }
}

#[derive(Debug, Clone)]
pub struct Screen {
    pub name: String,
    pub world_runs: bool,
    pub stretch_ui: bool,
    pub elements: Vec<Element>,
    pub keys: ScreenKeyTable,
    pub on_enter: Option<RunId>,
    pub default_choices: Vec<(String, String)>,
    pub book: Option<Book>,
    /// «Звук» → «Два вида звука»: `None` is silence, same as the pause screen.
    pub music: Option<MusicId>,
    /// «Ветер и частицы» → «На экране»: клетка экрана — сколько точек `screens.json` в одной клетке частиц;
    /// `None`, когда у экрана её нет (частиц на нём тогда быть не может).
    pub cell_pixels: Option<f64>,
    /// «Ветер и частицы» → «На экране»: ровный ветер частиц экрана, клеток экрана в секунду.
    pub wind: [f64; 2],
}

#[derive(Debug, Clone, Default)]
pub struct ScreensConfig {
    pub screens: Vec<Screen>,
    pub start_screen: ScreenId,
    pub win_screen: Option<ScreenId>,
    pub loss_screen: Option<ScreenId>,
    /// «Начальные значения у new_game», требование 29: every distinct value list a `new_game`
    /// command declares, indexed by `InitialValuesId`.
    pub initial_values: Vec<Vec<(String, PropertyId, InitialValue)>>,
    /// «Выбор»: таблицы групп выбора, которые читают экраны, — поля строк текстом.
    pub choices: HashMap<String, ChoiceTable>,
    /// «Настройки игрока»: клавиши игры — все клавиши из привязок `keys` объектов `scene.json`, по алфавиту.
    pub game_keys: Vec<String>,
    /// «Надписи и полоски в мире», требование 1: the optional `world_elements` list, in file
    /// order — empty when `screens.json` names none.
    pub world_elements: Vec<WorldElement>,
    /// `["run", ...]` кнопок и клавиш экранов: `ButtonCommand::Run` называет вызов по номеру.
    pub runs: Vec<RunCall>,
    /// «Подсказка»: вид подсказок, один на игру; `None`, когда блока `tooltip` в `screens.json` нет.
    pub tooltip: Option<TooltipStyle>,
    /// «Раскладка экрана»: размер окна, под который расставлены элементы экранов; `None` — точка в точку.
    pub ui_reference: Option<[f32; 2]>,
}

/// «Подсказка»: блок `tooltip` в `screens.json`.
#[derive(Debug, Clone, Copy)]
pub struct TooltipStyle {
    pub fill: Fill,
    pub image_scale: f32,
    pub font: FontId,
    pub font_size: f32,
    pub text_color: [f32; 4],
    /// `[по бокам, сверху и снизу]`.
    pub padding: [f32; 2],
    /// Расстояние от элемента.
    pub gap: f32,
    /// Секунды времени окна до появления.
    pub delay: f64,
}

/// «Раскладка экрана»: во сколько раз интерфейс экранов крупнее точек `screens.json` и какого размера
/// окно в этих точках.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct UiFrame {
    pub scale: [f32; 2],
    pub viewport: [f32; 2],
}

impl UiFrame {
    /// Точка окна в точках `screens.json`.
    pub fn point(&self, window_point: [f32; 2]) -> [f32; 2] {
        [
            window_point[0] / self.scale[0],
            window_point[1] / self.scale[1],
        ]
    }
}

impl ScreensConfig {
    /// «Видео на панели»: картинки-видео, которые играют панели с `play_on_hover`.
    pub fn panel_videos(&self) -> Vec<ImageId> {
        self.panel_video_images(true, |_| true)
    }

    /// «Видео на панели»: картинки-видео, которые панели крутят по кругу, — без `play_on_hover`, и ролики
    /// покоя `idle`. `is_video` говорит, какая картинка игры видео: экран этого не знает.
    pub fn loop_videos(&self, is_video: impl Fn(ImageId) -> bool) -> Vec<ImageId> {
        let mut videos = self.panel_video_images(false, &is_video);
        for element in self.screens.iter().flat_map(|screen| &screen.elements) {
            if let Element::Panel {
                idle: Some(idle), ..
            } = element
                && !videos.contains(idle)
            {
                videos.push(*idle);
            }
        }
        for image in self.choice_panel_images() {
            if is_video(image) && !videos.contains(&image) {
                videos.push(image);
            }
        }
        videos
    }

    /// «Выбор»: картинки и видео, которые подстановки `image: "{choice:…}"` панелей называют в строках таблиц.
    pub fn choice_panel_images(&self) -> Vec<ImageId> {
        let mut images = Vec::new();
        for element in self.screens.iter().flat_map(|screen| &screen.elements) {
            if let Element::Panel {
                fill: PanelFill::Choice { choice, names, .. },
                ..
            } = element
            {
                for image in self.choice_images(choice, names) {
                    if !images.contains(&image) {
                        images.push(image);
                    }
                }
            }
        }
        images
    }

    /// «Выбор»: картинки, которые подстановка `choice` называет в какой-нибудь строке таблицы группы, в порядке
    /// номеров картинок — строки таблицы лежат без порядка.
    pub fn choice_images(&self, choice: &ChoiceRef, names: &[String]) -> Vec<ImageId> {
        let Some(table) = self.choices.get(&choice.group) else {
            return Vec::new();
        };
        let mut images: Vec<ImageId> = table
            .iter()
            .filter_map(|(place, fields)| match &choice.field {
                None => Some(place),
                Some(field) => fields.get(field),
            })
            .filter_map(|name| names.iter().position(|declared| declared == name))
            .collect();
        images.sort_unstable();
        images.dedup();
        images
    }

    fn panel_video_images(
        &self,
        on_hover: bool,
        is_video: impl Fn(ImageId) -> bool,
    ) -> Vec<ImageId> {
        let mut videos = Vec::new();
        for element in self.screens.iter().flat_map(|screen| &screen.elements) {
            if let Element::Panel {
                fill: PanelFill::Fixed(Fill::Image { image, .. }),
                play_on_hover,
                ..
            } = element
                && play_on_hover.is_some() == on_hover
                && is_video(*image)
                && !videos.contains(image)
            {
                videos.push(*image);
            }
        }
        videos
    }

    /// С `ui_reference` интерфейс вписывается в окно. `stretch_ui` масштабирует каждую ось отдельно.
    pub fn ui_frame(&self, screen: ScreenId, window: [f32; 2]) -> UiFrame {
        let Some(reference) = self.ui_reference else {
            return UiFrame {
                scale: [1.0; 2],
                viewport: window,
            };
        };
        let scale = [window[0] / reference[0], window[1] / reference[1]];
        if self.screens[screen].stretch_ui {
            return UiFrame {
                scale,
                viewport: reference,
            };
        }
        let scale = scale[0].min(scale[1]);
        UiFrame {
            scale: [scale; 2],
            viewport: window.map(|side| side / scale),
        }
    }
}

/// «Надписи и полоски в мире», требование 6: one `{property}` substitution over a world element's
/// *own* object — unlike a screen's `TextPart`, this never names an object, only a property of
/// whichever object the element is drawn over.
#[derive(Debug, Clone)]
pub enum WorldTextPart {
    Literal(String),
    Value(PropertyId),
}

/// «Надписи и полоски в мире», требование 51: a `bar`'s `max` — a positive constant or a
/// `number`-kind property, resolved once at load time the same way `value` already is.
#[derive(Debug, Clone, Copy)]
pub enum MaxSpec {
    Const(f32),
    Property(PropertyId),
}

/// «Надписи и полоски в мире», требование 5: `color`/`back_color` — a plain color, or a color
/// picked from a list by a `number`-kind property, exactly the way a rule's `add`/`set` picks a
/// number from `{table, by}» → [[Правила игры]].
#[derive(Debug, Clone)]
pub enum WorldColor {
    Solid([f32; 4]),
    Table {
        colors: Vec<[f32; 4]>,
        by: PropertyId,
    },
}

/// «Надписи, полоски и картинки в мире», требование 1: какую картинку рисует `image` — названную в
/// `files.images` сразу или ту, чьё имя хранит свойство самого объекта (`{свойство}`).
#[derive(Debug, Clone)]
pub enum ImageRef {
    Fixed(ImageId),
    /// `names` — имена `files.images` в порядке `ImageId`: имя из свойства ищется среди них.
    Own {
        property: PropertyId,
        names: Arc<[String]>,
    },
}

impl ImageRef {
    /// Требование 3: у объекта нет свойства, оно пустое или называет картинку, которой нет, — `None`.
    pub fn resolve(&self, world: &World, id: u32, properties: &PropertyTable) -> Option<ImageId> {
        match self {
            ImageRef::Fixed(image) => Some(*image),
            ImageRef::Own { property, names } => {
                let name = format_property(world, id, *property, properties);
                names.iter().position(|declared| *declared == name)
            }
        }
    }
}

/// Заливка панели: цвет или картинка из `files.images` — или «Элемент при объекте»: картинка, чьё имя
/// хранит строковое свойство объекта элемента (`image: "{свойство}"` у панели строки списка или с `for`).
#[derive(Debug, Clone)]
pub enum PanelFill {
    Fixed(Fill),
    /// `image` — всегда `ImageRef::Own`. Нет свойства, оно пустое, называет картинку, которой нет, или
    /// картинку, которую панель не берёт (видео, `frame_by`, `size`), — панели не видно.
    Own {
        image: ImageRef,
        opacity: f32,
    },
    /// «Выбор»: `image: "{choice:<таблица>.<поле>}"` — картинка или видео, чьё имя берётся у выбранного места.
    /// Ничего не выбрано, поле пустое или называет картинку, которой нет, — панели не видно.
    Choice {
        choice: ChoiceRef,
        /// Имена `files.images` в порядке `ImageId`.
        names: Arc<[String]>,
        opacity: f32,
    },
}

#[derive(Debug, Clone)]
pub enum WorldElementKind {
    Label {
        text: Vec<WorldTextPart>,
        font: FontId,
        font_size: f32,
        align: Align,
    },
    Bar {
        value: PropertyId,
        max: MaxSpec,
        /// Картинка заливки; с ней `WorldElement::color` не читается, как у `Image`.
        image: Option<ImageId>,
        back: Option<Fill>,
        /// «Шкала» → «След потери»: вид следа, `None` — следа нет.
        trail: Option<Fill>,
    },
    Image {
        image: ImageRef,
    },
}

/// «Надписи и полоски в мире», требования 1–17: one entry of `screens.json`'s `world_elements`
/// list, fully resolved — drawn over every live object `for_` selects. `placement` is the same
/// `anchor`/`offset`/`size` a screen element carries, but read differently: `core::world_elements`
/// centers the element on the anchor point of the *object's own rectangle*, offset by `offset`,
/// rather than hugging a corner of the window.
#[derive(Debug, Clone)]
pub struct WorldElement {
    pub for_: Selector,
    pub placement: Placement,
    /// У `image` и у `bar` с картинкой заливки не читается: картинка цвета не имеет.
    pub color: WorldColor,
    pub kind: WorldElementKind,
}

/// Активный экран, цепочка возвратов для `resume` — «Экраны и состояние» → «Цепочка возвратов» — и настройки игрока.
#[derive(Debug, Clone)]
pub struct ScreenState {
    active: ScreenId,
    /// Экраны, с которых пришли, от самого раннего к самому позднему.
    returns: Vec<ScreenId>,
    /// «Звук» → «Два вида звука»: belongs to the circle, next
    /// to the active screen, not to the world — `new_game`/`quit` don't touch it, and it starts
    /// `true` on every load, since the engine keeps no storage for it at all.
    sound_enabled: bool,
    /// «Настройки игрока»: громкость и замены клавиш. Мир и шаг их не читают, `new_game` и `quit` не трогают.
    settings: PlayerSettings,
    /// Каково окно на деле — об этом сообщает страница.
    fullscreen: bool,
    /// Переключатель полного экрана нажат — страница разворачивает или сворачивает окно.
    fullscreen_requested: bool,
    /// Громкость или замены сменились — страница сохраняет их.
    settings_changed: bool,
    /// «Настройки на экране»: клавиша игры, для которой ждут нажатие клавиши игрока.
    awaiting_key: Option<String>,
    /// Клавиши, нажатие которых забрало ожидание: их отпускание команд экрана не запускает.
    absorbed_keys: HashSet<String>,
    /// «Список»: на сколько строк прокручен каждый список — по экрану и номеру его элемента. Новая
    /// партия сбрасывает прокрутку.
    scrolls: HashMap<(ScreenId, usize), ListScroll>,
    /// Вид каждой доски `(pan, zoom)` — по экрану и номеру её элемента. Сбрасывается при `new_game`/`quit`.
    boards: HashMap<(ScreenId, usize), BoardView>,
    /// «Экраны и состояние» → «Команды»: `exit` сработал — игра просит страницу уйти к списку игр.
    exit_requested: bool,
    /// «Выбор»: выбранное место каждой группы выбора. Принадлежит странице, а не партии и не экрану: смена
    /// экрана, `new_game` и `quit` его сохраняют, а начальный выбор экрана заполняет свободные группы.
    chosen: HashMap<String, String>,
    book_page: Option<usize>,
    /// Номер последнего открытия экрана: частицы и видео экрана начинаются заново при каждом открытии, и
    /// номер говорит об этом, даже когда экран открыт заново между двумя кадрами.
    opened: u64,
    entered: bool,
    pointer: bool,
    callback_hover: Option<CallbackHover>,
    suppress_hover: bool,
    has_save: bool,
}

#[derive(Debug, Clone, Copy)]
struct CallbackHover {
    screen: ScreenId,
    key: ButtonKey,
    leave: Option<RunId>,
}

/// Следующий свободный номер открытия для нового `ScreenState`: у каждого состояния свой отрезок номеров, так что
/// новая партия не совпадает по номеру с экраном, открытым в прежней.
static NEXT_OPENED: AtomicU64 = AtomicU64::new(0);
/// Размер отрезка номеров одного `ScreenState`.
const OPENINGS_PER_STATE: u64 = 1 << 32;

/// Прокрутка одного списка: первая видимая строка и накопленная доля следующей строки. Строка
/// сменяется, только когда колесо набрало целую строку в одну сторону — и вниз, и вверх.
#[derive(Debug, Clone, Copy, Default)]
struct ListScroll {
    row: f64,
    pending: f64,
}

impl ScreenState {
    pub fn from_config(config: &ScreensConfig) -> Self {
        let mut state = Self::new(config.start_screen);
        state.apply_default_choices(&config.screens[config.start_screen]);
        state
    }

    pub fn new(start_screen: ScreenId) -> Self {
        ScreenState {
            active: start_screen,
            returns: Vec::new(),
            sound_enabled: true,
            settings: PlayerSettings::default(),
            fullscreen: false,
            fullscreen_requested: false,
            settings_changed: false,
            awaiting_key: None,
            absorbed_keys: HashSet::new(),
            scrolls: HashMap::new(),
            boards: HashMap::new(),
            exit_requested: false,
            chosen: HashMap::new(),
            book_page: None,
            opened: NEXT_OPENED.fetch_add(OPENINGS_PER_STATE, Ordering::Relaxed),
            entered: false,
            pointer: false,
            callback_hover: None,
            suppress_hover: false,
            has_save: false,
        }
    }

    pub fn has_save(&self) -> bool {
        self.has_save
    }

    pub fn set_has_save(&mut self, has_save: bool) {
        self.has_save = has_save;
    }

    /// Номер последнего открытия экрана: растёт при каждой смене экрана, в том числе на тот же, а у нового
    /// `ScreenState` начинается с номера, которого не было ни у одного прежнего. Значим только
    /// порядок и равенство двух номеров, не само число.
    pub fn opened(&self) -> u64 {
        self.opened
    }

    /// На сколько строк прокручен список `element` экрана `screen`; не больше, чем позволяют его строки,
    /// ограничивает раскладка.
    pub fn list_offset(&self, screen: ScreenId, element: usize) -> f64 {
        self.scrolls
            .get(&(screen, element))
            .map_or(0.0, |scroll| scroll.row)
    }

    /// Сдвигает список на `rows` строк, но не дальше `max` — последних видимых строк.
    /// Доля строки копится, пока не наберётся целая; у края списка прокрутка за край не копится.
    fn scroll_list(&mut self, screen: ScreenId, element: usize, rows: f64, max: f64) {
        let scroll = self.scrolls.entry((screen, element)).or_default();
        scroll.row = scroll.row.min(max);
        scroll.pending += rows;
        let whole = scroll.pending.trunc();
        if whole != 0.0 {
            scroll.row = (scroll.row + whole).clamp(0.0, max);
            scroll.pending -= whole;
        }
        if (scroll.row <= 0.0 && scroll.pending < 0.0)
            || (scroll.row >= max && scroll.pending > 0.0)
        {
            scroll.pending = 0.0;
        }
    }

    fn reset_scrolls(&mut self) {
        self.scrolls.clear();
        self.boards.clear();
    }

    /// Текущий вид доски `(pan, zoom)` на экране `screen` по номеру элемента `element`.
    pub fn board_view(&self, screen: ScreenId, element: usize, board: &Board) -> BoardView {
        self.boards
            .get(&(screen, element))
            .copied()
            .unwrap_or_else(|| board.default_view())
    }

    fn pan_board(&mut self, screen: ScreenId, element: usize, board: &Board, delta: [f32; 2]) {
        let mut view = self.board_view(screen, element, board);
        view.pan = board.clamp_pan([
            view.pan[0] - delta[0] / view.zoom,
            view.pan[1] - delta[1] / view.zoom,
        ]);
        self.boards.insert((screen, element), view);
    }

    fn zoom_board_center(&mut self, screen: ScreenId, element: usize, board: &Board, factor: f32) {
        if !factor.is_finite() || factor <= 0.0 {
            return;
        }
        let mut view = self.board_view(screen, element, board);
        view.zoom = board.clamp_zoom(view.zoom * factor);
        view.pan = board.clamp_pan(view.pan);
        self.boards.insert((screen, element), view);
    }

    fn zoom_board_at(
        &mut self,
        screen: ScreenId,
        element: usize,
        board: &Board,
        board_rect: [f32; 4],
        point: [f32; 2],
        factor: f32,
    ) -> bool {
        if !factor.is_finite() || factor <= 0.0 {
            return false;
        }
        let prev = self.board_view(screen, element, board);
        let new_zoom = board.clamp_zoom(prev.zoom * factor);
        if (new_zoom - prev.zoom).abs() == 0.0 {
            return false;
        }
        let center = [
            board_rect[0] + board_rect[2] * 0.5,
            board_rect[1] + board_rect[3] * 0.5,
        ];
        let anchor_board = interface::screen_to_board(point, board_rect, prev);
        let new_pan = board.clamp_pan([
            anchor_board[0] - (point[0] - center[0]) / new_zoom,
            anchor_board[1] - (point[1] - center[1]) / new_zoom,
        ]);
        let next = BoardView {
            pan: new_pan,
            zoom: new_zoom,
        };
        self.boards.insert((screen, element), next);
        next != prev
    }

    fn reset_board(&mut self, screen: ScreenId, element: usize, board: &Board) {
        self.boards.insert((screen, element), board.default_view());
    }

    pub fn active(&self) -> ScreenId {
        self.active
    }

    /// «Выбор»: выбранное место группы.
    pub fn chosen(&self, group: &str) -> Option<&str> {
        self.chosen.get(group).map(String::as_str)
    }

    pub(crate) fn visible_book_page(&self, book: &Book) -> Option<usize> {
        self.book_page.or_else(|| book.selected(self))
    }

    #[cfg(target_arch = "wasm32")]
    pub(crate) fn show_book_page(&mut self, page: usize) {
        self.book_page = Some(page);
    }

    /// «Выбор»: выбор группы переходит на место `place`; выбранное повторно остаётся.
    fn choose(&mut self, group: String, place: String) {
        self.chosen.insert(group, place);
    }

    fn apply_default_choices(&mut self, screen: &Screen) {
        for (group, place) in &screen.default_choices {
            self.chosen
                .entry(group.clone())
                .or_insert_with(|| place.clone());
        }
    }

    /// «Выбор»: выбранное и таблицы, по которым подставляются поля.
    pub fn choices<'a>(&'a self, config: &'a ScreensConfig) -> Choices<'a> {
        Choices {
            tables: &config.choices,
            chosen: &self.chosen,
            preview: None,
            settings: &self.settings,
        }
    }

    /// «Выбор»: кнопка заперта, пока в группе её `needs_choice` ничего не выбрано.
    pub fn is_locked(&self, element: &Element) -> bool {
        element
            .needs_choice()
            .is_some_and(|group| self.chosen(group).is_none())
    }

    /// «Выбор»: места `screen`, которые горят: под курсором (`hover`) и выбранные, как будто курсор остался
    /// над ними.
    pub fn lit(&self, screen: &Screen, hover: Option<usize>) -> Lit {
        let chosen = screen
            .elements
            .iter()
            .enumerate()
            .filter(|(_, element)| {
                element
                    .choose()
                    .zip(element.place_name())
                    .is_some_and(|(group, place)| self.chosen(group) == Some(place))
            })
            .map(|(index, _)| index)
            .collect();
        Lit { hover, chosen }
    }

    pub fn sound_enabled(&self) -> bool {
        self.sound_enabled
    }

    /// «Цепочка возвратов»: экраны, на которые вернёт `resume`; ближайший — последний.
    pub fn return_chain(&self) -> &[ScreenId] {
        &self.returns
    }

    pub fn volume(&self, volume: Volume) -> u8 {
        self.settings.volume(volume)
    }

    /// Значение настройки переключателя: звук включён или окно развёрнуто.
    pub fn toggle_is_on(&self, setting: Toggle) -> bool {
        match setting {
            Toggle::Sound => self.sound_enabled,
            Toggle::Fullscreen => self.fullscreen,
        }
    }

    /// Страница сообщает, каково окно игры.
    pub fn set_fullscreen(&mut self, on: bool) {
        self.fullscreen = on;
    }

    /// Нажат ли переключатель полного экрана с прошлого вопроса.
    pub fn take_fullscreen_request(&mut self) -> bool {
        std::mem::take(&mut self.fullscreen_requested)
    }

    /// Менялись ли громкость или замены клавиш с прошлого вопроса.
    pub fn take_settings_changed(&mut self) -> bool {
        std::mem::take(&mut self.settings_changed)
    }

    /// Настройки, которые страница хранит между запусками, JSON.
    pub fn settings_json(&self) -> String {
        self.settings.to_json()
    }

    /// Принимает сохранённые страницей настройки; что игре не подходит, отбрасывает. Сохранять их заново
    /// из-за этого не нужно.
    pub fn load_settings_json(&mut self, config: &ScreensConfig, text: &str) {
        self.settings.load_json(text, &config.game_keys, |key| {
            config
                .screens
                .iter()
                .any(|screen| screen.keys.contains_key(key))
        });
    }

    /// Клавиша игрока, которая сейчас стоит на клавише игры, названная для игрока.
    pub fn player_key_name(&self, game_key: &str) -> String {
        key_name(self.settings.keys.player_key(game_key))
    }

    /// Для какой клавиши игры ждут нажатие клавиши игрока.
    pub fn awaiting_key(&self) -> Option<&str> {
        self.awaiting_key.as_deref()
    }

    fn set_volume(&mut self, volume: Volume, value: u8) {
        if self.settings.set_volume(volume, value) {
            self.settings_changed = true;
        }
    }

    fn reset_keys(&mut self) {
        if self.settings.keys.clear() {
            self.settings_changed = true;
        }
    }

    /// Нажатие клавиши, пока ждут клавишу игрока: `Escape` отменяет, клавиша экрана любого экрана не
    /// назначается и ожидание идёт дальше, любая другая назначается. `true` — нажатие забрано: ни экран, ни
    /// мир его не видят.
    fn take_key_down(&mut self, config: &ScreensConfig, code: &str) -> bool {
        let Some(game_key) = self.awaiting_key.take() else {
            // Повтор зажатой клавиши, нажатие которой забрало ожидание: метку снимает только отпускание.
            return self.absorbed_keys.contains(code);
        };
        self.absorbed_keys.insert(code.to_string());
        if code == CANCEL_KEY_WAIT {
            return true;
        }
        if config
            .screens
            .iter()
            .any(|screen| screen.keys.contains_key(code))
        {
            self.awaiting_key = Some(game_key);
            return true;
        }
        let before = self.settings.keys.clone();
        self.settings
            .keys
            .assign(&config.game_keys, &game_key, code);
        self.settings_changed |= self.settings.keys != before;
        true
    }

    /// Отпускание клавиши, нажатие которой забрало ожидание, и клавиши экрана, пока ожидание идёт, команд не
    /// запускает.
    fn take_key_up(&mut self, config: &ScreensConfig, code: &str) -> bool {
        self.absorbed_keys.remove(code)
            || (self.awaiting_key.is_some() && config.screens[self.active].keys.contains_key(code))
    }

    /// Отдаёт ли замена клавишу не ей самой: клавиша игрока стоит на другой клавише игры или отнята у игры.
    pub fn remaps_key(&self, code: &str) -> bool {
        self.world_key(code) != Some(code)
    }

    /// Какой клавишей игры мир видит нажатую клавишу; `None` — клавишу у игры отняла замена.
    fn world_key<'a>(&'a self, code: &'a str) -> Option<&'a str> {
        self.settings.keys.world_key(code)
    }

    /// «Экраны и состояние» → «Команды»: сработал ли `exit` — страница уходит к списку игр, редактор
    /// останавливает партию.
    pub fn exit_requested(&self) -> bool {
        self.exit_requested
    }

    pub fn is_live(&self, config: &ScreensConfig) -> bool {
        config.screens[self.active].world_runs
    }

    fn switch(&mut self, target: ScreenId, chain: Chain) {
        match chain {
            Chain::Push => match self.returns.iter().position(|&screen| screen == target) {
                Some(at) => self.returns.truncate(at),
                None => self.returns.push(self.active),
            },
            Chain::Keep => {}
            Chain::Clear => self.returns.clear(),
        }
        self.active = target;
        self.awaiting_key = None;
        self.book_page = None;
        self.opened += 1;
    }
}

/// Что переход делает с цепочкой возвратов.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Chain {
    /// `show_screen`: текущий экран встаёт в конец цепочки, а переход на экран из цепочки обрезает её.
    Push,
    /// `resume`: нужный экран уже снят с цепочки.
    Keep,
    /// `new_game`, `quit`, `exit` и конец партии.
    Clear,
}

/// Клавиша, которая отменяет ожидание клавиши игрока.
const CANCEL_KEY_WAIT: &str = "Escape";

/// Moves to `target`, releasing held keys through `game` first when the transition leaves a
/// live screen for one that isn't — «Экраны и состояние» → «Жизнь партии».
fn switch_to(
    state: &mut ScreenState,
    config: &ScreensConfig,
    game: &mut Game,
    target: ScreenId,
    chain: Chain,
) {
    clear_callback_hover(game, config, state, None);
    let was_live = config.screens[state.active].world_runs;
    state.switch(target, chain);
    state.apply_default_choices(&config.screens[target]);
    if was_live && !config.screens[target].world_runs {
        game.release_held_keys();
    }
    state.suppress_hover = false;
    game.sound_window_mut().clear_music_override();
    enter_screen(game, config, state);
}

fn enter_screen(game: &mut Game, config: &ScreensConfig, state: &mut ScreenState) {
    state.set_has_save(game.has_save());
    state.entered = true;
    if let Some(run) = config.screens[state.active()].on_enter {
        apply_command_recording(ButtonCommand::Run(run), None, game, config, state, None);
    }
    state.set_has_save(game.has_save());
}

pub fn initialize_screen(game: &mut Game, config: &ScreensConfig, state: &mut ScreenState) {
    if !state.entered {
        enter_screen(game, config, state);
    }
}

/// Executes one button command. `config` resolves `show_screen`/`new_game` targets, already
/// checked to exist by the prestart validation, so no error path is needed here.
pub fn apply_command(
    cmd: ButtonCommand,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
) {
    apply_command_recording(cmd, None, game, config, state, None);
}

fn apply_command_recording(
    cmd: ButtonCommand,
    object: Option<u32>,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    events: Option<&mut Vec<RecordedEvent>>,
) {
    let mut events = events;
    state.set_has_save(game.has_save());
    if matches!(
        cmd,
        ButtonCommand::ShowScreen(_)
            | ButtonCommand::NewGame(..)
            | ButtonCommand::Quit
            | ButtonCommand::Exit
    ) || (matches!(cmd, ButtonCommand::Resume) && !state.returns.is_empty())
    {
        clear_callback_hover(game, config, state, events.as_deref_mut());
    }
    let screen_before = state.active();
    let mut initial_values = Vec::new();
    match cmd {
        ButtonCommand::ShowScreen(target) => switch_to(state, config, game, target, Chain::Push),
        ButtonCommand::NewGame(target, values_id) => {
            if let Some(values) = values_id.and_then(|id| config.initial_values.get(id)) {
                initial_values = resolve_initial_values(values, state.choices(config));
            }
            apply_new_game(target, &initial_values, game, config, state);
        }
        ButtonCommand::Resume => {
            if let Some(previous) = state.returns.pop() {
                switch_to(state, config, game, previous, Chain::Keep);
            }
        }
        ButtonCommand::Quit => {
            game.quit();
            state.reset_scrolls();
            switch_to(state, config, game, config.start_screen, Chain::Clear);
        }
        ButtonCommand::Exit => {
            game.quit();
            state.reset_scrolls();
            switch_to(state, config, game, config.start_screen, Chain::Clear);
            state.exit_requested = true;
        }
        ButtonCommand::Run(run) => {
            if let Some(call) = config.runs.get(run) {
                game.run_screen_function(&call.function, object, &call.origin);
            }
        }
        // «Звук» → «Два вида звука»: touches no world property, no
        // screen, no queued anything — the whole command is this one flip.
        ButtonCommand::ToggleSound => state.sound_enabled = !state.sound_enabled,
        ButtonCommand::ResetKeys => state.reset_keys(),
        ButtonCommand::BoardZoom { element, factor } => {
            if let Some(Element::Board(board)) = config.screens[screen_before].elements.get(element)
            {
                state.zoom_board_center(screen_before, element, board, factor);
            }
        }
        ButtonCommand::BoardReset { element } => {
            if let Some(Element::Board(board)) = config.screens[screen_before].elements.get(element)
            {
                state.reset_board(screen_before, element, board);
            }
        }
    }
    state.set_has_save(game.has_save());
    if let Some(events) = events {
        events.push(RecordedEvent::Command {
            screen: screen_before,
            cmd,
            object,
            initial_values,
        });
    }
}

/// «Выбор»: начальные значения `new_game` с выбором страницы. Ничего не выбрано — значение не пишется, у объекта
/// остаётся значение из сцены.
fn resolve_initial_values(
    values: &[(String, PropertyId, InitialValue)],
    choices: Choices<'_>,
) -> Vec<(String, PropertyId, Value)> {
    values
        .iter()
        .filter_map(|(object, prop, value)| {
            let value = match value {
                InitialValue::Fixed(value) => value.clone(),
                InitialValue::Choice(choice) => Value::Text(choices.text(choice)?.to_string()),
            };
            Some((object.clone(), *prop, value))
        })
        .collect()
}

pub(crate) fn apply_new_game(
    target: ScreenId,
    values: &[(String, PropertyId, Value)],
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
) {
    game.new_game_with_values(values);
    state.reset_scrolls();
    switch_to(state, config, game, target, Chain::Clear);
}

/// Stage-9 equivalent: switches to the win/loss screen the first time `game.outcome()` reports
/// one, and does nothing once already there. «Формат игры» / «Исполнение игры»: `end_game`
/// finishes the step, the screen switch happens here, on the step's boundary.
fn handle_outcome(game: &mut Game, config: &ScreensConfig, state: &mut ScreenState) {
    let Some((outcome, _step)) = game.outcome() else {
        return;
    };
    let target = match outcome {
        Outcome::Win => config.win_screen,
        Outcome::Loss => config.loss_screen,
    };
    if let Some(target) = target
        && state.active() != target
    {
        switch_to(state, config, game, target, Chain::Clear);
    }
}

/// One fixed-step tick: steps the world when the active screen is live (or resets the runner's
/// accumulator when it isn't), then applies the win/loss screen switch if a step just ended the
/// game. «Экраны и состояние» → «Жизнь партии».
pub fn tick(
    runner: &mut super::runner::Runner,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    dt_seconds: f64,
) {
    runner.advance_or_reset(game, dt_seconds, state.is_live(config));
    state.set_has_save(game.has_save());
    handle_outcome(game, config, state);
    state.set_has_save(game.has_save());
}

fn tick_keeping_marks(
    runner: &mut super::runner::Runner,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    dt_seconds: f64,
) {
    runner.advance_or_reset_keeping_marks(game, dt_seconds, state.is_live(config));
    state.set_has_save(game.has_save());
    handle_outcome(game, config, state);
    state.set_has_save(game.has_save());
}

/// «Звук» → «Один вызов движка», пункт 5: writes the active screen's
/// music (or silence, if it names none) and the sound-enabled flag into the window — called once
/// per call, after both the shared mouse/screen-key queue has drained and this call's own steps
/// have run, so a click that just switched screens writes the screen it landed on, never the one
/// it left. «Экраны и состояние» → «Кому принадлежит состояние звука»: `game`'s own window
/// carries the result, `config`/`state` only supply what's currently true.
pub fn write_sound_frame(game: &mut Game, config: &ScreensConfig, state: &ScreenState) {
    let music = game
        .sound_window()
        .music_override()
        .unwrap_or(config.screens[state.active()].music);
    game.sound_window_mut().write_header(
        music,
        state.sound_enabled(),
        state.volume(Volume::Music),
        state.volume(Volume::Sound),
    );
}

/// Принимает ли мир ввод: экран с `world_runs` и скорость времени не 0 — «Исполнение игры» → «Шаг и
/// кадр». Клавиши и щелчки мира при остановленном времени отбрасываются.
fn world_accepts_input(game: &Game, config: &ScreensConfig, state: &ScreenState) -> bool {
    state.is_live(config) && !game.time_is_stopped()
}

/// Мир живого экрана остановлен скоростью времени 0: зажатые клавиши отпускаются, и отпускания идут в
/// запись, как при паузе.
fn release_keys_if_time_stopped(
    game: &mut Game,
    config: &ScreensConfig,
    state: &ScreenState,
    events: Option<&mut Vec<RecordedEvent>>,
) {
    if !state.is_live(config) || !game.time_is_stopped() {
        return;
    }
    let released = game.release_held_keys();
    if let Some(events) = events {
        events.extend(released.into_iter().map(RecordedEvent::WorldKeyUp));
    }
}

/// «Экраны и состояние» → «Клавиши экрана»: a key named in the active screen's own `keys` table
/// never reaches the world, on press or release — judged here against whichever screen is
/// active *right now*, at drain time, not when the raw event first arrived, so a key queued
/// before a click that switches screens still sees the screen the click lands on. Dropped
/// outright on a screen without `world_runs`, except a key the active screen names. `apply_now`
/// picks `Game::press_key` (a play/replay session, «Редактор», требование 1: applied to the world
/// the instant this call drains the queue, not deferred to the next `Game::step`'s own stage 1 —
/// a frame that ends up doing zero world steps still leaves the press visible, for `pause()`'s
/// own `release_held_keys` to find and record) over `Game::key_down` (the plain page: queued,
/// unchanged). «Настройки игрока»: a key that isn't the screen's reaches the world as the game key
/// the player put on it — `ScreenState::world_key` — and not at all when a replacement took it
/// away from its game key; the recording keeps the game key the world saw.
pub fn handle_screen_key_down(
    game: &mut Game,
    config: &ScreensConfig,
    state: &ScreenState,
    code: &str,
    events: Option<&mut Vec<RecordedEvent>>,
    apply_now: bool,
) {
    if config.screens[state.active()].keys.contains_key(code) {
        return;
    }
    let Some(world_code) = state.world_key(code) else {
        return;
    };
    if world_accepts_input(game, config, state) {
        if apply_now {
            game.press_key(world_code);
        } else {
            game.key_down(world_code);
        }
        if let Some(events) = events {
            events.push(RecordedEvent::WorldKeyDown(world_code.to_string()));
        }
    }
}

/// Mirrors `handle_screen_key_down`: an absorbed key's command runs right here, in this same
/// drain pass, instead of through a second queue of its own — drain order already puts it after
/// every mouse event queued ahead of it. `Game::release_key` runs unconditionally first: it
/// releases the key from the world only if the world actually holds it, and either way drops
/// whatever the page still has queued for it — see its own doc comment for exactly which case
/// that first part covers. A release the world never held on a screen that never absorbs it (its
/// press was itself absorbed, by this screen or an earlier one) is silently dropped by
/// `Game::key_up`/`Game::release_key` themselves in the non-absorbed branch below, so this
/// function does not need to track that case separately. `apply_now` — see `handle_screen_key_down`.
/// «Редактор», требование 2: when the world actually held `code` (checked *before* releasing it),
/// records a `WorldKeyUp` ahead of the `Command` — a replay applies both, in that order, so it
/// releases the key too, not just the screen's own command; `Game::release_held_keys` already
/// records this same release the other way a live screen can drop a still-held key (leaving a
/// live screen for good), so this is the matching case for one that stays live.
pub fn handle_screen_key_up(
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    code: &str,
    mut events: Option<&mut Vec<RecordedEvent>>,
    apply_now: bool,
) {
    if let Some(cmd) = config.screens[state.active()].keys.get(code).copied() {
        let was_held = game.is_key_held(code);
        game.release_key(code);
        if was_held && let Some(events) = events.as_deref_mut() {
            events.push(RecordedEvent::WorldKeyUp(code.to_string()));
        }
        apply_command_recording(cmd, None, game, config, state, events);
        return;
    }
    let Some(world_code) = state.world_key(code) else {
        return;
    };
    if world_accepts_input(game, config, state) {
        if apply_now {
            game.release_key(world_code);
        } else {
            game.key_up(world_code);
        }
        if let Some(events) = events {
            events.push(RecordedEvent::WorldKeyUp(world_code.to_string()));
        }
    }
}

/// «Мышь в мире», требование 13: что под точкой — самая верхняя кнопка (её ключ) или, когда кнопки
/// под точкой нет, панель (она забирает нажатие у мира и никому его не отдаёт). Панель поверх кнопки,
/// как значок на табличке, нажатие у кнопки не отнимает. Надписи, шкалы, панели с `show_on_hover` и
/// панели-источники частиц без `name` прозрачны для мыши и сюда не попадают.
enum InterfaceHit<'a> {
    Button(Placed<'a>),
    /// Верхняя из панелей под точкой.
    Panel(Placed<'a>),
    /// «Выбор»: запертая кнопка — забирает нажатие, но не нажимается и не место наведения.
    Locked,
    /// «Настройки на экране»: ползунок, переключатель или клавиша ловят нажатие, как кнопка.
    Control(Placed<'a>),
}

fn topmost_interface_hit<'a>(parts: &[Part<'a>], point: [f32; 2]) -> Option<InterfaceHit<'a>> {
    let mut topmost_panel: Option<Placed<'a>> = None;
    for part in parts.iter().rev() {
        match part {
            Part::BoardArea { rect } if interface::contains(*rect, point) => {
                return topmost_panel.map(InterfaceHit::Panel);
            }
            Part::Element(placed) if placed.contains(point) => {
                if placed.clip.is_some()
                    && let Some(panel) = topmost_panel
                    && (panel.key.element > placed.key.element
                        || panel.key.object != placed.key.object)
                {
                    return Some(InterfaceHit::Panel(panel));
                }
                match placed.element {
                    Element::Button { .. } if placed.locked => return Some(InterfaceHit::Locked),
                    Element::Button { .. } => return Some(InterfaceHit::Button(*placed)),
                    Element::Slider { .. } | Element::Switch { .. } | Element::Key { .. } => {
                        return Some(InterfaceHit::Control(*placed));
                    }
                    // «Наведение»: панель с `show_on_hover` прозрачна для мыши, видна она сейчас или нет.
                    // «На экране»: и панель-источник частиц без `name`.
                    Element::Panel {
                        show_on_hover: None,
                        ..
                    } if !placed.element.passes_mouse() => {
                        topmost_panel.get_or_insert(*placed);
                    }
                    _ => {}
                }
            }
            _ => {}
        }
    }
    topmost_panel.map(InterfaceHit::Panel)
}

fn exposed_board_under(
    screen: &Screen,
    world: &World,
    parts: &[Part<'_>],
    viewport: [f32; 2],
    point: [f32; 2],
) -> Option<usize> {
    let board_index = interface::board_under(screen, viewport, point)?;
    if interface::list_under(screen, world, viewport, point)
        .is_some_and(|list_index| list_index > board_index)
    {
        return None;
    }
    let covered = parts.iter().any(|part| match part {
        Part::Element(placed) if placed.key.element > board_index && placed.contains(point) => {
            placed.element.blocks_board_below()
        }
        _ => false,
    });
    (!covered).then_some(board_index)
}

fn clear_callback_hover(
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    events: Option<&mut Vec<RecordedEvent>>,
) {
    if let Some(hover) = state.callback_hover.take()
        && let Some(run) = hover.leave
    {
        apply_command_recording(
            ButtonCommand::Run(run),
            hover.key.object,
            game,
            config,
            state,
            events,
        );
    }
}

fn callback_button(
    mouse: &MouseState,
    game: &Game,
    config: &ScreensConfig,
    state: &ScreenState,
    viewport: [f32; 2],
) -> Option<(ButtonKey, Option<RunId>, Option<RunId>)> {
    if !state.pointer || mouse.board_pan.is_some_and(|pan| pan.moved) {
        return None;
    }
    let screen = state.active();
    let frame = config.ui_frame(screen, viewport);
    let parts = interface::layout(
        &config.screens[screen],
        screen,
        &game.world,
        state,
        frame.viewport,
    );
    let point = frame.point(mouse.position);
    let InterfaceHit::Button(placed) = topmost_interface_hit(&parts, point)? else {
        return None;
    };
    let Element::Button {
        on_hover, on_leave, ..
    } = placed.element
    else {
        return None;
    };
    Some((placed.key, *on_hover, *on_leave))
}

fn refresh_callback_hover(
    mouse: &mut MouseState,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
    mut events: Option<&mut Vec<RecordedEvent>>,
) {
    if !config.screens[state.active()].elements.iter().flat_map(Element::leaves).any(|element| {
        matches!(element, Element::Button { on_hover, on_leave, .. } if on_hover.is_some() || on_leave.is_some())
    }) {
        clear_callback_hover(game, config, state, events);
        return;
    }
    let button = callback_button(mouse, game, config, state, viewport);
    let target = button.map(|(key, _, _)| (state.active(), key));
    mouse.hover = button.map(|(key, _, _)| key);
    if target == state.callback_hover.map(|hover| (hover.screen, hover.key)) {
        return;
    }
    clear_callback_hover(game, config, state, events.as_deref_mut());
    let Some((key, enter, leave)) = callback_button(mouse, game, config, state, viewport) else {
        return;
    };
    if state.suppress_hover
        || mouse.captured.is_some()
        || mouse.board_pan.is_some_and(|pan| pan.moved)
    {
        return;
    }
    state.callback_hover = Some(CallbackHover {
        screen: state.active(),
        key,
        leave,
    });
    if let Some(run) = enter {
        apply_command_recording(
            ButtonCommand::Run(run),
            key.object,
            game,
            config,
            state,
            events,
        );
    }
}

/// «Интерфейс игры» → «Наведение»: номер элемента экрана — места наведения, над которым курсор. Место —
/// то, что получило бы нажатие: кнопка под точкой, а без кнопки верхняя панель; если у неё нет `name`,
/// курсор ни над каким местом. `point` — в точках `screens.json`; `None` — курсор за краем окна.
pub fn hover_place(parts: &[Part<'_>], point: Option<[f32; 2]>) -> Option<usize> {
    let placed = match topmost_interface_hit(parts, point?)? {
        InterfaceHit::Button(placed)
        | InterfaceHit::Panel(placed)
        | InterfaceHit::Control(placed) => placed,
        InterfaceHit::Locked => return None,
    };
    placed.element.place_name()?;
    Some(placed.key.element)
}

/// «Интерфейс игры» → «Мышь»: стоит ли точка окна над кнопкой, панелью или списком со строками
/// активного экрана. Колесо и правая и средняя кнопки над ними камеру игрока не трогают. `window` и
/// `point` — в точках окна, как их видит страница; масштаб интерфейса учтён здесь.
pub fn over_interface(
    config: &ScreensConfig,
    state: &ScreenState,
    world: &World,
    window: [f32; 2],
    point: [f32; 2],
) -> bool {
    let screen_id = state.active();
    let screen = &config.screens[screen_id];
    let frame = config.ui_frame(screen_id, window);
    let point = frame.point(point);
    interface::list_under(screen, world, frame.viewport, point).is_some()
        || interface::board_under(screen, frame.viewport, point).is_some()
        || topmost_interface_hit(
            &interface::layout(screen, screen_id, world, state, frame.viewport),
            point,
        )
        .is_some()
}

/// «Интерфейс игры» → «Список» и «Доска»: колесо над списком сдвигает его строки, над открытой доской —
/// меняет масштаб вокруг курсора. `true`, если колесо ушло списку или доске.
pub fn scroll_wheel(
    config: &ScreensConfig,
    state: &mut ScreenState,
    world: &World,
    window: [f32; 2],
    point: [f32; 2],
    delta_y: f64,
) -> bool {
    let screen_id = state.active();
    let screen = &config.screens[screen_id];
    let frame = config.ui_frame(screen_id, window);
    let point = frame.point(point);
    let list_index = interface::list_under(screen, world, frame.viewport, point);
    let board_any = interface::board_under(screen, frame.viewport, point);
    if let Some(board_idx) = board_any
        && list_index.is_none_or(|list_idx| board_idx > list_idx)
    {
        let parts = interface::layout(screen, screen_id, world, state, frame.viewport);
        if exposed_board_under(screen, world, &parts, frame.viewport, point) != Some(board_idx) {
            return false;
        }
        if let Element::Board(board) = &screen.elements[board_idx]
            && delta_y.is_finite()
        {
            let [bx, by] = board.placement.top_left(frame.viewport);
            let board_rect = [bx, by, board.placement.size[0], board.placement.size[1]];
            let exponent = (-delta_y / 100.0).clamp(-40.0, 40.0) as f32;
            let factor = 1.15_f32.powf(exponent);
            if state.zoom_board_at(screen_id, board_idx, board, board_rect, point, factor) {
                state.suppress_hover = false;
            }
        }
        return true;
    }
    let Some(index) = list_index else {
        return false;
    };
    if let Element::List {
        placement,
        for_,
        row_height,
        columns,
        gap,
        sort_by,
        descending,
        ..
    } = &screen.elements[index]
        && delta_y.is_finite()
    {
        let rows = interface::list_rows(for_, *sort_by, *descending, world)
            .len()
            .div_ceil(*columns);
        let visible = interface::visible_rows(placement.size[1], *row_height, *gap);
        let max = rows.saturating_sub(visible) as f64;
        let previous = state.list_offset(screen_id, index);
        state.scroll_list(screen_id, index, delta_y / SCROLL_POINTS_PER_ROW, max);
        if state.list_offset(screen_id, index) != previous {
            state.suppress_hover = false;
        }
    }
    true
}

/// What handling one queued mouse event resolved to — «Интерфейс игры» → «Мышь», «Мышь в мире»,
/// требования 13–20: a button's own command, or a press/release that reached the world as
/// `MouseLeft` (its own `"cursor"`/`on_click` handling lives in `core::step::apply_input`, this
/// layer only decides whether the event reaches the world at all).
enum MouseOutcome {
    None,
    Command(ButtonCommand, Option<u32>),
    /// Нажатие дошло до мира; объект — тот, чья картинка в мире стояла под курсором.
    WorldPress(Option<u32>),
    WorldRelease,
    /// «Выбор»: нажатие по месту с `choose` — группа и имя места.
    Choose(String, String),
    /// «Настройки на экране»: нажатие или движение с зажатой кнопкой на ползунке ставит громкость.
    Volume(Volume, u8),
    /// Переключатель отпущен над собой.
    Switch(Toggle),
    /// Нажатие пришлось на клавишу экрана настроек: ожидание клавиши игрока не отменяется.
    PressedKey,
    /// Клавиша экрана настроек отпущена над собой: ждать клавишу игрока для этой клавиши игры.
    AwaitKey(String),
    /// Перетаскивание доски `element` на сдвиг курсора `delta` в точках `screens.json`.
    BoardPan {
        element: usize,
        delta: [f32; 2],
    },
}

/// Нажатие левой кнопки: его забирает кнопка или панель под курсором, иначе открытая доска, иначе на живом экране — мир.
#[allow(clippy::too_many_arguments)]
fn press_outcome(
    mouse: &mut MouseState,
    screen: &Screen,
    screen_id: ScreenId,
    parts: &[Part<'_>],
    viewport: [f32; 2],
    world_accepts: bool,
    point: [f32; 2],
    image_object: Option<u32>,
    world: &World,
    opened: u64,
) -> MouseOutcome {
    if let Some(board_index) = exposed_board_under(screen, world, parts, viewport, point) {
        mouse.board_pan = Some(BoardPanCapture {
            opened,
            screen: screen_id,
            element: board_index,
            origin_pointer: point,
            last_pointer: point,
            moved: false,
        });
        if let Some(InterfaceHit::Button(placed)) = topmost_interface_hit(parts, point)
            && placed.key.element == board_index
        {
            mouse.captured = Some(placed.key);
            return choose_outcome(&placed);
        }
        return MouseOutcome::None;
    }
    match topmost_interface_hit(parts, point) {
        Some(InterfaceHit::Button(placed)) => {
            mouse.captured = Some(placed.key);
            if matches!(placed.element, Element::Button { drag: Some(_), .. }) {
                mouse.drag = Some(DragCapture {
                    opened,
                    origin: mouse.position,
                    object_generation: placed.object.map(|id| world.generation(id)),
                    moved: false,
                });
            }
            choose_outcome(&placed)
        }
        Some(InterfaceHit::Panel(placed)) => choose_outcome(&placed),
        Some(InterfaceHit::Control(placed)) => {
            mouse.captured = Some(placed.key);
            control_press_outcome(&placed, point)
        }
        Some(InterfaceHit::Locked) => MouseOutcome::None,
        None if world_accepts => {
            mouse.world_captured = true;
            MouseOutcome::WorldPress(image_object)
        }
        None => MouseOutcome::None,
    }
}

/// «Настройки на экране»: нажатие на ползунке ставит громкость под курсором; остальные два элемента
/// действуют, когда их отпустят.
fn control_press_outcome(placed: &Placed<'_>, point: [f32; 2]) -> MouseOutcome {
    match placed.element {
        Element::Slider {
            setting, knob_size, ..
        } => MouseOutcome::Volume(
            *setting,
            interface::slider_value(placed.rect, knob_size[0], point[0]),
        ),
        Element::Key { .. } => MouseOutcome::PressedKey,
        _ => MouseOutcome::None,
    }
}

/// «Настройки на экране»: ползунок, на котором нажали, ведёт громкость и за краями ползунка.
fn dragged_outcome(parts: &[Part<'_>], captured: ButtonKey, point: [f32; 2]) -> MouseOutcome {
    parts
        .iter()
        .find_map(|part| match part {
            Part::Element(placed) if placed.key == captured => match placed.element {
                Element::Slider {
                    setting, knob_size, ..
                } => Some(MouseOutcome::Volume(
                    *setting,
                    interface::slider_value(placed.rect, knob_size[0], point[0]),
                )),
                _ => None,
            },
            _ => None,
        })
        .unwrap_or(MouseOutcome::None)
}

/// «Выбор»: нажатие по панели или кнопке с `choose` выбирает её место.
fn choose_outcome(placed: &Placed<'_>) -> MouseOutcome {
    match (placed.element.choose(), placed.element.place_name()) {
        (Some(group), Some(place)) => MouseOutcome::Choose(group.to_string(), place.to_string()),
        _ => MouseOutcome::None,
    }
}

pub fn dragged_button<'a>(
    parts: &[Part<'a>],
    mouse: &MouseState,
    world: &World,
    opened: u64,
) -> Option<(Placed<'a>, &'a ButtonDrag)> {
    let capture = mouse
        .drag
        .filter(|drag| drag.moved && drag.opened == opened)?;
    let key = mouse.captured?;
    if key.object.map(|id| world.generation(id)) != capture.object_generation {
        return None;
    }
    parts.iter().find_map(|part| match part {
        Part::Element(placed) if placed.key == key && !placed.locked => match placed.element {
            Element::Button {
                drag: Some(drag), ..
            } => Some((*placed, drag.as_ref())),
            _ => None,
        },
        _ => None,
    })
}

fn drop_outcome(
    parts: &[Part<'_>],
    mouse: &MouseState,
    world: &World,
    opened: u64,
    point: [f32; 2],
) -> MouseOutcome {
    let Some((source, drag)) = dragged_button(parts, mouse, world, opened) else {
        return MouseOutcome::None;
    };
    let run = parts.iter().rev().find_map(|part| match part {
        Part::Element(placed) if !placed.locked && placed.contains(point) => drag
            .targets
            .iter()
            .find_map(|&(element, run)| (element == placed.key.element).then_some(run)),
        _ => None,
    });
    run.map_or(MouseOutcome::None, |run| {
        MouseOutcome::Command(ButtonCommand::Run(run), source.object)
    })
}

fn cancel_drag_from_previous_screen(mouse: &mut MouseState, opened: u64) {
    if mouse.drag.is_some_and(|drag| drag.opened != opened) {
        mouse.drag = None;
        mouse.captured = None;
    }
    if mouse.board_pan.is_some_and(|pan| pan.opened != opened) {
        mouse.board_pan = None;
        mouse.captured = None;
    }
}

/// Applies one queued mouse event to `mouse`'s hover/capture state against `screen`'s elements —
/// «Интерфейс игры» → «Мышь», «Мышь в мире», требования 13–16. A press over a button or panel
/// never reaches the world; elsewhere, on a live screen, it does, as `MouseLeft` — and the
/// matching release goes wherever that press went, regardless of where the cursor sits by then.
#[allow(clippy::too_many_arguments)]
fn handle_mouse_event(
    mouse: &mut MouseState,
    screen: &Screen,
    screen_id: ScreenId,
    parts: &[Part<'_>],
    world_accepts: bool,
    frame: UiFrame,
    event: MouseEvent,
    world: &World,
    opened: u64,
) -> MouseOutcome {
    match event {
        MouseEvent::Leave => {
            mouse.hover = None;
            mouse.captured = None;
            mouse.drag = None;
            mouse.board_pan = None;
            MouseOutcome::None
        }
        MouseEvent::Move(pos) => {
            mouse.position = pos;
            if let Some(pan) = &mut mouse.board_pan {
                if pan.opened != opened || pan.screen != screen_id {
                    mouse.board_pan = None;
                } else {
                    const BOARD_PAN_THRESHOLD: f32 = 6.0;
                    let cur = frame.point(pos);
                    if !pan.moved {
                        let dx = cur[0] - pan.origin_pointer[0];
                        let dy = cur[1] - pan.origin_pointer[1];
                        if dx.hypot(dy) >= BOARD_PAN_THRESHOLD {
                            pan.moved = true;
                            mouse.captured = None;
                            mouse.hover = None;
                            mouse.drag = None;
                        }
                    }
                    if pan.moved {
                        let delta = [cur[0] - pan.last_pointer[0], cur[1] - pan.last_pointer[1]];
                        pan.last_pointer = cur;
                        return MouseOutcome::BoardPan {
                            element: pan.element,
                            delta,
                        };
                    }
                    return MouseOutcome::None;
                }
            }
            if let Some(drag) = &mut mouse.drag {
                const DRAG_DISTANCE_PX: f32 = 5.0;
                let dx = pos[0] - drag.origin[0];
                let dy = pos[1] - drag.origin[1];
                drag.moved |= dx * dx + dy * dy >= DRAG_DISTANCE_PX * DRAG_DISTANCE_PX;
                return MouseOutcome::None;
            }
            if let Some(captured) = mouse.captured {
                return dragged_outcome(parts, captured, frame.point(pos));
            }
            let point = frame.point(pos);
            mouse.hover = match topmost_interface_hit(parts, point) {
                Some(InterfaceHit::Button(placed)) => Some(placed.key),
                _ => None,
            };
            MouseOutcome::None
        }
        MouseEvent::Down(image_object) => {
            mouse.presses = mouse.presses.wrapping_add(1);
            let point = frame.point(mouse.position);
            mouse.drag = None;
            mouse.board_pan = None;
            press_outcome(
                mouse,
                screen,
                screen_id,
                parts,
                frame.viewport,
                world_accepts,
                point,
                image_object,
                world,
                opened,
            )
        }
        MouseEvent::Up => {
            mouse.releases = mouse.releases.wrapping_add(1);
            if let Some(pan) = mouse.board_pan.take()
                && pan.moved
            {
                mouse.captured = None;
                mouse.drag = None;
                return MouseOutcome::None;
            }
            if mouse.world_captured {
                mouse.world_captured = false;
                return MouseOutcome::WorldRelease;
            }
            let point = frame.point(mouse.position);
            if mouse.drag.is_some_and(|drag| drag.moved) {
                let outcome = drop_outcome(parts, mouse, world, opened, point);
                mouse.drag = None;
                mouse.captured = None;
                return outcome;
            }
            mouse.drag = None;
            let Some(captured) = mouse.captured.take() else {
                return MouseOutcome::None;
            };
            // Команда срабатывает, только если под указателем кнопка, на которой нажали, — тот же
            // элемент и тот же объект: строки списка могли сдвинуться.
            let placed = match topmost_interface_hit(parts, point) {
                Some(InterfaceHit::Button(placed) | InterfaceHit::Control(placed))
                    if placed.key == captured =>
                {
                    placed
                }
                _ => return MouseOutcome::None,
            };
            match placed.element {
                Element::Button { on_click, .. } => MouseOutcome::Command(*on_click, placed.object),
                Element::Switch { setting, .. } => MouseOutcome::Switch(*setting),
                Element::Key { key, .. } => MouseOutcome::AwaitKey(key.clone()),
                _ => MouseOutcome::None,
            }
        }
    }
}

/// «Редактор», требования 27, 39: one thing a play/replay session's own recording keeps —
/// world-bound key presses/releases (screen-absorbed ones never reach the world, so never appear
/// here) and a screen command once it actually fires (from a button click or a screen key alike),
/// already resolved rather than the raw click that caused it. `process_ui_queue`/`engine_call`
/// (the plain page's own paths) pass `None` for it — «Редактор», нефункциональное требование:
/// recording costs the page nothing, not even a throwaway `Vec` copied into on every key.
#[derive(Debug, Clone, PartialEq)]
pub enum RecordedEvent {
    WorldKeyDown(String),
    WorldKeyUp(String),
    /// «Надписи, полоски и картинки в мире», требование 7: нажатие левой кнопки по картинке в мире —
    /// номер объекта, чья она; повтор щёлкает по тому же объекту.
    WorldClick(u32),
    /// Команда и объект кнопки — строки списка или элемента с `for`, если он был.
    Command {
        screen: ScreenId,
        cmd: ButtonCommand,
        object: Option<u32>,
        initial_values: Vec<(String, PropertyId, Value)>,
    },
}

/// Drains the shared mouse/screen-key queue, judging every event — mouse or keyboard — against
/// whichever screen is active at the moment it is *this* event's turn, not when it arrived. A
/// click that switches the screen mid-drain leaves later events in the same batch, key or mouse,
/// to land on the new one, same as the browser delivering them one at a time would — «Экраны и
/// состояние» → «Клавиши экрана».
pub fn process_ui_queue(
    queue: &mut UiQueue,
    mouse: &mut MouseState,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
) {
    process_ui_queue_recording(queue, mouse, game, config, state, viewport, None, false);
}

/// Same as `process_ui_queue`, additionally appending every world key and fired command to
/// `events` (when given one), in drain order — «Редактор», требование 27. `apply_now` — see
/// `handle_screen_key_down`: `true` for a play/replay session's own paths, `false` (unchanged)
/// for the plain page's `process_ui_queue`.
#[allow(clippy::too_many_arguments)]
pub fn process_ui_queue_recording(
    queue: &mut UiQueue,
    mouse: &mut MouseState,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
    mut events: Option<&mut Vec<RecordedEvent>>,
    apply_now: bool,
) {
    state.set_has_save(game.has_save());
    initialize_screen(game, config, state);
    cancel_drag_from_previous_screen(mouse, state.opened());
    refresh_callback_hover(mouse, game, config, state, viewport, events.as_deref_mut());
    for event in queue.drain() {
        match event {
            UiEvent::Mouse(mouse_event) => {
                if let MouseEvent::Move(position) = mouse_event {
                    if !state.pointer || mouse.position != position {
                        state.suppress_hover = false;
                    }
                    state.pointer = true;
                    mouse.position = position;
                }
                if matches!(mouse_event, MouseEvent::Leave) {
                    state.pointer = false;
                    state.suppress_hover = false;
                }
                if matches!(mouse_event, MouseEvent::Down(_) | MouseEvent::Up) {
                    state.suppress_hover = true;
                    clear_callback_hover(game, config, state, events.as_deref_mut());
                }
                let screen_id = state.active();
                let frame = config.ui_frame(screen_id, viewport);
                let parts = interface::layout(
                    &config.screens[screen_id],
                    screen_id,
                    &game.world,
                    state,
                    frame.viewport,
                );
                let accepts = world_accepts_input(game, config, state);
                let outcome = handle_mouse_event(
                    mouse,
                    &config.screens[screen_id],
                    screen_id,
                    &parts,
                    accepts,
                    frame,
                    mouse_event,
                    &game.world,
                    state.opened(),
                );
                if matches!(mouse_event, MouseEvent::Down(_))
                    && !matches!(outcome, MouseOutcome::PressedKey)
                {
                    state.awaiting_key = None;
                }
                match outcome {
                    MouseOutcome::Command(cmd, object) => {
                        apply_command_recording(
                            cmd,
                            object,
                            game,
                            config,
                            state,
                            events.as_deref_mut(),
                        );
                    }
                    // «Мышь в мире», требование 21: тем же путём, что клавиша экрана без
                    // команды — этап 2 шага (очередь) или сразу (`apply_now`, партия/повтор в
                    // редакторе), а не своей отдельной очередью.
                    MouseOutcome::WorldPress(image_object) => {
                        match (image_object, apply_now) {
                            (Some(object), true) => game.press_key_on("MouseLeft", object),
                            (Some(object), false) => game.key_down_on("MouseLeft", object),
                            (None, true) => game.press_key("MouseLeft"),
                            (None, false) => game.key_down("MouseLeft"),
                        }
                        if let Some(events) = events.as_deref_mut() {
                            events.push(match image_object {
                                Some(object) => RecordedEvent::WorldClick(object),
                                None => RecordedEvent::WorldKeyDown("MouseLeft".to_string()),
                            });
                        }
                    }
                    MouseOutcome::WorldRelease => {
                        if apply_now {
                            game.release_key("MouseLeft");
                        } else {
                            game.key_up("MouseLeft");
                        }
                        if let Some(events) = events.as_deref_mut() {
                            events.push(RecordedEvent::WorldKeyUp("MouseLeft".to_string()));
                        }
                    }
                    MouseOutcome::Choose(group, place) => state.choose(group, place),
                    MouseOutcome::Volume(volume, value) => state.set_volume(volume, value),
                    MouseOutcome::Switch(Toggle::Sound) => apply_command_recording(
                        ButtonCommand::ToggleSound,
                        None,
                        game,
                        config,
                        state,
                        events.as_deref_mut(),
                    ),
                    MouseOutcome::Switch(Toggle::Fullscreen) => state.fullscreen_requested = true,
                    MouseOutcome::AwaitKey(game_key) => state.awaiting_key = Some(game_key),
                    MouseOutcome::BoardPan { element, delta } => {
                        if let Some(Element::Board(board)) =
                            config.screens[screen_id].elements.get(element)
                        {
                            state.pan_board(screen_id, element, board, delta);
                        }
                    }
                    MouseOutcome::PressedKey | MouseOutcome::None => {}
                }
            }
            UiEvent::KeyDown(code) => {
                if !state.take_key_down(config, &code) {
                    handle_screen_key_down(
                        game,
                        config,
                        state,
                        &code,
                        events.as_deref_mut(),
                        apply_now,
                    )
                }
            }
            UiEvent::KeyUp(code) => {
                if !state.take_key_up(config, &code) {
                    handle_screen_key_up(
                        game,
                        config,
                        state,
                        &code,
                        events.as_deref_mut(),
                        apply_now,
                    )
                }
            }
        }
        cancel_drag_from_previous_screen(mouse, state.opened());
        refresh_callback_hover(mouse, game, config, state, viewport, events.as_deref_mut());
    }
}

/// The one call every `tick` makes, once per `requestAnimationFrame` — «Исполнение игры» →
/// «Шаг и кадр», «Звук» → «Один вызов движка»: drain the shared mouse/screen-key queue first (a
/// click's own screen switch, and a key the new screen doesn't claim, are both visible to this
/// same call's steps below, not only a later call's), advance the fixed-step simulation, then
/// write what the sound window should say — after both, so a click that just changed screen
/// writes the screen it landed on. `wasm::Engine::tick` calls this and then draws a frame; native
/// code (tests included) calls it directly instead of repeating the three calls by hand, so a
/// change to this order is exercised the same way in both.
#[allow(clippy::too_many_arguments)]
pub fn engine_call(
    queue: &mut UiQueue,
    mouse: &mut MouseState,
    runner: &mut super::runner::Runner,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
    dt_seconds: f64,
) {
    engine_call_recording(
        queue, mouse, runner, game, config, state, viewport, dt_seconds, None, false,
    );
}

/// Same as `engine_call`, for a play session that also records — «Редактор», требование 27, 39:
/// the page never calls this, so the recording machinery costs it nothing beyond `engine_call`'s
/// own `None`. `apply_now` — see `process_ui_queue_recording`.
#[allow(clippy::too_many_arguments)]
pub fn engine_call_recording(
    queue: &mut UiQueue,
    mouse: &mut MouseState,
    runner: &mut super::runner::Runner,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
    dt_seconds: f64,
    mut events: Option<&mut Vec<RecordedEvent>>,
    apply_now: bool,
) {
    game.sound_window_mut().clear_marks();
    process_ui_queue_recording(
        queue,
        mouse,
        game,
        config,
        state,
        viewport,
        events.as_deref_mut(),
        apply_now,
    );
    release_keys_if_time_stopped(game, config, state, events);
    tick_keeping_marks(runner, game, config, state, dt_seconds);
    write_sound_frame(game, config, state);
}

/// «Редактор», требования 40, 47: exactly one world step, bypassing `Runner`'s real-time
/// accumulator entirely — the editor's own "Шаг", and a replay's seek/step-forward, both drive the
/// world at their own pace, not the browser's frame clock. Drains the shared queue first, same as
/// `engine_call`, so a button click or a screen key queued right before still lands on whichever
/// screen is active when this call runs. Does nothing to the world on a screen without
/// `world_runs`, or once the partiya already ended — «Экраны и состояние» → «Жизнь партии».
/// Returns whether a step actually ran. Does not clear the sound window's marks itself — «Редактор»,
/// требование 6: a replay's own real-time burst (`PlaySession::tick_replay`) calls this several
/// times per animation frame and has to let marks accumulate across all of them, the way the page's
/// own `Runner::advance_or_reset` already clears once before its own multi-step burst rather than
/// per step; each caller of this function clears marks itself, once, at the granularity it needs.
#[allow(clippy::too_many_arguments)]
pub fn advance_one_step(
    queue: &mut UiQueue,
    mouse: &mut MouseState,
    game: &mut Game,
    config: &ScreensConfig,
    state: &mut ScreenState,
    viewport: [f32; 2],
    events: Option<&mut Vec<RecordedEvent>>,
    apply_now: bool,
) -> bool {
    process_ui_queue_recording(
        queue, mouse, game, config, state, viewport, events, apply_now,
    );
    let stepped = world_accepts_input(game, config, state) && game.is_running();
    if stepped {
        let input = game.take_input_snapshot();
        game.step(input);
    }
    state.set_has_save(game.has_save());
    handle_outcome(game, config, state);
    state.set_has_save(game.has_save());
    write_sound_frame(game, config, state);
    stepped
}

/// Which of the three fills a button currently shows — pressed wins over hover, and no button
/// hovers while another one holds the capture. «Интерфейс игры» → «Мышь», «Картинки» → «Где
/// появляется картинка».
pub fn button_fill<'a>(
    fill: &'a Fill,
    fill_hover: &'a Fill,
    fill_pressed: &'a Fill,
    key: ButtonKey,
    mouse: &MouseState,
) -> &'a Fill {
    if mouse.captured == Some(key) {
        fill_pressed
    } else if mouse.captured.is_none() && mouse.hover == Some(key) {
        fill_hover
    } else {
        fill
    }
}

/// «Выбор»: цвет подписи кнопки — запертая показывается `text_color_disabled`, а без него `text_color` с
/// прозрачностью 45 %.
pub fn button_text_color(
    text_color: [f32; 4],
    text_color_disabled: Option<[f32; 4]>,
    locked: bool,
) -> [f32; 4] {
    match (locked, text_color_disabled) {
        (false, _) => text_color,
        (true, Some(disabled)) => disabled,
        (true, None) => [
            text_color[0],
            text_color[1],
            text_color[2],
            text_color[3] * LOCKED_TEXT_OPACITY,
        ],
    }
}

/// «Выбор»: прозрачность подписи запертой кнопки без `text_color_disabled`.
const LOCKED_TEXT_OPACITY: f32 = 0.45;

#[cfg(test)]
mod opened_tests {
    use super::*;

    #[test]
    fn a_fresh_state_never_shares_an_opening_with_another_one() {
        let mut old = ScreenState::new(0);
        let fresh = ScreenState::new(0);
        assert_ne!(old.opened(), fresh.opened());
        old.switch(0, Chain::Clear);
        assert_ne!(old.opened(), fresh.opened());
        let before = fresh.opened();
        let mut fresh = fresh;
        fresh.switch(0, Chain::Clear);
        assert!(
            fresh.opened() > before,
            "каждая смена экрана — новое открытие"
        );
    }
}

#[cfg(test)]
mod list_scroll_tests {
    use super::*;

    #[test]
    fn a_row_changes_after_a_whole_row_of_the_wheel_in_both_directions() {
        let mut state = ScreenState::new(0);
        state.scroll_list(0, 3, 1.0, 5.0);
        assert_eq!(state.list_offset(0, 3), 1.0);
        state.scroll_list(0, 3, -0.01, 5.0);
        assert_eq!(
            state.list_offset(0, 3),
            1.0,
            "вверх на одну точку — строка та же"
        );
        state.scroll_list(0, 3, -0.99, 5.0);
        assert_eq!(
            state.list_offset(0, 3),
            0.0,
            "вверх на целую строку — на строку выше"
        );
        state.scroll_list(0, 3, 0.6, 5.0);
        assert_eq!(state.list_offset(0, 3), 0.0);
        state.scroll_list(0, 3, 0.4, 5.0);
        assert_eq!(state.list_offset(0, 3), 1.0);
    }

    #[test]
    fn scrolling_past_an_edge_is_not_banked() {
        let mut state = ScreenState::new(0);
        state.scroll_list(0, 0, -3.5, 4.0);
        assert_eq!(state.list_offset(0, 0), 0.0);
        state.scroll_list(0, 0, 0.6, 4.0);
        assert_eq!(
            state.list_offset(0, 0),
            0.0,
            "прокрутка за верх не ушла в долг"
        );
        state.scroll_list(0, 0, 9.0, 4.0);
        assert_eq!(state.list_offset(0, 0), 4.0);
        state.scroll_list(0, 0, -0.5, 4.0);
        assert_eq!(state.list_offset(0, 0), 4.0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::input::MouseState;

    #[test]
    fn button_fill_defaults_hover_and_pressed_to_the_base_image_fill() {
        // «Картинки»: «Нет своей картинки на вид — во всех трёх видах показывается image».
        let base = Fill::Image {
            image: 3,
            opacity: 0.8,
        };
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: None,
            ..Default::default()
        };
        let shown = button_fill(&base, &base, &base, ButtonKey::plain(0), &mouse);
        match shown {
            Fill::Image { image, opacity } => {
                assert_eq!(*image, 3);
                assert_eq!(*opacity, 0.8);
            }
            Fill::Color(_) => panic!("должна остаться картинка"),
        }
    }

    #[test]
    fn button_fill_prefers_its_own_image_hover_over_the_base_fill() {
        let base = Fill::Image {
            image: 1,
            opacity: 1.0,
        };
        let hover = Fill::Image {
            image: 2,
            opacity: 1.0,
        };
        let pressed = base;
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: None,
            ..Default::default()
        };
        let shown = button_fill(&base, &hover, &pressed, ButtonKey::plain(0), &mouse);
        assert!(matches!(shown, Fill::Image { image: 2, .. }));
    }

    #[test]
    fn button_fill_pressed_wins_over_hover() {
        let base = Fill::Color([0.0, 0.0, 0.0, 1.0]);
        let hover = Fill::Color([0.5, 0.5, 0.5, 1.0]);
        let pressed = Fill::Color([1.0, 1.0, 1.0, 1.0]);
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: Some(ButtonKey::plain(0)),
            ..Default::default()
        };
        let shown = button_fill(&base, &hover, &pressed, ButtonKey::plain(0), &mouse);
        assert!(matches!(shown, Fill::Color([1.0, 1.0, 1.0, 1.0])));
    }

    #[test]
    fn button_fill_of_a_different_button_ignores_this_ones_capture() {
        let base = Fill::Color([0.0, 0.0, 0.0, 1.0]);
        let hover = Fill::Color([0.5, 0.5, 0.5, 1.0]);
        let pressed = Fill::Color([1.0, 1.0, 1.0, 1.0]);
        // Another button (index 1) holds the capture — button 0 shows neither hover nor pressed.
        let mouse = MouseState {
            hover: Some(ButtonKey::plain(0)),
            captured: Some(ButtonKey::plain(1)),
            ..Default::default()
        };
        let shown = button_fill(&base, &hover, &pressed, ButtonKey::plain(0), &mouse);
        assert!(matches!(shown, Fill::Color([0.0, 0.0, 0.0, 1.0])));
    }

    fn placement(anchor: Anchor, offset: [f32; 2], size: [f32; 2]) -> Placement {
        Placement {
            anchor,
            offset,
            size,
        }
    }

    #[test]
    fn top_left_anchor_ignores_window_size() {
        let p = placement(Anchor::TopLeft, [10.0, 20.0], [50.0, 30.0]);
        assert_eq!(p.top_left([800.0, 600.0]), [10.0, 20.0]);
        assert_eq!(p.top_left([320.0, 200.0]), [10.0, 20.0]);
    }

    #[test]
    fn bottom_right_anchor_hugs_the_far_corner_inward() {
        let p = placement(Anchor::BottomRight, [16.0, 16.0], [100.0, 40.0]);
        // right edge sits 16px from the window's right edge, bottom 16px from the bottom.
        let [x, y] = p.top_left([800.0, 600.0]);
        assert_eq!(x, 800.0 - 100.0 - 16.0);
        assert_eq!(y, 600.0 - 40.0 - 16.0);
    }

    #[test]
    fn center_anchor_offsets_from_the_middle_at_three_window_sizes() {
        let p = placement(Anchor::Center, [0.0, -60.0], [400.0, 48.0]);
        for &(w, h) in &[(800.0, 600.0), (1920.0, 1080.0), (360.0, 640.0)] {
            let [x, y] = p.top_left([w, h]);
            assert_eq!(x, (w - 400.0) / 2.0);
            assert_eq!(y, (h - 48.0) / 2.0 - 60.0);
        }
    }

    #[test]
    fn edge_midpoint_anchors_center_along_the_tangential_axis() {
        let top = placement(Anchor::Top, [0.0, 10.0], [200.0, 20.0]);
        let [x, y] = top.top_left([800.0, 600.0]);
        assert_eq!(x, (800.0 - 200.0) / 2.0);
        assert_eq!(y, 10.0);

        let left = placement(Anchor::Left, [5.0, 0.0], [30.0, 200.0]);
        let [x, y] = left.top_left([800.0, 600.0]);
        assert_eq!(x, 5.0);
        assert_eq!(y, (600.0 - 200.0) / 2.0);
    }

    #[test]
    fn contains_matches_the_resolved_rectangle() {
        let p = placement(Anchor::TopLeft, [0.0, 0.0], [100.0, 50.0]);
        let viewport = [800.0, 600.0];
        assert!(p.contains(viewport, [50.0, 25.0]));
        assert!(!p.contains(viewport, [150.0, 25.0]));
        assert!(!p.contains(viewport, [50.0, 60.0]));
    }

    /// All nine anchors, at three window sizes — «Тесты»: «Раскладка: девять якорей при трёх
    /// размерах окна».
    #[test]
    fn all_nine_anchors_resolve_at_three_window_sizes() {
        let anchors = [
            Anchor::TopLeft,
            Anchor::Top,
            Anchor::TopRight,
            Anchor::Left,
            Anchor::Center,
            Anchor::Right,
            Anchor::BottomLeft,
            Anchor::Bottom,
            Anchor::BottomRight,
        ];
        for &(w, h) in &[(320.0, 240.0), (800.0, 600.0), (1920.0, 1080.0)] {
            for &anchor in &anchors {
                let p = placement(anchor, [4.0, 6.0], [40.0, 20.0]);
                let [x, y] = p.top_left([w, h]);
                // Every resolved rectangle must fit inside the window — the anchor names are
                // there precisely so an element never has to be placed off-window on purpose.
                assert!(x >= -1e-6 && x + 40.0 <= w + 1e-6, "{anchor:?} x={x} w={w}");
                assert!(y >= -1e-6 && y + 20.0 <= h + 1e-6, "{anchor:?} y={y} h={h}");
            }
        }
    }

    fn table_with(names_and_kinds: &[(&str, PropKind)]) -> PropertyTable {
        let mut table = PropertyTable::new();
        for &(name, kind) in names_and_kinds {
            table.declare_author(name, kind).unwrap();
        }
        table
    }

    #[test]
    fn format_text_substitutes_number_time_flag_and_literal() {
        let properties = table_with(&[
            ("score", PropKind::Number),
            ("elapsed", PropKind::Time),
            ("on", PropKind::Flag),
        ]);
        let mut world = World::new(&properties);
        let id = world.create();
        world.set_text(id, property::NAME, "head".to_string());
        world.set_number(id, properties.resolve("score").unwrap(), 12.0);
        world.set_time(id, properties.resolve("elapsed").unwrap(), 90); // 1.5s at 60 steps/s
        world.set_flag(id, properties.resolve("on").unwrap(), true);

        let parts = vec![
            TextPart::Literal("Счёт: ".to_string()),
            TextPart::Value {
                object_name: "head".to_string(),
                prop: properties.resolve("score").unwrap(),
            },
            TextPart::Literal(" за ".to_string()),
            TextPart::Value {
                object_name: "head".to_string(),
                prop: properties.resolve("elapsed").unwrap(),
            },
            TextPart::Literal("с, вкл: ".to_string()),
            TextPart::Value {
                object_name: "head".to_string(),
                prop: properties.resolve("on").unwrap(),
            },
        ];
        assert_eq!(
            format_text(&parts, &world, &properties),
            "Счёт: 12 за 1.5с, вкл: да"
        );
    }

    #[test]
    fn format_text_substitutes_empty_when_the_named_object_is_gone() {
        let properties = table_with(&[("score", PropKind::Number)]);
        let world = World::new(&properties);
        let parts = vec![
            TextPart::Literal("Счёт: ".to_string()),
            TextPart::Value {
                object_name: "head".to_string(),
                prop: properties.resolve("score").unwrap(),
            },
        ];
        assert_eq!(format_text(&parts, &world, &properties), "Счёт: ");
    }
}
