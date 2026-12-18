use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::{MouseState, StepInput, UiQueue};
use engine::core::interface::{Part, layout as screen_layout};
use engine::core::property;
use engine::core::runner::Runner;
use engine::core::scene::LayerView;
use engine::core::screens::{
    self, Element, Fill, PanelFill, ScreenState, ScreensConfig, format_text_for,
};
use engine::core::world_elements::{OverlayRun, compute_world_draws, overlay_runs};
use engine::data::load::{ImageVerdict, MusicVerdict, load_rest_with_stamps, read_entry};

#[path = "three_pigs/balance.rs"]
mod balance;

fn three_pigs_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("games")
        .join("three-pigs")
}

fn read_text(name: &str) -> String {
    fs::read_to_string(three_pigs_dir().join(name))
        .unwrap_or_else(|e| panic!("не смог прочитать {name}: {e}"))
}

fn png_verdict(path: &str) -> ImageVerdict {
    let bytes = fs::read(three_pigs_dir().join(path))
        .unwrap_or_else(|e| panic!("не смог прочитать {path}: {e}"));
    let width = u32::from_be_bytes(bytes[16..20].try_into().unwrap());
    let height = u32::from_be_bytes(bytes[20..24].try_into().unwrap());
    ImageVerdict::Ok {
        width,
        height,
        pixels: vec![0u8; (width * height * 4) as usize],
    }
}

fn prop(game: &Game, name: &str) -> property::PropertyId {
    game.properties
        .resolve(name)
        .unwrap_or_else(|| panic!("нет свойства {name}"))
}

fn screen_id_by_name(screens: &ScreensConfig, name: &str) -> usize {
    screens
        .screens
        .iter()
        .position(|s| s.name == name)
        .unwrap_or_else(|| panic!("экран {name} не найден"))
}

type PigsScene = (
    Game,
    ScreensConfig,
    Vec<engine::data::error::GameError>,
    Vec<String>,
    Vec<String>,
);

fn load_three_pigs_raw() -> PigsScene {
    load_scenario(None, &read_text("code.lua"))
}

fn load_scenario(seed: Option<u64>, code: &str) -> PigsScene {
    let game_json = read_text("game.json");
    let (mut config, mut warnings) =
        read_entry(&game_json).unwrap_or_else(|e| panic!("game.json не разобран: {e:?}"));
    if let Some(seed) = seed {
        config.random_seed = seed;
    }
    assert_eq!(config.scene.width, 44);
    assert_eq!(config.scene.height, 18);
    assert_eq!(config.scene.view_height, Some(18.0));
    assert_eq!(config.scene.view_width, Some(32.0));
    assert!(config.scene.y_sort);

    let fonts: Vec<(String, Option<Vec<u8>>)> = config
        .files
        .fonts
        .iter()
        .map(|(name, path)| (name.clone(), fs::read(three_pigs_dir().join(path)).ok()))
        .collect();
    let sound_names: Vec<String> = config
        .files
        .sounds
        .iter()
        .map(|(name, _)| name.clone())
        .collect();
    let sounds: Vec<(String, Option<Vec<u8>>)> = config
        .files
        .sounds
        .iter()
        .map(|(name, path)| (name.clone(), fs::read(three_pigs_dir().join(path)).ok()))
        .collect();
    let music_verdicts: Vec<(String, MusicVerdict)> = config
        .files
        .music
        .iter()
        .map(|(name, path)| {
            let bytes = fs::read(three_pigs_dir().join(path))
                .unwrap_or_else(|e| panic!("не смог прочитать {path}: {e}"));
            assert!(!bytes.is_empty(), "пустой файл музыки {path}");
            (name.clone(), MusicVerdict::Ok)
        })
        .collect();
    let image_names: Vec<String> = config
        .files
        .images
        .iter()
        .map(|decl| decl.name.clone())
        .collect();
    let images: Vec<(String, ImageVerdict)> = config
        .files
        .images
        .iter()
        .map(|decl| (decl.name.clone(), png_verdict(&decl.path)))
        .collect();

    let (game, screens, rest_warnings, packed_images) = load_rest_with_stamps(
        &game_json,
        config,
        Some(&read_text("properties.json")),
        Some(&read_text("scene.json")),
        Some(&read_text("rules.json")),
        Some(&read_text("screens.json")),
        &fonts,
        &sounds,
        &music_verdicts,
        &images,
        Some(code),
        false,
        &[],
        None,
        &[],
        &[],
        &[],
    )
    .unwrap_or_else(|e| panic!("карта «Трёх поросят» не загрузилась: {e:?}"));

    assert_eq!(packed_images.len(), image_names.len());
    warnings.extend(rest_warnings);
    (game, screens, warnings, image_names, sound_names)
}

fn load_three_pigs_full() -> PigsScene {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_raw();
    game.new_game();
    (game, screens, warnings, image_names, sound_names)
}

fn load_three_pigs() -> (
    Game,
    ScreensConfig,
    Vec<engine::data::error::GameError>,
    Vec<String>,
) {
    let (game, screens, warnings, image_names, _sound_names) = load_three_pigs_full();
    (game, screens, warnings, image_names)
}

#[test]
fn three_pigs_map_loads_without_errors_or_warnings() {
    let (game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    assert_eq!(image_names.len(), 213);

    let cauldron_id = game
        .world
        .ids()
        .find(|&id| {
            game.world
                .image(id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "cauldron_boiling")
        })
        .expect("чугунок с кипятком не найден");
    let pos = game.world.vec2(cauldron_id, property::POSITION).unwrap();
    let size = game.world.vec2(cauldron_id, property::SIZE).unwrap();
    let cauldron_bottom = pos[1] + size[1];
    assert!(
        cauldron_bottom < 6.0,
        "чугунок висит слишком низко и перекроет волков: низ={cauldron_bottom:.2}"
    );
    let boil_id = game
        .world
        .ids()
        .find(|&id| {
            game.world
                .image(id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "cauldron_boil")
        })
        .expect("слой анимации кипения чугунка не найден");
    let steam_id = game
        .world
        .ids()
        .find(|&id| {
            game.world
                .image(id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "cauldron_steam")
        })
        .expect("слой струй пара чугунка не найден");
    let pole_tip_id = game
        .world
        .ids()
        .find(|&id| {
            game.world
                .image(id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "straw_hut_pole_tip")
        })
        .expect("передний слой кончика ветки не найден");
    let cauldron_layer = game.world.layer(cauldron_id, property::LAYER).unwrap();
    let boil_layer = game.world.layer(boil_id, property::LAYER).unwrap();
    let pole_tip_layer = game.world.layer(pole_tip_id, property::LAYER).unwrap();
    let steam_layer = game.world.layer(steam_id, property::LAYER).unwrap();
    assert!(
        cauldron_layer < boil_layer && boil_layer < pole_tip_layer && pole_tip_layer < steam_layer,
        "нарушен порядок слоёв чугунка: cauldron={cauldron_layer}, boil={boil_layer}, pole_tip={pole_tip_layer}, steam={steam_layer}"
    );
}

#[test]
fn wolves_run_attack_hut_and_pig_shoots_stones() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_wolf = prop(&game, "wolf");
    let p_shadow = prop(&game, "wolf_shadow");
    let p_pig = prop(&game, "pig");
    let p_stone = prop(&game, "stone");
    let p_hut = prop(&game, "hut");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_show_bar = prop(&game, "show_bar");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_hp = prop(&game, "hp");

    let mut run_frames = BTreeSet::new();
    let mut attack_frames = BTreeSet::new();
    let mut pig_frames = BTreeSet::new();
    let mut saw_stone = false;
    let mut saw_wolf_damaged = false;
    let mut saw_hut_damaged = false;
    let mut seen_wolf_ids = BTreeSet::new();

    for _ in 0..1500 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }

        for id in game.world.ids() {
            if game.world.flag(id, p_wolf) {
                if let Some(wid) = game.world.number_like(id, p_wolf_id) {
                    seen_wolf_ids.insert(wid as i64);
                }
                if game.world.flag(id, p_show_bar) {
                    saw_wolf_damaged = true;
                }
                if let Some(frame) = game.world.number_like(id, p_anim_frame) {
                    let is_attack = game
                        .world
                        .image(id, property::IMAGE)
                        .is_some_and(|img| image_names[img] == "wolf_attack");
                    if is_attack {
                        attack_frames.insert(frame as i64);
                    } else {
                        run_frames.insert(frame as i64);
                    }
                }
            } else if game.world.flag(id, p_pig) {
                if let Some(frame) = game.world.number_like(id, p_anim_frame) {
                    pig_frames.insert(frame as i64);
                }
            } else if game.world.flag(id, p_stone) {
                saw_stone = true;
            } else if game.world.flag(id, p_hut)
                && let Some(hp) = game.world.number_like(id, p_hp)
                && hp < 100.0
            {
                saw_hut_damaged = true;
            }
        }
    }

    let p_wolf_dying = prop(&game, "wolf_dying");
    let final_wolves = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .count();
    let final_dying = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf_dying))
        .count();
    let final_shadows = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_shadow))
        .count();

    assert!(
        seen_wolf_ids.len() >= 4,
        "волков вышло слишком мало: {}",
        seen_wolf_ids.len()
    );
    assert!(run_frames.len() >= 10, "кадры бега волка: {run_frames:?}");
    assert!(
        pig_frames.contains(&15),
        "поросёнок не дошёл до кадра выстрела: {pig_frames:?}"
    );
    assert!(saw_stone, "рогатка ни разу не выпустила камень");
    assert!(saw_wolf_damaged, "камни ни разу не попали по волку");
    assert!(
        seen_wolf_ids.len() > final_wolves,
        "ни один волк не был убит камнями"
    );
    assert!(
        attack_frames.len() >= 8,
        "волк не перешёл к ударам по дому: {attack_frames:?}"
    );
    assert!(saw_hut_damaged, "волки не нанесли урон хижине");
    assert!(
        final_shadows <= final_wolves + final_dying + 1,
        "остались лишние тени: теней {final_shadows}, живых {final_wolves}, падающих {final_dying}"
    );
}

#[test]
fn hut_and_wolf_health_bars_track_damage_and_color_bands() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_hut_collapsing = prop(&game, "hut_collapsing");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_hp_high = prop(&game, "hp_high");
    let p_hp_mid = prop(&game, "hp_mid");
    let p_hp_low = prop(&game, "hp_low");
    let p_wolf = prop(&game, "wolf");
    let p_show_bar = prop(&game, "show_bar");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");

    let layers = LayerView::default();
    let (bars0, labels0, images0) = compute_world_draws(
        &game.world,
        &game.scene,
        &game.properties,
        &screens.world_elements,
        &layers,
    );
    assert_eq!(bars0.len(), 1);
    assert_eq!(bars0[0].object, hut_id);
    assert_eq!(
        bars0[0].fill.image.map(|i| image_names[i].as_str()),
        Some("hut_bar_green")
    );
    assert_eq!(images0.len(), 1);
    assert_eq!(image_names[images0[0].image], "hut_bar_frame");
    assert_eq!(labels0.len(), 6);
    assert!(labels0.iter().all(|l| l.text == "100 / 100"));
    assert_eq!(
        overlay_runs(&bars0, &labels0, &images0),
        vec![
            OverlayRun::Bars(1),
            OverlayRun::Images(1),
            OverlayRun::Labels(6),
        ]
    );

    let mut saw_high = false;
    let mut saw_mid = false;
    let mut saw_low = false;
    let mut saw_wolf_bar = false;

    for _ in 0..3600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        if game.world.flag(hut_id, p_hut_collapsing) {
            break;
        }

        let hp = game.world.number_like(hut_id, p_hp).unwrap();
        let max_hp = game.world.number_like(hut_id, p_max_hp).unwrap();
        let ratio = hp / max_hp;
        let high = game.world.flag(hut_id, p_hp_high);
        let mid = game.world.flag(hut_id, p_hp_mid);
        let low = game.world.flag(hut_id, p_hp_low);

        assert_eq!(
            u8::from(high) + u8::from(mid) + u8::from(low),
            1,
            "ровно один флаг цвета полоски дома должен быть включён при hp={hp}"
        );
        assert_eq!(high, ratio > 0.55);
        assert_eq!(mid, ratio > 0.25 && ratio <= 0.55);
        assert_eq!(low, ratio <= 0.25);

        let (bars, labels, images) = compute_world_draws(
            &game.world,
            &game.scene,
            &game.properties,
            &screens.world_elements,
            &layers,
        );
        let hut_bars: Vec<_> = bars.iter().filter(|b| b.object == hut_id).collect();
        assert_eq!(hut_bars.len(), 1);
        let expected_fill = if high {
            saw_high = true;
            "hut_bar_green"
        } else if mid {
            saw_mid = true;
            "hut_bar_amber"
        } else {
            saw_low = true;
            "hut_bar_red"
        };
        assert_eq!(
            hut_bars[0].fill.image.map(|i| image_names[i].as_str()),
            Some(expected_fill)
        );
        assert_eq!(images.len(), 1);
        assert_eq!(labels.len(), 6);

        let damaged_wolves = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf) && game.world.flag(id, p_show_bar))
            .count();
        let wolf_bars: Vec<_> = bars.iter().filter(|b| b.object != hut_id).collect();
        assert_eq!(wolf_bars.len(), damaged_wolves);
        if !wolf_bars.is_empty() {
            saw_wolf_bar = true;
            assert!(
                wolf_bars
                    .iter()
                    .all(|b| b.fill.image.map(|i| image_names[i].as_str()) == Some("wolf_bar_fill"))
            );
        }
    }

    assert!(
        saw_high && saw_mid && saw_low,
        "не все цветовые ступени дома сработали: high={saw_high}, mid={saw_mid}, low={saw_low}"
    );
    assert!(saw_wolf_bar, "полоска волка ни разу не появилась");
}

#[test]
fn hut_stands_still_while_close_wolves_knock_off_splinters() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_sill = prop(&game, "sill");
    let p_wolf = prop(&game, "wolf");
    let p_attacking = prop(&game, "attacking");
    let p_target_x = prop(&game, "target_x");
    let p_splinter = prop(&game, "splinter");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_hp = prop(&game, "hp");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок не найден");
    let sill_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_sill))
        .expect("подоконник не найден");

    let hut_start = game.world.vec2(hut_id, property::POSITION).unwrap();
    let pig_start = game.world.vec2(pig_id, property::POSITION).unwrap();
    let sill_start = game.world.vec2(sill_id, property::POSITION).unwrap();

    let mut saw_attacking_wolf = false;
    let mut saw_hut_hit = false;
    let mut splinter_images = BTreeSet::new();
    let mut splinter_frames = BTreeSet::new();
    let mut saw_fading_splinter = false;
    let mut max_active_splinters = 0usize;
    let mut saw_splinter_cleanup = false;
    let mut prev_splinters = 0usize;
    let mut prev_hut_hp = game.world.number_like(hut_id, p_hp).unwrap();

    for _ in 0..1800 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }

        assert_eq!(
            game.world.vec2(hut_id, property::POSITION).unwrap(),
            hut_start,
            "хижина сдвинулась от удара"
        );
        assert_eq!(
            game.world.vec2(pig_id, property::POSITION).unwrap(),
            pig_start,
            "поросёнок сдвинулся от удара"
        );
        assert_eq!(
            game.world.vec2(sill_id, property::POSITION).unwrap(),
            sill_start,
            "подоконник сдвинулся от удара"
        );

        let cur_hp = game.world.number_like(hut_id, p_hp).unwrap();
        if cur_hp < prev_hut_hp {
            saw_hut_hit = true;
        }
        prev_hut_hp = cur_hp;

        let mut active_splinters = 0usize;
        for id in game.world.ids() {
            if game.world.flag(id, p_wolf) && game.world.flag(id, p_attacking) {
                saw_attacking_wolf = true;
                let pos = game.world.vec2(id, property::POSITION).unwrap();
                let target_x = game.world.number_like(id, p_target_x).unwrap();
                assert!(
                    pos[0] - target_x <= 0.12,
                    "атакующего волка оттолкнуло от стены: x={}, target_x={target_x}",
                    pos[0]
                );
                let claw_x = pos[0] - 0.85;
                let claw_y = pos[1] - 0.28;
                assert!(
                    (10.8..=13.95).contains(&claw_x) && (7.4..=9.2).contains(&claw_y),
                    "удар волка мимо стены хижины: claw=({claw_x:.2}, {claw_y:.2}), pos={pos:?}"
                );
                let front_foot_x = pos[0] - 0.22;
                let feet_y = pos[1] + 0.79;
                let wall_base_y = 9.97 - (front_foot_x - 10.75) * 0.3545;
                assert!(
                    feet_y >= wall_base_y,
                    "лапы волка зашли внутрь стены: foot=({front_foot_x:.2}, {feet_y:.2}), wall_y={wall_base_y:.2}"
                );
                assert!(
                    feet_y <= wall_base_y + 0.65,
                    "волк стоит слишком далеко перед стеной: foot=({front_foot_x:.2}, {feet_y:.2}), wall_y={wall_base_y:.2}"
                );
            } else if game.world.flag(id, p_splinter) {
                active_splinters += 1;
                if let Some(img) = game.world.image(id, property::IMAGE) {
                    splinter_images.insert(image_names[img].clone());
                }
                if let Some(frame) = game.world.number_like(id, p_anim_frame) {
                    assert!(
                        (0.0..12.0).contains(&frame),
                        "кадр щепки вне диапазона: {frame}"
                    );
                    splinter_frames.insert(frame as i64);
                }
                if let Some(op) = game.world.number_like(id, property::OPACITY) {
                    assert!(
                        (0.0..=1.0).contains(&op),
                        "неверная прозрачность щепки: {op}"
                    );
                    if op < 0.8 {
                        saw_fading_splinter = true;
                    }
                }
            }
        }

        if active_splinters < prev_splinters {
            saw_splinter_cleanup = true;
        }
        prev_splinters = active_splinters;
        max_active_splinters = max_active_splinters.max(active_splinters);
        assert!(
            active_splinters <= 40,
            "слишком много активных щепок: {active_splinters}"
        );
    }

    assert!(saw_attacking_wolf, "ни один волк не дошёл до атаки");
    assert!(saw_hut_hit, "хижина не получила урон");
    assert!(max_active_splinters >= 3, "щепки не появились при ударах");
    assert!(
        splinter_images.contains("splinter_wood_a") || splinter_images.contains("splinter_wood_b"),
        "деревянные щепки не появились: {splinter_images:?}"
    );
    assert!(
        splinter_images.contains("splinter_straw"),
        "соломенные щепки не появились: {splinter_images:?}"
    );
    assert!(
        splinter_frames.len() >= 8,
        "щепки не вращаются в полёте: {splinter_frames:?}"
    );
    assert!(saw_fading_splinter, "щепки не гаснут перед исчезновением");
    assert!(saw_splinter_cleanup, "щепки не удаляются после падения");
}

#[test]
fn pig_finishes_current_wolf_before_switching_targets() {
    let (mut game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_max_hp = prop(&game, "max_hp");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_stone = prop(&game, "stone");
    let p_target_wolf_id = prop(&game, "target_wolf_id");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);

    let mut seen_stones = BTreeSet::new();
    let mut finished_targets = BTreeSet::new();
    let mut current_target: Option<i64> = None;

    for step in 0..3600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }

        let mut new_targets = Vec::new();
        for id in game.world.ids() {
            if game.world.flag(id, p_stone) {
                let key = (id, game.world.generation(id));
                if seen_stones.insert(key) {
                    let target_id = game
                        .world
                        .number_like(id, p_target_wolf_id)
                        .unwrap()
                        .round() as i64;
                    assert!(
                        target_id > 0,
                        "на шаге {step} поросёнок выстрелил камнем в пустоту"
                    );
                    new_targets.push(target_id);
                }
            }
        }

        for target_id in new_targets {
            if let Some(prev_id) = current_target
                && prev_id != target_id
            {
                let prev_wolf_hp = game.world.ids().find_map(|id| {
                    if game.world.flag(id, p_wolf)
                        && game.world.number_like(id, p_wolf_id)?.round() as i64 == prev_id
                    {
                        game.world.number_like(id, p_hp)
                    } else {
                        None
                    }
                });
                if let Some(hp) = prev_wolf_hp {
                    let incoming = game
                        .world
                        .ids()
                        .filter(|&id| {
                            game.world.flag(id, p_stone)
                                && game
                                    .world
                                    .number_like(id, p_target_wolf_id)
                                    .is_some_and(|w| w.round() as i64 == prev_id)
                        })
                        .count() as f64;
                    assert!(
                        hp - incoming <= 0.0,
                        "на шаге {step} поросёнок переключился с волка {prev_id} (hp={hp}, камней в полёте={incoming}) на волка {target_id}"
                    );
                }
                finished_targets.insert(prev_id);
            }
            current_target = Some(target_id);
        }
    }

    assert!(
        finished_targets.len() >= 6,
        "слишком мало добитых целей за прогон: {}",
        finished_targets.len()
    );
}

#[test]
fn three_pigs_fills_wide_browser_windows_and_keeps_hut_visible_on_narrow_windows() {
    let (game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let hut_pos = game.world.vec2(hut_id, property::POSITION).unwrap();
    let hut_size = game.world.vec2(hut_id, property::SIZE).unwrap();

    for viewport in [
        [1920.0_f32, 910.0],
        [1920.0, 1080.0],
        [2400.0, 1080.0],
        [2560.0, 1080.0],
    ] {
        let (scale, offset) = game.camera_frame(viewport);
        assert!(
            offset[0] <= 0.5 && offset[0] + 44.0 * scale >= viewport[0] - 0.5,
            "боковые полосы в окне {viewport:?}: scale={scale}, offset={offset:?}"
        );
        assert!(
            offset[1].abs() < 0.5 && (18.0 * scale - viewport[1]).abs() < 0.5,
            "вертикальные полосы в окне {viewport:?}: scale={scale}, offset={offset:?}"
        );
        let hut_left_px = offset[0] + hut_pos[0] as f32 * scale;
        assert!(
            hut_left_px > 0.0,
            "хижина обрезана слева в окне {viewport:?}: hut_left_px={hut_left_px}"
        );
    }

    for viewport in [[1440.0_f32, 900.0], [1200.0, 900.0]] {
        let (scale, offset) = game.camera_frame(viewport);
        let hut_left_px = offset[0] + hut_pos[0] as f32 * scale;
        let hut_right_px = offset[0] + (hut_pos[0] + hut_size[0]) as f32 * scale;
        assert!(
            hut_left_px >= 0.0 && hut_right_px <= viewport[0],
            "хижина не поместилась в узком окне {viewport:?}: [{hut_left_px}..{hut_right_px}]"
        );
    }
}

#[test]
fn killed_wolves_play_death_animation_and_remain_as_corpses() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_dying = prop(&game, "wolf_dying");
    let p_wolf_corpse = prop(&game, "wolf_corpse");
    let p_wolf_shadow = prop(&game, "wolf_shadow");
    let p_corpse_shadow = prop(&game, "corpse_shadow");
    let p_attacking = prop(&game, "attacking");
    let p_show_bar = prop(&game, "show_bar");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_stone = prop(&game, "stone");
    let p_target_wolf_id = prop(&game, "target_wolf_id");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);
    let hut_layer = game.world.layer(hut_id, property::LAYER).unwrap();
    let layers = LayerView::default();

    let mut death_frames = BTreeSet::new();
    let mut ever_corpses = BTreeSet::new();
    let mut seen_stones = BTreeSet::new();
    let mut prev_corpse_count = 0usize;

    for step in 0..3600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на шаге {step}: {}", error.message);
        }

        let mut step_dying = BTreeSet::new();
        let mut step_corpses = BTreeSet::new();
        let mut live_ids = BTreeSet::new();
        for id in game.world.ids() {
            if game.world.flag(id, p_wolf) {
                if let Some(wid) = game.world.number_like(id, p_wolf_id) {
                    live_ids.insert(wid.round() as i64);
                }
            } else if game.world.flag(id, p_wolf_dying) {
                if let Some(wid) = game.world.number_like(id, p_wolf_id) {
                    step_dying.insert(wid.round() as i64);
                }
                assert!(
                    !game.world.flag(id, p_show_bar),
                    "у падающего волка осталась полоска здоровья"
                );
                assert!(
                    !game.world.flag(id, p_attacking),
                    "падающий волк продолжает атаковать"
                );
                assert_eq!(
                    game.world
                        .image(id, property::IMAGE)
                        .map(|i| image_names[i].as_str()),
                    Some("wolf_death")
                );
                assert_eq!(game.world.number_like(id, property::OPACITY), Some(1.0));
                if let Some(frame) = game.world.number_like(id, p_anim_frame) {
                    death_frames.insert(frame.round() as i64);
                }
            } else if game.world.flag(id, p_wolf_corpse) {
                let wid = game.world.number_like(id, p_wolf_id).unwrap().round() as i64;
                step_corpses.insert(wid);
                ever_corpses.insert(wid);
                assert!(
                    !game.world.flag(id, p_show_bar),
                    "у трупа осталась полоска здоровья"
                );
                assert_eq!(
                    game.world
                        .image(id, property::IMAGE)
                        .map(|i| image_names[i].as_str()),
                    Some("wolf_death")
                );
                assert_eq!(
                    game.world.number_like(id, p_anim_frame),
                    Some(15.0),
                    "труп не замер на последнем кадре смерти"
                );
                assert_eq!(game.world.number_like(id, property::OPACITY), Some(1.0));
                let corpse_layer = game.world.layer(id, property::LAYER).unwrap();
                assert!(
                    corpse_layer > hut_layer && corpse_layer < 44,
                    "слой трупа {corpse_layer} должен быть выше хижины ({hut_layer}) и ниже живых волков (44)"
                );
            }
        }

        assert!(
            step_corpses.len() >= prev_corpse_count,
            "трупы исчезли на шаге {step}: было {prev_corpse_count}, стало {}",
            step_corpses.len()
        );
        assert_eq!(
            step_corpses, ever_corpses,
            "на шаге {step} пропал ранее упавший труп"
        );
        prev_corpse_count = step_corpses.len();

        let (bars, _, _) = compute_world_draws(
            &game.world,
            &game.scene,
            &game.properties,
            &screens.world_elements,
            &layers,
        );
        for bar in bars {
            assert!(
                !game.world.flag(bar.object, p_wolf_dying)
                    && !game.world.flag(bar.object, p_wolf_corpse),
                "у мёртвого волка рисуется полоска здоровья"
            );
        }

        for id in game.world.ids() {
            if game.world.flag(id, p_stone) {
                let key = (id, game.world.generation(id));
                let target_id = game
                    .world
                    .number_like(id, p_target_wolf_id)
                    .unwrap()
                    .round() as i64;
                if seen_stones.insert(key) {
                    assert!(
                        !step_dying.contains(&target_id) && !step_corpses.contains(&target_id),
                        "на шаге {step} камень нацелен на мёртвого волка {target_id}"
                    );
                }
                if step_corpses.contains(&target_id) {
                    assert!(
                        !live_ids.contains(&target_id),
                        "волк {target_id} одновременно живой и труп"
                    );
                }
            }
        }
    }

    let live_wolves = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .count();
    let dying_wolves = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf_dying))
        .count();
    let corpses = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf_corpse))
        .count();
    let active_shadows = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf_shadow))
        .count();
    let settled_shadows: Vec<_> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_corpse_shadow))
        .collect();

    assert!(
        death_frames.len() >= 14,
        "проиграно слишком мало кадров падения: {death_frames:?}"
    );
    assert!(
        corpses >= 10,
        "за минуту должно остаться не меньше 10 трупов, сейчас {corpses}"
    );
    assert!(
        live_wolves > 0,
        "живые волки перестали появляться при {corpses} трупах на поляне"
    );
    assert_eq!(
        active_shadows,
        live_wolves + dying_wolves,
        "активные тени не совпадают с живыми и падающими волками"
    );
    assert_eq!(
        settled_shadows.len(),
        corpses,
        "тени трупов ({}) не совпадают с числом трупов ({corpses})",
        settled_shadows.len()
    );
    for shadow_id in settled_shadows {
        let size = game.world.vec2(shadow_id, property::SIZE).unwrap();
        assert!(
            (size[0] - 2.40).abs() < 0.05 && (size[1] - 0.56).abs() < 0.05,
            "тень трупа не расширилась под лежачего волка: size={size:?}"
        );
    }
    assert!(
        game.messages().is_empty(),
        "появились предупреждения движка: {:?}",
        game.messages()
    );
}

#[test]
fn wave_plaque_displays_level_and_waves_and_tracks_progression_and_reset() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_waves_total = prop(&game, "waves_total");
    let p_wave_remaining = prop(&game, "wave_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_wolf_corpse = prop(&game, "wolf_corpse");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");

    let game_screen_id = screen_id_by_name(&screens, "game");
    let screen_state = ScreenState::new(game_screen_id);
    let game_screen = &screens.screens[game_screen_id];

    let read_plaque_texts = |game: &Game| -> (Vec<[f32; 4]>, Vec<String>, Vec<String>) {
        let parts = screen_layout(
            game_screen,
            game_screen_id,
            &game.world,
            &screen_state,
            [1920.0, 1080.0],
        );
        let mut plaque_rects = Vec::new();
        let mut level_texts = Vec::new();
        let mut wave_texts = Vec::new();
        for part in parts {
            let Part::Element(placed) = part else {
                continue;
            };
            match placed.element {
                Element::Panel { fill, .. } => {
                    if let PanelFill::Fixed(Fill::Image { image, .. }) = fill
                        && image_names[*image] == "wave_plaque"
                    {
                        plaque_rects.push(placed.rect);
                    }
                }
                Element::Label { text, .. } => {
                    let rendered =
                        format_text_for(text, &game.world, &game.properties, placed.object);
                    if rendered.starts_with("УРОВЕНЬ ") {
                        level_texts.push(rendered);
                    } else if rendered.starts_with("ВОЛНА ") {
                        wave_texts.push(rendered);
                    }
                }
                _ => {}
            }
        }
        (plaque_rects, level_texts, wave_texts)
    };

    // 1. Frame 0: plaque at top center with initial Level 1 and Wave 1 / 5
    let (plaque_rects, level_texts, wave_texts) = read_plaque_texts(&game);
    assert_eq!(plaque_rects.len(), 1, "плашка волн должна быть ровно одна");
    assert_eq!(plaque_rects[0], [760.0, 20.0, 400.0, 140.0]);
    assert_eq!(level_texts.len(), 6);
    assert!(level_texts.iter().all(|t| t == "УРОВЕНЬ 1"));
    assert_eq!(wave_texts.len(), 6);
    assert!(wave_texts.iter().all(|t| t == "ВОЛНА 1 / 5"));

    // 2. Wave 1 spawns exactly 8 wolves and advances to Wave 2 after they are cleared
    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);
    let mut wave1_wolf_ids = BTreeSet::new();
    let mut reached_wave2 = false;
    for step in 0..3600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на шаге {step}: {}", error.message);
        }
        let wave = game.world.number_like(hut_id, p_wave).unwrap().round() as i64;
        let level = game.world.number_like(hut_id, p_level).unwrap().round() as i64;
        let total = game
            .world
            .number_like(hut_id, p_waves_total)
            .unwrap()
            .round() as i64;
        assert_eq!(level, 1);
        assert_eq!(total, 5);
        assert!((1..=5).contains(&wave), "волна вышла за пределы: {wave}");

        if wave == 1 {
            for id in game.world.ids() {
                if game.world.flag(id, p_wolf)
                    && let Some(wid) = game.world.number_like(id, p_wolf_id)
                {
                    wave1_wolf_ids.insert(wid.round() as i64);
                }
            }
        } else if wave == 2 {
            reached_wave2 = true;
            let (_, lv, wv) = read_plaque_texts(&game);
            assert!(lv.iter().all(|t| t == "УРОВЕНЬ 1"));
            assert!(wv.iter().all(|t| t == "ВОЛНА 2 / 5"));
            break;
        }
    }
    assert_eq!(
        wave1_wolf_ids.len(),
        8,
        "в первой волне должно выйти ровно 8 волков, вышло {}",
        wave1_wolf_ids.len()
    );
    assert!(reached_wave2, "игра не перешла на вторую волну");
    game.world.set_number(hut_id, p_max_hp, 100.0);

    // 3. Clearing final wave (Wave 5) shows victory screen (cleared_level=1, level=2), then clicking Next advances to Level 2, Wave 1, restores HP, clears old corpses
    let p_run_over = prop(&game, "run_over");
    let p_run_won = prop(&game, "run_won");
    let p_cleared_level = prop(&game, "cleared_level");
    let live_ids: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    for id in live_ids {
        game.world.set_number(id, p_hp, 0.0);
    }
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.0);
    game.world.set_number(hut_id, p_hp, 45.0);

    let mut reached_victory = false;
    for step in 0..240 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!(
                "ошибка Lua при переходе уровня на шаге {step}: {}",
                error.message
            );
        }
        if game.world.flag(hut_id, p_run_won) {
            reached_victory = true;
            assert!(game.world.flag(hut_id, p_run_over));
            assert_eq!(game.world.number_like(hut_id, p_cleared_level), Some(1.0));
            assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));
            break;
        }
    }
    assert!(
        reached_victory,
        "после зачистки последней волны должен открыться экран победы"
    );
    game.run_screen_function("restart_run", None, "test");
    if let Some(error) = game.code_error() {
        panic!("ошибка Lua в restart_run после победы: {}", error.message);
    }
    assert!(!game.world.flag(hut_id, p_run_over));
    assert!(!game.world.flag(hut_id, p_run_won));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));
    assert_eq!(
        game.world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf_corpse))
            .count(),
        0,
        "трупы с первого уровня должны очиститься при старте второго"
    );
    let (_, lv, wv) = read_plaque_texts(&game);
    assert!(lv.iter().all(|t| t == "УРОВЕНЬ 2"));
    assert!(wv.iter().all(|t| t == "ВОЛНА 1 / 5"));

    // 4. Hut destruction on Level 2 Wave 3 plays collapse + ruins hold, shows defeat overlay, then clicking Retry resets to Level 2 Wave 1 with full HP and clean field
    game.world.set_number(hut_id, p_wave, 3.0);
    game.world.set_number(hut_id, p_hp, 0.0);
    for _ in 0..230 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua при сбросе уровня: {}", error.message);
        }
    }
    assert!(
        game.world.flag(hut_id, p_run_over),
        "после обрушения и паузы на развалинах должен появиться экран поражения"
    );
    game.run_screen_function("restart_run", None, "test");
    if let Some(error) = game.code_error() {
        panic!("ошибка Lua в restart_run: {}", error.message);
    }
    assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));
    assert_eq!(game.world.number_like(hut_id, p_wave_remaining), Some(15.0));
    assert_eq!(
        game.world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .count(),
        0,
        "живые волки должны очиститься при перезапуске уровня"
    );
    let (_, lv, wv) = read_plaque_texts(&game);
    assert!(lv.iter().all(|t| t == "УРОВЕНЬ 2"));
    assert!(wv.iter().all(|t| t == "ВОЛНА 1 / 5"));
}

