//! Фаза 67 — одежда и доспехи на скелете: `outfit`, `hide`, перенос позы по именам костей,
//! скрытие частей базового тела, `code.lua`, `motions.json` и стенд анимации.

use engine::core::game::Game;
use engine::core::input::StepInput;
use engine::core::math3::IDENTITY;
use engine::core::model::Model;
use engine::core::property;
use engine::core::skeleton::PoseScratch;
use engine::data::edit;
use engine::data::error::GameError;
use engine::data::load::{ModelFile, load_rest_with_motions, read_entry};
use engine::data::stand::{Stand, StandView};
use engine::render::models::model_draws;
use serde_json::{Value, json};

#[path = "motion_support/mod.rs"]
mod motion_support;
use motion_support::{ClipSpec, Node, person, person_clips, point, pose_at, prop_glb};

const SCREENS: &str = r#"{"screens":[{"name":"main","world_runs":true,"elements":[]}]}"#;
const PROPS: &str = r#"{"properties":{"actor":"flag"}}"#;
const RIG_DECL: &str = r#"{"path":"models/rig.glb","idle":"Idle","walk":"Run","feet":["foot_l","foot_r"],"spine":"spine","hands":["hand_l","hand_r"]}"#;

fn floats(values: impl IntoIterator<Item = f32>) -> Vec<u8> {
    values.into_iter().flat_map(f32::to_le_bytes).collect()
}

fn rest_position(nodes: &[Node], node: usize) -> [f32; 3] {
    let own = nodes[node].at;
    match nodes[node].parent {
        Some(parent) => {
            let above = rest_position(nodes, parent);
            [above[0] + own[0], above[1] + own[1], above[2] + own[2]]
        }
        None => own,
    }
}

fn pack_glb(document: Value, mut bin: Vec<u8>) -> Vec<u8> {
    let mut text = document.to_string().into_bytes();
    while !text.len().is_multiple_of(4) {
        text.push(b' ');
    }
    while !bin.len().is_multiple_of(4) {
        bin.push(0);
    }
    let total = 12 + 8 + text.len() + 8 + bin.len();
    let mut file = Vec::new();
    file.extend(b"glTF");
    file.extend(2u32.to_le_bytes());
    file.extend((total as u32).to_le_bytes());
    file.extend((text.len() as u32).to_le_bytes());
    file.extend(0x4E4F534Au32.to_le_bytes());
    file.extend(text);
    file.extend((bin.len() as u32).to_le_bytes());
    file.extend(0x004E4942u32.to_le_bytes());
    file.extend(bin);
    file
}

/// Скелетная модель с именованными материалами, заданным порядком суставов (`joint_nodes`) и сеткой,
/// привязанной к суставу `bound_joint` (индекс внутри `joint_nodes`) в заданном диапазоне высот `y_range`.
fn skinned_glb(
    nodes: &[Node],
    clips: &[ClipSpec],
    material_names: &[&str],
    joint_nodes: &[usize],
    bound_joint: u8,
    y_range: [f32; 2],
) -> Vec<u8> {
    let mut bin: Vec<u8> = Vec::new();
    let mut views: Vec<Value> = Vec::new();
    let mut accessors: Vec<Value> = Vec::new();
    let mut put = |bytes: Vec<u8>, component: u32, kind: &str, count: usize, extra: Value| {
        let offset = bin.len();
        bin.extend(&bytes);
        while !bin.len().is_multiple_of(4) {
            bin.push(0);
        }
        views.push(json!({"buffer": 0, "byteOffset": offset, "byteLength": bytes.len()}));
        let mut accessor = json!({
            "bufferView": views.len() - 1, "componentType": component, "count": count, "type": kind
        });
        if let (Some(extra), Some(target)) = (extra.as_object(), accessor.as_object_mut()) {
            target.extend(extra.clone());
        }
        accessors.push(accessor);
        accessors.len() - 1
    };

    let [y0, y1] = y_range;
    let position = put(
        floats([-0.3, y0, 0.0, 0.3, y0, 0.0, 0.3, y1, 0.0, -0.3, y1, 0.0]),
        5126,
        "VEC3",
        4,
        json!({"min": [-0.3, y0, 0.0], "max": [0.3, y1, 0.0]}),
    );
    let indices = put(
        vec![0, 0, 1, 0, 2, 0, 0, 0, 2, 0, 3, 0],
        5123,
        "SCALAR",
        6,
        json!({}),
    );
    let joints = put([bound_joint, 0, 0, 0].repeat(4), 5121, "VEC4", 4, json!({}));
    let weights = put(
        floats([1.0, 0.0, 0.0, 0.0].repeat(4)),
        5126,
        "VEC4",
        4,
        json!({}),
    );
    let inverse_binds = put(
        floats(joint_nodes.iter().flat_map(|&node| {
            let at = rest_position(nodes, node);
            [
                1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, -at[0], -at[1], -at[2],
                1.0,
            ]
        })),
        5126,
        "MAT4",
        joint_nodes.len(),
        json!({}),
    );

    let mut animations = Vec::new();
    for clip in clips {
        let mut samplers = Vec::new();
        let mut channels = Vec::new();
        for channel in &clip.channels {
            let last = channel.times.last().copied().unwrap_or(0.0);
            let input = put(
                floats(channel.times.iter().copied()),
                5126,
                "SCALAR",
                channel.times.len(),
                json!({"min": [0], "max": [last]}),
            );
            let width = if channel.path == "rotation" { 4 } else { 3 };
            let output = put(
                floats(channel.values.iter().flatten().copied()),
                5126,
                if width == 4 { "VEC4" } else { "VEC3" },
                channel.values.len(),
                json!({}),
            );
            samplers.push(json!({"input": input, "output": output, "interpolation": "LINEAR"}));
            channels.push(json!({
                "sampler": samplers.len() - 1,
                "target": {"node": channel.node, "path": channel.path}
            }));
        }
        animations.push(json!({"name": clip.name, "samplers": samplers, "channels": channels}));
    }

    let mut json_nodes: Vec<Value> = nodes
        .iter()
        .enumerate()
        .map(|(at, node)| {
            let children: Vec<usize> = (0..nodes.len())
                .filter(|&child| nodes[child].parent == Some(at))
                .collect();
            let mut value = json!({"name": node.name, "translation": node.at});
            if at == 0 {
                value["children"] = json!(
                    children
                        .iter()
                        .copied()
                        .chain([nodes.len()])
                        .collect::<Vec<_>>()
                );
            } else if !children.is_empty() {
                value["children"] = json!(children);
            }
            value
        })
        .collect();
    json_nodes.push(json!({"name": "mesh", "mesh": 0, "skin": 0}));

    let materials: Vec<Value> = material_names
        .iter()
        .map(
            |name| json!({"name": name, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1]}}),
        )
        .collect();
    let primitives: Vec<Value> = (0..material_names.len().max(1))
        .map(|mat_idx| {
            let mut prim = json!({
                "attributes": {"POSITION": position, "JOINTS_0": joints, "WEIGHTS_0": weights},
                "indices": indices
            });
            if !material_names.is_empty() {
                prim["material"] = json!(mat_idx);
            }
            prim
        })
        .collect();

    let document = json!({
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": json_nodes,
        "materials": materials,
        "meshes": [{"primitives": primitives}],
        "skins": [{
            "joints": joint_nodes,
            "inverseBindMatrices": inverse_binds
        }],
        "animations": animations,
        "buffers": [{"byteLength": bin.len()}],
        "bufferViews": views,
        "accessors": accessors
    });
    pack_glb(document, bin)
}

