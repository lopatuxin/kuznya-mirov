use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::property;
use engine::core::scene::pointer_hit;
use engine::core::shapes::Body;
use engine::core::skeleton::{Blend, Playing, PoseScratch, Skeleton};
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

fn assert_new_hero_motion_on_stand(game: &Game, motion_name: &str) -> Stand {
    let motions = read("motions.json");
    let stand = Stand::build(game, &motions, motion_name, StandView::Side, [800.0, 600.0])
        .unwrap_or_else(|e| panic!("{motion_name} не собрался на стенде: {e:?}"));
    assert!(stand.frames > 20);
    assert!(stand.bones.len() >= 52);
    assert!(
        stand.analysis.end_gap.is_none(),
        "шов цикла {motion_name}: {:?}",
        stand.analysis.end_gap
    );
    let models = stand.game().world.models();
    let palitsa = models.index_of("palitsa").expect("дубина на стенде");
    let shield = models.index_of("shield_teardrop").expect("щит на стенде");
    assert_eq!(stand.held(), [Some(shield), Some(palitsa)]);
    let draws = model_draws(stand.game());
    assert_eq!(draws.instances[palitsa].len(), 1);
    assert_eq!(draws.instances[shield].len(), 1);
    assert_smooth_palitsa_motion(&stand, motion_name);
    stand
}

fn wrap_deg(delta: f32) -> f32 {
    (delta + 180.0).rem_euclid(360.0) - 180.0
}

fn palitsa_tip_local(palitsa: &engine::core::model::Model) -> [f32; 3] {
    let mut tip = [0.0f32; 3];
    let mut best_d2 = 0.0f32;
    for part in &palitsa.parts {
        for vertex in &part.vertices {
            let p = vertex.position;
            let d2 = p[0] * p[0] + p[1] * p[1] + p[2] * p[2];
            if d2 > best_d2 {
                best_d2 = d2;
                tip = p;
            }
        }
    }
    tip
}

fn count_cyclic_reversals(values: &[f32], eps: f32) -> usize {
    let count = values.len();
    let signs: Vec<i8> = (0..count)
        .filter_map(|step| {
            let delta = values[(step + 1) % count] - values[step];
            if delta > eps {
                Some(1)
            } else if delta < -eps {
                Some(-1)
            } else {
                None
            }
        })
        .collect();
    if signs.len() < 2 {
        return 0;
    }
    (0..signs.len())
        .filter(|&i| signs[i] != signs[(i + 1) % signs.len()])
        .count()
}