#[test]
fn coins_awarded_per_killed_wolf_and_displayed_on_plaque_across_levels_and_resets() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_coins = prop(&game, "coins");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_wave_remaining = prop(&game, "wave_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_wolf = prop(&game, "wolf");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");

    let game_screen_id = screen_id_by_name(&screens, "game");
    let screen_state = ScreenState::new(game_screen_id);
    let game_screen = &screens.screens[game_screen_id];

    struct CoinUi {
        plaques: Vec<[f32; 4]>,
        labels: Vec<([f32; 4], String)>,
    }

    let read_coin_ui = |game: &Game| -> CoinUi {
        let parts = screen_layout(
            game_screen,
            game_screen_id,
            &game.world,
            &screen_state,
            [1920.0, 1080.0],
        );
        let mut plaques = Vec::new();
        let mut labels = Vec::new();
        for part in parts {
            let Part::Element(placed) = part else {
                continue;
            };
            match placed.element {
                Element::Panel { fill, .. } => {
                    if let PanelFill::Fixed(Fill::Image { image, .. }) = fill
                        && image_names[*image] == "coin_plaque"
                    {
                        plaques.push(placed.rect);
                    }
                }
                Element::Label { text, .. } => {
                    let rendered =
                        format_text_for(text, &game.world, &game.properties, placed.object);
                    if !rendered.starts_with("УРОВЕНЬ ") && !rendered.starts_with("ВОЛНА ")
                    {
                        labels.push((placed.rect, rendered));
                    }
                }
                _ => {}
            }
        }
        CoinUi { plaques, labels }
    };

    let ui = read_coin_ui(&game);
    assert_eq!(ui.plaques, vec![[1398.0, 53.0, 240.0, 96.0]]);
    assert_eq!(ui.labels.len(), 6);
    assert!(ui.labels.iter().all(|(_, t)| t == "0"));
    for (rect, _) in &ui.labels {
        assert!(
            rect[0] >= 1473.0 && rect[0] + rect[2] <= 1628.0,
            "подпись монет вышла за правую часть плашки: {rect:?}"
        );
    }

    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);
    let mut reached_wave2 = false;
    for step in 0..3600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на шаге {step}: {}", error.message);
        }
        let wave = game.world.number_like(hut_id, p_wave).unwrap().round() as i64;
        if wave == 2 {
            reached_wave2 = true;
            break;
        }
    }
    assert!(reached_wave2, "не дошли до второй волны");
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(40.0),
        "за 8 волков 1 уровня должно начислиться ровно 40 монет"
    );
    let ui = read_coin_ui(&game);
    assert!(ui.labels.iter().all(|(_, t)| t == "40"));

    // Переход на 2 уровень и убийство одного волка 2 уровня (+7 монет)
    let live_ids: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    let coins_before_clear = game.world.number_like(hut_id, p_coins).unwrap();
    for id in &live_ids {
        game.world.set_number(*id, p_hp, 0.0);
    }
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.0);

    let mut reached_level2 = false;
    for _ in 0..240 {
        game.step(StepInput::empty());
        if game.world.number_like(hut_id, p_level).unwrap().round() as i64 == 2 {
            reached_level2 = true;
            break;
        }
    }
    assert!(reached_level2, "не перешли на 2 уровень");
    game.run_screen_function("restart_run", None, "test");
    if let Some(error) = game.code_error() {
        panic!("ошибка Lua при старте 2-го уровня: {}", error.message);
    }
    let expected_at_level2 = coins_before_clear + (live_ids.len() as f64) * 5.0 + 420.0;
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(expected_at_level2)
    );

    let mut level2_wolf = None;
    for _ in 0..120 {
        game.step(StepInput::empty());
        if let Some(id) = game.world.ids().find(|&id| game.world.flag(id, p_wolf)) {
            level2_wolf = Some(id);
            break;
        }
    }
    let w2 = level2_wolf.expect("на 2 уровне не появился волк");
    game.world.set_number(w2, p_hp, 0.0);
    game.step(StepInput::empty());
    let expected_after_w2 = expected_at_level2 + 7.0;
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(expected_after_w2),
        "волк 2 уровня должен давать 7 монет"
    );
    let expected_str = format!("{}", expected_after_w2 as i64);
    let ui = read_coin_ui(&game);
    assert!(ui.labels.iter().all(|(_, t)| t == &expected_str));

    // Разрушение хижины при живом волке не сжигает монеты и не начисляет за убранных волков
    let mut spawned_live = false;
    for _ in 0..200 {
        game.step(StepInput::empty());
        if game.world.ids().any(|id| game.world.flag(id, p_wolf)) {
            spawned_live = true;
            break;
        }
    }
    assert!(
        spawned_live,
        "на 2 уровне не дождались живого волка перед сбросом"
    );
    let coins_before_loss = game.world.number_like(hut_id, p_coins).unwrap();
    game.world.set_number(hut_id, p_hp, 0.0);
    for _ in 0..230 {
        game.step(StepInput::empty());
    }
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(coins_before_loss),
        "при разрушении хижины накопленные монеты должны сохраняться без лишних начислений"
    );
}

#[test]
fn pause_button_and_escape_freeze_simulation_and_toggle_icon() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_paused = prop(&game, "paused");
    let p_wolf = prop(&game, "wolf");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");

    let viewport = [1920.0_f32, 1080.0_f32];
    let mut screen_state = ScreenState::new(screen_id_by_name(&screens, "game"));
    let mut runner = Runner::new();
    let mut mouse = MouseState::default();
    let mut queue = UiQueue::new();

    let visible_buttons = |game: &Game, state: &ScreenState| -> Vec<(String, [f32; 4])> {
        let screen_id = state.active();
        let parts = screen_layout(
            &screens.screens[screen_id],
            screen_id,
            &game.world,
            state,
            viewport,
        );
        let mut buttons = Vec::new();
        for part in parts {
            let Part::Element(placed) = part else {
                continue;
            };
            if let Element::Button { fill, .. } = placed.element
                && let Fill::Image { image, .. } = fill
            {
                buttons.push((image_names[*image].clone(), placed.rect));
            }
        }
        buttons
    };

    let click_at = |x: f32,
                    y: f32,
                    queue: &mut UiQueue,
                    mouse: &mut MouseState,
                    game: &mut Game,
                    state: &mut ScreenState| {
        queue.push_mouse_move(x, y);
        queue.push_mouse_down();
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
        queue.push_mouse_up();
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
    };

    let press_escape =
        |queue: &mut UiQueue, mouse: &mut MouseState, game: &mut Game, state: &mut ScreenState| {
            queue.push_key_down("Escape");
            queue.push_key_up("Escape");
            screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
        };

    let btns = visible_buttons(&game, &screen_state);
    assert_eq!(btns.len(), 3);
    let pause_btn = btns
        .iter()
        .find(|(name, _)| name == "pause_btn")
        .expect("кнопка паузы не найдена");
    assert_eq!(pause_btn.1, [1658.0, 47.0, 108.0, 108.0]);
    assert!(
        btns.iter().any(|(name, _)| name == "settings_btn"),
        "кнопка настроек не найдена: {btns:?}"
    );
    assert!(
        btns.iter().any(|(name, _)| name == "cauldron_btn"),
        "кнопка котла не найдена: {btns:?}"
    );
    assert!(!game.world.flag(hut_id, p_paused));
    assert!(!game.time_is_stopped());

    // Прогоняем секунду боя — появляются волки и шаги идут
    for _ in 0..60 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
    }
    assert!(game.step_count() >= 59);
    let wolf_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wolf))
        .expect("за секунду должен выйти волк");
    let wolf_pos_before = game.world.vec2(wolf_id, property::POSITION).unwrap();
    let step_before_pause = game.step_count();

    // 2. Щелчок по кнопке паузы останавливает время и меняет значок на треугольник
    let cx = pause_btn.1[0] + pause_btn.1[2] / 2.0;
    let cy = pause_btn.1[1] + pause_btn.1[3] / 2.0;
    click_at(cx, cy, &mut queue, &mut mouse, &mut game, &mut screen_state);

    assert!(game.world.flag(hut_id, p_paused));
    assert!(game.time_is_stopped());
    assert_eq!(game.time_scale(), 0.0);
    let btns = visible_buttons(&game, &screen_state);
    assert!(btns.iter().any(|(name, _)| name == "play_btn"));
    assert!(!btns.iter().any(|(name, _)| name == "pause_btn"));

    // 3. Три секунды реального времени на паузе не двигают мир
    for _ in 0..180 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
    }
    assert_eq!(game.step_count(), step_before_pause);
    assert_eq!(
        game.world.vec2(wolf_id, property::POSITION).unwrap(),
        wolf_pos_before
    );

    // 4. Повторный щелчок снимает паузу без рывка-навёрстывания
    click_at(cx, cy, &mut queue, &mut mouse, &mut game, &mut screen_state);
    assert!(!game.world.flag(hut_id, p_paused));
    assert!(!game.time_is_stopped());
    assert_eq!(game.time_scale(), 1.0);
    let btns = visible_buttons(&game, &screen_state);
    assert!(btns.iter().any(|(name, _)| name == "pause_btn"));
    assert!(!btns.iter().any(|(name, _)| name == "play_btn"));

    runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
    assert_eq!(
        game.step_count(),
        step_before_pause + 1,
        "после паузы игра должна сделать ровно 1 шаг, без скачка"
    );
    assert_ne!(
        game.world.vec2(wolf_id, property::POSITION).unwrap(),
        wolf_pos_before
    );

    // 5. Клавиша Escape работает так же: ставит на паузу и снимает с паузы
    press_escape(&mut queue, &mut mouse, &mut game, &mut screen_state);
    assert!(game.world.flag(hut_id, p_paused));
    assert!(game.time_is_stopped());
    assert!(
        visible_buttons(&game, &screen_state)
            .iter()
            .any(|(name, _)| name == "play_btn")
    );

    press_escape(&mut queue, &mut mouse, &mut game, &mut screen_state);
    assert!(!game.world.flag(hut_id, p_paused));
    assert!(!game.time_is_stopped());
    assert!(
        visible_buttons(&game, &screen_state)
            .iter()
            .any(|(name, _)| name == "pause_btn")
    );
}

#[test]
fn slingshot_stretch_shoot_and_wolf_hit_sounds_trigger_in_order_and_respect_edge_cases() {
    let (mut game, screens, warnings, _image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let idx = |name: &str| {
        sound_names
            .iter()
            .position(|s| s == name)
            .unwrap_or_else(|| panic!("звук {name} не объявлен: {sound_names:?}"))
    };
    let s_stretch = idx("slingshot_stretch");
    let s_shoot = idx("slingshot_shoot");
    let s_hit = idx("wolf_hit");
    let s_hut_hit = idx("hut_hit");

    let p_pig = prop(&game, "pig");
    let p_pig_stance = prop(&game, "pig_stance");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_stone = prop(&game, "stone");
    let p_target_wolf_id = prop(&game, "target_wolf_id");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_hut = prop(&game, "hut");
    let p_paused = prop(&game, "paused");

    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок не найден");
    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);

    let mut seen_stones = BTreeSet::new();
    let mut prev_wolf_hp = std::collections::BTreeMap::<i64, f64>::new();
    let mut prev_hut_hp = game.world.number_like(hut_id, p_hp).unwrap();
    let mut stretch_steps = Vec::new();
    let mut shoot_steps = Vec::new();
    let mut hit_steps = Vec::new();
    let mut hut_hit_steps = Vec::new();
    let mut saw_lethal_hit = false;

    for step in 0..2400 {
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на шаге {step}: {}", error.message);
        }

        let stretch = game.sound_window().mark(s_stretch);
        let shoot = game.sound_window().mark(s_shoot);
        let hit = game.sound_window().mark(s_hit);
        let hut_hit = game.sound_window().mark(s_hut_hit);

        let pig_frame = game
            .world
            .number_like(pig_id, p_anim_frame)
            .unwrap()
            .round() as i64;

        let mut new_stones = 0usize;
        for id in game.world.ids() {
            if game.world.flag(id, p_stone) {
                let key = (id, game.world.generation(id));
                if seen_stones.insert(key) {
                    new_stones += 1;
                }
            }
        }

        let mut cur_wolf_hp = std::collections::BTreeMap::<i64, f64>::new();
        for id in game.world.ids() {
            if game.world.flag(id, p_wolf)
                && let (Some(wid), Some(hp)) = (
                    game.world.number_like(id, p_wolf_id),
                    game.world.number_like(id, p_hp),
                )
            {
                cur_wolf_hp.insert(wid.round() as i64, hp);
            }
        }

        let mut wolf_took_damage = false;
        let mut wolf_killed = false;
        for (&wid, &old_hp) in &prev_wolf_hp {
            match cur_wolf_hp.get(&wid) {
                Some(&new_hp) if new_hp < old_hp => wolf_took_damage = true,
                None if old_hp > 0.0 => {
                    wolf_took_damage = true;
                    wolf_killed = true;
                }
                _ => {}
            }
        }
        prev_wolf_hp = cur_wolf_hp;

        let pig_down = game.world.text(pig_id, p_pig_stance) == Some("down");
        let expected_stretch_frame = if pig_down { 8 } else { 7 };
        let expected_release_frame = if pig_down { 20 } else { 15 };

        if stretch {
            assert_eq!(
                pig_frame, expected_stretch_frame,
                "натяжение рогатки сработало не на ожидаемом кадре (шаг {step}, кадр {pig_frame}, down={pig_down})"
            );
            stretch_steps.push(step);
        }

        assert_eq!(
            shoot,
            new_stones > 0,
            "звук выстрела ({shoot}) разошёлся с выпуском камня ({new_stones}) на шаге {step}"
        );
        if shoot {
            assert_eq!(
                pig_frame, expected_release_frame,
                "выстрел рогатки сработал не на ожидаемом кадре (шаг {step}, кадр {pig_frame}, down={pig_down})"
            );
            shoot_steps.push(step);
        }

        assert_eq!(
            hit, wolf_took_damage,
            "звук попадания ({hit}) разошёлся с уроном по волку ({wolf_took_damage}) на шаге {step}"
        );
        if hit {
            hit_steps.push(step);
            if wolf_killed {
                saw_lethal_hit = true;
            }
        }

        let cur_hut_hp = game.world.number_like(hut_id, p_hp).unwrap();
        let hut_took_damage = cur_hut_hp < prev_hut_hp;
        prev_hut_hp = cur_hut_hp;
        assert_eq!(
            hut_hit, hut_took_damage,
            "звук удара по дому ({hut_hit}) разошёлся с уроном хижине ({hut_took_damage}) на шаге {step}"
        );
        if hut_hit {
            hut_hit_steps.push(step);
        }
    }

    assert!(
        stretch_steps.len() >= 6,
        "слишком мало натяжений: {}",
        stretch_steps.len()
    );
    assert!(
        shoot_steps.len() >= 6,
        "слишком мало выстрелов: {}",
        shoot_steps.len()
    );
    assert!(
        hit_steps.len() >= 6,
        "слишком мало попаданий: {}",
        hit_steps.len()
    );
    assert!(
        hut_hit_steps.len() >= 3,
        "слишком мало звуков удара по хижине: {}",
        hut_hit_steps.len()
    );
    assert!(
        saw_lethal_hit,
        "звук попадания не сработал при добивающем ударе по волку"
    );

    // Порядок и интервалы первого цикла: натяжение -> (~0.38 с) -> выстрел -> (>=0.20 с) -> удар
    let stretch_to_shoot = shoot_steps[0] - stretch_steps[0];
    assert!(
        (20..=26).contains(&stretch_to_shoot),
        "интервал между натяжением и выстрелом вне ожидания: {stretch_to_shoot} шагов"
    );
    let shoot_to_hit = hit_steps[0] - shoot_steps[0];
    assert!(
        shoot_to_hit >= 12,
        "попадание случилось слишком рано после выстрела: {shoot_to_hit} шагов"
    );

    // Отрицательный случай 1: если целевой волк погиб до прилёта камня, звук попадания не звучит
    let mut stone_and_target = None;
    for _ in 0..300 {
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        let stones: Vec<_> = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_stone))
            .collect();
        if stones.len() == 1 {
            let stone_id = stones[0];
            let wid = game
                .world
                .number_like(stone_id, p_target_wolf_id)
                .unwrap()
                .round() as i64;
            if let Some(wolf_obj) = game.world.ids().find(|&id| {
                game.world.flag(id, p_wolf)
                    && game
                        .world
                        .number_like(id, p_wolf_id)
                        .is_some_and(|v| v.round() as i64 == wid)
            }) {
                stone_and_target = Some((stone_id, wolf_obj));
                break;
            }
        }
    }
    let (stone_id, wolf_obj) = stone_and_target.expect("не поймали одиночный камень в полёте");
    // Убиваем цель заранее и ждём, пока этот камень долетит и исчезнет
    game.world.set_number(wolf_obj, p_hp, 0.0);
    let mut stone_expired = false;
    for _ in 0..120 {
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        let still_there = game
            .world
            .ids()
            .any(|id| id == stone_id && game.world.flag(id, p_stone));
        if !still_there {
            stone_expired = true;
            assert!(
                !game.sound_window().mark(s_hit),
                "звук попадания сработал по уже мёртвому волку"
            );
            break;
        }
    }
    assert!(stone_expired, "камень не завершил полёт");

    // Отрицательный случай 2: на паузе ни один из звуков не срабатывает
    let s_boil = sound_names
        .iter()
        .position(|s| s == "cauldron_boil")
        .expect("звук cauldron_boil не объявлен");
    let s_pour = sound_names
        .iter()
        .position(|s| s == "cauldron_pour")
        .expect("звук cauldron_pour не объявлен");
    let mut runner = Runner::new();
    let screen_state = ScreenState::new(screen_id_by_name(&screens, "game"));
    game.world.set_number(hut_id, property::TIME_SCALE, 0.0);
    game.world.set_flag(hut_id, p_paused, true);
    for _ in 0..180 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
        assert!(!game.sound_window().mark(s_stretch), "натяжение на паузе");
        assert!(!game.sound_window().mark(s_shoot), "выстрел на паузе");
        assert!(!game.sound_window().mark(s_hit), "попадание на паузе");
        assert!(
            !game.sound_window().mark(s_hut_hit),
            "удар по дому на паузе"
        );
        assert!(!game.sound_window().mark(s_boil), "кипение котла на паузе");
        assert!(
            !game.sound_window().mark(s_pour),
            "выливание котла на паузе"
        );
    }
}

#[test]
fn cauldron_boiling_steam_button_pour_damage_crowd_bonus_and_cooldown() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let s_pour = sound_names
        .iter()
        .position(|s| s == "cauldron_pour")
        .expect("звук cauldron_pour не объявлен");

    let p_hut = prop(&game, "hut");
    let p_coins = prop(&game, "coins");
    let p_paused = prop(&game, "paused");
    let p_cauldron = prop(&game, "cauldron");
    let p_ready = prop(&game, "cauldron_ready");
    let p_pouring = prop(&game, "cauldron_pouring");
    let p_cooling = prop(&game, "cauldron_cooling");
    let p_cd_sec = prop(&game, "cauldron_cd_sec");
    let p_steam = prop(&game, "steam_puff");
    let p_drop = prop(&game, "water_drop");
    let p_popup = prop(&game, "bonus_popup");
    let p_bonus_coins = prop(&game, "bonus_coins");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_dying = prop(&game, "wolf_dying");
    let p_hp = prop(&game, "hp");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");

    let viewport = [1920.0_f32, 1080.0];
    let mut runner = Runner::new();
    let mut screen_state = ScreenState::new(screen_id_by_name(&screens, "game"));
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();

    let press_key = |key: &str,
                     queue: &mut UiQueue,
                     mouse: &mut MouseState,
                     runner: &mut Runner,
                     game: &mut Game,
                     state: &mut ScreenState| {
        queue.push_key_down(key);
        queue.push_key_up(key);
        screens::engine_call(
            queue,
            mouse,
            runner,
            game,
            &screens,
            state,
            viewport,
            1.0 / 60.0,
        );
    };

    let cauldron_btn_rect = |game: &Game, state: &ScreenState| -> Option<[f32; 4]> {
        let screen_id = state.active();
        let parts = screen_layout(
            &screens.screens[screen_id],
            screen_id,
            &game.world,
            state,
            viewport,
        );
        for part in parts {
            let Part::Element(placed) = part else {
                continue;
            };
            if let Element::Button { fill, .. } = placed.element
                && let Fill::Image { image, .. } = fill
                && image_names[*image] == "cauldron_btn"
            {
                return Some(placed.rect);
            }
        }
        None
    };

    // 1. На старте котёл полон кипятком, видна кнопка и за секунду поднимается живой пар
    assert!(game.world.flag(cauldron_id, p_ready));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boiling")
    );
    let btn_rect = cauldron_btn_rect(&game, &screen_state).expect("кнопка котла должна быть видна");
    assert_eq!(btn_rect, [1690.0, 848.0, 186.0, 186.0]);

    let mut saw_idle_steam = false;
    for _ in 0..60 {
        game.step(StepInput::empty());
        if game.world.ids().any(|id| game.world.flag(id, p_steam)) {
            saw_idle_steam = true;
        }
    }
    assert!(saw_idle_steam, "над кипящим чугунком не появился пар");

    // 2. Отрицательный случай: на паузе Space не запускает котёл
    press_key(
        "Escape",
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut screen_state,
    );
    assert!(game.world.flag(hut_id, p_paused));
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut screen_state,
    );
    assert!(
        game.world.flag(cauldron_id, p_ready),
        "котёл сработал на паузе"
    );
    assert!(
        !game.sound_window().mark(s_pour),
        "звук выливания сработал на паузе"
    );
    press_key(
        "Escape",
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut screen_state,
    );

    // 3. Собираем 3 живых волков и ставим их прямо под котлом у стены, чтобы проверить удар и бонус за толпу
    for _ in 0..420 {
        game.step(StepInput::empty());
        let live_count = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .count();
        if live_count >= 3 {
            break;
        }
    }
    let live_wolves: Vec<_> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .take(3)
        .collect();
    assert_eq!(
        live_wolves.len(),
        3,
        "не собралось 3 живых волка для проверки толпы"
    );
    for (idx, &wid) in live_wolves.iter().enumerate() {
        game.world
            .set_vec2(wid, property::POSITION, [13.5 + idx as f64 * 1.1, 8.8]);
        game.world.set_number(wid, p_hp, 3.0);
    }
    // Убираем камни в полёте, чтобы они не смазали подсчёт монет от котла
    let p_stone = prop(&game, "stone");
    let stones: Vec<_> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_stone))
        .collect();
    for sid in stones {
        game.world.delete(sid);
    }

    let coins_before = game.world.number_like(hut_id, p_coins).unwrap();

    // Щёлкаем мышкой по круглой кнопке котла через реальный engine_call (как в браузере)
    let cx = btn_rect[0] + btn_rect[2] / 2.0;
    let cy = btn_rect[1] + btn_rect[3] / 2.0;
    queue.push_mouse_move(cx, cy);
    queue.push_mouse_down();
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut screen_state,
        viewport,
        1.0 / 60.0,
    );
    queue.push_mouse_up();
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut screen_state,
        viewport,
        1.0 / 60.0,
    );

    assert!(
        game.sound_window().mark(s_pour),
        "звук cauldron_pour не дошёл до sound_window после реального engine_call"
    );
    assert!(!game.world.flag(cauldron_id, p_ready));
    assert!(game.world.flag(cauldron_id, p_pouring));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_pour")
    );
    assert_eq!(
        game.world.number_like(cauldron_id, p_anim_frame),
        Some(0.0),
        "выливание должно начинаться с нулевого кадра"
    );
    assert!(
        cauldron_btn_rect(&game, &screen_state).is_none(),
        "во время выливания активная кнопка должна скрыться"
    );

    // Повторное нажатие Space во время выливания игнорируется (проверяем полным engine_call)
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut screen_state,
    );
    assert!(
        !game.sound_window().mark(s_pour),
        "повторный Space сработал при выливании"
    );

    let mut saw_drops = false;
    let mut saw_popup_coins = None;
    let mut pour_frames = BTreeSet::from([0i64]);
    let mut prev_pour_frame: Option<i64> = Some(0);
    let mut checked_mid_pour_repeat_space = false;
    let mut impact_step = None;
    for step_idx in 3..=195 {
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua при выливании: {}", error.message);
        }
        assert!(
            !game.sound_window().mark(s_pour),
            "звук cauldron_pour повторился на шаге {step_idx}"
        );
        if game.world.flag(cauldron_id, p_pouring) {
            assert_eq!(
                game.world
                    .image(cauldron_id, property::IMAGE)
                    .map(|i| image_names[i].as_str()),
                Some("cauldron_pour")
            );
            let f = game
                .world
                .number_like(cauldron_id, p_anim_frame)
                .unwrap()
                .round() as i64;
            assert!((0..42).contains(&f), "выход кадра выливания за 0..42: {f}");
            if let Some(prev) = prev_pour_frame {
                assert!(
                    f >= prev && f - prev <= 1,
                    "скачок кадра при выливании: {prev} -> {f}"
                );
            }
            if !checked_mid_pour_repeat_space && f >= 10 {
                press_key(
                    "Space",
                    &mut queue,
                    &mut mouse,
                    &mut runner,
                    &mut game,
                    &mut screen_state,
                );
                assert!(
                    !game.sound_window().mark(s_pour),
                    "повторный Space в середине выливания перезапустил звук"
                );
                let after_f = game
                    .world
                    .number_like(cauldron_id, p_anim_frame)
                    .unwrap()
                    .round() as i64;
                assert!(
                    (f..=f + 1).contains(&after_f),
                    "повторный Space в середине выливания сбил кадр: {f} -> {after_f}"
                );
                prev_pour_frame = Some(after_f);
                pour_frames.insert(f);
                pour_frames.insert(after_f);
                checked_mid_pour_repeat_space = true;
                continue;
            }
            prev_pour_frame = Some(f);
            pour_frames.insert(f);
        }
        if game.world.ids().any(|id| game.world.flag(id, p_drop)) {
            saw_drops = true;
            if impact_step.is_none() {
                impact_step = Some(step_idx);
            }
        }
        for id in game.world.ids() {
            if game.world.flag(id, p_popup) {
                saw_popup_coins = game.world.number_like(id, p_bonus_coins);
            }
        }
    }

    assert!(
        checked_mid_pour_repeat_space,
        "не проверили повторный Space в середине выливания"
    );
    assert!(
        impact_step.is_some_and(|s| (20..=26).contains(&s)),
        "удар кипятка произошёл не в момент касания струи (~23 тик / 0.37с): {impact_step:?}"
    );

    assert_eq!(
        pour_frames.len(),
        42,
        "анимация выливания не прошла все 42 кадра 0..=41: {}",
        pour_frames.len()
    );
    assert!(saw_drops, "при выливании не появились капли кипятка");
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_empty"),
        "после окончания выливания чугунок должен вернуться к пустому спрайту"
    );
    assert_eq!(
        game.world.number_like(cauldron_id, p_anim_frame),
        Some(0.0),
        "после выливания anim_frame чугунка должен сброситься в 0"
    );
    for &wid in &live_wolves {
        assert!(
            !game.world.flag(wid, p_wolf)
                && (game.world.flag(wid, p_wolf_dying)
                    || game.world.flag(wid, prop(&game, "wolf_corpse"))),
            "волк под котлом не был убит кипятком"
        );
    }
    let coins_after = game.world.number_like(hut_id, p_coins).unwrap();
    // 3 волка × 5 базовых = 15 + бонус за толпу 15 (×2) = +30 монет
    assert_eq!(
        coins_after - coins_before,
        30.0,
        "ожидали +30 монет за толпу из 3 волков (15 базовых + 15 бонуса)"
    );
    assert_eq!(
        saw_popup_coins,
        Some(15.0),
        "всплывающий бонус должен показать +15 монет"
    );

    // 4. Котёл ушёл на перезарядку (8 секунд), Space на перезарядке игнорируется
    assert!(game.world.flag(cauldron_id, p_cooling));
    assert!(game.world.number_like(cauldron_id, p_cd_sec).unwrap() >= 7.0);
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut screen_state,
    );
    assert!(
        game.world.flag(cauldron_id, p_cooling) && !game.world.flag(cauldron_id, p_pouring),
        "котёл сорвался с перезарядки по Space"
    );
    assert!(
        !game.sound_window().mark(s_pour),
        "котёл сработал на перезарядке"
    );

    // Прогоняем перезарядку (8 секунд = 480 шагов + небольшой запас)
    for _ in 0..500 {
        game.step(StepInput::empty());
    }
    assert!(
        game.world.flag(cauldron_id, p_ready),
        "котёл не перезарядился через 8 секунд"
    );
    assert!(!game.world.flag(cauldron_id, p_cooling));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boiling")
    );
    assert!(
        cauldron_btn_rect(&game, &screen_state).is_some(),
        "после перезарядки кнопка котла должна вернуться"
    );
}

