use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::property;
use engine::core::scene::pointer_hit;
use engine::core::shapes::Body;
use engine::data::load::{ImageVerdict, ModelFile, load_rest_with_motions, read_entry};
use engine::data::stand::{Stand, StandView};
use engine::render::models::model_draws;

fn game_path(name: &str) -> PathBuf {
    let mut path = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    path.push("..");
    path.push("games");
    path.push("byliny");
    path.push(name);
    path
}

fn read(name: &str) -> String {
    let path = game_path(name);
    fs::read_to_string(&path).unwrap_or_else(|e| panic!("не смог прочитать {path:?}: {e}"))
}

fn start() -> Game {
    let entry = include_str!("../../games/byliny/game.json");
    let (config, entry_warnings) = read_entry(entry).expect("читается описание игры");
    assert!(entry_warnings.is_empty(), "{entry_warnings:?}");
    let fonts = [(
        String::from("ui"),
        Some(include_bytes!("../../games/byliny/fonts/Rubik.ttf").to_vec()),
    )];
    let tables = [(
        String::from("encounters"),
        Some(include_str!("../../games/byliny/encounters.json").to_owned()),
    )];
    let image = ImageVerdict::Ok {
        width: 4,
        height: 4,
        pixels: vec![200; 64],
    };
    let model_files: Vec<(String, ModelFile)> = config
        .files
        .models
        .iter()
        .map(|decl| {
            let bytes =
                fs::read(game_path(&decl.path)).unwrap_or_else(|e| panic!("{}: {e}", decl.path));
            let images = (0..8).map(|index| (index, image.clone())).collect();
            (
                decl.name.clone(),
                ModelFile {
                    bytes: Some(bytes),
                    images,
                },
            )
        })
        .collect();
    let motions = config.files.motions.as_deref().map(read);
    let (mut game, _, warnings, _) = load_rest_with_motions(
        entry,
        config,
        Some(include_str!("../../games/byliny/properties.json")),
        Some(include_str!("../../games/byliny/scene.json")),
        Some(include_str!("../../games/byliny/rules.json")),
        Some(include_str!("../../games/byliny/screens.json")),
        &fonts,
        &[],
        &[],
        &[],
        Some(include_str!("../../games/byliny/code.lua")),
        false,
        &tables,
        None,
        &[],
        &[],
        &[],
        &model_files,
        None,
        &[],
        motions.as_deref(),
    )
    .expect("каркас запускается по своим игровым файлам");
    let mut all_warnings = entry_warnings;
    all_warnings.extend(warnings);
    all_warnings.retain(|warning| !warning.message.contains("не сжата"));
    assert!(all_warnings.is_empty(), "{all_warnings:?}");
    advance(&mut game, 1);
    game
}

fn flagged(game: &Game, property: &str) -> Vec<u32> {
    let flag = game.properties.resolve(property).expect(property);
    game.world
        .ids()
        .filter(|&object| game.world.flag(object, flag))
        .collect()
}

fn number(game: &Game, object: u32, property: &str) -> f64 {
    let field = game.properties.resolve(property).expect(property);
    game.world.number_like(object, field).expect(property)
}

fn advance(game: &mut Game, steps: usize) {
    for _ in 0..steps {
        game.step(StepInput::empty());
        assert!(game.code_error().is_none(), "{:?}", game.code_error());
    }
}

fn press(game: &mut Game, code: &str, aim: [f64; 2]) {
    game.set_cursor_cell(aim);
    tap(game, code);
}

fn tap(game: &mut Game, code: &str) {
    game.key_down(code);
    game.key_up(code);
    let input = game.take_input_snapshot();
    game.step(input);
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
}

fn click_body(game: &mut Game, enemy: u32) {
    let camera = game.camera_3d([1280.0, 720.0]).unwrap();
    let body = Body::of_object(&game.world, enemy).unwrap();
    let window = camera
        .project([
            body.center[0],
            body.center[1],
            body.base + body.height / 2.0,
        ])
        .unwrap();
    let hit = pointer_hit(&game.world, &game.scene, &camera, window).unwrap();
    game.set_cursor_point(hit, Some(camera.ray_origin(window)));
    tap(game, "MouseLeft");
}

fn center(game: &Game, object: u32) -> [f64; 2] {
    Body::of_object(&game.world, object)
        .or_else(|| Body::of_model(&game.world, object))
        .unwrap()
        .center
}

