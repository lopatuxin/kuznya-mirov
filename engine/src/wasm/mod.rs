use js_sys::{Array, Float64Array, JSON, Object, Reflect, Uint8Array};
use wasm_bindgen::prelude::*;
use web_sys::{HtmlCanvasElement, HtmlVideoElement};

use crate::core::camera::{Camera3d, EditorCamera, FlatEditorCamera};
use crate::core::game::Game;
use crate::core::input::{MouseState, UiQueue};
use crate::core::interface::{self, Part, TooltipHover};
use crate::core::math3::Vec3;
use crate::core::model::ModelTable;
use crate::core::property::{self, PropertyTable};
use crate::core::report::{DeleteCause, RuleFired, StepReport};
use crate::core::roads::{AxisView, RoadLinks};
use crate::core::rules::Outcome;
use crate::core::run_jump::{self, OutlineKind};
use crate::core::runner::{Runner, STEP_SECONDS, UiClock};
use crate::core::scene::{
    CellRange, GroundLayer, LayerView, ObjectTransform, pointer_hit, recorded_place, stamp_hit,
    terrain_hit, window_point,
};
use crate::core::screens::{self, Fill, PanelFill, ScreenState, ScreensConfig, WorldElementKind};
use crate::core::settings::PlayerSettings;
use crate::core::trail::{TrailOwner, Trails};
use crate::core::world::World;
use crate::core::world_elements::{self, ImageDraw, OverlayRun, WorldDraws, WorldRect};
use crate::data::edit;
use crate::data::error::GameError;
use crate::data::load::{
    self, CoverMask, GameConfig, ImageDecl, ImageVerdict, MaterialDecl, ModelFile, MusicVerdict,
    NeededMedia, ReverseVerdict,
};
use crate::data::session::{self, PlaySession};
use crate::render::atlas::{self, FillPaint, ImagePlace, RectPaint, UiPaint};
use crate::render::clouds::Camera;
use crate::render::materials::Relief;
use crate::render::relief::{FlatShapes, TerrainMesh};
use crate::render::scene3d::{self, Frame3d};
use crate::render::text_area;
use crate::render::water_map::{self, WaterMap};
use crate::render::wind::Motion;
use crate::render::{
    DrawRect, Globals3d, GroundVertex, ModelsFrame, Renderer, Scene3dFrame, ShapeInstance,
    TextDraw, UiLayers, WorldOverlay, WorldRun, WorldTextDraw,
};
use crate::render::{PanelInput, PanelPlay, VideoRole, VideoSource};

mod book;
mod stand;

fn set(obj: &Object, key: &str, value: &JsValue) {
    let _ = Reflect::set(obj, &JsValue::from_str(key), value);
}

fn js_optional_usize(value: Option<usize>) -> JsValue {
    match value {
        Some(n) => JsValue::from_f64(n as f64),
        None => JsValue::NULL,
    }
}

fn js_error_array(items: &[GameError]) -> Array {
    let arr = Array::new();
    for e in items {
        let item = Object::new();
        set(&item, "file", &JsValue::from_str(&e.file));
        set(&item, "path", &JsValue::from_str(&e.path));
        set(&item, "message", &JsValue::from_str(&e.message));
        set(&item, "line", &js_optional_usize(e.line));
        set(&item, "column", &js_optional_usize(e.column));
        arr.push(&item);
    }
    arr
}

/// `load()`'s success shape: warnings are collected the same way errors are, but never stop the
/// game from starting — see «Формат игры» → «Проверка данных перед запуском».
fn js_load_ok(warnings: &[GameError]) -> JsValue {
    let obj = Object::new();
    set(&obj, "ok", &JsValue::TRUE);
    set(&obj, "warnings", &js_error_array(warnings));
    obj.into()
}

/// `load()`'s failure shape: the errors that stopped the game, next to whatever warnings were
/// collected before the check gave up.
fn js_load_err(errors: &[GameError], warnings: &[GameError]) -> JsValue {
    let obj = Object::new();
    set(&obj, "ok", &JsValue::FALSE);
    set(&obj, "errors", &js_error_array(errors));
    set(&obj, "warnings", &js_error_array(warnings));
    obj.into()
}

/// `read_entry()`'s success shape: `files` are the paths to fetch next — three text files as
/// before, plus `screens` (a fourth text file) and `fonts` (binary files, one per `files.fonts`
/// entry in `game.json`, each named so `load()` can match the bytes back to its declaration).
/// `warnings` collected the same way `load()`'s are — see `js_load_ok`.
fn js_entry_ok(config: &GameConfig, warnings: &[GameError]) -> JsValue {
    let obj = Object::new();
    set(&obj, "ok", &JsValue::TRUE);
    let files = Object::new();
    set(
        &files,
        "properties",
        &JsValue::from_str(&config.files.properties),
    );
    set(&files, "scene", &JsValue::from_str(&config.files.scene));
    set(&files, "rules", &JsValue::from_str(&config.files.rules));
    set(&files, "screens", &JsValue::from_str(&config.files.screens));
    // «Код игры»: только когда объявлен — страница читает его во втором заходе вместе с
    // остальными текстами, движок этот путь так же, как остальные, не читает сам.
    if let Some(code) = &config.files.code {
        set(&files, "code", &JsValue::from_str(code));
    }
    // «Рельеф»: путь файла высот — страница читает его во втором заходе вместе с таблицами.
    if let Some(terrain) = &config.files.terrain {
        set(&files, "terrain", &JsValue::from_str(terrain));
    }
    // «Движения»: путь `motions.json` — страница читает его вместе с остальными текстами и отдаёт `load()` последним.
    if let Some(motions) = &config.files.motions {
        set(&files, "motions", &JsValue::from_str(motions));
    }
    let fonts = Array::new();
    for (name, path) in &config.files.fonts {
        let entry = Object::new();
        set(&entry, "name", &JsValue::from_str(name));
        set(&entry, "path", &JsValue::from_str(path));
        fonts.push(&entry);
    }
    set(&files, "fonts", &fonts);
    // «Таблицы данных», требование 25: пути таблиц, названные с их именами — страница читает их
    // во втором заходе вместе с остальными текстами, тем же общим загрузчиком.
    set(&files, "tables", &js_media_table(&config.files.tables));
    // «Лепка рельефа»: пути штампов с их именами, в порядке объявления — страница читает их тем же
    // заходом, что таблицы.
    set(&files, "stamps", &js_media_table(&config.files.stamps));
    set(&obj, "files", &files);
    set(&obj, "warnings", &js_error_array(warnings));
    obj.into()
}

/// Список отпечатков от страницы как JSON: то, что не превращается в JSON, станет `null` и не пройдёт проверку отпечатков
/// с понятным текстом.
fn parse_stamps_list(stamps: &JsValue) -> Vec<serde_json::Value> {
    if stamps.is_undefined() || stamps.is_null() {
        return Vec::new();
    }
    Array::from(stamps)
        .iter()
        .map(|item| {
            JSON::stringify(&item)
                .ok()
                .and_then(|text| text.as_string())
                .and_then(|text| serde_json::from_str(&text).ok())
                .unwrap_or(serde_json::Value::Null)
        })
        .collect()
}

/// A `(name, path)` table with no numbering — `read_texts()`'s `fonts`, matched back by name the
/// same way `read_entry()`'s own font list already is.
fn js_media_table(table: &[(String, String)]) -> Array {
    let arr = Array::new();
    for (name, path) in table {
        let item = Object::new();
        set(&item, "name", &JsValue::from_str(name));
        set(&item, "path", &JsValue::from_str(path));
        arr.push(&item);
    }
    arr
}

/// A `(name, path)` table numbered by each entry's position in `full` — «Звук»: that
/// position is the `SoundId`/`MusicId` the loaded game will resolve `play_sound`/`music` names
/// to, so it's what the page has to echo back in `load()`'s `sounds`/`music` arrays rather than
/// re-deriving it. `subset` may skip entries `full` has (an unreferenced track, for `music`); its
/// own position would not agree with `full`'s, so the index is looked up by name instead of
/// assumed from `enumerate()`.
fn js_indexed_media_table(subset: &[(String, String)], full: &[(String, String)]) -> Array {
    let arr = Array::new();
    for (name, path) in subset {
        let Some(index) = full.iter().position(|(n, _)| n == name) else {
            continue;
        };
        let item = Object::new();
        set(&item, "index", &JsValue::from_f64(index as f64));
        set(&item, "name", &JsValue::from_str(name));
        set(&item, "path", &JsValue::from_str(path));
        arr.push(&item);
    }
    arr
}

/// `read_texts()`'s `images`: `{index, name, path}` на каждую картинку, а у видео панели ещё `reverse` — путь
/// второго файла: у видео по наведению ролик задом наперёд, у видео по кругу тот же файл, «Картинки» → «Видео на панели».
fn js_image_table(images: &[(String, String)], reverses: &[(String, String)]) -> Array {
    let arr = js_indexed_media_table(images, images);
    for (item, (name, _)) in arr.iter().zip(images) {
        if let Some((_, reverse)) = reverses.iter().find(|(video, _)| video == name) {
            let _ = Reflect::set(
                &item,
                &JsValue::from_str("reverse"),
                &JsValue::from_str(reverse),
            );
        }
    }
    arr
}

/// Пути карт или масок с их номерами: страница отвечает на них по номеру.
fn js_numbered_paths(paths: &[String]) -> Array {
    let arr = Array::new();
    for (index, path) in paths.iter().enumerate() {
        let item = Object::new();
        set(&item, "index", &JsValue::from_f64(index as f64));
        set(&item, "path", &JsValue::from_str(path));
        arr.push(&item);
    }
    arr
}

/// Ответ на путь, которым ключом служит сам путь: карты материалов и маски покрытий.
fn path_table(paths: &[String]) -> Vec<(String, String)> {
    paths
        .iter()
        .map(|path| (path.clone(), path.clone()))
        .collect()
}

/// `read_texts()`'s result: which binary files are worth fetching next — «Звук» →«Загрузка и проверка». Never an error shape: a text file this step
/// couldn't parse just names fewer tracks, and the real errors surface later, from `load()`,
/// so every error from every file is collected in the one place that already does that.
/// `all_music` is `config.files.music` in full — `needed.music` only ever names a subset of it
/// (the tracks some screen actually references), so it alone can't supply the true `MusicId`.
fn js_needed_media_ok(needed: &NeededMedia, all_music: &[(String, String)]) -> JsValue {
    let obj = Object::new();
    set(&obj, "fonts", &js_media_table(&needed.fonts));
    // `needed.sounds`/`needed.images` are every declared sound/image, unfiltered — its own
    // position already is the `SoundId`/`ImageId`, so each is its own "full" table here —
    // «Картинки»: read whether or not anything names it yet, unlike `music` below.
    set(
        &obj,
        "sounds",
        &js_indexed_media_table(&needed.sounds, &needed.sounds),
    );
    set(
        &obj,
        "music",
        &js_indexed_media_table(&needed.music, all_music),
    );
    set(
        &obj,
        "images",
        &js_image_table(&needed.images, &needed.reverses),
    );
    set(&obj, "materials", &js_numbered_paths(&needed.materials));
    set(&obj, "masks", &js_numbered_paths(&needed.masks));
    set(
        &obj,
        "models",
        &js_indexed_media_table(&needed.models, &needed.models),
    );
    set(
        &obj,
        "model_textures",
        &js_numbered_paths(&needed.model_textures),
    );
    obj.into()
}

fn js_running() -> JsValue {
    let obj = Object::new();
    set(&obj, "running", &JsValue::TRUE);
    obj.into()
}

/// «Код игры» → требование 20: текст ошибки во время партии называет функцию, правило
/// (`rules.json → rules[N]`) и шаг в начале `message`; место в самом файле кода — `line`, а
/// `path` пуст: правило — место в другом файле, не в `file`. Страница показывает `{file, path,
/// message, line, column}` тем же форматом, что ошибку загрузки.
fn code_error_message(rules_path: &str, err: &crate::core::code::CodeError) -> String {
    let mut parts = Vec::with_capacity(3);
    if let Some(function) = &err.function {
        parts.push(format!("функция \"{function}\""));
    }
    if let Some(rule) = &err.rule {
        parts.push(format!("правило {rules_path} → {rule}"));
    }
    if let Some(button) = &err.button {
        parts.push(button.clone());
    }
    if let Some(step) = err.step {
        parts.push(format!("шаг {step}"));
    }
    if parts.is_empty() {
        err.message.clone()
    } else {
        format!("{}: {}", parts.join(", "), err.message)
    }
}

/// «Код игры»: ошибка во время партии — та же форма `{running:false, error:{...}}`, что ошибка
/// загрузки принимает по всей странице, чтобы «страница показала её тем же форматом».
fn js_code_error(code_path: &str, rules_path: &str, err: &crate::core::code::CodeError) -> JsValue {
    let obj = Object::new();
    set(&obj, "running", &JsValue::FALSE);
    let error = Object::new();
    set(&error, "file", &JsValue::from_str(code_path));
    set(&error, "path", &JsValue::from_str(""));
    set(
        &error,
        "message",
        &JsValue::from_str(&code_error_message(rules_path, err)),
    );
    set(
        &error,
        "line",
        &js_optional_usize(err.line.map(|l| l as usize)),
    );
    set(&error, "column", &JsValue::NULL);
    set(&obj, "error", &error);
    obj.into()
}

/// «Экраны и состояние» → «Команды», `exit`: игра просит страницу уйти к списку игр, а редактор — остановить
/// партию, как «Стоп».
fn js_exit() -> JsValue {
    let obj = Object::new();
    set(&obj, "running", &JsValue::FALSE);
    set(&obj, "exit", &JsValue::TRUE);
    obj.into()
}

fn outcome_str(outcome: Outcome) -> &'static str {
    match outcome {
        Outcome::Win => "win",
        Outcome::Loss => "loss",
    }
}

fn js_ended(outcome: Outcome, step: u64) -> JsValue {
    let obj = Object::new();
    set(&obj, "running", &JsValue::FALSE);
    set(&obj, "outcome", &JsValue::from_str(outcome_str(outcome)));
    set(&obj, "step", &JsValue::from_f64(step as f64));
    obj.into()
}

/// «Редактор», требования 9, 33: `step()` reports the same running/ended/error shape `tick()`
/// does — a code error or the game's own outcome is exactly as visible on a single manual step as
/// on any other, instead of the page having no way to see it.
fn game_tick_result(
    game: &Game,
    state: &ScreenState,
    code_path: &str,
    rules_path: &str,
) -> JsValue {
    if let Some(err) = game.code_error() {
        return js_code_error(code_path, rules_path, err);
    }
    if state.exit_requested() {
        return js_exit();
    }
    match game.outcome() {
        Some((outcome, step)) => js_ended(outcome, step),
        None => js_running(),
    }
}

/// «Редактор»: a JSON value the wasm boundary itself never inspects (a live edit's own value, or
/// `object_properties`'s own answer) round-trips through the browser's `JSON` object — the same
/// text `serde_json` already produces/parses, just handed across the boundary as a real JS value
/// instead of a string the caller would have to `JSON.parse` itself.
fn json_to_js(value: &serde_json::Value) -> JsValue {
    js_sys::JSON::parse(&value.to_string()).unwrap_or(JsValue::NULL)
}

fn js_to_json(value: &JsValue) -> serde_json::Value {
    js_sys::JSON::stringify(value)
        .ok()
        .and_then(|s| s.as_string())
        .and_then(|text| serde_json::from_str(&text).ok())
        .unwrap_or(serde_json::Value::Null)
}

/// «Редактор», требование 43: the shared `{ok:true}`/`{ok:false, error}` shape every live-edit
/// call answers with — `set_property`/`remove_property`/`delete_object` on success carry nothing
/// else; `add_object` adds its own `id` on top.
fn js_edit_ok() -> JsValue {
    let obj = Object::new();
    set(&obj, "ok", &JsValue::TRUE);
    obj.into()
}

fn js_edit_err(message: &str) -> JsValue {
    let obj = Object::new();
    set(&obj, "ok", &JsValue::FALSE);
    set(&obj, "error", &JsValue::from_str(message));
    obj.into()
}

fn js_edit_result(result: Result<(), String>) -> JsValue {
    match result {
        Ok(()) => js_edit_ok(),
        Err(message) => js_edit_err(&message),
    }
}

