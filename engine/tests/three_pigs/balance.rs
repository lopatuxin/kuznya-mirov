use super::{Game, StepInput, load_scenario, prop, property, read_text};
use serde::Serialize;
use std::{env, sync::Mutex, thread};

const PLAY: [&str; 6] = ["early", "pair", "normal", "patient", "learning", "idle"];
const PATHS: [&str; 6] = ["sling", "boil", "walls", "traps", "income", "mixed"];

fn order(path: &str, level: u32) -> Vec<u32> {
    let mut plan = vec![1];
    if level >= 2 {
        plan.extend(match path {
            "walls" | "traps" => [2, 3, 4, 5, 5, 9, 10],
            "boil" | "income" => [19, 20, 21, 22, 23, 23, 10],
            _ => [25, 26, 28, 29, 33, 34, 35],
        });
    }
    plan.extend_from_slice(match path {
        "sling" => &[25, 26, 25, 27, 26, 25, 28][..],
        "boil" => &[19, 20, 21, 19, 20, 21],
        "walls" => &[2, 3, 2, 3, 2],
        "traps" => &[2, 9, 10, 9, 10],
        "income" => &[30, 31, 30, 31, 30],
        "mixed" => &[25, 2, 19, 26, 20, 3],
        _ => panic!("unknown path {path}"),
    });
    plan.extend([
        25, 2, 19, 26, 20, 3, 25, 21, 27, 2, 9, 10, 26, 3, 19, 25, 27, 20, 21, 26, 2, 3, 19, 20, 9,
        10, 28, 28, 9, 10,
    ]);
    if level >= 2 {
        plan.extend([33, 35, 34, 33, 5, 30, 30, 31, 32]);
    }
    plan
}

struct Battle {
    game: Game,
    hut: u32,
    pot: u32,
    ui: u32,
    wolf: property::PropertyId,
    boss: property::PropertyId,
    state: property::PropertyId,
    ready: property::PropertyId,
    over: property::PropertyId,
    wave: property::PropertyId,
}

#[derive(Default, Serialize)]
struct Run {
    level: u32,
    reached: u32,
    won: bool,
    kills: u32,
    earned: u32,
    coins: u32,
    buys: Vec<u32>,
    casts: u32,
    ticks: u32,
    wave_end: Vec<u32>,
}

impl Battle {
    fn new(seed: u64, code: &str) -> Self {
        let (mut game, _, warnings, ..) = load_scenario(Some(seed), code);
        assert!(warnings.is_empty(), "{warnings:?}");
        game.new_game();
        game.run_screen_function("on_enter_game", None, "balance");
        assert!(game.code_error().is_none(), "{:?}", game.code_error());
        let id = |name| {
            let p = prop(&game, name);
            game.world.ids().find(|&i| game.world.flag(i, p)).unwrap()
        };
        Self {
            hut: id("hut"),
            pot: id("cauldron"),
            ui: id("tree_ui"),
            wolf: prop(&game, "wolf"),
            boss: prop(&game, "wolf_boss"),
            state: prop(&game, "boss_state"),
            ready: prop(&game, "cauldron_ready"),
            over: prop(&game, "run_over"),
            wave: prop(&game, "wave"),
            game,
        }
    }

    fn call(&mut self, name: &str) {
        self.game.run_screen_function(name, None, "balance");
        assert!(
            self.game.code_error().is_none(),
            "{name}: {:?}",
            self.game.code_error()
        );
    }

    fn value(&self, name: &str) -> u32 {
        self.game
            .world
            .number_like(self.hut, prop(&self.game, name))
            .unwrap()
            .round() as u32
    }

    fn shop(&mut self, path: &str) -> Vec<u32> {
        self.call("on_enter_upgrades");
        let node = prop(&self.game, "node_id");
        let level = prop(&self.game, "node_level");
        let visible = prop(&self.game, "node_visible");
        let selected = prop(&self.game, "sel_index");
        let mut planned = [0; 36];
        let mut purchases = Vec::new();
        for n in order(path, self.value("level")) {
            planned[n as usize] += 1;
            let world = &self.game.world;
            let id = world
                .ids()
                .find(|&i| world.number_like(i, node) == Some(n as f64))
                .unwrap();
            if !world.flag(id, visible)
                || world.number_like(id, level).unwrap() as usize >= planned[n as usize]
            {
                continue;
            }
            let before = self.value("coins");
            self.game.world.set_number(self.ui, selected, n as f64);
            self.call("buy_selected_upgrade");
            if self.value("coins") < before {
                purchases.push(n);
            }
        }
        purchases
    }

