//! Двумерная доска (`"kind": "board"`): разбор и проверки в `screens.json`, координаты, сетка,
//! сплошные и пунктирные связи, перетаскивание, зум колесом и командами `board_zoom`/`board_reset`,
//! обрезка и перекрытие оверлеями.

#[path = "ui_support/mod.rs"]
mod support;

use engine::core::interface::{self, Part, TooltipHover};
use engine::core::screens::{self, Board, ButtonCommand, Element};
use engine::data::error::GameError;
use engine::data::session::PlaySession;
use support::{Files, Ui, VIEWPORT};

const PROPS: &str = r#"{"properties":{
    "tree_node":"flag",
    "node_visible":"flag",
    "node_x":"number",
    "node_y":"number",
    "node_title":"text",
    "node_hp":"number",
    "clicked":"number",
    "tree_link":"flag",
    "link_visible":"flag",
    "from_x":"number",
    "from_y":"number",
    "to_x":"number",
    "to_y":"number",
    "link_dashed":"flag",
    "overlay_hits":"number",
    "world_clicks":"number"
}}"#;

const SCENE: &str = r#"{"objects":[
    {"name":"n1","tree_node":true,"node_visible":true,"node_x":0,"node_y":0,"node_title":"Корень","node_hp":50,"clicked":0},
    {"name":"n2","tree_node":true,"node_visible":true,"node_x":120,"node_y":0,"node_title":"Ветвь","node_hp":100,"clicked":0},
    {"name":"n_far","tree_node":true,"node_visible":true,"node_x":500,"node_y":0,"node_title":"Далёкий","node_hp":10,"clicked":0},
    {"name":"l_solid","tree_link":true,"link_visible":true,"from_x":0,"from_y":0,"to_x":120,"to_y":0},
    {"name":"l_dashed","tree_link":true,"link_visible":true,"from_x":0,"from_y":0,"to_x":0,"to_y":100,"link_dashed":true},
    {"name":"l_zero","tree_link":true,"link_visible":true,"from_x":10,"from_y":10,"to_x":10,"to_y":10},
    {"name":"l_missing","tree_link":true,"link_visible":true,"from_x":10,"from_y":10},
    {"name":"tracker","overlay_hits":0,"world_clicks":0,"position":[0,0],"size":[20,20],
     "on_click":[["world_clicks",1]]}
]}"#;

const CODE: &str = r#"
function pick_node(o)
    o.clicked = (o.clicked or 0) + 1
end
function hit_overlay()
    local t = find{has = {"overlay_hits"}}[1]
    t.overlay_hits = t.overlay_hits + 1
end
"#;

const BOARD_SCREENS: &str = r##"{"screens":[
    {
        "name":"main",
        "world_runs":true,
        "keys":{
            "Equal":["board_zoom","tree_board",1.25],
            "Digit0":["board_reset","tree_board"]
        },
        "elements":[
            {
                "kind":"panel",
                "anchor":"top_left",
                "offset":[100,100],
                "size":[400,300],
                "color":"#1a1410ff"
            },
            {
                "kind":"board",
                "name":"tree_board",
                "anchor":"top_left",
                "offset":[100,100],
                "size":[400,300],
                "zoom":[0.5,2.0],
                "default_zoom":1.0,
                "default_pan":[0,-20],
                "pan_bounds":[-200,-150,200,150],
                "grid":{
                    "step":100,
                    "color":"#9c7e5438",
                    "line_width":2
                },
                "links":{
                    "for":{"has":["tree_link","link_visible"]},
                    "from_x":"from_x",
                    "from_y":"from_y",
                    "to_x":"to_x",
                    "to_y":"to_y",
                    "width":8,
                    "outline_width":3,
                    "outline_color":"#2a190dff",
                    "color":"#c98b3eff",
                    "color_dashed":"#6b5037ff",
                    "dashed_flag":"link_dashed",
                    "dash":14,
                    "gap":10
                },
                "for":{"has":["tree_node","node_visible"]},
                "x":"node_x",
                "y":"node_y",
                "item":[
                    {"kind":"panel","offset":[-30,-20],"size":[60,40],"color":"#2d2219ff"},
                    {"kind":"button","offset":[-25,-15],"size":[50,30],"text":"{node_title}","font":"ui","font_size":14,"color":"#553311ff","on_click":["run","pick_node"]},
                    {"kind":"label","offset":[-25,18],"size":[50,16],"text":"{node_title}","font":"ui","font_size":12},
                    {"kind":"bar","offset":[-25,-24],"size":[50,4],"value":"node_hp","max":100,"color":"#44aa44ff"}
                ]
            },
            {
                "kind":"panel",
                "anchor":"top_left",
                "offset":[400,100],
                "size":[100,300],
                "color":"#222222ee"
            },
            {
                "kind":"button",
                "anchor":"top_left",
                "offset":[110,110],
                "size":[40,30],
                "text":"+",
                "font":"ui",
                "color":"#333333ff",
                "on_click":["board_zoom","tree_board",1.25]
            },
            {
                "kind":"button",
                "anchor":"top_left",
                "offset":[160,110],
                "size":[40,30],
                "text":"0",
                "font":"ui",
                "color":"#333333ff",
                "on_click":["board_reset","tree_board"]
            },
            {
                "kind":"button",
                "anchor":"top_left",
                "offset":[410,220],
                "size":[80,40],
                "text":"Карточка",
                "font":"ui",
                "color":"#444444ff",
                "on_click":["run","hit_overlay"]
            }
        ]
    }
]}"##;

