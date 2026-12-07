use std::fs;
use std::path::PathBuf;

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::property;
use engine::core::shapes::Body;
use engine::core::skeleton::{Blend, Playing, PoseScratch, Skeleton};
use engine::data::load::{
    ImageVerdict, ModelFile, load_rest_with_motions, read_entry, terrain_image_paths,
};
use engine::data::stand::{Stand, StandView};
use engine::render::models::{model_draws, model_draws_with_motion, sway_objects_3d};
use engine::render::water_map::build_water_map;
use engine::render::wind::Motion;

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

fn png_verdict(name: &str) -> ImageVerdict {
    let bytes =
        fs::read(game_path(name)).unwrap_or_else(|e| panic!("не смог прочитать {name}: {e}"));
    let width = u32::from_be_bytes(bytes[16..20].try_into().unwrap());
    let height = u32::from_be_bytes(bytes[20..24].try_into().unwrap());
    ImageVerdict::Ok {
        width,
        height,
        pixels: vec![0u8; (width * height * 4) as usize],
    }
}

fn material_verdict(name: &str) -> ImageVerdict {
    assert!(
        game_path(name).is_file(),
        "файл карты материала {name} отсутствует"
    );
    ImageVerdict::Ok {
        width: 512,
        height: 512,
        pixels: vec![128u8; 512 * 512 * 4],
    }
}

fn start() -> Game {
    let entry = read("game.json");
    let (config, entry_warnings) = read_entry(&entry).expect("читается описание игры");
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
            let images = (0..16).map(|index| (index, image.clone())).collect();
            (
                decl.name.clone(),
                ModelFile {
                    bytes: Some(bytes),
                    images,
                },
            )
        })
        .collect();
    let terrain = config.files.terrain.as_deref().map(read);
    let materials: Vec<(String, ImageVerdict)> = config
        .files
        .materials
        .iter()
        .flat_map(|decl| {
            [
                Some(decl.color.clone()),
                Some(decl.normal.clone()),
                Some(decl.roughness.clone()),
                Some(decl.height.clone()),
                decl.ao.clone(),
            ]
            .into_iter()
            .flatten()
        })
        .map(|path| {
            let verdict = material_verdict(&path);
            (path, verdict)
        })
        .collect();
    let masks: Vec<(String, ImageVerdict)> = terrain
        .as_deref()
        .map(terrain_image_paths)
        .unwrap_or_default()
        .into_iter()
        .map(|path| {
            let verdict = png_verdict(&path);
            (path, verdict)
        })
        .collect();
    let stamp_texts: Vec<(String, Option<String>)> = config
        .files
        .stamps
        .iter()
        .map(|(name, path)| (name.clone(), Some(read(path))))
        .collect();
    let motions = config.files.motions.as_deref().map(read);
    let scene = read("scene.json");
    let (mut game, _, warnings, _) = load_rest_with_motions(
        &entry,
        config,
        Some(include_str!("../../games/byliny/properties.json")),
        Some(&scene),
        Some(include_str!("../../games/byliny/rules.json")),
        Some(include_str!("../../games/byliny/screens.json")),
        &fonts,
        &[],
        &[],
        &[],
        Some(include_str!("../../games/byliny/code.lua")),
        false,
        &tables,
        terrain.as_deref(),
        &materials,
        &masks,
        &stamp_texts,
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

fn center(game: &Game, object: u32) -> [f64; 2] {
    Body::of_object(&game.world, object)
        .or_else(|| Body::of_model(&game.world, object))
        .unwrap()
        .center
}

fn walk_to(game: &mut Game, hero: u32, target: [f64; 2], max_steps: usize) -> [f64; 2] {
    press(game, "MouseLeft", target);
    for _ in 0..max_steps {
        advance(game, 6);
        let pos = center(game, hero);
        if (pos[0] - target[0]).hypot(pos[1] - target[1]) <= 1.2 {
            return pos;
        }
    }
    center(game, hero)
}

#[test]
fn shift_held_turns_the_run_into_a_walk_and_back() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    press(&mut game, "MouseLeft", [104.0, 232.0]);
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
        (skeleton.run, skeleton.walk)
    };
    if let Some(clip) = run_clip {
        assert_eq!(current_clip(&game, hero), Some(clip));
    }
    game.key_down("ShiftLeft");
    let input = game.take_input_snapshot();
    game.step(input);
    advance(&mut game, 15);
    assert_eq!(number(&game, hero, "walk_speed"), 6.5);
    if run_clip.is_some() {
        assert_eq!(current_clip(&game, hero), walk_clip);
    }
    game.key_up("ShiftLeft");
    let input = game.take_input_snapshot();
    game.step(input);
    advance(&mut game, 15);
    assert_eq!(number(&game, hero, "walk_speed"), 10.0);
    if let Some(clip) = run_clip {
        assert_eq!(current_clip(&game, hero), Some(clip));
    }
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
fn trakt_relief_matches_approved_elevations_and_water_containment() {
    let game = start();
    assert!(game.scene.is_3d());
    assert_eq!([game.scene.width, game.scene.height], [220, 260]);
    let terrain = game.world.terrain();
    let at = |x: f64, y: f64| terrain.height_at(x, y);

    assert!((-0.05..=0.15).contains(&at(104.0, 242.0)));
    assert!((0.0..=0.55).contains(&at(114.0, 198.0)));
    assert!((0.20..=0.55).contains(&at(120.0, 136.0)));
    assert!((0.25..=0.55).contains(&at(120.0, 115.0)));
    assert!((0.20..=0.55).contains(&at(123.0, 97.0)));
    assert!((-0.95..=-0.65).contains(&at(120.0, 126.0)));
    assert!((-0.95..=-0.65).contains(&at(90.0, 126.0)));
    assert!((-0.95..=-0.65).contains(&at(154.0, 123.0)));
    assert!((-0.42..=-0.28).contains(&at(58.0, 120.5)));
    assert!((0.68..=0.92).contains(&at(52.0, 165.0)));
    assert!((1.65..=1.95).contains(&at(182.0, 138.0)));
    assert!((1.65..=1.95).contains(&at(188.0, 144.0)));
    assert!((0.95..=1.25).contains(&at(110.0, 53.0)));
    assert!((0.95..=1.25).contains(&at(110.0, 28.0)));
    assert!(at(8.0, 50.0) >= 3.5);
    assert!(at(8.0, 180.0) >= 3.5);
    assert!(at(212.0, 50.0) >= 3.5);
    assert!(at(212.0, 180.0) >= 3.5);

    for y in 0..=260 {
        if (90..=138).contains(&y) {
            continue;
        }
        for x in 0..=220 {
            assert!(
                at(x as f64, y as f64) >= -0.35,
                "низина вне русла на ({x}, {y}): {}",
                at(x as f64, y as f64)
            );
        }
    }
}