#[test]
fn title_menu_and_settings_screens_work_end_to_end() {
    let (mut game, screens, warnings, image_names, _) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    assert_eq!(
        game.world.ids().count(),
        0,
        "до нажатия ИГРАТЬ мир должен быть пуст"
    );

    let menu_id = screen_id_by_name(&screens, "menu");
    let settings_id = screen_id_by_name(&screens, "settings");
    let game_id = screen_id_by_name(&screens, "game");
    assert_eq!(
        screens.start_screen, menu_id,
        "стартовый экран должен быть menu"
    );
    assert!(
        !screens.screens[menu_id].world_runs,
        "мир не должен идти в меню"
    );
    assert!(
        !screens.screens[settings_id].world_runs,
        "мир не должен идти в настройках"
    );

    let viewport = [1920.0_f32, 1080.0];
    let mut state = ScreenState::from_config(&screens);
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();

    let click_at = |x: f32,
                    y: f32,
                    queue: &mut UiQueue,
                    mouse: &mut MouseState,
                    game: &mut Game,
                    state: &mut ScreenState| {
        queue.push_mouse_move(x, y);
        queue.push_mouse_down();
        queue.push_mouse_up();
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
    };

    let find_image_rect =
        |img: &str, game: &Game, state: &ScreenState| -> Option<[f32; 4]> {
            let sid = state.active();
            let parts = screen_layout(&screens.screens[sid], sid, &game.world, state, viewport);
            parts.into_iter().find_map(|p| {
            let Part::Element(placed) = p else {
                return None;
            };
            let matched = match placed.element {
                Element::Panel {
                    fill: PanelFill::Fixed(Fill::Image { image, .. }),
                    ..
                } => image_names[*image] == img,
                Element::Button {
                    fill: Fill::Image { image, .. },
                    ..
                } => image_names[*image] == img,
                Element::Switch {
                    setting, on, off, ..
                } => {
                    let active_fill = if state.toggle_is_on(*setting) { on } else { off };
                    matches!(active_fill, Fill::Image { image, .. } if image_names[*image] == img)
                }
                Element::Slider { track, .. } => {
                    matches!(track, Some(Fill::Image { image, .. }) if image_names[*image] == img)
                }
                _ => false,
            };
            matched.then_some(placed.rect)
        })
        };

    assert!(find_image_rect("title_bg", &game, &state).is_some());
    assert!(find_image_rect("title_emblem", &game, &state).is_some());
    let play_rect =
        find_image_rect("menu_play_btn", &game, &state).expect("кнопка ИГРАТЬ не найдена");
    let sound_rect =
        find_image_rect("sound_on_btn", &game, &state).expect("кнопка звука не найдена");
    let settings_rect =
        find_image_rect("settings_btn", &game, &state).expect("кнопка настроек не найдена");

    // Переключение звука в меню: вкл -> выкл -> вкл
    assert!(state.sound_enabled());
    click_at(
        sound_rect[0] + sound_rect[2] * 0.5,
        sound_rect[1] + sound_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert!(
        !state.sound_enabled(),
        "клик по звуку должен выключить звук"
    );
    assert!(find_image_rect("sound_off_btn", &game, &state).is_some());
    click_at(
        sound_rect[0] + sound_rect[2] * 0.5,
        sound_rect[1] + sound_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert!(state.sound_enabled(), "повторный клик должен вернуть звук");
    assert!(find_image_rect("sound_on_btn", &game, &state).is_some());

    // Открытие настроек, изменение громкости и возврат кнопкой НАЗАД и клавишей Escape
    click_at(
        settings_rect[0] + settings_rect[2] * 0.5,
        settings_rect[1] + settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(
        state.active(),
        settings_id,
        "должен открыться экран настроек"
    );
    let slider_rects: Vec<[f32; 4]> = {
        let active = state.active();
        let parts = screen_layout(
            &screens.screens[active],
            active,
            &game.world,
            &state,
            viewport,
        );
        parts
            .into_iter()
            .filter_map(|p| {
                let Part::Element(placed) = p else {
                    return None;
                };
                if let Element::Slider {
                    track: Some(Fill::Image { image, .. }),
                    ..
                } = placed.element
                    && image_names[*image] == "settings_slider_back"
                {
                    Some(placed.rect)
                } else {
                    None
                }
            })
            .collect()
    };
    assert_eq!(
        slider_rects.len(),
        2,
        "в настройках должны быть два ползунка: Музыка и Звуки"
    );
    click_at(
        slider_rects[0][0] + slider_rects[0][2] * 0.5,
        slider_rects[0][1] + slider_rects[0][3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(
        state.volume(engine::core::settings::Volume::Music),
        50,
        "клик по середине ползунка музыки должен выставить громкость 50"
    );
    click_at(
        slider_rects[1][0] + slider_rects[1][2] * 0.5,
        slider_rects[1][1] + slider_rects[1][3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(
        state.volume(engine::core::settings::Volume::Sound),
        50,
        "клик по середине ползунка звуков должен выставить громкость 50"
    );
    let back_rect =
        find_image_rect("menu_back_btn", &game, &state).expect("кнопка НАЗАД не найдена");
    click_at(
        back_rect[0] + back_rect[2] * 0.5,
        back_rect[1] + back_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(
        state.active(),
        menu_id,
        "кнопка НАЗАД должна вернуть в меню"
    );

    // Возврат из настроек по Escape
    click_at(
        settings_rect[0] + settings_rect[2] * 0.5,
        settings_rect[1] + settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), settings_id);
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::process_ui_queue(
        &mut queue, &mut mouse, &mut game, &screens, &mut state, viewport,
    );
    assert_eq!(
        state.active(),
        menu_id,
        "Escape в настройках должен вернуть в меню"
    );

    // Клик по ИГРАТЬ запускает новую игру на экране game
    click_at(
        play_rect[0] + play_rect[2] * 0.5,
        play_rect[1] + play_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(
        state.active(),
        game_id,
        "клик по ИГРАТЬ должен открыть экран game"
    );
    assert!(state.is_live(&screens));
    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина должна появиться после начала игры");
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));

    // Запуск с клавиатуры (Enter) из свежего состояния меню
    let (mut game2, screens2, _, _, _) = load_three_pigs_raw();
    let mut state2 = ScreenState::from_config(&screens2);
    let mut queue2 = UiQueue::new();
    let mut mouse2 = MouseState::default();
    queue2.push_key_down("Enter");
    queue2.push_key_up("Enter");
    screens::process_ui_queue(
        &mut queue2,
        &mut mouse2,
        &mut game2,
        &screens2,
        &mut state2,
        viewport,
    );
    assert_eq!(
        state2.active(),
        game_id,
        "Enter в меню должен запустить игру"
    );
}

#[test]
fn cauldron_boil_and_steam_animations_track_state_pause_and_reset() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_paused = prop(&game, "paused");
    let p_cauldron = prop(&game, "cauldron");
    let p_boil = prop(&game, "cauldron_boil");
    let p_wisp = prop(&game, "cauldron_steam");
    let p_ready = prop(&game, "cauldron_ready");
    let p_pouring = prop(&game, "cauldron_pouring");
    let p_cooling = prop(&game, "cauldron_cooling");
    let p_cd = prop(&game, "cauldron_cd");
    let p_puff = prop(&game, "steam_puff");
    let p_anim_frame = prop(&game, "anim_frame");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");
    let boil_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_boil))
        .expect("кипение чугунка не найдено");
    let wisp_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wisp))
        .expect("струи пара чугунка не найдены");

    // 1. В состоянии готовности оба 24-кадровых цикла проходят строго 0..=23, а клубы пара 0..16
    let mut boil_frames = BTreeSet::new();
    let mut wisp_frames = BTreeSet::new();
    let mut puff_frames = BTreeSet::new();
    for _ in 0..150 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua в цикле кипения: {}", error.message);
        }
        assert_eq!(
            game.world.number_like(boil_id, property::OPACITY),
            Some(1.0)
        );
        assert!(
            game.world
                .number_like(wisp_id, property::OPACITY)
                .is_some_and(|op| op >= 0.85)
        );
        if let Some(bf) = game.world.number_like(boil_id, p_anim_frame) {
            let f = bf.round() as i64;
            assert!((0..24).contains(&f), "выход кадра кипения за 0..24: {f}");
            boil_frames.insert(f);
        }
        if let Some(sf) = game.world.number_like(wisp_id, p_anim_frame) {
            let f = sf.round() as i64;
            assert!((0..24).contains(&f), "выход кадра струй пара за 0..24: {f}");
            wisp_frames.insert(f);
        }
        let puffs: Vec<_> = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_puff))
            .collect();
        assert!(
            puffs.len() <= 24,
            "слишком много клубов пара: {}",
            puffs.len()
        );
        for pid in puffs {
            if let Some(pf) = game.world.number_like(pid, p_anim_frame) {
                let f = pf.round() as i64;
                assert!((0..16).contains(&f), "выход кадра клуба пара за 0..16: {f}");
                puff_frames.insert(f);
            }
        }
    }
    assert_eq!(
        boil_frames.len(),
        24,
        "кипение не обошло все 24 кадра: {boil_frames:?}"
    );
    assert_eq!(
        wisp_frames.len(),
        24,
        "струи пара не обошли все 24 кадра: {wisp_frames:?}"
    );
    assert!(
        puff_frames.len() >= 12,
        "клубы пара не проиграли свои кадры: {puff_frames:?}"
    );

    // 2. На паузе кадры кипения и струй пара замирают
    let mut runner = Runner::new();
    let mut screen_state = ScreenState::new(screen_id_by_name(&screens, "game"));
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();
    let viewport = [1920.0_f32, 1080.0];
    let press_key = |key: &str,
                     queue: &mut UiQueue,
                     mouse: &mut MouseState,
                     game: &mut Game,
                     state: &mut ScreenState| {
        queue.push_key_down(key);
        queue.push_key_up(key);
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
    };

    press_key(
        "Escape",
        &mut queue,
        &mut mouse,
        &mut game,
        &mut screen_state,
    );
    assert!(game.world.flag(hut_id, p_paused));
    let frozen_boil = game.world.number_like(boil_id, p_anim_frame);
    let frozen_wisp = game.world.number_like(wisp_id, p_anim_frame);
    for _ in 0..45 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
        assert_eq!(
            game.world.number_like(boil_id, p_anim_frame),
            frozen_boil,
            "кипение сдвинулось на паузе"
        );
        assert_eq!(
            game.world.number_like(wisp_id, p_anim_frame),
            frozen_wisp,
            "струи пара сдвинулись на паузе"
        );
    }
    press_key(
        "Escape",
        &mut queue,
        &mut mouse,
        &mut game,
        &mut screen_state,
    );
    assert!(!game.world.flag(hut_id, p_paused));

    // 3. При выливании кипение и струи скрыты на всех тиках выливания, на перезарядке вода
    //    плавно набирается от 0 до 47 кадра (вначале без струй пара), перед готовностью струи
    //    мягко прогреваются, а переход прогрев -> готовность идёт без скачка кадра
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut game,
        &mut screen_state,
    );
    assert_eq!(
        game.world.number_like(boil_id, property::OPACITY),
        Some(0.0),
        "кипение осталось видно при выливании"
    );
    assert_eq!(
        game.world.number_like(wisp_id, property::OPACITY),
        Some(0.0),
        "струи пара остались видны при выливании"
    );

    let mut saw_pouring_hidden = false;
    let mut checked_mid_pour_pause = false;
    let mut saw_early_cool_hidden = false;
    let mut saw_warmup_steam = false;
    let mut warmup_frames = BTreeSet::new();
    let mut fill_frames = BTreeSet::new();
    let mut prev_fill_frame: Option<i64> = None;
    let mut checked_mid_cooldown_pause = false;
    let mut prev_wisp_frame = game
        .world
        .number_like(wisp_id, p_anim_frame)
        .unwrap()
        .round() as i64;
    let mut was_cooling = false;
    let mut checked_warmup_to_ready = false;

    for _ in 0..700 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua во время перезарядки котла: {}", error.message);
        }
        let boil_op = game
            .world
            .number_like(boil_id, property::OPACITY)
            .unwrap_or(-1.0);
        let boil_img = game
            .world
            .image(boil_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let wisp_op = game
            .world
            .number_like(wisp_id, property::OPACITY)
            .unwrap_or(-1.0);
        let curr_wisp_frame = game
            .world
            .number_like(wisp_id, p_anim_frame)
            .unwrap()
            .round() as i64;

        if game.world.flag(cauldron_id, p_pouring) {
            assert_eq!(boil_op, 0.0, "кипение проявилось во время выливания");
            assert_eq!(wisp_op, 0.0, "струи пара проявились во время выливания");
            let pour_frame = game.world.number_like(cauldron_id, p_anim_frame);
            if !checked_mid_pour_pause && pour_frame.is_some_and(|f| f >= 8.0) {
                press_key(
                    "Escape",
                    &mut queue,
                    &mut mouse,
                    &mut game,
                    &mut screen_state,
                );
                assert!(game.world.flag(hut_id, p_paused));
                for _ in 0..30 {
                    runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
                    assert_eq!(
                        game.world.number_like(cauldron_id, p_anim_frame),
                        pour_frame,
                        "анимация выливания котла не замерла на паузе"
                    );
                }
                press_key(
                    "Escape",
                    &mut queue,
                    &mut mouse,
                    &mut game,
                    &mut screen_state,
                );
                assert!(!game.world.flag(hut_id, p_paused));
                checked_mid_pour_pause = true;
            }
            saw_pouring_hidden = true;
        } else if game.world.flag(cauldron_id, p_cooling) {
            let cd = game.world.number_like(cauldron_id, p_cd).unwrap_or(0.0);
            let fill_frame = game
                .world
                .number_like(boil_id, p_anim_frame)
                .unwrap()
                .round() as i64;
            assert_eq!(
                boil_img,
                Some("cauldron_fill"),
                "во время перезарядки должен показываться набор воды (cd={cd:.2})"
            );
            assert_eq!(
                boil_op, 1.0,
                "набор воды должен быть виден во время перезарядки (cd={cd:.2})"
            );
            assert!(
                (0..48).contains(&fill_frame),
                "выход кадра набора воды за 0..48: {fill_frame}"
            );
            if let Some(prev) = prev_fill_frame {
                assert!(
                    fill_frame >= prev && fill_frame - prev <= 1,
                    "уровень воды дёрнулся при наборе: {prev} -> {fill_frame} (cd={cd:.2})"
                );
            }
            prev_fill_frame = Some(fill_frame);
            fill_frames.insert(fill_frame);

            if !checked_mid_cooldown_pause && cd < 4.5 && cd > 3.5 {
                press_key(
                    "Escape",
                    &mut queue,
                    &mut mouse,
                    &mut game,
                    &mut screen_state,
                );
                assert!(game.world.flag(hut_id, p_paused));
                for _ in 0..30 {
                    runner.advance_or_reset(&mut game, 1.0 / 60.0, screen_state.is_live(&screens));
                    assert_eq!(
                        game.world.number_like(boil_id, p_anim_frame),
                        Some(fill_frame as f64),
                        "набор воды не замер на паузе"
                    );
                }
                press_key(
                    "Escape",
                    &mut queue,
                    &mut mouse,
                    &mut game,
                    &mut screen_state,
                );
                assert!(!game.world.flag(hut_id, p_paused));
                checked_mid_cooldown_pause = true;
            }

            if cd > 2.5 {
                assert_eq!(
                    wisp_op, 0.0,
                    "струи пара появились слишком рано (cd={cd:.2})"
                );
                saw_early_cool_hidden = true;
            } else if cd > 0.2 && cd < 1.8 {
                if wisp_op > 0.05 && wisp_op < 0.75 {
                    saw_warmup_steam = true;
                }
                warmup_frames.insert(curr_wisp_frame);
            }
            was_cooling = true;
        } else if was_cooling && !checked_warmup_to_ready {
            assert_eq!(
                boil_img,
                Some("cauldron_boil"),
                "по готовности котёл должен переключиться с набора воды обратно на кипение"
            );
            let delta = (curr_wisp_frame - prev_wisp_frame).rem_euclid(24);
            assert!(
                delta <= 1,
                "скачок кадра струй пара на переходе прогрев -> готовность: {prev_wisp_frame} -> {curr_wisp_frame}"
            );
            checked_warmup_to_ready = true;
        }
        prev_wisp_frame = curr_wisp_frame;
    }
    assert!(saw_pouring_hidden, "не проверили тики выливания");
    assert!(
        checked_mid_pour_pause,
        "не проверили паузу посреди анимации выливания"
    );
    assert_eq!(
        fill_frames.len(),
        48,
        "набор воды не прошёл все 48 кадров 0..=47: {}",
        fill_frames.len()
    );
    assert!(
        checked_mid_cooldown_pause,
        "не проверили паузу посреди набора воды"
    );
    assert!(
        saw_early_cool_hidden,
        "не проверили отсутствие струй пара в начале перезарядки"
    );
    assert!(
        saw_warmup_steam,
        "струи пара не проявились при прогреве перед готовностью"
    );
    assert!(
        warmup_frames.len() >= 6,
        "струи пара не двигались во время прогрева: {warmup_frames:?}"
    );
    assert!(
        checked_warmup_to_ready,
        "не проверили плавность перехода прогрев -> готовность"
    );
    assert!(game.world.flag(cauldron_id, p_ready));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boiling")
    );
    assert_eq!(
        game.world
            .image(boil_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boil")
    );
    assert_eq!(
        game.world.number_like(boil_id, property::OPACITY),
        Some(1.0)
    );
    assert!(
        game.world
            .number_like(wisp_id, property::OPACITY)
            .is_some_and(|op| op >= 0.85)
    );

    // 4. Сброс после разрушения дома посреди выливания чисто возвращает кипение/пар и удаляет клубы
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut game,
        &mut screen_state,
    );
    for _ in 0..35 {
        game.step(StepInput::empty());
    }
    assert!(game.world.flag(cauldron_id, p_pouring));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_pour")
    );
    assert!(
        game.world
            .number_like(cauldron_id, p_anim_frame)
            .is_some_and(|f| f >= 5.0),
        "перед сбросом посреди выливания кадр котла должен пройти момент удара"
    );
    assert!(
        game.world.ids().any(|id| game.world.flag(id, p_puff)),
        "перед сбросом должны существовать клубы пара от удара кипятка"
    );
    let p_hut_collapsing = prop(&game, "hut_collapsing");
    let p_run_over = prop(&game, "run_over");
    game.world.set_number(hut_id, p_hp, 0.0);
    game.step(StepInput::empty());
    assert!(
        game.world.flag(hut_id, p_hut_collapsing),
        "обнуление прочности посреди выливания должно запустить обрушение"
    );
    assert!(!game.world.flag(cauldron_id, p_pouring));
    assert_eq!(
        game.world.number_like(cauldron_id, property::OPACITY),
        Some(0.0)
    );
    let mut reached_defeat = false;
    for _ in 0..240 {
        game.step(StepInput::empty());
        if game.world.flag(hut_id, p_run_over) {
            reached_defeat = true;
            break;
        }
    }
    assert!(
        reached_defeat,
        "после обрушения посреди выливания не открылся экран поражения"
    );
    game.run_screen_function("restart_run", None, "test");
    assert!(
        !game.world.flag(hut_id, p_hut_collapsing),
        "сброс дома посреди выливания не завершился после кнопки повтора"
    );
    assert!(
        game.world.flag(cauldron_id, p_ready),
        "сброс дома посреди выливания не вернул готовность котла"
    );
    assert!(!game.world.flag(cauldron_id, p_pouring));
    assert!(!game.world.flag(cauldron_id, p_cooling));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boiling"),
        "сброс дома посреди выливания не вернул кипящую базу чугунка"
    );
    assert_eq!(
        game.world.number_like(cauldron_id, p_anim_frame),
        Some(0.0),
        "сброс дома посреди выливания не обнулил anim_frame чугунка"
    );
    assert_eq!(
        game.world
            .image(boil_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boil"),
        "сброс дома посреди выливания не вернул слой кипения"
    );
    assert_eq!(
        game.world.number_like(boil_id, property::OPACITY),
        Some(1.0),
        "сброс дома посреди выливания не вернул видимость кипения"
    );
    assert_eq!(
        game.world.number_like(boil_id, p_anim_frame),
        Some(0.0),
        "сброс дома посреди выливания не обнулил кадр кипения"
    );
    assert!(
        game.world
            .number_like(wisp_id, property::OPACITY)
            .is_some_and(|op| op >= 0.85),
        "сброс дома посреди выливания не вернул видимость струй пара"
    );
    assert_eq!(
        game.world.number_like(wisp_id, p_anim_frame),
        Some(0.0),
        "сброс дома посреди выливания не обнулил кадр струй пара"
    );
    assert_eq!(
        game.world
            .ids()
            .filter(|&id| game.world.flag(id, p_puff))
            .count(),
        0,
        "сброс дома посреди выливания не удалил клубы пара"
    );
    assert_eq!(
        game.world
            .ids()
            .filter(|&id| game.world.flag(id, prop(&game, "water_drop")))
            .count(),
        0,
        "сброс дома посреди выливания не удалил капли кипятка"
    );

    // 5. Сброс после разрушения дома посреди набора воды чисто возвращает кипение/пар
    press_key(
        "Space",
        &mut queue,
        &mut mouse,
        &mut game,
        &mut screen_state,
    );
    for _ in 0..230 {
        game.step(StepInput::empty());
    }
    assert!(game.world.flag(cauldron_id, p_cooling));
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_empty")
    );
    assert_eq!(
        game.world
            .image(boil_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_fill")
    );
    assert!(
        game.world
            .number_like(boil_id, p_anim_frame)
            .is_some_and(|f| f >= 1.0),
        "перед сбросом кадр набора воды должен уже продвинуться дальше 0"
    );
    game.world.set_number(hut_id, p_hp, 0.0);
    game.step(StepInput::empty());
    assert!(game.world.flag(hut_id, p_hut_collapsing));
    assert!(!game.world.flag(cauldron_id, p_cooling));
    let mut cooling_defeat_shown = false;
    for _ in 0..240 {
        game.step(StepInput::empty());
        if game.world.flag(hut_id, p_run_over) {
            cooling_defeat_shown = true;
            break;
        }
    }
    assert!(
        cooling_defeat_shown,
        "после обрушения посреди перезарядки не открылся экран поражения"
    );
    game.run_screen_function("restart_run", None, "test");
    assert!(
        !game.world.flag(hut_id, p_hut_collapsing),
        "сброс дома посреди перезарядки не завершился после кнопки повтора"
    );
    assert!(
        game.world.flag(cauldron_id, p_ready),
        "сброс дома не вернул готовность котла"
    );
    assert_eq!(
        game.world
            .image(cauldron_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boiling"),
        "сброс дома посреди перезарядки не вернул кипящую базу чугунка"
    );
    assert_eq!(
        game.world
            .image(boil_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("cauldron_boil"),
        "сброс дома посреди перезарядки оставил картинку набора воды вместо кипения"
    );
    assert_eq!(
        game.world.number_like(boil_id, property::OPACITY),
        Some(1.0),
        "сброс дома не вернул видимость кипения"
    );
    assert!(
        game.world
            .number_like(wisp_id, property::OPACITY)
            .is_some_and(|op| op >= 0.85),
        "сброс дома не вернул видимость струй пара"
    );
    assert_eq!(
        game.world.number_like(boil_id, p_anim_frame),
        Some(0.0),
        "сброс дома не обнулил кадр кипения"
    );
    assert_eq!(
        game.world.number_like(wisp_id, p_anim_frame),
        Some(0.0),
        "сброс дома не обнулил кадр струй пара"
    );
}

#[test]
fn cauldron_boil_and_pour_sounds_survive_real_engine_calls_across_states() {
    let (mut game, screens, warnings, _image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let s_boil = sound_names
        .iter()
        .position(|s| s == "cauldron_boil")
        .expect("звук cauldron_boil не объявлен");
    let s_pour = sound_names
        .iter()
        .position(|s| s == "cauldron_pour")
        .expect("звук cauldron_pour не объявлен");

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_paused = prop(&game, "paused");
    let p_cauldron = prop(&game, "cauldron");
    let p_ready = prop(&game, "cauldron_ready");
    let p_pouring = prop(&game, "cauldron_pouring");
    let p_cooling = prop(&game, "cauldron_cooling");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");

    let viewport = [1920.0_f32, 1080.0];
    let mut runner = Runner::new();
    let mut state = ScreenState::new(screen_id_by_name(&screens, "game"));
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();

    // 1. В состоянии готовности кипение звучит периодически (~раз в 45 кадров / 0.75с), выливание молчит
    let p_max_hp = prop(&game, "max_hp");
    game.world.set_number(hut_id, p_max_hp, 10000.0);
    game.world.set_number(hut_id, p_hp, 10000.0);
    let mut boil_frames = Vec::new();
    for frame in 1..=200 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if game.sound_window().mark(s_boil) {
            boil_frames.push(frame);
        }
        assert!(
            !game.sound_window().mark(s_pour),
            "звук выливания сработал сам на кадре {frame}"
        );
    }
    assert!(
        boil_frames.len() >= 3,
        "кипение прозвучало слишком редко за 200 кадров: {boil_frames:?}"
    );
    assert!(
        boil_frames[0] <= 15,
        "первый звук кипения задержался слишком надолго: кадр {}",
        boil_frames[0]
    );
    for pair in boil_frames.windows(2) {
        let gap = pair[1] - pair[0];
        assert!(
            (42..=48).contains(&gap),
            "интервал повторения кипения вне 0.75с: {gap} кадров ({boil_frames:?})"
        );
    }

    // 2. На паузе оба звука котла молчат даже при нажатии Space
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(game.world.flag(hut_id, p_paused));
    for _ in 0..120 {
        queue.push_key_down("Space");
        queue.push_key_up("Space");
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        assert!(!game.sound_window().mark(s_boil), "кипение на паузе");
        assert!(!game.sound_window().mark(s_pour), "выливание на паузе");
    }
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(!game.world.flag(hut_id, p_paused));

    // После снятия паузы кипение возобновляется
    let mut boil_after_unpause = false;
    for _ in 0..65 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if game.sound_window().mark(s_boil) {
            boil_after_unpause = true;
            break;
        }
    }
    assert!(
        boil_after_unpause,
        "после снятия паузы звук кипения не возобновился"
    );

    // 3. Запуск Space на коротком кадре (144 Гц: dt=0.007с -> 0 шагов, затем dt=0.010с -> 1 шаг)
    //    доставляет звук cauldron_pour ровно один раз в sound_window
    queue.push_key_down("Space");
    queue.push_key_up("Space");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        0.007,
    );
    assert!(game.world.flag(cauldron_id, p_pouring));
    let mut pour_marks = usize::from(game.sound_window().mark(s_pour));
    assert!(
        !game.sound_window().mark(s_boil),
        "кипение прозвучало в момент запуска выливания"
    );

    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        0.010,
    );
    pour_marks += usize::from(game.sound_window().mark(s_pour));
    assert_eq!(
        pour_marks, 1,
        "звук cauldron_pour должен сработать ровно один раз при старте выливания (получено {pour_marks})"
    );
    assert!(
        !game.sound_window().mark(s_boil),
        "кипение прозвучало на первом шаге выливания"
    );

    // 4. Вся остальная анимация выливания и все 8 секунд перезарядки: оба звука молчат,
    //    даже при повторных нажатиях Space, пока котёл снова не станет готовым
    let mut saw_cooling = false;
    let mut resumed_boil = false;
    let mut frames_after_ready = 0usize;
    for frame in 0..720 {
        if frame == 30 || frame == 250 {
            queue.push_key_down("Space");
            queue.push_key_up("Space");
        }
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        assert!(
            !game.sound_window().mark(s_pour),
            "звук выливания повторился во время выливания/перезарядки (кадр {frame})"
        );
        if game.world.flag(cauldron_id, p_pouring) {
            assert!(
                !game.sound_window().mark(s_boil),
                "кипение прозвучало во время выливания (кадр {frame})"
            );
        } else if game.world.flag(cauldron_id, p_cooling) {
            saw_cooling = true;
            assert!(
                !game.sound_window().mark(s_boil),
                "кипение прозвучало во время перезарядки (кадр {frame})"
            );
        } else if saw_cooling && game.world.flag(cauldron_id, p_ready) {
            frames_after_ready += 1;
            if game.sound_window().mark(s_boil) {
                resumed_boil = true;
                break;
            }
        }
    }
    assert!(saw_cooling, "котёл не перешёл в перезарядку");
    assert!(
        resumed_boil && frames_after_ready <= 3,
        "кипение не возобновилось сразу после перезарядки: resumed={resumed_boil}, frames={frames_after_ready}"
    );

    // 5. Сброс дома посреди выливания возвращает кипение и позволяет снова услышать выливание
    queue.push_key_down("Space");
    queue.push_key_up("Space");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(game.sound_window().mark(s_pour));
    let p_run_over = prop(&game, "run_over");
    game.world.set_number(hut_id, p_hp, 0.0);
    let mut defeat_opened = false;
    for _ in 0..260 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if game.world.flag(hut_id, p_run_over) {
            defeat_opened = true;
            break;
        }
    }
    assert!(
        defeat_opened,
        "после обрушения дома посреди выливания не появился экран поражения"
    );
    game.run_screen_function("restart_run", None, "test");
    let mut boil_after_reset = false;
    for _ in 0..30 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if game.sound_window().mark(s_boil) {
            boil_after_reset = true;
            break;
        }
    }
    assert!(
        boil_after_reset,
        "после сброса дома посреди выливания кипение не вернулось"
    );
    queue.push_key_down("Space");
    queue.push_key_up("Space");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(
        game.sound_window().mark(s_pour),
        "после сброса дома следующий запуск котла не проиграл cauldron_pour"
    );
}

#[test]
fn straw_hut_collapse_animation_sound_wolf_stand_pause_and_reset() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let s_collapse = sound_names
        .iter()
        .position(|n| n == "hut_collapse")
        .expect("звук hut_collapse не объявлен в game.json");
    let s_pour = sound_names
        .iter()
        .position(|n| n == "cauldron_pour")
        .expect("звук cauldron_pour не объявлен в game.json");
    let s_hut_hit = sound_names
        .iter()
        .position(|n| n == "hut_hit")
        .expect("звук hut_hit не объявлен в game.json");

    let game_screen_id = screen_id_by_name(&screens, "game");
    let mut state = ScreenState::new(game_screen_id);
    let mut queue = UiQueue::default();
    let mut mouse = MouseState::default();
    let mut runner = Runner::new();
    let viewport = [1920.0_f32, 1080.0];
    game.new_game();

    let p_hut = prop(&game, "hut");
    let p_hut_collapsing = prop(&game, "hut_collapsing");
    let p_collapse_time = prop(&game, "collapse_time");
    let p_hp = prop(&game, "hp");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_pig = prop(&game, "pig");
    let p_sill = prop(&game, "sill");
    let p_pole_tip = prop(&game, "pole_tip");
    let p_cauldron = prop(&game, "cauldron");
    let p_cauldron_boil = prop(&game, "cauldron_boil");
    let p_cauldron_steam = prop(&game, "cauldron_steam");
    let p_cauldron_shadow = prop(&game, "cauldron_shadow");
    let p_cauldron_ready = prop(&game, "cauldron_ready");
    let p_cauldron_pouring = prop(&game, "cauldron_pouring");
    let p_wolf = prop(&game, "wolf");
    let p_attacking = prop(&game, "attacking");
    let p_stone = prop(&game, "stone");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_coins = prop(&game, "coins");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок не найден");
    let sill_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_sill))
        .expect("подоконник не найден");
    let pole_tip_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pole_tip))
        .expect("кончик жерди не найден");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");
    let boil_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron_boil))
        .expect("слой кипения не найден");
    let steam_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron_steam))
        .expect("слой пара не найден");
    let c_shadow_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron_shadow))
        .expect("тень чугунка не найдена");

    let mut reached_attack = false;
    for _ in 0..1500 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if game
            .world
            .ids()
            .any(|id| game.world.flag(id, p_wolf) && game.world.flag(id, p_attacking))
        {
            reached_attack = true;
            break;
        }
    }
    assert!(reached_attack, "волк не дошёл до атаки по хижине");

    game.world.set_number(hut_id, p_hp, 5.0);
    let coins_before = game.world.number_like(hut_id, p_coins).unwrap();

    let mut collapse_started = false;
    let mut collapse_sound_count = 0usize;
    for _ in 0..120 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        if game.sound_window().mark(s_collapse) {
            collapse_sound_count += 1;
        }
        if game.world.flag(hut_id, p_hut_collapsing) {
            collapse_started = true;
            assert!(
                game.sound_window().mark(s_hut_hit),
                "последний удар волка не проиграл hut_hit"
            );
            break;
        }
    }
    assert!(
        collapse_started,
        "после смертельного удара хижина не начала рушиться"
    );
    assert_eq!(
        collapse_sound_count, 1,
        "звук hut_collapse должен проиграться один раз на старте"
    );
    assert_eq!(
        game.world
            .image(hut_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("straw_hut_collapse")
    );
    for (name, id) in [
        ("pig", pig_id),
        ("sill", sill_id),
        ("pole_tip", pole_tip_id),
        ("cauldron", cauldron_id),
        ("boil", boil_id),
        ("steam", steam_id),
        ("cauldron_shadow", c_shadow_id),
    ] {
        assert_eq!(
            game.world.number_like(id, property::OPACITY),
            Some(0.0),
            "слой {name} не скрылся при обрушении"
        );
    }

    let layers = LayerView::default();
    let (bars, labels, images) = compute_world_draws(
        &game.world,
        &game.scene,
        &game.properties,
        &screens.world_elements,
        &layers,
    );
    assert!(
        bars.iter().all(|b| b.object != hut_id) && images.is_empty() && labels.is_empty(),
        "полоска здоровья хижины должна скрываться на время обрушения"
    );

    let live_wolves_at_collapse: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    assert!(
        !live_wolves_at_collapse.is_empty(),
        "у разрушенной хижины должны остаться живые волки"
    );

    // Попытка вылить котёл во время обрушения игнорируется
    queue.push_key_down("Space");
    queue.push_key_up("Space");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(!game.world.flag(cauldron_id, p_cauldron_pouring));
    assert!(!game.sound_window().mark(s_pour));

    // Пауза посреди обрушения замораживает кадр и время
    for _ in 0..45 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
    }
    let paused_time = game.world.number_like(hut_id, p_collapse_time).unwrap();
    let paused_frame = game.world.number_like(hut_id, p_anim_frame).unwrap();
    assert!((10.0..41.0).contains(&paused_frame));
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    for _ in 0..15 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
    }
    assert_eq!(
        game.world.number_like(hut_id, p_collapse_time),
        Some(paused_time),
        "пауза не заморозила время обрушения"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_anim_frame),
        Some(paused_frame),
        "пауза не заморозила кадр обрушения"
    );
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );

    // Доводим анимацию до 41-го кадра, проверяем паузу на развалинах, стоящих волков, появление экрана поражения и сброс по кнопке «Ещё раз»
    let p_run_over = prop(&game, "run_over");
    let mut frames_seen = BTreeSet::new();
    let mut hold_ticks = 0usize;
    let mut defeat_shown = false;
    let mut prev_wolf_positions: Option<Vec<(u32, [f64; 2])>> = None;
    for _ in 0..240 {
        screens::engine_call(
            &mut queue,
            &mut mouse,
            &mut runner,
            &mut game,
            &screens,
            &mut state,
            viewport,
            1.0 / 60.0,
        );
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua во время обрушения: {}", error.message);
        }
        assert!(
            !game.sound_window().mark(s_collapse),
            "звук hut_collapse не должен повторяться"
        );
        if game.world.flag(hut_id, p_run_over) {
            defeat_shown = true;
            break;
        }
        assert!(
            !game.sound_window().mark(s_hut_hit),
            "волки не должны бить разрушенную хижину"
        );
        assert_eq!(
            game.world
                .ids()
                .filter(|&id| game.world.flag(id, p_stone))
                .count(),
            0,
            "поросёнок не должен стрелять из рушащейся хижины"
        );
        let frame = game
            .world
            .number_like(hut_id, p_anim_frame)
            .unwrap()
            .round() as i64;
        frames_seen.insert(frame);
        if frame == 41 {
            hold_ticks += 1;
            let positions: Vec<(u32, [f64; 2])> = game
                .world
                .ids()
                .filter(|&id| game.world.flag(id, p_wolf))
                .map(|id| {
                    assert_eq!(
                        game.world
                            .image(id, property::IMAGE)
                            .map(|i| image_names[i].as_str()),
                        Some("wolf_attack")
                    );
                    assert_eq!(
                        game.world.number_like(id, p_anim_frame),
                        Some(0.0),
                        "волки на развалинах должны стоять спокойно в кадре 0"
                    );
                    (id, game.world.vec2(id, property::POSITION).unwrap())
                })
                .collect();
            assert!(!positions.is_empty(), "волки исчезли до перезапуска раунда");
            if let Some(ref prev) = prev_wolf_positions {
                assert_eq!(
                    &positions, prev,
                    "волки сдвинулись во время паузы на развалинах"
                );
            }
            prev_wolf_positions = Some(positions);
        }
    }

    assert!(
        defeat_shown,
        "после паузы на развалинах не появился экран поражения"
    );
    assert!(
        frames_seen.contains(&41) && frames_seen.len() >= 20,
        "анимация обрушения не прошла по кадрам: {frames_seen:?}"
    );
    assert!(
        (80..=100).contains(&hold_ticks),
        "пауза на развалинах должна длиться около 1.5 с (90 тиков), вышло {hold_ticks}"
    );

    let retry_rect = screen_layout(
        &screens.screens[game_screen_id],
        game_screen_id,
        &game.world,
        &state,
        viewport,
    )
    .into_iter()
    .find_map(|part| match part {
        Part::Element(placed) => match placed.element {
            Element::Button {
                fill: Fill::Image { image, .. },
                ..
            } if image_names[*image] == "defeat_retry_btn" => Some(placed.rect),
            _ => None,
        },
        _ => None,
    })
    .expect("кнопка «Ещё раз» не появилась на экране поражения");
    let rx = retry_rect[0] + retry_rect[2] / 2.0;
    let ry = retry_rect[1] + retry_rect[3] / 2.0;
    queue.push_mouse_move(rx, ry);
    queue.push_mouse_down();
    queue.push_mouse_up();
    screens::engine_call(
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &screens,
        &mut state,
        viewport,
        1.0 / 60.0,
    );
    assert!(
        !game.world.flag(hut_id, p_hut_collapsing) && !game.world.flag(hut_id, p_run_over),
        "кнопка «Ещё раз» не перезапустила раунд"
    );

    assert_eq!(
        game.world
            .image(hut_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("straw_hut")
    );
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
    assert_eq!(coins_before, 5.0);
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(25.0));
    assert_eq!(game.world.number_like(pig_id, property::OPACITY), Some(1.0));
    assert_eq!(
        game.world.number_like(sill_id, property::OPACITY),
        Some(1.0)
    );
    assert_eq!(
        game.world.number_like(pole_tip_id, property::OPACITY),
        Some(1.0)
    );
    assert_eq!(
        game.world.number_like(cauldron_id, property::OPACITY),
        Some(1.0)
    );
    assert_eq!(
        game.world.number_like(boil_id, property::OPACITY),
        Some(1.0)
    );
    assert_eq!(
        game.world.number_like(c_shadow_id, property::OPACITY),
        Some(0.55)
    );
    assert!(game.world.flag(cauldron_id, p_cauldron_ready));
    let (bars_after, labels_after, images_after) = compute_world_draws(
        &game.world,
        &game.scene,
        &game.properties,
        &screens.world_elements,
        &layers,
    );
    assert_eq!(bars_after.iter().filter(|b| b.object == hut_id).count(), 1);
    assert_eq!(images_after.len(), 1);
    assert_eq!(labels_after.len(), 6);
}

#[test]
fn defeat_screen_stats_countup_record_retry_and_upgrades_stub_flow() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let game_screen_id = screen_id_by_name(&screens, "game");
    let upgrades_screen_id = screen_id_by_name(&screens, "upgrades");
    assert!(
        !screens.screens[upgrades_screen_id].world_runs,
        "экран улучшений должен ставить мир на паузу, не уничтожая его"
    );

    let s_pour = sound_names
        .iter()
        .position(|n| n == "cauldron_pour")
        .expect("звук cauldron_pour не найден");
    let s_lose = sound_names
        .iter()
        .position(|n| n == "level_lose")
        .expect("звук level_lose не найден");

    let mut state = ScreenState::new(game_screen_id);
    let mut queue = UiQueue::default();
    let mut mouse = MouseState::default();
    let mut runner = Runner::new();
    let viewport = [1920.0_f32, 1080.0];
    game.new_game();

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_coins = prop(&game, "coins");
    let p_run_coins = prop(&game, "run_coins");
    let p_run_wolves = prop(&game, "run_wolves");
    let p_display_coins = prop(&game, "display_run_coins");
    let p_display_wolves = prop(&game, "display_run_wolves");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_run_over = prop(&game, "run_over");
    let p_new_record = prop(&game, "new_record");
    let p_paused = prop(&game, "paused");
    let p_cauldron = prop(&game, "cauldron");
    let p_cauldron_pouring = prop(&game, "cauldron_pouring");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");

    let step_frame = |q: &mut UiQueue,
                      m: &mut MouseState,
                      r: &mut Runner,
                      g: &mut Game,
                      st: &mut ScreenState| {
        screens::engine_call(q, m, r, g, &screens, st, viewport, 1.0 / 60.0);
        if let Some(err) = g.code_error() {
            panic!("ошибка Lua: {}", err.message);
        }
    };

    let find_button_rect = |g: &Game, st: &ScreenState, img_name: &str| -> Option<[f32; 4]> {
        let sid = st.active();
        screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
            .into_iter()
            .find_map(|part| match part {
                Part::Element(placed) => match placed.element {
                    Element::Button {
                        fill: Fill::Image { image, .. },
                        ..
                    } if image_names[*image] == img_name => Some(placed.rect),
                    _ => None,
                },
                _ => None,
            })
    };

    let has_panel_image = |g: &Game, st: &ScreenState, img_name: &str| -> bool {
        let sid = st.active();
        screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
            .into_iter()
            .any(|part| match part {
                Part::Element(placed) => match placed.element {
                    Element::Panel {
                        fill: PanelFill::Fixed(Fill::Image { image, .. }),
                        ..
                    } => image_names[*image] == img_name,
                    _ => false,
                },
                _ => false,
            })
    };

    let screen_labels = |g: &Game, st: &ScreenState| -> Vec<String> {
        let sid = st.active();
        screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
            .into_iter()
            .filter_map(|part| match part {
                Part::Element(placed) => match placed.element {
                    Element::Label { text, .. } => Some(format_text_for(
                        text,
                        &g.world,
                        &g.properties,
                        placed.object,
                    )),
                    _ => None,
                },
                _ => None,
            })
            .collect()
    };

    let click_rect = |rect: [f32; 4],
                      q: &mut UiQueue,
                      m: &mut MouseState,
                      r: &mut Runner,
                      g: &mut Game,
                      st: &mut ScreenState| {
        let cx = rect[0] + rect[2] / 2.0;
        let cy = rect[1] + rect[3] / 2.0;
        q.push_mouse_move(cx, cy);
        q.push_mouse_down();
        q.push_mouse_up();
        step_frame(q, m, r, g, st);
    };

    // Забег 1: убиваем нескольких волков и сваливаем дом на волне 1
    for _ in 0..900 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
        if game.world.number_like(hut_id, p_run_wolves).unwrap_or(0.0) >= 2.0 {
            break;
        }
    }
    let earned = game.world.number_like(hut_id, p_run_coins).unwrap();
    let run1_wolves = game
        .world
        .number_like(hut_id, p_run_wolves)
        .unwrap()
        .round() as i64;
    assert_eq!(earned, 10.0);
    assert!(
        run1_wolves >= 2,
        "за первый забег должны быть убитые волки: {run1_wolves}"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_coins).unwrap(),
        earned,
        "на первом забеге добыча забега и копилка должны совпадать"
    );
    assert!(has_panel_image(&game, &state, "wave_plaque"));
    assert!(!has_panel_image(&game, &state, "defeat_panel"));

    // Обрушаем домик и ждём ровно до появления экрана поражения
    game.world.set_number(hut_id, p_hp, 0.0);
    let mut opened = false;
    let mut saw_lose_sound = false;
    for _ in 0..240 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
        if game.sound_window().mark(s_lose) {
            saw_lose_sound = true;
        }
        if game.world.flag(hut_id, p_run_over) {
            opened = true;
            break;
        }
        assert!(
            !saw_lose_sound,
            "звук поражения не должен звучать до открытия окна поражения"
        );
        assert!(
            !has_panel_image(&game, &state, "defeat_panel"),
            "экран поражения не должен появляться раньше окончания паузы на развалинах"
        );
    }
    assert!(opened, "экран поражения не открылся после развалин");
    let run1_coins = game.world.number_like(hut_id, p_run_coins).unwrap().round() as i64;
    assert_eq!(run1_coins, 25);
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(25.0));
    assert!(
        saw_lose_sound,
        "при открытии окна поражения должен звучать level_lose"
    );
    assert_eq!(
        game.sound_window().music(),
        None,
        "при поражении боевая музыка должна молчать"
    );

    // На старте показа окна: боевой HUD скрыт, доска поражения и две кнопки видны, значка «Рекорд!» на 1-м забеге нет
    assert!(!has_panel_image(&game, &state, "wave_plaque"));
    assert!(!has_panel_image(&game, &state, "coin_plaque"));
    assert!(!has_panel_image(&game, &state, "cauldron_btn_cd"));
    assert!(has_panel_image(&game, &state, "defeat_panel"));
    assert!(!game.world.flag(hut_id, p_new_record));
    assert!(!has_panel_image(&game, &state, "defeat_record_badge"));
    assert!(find_button_rect(&game, &state, "defeat_retry_btn").is_some());
    assert!(find_button_rect(&game, &state, "defeat_upgrades_btn").is_some());

    // Проверяем набегание чисел за 0.55 с
    assert_eq!(game.world.number_like(hut_id, p_display_coins), Some(0.0));
    assert_eq!(game.world.number_like(hut_id, p_display_wolves), Some(0.0));
    for _ in 0..10 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    }
    let mid_coins = game.world.number_like(hut_id, p_display_coins).unwrap();
    assert!(
        mid_coins > 0.0 && mid_coins < run1_coins as f64,
        "счётчик монет должен плавно набегать: mid={mid_coins}, target={run1_coins}"
    );
    for _ in 0..30 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    }
    assert_eq!(
        game.world
            .number_like(hut_id, p_display_coins)
            .unwrap()
            .round() as i64,
        run1_coins
    );
    assert_eq!(
        game.world
            .number_like(hut_id, p_display_wolves)
            .unwrap()
            .round() as i64,
        run1_wolves
    );

    let labels1 = screen_labels(&game, &state);
    assert!(labels1.iter().any(|t| t == &format!("+{run1_coins}")));
    assert!(
        labels1
            .iter()
            .any(|t| t == &format!("Всего в копилке: {run1_coins}"))
    );
    assert!(
        labels1
            .iter()
            .any(|t| t == &format!("Побеждено волков: {run1_wolves}"))
    );
    assert!(labels1.iter().any(|t| t.starts_with("Уровень 1 · Волна ")));

    // Escape и Space игнорируются на экране поражения
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    queue.push_key_down("Space");
    queue.push_key_up("Space");
    step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    assert!(!game.world.flag(hut_id, p_paused));
    assert!(!game.world.flag(cauldron_id, p_cauldron_pouring));
    assert!(!game.sound_window().mark(s_pour));

    // Жмём «ЕЩЁ РАЗ»: монеты в копилке сохраняются, забег начинается заново
    let retry_rect = find_button_rect(&game, &state, "defeat_retry_btn").unwrap();
    click_rect(
        retry_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert!(!game.world.flag(hut_id, p_run_over));
    assert_eq!(
        game.world.number_like(hut_id, p_coins).unwrap().round() as i64,
        run1_coins
    );
    assert_eq!(game.world.number_like(hut_id, p_run_coins), Some(0.0));
    assert_eq!(game.world.number_like(hut_id, p_run_wolves), Some(0.0));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));
    assert!(has_panel_image(&game, &state, "wave_plaque"));

    // Забег 2: продвигаемся дальше (волна 3) и зарабатываем ещё монеты → должен появиться «РЕКОРД!»
    game.world.set_number(hut_id, p_wave, 3.0);
    for _ in 0..900 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
        if game.world.number_like(hut_id, p_run_wolves).unwrap_or(0.0) >= 1.0 {
            break;
        }
    }
    let run2_coins = game.world.number_like(hut_id, p_run_coins).unwrap().round() as i64;
    let total_after_2 = game.world.number_like(hut_id, p_coins).unwrap().round() as i64;
    assert!(run2_coins > 0);
    assert_eq!(total_after_2, run1_coins + run2_coins);

    game.world.set_number(hut_id, p_hp, 0.0);
    for _ in 0..275 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    }
    assert!(game.world.flag(hut_id, p_run_over));
    assert!(
        game.world.flag(hut_id, p_new_record),
        "побитый результат волны должен выставить new_record"
    );
    assert!(has_panel_image(&game, &state, "defeat_record_badge"));

    let labels2 = screen_labels(&game, &state);
    assert!(labels2.iter().any(|t| t == &format!("+{run2_coins}")));
    assert!(
        labels2
            .iter()
            .any(|t| t == &format!("Всего в копилке: {total_after_2}"))
    );
    assert!(labels2.iter().any(|t| t == "Уровень 1 · Волна 3 / 5"));

    // Жмём «УЛУЧШЕНИЯ»: попадаем на экран дерева развития с сохранённой копилкой монет
    let upg_rect = find_button_rect(&game, &state, "defeat_upgrades_btn").unwrap();
    click_rect(
        upg_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), upgrades_screen_id);
    assert!(has_panel_image(&game, &state, "upgrades_header"));
    assert!(has_panel_image(&game, &state, "tree_workbench_bg"));
    let wide_viewport = [1920.0_f32, 910.0];
    let wide_sid = state.active();
    let wide_parts = screen_layout(
        &screens.screens[wide_sid],
        wide_sid,
        &game.world,
        &state,
        wide_viewport,
    );
    let wb_rect = wide_parts
        .into_iter()
        .find_map(|part| match part {
            Part::Element(placed) => match placed.element {
                Element::Panel {
                    fill: PanelFill::Fixed(Fill::Image { image, .. }),
                    ..
                } if image_names[*image] == "tree_workbench_bg" => Some(placed.rect),
                _ => None,
            },
            _ => None,
        })
        .expect("фон верстака на широком окне браузера");
    assert!(
        wb_rect[0] <= 0.0 && wb_rect[0] + wb_rect[2] >= wide_viewport[0],
        "фон экрана улучшений должен закрывать широкое окно браузера без полос по бокам: rect={wb_rect:?}, viewport={wide_viewport:?}"
    );
    assert!(has_panel_image(&game, &state, "tree_detail_panel"));
    assert!(has_panel_image(&game, &state, "coin_plaque"));
    let upg_labels = screen_labels(&game, &state);
    assert!(
        upg_labels.iter().any(|t| t == &format!("{total_after_2}")),
        "на экране улучшений должна отображаться общая копилка монет: {upg_labels:?}"
    );
    assert!(
        upg_labels.iter().any(|t| t == "В БОЙ · УР. 1"),
        "кнопка боя должна показывать текущий уровень: {upg_labels:?}"
    );
    let battle_rect = find_button_rect(&game, &state, "tree_battle_btn")
        .expect("кнопка «В бой» не найдена на экране улучшений");

    // Жмём «В БОЙ»: возвращаемся в игру, дом восстановлен, монеты на месте, новый забег идёт
    click_rect(
        battle_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_screen_id);
    assert!(!game.world.flag(hut_id, p_run_over));
    assert!(!game.world.flag(hut_id, p_new_record));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(100.0));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
    assert_eq!(
        game.world.number_like(hut_id, p_coins).unwrap().round() as i64,
        total_after_2
    );
    assert_eq!(game.world.number_like(hut_id, p_run_coins), Some(0.0));
    assert_eq!(game.world.number_like(hut_id, p_run_wolves), Some(0.0));

    // Забег 3 (граничный случай): проигрываем на волне 1 с 0 монет и 0 волков → рекорда нет, нули без ошибок
    game.world.set_number(hut_id, p_hp, 0.0);
    for _ in 0..275 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    }
    assert!(game.world.flag(hut_id, p_run_over));
    assert!(
        !game.world.flag(hut_id, p_new_record),
        "волна 1 ниже рекорда волны 3"
    );
    assert!(!has_panel_image(&game, &state, "defeat_record_badge"));
    let labels3 = screen_labels(&game, &state);
    assert!(labels3.iter().any(|t| t == "+0"));
    assert!(
        labels3
            .iter()
            .any(|t| t == &format!("Всего в копилке: {total_after_2}"))
    );
    assert!(labels3.iter().any(|t| t == "Побеждено волков: 0"));
}