fn load_board() -> Ui {
    Files::new(PROPS, SCENE, BOARD_SCREENS)
        .with_code(CODE)
        .load()
}

fn board_cfg(ui: &Ui) -> &Board {
    let Element::Board(board) = &ui.config.screens[0].elements[1] else {
        panic!("второй элемент — доска");
    };
    board
}

fn board_rect(ui: &Ui) -> [f32; 4] {
    let p = board_cfg(ui).placement;
    let [x, y] = p.top_left(VIEWPORT);
    [x, y, p.size[0], p.size[1]]
}

fn try_load_screens(screens: &str) -> Result<Vec<GameError>, Vec<GameError>> {
    Files::new(PROPS, SCENE, screens)
        .with_code(CODE)
        .try_load()
        .map(|(_, _, warnings)| warnings)
        .map_err(|failure| failure.errors)
}

fn close(a: f32, b: f32) -> bool {
    (a - b).abs() < 1e-3
}

// -------------------------------------------------------------------------------------------
// Проверка данных при загрузке
// -------------------------------------------------------------------------------------------

#[test]
fn valid_board_loads_with_zero_warnings() {
    let warnings = try_load_screens(BOARD_SCREENS).expect("валидная доска должна загрузиться");
    assert_eq!(warnings, Vec::<GameError>::new(), "{warnings:?}");
}

#[test]
fn invalid_board_zoom_and_default_zoom_and_pan_bounds_are_rejected() {
    let make = |extra: &str| {
        format!(
            r##"{{"screens":[{{"name":"main","world_runs":true,"elements":[
                {{"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
                  {extra}
                  "for":{{"has":["tree_node"]}},"x":"node_x","y":"node_y",
                  "item":[{{"kind":"panel","offset":[0,0],"size":[20,20],"color":"#ffffff"}}]}}
            ]}}]}}"##
        )
    };
    for (extra, needle) in [
        (r#""zoom":[0,1],"#, "zoom"),
        (r#""zoom":[-0.5,2],"#, "zoom"),
        (r#""zoom":[2.0,1.0],"#, "zoom"),
        (r#""zoom":[0.5,1.5],"default_zoom":2.0,"#, "default_zoom"),
        (r#""pan_bounds":[100,0,-100,50],"#, "pan_bounds"),
        (r#""pan_bounds":[0,100,50,-100],"#, "pan_bounds"),
        (r#""pan_bounds":[0,0,10],"#, "pan_bounds"),
        (r##""grid":{"step":0,"color":"#ffffff"},"##, "step"),
        (
            r##""grid":{"step":50,"color":"#ffffff","line_width":-1},"##,
            "line_width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":0,"color":"#ffffff"},"##,
            "width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":4,"color":"#ffffff","dashed_flag":"node_x"},"##,
            "dashed_flag",
        ),
    ] {
        let errs =
            try_load_screens(&make(extra)).expect_err(&format!("должно отклониться: {extra}"));
        assert!(
            errs.iter()
                .any(|e| e.message.contains(needle) || e.path.contains(needle)),
            "ожидалось упоминание {needle}, получено: {errs:?}"
        );
    }
}

#[test]
fn board_commands_validate_target_board_name_and_kind_and_factor() {
    let unknown = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"button","anchor":"top_left","offset":[0,0],"size":[50,30],"text":"+",
         "font":"ui","color":"#333333","on_click":["board_zoom","missing",1.2]}
    ]}]}"##;
    let errs = try_load_screens(unknown).expect_err("неизвестная доска");
    assert!(
        errs.iter().any(|e| e.message.contains("missing")),
        "{errs:?}"
    );

    let wrong_kind = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"panel","name":"not_a_board","anchor":"top_left","offset":[0,0],"size":[50,50],"color":"#111111"},
        {"kind":"button","anchor":"top_left","offset":[0,0],"size":[50,30],"text":"R",
         "font":"ui","color":"#333333","on_click":["board_reset","not_a_board"]}
    ]}]}"##;
    let errs = try_load_screens(wrong_kind).expect_err("панель вместо доски");
    assert!(
        errs.iter().any(|e| e.message.contains("не доска")),
        "{errs:?}"
    );

    let bad_factor = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]},
        {"kind":"button","anchor":"top_left","offset":[0,0],"size":[50,30],"text":"+",
         "font":"ui","color":"#333333","on_click":["board_zoom","b",-0.5]}
    ]}]}"##;
    let errs = try_load_screens(bad_factor).expect_err("отрицательный множитель");
    assert!(
        errs.iter().any(|e| e.message.contains("board_zoom")),
        "{errs:?}"
    );

    let duplicate_name = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"panel","name":"same","anchor":"top_left","offset":[0,0],"size":[50,50],"color":"#111111"},
        {"kind":"board","name":"same","anchor":"top_left","offset":[0,0],"size":[400,300],
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]}
    ]}]}"##;
    let errs = try_load_screens(duplicate_name).expect_err("дубль имени на экране");
    assert!(errs.iter().any(|e| e.message.contains("same")), "{errs:?}");
}