#[test]
fn hero_walks_all_three_trakt_routes_without_getting_stuck() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    let main_route = [
        [114.0, 198.0],
        [120.0, 136.0],
        [120.0, 115.0],
        [123.0, 97.0],
        [110.0, 53.0],
        [110.0, 28.0],
        [110.0, 18.0],
    ];
    for waypoint in main_route {
        let pos = walk_to(&mut game, hero, waypoint, 120);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "главный тракт до {waypoint:?}, остановился на {pos:?}"
        );
    }

    let mut west_game = start();
    let west_hero = flagged(&west_game, "hero")[0];
    for waypoint in [
        [110.0, 206.0],
        [76.0, 192.0],
        [52.0, 165.0],
        [58.0, 134.0],
        [58.0, 120.5],
        [62.0, 102.0],
        [68.0, 78.0],
        [82.0, 53.0],
    ] {
        let pos = walk_to(&mut west_game, west_hero, waypoint, 120);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "западный обход до {waypoint:?}, остановился на {pos:?}"
        );
    }

    let mut east_game = start();
    let east_hero = flagged(&east_game, "hero")[0];
    for waypoint in [
        [114.0, 198.0],
        [164.0, 176.0],
        [182.0, 138.0],
        [146.0, 144.0],
        [120.0, 136.0],
    ] {
        let pos = walk_to(&mut east_game, east_hero, waypoint, 120);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "восточная петля до {waypoint:?}, остановился на {pos:?}"
        );
    }
}

#[test]
fn outer_ravine_bluffs_block_hero_from_climbing_out() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    game.world.set_vec2(hero, property::POSITION, [30.0, 165.0]);
    let west_pos = walk_to(&mut game, hero, [6.0, 165.0], 80);
    assert!(
        west_pos[0] > 12.0,
        "герой забрался на западный овраг: {west_pos:?}"
    );

    game.world
        .set_vec2(hero, property::POSITION, [190.0, 165.0]);
    let east_pos = walk_to(&mut game, hero, [214.0, 165.0], 80);
    assert!(
        east_pos[0] < 208.0,
        "герой забрался на восточный овраг: {east_pos:?}"
    );
}

#[test]
fn creek_flows_continuously_blocks_deep_water_and_allows_ford_and_bridge() {
    let mut game = start();
    let terrain = game.world.terrain();
    let water = terrain.water().expect("в рельефе задана вода ручья");
    assert_eq!(water.rivers.len(), 1);
    assert!(
        !terrain.water_polygons().is_empty(),
        "у ручья должна быть построенная гладь воды"
    );

    let columns = terrain.columns();
    let rows = terrain.rows();
    let field = terrain.water_field().expect("поле воды посчитано");
    assert!(field.warnings().is_empty(), "{:?}", field.warnings());
    for x in (4..=216).step_by(4) {
        let col = ((x as f64 / 220.0) * (columns - 1) as f64).round() as usize;
        let has_water = (90..=136).any(|y| {
            let row = ((y as f64 / 260.0) * (rows - 1) as f64).round() as usize;
            field.is_flooded(row * columns + col)
        });
        assert!(has_water, "разрыв воды в русле ручья на X={x}");
    }

    // Глубокие участки ручья вне брода и моста не пускают героя напрямую поперёк русла
    let hero = flagged(&game, "hero")[0];
    game.world.set_vec2(hero, property::POSITION, [90.0, 134.0]);
    let pos = walk_to(&mut game, hero, [90.0, 114.0], 25);
    assert!(
        pos[1] > 125.0 || (pos[0] - 90.0).abs() > 5.0,
        "герой прошёл вброд глубокое русло на X=90: {pos:?}"
    );

    // Западный брод проходим в обе стороны (юг -> север -> юг)
    game.world.set_vec2(hero, property::POSITION, [58.0, 132.0]);
    let north = walk_to(&mut game, hero, [58.0, 108.0], 60);
    assert!(
        (north[0] - 58.0).hypot(north[1] - 108.0) <= 1.2,
        "герой не прошёл брод на север: {north:?}"
    );
    let south = walk_to(&mut game, hero, [58.0, 132.0], 60);
    assert!(
        (south[0] - 58.0).hypot(south[1] - 132.0) <= 1.2,
        "герой не прошёл брод обратно на юг: {south:?}"
    );
}

#[test]
fn hero_crosses_wooden_bridge_both_ways_and_curbs_block_sides() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];

    // Подходим с юга, переходим деревянный мост на север и проверяем высоту настила над руслом
    game.world
        .set_vec2(hero, property::POSITION, [119.5, 136.0]);
    advance(&mut game, 2);

    let mid = walk_to(&mut game, hero, [120.0, 126.0], 60);
    assert!(
        (mid[0] - 120.0).hypot(mid[1] - 126.0) <= 1.2,
        "герой не дошёл до середины моста: {mid:?}"
    );
    let mid_z = game.world.base_z(hero);
    assert!(
        (0.35..=0.39).contains(&mid_z),
        "высота героя на настиле моста: {mid_z:.3} м (ожидалось ~0.370 м)"
    );

    // Перила и колесоотбойники не пускают сойти с моста вбок в ручей, но герой свободно ходит поперёк настила
    let near_east = walk_to(&mut game, hero, [122.8, 126.0], 40);
    assert!(
        near_east[0] >= 121.6 && near_east[0] <= 123.35,
        "герой не подошёл к восточному колесоотбойнику: {near_east:?}"
    );
    // Пытаемся уйти на восток прямо с середины моста: пока герой в створе моста (Y 118.5..133.5),
    // полоса восточных перил (X 123.71..124.96) не пропускает его сквозь себя (возможен только обход через берег)
    press(&mut game, "MouseLeft", [127.0, 126.0]);
    for _ in 0..80 {
        advance(&mut game, 1);
        let p = center(&game, hero);
        if (118.5..=133.5).contains(&p[1]) {
            assert!(
                !(123.71..=124.96).contains(&p[0]),
                "герой зашёл внутрь восточных перил моста на {p:?}"
            );
        }
    }

    // Возвращаемся в середину и проверяем западный край + оба берега
    let back_mid = walk_to(&mut game, hero, [120.0, 126.0], 60);
    assert!(
        (back_mid[0] - 120.0).hypot(back_mid[1] - 126.0) <= 1.2,
        "герой не вернулся в середину моста: {back_mid:?}"
    );
    let near_west = walk_to(&mut game, hero, [117.2, 126.0], 40);
    assert!(
        near_west[0] <= 118.4 && near_west[0] >= 116.65,
        "герой не подошёл к западному колесоотбойнику: {near_west:?}"
    );
    press(&mut game, "MouseLeft", [113.0, 126.0]);
    for _ in 0..80 {
        advance(&mut game, 1);
        let p = center(&game, hero);
        if (118.5..=133.5).contains(&p[1]) {
            assert!(
                !(115.04..=116.29).contains(&p[0]),
                "герой зашёл внутрь западных перил моста на {p:?}"
            );
        }
    }

    // Продолжаем на северный берег и возвращаемся на южный (с остановкой и сменой направления на мосту)
    let north = walk_to(&mut game, hero, [120.0, 114.5], 80);
    assert!(
        (north[0] - 120.0).hypot(north[1] - 114.5) <= 1.2,
        "герой не вышел с моста на северный берег: {north:?}"
    );
    let south = walk_to(&mut game, hero, [120.0, 136.0], 80);
    assert!(
        (south[0] - 120.0).hypot(south[1] - 136.0) <= 1.2,
        "герой не вернулся по мосту на южный берег: {south:?}"
    );
}