#[test]
fn upgrade_tree_radial_discovery_buying_pan_zoom_fangs_and_combat_effects() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let game_screen_id = screen_id_by_name(&screens, "game");
    let upgrades_screen_id = screen_id_by_name(&screens, "upgrades");
    let board_element_idx = screens.screens[upgrades_screen_id]
        .elements
        .iter()
        .position(|e| matches!(e, Element::Board(_)))
        .expect("на экране улучшений должен быть элемент board");
    let Element::Board(board_cfg) =
        &screens.screens[upgrades_screen_id].elements[board_element_idx]
    else {
        unreachable!();
    };

    let s_buy = sound_names
        .iter()
        .position(|n| n == "upgrade_buy")
        .expect("звук upgrade_buy не найден");

    let mut state = ScreenState::new(game_screen_id);
    let mut queue = UiQueue::default();
    let mut mouse = MouseState::default();
    let mut runner = Runner::new();
    let viewport = [1920.0_f32, 1080.0];
    game.new_game();

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_show_fangs = prop(&game, "show_fangs");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_wave_remaining = prop(&game, "wave_remaining");
    let p_run_over = prop(&game, "run_over");
    let p_cauldron = prop(&game, "cauldron");
    let p_cauldron_cd_max = prop(&game, "cauldron_cd_max");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_title = prop(&game, "sel_title");
    let p_sel_level_text = prop(&game, "sel_level_text");
    let p_sel_can_buy = prop(&game, "sel_can_buy");
    let p_sel_cant_buy = prop(&game, "sel_cant_buy");
    let p_sel_maxed = prop(&game, "sel_maxed");
    let p_sel_cost_trophy = prop(&game, "sel_cost_trophy");
    let p_tree_node = prop(&game, "tree_node");
    let p_node_visible = prop(&game, "node_visible");
    let p_node_id = prop(&game, "node_id");
    let p_node_x = prop(&game, "node_x");
    let p_node_y = prop(&game, "node_y");
    let p_node_level = prop(&game, "node_level");
    let p_tree_link = prop(&game, "tree_link");
    let p_link_visible = prop(&game, "link_visible");
    let p_link_dashed = prop(&game, "link_dashed");
    let p_link_child_id = prop(&game, "link_child_id");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("объект tree_ui не найден");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");

    let step_frame = |q: &mut UiQueue,
                      m: &mut MouseState,
                      r: &mut Runner,
                      g: &mut Game,
                      st: &mut ScreenState| {
        screens::engine_call(q, m, r, g, &screens, st, viewport, 1.0 / 60.0);
        if let Some(err) = g.code_error() {
            panic!("ошибка Lua: {}", err.message);
        }
    };

    let find_button_rect = |g: &Game, st: &ScreenState, img_name: &str| -> Option<[f32; 4]> {
        let sid = st.active();
        screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
            .into_iter()
            .find_map(|part| match part {
                Part::Element(placed) => match placed.element {
                    Element::Button {
                        fill: Fill::Image { image, .. },
                        ..
                    } if image_names[*image] == img_name => Some(placed.rect),
                    _ => None,
                },
                _ => None,
            })
    };

    let find_node_button_rect =
        |g: &Game, st: &ScreenState, target_node_id: i64| -> Option<[f32; 4]> {
            let sid = st.active();
            screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
                .into_iter()
                .find_map(|part| match part {
                    Part::Element(placed) => {
                        let obj = placed.object?;
                        if matches!(placed.element, Element::Button { .. })
                            && g.world.flag(obj, p_tree_node)
                            && g.world.number_like(obj, p_node_id)?.round() as i64 == target_node_id
                        {
                            Some(placed.rect)
                        } else {
                            None
                        }
                    }
                    _ => None,
                })
        };

    let has_panel_image = |g: &Game, st: &ScreenState, img_name: &str| -> bool {
        let sid = st.active();
        screen_layout(&screens.screens[sid], sid, &g.world, st, viewport)
            .into_iter()
            .any(|part| match part {
                Part::Element(placed) => match placed.element {
                    Element::Panel {
                        fill: PanelFill::Fixed(Fill::Image { image, .. }),
                        ..
                    } => image_names[*image] == img_name,
                    _ => false,
                },
                _ => false,
            })
    };

    let click_rect = |rect: [f32; 4],
                      q: &mut UiQueue,
                      m: &mut MouseState,
                      r: &mut Runner,
                      g: &mut Game,
                      st: &mut ScreenState| {
        let cx = rect[0] + rect[2] / 2.0;
        let cy = rect[1] + rect[3] / 2.0;
        q.push_mouse_move(cx, cy);
        q.push_mouse_down();
        q.push_mouse_up();
        step_frame(q, m, r, g, st);
    };

    let visible_node_ids = |g: &Game| -> BTreeSet<i64> {
        g.world
            .ids()
            .filter(|&id| g.world.flag(id, p_tree_node) && g.world.flag(id, p_node_visible))
            .map(|id| g.world.number_like(id, p_node_id).unwrap().round() as i64)
            .collect()
    };

    let visible_links = |g: &Game| -> Vec<(i64, bool)> {
        g.world
            .ids()
            .filter(|&id| g.world.flag(id, p_tree_link) && g.world.flag(id, p_link_visible))
            .map(|id| {
                (
                    g.world.number_like(id, p_link_child_id).unwrap().round() as i64,
                    g.world.flag(id, p_link_dashed),
                )
            })
            .collect()
    };

    // 1. Входим на экран улучшений с 0 монет: виден ТОЛЬКО центральный узел, клыков нет, купить нельзя
    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_screen_id),
        &mut game,
        &screens,
        &mut state,
    );
    step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);

    let all_nodes: Vec<(i64, f64, f64)> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_tree_node))
        .map(|id| {
            (
                game.world.number_like(id, p_node_id).unwrap().round() as i64,
                game.world.number_like(id, p_node_x).unwrap(),
                game.world.number_like(id, p_node_y).unwrap(),
            )
        })
        .collect();
    assert_eq!(all_nodes.len(), 35, "в дереве должно быть ровно 35 узлов");
    for i in 0..all_nodes.len() {
        for j in (i + 1)..all_nodes.len() {
            let dx = all_nodes[i].1 - all_nodes[j].1;
            let dy = all_nodes[i].2 - all_nodes[j].2;
            let dist = (dx * dx + dy * dy).sqrt();
            assert!(
                dist >= 144.0,
                "узлы {} и {} стоят слишком близко: dist={dist:.1}",
                all_nodes[i].0,
                all_nodes[j].0
            );
        }
    }

    assert_eq!(visible_node_ids(&game), BTreeSet::from([1]));
    assert!(visible_links(&game).is_empty());
    assert!(!game.world.flag(hut_id, p_show_fangs));
    assert!(!has_panel_image(&game, &state, "tree_fang_plaque"));
    assert_eq!(game.world.text(ui_id, p_sel_title), Some("КРЕПКИЙ ШАЛАШ"));
    assert_eq!(game.world.text(ui_id, p_sel_level_text), Some("0 / 1"));
    assert!(game.world.flag(ui_id, p_sel_cant_buy));
    assert!(!game.world.flag(ui_id, p_sel_can_buy));
    assert!(find_button_rect(&game, &state, "tree_buy_btn").is_none());

    // Повторный клик по центру без монет ничего не покупает
    let center_rect = find_node_button_rect(&game, &state, 1).expect("центральный узел не виден");
    click_rect(
        center_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(visible_node_ids(&game), BTreeSet::from([1]));
    assert!(!game.sound_window().mark(s_buy));

    // 2. Даём 600 монет, повторно заходим на экран: центр готов к покупке, кнопка «КУПИТЬ» активна
    game.world.set_number(hut_id, p_coins, 600.0);
    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_screen_id),
        &mut game,
        &screens,
        &mut state,
    );
    step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    assert!(game.world.flag(ui_id, p_sel_can_buy));

    let buy_rect =
        find_button_rect(&game, &state, "tree_buy_btn").expect("кнопка КУПИТЬ должна быть активна");
    click_rect(
        buy_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );

    // Звук покупки доходит через полный engine_call, монеты списаны, открылись все 4 главных луча
    assert!(
        game.sound_window().mark(s_buy),
        "звук upgrade_buy из кнопки экрана должен доходить до окна звука"
    );
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(575.0));
    assert_eq!(game.world.number_like(hut_id, p_max_hp), Some(125.0));
    assert!(game.world.flag(ui_id, p_sel_maxed));
    assert_eq!(game.world.text(ui_id, p_sel_level_text), Some("МАКС."));
    assert_eq!(
        visible_node_ids(&game),
        BTreeSet::from([1, 2, 19, 25, 30]),
        "покупка центра должна открыть 4 главных луча"
    );
    let links_after_center = visible_links(&game);
    assert_eq!(links_after_center.len(), 4);
    assert!(
        links_after_center.iter().all(|(_, dashed)| *dashed),
        "все новые связи к некупленным узлам должны быть пунктирными"
    );

    // 3. Первый клик по «Плотным стенам» (id=2) только выбирает узел; второй клик покупает его
    let wall_rect = find_node_button_rect(&game, &state, 2).expect("узел Плотные стены не найден");
    click_rect(
        wall_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(game.world.text(ui_id, p_sel_title), Some("ПЛОТНЫЕ СТЕНЫ"));
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(575.0));

    click_rect(
        wall_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(540.0));
    assert_eq!(game.world.number_like(hut_id, p_max_hp), Some(155.0));
    assert_eq!(game.world.text(ui_id, p_sel_level_text), Some("1 / 3"));
    assert_eq!(
        visible_node_ids(&game),
        BTreeSet::from([1, 2, 3, 9, 19, 25, 30]),
        "1-й уровень Плотных стен должен открыть Починку после волны (3) и Колья (9)"
    );
    let wall_link_dashed = visible_links(&game)
        .into_iter()
        .find(|(child, _)| *child == 2)
        .map(|(_, d)| d);
    assert_eq!(
        wall_link_dashed,
        Some(false),
        "связь к купленному узлу должна стать сплошной"
    );

    // 4. Перетаскивание полотна от узла >= 6 px двигает камеру доски и НЕ покупает узел
    let view_before_drag = state.board_view(upgrades_screen_id, board_element_idx, board_cfg);
    let drag_start_x = wall_rect[0] + wall_rect[2] / 2.0;
    let drag_start_y = wall_rect[1] + wall_rect[3] / 2.0;
    queue.push_mouse_move(drag_start_x, drag_start_y);
    queue.push_mouse_down();
    queue.push_mouse_move(drag_start_x + 90.0, drag_start_y + 45.0);
    queue.push_mouse_up();
    step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    let view_after_drag = state.board_view(upgrades_screen_id, board_element_idx, board_cfg);
    assert!(
        (view_after_drag.pan[0] - view_before_drag.pan[0]).abs() > 50.0,
        "перетаскивание должно сдвигать полотно дерева"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(540.0),
        "перетаскивание поверх выбранного узла не должно срабатывать как покупка"
    );

    // 5. Кнопки масштаба +, − и сброса центра работают
    let zoom_in_rect = find_button_rect(&game, &state, "tree_zoom_in_btn").unwrap();
    click_rect(
        zoom_in_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    let view_zoomed = state.board_view(upgrades_screen_id, board_element_idx, board_cfg);
    assert!(view_zoomed.zoom > view_after_drag.zoom + 0.1);

    let reset_rect = find_button_rect(&game, &state, "tree_center_btn").unwrap();
    click_rect(
        reset_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    let view_reset = state.board_view(upgrades_screen_id, board_element_idx, board_cfg);
    assert!((view_reset.zoom - 1.0).abs() < 1e-4);
    assert!((view_reset.pan[0] - (-90.0)).abs() < 1e-4);
    assert!((view_reset.pan[1] - (-110.0)).abs() < 1e-4);

    // 6. Покупаем «Починку после волны» (id=3) -> открывается трофейный «Деревянный дом» (id=4),
    // появляется плашка волчьих клыков, но без клыка купить прорыв нельзя
    let repair_rect = find_node_button_rect(&game, &state, 3).unwrap();
    click_rect(
        repair_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    click_rect(
        repair_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert!(visible_node_ids(&game).contains(&4));
    assert!(
        game.world.flag(hut_id, p_show_fangs),
        "после открытия трофейного узла должна появиться плашка волчьих клыков"
    );
    assert!(has_panel_image(&game, &state, "tree_fang_plaque"));

    let wood_house_rect = find_node_button_rect(&game, &state, 4).unwrap();
    click_rect(
        wood_house_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(game.world.text(ui_id, p_sel_title), Some("ДЕРЕВЯННЫЙ ДОМ"));
    assert!(game.world.flag(ui_id, p_sel_cost_trophy));
    assert!(
        game.world.flag(ui_id, p_sel_cant_buy),
        "без волчьего клыка прорыв нельзя купить даже при достатке монет"
    );

    // 7. Проходим 5-ю волну 1-го уровня -> получаем ровно 1 волчий клык; покупаем Деревянный дом и Жаркий очаг
    let battle_rect = find_button_rect(&game, &state, "tree_battle_btn").unwrap();
    click_rect(
        battle_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_screen_id);
    assert_eq!(game.world.number_like(hut_id, p_max_hp), Some(155.0));

    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    for _ in 0..240 {
        step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
        if game.world.number_like(hut_id, p_level).unwrap().round() as i64 == 2 {
            break;
        }
    }
    assert_eq!(
        game.world.number_like(hut_id, p_fangs),
        Some(1.0),
        "первая победа на уровне 1 должна выдавать ровно 1 волчий клык"
    );

    // Возвращаемся в улучшения, покупаем трофейный «Деревянный дом» за 1 клык + 220 монет
    game.world.set_flag(hut_id, p_run_over, true);
    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_screen_id),
        &mut game,
        &screens,
        &mut state,
    );
    step_frame(&mut queue, &mut mouse, &mut runner, &mut game, &mut state);
    assert!(game.world.flag(ui_id, p_sel_can_buy));
    let coins_before_wood = game.world.number_like(hut_id, p_coins).unwrap();
    let buy_wood_rect = find_button_rect(&game, &state, "tree_buy_btn").unwrap();
    click_rect(
        buy_wood_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(game.world.number_like(hut_id, p_fangs), Some(0.0));
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(coins_before_wood - 220.0)
    );
    assert_eq!(game.world.number_like(hut_id, p_max_hp), Some(275.0));
    assert!(
        visible_node_ids(&game).contains(&5) && visible_node_ids(&game).contains(&11),
        "Деревянный дом должен открыть Шипы на двери (5) и ветку 2-го брата (11)"
    );

    // Покупаем Крутой кипяток (id=19) и Жаркий очаг (id=20) -> в бою перезарядка котла сокращается до 7 с
    let boil_rect = find_node_button_rect(&game, &state, 19).unwrap();
    click_rect(
        boil_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    click_rect(
        boil_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    let hearth_rect = find_node_button_rect(&game, &state, 20).unwrap();
    click_rect(
        hearth_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    click_rect(
        hearth_rect,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );

    let battle_rect2 = find_button_rect(&game, &state, "tree_battle_btn").unwrap();
    click_rect(
        battle_rect2,
        &mut queue,
        &mut mouse,
        &mut runner,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_screen_id);
    assert_eq!(game.world.number_like(hut_id, p_max_hp), Some(275.0));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(275.0));
    assert_eq!(
        game.world.number_like(cauldron_id, p_cauldron_cd_max),
        Some(7.0),
        "Жаркий очаг 1-го уровня должен сократить перезарядку котла с 8 до 7 секунд"
    );

    // Проверяем, что уровни узлов сохраняются в объектах мира
    let wood_level = game.world.ids().find_map(|id| {
        if game.world.flag(id, p_tree_node)
            && game.world.number_like(id, p_node_id)?.round() as i64 == 4
        {
            game.world.number_like(id, p_node_level)
        } else {
            None
        }
    });
    assert_eq!(wood_level, Some(1.0));
}

#[test]
fn cauldron_boil_wav_has_no_rope_creak_or_high_frequency_hiss() {
    let bytes = fs::read(three_pigs_dir().join("sounds/cauldron_boil.wav"))
        .expect("не смог прочитать sounds/cauldron_boil.wav");
    assert!(bytes.len() > 44, "WAV-файл кипения слишком короткий");
    assert_eq!(&bytes[0..4], b"RIFF");
    assert_eq!(&bytes[8..12], b"WAVE");
    let sample_rate = u32::from_le_bytes(bytes[24..28].try_into().unwrap()) as f64;
    let data_size = u32::from_le_bytes(bytes[40..44].try_into().unwrap()) as usize;
    assert_eq!(44 + data_size, bytes.len());
    let samples: Vec<f64> = bytes[44..]
        .as_chunks::<2>()
        .0
        .iter()
        .map(|&c| i16::from_le_bytes(c) as f64 / 32768.0)
        .collect();
    let dur = samples.len() as f64 / sample_rate;
    assert!(
        (dur - 0.90).abs() < 0.01,
        "ожидали чистый отрезок 0.90 с (0.75 с шаг + 0.15 с перекрытие), получено {dur:.3} с"
    );

    // Мягкие нулевые края: без щелчка в начале и конце
    assert!(
        samples[0].abs() < 1e-4,
        "ненулевой первый отсчёт: {}",
        samples[0]
    );
    assert!(
        samples[samples.len() - 1].abs() < 1e-4,
        "ненулевой последний отсчёт: {}",
        samples[samples.len() - 1]
    );

    // Отсутствие DC-смещения
    let mean = samples.iter().sum::<f64>() / samples.len() as f64;
    assert!(mean.abs() < 1e-4, "DC-смещение в cauldron_boil.wav: {mean}");

    // Спектральная проверка (DFT по полосе пузырьков 350..1000 Гц против полосы шипения/скрипа 1800..6000 Гц)
    let band_power = |freqs: &[f64]| -> f64 {
        let mut total = 0.0;
        for &f in freqs {
            let w = 2.0 * std::f64::consts::PI * f / sample_rate;
            let mut re = 0.0;
            let mut im = 0.0;
            for (i, &s) in samples.iter().enumerate() {
                let a = w * i as f64;
                re += s * a.cos();
                im += s * a.sin();
            }
            total += (re * re + im * im) / (samples.len() as f64 * samples.len() as f64);
        }
        total / freqs.len() as f64
    };
    let bubble_freqs: Vec<f64> = (0..14).map(|k| 350.0 + k as f64 * 50.0).collect();
    let noise_freqs: Vec<f64> = (0..22).map(|k| 1800.0 + k as f64 * 200.0).collect();
    let bubble_p = band_power(&bubble_freqs);
    let noise_p = band_power(&noise_freqs);
    assert!(
        bubble_p > 1e-9,
        "в файле нет полезной энергии пузырьков кипения"
    );
    let suppression_db = 10.0 * (bubble_p / noise_p.max(1e-18)).log10();
    assert!(
        suppression_db >= 30.0,
        "посторонний высокочастотный шум/скрип подавлен недостаточно: {suppression_db:.1} дБ (bubble={bubble_p:.3e}, noise={noise_p:.3e})"
    );
}

#[test]
fn wave_one_cannot_be_cleared_without_upgrades_and_waves_scale_by_fifty_percent() {
    // 1. Старт игры без улучшений: ни без котла, ни при любом моменте нажатия котла
    //    (и немедленном повторном нажатии после перезарядки) нельзя пройти первую волну.
    let cast_times_sec: [Option<f64>; 12] = [
        None,
        Some(4.5),
        Some(5.5),
        Some(6.5),
        Some(7.5),
        Some(8.5),
        Some(9.5),
        Some(10.5),
        Some(11.5),
        Some(12.5),
        Some(13.5),
        Some(14.5),
    ];
    let mut best_run1_coins = 0.0_f64;

    for cast_opt in cast_times_sec {
        let (mut game, _screens, warnings, _image_names) = load_three_pigs();
        assert_eq!(warnings, Vec::new(), "{warnings:?}");

        let p_hut = prop(&game, "hut");
        let p_wave = prop(&game, "wave");
        let p_coins = prop(&game, "coins");
        let p_hut_collapsing = prop(&game, "hut_collapsing");
        let p_cauldron = prop(&game, "cauldron");
        let p_ready = prop(&game, "cauldron_ready");

        let hut_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_hut))
            .expect("хижина не найдена");
        let cauldron_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_cauldron))
            .expect("чугунок не найден");

        let mut casts = 0usize;
        let mut collapsed = false;
        for step in 1..=2400 {
            let t = step as f64 / 60.0;
            if let Some(first_t) = cast_opt
                && game.world.flag(cauldron_id, p_ready)
                && ((casts == 0 && t >= first_t) || casts >= 1)
            {
                game.run_screen_function("use_cauldron", None, "test");
                casts += 1;
            }
            game.step(StepInput::empty());
            if let Some(error) = game.code_error() {
                panic!("ошибка Lua: {}", error.message);
            }
            let wave = game.world.number_like(hut_id, p_wave).unwrap().round() as i64;
            assert_eq!(
                wave, 1,
                "без улучшений при тайминге котла {cast_opt:?} удалось пройти 1-ю волну на шаге {step}"
            );
            if game.world.flag(hut_id, p_hut_collapsing) {
                collapsed = true;
                break;
            }
        }
        assert!(
            collapsed,
            "при тайминге котла {cast_opt:?} без улучшений хижина не рухнула на 1-й волне"
        );
        let coins = game.world.number_like(hut_id, p_coins).unwrap_or(0.0);
        best_run1_coins = best_run1_coins.max(coins);
    }
    assert!(
        best_run1_coins >= 25.0,
        "даже при удачном котле на первом проигранном забеге должно хватать на «Крепкий шалаш» (25 монет), вышло {best_run1_coins}"
    );

    let mut wave_stats: Vec<(usize, f64, f64)> = Vec::new();
    for target_wave in 1..=5 {
        let (mut game, _screens, warnings, _image_names) = load_three_pigs();
        assert_eq!(warnings, Vec::new(), "{warnings:?}");
        let p_hut = prop(&game, "hut");
        let p_hp = prop(&game, "hp");
        let p_max_hp = prop(&game, "max_hp");
        let p_wave = prop(&game, "wave");
        let p_wave_remaining = prop(&game, "wave_remaining");
        let p_boss_remaining = prop(&game, "wave_boss_remaining");
        let p_wave_pause = prop(&game, "wave_pause");
        let p_wolf = prop(&game, "wolf");
        let p_wolf_id = prop(&game, "wolf_id");
        let p_damage = prop(&game, "damage");
        let p_pig = prop(&game, "pig");
        let p_shoot_cd = prop(&game, "shoot_cooldown");

        let hut_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_hut))
            .expect("хижина не найдена");
        let pig_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_pig))
            .expect("поросёнок не найден");
        game.world.set_number(hut_id, p_max_hp, 100000.0);
        game.world.set_number(hut_id, p_hp, 100000.0);

        if target_wave > 1 {
            game.world
                .set_number(hut_id, p_wave, (target_wave - 1) as f64);
            game.world.set_number(hut_id, p_wave_remaining, 0.0);
            game.world.set_number(hut_id, p_boss_remaining, 0.0);
            game.world.set_number(hut_id, p_wave_pause, 0.02);
        }

        let mut seen_ids = BTreeSet::new();
        let mut total_hp = 0.0_f64;
        let mut total_power = 0.0_f64;
        for _ in 0..2400 {
            game.world.set_number(pig_id, p_shoot_cd, 9.0);
            game.step(StepInput::empty());
            if let Some(error) = game.code_error() {
                panic!("ошибка Lua на волне {target_wave}: {}", error.message);
            }
            let cur_wave = game.world.number_like(hut_id, p_wave).unwrap().round() as i64;
            if cur_wave > target_wave as i64 {
                break;
            }
            if cur_wave == target_wave as i64 {
                for id in game.world.ids() {
                    if game.world.flag(id, p_wolf) {
                        let wid = game.world.number_like(id, p_wolf_id).unwrap().round() as i64;
                        if seen_ids.insert(wid) {
                            let hp = game.world.number_like(id, p_max_hp).unwrap();
                            let dmg = game.world.number_like(id, p_damage).unwrap();
                            total_hp += hp;
                            total_power += hp * dmg;
                        }
                    }
                }
                let rem = game.world.number_like(hut_id, p_wave_remaining).unwrap();
                let boss_rem = game.world.number_like(hut_id, p_boss_remaining).unwrap();
                if rem <= 0.0 && boss_rem <= 0.0 {
                    break;
                }
            }
        }
        assert!(
            !seen_ids.is_empty() && total_hp > 0.0 && total_power > 0.0,
            "на волне {target_wave} не заспавнились волки"
        );
        wave_stats.push((seen_ids.len(), total_hp, total_power));
    }

    for i in 0..4 {
        let (_, hp0, p0) = wave_stats[i];
        let (_, hp1, p1) = wave_stats[i + 1];
        let hp_ratio = hp1 / hp0;
        let power_ratio = p1 / p0;
        let hp_bounds = if i == 3 { 1.50..=2.40 } else { 1.20..=1.80 };
        assert!(
            hp_bounds.contains(&hp_ratio),
            "прирост суммарного HP волны {} -> {} вышел за диапазон {hp_bounds:?}: {hp_ratio:.2}x (было {hp0}, стало {hp1})",
            i + 1,
            i + 2
        );
        assert!(
            power_ratio >= 1.30,
            "мощность волны {} -> {} выросла слишком слабо: {power_ratio:.2}x ({wave_stats:?})",
            i + 1,
            i + 2
        );
    }
    let first_hp = wave_stats[0].1;
    let last_hp = wave_stats[4].1;
    assert!(
        last_hp / first_hp >= 4.5,
        "5-я волна должна быть минимум в 4.5 раза толще 1-й по суммарному HP: {:.2}x ({wave_stats:?})",
        last_hp / first_hp
    );

    // 3. После покупки первых улучшений (Крепкий шалаш + Увесистые камни 1) 1-я волна проходится,
    //    а с монетной прокачкой 1-го уровня (без клыков) проходится весь 1-й уровень до 1-го клыка.
    let (mut game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    let p_hut = prop(&game, "hut");
    let p_coins = prop(&game, "coins");
    let p_wave = prop(&game, "wave");
    let p_level = prop(&game, "level");
    let p_fangs = prop(&game, "fangs");
    let p_cauldron = prop(&game, "cauldron");
    let p_ready = prop(&game, "cauldron_ready");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_boss = prop(&game, "wolf_boss");
    let p_boss_state = prop(&game, "boss_state");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина не найдена");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui не найден");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок не найден");

    let buy_node = |g: &mut Game, node_id: i64, times: usize| {
        g.world.set_number(ui_id, p_sel_index, node_id as f64);
        for _ in 0..times {
            g.run_screen_function("buy_selected_upgrade", None, "test");
            if let Some(error) = g.code_error() {
                panic!("ошибка Lua при покупке узла {node_id}: {}", error.message);
            }
        }
    };

    // Покупаем Шалаш (1) + Увесистые камни 1 (25) = 60 монет и проходим 1-ю волну
    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    buy_node(&mut game, 1, 1);
    buy_node(&mut game, 25, 1);
    game.run_screen_function("restart_run", None, "test");

    let mut cleared_wave1_with_early_upg = false;
    for _ in 0..2400 {
        let in_zone = game
            .world
            .ids()
            .filter(|&id| {
                game.world.flag(id, p_wolf)
                    && game
                        .world
                        .vec2(id, property::POSITION)
                        .is_some_and(|p| p[0] <= 18.2 && p[1] >= 6.8 && p[1] <= 11.4)
            })
            .count();
        if game.world.flag(cauldron_id, p_ready) && in_zone >= 3 {
            game.run_screen_function("use_cauldron", None, "test");
        }
        game.step(StepInput::empty());
        if game.world.number_like(hut_id, p_wave).unwrap().round() as i64 >= 2 {
            cleared_wave1_with_early_upg = true;
            break;
        }
    }
    assert!(
        cleared_wave1_with_early_upg,
        "с «Крепким шалашом» и «Увесистыми камнями 1» 1-я волна должна стать проходимой"
    );

    // Докупаем монетные узлы 1-го уровня (без единого клыка!) и проходим все 5 волн до 2-го уровня
    game.world.set_number(hut_id, p_coins, 10000.0);
    buy_node(&mut game, 2, 3);
    buy_node(&mut game, 3, 3);
    buy_node(&mut game, 19, 3);
    buy_node(&mut game, 20, 3);
    buy_node(&mut game, 21, 2);
    buy_node(&mut game, 25, 2);
    buy_node(&mut game, 26, 3);
    buy_node(&mut game, 27, 2);
    buy_node(&mut game, 28, 2);
    game.run_screen_function("restart_run", None, "test");

    let mut cleared_level1 = false;
    for _ in 0..10800 {
        let in_zone = game
            .world
            .ids()
            .filter(|&id| {
                game.world.flag(id, p_wolf)
                    && game
                        .world
                        .vec2(id, property::POSITION)
                        .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
            })
            .count();
        let boss_inhaling = game.world.ids().any(|id| {
            game.world.flag(id, p_wolf)
                && game.world.flag(id, p_wolf_boss)
                && game.world.text(id, p_boss_state) == Some("inhale")
                && game
                    .world
                    .vec2(id, property::POSITION)
                    .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
        });
        if game.world.flag(cauldron_id, p_ready) && (in_zone >= 4 || boss_inhaling) {
            game.run_screen_function("use_cauldron", None, "test");
        }
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua при прохождении 1-го уровня: {}", error.message);
        }
        if game.world.number_like(hut_id, p_level).unwrap().round() as i64 >= 2 {
            cleared_level1 = true;
            break;
        }
    }
    assert!(
        cleared_level1,
        "при полной монетной прокачке 1-го уровня (без клыков) все 5 волн должны быть проходимы (wave={:?}, level={:?}, hut_hp={:?}, run_lost={}, wolves={})",
        game.world.number_like(hut_id, p_wave),
        game.world.number_like(hut_id, p_level),
        game.world.number_like(hut_id, prop(&game, "hp")),
        game.world.flag(hut_id, prop(&game, "run_lost")),
        game.world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .count(),
    );
    assert_eq!(
        game.world.number_like(hut_id, p_fangs),
        Some(1.0),
        "за прохождение 1-го уровня должен выдаваться 1 волчий клык"
    );
}