#[test]
fn nested_board_inside_list_or_board_is_rejected() {
    let in_list = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"list","anchor":"top_left","offset":[0,0],"size":[300,200],
         "for":{"has":["tree_node"]},"row_height":50,"row":[
            {"kind":"board","anchor":"top_left","offset":[0,0],"size":[100,40],
             "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]}
         ]}
    ]}]}"##;
    let errs = try_load_screens(in_list).expect_err("board в list.row");
    assert!(errs.iter().any(|e| e.message.contains("board")), "{errs:?}");

    let in_board = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"board","anchor":"top_left","offset":[0,0],"size":[300,200],
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[
            {"kind":"board","anchor":"top_left","offset":[0,0],"size":[100,40],
             "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]}
         ]}
    ]}]}"##;
    let errs = try_load_screens(in_board).expect_err("board в board.item");
    assert!(errs.iter().any(|e| e.message.contains("board")), "{errs:?}");
}

// -------------------------------------------------------------------------------------------
// Координаты, сетка, связи и масштаб узлов
// -------------------------------------------------------------------------------------------

#[test]
fn board_coordinate_transforms_and_grid_and_links_and_nodes_layout_accurately() {
    let mut ui = load_board();
    let brect = board_rect(&ui);
    assert_eq!(brect, [100.0, 100.0, 400.0, 300.0]);
    let view = ui.state.board_view(0, 1, board_cfg(&ui));
    assert_eq!(view.pan, [0.0, -20.0]);
    assert_eq!(view.zoom, 1.0);

    // board_to_screen <-> screen_to_board round-trip at non-trivial pan/zoom.
    let zoomed_view = screens::BoardView {
        pan: [35.0, -60.0],
        zoom: 1.4,
    };
    let pt = [123.5, -42.25];
    let screen_pt = interface::board_to_screen(pt, brect, zoomed_view);
    let back = interface::screen_to_board(screen_pt, brect, zoomed_view);
    assert!(close(back[0], pt[0]) && close(back[1], pt[1]), "{back:?}");

    // At default_pan = [0, -20], zoom = 1.0, center = [300, 250]:
    // node n1 at (0, 0) maps to screen [300, 250 + (0 - (-20))*1] = [300, 270].
    let parts = interface::layout(
        &ui.config.screens[0],
        0,
        &ui.game.world,
        &ui.state,
        VIEWPORT,
    );

    // Check draw order: background panel -> board lines (grid then links) -> board node items -> overlay elements.
    let mut seen_link = false;
    let mut seen_node = false;
    let mut grid_lines = Vec::new();
    let mut solid_outline = None;
    let mut solid_inner = None;
    let mut dashed_segments = Vec::new();
    let mut node_items = Vec::new();
    for part in &parts {
        match *part {
            Part::BoardLine {
                rect,
                angle,
                color,
                clip,
            } => {
                assert_eq!(clip, brect);
                assert!(!seen_node, "линии доски должны идти до узлов");
                // Grid color has alpha ~ 0x38/255 (~0.2196); link colors are opaque (alpha == 1.0).
                if color[3] < 0.5 {
                    assert!(!seen_link, "сетка должна идти до связей");
                    assert_eq!(angle, 0.0);
                    grid_lines.push(rect);
                } else {
                    seen_link = true;
                    if close(angle, 0.0) && close(rect[3], 14.0) {
                        // width 8 + 2 * outline 3 = 14
                        solid_outline = Some((rect, color));
                    } else if close(angle, 0.0) && close(rect[3], 8.0) {
                        solid_inner = Some((rect, color));
                    } else if close(angle, 90.0) {
                        dashed_segments.push((rect, color));
                    }
                }
            }
            Part::Element(placed) if placed.key.element == 1 => {
                seen_node = true;
                assert_eq!(placed.clip, Some(brect));
                assert_eq!(placed.scale, 1.0);
                node_items.push(placed);
            }
            _ => {}
        }
    }

    assert!(!grid_lines.is_empty(), "сетка должна дать линии");
    assert!(
        solid_outline.is_some() && solid_inner.is_some(),
        "сплошная связь должна иметь обводку (14) и сердцевину (8)"
    );
    let (outline_rect, _) = solid_outline.unwrap();
    let (inner_rect, _) = solid_inner.unwrap();
    assert!(close(outline_rect[2], 120.0) && close(inner_rect[2], 120.0));

    // Dashed link from (0,0) to (0,100) with dash=14, gap=10 -> step=24 -> 5 segments: 14, 14, 14, 14, 4.
    assert_eq!(dashed_segments.len(), 5, "{dashed_segments:?}");
    assert!(close(dashed_segments[0].0[2], 14.0));
    assert!(close(dashed_segments[4].0[2], 4.0));
    assert!(close(dashed_segments[0].0[3], 8.0 * 0.65));

    // Check n1 button rect at zoom = 1.0: sx=300, sy=270, offset=[-25,-15], size=[50,30] -> [275,255,50,30].
    let n1 = ui.id_of("n1");
    let n1_btn = node_items
        .iter()
        .find(|p| p.object == Some(n1) && p.key.inner == 1)
        .expect("кнопка n1");
    assert_eq!(n1_btn.rect, [275.0, 255.0, 50.0, 30.0]);

    // Zoom in via board_zoom command (factor 1.25) -> check scaled node rect and scale field.
    ui.key("Equal");
    let view_z = ui.state.board_view(0, 1, board_cfg(&ui));
    assert!(close(view_z.zoom, 1.25));
    assert_eq!(view_z.pan, [0.0, -20.0], "board_zoom сохраняет центр pan");
    let parts_z = interface::layout(
        &ui.config.screens[0],
        0,
        &ui.game.world,
        &ui.state,
        VIEWPORT,
    );
    let n1_btn_z = parts_z
        .iter()
        .find_map(|p| match p {
            Part::Element(placed)
                if placed.key.element == 1
                    && placed.object == Some(n1)
                    && placed.key.inner == 1 =>
            {
                Some(*placed)
            }
            _ => None,
        })
        .expect("кнопка n1 после зума");
    assert!(close(n1_btn_z.scale, 1.25));
    // sx = 300, sy = 250 + 20 * 1.25 = 275; offset * 1.25 = [-31.25, -18.75], size * 1.25 = [62.5, 37.5]
    assert!(close(n1_btn_z.rect[0], 300.0 - 31.25));
    assert!(close(n1_btn_z.rect[1], 275.0 - 18.75));
    assert!(close(n1_btn_z.rect[2], 62.5));
    assert!(close(n1_btn_z.rect[3], 37.5));
}

