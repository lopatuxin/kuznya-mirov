use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::property;
use engine::core::scene::LayerView;
use engine::core::screens::ScreensConfig;
use engine::core::world_elements::{OverlayRun, compute_world_draws, overlay_runs};
use engine::data::load::{ImageVerdict, load_rest_with_stamps, read_entry};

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

fn load_three_pigs() -> (
    Game,
    ScreensConfig,
    Vec<engine::data::error::GameError>,
    Vec<String>,
) {
    let game_json = read_text("game.json");
    let (config, mut warnings) =
        read_entry(&game_json).unwrap_or_else(|e| panic!("game.json не разобран: {e:?}"));
    assert_eq!(config.scene.width, 32);
    assert_eq!(config.scene.height, 18);
    assert!(config.scene.y_sort);

    let fonts: Vec<(String, Option<Vec<u8>>)> = config
        .files
        .fonts
        .iter()
        .map(|(name, path)| (name.clone(), fs::read(three_pigs_dir().join(path)).ok()))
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
        &[],
        &[],
        &images,
        Some(&read_text("code.lua")),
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
    (game, screens, warnings, image_names)
}

#[test]
fn three_pigs_map_loads_without_errors_or_warnings() {
    let (_game, _screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    assert_eq!(image_names.len(), 22);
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

    let final_wolves = game
        .world
        .ids()
        .filter(|&id| game.world.flag(id, p_wolf))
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
        pig_frames.contains(&12),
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
        final_shadows <= final_wolves + 1,
        "остались лишние тени: теней {final_shadows}, волков {final_wolves}"
    );
}

#[test]
fn hut_and_wolf_health_bars_track_damage_and_color_bands() {
    let (mut game, screens, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");

    let p_hut = prop(&game, "hut");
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