/// «Редактор», требование 23, 44: `Game::last_report()`'s JS shape — `rules` in file order,
/// `created`/`deleted` with names, `screen_change`/`outcome` when either happened this step.
fn js_step_report(report: &StepReport) -> JsValue {
    let obj = Object::new();
    set(&obj, "step", &JsValue::from_f64(report.step as f64));

    let rules = Array::new();
    for fired in &report.fired {
        let item = Object::new();
        match fired {
            RuleFired::Move { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("move"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Check { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("check"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Collide { rule, pairs } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("collide"));
                let arr = Array::new();
                for (a, b) in pairs {
                    let pair = Array::new();
                    pair.push(&JsValue::from_f64(*a as f64));
                    pair.push(&JsValue::from_f64(*b as f64));
                    arr.push(&pair);
                }
                set(&item, "pairs", &arr);
            }
            RuleFired::Delete { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("delete"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Spawn { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("spawn"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Walk { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("walk"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::RunJump { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("run_jump"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Climb { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("climb"));
                set(&item, "objects", &js_id_array(objects));
            }
            RuleFired::Drive { rule, objects } => {
                set(&item, "rule", &JsValue::from_str(rule));
                set(&item, "kind", &JsValue::from_str("drive"));
                set(&item, "objects", &js_id_array(objects));
            }
        }
        rules.push(&item);
    }
    set(&obj, "rules", &rules);

    let created = Array::new();
    for c in &report.created {
        let item = Object::new();
        set(&item, "id", &JsValue::from_f64(c.id as f64));
        set(&item, "name", &js_optional_string(c.name.as_deref()));
        set(&item, "rule", &JsValue::from_str(&c.rule));
        created.push(&item);
    }
    set(&obj, "created", &created);

    let deleted = Array::new();
    for d in &report.deleted {
        let item = Object::new();
        set(&item, "id", &JsValue::from_f64(d.id as f64));
        set(&item, "name", &js_optional_string(d.name.as_deref()));
        let cause = Object::new();
        match &d.cause {
            DeleteCause::Rule(rule) => {
                set(&cause, "kind", &JsValue::from_str("rule"));
                set(&cause, "rule", &JsValue::from_str(rule));
            }
            DeleteCause::Code { function, rule } => {
                set(&cause, "kind", &JsValue::from_str("code"));
                set(&cause, "function", &JsValue::from_str(function));
                set(&cause, "rule", &JsValue::from_str(rule));
            }
            DeleteCause::LifetimeExpired => {
                set(&cause, "kind", &JsValue::from_str("lifetime"));
            }
        }
        set(&item, "cause", &cause);
        deleted.push(&item);
    }
    set(&obj, "deleted", &deleted);

    match &report.screen_change {
        Some((from, to)) => {
            let change = Object::new();
            set(&change, "from", &JsValue::from_str(from));
            set(&change, "to", &JsValue::from_str(to));
            set(&obj, "screenChange", &change);
        }
        None => set(&obj, "screenChange", &JsValue::NULL),
    }
    match report.outcome {
        Some(outcome) => set(&obj, "outcome", &JsValue::from_str(outcome_str(outcome))),
        None => set(&obj, "outcome", &JsValue::NULL),
    }
    obj.into()
}

fn js_id_array(ids: &[u32]) -> Array {
    let arr = Array::new();
    for &id in ids {
        arr.push(&JsValue::from_f64(id as f64));
    }
    arr
}

fn js_optional_string(s: Option<&str>) -> JsValue {
    match s {
        Some(s) => JsValue::from_str(s),
        None => JsValue::NULL,
    }
}

/// Reads `fonts` — the page's `[{name, bytes: Uint8Array|null}, ...]` — into the shape
/// `load::load_rest` wants. A `null`/`undefined` `bytes` means the page could not fetch that
/// font, mirroring how a missing text file becomes `None`.
fn parse_font_bytes(fonts: &JsValue) -> Vec<(String, Option<Vec<u8>>)> {
    let arr = Array::from(fonts);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let name = Reflect::get(&item, &JsValue::from_str("name"))
            .ok()
            .and_then(|v| v.as_string())
            .unwrap_or_default();
        let bytes = Reflect::get(&item, &JsValue::from_str("bytes"))
            .ok()
            .filter(|v| !v.is_null() && !v.is_undefined())
            .map(|v| Uint8Array::new(&v).to_vec());
        out.push((name, bytes));
    }
    out
}

/// Reads `tables` — the page's `[{name, text: string|null}, ...]` — into the shape
/// `load::load_rest_with_tables` wants. A `null`/`undefined` `text` means the page could not fetch
/// that table's file, mirroring how a missing text file becomes `None` elsewhere — «Таблицы
/// данных», требование 25.
fn parse_table_texts(tables: &JsValue) -> Vec<(String, Option<String>)> {
    let arr = Array::from(tables);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let name = Reflect::get(&item, &JsValue::from_str("name"))
            .ok()
            .and_then(|v| v.as_string())
            .unwrap_or_default();
        let text = Reflect::get(&item, &JsValue::from_str("text"))
            .ok()
            .filter(|v| !v.is_null() && !v.is_undefined())
            .and_then(|v| v.as_string());
        out.push((name, text));
    }
    out
}

/// Resolves one `{index, ...}` entry's `index` back to the name it was numbered from in
/// `read_texts()`'s response — shared by `parse_sound_bytes` and `parse_music_verdicts`.
fn resolve_indexed_name(item: &JsValue, table: &[(String, String)]) -> Option<String> {
    let index = Reflect::get(item, &JsValue::from_str("index"))
        .ok()
        .and_then(|v| v.as_f64())?;
    if !index.is_finite() || index < 0.0 {
        return None;
    }
    table.get(index as usize).map(|(name, _)| name.clone())
}

/// Reads `sounds` — the page's `[{index, bytes: Uint8Array|null}, ...]`, numbered the way
/// `read_texts()` numbered them — into `(name, bytes)` pairs, the shape `load::load_rest` wants.
fn parse_sound_bytes(
    sounds: &JsValue,
    table: &[(String, String)],
) -> Vec<(String, Option<Vec<u8>>)> {
    let arr = Array::from(sounds);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let Some(name) = resolve_indexed_name(&item, table) else {
            continue;
        };
        let bytes = Reflect::get(&item, &JsValue::from_str("bytes"))
            .ok()
            .filter(|v| !v.is_null() && !v.is_undefined())
            .map(|v| Uint8Array::new(&v).to_vec());
        out.push((name, bytes));
    }
    out
}

/// Reads `music` — the page's `[{index, verdict: "ok"|"missing"|"rejected"}, ...]` — into
/// `(name, MusicVerdict)` pairs. An unrecognized verdict string reads as `Missing`. An item whose
/// `index` doesn't resolve to a declared track (missing, negative, or NaN) is dropped instead of
/// guessed at — the name then simply stays absent from the result, and `validate_music_files`
/// already treats an absent name as `Missing`, so the "file not found" message still comes
/// through, not a silent pass.
fn parse_music_verdicts(
    music: &JsValue,
    table: &[(String, String)],
) -> Vec<(String, MusicVerdict)> {
    let arr = Array::from(music);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let Some(name) = resolve_indexed_name(&item, table) else {
            continue;
        };
        let verdict = match Reflect::get(&item, &JsValue::from_str("verdict"))
            .ok()
            .and_then(|v| v.as_string())
            .as_deref()
        {
            Some("ok") => MusicVerdict::Ok,
            Some("rejected") => MusicVerdict::Rejected,
            _ => MusicVerdict::Missing,
        };
        out.push((name, verdict));
    }
    out
}

/// Reads `images` — the page's `[{index, verdict: "ok"|"missing"|"rejected", width?, height?,
/// pixels?: Uint8Array}, ...]` — into `(name, ImageVerdict)` pairs, the shape `load::load_rest`
/// wants. Mirrors `parse_music_verdicts`; `width`/`height`/`pixels` are only read when the
/// verdict is `"ok"` — «Картинки» → «Загрузка и проверка»: at any other verdict the rest of the
/// entry isn't meaningful and is not read.
fn parse_image_verdicts(
    images: &JsValue,
    table: &[(String, String)],
) -> Vec<(String, ImageVerdict)> {
    let arr = Array::from(images);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let Some(name) = resolve_indexed_name(&item, table) else {
            continue;
        };
        out.push((name, image_verdict(&item)));
    }
    out
}

/// Ответ страницы по одной картинке: `{verdict: "ok"|"missing"|"rejected", width?, height?, pixels?}`.
fn image_verdict(item: &JsValue) -> ImageVerdict {
    match Reflect::get(item, &JsValue::from_str("verdict"))
        .ok()
        .and_then(|v| v.as_string())
        .as_deref()
    {
        Some("ok") => {
            let number = |key: &str| {
                Reflect::get(item, &JsValue::from_str(key))
                    .ok()
                    .and_then(|v| v.as_f64())
                    .unwrap_or(0.0) as u32
            };
            let pixels = Reflect::get(item, &JsValue::from_str("pixels"))
                .ok()
                .map(|v| Uint8Array::new(&v).to_vec())
                .unwrap_or_default();
            ImageVerdict::Ok {
                width: number("width"),
                height: number("height"),
                pixels,
            }
        }
        Some("rejected") => ImageVerdict::Rejected,
        _ => ImageVerdict::Missing,
    }
}

/// Reads `models` — the page's `[{index, bytes: Uint8Array|null, images: [{index, verdict: "ok"|"missing"|
/// "rejected", width?, height?, pixels?}]}]`, numbered the way `read_texts()` numbered `models`; each
/// `images` item is numbered by the image's place in the file's own `images` list — into the shape
/// `load::load_rest_with_models` wants; `undefined` is no models at all. «Трёхмерная сцена» → «Модели и
/// движения».
fn parse_model_files(models: &JsValue, table: &[(String, String)]) -> Vec<(String, ModelFile)> {
    if models.is_undefined() || models.is_null() {
        return Vec::new();
    }
    let arr = Array::from(models);
    let mut out = Vec::with_capacity(arr.length() as usize);
    for item in arr.iter() {
        let Some(name) = resolve_indexed_name(&item, table) else {
            continue;
        };
        let bytes = Reflect::get(&item, &JsValue::from_str("bytes"))
            .ok()
            .filter(|v| !v.is_null() && !v.is_undefined())
            .map(|v| Uint8Array::new(&v).to_vec());
        let images = Reflect::get(&item, &JsValue::from_str("images"))
            .ok()
            .filter(|v| v.is_object())
            .map(|v| {
                Array::from(&v)
                    .iter()
                    .filter_map(|image| {
                        let index = Reflect::get(&image, &JsValue::from_str("index"))
                            .ok()
                            .and_then(|v| v.as_f64())
                            .filter(|n| n.is_finite() && *n >= 0.0)?;
                        Some((index as usize, image_verdict(&image)))
                    })
                    .collect()
            })
            .unwrap_or_default();
        out.push((name, ModelFile { bytes, images }));
    }
    out
}

/// Проигрыватель видео по имени картинки из `files.images` и первый кадр видео в RGBA, как его
/// разжала страница: цвет верхней половины, прозрачность из маски. По нему, как по первому кадру
/// картинки, лист срывается с непрозрачной точки («Ветер и частицы» → «Листопад»): у места видео
/// в атласе своих точек нет.
struct VideoPlayer {
    name: String,
    player: HtmlVideoElement,
    reverse: Option<HtmlVideoElement>,
    first_frame: Vec<u8>,
}

/// Длина ролика проигрывателя в секундах; нуль, пока браузер её не знает.
fn seconds_of(player: &HtmlVideoElement) -> f64 {
    let seconds = player.duration();
    if seconds.is_finite() { seconds } else { 0.0 }
}

/// Ответ страницы по файлу `reverse` видео — `{verdict: "ok"|"missing"|"rejected", player?: HTMLVideoElement}`
/// в поле `reverse` ответа по видео; размер и длину файла движок читает у самого проигрывателя. Нет поля — нет
/// ответа. «Картинки» → «Видео на панели».
fn parse_reverse_answer(item: &JsValue) -> (Option<ReverseVerdict>, Option<HtmlVideoElement>) {
    let Some(reverse) = Reflect::get(item, &JsValue::from_str("reverse"))
        .ok()
        .filter(JsValue::is_object)
    else {
        return (None, None);
    };
    let verdict = Reflect::get(&reverse, &JsValue::from_str("verdict"))
        .ok()
        .and_then(|v| v.as_string());
    let player = Reflect::get(&reverse, &JsValue::from_str("player"))
        .ok()
        .and_then(|v| v.dyn_into::<HtmlVideoElement>().ok());
    match (verdict.as_deref(), player) {
        (Some("ok"), Some(player)) => (
            Some(ReverseVerdict::Ok {
                width: player.video_width(),
                height: player.video_height(),
                seconds: seconds_of(&player),
            }),
            Some(player),
        ),
        (Some("ok" | "rejected"), _) => (Some(ReverseVerdict::Rejected), None),
        _ => (Some(ReverseVerdict::Missing), None),
    }
}

/// Reads `videos` — the page's `[{index, verdict: "ok"|"missing"|"rejected", width?, height?, player?:
/// HTMLVideoElement, pixels?: Uint8Array, reverse?: {verdict, player?}}, ...]`, numbered the way `read_texts()` numbered `images` —
/// into `(name, ImageVerdict)` pairs for `load::load_rest` and, apart, the players of the videos the
/// browser plays. «Картинки» → «Видео»: `width`/`height` are the file's, both layers together;
/// `pixels` is the first frame, half the file's height; an `"ok"` without a player is read as
/// `"rejected"`, since there is nothing to play.
fn parse_video_answers(
    videos: &JsValue,
    table: &[(String, String)],
) -> (Vec<(String, ImageVerdict)>, Vec<VideoPlayer>) {
    let mut verdicts = Vec::new();
    let mut players = Vec::new();
    if videos.is_undefined() || videos.is_null() {
        return (verdicts, players);
    }
    for item in Array::from(videos).iter() {
        let Some(name) = resolve_indexed_name(&item, table) else {
            continue;
        };
        let verdict = Reflect::get(&item, &JsValue::from_str("verdict"))
            .ok()
            .and_then(|v| v.as_string());
        let player = Reflect::get(&item, &JsValue::from_str("player"))
            .ok()
            .and_then(|v| v.dyn_into::<HtmlVideoElement>().ok());
        let answer = match (verdict.as_deref(), player) {
            (Some("ok"), Some(player)) => {
                let first_frame = Reflect::get(&item, &JsValue::from_str("pixels"))
                    .ok()
                    .map(|v| Uint8Array::new(&v).to_vec())
                    .unwrap_or_default();
                let (reverse_verdict, reverse) = parse_reverse_answer(&item);
                let seconds = seconds_of(&player);
                players.push(VideoPlayer {
                    name: name.clone(),
                    player,
                    reverse,
                    first_frame,
                });
                ImageVerdict::Video {
                    width: js_finite(&item, "width").map_or(0, |v| v as u32),
                    height: js_finite(&item, "height").map_or(0, |v| v as u32),
                    seconds,
                    reverse: reverse_verdict,
                }
            }
            (Some("ok" | "rejected"), _) => ImageVerdict::Rejected,
            _ => ImageVerdict::Missing,
        };
        verdicts.push((name, answer));
    }
    (verdicts, players)
}

/// «Картинки» → «Видео»: проигрыватели видео игры с местом каждого в атласе. `atlas_images` и
/// `atlas_rects` идут в порядке `images`; размер файла — кадр, удвоенный по высоте. `panel_videos` — номера
/// картинок, которые играют панели с `play_on_hover`, `loop_videos` — которые панели крутят по кругу.
fn video_sources(
    images: &[ImageDecl],
    atlas_images: &[atlas::AtlasImage],
    atlas_rects: &[ImagePlace],
    panel_videos: &[usize],
    loop_videos: &[usize],
    mut players: Vec<VideoPlayer>,
) -> Vec<VideoSource> {
    let mut sources = Vec::new();
    for (index, decl) in images.iter().enumerate().filter(|(_, decl)| decl.video) {
        let Some(place) = atlas_rects[index].whole() else {
            continue;
        };
        let at = players
            .iter()
            .position(|video| video.name == decl.name)
            .expect("load_rest succeeded: every declared video has a player");
        let VideoPlayer {
            player, reverse, ..
        } = players.remove(at);
        sources.push(VideoSource {
            image: index,
            player,
            reverse,
            role: if panel_videos.contains(&index) {
                VideoRole::Hover
            } else if loop_videos.contains(&index) {
                VideoRole::Loop
            } else {
                VideoRole::World
            },
            width: atlas_images[index].width,
            height: atlas_images[index].height * 2,
            place,
        });
    }
    sources
}

fn js_point(point: [f64; 2]) -> JsValue {
    let pair = Array::new();
    pair.push(&JsValue::from_f64(point[0]));
    pair.push(&JsValue::from_f64(point[1]));
    pair.into()
}

fn js_point3(point: Vec3) -> JsValue {
    let triple = Array::new();
    for coordinate in point {
        triple.push(&JsValue::from_f64(coordinate));
    }
    triple.into()
}

/// «Рельеф» → «Дороги на рельефе»: сетку рельефа для рисования строят заново, когда дороги изменили землю или мир
/// собран заново.
fn refresh_terrain_mesh(mesh: &mut Option<TerrainMesh>, revision: &mut u64, game: &Game) {
    let now = game.world.terrain_revision();
    if now != *revision {
        *revision = now;
        *mesh = TerrainMesh::build(game.world.terrain(), game.scene.background);
    }
}

/// Ось дороги для `road_links`: ломаная точек `[x, y, z]` и изгиб оси в градусах.
fn js_axis(axis: &AxisView) -> (Array, JsValue) {
    let points = Array::new();
    for point in &axis.points {
        points.push(&js_point3(*point));
    }
    (points, JsValue::from_f64(axis.bend))
}

/// «Редактор», «Вызовы движка», `road_links`: связи дороги — ось ломаной точек с высотой профиля, изгиб оси,
/// ручка изгиба, точки связей с номерами связанных дорог, концы без связи и оси соседей.
fn js_road_links(links: &RoadLinks) -> JsValue {
    let obj = Object::new();
    let (points, bend) = js_axis(&links.axis);
    set(&obj, "axis", &points);
    set(&obj, "bend", &bend);
    set(&obj, "handle", &js_point3(links.handle));
    let linked = Array::new();
    for (point, road) in &links.links {
        let item = Object::new();
        set(&item, "point", &js_point3(*point));
        set(&item, "road", &JsValue::from_f64(f64::from(*road)));
        linked.push(&item);
    }
    set(&obj, "links", &linked);
    let ends = Array::new();
    for end in &links.ends {
        ends.push(&js_point3(*end));
    }
    set(&obj, "ends", &ends);
    let neighbours = Array::new();
    for (road, axis) in &links.neighbours {
        let item = Object::new();
        let (points, bend) = js_axis(axis);
        set(&item, "road", &JsValue::from_f64(f64::from(*road)));
        set(&item, "axis", &points);
        set(&item, "bend", &bend);
        neighbours.push(&item);
    }
    set(&obj, "neighbours", &neighbours);
    obj.into()
}

fn js_editor_camera(camera: &EditorCamera) -> JsValue {
    let obj = Object::new();
    set(
        &obj,
        "target",
        &js_point3([camera.target[0], camera.target[1], camera.target_z]),
    );
    set(&obj, "yaw", &JsValue::from_f64(camera.yaw));
    set(&obj, "pitch", &JsValue::from_f64(camera.pitch));
    set(&obj, "distance", &JsValue::from_f64(camera.distance));
    obj.into()
}

fn js_flat_editor_camera(camera: &FlatEditorCamera) -> JsValue {
    let obj = Object::new();
    set(&obj, "center", &js_point(camera.center));
    set(&obj, "view_height", &JsValue::from_f64(camera.view_height));
    obj.into()
}

/// A finite number stored under `key` of a JS object.
fn js_finite(object: &JsValue, key: &str) -> Option<f64> {
    Reflect::get(object, &JsValue::from_str(key))
        .ok()
        .and_then(|v| v.as_f64())
        .filter(|v| v.is_finite())
}

/// A pair of finite numbers stored under `key` of a JS object.
fn js_finite_pair(object: &JsValue, key: &str) -> Option<[f64; 2]> {
    let pair = Reflect::get(object, &JsValue::from_str(key)).ok()?;
    let pair = pair.dyn_into::<Array>().ok()?;
    let value = |index| pair.get(index).as_f64().filter(|v| v.is_finite());
    Some([value(0)?, value(1)?])
}

/// «Рельеф»: `[x, y]` или `[x, y, z]` под `key` — место и, если названа, высота основания.
fn js_place(object: &JsValue, key: &str) -> Option<([f64; 2], Option<f64>)> {
    let place = Reflect::get(object, &JsValue::from_str(key)).ok()?;
    let place = place.dyn_into::<Array>().ok()?;
    let value = |index| place.get(index).as_f64().filter(|v| v.is_finite());
    match place.length() {
        2 => Some(([value(0)?, value(1)?], None)),
        3 => Some(([value(0)?, value(1)?], Some(value(2)?))),
        _ => None,
    }
}

/// `transform_object`'s `{position, size, height?, rotation?}`, `position` — `[x, y]` или `[x, y, z]`;
/// `None` when `position` or `size` is not a pair of numbers, or a named `height`/`rotation` is not a
/// finite number.
fn parse_transform(t: &JsValue) -> Option<ObjectTransform> {
    let optional = |key: &str| -> Option<Option<f64>> {
        match Reflect::get(t, &JsValue::from_str(key)) {
            Ok(v) if v.is_undefined() || v.is_null() => Some(None),
            _ => js_finite(t, key).map(Some),
        }
    };
    let (position, z) = js_place(t, "position")?;
    Some(ObjectTransform {
        position,
        z,
        size: js_finite_pair(t, "size")?,
        height: optional("height")?,
        rotation: optional("rotation")?,
    })
}

/// `editor_camera`'s `{target, yaw, pitch, distance}`, `target` — `[x, y]` или `[x, y, z]`; `None` when any
/// of them is not a finite number. Камера без `z` в `target` стоит на высоте 0, а флаг говорит, что
/// высоту надо взять из рельефа.
fn parse_editor_camera(c: &JsValue) -> Option<(EditorCamera, bool)> {
    let (target, target_z) = js_place(c, "target")?;
    let camera = EditorCamera {
        target,
        target_z: target_z.unwrap_or(0.0),
        yaw: js_finite(c, "yaw")?,
        pitch: js_finite(c, "pitch")?,
        distance: js_finite(c, "distance")?,
    };
    Some((camera, target_z.is_none()))
}

/// `editor_camera`'s `{center, view_height}` в плоской сцене; `None`, когда `center` не пара чисел
/// или `view_height` не число больше нуля.
fn parse_flat_editor_camera(c: &JsValue) -> Option<FlatEditorCamera> {
    Some(FlatEditorCamera {
        center: js_finite_pair(c, "center")?,
        view_height: js_finite(c, "view_height").filter(|height| *height > 0.0)?,
    })
}

/// `set_terrain`'s `water`: таблица вида `water` файла рельефа или `undefined`. Что не разбирается как
/// JSON, доходит до ядра как `null` — оно отвечает на это ошибкой.
fn parse_water(water: &JsValue) -> Option<serde_json::Value> {
    if water.is_undefined() || water.is_null() {
        return None;
    }
    Some(
        JSON::stringify(water)
            .ok()
            .and_then(|text| text.as_string())
            .and_then(|text| serde_json::from_str(&text).ok())
            .unwrap_or(serde_json::Value::Null),
    )
}

fn draw_rect(paint: &RectPaint) -> DrawRect {
    let atlas_rect = paint.atlas_rect;
    DrawRect {
        position: paint.position,
        size: paint.size,
        color: paint.color,
        atlas_pos: [atlas_rect.x as f32, atlas_rect.y as f32],
        atlas_size: [atlas_rect.w as f32, atlas_rect.h as f32],
        rotation_quarters: f32::from(paint.rotation_quarters),
        atlas_layer: atlas_rect.sheet as f32,
        smooth: f32::from(u8::from(paint.smooth)),
        flip_x: f32::from(u8::from(paint.flip_x)),
        glow: f32::from(u8::from(paint.glow)),
        lean: paint.lean,
        angle: paint.angle,
        flame: paint.fire.map_or(0.0, |(kind, _)| kind.flag()),
        fire: paint.fire.map_or([0.0; 4], |(_, values)| values),
        clamp_rect: [
            atlas_rect.x as f32,
            atlas_rect.y as f32,
            atlas_rect.w as f32,
            atlas_rect.h as f32,
        ],
        lean_cut: paint.lean_cut,
        vertical_offsets: [0.0; 4],
    }
}

/// «Картинки» → «Кадры»: the world's own frame is picked by `motion`'s clock — world steps taken,
/// frozen exactly when the world stops stepping (paused, or on the outcome screen), outside a
/// partiya the editor's own clock — «Исполнение игры»: rendering never changes the world, this
/// just reads it. The layer ordering and fill choice are `atlas::compose_world_paints`'s job,
/// natively testable; this just turns each result into the GPU's own `DrawRect`.
/// «Камера»: this call's own scale/offset — the core camera in a battle, the editor camera outside
/// one (the whole scene until one is sent; требование 41). A free function (not an `Engine` method)
/// so `tick`/`step`/`seek`/`step_back` can call it while they already hold `game` mutably
/// borrowed from `self.game` — a `&self`/`&mut self` method there would conflict with that borrow.
fn frame_for(game: &Game, battle_view: bool, viewport: [f32; 2]) -> View {
    if game.scene.camera.is_some() {
        // «Редактор», «Сцена»: вне партии трёхмерная сцена видна камерой редактора.
        let space = if battle_view {
            game.camera_3d(viewport)
        } else {
            game.editor_camera_3d(viewport)
        };
        if let Some(camera) = space {
            return View::Space(camera);
        }
    }
    let (scale, offset) = if battle_view {
        game.camera_frame(viewport)
    } else {
        game.editor_flat_frame(viewport)
    };
    View::Flat { scale, offset }
}

/// Как мир виден в этом кадре: плоско, масштабом и сдвигом сцены, или трёхмерной камерой.
enum View {
    Flat { scale: f32, offset: [f32; 2] },
    Space(Camera3d),
}

/// «Курсор в мире», «Трёхмерная сцена» → «Мышь», требования 21, 23: точка под курсором в окне (в
/// трёхмерной сцене — с высотой) и место камеры, от которого щелчок идёт лучом, а при `orthographic` — начало
/// луча через точку окна: он идёт вдоль взгляда, а не из одного глаза. В трёхмерной сцене
/// точка не прижата к краю сцены: прижимает её шаг там, где она идёт как место сцены. Над горизонтом
/// камеры редактора — её точка на земле.
fn pointer_at(game: &Game, view: &View, window: [f32; 2]) -> (Vec3, Option<Vec3>) {
    match view {
        View::Flat { scale, offset } => {
            let cell = game.scene.window_to_scene_frame(window, *scale, *offset);
            ([cell[0], cell[1], 0.0], None)
        }
        View::Space(camera) => {
            let point = pointer_hit(
                &game.world,
                &game.scene,
                camera,
                [window[0] as f64, window[1] as f64],
            )
            .unwrap_or([camera.target[0], camera.target[1], camera.target_z]);
            (
                point,
                Some(camera.ray_origin([window[0] as f64, window[1] as f64])),
            )
        }
    }
}

/// «Камера», требование 12: recomputes the world cursor from the last known mouse position after
/// a step may have moved the camera under it — a no-op in replay, where only the recording itself
/// ever sets the cursor (требование 39), and while the mouse has not moved yet: an unknown point
/// stays unknown («Крайние случаи»).
fn recompute_cursor_after_step(
    game: &mut Game,
    battle_view: bool,
    viewport: [f32; 2],
    last_mouse_window_pos: Option<[f32; 2]>,
    is_replay: bool,
    session: Option<&mut PlaySession>,
) {
    if is_replay {
        return;
    }
    let Some(last_mouse_window_pos) = last_mouse_window_pos else {
        return;
    };
    let view = frame_for(game, battle_view, viewport);
    let (point, eye) = pointer_at(game, &view, last_mouse_window_pos);
    if game.cursor_point() == Some(point) && game.cursor_eye() == eye {
        return;
    }
    game.set_cursor_point(point, eye);
    if let Some(session) = session {
        session.record_cursor(game);
    }
}

fn to_draw_rects(paints: Vec<RectPaint>) -> Vec<DrawRect> {
    paints.iter().map(draw_rect).collect()
}

/// «Облака»: небо при каждом запуске своё — зерно случайности облаков берётся у браузера.
fn seeded_motion() -> Motion {
    let mut motion = Motion::default();
    motion.seed_clouds((js_sys::Math::random() * u64::MAX as f64) as u64);
    motion
}

/// «Ветер и частицы» → «Часы движения»: доводит наклоны и кадры качающихся объектов `game`, его
/// частицы, огни и облака до часов `motion` — раз в кадр, перед тем как их рисовать. `layers` — как камера
/// этого кадра видит сцену: от неё кольцо облаков.
fn update_motion(motion: &mut Motion, game: &Game, images: &[ImageDecl], layers: &LayerView) {
    let wind = game.wind();
    motion.update(wind[0], atlas::sway_objects(&game.world, images));
    motion.update_3d(wind, crate::render::models::sway_objects_3d(&game.world));
    motion.update_particles(
        game.has_world(),
        wind,
        atlas::particle_emitters(&game.world, images),
    );
    motion.update_fires(game.has_world(), wind, atlas::fire_objects(&game.world));
    let camera = Camera {
        scene_middle: f64::from(game.scene.width) / 2.0,
        view: layers,
    };
    motion.update_clouds(
        game.has_world(),
        wind[0],
        camera,
        atlas::cloud_skies(&game.world),
    );
}

/// Как камера кадра `view` видит плоскую сцену; у трёхмерной слоёв глубины нет.
fn layers_of(game: &Game, view: &View, viewport: [f32; 2]) -> LayerView {
    match view {
        View::Flat { scale, offset } => LayerView::of_frame(&game.scene, *scale, *offset, viewport),
        View::Space(_) => LayerView::default(),
    }
}

fn compose_instances(
    game: &Game,
    motion: &Motion,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    layers: &LayerView,
) -> Vec<DrawRect> {
    to_draw_rects(atlas::compose_world_paints(
        &game.world,
        &game.scene,
        game.world.ids(),
        motion,
        images,
        atlas_rects,
        layers,
    ))
}

/// «Мир на экране» → «Земля», требования 18, 20–21: the visible tiles under the world's current
/// camera frame — drawn everywhere the world itself is drawn (`draw`/`tick`, battle or not),
/// always first in the caller's own instance list so every object draws on top of them.
fn compose_ground_instances(
    ground: &[GroundLayer],
    visible: CellRange,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> Vec<DrawRect> {
    to_draw_rects(atlas::compose_ground_paints(
        ground,
        visible,
        images,
        atlas_rects,
    ))
}

/// A rectangle filled by `paint` — a world image over its object; `None` for a frame with no
/// opaque points.
fn fill_rect(position: [f32; 2], size: [f32; 2], paint: FillPaint) -> Option<RectPaint> {
    RectPaint::flat(
        position,
        size,
        paint.color,
        paint.atlas_rect,
        paint.smooth,
        paint.glow,
    )
    .cropped(paint.crop)
}

/// «Подсказка»: что нужно подсказке этого кадра — память о том, над чем курсор, сам курсор в точках окна
/// (`None`, пока мышь не двигалась) и время окна в секундах.
struct TooltipInput<'a> {
    hover: &'a mut TooltipHover,
    pointer: Option<[f32; 2]>,
    now: f64,
}

/// Кусок интерфейса для видеокарты: выборка прижата к краю кадра `frame`, а не к краю куска.
fn ui_draw_rect(paint: &UiPaint) -> DrawRect {
    let frame = paint.frame;
    DrawRect {
        clamp_rect: [
            frame.x as f32,
            frame.y as f32,
            frame.w as f32,
            frame.h as f32,
        ],
        ..draw_rect(&paint.paint)
    }
}

/// Заливка элемента экрана на `rect` — девятью кусками у картинки с полями — в конец `rects`.
#[allow(clippy::too_many_arguments)]
fn push_fill(
    rects: &mut Vec<DrawRect>,
    paints: &mut Vec<UiPaint>,
    fill: &Fill,
    rect: [f32; 4],
    image_scale: f32,
    ui_elapsed_steps: f64,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) {
    paints.clear();
    atlas::ui_fill_paints(
        fill,
        rect,
        image_scale,
        ui_elapsed_steps,
        images,
        atlas_rects,
        paints,
    );
    rects.extend(paints.iter().map(ui_draw_rect));
}

/// Panels, buttons and bars become `DrawRect`s in `screens.json` points; labels and button captions
/// become `TextDraw`s. «Интерфейс игры» → «Отрисовка»: elements draw in list order (panels can sit
/// under buttons on the same screen), text always ends up on top of every rectangle because it
/// is collected separately and drawn as its own pass, never interleaved with the rects; the tooltip
/// is a layer of its own above all of it. A list draws its visible rows and its scroll bar at its own
/// place in the order — «Элемент при объекте», «Список». «Картинки» → «Кадры»: `ui_elapsed_steps` is
/// window time, already converted to steps — never frozen, unlike the world's own frame in
/// `compose_instances`. «Раскладка экрана»: the renderer gets this window's interface scale here.
/// «Ветер и частицы» → «На экране»: the screen's own particles are brought up to window time here, from the
/// same layout, and each panel's particles are drawn right over it — the next element in the list covers them.
#[allow(clippy::too_many_arguments)]
fn compose_ui(
    renderer: &mut Renderer,
    motion: &mut Motion,
    book_motion: &mut book::Motion,
    config: &ScreensConfig,
    state: &mut ScreenState,
    world: &World,
    properties: &PropertyTable,
    mouse: &MouseState,
    tooltip: TooltipInput<'_>,
    window: [f32; 2],
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    ui_elapsed_steps: f64,
    trails: &mut Trails,
    steps: u64,
) -> UiLayers {
    let screen_id = state.active();
    let frame = config.ui_frame(screen_id, window);
    renderer.set_ui_scale(frame.scale);
    let screen = &config.screens[screen_id];
    let mut layers = UiLayers {
        rects: Vec::with_capacity(screen.elements.len()),
        ..UiLayers::default()
    };
    layers.ensure_batch(None);
    let mut paints = Vec::new();
    let (choices, page_text_opacity, turning_page) = if let Some(book) = &screen.book
        && let Some(selected) = book.selected(state)
    {
        let position = book_motion.update(state.opened(), selected, tooltip.now);
        let frame = book::draw(
            &mut layers.rects,
            book,
            frame.viewport,
            position,
            images,
            atlas_rects,
        );
        let place = &book.bookmarks[frame.page].place;
        state.show_book_page(frame.page);
        (
            state.choices(config).with_preview(&book.group, place),
            frame.text_opacity,
            frame.turning,
        )
    } else {
        (state.choices(config), 1.0, false)
    };
    let parts = interface::layout(screen, screen_id, world, state, frame.viewport);
    let place = screens::hover_place(&parts, tooltip.pointer.map(|pointer| frame.point(pointer)));
    let lit = state.lit(screen, place);
    let cell = screen.cell_pixels.unwrap_or(1.0);
    motion.update_screen_particles(
        state.opened(),
        ui_elapsed_steps,
        screen.wind,
        atlas::screen_emitters(&parts, cell),
    );
    let screen_particles = motion.screen_particles();
    let mut panel_videos = Vec::new();
    let mut trail_pass = trails.pass(TrailOwner::Screen(screen_id), steps);
    let mut particle_paints =
        atlas::screen_particle_paints(&parts, &lit, screen_particles, cell).peekable();
    for (index, part) in parts.iter().enumerate() {
        let part_clip = match part {
            Part::BoardArea { .. } => continue,
            Part::BoardLine { clip, .. } => Some(*clip),
            Part::Element(placed) => placed.clip,
            Part::ScrollBar { .. } => None,
        };
        layers.ensure_batch(part_clip);
        let placed = match part {
            Part::BoardArea { .. } => continue,
            Part::ScrollBar { rect, color } => {
                layers.rects.push(draw_rect(&RectPaint::flat(
                    [rect[0], rect[1]],
                    [rect[2], rect[3]],
                    *color,
                    atlas::WHITE_PIXEL,
                    false,
                    false,
                )));
                continue;
            }
            Part::BoardLine {
                rect, angle, color, ..
            } => {
                layers.rects.push(draw_rect(&RectPaint {
                    angle: *angle,
                    ..RectPaint::flat(
                        [rect[0], rect[1]],
                        [rect[2], rect[3]],
                        *color,
                        atlas::WHITE_PIXEL,
                        false,
                        false,
                    )
                }));
                continue;
            }
            Part::Element(placed) => placed,
        };
        // «Видео на панели»: видео панели ведёт ход, пока панель на экране, видна она сейчас или нет. Без
        // `play_on_hover` — по кругу временем окна.
        if let screens::Element::Panel {
            fill: PanelFill::Fixed(Fill::Image { image, .. }),
            play_on_hover,
            rest_at,
            idle,
            ..
        } = placed.element
        {
            let play = match play_on_hover {
                Some(target) => Some(PanelPlay::Hover {
                    hovering: lit.contains(*target),
                    held: lit.is_held(*target),
                    rest_at: *rest_at,
                    idle: *idle,
                    now: ui_elapsed_steps * STEP_SECONDS,
                }),
                None if images[*image].video => Some(PanelPlay::Loop {
                    now: ui_elapsed_steps * STEP_SECONDS,
                    opened: state.opened(),
                }),
                None => None,
            };
            if let Some(play) = play {
                panel_videos.push(PanelInput {
                    image: *image,
                    play,
                });
            }
        }
        // «Выбор»: видео из подстановки идёт по кругу, как видео панели без `play_on_hover`.
        if let screens::Element::Panel {
            fill: PanelFill::Choice { choice, names, .. },
            ..
        } = placed.element
            && let Some(image) = choices.image(choice, names)
            && images[image].video
        {
            panel_videos.push(PanelInput {
                image,
                play: PanelPlay::Loop {
                    now: ui_elapsed_steps * STEP_SECONDS,
                    opened: state.opened(),
                },
            });
        }
        // «Наведение», «Выбор»: видимость элемента зависит от положения курсора и выбора.
        if !placed.element.visible_over(&lit) {
            continue;
        }
        let rect = placed.rect;
        let scale = placed.scale;
        let mut fill = |fill: &Fill, rect: [f32; 4], image_scale: f32| {
            push_fill(
                &mut layers.rects,
                &mut paints,
                fill,
                rect,
                image_scale,
                ui_elapsed_steps,
                images,
                atlas_rects,
            );
        };
        match placed.element {
            screens::Element::Panel {
                fill: PanelFill::Fixed(panel_fill),
                image_scale,
                ..
            } => fill(panel_fill, rect, *image_scale * scale),
            // «Элемент при объекте»: картинку называет свойство объекта; картинку, которую панель не берёт
            // (видео, `frame_by`, `size`), — не рисуем, как и неизвестное имя.
            screens::Element::Panel {
                fill: PanelFill::Own { image, opacity },
                image_scale,
                ..
            } => {
                let image = placed
                    .object
                    .and_then(|id| image.resolve(world, id, properties))
                    .filter(|&image| {
                        let decl = &images[image];
                        !decl.video && decl.frame_by.is_none() && decl.size.is_none()
                    });
                if let Some(image) = image {
                    fill(
                        &Fill::Image {
                            image,
                            opacity: *opacity,
                        },
                        rect,
                        *image_scale * scale,
                    );
                }
            }
            // «Выбор»: картинку или видео называет выбранное место; нет выбора, картинки или картинка, которую
            // панель не берёт (`frame_by`, `size`), — панели не видно.
            screens::Element::Panel {
                fill:
                    PanelFill::Choice {
                        choice,
                        names,
                        opacity,
                    },
                image_scale,
                ..
            } => {
                let image = choices.image(choice, names).filter(|&image| {
                    let decl = &images[image];
                    decl.frame_by.is_none() && decl.size.is_none()
                });
                if let Some(image) = image {
                    fill(
                        &Fill::Image {
                            image,
                            opacity: *opacity,
                        },
                        rect,
                        *image_scale * scale,
                    );
                }
            }
            screens::Element::Bar {
                fill: bar_fill,
                back,
                trail,
                image_scale,
                ..
            } => {
                // «Шкала»: нет у объекта свойства `value` или `max` — шкалы нет совсем.
                let Some(share) = interface::bar_share(placed.element, placed.object, world) else {
                    continue;
                };
                if let Some(back) = back {
                    fill(back, rect, *image_scale * scale);
                }
                // «След потери»: под заливкой, над подложкой.
                if let Some(trail) = trail
                    && let Some(object) = placed.object
                    && let Some(edge) = trail_pass.observe(
                        placed.key.element,
                        placed.key.inner,
                        object,
                        world.generation(object),
                        share,
                    )
                    && let Some(trail_rect) = interface::bar_fill_rect(rect, edge)
                {
                    fill(trail, trail_rect, *image_scale * scale);
                }
                if let Some(fill_rect) = interface::bar_fill_rect(rect, share) {
                    fill(bar_fill, fill_rect, *image_scale * scale);
                }
            }
            screens::Element::Label {
                text,
                font,
                font_size,
                color,
                align,
                wrap,
                ..
            } => {
                if placed.element.show_on_pointer().is_some() && turning_page {
                    continue;
                }
                let mut color = *color;
                color[3] *= page_text_opacity;
                layers.texts.push(TextDraw {
                    text: screens::format_text_with(
                        text,
                        world,
                        properties,
                        placed.object,
                        Some(choices),
                    ),
                    font: *font,
                    font_size_px: *font_size * scale,
                    color,
                    align: *align,
                    wrap: *wrap,
                    rect_px: rect,
                });
            }
            screens::Element::Button {
                text,
                font,
                font_size,
                text_color,
                fill: button_fill,
                fill_hover,
                fill_pressed,
                image_scale,
                text_color_disabled,
                ..
            } => {
                let chosen =
                    screens::button_fill(button_fill, fill_hover, fill_pressed, placed.key, mouse);
                fill(chosen, rect, *image_scale * scale);
                let mut color =
                    screens::button_text_color(*text_color, *text_color_disabled, placed.locked);
                color[3] *= page_text_opacity;
                // Button captions have no `align` field in the data — «Интерфейс игры»: they
                // always sit centered in the button.
                layers.texts.push(TextDraw {
                    text: screens::format_text_with(
                        text,
                        world,
                        properties,
                        placed.object,
                        Some(choices),
                    ),
                    font: *font,
                    font_size_px: *font_size * scale,
                    color,
                    align: screens::Align::Center,
                    wrap: false,
                    rect_px: rect,
                });
            }
            screens::Element::Slider {
                setting,
                track,
                fill: slider_fill,
                knob,
                knob_size,
                image_scale,
                ..
            } => {
                let (fill_rect, knob_rect) =
                    interface::slider_parts(rect, *knob_size, state.volume(*setting));
                if let Some(track) = track {
                    fill(track, rect, *image_scale);
                }
                if let Some(slider_fill) = slider_fill {
                    fill(slider_fill, fill_rect, *image_scale);
                }
                fill(knob, knob_rect, 1.0);
            }
            screens::Element::Switch {
                setting, on, off, ..
            } => fill(
                if state.toggle_is_on(*setting) {
                    on
                } else {
                    off
                },
                rect,
                1.0,
            ),
            screens::Element::Key {
                key,
                font,
                font_size,
                text_color,
                waiting_text,
                waiting_color,
                fill: key_fill,
                ..
            } => {
                if let Some(key_fill) = key_fill {
                    fill(key_fill, rect, 1.0);
                }
                let (text, mut color) = if state.awaiting_key() == Some(key.as_str()) {
                    (waiting_text.clone(), waiting_color.unwrap_or(*text_color))
                } else {
                    (state.player_key_name(key), *text_color)
                };
                color[3] *= page_text_opacity;
                layers.texts.push(TextDraw {
                    text,
                    font: *font,
                    font_size_px: *font_size,
                    color,
                    align: screens::Align::Center,
                    wrap: false,
                    rect_px: rect,
                });
            }
            screens::Element::List { .. } | screens::Element::Board(_) => {}
        }
        // «На экране»: частицы панели — сразу поверх неё, до следующего элемента списка.
        while let Some((_, paint)) = particle_paints.next_if(|(at, _)| *at == index) {
            layers.rects.push(draw_rect(&paint));
        }
    }
    // Частицы ушедших источников доживают поверх элементов, под текстом.
    layers.ensure_batch(None);
    layers.rects.extend(
        screen_particles
            .orphan_sprites()
            .map(|(_, sprite)| draw_rect(&atlas::screen_particle_paint(&sprite, cell))),
    );
    layers.finish_batches();
    renderer.set_panel_videos(&panel_videos);
    let drag = screens::dragged_button(&parts, mouse, world, state.opened());
    if let Some((source, drag)) = drag {
        let image = match &drag.image {
            screens::ImageRef::Fixed(image) => Some(*image),
            image => source
                .object
                .and_then(|id| image.resolve(world, id, properties)),
        };
        if let Some(image) = image.filter(|&image| {
            let decl = &images[image];
            !decl.video && decl.frame_by.is_none() && decl.size.is_none()
        }) {
            let [x, y] = frame.point(mouse.position);
            let [width, height] = drag.size;
            push_fill(
                &mut layers.tooltip_rects,
                &mut paints,
                &Fill::Image {
                    image,
                    opacity: 1.0,
                },
                [x - width / 2.0, y - height / 2.0, width, height],
                1.0,
                ui_elapsed_steps,
                images,
                atlas_rects,
            );
        }
    }
    if let Some(style) = &config.tooltip {
        let pointer = tooltip.pointer.filter(|_| drag.is_none());
        let shown = tooltip.hover.show(
            &parts,
            screen_id,
            pointer.map(|pointer| frame.point(pointer)),
            mouse,
            tooltip.now,
            style,
            world,
            properties,
        );
        if let Some(shown) = shown {
            compose_tooltip(
                renderer,
                &mut layers,
                &shown,
                style,
                frame.viewport,
                images,
                atlas_rects,
                ui_elapsed_steps,
            );
        }
    }
    layers
}

/// «Подсказка»: плашка под шириной текста и сам текст в одну строку — в слой над всем интерфейсом.
#[allow(clippy::too_many_arguments)]
fn compose_tooltip(
    renderer: &mut Renderer,
    layers: &mut UiLayers,
    shown: &interface::TooltipShow,
    style: &screens::TooltipStyle,
    viewport: [f32; 2],
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    ui_elapsed_steps: f64,
) {
    let text_width = renderer.text_width(&shown.text, style.font, style.font_size);
    let line_height = text_area::line_height(style.font_size, false);
    let rect =
        interface::tooltip_rect(shown.element_rect, text_width, line_height, style, viewport);
    let mut paints = Vec::new();
    push_fill(
        &mut layers.tooltip_rects,
        &mut paints,
        &style.fill,
        rect,
        style.image_scale,
        ui_elapsed_steps,
        images,
        atlas_rects,
    );
    layers.tooltip_texts.push(TextDraw {
        text: shown.text.clone(),
        font: style.font,
        font_size_px: style.font_size,
        color: style.text_color,
        align: screens::Align::Center,
        wrap: false,
        rect_px: [rect[0], rect[1] + style.padding[1], rect[2], line_height],
    });
}

/// «Надписи, полоски и картинки в мире», требование 17: полоски, надписи и картинки мира этого
/// кадра. `cell` — клетка надписей плоской сцены; в трёхмерной (`camera`) всё сразу в точках окна.
fn world_element_draws(
    game: &Game,
    screens_config: &ScreensConfig,
    camera: Option<&Camera3d>,
    layers: &LayerView,
    cell: f64,
) -> WorldDraws {
    match camera {
        None => world_elements::compute_world_draws_scaled(
            &game.world,
            &game.scene,
            &game.properties,
            &screens_config.world_elements,
            layers,
            cell,
        ),
        Some(camera) => world_elements::compute_world_draws_3d(
            &game.world,
            &game.scene,
            &game.properties,
            &screens_config.world_elements,
            camera,
        ),
    }
}

/// «Надписи, полоски и картинки в мире», требование 6: объект, чья картинка в мире стоит под точкой
/// окна `pointer` в кадре `view`; из нескольких — верхняя. `None`, если в игре нет картинок в мире.
fn image_object_under(
    game: &Game,
    screens_config: &ScreensConfig,
    view: &View,
    viewport: [f32; 2],
    pointer: [f32; 2],
) -> Option<u32> {
    let has_images = screens_config
        .world_elements
        .iter()
        .any(|element| matches!(element.kind, WorldElementKind::Image { .. }));
    if !has_images {
        return None;
    }
    let (images, point) = match view {
        View::Flat { scale, offset } => {
            let layers = LayerView::of_frame(&game.scene, *scale, *offset, viewport);
            let cell = game.scene.label_cell(*scale, viewport);
            let (_, _, images) = world_element_draws(game, screens_config, None, &layers, cell);
            let point = [
                (pointer[0] - offset[0]) / scale,
                (pointer[1] - offset[1]) / scale,
            ];
            (images, point)
        }
        View::Space(camera) => {
            let (_, _, images) = world_element_draws(
                game,
                screens_config,
                Some(camera),
                &LayerView::default(),
                1.0,
            );
            (images, pointer)
        }
    };
    world_elements::image_object_at(&images, point)
}

/// Прямоугольник картинки в мире — всегда её первый кадр.
fn world_image_rect(
    draw: &ImageDraw,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) -> Option<DrawRect> {
    let paint = atlas::first_frame_paint(draw.image, images, atlas_rects);
    fill_rect(draw.position, draw.size, paint).map(|rect| draw_rect(&rect))
}

/// Подложка, след или заливка полоски в мире — цветом или картинкой; картинка с полями тянется девятью кусками
/// в масштабе высоты полоски.
fn push_world_bar_part(
    instances: &mut Vec<DrawRect>,
    paints: &mut Vec<UiPaint>,
    part: &WorldRect,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
) {
    if part.size[0] <= 0.0 {
        return;
    }
    let fill = match part.image {
        Some(image) => Fill::Image {
            image,
            opacity: 1.0,
        },
        None => Fill::Color(part.color),
    };
    let scale = atlas::bar_image_scale(&fill, part.size[1], images, atlas_rects);
    let rect = [
        part.position[0],
        part.position[1],
        part.size[0],
        part.size[1],
    ];
    push_fill(
        instances,
        paints,
        &fill,
        rect,
        scale,
        0.0,
        images,
        atlas_rects,
    );
}

/// «Надписи, полоски и картинки в мире», требования 5, 13, 17, 37: слой мира над готовыми
/// прямоугольниками `instances` (объекты мира — те же, что рисуют сами себя): полоски, картинки и
/// надписи вперемешку в порядке списка `world_elements`, текст поверх полосок. Рисуется везде, где
/// нарисован мир, в партии или нет, — в отличие от `compose_ui`, без оглядки на живую сессию или
/// повтор.
#[allow(clippy::too_many_arguments)]
fn compose_world_elements(
    game: &Game,
    screens_config: &ScreensConfig,
    camera: Option<&Camera3d>,
    layers: &LayerView,
    cell: f64,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    mut instances: Vec<DrawRect>,
    trails: Option<&mut Trails>,
) -> WorldOverlay {
    let (mut bars, labels, image_draws) =
        world_element_draws(game, screens_config, camera, layers, cell);
    if let Some(trails) = trails {
        let mut pass = trails.pass(TrailOwner::World, game.step_count());
        world_elements::add_trails(
            &mut bars,
            &screens_config.world_elements,
            &game.world,
            &mut pass,
        );
    }
    let mut paints = Vec::new();
    let mut runs = vec![WorldRun::Rects(0..instances.len())];
    let mut texts = Vec::with_capacity(labels.len());
    let order = world_elements::overlay_runs(&bars, &labels, &image_draws);
    let mut bars = bars.iter();
    let mut labels = labels.into_iter();
    let mut image_draws = image_draws.iter();
    for run in order {
        match run {
            OverlayRun::Bars(count) => {
                let start = instances.len();
                for bar in bars.by_ref().take(count) {
                    for part in bar.back.iter().chain(&bar.trail).chain([&bar.fill]) {
                        push_world_bar_part(&mut instances, &mut paints, part, images, atlas_rects);
                    }
                }
                runs.push(WorldRun::Rects(start..instances.len()));
            }
            OverlayRun::Images(count) => {
                let start = instances.len();
                instances.extend(
                    image_draws
                        .by_ref()
                        .take(count)
                        .filter_map(|draw| world_image_rect(draw, images, atlas_rects)),
                );
                runs.push(WorldRun::Rects(start..instances.len()));
            }
            OverlayRun::Labels(count) => {
                let start = texts.len();
                texts.extend(labels.by_ref().take(count).map(|label| WorldTextDraw {
                    text: label.text,
                    font: label.font,
                    font_size_cells: label.font_size,
                    color: label.color,
                    align: label.align,
                    rect_cells: [
                        label.position[0],
                        label.position[1],
                        label.size[0],
                        label.size[1],
                    ],
                }));
                runs.push(WorldRun::Texts(start..texts.len()));
            }
        }
    }
    WorldOverlay {
        instances,
        texts,
        runs,
    }
}

/// «Трёхмерная сцена»: кадр мира в данные для видеокарты — фигуры по видам, вершины плиток и
/// плоских объектов на земле, камера, солнце.
fn gpu_frame_parts(frame: &Frame3d) -> (Globals3d, Vec<GroundVertex>, [Vec<ShapeInstance>; 4]) {
    let globals = Globals3d {
        view_proj: frame.view_proj,
        light_view_proj: frame.light_view_proj,
        sun: frame.sun,
        shade: [frame.shadow, frame.depth_per_cell, frame.shadow_offset, 0.0],
        eye: frame.eye,
        shade_color: [
            frame.shade_color[0],
            frame.shade_color[1],
            frame.shade_color[2],
            0.0,
        ],
        sun_light: [
            frame.sun_light[0],
            frame.sun_light[1],
            frame.sun_light[2],
            0.0,
        ],
        sky_light: [
            frame.sky_light[0],
            frame.sky_light[1],
            frame.sky_light[2],
            0.0,
        ],
        water: [frame.water[0], frame.water[1], frame.water[2], 0.0],
        water_bounds: frame.water_bounds,
    };
    let ground = frame
        .surface
        .iter()
        .map(|vertex| GroundVertex {
            position: vertex.position,
            normal: vertex.normal,
            uv: vertex.uv,
            color: vertex.color,
            uv_min: vertex.uv_min,
            uv_max: vertex.uv_max,
            sheet: [vertex.layer, vertex.smooth, vertex.glow],
        })
        .collect();
    let mut shapes: [Vec<ShapeInstance>; 4] = Default::default();
    for shape in &frame.shapes {
        // `Shape` идёт в порядке `Shape::ALL`, как и сетки в `render::gpu3d`.
        shapes[shape.shape as usize].push(ShapeInstance {
            placement: [shape.center[0], shape.center[1], shape.cos, shape.sin],
            dims: [shape.size[0], shape.size[1], shape.height, shape.cap_height],
            color: shape.color,
            base: shape.base,
        });
    }
    (globals, ground, shapes)
}

fn refresh_water_map(
    terrain: Option<&TerrainMesh>,
    game: &Game,
    water_map: &mut Option<WaterMap>,
    water_map_key: &mut Option<u64>,
) {
    let terrain_id = terrain.map_or(0, |m| m.id);
    let key = water_map::water_map_key(terrain_id, game);
    if *water_map_key != Some(key) {
        *water_map = water_map::build_water_map(key, game);
        *water_map_key = Some(key);
    }
}

/// Рисует мир и интерфейс одного кадра: плоскую сцену прежним путём, трёхмерную — тенями, глубиной
/// и надписями над фигурами. `config` — `None` вне загруженных экранов: тогда нет и надписей в мире.
#[allow(clippy::too_many_arguments)]
fn render_world(
    renderer: &mut Renderer,
    game: &Game,
    motion: &Motion,
    config: Option<&ScreensConfig>,
    images: &[ImageDecl],
    atlas_rects: &[ImagePlace],
    terrain: Option<&TerrainMesh>,
    water_map: Option<&WaterMap>,
    flat_shapes: &mut FlatShapes,
    view: &View,
    viewport: [f32; 2],
    ui: &UiLayers,
    trails: Option<&mut Trails>,
) -> Result<(), String> {
    match view {
        View::Flat { scale, offset } => {
            renderer.refresh_videos();
            renderer.set_world_frame(*scale, *offset);
            let visible = game.scene.visible_cell_range(*scale, *offset, viewport);
            let mut world_instances =
                compose_ground_instances(&game.ground, visible, images, atlas_rects);
            let layers = LayerView::of_frame(&game.scene, *scale, *offset, viewport);
            world_instances.extend(compose_instances(
                game,
                motion,
                images,
                atlas_rects,
                &layers,
            ));
            // «Надписи и полоски в мире», требование 37: рисуются везде, где нарисован мир — в
            // редакторе вне партии тоже, в отличие от интерфейса, который виден только в партии.
            let overlay = match config {
                Some(config) => {
                    let cell = game.scene.label_cell(*scale, viewport);
                    compose_world_elements(
                        game,
                        config,
                        None,
                        &layers,
                        cell,
                        images,
                        atlas_rects,
                        world_instances,
                        trails,
                    )
                }
                None => WorldOverlay::of_rects(world_instances),
            };
            renderer.render_frame(&overlay, ui)
        }
        View::Space(camera) => {
            // Полоски и надписи над фигурами посчитаны сразу в точках окна.
            renderer.set_world_frame(1.0, [0.0, 0.0]);
            let frame =
                scene3d::compose_frame3d(game, camera, motion, images, atlas_rects, flat_shapes);
            let overlay = match config {
                Some(config) => compose_world_elements(
                    game,
                    config,
                    Some(camera),
                    &LayerView::default(),
                    1.0,
                    images,
                    atlas_rects,
                    Vec::new(),
                    trails,
                ),
                None => WorldOverlay::default(),
            };
            let (globals, ground, shapes) = gpu_frame_parts(&frame);
            let parts = Scene3dFrame {
                globals,
                terrain,
                water_map,
                ground: &ground,
                shapes: [&shapes[0], &shapes[1], &shapes[2], &shapes[3]],
                models: ModelsFrame {
                    objects: &frame.models,
                    dissolving: &frame.models_dissolving,
                    bones: &frame.model_bones,
                    pieces: &frame.road_pieces,
                    junctions: &frame.road_junctions,
                    bent: &frame.road_bent,
                    blended: &frame.blended,
                },
            };
            renderer.render_frame_3d(&parts, &overlay, ui)
        }
    }
}

/// `set_covers`'s `masks`: `[{width, height, pixels: Uint8Array}]`. Что не число, не больше нуля или не
/// байты, доходит до ядра как нулевой размер или пустые байты — оно отвечает на это ошибкой.
fn parse_cover_masks(masks: &JsValue) -> Vec<CoverMask> {
    if masks.is_undefined() || masks.is_null() {
        return Vec::new();
    }
    Array::from(masks)
        .iter()
        .map(|item| CoverMask {
            width: js_finite(&item, "width").map_or(0, |v| v as u32),
            height: js_finite(&item, "height").map_or(0, |v| v as u32),
            pixels: Reflect::get(&item, &JsValue::from_str("pixels"))
                .ok()
                .map(|v| Uint8Array::new(&v).to_vec())
                .unwrap_or_default(),
        })
        .collect()
}

/// `terrain_heights`'s answer and `terrain_readings`'s: `{density, columns, rows, heights, effective,
/// water}`.
fn js_terrain_readings(terrain: &edit::TerrainHeights) -> JsValue {
    let obj = Object::new();
    set(&obj, "density", &JsValue::from_f64(terrain.density as f64));
    set(&obj, "columns", &JsValue::from_f64(terrain.columns as f64));
    set(&obj, "rows", &JsValue::from_f64(terrain.rows as f64));
    set(
        &obj,
        "heights",
        &Float64Array::from(terrain.heights.as_slice()),
    );
    set(
        &obj,
        "effective",
        &Float64Array::from(terrain.effective.as_slice()),
    );
    let water = terrain.water.as_ref().map_or(JsValue::NULL, |water| {
        JSON::parse(&water.to_string()).unwrap_or(JsValue::NULL)
    });
    set(&obj, "water", &water);
    obj.into()
}

/// «Редактор», «Вызовы движка»: рельеф игры без видеокарты и без `Engine.create` — для команды мазков.
/// `game_json` — текст `game.json`, `terrain_json` — текст файла рельефа или `null`, `stamps` —
/// `[{name, text}]`, как в `load`. Возвращает то же, что `terrain_heights` после загрузки: `{density,
/// columns, rows, heights, effective, water}`; без файла рельефа — нули сетки сцены и `null` вместо
/// воды. Ошибка — `{error}` с текстом: каждая строка — `файл → путь: сообщение`, как при загрузке.
#[wasm_bindgen]
pub fn terrain_readings(game_json: &str, terrain_json: Option<String>, stamps: JsValue) -> JsValue {
    let stamp_texts = parse_table_texts(&stamps);
    match edit::terrain_readings(game_json, terrain_json.as_deref(), &stamp_texts) {
        Ok(terrain) => js_terrain_readings(&terrain),
        Err(errors) => {
            let text = errors
                .iter()
                .map(|e| match e.path.is_empty() {
                    true => format!("{}: {}", e.file, e.message),
                    false => format!("{} → {}: {}", e.file, e.path, e.message),
                })
                .collect::<Vec<_>>()
                .join("\n");
            let obj = Object::new();
            set(&obj, "error", &JsValue::from_str(&text));
            obj.into()
        }
    }
}

/// The engine, one per canvas. See the crate's README / contract notes for the exact JS-side
/// call sequence: `create` once, then loading in three passes — `read_entry`, `read_texts`,
/// `load` — «Звук» → «Загрузка и проверка», then `key_down`/
/// `key_up`, `mouse_move`/`mouse_down`/`mouse_up` and `resize`/`set_pixel_ratio` as events
/// happen, and `tick` once per `requestAnimationFrame`.
#[wasm_bindgen]
pub struct Engine {
    renderer: Renderer,
    game: Option<Game>,
    screens_config: Option<ScreensConfig>,
    screen_state: Option<ScreenState>,
    runner: Runner,
    mouse: MouseState,
    /// «Подсказка»: над каким элементом курсор и с какого времени окна — не ввод, в запись не идёт.
    tooltip_hover: TooltipHover,
    /// «Шкала» → «След потери»: вид, а не состояние игры — в запись и сохранение не идёт.
    trails: Trails,
    book_motion: book::Motion,
    ui_queue: UiQueue,
    pending_config: load::PendingConfig,
    /// «Картинки»: `files.images`, in `ImageId` order — kept here (not just inside `Game`) so
    /// `compose_instances`/`compose_ui` can look up each image's `frames`/`frame_steps` without
    /// the core knowing anything about frames or atlases.
    images: Vec<ImageDecl>,
    /// Where `load()`'s atlas build put each declared image's whole strip — parallel to `images`.
    atlas_rects: Vec<ImagePlace>,
    /// «Рельеф» → «Вид»: сетка рельефа и воды, построенная при загрузке; `None`, пока в сцене нет файла
    /// высот.
    terrain_mesh: Option<TerrainMesh>,
    /// Номер состояния высот земли, по которому построена `terrain_mesh` (`World::terrain_revision`).
    terrain_revision: u64,
    water_map: Option<WaterMap>,
    water_map_key: Option<u64>,
    /// «Рельеф» → «Вид»: готовые формы плоских объектов на земле, от кадра к кадру.
    flat_shapes: FlatShapes,
    /// «Свет и материалы»: `files.materials` загруженной игры — слои покрытий, которые ставит `set_covers`,
    /// называют материалы по ним, а таблица слоёв берёт из них размер карты.
    material_decls: Vec<MaterialDecl>,
    /// «Код игры» → требование 20: `files.rules` of the loaded game — a code error names the rule
    /// that called the function as `rules.json → rules[N]`, and the core only knows `rules[N]`.
    rules_path: String,
    /// «Картинки» → «Кадры»: window time for the interface's own image frames — unlike the
    /// world's own step counter, this never freezes: it keeps advancing on a paused or menu
    /// screen, which is exactly why the interface's own images keep animating there.
    ui_clock: UiClock,
    /// The last `ui_clock` reading `tick` took — `draw()`'s own interface frame (paused, or a
    /// replay step shown without a `tick`) reuses it rather than a fresh, unavailable timestamp.
    last_ui_elapsed_steps: f64,
    /// «Редактор»: the open play/replay session, if any — `None` on the plain game page and
    /// outside a partiya in the editor. See `data::session::PlaySession`.
    session: Option<session::PlaySession>,
    /// «Камера», требования 41–42: whether the world is drawn/picked/pointed at by камера
    /// (`true`) or by the plain wall-to-wall letterbox of the whole scene (`false`). Defaults to
    /// `true` — the plain game page never calls `show_scene`/`play`/`stop` at all, and always
    /// wants the camera when `view_height` is set; the editor's own `show_scene()` (its "outside
    /// a battle" static preview) is the one call that ever turns it off, `play()`/`replay()` turn
    /// it back on, and `stop()` turns it off again alongside its own `game.show_scene()`.
    battle_view: bool,
    /// The last window-pixel position `mouse_move` reported — «Камера», требование 12: needed to
    /// recompute the world cursor after a step or a resize moves the camera under a mouse that
    /// never itself moved. `None` until the first `mouse_move`, and again from each `play()`.
    last_mouse_window_pos: Option<[f32; 2]>,
    /// «Ветер и частицы» → «Часы движения»: часы, по которым идут порывы, пружины и кадры по
    /// времени, и наклоны с кадрами качающихся объектов.
    motion: Motion,
    /// «Редактор» → «Анимация»: стенд анимации; пока он есть, `draw` рисует его, а не игру.
    stand: Option<crate::data::stand::Stand>,
    /// На видеокарте лежат модели стенда (со скелетом, что несёт поправки движения), а не модели игры.
    stand_models_on_gpu: bool,
    stand_motion: Motion,
    stand_shapes: FlatShapes,
}

#[wasm_bindgen]
impl Engine {
    /// Sets up the GPU on `canvas` (WebGPU, falling back to WebGL2). Rejects with a
    /// Russian-language `Error` if neither is available.
    pub async fn create(canvas: HtmlCanvasElement) -> Result<Engine, JsValue> {
        console_error_panic_hook::set_once();
        let width = canvas.width().max(1);
        let height = canvas.height().max(1);
        let renderer = Renderer::new(canvas, width, height, 1, 1, [0.0, 0.0, 0.0, 1.0])
            .await
            .map_err(|e| JsValue::from_str(&e))?;
        Ok(Engine {
            renderer,
            game: None,
            screens_config: None,
            screen_state: None,
            runner: Runner::new(),
            mouse: MouseState::default(),
            tooltip_hover: TooltipHover::default(),
            trails: Trails::default(),
            book_motion: book::Motion::default(),
            ui_queue: UiQueue::new(),
            pending_config: load::PendingConfig::default(),
            images: Vec::new(),
            atlas_rects: Vec::new(),
            terrain_mesh: None,
            terrain_revision: 0,
            water_map: None,
            water_map_key: None,
            flat_shapes: FlatShapes::default(),
            material_decls: Vec::new(),
            rules_path: String::new(),
            ui_clock: UiClock::new(),
            last_ui_elapsed_steps: 0.0,
            session: None,
            battle_view: true,
            last_mouse_window_pos: None,
            motion: seeded_motion(),
            stand: None,
            stand_models_on_gpu: false,
            stand_motion: seeded_motion(),
            stand_shapes: FlatShapes::default(),
        })
    }

    /// Which backend actually got used: `"webgpu"` or `"webgl2"`.
    pub fn backend(&self) -> String {
        self.renderer.backend().label().to_string()
    }

    /// Step one of loading a game: parses `game.json` only and reports which files (paths
    /// relative to the game folder) to fetch next — three text files plus `screens` (a fourth)
    /// and `fonts` (binary, name-tagged). Returns `{ok:true, files:{...}, warnings:[...]}` on
    /// success or `{ok:false, errors:[...], warnings:[...]}` on any prestart-check failure —
    /// same shape `load()` uses, warnings travel alongside either outcome.
    pub fn read_entry(&mut self, game_json: &str) -> JsValue {
        let result = load::read_entry(game_json);
        self.pending_config.set(&result, game_json);
        match result {
            Ok((config, warnings)) => js_entry_ok(&config, &warnings),
            Err(failure) => js_load_err(&failure.errors, &failure.warnings),
        }
    }

    /// Step two of loading — «Звук» → «Загрузка и проверка»: a
    /// best-effort read of `properties_json`/`scene_json`/`screens_json` (`rules` plays no part in the
    /// answer and is accepted only for symmetry with `read_entry`'s own file list; the scene only says which
    /// videos objects and the ground play, so those get no second player) that reports
    /// which binary files are worth fetching next — `fonts` (all of them), `sounds` (all of
    /// them, numbered), `music` (only the tracks some screen actually names, numbered). Never
    /// fails: a text file that doesn't parse here just names fewer tracks, and the real errors
    /// surface later, from `load()`, so every error from every file still collects in one place.
    /// Returns `{fonts:[{name,path}], sounds:[{index,name,path}], music:[{index,name,path}],
    /// images:[{index,name,path}], materials:[{index,path}], masks:[{index,path}]}` — «Свет и
    /// материалы»: `materials` — каждая карта каждого материала в порядке объявления и, внутри
    /// материала, `color`, `normal`, `roughness`, `height`, `ao`; `masks` — маски `covers` файла рельефа
    /// `terrain_json` по порядку слоёв, пусто, если файла нет или он не читается; an empty answer if
    /// called before a successful `read_entry()`.
    /// «Трёхмерная сцена» → «Загрузка и проверка»: `imported_index` — текст `imported/index.json` игры, `null` — файла
    /// нет. По каждой модели, чья запись в нём есть, `models[i].path` — её облегчённая модель, а не исходный `.glb`, а
    /// `model_textures: [{index, path}]` — сжатые файлы картинок таких моделей, каждый один раз на игру.
    #[allow(clippy::too_many_arguments)]
    pub fn read_texts(
        &self,
        properties_json: Option<String>,
        scene_json: Option<String>,
        _rules_json: Option<String>,
        screens_json: Option<String>,
        // «Код игры»: используется здесь для отбора треков `files.music`, которые вызывает `set_music`.
        code_json: Option<String>,
        // «Свет и материалы»: текст файла рельефа — из него берутся пути масок покрытий.
        terrain_json: Option<String>,
        imported_index: Option<String>,
    ) -> JsValue {
        let Some(config) = self.pending_config.peek() else {
            return js_needed_media_ok(&NeededMedia::default(), &[]);
        };
        let needed = load::read_texts_with_code(
            config,
            properties_json.as_deref(),
            scene_json.as_deref(),
            screens_json.as_deref(),
            code_json.as_deref(),
            terrain_json.as_deref(),
            imported_index.as_deref(),
        );
        js_needed_media_ok(&needed, &config.files.music)
    }

    /// Step three: hand over the four text files, `fonts` — `[{name, bytes: Uint8Array|null}]`,
    /// one per `files.fonts` — `sounds` — `[{index, bytes: Uint8Array|null}]`, one per
    /// `read_texts()`'s `sounds` — `music` — `[{index, verdict: "ok"|"missing"|"rejected"}]`, one
    /// per `read_texts()`'s `music`, the executor's (browser's) answer to "can you decompress this
    /// track" — and `tables` — `[{name, text: string|null}]`, one per `read_entry()`'s own
    /// `files.tables` («Таблицы данных», требование 25) — and `terrain`, the text of `files.terrain`
    /// if `read_entry()` named one («Рельеф», требование 47). Runs the full prestart check and, on
    /// success, the game is ready to run starting from the next `tick`. Returns `{ok:true,
    /// warnings:[...]}` on success or `{ok:false, errors:[...], warnings:[...]}` on failure —
    /// warnings never stop the game from starting, but the page still needs to see them either way.
    /// «Свет и материалы»: `material_maps` и `cover_masks` — ответы страницы по картам материалов и
    /// маскам покрытий, `[{index, verdict: "ok"|"missing"|"rejected", width?, height?, pixels?}]`, как
    /// у `images`, по номерам из `read_texts()`'s `materials` и `masks`.
    /// «Лепка рельефа»: `stamps` — `[{name, text: string|null}]`, по одному на штамп из `files.stamps`
    /// `read_entry()`, как `tables`.
    /// «Картинки» → «Видео»: `videos` — ответы страницы по видео из `files.images` (путь на `.mp4`),
    /// `[{index, verdict: "ok"|"missing"|"rejected", width?, height?, player?, pixels?}]`, по номерам из
    /// `read_texts()`'s `images`, как у `images`; при `"ok"` `width` и `height` — размер файла видео,
    /// оба слоя вместе, `player` — `HTMLVideoElement`: без звука, по кругу, с готовым первым кадром, а
    /// `pixels` — первый кадр в RGBA с прозрачностью из маски: с его непрозрачных точек срываются листья.
    /// Ответ по видео в `images` не читается, по картинке в `videos` тоже.
    /// «Трёхмерная сцена» → «Модели и движения»: `models` — ответы страницы по файлам `.glb`, `[{index,
    /// bytes: Uint8Array|null, images: [{index, verdict: "ok"|"missing"|"rejected", width?, height?, pixels?}]}]`,
    /// по номерам из `read_texts()`'s `models`; `images` — картинки PNG и JPEG из файла, разжатые браузером,
    /// по номеру картинки в списке `images` самого файла, как `images` игры. У сжатой модели `bytes` — её облегчённая
    /// модель, а `images` не читается. `model_textures` — `[{index, bytes: Uint8Array|null}]`, байты сжатых файлов как
    /// есть, по номерам из `read_texts()`'s `model_textures`; нет файла или он пуст — `null`. `imported_index` — тот же текст
    /// `imported/index.json`, что был в `read_texts()`, или `null`.
    /// «Движения»: `motions` — текст `motions.json`, если `read_entry()` назвал его в `files.motions`; `null` или
    /// не передан — файла нет на месте.
    #[allow(clippy::too_many_arguments)]
    pub fn load(
        &mut self,
        properties_json: Option<String>,
        scene_json: Option<String>,
        rules_json: Option<String>,
        screens_json: Option<String>,
        fonts: JsValue,
        sounds: JsValue,
        music: JsValue,
        images: JsValue,
        code_json: Option<String>,
        tables: JsValue,
        terrain: Option<String>,
        material_maps: JsValue,
        cover_masks: JsValue,
        stamps: JsValue,
        videos: JsValue,
        models: JsValue,
        model_textures: JsValue,
        imported_index: Option<String>,
        motions: Option<String>,
    ) -> JsValue {
        let Some((config, game_json)) = self.pending_config.take() else {
            return js_load_err(
                &[GameError::new(
                    "engine",
                    "",
                    "load() вызван раньше успешного read_entry()",
                )],
                &[],
            );
        };
        // `config` is about to move into `load_rest_with_tables` — the font/sound/music/image name
        // order it carries is what fixes each one's FontId/SoundId/MusicId/ImageId, so it has to be
        // captured before that happens.
        let font_order = config.files.fonts.clone();
        let font_settings = config.files.font_settings.clone();
        let rules_path = config.files.rules.clone();
        let image_table: Vec<(String, String)> = config
            .files
            .images
            .iter()
            .map(|decl| (decl.name.clone(), decl.path.clone()))
            .collect();
        let font_bytes = parse_font_bytes(&fonts);
        let sound_bytes = parse_sound_bytes(&sounds, &config.files.sounds);
        let music_verdicts = parse_music_verdicts(&music, &config.files.music);
        let mut image_verdicts = parse_image_verdicts(&images, &image_table);
        let (video_verdicts, video_players) = parse_video_answers(&videos, &image_table);
        image_verdicts.extend(video_verdicts);
        let table_texts = parse_table_texts(&tables);
        let stamp_texts = parse_table_texts(&stamps);
        // «Свет и материалы»: те же списки, что отдал `read_texts()`, — ответы страницы идут по номерам.
        let material_decls = config.files.materials.clone();
        let map_paths: Vec<String> = material_decls
            .iter()
            .flat_map(|material| material.maps().map(|(_, path)| path.to_string()))
            .collect();
        let mask_paths = terrain
            .as_deref()
            .map(load::terrain_image_paths)
            .unwrap_or_default();
        let map_verdicts = parse_image_verdicts(&material_maps, &path_table(&map_paths));
        let mask_verdicts = parse_image_verdicts(&cover_masks, &path_table(&mask_paths));
        let model_table: Vec<(String, String)> = config
            .files
            .models
            .iter()
            .map(|decl| (decl.name.clone(), decl.path.clone()))
            .collect();
        let model_files = parse_model_files(&models, &model_table);
        let model_texture_paths =
            load::ImportedPlan::new(&config.files.models, imported_index.as_deref())
                .textures()
                .to_vec();
        let model_texture_bytes = if model_textures.is_undefined() || model_textures.is_null() {
            Vec::new()
        } else {
            parse_sound_bytes(&model_textures, &path_table(&model_texture_paths))
        };
        match load::load_rest_with_motions(
            &game_json,
            config,
            properties_json.as_deref(),
            scene_json.as_deref(),
            rules_json.as_deref(),
            screens_json.as_deref(),
            &font_bytes,
            &sound_bytes,
            &music_verdicts,
            &image_verdicts,
            code_json.as_deref(),
            false,
            &table_texts,
            terrain.as_deref(),
            &map_verdicts,
            &mask_verdicts,
            &stamp_texts,
            &model_files,
            imported_index.as_deref(),
            &model_texture_bytes,
            motions.as_deref(),
        ) {
            Ok((game, screens_config, warnings, image_order)) => {
                // «Картинки» → «Атлас и отрисовка»: `load_rest` just checked every declared
                // image's own verdict/dimensions, but not whether the whole set fits in one
                // 2048×2048 canvas — that's the render layer's job, so it only runs once the
                // data layer's own check has already passed.
                //
                // Looked up the same way `validate_image_files` looks a name up in this same
                // vector — the first match by name — rather than through a `HashMap`: a
                // duplicate `index` from the page (`parse_image_verdicts` builds this vector by
                // index) gives two entries for one name, and a `HashMap::from_iter` would keep
                // the last of them while validation judged the first, so the two could disagree
                // on which verdict a name actually has. `Vec::remove` takes the entry by value,
                // so the pixel buffer moves into `AtlasImage` rather than being copied.
                let atlas_images: Vec<atlas::AtlasImage> = image_order
                    .iter()
                    .map(|decl| {
                        let pos = image_verdicts
                            .iter()
                            .position(|(name, _)| name == &decl.name)
                            .expect(
                                "load_rest succeeded: every declared image already has a verdict",
                            );
                        let (_, verdict) = image_verdicts.remove(pos);
                        match verdict {
                            ImageVerdict::Ok {
                                width,
                                height,
                                pixels,
                            } => atlas::AtlasImage {
                                width,
                                height,
                                pixels,
                                grid: atlas::frame_grid(decl),
                            },
                            ImageVerdict::Video { width, height, .. } => {
                                atlas::AtlasImage::video_frame(width, height / 2)
                            }
                            ImageVerdict::Missing | ImageVerdict::Rejected => unreachable!(
                                "load_rest succeeded: every declared image verdict is ok"
                            ),
                        }
                    })
                    .collect();
                let atlas_rects = match self.renderer.build_atlas(&atlas_images) {
                    Ok(rects) => rects,
                    // `atlas::pack` already writes its own complete message (not fitting isn't
                    // the only failure it reports — an oversized image or a wrong pixel count
                    // are, too), so it goes out verbatim rather than under a second, guessed-at
                    // header.
                    Err(e) => {
                        self.clear_game();
                        return js_load_err(
                            &[GameError::new("game.json", "files → images", e)],
                            &warnings,
                        );
                    }
                };
                let video_frames: Vec<(&str, &[u8])> = video_players
                    .iter()
                    .map(|video| (video.name.as_str(), video.first_frame.as_slice()))
                    .collect();
                self.motion.set_opaque_masks(atlas::opaque_masks(
                    &atlas_images,
                    &image_order,
                    &video_frames,
                ));
                self.motion.set_cloud_sizes(atlas::cloud_base_sizes(
                    &atlas_images,
                    &image_order,
                    game.scene.cell_pixels,
                ));
                self.renderer.set_videos(video_sources(
                    &image_order,
                    &atlas_images,
                    &atlas_rects,
                    &screens_config.panel_videos(),
                    &screens_config.loop_videos(|image| image_order[image].video),
                    video_players,
                ));
                self.atlas_rects = atlas_rects;
                let relief = Relief::new(
                    &material_decls,
                    &map_verdicts,
                    game.world.terrain().covers(),
                    game.world.terrain().has_tint(),
                    &mask_paths,
                    &mask_verdicts,
                    [game.scene.width, game.scene.height],
                );
                self.renderer.set_relief(relief.as_ref());
                let image_stats = self.renderer.set_models(game.properties.models());
                self.stand_models_on_gpu = false;
                if !game.properties.models().is_empty() {
                    web_sys::console::log_1(&JsValue::from_str(&image_stats.line()));
                }
                self.images = image_order;
                self.material_decls = material_decls;
                self.rules_path = rules_path;
                self.ui_clock.reset();
                self.renderer
                    .set_scene(game.scene.width, game.scene.height, game.scene.background);
                // «Редактор», требование 20: повторный `load` не копит шрифты прошлой игры.
                self.renderer.reset_fonts();
                // «Текст»: файл, к которому ведут два имени, загружается один раз.
                let mut families: Vec<(&str, String)> = Vec::new();
                for ((_, path), settings) in font_order.iter().zip(&font_settings) {
                    let family = match families.iter().find(|(known, _)| *known == path) {
                        Some((_, family)) => family.clone(),
                        None => {
                            let bytes = load::font_file_bytes(&font_order, &font_bytes, path)
                                .cloned()
                                .unwrap_or_default();
                            let family = self.renderer.load_font_file(bytes);
                            families.push((path, family.clone()));
                            family
                        }
                    };
                    self.renderer.add_font(family, settings);
                }
                let screen_state = ScreenState::from_config(&screens_config);
                self.screen_state = Some(screen_state);
                self.screens_config = Some(screens_config);
                self.terrain_mesh = TerrainMesh::build(game.world.terrain(), game.scene.background);
                self.terrain_revision = game.world.terrain_revision();
                self.water_map = None;
                self.water_map_key = None;
                self.flat_shapes = FlatShapes::default();
                self.game = Some(game);
                self.motion.world_rebuilt();
                self.runner = Runner::new();
                self.mouse = MouseState::default();
                self.tooltip_hover = TooltipHover::default();
                self.trails.clear();
                self.ui_queue = UiQueue::new();
                // «Редактор», требование 27: запись живёт до «Запуска», открытия другой записи или
                // закрытия проекта — а `load()` тут же перезагружает те же файлы (после «Стопа» или
                // правки сцены/свойств вне партии), а не открывает новый проект, так что запись
                // остаётся: `play()`/`replay()` — единственные, кто её заменяет.
                js_load_ok(&warnings)
            }
            Err(failure) => {
                self.clear_game();
                js_load_err(&failure.errors, &failure.warnings)
            }
        }
    }

    /// «Редактор», требование 20: a failed `load()` leaves the engine exactly as before any game
    /// was ever loaded — `show_scene`/`draw`/`object_at`/`object_rect` all see no game, and fonts
    /// don't linger for a repeated `load()` to pile onto.
    fn clear_game(&mut self) {
        self.game = None;
        self.screens_config = None;
        self.terrain_mesh = None;
        self.water_map = None;
        self.water_map_key = None;
        self.flat_shapes = FlatShapes::default();
        self.screen_state = None;
        self.images = Vec::new();
        self.atlas_rects = Vec::new();
        self.material_decls = Vec::new();
        self.rules_path = String::new();
        self.renderer.reset_fonts();
        self.renderer.set_relief(None);
        self.renderer.set_models(&ModelTable::default());
        self.stand_models_on_gpu = false;
        self.renderer.set_videos(Vec::new());
        self.session = None;
    }

    /// «Редактор», требование 16: rebuilds the world from the loaded scene, ready for `draw` —
    /// no partiya, no code, no initial values. Does nothing without a successfully loaded game.
    /// «Камера», требование 41: вне партии камера игры не действует, сцену показывает камера редактора.
    pub fn show_scene(&mut self) {
        if let Some(game) = self.game.as_mut() {
            game.show_scene();
            self.motion.world_rebuilt();
        }
        self.battle_view = false;
    }

    /// «Камера»: масштаб и сдвиг этого кадра — камера ядра в партии/повторе, вне партии камера
    /// редактора, а до её присылки вся сцена (требование 41). `None` без загруженной игры.
    fn frame(&self) -> Option<View> {
        let game = self.game.as_ref()?;
        let viewport = self.renderer.window_size_css();
        Some(frame_for(game, self.battle_view, viewport))
    }

    /// Объект картинки в мире под последним известным положением мыши в кадре, который виден сейчас.
    fn image_object_under_pointer(&self) -> Option<u32> {
        let pointer = self.last_mouse_window_pos?;
        image_object_under(
            self.game.as_ref()?,
            self.screens_config.as_ref()?,
            &self.frame()?,
            self.renderer.window_size_css(),
            pointer,
        )
    }

    /// Камера игрока ведётся мышью и клавишами страницы: на странице игры и в идущей партии редактора,
    /// но не вне партии (там камера редактора) и не в повторе (там вид идёт из записи).
    fn camera_input_open(&self) -> bool {
        self.battle_view && !self.session.as_ref().is_some_and(PlaySession::is_replay)
    }

    /// Берёт ли камера игрока клавишу: она клавиша камеры, мир есть, ни у одного объекта сцены, ни у
    /// активного экрана она не названа в `keys`, её не переназначил игрок и экран не ждёт клавишу игрока.
    fn camera_takes_key(&self, code: &str) -> bool {
        let (Some(game), Some(config), Some(state)) = (
            self.game.as_ref(),
            self.screens_config.as_ref(),
            self.screen_state.as_ref(),
        ) else {
            return false;
        };
        self.camera_input_open()
            && game.camera_takes_key(code)
            && !config.screens[state.active()].keys.contains_key(code)
            && state.awaiting_key().is_none()
            && !state.remaps_key(code)
    }

    /// Точка окна, у которой действует колесо и хватается карта: последняя известная точка мыши, а
    /// пока мышь не двигалась — середина окна. `None`, если камера ввода не берёт или точка над кнопкой
    /// или панелью экрана.
    fn camera_pointer(&self) -> Option<[f32; 2]> {
        let (game, config, state) = (
            self.game.as_ref()?,
            self.screens_config.as_ref()?,
            self.screen_state.as_ref()?,
        );
        if !self.camera_input_open() || !game.player_camera_works() {
            return None;
        }
        let viewport = self.renderer.window_size_css();
        let pointer = self
            .last_mouse_window_pos
            .unwrap_or([viewport[0] / 2.0, viewport[1] / 2.0]);
        (!screens::over_interface(config, state, &game.world, viewport, pointer)).then_some(pointer)
    }

    /// «Интерфейс игры» → «Список»: колесо над списком экрана прокручивает его строки, а не водит камеру.
    /// `true` — под указателем список со строками, колесо ему и отдано. Прокрутка — состояние интерфейса, в запись
    /// партии она не идёт.
    fn scroll_list_under_pointer(&mut self, delta_y: f64) -> bool {
        if !self.battle_view {
            return false;
        }
        let viewport = self.renderer.window_size_css();
        let pointer = self
            .last_mouse_window_pos
            .unwrap_or([viewport[0] / 2.0, viewport[1] / 2.0]);
        let (Some(game), Some(config), Some(state)) = (
            self.game.as_ref(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return false;
        };
        screens::scroll_wheel(config, state, &game.world, viewport, pointer, delta_y)
    }

    /// Камера игрока сдвинулась по воле игрока: вид идёт в запись партии, точка под курсором считается
    /// заново.
    fn after_camera_change(&mut self) {
        if let (Some(session), Some(game)) = (self.session.as_mut(), self.game.as_ref()) {
            session.record_camera(game);
        }
        self.recompute_cursor();
    }

    /// «Камера», требование 12: точка под курсором пересчитывается от последнего известного
    /// положения мыши в пикселях всякий раз, как мог сдвинуться кадр (после `resize` — после
    /// шагов см. `recompute_cursor_after_step`, вызванную прямо в `tick`/`step`/`seek`/
    /// `step_back`, где `self.game` уже занят мутабельно).
    fn recompute_cursor(&mut self) {
        let is_replay = self.session.as_ref().is_some_and(PlaySession::is_replay);
        let viewport = self.renderer.window_size_css();
        let battle_view = self.battle_view;
        let last_pos = self.last_mouse_window_pos;
        let Some(game) = self.game.as_mut() else {
            return;
        };
        recompute_cursor_after_step(
            game,
            battle_view,
            viewport,
            last_pos,
            is_replay,
            self.session.as_mut(),
        );
    }

    /// «Редактор», требования 17, 40: outside a partiya/повтор, the world alone — no interface, no
    /// text; its images' frames, the wind and the swaying go by the editor's own clock, which this
    /// call moves on by `dt` seconds (since the last frame, no more than 0.1) — the world itself does
    /// not step. During a partiya or replay `dt` is not used: the clock is the world's own
    /// step, and the active screen's interface is drawn too, same as `tick` draws it, reusing `tick`'s
    /// last `ui_clock` reading (there is no fresh timestamp here — a paused screen's interface
    /// simply stays exactly as `tick` last left it, which is what "paused" means for its own animated
    /// fills). An empty frame without a loaded game.
    pub fn draw(&mut self, dt: f64) {
        if self.stand.is_some() {
            self.draw_stand();
            return;
        }
        if self.game.is_none() {
            let _ = self
                .renderer
                .render_frame(&WorldOverlay::default(), &UiLayers::default());
            return;
        }
        if let (Some(session), Some(game), Some(config), Some(state)) = (
            self.session.as_mut(),
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) && !state.is_live(config)
        {
            session.process_ui(
                &mut self.ui_queue,
                &mut self.mouse,
                game,
                config,
                state,
                self.renderer.window_size_css(),
                &self.images,
            );
        }
        let view = self.frame().expect("checked above");
        let game = self.game.as_ref().expect("checked above");
        let viewport = self.renderer.window_size_css();
        let show_ui = self
            .session
            .as_ref()
            .is_some_and(|session| session.is_live() || session.is_replay());
        self.motion.tick(show_ui.then(|| game.step_count()), dt);
        update_motion(
            &mut self.motion,
            game,
            &self.images,
            &layers_of(game, &view, viewport),
        );
        self.renderer
            .set_videos_playing(self.motion.clock_running(dt));
        refresh_terrain_mesh(&mut self.terrain_mesh, &mut self.terrain_revision, game);
        self.trails.follow_world(game.world_epoch());
        let ui = match (
            show_ui,
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) {
            (true, Some(config), Some(state)) => compose_ui(
                &mut self.renderer,
                &mut self.motion,
                &mut self.book_motion,
                config,
                state,
                &game.world,
                &game.properties,
                &self.mouse,
                TooltipInput {
                    hover: &mut self.tooltip_hover,
                    pointer: self.last_mouse_window_pos,
                    now: self.last_ui_elapsed_steps * STEP_SECONDS,
                },
                viewport,
                &self.images,
                &self.atlas_rects,
                self.last_ui_elapsed_steps,
                &mut self.trails,
                game.step_count(),
            ),
            _ => {
                self.renderer.set_panel_videos(&[]);
                UiLayers::default()
            }
        };
        refresh_water_map(
            self.terrain_mesh.as_ref(),
            game,
            &mut self.water_map,
            &mut self.water_map_key,
        );
        if let Err(e) = render_world(
            &mut self.renderer,
            game,
            &self.motion,
            self.screens_config.as_ref(),
            &self.images,
            &self.atlas_rects,
            self.terrain_mesh.as_ref(),
            self.water_map.as_ref(),
            &mut self.flat_shapes,
            &view,
            viewport,
            &ui,
            show_ui.then_some(&mut self.trails),
        ) {
            web_sys::console::error_1(&JsValue::from_str(&format!("отрисовка не удалась: {e}")));
        }
    }

    /// «Редактор», требование 18: the topmost object at `(x, y)` — canvas CSS pixels, canvas
    /// top-left origin — or `undefined` off every object, in the letterboxed scene's own margin,
    /// or without a loaded game. See `core::scene::object_at`.
    pub fn object_at(&self, x: f32, y: f32) -> JsValue {
        let Some(game) = self.game.as_ref() else {
            return JsValue::UNDEFINED;
        };
        // «Надписи, полоски и картинки в мире», требование 6: картинка в мире нарисована выше всех
        // объектов, и редактор выбирает её объект.
        if let (Some(config), Some(view)) = (self.screens_config.as_ref(), self.frame())
            && let Some(id) =
                image_object_under(game, config, &view, self.renderer.window_size_css(), [x, y])
        {
            return JsValue::from_f64(id as f64);
        }
        let picked = match self.frame() {
            Some(View::Flat { scale, offset }) => crate::core::scene::object_at_frame(
                &game.world,
                &game.scene,
                [x, y],
                scale,
                offset,
                self.renderer.window_size_css(),
            ),
            // «Редактор», «Сцена», требование 7: в трёхмерной сцене — лучом камеры, которой она
            // видна сейчас.
            Some(View::Space(camera)) => crate::core::scene::editor_target_ray(
                &game.world,
                &game.scene,
                &camera,
                [x as f64, y as f64],
            ),
            None => None,
        };
        match picked {
            Some(id) => JsValue::from_f64(id as f64),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», требование 19: object `id`'s canvas rectangle — `{x, y, width, height}` in CSS
    /// pixels — or `undefined` without a loaded game, without that object, or without its own
    /// `position`/`size`. See `core::scene::object_rect`. «Редактор», «Вызовы движка»: в
    /// трёхмерной сцене — `{corners: [[x, y] × 4]}`, углы повёрнутого прямоугольника на земле, и
    /// `undefined`, если угол за камерой.
    pub fn object_rect(&self, id: u32) -> JsValue {
        let Some(game) = self.game.as_ref() else {
            return JsValue::UNDEFINED;
        };
        match self.frame() {
            Some(View::Flat { scale, offset }) => {
                let viewport = self.renderer.window_size_css();
                match crate::core::scene::object_rect_frame(
                    &game.world,
                    &game.scene,
                    id,
                    scale,
                    offset,
                    viewport,
                ) {
                    Some(rect) => {
                        let obj = Object::new();
                        set(&obj, "x", &JsValue::from_f64(rect.x as f64));
                        set(&obj, "y", &JsValue::from_f64(rect.y as f64));
                        set(&obj, "width", &JsValue::from_f64(rect.width as f64));
                        set(&obj, "height", &JsValue::from_f64(rect.height as f64));
                        obj.into()
                    }
                    None => JsValue::UNDEFINED,
                }
            }
            Some(View::Space(camera)) => {
                match crate::core::scene::object_screen_corners(&game.world, id, &camera) {
                    Some(corners) => {
                        let list = Array::new();
                        for corner in corners {
                            list.push(&js_point(corner));
                        }
                        let obj = Object::new();
                        set(&obj, "corners", &list);
                        obj.into()
                    }
                    None => JsValue::UNDEFINED,
                }
            }
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка», `outlines`: прямоугольники плоской сцены, которых не видно на холсте,
    /// — объекты с `position` и `size`, но без картинки и цвета: `[{id, kind}]`, `kind` — `"solid"`,
    /// `"one_way"` или `"other"` по отборам правил `run_jump` нынешнего мира. Пусто без игры и в
    /// трёхмерной сцене. См. `core::run_jump::outlines`.
    pub fn outlines(&self) -> Array {
        let list = Array::new();
        let Some(game) = self.game.as_ref() else {
            return list;
        };
        for (id, kind) in run_jump::outlines(&game.world, &game.rules) {
            let item = Object::new();
            set(&item, "id", &JsValue::from_f64(id as f64));
            let kind = match kind {
                OutlineKind::Solid => "solid",
                OutlineKind::OneWay => "one_way",
                OutlineKind::Other => "other",
            };
            set(&item, "kind", &JsValue::from_str(kind));
            list.push(&item);
        }
        list
    }

    /// «Редактор», «Вызовы движка», `road_links`: связи дороги `id` по нынешнему миру —
    /// `{axis: [[x, y, z], ...], bend, handle: [x, y, z], links: [{point: [x, y, z], road}], ends: [[x, y, z]],
    /// neighbours: [{road, axis, bend}]}`: ось дороги ломаной от начала к концу — прямая даёт две точки, дуга
    /// столько, что соседние точки оси поворачивают не больше чем на 2° — с высотой профиля в каждой точке, изгиб
    /// оси в градусах (после допустимых пределов), середина оси — ручка изгиба, точки связей с номерами связанных
    /// дорог, концы оси без связи и оси связанных дорог с их изгибом. `null`, если `id` не дорога или игры нет.
    pub fn road_links(&mut self, id: u32) -> JsValue {
        self.game
            .as_mut()
            .and_then(|game| game.road_links(id))
            .map_or(JsValue::NULL, |links| js_road_links(&links))
    }

    /// «Редактор», требование 30: moves object `id` to `(x, y)` — scene cells — in the world
    /// alone. The scene `show_scene` built the world from, and the files on disk, are untouched:
    /// the next `show_scene` rebuilds the world from the scene as it was. Does nothing without a
    /// loaded game, without that object, or without its own `position`. See
    /// `core::scene::move_object`.
    pub fn move_object(&mut self, id: u32, x: f32, y: f32, z: Option<f64>) {
        if let Some(game) = self.game.as_mut() {
            // «Камера», требование 6: перенос мышью в плоской сцене двигает камеру без отставания,
            // не только на следующем шаге; в трёхмерной камера игры стоит, требование 18.
            // «Рельеф»: с `z` основание встаёт ровно на него, без — объект садится на поверхность.
            game.move_object(id, [x as f64, y as f64], z.filter(|z| z.is_finite()));
        }
    }

    /// «Редактор», «Вызовы движка»: модели игры — `[{name, size: [x, y, height]}]` в порядке объявления в
    /// `game.json`, размер модели в клетках без `height` у объекта: ширина по `x`, глубина по `y` и высота. По
    /// нему вкладка «Модели» и `size` перетащенной на сцену модели. Пусто, пока игра не загружена.
    pub fn model_sizes(&self) -> JsValue {
        let list = Array::new();
        let Some(game) = self.game.as_ref() else {
            return list.into();
        };
        for model in game.properties.models().iter() {
            let item = Object::new();
            set(&item, "name", &JsValue::from_str(&model.name));
            let size = Array::new();
            for side in model.size {
                size.push(&JsValue::from_f64(side));
            }
            set(&item, "size", &size);
            list.push(&item);
        }
        list.into()
    }

    /// «Рельеф», «Вызовы движка»: основание, на которое встал бы объект `id`, сдвинутый на место
    /// `(x, y)` (`position`, левый верхний угол): с `from` — как после сдвига с этого основания
    /// (настил — на нынешнем), без `from` — как объект без `z` в данных. Прямоугольник — нынешние
    /// `size` и `rotation` объекта. `undefined` в плоской сцене, без объекта или его `position` и `size`.
    pub fn rest_height(&self, id: u32, x: f64, y: f64, from: Option<f64>) -> JsValue {
        let Some(game) = self.game.as_ref() else {
            return JsValue::UNDEFINED;
        };
        match crate::core::surface::rest_height_at(
            &game.world,
            id,
            [x, y],
            from.filter(|from| from.is_finite()),
        ) {
            Some(z) => JsValue::from_f64(z),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: ставит объекту `id` значения ручек в собранном мире —
    /// `t = {position: [x, y] или [x, y, z], size: [w, d], height?, rotation?}`, не названное не
    /// меняется; без третьего числа объект садится на поверхность, с ним основание встаёт ровно.
    /// Файлы, разобранная сцена и камера игры не меняются. Ничего не делает без игры, без объекта
    /// или при значении не из чисел.
    pub fn transform_object(&mut self, id: u32, t: JsValue) {
        let (Some(game), Some(transform)) = (self.game.as_mut(), parse_transform(&t)) else {
            return;
        };
        crate::core::scene::transform_object(&mut game.world, id, transform);
    }

    /// «Редактор», «Вызовы движка»: камера редактора `{target, yaw, pitch, distance}` — вне партии сцена
    /// рисуется и щёлкается ею. `target` — `[x, y]`: высота точки вращения берётся из рельефа под ней, или
    /// `[x, y, z]`: точка вращения ровно на этой высоте. Возвращает высоту, которую взяла, `undefined` без
    /// игры или при значении не из чисел. `show_scene`, `play`, `stop` и `set_terrain` её не сбрасывают.
    /// В плоской сцене камера — `{center: [x, y], view_height}`: середина видимой части и сколько клеток
    /// видно по высоте; ответ всегда `undefined`.
    pub fn editor_camera(&mut self, c: JsValue) -> Option<f64> {
        let game = self.game.as_mut()?;
        if !game.scene.is_3d() {
            game.set_flat_editor_camera(parse_flat_editor_camera(&c)?);
            return None;
        }
        let (camera, on_terrain) = parse_editor_camera(&c)?;
        let camera = if on_terrain {
            camera.on_terrain(game.world.terrain())
        } else {
            camera
        };
        game.set_editor_camera(camera);
        Some(camera.target_z)
    }

    /// «Редактор», «Вызовы движка»: ставит рельеф — `heights` строками сверху вниз, вода — таблица вида
    /// `water` файла рельефа `{color, level?, lakes?, rivers?, clarity?, ripple?}` или `undefined`, и отпечатки `stamps` `[{stamp, position, size, height, rotation?}]` в виде файла
    /// рельефа — так, будто он прочитан из файла, собирает мир из сцены заново и перестраивает сетку
    /// рельефа для отрисовки. Сети поиска пути и камера редактора не меняются. `undefined` — поставлен;
    /// иначе текст ошибки, и ничего не меняется: чисел не столько, высота не число, вода или
    /// отпечаток не проходят проверку загрузки, сцена плоская, идёт партия.
    pub fn set_terrain(
        &mut self,
        heights: &[f64],
        water: JsValue,
        stamps: JsValue,
    ) -> Option<String> {
        let Some(game) = self.game.as_mut() else {
            return Some("игра не загружена".to_string());
        };
        let water = parse_water(&water);
        let stamps = parse_stamps_list(&stamps);
        if let Err(message) = edit::set_terrain(game, heights, water.as_ref(), &stamps) {
            return Some(message);
        }
        self.terrain_mesh = TerrainMesh::build(game.world.terrain(), game.scene.background);
        self.terrain_revision = game.world.terrain_revision();
        None
    }

    /// «Редактор», «Вызовы движка»: ставит слои покрытий рельефа — `covers` в виде файла рельефа,
    /// `[{material, mask?, slope?}]`, и `masks`, `[{width, height, pixels: Uint8Array}]`, по одной на
    /// каждый слой с `mask`, по порядку слоёв, байт на точку. Слои проверяются, как при загрузке, масок
    /// должно быть столько, сколько слоёв с маской, а у каждой `width` и `height` больше нуля и
    /// `width × height` байтов. Мир не собирается заново, камера не двигается, карты материалов и карта
    /// цвета остаются на видеокарте — обновляются таблица слоёв и массив масок. `undefined` — поставлены;
    /// иначе текст ошибки, и ничего не меняется: кроме проверок слоёв и масок — игра не загружена, сцена
    /// плоская, у неё нет файла рельефа (сперва `set_terrain`) или идёт партия, в том числе на паузе и в
    /// повторе.
    pub fn set_covers(&mut self, covers: JsValue, masks: JsValue) -> Option<String> {
        let Some(game) = self.game.as_mut() else {
            return Some("игра не загружена".to_string());
        };
        let covers = JSON::stringify(&covers)
            .ok()
            .and_then(|text| text.as_string())
            .and_then(|text| serde_json::from_str(&text).ok())
            .unwrap_or(serde_json::Value::Null);
        let masks = parse_cover_masks(&masks);
        if let Err(message) = edit::set_covers(game, &self.material_decls, &covers, &masks) {
            return Some(message);
        }
        self.renderer.set_covers(
            game.world.terrain().covers(),
            &self.material_decls,
            [game.scene.width, game.scene.height],
            &masks,
        );
        None
    }

    /// «Редактор», «Вызовы движка»: нынешний рельеф `{density, columns, rows, heights, effective, water}` —
    /// `density` — точек высот на клетку, `heights` (`Float64Array`) строками сверху вниз, как в
    /// `set_terrain`, — высоты файла без отпечатков, `effective` — итоговые высоты с отпечатками той же сетки, `water` —
    /// таблица вида `water` файла рельефа, с теми полями, что записаны, или `null`. Без файла рельефа — нули нужного размера. `undefined` в плоской сцене.
    pub fn terrain_heights(&self) -> JsValue {
        let Some(terrain) = self.game.as_ref().and_then(edit::terrain_heights) else {
            return JsValue::UNDEFINED;
        };
        js_terrain_readings(&terrain)
    }

    /// «Редактор», «Вызовы движка»: место под точкой холста `(x, y)` (CSS-пиксели) камерой, которой
    /// сцена видна сейчас, — `[x, y, z]`: где луч первым встретил рельеф в пределах сцены, минуя воду,
    /// настилы и объекты. `undefined` в плоской сцене, если луч мимо рельефа сцены или не идёт вниз.
    pub fn terrain_at(&self, x: f64, y: f64) -> JsValue {
        let (Some(game), Some(View::Space(camera))) = (self.game.as_ref(), self.frame()) else {
            return JsValue::UNDEFINED;
        };
        match terrain_hit(&game.world, &game.scene, &camera, [x, y]) {
            Some(point) => js_point3(point),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: номер отпечатка в `stamps` файла рельефа (с нуля) с наибольшей высотой или глубиной
    /// больше нуля там, где луч из точки холста `(x, y)` (CSS-пиксели) камерой, которой сцена видна
    /// сейчас, первым встретил рельеф, как у `terrain_at`; `undefined`, если отпечатка там нет, луч мимо
    /// рельефа или сцена плоская.
    pub fn stamp_at(&self, x: f64, y: f64) -> JsValue {
        let (Some(game), Some(View::Space(camera))) = (self.game.as_ref(), self.frame()) else {
            return JsValue::UNDEFINED;
        };
        match stamp_hit(&game.world, &game.scene, &camera, [x, y]) {
            Some(index) => JsValue::from_f64(index as f64),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: высота рельефа в месте сцены `(x, y)`, за краем — высота края.
    /// `undefined` в плоской сцене.
    pub fn terrain_height(&self, x: f64, y: f64) -> Option<f64> {
        let game = self.game.as_ref().filter(|game| game.scene.is_3d())?;
        Some(game.world.terrain().height_at(x, y))
    }

    /// «Редактор», «Вызовы движка»: камера редактора, что видит объект `id` целиком при нынешних
    /// повороте и наклоне, а без номера — всю землю под углом камеры игры; `{target, yaw, pitch,
    /// distance}`, `target` — три числа `[x, y, z]`, или `undefined` без игры, без объекта или его `position` и `size`.
    /// В плоской сцене — `{center: [x, y], view_height}`: без номера вся сцена, с номером — место, где
    /// нарисован объект, с полями.
    pub fn fit_camera(&self, id: Option<u32>) -> JsValue {
        let Some(game) = self.game.as_ref() else {
            return JsValue::UNDEFINED;
        };
        let viewport = self.renderer.window_size_css();
        if !game.scene.is_3d() {
            return match game.fit_flat_camera(id, viewport) {
                Some(camera) => js_flat_editor_camera(&camera),
                None => JsValue::UNDEFINED,
            };
        }
        match game.fit_camera(id, viewport) {
            Some(camera) => js_editor_camera(&camera),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: место под точкой холста `(x, y)` камерой, которой сцена видна
    /// сейчас, — `[x, y, z]`: где луч первым встретил рельеф в пределах сцены, воду или верх настила;
    /// мимо сцены — пересечение с плоскостью высоты 0 без прижатия к краю. `undefined` в плоской
    /// сцене или если луч не идёт вниз.
    pub fn ground_at(&self, x: f32, y: f32) -> JsValue {
        let (Some(game), Some(View::Space(camera))) = (self.game.as_ref(), self.frame()) else {
            return JsValue::UNDEFINED;
        };
        match pointer_hit(&game.world, &game.scene, &camera, [x as f64, y as f64]) {
            Some(point) => js_point3(point),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: точка холста для места сцены `(x, y)` на высоте `z` клеток той
    /// же камерой — `[x, y]`; `undefined` за камерой. В плоской сцене `z` не учитывается, а точка —
    /// для объекта с `parallax` 1, по кадру, которым сцена видна сейчас.
    pub fn screen_point(&self, x: f64, y: f64, z: f64) -> JsValue {
        match self.frame() {
            Some(View::Space(camera)) => match camera.project([x, y, z]) {
                Some(point) => js_point(point),
                None => JsValue::UNDEFINED,
            },
            Some(View::Flat { scale, offset }) => js_point(window_point(scale, offset, [x, y])),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», «Вызовы движка»: записанное место сцены, которое объект с этим `parallax` рисует в
    /// точке холста `(x, y)` (CSS-пиксели), — `[x, y]`, по кадру, которым плоская сцена видна сейчас
    /// (камера редактора или камера игры на паузе). К краям сцены не прижимается; `parallax` меньше
    /// нуля — как 0. `undefined` в трёхмерной сцене, без игры или при значении не из чисел.
    pub fn scene_point(&self, x: f64, y: f64, parallax: f64) -> JsValue {
        let (Some(game), Some(View::Flat { scale, offset })) = (self.game.as_ref(), self.frame())
        else {
            return JsValue::UNDEFINED;
        };
        if ![x, y, parallax].iter().all(|v| v.is_finite()) {
            return JsValue::UNDEFINED;
        }
        let viewport = self.renderer.window_size_css();
        js_point(recorded_place(
            &game.scene,
            scale,
            offset,
            viewport,
            [x, y],
            parallax,
        ))
    }

    /// Queued, not applied immediately — judged against whichever screen is active once `tick`
    /// drains the queue, same as a mouse event: dropped outright on a screen with no
    /// `world_runs`, except a key named in that screen's own `keys` table — «Экраны и
    /// состояние» → «Клавиши экрана».
    pub fn key_down(&mut self, code: &str) {
        if self.camera_takes_key(code) {
            if let Some(game) = self.game.as_mut() {
                game.camera_key_down(code);
            }
            return;
        }
        self.ui_queue.push_key_down(code);
    }

    pub fn key_up(&mut self, code: &str) {
        if self
            .game
            .as_mut()
            .is_some_and(|game| game.camera_key_up(code))
        {
            return;
        }
        self.ui_queue.push_key_up(code);
    }

    /// «Мир на экране» → «Камера игрока», требования 21–22: колесо над миром приближает камеру к точке
    /// под указателем, `delta_y` — как у события `wheel` (минус — от себя, ближе; щелчок колеса — сто
    /// точек). Указатель — тот, что назвал последний `mouse_move`: страница шлёт его перед колесом.
    /// Над кнопкой или панелью экрана, без мира и в повторе камера не меняется.
    pub fn mouse_wheel(&mut self, delta_y: f64) {
        if self.scroll_list_under_pointer(delta_y) {
            return;
        }
        let Some(pointer) = self.camera_pointer() else {
            return;
        };
        let viewport = self.renderer.window_size_css();
        let changed = self
            .game
            .as_mut()
            .is_some_and(|game| game.camera_wheel(delta_y, pointer, viewport));
        if changed {
            self.after_camera_change();
        }
    }

    /// Правая или средняя кнопка нажата: если указатель над миром, а не над кнопкой или панелью,
    /// карту схватили — пока кнопку держат, место под указателем остаётся под ним. Нажатая над
    /// интерфейсом карту не хватает; правая и средняя кнопки до мира не доходят.
    pub fn pan_down(&mut self) {
        let Some(pointer) = self.camera_pointer() else {
            return;
        };
        let viewport = self.renderer.window_size_css();
        if let Some(game) = self.game.as_mut() {
            game.camera_grab(pointer, viewport);
        }
    }

    /// Кнопка отпущена, где бы ни стоял указатель: карту больше не держат.
    pub fn pan_up(&mut self) {
        if let Some(game) = self.game.as_mut() {
            game.camera_release();
        }
    }

    /// `x`/`y` in window (CSS) pixels — the same unit `screens.json`'s `anchor`/`offset`/`size`
    /// are written in. Queued for the interface's own hover/click handling («Интерфейс игры» →
    /// «Мышь»); the world cursor («Курсор в мире», требование 25–27) is updated right here
    /// instead, whenever a game is already loaded — regardless of whether the active screen is
    /// live, so a move made during a pause is still known once the world starts stepping again.
    /// «Редактор», требование 46: in a replay the host's own mouse never reaches the game at all —
    /// `update_cursor` writes straight to `game.cursor_current`, bypassing `ui_queue` entirely
    /// (which `tick`/`step`/`seek` already clear before a replay ever reads it), so this is the one
    /// place that has to check `is_replay` itself instead of relying on the queue being emptied.
    pub fn mouse_move(&mut self, x: f32, y: f32) {
        self.ui_queue.push_mouse_move(x, y);
        self.last_mouse_window_pos = Some([x, y]);
        if self.camera_input_open() {
            let viewport = self.renderer.window_size_css();
            let dragged = self
                .game
                .as_mut()
                .is_some_and(|game| game.camera_drag([x, y], viewport));
            if dragged
                && let (Some(session), Some(game)) = (self.session.as_mut(), self.game.as_ref())
            {
                session.record_camera(game);
            }
        }
        if self.session.as_ref().is_some_and(PlaySession::is_replay) {
            return;
        }
        let Some(view) = self.frame() else {
            return;
        };
        if let Some(game) = self.game.as_mut() {
            let (point, eye) = pointer_at(game, &view, [x, y]);
            game.set_cursor_point(point, eye);
            if let Some(session) = self.session.as_mut() {
                session.record_cursor(game);
            }
        }
    }

    /// «Надписи, полоски и картинки в мире», требование 6: нажатие над картинкой в мире идёт в очередь
    /// с её объектом — что под курсором, знает кадр, который видит игрок; кнопка или панель экрана над
    /// картинкой заберёт нажатие, когда очередь дойдёт до него.
    pub fn mouse_down(&mut self) {
        match self.image_object_under_pointer() {
            Some(object) => self.ui_queue.push_mouse_down_on(object),
            None => self.ui_queue.push_mouse_down(),
        }
    }

    pub fn mouse_up(&mut self) {
        self.ui_queue.push_mouse_up();
    }

    /// «Подсказка»: курсор ушёл за край окна — подсказка гаснет и кнопка теряет вид «под курсором», как
    /// при уходе с элемента. Точка мыши снова неизвестна; камеру и мир уход не трогает.
    pub fn mouse_leave(&mut self) {
        self.last_mouse_window_pos = None;
        self.ui_queue.push_mouse_leave();
    }

    /// Called once per `requestAnimationFrame` with `performance.now()`. Runs `screens::engine_call`
    /// (queue, then steps, then the sound window — see its own doc comment for why in that order)
    /// and draws one frame on top: world, interface, text.
    pub fn tick(&mut self, now_ms: f64) -> JsValue {
        let dt_seconds = self.runner.dt_since_last_tick(now_ms);
        // «Картинки» → «Кадры»: counted from an absolute timestamp, not accumulated deltas — a
        // hidden tab calls neither `tick()` nor `dt_since_last_tick()`, so a delta-based sum
        // would stand still across the gap; the browser's own clock kept running through it, so
        // the interface's frame has to jump forward on return, not stay put.
        let ui_clock_steps = self.ui_clock.elapsed_steps(now_ms);

        let (Some(game), Some(config), Some(state)) = (
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            // No game loaded yet (or load failed): nothing will ever drain `ui_queue` on this
            // path, so `key_down`/`key_up`/`mouse_*` piling onto a page stuck here would grow it
            // without bound.
            self.ui_queue = UiQueue::new();
            let _ = self
                .renderer
                .render_frame(&WorldOverlay::default(), &UiLayers::default());
            return js_running();
        };

        let viewport = self.renderer.window_size_css();
        // «Редактор», требование 40: во время партии этот же вызов ведёт запись и считает
        // `session_step` — страница (без сессии) идёт прежним путём, один в один. В повторе,
        // требование 6, 28: тот же накопитель реального времени, что у партии, гонит `step_once`
        // по записи, а не сам `Game::step` — клавиши и мышь хозяина туда не доходят: очередь
        // сбрасывается перед вызовом, а не читается. После «Стопа» (сессия заморожена) шаг
        // невозможен: `tick_replay` сама убеждается в этом и ничего не делает.
        match self.session.as_mut() {
            Some(session) if session.is_live() => session.tick_live(
                &mut self.ui_queue,
                &mut self.mouse,
                &mut self.runner,
                game,
                config,
                state,
                viewport,
                dt_seconds,
                &self.images,
            ),
            Some(session) => {
                self.ui_queue = UiQueue::new();
                session.tick_replay(
                    &mut self.ui_queue,
                    &mut self.mouse,
                    &mut self.runner,
                    game,
                    config,
                    state,
                    viewport,
                    dt_seconds,
                    &self.images,
                );
            }
            None => screens::engine_call(
                &mut self.ui_queue,
                &mut self.mouse,
                &mut self.runner,
                game,
                config,
                state,
                viewport,
                dt_seconds,
            ),
        }
        self.last_ui_elapsed_steps = ui_clock_steps;
        let is_replay = self.session.as_ref().is_some_and(PlaySession::is_replay);
        if self.battle_view
            && !is_replay
            && game.camera_pan(dt_seconds, viewport)
            && let Some(session) = self.session.as_mut()
        {
            session.record_camera(game);
        }
        recompute_cursor_after_step(
            game,
            self.battle_view,
            viewport,
            self.last_mouse_window_pos,
            is_replay,
            self.session.as_mut(),
        );

        // «Код игры»: ошибка кода останавливает игру на месте — страница показывает её вместо
        // игры, тем же форматом, что ошибку загрузки; кадр в таком виде мира не рисуется.
        if let Some(err) = game.code_error() {
            return js_code_error(game.code_path(), &self.rules_path, err);
        }

        // «Камера», требования 41–42: на игровой странице ничего кроме `tick` кадр не задаёт —
        // без этого мир рисовался бы заглушкой, которую поставил последний `set_scene`/`resize`.
        self.motion.tick(Some(game.step_count()), 0.0);
        let view = frame_for(game, self.battle_view, viewport);
        update_motion(
            &mut self.motion,
            game,
            &self.images,
            &layers_of(game, &view, viewport),
        );
        // В партии редактора кадр рисует `draw`, и видео ведёт он: второй опрос часов за кадр тратил
        // бы их запас вдвое быстрее. Страница игры партии редактора не открывает и `draw` не зовёт.
        if self.session.is_none() {
            self.renderer
                .set_videos_playing(self.motion.clock_running(dt_seconds));
        }
        refresh_terrain_mesh(&mut self.terrain_mesh, &mut self.terrain_revision, game);
        self.trails.follow_world(game.world_epoch());
        let ui = compose_ui(
            &mut self.renderer,
            &mut self.motion,
            &mut self.book_motion,
            config,
            state,
            &game.world,
            &game.properties,
            &self.mouse,
            TooltipInput {
                hover: &mut self.tooltip_hover,
                pointer: self.last_mouse_window_pos,
                now: ui_clock_steps * STEP_SECONDS,
            },
            viewport,
            &self.images,
            &self.atlas_rects,
            ui_clock_steps,
            &mut self.trails,
            game.step_count(),
        );
        refresh_water_map(
            self.terrain_mesh.as_ref(),
            game,
            &mut self.water_map,
            &mut self.water_map_key,
        );
        if let Err(e) = render_world(
            &mut self.renderer,
            game,
            &self.motion,
            Some(config),
            &self.images,
            &self.atlas_rects,
            self.terrain_mesh.as_ref(),
            self.water_map.as_ref(),
            &mut self.flat_shapes,
            &view,
            viewport,
            &ui,
            Some(&mut self.trails),
        ) {
            web_sys::console::error_1(&JsValue::from_str(&format!("отрисовка не удалась: {e}")));
        }

        game_tick_result(game, state, game.code_path(), &self.rules_path)
    }

    /// Reconfigures the GPU surface for a new device-pixel canvas size. Call on canvas/container
    /// resize; does not touch the game.
    pub fn resize(&mut self, width_px: u32, height_px: u32) {
        self.renderer.resize(width_px, height_px);
        self.recompute_cursor();
    }

    /// The page's `window.devicePixelRatio` — the interface's own pixel values (declared in CSS
    /// pixels in `screens.json`) get multiplied by this before reaching the GPU. Defaults to 1.0
    /// until called. «Интерфейс игры» → «Раскладка».
    pub fn set_pixel_ratio(&mut self, ratio: f32) {
        self.renderer.set_pixel_ratio(ratio);
    }

    /// Call on `visibilitychange` going to hidden: drops accumulated real time so a multi-minute
    /// gap is not caught up in a burst, and forgets the last tick's timestamp so the next `tick()`
    /// does not compute its `dt_seconds` against it — see `Runner::forget_last_tick`.
    pub fn tab_hidden(&mut self) {
        self.runner.reset();
        self.runner.forget_last_tick();
        self.mouse_leave();
        if let Some(game) = self.game.as_mut() {
            game.camera_release_input();
        }
    }

    /// Once-only runtime warnings collected so far (max_objects reached, random_cell exhausted).
    pub fn messages(&self) -> Array {
        let arr = Array::new();
        if let Some(game) = &self.game {
            for message in game.messages() {
                arr.push(&JsValue::from_str(message));
            }
        }
        arr
    }

    /// «Звук» → «Окно чисел»: address of the sound window inside
    /// this engine's own wasm memory — read it as `new Int32Array(memory.buffer, ptr, len)`,
    /// after every `tick()` returns. Allocated once, at `load()`; null before that.
    pub fn sound_window_ptr(&self) -> *const i32 {
        self.game
            .as_ref()
            .map(|g| g.sound_window().as_ptr())
            .unwrap_or(std::ptr::null())
    }

    /// Length of that window, in `i32` elements (not bytes) — 0 before `load()`.
    pub fn sound_window_len(&self) -> usize {
        self.game
            .as_ref()
            .map(|g| g.sound_window().cell_count())
            .unwrap_or(0)
    }

    /// «Настройки игрока»: громкость и замены клавиш для хранилища браузера — JSON
    /// `{"music_volume": 80, "sound_volume": 100, "keys": {"KeyA": "KeyJ"}}`, где `keys` — «клавиша игры →
    /// клавиша игрока». Страница сохраняет их, когда `take_player_settings_changed` вернул `true`.
    pub fn player_settings(&self) -> String {
        self.screen_state.as_ref().map_or_else(
            || PlayerSettings::default().to_json(),
            ScreenState::settings_json,
        )
    }

    /// Сохранённые страницей настройки в том же виде. Зовётся после `load` и до первого `tick`; что игре не
    /// подходит — клавиши игры нет, число вне 0–100, — молча отбрасывается.
    pub fn set_player_settings(&mut self, json: &str) {
        if let (Some(config), Some(state)) =
            (self.screens_config.as_ref(), self.screen_state.as_mut())
        {
            state.load_settings_json(config, json);
        }
    }

    /// Менялись ли громкость или замены клавиш с прошлого вопроса; страница читает после каждого `tick`.
    pub fn take_player_settings_changed(&mut self) -> bool {
        self.screen_state
            .as_mut()
            .is_some_and(ScreenState::take_settings_changed)
    }

    pub fn game_save(&self) -> Option<String> {
        self.game
            .as_ref()
            .and_then(|game| game.save_data().map(str::to_string))
    }

    pub fn set_game_save(&mut self, json: Option<String>) {
        if let Some(game) = self.game.as_mut() {
            game.set_save_data(json);
            if let Some(state) = self.screen_state.as_mut() {
                state.set_has_save(game.has_save());
            }
        }
    }

    pub fn take_game_save_changed(&mut self) -> bool {
        self.game.as_mut().is_some_and(Game::take_save_changed)
    }

    /// Нажат ли переключатель «Во весь экран» с прошлого вопроса; страница читает после каждого `tick`,
    /// как `exit`, и разворачивает или сворачивает окно игры.
    pub fn take_fullscreen_request(&mut self) -> bool {
        self.screen_state
            .as_mut()
            .is_some_and(ScreenState::take_fullscreen_request)
    }

    /// Страница сообщает, развёрнуто ли окно игры на весь экран; переключатель показывает это значение.
    pub fn set_fullscreen(&mut self, on: bool) {
        if let Some(state) = self.screen_state.as_mut() {
            state.set_fullscreen(on);
        }
    }

    /// «Запуск», требование 39: starts a partiya at the loaded game's own start screen and opens a
    /// new recording — nothing without a successfully loaded game.
    pub fn play(&mut self) {
        let (Some(game), Some(config), Some(state)) = (
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return;
        };
        self.session = Some(PlaySession::begin_live(game, config, state));
        self.motion.reset();
        self.runner = Runner::new();
        self.mouse = MouseState::default();
        self.tooltip_hover = TooltipHover::default();
        self.trails.clear();
        self.ui_queue = UiQueue::new();
        self.ui_clock.reset();
        self.battle_view = true;
        self.last_mouse_window_pos = None;
    }

    /// «Пауза», требование 40: releases held keys, the same release a live screen switch already
    /// triggers — the caller is the one that actually stops calling `tick()`. The release goes into
    /// the recording, so a replay finds the same keys let go at the same step. In a replay this
    /// would instead *diverge* it from its own recording — the replayed world holds only what its
    /// own recorded events put there, and `pause()` has none of its own to add — so a replay's
    /// `pause()` only resets the runner, same as `tick_replay` expects `tab_hidden` to.
    pub fn pause(&mut self) {
        let Some(game) = self.game.as_mut() else {
            return;
        };
        let is_replay = self.session.as_ref().is_some_and(PlaySession::is_replay);
        if !is_replay {
            let released = game.release_held_keys();
            if let Some(session) = self.session.as_mut() {
                session.record_key_releases(game, &released);
            }
        }
        game.camera_release_input();
        // «Редактор», требование 10: время паузы не догоняется, same as `tab_hidden`.
        self.runner.reset();
        self.runner.forget_last_tick();
    }

    /// «Шаг», требования 9, 33, 40, 47: exactly one step, live or replay, paused or not — returns
    /// the same running/ended/error shape `tick()` does, so a code error raised on a manual step is
    /// visible too, not silent. `{running:true}` without an open session (nothing to step). In a
    /// replay the queue is reset first, same as `tick()` — требование 46: the host's own queued
    /// mouse/keyboard must not reach the replayed game.
    pub fn step(&mut self) -> JsValue {
        let (Some(session), Some(game), Some(config), Some(state)) = (
            self.session.as_mut(),
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return js_running();
        };
        if session.is_replay() {
            self.ui_queue = UiQueue::new();
        }
        game.sound_window_mut().clear_marks();
        let viewport = self.renderer.window_size_css();
        session.step_once(
            &mut self.ui_queue,
            &mut self.mouse,
            game,
            config,
            state,
            viewport,
            &self.images,
        );
        recompute_cursor_after_step(
            game,
            self.battle_view,
            viewport,
            self.last_mouse_window_pos,
            session.is_replay(),
            Some(session),
        );
        game_tick_result(game, state, game.code_path(), &self.rules_path)
    }

    /// «Редактор», требование 8: why the "Шаг" button would do nothing right now, in Russian, for
    /// its tooltip — `undefined` when a step would actually happen. Outside a session (or without a
    /// loaded game) this is always «Нет партии»: there is no partiya to advance in the first place.
    pub fn step_blocked(&self) -> JsValue {
        let (Some(session), Some(game), Some(config), Some(state)) = (
            self.session.as_ref(),
            self.game.as_ref(),
            self.screens_config.as_ref(),
            self.screen_state.as_ref(),
        ) else {
            return JsValue::from_str("Нет партии");
        };
        match session.step_blocked_reason(game, config, state) {
            Some(reason) => JsValue::from_str(reason),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», требование 8, 13: whether a world exists right now — `false` before `new_game`
    /// on a non-live start screen and after `quit`, for the object list's «Мира нет» caption. An
    /// explicit flag on `Game` (its own doc comment names exactly which calls flip it), not
    /// `world.alive_count() > 0`: a live world every rule has emptied out is still a world, not
    /// "Мира нет".
    pub fn has_world(&self) -> bool {
        self.game.as_ref().is_some_and(Game::has_world)
    }

    /// «Стоп», требование 40: ends the session and rebuilds the world from the scene, same as
    /// `show_scene`. Does nothing without an open session.
    pub fn stop(&mut self) {
        // «Редактор», требование 27: the recording itself outlives the partiya — `session` stays
        // (so `recording()` still answers) and only freezes; `play()`/`replay()` are what actually
        // replace it, and `clear_game()`/a successful `load()` are what drop it for good.
        let (Some(session), Some(game)) = (self.session.as_mut(), self.game.as_mut()) else {
            return;
        };
        session.end(game);
        game.show_scene();
        self.motion.reset();
        self.runner = Runner::new();
        self.mouse = MouseState::default();
        self.tooltip_hover = TooltipHover::default();
        self.trails.clear();
        self.ui_queue = UiQueue::new();
        self.battle_view = false;
    }

    /// Whether the open session is a replay rather than a live partiya — `false` outside a
    /// session too.
    pub fn is_replay(&self) -> bool {
        self.session.as_ref().is_some_and(PlaySession::is_replay)
    }

    /// «Редактор», требование 41: live objects by ascending number — `[{id, generation, name}]`.
    /// Empty without a game or a world.
    pub fn world_objects(&self) -> Array {
        let arr = Array::new();
        let Some(game) = self.game.as_ref() else {
            return arr;
        };
        for id in game.world.ids() {
            let item = Object::new();
            set(&item, "id", &JsValue::from_f64(id as f64));
            set(
                &item,
                "generation",
                &JsValue::from_f64(game.world.generation(id) as f64),
            );
            set(
                &item,
                "name",
                &js_optional_string(game.world.text(id, property::NAME)),
            );
            arr.push(&item);
        }
        arr
    }

    /// «Редактор», требование 42: object `id`'s properties in file form — `undefined` when it
    /// isn't alive or there is no game.
    pub fn object_properties(&self, id: u32) -> JsValue {
        let Some(game) = self.game.as_ref() else {
            return JsValue::UNDEFINED;
        };
        match edit::object_properties_json(&game.world, &game.properties, &self.images, id) {
            Some(map) => json_to_js(&serde_json::Value::Object(map)),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», требование 43, «Вызовы движка»: `value` is a JS value (already parsed, not a JSON
    /// string). В партии и на паузе — живой игре, правка идёт в запись; вне партии (и после «Стопа»)
    /// — собранному миру без записи, с той же проверкой значения, что у загрузки: так редактор
    /// меняет настройку частиц, пока её тянут; в повторе — ошибка. Ответ `{ok: true}` или `{ok: false,
    /// error}`.
    pub fn set_property(&mut self, id: u32, name: &str, value: JsValue) -> JsValue {
        let json = js_to_json(&value);
        let Some(game) = self.game.as_mut() else {
            return js_edit_err("игра не загружена");
        };
        js_edit_result(session::set_property(
            self.session.as_mut(),
            game,
            &self.images,
            id,
            name,
            &json,
        ))
    }

    /// «Редактор», «Вызовы движка»: `wind = [x, y]` — ровный ветер сцены, клеток в секунду.
    /// Вне партии ставит собранному миру и сразу проверяет, как загрузка; в партии и на паузе — живой
    /// игре, ветер идёт в запись на текущем шаге; в повторе — ошибка. Файлы не меняются, наклоны,
    /// кадры и вылетевшие частицы не сбрасываются. Ответ, как у `set_property`.
    pub fn set_wind(&mut self, wind: JsValue) -> JsValue {
        let json = js_to_json(&wind);
        let Some(game) = self.game.as_mut() else {
            return js_edit_err("игра не загружена");
        };
        js_edit_result(session::set_wind(self.session.as_mut(), game, &json))
    }

    /// «Редактор», «Правка сцены»: ровный ветер, который действует в мире сейчас, — `[x, y]`, клеток в
    /// секунду: живой в партии и в повторе, ветер файла вне партии и после `new_game`. `[0, 0]` без
    /// загруженной игры. Поля окошка «Ветер» показывают его.
    pub fn wind(&self) -> Array {
        let [x, y] = self.game.as_ref().map_or([0.0, 0.0], Game::wind);
        let wind = Array::new();
        wind.push(&JsValue::from_f64(x));
        wind.push(&JsValue::from_f64(y));
        wind
    }

    /// «Редактор», требование 43, «Вызовы движка»: как `set_property` — в партии с записью, вне
    /// партии собранному миру без записи.
    pub fn remove_property(&mut self, id: u32, name: &str) -> JsValue {
        let Some(game) = self.game.as_mut() else {
            return js_edit_err("игра не загружена");
        };
        js_edit_result(session::remove_property(
            self.session.as_mut(),
            game,
            id,
            name,
        ))
    }

    /// «Редактор», требования 18, 43: a new object under the first free number. `props` is a JS
    /// value (already parsed), in the same shape `object_properties` returns. `{ok:true, id}` on
    /// success.
    pub fn add_object(&mut self, props: JsValue) -> JsValue {
        let json = js_to_json(&props);
        let (Some(session), Some(game)) = (self.session.as_mut(), self.game.as_mut()) else {
            return js_edit_err("нет партии");
        };
        match session.add_object(game, &self.images, &json) {
            Ok(id) => {
                let obj = Object::new();
                set(&obj, "ok", &JsValue::TRUE);
                set(&obj, "id", &JsValue::from_f64(id as f64));
                obj.into()
            }
            Err(message) => js_edit_err(&message),
        }
    }

    /// «Редактор», требование 43.
    pub fn delete_object(&mut self, id: u32) -> JsValue {
        let (Some(session), Some(game)) = (self.session.as_mut(), self.game.as_mut()) else {
            return js_edit_err("нет партии");
        };
        js_edit_result(session.delete_object(game, id))
    }

    /// «Редактор», требования 23, 44: the last step's report — `undefined` before the session's
    /// first step, or without one open (a closed session's own last report never leaks past
    /// `stop()`, since nothing reads it there).
    pub fn step_report(&self) -> JsValue {
        if self.session.is_none() {
            return JsValue::UNDEFINED;
        }
        match self.game.as_ref().and_then(Game::last_report) {
            Some(report) => js_step_report(report),
            None => JsValue::UNDEFINED,
        }
    }

    /// «Редактор», требования 26, 45: every message so far this session, each `{step, text}` —
    /// `messages()` (the page's own call) is unaffected. Empty outside a session.
    pub fn session_messages(&self) -> Array {
        let arr = Array::new();
        let (Some(_), Some(game)) = (self.session.as_ref(), self.game.as_ref()) else {
            return arr;
        };
        for (step, text) in game.session_messages() {
            let item = Object::new();
            set(&item, "step", &JsValue::from_f64(*step as f64));
            set(&item, "text", &JsValue::from_str(text));
            arr.push(&item);
        }
        arr
    }

    /// «Редактор», требование 47: the step the session is currently on — live, or where a replay
    /// is paused. 0 outside a session.
    pub fn current_step(&self) -> f64 {
        match (self.session.as_ref(), self.game.as_ref()) {
            (Some(_), Some(game)) => game.session_step_count() as f64,
            _ => 0.0,
        }
    }

    /// «Редактор», требование 47: the recording's own length — steps simulated so far while live,
    /// the fixed total of a loaded replay. 0 outside a session.
    pub fn recording_length(&self) -> f64 {
        match (self.session.as_ref(), self.game.as_ref()) {
            (Some(session), Some(game)) => session.length(game) as f64,
            _ => 0.0,
        }
    }

    /// «Сохранить запись», требование 46: the current recording as replay-file text. `undefined`
    /// outside a session.
    pub fn recording(&self) -> JsValue {
        match (self.session.as_ref(), self.game.as_ref()) {
            (Some(session), Some(game)) => JsValue::from_str(&session.recording_text(game)),
            _ => JsValue::UNDEFINED,
        }
    }

    /// «Открыть запись»/«Повтор», требования 35, 39, 46: parses `text` and, on success, starts a
    /// replay of it, paused on step 0. `{ok:false, error}` — already prefixed "Это не запись
    /// партии: <причина>" — leaves the current session untouched; `{ok:false, error:"нет
    /// загруженной игры"}` without a loaded game.
    pub fn replay(&mut self, text: &str) -> JsValue {
        let (Some(game), Some(config), Some(state)) = (
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return js_edit_err("нет загруженной игры");
        };
        match PlaySession::begin_replay(text, game, config, state) {
            Ok(session) => {
                self.session = Some(session);
                self.motion.reset();
                self.runner = Runner::new();
                self.mouse = MouseState::default();
                self.tooltip_hover = TooltipHover::default();
                self.trails.clear();
                self.ui_queue = UiQueue::new();
                self.ui_clock.reset();
                self.battle_view = true;
                js_edit_ok()
            }
            Err(message) => js_edit_err(&message),
        }
    }

    /// «Повтор», требования 6, 9, 29, 33, 47: recomputes the replay from scratch up to `step`, no
    /// drawing or sound. Does nothing without an open replay. Returns the same running/ended/error
    /// shape `tick()`/`step()` do — требование 33: seeking onto a step whose code raised an error
    /// has to be visible the same way stepping onto it live would be, so the page knows to keep
    /// showing that error instead of clearing it. The queue is reset first, same as `tick()`/
    /// `step()` — требование 46.
    pub fn seek(&mut self, step: u32) -> JsValue {
        let (Some(session), Some(game), Some(config), Some(state)) = (
            self.session.as_mut(),
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return js_running();
        };
        self.ui_queue = UiQueue::new();
        self.motion.reset();
        let viewport = self.renderer.window_size_css();
        session.seek(
            step as u64,
            &mut self.ui_queue,
            &mut self.mouse,
            game,
            config,
            state,
            viewport,
            &self.images,
        );
        game_tick_result(game, state, game.code_path(), &self.rules_path)
    }

    /// `seek(current - 1)` — требование 47; a no-op on step 0 or without an open replay. See
    /// `seek` for its return value and queue reset.
    pub fn step_back(&mut self) -> JsValue {
        let (Some(session), Some(game), Some(config), Some(state)) = (
            self.session.as_mut(),
            self.game.as_mut(),
            self.screens_config.as_ref(),
            self.screen_state.as_mut(),
        ) else {
            return js_running();
        };
        self.ui_queue = UiQueue::new();
        self.motion.reset();
        let viewport = self.renderer.window_size_css();
        session.step_back(
            &mut self.ui_queue,
            &mut self.mouse,
            game,
            config,
            state,
            viewport,
            &self.images,
        );
        game_tick_result(game, state, game.code_path(), &self.rules_path)
    }
}