// -------------------------------------------------------------------------------------------
// Перетаскивание (pan), порог 6px, зажатие на кнопке узла, ограничения pan_bounds
// -------------------------------------------------------------------------------------------

#[test]
fn pan_drag_over_threshold_moves_pan_and_suppresses_node_click_while_small_jitter_still_clicks() {
    let mut ui = load_board();
    let n1 = ui.id_of("n1");
    // n1 button is at [275, 255, 50, 30] -> center [300, 270].

    // 1. Small jitter (< 6px): press at [300, 270], move 3px to [303, 270], release -> click fires, pan unchanged!
    ui.press(300.0, 270.0);
    ui.move_to(303.0, 270.0);
    ui.release();
    assert_eq!(
        ui.number(n1, "clicked"),
        Some(1.0),
        "дрожание < 6px не должно отменять щелчок по узлу"
    );
    assert_eq!(ui.state.board_view(0, 1, board_cfg(&ui)).pan, [0.0, -20.0]);

    // 2. Drag >= 6px starting ON node button: pans board and suppresses click!
    ui.press(300.0, 270.0);
    ui.move_to(304.0, 270.0); // 4px < 6px -> not yet moved
    assert_eq!(ui.state.board_view(0, 1, board_cfg(&ui)).pan, [0.0, -20.0]);
    ui.move_to(320.0, 290.0); // total delta = (+20, +20) -> pan shifts by (-20, -20)
    ui.release();
    assert_eq!(
        ui.number(n1, "clicked"),
        Some(1.0),
        "перетаскивание >= 6px обязано отменять щелчок по кнопке узла"
    );
    let view = ui.state.board_view(0, 1, board_cfg(&ui));
    assert!(
        close(view.pan[0], -20.0) && close(view.pan[1], -40.0),
        "{view:?}"
    );

    // 3. Panning clamps cleanly to pan_bounds [-200, -150, 200, 150].
    ui.press(200.0, 200.0);
    ui.move_to(700.0, 700.0); // huge positive drag -> tries to pan to negative beyond min bounds
    ui.release();
    let clamped_min = ui.state.board_view(0, 1, board_cfg(&ui));
    assert_eq!(clamped_min.pan, [-200.0, -150.0]);

    ui.press(350.0, 350.0);
    ui.move_to(-500.0, -500.0); // huge negative drag -> clamps to max bounds
    ui.release();
    let clamped_max = ui.state.board_view(0, 1, board_cfg(&ui));
    assert_eq!(clamped_max.pan, [200.0, 150.0]);
}