#[test]
fn convoy_wagons_and_cargo_block_movement_and_leave_wide_routes() {
    let mut game = start();
    let models = game.world.models();
    let draws = model_draws(&game);
    for (name, expected) in [
        ("wooden_bridge", 1usize),
        ("merchant_wagon", 3usize),
        ("oak_barrel", 4usize),
        ("wooden_crate", 4usize),
        ("burlap_sack", 4usize),
    ] {
        let idx = models
            .index_of(name)
            .unwrap_or_else(|| panic!("модель {name} не объявлена в game.json"));
        assert_eq!(
            draws.instances[idx].len(),
            expected,
            "число экземпляров {name} на карте"
        );
    }

    // Герой не может войти внутрь телеги обоза 1 (центр ~102.75, 199.36), но свободно обходит вокруг неё и между телегами
    let hero = flagged(&game, "hero")[0];
    game.world
        .set_vec2(hero, property::POSITION, [111.0, 200.0]);
    advance(&mut game, 2);

    let into_wagon = walk_to(&mut game, hero, [102.75, 199.36], 35);
    let dist_center = (into_wagon[0] - 102.75).hypot(into_wagon[1] - 199.36);
    assert!(
        dist_center > 1.0,
        "герой прошёл внутрь купеческой телеги: pos={into_wagon:?}, dist={dist_center:.2}"
    );

    // Проходы между телегами: на западную ветку (между телегой 1 и 2), через центр и на восточную ветку мимо телеги 3
    for waypoint in [
        [113.5, 196.0],
        [98.0, 193.5],
        [113.5, 193.0],
        [127.0, 193.0],
        [129.0, 203.0],
        [113.5, 206.0],
    ] {
        let pos = walk_to(&mut game, hero, waypoint, 80);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "герой застрял у обоза на пути к {waypoint:?}: {pos:?}"
        );
    }
}

#[test]
fn farmstead_burnt_izba_sits_grounded_blocks_movement_and_keeps_routes_open() {
    let mut game = start();
    let models = game.world.models();
    let draws = model_draws(&game);
    let idx = models
        .index_of("burnt_izba")
        .expect("модель burnt_izba не объявлена в game.json");
    assert_eq!(draws.instances[idx].len(), 1);

    let izba = game
        .world
        .ids()
        .find(|&id| {
            game.world
                .model_of(id)
                .is_some_and(|m| m.name == "burnt_izba")
        })
        .expect("объект burnt_izba на сцене");
    let izba_center = center(&game, izba);
    let base_z = game.world.base_z(izba);
    let terrain = game.world.terrain();
    let rot = 338.0_f64.to_radians();
    let (sin, cos) = rot.sin_cos();
    let mut min_corner_z = f64::INFINITY;
    let mut max_corner_z = f64::NEG_INFINITY;
    for (lx, ly) in [(-3.53, -2.06), (3.53, -2.06), (3.53, 2.06), (-3.53, 2.06)] {
        let wx = izba_center[0] + cos * lx - sin * ly;
        let wy = izba_center[1] + sin * lx + cos * ly;
        let hz = terrain.height_at(wx, wy);
        min_corner_z = min_corner_z.min(hz);
        max_corner_z = max_corner_z.max(hz);
    }
    assert!(
        base_z <= min_corner_z + 0.04 && max_corner_z - base_z <= 0.22,
        "изба должна плотно стоять фундаментом на террасе без висящих углов: base_z={base_z:.3}, corners=[{min_corner_z:.3}..{max_corner_z:.3}]"
    );

    let hero = flagged(&game, "hero")[0];
    game.world.set_vec2(hero, property::POSITION, [48.0, 160.0]);
    advance(&mut game, 2);

    let into_izba = walk_to(&mut game, hero, izba_center, 45);
    let dist_center = (into_izba[0] - izba_center[0]).hypot(into_izba[1] - izba_center[1]);
    assert!(
        dist_center > 2.5,
        "герой прошёл внутрь сгоревшей избы: pos={into_izba:?}, dist={dist_center:.2}"
    );

    for waypoint in [
        [48.0, 158.0],
        [48.5, 144.0],
        [37.0, 142.0],
        [31.5, 153.0],
        [38.0, 161.5],
        [52.0, 165.0],
    ] {
        let pos = walk_to(&mut game, hero, waypoint, 90);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "герой застрял при обходе сгоревшей избы к {waypoint:?}: {pos:?}"
        );
    }
}