    fn target(&self, threshold: usize, splash: u32) -> bool {
        let mut count = 0;
        let w = &self.game.world;
        let range = splash as f64;
        for i in w.ids().filter(|&i| w.flag(i, self.wolf)) {
            let [x, y] = w.vec2(i, property::POSITION).unwrap();
            if x > 18.2 + 1.2 * range || y < 6.8 - 0.5 * range || y > 11.4 + 0.6 * range {
                continue;
            }
            if w.flag(i, self.boss) && matches!(w.text(i, self.state), Some("inhale" | "blow")) {
                return true;
            }
            count += 1;
        }
        count >= threshold
    }

    fn play(&mut self, threshold: usize, delay: u32, splash: u32) -> Run {
        let mut run = Run {
            level: self.value("level"),
            reached: 1,
            ..Run::default()
        };
        let mut press = None;
        let before = self.value("coins");
        for tick in 1..=18000 {
            if threshold > 0 && self.game.world.flag(self.pot, self.ready) {
                if press.is_none() && self.target(threshold, splash) {
                    press = Some(tick + delay);
                }
                if press == Some(tick) {
                    self.call("use_cauldron");
                    run.casts += 1;
                    press = None;
                }
            }
            self.game.step(StepInput::empty());
            assert!(
                self.game.code_error().is_none(),
                "{:?}",
                self.game.code_error()
            );
            let wave = self.game.world.number_like(self.hut, self.wave).unwrap() as u32;
            if wave > run.reached {
                run.wave_end.push(tick);
                run.reached = wave;
            }
            if self.game.world.flag(self.hut, self.over) {
                run.won = self.game.world.flag(self.hut, prop(&self.game, "run_won"));
                run.ticks = tick;
                run.kills = self.value("run_wolves");
                run.earned = self.value("run_coins");
                assert_eq!(before + run.earned, self.value("coins"));
                return run;
            }
        }
        panic!("бой не завершился за 300 секунд");
    }
}

fn campaign(seed: u64, play: &str, path: &str, limit: u32, goal: u32, code: &str) -> Vec<Run> {
    let mut battle = Battle::new(seed, code);
    let mut results = Vec::new();
    let mut splash = 0;
    for attempt in 1..=limit {
        let (threshold, delay) = match play {
            "idle" => (0, 0),
            "early" => (1, 12),
            "pair" => (2, 18),
            "normal" => (3, 24),
            "patient" => (4, 12),
            "learning" => (
                attempt.min(3) as usize,
                if attempt % 4 == 0 { 42 } else { 24 },
            ),
            _ => panic!("unknown play {play}"),
        };
        let mut run = battle.play(threshold, delay, splash);
        let passed = run.level * 10 + run.reached + u32::from(run.won) > goal;
        run.buys = battle.shop(path);
        splash += run.buys.iter().filter(|&&n| n == 21).count() as u32;
        run.coins = battle.value("coins");
        results.push(run);
        if passed {
            break;
        }
        battle.call("on_enter_game");
    }
    results
}

fn setting(name: &str, default: u32) -> u32 {
    env::var(name).map_or(default, |s| s.parse().unwrap())
}