#[test]
fn empty_board_click_does_not_leak_to_world_and_over_interface_is_true() {
    let mut ui = load_board();
    let tracker = ui.id_of("tracker");
    // Empty area inside board [100..500, 100..400], away from nodes & overlays: [220, 180].
    assert!(screens::over_interface(
        &ui.config,
        &ui.state,
        &ui.game.world,
        VIEWPORT,
        [220.0, 180.0],
    ));
    assert!(!screens::over_interface(
        &ui.config,
        &ui.state,
        &ui.game.world,
        VIEWPORT,
        [20.0, 20.0],
    ));

    ui.click(220.0, 180.0);
    ui.tick(1.0 / 60.0);
    assert_eq!(
        ui.number(tracker, "world_clicks"),
        Some(0.0),
        "щелчок по пустому месту доски не должен уходить в мир"
    );
}

// -------------------------------------------------------------------------------------------
// Колесо (зум вокруг курсора), команды board_zoom/board_reset и сброс при new_game/quit
// -------------------------------------------------------------------------------------------

#[test]
fn wheel_zoom_anchors_cursor_and_commands_and_lifecycle_reset_board_view() {
    let mut ui = load_board();
    let brect = board_rect(&ui);
    let cursor = [240.0, 190.0]; // inside board, not covered by any overlay

    let before = ui.state.board_view(0, 1, board_cfg(&ui));
    let board_under_cursor_before = interface::screen_to_board(cursor, brect, before);

    assert!(ui.wheel(cursor[0], cursor[1], -100.0));
    let after = ui.state.board_view(0, 1, board_cfg(&ui));
    assert!(
        close(after.zoom, 1.15),
        "один щелчок вверх = *1.15, got {}",
        after.zoom
    );
    let screen_of_same_board_pt =
        interface::board_to_screen(board_under_cursor_before, brect, after);
    assert!(
        close(screen_of_same_board_pt[0], cursor[0])
            && close(screen_of_same_board_pt[1], cursor[1]),
        "точка доски под курсором должна остаться под курсором: {screen_of_same_board_pt:?} != {cursor:?}"
    );

    // Zoom way out -> clamped to min_zoom (0.5).
    for _ in 0..30 {
        assert!(ui.wheel(cursor[0], cursor[1], 100.0));
    }
    assert!(close(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 0.5));

    // Overlay "+" button at [110, 110, 40, 30] zooms center by *1.25.
    let pan_before_btn = ui.state.board_view(0, 1, board_cfg(&ui)).pan;
    ui.click(125.0, 125.0);
    let after_btn = ui.state.board_view(0, 1, board_cfg(&ui));
    assert!(close(after_btn.zoom, 0.5 * 1.25));
    assert_eq!(after_btn.pan, pan_before_btn);

    // Overlay "0" button at [160, 110, 40, 30] resets to (default_pan, default_zoom).
    ui.click(175.0, 125.0);
    let reset = ui.state.board_view(0, 1, board_cfg(&ui));
    assert_eq!(reset.pan, [0.0, -20.0]);
    assert_eq!(reset.zoom, 1.0);

    // Pan & zoom again, then NewGame and Quit must reset the board view.
    ui.wheel(cursor[0], cursor[1], -200.0);
    assert!(ui.state.board_view(0, 1, board_cfg(&ui)).zoom > 1.2);
    screens::apply_command(
        ButtonCommand::NewGame(0, None),
        &mut ui.game,
        &ui.config,
        &mut ui.state,
    );
    assert_eq!(
        ui.state.board_view(0, 1, board_cfg(&ui)),
        screens::BoardView {
            pan: [0.0, -20.0],
            zoom: 1.0,
        }
    );

    ui.key("Equal");
    assert!(ui.state.board_view(0, 1, board_cfg(&ui)).zoom > 1.2);
    screens::apply_command(ButtonCommand::Quit, &mut ui.game, &ui.config, &mut ui.state);
    assert_eq!(
        ui.state.board_view(0, 1, board_cfg(&ui)),
        screens::BoardView {
            pan: [0.0, -20.0],
            zoom: 1.0,
        }
    );
}

// -------------------------------------------------------------------------------------------
// Обрезка (clip) и приоритет оверлеев над доской
// -------------------------------------------------------------------------------------------