#[test]
fn farmstead_ensemble_sits_grounded_gate_is_passable_and_structures_block() {
    let mut game = start();
    let models = game.world.models();
    let draws = model_draws(&game);
    for (name, expected) in [
        ("burnt_izba", 1usize),
        ("burnt_izba_02", 1usize),
        ("farmstead_barn", 1usize),
        ("farmstead_gate", 1usize),
        ("farmstead_fence", 54usize),
    ] {
        let idx = models
            .index_of(name)
            .unwrap_or_else(|| panic!("модель {name} не объявлена в game.json"));
        assert_eq!(
            draws.instances[idx].len(),
            expected,
            "число экземпляров {name} на карте"
        );
    }

    let terrain = game.world.terrain();
    let mut grounding_issues = Vec::new();
    let mut check_grounding = |id: u32, half_x: f64, half_y: f64, max_drop: f64, label: &str| {
        let ctr = center(&game, id);
        let base_z = game.world.base_z(id);
        let rot = game
            .world
            .rotation(id, property::ROTATION)
            .map_or(0.0, |r| r.angle().to_radians());
        let (sin, cos) = rot.sin_cos();
        let mut min_corner_z = f64::INFINITY;
        let mut max_corner_z = f64::NEG_INFINITY;
        for (lx, ly) in [
            (-half_x, -half_y),
            (half_x, -half_y),
            (half_x, half_y),
            (-half_x, half_y),
        ] {
            let wx = ctr[0] + cos * lx - sin * ly;
            let wy = ctr[1] + sin * lx + cos * ly;
            let hz = terrain.height_at(wx, wy);
            min_corner_z = min_corner_z.min(hz);
            max_corner_z = max_corner_z.max(hz);
        }
        if base_z > min_corner_z + 0.04 || max_corner_z - base_z > max_drop {
            grounding_issues.push(format!(
                "{label} на [{:.2}, {:.2}] rot={:.0}: base_z={base_z:.3}, corners=[{min_corner_z:.3}..{max_corner_z:.3}], drop={:.3}",
                ctr[0],
                ctr[1],
                rot.to_degrees(),
                max_corner_z - base_z
            ));
        }
    };

    let find_model = |name: &str| -> u32 {
        game.world
            .ids()
            .find(|&id| game.world.model_of(id).is_some_and(|m| m.name == name))
            .unwrap_or_else(|| panic!("объект {name} не найден на сцене"))
    };

    let izba2 = find_model("burnt_izba_02");
    let barn = find_model("farmstead_barn");
    let gate = find_model("farmstead_gate");
    check_grounding(izba2, 3.18, 1.82, 0.26, "burnt_izba_02");
    check_grounding(barn, 3.43, 2.25, 0.26, "farmstead_barn");
    check_grounding(gate, 2.30, 1.25, 0.26, "farmstead_gate");

    let fences: Vec<u32> = game
        .world
        .ids()
        .filter(|&id| {
            game.world
                .model_of(id)
                .is_some_and(|m| m.name == "farmstead_fence")
        })
        .collect();
    assert_eq!(fences.len(), 54);
    for (i, &fence_id) in fences.iter().enumerate() {
        check_grounding(fence_id, 1.20, 0.16, 0.24, &format!("farmstead_fence #{i}"));
    }
    assert!(
        grounding_issues.is_empty(),
        "постройки хутора плохо сидят на рельефе:\n{}",
        grounding_issues.join("\n")
    );

    let hero = flagged(&game, "hero")[0];

    // 1. Герой проходит прямо сквозь открытую арку ворот внутрь двора (через проём [71.2, 177.2]) и обратно наружу
    game.world.set_vec2(hero, property::POSITION, [78.0, 184.5]);
    advance(&mut game, 2);
    press(&mut game, "MouseLeft", [66.0, 171.5]);
    let mut min_portal_dist = f64::INFINITY;
    for _ in 0..80 {
        advance(&mut game, 6);
        let pos = center(&game, hero);
        min_portal_dist = min_portal_dist.min((pos[0] - 71.2).hypot(pos[1] - 177.2));
        if (pos[0] - 66.0).hypot(pos[1] - 171.5) <= 1.2 {
            break;
        }
    }
    let inside = center(&game, hero);
    assert!(
        (inside[0] - 66.0).hypot(inside[1] - 171.5) <= 1.2 && min_portal_dist <= 1.4,
        "герой не прошёл прямо сквозь открытую арку ворот: inside={inside:?}, min_portal_dist={min_portal_dist:.2}"
    );
    let outside = walk_to(&mut game, hero, [78.0, 184.5], 80);
    assert!(
        (outside[0] - 78.0).hypot(outside[1] - 184.5) <= 1.2,
        "герой не вышел обратно сквозь открытые ворота хутора: {outside:?}"
    );

    // Столбы ворот твёрдые — герой не может встать в центр левого или правого столба
    for (label, start_pos, post_center) in [
        ("левый столб ворот", [72.0, 181.0], [69.60, 178.65]),
        ("правый столб ворот", [75.5, 178.0], [72.81, 175.75]),
    ] {
        game.world.set_vec2(hero, property::POSITION, start_pos);
        advance(&mut game, 2);
        let pos = walk_to(&mut game, hero, post_center, 35);
        let dist = (pos[0] - post_center[0]).hypot(pos[1] - post_center[1]);
        assert!(
            dist > 0.75,
            "герой прошёл внутрь ({label}): pos={pos:?}, dist={dist:.2}"
        );
    }

    // 2. Вторая изба и амбар твёрдые — герой не может войти внутрь, но свободно обходит вокруг обоих
    let izba2_center = center(&game, izba2);
    let barn_center = center(&game, barn);

    game.world.set_vec2(hero, property::POSITION, [52.0, 165.0]);
    advance(&mut game, 2);
    let into_izba2 = walk_to(&mut game, hero, izba2_center, 45);
    let dist_izba2 = (into_izba2[0] - izba2_center[0]).hypot(into_izba2[1] - izba2_center[1]);
    assert!(
        dist_izba2 > 2.2,
        "герой прошёл внутрь второй сгоревшей избы: pos={into_izba2:?}, dist={dist_izba2:.2}"
    );

    for waypoint in [[50.0, 173.5], [36.0, 170.0], [35.0, 162.0], [52.0, 165.0]] {
        let pos = walk_to(&mut game, hero, waypoint, 90);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "герой застрял при обходе второй избы к {waypoint:?}: {pos:?}"
        );
    }

    game.world.set_vec2(hero, property::POSITION, [61.0, 156.0]);
    advance(&mut game, 2);
    let into_barn = walk_to(&mut game, hero, barn_center, 45);
    let dist_barn = (into_barn[0] - barn_center[0]).hypot(into_barn[1] - barn_center[1]);
    assert!(
        dist_barn > 2.5,
        "герой прошёл внутрь амбара хутора: pos={into_barn:?}, dist={dist_barn:.2}"
    );

    for waypoint in [
        [67.0, 163.0],
        [79.5, 162.5],
        [80.5, 151.0],
        [72.0, 146.5],
        [58.0, 134.0],
    ] {
        let pos = walk_to(&mut game, hero, waypoint, 110);
        assert!(
            (pos[0] - waypoint[0]).hypot(pos[1] - waypoint[1]) <= 1.2,
            "герой застрял при обходе амбара и выходе на север к {waypoint:?}: {pos:?}"
        );
    }

    // 3. Южная изгородь не пропускает напрямую сквозь себя (переход возможен только в обход через ворота)
    game.world.set_vec2(hero, property::POSITION, [50.0, 183.0]);
    advance(&mut game, 2);
    press(&mut game, "MouseLeft", [50.0, 174.0]);
    for _ in 0..45 {
        advance(&mut game, 1);
        let p = center(&game, hero);
        if (46.0..=55.0).contains(&p[0]) {
            assert!(
                p[1] > 178.9,
                "герой прошёл насквозь через южную изгородь на {p:?}"
            );
        }
    }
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

#[test]
fn hero_holds_palitsa_and_shield_in_live_game() {
    let mut game = start();
    let hero = flagged(&game, "hero")[0];
    assert_eq!(
        game.world.hold(hero, property::HOLD),
        Some(&["palitsa".to_string(), "shield_teardrop".to_string()][..])
    );

    let models = game.world.models();
    let palitsa = models.index_of("palitsa").expect("палица");
    let shield = models.index_of("shield_teardrop").expect("щит");

    for _ in 0..30 {
        game.step(StepInput::empty());
    }
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    let idle_draws = model_draws(&game);
    assert_eq!(idle_draws.instances[palitsa].len(), 1);
    assert_eq!(idle_draws.instances[shield].len(), 1);
    let p_pos = idle_draws.instances[palitsa][0].placement;
    let s_pos = idle_draws.instances[shield][0].placement;
    let sep = (p_pos[0] - s_pos[0]).hypot(p_pos[1] - s_pos[1]);
    assert!(
        sep > 0.35,
        "палица и щит должны быть в разных руках в покое: sep={sep:.3}"
    );

    let here = game
        .world
        .vec2(hero, property::POSITION)
        .expect("место героя");
    game.world
        .set_vec2(hero, property::WALK_TO, [here[0], here[1] - 4.0]);
    for _ in 0..20 {
        game.step(StepInput::empty());
    }
    let walk_draws = model_draws(&game);
    assert_eq!(walk_draws.instances[palitsa].len(), 1);
    assert_eq!(walk_draws.instances[shield].len(), 1);
}