fn sample_palitsa_angles(stand: &Stand, motion_name: &str, samples: usize) -> (Vec<f32>, Vec<f32>) {
    let models = stand.game().world.models();
    let hero = models.index_of("hero_base").expect("модель нового героя");
    let skeleton = models
        .get(hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let palitsa = models
        .index_of("palitsa")
        .and_then(|idx| models.get(idx))
        .expect("модель палицы");
    let clip = skeleton
        .clip_named(motion_name)
        .unwrap_or_else(|| panic!("клип {motion_name} не найден"));
    let length = skeleton.clips[clip].length;
    let tip_local = palitsa_tip_local(palitsa);

    let mut scratch = PoseScratch::default();
    let mut yaws = Vec::with_capacity(samples);
    let mut pitches = Vec::with_capacity(samples);
    for step in 0..samples {
        skeleton.pose(
            &Blend::single(Playing {
                clip: Some(clip),
                time: length * (step as f32 / samples as f32),
                looped: true,
            }),
            &mut scratch,
        );
        let m = skeleton
            .hold_item(palitsa, false, &mut scratch)
            .expect("палица в правой руке");
        let dx = m[0][0] * tip_local[0] + m[1][0] * tip_local[1] + m[2][0] * tip_local[2];
        let dy = m[0][1] * tip_local[0] + m[1][1] * tip_local[1] + m[2][1] * tip_local[2];
        let dz = m[0][2] * tip_local[0] + m[1][2] * tip_local[1] + m[2][2] * tip_local[2];
        let dir_len = (dx * dx + dy * dy + dz * dz).sqrt().max(1e-6);
        yaws.push((dx / dir_len).atan2(dy / dir_len).to_degrees());
        pitches.push((dz / dir_len).clamp(-1.0, 1.0).asin().to_degrees());
    }
    (yaws, pitches)
}

fn assert_smooth_palitsa_motion(stand: &Stand, motion_name: &str) {
    let samples = 64usize;
    let (yaws, pitches) = sample_palitsa_angles(stand, motion_name, samples);
    let mut max_d2_yaw = 0.0f32;
    let mut max_d2_pitch = 0.0f32;
    for step in 0..samples {
        let prev = (step + samples - 1) % samples;
        let next = (step + 1) % samples;
        let d_yaw_prev = wrap_deg(yaws[step] - yaws[prev]);
        let d_yaw_next = wrap_deg(yaws[next] - yaws[step]);
        let d_pitch_prev = pitches[step] - pitches[prev];
        let d_pitch_next = pitches[next] - pitches[step];
        max_d2_yaw = max_d2_yaw.max(wrap_deg(d_yaw_next - d_yaw_prev).abs());
        max_d2_pitch = max_d2_pitch.max((d_pitch_next - d_pitch_prev).abs());
    }
    let pitch_reversals = count_cyclic_reversals(&pitches, 1e-4);

    assert!(
        max_d2_yaw < 1.0,
        "рывок рыскания палицы в {motion_name}: max|d2yaw|={max_d2_yaw:.2}°"
    );
    assert!(
        max_d2_pitch < 0.75,
        "рывок тангажа палицы в {motion_name}: max|d2pitch|={max_d2_pitch:.2}°"
    );
    assert_eq!(
        pitch_reversals, 2,
        "лишний перелом маха палицы в {motion_name}: pitch_reversals={pitch_reversals}"
    );
}

fn column_unit(matrix: [[f32; 4]; 4], col: usize) -> [f32; 3] {
    let [x, y, z] = [matrix[col][0], matrix[col][1], matrix[col][2]];
    let len = (x * x + y * y + z * z).sqrt().max(1e-6);
    [x / len, y / len, z / len]
}

fn rotation_step_deg(a: [[f32; 4]; 4], b: [[f32; 4]; 4]) -> f32 {
    let trace: f32 = (0..3)
        .map(|col| {
            let ca = column_unit(a, col);
            let cb = column_unit(b, col);
            ca[0] * cb[0] + ca[1] * cb[1] + ca[2] * cb[2]
        })
        .sum();
    ((trace - 1.0) * 0.5).clamp(-1.0, 1.0).acos().to_degrees()
}

fn mean_segment_forward_pitch_deg(skeleton: &Skeleton, clip: usize, from: usize, to: usize) -> f32 {
    let samples = 16usize;
    let length = skeleton.clips[clip].length;
    let mut scratch = PoseScratch::default();
    let mut sum = 0.0f32;
    for step in 0..samples {
        skeleton.pose(
            &Blend::single(Playing {
                clip: Some(clip),
                time: length * (step as f32 / samples as f32),
                looped: true,
            }),
            &mut scratch,
        );
        let a = scratch.globals()[from][3];
        let b = scratch.globals()[to][3];
        sum += (b[1] - a[1]).atan2(b[2] - a[2]).to_degrees();
    }
    sum / samples as f32
}

#[test]
fn new_hero_run_keeps_straight_back_with_forward_lean() {
    let game = start();
    let models = game.world.models();
    let hero = models.index_of("hero_base").expect("модель нового героя");
    let skeleton = models
        .get(hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let walk = skeleton
        .clip_named("ходьба_нового_героя")
        .expect("клип ходьбы нового героя");
    let run = skeleton
        .clip_named("бег_нового_героя")
        .expect("клип бега нового героя");
    let hips = skeleton.bone_named("mixamorig:Hips").expect("кость таза");
    let spine1 = skeleton
        .bone_named("mixamorig:Spine1")
        .expect("кость поясницы");
    let neck = skeleton.bone_named("mixamorig:Neck").expect("кость шеи");

    let walk_lean = mean_segment_forward_pitch_deg(skeleton, walk, hips, neck);
    let run_lean = mean_segment_forward_pitch_deg(skeleton, run, hips, neck);
    assert!(
        run_lean > walk_lean + 1.0 && run_lean < walk_lean + 12.0,
        "наклон бега относительно шага: walk={walk_lean:.1}° run={run_lean:.1}°"
    );

    let walk_hunch = mean_segment_forward_pitch_deg(skeleton, walk, spine1, neck)
        - mean_segment_forward_pitch_deg(skeleton, walk, hips, spine1);
    let run_hunch = mean_segment_forward_pitch_deg(skeleton, run, spine1, neck)
        - mean_segment_forward_pitch_deg(skeleton, run, hips, spine1);
    assert!(
        (run_hunch - walk_hunch).abs() < 5.0,
        "сутулость в беге сильно отличается от шага: walk={walk_hunch:.1}° run={run_hunch:.1}°"
    );
}

#[test]
fn new_hero_walk_builds_cleanly_on_stand() {
    let game = start();
    assert_new_hero_motion_on_stand(&game, "ходьба_нового_героя");
}

#[test]
fn new_hero_run_builds_cleanly_on_stand() {
    let game = start();
    let game_models = game.world.models();
    let game_hero = game_models
        .index_of("hero_base")
        .expect("модель нового героя");
    let game_skeleton = game_models
        .get(game_hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let game_run_clip = game_skeleton
        .clip_named("бег_нового_героя")
        .expect("клип бега в game.json");
    assert_eq!(game_skeleton.run, Some(game_run_clip));

    let stand = assert_new_hero_motion_on_stand(&game, "бег_нового_героя");
    let models = stand.game().world.models();
    let hero = models.index_of("hero_base").expect("модель нового героя");
    let skeleton = models
        .get(hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let clip = skeleton
        .clip_named("бег_нового_героя")
        .expect("клип бега нового героя");
    let length = skeleton.clips[clip].length;
    let [left_hand, right_hand] = skeleton.hands.expect("кисти нового героя");
    let shield_model = models
        .index_of("shield_teardrop")
        .and_then(|idx| models.get(idx))
        .expect("модель щита");
    let palitsa_model = models
        .index_of("palitsa")
        .and_then(|idx| models.get(idx))
        .expect("модель палицы");

    let samples = 32usize;
    let mut scratch = PoseScratch::default();
    let mut hand_poses = Vec::with_capacity(samples);
    for step in 0..samples {
        let blend = Blend::single(Playing {
            clip: Some(clip),
            time: length * (step as f32 / samples as f32),
            looped: true,
        });
        skeleton.pose(&blend, &mut scratch);
        let left_item = skeleton
            .hold_item(shield_model, false, &mut scratch)
            .expect("щит в левой руке");
        let right_item = skeleton
            .hold_item(palitsa_model, false, &mut scratch)
            .expect("палица в правой руке");
        let left_pos = [left_item[3][0], left_item[3][1], left_item[3][2]];
        let right_pos = [right_item[3][0], right_item[3][1], right_item[3][2]];
        assert!(
            (0.75..=1.40).contains(&left_pos[2]) && (0.75..=1.40).contains(&right_pos[2]),
            "высота кистей на фазе {step}: left={left_pos:?} right={right_pos:?}"
        );
        assert!(
            left_pos[0] > 0.05 && right_pos[0] < -0.10,
            "стороны кистей на фазе {step}: left={left_pos:?} right={right_pos:?}"
        );
        hand_poses.push((
            scratch.globals()[left_hand],
            scratch.globals()[right_hand],
            left_pos,
            right_pos,
        ));
    }

    for step in 0..samples {
        let next = (step + 1) % samples;
        let (l0, r0, lp0, rp0) = hand_poses[step];
        let (l1, r1, lp1, rp1) = hand_poses[next];
        for (label, p0, p1) in [("left", lp0, lp1), ("right", rp0, rp1)] {
            let dist =
                ((p1[0] - p0[0]).powi(2) + (p1[1] - p0[1]).powi(2) + (p1[2] - p0[2]).powi(2))
                    .sqrt();
            assert!(
                dist < 0.10,
                "скачок позиции кисти {label} между {step} и {next}: {dist:.3} м"
            );
        }
        for (label, m0, m1) in [("left", l0, l1), ("right", r0, r1)] {
            let angle_deg = rotation_step_deg(m0, m1);
            assert!(
                angle_deg < 25.0,
                "скачок поворота кисти {label} между {step} и {next}: {angle_deg:.1}°"
            );
        }
    }
}