#[test]
fn clipped_nodes_are_unclickable_and_overlays_above_board_win_clicks_pan_and_wheel() {
    let mut ui = load_board();
    let n2 = ui.id_of("n2");
    let n_far = ui.id_of("n_far");
    let tracker = ui.id_of("tracker");

    // 1. n_far is at board x=500 -> screen x = 300 + 500 = 800, well outside board_rect [100..500].
    //    Clicking where its unclipped rect would be MUST NOT trigger it!
    ui.click(800.0, 270.0);
    assert_eq!(
        ui.number(n_far, "clicked"),
        Some(0.0),
        "узел за пределами clip доски не должен нажиматься"
    );

    // 2. n2 is at board (120, 0) -> screen [420, 270], button rect [395..445, 255..285].
    //    Right-side overlay panel covers x=[400..500, 100..400], and overlay button covers [410..490, 220..260].
    //    - At [420, 257] (inside BOTH overlay button AND n2 button): overlay button MUST win!
    ui.click(420.0, 257.0);
    assert_eq!(ui.number(tracker, "overlay_hits"), Some(1.0));
    assert_eq!(
        ui.number(n2, "clicked"),
        Some(0.0),
        "кнопка-оверлей поверх доски обязана перехватить щелчок у узла под ней"
    );

    //    - At [420, 275] (inside overlay panel [400..500] AND n2 button, outside overlay button):
    //      overlay panel MUST block click on n2 AND block dragging the board AND block wheel zoom!
    ui.click(420.0, 275.0);
    assert_eq!(
        ui.number(n2, "clicked"),
        Some(0.0),
        "панель-оверлей поверх доски не должна пропускать щелчок к узлу под ней"
    );
    ui.press(420.0, 275.0);
    ui.move_to(460.0, 275.0);
    ui.release();
    assert_eq!(
        ui.state.board_view(0, 1, board_cfg(&ui)).pan,
        [0.0, -20.0],
        "панель-оверлей поверх доски не должна давать таскать доску под ней"
    );
    assert!(
        !ui.wheel(420.0, 275.0, -100.0),
        "колесо над панелью-оверлеем не должно зумить доску под ней"
    );
    assert!(
        !ui.wheel(125.0, 125.0, -100.0),
        "колесо над кнопкой-оверлеем не должно зумить доску под ней"
    );
    assert_eq!(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 1.0);

    //    - At [397, 270] (inside n2 button [395..445], JUST LEFT of overlay panel x=400):
    //      n2 IS exposed here and MUST fire its click!
    ui.click(397.0, 270.0);
    assert_eq!(
        ui.number(n2, "clicked"),
        Some(1.0),
        "открытый край кнопки узла рядом с оверлеем должен нажиматься"
    );
}

#[test]
fn board_commands_record_and_replay_in_play_session() {
    let mut ui = load_board();
    let mut session = PlaySession::begin_live(&mut ui.game, &ui.config, &mut ui.state);
    ui.queue.push_key_down("Equal");
    ui.queue.push_key_up("Equal");
    session.tick_live(
        &mut ui.queue,
        &mut ui.mouse,
        &mut ui.runner,
        &mut ui.game,
        &ui.config,
        &mut ui.state,
        VIEWPORT,
        1.0 / 60.0,
        &[],
    );
    assert!(close(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 1.25));
    session.end(&mut ui.game);
    let text = session.recording_text(&ui.game);
    assert!(
        text.contains(r#"["board_zoom","tree_board",1.25]"#),
        "{text}"
    );

    let mut replay =
        PlaySession::begin_replay(&text, &mut ui.game, &ui.config, &mut ui.state).expect("повтор");
    replay.step_once(
        &mut ui.queue,
        &mut ui.mouse,
        &mut ui.game,
        &ui.config,
        &mut ui.state,
        VIEWPORT,
        &[],
    );
    assert!(close(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 1.25));
}

// -------------------------------------------------------------------------------------------
// Регрессионные проверки: сужение f64 -> f32, предельные координаты/пунктир/колесо,
// запрет drag внутри board.item и перекрытие hover_place/tooltip открытой доской
// -------------------------------------------------------------------------------------------

#[test]
fn narrowed_f32_overflow_and_underflow_are_rejected_at_load() {
    let make = |extra: &str| {
        format!(
            r##"{{"screens":[{{"name":"main","world_runs":true,"elements":[
                {{"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
                  {extra}
                  "for":{{"has":["tree_node"]}},"x":"node_x","y":"node_y",
                  "item":[{{"kind":"panel","offset":[0,0],"size":[20,20],"color":"#ffffff"}}]}}
            ]}}]}}"##
        )
    };
    for (extra, needle) in [
        (r#""zoom":[1e-50,2.0],"#, "zoom"),
        (r#""zoom":[0.5,1e40],"#, "zoom"),
        (r#""default_pan":[1e40,0],"#, "default_pan"),
        (r#""default_pan":[0,-1e40],"#, "default_pan"),
        (r#""pan_bounds":[-1e40,0,100,100],"#, "pan_bounds"),
        (r#""pan_bounds":[0,0,100,1e40],"#, "pan_bounds"),
        (r##""grid":{"step":1e-50,"color":"#ffffff"},"##, "step"),
        (r##""grid":{"step":1e40,"color":"#ffffff"},"##, "step"),
        (
            r##""grid":{"step":50,"color":"#ffffff","line_width":1e-50},"##,
            "line_width",
        ),
        (
            r##""grid":{"step":50,"color":"#ffffff","line_width":1e40},"##,
            "line_width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":1e-50,"color":"#ffffff"},"##,
            "width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":1e40,"color":"#ffffff"},"##,
            "width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":4,"outline_width":1e40,"color":"#ffffff"},"##,
            "outline_width",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":4,"color":"#ffffff","dash":1e-50},"##,
            "dash",
        ),
        (
            r##""links":{"for":{"has":["tree_link"]},"from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y","width":4,"color":"#ffffff","gap":1e40},"##,
            "gap",
        ),
    ] {
        let errs = try_load_screens(&make(extra))
            .expect_err(&format!("должно отклониться при сужении к f32: {extra}"));
        assert!(
            errs.iter()
                .any(|e| e.message.contains(needle) || e.path.contains(needle)),
            "ожидалось упоминание {needle}, получено: {errs:?}"
        );
    }

    for factor in ["1e-50", "1e40"] {
        let screens = format!(
            r##"{{"screens":[{{"name":"main","world_runs":true,"elements":[
                {{"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
                  "for":{{"has":["tree_node"]}},"x":"node_x","y":"node_y","item":[]}},
                {{"kind":"button","anchor":"top_left","offset":[0,0],"size":[50,30],"text":"+",
                  "font":"ui","color":"#333333","on_click":["board_zoom","b",{factor}]}}
            ]}}]}}"##
        );
        let errs = try_load_screens(&screens)
            .expect_err(&format!("множитель {factor} должен отклониться"));
        assert!(
            errs.iter().any(|e| e.message.contains("board_zoom")),
            "{errs:?}"
        );
    }
}