#[test]
fn new_hero_idle_builds_cleanly_on_stand_and_rests_palitsa_on_shoulder() {
    let game = start();
    let game_models = game.world.models();
    let game_hero = game_models
        .index_of("hero_base")
        .expect("модель нового героя");
    let game_skeleton = game_models
        .get(game_hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let game_idle_clip = game_skeleton
        .clip_named("покой_нового_героя")
        .expect("клип покоя в game.json");
    assert_eq!(game_skeleton.idle, Some(game_idle_clip));

    let motions = read("motions.json");
    let stand = Stand::build(
        &game,
        &motions,
        "покой_нового_героя",
        StandView::Front,
        [800.0, 600.0],
    )
    .expect("стенд покоя нового героя");
    let models = stand.game().world.models();
    let palitsa = models.index_of("palitsa").expect("палица");
    let shield = models.index_of("shield_teardrop").expect("щит");
    assert_eq!(stand.held(), [Some(shield), Some(palitsa)]);
    assert!(
        stand.analysis.end_gap.is_none(),
        "у клипа покоя не должно быть разрыва на стыке цикла: {:?}",
        stand.analysis.end_gap
    );

    let hero = models.index_of("hero_base").expect("модель нового героя");
    let skeleton = models
        .get(hero)
        .and_then(|model| model.skeleton.as_ref())
        .expect("скелет нового героя");
    let clip = skeleton
        .clip_named("покой_нового_героя")
        .expect("клип покоя нового героя");
    let length = skeleton.clips[clip].length;
    assert!(
        (8.5..=9.5).contains(&length),
        "длина цикла покоя: {length:.2} с"
    );

    let [left_hand, right_hand] = skeleton.hands.expect("кисти");
    let left_foot = skeleton
        .bone_named("mixamorig:LeftFoot")
        .expect("левая стопа");
    let right_foot = skeleton
        .bone_named("mixamorig:RightFoot")
        .expect("правая стопа");
    let head = skeleton.bone_named("mixamorig:Head").expect("голова");
    let palitsa_model = models.get(palitsa).expect("модель палицы");
    let shield_model = models.get(shield).expect("модель щита");

    let samples = 90usize;
    let mut scratch = PoseScratch::default();
    let mut poses = Vec::with_capacity(samples);
    let mut foot_ref = None;
    let mut max_foot_drift = 0.0f32;
    let mut min_right_z = f32::MAX;
    let mut max_right_z = f32::MIN;
    let mut min_head_yaw = f32::MAX;
    let mut max_head_yaw = f32::MIN;

    for step in 0..samples {
        let time = length * (step as f32 / samples as f32);
        skeleton.pose(
            &Blend::single(Playing {
                clip: Some(clip),
                time,
                looped: true,
            }),
            &mut scratch,
        );
        let l_item = skeleton
            .hold_item(shield_model, false, &mut scratch)
            .expect("щит");
        let r_item = skeleton
            .hold_item(palitsa_model, false, &mut scratch)
            .expect("палица");
        let lf = scratch.globals()[left_foot][3];
        let rf = scratch.globals()[right_foot][3];
        let (lf0, rf0) = *foot_ref.get_or_insert((lf, rf));
        let ld = (lf[0] - lf0[0]).hypot(lf[1] - lf0[1]);
        let rd = (rf[0] - rf0[0]).hypot(rf[1] - rf0[1]);
        max_foot_drift = max_foot_drift.max(ld).max(rd);

        min_right_z = min_right_z.min(r_item[3][2]);
        max_right_z = max_right_z.max(r_item[3][2]);

        let hm = scratch.globals()[head];
        // Head local -X points forward in engine rest pose; measure horizontal yaw swing
        let yaw = hm[0][0].atan2(hm[0][1]).to_degrees();
        min_head_yaw = min_head_yaw.min(yaw);
        max_head_yaw = max_head_yaw.max(yaw);

        poses.push((
            scratch.globals()[left_hand],
            scratch.globals()[right_hand],
            [l_item[3][0], l_item[3][1], l_item[3][2]],
            [r_item[3][0], r_item[3][1], r_item[3][2]],
        ));
    }

    assert!(
        max_foot_drift < 0.005,
        "стопы должны стоять на месте в покое: max_foot_drift={max_foot_drift:.4} м"
    );
    assert!(
        max_right_z - min_right_z > 0.22,
        "правая рука должна поднимать палицу на плечо: min_z={min_right_z:.3} max_z={max_right_z:.3}"
    );
    assert!(
        max_head_yaw - min_head_yaw > 35.0,
        "голова должна осматриваться по сторонам: yaw_range={:.1}°",
        max_head_yaw - min_head_yaw
    );

    for step in 0..samples {
        let next = (step + 1) % samples;
        let (l0, r0, lp0, rp0) = poses[step];
        let (l1, r1, lp1, rp1) = poses[next];
        for (label, p0, p1) in [("left", lp0, lp1), ("right", rp0, rp1)] {
            let dist =
                ((p1[0] - p0[0]).powi(2) + (p1[1] - p0[1]).powi(2) + (p1[2] - p0[2]).powi(2))
                    .sqrt();
            assert!(
                dist < 0.08,
                "скачок позиции кисти {label} между {step} и {next}: {dist:.3} м"
            );
        }
        for (label, m0, m1) in [("left", l0, l1), ("right", r0, r1)] {
            let angle_deg = rotation_step_deg(m0, m1);
            assert!(
                angle_deg < 22.0,
                "скачок поворота кисти {label} между {step} и {next}: {angle_deg:.1}°"
            );
        }
    }
    // Check loop seam explicitly
    let seam_l = rotation_step_deg(poses[samples - 1].0, poses[0].0);
    let seam_r = rotation_step_deg(poses[samples - 1].1, poses[0].1);
    assert!(
        seam_l < 3.0 && seam_r < 3.0,
        "шов цикла покоя: left={seam_l:.2}° right={seam_r:.2}°"
    );
}

#[test]
fn hero_wears_starter_outfit_and_hides_covered_body_regions() {
    let mut game = start();
    game.step(StepInput::default());

    let hero = game
        .world
        .ids()
        .find(|&id| game.world.text(id, property::NAME) == Some("hero"))
        .expect("герой в сцене");
    assert_eq!(
        game.world.outfit(hero, property::OUTFIT),
        Some(
            &[
                String::from("kosovorotka"),
                String::from("portki"),
                String::from("lapti"),
            ][..]
        )
    );

    let draws = model_draws(&game);
    let models = game.world.models();
    let base_idx = models.index_of("hero_base").expect("hero_base");
    let base_model = models.get(base_idx).expect("модель hero_base");
    assert_eq!(draws.instances[base_idx].len(), 1);

    let hidden_mask = draws.instances[base_idx][0].hidden_parts;
    for (mat_idx, mat) in base_model.materials.iter().enumerate() {
        let is_hidden = (hidden_mask & (1u32 << mat_idx)) != 0;
        let should_hide = !matches!(mat.name.as_str(), "body_head" | "body_hands");
        assert_eq!(
            is_hidden, should_hide,
            "область базового тела {} (индекс {mat_idx}): hidden={is_hidden}, ожидалось {should_hide}",
            mat.name
        );
    }

    for garment in ["kosovorotka", "portki", "lapti"] {
        let idx = models.index_of(garment).expect(garment);
        let model = models.get(idx).expect(garment);
        let joints = model.skeleton.as_ref().expect("скелет одежды").joints.len();
        assert_eq!(
            draws.instances[idx].len(),
            1,
            "вещь {garment} должна рисоваться на герое"
        );
        assert_eq!(
            draws.bones[idx].len(),
            joints * 16,
            "матрицы суставов вещи {garment} должны заполняться по скелету героя"
        );
    }

    let koso_idx = models.index_of("kosovorotka").expect("kosovorotka");
    let koso_model = models.get(koso_idx).expect("модель косоворотки");
    let koso_skel = koso_model.skeleton.as_ref().expect("скелет косоворотки");
    let forbidden_collar_joints: Vec<usize> = koso_skel
        .joints
        .iter()
        .enumerate()
        .filter(|(_, bone)| {
            matches!(
                koso_skel.bones[**bone].name.as_str(),
                "mixamorig:Head" | "mixamorig:HeadTop_End" | "mixamorig:Neck"
            )
        })
        .map(|(j, _)| j)
        .collect();
    for part_skin in &koso_model.skin {
        for sv in part_skin {
            for (&joint, &weight) in sv.joints.iter().zip(&sv.weights) {
                if weight > 1e-4 {
                    assert!(
                        !forbidden_collar_joints.contains(&usize::from(joint)),
                        "воротник косоворотки не должен привязываться к костям головы/шеи (сустав {joint}, вес {weight})"
                    );
                }
            }
        }
    }

    let lapti_idx = models.index_of("lapti").expect("lapti");
    let lapti_model = models.get(lapti_idx).expect("модель лаптей");
    let lapti_skel = lapti_model.skeleton.as_ref().expect("скелет лаптей");
    let leg_joints: Vec<usize> = lapti_skel
        .joints
        .iter()
        .enumerate()
        .filter(|(_, bone)| {
            matches!(
                lapti_skel.bones[**bone].name.as_str(),
                "mixamorig:LeftLeg" | "mixamorig:RightLeg"
            )
        })
        .map(|(j, _)| j)
        .collect();
    for (part, part_skin) in lapti_model.parts.iter().zip(&lapti_model.skin) {
        for (v, sv) in part.vertices.iter().zip(part_skin) {
            if v.position[2] <= 0.066 {
                for (&joint, &weight) in sv.joints.iter().zip(&sv.weights) {
                    if weight > 1e-4 {
                        assert!(
                            !leg_joints.contains(&usize::from(joint)),
                            "пятка и нижняя часть онучей внутри лаптя (z={}) не должны тянуться костью голени (сустав {joint}, вес {weight})",
                            v.position[2]
                        );
                    }
                }
            }
        }
    }

    let motions_text = read("motions.json");
    for motion in [
        "покой_нового_героя",
        "ходьба_нового_героя",
        "бег_нового_героя",
    ] {
        let stand = Stand::build(
            &game,
            &motions_text,
            motion,
            StandView::Front,
            [800.0, 600.0],
        )
        .unwrap_or_else(|e| panic!("стенд для {motion}: {e:?}"));
        assert_eq!(
            stand.worn().len(),
            3,
            "стенд {motion} должен показывать все 3 стартовые вещи"
        );
    }
}

#[test]
fn mountain_forest_sways_in_wind_and_static_cliffs_stay_still() {
    let game = start();
    assert!(
        game.wind()[0].hypot(game.wind()[1]) > 0.5,
        "на Заросшем тракте должен дуть ветер: {:?}",
        game.wind()
    );

    let swaying: Vec<_> = sway_objects_3d(&game.world).collect();
    assert!(
        swaying.len() >= 400,
        "ожидался полный горный лес (>= 400 качающихся деревьев), получено {}",
        swaying.len()
    );

    let mut motion = Motion::default();
    motion.tick(Some(0), 0.0);
    motion.update_3d(game.wind(), sway_objects_3d(&game.world));
    let draws0 = model_draws_with_motion(&game, Some(&motion));

    let models = game.world.models();
    for tree_model in [
        "spruce_tall_01",
        "spruce_tall_02",
        "spruce_mid_01",
        "spruce_young_01",
        "pine_tall_01",
        "pine_gnarled_01",
        "conifer_sapling_01",
        "spruce_snag_01",
    ] {
        let idx = models
            .index_of(tree_model)
            .unwrap_or_else(|| panic!("модель {tree_model} не объявлена в game.json"));
        assert!(
            !draws0.instances[idx].is_empty(),
            "модель {tree_model} должна быть расставлена на горах"
        );
        for inst in &draws0.instances[idx] {
            assert!(
                inst.wind_sway[2] > 1.0 && inst.wind_sway[3] > 0.0,
                "дерево {tree_model} должно получать высоту и шевеление ветра: {:?}",
                inst.wind_sway
            );
        }
    }

    let cliff_idx = models
        .index_of("cliff_wall_wide_01")
        .expect("cliff_wall_wide_01");
    assert!(!draws0.instances[cliff_idx].is_empty());
    for inst in &draws0.instances[cliff_idx] {
        assert_eq!(
            inst.wind_sway, [0.0; 4],
            "скалы без sway не должны качаться от ветра"
        );
    }

    let spruce_idx = models.index_of("spruce_tall_01").expect("spruce_tall_01");
    let before: Vec<_> = draws0.instances[spruce_idx]
        .iter()
        .map(|inst| inst.wind_sway)
        .collect();
    for step in 1..=90 {
        motion.tick(Some(step), 0.0);
        motion.update_3d(game.wind(), sway_objects_3d(&game.world));
    }
    let draws1 = model_draws_with_motion(&game, Some(&motion));
    let moved = draws1.instances[spruce_idx]
        .iter()
        .zip(&before)
        .filter(|(inst, prev)| {
            (inst.wind_sway[0] - prev[0]).hypot(inst.wind_sway[1] - prev[1]) > 1e-3
        })
        .count();
    assert!(
        moved > before.len() / 2,
        "кроны елей должны смещаться по ходу порывов ветра ({moved} из {})",
        before.len()
    );
    for inst in &draws1.instances[cliff_idx] {
        assert_eq!(inst.wind_sway, [0.0; 4]);
    }
}

#[test]
fn enemy_base_models_load_with_regions_and_clean_walk_run_on_stand() {
    let game = start();
    let models = game.world.models();
    let motions = read("motions.json");
    let expected_regions = [
        "body_head",
        "body_torso",
        "body_upper_arms",
        "body_forearms",
        "body_hands",
        "body_pelvis",
        "body_thighs",
        "body_calves",
        "body_feet",
    ];

    let cases = [
        (
            "enemy_bandit_stocky",
            "ходьба_пузатого_разбойника",
            "бег_пузатого_разбойника",
        ),
        ("enemy_upyr", "ходьба_упыря", "бег_упыря"),
        (
            "enemy_bandit_lean",
            "ходьба_жилистого_разбойника",
            "бег_жилистого_разбойника",
        ),
        ("enemy_brute", "ходьба_громилы", "бег_громилы"),
    ];

    for (model_name, walk_name, run_name) in cases {
        let idx = models
            .index_of(model_name)
            .unwrap_or_else(|| panic!("модель {model_name} не объявлена в game.json"));
        let model = models.get(idx).expect("модель врага");
        let region_names: Vec<&str> = model.materials.iter().map(|m| m.name.as_str()).collect();
        for region in expected_regions {
            assert!(
                region_names.contains(&region),
                "в модели {model_name} не хватает области тела {region}: {region_names:?}"
            );
        }

        let skeleton = model.skeleton.as_ref().expect("скелет врага");
        assert!(skeleton.walk.is_some(), "{model_name}: нет walk");
        assert!(skeleton.run.is_some(), "{model_name}: нет run");
        assert!(skeleton.legs.is_some(), "{model_name}: нет feet");
        assert!(skeleton.spine.is_some(), "{model_name}: нет spine");
        assert!(skeleton.hands.is_some(), "{model_name}: нет hands");

        for motion_name in [walk_name, run_name] {
            for view in [StandView::Side, StandView::Front, StandView::Game] {
                let stand = Stand::build(&game, &motions, motion_name, view, [800.0, 600.0])
                    .unwrap_or_else(|e| {
                        panic!("{motion_name} ({view:?}) не собрался на стенде: {e:?}")
                    });
                assert!(
                    stand.frames > 20,
                    "{motion_name}: мало кадров {}",
                    stand.frames
                );
                assert!(
                    stand.bones.len() >= 65,
                    "{motion_name}: костей {}",
                    stand.bones.len()
                );
                assert!(
                    stand.analysis.end_gap.is_none(),
                    "шов цикла {motion_name}: {:?}",
                    stand.analysis.end_gap
                );
                if matches!(view, StandView::Side) {
                    let clip = skeleton
                        .clip_named(motion_name)
                        .unwrap_or_else(|| panic!("клип {motion_name} не найден"));
                    let length = skeleton.clips[clip].length;
                    let hips = skeleton.bone_named("mixamorig:Hips").expect("Hips");
                    let head = skeleton.bone_named("mixamorig:Head").expect("Head");
                    let lhand = skeleton.bone_named("mixamorig:LeftHand").expect("LeftHand");
                    let rhand = skeleton
                        .bone_named("mixamorig:RightHand")
                        .expect("RightHand");
                    let samples = 64usize;
                    let mut scratch = PoseScratch::default();
                    let mut pts = Vec::with_capacity(samples);
                    for step in 0..samples {
                        skeleton.pose(
                            &Blend::single(Playing {
                                clip: Some(clip),
                                time: length * (step as f32 / samples as f32),
                                looped: true,
                            }),
                            &mut scratch,
                        );
                        let g = scratch.globals();
                        let pos = |b: usize| [g[b][3][0], g[b][3][1], g[b][3][2]];
                        pts.push((pos(hips), pos(head), pos(lhand), pos(rhand)));
                    }
                    let dist = |a: [f32; 3], b: [f32; 3]| {
                        ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2))
                            .sqrt()
                    };
                    let mut max_hips = 0.0f32;
                    let mut max_head = 0.0f32;
                    let mut max_hand = 0.0f32;
                    for i in 0..samples {
                        let j = (i + 1) % samples;
                        max_hips = max_hips.max(dist(pts[i].0, pts[j].0));
                        max_head = max_head.max(dist(pts[i].1, pts[j].1));
                        max_hand = max_hand
                            .max(dist(pts[i].2, pts[j].2))
                            .max(dist(pts[i].3, pts[j].3));
                    }
                    println!(
                        "STAND_PROBE {motion_name}: frames={} length={:.3}s slips={} end_gap={:?} max_jump(hips={:.4}, head={:.4}, hand={:.4})",
                        stand.frames,
                        stand.length,
                        stand.analysis.slips.len(),
                        stand.analysis.end_gap,
                        max_hips,
                        max_head,
                        max_hand
                    );
                    assert!(max_hips < 0.05, "{motion_name}: рывок таза {max_hips}");
                    assert!(max_head < 0.06, "{motion_name}: рывок головы {max_head}");
                    assert!(max_hand < 0.12, "{motion_name}: рывок кисти {max_hand}");
                }
            }
        }
    }
}