#[test]
fn victory_screen_shows_rewards_fang_badge_sound_and_transitions_to_next_level_and_upgrades() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let game_id = screen_id_by_name(&screens, "game");
    let upgrades_id = screen_id_by_name(&screens, "upgrades");
    let viewport = [1920.0_f32, 1080.0];

    let mut state = ScreenState::from_config(&screens);
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();

    let click_at = |x: f32,
                    y: f32,
                    queue: &mut UiQueue,
                    mouse: &mut MouseState,
                    game: &mut Game,
                    state: &mut ScreenState| {
        queue.push_mouse_move(x, y);
        queue.push_mouse_down();
        queue.push_mouse_up();
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
    };

    let find_img = |name: &str, game: &Game, state: &ScreenState| -> Option<[f32; 4]> {
        let sid = state.active();
        let parts = screen_layout(&screens.screens[sid], sid, &game.world, state, viewport);
        parts.into_iter().find_map(|p| {
            let Part::Element(placed) = p else {
                return None;
            };
            let matched = match placed.element {
                Element::Panel {
                    fill: PanelFill::Fixed(Fill::Image { image, .. }),
                    ..
                } => image_names[*image] == name,
                Element::Button {
                    fill: Fill::Image { image, .. },
                    ..
                } => image_names[*image] == name,
                _ => false,
            };
            matched.then_some(placed.rect)
        })
    };

    let collect_labels = |game: &Game, state: &ScreenState| -> Vec<String> {
        let sid = state.active();
        let parts = screen_layout(&screens.screens[sid], sid, &game.world, state, viewport);
        parts
            .into_iter()
            .filter_map(|p| {
                let Part::Element(placed) = p else {
                    return None;
                };
                if let Element::Label { text, .. } = placed.element {
                    Some(format_text_for(
                        text,
                        &game.world,
                        &game.properties,
                        placed.object,
                    ))
                } else {
                    None
                }
            })
            .collect()
    };

    // Старт игры с главного меню
    let play_rect = find_img("menu_play_btn", &game, &state).expect("кнопка ИГРАТЬ");
    click_at(
        play_rect[0] + play_rect[2] * 0.5,
        play_rect[1] + play_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_id);

    let p_hut = prop(&game, "hut");
    let p_wolf = prop(&game, "wolf");
    let p_hp = prop(&game, "hp");
    let p_level = prop(&game, "level");
    let p_cleared_level = prop(&game, "cleared_level");
    let p_wave = prop(&game, "wave");
    let p_wave_remaining = prop(&game, "wave_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_run_over = prop(&game, "run_over");
    let p_run_won = prop(&game, "run_won");
    let p_run_lost = prop(&game, "run_lost");
    let p_run_fang_won = prop(&game, "run_fang_won");
    let p_run_coins = prop(&game, "run_coins");
    let p_run_wolves = prop(&game, "run_wolves");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_paused = prop(&game, "paused");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");

    let level_win_sound_id = sound_names
        .iter()
        .position(|s| s == "level_win")
        .expect("звук level_win должен быть объявлен в game.json");

    // Имитируем завершение 5-й волны 1-го уровня с добытыми монетами и волками
    game.world.set_number(hut_id, p_coins, 145.0);
    game.world.set_number(hut_id, p_run_coins, 95.0);
    game.world.set_number(hut_id, p_run_wolves, 19.0);
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.0);
    let live_ids: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    for id in live_ids {
        game.world.set_number(id, p_hp, 0.0);
    }

    let mut saw_victory_sound = false;
    let mut reached_victory = false;
    for _ in 0..160 {
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на пути к победе: {}", error.message);
        }
        if game.sound_window().mark(level_win_sound_id) {
            saw_victory_sound = true;
        }
        if game.world.flag(hut_id, p_run_won) {
            reached_victory = true;
            break;
        }
    }
    assert!(
        reached_victory,
        "после 5-й волны должен открыться экран победы"
    );
    assert!(saw_victory_sound, "при победе должен прозвучать level_win");

    // Проматываем докрутку счётчиков на экране победы
    for _ in 0..45 {
        game.step(StepInput::empty());
    }

    assert!(game.world.flag(hut_id, p_run_over));
    assert!(game.world.flag(hut_id, p_run_won));
    assert!(!game.world.flag(hut_id, p_run_lost));
    assert!(game.world.flag(hut_id, p_run_fang_won));
    assert_eq!(game.world.number_like(hut_id, p_cleared_level), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_fangs), Some(1.0));

    // Видимые элементы: панель победы, +1 КЛЫК, ДАЛЬШЕ, УЛУЧШЕНИЯ; элементы поражения и котёл скрыты
    assert!(find_img("victory_panel", &game, &state).is_some());
    assert!(find_img("victory_fang_badge", &game, &state).is_some());
    let next_rect = find_img("victory_next_btn", &game, &state).expect("кнопка ДАЛЬШЕ");
    let upg_rect = find_img("defeat_upgrades_btn", &game, &state).expect("кнопка УЛУЧШЕНИЯ");
    assert!(find_img("defeat_panel", &game, &state).is_none());
    assert!(find_img("defeat_retry_btn", &game, &state).is_none());
    assert!(find_img("defeat_record_badge", &game, &state).is_none());
    assert!(find_img("cauldron_btn", &game, &state).is_none());
    assert!(find_img("cauldron_btn_cd", &game, &state).is_none());

    let labels = collect_labels(&game, &state);
    assert!(labels.iter().any(|t| t == "+515"), "итог монет: {labels:?}");
    assert!(labels.iter().any(|t| t == "Всего в копилке: 565"));
    assert!(
        labels.iter().any(|t| t == "Пройден уровень: 1"),
        "пройденный уровень 1: {labels:?}"
    );
    assert!(
        labels.iter().any(|t| t == "Побеждено волков: 19"),
        "побеждённые волки: {labels:?}"
    );

    // Во время экрана победы Escape не ставит паузу
    game.run_screen_function("toggle_pause", None, "test");
    assert!(!game.world.flag(hut_id, p_paused));

    // Клик по УЛУЧШЕНИЯ ведёт на дерево развития с кнопкой «В БОЙ · УР. 2» и клыком
    click_at(
        upg_rect[0] + upg_rect[2] * 0.5,
        upg_rect[1] + upg_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), upgrades_id);
    let upg_labels = collect_labels(&game, &state);
    assert!(
        upg_labels.iter().any(|t| t == "В БОЙ · УР. 2"),
        "на экране улучшений после победы на 1-м уровне должно быть «В БОЙ · УР. 2»: {upg_labels:?}"
    );
    assert!(
        find_img("tree_fang_plaque", &game, &state).is_some(),
        "после получения клыка должна показаться плашка клыков"
    );

    // Кнопка «В БОЙ · УР. 2» запускает чистый 2-й уровень 1-ю волну
    let battle_rect = find_img("tree_battle_btn", &game, &state).expect("кнопка В БОЙ");
    click_at(
        battle_rect[0] + battle_rect[2] * 0.5,
        battle_rect[1] + battle_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_id);
    assert!(!game.world.flag(hut_id, p_run_over));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_run_coins), Some(0.0));

    // Победа на 2-м уровне и переход по кнопке «ДАЛЬШЕ» сразу на 3-й уровень
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.0);
    let live2: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    for id in live2 {
        game.world.set_number(id, p_hp, 0.0);
    }
    for _ in 0..160 {
        game.step(StepInput::empty());
        if game.world.flag(hut_id, p_run_won) {
            break;
        }
    }
    assert!(game.world.flag(hut_id, p_run_won));
    assert_eq!(game.world.number_like(hut_id, p_cleared_level), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(3.0));
    assert_eq!(game.world.number_like(hut_id, p_fangs), Some(2.0));
    assert_eq!(game.world.number_like(hut_id, p_coins), Some(565.0));

    click_at(
        next_rect[0] + next_rect[2] * 0.5,
        next_rect[1] + next_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert!(!game.world.flag(hut_id, p_run_over));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(3.0));
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(1.0));
}

#[test]
fn background_music_switches_between_menu_and_battle_and_respects_volume_setting() {
    let (mut game, screens, warnings, _image_names, _sound_names) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let menu_id = screen_id_by_name(&screens, "menu");
    let settings_id = screen_id_by_name(&screens, "settings");
    let game_id = screen_id_by_name(&screens, "game");
    let upgrades_id = screen_id_by_name(&screens, "upgrades");

    let menu_music = screens.screens[menu_id]
        .music
        .expect("на экране menu должна быть музыка");
    let game_music = screens.screens[game_id]
        .music
        .expect("на экране game должна быть музыка");
    assert_ne!(
        menu_music, game_music,
        "в меню и в бою должны играть разные треки"
    );
    assert_eq!(screens.screens[settings_id].music, Some(menu_music));
    assert_eq!(screens.screens[upgrades_id].music, Some(menu_music));

    let mut state = ScreenState::from_config(&screens);
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();
    let viewport = [1920.0_f32, 1080.0];

    screens::write_sound_frame(&mut game, &screens, &state);
    assert!(
        game.sound_window().sound_enabled(),
        "звук включён по умолчанию"
    );
    assert_eq!(
        game.sound_window().music(),
        Some(menu_music),
        "в меню играет трек menu"
    );
    assert_eq!(
        game.sound_window().music_volume(),
        100,
        "громкость музыки по умолчанию 100"
    );

    // Переходим в бой по Enter -> играет боевой трек
    queue.push_key_down("Enter");
    queue.push_key_up("Enter");
    screens::process_ui_queue(
        &mut queue, &mut mouse, &mut game, &screens, &mut state, viewport,
    );
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        Some(game_music),
        "в бою должен включиться трек game"
    );

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_paused = prop(&game, "paused");
    let p_wave = prop(&game, "wave");
    let p_wave_rem = prop(&game, "wave_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_wolf = prop(&game, "wolf");
    let p_run_won = prop(&game, "run_won");
    let game_settings_id = screen_id_by_name(&screens, "game_settings");
    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");

    // Обрушение дома глушит боевую музыку; пауза и переход в настройки во время обрушения её не возвращают
    game.world.set_number(hut_id, p_hp, 0.0);
    game.step(StepInput::empty());
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        None,
        "при обрушении дома боевая музыка должна стихнуть"
    );

    game.run_screen_function("toggle_pause", None, "test");
    assert!(
        game.world.flag(hut_id, p_paused),
        "во время обрушения хижины пауза должна работать"
    );

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(game_settings_id),
        &mut game,
        &screens,
        &mut state,
    );
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        None,
        "настройки во время обрушения хижины не должны возвращать боевую музыку"
    );

    screens::apply_command(
        screens::ButtonCommand::Resume,
        &mut game,
        &screens,
        &mut state,
    );
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        None,
        "возврат из настроек во время паузы при обрушении хижины должен сразу сохранять тишину"
    );
    game.run_screen_function("toggle_pause", None, "test");

    // Повторный забег возвращает боевую музыку
    game.run_screen_function("restart_run", None, "test");
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        Some(game_music),
        "restart_run должен снова включить боевую музыку"
    );

    // Победа в уровне глушит боевую музыку
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.0);
    let live_ids: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    for id in live_ids {
        game.world.set_number(id, p_hp, 0.0);
    }
    for _ in 0..160 {
        game.step(StepInput::empty());
        if game.world.flag(hut_id, p_run_won) {
            break;
        }
    }
    assert!(
        game.world.flag(hut_id, p_run_won),
        "должна наступить победа"
    );
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        None,
        "при победе боевая музыка должна стихнуть"
    );

    // Переход в улучшения сбрасывает тишину и включает музыку меню
    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_id),
        &mut game,
        &screens,
        &mut state,
    );
    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(
        game.sound_window().music(),
        Some(menu_music),
        "в улучшениях после победы должна играть музыка меню"
    );
}

#[test]
fn stone_bounce_is_weakened_to_nearby_single_partial_hit_without_knockback() {
    let (mut game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_coins = prop(&game, "coins");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_speed = prop(&game, "speed");
    let p_wave_remaining = prop(&game, "wave_remaining");
    let p_stone = prop(&game, "stone");
    let p_is_bounce = prop(&game, "is_bounce");
    let p_damage = prop(&game, "damage");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    // Покупаем путь до «Отскок камня» 1-го уровня (center_hut, p1_1_stones=1 -> урон камня 2, p1_2_band=1, p1_4_bounce=1)
    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    for node_id in [1, 25, 26, 28] {
        game.world.set_number(ui_id, p_sel_index, node_id as f64);
        game.run_screen_function("buy_selected_upgrade", None, "test");
    }
    game.run_screen_function("restart_run", None, "test");

    // Ждём появления 3 волков, останавливаем их и расставляем:
    // волк A на x=22.0 (цель), волк B рядом на x=24.0 (в пределах 3.2), волк C далеко на x=29.0
    let mut wolves: Vec<u32> = Vec::new();
    for _ in 0..300 {
        game.step(StepInput::empty());
        wolves = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect();
        if wolves.len() >= 3 {
            break;
        }
    }
    assert!(wolves.len() >= 3, "не дождались 3 волков");
    game.world.set_number(hut_id, p_wave_remaining, 0.0);
    let (wa, wb, wc) = (wolves[0], wolves[1], wolves[2]);
    for &id in &wolves[3..] {
        game.world.set_number(id, p_hp, 0.0);
    }
    for (id, x) in [(wa, 22.0), (wb, 24.0), (wc, 29.0)] {
        game.world.set_vec2(id, property::POSITION, [x, 9.5]);
        game.world.set_number(id, p_speed, 0.0);
        game.world.set_number(id, p_max_hp, 20.0);
        game.world.set_number(id, p_hp, 20.0);
    }
    // Убираем уже летящие камни
    let stray: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_stone))
        .collect();
    for id in stray {
        game.world.set_number(id, p_wolf_id, 0.0);
        game.world.set_number(id, p_damage, 0.0);
    }

    let mut saw_bounce_stone = false;
    let mut bounce_stone_dmg = None;
    let mut bounce_hit_wb = false;
    for _ in 0..160 {
        game.step(StepInput::empty());
        if let Some(err) = game.code_error() {
            panic!("ошибка Lua: {}", err.message);
        }
        for id in game.world.ids() {
            if game.world.flag(id, p_stone) && game.world.flag(id, p_is_bounce) {
                saw_bounce_stone = true;
                bounce_stone_dmg = game.world.number_like(id, p_damage);
            }
        }
        if game.world.number_like(wb, p_hp).unwrap() < 20.0 {
            bounce_hit_wb = true;
            break;
        }
    }
    assert!(
        saw_bounce_stone,
        "камень должен отскочить в соседа рядом (2 клетки <= 3.2)"
    );
    assert_eq!(
        bounce_stone_dmg,
        Some(0.5),
        "на 1-м уровне отскок должен наносить ровно 25% от урона камня (0.5 из 2.0)"
    );
    assert!(bounce_hit_wb, "отскочивший камень должен задеть волка B");
    assert!(
        (game.world.number_like(wb, p_hp).unwrap() - 19.5).abs() < 1e-6,
        "волк B должен потерять ровно 0.5 HP от отскока, осталось {:?}",
        game.world.number_like(wb, p_hp)
    );
    assert!(
        (game.world.vec2(wb, property::POSITION).unwrap()[0] - 24.0).abs() < 1e-6,
        "отскок не должен отталкивать соседа назад"
    );
    assert_eq!(
        game.world.number_like(wc, p_hp),
        Some(20.0),
        "дальний волк C не должен получать отскок"
    );

    // Если соседа ближе 3.2 клеток нет, отскок вообще не создаётся
    game.world.set_vec2(wa, property::POSITION, [20.0, 9.5]);
    game.world.set_vec2(wb, property::POSITION, [26.0, 9.5]);
    game.world.set_number(wa, p_hp, 20.0);
    game.world.set_number(wb, p_hp, 20.0);
    let mut saw_far_bounce = false;
    for _ in 0..140 {
        game.step(StepInput::empty());
        if game
            .world
            .ids()
            .any(|id| game.world.flag(id, p_stone) && game.world.flag(id, p_is_bounce))
        {
            saw_far_bounce = true;
            break;
        }
    }
    assert!(
        !saw_far_bounce,
        "при расстоянии 6 клеток (> 3.2) камень не должен отскакивать"
    );
}

#[test]
fn brute_wolves_spawn_from_wave_four_with_heavy_stats_and_animations() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_wolf = prop(&game, "wolf");
    let p_brute = prop(&game, "wolf_brute");
    let p_dying = prop(&game, "wolf_dying");
    let p_corpse = prop(&game, "wolf_corpse");
    let p_attacking = prop(&game, "attacking");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_damage = prop(&game, "damage");
    let p_speed = prop(&game, "speed");
    let p_reward = prop(&game, "reward");
    let p_wave = prop(&game, "wave");
    let p_wave_rem = prop(&game, "wave_remaining");
    let p_brutes_rem = prop(&game, "wave_brutes_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_pig = prop(&game, "pig");
    let p_shoot_cd = prop(&game, "shoot_cooldown");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");

    let expected_brutes = [(1, 0usize), (2, 0), (3, 0), (4, 1), (5, 2)];
    for (wave_num, expected) in expected_brutes {
        // Очищаем поле и запускаем нужную волну через паузу между волнами
        let to_del: Vec<_> = game
            .world
            .ids()
            .filter(|&id| {
                game.world.flag(id, p_wolf)
                    || game.world.flag(id, p_dying)
                    || game.world.flag(id, p_corpse)
            })
            .collect();
        for id in to_del {
            game.world.delete(id);
        }
        game.world.set_number(hut_id, p_hp, 10_000.0);
        game.world.set_number(hut_id, p_max_hp, 10_000.0);
        if wave_num == 1 {
            game.world.set_number(hut_id, p_wave, 1.0);
            game.world.set_number(hut_id, p_wave_rem, 8.0);
            game.world.set_number(hut_id, p_brutes_rem, 0.0);
            game.world.set_number(hut_id, p_wave_pause, 0.0);
        } else {
            game.world.set_number(hut_id, p_wave, (wave_num - 1) as f64);
            game.world.set_number(hut_id, p_wave_rem, 0.0);
            game.world.set_number(hut_id, p_brutes_rem, 0.0);
            game.world.set_number(hut_id, p_wave_pause, 0.05);
        }

        let mut seen_brutes = BTreeSet::new();
        let mut normal_hp = None;
        let mut brute_hp = None;
        let mut normal_dmg = None;
        let mut brute_dmg = None;
        let mut normal_spd = None;
        let mut brute_spd = None;
        let mut normal_reward = None;
        let mut brute_reward = None;
        let mut saw_brute_run = false;

        for _ in 0..2400 {
            // Замораживаем поросёнка, чтобы все волки волны успели заспавниться и не умерли
            game.world.set_number(pig_id, p_shoot_cd, 9.0);
            game.step(StepInput::empty());
            if let Some(error) = game.code_error() {
                panic!("ошибка Lua на волне {wave_num}: {}", error.message);
            }
            for id in game.world.ids() {
                if !game.world.flag(id, p_wolf) {
                    continue;
                }
                let wid = game.world.number_like(id, p_wolf_id).unwrap_or(0.0).round() as i64;
                if game.world.flag(id, p_brute) {
                    seen_brutes.insert(wid);
                    brute_hp = brute_hp.or(game.world.number_like(id, p_max_hp));
                    brute_dmg = brute_dmg.or(game.world.number_like(id, p_damage));
                    brute_spd = brute_spd.or(game.world.number_like(id, p_speed));
                    brute_reward = brute_reward.or(game.world.number_like(id, p_reward));
                    if game
                        .world
                        .image(id, property::IMAGE)
                        .is_some_and(|img| image_names[img] == "brute_run")
                    {
                        saw_brute_run = true;
                    }
                } else {
                    normal_hp = normal_hp.or(game.world.number_like(id, p_max_hp));
                    normal_dmg = normal_dmg.or(game.world.number_like(id, p_damage));
                    normal_spd = normal_spd.or(game.world.number_like(id, p_speed));
                    normal_reward = normal_reward.or(game.world.number_like(id, p_reward));
                }
            }
            let cur_wave = game
                .world
                .number_like(hut_id, p_wave)
                .unwrap_or(0.0)
                .round() as usize;
            let rem = game.world.number_like(hut_id, p_wave_rem).unwrap_or(1.0);
            if cur_wave == wave_num && rem <= 0.0 {
                break;
            }
        }

        assert_eq!(
            seen_brutes.len(),
            expected,
            "на {wave_num}-й волне 1-го уровня ожидалось {expected} больших волков, а вышло {}",
            seen_brutes.len()
        );
        if expected > 0 {
            assert!(
                saw_brute_run,
                "большой волк должен бежать со спрайтом brute_run"
            );
            assert!(
                brute_hp.unwrap() >= normal_hp.unwrap() * 3.0,
                "HP большого волка ({brute_hp:?}) должно быть >= 3x обычного ({normal_hp:?})"
            );
            assert!(
                brute_dmg.unwrap() > normal_dmg.unwrap(),
                "урон большого волка ({brute_dmg:?}) должен превышать обычный ({normal_dmg:?})"
            );
            assert!(
                brute_spd.unwrap() < normal_spd.unwrap(),
                "большой волк ({brute_spd:?}) должен идти медленнее обычного ({normal_spd:?})"
            );
            assert!(
                brute_reward.unwrap() >= normal_reward.unwrap() * 3.0,
                "награда за большого волка ({brute_reward:?}) должна быть >= 3x обычного ({normal_reward:?})"
            );
        }
    }

    // Доводим одного большого волка с 5-й волны до атаки и затем проверяем анимацию brute_death -> corpse
    let brute_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wolf) && game.world.flag(id, p_brute))
        .expect("живой большой волк на 5-й волне");
    let mut saw_brute_attack = false;
    for _ in 0..1200 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if game.world.flag(brute_id, p_attacking)
            && game
                .world
                .image(brute_id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "brute_attack")
        {
            saw_brute_attack = true;
            break;
        }
    }
    assert!(
        saw_brute_attack,
        "большой волк у хижины должен перейти на brute_attack"
    );

    game.world.set_number(brute_id, p_hp, 0.0);
    let mut saw_brute_death = false;
    let mut became_corpse = false;
    for _ in 0..120 {
        game.step(StepInput::empty());
        if game.world.flag(brute_id, p_dying)
            && game
                .world
                .image(brute_id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "brute_death")
        {
            saw_brute_death = true;
        }
        if game.world.flag(brute_id, p_corpse) {
            became_corpse = true;
            break;
        }
    }
    assert!(
        saw_brute_death,
        "убитый большой волк должен проигрывать brute_death"
    );
    assert!(
        became_corpse,
        "после brute_death большой волк должен стать трупом"
    );
}

#[test]
fn level_one_boss_blower_inhales_blows_straw_gets_scalded_and_dies() {
    let (mut game, screens, warnings, image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_cauldron = prop(&game, "cauldron");
    let p_ready = prop(&game, "cauldron_ready");
    let p_wolf = prop(&game, "wolf");
    let p_brute = prop(&game, "wolf_brute");
    let p_boss = prop(&game, "wolf_boss");
    let p_boss_state = prop(&game, "boss_state");
    let p_dying = prop(&game, "wolf_dying");
    let p_corpse = prop(&game, "wolf_corpse");
    let p_show_bar = prop(&game, "show_bar");
    let p_splinter = prop(&game, "splinter");
    let p_vx = prop(&game, "vx");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_damage = prop(&game, "damage");
    let p_reward = prop(&game, "reward");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_wave_rem = prop(&game, "wave_remaining");
    let p_brutes_rem = prop(&game, "wave_brutes_remaining");
    let p_boss_rem = prop(&game, "wave_boss_remaining");
    let p_wave_pause = prop(&game, "wave_pause");
    let p_run_won = prop(&game, "run_won");
    let p_shoot_cd = prop(&game, "shoot_cooldown");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_wolf_id = prop(&game, "wolf_id");

    let boss_inhale_sound = sound_names
        .iter()
        .position(|s| s == "boss_inhale")
        .expect("звук boss_inhale");
    let boss_blow_sound = sound_names
        .iter()
        .position(|s| s == "boss_blow")
        .expect("звук boss_blow");
    let hut_hit_sound = sound_names
        .iter()
        .position(|s| s == "hut_hit")
        .expect("звук hut_hit");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("чугунок");

    // 1. В волнах 1..4 уровня 1 босс не назначен, а в 5-й волне выходит 2 больших волка + 1 босс
    assert_eq!(game.world.number_like(hut_id, p_boss_rem), Some(0.0));
    game.world.set_number(hut_id, p_max_hp, 1000.0);
    game.world.set_number(hut_id, p_hp, 1000.0);
    game.world.set_number(hut_id, p_wave, 4.0);
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    game.world.set_number(hut_id, p_brutes_rem, 0.0);
    game.world.set_number(hut_id, p_boss_rem, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.02);

    let mut seen_brutes = BTreeSet::new();
    let mut boss_id = None;
    for _ in 0..2400 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua в 5-й волне: {}", error.message);
        }
        for id in game.world.ids() {
            if !game.world.flag(id, p_wolf) {
                continue;
            }
            if game.world.flag(id, p_brute) {
                let wid = game.world.number_like(id, p_wolf_id).unwrap_or(0.0).round() as i64;
                seen_brutes.insert(wid);
            }
            if game.world.flag(id, p_boss) {
                boss_id = Some(id);
            }
        }
        if boss_id.is_some() {
            break;
        }
    }
    let boss_id = boss_id.expect("в конце 5-й волны 1-го уровня должен появиться Волк-Сдуватель");
    assert_eq!(
        seen_brutes.len(),
        2,
        "в 5-й волне рядом с боссом должно быть 2 больших волка"
    );
    assert_eq!(game.world.number_like(hut_id, p_boss_rem), Some(0.0));
    assert!(
        game.world.flag(boss_id, p_show_bar),
        "у босса сразу видна полоска здоровья"
    );
    assert_eq!(game.world.text(boss_id, p_boss_state), Some("walk"));
    assert!(
        game.world
            .image(boss_id, property::IMAGE)
            .is_some_and(|img| image_names[img] == "boss_walk"),
        "при появлении босс должен идти со спрайтом boss_walk"
    );
    let boss_max_hp = game.world.number_like(boss_id, p_max_hp).unwrap();
    let boss_dmg = game.world.number_like(boss_id, p_damage).unwrap();
    let boss_reward = game.world.number_like(boss_id, p_reward).unwrap();
    assert!(
        boss_max_hp >= 95.0,
        "босс должен иметь высокий запас HP: {boss_max_hp}"
    );
    assert!(
        boss_dmg >= 32.0,
        "дутьё босса должно наносить сильный урон: {boss_dmg}"
    );
    assert!(
        boss_reward >= 35.0,
        "награда за босса должна быть щедрой: {boss_reward}"
    );

    // Убираем остальных волков, чтобы изолированно проверить босса; уровень НЕ должен закончиться победой
    let others: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf) && id != boss_id)
        .collect();
    for id in others {
        game.world.delete(id);
    }

    // Проверяем, что над боссом рисуется именно его крупная полоска здоровья (1 полоска босса + 1 хижины)
    let layers = LayerView::default();
    let (bars, _, _) = compute_world_draws(
        &game.world,
        &game.scene,
        &game.properties,
        &screens.world_elements,
        &layers,
    );
    let boss_bars: Vec<_> = bars.iter().filter(|b| b.object == boss_id).collect();
    assert_eq!(
        boss_bars.len(),
        1,
        "над боссом должна быть ровно одна полоска здоровья"
    );
    assert!(
        boss_bars[0].fill.size[0] > 2.5,
        "полоска босса должна быть крупнее обычных волков: {:?}",
        boss_bars[0].fill.size
    );

    // 2. Сценарий A: босс доходит до края зоны котла -> быстрый вдох -> порыв ветра срывает солому и бьёт шалаш
    let mut saw_inhale = false;
    let mut saw_inhale_sound = false;
    let mut inhale_steps = 0usize;
    let mut saw_blow = false;
    let mut saw_wind_straw = false;
    let mut saw_blow_sound = false;
    let mut saw_wood_hit_on_blow = false;
    let mut returned_to_inhale = false;
    let hut_hp_before_blow = game.world.number_like(hut_id, p_hp).unwrap();

    for _ in 0..1200 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua в цикле атаки босса: {}", error.message);
        }
        assert!(
            !game.world.flag(hut_id, p_run_won),
            "уровень не должен завершаться победой, пока жив босс"
        );
        let state = game.world.text(boss_id, p_boss_state).unwrap_or("");
        if state == "inhale" {
            if saw_blow {
                returned_to_inhale = true;
                break;
            }
            saw_inhale = true;
            if game.sound_window().mark(boss_inhale_sound) {
                saw_inhale_sound = true;
            }
            inhale_steps += 1;
            assert!(
                game.world
                    .image(boss_id, property::IMAGE)
                    .is_some_and(|img| image_names[img] == "boss_inhale")
            );
        } else if state == "blow" {
            saw_blow = true;
            assert!(
                game.world
                    .image(boss_id, property::IMAGE)
                    .is_some_and(|img| image_names[img] == "boss_blow")
            );
            if game.sound_window().mark(boss_blow_sound) {
                saw_blow_sound = true;
            }
            if game.sound_window().mark(hut_hit_sound) {
                saw_wood_hit_on_blow = true;
            }
            for id in game.world.ids() {
                if game.world.flag(id, p_splinter)
                    && game
                        .world
                        .image(id, property::IMAGE)
                        .is_some_and(|img| image_names[img] == "splinter_straw")
                    && game.world.number_like(id, p_vx).is_some_and(|vx| vx < -2.0)
                {
                    saw_wind_straw = true;
                }
            }
        }
    }
    assert!(saw_inhale, "босс у края зоны котла должен начать вдох");
    assert!(
        saw_inhale_sound,
        "при вдохе босса должен звучать boss_inhale"
    );
    assert!(
        (60..=95).contains(&inhale_steps),
        "вдох босса должен быть быстрым (~1.3 с / 60..95 шагов), фактически {inhale_steps} шагов ({:.2} с)",
        inhale_steps as f64 / 60.0
    );
    assert!(saw_blow, "без сбивки котлом босс должен перейти к дутью");
    assert!(
        saw_wind_straw,
        "при дутье с шалаша должна срываться солома влево по ветру"
    );
    assert!(saw_blow_sound, "при порыве ветра должен звучать boss_blow");
    assert!(
        !saw_wood_hit_on_blow,
        "при порыве ветра босса не должен звучать деревянный hut_hit"
    );
    assert!(
        returned_to_inhale,
        "после дутья босс должен зайти на следующий вдох"
    );
    let hut_hp_after_blow = game.world.number_like(hut_id, p_hp).unwrap();
    assert!(
        (hut_hp_before_blow - hut_hp_after_blow - boss_dmg).abs() < 1e-6,
        "за одно дутьё шалаш должен потерять ровно {boss_dmg} HP, потеряно {}",
        hut_hp_before_blow - hut_hp_after_blow
    );

    // 3. Сценарий B: во время вдоха камни рогатки НЕ выталкивают босса из зоны котла
    let x_at_inhale = game.world.vec2(boss_id, property::POSITION).unwrap()[0];
    let hp_before_stone = game.world.number_like(boss_id, p_hp).unwrap();
    game.world.set_number(pig_id, p_shoot_cd, 0.0);
    let mut stone_hit_boss = false;
    for _ in 0..90 {
        game.step(StepInput::empty());
        if game.world.number_like(boss_id, p_hp).unwrap() < hp_before_stone {
            stone_hit_boss = true;
            break;
        }
    }
    assert!(
        stone_hit_boss,
        "камень рогатки должен попадать по боссу во время вдоха"
    );
    let x_after_stone = game.world.vec2(boss_id, property::POSITION).unwrap()[0];
    assert!(
        (x_after_stone - x_at_inhale).abs() < 1e-6,
        "камни не должны выталкивать босса из зоны котла во время вдоха: было {x_at_inhale}, стало {x_after_stone}"
    );

    // 4. Сценарий C: кипяток во время вдоха сбивает атаку -> boss_scald + 1.5x урон + отскок назад + 0 урона шалашу
    assert!(
        game.world.flag(cauldron_id, p_ready),
        "котёл должен быть готов"
    );
    let hp_before_scald = game.world.number_like(boss_id, p_hp).unwrap();
    let hut_hp_before_scald = game.world.number_like(hut_id, p_hp).unwrap();
    let x_before_scald = game.world.vec2(boss_id, property::POSITION).unwrap()[0];
    game.run_screen_function("use_cauldron", None, "test");

    let mut saw_scald = false;
    let mut saw_blow_after_scald = false;
    let mut resumed_walk = false;
    let mut max_x_after_hop = x_before_scald;
    for _ in 0..220 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua при сбивке босса кипятком: {}", error.message);
        }
        let state = game.world.text(boss_id, p_boss_state).unwrap_or("");
        let bx = game.world.vec2(boss_id, property::POSITION).unwrap()[0];
        if bx > max_x_after_hop {
            max_x_after_hop = bx;
        }
        if state == "scald" {
            saw_scald = true;
            assert!(
                game.world
                    .image(boss_id, property::IMAGE)
                    .is_some_and(|img| image_names[img] == "boss_scald")
            );
        } else if state == "blow" {
            saw_blow_after_scald = true;
        } else if saw_scald && state == "walk" {
            resumed_walk = true;
            break;
        }
    }
    assert!(
        saw_scald,
        "кипяток во время вдоха должен перевести босса в boss_scald"
    );
    assert!(
        !saw_blow_after_scald,
        "после сбивки кипятком босс не должен дуть"
    );
    assert!(resumed_walk, "после сбивки босс должен снова пойти к дому");
    assert_eq!(
        game.world.number_like(hut_id, p_hp),
        Some(hut_hp_before_scald),
        "сбитая атака босса не должна нанести урона шалашу"
    );
    let scald_dmg = hp_before_scald - game.world.number_like(boss_id, p_hp).unwrap();
    assert!(
        (scald_dmg - 5.0).abs() < 1e-6,
        "сбивка вдоха базовым котлом (3) должна наносить 1.5x (5) урона, нанесено {scald_dmg}"
    );
    assert!(
        max_x_after_hop >= x_before_scald + 1.8,
        "при сбивке кипятком босс должен отскочить назад: было {x_before_scald:.2}, макс {max_x_after_hop:.2}"
    );

    // 5. Сценарий D: кипяток во время ходьбы наносит обычный урон (3), но НЕ сбивает в scald
    game.world
        .set_vec2(boss_id, property::POSITION, [18.0, 9.3]);
    game.world.set_flag(cauldron_id, p_ready, true);
    let hp_before_walk_pour = game.world.number_like(boss_id, p_hp).unwrap();
    game.run_screen_function("use_cauldron", None, "test");
    for _ in 0..30 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
    }
    assert_eq!(
        game.world.text(boss_id, p_boss_state),
        Some("walk"),
        "кипяток во время ходьбы не должен переводить босса в scald"
    );
    let walk_pour_dmg = hp_before_walk_pour - game.world.number_like(boss_id, p_hp).unwrap();
    assert!(
        (walk_pour_dmg - 3.0).abs() < 1e-6,
        "кипяток вне вдоха должен наносить базовый урон 3, нанесено {walk_pour_dmg}"
    );

    // 5b. Сценарий D2: кипяток в середине активного дутья (между 1-м и 2-м порывом) прерывает второй порыв
    let p_strike_done = prop(&game, "strike_done");
    let p_anim_time = prop(&game, "anim_time");
    game.world
        .set_vec2(boss_id, property::POSITION, [16.6, 9.3]);
    game.world
        .set_text(boss_id, p_boss_state, "blow".to_string());
    game.world.set_number(boss_id, p_anim_time, 0.0);
    game.world.set_number(boss_id, p_anim_frame, 0.0);
    game.world.set_number(boss_id, p_strike_done, 0.0);
    // Ждём первого удара ветром (strike_done = 1), затем сразу выливаем котёл
    let hut_before_mid_blow = game.world.number_like(hut_id, p_hp).unwrap();
    let mut first_hit_seen = false;
    for _ in 0..45 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if game.world.number_like(boss_id, p_strike_done) == Some(1.0) {
            first_hit_seen = true;
            break;
        }
    }
    assert!(first_hit_seen, "должен пройти первый порыв ветра");
    let hut_after_first_hit = game.world.number_like(hut_id, p_hp).unwrap();
    assert!(
        hut_after_first_hit < hut_before_mid_blow,
        "первый порыв ветра должен нанести половину урона"
    );
    game.world.set_flag(cauldron_id, p_ready, true);
    game.run_screen_function("use_cauldron", None, "test");
    let mut mid_blow_scalded = false;
    for _ in 0..35 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if game.world.text(boss_id, p_boss_state) == Some("scald") {
            mid_blow_scalded = true;
            break;
        }
    }
    assert!(
        mid_blow_scalded,
        "кипяток между первым и вторым порывом должен сбивать босса в scald"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_hp),
        Some(hut_after_first_hit),
        "после сбивки в середине дутья второй порыв не должен пройти"
    );

    // 5c. Отрицательный случай: после завершения обоих порывов (strike_done == 2) котёл не переводит в scald
    game.world
        .set_vec2(boss_id, property::POSITION, [16.6, 9.3]);
    game.world
        .set_text(boss_id, p_boss_state, "blow".to_string());
    game.world.set_number(boss_id, p_anim_time, 0.90);
    game.world.set_number(boss_id, p_anim_frame, 9.0);
    game.world.set_number(boss_id, p_strike_done, 2.0);
    game.world.set_flag(cauldron_id, p_ready, true);
    let hp_before_post_blow = game.world.number_like(boss_id, p_hp).unwrap();
    game.run_screen_function("use_cauldron", None, "test");
    for _ in 0..30 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
    }
    assert_ne!(
        game.world.text(boss_id, p_boss_state),
        Some("scald"),
        "после окончания порыва ветра кипяток не должен сбивать в scald"
    );
    let post_blow_dmg = hp_before_post_blow - game.world.number_like(boss_id, p_hp).unwrap();
    assert!(
        (post_blow_dmg - 3.0).abs() < 1e-6,
        "кипяток после завершения выдоха должен наносить базовый урон 3, нанесено {post_blow_dmg}"
    );

    // 6. Сценарий E: гибель босса -> boss_death -> труп -> награда монетами + победа с клыком
    let coins_before_kill = game.world.number_like(hut_id, p_coins).unwrap();
    game.world.set_number(boss_id, p_hp, 0.0);
    let mut saw_boss_death = false;
    let mut became_corpse = false;
    let mut reached_victory = false;
    for _ in 0..180 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua после гибели босса: {}", error.message);
        }
        if game.world.flag(boss_id, p_dying)
            && game
                .world
                .image(boss_id, property::IMAGE)
                .is_some_and(|img| image_names[img] == "boss_death")
        {
            assert_eq!(
                game.world.number_like(hut_id, p_coins),
                Some(coins_before_kill + boss_reward)
            );
            saw_boss_death = true;
        }
        if game.world.flag(boss_id, p_corpse) {
            became_corpse = true;
        }
        if game.world.flag(hut_id, p_run_won) {
            reached_victory = true;
            break;
        }
    }
    assert!(saw_boss_death, "убитый босс должен проиграть boss_death");
    assert!(
        became_corpse,
        "после boss_death босс должен остаться трупом"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(coins_before_kill + boss_reward + 420.0)
    );
    assert!(
        reached_victory,
        "после смерти босса 1-й уровень должен завершиться победой"
    );
    assert_eq!(game.world.number_like(hut_id, p_fangs), Some(1.0));
    assert_eq!(game.world.number_like(hut_id, p_level), Some(2.0));

    // 7. На 2-м уровне в 5-й волне Волк-Сдуватель (босс 1-го уровня) пока не дублируется
    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_wave, 4.0);
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.02);
    for _ in 0..20 {
        game.step(StepInput::empty());
    }
    assert_eq!(game.world.number_like(hut_id, p_wave), Some(5.0));
    assert_eq!(
        game.world.number_like(hut_id, p_boss_rem),
        Some(0.0),
        "на 2-м уровне босс 1-го уровня не должен выходить повторно"
    );

    // 8. При обрушении хижины живой босс замирает и прячет полоску здоровья
    game.world.set_number(hut_id, p_level, 1.0);
    game.world.set_number(hut_id, p_wave, 4.0);
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    game.world.set_number(hut_id, p_wave_pause, 0.02);
    for _ in 0..10 {
        game.step(StepInput::empty());
    }
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    let mut boss2 = None;
    for _ in 0..120 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        boss2 = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_wolf) && game.world.flag(id, p_boss));
        if boss2.is_some() {
            break;
        }
    }
    let boss2 = boss2.expect("босс 1-го уровня должен появиться повторно");
    game.world.set_number(hut_id, p_hp, 0.0);
    for _ in 0..10 {
        game.step(StepInput::empty());
    }
    assert!(
        !game.world.flag(boss2, p_show_bar),
        "при обрушении хижины босс должен прятать полоску здоровья"
    );
    assert_eq!(
        game.world.number_like(boss2, p_anim_frame),
        Some(0.0),
        "при обрушении хижины босс должен замереть на стартовом кадре стойки"
    );
}