fn hero_glb(clips: &[ClipSpec]) -> Vec<u8> {
    let nodes = person();
    let all_joints: Vec<usize> = (1..nodes.len()).collect();
    skinned_glb(
        &nodes,
        clips,
        &["body_head", "body_torso", "body_legs"],
        &all_joints,
        0,
        [0.0, 1.9],
    )
}

/// Одежда с подмножеством костей владельца в обратном порядке: `arm_l`, `chest`, `spine`, `hips`.
fn garment_subset_glb(y_range: [f32; 2]) -> Vec<u8> {
    let nodes = vec![
        Node {
            name: "armature",
            parent: None,
            at: [0.0, 0.0, 0.0],
        },
        Node {
            name: "hips",
            parent: Some(0),
            at: [0.0, 1.0, 0.0],
        },
        Node {
            name: "spine",
            parent: Some(1),
            at: [0.0, 0.2, 0.0],
        },
        Node {
            name: "chest",
            parent: Some(2),
            at: [0.0, 0.3, 0.0],
        },
        Node {
            name: "arm_l",
            parent: Some(3),
            at: [-0.15, 0.2, 0.0],
        },
    ];
    // Обратный порядок суставов относительно владельца: сустав 0 = arm_l, 1 = chest, 2 = spine, 3 = hips.
    skinned_glb(&nodes, &[], &["cloth"], &[4, 3, 2, 1], 0, y_range)
}

/// Одежда с чужой костью `tail_tip`, которой нет у человека.
fn alien_garment_glb() -> Vec<u8> {
    let nodes = vec![
        Node {
            name: "armature",
            parent: None,
            at: [0.0, 0.0, 0.0],
        },
        Node {
            name: "hips",
            parent: Some(0),
            at: [0.0, 1.0, 0.0],
        },
        Node {
            name: "tail_tip",
            parent: Some(1),
            at: [0.0, 0.0, -0.4],
        },
    ];
    skinned_glb(&nodes, &[], &["cloth"], &[1, 2], 1, [0.5, 1.5])
}

/// Одежда с безымянной костью-суставом.
fn unnamed_joint_garment_glb() -> Vec<u8> {
    let nodes = vec![
        Node {
            name: "armature",
            parent: None,
            at: [0.0, 0.0, 0.0],
        },
        Node {
            name: "",
            parent: Some(0),
            at: [0.0, 1.0, 0.0],
        },
    ];
    skinned_glb(&nodes, &[], &["cloth"], &[1], 0, [0.5, 1.5])
}

struct Setup {
    three_d: bool,
    models_json: Vec<(String, String)>,
    files: Vec<(String, Vec<u8>)>,
    scene: String,
    rules: String,
    code: Option<String>,
    motions: Option<String>,
}