#[test]
fn river_flora_and_details_sway_sit_grounded_and_keep_water_clean() {
    let game = start();
    let models = game.world.models();
    let terrain = game.world.terrain();
    let field = terrain.water_field().expect("поле воды речки");
    let grid = engine::core::water::Grid {
        columns: terrain.columns(),
        rows: terrain.rows(),
        density: terrain.density(),
    };

    let mut motion = Motion::default();
    motion.tick(Some(0), 0.0);
    motion.update_3d(game.wind(), sway_objects_3d(&game.world));
    let draws = model_draws_with_motion(&game, Some(&motion));

    for swaying_model in [
        "river_cattails_01",
        "river_sedge_01",
        "river_fern_cluster_01",
        "river_willow_bush_01",
        "river_willow_tree_01",
        "river_birch_01",
        "bush_rowan_01",
        "bush_autumn_01",
        "bush_hazel_01",
        "grass_tuft_autumn",
        "weed_clump_tall",
        "farmstead_tree_autumn",
    ] {
        let idx = models
            .index_of(swaying_model)
            .unwrap_or_else(|| panic!("модель {swaying_model} не объявлена в game.json"));
        assert!(
            !draws.instances[idx].is_empty(),
            "модель {swaying_model} должна быть расставлена вдоль речки"
        );
        for inst in &draws.instances[idx] {
            assert!(
                inst.wind_sway[2] > 0.2 && inst.wind_sway[3] > 0.0,
                "прибрежное растение {swaying_model} должно качаться от ветра: {:?}",
                inst.wind_sway
            );
        }
    }

    for understory_model in [
        "river_understory_grass_01",
        "river_understory_clover_01",
        "river_understory_shore_01",
    ] {
        let idx = models
            .index_of(understory_model)
            .unwrap_or_else(|| panic!("подшёрсток {understory_model} не объявлен в game.json"));
        let model = models.get(idx).expect("модель подшёрстка");
        assert!(
            model.align_ground > 0.7,
            "подшёрсток {understory_model} должен повторять склон берега: align_ground={}",
            model.align_ground
        );
        assert!(
            !model.casts_shadow(),
            "мелкий подшёрсток {understory_model} не должен бросать тень в карту теней"
        );
        assert!(
            draws.instances[idx].len() >= 100,
            "подшёрсток {understory_model} должен плотно покрывать берега: найдено {}",
            draws.instances[idx].len()
        );
        for inst in &draws.instances[idx] {
            assert!(
                inst.wind_sway[2] > 0.1 && inst.wind_sway[3] > 0.0,
                "подшёрсток {understory_model} должен мягко колыхаться от ветра: {:?}",
                inst.wind_sway
            );
        }
    }

    for static_model in [
        "river_lily_pads_01",
        "river_driftwood_log_01",
        "river_snag_roots_01",
        "river_pebble_cluster_01",
        "river_ford_post_01",
    ] {
        let idx = models
            .index_of(static_model)
            .unwrap_or_else(|| panic!("модель {static_model} не объявлена в game.json"));
        assert!(
            !draws.instances[idx].is_empty(),
            "модель {static_model} должна присутствовать на речке"
        );
        for inst in &draws.instances[idx] {
            assert_eq!(
                inst.wind_sway, [0.0; 4],
                "статичный речной объект {static_model} не должен качаться"
            );
        }
    }

    for id in game.world.ids() {
        let Some(model_name) = game.world.text(id, property::MODEL) else {
            continue;
        };
        let ctr = center(&game, id);
        let base_z = game.world.base_z(id);
        match model_name {
            "river_lily_pads_01" => {
                let surf = field
                    .surface_at(grid, ctr[0], ctr[1])
                    .unwrap_or_else(|| panic!("кувшинки на суше: {ctr:?}"));
                assert!(
                    (base_z - surf).abs() <= 0.08,
                    "кувшинки должны лежать на глади воды: base_z={base_z:.3}, surf={surf:.3}"
                );
            }
            "river_willow_tree_01" | "river_birch_01" => {
                let ground = terrain.height_at(ctr[0], ctr[1]);
                assert!(
                    base_z <= ground + 0.05,
                    "прибрежное дерево {model_name} висит над берегом на {ctr:?}: base_z={base_z:.3}, ground={ground:.3}"
                );
            }
            "river_understory_grass_01"
            | "river_understory_clover_01"
            | "river_understory_shore_01" => {
                let ground = terrain.height_at(ctr[0], ctr[1]);
                assert!(
                    (base_z - ground).abs() <= 0.12,
                    "подшёрсток {model_name} оторван от берега на {ctr:?}: base_z={base_z:.3}, ground={ground:.3}"
                );
            }
            _ => {}
        }
    }

    let water_map = build_water_map(1, &game).expect("карта воды Заросшего тракта строится");
    assert!(water_map.width > 0 && water_map.height > 0);
}