#[test]
fn pig_finishes_wounded_wolves_before_switching_to_full_hp_wolf() {
    let (mut game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_speed = prop(&game, "speed");
    let p_wave_rem = prop(&game, "wave_remaining");
    let p_shoot_cd = prop(&game, "shoot_cooldown");
    let p_anim_time = prop(&game, "anim_time");
    let p_target_wolf_id = prop(&game, "target_wolf_id");
    let p_stone = prop(&game, "stone");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    let mut wolves: Vec<u32> = Vec::new();
    for _ in 0..420 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        wolves = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect();
        if wolves.len() >= 4 {
            break;
        }
    }
    assert!(wolves.len() >= 4, "не дождались 4 волков");
    game.world.set_number(hut_id, p_wave_rem, 0.0);

    let (w_a, w_b, w_full_near, w_offscreen) = (wolves[0], wolves[1], wolves[2], wolves[3]);
    for &id in &wolves[4..] {
        game.world.delete(id);
    }

    let id_a = game.world.number_like(w_a, p_wolf_id).unwrap().round() as i64;
    let id_b = game.world.number_like(w_b, p_wolf_id).unwrap().round() as i64;
    let id_full = game
        .world
        .number_like(w_full_near, p_wolf_id)
        .unwrap()
        .round() as i64;
    let id_off = game
        .world
        .number_like(w_offscreen, p_wolf_id)
        .unwrap()
        .round() as i64;

    game.world.set_vec2(w_a, property::POSITION, [15.5, 9.0]);
    game.world.set_number(w_a, p_speed, 0.0);
    game.world.set_number(w_a, p_max_hp, 4.0);
    game.world.set_number(w_a, p_hp, 1.0);

    game.world.set_vec2(w_b, property::POSITION, [22.0, 9.5]);
    game.world.set_number(w_b, p_speed, 0.0);
    game.world.set_number(w_b, p_max_hp, 4.0);
    game.world.set_number(w_b, p_hp, 2.5);

    game.world
        .set_vec2(w_full_near, property::POSITION, [13.0, 9.2]);
    game.world.set_number(w_full_near, p_speed, 0.0);
    game.world.set_number(w_full_near, p_max_hp, 4.0);
    game.world.set_number(w_full_near, p_hp, 4.0);

    game.world
        .set_vec2(w_offscreen, property::POSITION, [36.5, 9.0]);
    game.world.set_number(w_offscreen, p_speed, 0.0);
    game.world.set_number(w_offscreen, p_max_hp, 4.0);
    game.world.set_number(w_offscreen, p_hp, 0.5);

    game.world.set_number(pig_id, p_anim_time, -1.0);
    game.world.set_number(pig_id, p_shoot_cd, 0.0);
    game.world.set_number(pig_id, p_target_wolf_id, 0.0);

    let mut seen_stones = BTreeSet::new();
    let mut shot_order: Vec<i64> = Vec::new();
    for _ in 0..600 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        for id in game.world.ids() {
            if game.world.flag(id, p_stone) {
                let key = (id, game.world.generation(id));
                if seen_stones.insert(key) {
                    let tid = game
                        .world
                        .number_like(id, p_target_wolf_id)
                        .unwrap()
                        .round() as i64;
                    shot_order.push(tid);
                }
            }
        }
        if shot_order.len() >= 5 {
            break;
        }
    }

    assert_eq!(
        shot_order[0], id_a,
        "первым выстрелом поросёнок должен добить самого слабого видимого раненого волка A (1/4), а не ближайшего целого или закадрового: {shot_order:?}"
    );
    assert!(
        !shot_order.contains(&id_off),
        "поросёнок не должен стрелять в раненого волка за краем экрана: {shot_order:?}"
    );
    assert_eq!(
        shot_order[1..4],
        [id_b, id_b, id_b],
        "после убийства A поросёнок должен тремя камнями добить второго раненого волка B (2.5/4), не перескакивая на ближайшего целого: {shot_order:?}"
    );
    assert_eq!(
        shot_order[4], id_full,
        "только добив обоих раненых волков, поросёнок должен переключиться на целого волка: {shot_order:?}"
    );
}

#[test]
fn level_one_wave_five_is_clearable_with_human_cauldron_timing_and_without_bounce() {
    let full_l1: &[(i64, usize)] = &[
        (1, 1),
        (2, 3),
        (3, 3),
        (19, 3),
        (20, 3),
        (21, 2),
        (25, 3),
        (26, 3),
        (27, 2),
        (28, 2),
    ];
    let no_bounce_l1: &[(i64, usize)] = &[
        (1, 1),
        (2, 3),
        (3, 3),
        (19, 3),
        (20, 3),
        (21, 2),
        (25, 3),
        (26, 3),
        (27, 2),
    ];

    struct BalanceScenario<'a> {
        label: &'a str,
        buys: &'a [(i64, usize)],
        min_in_zone: usize,
        react_steps: usize,
    }

    let scenarios = [
        BalanceScenario {
            label: "full_human_3",
            buys: full_l1,
            min_in_zone: 3,
            react_steps: 24,
        },
        BalanceScenario {
            label: "full_human_2",
            buys: full_l1,
            min_in_zone: 2,
            react_steps: 30,
        },
        BalanceScenario {
            label: "no_bounce_human_3",
            buys: no_bounce_l1,
            min_in_zone: 3,
            react_steps: 24,
        },
    ];

    for scenario in scenarios {
        let BalanceScenario {
            label,
            buys,
            min_in_zone,
            react_steps,
        } = scenario;
        let (mut game, _screens, warnings, _image_names) = load_three_pigs();
        assert_eq!(warnings, Vec::new(), "{warnings:?}");

        let p_hut = prop(&game, "hut");
        let p_coins = prop(&game, "coins");
        let p_level = prop(&game, "level");
        let p_wave = prop(&game, "wave");
        let p_hp = prop(&game, "hp");
        let p_cauldron = prop(&game, "cauldron");
        let p_ready = prop(&game, "cauldron_ready");
        let p_wolf = prop(&game, "wolf");
        let p_wolf_boss = prop(&game, "wolf_boss");
        let p_boss_state = prop(&game, "boss_state");
        let p_tree_ui = prop(&game, "tree_ui");
        let p_sel_index = prop(&game, "sel_index");
        let p_collapsing = prop(&game, "hut_collapsing");

        let hut_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_hut))
            .expect("хижина");
        let ui_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_tree_ui))
            .expect("tree_ui");
        let cauldron_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_cauldron))
            .expect("чугунок");

        game.world.set_number(hut_id, p_coins, 10_000.0);
        game.run_screen_function("on_enter_upgrades", None, "test");
        for &(node_id, times) in buys {
            game.world.set_number(ui_id, p_sel_index, node_id as f64);
            for _ in 0..times {
                game.run_screen_function("buy_selected_upgrade", None, "test");
            }
        }
        game.run_screen_function("restart_run", None, "test");

        let mut pending: Option<usize> = None;
        let mut won = false;
        let mut prev_boss_state = String::new();
        let mut boss_inhales = 0usize;
        let mut boss_scalds = 0usize;
        for _ in 0..12_000 {
            let in_zone = game
                .world
                .ids()
                .filter(|&id| {
                    game.world.flag(id, p_wolf)
                        && game
                            .world
                            .vec2(id, property::POSITION)
                            .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
                })
                .count();
            let boss_obj = game
                .world
                .ids()
                .find(|&id| game.world.flag(id, p_wolf) && game.world.flag(id, p_wolf_boss));
            if let Some(bid) = boss_obj {
                let st = game.world.text(bid, p_boss_state).unwrap_or("");
                if st != prev_boss_state {
                    if st == "inhale" {
                        boss_inhales += 1;
                    } else if st == "scald" {
                        boss_scalds += 1;
                    }
                    prev_boss_state = st.to_string();
                }
            }
            let boss_inhaling = boss_obj.is_some_and(|id| {
                game.world.text(id, p_boss_state) == Some("inhale")
                    && game
                        .world
                        .vec2(id, property::POSITION)
                        .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
            });

            if game.world.flag(cauldron_id, p_ready)
                && (in_zone >= min_in_zone || boss_inhaling)
                && pending.is_none()
            {
                pending = Some(react_steps);
            }
            if let Some(left) = pending {
                if left == 0 {
                    if game.world.flag(cauldron_id, p_ready) {
                        game.run_screen_function("use_cauldron", None, "test");
                    }
                    pending = None;
                } else {
                    pending = Some(left - 1);
                }
            }

            game.step(StepInput::empty());
            if let Some(error) = game.code_error() {
                panic!("ошибка Lua ({label}): {}", error.message);
            }
            if game.world.flag(hut_id, p_collapsing) {
                break;
            }
            if game.world.number_like(hut_id, p_level).unwrap().round() as i64 >= 2 {
                won = true;
                break;
            }
        }

        assert!(
            won,
            "сценарий {label} должен проходить все 5 волн 1-го уровня (wave={:?}, hp={:?})",
            game.world.number_like(hut_id, p_wave),
            game.world.number_like(hut_id, p_hp),
        );
        assert!(
            boss_inhales >= 3 && boss_scalds >= 2,
            "босс в сценарии {label} должен успеть минимум 3 вдоха и 2 сбивки (inhales={boss_inhales}, scalds={boss_scalds})"
        );
    }

    // Отрицательный сценарий: если при полной монетной прокачке НЕ поливать босса котлом, босс ломает дом
    {
        let (mut game, _screens, warnings, _image_names) = load_three_pigs();
        assert_eq!(warnings, Vec::new(), "{warnings:?}");

        let p_hut = prop(&game, "hut");
        let p_coins = prop(&game, "coins");
        let p_level = prop(&game, "level");
        let p_cauldron = prop(&game, "cauldron");
        let p_ready = prop(&game, "cauldron_ready");
        let p_wolf = prop(&game, "wolf");
        let p_wolf_boss = prop(&game, "wolf_boss");
        let p_tree_ui = prop(&game, "tree_ui");
        let p_sel_index = prop(&game, "sel_index");
        let p_collapsing = prop(&game, "hut_collapsing");

        let hut_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_hut))
            .expect("хижина");
        let ui_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_tree_ui))
            .expect("tree_ui");
        let cauldron_id = game
            .world
            .ids()
            .find(|&id| game.world.flag(id, p_cauldron))
            .expect("чугунок");

        game.world.set_number(hut_id, p_coins, 10_000.0);
        game.run_screen_function("on_enter_upgrades", None, "test");
        for &(node_id, times) in full_l1 {
            game.world.set_number(ui_id, p_sel_index, node_id as f64);
            for _ in 0..times {
                game.run_screen_function("buy_selected_upgrade", None, "test");
            }
        }
        game.run_screen_function("restart_run", None, "test");

        let mut pending: Option<usize> = None;
        let mut hut_collapsed = false;
        let mut won = false;
        for _ in 0..12_000 {
            let non_boss_in_zone = game
                .world
                .ids()
                .filter(|&id| {
                    game.world.flag(id, p_wolf)
                        && !game.world.flag(id, p_wolf_boss)
                        && game
                            .world
                            .vec2(id, property::POSITION)
                            .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
                })
                .count();
            if game.world.flag(cauldron_id, p_ready) && non_boss_in_zone >= 3 && pending.is_none() {
                pending = Some(24);
            }
            if let Some(left) = pending {
                if left == 0 {
                    if game.world.flag(cauldron_id, p_ready) {
                        game.run_screen_function("use_cauldron", None, "test");
                    }
                    pending = None;
                } else {
                    pending = Some(left - 1);
                }
            }
            game.step(StepInput::empty());
            if game.world.flag(hut_id, p_collapsing) {
                hut_collapsed = true;
                break;
            }
            if game.world.number_like(hut_id, p_level).unwrap().round() as i64 >= 2 {
                won = true;
                break;
            }
        }
        assert!(
            hut_collapsed && !won,
            "без сбивки вдохов котлом босс должен разрушить дом, а не проиграть одной рогатке"
        );
    }
}

#[test]
fn dense_walls_upgrade_updates_hut_sill_and_pole_sprites_across_levels_and_collapse() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_sill = prop(&game, "sill");
    let p_pole = prop(&game, "pole_tip");
    let p_coins = prop(&game, "coins");
    let p_hp = prop(&game, "hp");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let sill_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_sill))
        .expect("подоконник");
    let pole_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pole))
        .expect("кончик ветки");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    let img_name = |g: &Game, id| {
        g.world
            .image(id, property::IMAGE)
            .map(|i| image_names[i].as_str())
    };

    assert_eq!(img_name(&game, hut_id), Some("straw_hut"));
    assert_eq!(img_name(&game, sill_id), Some("straw_hut_sill"));
    assert_eq!(img_name(&game, pole_id), Some("straw_hut_pole_tip"));

    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    game.world.set_number(ui_id, p_sel_index, 1.0);
    game.run_screen_function("buy_selected_upgrade", None, "test");

    let expected = [
        ("straw_hut_w1", "straw_hut_w1_sill", "straw_hut_w1_pole_tip"),
        ("straw_hut_w2", "straw_hut_w2_sill", "straw_hut_w2_pole_tip"),
        ("straw_hut_w3", "straw_hut_w3_sill", "straw_hut_w3_pole_tip"),
    ];
    for (hut_img, sill_img, pole_img) in expected {
        game.world.set_number(ui_id, p_sel_index, 2.0);
        game.run_screen_function("buy_selected_upgrade", None, "test");
        assert_eq!(img_name(&game, hut_id), Some(hut_img));
        assert_eq!(img_name(&game, sill_id), Some(sill_img));
        assert_eq!(img_name(&game, pole_id), Some(pole_img));
    }

    game.run_screen_function("restart_run", None, "test");
    assert_eq!(img_name(&game, hut_id), Some("straw_hut_w3"));
    assert_eq!(img_name(&game, sill_id), Some("straw_hut_w3_sill"));
    assert_eq!(img_name(&game, pole_id), Some("straw_hut_w3_pole_tip"));

    game.world.set_number(hut_id, p_hp, 0.0);
    game.step(StepInput::empty());
    assert_eq!(img_name(&game, hut_id), Some("straw_hut_collapse"));
    assert_eq!(
        game.world.number_like(sill_id, property::OPACITY),
        Some(0.0)
    );

    game.run_screen_function("restart_run", None, "test");
    assert_eq!(img_name(&game, hut_id), Some("straw_hut_w3"));
    assert_eq!(
        game.world.number_like(sill_id, property::OPACITY),
        Some(1.0)
    );
}

#[test]
fn stakes_upgrade_shows_three_visual_levels_and_damages_and_kills_approaching_wolves() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_stakes = prop(&game, "stakes");
    let p_coins = prop(&game, "coins");
    let p_run_wolves = prop(&game, "run_wolves");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_shoot_cd = prop(&game, "shoot_cooldown");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    let stakes_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_stakes))
        .expect("колья");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    assert_eq!(
        game.world.number_like(stakes_id, property::OPACITY),
        Some(0.0)
    );

    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    for (node, times) in [(1.0, 1), (2.0, 1)] {
        game.world.set_number(ui_id, p_sel_index, node);
        for _ in 0..times {
            game.run_screen_function("buy_selected_upgrade", None, "test");
        }
    }

    for (lvl, expected_img) in [(1, "stakes_1"), (2, "stakes_2"), (3, "stakes_3")] {
        game.world.set_number(ui_id, p_sel_index, 9.0);
        game.run_screen_function("buy_selected_upgrade", None, "test");
        let img = game
            .world
            .image(stakes_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        assert_eq!(img, Some(expected_img), "уровень кольев {lvl}");
        assert_eq!(
            game.world.number_like(stakes_id, property::OPACITY),
            Some(1.0)
        );
    }

    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    for _ in 0..1200 {
        game.world.set_number(pig_id, p_shoot_cd, 99.0);
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
    }

    let killed = game.world.number_like(hut_id, p_run_wolves).unwrap_or(0.0);
    assert!(
        killed >= 3.0,
        "колья 3-го уровня должны сами ранить и убивать подходящих волков без выстрелов рогатки, убито={killed}"
    );
}

#[test]
fn bear_trap_upgrade_snaps_damages_holds_rearms_and_scales_across_three_levels() {
    let (mut game, _screens, warnings, image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let s_snap = sound_names
        .iter()
        .position(|n| n == "trap_snap")
        .expect("звук trap_snap не найден");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_trap = prop(&game, "bear_trap");
    let p_trap_front = prop(&game, "bear_trap_front");
    let p_trap_armed = prop(&game, "trap_armed");
    let p_trap_state = prop(&game, "trap_state");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_trap_hold_wolf_id = prop(&game, "trap_hold_wolf_id");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_trap_hold_timer = prop(&game, "trap_hold_timer");
    let p_coins = prop(&game, "coins");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_shoot_cd = prop(&game, "shoot_cooldown");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    let trap_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_trap))
        .expect("капкан");
    let trap_front_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_trap_front))
        .expect("капкан_перед");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    assert_eq!(
        game.world.number_like(trap_id, property::OPACITY),
        Some(0.0)
    );
    assert_eq!(
        game.world.number_like(trap_front_id, property::OPACITY),
        Some(0.0)
    );

    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    for node in [1.0, 2.0, 9.0] {
        game.world.set_number(ui_id, p_sel_index, node);
        game.run_screen_function("buy_selected_upgrade", None, "test");
    }

    for (lvl, expected_back, expected_front) in [
        (1, "trap_1_back", "trap_1_front"),
        (2, "trap_2_back", "trap_2_front"),
        (3, "trap_3_back", "trap_3_front"),
    ] {
        game.world.set_number(ui_id, p_sel_index, 10.0);
        game.run_screen_function("buy_selected_upgrade", None, "test");
        let back_img = game
            .world
            .image(trap_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let front_img = game
            .world
            .image(trap_front_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        assert_eq!(
            back_img,
            Some(expected_back),
            "задний слой капкана ур. {lvl}"
        );
        assert_eq!(
            front_img,
            Some(expected_front),
            "передний слой капкана ур. {lvl}"
        );
        assert_eq!(
            game.world.number_like(trap_id, property::OPACITY),
            Some(1.0)
        );
        assert_eq!(
            game.world.number_like(trap_front_id, property::OPACITY),
            Some(1.0)
        );
        assert_eq!(game.world.text(trap_id, p_trap_state), Some("open"));
        assert_eq!(game.world.number_like(trap_id, p_anim_frame), Some(0.0));
        assert_eq!(
            game.world.number_like(trap_front_id, p_anim_frame),
            Some(0.0)
        );
    }

    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    // Отрицательный случай: волк на том же X, но далеко ниже капкана по Y не должен его срабатывать
    for _ in 0..180 {
        game.world.set_number(pig_id, p_shoot_cd, 99.0);
        game.step(StepInput::empty());
        if game.world.ids().any(|id| game.world.flag(id, p_wolf)) {
            break;
        }
    }
    let test_wolf = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wolf))
        .expect("волк для отрицательной проверки");
    game.world
        .set_vec2(test_wolf, property::POSITION, [15.3, 12.2]);
    game.sound_window_mut().clear_marks();
    game.world.set_number(pig_id, p_shoot_cd, 99.0);
    game.step(StepInput::empty());
    assert_eq!(
        game.world.text(trap_id, p_trap_state),
        Some("open"),
        "капкан не должен срабатывать на волка, идущего в стороне по Y"
    );
    assert!(
        !game.sound_window().mark(s_snap),
        "звук капкана не должен звучать при проходе волка мимо"
    );

    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    let mut snap_count = 0usize;
    let mut closing_frames = BTreeSet::new();
    let mut opening_frames = BTreeSet::new();
    let mut saw_closed_state = false;
    let mut saw_cooldown_state = false;
    let mut saw_wolf_held = false;
    let mut open_ticks_between_snaps = 0usize;
    let mut max_open_ticks_after_rearm = 0usize;
    let mut held_prev_x: Option<(i64, f64)> = None;
    let mut held_stationary_steps = 0usize;
    let mut prev_state = String::from("open");

    for _ in 0..1800 {
        game.world.set_number(pig_id, p_shoot_cd, 99.0);
        let wolf_ids: Vec<_> = game
            .world
            .ids()
            .filter(|&id| {
                game.world.flag(id, p_wolf)
                    && game.world.number_like(id, p_hp).is_some_and(|hp| hp < 25.0)
            })
            .collect();
        for id in wolf_ids {
            game.world.set_number(id, p_max_hp, 30.0);
            game.world.set_number(id, p_hp, 30.0);
        }
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }

        let trap_img = game
            .world
            .image(trap_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let front_img = game
            .world
            .image(trap_front_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        assert_eq!(trap_img, Some("trap_3_back"));
        assert_eq!(front_img, Some("trap_3_front"));

        let state = game
            .world
            .text(trap_id, p_trap_state)
            .unwrap_or("")
            .to_string();
        let frame = game
            .world
            .number_like(trap_id, p_anim_frame)
            .unwrap_or(-1.0)
            .round() as i64;
        let front_frame = game
            .world
            .number_like(trap_front_id, p_anim_frame)
            .unwrap_or(-1.0)
            .round() as i64;
        assert_eq!(
            front_frame, frame,
            "передняя дуга капкана рассинхронизировалась с задней"
        );
        let armed = game.world.flag(trap_id, p_trap_armed);

        if game.sound_window().mark(s_snap) {
            snap_count += 1;
            assert!(
                state == "closing" || state == "closed",
                "звук захлопывания должен звучать при смыкании челюстей, state={state}, frame={frame}"
            );
            assert!(
                frame >= 3,
                "звук захлопывания должен совпадать с кадром удара челюстей (>=3), frame={frame}"
            );
        }

        match state.as_str() {
            "open" => {
                assert!(armed, "в состоянии open капкан должен быть взведён");
                assert_eq!(frame, 0, "в состоянии open должен быть кадр 0");
                if snap_count > 0 {
                    open_ticks_between_snaps += 1;
                    max_open_ticks_after_rearm =
                        max_open_ticks_after_rearm.max(open_ticks_between_snaps);
                }
            }
            "closing" => {
                assert!(
                    !armed,
                    "при закрытии капкан уже не должен считаться открытым"
                );
                assert!((1..=4).contains(&frame), "кадр закрытия вне 1..=4: {frame}");
                if prev_state == "opening" {
                    panic!("капкан сработал прямо из состояния opening, не успев открыться");
                }
                closing_frames.insert(frame);
                open_ticks_between_snaps = 0;
            }
            "closed" => {
                assert!(!armed);
                assert_eq!(frame, 4, "в состоянии closed должен быть кадр 4");
                saw_closed_state = true;
            }
            "cooldown" => {
                assert!(!armed);
                assert_eq!(
                    frame, 4,
                    "во время перезарядки капкан лежит закрытым (кадр 4)"
                );
                saw_cooldown_state = true;
            }
            "opening" => {
                assert!(!armed, "во время раскрытия капкан ещё не готов срабатывать");
                assert!(
                    (0..=3).contains(&frame),
                    "кадр раскрытия вне 0..=3: {frame}"
                );
                opening_frames.insert(frame);
            }
            other => panic!("неожиданное состояние капкана: {other}"),
        }
        prev_state = state;

        let hold_id = game
            .world
            .number_like(trap_id, p_trap_hold_wolf_id)
            .unwrap_or(0.0)
            .round() as i64;
        if hold_id > 0 {
            saw_wolf_held = true;
            if let Some(wid_obj) = game.world.ids().find(|&id| {
                game.world.flag(id, p_wolf)
                    && game
                        .world
                        .number_like(id, p_wolf_id)
                        .is_some_and(|v| v.round() as i64 == hold_id)
            }) {
                assert_eq!(
                    engine::core::scene::draw_order(&game.world, &game.scene, trap_id, wid_obj),
                    std::cmp::Ordering::Less,
                    "задняя дуга капкана должна рисоваться позади пойманного волка"
                );
                assert_eq!(
                    engine::core::scene::draw_order(
                        &game.world,
                        &game.scene,
                        wid_obj,
                        trap_front_id
                    ),
                    std::cmp::Ordering::Less,
                    "передняя дуга капкана должна рисоваться поверх пойманного волка"
                );
                assert!(
                    game.world
                        .number_like(wid_obj, p_trap_hold_timer)
                        .unwrap_or(0.0)
                        >= 0.0
                );
                let x = game.world.vec2(wid_obj, property::POSITION).unwrap()[0];
                if let Some((prev_id, prev_x)) = held_prev_x
                    && prev_id == hold_id
                    && (x - prev_x).abs() < 1e-6
                {
                    held_stationary_steps += 1;
                }
                held_prev_x = Some((hold_id, x));
            }
        } else {
            held_prev_x = None;
        }
    }

    assert!(
        snap_count >= 2,
        "капкан должен захлопнуться и после полного раскрытия поймать ещё волка, snaps={snap_count}"
    );
    assert!(
        closing_frames.contains(&1) && closing_frames.contains(&2) && closing_frames.contains(&3),
        "анимация закрытия должна пройти через промежуточные кадры 1, 2, 3: {closing_frames:?}"
    );
    assert!(
        opening_frames.contains(&3) && opening_frames.contains(&2) && opening_frames.contains(&1),
        "анимация раскрытия должна пройти через промежуточные кадры 3, 2, 1: {opening_frames:?}"
    );
    assert!(saw_closed_state, "капкан не перешёл в состояние closed");
    assert!(saw_cooldown_state, "капкан не перешёл в состояние cooldown");
    assert!(
        saw_wolf_held && held_stationary_steps >= 60,
        "капкан не удержал пойманного волка на месте (steps={held_stationary_steps})"
    );
    assert!(
        max_open_ticks_after_rearm >= 24,
        "после раскрытия капкан должен отчётливо полежать открытым (>= 0.40 с), тиков={max_open_ticks_after_rearm}"
    );
}

#[test]
fn marksman_shot_replaces_pushback_and_triggers_double_damage_crit_every_fourth_or_third_shot() {
    let (mut game, screens, warnings, _image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let s_crit = sound_names
        .iter()
        .position(|n| n == "crit_hit")
        .expect("звук crit_hit не найден");

    let p_hut = prop(&game, "hut");
    let p_coins = prop(&game, "coins");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_sel_title = prop(&game, "sel_title");
    let p_sel_icon = prop(&game, "sel_icon");
    let p_stone = prop(&game, "stone");
    let p_is_crit = prop(&game, "is_crit");
    let p_damage = prop(&game, "damage");
    let p_crit_popup = prop(&game, "crit_popup");
    let p_wolf = prop(&game, "wolf");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    game.world.set_number(hut_id, p_coins, 5000.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    for node in [1.0, 25.0] {
        game.world.set_number(ui_id, p_sel_index, node);
        game.run_screen_function("buy_selected_upgrade", None, "test");
    }

    game.world.set_number(ui_id, p_sel_index, 27.0);
    game.run_screen_function("buy_selected_upgrade", None, "test");
    assert_eq!(game.world.text(ui_id, p_sel_title), Some("МЕТКИЙ ВЫСТРЕЛ"));
    assert_eq!(game.world.text(ui_id, p_sel_icon), Some("ico_marksman"));

    let check_crit_period = |g: &mut Game, expected_period: usize| {
        g.run_screen_function("restart_run", None, "test");
        g.world.set_number(hut_id, p_max_hp, 10_000.0);
        g.world.set_number(hut_id, p_hp, 10_000.0);
        let mut seen_stones = BTreeSet::new();
        let mut shot_flags: Vec<(bool, f64)> = Vec::new();
        let mut saw_crit_sound = false;
        let mut saw_crit_label = false;
        let layers = LayerView::default();

        for _ in 0..1400 {
            let wolf_ids: Vec<_> = g
                .world
                .ids()
                .filter(|&id| {
                    g.world.flag(id, p_wolf)
                        && g.world.number_like(id, p_hp).is_some_and(|hp| hp < 40.0)
                })
                .collect();
            for id in wolf_ids {
                g.world.set_number(id, p_max_hp, 50.0);
                g.world.set_number(id, p_hp, 50.0);
            }
            g.sound_window_mut().clear_marks();
            g.step(StepInput::empty());
            if let Some(error) = g.code_error() {
                panic!("ошибка Lua: {}", error.message);
            }
            if g.sound_window().mark(s_crit) {
                saw_crit_sound = true;
            }
            for id in g.world.ids() {
                if g.world.flag(id, p_stone) {
                    let key = (id, g.world.generation(id));
                    if seen_stones.insert(key) {
                        let is_crit = g.world.flag(id, p_is_crit);
                        let dmg = g.world.number_like(id, p_damage).unwrap_or(0.0);
                        shot_flags.push((is_crit, dmg));
                    }
                }
            }
            if g.world.ids().any(|id| g.world.flag(id, p_crit_popup)) {
                let (_bars, labels, _imgs) = compute_world_draws(
                    &g.world,
                    &g.scene,
                    &g.properties,
                    &screens.world_elements,
                    &layers,
                );
                if labels.iter().any(|l| l.text == "×2") {
                    saw_crit_label = true;
                }
            }
            if shot_flags.len() >= expected_period * 3 {
                break;
            }
        }

        assert!(
            shot_flags.len() >= expected_period * 2,
            "слишком мало выстрелов для проверки ритма критов: {}",
            shot_flags.len()
        );
        for (idx, &(is_crit, dmg)) in shot_flags.iter().enumerate() {
            let shot_no = idx + 1;
            let expected_crit = shot_no % expected_period == 0;
            assert_eq!(
                is_crit, expected_crit,
                "выстрел #{shot_no} при периоде {expected_period}: crit={is_crit}"
            );
            let expected_dmg = if expected_crit { 4.0 } else { 2.0 };
            assert!(
                (dmg - expected_dmg).abs() < 1e-6,
                "выстрел #{shot_no}: урон {dmg}, ожидалось {expected_dmg}"
            );
        }
        assert!(saw_crit_sound, "критический удар не проиграл звук crit_hit");
        assert!(
            saw_crit_label,
            "критический удар не показал всплывающую надпись ×2"
        );
    };

    check_crit_period(&mut game, 4);

    game.run_screen_function("on_enter_upgrades", None, "test");
    game.world.set_number(ui_id, p_sel_index, 27.0);
    game.run_screen_function("buy_selected_upgrade", None, "test");
    check_crit_period(&mut game, 3);
}

#[test]
fn pig_leans_over_sill_to_shoot_close_wolves_downward_and_stands_back_up_for_far_wolves() {
    let (mut game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_stance = prop(&game, "pig_stance");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_wolf = prop(&game, "wolf");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_stone = prop(&game, "stone");
    let p_is_down_shot = prop(&game, "is_down_shot");
    let p_start_y = prop(&game, "start_y");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");

    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    // 1. По дальнему волку поросёнок стреляет ровно из окна (pig_shoot, layer 41)
    let mut saw_far_shot = false;
    for _ in 0..240 {
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        if let Some(st) = game.world.ids().find(|&id| game.world.flag(id, p_stone)) {
            assert_eq!(game.world.text(pig_id, p_stance), Some("up"));
            assert_eq!(
                game.world
                    .image(pig_id, property::IMAGE)
                    .map(|i| image_names[i].as_str()),
                Some("pig_shoot")
            );
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(41));
            assert!(!game.world.flag(st, p_is_down_shot));
            saw_far_shot = true;
            break;
        }
    }
    assert!(saw_far_shot, "поросёнок не выстрелил по дальнему волку");

    // 2. Ставим волка прямо у стены — поросёнок должен плавно наклониться и сделать два выстрела вниз подряд
    let wolf_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wolf))
        .expect("волк");
    game.world.set_number(wolf_id, p_max_hp, 50.0);
    game.world.set_number(wolf_id, p_hp, 50.0);
    game.world
        .set_vec2(wolf_id, property::POSITION, [12.7, 8.8]);

    let mut lean_down_frames = BTreeSet::new();
    let mut down_stones_seen = BTreeSet::new();
    let mut stood_up_between_close_shots = false;
    let mut min_stone_y = f64::INFINITY;

    for _ in 0..420 {
        // Держим волка у стены живым на пару выстрелов
        if game.world.flag(wolf_id, p_wolf) {
            game.world
                .set_vec2(wolf_id, property::POSITION, [12.7, 8.8]);
            game.world.set_number(wolf_id, p_hp, 50.0);
        }
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        let stance = game.world.text(pig_id, p_stance).unwrap_or("");
        let img = game
            .world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let frame = game
            .world
            .number_like(pig_id, p_anim_frame)
            .unwrap_or(-1.0)
            .round() as i64;
        if stance == "leaning_down" {
            assert_eq!(img, Some("pig_lean"));
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));
            lean_down_frames.insert(frame);
        } else if stance == "down" {
            assert_eq!(img, Some("pig_shoot_down"));
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));
        } else if stance == "standing_up" && down_stones_seen.len() == 1 {
            stood_up_between_close_shots = true;
        }
        for id in game.world.ids() {
            if game.world.flag(id, p_stone) && game.world.flag(id, p_is_down_shot) {
                down_stones_seen.insert((id, game.world.generation(id)));
                let sy = game.world.number_like(id, p_start_y).unwrap_or(0.0);
                assert!(
                    (sy - 6.32).abs() < 0.05,
                    "выстрел вниз должен вылетать из опущенной рогатки, start_y={sy}"
                );
                let pos = game.world.vec2(id, property::POSITION).unwrap();
                min_stone_y = min_stone_y.min(pos[1]);
            }
        }
        if down_stones_seen.len() >= 2 {
            break;
        }
    }

    assert!(
        lean_down_frames.contains(&0)
            && lean_down_frames.contains(&5)
            && lean_down_frames.contains(&9),
        "не прошёл плавный наклон pig_lean: {lean_down_frames:?}"
    );
    assert!(
        down_stones_seen.len() >= 2,
        "поросёнок не сделал два выстрела вниз по волку у стены: {}",
        down_stones_seen.len()
    );
    assert!(
        !stood_up_between_close_shots,
        "поросёнок не должен дёргаться обратно вверх между двумя выстрелами по ближним волкам"
    );
    assert!(
        min_stone_y >= 5.90,
        "камень при стрельбе вниз не должен подлетать высокой дугой вверх (min_y={min_stone_y:.2})"
    );

    // 3. Отодвигаем всех волков вдаль — поросёнок должен плавно выпрямиться обратно
    let mut stand_up_frames = BTreeSet::new();
    let mut returned_up = false;
    for _ in 0..240 {
        let all_wolves: Vec<_> = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect();
        for wid in all_wolves {
            game.world.set_vec2(wid, property::POSITION, [26.0, 9.0]);
        }
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        let stance = game.world.text(pig_id, p_stance).unwrap_or("");
        let img = game
            .world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let frame = game
            .world
            .number_like(pig_id, p_anim_frame)
            .unwrap_or(-1.0)
            .round() as i64;
        if stance == "standing_up" {
            assert_eq!(img, Some("pig_lean"));
            stand_up_frames.insert(frame);
        } else if stance == "up" && !stand_up_frames.is_empty() {
            assert_eq!(img, Some("pig_shoot"));
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(41));
            returned_up = true;
            break;
        }
    }
    assert!(
        stand_up_frames.contains(&9)
            && stand_up_frames.contains(&5)
            && stand_up_frames.contains(&1),
        "не прошёл плавный возврат в прямую стойку: {stand_up_frames:?}"
    );
    assert!(
        returned_up,
        "поросёнок не вернулся в прямую стойку pig_shoot"
    );

    // 4. Перезапуск боя всегда сбрасывает стойку в прямую
    game.run_screen_function("restart_run", None, "test");
    assert_eq!(game.world.text(pig_id, p_stance), Some("up"));
    assert_eq!(
        game.world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("pig_shoot")
    );
    assert_eq!(game.world.layer(pig_id, property::LAYER), Some(41));
}