fn fight(game: &mut Game, hero: u32) -> bool {
    let mut saw_telegraph = false;
    for _ in 0..130 {
        let enemies = flagged(game, "enemy");
        if enemies.is_empty() {
            return saw_telegraph;
        }
        assert!(flagged(game, "hero_dead").is_empty());
        let [x, y] = center(game, hero);
        let distance = |id| {
            let [ex, ey] = center(game, id);
            (ex - x).hypot(ey - y)
        };
        let nearby = enemies.iter().filter(|&&id| distance(id) <= 3.2).count();
        let enemy = *enemies
            .iter()
            .min_by(|&&a, &&b| distance(a).total_cmp(&distance(b)))
            .unwrap();
        let [ex, ey] = center(game, enemy);
        if number(game, hero, "health") + 40.0 < number(game, hero, "max_health") {
            press(game, "KeyQ", [ex, ey]);
        }
        if flagged(game, "telegraph").is_empty() {
            if nearby >= 2 && number(game, hero, "rage") >= 35.0 {
                press(game, "KeyF", [ex, ey]);
            }
            if game.world.is_alive(enemy) {
                click_body(game, enemy);
            }
        } else {
            saw_telegraph = true;
            let away = [x + (x - ex) * 5.0, y + (y - ey) * 5.0];
            press(game, "MouseLeft", away);
            press(game, "Space", away);
        }
        advance(game, 24);
    }
    panic!("враги остались на поле боя");
}

#[test]
fn shift_held_turns_the_run_into_a_walk_and_back() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    press(&mut game, "MouseLeft", [31.0, 47.5]);
    advance(&mut game, 15);
    assert_eq!(number(&game, hero, "walk_speed"), 10.0);
    let (run_clip, walk_clip) = {
        let skeleton = game
            .world
            .model_of(hero)
            .unwrap()
            .skeleton
            .as_ref()
            .unwrap();
        (
            skeleton.run.expect("бег назван в модели героя"),
            skeleton.walk,
        )
    };
    assert_eq!(current_clip(&game, hero), Some(run_clip));
    game.key_down("ShiftLeft");
    let input = game.take_input_snapshot();
    game.step(input);
    advance(&mut game, 15);
    assert_eq!(number(&game, hero, "walk_speed"), 6.5);
    assert_eq!(current_clip(&game, hero), walk_clip);
    game.key_up("ShiftLeft");
    let input = game.take_input_snapshot();
    game.step(input);
    advance(&mut game, 15);
    assert_eq!(number(&game, hero, "walk_speed"), 10.0);
    assert_eq!(current_clip(&game, hero), Some(run_clip));
}

fn current_clip(game: &Game, hero: u32) -> Option<usize> {
    let skeleton = game
        .world
        .model_of(hero)
        .unwrap()
        .skeleton
        .as_ref()
        .unwrap();
    game.world
        .motion(hero)
        .blend(skeleton)
        .current()
        .playing
        .clip
}

#[test]
fn first_click_walks_into_a_live_encounter() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    let entrance = game.world.vec2(hero, property::POSITION).unwrap();
    assert!(game.scene.is_3d());
    assert_eq!(flagged(&game, "bridge_gate").len(), 1);

    press(&mut game, "MouseLeft", [31.0, 47.5]);
    advance(&mut game, 115);

    let position = game.world.vec2(hero, property::POSITION).unwrap();
    assert!(position[1] < entrance[1] - 4.0, "{position:?}");
    assert!(flagged(&game, "enemy").len() > 2);
    advance(&mut game, 180);
    assert!(number(&game, hero, "health") < number(&game, hero, "max_health"));
}

#[test]
fn defeat_and_retry_reset_the_fight() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    let entrance = game.world.vec2(hero, property::POSITION).unwrap();
    press(&mut game, "MouseLeft", [31.0, 47.5]);
    advance(&mut game, 115);

    let health = game.properties.resolve("health").unwrap();
    game.world.set_number(hero, health, 1.0);
    advance(&mut game, 240);
    assert_eq!(flagged(&game, "hero_dead"), [hero]);

    press(&mut game, "KeyR", [31.0, 47.5]);
    advance(&mut game, 1);
    assert!(flagged(&game, "hero_dead").is_empty());
    assert_eq!(game.world.vec2(hero, property::POSITION), Some(entrance));
    assert_eq!(
        number(&game, hero, "health"),
        number(&game, hero, "max_health")
    );
    assert_eq!(flagged(&game, "bridge_gate").len(), 1);
}