#[test]
fn lean_bandit_wears_raider_outfit_hides_covered_regions_and_sways_dynamic_bones() {
    let mut game = start();
    game.step(StepInput::default());

    let bandit = game
        .world
        .ids()
        .find(|&id| game.world.text(id, property::NAME) == Some("Образцовый худой разбойник"))
        .expect("худой разбойник в сцене");
    let expected = [
        String::from("bandit_lean_raider_head"),
        String::from("bandit_lean_raider_upper"),
        String::from("bandit_lean_raider_portki"),
        String::from("bandit_lean_raider_lapti"),
    ];
    assert_eq!(
        game.world.outfit(bandit, property::OUTFIT),
        Some(&expected[..])
    );

    let mut motion_a = Motion::default();
    for _ in 0..3 {
        motion_a.tick(None, 0.1);
    }
    let draws_a = model_draws_with_motion(&game, Some(&motion_a));

    let mut motion_b = Motion::default();
    for _ in 0..9 {
        motion_b.tick(None, 0.1);
    }
    let draws_b = model_draws_with_motion(&game, Some(&motion_b));

    let models = game.world.models();
    let base_idx = models
        .index_of("enemy_bandit_lean")
        .expect("enemy_bandit_lean");
    let base_model = models.get(base_idx).expect("модель худого разбойника");
    assert_eq!(draws_a.instances[base_idx].len(), 1);

    let hidden_mask = draws_a.instances[base_idx][0].hidden_parts;
    for (mat_idx, mat) in base_model.materials.iter().enumerate() {
        let is_hidden = (hidden_mask & (1u32 << mat_idx)) != 0;
        let should_hide = !matches!(mat.name.as_str(), "body_head" | "body_hands");
        assert_eq!(
            is_hidden, should_hide,
            "область тела разбойника {} (индекс {mat_idx}): hidden={is_hidden}, ожидалось {should_hide}",
            mat.name
        );
    }

    for garment in &expected {
        let idx = models.index_of(garment).expect(garment);
        let model = models.get(idx).expect(garment);
        let skel = model.skeleton.as_ref().expect("скелет одежды разбойника");
        assert_eq!(
            draws_a.instances[idx].len(),
            1,
            "{garment} должен рисоваться"
        );
        assert_eq!(draws_a.bones[idx].len(), skel.joints.len() * 16);
        assert!(
            draws_a.bones[idx].iter().all(|v| v.is_finite()),
            "неконечные матрицы суставов у {garment}"
        );
    }

    for dyn_garment in ["bandit_lean_raider_head", "bandit_lean_raider_upper"] {
        let idx = models.index_of(dyn_garment).expect(dyn_garment);
        let skel = models
            .get(idx)
            .expect(dyn_garment)
            .skeleton
            .as_ref()
            .expect("скелет");
        let mut moved_dyn = 0usize;
        let mut static_mixamo = 0usize;
        for (j, &bone) in skel.joints.iter().enumerate() {
            let a = &draws_a.bones[idx][j * 16..(j + 1) * 16];
            let b = &draws_b.bones[idx][j * 16..(j + 1) * 16];
            let max_diff = a
                .iter()
                .zip(b)
                .map(|(x, y)| (x - y).abs())
                .fold(0.0_f32, f32::max);
            if skel.bones[bone].name.starts_with("dyn_") {
                if max_diff > 1e-4 {
                    moved_dyn += 1;
                }
            } else {
                assert!(
                    max_diff < 1e-5,
                    "обычная кость {} не должна смещаться ветром: diff={max_diff}",
                    skel.bones[bone].name
                );
                static_mixamo += 1;
            }
        }
        assert!(static_mixamo > 0);
        assert!(
            moved_dyn > 0,
            "динамические кости {dyn_garment} должны шевелиться со временем"
        );
    }

    let motions = read("motions.json");
    for motion_name in ["ходьба_жилистого_разбойника", "бег_жилистого_разбойника"]
    {
        let stand = Stand::build(
            &game,
            &motions,
            motion_name,
            StandView::Front,
            [800.0, 600.0],
        )
        .unwrap_or_else(|e| panic!("{motion_name} на стенде с одеждой: {e:?}"));
        assert_eq!(stand.worn().len(), 4, "{motion_name} должен нести 4 вещи");
    }
}