#[test]
fn button_drag_inside_board_item_is_rejected() {
    let screens = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"panel","name":"drop_zone","anchor":"top_left","offset":[0,0],"size":[80,80],"color":"#222222"},
        {"kind":"board","name":"b","anchor":"top_left","offset":[100,100],"size":[400,300],
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y",
         "item":[
            {"kind":"button","offset":[-20,-15],"size":[40,30],"text":"{node_title}","font":"ui",
             "color":"#553311","on_click":["run","pick_node"],
             "drag":{"image":"icon","size":[20,20],"targets":{"drop_zone":"pick_node"}}}
         ]}
    ]}]}"##;
    let errs = try_load_screens(screens).expect_err("drag на кнопке внутри board.item запрещён");
    assert!(
        errs.iter()
            .any(|e| e.message.contains("board.item") && e.message.contains("drag")),
        "{errs:?}"
    );
}

#[test]
fn extreme_dashed_links_and_grid_coords_are_bounded_and_never_overflow() {
    let huge_scene = r#"{"objects":[
        {"name":"l_huge","tree_link":true,"link_visible":true,"from_x":0,"from_y":0,"to_x":10000000,"to_y":0,"link_dashed":true}
    ]}"#;
    let screens = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
         "zoom":[0.001,2.0],"default_zoom":1.0,"default_pan":[0,0],
         "grid":{"step":10,"color":"#ffffff40"},
         "links":{
            "for":{"has":["tree_link","link_visible"]},
            "from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y",
            "width":4,"color":"#ffffff","dashed_flag":"link_dashed","dash":10,"gap":10
         },
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]}
    ]}]}"##;
    let ui = Files::new(PROPS, huge_scene, screens)
        .with_code(CODE)
        .load();
    let parts = interface::layout(
        &ui.config.screens[0],
        0,
        &ui.game.world,
        &ui.state,
        VIEWPORT,
    );
    let dashed_count = parts
        .iter()
        .filter(|part| matches!(part, Part::BoardLine { color, .. } if color[3] > 0.5))
        .count();
    assert_eq!(
        dashed_count, 2000,
        "пунктирная связь должна ограничиваться 2000 отрезками"
    );

    // Extreme pan + huge step ratio must not overflow i64 in layout_board_grid,
    // and sub-threshold dash step must terminate immediately.
    let extreme_screens = r##"{"screens":[{"name":"main","world_runs":true,"elements":[
        {"kind":"board","name":"b","anchor":"top_left","offset":[0,0],"size":[400,300],
         "zoom":[1e-5,1.0],"default_zoom":1e-5,"default_pan":[1e30,-1e30],
         "grid":{"step":1e-3,"color":"#ffffff40"},
         "links":{
            "for":{"has":["tree_link","link_visible"]},
            "from_x":"from_x","from_y":"from_y","to_x":"to_x","to_y":"to_y",
            "width":4,"color":"#ffffff","dashed_flag":"link_dashed","dash":1e-3,"gap":1e-3
         },
         "for":{"has":["tree_node"]},"x":"node_x","y":"node_y","item":[]}
    ]}]}"##;
    let ui_extreme = Files::new(PROPS, huge_scene, extreme_screens)
        .with_code(CODE)
        .load();
    let extreme_parts = interface::layout(
        &ui_extreme.config.screens[0],
        0,
        &ui_extreme.game.world,
        &ui_extreme.state,
        VIEWPORT,
    );
    let extreme_dashed = extreme_parts
        .iter()
        .filter(|part| matches!(part, Part::BoardLine { color, .. } if color[3] > 0.5))
        .count();
    assert_eq!(extreme_dashed, 0);
}