#[test]
fn wide_strike_clears_a_pack_and_the_spoils_can_be_equipped() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    press(&mut game, "MouseLeft", [31.0, 47.5]);
    advance(&mut game, 115);

    let pack = flagged(&game, "enemy");
    assert_eq!(pack.len(), 3);
    let hero_position = game.world.vec2(hero, property::POSITION).unwrap();
    let health = game.properties.resolve("health").unwrap();
    for (&enemy, offset) in pack.iter().zip([-1.0, 0.0, 1.0]) {
        game.world.set_vec2(
            enemy,
            property::POSITION,
            [hero_position[0] + offset, hero_position[1] - 1.2],
        );
        game.world.set_number(enemy, health, 1.0);
    }
    press(
        &mut game,
        "KeyF",
        [hero_position[0] + 0.43, hero_position[1] - 2.0],
    );

    assert!(flagged(&game, "enemy").is_empty());
    assert!(!flagged(&game, "loot").is_empty());
    assert_eq!(number(&game, hero, "level"), 2.0);
    assert!(!flagged(&game, "wide_swing").is_empty());
    let aim = [31.0, 47.5];
    press(&mut game, "KeyE", aim);
    press(&mut game, "KeyI", aim);
    assert_eq!(flagged(&game, "bag_open"), [hero]);
    press(&mut game, "Digit1", aim);
    let gear = game.properties.resolve("gear_text").unwrap();
    assert!(game.world.text(hero, gear).unwrap().contains("Кистень"));
    press(&mut game, "KeyI", aim);
    press(&mut game, "Digit2", aim);
    assert!(number(&game, hero, "max_health") > 100.0);

    press(&mut game, "MouseLeft", [31.0, 38.5]);
    advance(&mut game, 150);
    assert!(flagged(&game, "enemy").len() >= 12);
    assert_eq!(flagged(&game, "bridge_gate").len(), 1);
}

#[test]
fn a_round_through_all_three_encounters_opens_the_bridge() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    for (waypoint, is_guardian) in [
        ([31.0, 48.8], false),
        ([31.0, 38.1], false),
        ([31.0, 28.8], true),
    ] {
        press(&mut game, "MouseLeft", waypoint);
        advance(&mut game, 130);
        assert!(!flagged(&game, "enemy").is_empty());
        assert_eq!(fight(&mut game, hero), is_guardian);

        let loot = flagged(&game, "loot");
        if let Some(&object) = loot.last() {
            let point = center(&game, object);
            press(&mut game, "MouseLeft", point);
            advance(&mut game, 90);
            press(&mut game, "KeyE", point);
            press(&mut game, "KeyI", point);
            press(&mut game, "Digit1", point);
            press(&mut game, "KeyI", point);
        }
        press(&mut game, "Digit2", waypoint);
    }
    assert_eq!(flagged(&game, "run_won"), [hero]);
    assert!(flagged(&game, "bridge_gate").is_empty());

    press(&mut game, "MouseLeft", [31.0, 12.2]);
    advance(&mut game, 220);

    assert!(center(&game, hero)[1] < 16.0);

    game.new_game();
    advance(&mut game, 1);
    assert!(flagged(&game, "run_won").is_empty());
    assert_eq!(flagged(&game, "bridge_gate").len(), 1);
}

#[test]
fn new_hero_walk_builds_cleanly_on_stand() {
    let game = start();
    let motions = read("motions.json");
    let stand = Stand::build(
        &game,
        &motions,
        "ходьба_нового_героя",
        StandView::Side,
        [800.0, 600.0],
    )
    .expect("ходьба нового героя собирается на стенде");
    assert!(stand.frames > 20);
    assert!(stand.bones.len() >= 52);
    assert!(
        stand.analysis.end_gap.is_none(),
        "шов цикла ходьбы: {:?}",
        stand.analysis.end_gap
    );
    let models = stand.game().world.models();
    let palitsa = models.index_of("palitsa").expect("дубина на стенде");
    let shield = models.index_of("shield_teardrop").expect("щит на стенде");
    assert_eq!(stand.held(), [Some(shield), Some(palitsa)]);
    let draws = model_draws(stand.game());
    assert_eq!(draws.instances[palitsa].len(), 1);
    assert_eq!(draws.instances[shield].len(), 1);
}
