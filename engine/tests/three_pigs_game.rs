use std::fs;
use std::path::PathBuf;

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

#[test]
fn three_pigs_map_loads_without_errors_or_warnings() {
    let game_json = read_text("game.json");
    let (config, mut warnings) =
        read_entry(&game_json).unwrap_or_else(|e| panic!("game.json не разобран: {e:?}"));
    assert_eq!(config.scene.width, 32);
    assert_eq!(config.scene.height, 18);
    assert!(config.scene.y_sort);

    let images: Vec<(String, ImageVerdict)> = config
        .files
        .images
        .iter()
        .map(|decl| (decl.name.clone(), png_verdict(&decl.path)))
        .collect();

    let (_game, _screens, rest_warnings, packed_images) = load_rest_with_stamps(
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
        None,
        false,
        &[],
        None,
        &[],
        &[],
        &[],
    )
    .unwrap_or_else(|e| panic!("карта «Трёх поросят» не загрузилась: {e:?}"));

    warnings.extend(rest_warnings);
    assert_eq!(warnings, Vec::new(), "{warnings:?}");
    assert_eq!(packed_images.len(), 3);
}
