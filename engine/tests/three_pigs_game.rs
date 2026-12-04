use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::property;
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

fn load_three_pigs() -> (Game, Vec<engine::data::error::GameError>, Vec<String>) {
    let game_json = read_text("game.json");
    let (config, mut warnings) =
        read_entry(&game_json).unwrap_or_else(|e| panic!("game.json не разобран: {e:?}"));
    assert_eq!(config.scene.width, 32);
    assert_eq!(config.scene.height, 18);
    assert!(config.scene.y_sort);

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

    let (game, _screens, rest_warnings, packed_images) = load_rest_with_stamps(
        &game_json,
        config,
        Some(&read_text("properties.json")),
        Some(&read_text("scene.json")),
        Some(&read_text("rules.json")),
        Some(&read_text("screens.json")),
        &[],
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
    (game, warnings, image_names)
}

#[test]
fn three_pigs_map_loads_without_errors_or_warnings() {
    let (_game, warnings, image_names) = load_three_pigs();
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    assert_eq!(image_names.len(), 13);
}

#[test]
fn wolves_run_attack_hut_and_pig_shoots_stones() {
    let (mut game, warnings, image_names) = load_three_pigs();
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