#[test]
fn extreme_wheel_delta_clamps_zoom_cleanly_to_bounds() {
    let mut ui = load_board();
    assert!(ui.wheel(240.0, 190.0, -1e9));
    assert!(
        close(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 2.0),
        "большой отрицательный delta_y должен прижаться к max_zoom"
    );
    assert!(ui.wheel(240.0, 190.0, 1e9));
    assert!(
        close(ui.state.board_view(0, 1, board_cfg(&ui)).zoom, 0.5),
        "большой положительный delta_y должен прижаться к min_zoom"
    );
}

#[test]
fn exposed_board_blocks_hover_place_and_tooltips_behind_it_and_overlay_blocks_node_tooltip() {
    let screens = r##"{
        "tooltip":{"color":"#202020ee","font":"ui","font_size":14,"text_color":"#ffffff","padding":[8,4],"gap":6,"delay":0.4},
        "screens":[{
            "name":"main",
            "world_runs":true,
            "elements":[
                {"kind":"panel","name":"behind_panel","anchor":"top_left","offset":[0,0],"size":[600,500],
                 "color":"#111111","tooltip":"За доской"},
                {"kind":"button","name":"behind_btn","anchor":"top_left","offset":[120,120],"size":[120,80],
                 "text":"Фон","font":"ui","color":"#222222","tooltip":"Кнопка за доской",
                 "on_click":["run","hit_overlay"]},
                {"kind":"board","name":"tree_board","anchor":"top_left","offset":[100,100],"size":[400,300],
                 "default_zoom":1.0,"default_pan":[0,0],
                 "for":{"has":["tree_node","node_visible"]},"x":"node_x","y":"node_y",
                 "item":[
                    {"kind":"button","offset":[-25,-15],"size":[50,30],"text":"{node_title}","font":"ui",
                     "color":"#553311","tooltip":"Узел {node_title}","on_click":["run","pick_node"]}
                 ]},
                {"kind":"panel","name":"overlay_card","anchor":"top_left","offset":[400,100],"size":[100,300],
                 "color":"#333333ee"},
                {"kind":"label","anchor":"top_left","offset":[275,235],"size":[50,30],
                 "text":"Метка","font":"ui"}
            ]
        }]
    }"##;
    let mut ui = Files::new(PROPS, SCENE, screens).with_code(CODE).load();
    let style = ui.config.tooltip.expect("стиль подсказки");
    let parts = interface::layout(
        &ui.config.screens[0],
        0,
        &ui.game.world,
        &ui.state,
        VIEWPORT,
    );

    let show_tooltip_at = |ui: &Ui, point: [f32; 2]| {
        let mut hover = TooltipHover::default();
        let _ = hover.show(
            &parts,
            0,
            Some(point),
            &ui.mouse,
            0.0,
            &style,
            &ui.game.world,
            &ui.game.properties,
        );
        hover.show(
            &parts,
            0,
            Some(point),
            &ui.mouse,
            1.0,
            &style,
            &ui.game.world,
            &ui.game.properties,
        )
    };

    // 1. Empty space inside exposed board ([150, 150]), directly above behind_btn and behind_panel:
    //    must NOT capture hover_place or tooltips of elements behind the board.
    assert_eq!(screens::hover_place(&parts, Some([150.0, 150.0])), None);
    assert_eq!(show_tooltip_at(&ui, [150.0, 150.0]), None);

    // 2. Outside board ([50, 50]), over behind_panel: hover_place and tooltip work normally.
    assert_eq!(screens::hover_place(&parts, Some([50.0, 50.0])), Some(0));
    assert_eq!(
        show_tooltip_at(&ui, [50.0, 50.0]).map(|t| t.text),
        Some("За доской".to_string())
    );

    // 3. Inside board over node n1 ([300, 250]), underneath transparent overlay label:
    //    node tooltip still shows.
    assert_eq!(
        show_tooltip_at(&ui, [300.0, 250.0]).map(|t| t.text),
        Some("Узел Корень".to_string())
    );

    // 4. Over opaque overlay_card ([420, 250]) covering node n2:
    //    hover_place hits overlay_card (index 3) and tooltip does NOT leak from n2 or behind_panel.
    assert_eq!(screens::hover_place(&parts, Some([420.0, 250.0])), Some(3));
    assert_eq!(show_tooltip_at(&ui, [420.0, 250.0]), None);

    // 5. mouse.hover also ignores behind_btn when moving over empty board space.
    ui.move_to(150.0, 150.0);
    assert_eq!(ui.mouse.hover, None);
}