#[test]
fn hunting_bow_replaces_weapon_unlocks_branch_and_fires_piercing_and_multi_arrows() {
    let (mut game, _screens, warnings, image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_stance = prop(&game, "pig_stance");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_stone = prop(&game, "stone");
    let p_is_arrow = prop(&game, "is_arrow");
    let p_is_down_shot = prop(&game, "is_down_shot");
    let p_is_crit = prop(&game, "is_crit");
    let p_crit_popup = prop(&game, "crit_popup");
    let p_target_wolf_id = prop(&game, "target_wolf_id");
    let p_start_x = prop(&game, "start_x");
    let p_start_y = prop(&game, "start_y");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_sel_title = prop(&game, "sel_title");
    let p_sel_icon = prop(&game, "sel_icon");
    let p_sel_cost_trophy = prop(&game, "sel_cost_trophy");
    let p_sel_cost_coins_only = prop(&game, "sel_cost_coins_only");
    let p_sel_cant_buy = prop(&game, "sel_cant_buy");
    let p_tree_node = prop(&game, "tree_node");
    let p_node_id = prop(&game, "node_id");
    let p_node_visible = prop(&game, "node_visible");
    let p_node_frame = prop(&game, "node_frame");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");

    let visible_nodes = |g: &Game| -> BTreeSet<i64> {
        g.world
            .ids()
            .filter(|&id| g.world.flag(id, p_tree_node) && g.world.flag(id, p_node_visible))
            .map(|id| g.world.number_like(id, p_node_id).unwrap().round() as i64)
            .collect()
    };

    // 1. Дерево улучшений: открываем ветку до узла 29 (Охотничий лук), проверяем клык, иконку и скрытость продолжения
    game.world.set_number(hut_id, p_coins, 20_000.0);
    game.world.set_number(hut_id, p_fangs, 0.0);
    game.run_screen_function("on_enter_upgrades", None, "test");

    let trophy_nodes_count = game
        .world
        .ids()
        .filter(|&id| {
            game.world.flag(id, p_tree_node)
                && game
                    .world
                    .text(id, p_node_frame)
                    .is_some_and(|f| f.starts_with("node_shield_"))
        })
        .count();
    assert_eq!(
        trophy_nodes_count, 8,
        "в дереве должно оставаться ровно 8 трофейных узлов за клыки"
    );

    for node_id in [1_i64, 25, 26, 28] {
        game.world.set_number(ui_id, p_sel_index, node_id as f64);
        game.run_screen_function("buy_selected_upgrade", None, "test");
    }

    let vis_before_bow = visible_nodes(&game);
    assert!(vis_before_bow.contains(&29));
    assert!(!vis_before_bow.contains(&33));
    assert!(!vis_before_bow.contains(&34));
    assert!(!vis_before_bow.contains(&35));

    // Выбираем узел 29: Охотничий лук требует 1 клык + 420 монет и без клыка не покупается
    let node29_obj = game
        .world
        .ids()
        .find(|&id| {
            game.world.flag(id, p_tree_node)
                && game.world.number_like(id, p_node_id).unwrap().round() as i64 == 29
        })
        .expect("узел 29");
    game.run_screen_function("click_tree_node", Some(node29_obj), "test");
    assert_eq!(game.world.text(ui_id, p_sel_title), Some("ОХОТНИЧИЙ ЛУК"));
    assert_eq!(game.world.text(ui_id, p_sel_icon), Some("ico_hunting_bow"));
    assert!(game.world.flag(ui_id, p_sel_cost_trophy));
    assert!(game.world.flag(ui_id, p_sel_cant_buy));

    // Выдаём 1 клык и покупаем лук: поросёнок сразу переключается на лук, открываются Острые наконечники (33), но 34 и 35 ещё скрыты
    game.world.set_number(hut_id, p_fangs, 1.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    let coins_before_bow = game.world.number_like(hut_id, p_coins).unwrap();
    game.run_screen_function("buy_selected_upgrade", None, "test");
    assert_eq!(game.world.number_like(hut_id, p_fangs), Some(0.0));
    assert_eq!(
        game.world.number_like(hut_id, p_coins),
        Some(coins_before_bow - 420.0)
    );
    assert_eq!(
        game.world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("pig_bow_shoot")
    );
    assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));

    let vis_after_bow = visible_nodes(&game);
    assert!(vis_after_bow.contains(&33));
    assert!(!vis_after_bow.contains(&34));
    assert!(!vis_after_bow.contains(&35));

    // Проверяем, что 33 — монетный узел; его покупка открывает 34 и 35 (тоже за монеты)
    let node33_obj = game
        .world
        .ids()
        .find(|&id| {
            game.world.flag(id, p_tree_node)
                && game.world.number_like(id, p_node_id).unwrap().round() as i64 == 33
        })
        .expect("узел 33");
    game.run_screen_function("click_tree_node", Some(node33_obj), "test");
    assert_eq!(
        game.world.text(ui_id, p_sel_title),
        Some("ОСТРЫЕ НАКОНЕЧНИКИ")
    );
    assert!(game.world.flag(ui_id, p_sel_cost_coins_only));
    assert!(!game.world.flag(ui_id, p_sel_cost_trophy));

    // 2. Дальний и ближний выстрелы из лука (без p1_6_tips: урон = 1 базовый + 1 p1_1_stones + 1 лук = 3)
    game.run_screen_function("restart_run", None, "test");
    assert_eq!(
        game.world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("pig_bow_shoot")
    );
    assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    // Ждём появления первого волка и держим его вдали с запасом HP, проверяем звуки лука, полёт стрелы и урон 3
    let mut far_wolf = None;
    for _ in 0..180 {
        game.step(StepInput::empty());
        if let Some(w) = game.world.ids().find(|&id| game.world.flag(id, p_wolf)) {
            far_wolf = Some(w);
            break;
        }
    }
    let far_wolf = far_wolf.expect("должен появиться первый волк");
    game.world.set_number(far_wolf, p_max_hp, 100.0);
    game.world.set_number(far_wolf, p_hp, 100.0);
    game.world
        .set_vec2(far_wolf, property::POSITION, [24.0, 9.0]);

    let sound_idx = |name: &str| {
        sound_names
            .iter()
            .position(|s| s == name)
            .unwrap_or_else(|| panic!("звук {name} не объявлен: {sound_names:?}"))
    };
    let s_bow_draw = sound_idx("bow_draw");
    let s_bow_shoot = sound_idx("bow_shoot");
    let s_sling_stretch = sound_idx("slingshot_stretch");
    let s_sling_shoot = sound_idx("slingshot_shoot");

    let mut sounds_heard = Vec::new();
    let mut far_arrow_frames = BTreeSet::new();
    let mut saw_far_arrow = false;
    for _ in 0..240 {
        game.world
            .set_vec2(far_wolf, property::POSITION, [24.0, 9.0]);
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        for (idx, name) in [
            (s_bow_draw, "bow_draw"),
            (s_bow_shoot, "bow_shoot"),
            (s_sling_stretch, "slingshot_stretch"),
            (s_sling_shoot, "slingshot_shoot"),
        ] {
            if game.sound_window().mark(idx) {
                sounds_heard.push(name.to_string());
            }
        }
        if let Some(ar) = game.world.ids().find(|&id| game.world.flag(id, p_stone)) {
            assert!(game.world.flag(ar, p_is_arrow));
            assert_eq!(
                game.world
                    .image(ar, property::IMAGE)
                    .map(|i| image_names[i].as_str()),
                Some("arrow")
            );
            assert!((game.world.number_like(ar, p_start_x).unwrap() - 14.08).abs() < 0.05);
            assert!((game.world.number_like(ar, p_start_y).unwrap() - 5.80).abs() < 0.05);
            let af = game.world.number_like(ar, p_anim_frame).unwrap().round() as i64;
            assert!((0..=15).contains(&af));
            far_arrow_frames.insert(af);
            saw_far_arrow = true;
        }
        if saw_far_arrow && game.world.number_like(far_wolf, p_hp).unwrap() < 100.0 {
            break;
        }
    }
    assert!(saw_far_arrow, "лук не выпустил стрелу по дальнему волку");
    assert!(
        far_arrow_frames.len() >= 2,
        "стрела должна менять угол наклона в полёте: {far_arrow_frames:?}"
    );
    assert!(
        sounds_heard.iter().any(|s| s == "bow_draw")
            && sounds_heard.iter().any(|s| s == "bow_shoot"),
        "при стрельбе из лука должны звучать bow_draw и bow_shoot: {sounds_heard:?}"
    );
    assert!(
        !sounds_heard
            .iter()
            .any(|s| s == "slingshot_stretch" || s == "slingshot_shoot"),
        "после смены оружия на лук звуки рогатки не должны звучать: {sounds_heard:?}"
    );
    let hp_after_base_arrow = game.world.number_like(far_wolf, p_hp).unwrap();
    assert!(
        (hp_after_base_arrow - 97.0).abs() < 1e-6,
        "базовый урон стрелы (1 + 1 камни + 1 лук) должен быть 3, осталось HP={hp_after_base_arrow}"
    );

    // 3. Ближний выстрел из лука вниз у стены: pig_bow_lean -> pig_bow_shoot_down -> pig_bow_lean обратно
    game.world
        .set_vec2(far_wolf, property::POSITION, [12.7, 8.8]);
    let mut bow_lean_down = BTreeSet::new();
    let mut bow_down_arrow_frame = None;
    for _ in 0..320 {
        for w in game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect::<Vec<_>>()
        {
            if w == far_wolf {
                game.world.set_vec2(w, property::POSITION, [12.7, 8.8]);
                game.world.set_number(w, p_hp, 100.0);
            } else {
                game.world.set_vec2(w, property::POSITION, [36.0, 9.0]);
            }
        }
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua: {}", error.message);
        }
        let stance = game.world.text(pig_id, p_stance).unwrap_or("");
        let img = game
            .world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let frame = game
            .world
            .number_like(pig_id, p_anim_frame)
            .unwrap()
            .round() as i64;
        if stance == "leaning_down" {
            assert_eq!(img, Some("pig_bow_lean"));
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));
            bow_lean_down.insert(frame);
        } else if stance == "down" {
            assert_eq!(img, Some("pig_bow_shoot_down"));
            assert_eq!(game.world.layer(pig_id, property::LAYER), Some(43));
        }
        for ar in game.world.ids() {
            if game.world.flag(ar, p_stone)
                && game.world.flag(ar, p_is_arrow)
                && game.world.flag(ar, p_is_down_shot)
            {
                assert!((game.world.number_like(ar, p_start_x).unwrap() - 13.98).abs() < 0.05);
                assert!((game.world.number_like(ar, p_start_y).unwrap() - 6.36).abs() < 0.05);
                bow_down_arrow_frame =
                    Some(game.world.number_like(ar, p_anim_frame).unwrap().round() as i64);
            }
        }
        if bow_down_arrow_frame.is_some() {
            break;
        }
    }
    assert!(
        bow_lean_down.contains(&0) && bow_lean_down.contains(&5) && bow_lean_down.contains(&10),
        "не прошёл плавный наклон pig_bow_lean: {bow_lean_down:?}"
    );
    let down_af = bow_down_arrow_frame.expect("лук не выстрелил вниз по ближнему волку");
    assert!(
        down_af >= 12,
        "стрела вниз должна лететь круто вниз (anim_frame >= 12), получено {down_af}"
    );

    // Отодвигаем волков вдаль -> плавное выпрямление в pig_bow_shoot
    let mut bow_stand_up = BTreeSet::new();
    let mut bow_returned_up = false;
    for _ in 0..240 {
        for w in game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect::<Vec<_>>()
        {
            game.world.set_vec2(w, property::POSITION, [26.0, 9.0]);
            game.world.set_number(w, p_hp, 100.0);
        }
        game.step(StepInput::empty());
        let stance = game.world.text(pig_id, p_stance).unwrap_or("");
        let img = game
            .world
            .image(pig_id, property::IMAGE)
            .map(|i| image_names[i].as_str());
        let frame = game
            .world
            .number_like(pig_id, p_anim_frame)
            .unwrap()
            .round() as i64;
        if stance == "standing_up" {
            assert_eq!(img, Some("pig_bow_lean"));
            bow_stand_up.insert(frame);
        } else if stance == "up" && !bow_stand_up.is_empty() {
            assert_eq!(img, Some("pig_bow_shoot"));
            bow_returned_up = true;
            break;
        }
    }
    assert!(
        bow_stand_up.contains(&10) && bow_stand_up.contains(&5) && bow_stand_up.contains(&1),
        "не прошёл плавный подъём pig_bow_lean: {bow_stand_up:?}"
    );
    assert!(
        bow_returned_up,
        "поросёнок с луком не вернулся в pig_bow_shoot"
    );

    // 4. Покупаем «Меткий выстрел» (27) ур.2 + «Острые наконечники» (33) ур.3 -> открываются 34 и 35
    // Урон стрелы = 1 + 1 (камни) + 1 (лук) + 6 (наконечники ур.3) = 9; каждый 3-й выстрел крит = 18!
    game.run_screen_function("on_enter_upgrades", None, "test");
    for &(node_id, times) in &[(27_i64, 2_usize), (33, 3)] {
        game.world.set_number(ui_id, p_sel_index, node_id as f64);
        for _ in 0..times {
            game.run_screen_function("buy_selected_upgrade", None, "test");
        }
    }
    let vis_after_tips = visible_nodes(&game);
    assert!(vis_after_tips.contains(&34) && vis_after_tips.contains(&35));

    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);
    let mut crit_wolf = None;
    for _ in 0..180 {
        game.step(StepInput::empty());
        if let Some(w) = game.world.ids().find(|&id| game.world.flag(id, p_wolf)) {
            crit_wolf = Some(w);
            break;
        }
    }
    let crit_wolf = crit_wolf.expect("волк для проверки наконечников и крита");
    game.world.set_number(crit_wolf, p_max_hp, 200.0);
    game.world.set_number(crit_wolf, p_hp, 200.0);

    let mut saw_bow_crit = false;
    let mut saw_crit_popup = false;
    let mut prev_hp = 200.0;
    let mut hit_deltas = Vec::new();
    for _ in 0..420 {
        for w in game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect::<Vec<_>>()
        {
            if w == crit_wolf {
                game.world.set_vec2(w, property::POSITION, [22.0, 9.0]);
            } else {
                game.world.set_vec2(w, property::POSITION, [36.0, 9.0]);
            }
        }
        game.step(StepInput::empty());
        for ar in game.world.ids() {
            if game.world.flag(ar, p_stone)
                && game.world.flag(ar, p_is_arrow)
                && game.world.flag(ar, p_is_crit)
            {
                saw_bow_crit = true;
            }
            if game.world.flag(ar, p_crit_popup) {
                saw_crit_popup = true;
            }
        }
        let cur_hp = game.world.number_like(crit_wolf, p_hp).unwrap();
        if cur_hp < prev_hp - 1e-6 {
            hit_deltas.push((prev_hp - cur_hp).round() as i64);
            prev_hp = cur_hp;
        }
        if hit_deltas.len() >= 3 {
            break;
        }
    }
    assert!(
        saw_bow_crit && saw_crit_popup,
        "крит от «Меткого выстрела» должен работать с луком"
    );
    assert_eq!(
        hit_deltas,
        vec![9, 9, 18],
        "острые наконечники ур.3 должны давать урон 9 и крит 18 на каждый 3-й выстрел"
    );

    // 5. «Пробивная стрела» (34) ур.1 и ур.2 + негативные кейсы (одинокий волк и волк впереди не пробиваются назад)
    for pierce_lvl in [1_usize, 2_usize] {
        game.run_screen_function("on_enter_upgrades", None, "test");
        game.world.set_number(ui_id, p_sel_index, 34.0);
        game.run_screen_function("buy_selected_upgrade", None, "test");
        game.run_screen_function("restart_run", None, "test");
        game.world.set_number(hut_id, p_max_hp, 10_000.0);
        game.world.set_number(hut_id, p_hp, 10_000.0);

        // Ждём 3 волков и выстраиваем их в линию по X: 18.0 -> 20.5 -> 23.0
        let mut trio = Vec::new();
        for _ in 0..600 {
            let live: Vec<_> = game
                .world
                .ids()
                .filter(|&id| game.world.flag(id, p_wolf))
                .collect();
            for &w in &live {
                game.world.set_number(w, p_max_hp, 200.0);
                game.world.set_number(w, p_hp, 200.0);
                game.world.set_vec2(w, property::POSITION, [36.0, 9.0]);
            }
            if live.len() >= 3 {
                trio = live[0..3].to_vec();
                break;
            }
            game.step(StepInput::empty());
        }
        assert_eq!(trio.len(), 3, "нужно 3 волка для проверки пробития");

        // Выстраиваем 3 волков в ряд; остальные вне дальности
        let mut shot_released = false;
        for _ in 0..240 {
            for w in game
                .world
                .ids()
                .filter(|&id| game.world.flag(id, p_wolf))
                .collect::<Vec<_>>()
            {
                if w == trio[0] {
                    game.world.set_vec2(w, property::POSITION, [18.0, 9.0]);
                } else if w == trio[1] {
                    game.world.set_vec2(w, property::POSITION, [20.5, 9.0]);
                } else if w == trio[2] {
                    game.world.set_vec2(w, property::POSITION, [23.0, 9.0]);
                } else {
                    game.world.set_vec2(w, property::POSITION, [36.5, 9.0]);
                }
            }
            game.step(StepInput::empty());
            if game.world.ids().any(|id| game.world.flag(id, p_stone)) {
                shot_released = true;
            }
            if shot_released {
                // После первого залпа уводим поросёнка в кулдаун на время долёта пробития
                if !game.world.ids().any(|id| game.world.flag(id, p_stone)) {
                    break;
                }
            }
        }
        assert!(shot_released, "стрела не вылетела в тесте пробития");
        let dmg0 = 200.0 - game.world.number_like(trio[0], p_hp).unwrap();
        let dmg1 = 200.0 - game.world.number_like(trio[1], p_hp).unwrap();
        let dmg2 = 200.0 - game.world.number_like(trio[2], p_hp).unwrap();
        assert!(
            (dmg0 - 9.0).abs() < 1e-6,
            "волк 1 должен получить ровно 1 попадание (9), а получил {dmg0}"
        );
        assert!(
            (dmg1 - 9.0).abs() < 1e-6,
            "волк 2 позади должен быть пробит (9), а получил {dmg1}"
        );
        if pierce_lvl == 1 {
            assert!(
                dmg2.abs() < 1e-6,
                "на 1 ур. пробития стрела не должна задевать 3-го волка, а получила {dmg2}"
            );
        } else {
            assert!(
                (dmg2 - 9.0).abs() < 1e-6,
                "на 2 ур. пробития стрела должна пробить и 3-го волка (9), а получила {dmg2}"
            );
        }
    }

    // Негативный тест пробития: волк впереди (x=14.0) НЕ получает урон назад, когда стрела бьёт цель на x=22.0
    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);
    let mut pair = Vec::new();
    for _ in 0..480 {
        let live: Vec<_> = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect();
        for &w in &live {
            game.world.set_number(w, p_max_hp, 200.0);
            game.world.set_number(w, p_hp, 200.0);
            game.world.set_vec2(w, property::POSITION, [36.5, 9.0]);
        }
        if live.len() >= 2 {
            pair = live[0..2].to_vec();
            break;
        }
        game.step(StepInput::empty());
    }
    // Делаем второго волка раненым на x=22.0, чтобы поросёнок выбрал именно его, а первого держим впереди на x=16.5 (не позади!)
    game.world.set_number(pair[1], p_hp, 150.0);
    let mut back_shot_done = false;
    for _ in 0..240 {
        for w in game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect::<Vec<_>>()
        {
            if w == pair[0] {
                game.world.set_vec2(w, property::POSITION, [16.5, 9.0]);
            } else if w == pair[1] {
                game.world.set_vec2(w, property::POSITION, [22.0, 9.0]);
            } else {
                game.world.set_vec2(w, property::POSITION, [36.5, 9.0]);
            }
        }
        game.step(StepInput::empty());
        if game.world.ids().any(|id| game.world.flag(id, p_stone)) {
            back_shot_done = true;
        }
        if back_shot_done && !game.world.ids().any(|id| game.world.flag(id, p_stone)) {
            break;
        }
    }
    assert!(back_shot_done);
    assert!(
        (game.world.number_like(pair[1], p_hp).unwrap() - 141.0).abs() < 1e-6,
        "раненая цель на x=22 должна получить ровно 1 попадание"
    );
    assert!(
        (game.world.number_like(pair[0], p_hp).unwrap() - 200.0).abs() < 1e-6,
        "пробивная стрела не должна разворачиваться назад к волку впереди"
    );

    // 6. «Две стрелы» (35) ур.1 -> 2 стрелы, ур.2 -> 3 стрелы по разным целям + негативный кейс (1 волк -> 1 стрела)
    for (multi_lvl, expected_arrows) in [(1_usize, 2_usize), (2_usize, 3_usize)] {
        game.run_screen_function("on_enter_upgrades", None, "test");
        game.world.set_number(ui_id, p_sel_index, 35.0);
        game.run_screen_function("buy_selected_upgrade", None, "test");
        game.run_screen_function("restart_run", None, "test");
        game.world.set_number(hut_id, p_max_hp, 10_000.0);
        game.world.set_number(hut_id, p_hp, 10_000.0);

        let mut squad = Vec::new();
        for _ in 0..720 {
            let live: Vec<_> = game
                .world
                .ids()
                .filter(|&id| game.world.flag(id, p_wolf))
                .collect();
            for &w in &live {
                game.world.set_number(w, p_max_hp, 200.0);
                game.world.set_number(w, p_hp, 200.0);
                game.world.set_vec2(w, property::POSITION, [36.5, 9.0]);
            }
            if live.len() >= 4 {
                squad = live[0..4].to_vec();
                break;
            }
            game.step(StepInput::empty());
        }
        assert_eq!(squad.len(), 4);

        let mut volley_targets = BTreeSet::new();
        let mut volley_count = 0usize;
        for _ in 0..240 {
            for (idx, &w) in squad.iter().enumerate() {
                game.world.set_vec2(
                    w,
                    property::POSITION,
                    [19.0 + idx as f64 * 2.4, 8.6 + (idx % 2) as f64 * 0.6],
                );
            }
            game.step(StepInput::empty());
            let arrows: Vec<_> = game
                .world
                .ids()
                .filter(|&id| game.world.flag(id, p_stone) && game.world.flag(id, p_is_arrow))
                .collect();
            if !arrows.is_empty() {
                volley_count = arrows.len();
                for ar in arrows {
                    let tid = game
                        .world
                        .number_like(ar, p_target_wolf_id)
                        .unwrap()
                        .round() as i64;
                    volley_targets.insert(tid);
                }
                break;
            }
        }
        assert_eq!(
            volley_count, expected_arrows,
            "на {multi_lvl} ур. «Две стрелы» должно вылетать {expected_arrows} стрелы"
        );
        assert_eq!(
            volley_targets.len(),
            expected_arrows,
            "стрелы залпа должны лететь в разные цели: {volley_targets:?}"
        );
    }

    // Негативный кейс «Две стрелы»: если в радиусе ровно 1 волк, вылетает ровно 1 стрела, без лишних дублей
    game.run_screen_function("restart_run", None, "test");
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);
    let mut solo = None;
    for _ in 0..180 {
        game.step(StepInput::empty());
        if let Some(w) = game.world.ids().find(|&id| game.world.flag(id, p_wolf)) {
            solo = Some(w);
            break;
        }
    }
    let solo = solo.expect("одинокий волк");
    let solo_wid = game.world.number_like(solo, p_wolf_id).unwrap().round() as i64;
    let mut solo_arrow_count = 0usize;
    for _ in 0..240 {
        for w in game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_wolf))
            .collect::<Vec<_>>()
        {
            if w == solo {
                game.world.set_number(w, p_max_hp, 200.0);
                game.world.set_number(w, p_hp, 200.0);
                game.world.set_vec2(w, property::POSITION, [22.0, 9.0]);
            } else {
                game.world.set_vec2(w, property::POSITION, [36.5, 9.0]);
            }
        }
        game.step(StepInput::empty());
        let arrows: Vec<_> = game
            .world
            .ids()
            .filter(|&id| game.world.flag(id, p_stone) && game.world.flag(id, p_is_arrow))
            .collect();
        if !arrows.is_empty() {
            solo_arrow_count = arrows.len();
            assert_eq!(
                game.world
                    .number_like(arrows[0], p_target_wolf_id)
                    .unwrap()
                    .round() as i64,
                solo_wid
            );
            break;
        }
    }
    assert_eq!(
        solo_arrow_count, 1,
        "по одинокому волку должна вылетать ровно 1 стрела, без лишних дублей"
    );
}

#[test]
fn settings_accessible_from_battle_and_upgrades_without_losing_state() {
    let (mut game, screens, warnings, image_names, _) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let menu_id = screen_id_by_name(&screens, "menu");
    let game_id = screen_id_by_name(&screens, "game");
    let game_settings_id = screen_id_by_name(&screens, "game_settings");
    let upgrades_id = screen_id_by_name(&screens, "upgrades");
    let upgrades_settings_id = screen_id_by_name(&screens, "upgrades_settings");

    let menu_music = screens.screens[menu_id].music.expect("музыка меню");
    let game_music = screens.screens[game_id].music.expect("музыка боя");
    assert_eq!(screens.screens[game_settings_id].music, Some(game_music));
    assert_eq!(
        screens.screens[upgrades_settings_id].music,
        Some(menu_music)
    );
    assert!(!screens.screens[game_settings_id].world_runs);
    assert!(!screens.screens[upgrades_settings_id].world_runs);

    let viewport = [1920.0_f32, 1080.0];
    let mut state = ScreenState::from_config(&screens);
    let mut runner = Runner::new();
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();

    let click_at = |x: f32,
                    y: f32,
                    queue: &mut UiQueue,
                    mouse: &mut MouseState,
                    game: &mut Game,
                    state: &mut ScreenState| {
        queue.push_mouse_move(x, y);
        queue.push_mouse_down();
        queue.push_mouse_up();
        screens::process_ui_queue(queue, mouse, game, &screens, state, viewport);
    };

    let find_image_rect = |img: &str, game: &Game, state: &ScreenState| -> Option<[f32; 4]> {
        let sid = state.active();
        let parts = screen_layout(&screens.screens[sid], sid, &game.world, state, viewport);
        parts.into_iter().find_map(|p| {
            let Part::Element(placed) = p else {
                return None;
            };
            let matched = match placed.element {
                Element::Panel {
                    fill: PanelFill::Fixed(Fill::Image { image, .. }),
                    ..
                } => image_names[*image] == img,
                Element::Button {
                    fill: Fill::Image { image, .. },
                    ..
                } => image_names[*image] == img,
                Element::Switch {
                    setting, on, off, ..
                } => {
                    let active_fill = if state.toggle_is_on(*setting) {
                        on
                    } else {
                        off
                    };
                    matches!(active_fill, Fill::Image { image, .. } if image_names[*image] == img)
                }
                Element::Slider { track, .. } => {
                    matches!(track, Some(Fill::Image { image, .. }) if image_names[*image] == img)
                }
                _ => false,
            };
            matched.then_some(placed.rect)
        })
    };

    let rects_overlap = |a: [f32; 4], b: [f32; 4]| -> bool {
        a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1]
    };

    queue.push_key_down("Enter");
    queue.push_key_up("Enter");
    screens::process_ui_queue(
        &mut queue, &mut mouse, &mut game, &screens, &mut state, viewport,
    );
    assert_eq!(state.active(), game_id);

    let wave_rect = find_image_rect("wave_plaque", &game, &state).expect("плашка волн");
    let coin_rect = find_image_rect("coin_plaque", &game, &state).expect("плашка монет");
    let pause_rect = find_image_rect("pause_btn", &game, &state).expect("кнопка паузы");
    let settings_rect = find_image_rect("settings_btn", &game, &state).expect("кнопка настроек");
    assert!(!rects_overlap(wave_rect, coin_rect));
    assert!(!rects_overlap(coin_rect, pause_rect));
    assert!(!rects_overlap(pause_rect, settings_rect));
    assert_eq!(settings_rect, [1780.0, 47.0, 108.0, 108.0]);

    for _ in 0..90 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, state.is_live(&screens));
    }

    let p_hut = prop(&game, "hut");
    let p_hp = prop(&game, "hp");
    let p_paused = prop(&game, "paused");
    let p_run_over = prop(&game, "run_over");
    let p_show_fangs = prop(&game, "show_fangs");
    let p_wolf = prop(&game, "wolf");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let wolf_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_wolf))
        .expect("волк должен появиться в бою");
    let wolf_pos_before = game.world.vec2(wolf_id, property::POSITION).unwrap();
    let hut_hp_before = game.world.number_like(hut_id, p_hp).unwrap();
    let step_before = game.step_count();

    click_at(
        settings_rect[0] + settings_rect[2] * 0.5,
        settings_rect[1] + settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_settings_id);
    assert!(!state.is_live(&screens));
    assert!(find_image_rect("title_bg", &game, &state).is_none());
    assert!(find_image_rect("settings_panel", &game, &state).is_some());
    assert!(find_image_rect("settings_continue_btn", &game, &state).is_some());

    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(game.sound_window().music(), Some(game_music));

    for _ in 0..120 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, state.is_live(&screens));
    }
    assert_eq!(game.step_count(), step_before);
    assert_eq!(
        game.world.vec2(wolf_id, property::POSITION).unwrap(),
        wolf_pos_before
    );

    let sliders: Vec<[f32; 4]> = screen_layout(
        &screens.screens[state.active()],
        state.active(),
        &game.world,
        &state,
        viewport,
    )
    .into_iter()
    .filter_map(|p| {
        let Part::Element(placed) = p else {
            return None;
        };
        matches!(placed.element, Element::Slider { .. }).then_some(placed.rect)
    })
    .collect();
    assert_eq!(sliders.len(), 2);

    click_at(
        sliders[0][0] + sliders[0][2] * 0.5,
        sliders[0][1] + sliders[0][3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    click_at(
        sliders[1][0] + 1.0,
        sliders[1][1] + sliders[1][3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.volume(engine::core::settings::Volume::Music), 50);
    assert_eq!(state.volume(engine::core::settings::Volume::Sound), 0);

    screens::write_sound_frame(&mut game, &screens, &state);
    assert_eq!(game.sound_window().music_volume(), 50);
    assert_eq!(game.sound_window().sound_volume(), 0);

    let cont_rect =
        find_image_rect("settings_continue_btn", &game, &state).expect("кнопка ПРОДОЛЖИТЬ");
    click_at(
        cont_rect[0] + cont_rect[2] * 0.5,
        cont_rect[1] + cont_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_id);
    assert!(state.is_live(&screens));
    assert_eq!(game.world.number_like(hut_id, p_hp), Some(hut_hp_before));
    assert!(!game.world.flag(hut_id, p_run_over));

    for _ in 0..30 {
        runner.advance_or_reset(&mut game, 1.0 / 60.0, state.is_live(&screens));
    }
    assert!(game.step_count() > step_before);

    click_at(
        settings_rect[0] + settings_rect[2] * 0.5,
        settings_rect[1] + settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_settings_id);
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::process_ui_queue(
        &mut queue, &mut mouse, &mut game, &screens, &mut state, viewport,
    );
    assert_eq!(state.active(), game_id);

    click_at(
        pause_rect[0] + pause_rect[2] * 0.5,
        pause_rect[1] + pause_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert!(game.world.flag(hut_id, p_paused));
    click_at(
        settings_rect[0] + settings_rect[2] * 0.5,
        settings_rect[1] + settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), game_settings_id);
    queue.push_key_down("Escape");
    queue.push_key_up("Escape");
    screens::process_ui_queue(
        &mut queue, &mut mouse, &mut game, &screens, &mut state, viewport,
    );
    assert_eq!(state.active(), game_id);
    assert!(game.world.flag(hut_id, p_paused));
    assert!(game.time_is_stopped());

    game.world.set_flag(hut_id, p_run_over, true);
    assert!(find_image_rect("settings_btn", &game, &state).is_none());

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_id),
        &mut game,
        &screens,
        &mut state,
    );
    assert_eq!(state.active(), upgrades_id);
    let upg_settings_rect =
        find_image_rect("settings_btn", &game, &state).expect("кнопка настроек в улучшениях");
    let upg_coin_no_fang =
        find_image_rect("coin_plaque", &game, &state).expect("монеты без клыков");
    assert!(!rects_overlap(upg_coin_no_fang, upg_settings_rect));

    game.world.set_flag(hut_id, p_show_fangs, true);
    let upg_coin_fang = find_image_rect("coin_plaque", &game, &state).expect("монеты с клыками");
    let upg_fang_rect = find_image_rect("tree_fang_plaque", &game, &state).expect("плашка клыков");
    assert!(!rects_overlap(upg_coin_fang, upg_fang_rect));
    assert!(!rects_overlap(upg_fang_rect, upg_settings_rect));

    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");
    game.world.set_number(ui_id, p_sel_index, 1.0);

    click_at(
        upg_settings_rect[0] + upg_settings_rect[2] * 0.5,
        upg_settings_rect[1] + upg_settings_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), upgrades_settings_id);
    assert!(find_image_rect("tree_workbench_bg", &game, &state).is_some());
    assert!(find_image_rect("settings_panel", &game, &state).is_some());
    assert_eq!(state.volume(engine::core::settings::Volume::Music), 50);

    let back_rect = find_image_rect("menu_back_btn", &game, &state).expect("кнопка НАЗАД");
    click_at(
        back_rect[0] + back_rect[2] * 0.5,
        back_rect[1] + back_rect[3] * 0.5,
        &mut queue,
        &mut mouse,
        &mut game,
        &mut state,
    );
    assert_eq!(state.active(), upgrades_id);
    assert_eq!(game.world.number_like(ui_id, p_sel_index), Some(1.0));
}