fn selected(name: &str, choices: &[&'static str]) -> Vec<&'static str> {
    let Ok(filter) = env::var(name) else {
        return choices.to_vec();
    };
    filter
        .split(',')
        .map(|key| {
            choices
                .iter()
                .copied()
                .find(|&value| value == key.trim())
                .unwrap_or_else(|| panic!("{name}: {key}"))
        })
        .collect()
}

#[test]
fn learning_player_can_buy_after_first_loss_and_clear_wave_one() {
    let runs = campaign(20261203, "learning", "mixed", 5, 11, &read_text("code.lua"));
    assert_eq!(runs[0].reached, 1);
    assert_eq!(runs[0].buys, [1]);
    assert!((3..=5).contains(&runs.len()));
    assert!(runs.last().unwrap().reached >= 2);
    assert!(
        !runs
            .windows(3)
            .any(|batch| batch.iter().all(|r| r.buys.is_empty()))
    );
}

#[test]
fn first_wave_support_stops_after_reaching_wave_two() {
    let mut battle = Battle::new(20261203, &read_text("code.lua"));
    let record = prop(&battle.game, "best_score");
    battle.game.world.set_number(battle.hut, record, 102.0);
    let run = battle.play(0, 0, 0);
    assert_eq!(run.reached, 1);
    assert_eq!(run.kills, 2);
    assert_eq!(run.earned, 10);
}

#[test]
fn repeating_a_cleared_level_does_not_pay_another_fang_or_bonus() {
    let mut battle = Battle::new(20261203, &read_text("code.lua"));
    for (name, value) in [
        ("highest_cleared_level", 1.0),
        ("wave", 5.0),
        ("wave_remaining", 0.0),
        ("coins", 37.0),
    ] {
        let key = prop(&battle.game, name);
        battle.game.world.set_number(battle.hut, key, value);
    }
    let run = battle.play(0, 0, 0);
    assert!(run.won);
    assert_eq!(run.earned, 0);
    assert_eq!(battle.value("coins"), 37);
    assert_eq!(battle.value("fangs"), 0);
}

fn report(seed: u32, play: &str, path: &str, runs: &[Run], goal: u32) {
    let first_clear = runs.iter().position(|r| r.reached > 1).map(|i| i + 1);
    let victories: Vec<_> = runs
        .iter()
        .enumerate()
        .filter_map(|(i, r)| r.won.then_some(i + 1))
        .collect();
    let longest_pause = runs
        .split(|r| r.won || !r.buys.is_empty())
        .map(<[Run]>::len)
        .max()
        .unwrap_or(0);
    let last = runs.last().unwrap();
    let cleared = last.level * 10 + last.reached + u32::from(last.won) > goal;
    let summary = serde_json::json!({
        "seed":seed, "play":play, "path":path, "goal":goal, "cleared":cleared,
        "first_wave":first_clear, "level_wins":victories,
        "max_losses_without_purchase":longest_pause, "attempts":runs.len()
    });
    println!("SUMMARY {summary}");
    if env::var_os("PIGS_DETAIL").is_some() {
        println!(
            "PIGS {seed} {play} {path} {}",
            serde_json::to_string(runs).unwrap()
        );
    }
}

#[test]
#[ignore = "cargo test --release --test three_pigs_game balance::survey -- --ignored --nocapture"]
fn survey() {
    let code = read_text("code.lua");
    let first = setting("PIGS_SEED", 20261203);
    let count = setting("PIGS_COUNT", 1);
    let limit = setting("PIGS_RUNS", 26);
    let goal = setting("PIGS_GOAL", 25);
    assert!(matches!(goal,11..=15|21..=25));
    let plays = selected("PIGS_PLAY", &PLAY);
    let paths = selected("PIGS_PATH", &PATHS);
    let mut tasks = Vec::new();
    for seed in first..first.checked_add(count).unwrap() {
        for &play in &plays {
            for &path in &paths {
                tasks.push((seed, play, path));
            }
        }
    }
    assert!(!tasks.is_empty() && limit > 0);
    let workers = thread::available_parallelism()
        .map_or(1, usize::from)
        .min(8);

    let jobs = Mutex::new(tasks.into_iter());
    thread::scope(|scope| {
        let jobs = &jobs;
        let code = &code;
        for _ in 0..workers {
            scope.spawn(move || {
                loop {
                    let Some((seed, play, path)) = jobs.lock().unwrap().next() else {
                        break;
                    };
                    let runs = campaign(seed.into(), play, path, limit, goal, code);
                    report(seed, play, path, &runs, goal);
                }
            });
        }
    });
}