impl Setup {
    fn new() -> Setup {
        let clips = person_clips();
        Setup {
            three_d: true,
            models_json: vec![
                ("rig".into(), RIG_DECL.into()),
                (
                    "shirt".into(),
                    r#"{"path":"models/shirt.glb","hide":["body_torso","unknown_part"]}"#.into(),
                ),
                (
                    "pants".into(),
                    r#"{"path":"models/pants.glb","hide":["body_legs"]}"#.into(),
                ),
                (
                    "crown".into(),
                    r#"{"path":"models/crown.glb","hide":["body_head"]}"#.into(),
                ),
                ("crate".into(), r#"{"path":"models/crate.glb"}"#.into()),
                ("alien".into(), r#"{"path":"models/alien.glb"}"#.into()),
            ],
            files: vec![
                ("rig".into(), hero_glb(&clips)),
                ("shirt".into(), garment_subset_glb([0.8, 1.6])),
                ("pants".into(), garment_subset_glb([0.1, 1.1])),
                ("crown".into(), garment_subset_glb([1.8, 2.5])),
                ("crate".into(), prop_glb(false)),
                ("alien".into(), alien_garment_glb()),
            ],
            scene: actor(r#","outfit":"shirt""#),
            rules: r#"{"rules":[]}"#.to_string(),
            code: None,
            motions: None,
        }
    }

    fn game_text(&self) -> String {
        let camera = if self.three_d {
            r#","view_height":16,"camera":{"pitch":55}"#
        } else {
            ""
        };
        let code = self
            .code
            .as_ref()
            .map(|_| r#","code":"code.lua""#)
            .unwrap_or_default();
        let motions = self
            .motions
            .as_ref()
            .map(|_| r#","motions":"motions.json""#)
            .unwrap_or_default();
        let models = if self.models_json.is_empty() {
            String::new()
        } else {
            let entries: String = self
                .models_json
                .iter()
                .map(|(name, decl)| format!(r#""{name}":{decl}"#))
                .collect::<Vec<_>>()
                .join(",");
            format!(r#","models":{{{entries}}}"#)
        };
        format!(
            r##"{{"name":"M","scene":{{"width":40,"height":30,"background":"#000000"{camera}}},
"random_seed":1,"max_objects":64,"start_screen":"main",
"files":{{"properties":"properties.json","scene":"scene.json","rules":"rules.json",
         "screens":"screens.json","fonts":{{}}{models}{code}{motions}}}}}"##
        )
    }

    fn load(&self) -> Result<(Game, Vec<GameError>), Vec<String>> {
        let text = self.game_text();
        let (config, entry_warnings) = read_entry(&text).map_err(|f| describe(&f.errors))?;
        let scene = format!(r#"{{"objects":[{}]}}"#, self.scene);
        let files: Vec<(String, ModelFile)> = self
            .files
            .iter()
            .map(|(name, bytes)| {
                (
                    name.clone(),
                    ModelFile {
                        bytes: Some(bytes.clone()),
                        images: Vec::new(),
                    },
                )
            })
            .collect();
        load_rest_with_motions(
            &text,
            config,
            Some(PROPS),
            Some(&scene),
            Some(&self.rules),
            Some(SCREENS),
            &[],
            &[],
            &[],
            &[],
            self.code.as_deref(),
            false,
            &[],
            None,
            &[],
            &[],
            &[],
            &files,
            None,
            &[],
            self.motions.as_deref(),
        )
        .map(|(game, _, warnings, _)| {
            let mut all = entry_warnings;
            all.extend(warnings);
            (game, all)
        })
        .map_err(|failure| describe(&failure.errors))
    }

    fn game(&self) -> Game {
        match self.load() {
            Ok((game, _)) => game,
            Err(errors) => panic!("игра не загрузилась: {errors:#?}"),
        }
    }
}

fn describe(errors: &[GameError]) -> Vec<String> {
    errors
        .iter()
        .map(|e| format!("{} → {}: {}", e.file, e.path, e.message))
        .collect()
}

fn actor(extra: &str) -> String {
    format!(
        r#"{{"name":"actor","model":"rig","actor":true,"position":[5,5],"size":[0.6,0.6]{extra}}}"#
    )
}

fn model<'a>(game: &'a Game, name: &str) -> &'a Model {
    let models = game.world.models();
    models
        .get(models.index_of(name).expect("модель объявлена"))
        .expect("модель загружена")
}

fn expect_error(setup: &Setup, fragments: &[&str]) {
    let errors = setup
        .load()
        .err()
        .unwrap_or_else(|| panic!("игра должна была не загрузиться: {fragments:?}"));
    assert!(
        errors
            .iter()
            .any(|e| fragments.iter().all(|f| e.contains(f))),
        "нет ошибки со словами {fragments:?}: {errors:#?}"
    );
}

fn close(a: f32, b: f32) -> bool {
    (a - b).abs() < 1e-4
}

fn transform_point(m: &[f32], p: [f32; 3]) -> [f32; 3] {
    std::array::from_fn(|row| m[row] * p[0] + m[4 + row] * p[1] + m[8 + row] * p[2] + m[12 + row])
}

#[test]
fn worn_garment_follows_wearer_pose_and_reversed_joint_subset() {
    let mut setup = Setup::new();
    setup.scene = actor(r#","outfit":["shirt","crown"]"#);
    let game = setup.game();
    let models = game.world.models();
    let rig_idx = models.index_of("rig").expect("rig");
    let shirt_idx = models.index_of("shirt").expect("shirt");
    let crown_idx = models.index_of("crown").expect("crown");

    let draws = model_draws(&game);
    assert_eq!(draws.instances[rig_idx].len(), 1);
    assert_eq!(draws.instances[shirt_idx].len(), 1);
    assert_eq!(draws.instances[crown_idx].len(), 1);

    let rig_inst = draws.instances[rig_idx][0];
    let shirt_inst = draws.instances[shirt_idx][0];
    assert_eq!(shirt_inst.placement, rig_inst.placement);
    assert_eq!(shirt_inst.base, rig_inst.base);
    assert_eq!(shirt_inst.fade, rig_inst.fade);
    assert_eq!(shirt_inst.attachment, [0.0, 0.0, 0.0, 1.0]);
    assert_eq!(shirt_inst.hidden_parts, 0);

    // Корона выше героя (верх 2.5 при росте героя 1.9): верхняя граница теней учитывает её.
    assert!(
        draws.top > game.world.base_z(0) + 2.4,
        "top должен охватывать корону: {}",
        draws.top
    );

    // В позе покоя вершина одежды в точке покоя arm_l (-0.15, 0.0, 1.7 в осях сцены) остаётся на arm_l владельца.
    let shirt_skel = model(&game, "shirt").skeleton.as_ref().expect("скелет");
    assert_eq!(draws.bones[shirt_idx].len(), shirt_skel.joints.len() * 16);
    let arm_l_rest_scene = [-0.15, 0.0, 1.7];
    let moved = transform_point(&draws.bones[shirt_idx][0..16], arm_l_rest_scene);
    let rig_skel = model(&game, "rig").skeleton.as_ref().expect("скелет");
    let mut rest = PoseScratch::default();
    rig_skel.pose(&game.world.motion(0).blend(rig_skel), &mut rest);
    let expected = point(rig_skel, &rest, "arm_l");
    assert!(
        (0..3).all(|axis| close(moved[axis], expected[axis])),
        "стойка: {moved:?} вместо {expected:?}"
    );

    // В движении Wave таз поднят на +0.3, а левая рука повёрнута на 90° вокруг Z файла (ось Y сцены).
    let mut wave_setup = Setup::new();
    wave_setup.scene = actor(r#","outfit":"shirt","animation":"Wave""#);
    let mut wave_game = wave_setup.game();
    for _ in 0..15 {
        wave_game.step(StepInput::empty());
    }
    let wave_draws = model_draws(&wave_game);
    let wave_skel = model(&wave_game, "rig").skeleton.as_ref().expect("скелет");
    let wave_clip = wave_skel.clip_named("Wave").expect("Wave");
    let wave_scratch = pose_at(wave_skel, wave_clip, 0.5);
    let arm_l_origin = point(wave_skel, &wave_scratch, "arm_l");

    // Проверяем не только начало кости arm_l, но и смещённую от неё точку (поворот кости!).
    let offset_point = [-0.15, 0.0, 1.5]; // на 0.2 ниже arm_l в позе покоя
    let moved_origin = transform_point(&wave_draws.bones[shirt_idx][0..16], arm_l_rest_scene);
    let moved_offset = transform_point(&wave_draws.bones[shirt_idx][0..16], offset_point);
    assert!(
        (0..3).all(|axis| close(moved_origin[axis], arm_l_origin[axis])),
        "Wave origin: {moved_origin:?} вместо {arm_l_origin:?}"
    );
    // Сдвиг [0, -0.2, 0] в осях файла после поворота на +90° вокруг +Z файла даёт [+0.2, 0, 0] в осях файла и сцены.
    let expected_offset = [arm_l_origin[0] + 0.2, arm_l_origin[1], arm_l_origin[2]];
    assert!(
        (0..3).all(|axis| close(moved_offset[axis], expected_offset[axis])),
        "Wave rotated point: {moved_offset:?} вместо {expected_offset:?}"
    );
}

#[test]
fn hide_mask_combines_garments_ignores_unknown_and_resets_when_empty() {
    // Одна рубаха: скрывает body_torso (индекс 1), игнорирует unknown_part.
    let game_one = Setup::new().game();
    let models = game_one.world.models();
    let rig_idx = models.index_of("rig").expect("rig");
    let rig_model = model(&game_one, "rig");
    assert_eq!(rig_model.materials[0].name, "body_head");
    assert_eq!(rig_model.materials[1].name, "body_torso");
    assert_eq!(rig_model.materials[2].name, "body_legs");
    assert_eq!(
        model_draws(&game_one).instances[rig_idx][0].hidden_parts,
        1 << 1
    );

    // Рубаха + портки: биты 1 и 2 объединяются по ИЛИ.
    let mut both = Setup::new();
    both.scene = actor(r#","outfit":["shirt","pants"]"#);
    let game_both = both.game();
    assert_eq!(
        model_draws(&game_both).instances[rig_idx][0].hidden_parts,
        (1 << 1) | (1 << 2)
    );

    // Пустой список outfit: свойство снято (has == false), тело целиком (маска 0), одежда не рисуется.
    let mut empty = Setup::new();
    empty.scene = actor(r#","outfit":[]"#);
    let game_empty = empty.game();
    assert!(!game_empty.world.has(0, property::OUTFIT));
    assert_eq!(game_empty.world.outfit(0, property::OUTFIT), None);
    let draws_empty = model_draws(&game_empty);
    assert_eq!(draws_empty.instances[rig_idx][0].hidden_parts, 0);
    let shirt_idx = game_empty.world.models().index_of("shirt").expect("shirt");
    assert!(draws_empty.instances[shirt_idx].is_empty());

    // Правка через edit::set_property с пустым списком также снимает свойство целиком.
    let mut edit_game = Setup::new().game();
    assert!(edit_game.world.has(0, property::OUTFIT));
    edit::set_property(
        &mut edit_game.world,
        &edit_game.properties,
        &[],
        0,
        "outfit",
        &json!([]),
    )
    .expect("пустой outfit допустим");
    assert!(!edit_game.world.has(0, property::OUTFIT));

    // Модель без скелета в worn_models не должна скрывать части базового тела.
    let mut non_skinned_hide = Setup::new();
    non_skinned_hide.models_json[4].1 =
        r#"{"path":"models/crate.glb","hide":["body_torso"]}"#.to_string();
    non_skinned_hide.scene = actor("");
    let mut non_skinned_game = non_skinned_hide.game();
    let crate_idx = non_skinned_game
        .world
        .models()
        .index_of("crate")
        .expect("crate");
    non_skinned_game.world.set_worn_models(0, vec![crate_idx]);
    assert_eq!(
        model_draws(&non_skinned_game).instances[rig_idx][0].hidden_parts,
        0
    );
}

#[test]
fn lua_reads_writes_swaps_clears_outfit_and_checks_model_compatibility() {
    let mut setup = Setup::new();
    let clips = person_clips();
    setup.models_json.push(("rig2".into(), RIG_DECL.into()));
    setup.files.push(("rig2".into(), hero_glb(&clips)));
    setup.scene = actor("");
    setup.code = Some(
        r#"
local step_no = 0
function dress(actor)
  step_no = step_no + 1
  if step_no == 1 then
    assert(actor.outfit == nil, "initially nil")
    actor.outfit = "shirt"
    assert(type(actor.outfit) == "table" and #actor.outfit == 1 and actor.outfit[1] == "shirt")
  elseif step_no == 2 then
    actor.outfit = {"shirt", "pants"}
    assert(#actor.outfit == 2 and actor.outfit[1] == "shirt" and actor.outfit[2] == "pants")
  elseif step_no == 3 then
    actor.model = "rig2"
    assert(#actor.outfit == 2)
  elseif step_no == 4 then
    actor.outfit = {}
    assert(actor.outfit == nil, "empty list clears outfit")
  elseif step_no == 5 then
    actor.outfit = "crown"
    assert(#actor.outfit == 1 and actor.outfit[1] == "crown")
  elseif step_no == 6 then
    actor.outfit = nil
    assert(actor.outfit == nil, "nil clears outfit")
  end
end
"#
        .to_string(),
    );
    setup.rules = r#"{"rules":[{"kind":"check","for":{"has":["actor"]},"do":[["run","dress"]]}]}"#
        .to_string();

    let mut game = setup.game();
    let id = game.world.ids().next().expect("герой");
    let rig_idx = game.world.models().index_of("rig").expect("rig");
    let rig2_idx = game.world.models().index_of("rig2").expect("rig2");
    let shirt_idx = game.world.models().index_of("shirt").expect("shirt");
    let pants_idx = game.world.models().index_of("pants").expect("pants");
    let crown_idx = game.world.models().index_of("crown").expect("crown");

    // Шаг 1: надета рубаха
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    let draws = model_draws(&game);
    assert_eq!(draws.instances[rig_idx][0].hidden_parts, 1 << 1);
    assert_eq!(draws.instances[shirt_idx].len(), 1);
    assert!(draws.instances[pants_idx].is_empty());

    // Шаг 2: рубаха + портки
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    let draws = model_draws(&game);
    assert_eq!(
        draws.instances[rig_idx][0].hidden_parts,
        (1 << 1) | (1 << 2)
    );
    assert_eq!(draws.instances[shirt_idx].len(), 1);
    assert_eq!(draws.instances[pants_idx].len(), 1);

    // Редактор: object_properties_json и set_property
    let props_json =
        edit::object_properties_json(&game.world, &game.properties, &[], id).expect("свойства");
    assert_eq!(props_json.get("outfit"), Some(&json!(["shirt", "pants"])));

    // Шаг 3: смена модели на совместимую rig2
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    let draws = model_draws(&game);
    assert_eq!(
        draws.instances[rig2_idx][0].hidden_parts,
        (1 << 1) | (1 << 2)
    );

    // Шаг 4: пустой список {} снимает одежду
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    assert_eq!(game.world.outfit(id, property::OUTFIT), None);
    let draws = model_draws(&game);
    assert_eq!(draws.instances[rig2_idx][0].hidden_parts, 0);
    assert!(draws.instances[shirt_idx].is_empty());
    assert!(draws.instances[pants_idx].is_empty());

    // Шаг 5: надета корона
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    let draws = model_draws(&game);
    assert_eq!(draws.instances[rig2_idx][0].hidden_parts, 1 << 0);
    assert_eq!(draws.instances[crown_idx].len(), 1);

    // Удалить model в редакторе при надетом outfit нельзя
    let remove_err = edit::remove_property(&mut game.world, &game.properties, id, "model")
        .expect_err("нельзя снять model пока надет outfit");
    assert!(remove_err.contains("outfit"), "{remove_err}");

    // Добавить в редакторе объект с несовместимым outfit нельзя, а с совместимым — можно
    let add_err = edit::add_object(
        &mut game.world,
        &game.properties,
        &[],
        64,
        &json!({"model": "crate", "position": [1, 1], "size": [1, 1], "outfit": "shirt"}),
    )
    .expect_err("редактор не должен добавлять объект с несовместимым outfit");
    assert!(add_err.contains("нет скелета"), "{add_err}");
    let added = edit::add_object(
        &mut game.world,
        &game.properties,
        &[],
        64,
        &json!({"model": "rig", "position": [1, 1], "size": [1, 1], "outfit": "shirt"}),
    )
    .expect("редактор добавляет объект с совместимым outfit");
    assert_eq!(
        game.world.outfit(added, property::OUTFIT),
        Some(&["shirt".to_string()][..])
    );
    edit::delete_object(&mut game.world, added);

    // Шаг 6: nil снимает одежду
    game.step(StepInput::empty());
    assert!(game.code_error().is_none(), "{:?}", game.code_error());
    assert_eq!(game.world.outfit(id, property::OUTFIT), None);
    assert_eq!(model_draws(&game).instances[rig2_idx][0].hidden_parts, 0);
}

#[test]
fn invalid_outfit_and_hide_are_rejected_at_load_and_in_lua() {
    // Плоская сцена
    let mut flat = Setup::new();
    flat.three_d = false;
    flat.models_json.clear();
    flat.files.clear();
    flat.scene = r#"{"name":"actor","actor":true,"position":[5,5],"size":[1,1],"outfit":"shirt"}"#
        .to_string();
    expect_error(&flat, &["outfit", "трёхмерной"]);

    // Неизвестная модель
    let mut unknown = Setup::new();
    unknown.scene = actor(r#","outfit":"ghost""#);
    expect_error(&unknown, &["модели \"ghost\" нет"]);

    // Дубликат в outfit
    let mut dup = Setup::new();
    dup.scene = actor(r#","outfit":["shirt","shirt"]"#);
    expect_error(&dup, &["дважды", "shirt"]);

    // Одежда без скелета
    let mut no_skel_garment = Setup::new();
    no_skel_garment.scene = actor(r#","outfit":"crate""#);
    expect_error(&no_skel_garment, &["crate", "нет скелета"]);

    // Владелец без скелета
    let mut no_skel_wearer = Setup::new();
    no_skel_wearer.scene =
        r#"{"name":"actor","model":"crate","actor":true,"position":[5,5],"size":[1,1],"outfit":"shirt"}"#
            .to_string();
    expect_error(&no_skel_wearer, &["crate", "нет скелета"]);

    // Владелец без model
    let mut no_model = Setup::new();
    no_model.scene =
        r#"{"name":"actor","actor":true,"position":[5,5],"size":[1,1],"outfit":"shirt"}"#
            .to_string();
    expect_error(&no_model, &["outfit", "скелет"]);

    // Несовпадающая кость (tail_tip)
    let mut missing_bone = Setup::new();
    missing_bone.scene = actor(r#","outfit":"alien""#);
    expect_error(&missing_bone, &["rig", "tail_tip", "alien"]);

    // Безымянная кость-сустав в одежде отвергается (даже если у владельца тоже есть безымянный узел),
    // а worn_skin_matrices возвращает IDENTITY вместо случайного совпадения по пустому имени.
    let mut unnamed = Setup::new();
    let mut hero_nodes = person();
    hero_nodes.push(Node {
        name: "",
        parent: Some(1),
        at: [0.0, 0.5, 0.0],
    });
    let clips = person_clips();
    let all_joints: Vec<usize> = (1..hero_nodes.len()).collect();
    unnamed.files[0].1 = skinned_glb(
        &hero_nodes,
        &clips,
        &["body_head", "body_torso", "body_legs"],
        &all_joints,
        0,
        [0.0, 1.9],
    );
    unnamed
        .models_json
        .push(("unnamed".into(), r#"{"path":"models/unnamed.glb"}"#.into()));
    unnamed
        .files
        .push(("unnamed".into(), unnamed_joint_garment_glb()));
    unnamed.scene = actor(r#","outfit":"unnamed""#);
    expect_error(&unnamed, &["безымянная", "unnamed"]);

    unnamed.scene = actor("");
    let unnamed_game = unnamed.game();
    let rig_skel = model(&unnamed_game, "rig").skeleton.as_ref().expect("rig");
    let gar_skel = model(&unnamed_game, "unnamed")
        .skeleton
        .as_ref()
        .expect("unnamed");
    let mut scratch = PoseScratch::default();
    rig_skel.pose(&engine::core::skeleton::Blend::REST, &mut scratch);
    let mut mats = Vec::new();
    rig_skel.worn_skin_matrices(&scratch, gar_skel, &mut mats);
    assert_eq!(mats, vec![IDENTITY]);

    // Неверный hide (не список / пустая строка)
    let mut bad_hide_kind = Setup::new();
    bad_hide_kind.models_json[1].1 =
        r#"{"path":"models/shirt.glb","hide":"body_torso"}"#.to_string();
    expect_error(&bad_hide_kind, &["hide", "списк"]);

    let mut empty_hide = Setup::new();
    empty_hide.models_json[1].1 = r#"{"path":"models/shirt.glb","hide":[""]}"#.to_string();
    expect_error(&empty_hide, &["hide", "пуст"]);

    // Сравнение outfit с числом в правиле
    let mut numeric_rule = Setup::new();
    numeric_rule.rules =
        r#"{"rules":[{"kind":"check","for":{"has":["actor"]},"when":["outfit","=",1],"do":[]}]}"#
            .to_string();
    expect_error(&numeric_rule, &["outfit", "числом"]);

    // Ошибки Lua: несовместимая кость, одежда без скелета, дубликат, смена model на модель без скелета, сброс model
    for (lua, needle) in [
        (r#"function f(a) a.outfit = "alien" end"#, "tail_tip"),
        (r#"function f(a) a.outfit = "crate" end"#, "нет скелета"),
        (
            r#"function f(a) a.outfit = {"shirt", "shirt"} end"#,
            "дважды",
        ),
        (r#"function f(a) a.outfit = 42 end"#, "одежд"),
        (r#"function f(a) a.model = "crate" end"#, "нет скелета"),
        (r#"function f(a) a.model = nil end"#, "outfit"),
    ] {
        let mut s = Setup::new();
        s.code = Some(lua.to_string());
        s.rules = r#"{"rules":[{"kind":"check","for":{"has":["actor"]},"do":[["run","f"]]}]}"#
            .to_string();
        let mut game = s.game();
        game.step(StepInput::empty());
        let err = game
            .code_error()
            .unwrap_or_else(|| panic!("код должен был упасть ({needle}): {lua}"));
        assert!(err.message.contains(needle), "{lua} → {err:?}");
    }
}

#[test]
fn motions_json_outfit_and_animation_stand_render_garments_without_unused_warnings() {
    let mut setup = Setup::new();
    let clips = person_clips();
    setup.models_json = vec![
        ("rig".into(), RIG_DECL.into()),
        (
            "shirt".into(),
            r#"{"path":"models/shirt.glb","hide":["body_torso"]}"#.into(),
        ),
        (
            "pants".into(),
            r#"{"path":"models/pants.glb","hide":["body_legs"]}"#.into(),
        ),
    ];
    setup.files = vec![
        ("rig".into(), hero_glb(&clips)),
        ("shirt".into(), garment_subset_glb([0.8, 1.6])),
        ("pants".into(), garment_subset_glb([0.1, 1.1])),
    ];
    // В сцене только shirt, а pants упомянуты только в motions.json → предупреждений о неиспользованных моделях нет.
    setup.scene = actor(r#","outfit":"shirt","animation":"WalkDressed""#);
    setup.motions = Some(
        r#"{"WalkDressed":{"model":"rig","clip":"Run","outfit":["shirt","pants"]}}"#.to_string(),
    );

    let (game, warnings) = setup.load().expect("игра с outfit в motions.json");
    assert_eq!(
        warnings,
        Vec::new(),
        "не должно быть лишних предупреждений: {warnings:?}"
    );

    let stand = Stand::build(
        &game,
        setup.motions.as_deref().unwrap(),
        "WalkDressed",
        StandView::Front,
        [800.0, 600.0],
    )
    .expect("стенд с одеждой");
    let models = stand.game().world.models();
    let rig_idx = models.index_of("rig").expect("rig");
    let shirt_idx = models.index_of("shirt").expect("shirt");
    let pants_idx = models.index_of("pants").expect("pants");
    assert_eq!(stand.worn(), &[shirt_idx, pants_idx]);

    let draws = model_draws(stand.game());
    assert_eq!(draws.instances[rig_idx].len(), 1);
    assert_eq!(
        draws.instances[rig_idx][0].hidden_parts,
        (1 << 1) | (1 << 2)
    );
    assert_eq!(draws.instances[shirt_idx].len(), 1);
    assert_eq!(draws.instances[pants_idx].len(), 1);
    assert!(!draws.bones[shirt_idx].is_empty());
    assert!(!draws.bones[pants_idx].is_empty());

    // Плохой outfit в motions.json отвергается и при загрузке, и на стенде.
    let mut bad_motions = Setup::new();
    bad_motions.scene = actor("");
    bad_motions.motions =
        Some(r#"{"Bad":{"model":"rig","clip":"Run","outfit":"alien"}}"#.to_string());
    expect_error(&bad_motions, &["tail_tip", "alien"]);

    let game_all = Setup::new().game();
    let err = Stand::build(
        &game_all,
        r#"{"Bad":{"model":"rig","clip":"Run","outfit":"crate"}}"#,
        "Bad",
        StandView::Side,
        [800.0, 600.0],
    )
    .err()
    .expect("одежда без скелета на стенде — ошибка");
    assert!(
        err.iter().any(|line| line.contains("нет скелета")),
        "{err:?}"
    );
}

#[test]
fn scene3d_wgsl_with_hidden_parts_validates_for_webgpu_and_webgl2() {
    let source = include_str!("../shaders/scene3d.wgsl");
    let module = naga::front::wgsl::parse_str(source).expect("WGSL должен разбираться");
    let info = naga::valid::Validator::new(
        naga::valid::ValidationFlags::all(),
        naga::valid::Capabilities::all(),
    )
    .validate(&module)
    .expect("WGSL должен быть валиден");

    for entry in [
        "vs_model",
        "vs_model_skinned",
        "vs_shadow_model",
        "vs_shadow_model_skinned",
        "vs_shadow_model_mask",
        "vs_shadow_model_mask_skinned",
    ] {
        let mut glsl = String::new();
        let options = naga::back::glsl::Options {
            version: naga::back::glsl::Version::Embedded {
                version: 300,
                is_webgl: true,
            },
            ..Default::default()
        };
        let pipeline_options = naga::back::glsl::PipelineOptions {
            shader_stage: naga::ShaderStage::Vertex,
            entry_point: entry.to_string(),
            multiview: None,
        };
        let mut writer = naga::back::glsl::Writer::new(
            &mut glsl,
            &module,
            &info,
            &options,
            &pipeline_options,
            naga::proc::BoundsCheckPolicies::default(),
        )
        .unwrap_or_else(|e| panic!("GLSL writer для {entry}: {e:?}"));
        writer
            .write()
            .unwrap_or_else(|e| panic!("GLSL write для {entry}: {e:?}"));
        assert!(!glsl.is_empty(), "пустой GLSL для {entry}");
    }
}

#[test]
fn dynamic_garment_chains_anchor_to_wearer_sway_with_motion_and_reject_orphans() {
    let nodes = vec![
        Node {
            name: "armature",
            parent: None,
            at: [0.0, 0.0, 0.0],
        },
        Node {
            name: "chest",
            parent: Some(0),
            at: [0.0, 1.5, 0.0],
        },
        Node {
            name: "dyn_band_L_01",
            parent: Some(1),
            at: [0.05, -0.05, -0.10],
        },
        Node {
            name: "dyn_band_L_02",
            parent: Some(2),
            at: [0.0, -0.10, -0.02],
        },
    ];
    let ribbon_glb = skinned_glb(&nodes, &[], &["ribbon"], &[1, 2, 3], 0, [1.4, 1.7]);

    let orphan_nodes = vec![
        Node {
            name: "armature",
            parent: None,
            at: [0.0, 0.0, 0.0],
        },
        Node {
            name: "dyn_orphan_01",
            parent: Some(0),
            at: [0.0, 1.0, 0.0],
        },
    ];
    let orphan_glb = skinned_glb(&orphan_nodes, &[], &["orphan"], &[1], 0, [0.8, 1.2]);

    let mut bad = Setup::new();
    bad.models_json
        .push(("orphan".into(), r#"{"path":"models/orphan.glb"}"#.into()));
    bad.files.push(("orphan".into(), orphan_glb));
    bad.scene = actor(r#","outfit":"orphan""#);
    expect_error(&bad, &["dyn_orphan_01", "опорной кости"]);

    let mut setup = Setup::new();
    setup
        .models_json
        .push(("ribbon".into(), r#"{"path":"models/ribbon.glb"}"#.into()));
    setup.files.push(("ribbon".into(), ribbon_glb));
    setup.scene = actor(r#","outfit":"ribbon""#);
    let game = setup.game();
    let rig_skel = model(&game, "rig").skeleton.as_ref().expect("rig");
    let rib_skel = model(&game, "ribbon").skeleton.as_ref().expect("ribbon");

    let mut scratch = PoseScratch::default();
    rig_skel.pose(&engine::core::skeleton::Blend::REST, &mut scratch);
    let mut rest_mats = Vec::new();
    rig_skel.worn_skin_matrices(&scratch, rib_skel, &mut rest_mats);
    assert_eq!(rest_mats.len(), 3);
    for (j, mat) in rest_mats.iter().enumerate() {
        for (c, col) in mat.iter().enumerate() {
            for (r, &val) in col.iter().enumerate() {
                let want = if c == r { 1.0 } else { 0.0 };
                assert!(
                    (val - want).abs() < 1e-4,
                    "в позе покоя сустав {j} [{c}][{r}] должен быть единичным: {val}"
                );
            }
        }
    }

    let mut sway_mats = Vec::new();
    let sway = engine::core::skeleton::GarmentSway {
        time: 0.7,
        wind_local: [1.2, 0.4],
        speed: 1.0,
        seed: 0.0,
    };
    rig_skel.worn_skin_matrices_with_sway(&mut scratch, rib_skel, &sway, &mut sway_mats);
    assert_eq!(sway_mats.len(), 3);
    let head_diff: f32 = sway_mats[0]
        .iter()
        .flatten()
        .zip(rest_mats[0].iter().flatten())
        .map(|(a, b)| (a - b).abs())
        .fold(0.0, f32::max);
    assert!(head_diff < 1e-5, "опорная кость chest не должна сдвигаться");
    for link in [1usize, 2] {
        let diff: f32 = sway_mats[link]
            .iter()
            .flatten()
            .zip(rest_mats[link].iter().flatten())
            .map(|(a, b)| (a - b).abs())
            .fold(0.0, f32::max);
        assert!(diff > 1e-3, "звено dyn_{link} должно отклоняться ветром");
    }

    // Сильный ветер в противоположные стороны должен отклонять кончик в противоположные стороны по X.
    let mut wind_pos_mats = Vec::new();
    let mut wind_neg_mats = Vec::new();
    let wind_pos = engine::core::skeleton::GarmentSway {
        time: 0.0,
        wind_local: [3.0, 0.0],
        speed: 0.0,
        seed: 0.0,
    };
    let wind_neg = engine::core::skeleton::GarmentSway {
        time: 0.0,
        wind_local: [-3.0, 0.0],
        speed: 0.0,
        seed: 0.0,
    };
    rig_skel.worn_skin_matrices_with_sway(&mut scratch, rib_skel, &wind_pos, &mut wind_pos_mats);
    rig_skel.worn_skin_matrices_with_sway(&mut scratch, rib_skel, &wind_neg, &mut wind_neg_mats);
    let tip = [0.05_f32, 0.10, 1.35];
    let apply_x = |m: &engine::core::math3::Mat4| {
        m[0][0] * tip[0] + m[1][0] * tip[1] + m[2][0] * tip[2] + m[3][0]
    };
    let x_rest = apply_x(&rest_mats[2]);
    let x_pos = apply_x(&wind_pos_mats[2]);
    let x_neg = apply_x(&wind_neg_mats[2]);
    assert!(
        (x_pos - x_rest) * (x_neg - x_rest) < -1e-4,
        "противоположный ветер должен отклонять звено в разные стороны: rest={x_rest} pos={x_pos} neg={x_neg}"
    );
}