#[test]
fn level_two_torch_wolves_ignite_wall_and_armored_rammers_resist_and_disrupt_traps() {
    let (mut game, _screens, warnings, image_names, sound_names) = load_three_pigs_full();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    let s_hut_hit = sound_names
        .iter()
        .position(|s| s == "hut_hit")
        .expect("звук hut_hit");
    let s_hut_hit_heavy = sound_names
        .iter()
        .position(|s| s == "hut_hit_heavy")
        .expect("звук hut_hit_heavy");
    let s_hut_hit_fire = sound_names
        .iter()
        .position(|s| s == "hut_hit_fire")
        .expect("звук hut_hit_fire");

    let p_hut = prop(&game, "hut");
    let p_pig = prop(&game, "pig");
    let p_wolf = prop(&game, "wolf");
    let p_brute = prop(&game, "wolf_brute");
    let p_torch = prop(&game, "wolf_torch");
    let p_rammer = prop(&game, "wolf_rammer");
    let p_doused = prop(&game, "torch_doused");
    let p_ram_charged = prop(&game, "ram_charged");
    let p_dying = prop(&game, "wolf_dying");
    let p_corpse = prop(&game, "wolf_corpse");
    let p_attacking = prop(&game, "attacking");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_damage = prop(&game, "damage");
    let p_level = prop(&game, "level");
    let p_shoot_cd = prop(&game, "shoot_cooldown");
    let p_fire_timer = prop(&game, "fire_timer");
    let p_wall_fire = prop(&game, "wall_fire");
    let p_stakes = prop(&game, "stakes");
    let p_stakes_stun = prop(&game, "stakes_stun_timer");
    let p_bear_trap = prop(&game, "bear_trap");
    let p_trap_state = prop(&game, "trap_state");
    let p_trap_hold = prop(&game, "trap_hold_timer");
    let p_cauldron = prop(&game, "cauldron");
    let p_cauldron_ready = prop(&game, "cauldron_ready");
    let p_tree_node = prop(&game, "tree_node");
    let p_node_id = prop(&game, "node_id");
    let p_node_level = prop(&game, "node_level");
    let p_anim_frame = prop(&game, "anim_frame");
    let p_steam = prop(&game, "steam_puff");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let pig_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_pig))
        .expect("поросёнок");
    let stakes_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_stakes))
        .expect("колья");
    let trap_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_bear_trap))
        .expect("капкан");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("котёл");

    for _ in 0..90 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
    }
    let lvl1_wolves: Vec<_> = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
        .collect();
    assert!(!lvl1_wolves.is_empty());
    assert!(
        lvl1_wolves
            .iter()
            .all(|&id| !game.world.flag(id, p_torch) && !game.world.flag(id, p_rammer)),
        "на 1-м уровне не должны появляться враги 2-го уровня"
    );

    game.run_screen_function("on_enter_upgrades", None, "test");
    for id in game.world.ids().collect::<Vec<_>>() {
        if game.world.flag(id, p_tree_node) {
            let nid = game.world.number_like(id, p_node_id).unwrap_or(0.0).round() as i64;
            if nid == 9 || nid == 10 {
                game.world.set_number(id, p_node_level, 1.0);
            }
        }
    }

    game.world.set_number(hut_id, p_level, 2.0);
    game.run_screen_function("restart_run", None, "test");
    if let Some(error) = game.code_error() {
        panic!("ошибка Lua при запуске 2-го уровня: {}", error.message);
    }
    game.world.set_number(hut_id, p_max_hp, 10_000.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);

    let mut torch_id = None;
    let mut rammer_id = None;
    for _ in 0..900 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на 2-м уровне: {}", error.message);
        }
        for id in game.world.ids() {
            if !game.world.flag(id, p_wolf) {
                continue;
            }
            if game.world.flag(id, p_torch) && torch_id.is_none() {
                torch_id = Some(id);
            }
            if game.world.flag(id, p_rammer) && rammer_id.is_none() {
                rammer_id = Some(id);
            }
        }
        if torch_id.is_some() && rammer_id.is_some() {
            break;
        }
    }

    let tid = torch_id.expect("на 2-м уровне должен выйти волк-поджигатель");
    let rid = rammer_id.expect("на 2-м уровне должен выйти бронированный волк-таран");
    assert!(!game.world.flag(tid, p_brute));
    assert!(game.world.flag(rid, p_brute));
    assert!(game.world.flag(rid, p_ram_charged));
    assert_eq!(
        game.world
            .image(tid, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("wolf_torch_run")
    );
    assert_eq!(
        game.world
            .image(rid, property::IMAGE)
            .map(|i| image_names[i].as_str()),
        Some("wolf_rammer_run")
    );

    for id in game.world.ids().collect::<Vec<_>>() {
        if game.world.flag(id, p_wolf) && id != tid && id != rid {
            game.world.delete(id);
        }
    }
    let p_wave_rem = prop(&game, "wave_remaining");
    game.world.set_number(hut_id, p_wave_rem, 0.0);

    game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
    game.world.set_number(rid, p_max_hp, 500.0);
    game.world.set_number(rid, p_hp, 500.0);

    game.world.set_vec2(tid, property::POSITION, [15.5, 8.2]);
    game.world.set_number(tid, p_max_hp, 200.0);
    game.world.set_number(tid, p_hp, 200.0);

    let mut saw_torch_attack = false;
    let mut saw_torch_fire_sound = false;
    let mut saw_plain_hit_on_lit_torch = false;
    let mut saw_wall_fire = false;
    let mut wall_fire_frames = BTreeSet::new();
    game.sound_window_mut().clear_marks();
    for _ in 0..300 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua при атаке факелом: {}", error.message);
        }
        if game.sound_window().mark(s_hut_hit_fire) {
            saw_torch_fire_sound = true;
        }
        if game.sound_window().mark(s_hut_hit) {
            saw_plain_hit_on_lit_torch = true;
        }
        if game.world.flag(tid, p_attacking)
            && game
                .world
                .image(tid, property::IMAGE)
                .is_some_and(|i| image_names[i] == "wolf_torch_attack")
        {
            saw_torch_attack = true;
        }
        if game.world.number_like(hut_id, p_fire_timer).unwrap_or(0.0) > 0.0 {
            saw_wall_fire = true;
            for fid in game.world.ids() {
                if game.world.flag(fid, p_wall_fire)
                    && let Some(fr) = game.world.number_like(fid, p_anim_frame)
                {
                    wall_fire_frames.insert(fr.round() as i64);
                }
            }
            if wall_fire_frames.len() >= 4 {
                break;
            }
        }
    }
    assert!(
        saw_torch_attack,
        "поджигатель должен перейти на wolf_torch_attack"
    );
    assert!(
        saw_torch_fire_sound,
        "удар горящего факела должен проигрывать hut_hit_fire"
    );
    assert!(
        !saw_plain_hit_on_lit_torch,
        "горящий факел не должен проигрывать обычный hut_hit"
    );
    assert!(saw_wall_fire, "удар поджигателя должен поджечь стену дома");
    assert!(
        wall_fire_frames.len() >= 4,
        "огонь на стене должен анимироваться: {wall_fire_frames:?}"
    );

    let hp_burning_start = game.world.number_like(hut_id, p_hp).unwrap();
    game.world.set_vec2(tid, property::POSITION, [16.5, 8.5]);
    game.world.set_flag(tid, p_attacking, false);
    for _ in 0..40 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.world.set_vec2(tid, property::POSITION, [16.5, 8.5]);
        game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
        game.step(StepInput::empty());
    }
    let hp_after_burn = game.world.number_like(hut_id, p_hp).unwrap();
    assert!(
        hp_after_burn < hp_burning_start,
        "горящая стена должна терять прочность: было {hp_burning_start}, стало {hp_after_burn}"
    );

    assert!(game.world.flag(cauldron_id, p_cauldron_ready));
    game.run_screen_function("use_cauldron", None, "test");
    for _ in 0..35 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
        game.step(StepInput::empty());
    }
    assert_eq!(
        game.world.number_like(hut_id, p_fire_timer),
        Some(0.0),
        "котёл должен сразу потушить огонь на стене"
    );
    assert!(
        !game.world.ids().any(|id| game.world.flag(id, p_wall_fire)),
        "после тушения котлом языки огня должны исчезнуть"
    );
    assert!(
        game.world.ids().any(|id| game.world.flag(id, p_steam)),
        "после тушения огня должен появиться пар"
    );
    assert!(
        game.world.flag(tid, p_doused),
        "котёл должен потушить факел у облитого волка-поджигателя"
    );

    let mut saw_doused_plain_hit = false;
    let mut saw_doused_fire_hit = false;
    for _ in 0..240 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if game.sound_window().mark(s_hut_hit) {
            saw_doused_plain_hit = true;
        }
        if game.sound_window().mark(s_hut_hit_fire) {
            saw_doused_fire_hit = true;
        }
    }
    assert!(
        saw_doused_plain_hit,
        "потушенный поджигатель должен бить обычным звуком hut_hit"
    );
    assert!(
        !saw_doused_fire_hit,
        "потушенный поджигатель не должен играть огненный hut_hit_fire"
    );
    assert_eq!(
        game.world.number_like(hut_id, p_fire_timer),
        Some(0.0),
        "потушенный поджигатель не должен заново поджигать стену"
    );

    game.world.set_number(tid, p_hp, 0.0);
    let mut saw_torch_death = false;
    let mut torch_corpse = false;
    for _ in 0..120 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.world.set_vec2(rid, property::POSITION, [30.0, 9.0]);
        game.step(StepInput::empty());
        if game.world.flag(tid, p_dying)
            && game
                .world
                .image(tid, property::IMAGE)
                .is_some_and(|i| image_names[i] == "wolf_torch_death")
        {
            saw_torch_death = true;
        }
        if game.world.flag(tid, p_corpse) {
            torch_corpse = true;
            break;
        }
    }
    assert!(
        saw_torch_death,
        "поджигатель должен проигрывать wolf_torch_death"
    );
    assert!(torch_corpse, "поджигатель должен становиться трупом");

    game.world.set_number(rid, p_hp, 500.0);
    game.world.set_vec2(rid, property::POSITION, [22.0, 9.0]);
    game.world.set_number(pig_id, p_shoot_cd, 0.0);
    let mut hp_after_stone = 500.0;
    for _ in 0..90 {
        game.step(StepInput::empty());
        let cur = game.world.number_like(rid, p_hp).unwrap();
        if cur < 500.0 {
            hp_after_stone = cur;
            break;
        }
    }
    let stone_dealt = 500.0 - hp_after_stone;
    assert!(
        (stone_dealt - 0.65).abs() < 0.05,
        "броня таранщика должна резать обычный камень до 0.65 урона, а вышло {stone_dealt}"
    );

    for id in game.world.ids().collect::<Vec<_>>() {
        if game.world.flag(id, p_tree_node) {
            let nid = game.world.number_like(id, p_node_id).unwrap_or(0.0).round() as i64;
            if nid == 29 || nid == 34 {
                game.world.set_number(id, p_node_level, 1.0);
            }
        }
    }
    game.run_screen_function("on_enter_game", None, "test");
    game.world.set_number(rid, p_hp, 500.0);
    game.world.set_vec2(rid, property::POSITION, [24.0, 9.0]);
    game.world.set_number(pig_id, p_shoot_cd, 0.0);
    let mut hp_after_pierce = 500.0;
    for _ in 0..120 {
        game.step(StepInput::empty());
        let cur = game.world.number_like(rid, p_hp).unwrap();
        if cur < 500.0 {
            hp_after_pierce = cur;
            break;
        }
    }
    let pierce_dealt = 500.0 - hp_after_pierce;
    assert!(
        pierce_dealt >= 1.9,
        "пробивная стрела лука должна пробивать броню таранщика на полный урон (>= 2), а вышло {pierce_dealt}"
    );

    game.world.set_number(rid, p_hp, 500.0);
    game.world.set_vec2(rid, property::POSITION, [15.5, 8.6]);
    game.world
        .set_text(trap_id, p_trap_state, "open".to_string());
    game.world.set_number(rid, p_trap_hold, 0.0);
    let mut caught_in_trap = false;
    for _ in 0..60 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if game.world.number_like(rid, p_trap_hold).unwrap_or(0.0) > 0.0 {
            caught_in_trap = true;
            break;
        }
    }
    assert!(
        caught_in_trap,
        "капкан должен ловить и держать подходящего таранщика"
    );
    for _ in 0..20 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
    }
    let hp_after_trap = game.world.number_like(rid, p_hp).unwrap();
    assert!(
        500.0 - hp_after_trap >= 3.9,
        "капкан должен наносить таранщику полный урон (4), а нанёс {}",
        500.0 - hp_after_trap
    );

    game.world.set_number(rid, p_trap_hold, 0.0);
    game.world
        .set_text(trap_id, p_trap_state, "open".to_string());
    let p_trap_cd = prop(&game, "trap_cd");
    let p_trap_hold_wid = prop(&game, "trap_hold_wolf_id");
    game.world.set_number(trap_id, p_trap_cd, 0.0);
    game.world.set_number(trap_id, p_trap_hold_wid, 0.0);
    game.world.set_number(hut_id, p_hp, 10_000.0);
    let ram_base_dmg = game.world.number_like(rid, p_damage).unwrap();
    let p_target_x = prop(&game, "target_x");
    let p_target_y = prop(&game, "target_y");
    let tx = game.world.number_like(rid, p_target_x).unwrap();
    let ty = game.world.number_like(rid, p_target_y).unwrap();
    game.world.set_vec2(rid, property::POSITION, [tx, ty]);
    game.world.set_flag(rid, p_attacking, false);

    let mut saw_ram_attack = false;
    let mut saw_ram_heavy_sound = false;
    let mut saw_ram_plain_sound = false;
    let mut first_hit_dmg = 0.0;
    for _ in 0..160 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.sound_window_mut().clear_marks();
        game.step(StepInput::empty());
        if game.sound_window().mark(s_hut_hit_heavy) {
            saw_ram_heavy_sound = true;
        }
        if game.sound_window().mark(s_hut_hit) {
            saw_ram_plain_sound = true;
        }
        if game.world.flag(rid, p_attacking)
            && game
                .world
                .image(rid, property::IMAGE)
                .is_some_and(|i| image_names[i] == "wolf_rammer_attack")
        {
            saw_ram_attack = true;
        }
        let cur_hut = game.world.number_like(hut_id, p_hp).unwrap();
        if cur_hut < 10_000.0 {
            first_hit_dmg = 10_000.0 - cur_hut;
            break;
        }
    }
    assert!(
        saw_ram_attack,
        "таранщик у стены должен перейти на wolf_rammer_attack"
    );
    assert!(
        saw_ram_heavy_sound,
        "удар таранщика должен проигрывать тяжёлый hut_hit_heavy"
    );
    assert!(
        !saw_ram_plain_sound,
        "удар таранщика не должен проигрывать обычный hut_hit"
    );
    let expected_first = (ram_base_dmg * 1.5).round();
    assert!(
        (first_hit_dmg - expected_first).abs() < 0.5,
        "первый удар тараном должен наносить 1.5× ({expected_first}), а вышло {first_hit_dmg}"
    );
    assert!(!game.world.flag(rid, p_ram_charged));
    assert!(
        game.world.number_like(hut_id, p_stakes_stun).unwrap_or(0.0) > 2.5,
        "первый удар тараном должен на время отключить колья"
    );
    game.step(StepInput::empty());
    assert!(
        game.world
            .number_like(stakes_id, property::OPACITY)
            .unwrap_or(1.0)
            < 0.6,
        "смятые колья должны визуально приглушаться"
    );
    assert_ne!(
        game.world.text(trap_id, p_trap_state),
        Some("open"),
        "первый удар тараном должен сбивать открытый капкан в перезарядку"
    );

    let hp_before_second = game.world.number_like(hut_id, p_hp).unwrap();
    let mut second_hit_dmg = 0.0;
    for _ in 0..120 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        let cur_hut = game.world.number_like(hut_id, p_hp).unwrap();
        if cur_hut < hp_before_second {
            second_hit_dmg = hp_before_second - cur_hut;
            break;
        }
    }
    assert!(
        (second_hit_dmg - ram_base_dmg).abs() < 0.5,
        "второй удар таранщика должен наносить обычный урон ({ram_base_dmg}), а вышло {second_hit_dmg}"
    );

    game.world.set_number(hut_id, p_stakes_stun, 0.0);
    let p_stake_cd = prop(&game, "stake_cd");
    game.world.set_number(rid, p_stake_cd, 0.0);
    game.world.set_number(rid, p_hp, 200.0);
    game.world.set_number(pig_id, p_shoot_cd, 9.0);
    game.step(StepInput::empty());
    let stake_dmg = 200.0 - game.world.number_like(rid, p_hp).unwrap();
    assert!(
        (stake_dmg - 0.65).abs() < 0.05,
        "броня таранщика должна резать урон кольев до 0.65, а вышло {stake_dmg}"
    );

    game.world.set_number(rid, p_hp, 0.0);
    let mut saw_rammer_death = false;
    let mut rammer_corpse = false;
    for _ in 0..120 {
        game.world.set_number(pig_id, p_shoot_cd, 9.0);
        game.step(StepInput::empty());
        if game.world.flag(rid, p_dying)
            && game
                .world
                .image(rid, property::IMAGE)
                .is_some_and(|i| image_names[i] == "wolf_rammer_death")
        {
            saw_rammer_death = true;
        }
        if game.world.flag(rid, p_corpse) {
            rammer_corpse = true;
            break;
        }
    }
    assert!(
        saw_rammer_death,
        "таранщик должен проигрывать wolf_rammer_death"
    );
    assert!(rammer_corpse, "таранщик должен становиться трупом");

    game.run_screen_function("restart_run", None, "test");
    assert_eq!(game.world.number_like(hut_id, p_fire_timer), Some(0.0));
    assert_eq!(game.world.number_like(hut_id, p_stakes_stun), Some(0.0));
    assert!(!game.world.ids().any(|id| game.world.flag(id, p_wall_fire)));
}

fn simulate_level_two_wave_one(
    buys: &[(i64, usize)],
    min_in_zone: usize,
) -> (bool, bool, f64, usize, usize, f64, f64, f64, f64) {
    let (mut game, _screens, warnings, _image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_max_hp = prop(&game, "max_hp");
    let p_damage = prop(&game, "damage");
    let p_collapsing = prop(&game, "hut_collapsing");
    let p_cauldron = prop(&game, "cauldron");
    let p_ready = prop(&game, "cauldron_ready");
    let p_wolf = prop(&game, "wolf");
    let p_wolf_id = prop(&game, "wolf_id");
    let p_torch = prop(&game, "wolf_torch");
    let p_rammer = prop(&game, "wolf_rammer");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");
    let cauldron_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_cauldron))
        .expect("котёл");

    game.world.set_number(hut_id, p_coins, 50_000.0);
    game.world.set_number(hut_id, p_fangs, 5.0);
    game.run_screen_function("on_enter_upgrades", None, "test");
    for &(node_id, times) in buys {
        game.world.set_number(ui_id, p_sel_index, node_id as f64);
        for _ in 0..times {
            game.run_screen_function("buy_selected_upgrade", None, "test");
        }
    }
    game.world.set_number(hut_id, p_coins, 0.0);
    game.world.set_number(hut_id, p_level, 2.0);
    game.run_screen_function("restart_run", None, "test");

    let mut seen_torch = BTreeSet::new();
    let mut seen_rammer = BTreeSet::new();
    let mut torch_hp = 0.0_f64;
    let mut torch_dmg = 0.0_f64;
    let mut rammer_hp = 0.0_f64;
    let mut rammer_dmg = 0.0_f64;
    let mut cleared = false;
    let mut collapsed = false;

    for _ in 0..3600 {
        let in_zone = game
            .world
            .ids()
            .filter(|&id| {
                game.world.flag(id, p_wolf)
                    && game
                        .world
                        .vec2(id, property::POSITION)
                        .is_some_and(|p| p[0] <= 20.6 && p[1] >= 5.8 && p[1] <= 12.6)
            })
            .count();
        if game.world.flag(cauldron_id, p_ready) && in_zone >= min_in_zone {
            game.run_screen_function("use_cauldron", None, "test");
        }
        game.step(StepInput::empty());
        if let Some(error) = game.code_error() {
            panic!("ошибка Lua на 2-м уровне: {}", error.message);
        }
        for id in game.world.ids() {
            if !game.world.flag(id, p_wolf) {
                continue;
            }
            let wid = game.world.number_like(id, p_wolf_id).unwrap().round() as i64;
            let hp = game.world.number_like(id, p_max_hp).unwrap();
            let dmg = game.world.number_like(id, p_damage).unwrap();
            if game.world.flag(id, p_rammer) {
                seen_rammer.insert(wid);
                rammer_hp = hp;
                rammer_dmg = dmg;
            } else if game.world.flag(id, p_torch) {
                seen_torch.insert(wid);
                torch_hp = hp;
                torch_dmg = dmg;
            }
        }
        let wave = game.world.number_like(hut_id, p_wave).unwrap().round() as i64;
        if wave >= 2 {
            cleared = true;
            break;
        }
        if game.world.flag(hut_id, p_collapsing) {
            collapsed = true;
            break;
        }
    }

    let coins = game.world.number_like(hut_id, p_coins).unwrap_or(0.0);
    (
        cleared,
        collapsed,
        coins,
        seen_torch.len(),
        seen_rammer.len(),
        torch_hp,
        torch_dmg,
        rammer_hp,
        rammer_dmg,
    )
}

#[test]
fn level_two_wave_one_spawns_four_rammers_stronger_torch_wolves_and_blocks_first_run() {
    let base_l1: Vec<(i64, usize)> = vec![
        (1, 1),
        (2, 3),
        (3, 3),
        (19, 3),
        (20, 3),
        (21, 2),
        (25, 3),
        (26, 3),
        (27, 2),
        (28, 2),
    ];
    let mut l1_with_traps2 = base_l1.clone();
    l1_with_traps2.extend_from_slice(&[(9, 2), (10, 2)]);

    let mut best_l1_coins = 0.0_f64;
    for min_in_zone in [2usize, 3, 4] {
        let (cleared, collapsed, coins, n_torch, n_rammer, t_hp, t_dmg, r_hp, r_dmg) =
            simulate_level_two_wave_one(&l1_with_traps2, min_in_zone);
        assert!(
            !cleared && collapsed,
            "1-я волна 2-го уровня не должна проходиться сборкой 1-го уровня при min_in_zone={min_in_zone}"
        );
        assert_eq!(
            n_rammer, 4,
            "на 1-й волне 2-го уровня должно быть 4 больших волка"
        );
        assert!(
            n_torch >= 10,
            "маленьких поджигателей должно быть не меньше 10: {n_torch}"
        );
        assert!(
            t_hp >= 14.0 && t_dmg >= 14.0,
            "поджигатели слишком слабые: hp={t_hp}, dmg={t_dmg}"
        );
        assert!(
            r_hp >= 22.0 && r_dmg >= 19.0,
            "таранщики слишком слабые: hp={r_hp}, dmg={r_dmg}"
        );
        best_l1_coins = best_l1_coins.max(coins);
    }
    assert!(
        best_l1_coins >= 80.0,
        "проигранный забег на 1-й волне 2-го уровня должен приносить монеты: вышло {best_l1_coins}"
    );

    for trophy_id in [4i64, 22, 29] {
        let mut with_trophy = base_l1.clone();
        with_trophy.push((trophy_id, 1));
        let (cleared, collapsed, _, _, _, _, _, _, _) =
            simulate_level_two_wave_one(&with_trophy, 3);
        assert!(
            !cleared && collapsed,
            "с одним стартовым трофеем {trophy_id} без дальнейшей прокачки 1-я волна 2-го уровня не должна проходиться с первого захода"
        );
    }

    let mut bow_path = base_l1.clone();
    bow_path.extend_from_slice(&[(29, 1), (33, 1)]);
    let (cleared, collapsed, _, n_torch, n_rammer, _, _, _, _) =
        simulate_level_two_wave_one(&bow_path, 3);
    assert!(
        cleared && !collapsed,
        "ветка лука с 1 уровнем наконечников должна проходить 1-ю волну 2-го уровня"
    );
    assert_eq!(n_rammer, 4);
    assert!(n_torch >= 10);

    let mut tar_path = l1_with_traps2.clone();
    tar_path.extend_from_slice(&[(22, 1), (23, 1)]);
    let (cleared, collapsed, _, _, _, _, _, _, _) = simulate_level_two_wave_one(&tar_path, 3);
    assert!(
        cleared && !collapsed,
        "ветка смолы с жаром толпы должна проходить 1-ю волну 2-го уровня"
    );

    let mut wood_path = l1_with_traps2.clone();
    wood_path.extend_from_slice(&[(4, 1), (5, 2)]);
    let (cleared, collapsed, _, _, _, _, _, _, _) = simulate_level_two_wave_one(&wood_path, 3);
    assert!(
        cleared && !collapsed,
        "ветка деревянного дома с шипами должна проходить 1-ю волну 2-го уровня"
    );
}

#[test]
fn save_progress_persists_across_reload_and_reset_starts_fresh() {
    let viewport = [1920.0_f32, 1080.0];
    let rects_overlap = |a: [f32; 4], b: [f32; 4]| -> bool {
        a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1]
    };

    let find_button_rect = |img: &str,
                            game: &Game,
                            screens: &engine::core::screens::ScreensConfig,
                            state: &ScreenState,
                            image_names: &[String]|
     -> Option<[f32; 4]> {
        let sid = state.active();
        let parts = screen_layout(&screens.screens[sid], sid, &game.world, state, viewport);
        parts.into_iter().find_map(|p| {
            let Part::Element(placed) = p else {
                return None;
            };
            let Element::Button {
                fill: Fill::Image { image, .. },
                ..
            } = placed.element
            else {
                return None;
            };
            (image_names[*image] == img).then_some(placed.rect)
        })
    };

    let click_rect = |rect: [f32; 4],
                      queue: &mut UiQueue,
                      mouse: &mut MouseState,
                      game: &mut Game,
                      screens: &engine::core::screens::ScreensConfig,
                      state: &mut ScreenState| {
        queue.push_mouse_move(rect[0] + rect[2] * 0.5, rect[1] + rect[3] * 0.5);
        queue.push_mouse_down();
        queue.push_mouse_up();
        screens::process_ui_queue(queue, mouse, game, screens, state, viewport);
    };

    let (mut game, screens, warnings, image_names, _) = load_three_pigs_raw();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    let menu_id = screen_id_by_name(&screens, "menu");
    let game_id = screen_id_by_name(&screens, "game");
    let upgrades_id = screen_id_by_name(&screens, "upgrades");
    let game_settings_id = screen_id_by_name(&screens, "game_settings");
    let upgrades_settings_id = screen_id_by_name(&screens, "upgrades_settings");

    let mut state = ScreenState::from_config(&screens);
    let mut queue = UiQueue::new();
    let mut mouse = MouseState::default();
    assert_eq!(state.active(), menu_id);
    assert!(!game.has_save());
    assert!(find_button_rect("menu_play_btn", &game, &screens, &state, &image_names).is_some());
    assert!(find_button_rect("menu_continue_btn", &game, &screens, &state, &image_names).is_none());
    assert!(find_button_rect("menu_new_game_btn", &game, &screens, &state, &image_names).is_none());

    let play_rect = find_button_rect("menu_play_btn", &game, &screens, &state, &image_names)
        .expect("кнопка ИГРАТЬ");
    click_rect(
        play_rect, &mut queue, &mut mouse, &mut game, &screens, &mut state,
    );
    assert_eq!(state.active(), game_id);

    let p_hut = prop(&game, "hut");
    let p_level = prop(&game, "level");
    let p_wave = prop(&game, "wave");
    let p_wave_rem = prop(&game, "wave_remaining");
    let p_brutes = prop(&game, "wave_brutes_remaining");
    let p_boss = prop(&game, "wave_boss_remaining");
    let p_coins = prop(&game, "coins");
    let p_fangs = prop(&game, "fangs");
    let p_highest = prop(&game, "highest_cleared_level");
    let p_hp = prop(&game, "hp");
    let p_max_hp = prop(&game, "max_hp");
    let p_run_won = prop(&game, "run_won");
    let p_tree_ui = prop(&game, "tree_ui");
    let p_sel_index = prop(&game, "sel_index");
    let p_tree_node = prop(&game, "tree_node");
    let p_node_id = prop(&game, "node_id");
    let p_node_level = prop(&game, "node_level");

    let hut_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_hut))
        .expect("хижина");
    game.world.set_number(hut_id, p_level, 1.0);
    game.world.set_number(hut_id, p_wave, 5.0);
    game.world.set_number(hut_id, p_wave_rem, 0.0);
    game.world.set_number(hut_id, p_brutes, 0.0);
    game.world.set_number(hut_id, p_boss, 0.0);
    game.world.set_number(hut_id, p_coins, 250.0);
    for _ in 0..160 {
        game.step(StepInput::empty());
        if game.world.flag(hut_id, p_run_won) {
            break;
        }
    }
    assert!(
        game.world.flag(hut_id, p_run_won),
        "1-й уровень должен завершиться победой"
    );
    assert!(
        game.has_save(),
        "после победы на 1-м уровне должно появиться сохранение"
    );
    assert!(game.take_save_changed());

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_id),
        &mut game,
        &screens,
        &mut state,
    );
    let ui_id = game
        .world
        .ids()
        .find(|&id| game.world.flag(id, p_tree_ui))
        .expect("tree_ui");
    game.world.set_number(ui_id, p_sel_index, 1.0);
    game.run_screen_function("buy_selected_upgrade", None, "test");
    game.world.set_number(ui_id, p_sel_index, 2.0);
    game.run_screen_function("buy_selected_upgrade", None, "test");
    assert!(game.take_save_changed());
    let coins_after_buy = game.world.number_like(hut_id, p_coins).unwrap();
    let saved_json = game.save_data().expect("json сохранения").to_string();

    let (mut game2, screens2, _, image_names2, _) = load_three_pigs_raw();
    game2.set_save_data(Some(saved_json.clone()));
    assert!(!game2.take_save_changed());
    let mut state2 = ScreenState::from_config(&screens2);
    state2.set_has_save(game2.has_save());
    let mut queue2 = UiQueue::new();
    let mut mouse2 = MouseState::default();

    assert!(find_button_rect("menu_play_btn", &game2, &screens2, &state2, &image_names2).is_none());
    let cont_rect = find_button_rect(
        "menu_continue_btn",
        &game2,
        &screens2,
        &state2,
        &image_names2,
    )
    .expect("кнопка ПРОДОЛЖИТЬ");
    let reset_rect = find_button_rect(
        "menu_new_game_btn",
        &game2,
        &screens2,
        &state2,
        &image_names2,
    )
    .expect("кнопка НАЧАТЬ ЗАНОВО");
    assert!(!rects_overlap(cont_rect, reset_rect));

    click_rect(
        cont_rect,
        &mut queue2,
        &mut mouse2,
        &mut game2,
        &screens2,
        &mut state2,
    );
    assert_eq!(state2.active(), game_id);

    let hut2 = game2
        .world
        .ids()
        .find(|&id| game2.world.flag(id, p_hut))
        .expect("хижина после загрузки");
    assert_eq!(game2.world.number_like(hut2, p_level), Some(2.0));
    assert_eq!(game2.world.number_like(hut2, p_wave), Some(1.0));
    assert_eq!(game2.world.number_like(hut2, p_wave_rem), Some(15.0));
    assert_eq!(game2.world.number_like(hut2, p_brutes), Some(4.0));
    assert_eq!(
        game2.world.number_like(hut2, p_coins),
        Some(coins_after_buy)
    );
    assert_eq!(game2.world.number_like(hut2, p_fangs), Some(1.0));
    assert_eq!(game2.world.number_like(hut2, p_highest), Some(1.0));
    assert_eq!(game2.world.number_like(hut2, p_max_hp), Some(155.0));
    assert_eq!(game2.world.number_like(hut2, p_hp), Some(155.0));
    let hut_img = game2.world.image(hut2, property::IMAGE).unwrap();
    assert_eq!(image_names2[hut_img], "straw_hut_w1");

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_id),
        &mut game2,
        &screens2,
        &mut state2,
    );
    let node_level = |id_num: f64| -> f64 {
        game2
            .world
            .ids()
            .find(|&id| {
                game2.world.flag(id, p_tree_node)
                    && game2.world.number_like(id, p_node_id) == Some(id_num)
            })
            .and_then(|id| game2.world.number_like(id, p_node_level))
            .unwrap_or(-1.0)
    };
    assert_eq!(node_level(1.0), 1.0);
    assert_eq!(node_level(2.0), 1.0);

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(upgrades_settings_id),
        &mut game2,
        &screens2,
        &mut state2,
    );
    let upg_back = find_button_rect("menu_back_btn", &game2, &screens2, &state2, &image_names2)
        .expect("НАЗАД в настройках дерева");
    let upg_reset = find_button_rect(
        "menu_new_game_btn",
        &game2,
        &screens2,
        &state2,
        &image_names2,
    )
    .expect("НАЧАТЬ ЗАНОВО в настройках дерева");
    assert!(!rects_overlap(upg_back, upg_reset));

    screens::apply_command(
        screens::ButtonCommand::ShowScreen(game_id),
        &mut game2,
        &screens2,
        &mut state2,
    );
    screens::apply_command(
        screens::ButtonCommand::ShowScreen(game_settings_id),
        &mut game2,
        &screens2,
        &mut state2,
    );
    let set_cont = find_button_rect(
        "settings_continue_btn",
        &game2,
        &screens2,
        &state2,
        &image_names2,
    )
    .expect("ПРОДОЛЖИТЬ в настройках боя");
    let set_reset = find_button_rect(
        "menu_new_game_btn",
        &game2,
        &screens2,
        &state2,
        &image_names2,
    )
    .expect("НАЧАТЬ ЗАНОВО в настройках боя");
    assert!(!rects_overlap(set_cont, set_reset));

    click_rect(
        set_reset,
        &mut queue2,
        &mut mouse2,
        &mut game2,
        &screens2,
        &mut state2,
    );
    assert_eq!(state2.active(), game_id);
    assert!(!game2.has_save(), "НАЧАТЬ ЗАНОВО должно стирать сохранение");
    assert!(game2.save_data().is_none());
    assert!(game2.take_save_changed());
    let hut_reset = game2
        .world
        .ids()
        .find(|&id| game2.world.flag(id, p_hut))
        .expect("хижина после сброса");
    assert_eq!(game2.world.number_like(hut_reset, p_level), Some(1.0));
    assert_eq!(game2.world.number_like(hut_reset, p_wave), Some(1.0));
    assert_eq!(game2.world.number_like(hut_reset, p_wave_rem), Some(8.0));
    assert_eq!(game2.world.number_like(hut_reset, p_hp), Some(100.0));
    assert_eq!(game2.world.number_like(hut_reset, p_max_hp), Some(100.0));
    assert_eq!(game2.world.number_like(hut_reset, p_coins), Some(0.0));
    assert_eq!(game2.world.number_like(hut_reset, p_fangs), Some(0.0));
    assert_eq!(game2.world.number_like(hut_reset, p_highest), Some(0.0));
    let reset_img = game2.world.image(hut_reset, property::IMAGE).unwrap();
    assert_eq!(image_names2[reset_img], "straw_hut");

    let (mut game3, screens3, _, image_names3, _) = load_three_pigs_raw();
    game3.set_save_data(Some(saved_json));
    let mut state3 = ScreenState::from_config(&screens3);
    state3.set_has_save(game3.has_save());
    let mut queue3 = UiQueue::new();
    let mut mouse3 = MouseState::default();
    let menu_reset = find_button_rect(
        "menu_new_game_btn",
        &game3,
        &screens3,
        &state3,
        &image_names3,
    )
    .expect("НАЧАТЬ ЗАНОВО на главном меню");
    click_rect(
        menu_reset,
        &mut queue3,
        &mut mouse3,
        &mut game3,
        &screens3,
        &mut state3,
    );
    assert_eq!(state3.active(), game_id);
    assert!(!game3.has_save());
    assert!(game3.take_save_changed());

    let (mut game4, screens4, _, image_names4, _) = load_three_pigs_raw();
    game4.set_save_data(Some("{broken-json".to_string()));
    let mut state4 = ScreenState::from_config(&screens4);
    state4.set_has_save(game4.has_save());
    assert!(!game4.has_save());
    assert!(find_button_rect("menu_play_btn", &game4, &screens4, &state4, &image_names4).is_some());
    assert!(
        find_button_rect(
            "menu_continue_btn",
            &game4,
            &screens4,
            &state4,
            &image_names4
        )
        .is_none()
    );

    let (mut game5, screens5, _, image_names5, _) = load_three_pigs_raw();
    game5.set_save_data(Some(r#"{"v":999,"level":5,"coins":999}"#.to_string()));
    let mut state5 = ScreenState::from_config(&screens5);
    state5.set_has_save(game5.has_save());
    let mut queue5 = UiQueue::new();
    let mut mouse5 = MouseState::default();
    let bad_ver_cont = find_button_rect(
        "menu_continue_btn",
        &game5,
        &screens5,
        &state5,
        &image_names5,
    )
    .expect("кнопка ПРОДОЛЖИТЬ при несовместимой версии");
    click_rect(
        bad_ver_cont,
        &mut queue5,
        &mut mouse5,
        &mut game5,
        &screens5,
        &mut state5,
    );
    assert!(!game5.has_save());
    assert!(game5.take_save_changed());
    let hut5 = game5
        .world
        .ids()
        .find(|&id| game5.world.flag(id, p_hut))
        .expect("хижина при несовместимом сохранении");
    assert_eq!(game5.world.number_like(hut5, p_level), Some(1.0));
    assert_eq!(game5.world.number_like(hut5, p_coins), Some(0.0));
}
