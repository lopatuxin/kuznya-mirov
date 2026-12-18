local DT = 1 / 60

local WOLF_RUN_FRAMES = 15
local WOLF_RUN_FPS = 15
local WOLF_ATTACK_FRAMES = 14
local WOLF_ATTACK_FPS = 14
local WOLF_DEATH_FRAMES = 16
local WOLF_DEATH_FPS = 18
local WOLF_STRIKE_FRAME = 6
local BRUTE_RUN_FRAMES = 14
local BRUTE_RUN_FPS = 12
local BRUTE_ATTACK_FRAMES = 15
local BRUTE_ATTACK_FPS = 12
local BRUTE_DEATH_FRAMES = 16
local BRUTE_DEATH_FPS = 15
local BRUTE_STRIKE_FRAME = 4
local TIER2 = {
  wave_power_step = 1.12,
  spawn_interval_step = 0.96,
  torch_run_frames = 12,
  torch_run_fps = 13,
  torch_attack_frames = 20,
  torch_attack_fps = 18,
  torch_death_frames = 16,
  torch_death_fps = 18,
  torch_strike_frame = 12,
  torch_hp_mult = 2.0,
  torch_dmg_mult = 1.15,
  rammer_run_frames = 14,
  rammer_run_fps = 12,
  rammer_attack_frames = 16,
  rammer_attack_fps = 12,
  rammer_death_frames = 16,
  rammer_death_fps = 15,
  rammer_strike_frame = 9,
  rammer_hp_mult = 3.2,
  rammer_armor_mult = 0.65,
  rammer_first_hit_mult = 1.5,
  rammer_stakes_stun_sec = 3.0,
  wall_fire_frames = 12,
  wall_fire_fps = 14,
  wall_fire_dur = 4.0,
  wall_fire_tick = 0.5,
  wall_fire_tick_dmg = 2,
  layer_wall_fire = 43,
  wall_fire_spots = {
    { x = 11.25, y = 8.05, w = 0.86, h = 1.00, phase = 0 },
    { x = 12.18, y = 7.62, w = 0.96, h = 1.12, phase = 4 },
    { x = 13.12, y = 7.28, w = 0.82, h = 0.96, phase = 8 },
  },
}
local BOSS_WALK_FRAMES = 14
local BOSS_WALK_FPS = 11
local BOSS_INHALE_FRAMES = 14
local BOSS_INHALE_FPS = 10.5
local BOSS_BLOW_FRAMES = 16
local BOSS_BLOW_FPS = 10.5
local BOSS_BLOW_STRIKE_A = 4
local BOSS_BLOW_STRIKE_B = 9
local BOSS_SCALD_FRAMES = 16
local BOSS_SCALD_FPS = 7.2
local BOSS_SCALD_HOP_START = 7
local BOSS_SCALD_HOP_END = 11
local BOSS_SCALD_HOP_SPEED = 7.6
local BOSS_DEATH_FRAMES = 16
local BOSS_DEATH_FPS = 15
local BOSS_TARGET_X = 16.6
local BOSS_TARGET_Y = 9.3
local BOSS_MAX_X = 34.0
local WOLF_BASE_DAMAGE = 8
local WOLF_BASE_HP = 4
local WOLF_BASE_COUNT = 8
local WOLF_MAX_COUNT = 22
local WAVE_POWER_STEP = 1.5
local FIRST_FANG_COINS = 420
local LEVEL_POWER_STEP = 4.8
local WOLF_BASE_REWARD = 5
local WOLF_REWARD_PER_LEVEL = 2
local MAX_WOLVES = 20
local WAVES_PER_LEVEL = 5
local WAVE_PAUSE_SEC = 2.0
local LEVEL_PAUSE_SEC = 1.2

local HUT_COLLAPSE_FRAMES = 42
local HUT_COLLAPSE_DUR = 2.25
local HUT_COLLAPSE_FPS = HUT_COLLAPSE_FRAMES / HUT_COLLAPSE_DUR
local HUT_RUINS_HOLD_SEC = 1.5
local DEFEAT_COUNTUP_DUR = 0.55

local LAYER_CORPSE = 43
local LAYER_WOLF = 44
local LAYER_SPLINTER = 45
local LAYER_STEAM = 50
local LAYER_DROP = 51
local LAYER_STONE = 52
local LAYER_POPUP = 54

local CAULDRON_COOLDOWN = 8.0
local CAULDRON_WARMUP_SEC = 2.2
local CAULDRON_POUR_FRAMES = 42
local CAULDRON_POUR_FPS = 13.6
local CAULDRON_POUR_DUR = CAULDRON_POUR_FRAMES / CAULDRON_POUR_FPS
local CAULDRON_IMPACT_TIME = 0.37
local CAULDRON_DAMAGE = 3
local CAULDRON_HIT_MAX_X = 18.2
local CAULDRON_HIT_MIN_Y = 6.8
local CAULDRON_HIT_MAX_Y = 11.4
local CAULDRON_RIM_X = 15.95
local CAULDRON_RIM_Y = 3.55
local CAULDRON_PUFF_X = 16.05
local CAULDRON_PUFF_Y = 2.55
local CAULDRON_SPLASH_X = 15.35
local CAULDRON_SPLASH_Y = 9.25
local CAULDRON_BOIL_FRAMES = 24
local CAULDRON_BOIL_FPS = 16
local CAULDRON_BOIL_SOUND_INTERVAL = 0.75
local CAULDRON_FILL_FRAMES = 48
local CAULDRON_STEAM_FRAMES = 24
local CAULDRON_STEAM_FPS = 14
local CAULDRON_STEAM_OPACITY = 0.92
local STEAM_PUFF_FRAMES = 16
local DROP_FRAMES = 12
local DROP_GRAVITY = 21.0
local MAX_STEAM = 24
local MAX_DROPS = 36

local fx_seed = 48271
local function fx_rand()
  fx_seed = (fx_seed * 16807) % 2147483647
  return fx_seed / 2147483647
end

local PIG_SHOOT_FRAMES = 22
local PIG_SHOOT_FPS = 21
local PIG_STRETCH_FRAME = 7
local PIG_RELEASE_FRAME = 15
local PIG_COOLDOWN = 0.22
local LAUNCH_X = 13.34
local LAUNCH_Y = 5.62

local STONE_SIZE = 0.42
local STONE_SPEED = 24.0
local STONE_DAMAGE = 1
local BOUNCE_DAMAGE_MULT = { 0.25, 0.50 }
local BOUNCE_MAX_RANGE = { 3.2, 3.8 }
local DEFENSE = {
  spike_damage = { 4, 8, 16 },
  crit_every = { 4, 3 },
  hut_images = { "straw_hut", "straw_hut_w1", "straw_hut_w2", "straw_hut_w3" },
  sill_images = { "straw_hut_sill", "straw_hut_w1_sill", "straw_hut_w2_sill", "straw_hut_w3_sill" },
  pole_tip_images = { "straw_hut_pole_tip", "straw_hut_w1_pole_tip", "straw_hut_w2_pole_tip", "straw_hut_w3_pole_tip" },
  stake_images = { "stakes_1", "stakes_2", "stakes_3" },
  trap_back_images = { "trap_1_back", "trap_2_back", "trap_3_back" },
  trap_front_images = { "trap_1_front", "trap_2_front", "trap_3_front" },
  stake_damage = { 1.0, 2.0, 3.5 },
  stake_interval = 1.0,
  stake_sound_interval = 0.22,
  stake_range_extra = 1.35,
  trap_frames = 5,
  trap_impact_frame = 3,
  trap_close_dur = 0.26,
  trap_open_dur = 0.56,
  trap_arm_settle = 0.45,
  trap_damage = { 4, 8, 14 },
  trap_hold_dur = { 2.6, 3.4, 4.2 },
  trap_boss_hold_dur = { 1.5, 2.0, 2.5 },
  trap_rearm_cd = { 5.2, 4.0, 2.8 },
  trap_paw_offset_x = 0.50,
  trap_paw_offset_y = 0.88,
  trap_boss_paw_offset_x = -0.10,
  trap_boss_paw_offset_y = 0.65,
  trap_paw_min_x = 14.95,
  trap_paw_max_x = 16.65,
  trap_paw_min_y = 8.85,
  trap_paw_max_y = 10.05,
  trap_clamp_paw_min_x = 15.35,
  trap_clamp_paw_max_x = 16.25,
  trap_clamp_paw_min_y = 9.15,
  trap_clamp_paw_max_y = 9.75,
  trap_layer_back = 25,
  trap_layer_front = 44,
  pig_lean_frames = 11,
  pig_lean_fps = 24,
  pig_down_frames = 29,
  pig_down_stretch_frame = 8,
  pig_down_release_frame = 20,
  pig_close_max_x = 15.65,
  pig_down_launch_x = 13.38,
  pig_down_launch_y = 6.32,
  pig_layer_up = 41,
  pig_layer_down = 43,
  bow_far_frames = 30,
  bow_far_stretch_frame = 7,
  bow_far_release_frame = 18,
  bow_far_launch_x = 14.08,
  bow_far_launch_y = 5.80,
  bow_lean_frames = 12,
  bow_lean_fps = 28,
  bow_down_frames = 27,
  bow_down_stretch_frame = 6,
  bow_down_release_frame = 18,
  bow_down_launch_x = 13.98,
  bow_down_launch_y = 6.36,
  arrow_size = 1.48,
  arrow_crit_size = 1.70,
  arrow_speed = 32.0,
  arrow_damage_bonus = 1,
  arrow_tip_damage = 2,
  arrow_pierce_range = 7.5,
  arrow_pierce_dy = 2.4,
  arrow_min_deg = -15.0,
  arrow_deg_step = 6.0,
  arrow_frames = 16,
}

function DEFENSE.arrow_frame(dx, dy, arc_h, u)
  local vx = math.max(0.05, dx)
  local vy = dy - 4 * (1 - 2 * u) * arc_h
  local deg = math.atan(vy / vx) * (180 / math.pi)
  local idx = math.floor((deg - DEFENSE.arrow_min_deg) / DEFENSE.arrow_deg_step + 0.5)
  if idx < 0 then
    return 0
  end
  if idx >= DEFENSE.arrow_frames then
    return DEFENSE.arrow_frames - 1
  end
  return idx
end

local SPLINTER_FRAMES = 12
local SPLINTER_GRAVITY = 19.5
local SPLINTER_FADE_TIME = 0.24
local MAX_SPLINTERS = 40
local WOLF_RECOIL_RECOVER_SPEED = 0.65

local BASE_HUT_HP = 100

local TREE_NODES = {
  { id = 1, key = "center_hut", parent = 0, branch = "center", trophy = false, max_level = 1, costs = { 25 }, x = 0, y = 0, icon = "ico_straw_hut", title = "КРЕПКИЙ ШАЛАШ", desc = "Укрепляет шалаш (+25 прочности) и открывает все четыре ветки" },

  { id = 2, key = "h1_walls", parent = 1, branch = "house", trophy = false, max_level = 3, costs = { 35, 70, 120 }, x = 0, y = -148, icon = "ico_brick_wall", title = "ПЛОТНЫЕ СТЕНЫ", desc = "Повышает прочность дома (+30 за уровень)" },
  { id = 3, key = "h2_wave_repair", parent = 2, branch = "house", trophy = false, max_level = 3, costs = { 50, 95, 160 }, x = 0, y = -296, icon = "ico_repair_hammer", title = "ПОЧИНКА ПОСЛЕ ВОЛНЫ", desc = "Чинит дом между волнами (+15% прочности за уровень)" },
  { id = 4, key = "h3_wood_house", parent = 3, branch = "house", trophy = true, max_level = 1, costs = { 220 }, x = 0, y = -456, icon = "ico_wood_house", title = "ДЕРЕВЯННЫЙ ДОМ", desc = "Бревенчатый дом (+120 прочности) и ветка 2-го брата" },
  { id = 5, key = "h4_door_spikes", parent = 4, branch = "house", trophy = false, max_level = 3, costs = { 140, 230, 350 }, x = 0, y = -616, icon = "ico_door_spikes", title = "ШИПЫ НА ДВЕРИ", desc = "Смягчают удары на 10% за уровень и наносят 4/8/16 урона в ответ" },
  { id = 6, key = "h5_brick_house", parent = 5, branch = "house", trophy = true, max_level = 1, costs = { 480 }, x = 0, y = -776, icon = "ico_brick_house", title = "КИРПИЧНЫЙ ДОМ", desc = "Кирпичный дом (+200 прочности) и ветка 3-го брата" },
  { id = 7, key = "h6_battle_repair", parent = 6, branch = "house", trophy = false, max_level = 2, costs = { 320, 520 }, x = 0, y = -936, icon = "ico_battle_repair", title = "ПОЧИНКА В БОЮ", desc = "Дом постепенно латает себя прямо во время волны" },
  { id = 8, key = "h7_stone_fort", parent = 7, branch = "house", trophy = true, max_level = 1, costs = { 900 }, x = 0, y = -1096, icon = "ico_stone_fort", title = "КАМЕННАЯ КРЕПОСТЬ", desc = "Финальная крепость (+350 прочности и крепкие ворота)" },

  { id = 9, key = "t1_stakes", parent = 2, branch = "house", trophy = false, max_level = 3, costs = { 55, 110, 185 }, x = -155, y = -168, icon = "ico_stakes", title = "КОЛЬЯ У ДВЕРИ", desc = "Ряд кольев перед стеной ранит подходящих волков" },
  { id = 10, key = "t2_trap", parent = 9, branch = "house", trophy = false, max_level = 3, costs = { 120, 210, 330 }, x = -310, y = -188, icon = "ico_bear_trap", title = "МЕДВЕЖИЙ КАПКАН", desc = "Капкан под котлом хватает и держит наступившего волка" },

  { id = 11, key = "p2_1_club", parent = 4, branch = "house", trophy = false, max_level = 3, costs = { 140, 230, 340 }, x = 168, y = -456, icon = "ico_club", title = "УВЕСИСТАЯ ДУБИНА", desc = "Усиливает удар 2-го брата и отталкивает волков под котёл" },
  { id = 12, key = "p2_2_cleave", parent = 11, branch = "house", trophy = false, max_level = 2, costs = { 210, 360 }, x = 324, y = -536, icon = "ico_cleave", title = "ШИРОКИЙ ЗАМАХ", desc = "Взмах 2-го брата задевает сразу 2–3 волков у порога" },
  { id = 13, key = "p2_3_stun", parent = 11, branch = "house", trophy = false, max_level = 2, costs = { 200, 340 }, x = 324, y = -376, icon = "ico_stun", title = "ОГЛУШЕНИЕ", desc = "Удары ненадолго оглушают волков и сбивают укусы" },
  { id = 14, key = "p2_4_hammer", parent = 12, branch = "house", trophy = true, max_level = 1, costs = { 520 }, x = 492, y = -536, icon = "ico_smith_hammer", title = "КУЗНЕЧНЫЙ МОЛОТ", desc = "Тяжёлый молот: каждый 3-й удар пускает ударную волну" },

  { id = 15, key = "p3_1_bricks", parent = 6, branch = "house", trophy = false, max_level = 3, costs = { 260, 410, 600 }, x = -168, y = -776, icon = "ico_heavy_bricks", title = "ТЯЖЁЛЫЕ КИРПИЧИ", desc = "Повышает урон кирпичей 3-го брата и радиус осколков" },
  { id = 16, key = "p3_2_fast_throw", parent = 15, branch = "house", trophy = false, max_level = 3, costs = { 310, 480, 690 }, x = -324, y = -776, icon = "ico_fast_throw", title = "БЫСТРАЯ ПОДАЧА", desc = "Ускоряет броски кирпичей с балкона" },
  { id = 17, key = "p3_3_cannon", parent = 16, branch = "house", trophy = true, max_level = 1, costs = { 780 }, x = -488, y = -776, icon = "ico_cannon", title = "ПОРОХОВАЯ ПУШКА", desc = "Пушка на балконе: тяжёлое ядро пробивает громил и таран" },
  { id = 18, key = "p3_4_shells", parent = 17, branch = "house", trophy = false, max_level = 2, costs = { 560, 860 }, x = -652, y = -776, icon = "ico_explosive_shell", title = "РАЗРЫВНЫЕ ЯДРА", desc = "Ядра пушки взрываются по площади и накрывают стаю" },

  { id = 19, key = "k1_boil", parent = 1, branch = "cauldron", trophy = false, max_level = 3, costs = { 35, 70, 125 }, x = -150, y = 0, icon = "ico_boil", title = "КРУТОЙ КИПЯТОК", desc = "Повышает урон кипятка из котла (+2 за уровень)" },
  { id = 20, key = "k2_hearth", parent = 19, branch = "cauldron", trophy = false, max_level = 3, costs = { 50, 95, 165 }, x = -300, y = 0, icon = "ico_hearth", title = "ЖАРКИЙ ОЧАГ", desc = "Быстрее греет котёл (-1 с перезарядки за уровень)" },
  { id = 21, key = "k3_splash", parent = 20, branch = "cauldron", trophy = false, max_level = 2, costs = { 95, 175 }, x = -450, y = 0, icon = "ico_splash", title = "ШИРОКИЙ РАЗЛИВ", desc = "Расширяет зону обливания котлом перед дверью" },
  { id = 22, key = "k4_tar", parent = 21, branch = "cauldron", trophy = true, max_level = 1, costs = { 240 }, x = -608, y = 0, icon = "ico_tar", title = "КИПЯЩАЯ СМОЛА", desc = "Горячая смола вместо кипятка: сильнее урон по стае" },
  { id = 23, key = "k5_crowd_heat", parent = 22, branch = "cauldron", trophy = false, max_level = 2, costs = { 260, 430 }, x = -768, y = 0, icon = "ico_crowd_heat", title = "ЖАР ТОЛПЫ", desc = "+6 урона за уровень. Убитые смолой волки ускоряют нагрев" },
  { id = 24, key = "k6_siege_cauldron", parent = 23, branch = "cauldron", trophy = true, max_level = 1, costs = { 720 }, x = -932, y = 0, icon = "ico_siege_cauldron", title = "ОСАДНЫЙ КОТЁЛ", desc = "Огромная чаша с паровой волной и широким разливом" },

  { id = 25, key = "p1_1_stones", parent = 1, branch = "slingshot", trophy = false, max_level = 3, costs = { 35, 75, 130 }, x = 150, y = 0, icon = "ico_stones", title = "УВЕСИСТЫЕ КАМНИ", desc = "Повышает урон камней из рогатки (+1 за уровень)" },
  { id = 26, key = "p1_2_band", parent = 25, branch = "slingshot", trophy = false, max_level = 3, costs = { 50, 95, 165 }, x = 296, y = -82, icon = "ico_slingshot", title = "ТУГАЯ РЕЗИНКА", desc = "Ускоряет стрельбу поросёнка из рогатки" },
  { id = 27, key = "p1_3_crit", parent = 25, branch = "slingshot", trophy = false, max_level = 2, costs = { 70, 140 }, x = 296, y = 82, icon = "ico_marksman", title = "МЕТКИЙ ВЫСТРЕЛ", desc = "Каждый 4-й (на 2 ур. — 3-й) выстрел наносит двойной урон" },
  { id = 28, key = "p1_4_bounce", parent = 26, branch = "slingshot", trophy = false, max_level = 2, costs = { 130, 230 }, x = 452, y = -82, icon = "ico_bounce", title = "ОТСКОК КАМНЯ", desc = "Камень отскакивает в соседа рядом (25% / 50% урона)" },
  { id = 29, key = "p1_5_bow", parent = 28, branch = "slingshot", trophy = true, max_level = 1, costs = { 420 }, x = 616, y = -82, icon = "ico_hunting_bow", title = "ОХОТНИЧИЙ ЛУК", desc = "Меняет рогатку на лук со стрелами (+1 к урону, быстрее полёт) и открывает ветку лука" },

  { id = 30, key = "e1_piggy", parent = 1, branch = "loot", trophy = false, max_level = 3, costs = { 40, 85, 150 }, x = 0, y = 146, icon = "ico_piggy_bank", title = "СВИНЬЯ-КОПИЛКА", desc = "Увеличивает добычу монет с каждого волка (+25% за уровень)" },
  { id = 31, key = "e2_wall_rush", parent = 30, branch = "loot", trophy = false, max_level = 3, costs = { 65, 125, 210 }, x = -146, y = 266, icon = "ico_wall_rush", title = "АЗАРТ У СТЕНЫ", desc = "Повышает бонус монет за удар котлом по толпе у стены" },
  { id = 32, key = "e3_generous_boss", parent = 30, branch = "loot", trophy = false, max_level = 3, costs = { 85, 160, 265 }, x = 146, y = 266, icon = "ico_boss_loot", title = "ЩЕДРЫЙ ВОЖАК", desc = "Больше монет с сильных волков и вожаков уровней" },

  { id = 33, key = "p1_6_tips", parent = 29, branch = "slingshot", trophy = false, max_level = 3, costs = { 260, 420, 620 }, x = 776, y = -82, icon = "ico_sharp_tips", title = "ОСТРЫЕ НАКОНЕЧНИКИ", desc = "Увеличивает урон стрел из лука (+2 за уровень)" },
  { id = 34, key = "p1_7_pierce", parent = 33, branch = "slingshot", trophy = false, max_level = 2, costs = { 340, 560 }, x = 932, y = -164, icon = "ico_piercing_arrow", title = "ПРОБИВНАЯ СТРЕЛА", desc = "Стрела пробивает насквозь 1 / 2 волков позади цели" },
  { id = 35, key = "p1_8_multi", parent = 33, branch = "slingshot", trophy = false, max_level = 2, costs = { 380, 640 }, x = 932, y = 0, icon = "ico_double_arrows", title = "ДВЕ СТРЕЛЫ", desc = "Поросёнок выпускает сразу 2 / 3 стрелы по разным целям" },
}

local upgrade_levels = {}
for i = 1, #TREE_NODES do
  upgrade_levels[TREE_NODES[i].key] = 0
end

local function upg(key)
  return upgrade_levels[key] or 0
end

local function effective_hut_max_hp()
  return BASE_HUT_HP
    + upg("center_hut") * 25
    + upg("h1_walls") * 30
    + upg("h3_wood_house") * 120
    + upg("h5_brick_house") * 200
    + upg("h7_stone_fort") * 350
end

local function effective_cauldron_cooldown()
  return math.max(2.5, CAULDRON_COOLDOWN - upg("k2_hearth") * 1.0)
end

local function effective_cauldron_damage()
  return CAULDRON_DAMAGE + upg("k1_boil") * 2 + upg("k4_tar") * 5
    + upg("k5_crowd_heat") * 6 + upg("k6_siege_cauldron") * 5
end

local function effective_stone_damage()
  return STONE_DAMAGE + upg("p1_1_stones")
end

function DEFENSE.weapon_damage()
  local base = effective_stone_damage()
  if upg("p1_5_bow") > 0 then
    return base + DEFENSE.arrow_damage_bonus + upg("p1_6_tips") * DEFENSE.arrow_tip_damage
  end
  return base
end

local function effective_pig_cooldown()
  return math.max(0.05, PIG_COOLDOWN - upg("p1_2_band") * 0.05)
end

local function effective_pig_shoot_fps()
  return PIG_SHOOT_FPS * (1 + upg("p1_2_band") * 0.18)
end

local function find_tree_ui()
  local list = find({ has = { "tree_ui" } })
  return list[1]
end

local function find_hut()
  local list = find({ has = { "hut" } })
  return list[1]
end

local function find_pig()
  local list = find({ has = { "pig" } })
  return list[1]
end

local function find_sill()
  local list = find({ has = { "sill" } })
  return list[1]
end

local function find_pole_tip()
  local list = find({ has = { "pole_tip" } })
  return list[1]
end

local function find_stakes()
  local list = find({ has = { "stakes" } })
  return list[1]
end

local function find_bear_trap()
  local list = find({ has = { "bear_trap" } })
  return list[1]
end

local function find_cauldron_shadow()
  local list = find({ has = { "cauldron_shadow" } })
  return list[1]
end

local function find_cauldron()
  local list = find({ has = { "cauldron" } })
  return list[1]
end

local function find_cauldron_boil()
  local list = find({ has = { "cauldron_boil" } })
  return list[1]
end

local function find_cauldron_steam()
  local list = find({ has = { "cauldron_steam" } })
  return list[1]
end

local function set_cauldron_fx_visibility(boil_opacity, steam_opacity, reset_anim)
  local boil = find_cauldron_boil()
  if boil ~= nil then
    boil.opacity = boil_opacity
    if reset_anim then
      boil.anim_time = 0
      boil.anim_frame = 0
    end
  end
  local steam = find_cauldron_steam()
  if steam ~= nil then
    steam.opacity = steam_opacity
    if reset_anim then
      steam.anim_time = 0
      steam.anim_frame = 0
    end
  end
end

local function advance_loop_anim(obj, frames, fps)
  if obj == nil then
    return
  end
  obj.anim_time = (obj.anim_time + DT * fps) % frames
  obj.anim_frame = math.floor(obj.anim_time) % frames
end

local function reset_cauldron()
  local c = find_cauldron()
  if c == nil then
    return
  end
  local cd_max = effective_cauldron_cooldown()
  c.opacity = 1
  c.cauldron_hidden = false
  c.cauldron_ready = true
  c.cauldron_pouring = false
  c.cauldron_cooling = false
  c.cauldron_cd = 0
  c.cauldron_cd_max = cd_max
  c.cauldron_cd_sec = 0
  c.cauldron_charge = cd_max
  c.pour_time = 0
  c.pour_hit_done = 0
  c.steam_timer = 0.15
  c.boil_sound_timer = 0.15
  c.anim_frame = 0
  c.image = "cauldron_boiling"
  local boil = find_cauldron_boil()
  if boil ~= nil then
    boil.image = "cauldron_boil"
  end
  set_cauldron_fx_visibility(1, CAULDRON_STEAM_OPACITY, true)
end

local function sync_hut_hp_band(hut)
  local ratio = hut.max_hp > 0 and (hut.hp / hut.max_hp) or 0
  hut.hp_high = ratio > 0.55
  hut.hp_mid = ratio > 0.25 and ratio <= 0.55
  hut.hp_low = ratio <= 0.25
end

local function sync_hut_visuals(hut)
  if hut == nil then
    return
  end
  local collapsing = hut.hut_collapsing == true
  local wall_idx = math.min(3, math.max(0, math.floor(upg("h1_walls") + 0.5))) + 1
  if not collapsing then
    hut.image = DEFENSE.hut_images[wall_idx]
  end

  local sill = find_sill()
  if sill ~= nil then
    sill.image = DEFENSE.sill_images[wall_idx]
  end

  local pole_tip = find_pole_tip()
  if pole_tip ~= nil then
    pole_tip.image = DEFENSE.pole_tip_images[wall_idx]
  end

  local stakes = find_stakes()
  if stakes ~= nil then
    local stake_lvl = math.min(#DEFENSE.stake_images, math.max(0, math.floor(upg("t1_stakes") + 0.5)))
    if stake_lvl > 0 and not collapsing then
      stakes.image = DEFENSE.stake_images[stake_lvl]
      stakes.opacity = 1
    else
      stakes.opacity = 0
    end
  end

  local trap = find_bear_trap()
  local trap_front = find({ has = { "bear_trap_front" } })[1]
  if trap ~= nil then
    local trap_lvl = math.min(#DEFENSE.trap_back_images, math.max(0, math.floor(upg("t2_trap") + 0.5)))
    if trap_lvl > 0 and not collapsing then
      trap.image = DEFENSE.trap_back_images[trap_lvl]
      trap.layer = DEFENSE.trap_layer_back
      local st = trap.trap_state or "open"
      if st == "" or st == "open" then
        trap.anim_frame = 0
      end
      trap.opacity = 1
      if trap_front ~= nil then
        trap_front.image = DEFENSE.trap_front_images[trap_lvl]
        trap_front.layer = DEFENSE.trap_layer_front
        trap_front.anim_frame = trap.anim_frame
        trap_front.opacity = 1
      end
    else
      trap.opacity = 0
      if trap_front ~= nil then
        trap_front.opacity = 0
      end
    end
  end

  local pig = find_pig()
  if pig ~= nil and not collapsing then
    local has_bow = upg("p1_5_bow") > 0
    if (pig.anim_time or -1) < 0 then
      local is_down = (pig.pig_stance == "down")
      if has_bow then
        pig.image = is_down and "pig_bow_shoot_down" or "pig_bow_shoot"
        pig.layer = DEFENSE.pig_layer_down
      else
        pig.image = is_down and "pig_shoot_down" or "pig_shoot"
        pig.layer = is_down and DEFENSE.pig_layer_down or DEFENSE.pig_layer_up
      end
      pig.anim_frame = 0
    end
  end
end

local function reset_bear_trap()
  local trap = find_bear_trap()
  if trap == nil then
    return
  end
  trap.trap_armed = true
  trap.trap_state = "open"
  trap.trap_bite_done = 0
  trap.trap_cd = 0
  trap.trap_hold_wolf_id = 0
  trap.anim_frame = 0
  trap.anim_time = 0
  trap.layer = DEFENSE.trap_layer_back
  local trap_front = find({ has = { "bear_trap_front" } })[1]
  if trap_front ~= nil then
    trap_front.anim_frame = 0
    trap_front.layer = DEFENSE.trap_layer_front
  end
end

local function set_hut_parts_visible(visible)
  local pig = find_pig()
  if pig ~= nil then
    local has_bow = upg("p1_5_bow") > 0
    pig.opacity = visible and 1 or 0
    pig.pig_stance = "up"
    pig.image = has_bow and "pig_bow_shoot" or "pig_shoot"
    pig.layer = has_bow and DEFENSE.pig_layer_down or DEFENSE.pig_layer_up
    pig.anim_time = -1
    pig.anim_frame = 0
    pig.stretch_played = 0
    pig.shot_fired = 0
    pig.shot_count = 0
    pig.target_wolf_id = 0
    if visible then
      pig.shoot_cooldown = 0.35
    end
  end

  local sill = find_sill()
  if sill ~= nil then
    sill.opacity = visible and 1 or 0
  end

  local pole_tip = find_pole_tip()
  if pole_tip ~= nil then
    pole_tip.opacity = visible and 1 or 0
  end

  local stakes = find_stakes()
  if stakes ~= nil and not visible then
    stakes.opacity = 0
  end

  local trap = find_bear_trap()
  if trap ~= nil and not visible then
    trap.opacity = 0
  end
  local trap_front = find({ has = { "bear_trap_front" } })[1]
  if trap_front ~= nil and not visible then
    trap_front.opacity = 0
  end

  local c_shadow = find_cauldron_shadow()
  if c_shadow ~= nil then
    c_shadow.opacity = visible and 0.55 or 0
  end

  local c = find_cauldron()
  if c ~= nil then
    c.opacity = visible and 1 or 0
    c.cauldron_hidden = not visible
    if not visible then
      c.cauldron_ready = false
      c.cauldron_pouring = false
      c.cauldron_cooling = false
      c.cauldron_cd = 0
      c.cauldron_cd_sec = 0
      c.cauldron_charge = 0
      c.pour_time = 0
      c.pour_hit_done = 0
      c.anim_frame = 0
    end
  end

  if not visible then
    set_cauldron_fx_visibility(0, 0, false)
  end
end

function TIER2.wolf_run_spec(wolf)
  if wolf.wolf_rammer then
    return TIER2.rammer_run_frames, TIER2.rammer_run_fps, "wolf_rammer_run"
  elseif wolf.wolf_torch then
    return TIER2.torch_run_frames, TIER2.torch_run_fps, "wolf_torch_run"
  elseif wolf.wolf_brute then
    return BRUTE_RUN_FRAMES, BRUTE_RUN_FPS, "brute_run"
  end
  return WOLF_RUN_FRAMES, WOLF_RUN_FPS, "wolf_run"
end

function TIER2.wolf_attack_spec(wolf)
  if wolf.wolf_rammer then
    return TIER2.rammer_attack_frames, TIER2.rammer_attack_fps, TIER2.rammer_strike_frame, "wolf_rammer_attack"
  elseif wolf.wolf_torch then
    return TIER2.torch_attack_frames, TIER2.torch_attack_fps, TIER2.torch_strike_frame, "wolf_torch_attack"
  elseif wolf.wolf_brute then
    return BRUTE_ATTACK_FRAMES, BRUTE_ATTACK_FPS, BRUTE_STRIKE_FRAME, "brute_attack"
  end
  return WOLF_ATTACK_FRAMES, WOLF_ATTACK_FPS, WOLF_STRIKE_FRAME, "wolf_attack"
end

function TIER2.wolf_death_spec(wolf)
  if wolf.wolf_boss then
    return BOSS_DEATH_FRAMES, BOSS_DEATH_FPS, "boss_death"
  elseif wolf.wolf_rammer then
    return TIER2.rammer_death_frames, TIER2.rammer_death_fps, "wolf_rammer_death"
  elseif wolf.wolf_torch then
    return TIER2.torch_death_frames, TIER2.torch_death_fps, "wolf_torch_death"
  elseif wolf.wolf_brute then
    return BRUTE_DEATH_FRAMES, BRUTE_DEATH_FPS, "brute_death"
  end
  return WOLF_DEATH_FRAMES, WOLF_DEATH_FPS, "wolf_death"
end

function TIER2.armor_damage_mult(wolf, bypass_armor)
  if wolf ~= nil and wolf.wolf_rammer and not bypass_armor then
    return TIER2.rammer_armor_mult
  end
  return 1.0
end

function TIER2.clear_wall_fires()
  local fires = find({ has = { "wall_fire" } })
  for i = 1, #fires do
    delete(fires[i])
  end
end

function TIER2.ensure_wall_fires()
  local existing = find({ has = { "wall_fire" } })
  if #existing > 0 then
    return
  end
  for i = 1, #TIER2.wall_fire_spots do
    local s = TIER2.wall_fire_spots[i]
    create({
      name = "огонь_стены",
      position = { s.x - s.w / 2, s.y - s.h / 2 },
      size = { s.w, s.h },
      image = "wall_fire",
      opacity = 1,
      layer = TIER2.layer_wall_fire,
      wall_fire = true,
      anim_time = s.phase,
      anim_frame = s.phase % TIER2.wall_fire_frames,
    })
  end
end

function TIER2.ignite_hut_wall(hut)
  if hut == nil or hut.hut_collapsing or hut.run_over then
    return
  end
  if (hut.fire_timer or 0) <= 0 then
    hut.fire_tick = 0
  end
  hut.fire_timer = TIER2.wall_fire_dur
  TIER2.ensure_wall_fires()
end

local function start_hut_collapse(hut)
  if hut == nil or hut.hut_collapsing then
    return
  end
  hut.fire_timer = 0
  hut.fire_tick = 0
  hut.stakes_stun_timer = 0
  TIER2.clear_wall_fires()
  hut.hut_collapsing = true
  hut.collapse_time = 0
  hut.anim_frame = 0
  hut.image = "straw_hut_collapse"
  hut.hp = 0
  sync_hut_hp_band(hut)
  set_hut_parts_visible(false)
  set_music(nil)
  play_sound("hut_collapse")
end

local function find_wolf_by_id(id)
  if id == nil or id <= 0 then
    return nil
  end
  local wolves = find({ has = { "wolf" } })
  for i = 1, #wolves do
    local w = wolves[i]
    if w.wolf_id == id and w.hp > 0 then
      return w
    end
  end
  return nil
end

local function find_shadow_owner(id)
  if id == nil or id <= 0 then
    return nil
  end
  local live = find({ has = { "wolf" } })
  for i = 1, #live do
    if live[i].wolf_id == id then
      return live[i]
    end
  end
  local dying = find({ has = { "wolf_dying" } })
  for i = 1, #dying do
    if dying[i].wolf_id == id then
      return dying[i]
    end
  end
  local corpses = find({ has = { "wolf_corpse" } })
  for i = 1, #corpses do
    if corpses[i].wolf_id == id then
      return corpses[i]
    end
  end
  return nil
end

local function award_coins(hut, amount)
  hut.coins = hut.coins + amount
  hut.run_coins = hut.run_coins + amount
end

local function kill_wolf(wolf)
  if wolf == nil or not wolf.wolf then
    return
  end
  local hut = find_hut()
  if hut ~= nil then
    local reward = wolf.reward or WOLF_BASE_REWARD
    if reward > 0 then
      award_coins(hut, reward)
    end
    hut.run_wolves = hut.run_wolves + 1
  end
  wolf.wolf = false
  wolf.attacking = false
  wolf.show_bar = false
  wolf.trap_hold_timer = 0
  wolf.wolf_dying = true
  wolf.boss_state = ""
  local _, _, death_img = TIER2.wolf_death_spec(wolf)
  wolf.image = death_img
  wolf.anim_frame = 0
  wolf.anim_time = 0
  wolf.hit_flash = 0
  wolf.opacity = 1
  wolf.layer = LAYER_WOLF
end

local function incoming_damage_by_wolf()
  local stones = find({ has = { "stone" } })
  local wolves = find({ has = { "wolf" } })
  local rammer_by_id = {}
  for i = 1, #wolves do
    local w = wolves[i]
    if w.wolf_rammer then
      rammer_by_id[math.floor((w.wolf_id or 0) + 0.5)] = true
    end
  end
  local has_pierce = upg("p1_7_pierce") > 0
  local dmg = {}
  local stone_dmg = effective_stone_damage()
  for i = 1, #stones do
    local s = stones[i]
    local wid = s.target_wolf_id
    if wid ~= nil and wid > 0 then
      local key = math.floor(wid + 0.5)
      local d = (s.damage ~= nil and s.damage > 0) and s.damage or stone_dmg
      local bypass = (s.is_crit == true) or (s.is_arrow == true and has_pierce)
      if rammer_by_id[key] and not bypass then
        d = d * TIER2.rammer_armor_mult
      end
      dmg[key] = (dmg[key] or 0) + d
    end
  end
  return dmg
end

local function remaining_hp(wolf, dmg_map)
  if wolf == nil or wolf.hp <= 0 then
    return 0
  end
  local key = math.floor(wolf.wolf_id + 0.5)
  return wolf.hp - (dmg_map[key] or 0)
end

local function needs_more_hits(wolf, dmg_map)
  return remaining_hp(wolf, dmg_map) > 1e-6
end

local function is_wolf_wounded(wolf, dmg_map)
  if wolf == nil or wolf.hp <= 0 then
    return false
  end
  local key = math.floor(wolf.wolf_id + 0.5)
  return wolf.hp < wolf.max_hp - 1e-6 or (dmg_map[key] or 0) > 1e-6
end

local function wolf_target_better(a, b, dmg_map)
  local wa = is_wolf_wounded(a, dmg_map)
  local wb = is_wolf_wounded(b, dmg_map)
  if wa ~= wb then
    return wa
  end
  if wa then
    local ra = remaining_hp(a, dmg_map)
    local rb = remaining_hp(b, dmg_map)
    if math.abs(ra - rb) > 1e-6 then
      return ra < rb
    end
  end
  return a.position.x < b.position.x
end

local function find_best_wolf(dmg_map)
  local wolves = find({ has = { "wolf" } })
  local best = nil
  for i = 1, #wolves do
    local w = wolves[i]
    if w.position.x < 35.2 and needs_more_hits(w, dmg_map) then
      if best == nil or wolf_target_better(w, best, dmg_map) then
        best = w
      end
    end
  end
  return best
end

local function pick_pig_target(pig)
  local dmg_map = incoming_damage_by_wolf()
  local current = find_wolf_by_id(pig.target_wolf_id)
  if needs_more_hits(current, dmg_map) then
    if is_wolf_wounded(current, dmg_map) then
      return current
    end
    local best = find_best_wolf(dmg_map)
    if best ~= nil and is_wolf_wounded(best, dmg_map) then
      return best
    end
    return current
  end
  return find_best_wolf(dmg_map)
end

local function wave_power(level, wave)
  local lvl = math.max(1, math.floor((level or 1) + 0.5))
  local wv = math.max(1, math.floor((wave or 1) + 0.5))
  local step = lvl == 2 and TIER2.wave_power_step or WAVE_POWER_STEP
  return (LEVEL_POWER_STEP ^ (lvl - 1)) * (step ^ (wv - 1))
end

local function wave_wolf_count(level, wave)
  local p = wave_power(level, wave)
  return math.min(WOLF_MAX_COUNT, math.floor(WOLF_BASE_COUNT * (p ^ 0.38) + 0.5))
end

local function wave_wolf_hp(level, wave)
  local p = wave_power(level, wave)
  local count = wave_wolf_count(level, wave)
  local total_hp = WOLF_BASE_COUNT * WOLF_BASE_HP * (p ^ 0.78)
  return math.max(WOLF_BASE_HP, math.floor(total_hp / count + 0.5))
end

local function wave_wolf_damage(level, wave)
  local p = wave_power(level, wave)
  return math.max(WOLF_BASE_DAMAGE, math.floor(WOLF_BASE_DAMAGE * (p ^ 0.24) + 0.5))
end

local function wave_wolf_reward(level)
  local base = WOLF_BASE_REWARD + (level - 1) * WOLF_REWARD_PER_LEVEL
  local piggy = upg("e1_piggy")
  local boss_bonus = (level >= 2) and (upg("e3_generous_boss") * 3) or 0
  return math.floor(base * (1 + piggy * 0.25) + boss_bonus + 0.5)
end

local function wave_spawn_interval(level, wave)
  local lvl = math.max(1, math.floor((level or 1) + 0.5))
  local wv = math.max(1, math.floor((wave or 1) + 0.5))
  local step = lvl == 2 and TIER2.spawn_interval_step or 0.88
  local base = math.max(0.38, 1.05 * (step ^ (wv - 1)) * (0.85 ^ (lvl - 1)))
  return base * (0.85 + math.random() * 0.30)
end

local function wave_wolf_speed(level, wave)
  local lvl = math.max(1, math.floor((level or 1) + 0.5))
  local wv = math.max(1, math.floor((wave or 1) + 0.5))
  local base = 3.6 + math.min(0.9, (lvl - 1) * 0.22 + (wv - 1) * 0.08)
  return base + math.random() * 0.85
end

local function clear_battlefield()
  local tags = {
    "wolf",
    "wolf_dying",
    "wolf_corpse",
    "wolf_shadow",
    "corpse_shadow",
    "stone",
    "splinter",
    "steam_puff",
    "water_drop",
    "wall_fire",
    "bonus_popup",
    "crit_popup",
  }
  for t = 1, #tags do
    local list = find({ has = { tags[t] } })
    for i = 1, #list do
      delete(list[i])
    end
  end
end

local function wave_brute_count(level, wave)
  local lvl = math.max(1, math.floor((level or 1) + 0.5))
  local wv = math.max(1, math.floor((wave or 1) + 0.5))
  if lvl == 1 then
    if wv <= 3 then
      return 0
    elseif wv == 4 then
      return 1
    else
      return 2
    end
  end
  return math.min(10, math.max(4, math.floor((lvl - 1) + 3 + (wv - 1))))
end

local function wave_boss_count(level, wave)
  local lvl = math.max(1, math.floor((level or 1) + 0.5))
  local wv = math.max(1, math.floor((wave or 1) + 0.5))
  if lvl == 1 and wv == WAVES_PER_LEVEL then
    return 1
  end
  return 0
end

local function wave_pack_count(level, wave)
  local brutes = wave_brute_count(level, wave)
  local bosses = wave_boss_count(level, wave)
  local count = wave_wolf_count(level, wave)
  if bosses > 0 then
    count = math.max(brutes + 3, count - 10)
  end
  return math.max(brutes, count)
end

local function should_spawn_brute(hut)
  local brutes_rem = math.floor((hut.wave_brutes_remaining or 0) + 0.5)
  if brutes_rem <= 0 then
    return false
  end
  local rem = math.floor((hut.wave_remaining or 0) + 0.5)
  if rem <= brutes_rem then
    return true
  end
  local total_brutes = wave_brute_count(hut.level, hut.wave)
  if total_brutes <= 0 then
    return false
  end
  local total_wave = wave_pack_count(hut.level, hut.wave)
  local trigger = math.max(brutes_rem, math.floor(total_wave * (brutes_rem / (total_brutes + 1)) + 0.5))
  return rem <= trigger
end

local function start_wave(hut, level, wave)
  local brutes = wave_brute_count(level, wave)
  local bosses = wave_boss_count(level, wave)
  hut.level = level
  hut.wave = wave
  hut.waves_total = WAVES_PER_LEVEL
  hut.wave_remaining = wave_pack_count(level, wave)
  hut.wave_brutes_remaining = brutes
  hut.wave_boss_remaining = bosses
  hut.wave_pause = 0
  hut.spawn_timer = 0.35
end

local function spawn_wolf(hut, is_brute)
  local id = hut.next_id
  hut.next_id = id + 1
  local brute = is_brute == true
  local lvl = math.max(1, math.floor((hut.level or 1) + 0.5))
  local is_rammer = brute and lvl >= 2
  local is_torch = (not brute) and lvl >= 2
  local base_hp = wave_wolf_hp(hut.level, hut.wave)
  local base_dmg = wave_wolf_damage(hut.level, hut.wave)
  local base_reward = wave_wolf_reward(hut.level)
  local max_hp
  if is_rammer then
    max_hp = math.floor(base_hp * TIER2.rammer_hp_mult + 0.5)
  elseif brute then
    max_hp = math.floor(base_hp * 3.0 + 0.5)
  elseif is_torch then
    max_hp = math.floor(base_hp * TIER2.torch_hp_mult + 0.5)
  else
    max_hp = base_hp
  end
  local damage
  if brute then
    damage = math.floor(base_dmg * 1.6 + 0.5)
  elseif is_torch then
    damage = math.floor(base_dmg * TIER2.torch_dmg_mult + 0.5)
  else
    damage = base_dmg
  end
  local reward = brute and (base_reward * 3 + upg("e3_generous_boss") * 5) or base_reward

  local start_x = 36.8
  local start_y = 6.5 + math.random() * 8.8
  local along = math.random()
  local wall_x = 11.70 + along * 2.25
  local wall_y = 9.63 - along * 0.80
  local depth = math.random() * 0.22
  local target_x = wall_x + (brute and 0.65 or 0.40) + depth * 0.75
  local target_y = wall_y - 0.66 + depth * 0.65
  local spd = wave_wolf_speed(hut.level, hut.wave) * (brute and 0.62 or 1.0)
  local run_frames = is_rammer and TIER2.rammer_run_frames or (is_torch and TIER2.torch_run_frames or (brute and BRUTE_RUN_FRAMES or WOLF_RUN_FRAMES))
  local run_fps = is_rammer and TIER2.rammer_run_fps or (is_torch and TIER2.torch_run_fps or (brute and BRUTE_RUN_FPS or WOLF_RUN_FPS))
  local run_img = is_rammer and "wolf_rammer_run" or (is_torch and "wolf_torch_run" or (brute and "brute_run" or "wolf_run"))
  local wolf_name = is_rammer and "волк_таран" or (is_torch and "волк_поджигатель" or (brute and "большой_волк" or "волк"))
  local phase = math.random() * (run_frames / run_fps)

  create({
    name = wolf_name,
    position = { start_x, start_y },
    size = { 1.3, 0.8 },
    image = run_img,
    layer = LAYER_WOLF,
    wolf = true,
    wolf_brute = brute,
    wolf_torch = is_torch,
    wolf_rammer = is_rammer,
    torch_doused = false,
    ram_charged = is_rammer,
    wolf_id = id,
    hp = max_hp,
    max_hp = max_hp,
    damage = damage,
    reward = reward,
    speed = spd,
    target_x = target_x,
    target_y = target_y,
    anim_frame = 0,
    anim_time = phase,
    hit_flash = 0,
    strike_done = 0,
    stake_cd = 0,
    trap_hold_timer = 0,
  })

  create({
    name = "тень_волка",
    position = { start_x - (brute and 0.45 or 0.2), start_y + 0.45 },
    size = brute and { 2.25, 0.72 } or { 1.65, 0.54 },
    image = "cauldron_shadow",
    opacity = 0.65,
    layer = 20,
    wolf_shadow = true,
    owner_id = id,
  })
end

local function spawn_boss(hut)
  local id = hut.next_id
  hut.next_id = id + 1
  local base_hp = wave_wolf_hp(hut.level, hut.wave)
  local base_dmg = wave_wolf_damage(hut.level, hut.wave)
  local base_reward = wave_wolf_reward(hut.level)
  local max_hp = math.floor(base_hp * 17.8 + 0.5)
  local damage = math.floor(base_dmg * 3.6 + 0.5)
  local reward = base_reward * 8 + upg("e3_generous_boss") * 12

  local start_x = 36.8
  local start_y = BOSS_TARGET_Y
  local spd = wave_wolf_speed(hut.level, hut.wave) * 0.46

  create({
    name = "волк_босс",
    position = { start_x, start_y },
    size = { 1.3, 0.8 },
    image = "boss_walk",
    layer = LAYER_WOLF,
    wolf = true,
    wolf_brute = false,
    wolf_boss = true,
    boss_state = "walk",
    show_bar = true,
    wolf_id = id,
    hp = max_hp,
    max_hp = max_hp,
    damage = damage,
    reward = reward,
    speed = spd,
    target_x = BOSS_TARGET_X,
    target_y = BOSS_TARGET_Y,
    anim_frame = 0,
    anim_time = 0,
    hit_flash = 0,
    strike_done = 0,
    trap_hold_timer = 0,
  })

  create({
    name = "тень_волка",
    position = { start_x - 0.70, start_y + 0.48 },
    size = { 2.70, 0.84 },
    image = "cauldron_shadow",
    opacity = 0.68,
    layer = 20,
    wolf_shadow = true,
    owner_id = id,
  })
end

local function spawn_wind_straw(hut)
  local active = find({ has = { "splinter" } })
  local room = MAX_SPLINTERS - #active
  if room <= 0 then
    return
  end
  local count = math.min(room, 7 + math.floor(math.random() * 3))
  local base_x = hut ~= nil and (hut.position.x + 5.6) or 12.3
  local base_y = hut ~= nil and (hut.position.y + 4.4) or 6.6
  for _ = 1, count do
    local ix = base_x + (math.random() - 0.5) * 3.0
    local iy = base_y + (math.random() - 0.5) * 3.4
    local sz = 0.34 + math.random() * 0.22
    local vx = -(3.8 + math.random() * 3.6)
    local vy = -(2.2 + math.random() * 3.2)
    local spin_mag = 18.0 + math.random() * 14.0
    local spin = (math.random() < 0.5) and spin_mag or -spin_mag
    local start_frame = math.floor(math.random() * SPLINTER_FRAMES) % SPLINTER_FRAMES
    local ground_y = 9.4 + math.random() * 1.4
    local life_max = 0.70 + math.random() * 0.30
    create({
      name = "солома",
      position = { ix - sz / 2, iy - sz / 2 },
      size = { sz, sz },
      image = "splinter_straw",
      opacity = 1,
      layer = LAYER_SPLINTER,
      splinter = true,
      vx = vx,
      vy = vy,
      spin = spin,
      life = 0,
      life_max = life_max,
      ground_y = ground_y,
      anim_time = start_frame,
      anim_frame = start_frame,
    })
  end
end

local function pick_splinter_image(impact_x)
  local on_door = impact_x >= 11.65 and impact_x <= 13.40
  local r = math.random()
  if on_door then
    if r < 0.42 then
      return "splinter_wood_a"
    elseif r < 0.78 then
      return "splinter_wood_b"
    else
      return "splinter_straw"
    end
  else
    if r < 0.28 then
      return "splinter_wood_a"
    elseif r < 0.52 then
      return "splinter_wood_b"
    else
      return "splinter_straw"
    end
  end
end

local function spawn_splinters(wolf)
  local active = find({ has = { "splinter" } })
  local room = MAX_SPLINTERS - #active
  if room <= 0 then
    return
  end

  local count = math.min(room, 3 + math.floor(math.random() * 3))
  local origin_x = math.min(13.85, wolf.position.x - 0.85)
  local origin_y = wolf.position.y - 0.28
  local base_ground_y = wolf.position.y + 0.65

  for _ = 1, count do
    local ix = origin_x + (math.random() - 0.5) * 0.36
    local iy = origin_y + (math.random() - 0.5) * 0.50
    local sz = 0.30 + math.random() * 0.18
    local vx
    if math.random() < 0.22 then
      vx = -0.9 + math.random() * 1.8
    else
      vx = 1.4 + math.random() * 2.8
    end
    local vy = -(2.6 + math.random() * 3.0)
    local spin_mag = 16.0 + math.random() * 14.0
    local spin = (math.random() < 0.5) and spin_mag or -spin_mag
    local start_frame = math.floor(math.random() * SPLINTER_FRAMES) % SPLINTER_FRAMES
    local ground_y = base_ground_y + (math.random() - 0.35) * 0.55
    local life_max = 0.55 + math.random() * 0.27

    create({
      name = "щепка",
      position = { ix - sz / 2, iy - sz / 2 },
      size = { sz, sz },
      image = pick_splinter_image(ix),
      opacity = 1,
      layer = LAYER_SPLINTER,
      splinter = true,
      vx = vx,
      vy = vy,
      spin = spin,
      life = 0,
      life_max = life_max,
      ground_y = ground_y,
      anim_time = start_frame,
      anim_frame = start_frame,
    })
  end
end

function tick_splinter(sp)
  sp.life = sp.life + DT
  if sp.life >= sp.life_max then
    delete(sp)
    return
  end

  local at_ground = sp.position.y + sp.size.y >= sp.ground_y - 0.001
  local settled = at_ground and sp.vx == 0 and sp.vy == 0
  if not settled then
    sp.vy = sp.vy + SPLINTER_GRAVITY * DT
    sp.position.x = sp.position.x + sp.vx * DT
    sp.position.y = sp.position.y + sp.vy * DT

    local bottom = sp.position.y + sp.size.y
    if bottom >= sp.ground_y and sp.vy > 0 then
      sp.position.y = sp.ground_y - sp.size.y
      if sp.vy > 1.8 then
        sp.vy = -sp.vy * 0.32
        sp.vx = sp.vx * 0.45
        sp.spin = sp.spin * 0.35
      else
        sp.vy = 0
        sp.vx = 0
        sp.spin = 0
      end
    end

    if sp.spin ~= 0 then
      sp.anim_time = sp.anim_time + sp.spin * DT
      sp.anim_frame = ((math.floor(sp.anim_time) % SPLINTER_FRAMES) + SPLINTER_FRAMES) % SPLINTER_FRAMES
    end
  end

  local remaining = sp.life_max - sp.life
  if remaining < SPLINTER_FADE_TIME then
    sp.opacity = math.max(0, remaining / SPLINTER_FADE_TIME)
  end
end

function toggle_pause()
  local hut = find_hut()
  if hut == nil or hut.run_over then
    return
  end
  if hut.time_scale > 0 then
    hut.time_scale = 0
    hut.paused = true
  else
    hut.time_scale = 1
    hut.paused = false
  end
end

local function sync_levels_from_world()
  local nodes = find({ has = { "tree_node" } })
  if #nodes == 0 then
    return
  end
  for i = 1, #TREE_NODES do
    upgrade_levels[TREE_NODES[i].key] = 0
  end
  for i = 1, #nodes do
    local n = nodes[i]
    local idx = math.floor((n.node_id or 0) + 0.5)
    local def = TREE_NODES[idx]
    if def ~= nil then
      upgrade_levels[def.key] = math.floor((n.node_level or 0) + 0.5)
    end
  end
end

local function clamp_saved_int(val, min_v, max_v, fallback)
  if type(val) ~= "number" or val ~= val or val == math.huge or val == -math.huge then
    return fallback
  end
  local n = math.floor(val + 0.5)
  if n < min_v then
    return min_v
  end
  if max_v ~= nil and n > max_v then
    return max_v
  end
  return n
end

local function save_game_state(hut)
  if hut == nil then
    return
  end
  sync_levels_from_world()
  local saved_upgrades = {}
  for i = 1, #TREE_NODES do
    local key = TREE_NODES[i].key
    local lvl = upg(key)
    if lvl > 0 then
      saved_upgrades[key] = lvl
    end
  end
  save_progress({
    v = 1,
    level = math.max(1, math.floor((hut.level or 1) + 0.5)),
    highest_cleared_level = math.max(0, math.floor((hut.highest_cleared_level or 0) + 0.5)),
    coins = math.max(0, math.floor((hut.coins or 0) + 0.5)),
    fangs = math.max(0, math.floor((hut.fangs or 0) + 0.5)),
    best_score = math.max(0, math.floor((hut.best_score or 0) + 0.5)),
    runs_finished = math.max(0, math.floor((hut.runs_finished or 0) + 0.5)),
    upgrades = saved_upgrades,
  })
end

local function finish_run(hut)
  local run_score = math.floor(hut.level + 0.5) * 100 + math.floor(hut.wave + 0.5)
  local prev_best = math.floor(hut.best_score + 0.5)
  if hut.level == 1 and hut.wave == 1 and prev_best <= run_score and hut.run_wolves > 0 then
    award_coins(hut, math.max(0, TREE_NODES[1].costs[1] - hut.run_coins))
  end
  local finished = math.floor(hut.runs_finished + 0.5)
  local is_record = finished > 0 and run_score > prev_best
  if run_score > prev_best then
    hut.best_score = run_score
  end
  hut.runs_finished = finished + 1
  hut.new_record = is_record
  hut.run_over = true
  hut.run_lost = true
  hut.run_won = false
  hut.run_fang_won = false
  hut.defeat_anim_time = 0
  hut.display_run_coins = 0
  hut.display_run_wolves = 0
  save_game_state(hut)
  set_music(nil)
  play_sound("level_lose")
end

local function finish_level_victory(hut)
  local cleared = math.floor(hut.level + 0.5)
  local got_fang = false
  if cleared >= 1 and cleared <= 8 and cleared > math.floor((hut.highest_cleared_level or 0) + 0.5) then
    hut.highest_cleared_level = cleared
    hut.fangs = math.floor((hut.fangs or 0) + 0.5) + 1
    if cleared == 1 then
      award_coins(hut, FIRST_FANG_COINS)
    end
    got_fang = true
  end
  local run_score = cleared * 100 + WAVES_PER_LEVEL + 1
  local prev_best = math.floor(hut.best_score + 0.5)
  if run_score > prev_best then
    hut.best_score = run_score
  end
  hut.runs_finished = math.floor(hut.runs_finished + 0.5) + 1
  hut.cleared_level = cleared
  hut.level = cleared + 1
  hut.new_record = false
  hut.run_over = true
  hut.run_won = true
  hut.run_lost = false
  hut.run_fang_won = got_fang
  hut.fire_timer = 0
  hut.fire_tick = 0
  hut.stakes_stun_timer = 0
  TIER2.clear_wall_fires()
  hut.paused = false
  hut.time_scale = 1
  hut.defeat_anim_time = 0
  hut.display_run_coins = 0
  hut.display_run_wolves = 0

  local pig = find_pig()
  if pig ~= nil then
    pig.anim_time = -1
    pig.anim_frame = 0
    pig.target_wolf_id = 0
  end

  local c = find_cauldron()
  if c ~= nil then
    c.cauldron_hidden = true
    c.cauldron_ready = false
    c.cauldron_pouring = false
    c.cauldron_cooling = false
    c.cauldron_cd = 0
    c.cauldron_cd_sec = 0
    c.image = "cauldron_boiling"
    c.anim_frame = 0
  end
  set_cauldron_fx_visibility(0, 0, false)
  save_game_state(hut)

  set_music(nil)
  play_sound("level_win")
end

local function tick_defeat_countup(hut)
  local target_coins = math.floor(hut.run_coins + 0.5)
  local target_wolves = math.floor(hut.run_wolves + 0.5)
  if hut.defeat_anim_time >= DEFEAT_COUNTUP_DUR then
    hut.display_run_coins = target_coins
    hut.display_run_wolves = target_wolves
    return
  end
  hut.defeat_anim_time = math.min(DEFEAT_COUNTUP_DUR, hut.defeat_anim_time + DT)
  local u = hut.defeat_anim_time / DEFEAT_COUNTUP_DUR
  if u >= 1 then
    hut.display_run_coins = target_coins
    hut.display_run_wolves = target_wolves
  else
    local eased = 1 - (1 - u) * (1 - u)
    hut.display_run_coins = math.floor(target_coins * eased + 0.5)
    hut.display_run_wolves = math.floor(target_wolves * eased + 0.5)
  end
end

local function node_level_by_id(idx)
  local def = TREE_NODES[idx]
  if def == nil then
    return 0
  end
  return upg(def.key)
end

local function is_node_visible(idx)
  local def = TREE_NODES[idx]
  if def == nil then
    return false
  end
  if def.parent == 0 then
    return true
  end
  return node_level_by_id(def.parent) >= 1
end

local function node_coin_cost(def, level)
  if level >= def.max_level then
    return 0
  end
  return def.costs[level + 1] or def.costs[#def.costs]
end

local function node_fang_cost(def, level)
  if level >= def.max_level or not def.trophy then
    return 0
  end
  return 1
end

local function can_buy_node(def, level, coins, fangs)
  if level >= def.max_level then
    return false
  end
  return coins >= node_coin_cost(def, level) and fangs >= node_fang_cost(def, level)
end

local BRANCH_FRAMES = {
  center = {
    ready = "node_frame_center_ready",
    bought = "node_frame_center_ready",
    max = "node_frame_center_max",
  },
  house = {
    ready = "node_frame_house_ready",
    bought = "node_frame_house_bought",
    max = "node_frame_house_max",
  },
  cauldron = {
    ready = "node_frame_cauldron_ready",
    bought = "node_frame_cauldron_bought",
    max = "node_frame_cauldron_max",
  },
  slingshot = {
    ready = "node_frame_slingshot_ready",
    bought = "node_frame_slingshot_bought",
    max = "node_frame_slingshot_max",
  },
  loot = {
    ready = "node_frame_loot_ready",
    bought = "node_frame_loot_bought",
    max = "node_frame_loot_max",
  },
}

local function compute_node_frame(def, level, can_buy)
  if def.trophy then
    if level >= def.max_level then
      return "node_shield_max"
    end
    if can_buy then
      return "node_shield_ready"
    end
    return "node_shield_locked"
  end
  local frames = BRANCH_FRAMES[def.branch] or BRANCH_FRAMES.house
  if level >= def.max_level then
    return frames.max
  end
  if level > 0 then
    return can_buy and frames.ready or frames.bought
  end
  if can_buy then
    return frames.ready
  end
  return "node_frame_locked"
end

local function compute_node_halo(def, selected)
  if not selected then
    return ""
  end
  return def.trophy and "tree_halo_shield" or "tree_halo_circle"
end

local function update_tree_detail_card(hut, ui)
  if hut == nil or ui == nil then
    return
  end
  local sel_idx = math.floor((ui.sel_index or 1) + 0.5)
  if TREE_NODES[sel_idx] == nil or not is_node_visible(sel_idx) then
    sel_idx = 1
    ui.sel_index = 1
  end
  local def = TREE_NODES[sel_idx]
  local lvl = upg(def.key)
  local coins = math.floor((hut.coins or 0) + 0.5)
  local fangs = math.floor((hut.fangs or 0) + 0.5)
  local maxed = lvl >= def.max_level
  local can_buy = can_buy_node(def, lvl, coins, fangs)
  local coin_cost = node_coin_cost(def, lvl)
  local fang_cost = node_fang_cost(def, lvl)

  ui.sel_frame = compute_node_frame(def, lvl, can_buy)
  ui.sel_icon = def.icon
  ui.sel_title = def.title
  ui.sel_desc = def.desc
  ui.sel_level_text = maxed and "МАКС." or string.format("%d / %d", lvl, def.max_level)
  ui.sel_coin_cost = string.format("%d", coin_cost)
  ui.sel_fang_cost = string.format("%d", fang_cost)
  ui.sel_maxed = maxed
  ui.sel_can_buy = (not maxed) and can_buy
  ui.sel_cant_buy = (not maxed) and (not can_buy)
  ui.sel_cost_trophy = (not maxed) and (fang_cost > 0)
  ui.sel_cost_coins_only = (not maxed) and (fang_cost == 0)
end

local function update_fang_plaque_visibility(hut)
  if hut == nil then
    return
  end
  local fangs = math.floor((hut.fangs or 0) + 0.5)
  local show = fangs >= 1
  if not show then
    for i = 1, #TREE_NODES do
      if TREE_NODES[i].trophy and is_node_visible(i) then
        show = true
        break
      end
    end
  end
  hut.show_fangs = show
end

local function refresh_tree_objects(hut, ui)
  local coins = math.floor((hut.coins or 0) + 0.5)
  local fangs = math.floor((hut.fangs or 0) + 0.5)
  local sel_idx = ui ~= nil and math.floor((ui.sel_index or 1) + 0.5) or 1
  if TREE_NODES[sel_idx] == nil or not is_node_visible(sel_idx) then
    sel_idx = 1
    if ui ~= nil then
      ui.sel_index = 1
    end
  end

  local nodes = find({ has = { "tree_node" } })
  for i = 1, #nodes do
    local n = nodes[i]
    local idx = math.floor((n.node_id or 0) + 0.5)
    local def = TREE_NODES[idx]
    if def ~= nil then
      local lvl = upg(def.key)
      local vis = is_node_visible(idx)
      local can_buy = vis and can_buy_node(def, lvl, coins, fangs)
      n.node_level = lvl
      n.node_visible = vis
      n.node_frame = compute_node_frame(def, lvl, can_buy)
      n.node_halo = compute_node_halo(def, idx == sel_idx)
      n.node_icon = def.icon
      n.node_level_text = string.format("%d/%d", lvl, def.max_level)
    end
  end

  local links = find({ has = { "tree_link" } })
  for i = 1, #links do
    local l = links[i]
    local child_idx = math.floor((l.link_child_id or 0) + 0.5)
    if TREE_NODES[child_idx] ~= nil then
      l.link_visible = is_node_visible(child_idx)
      l.link_dashed = node_level_by_id(child_idx) == 0
    end
  end

  update_fang_plaque_visibility(hut)
  update_tree_detail_card(hut, ui)
end

local function ensure_tree_objects(hut, ui)
  local existing = find({ has = { "tree_node" } })
  if #existing > 0 then
    refresh_tree_objects(hut, ui)
    return
  end

  local coins = math.floor((hut.coins or 0) + 0.5)
  local fangs = math.floor((hut.fangs or 0) + 0.5)
  local sel_idx = ui ~= nil and math.floor((ui.sel_index or 1) + 0.5) or 1
  if TREE_NODES[sel_idx] == nil or not is_node_visible(sel_idx) then
    sel_idx = 1
    if ui ~= nil then
      ui.sel_index = 1
    end
  end

  for i = 1, #TREE_NODES do
    local def = TREE_NODES[i]
    if def.parent > 0 then
      local p = TREE_NODES[def.parent]
      local vis = is_node_visible(i)
      local lvl = upg(def.key)
      create({
        name = "связь_" .. def.key,
        tree_link = true,
        link_child_id = i,
        link_visible = vis,
        link_dashed = lvl == 0,
        from_x = p.x,
        from_y = p.y,
        to_x = def.x,
        to_y = def.y,
      })
    end
  end

  for i = 1, #TREE_NODES do
    local def = TREE_NODES[i]
    local lvl = upg(def.key)
    local vis = is_node_visible(i)
    local can_buy = vis and can_buy_node(def, lvl, coins, fangs)
    create({
      name = "узел_" .. def.key,
      tree_node = true,
      node_id = i,
      node_x = def.x,
      node_y = def.y,
      node_level = lvl,
      node_visible = vis,
      node_halo = compute_node_halo(def, i == sel_idx),
      node_frame = compute_node_frame(def, lvl, can_buy),
      node_icon = def.icon,
      node_level_text = string.format("%d/%d", lvl, def.max_level),
    })
  end

  update_fang_plaque_visibility(hut)
  update_tree_detail_card(hut, ui)
end

local function try_buy_node(idx)
  local hut = find_hut()
  local ui = find_tree_ui()
  if hut == nil or ui == nil then
    return
  end
  sync_levels_from_world()
  local def = TREE_NODES[idx]
  if def == nil or not is_node_visible(idx) then
    return
  end
  local lvl = upg(def.key)
  local coins = math.floor((hut.coins or 0) + 0.5)
  local fangs = math.floor((hut.fangs or 0) + 0.5)
  if not can_buy_node(def, lvl, coins, fangs) then
    return
  end

  local coin_cost = node_coin_cost(def, lvl)
  local fang_cost = node_fang_cost(def, lvl)
  hut.coins = coins - coin_cost
  hut.fangs = fangs - fang_cost
  upgrade_levels[def.key] = lvl + 1

  local new_max_hp = effective_hut_max_hp()
  if new_max_hp > hut.max_hp then
    hut.max_hp = new_max_hp
  end

  sync_hut_visuals(hut)
  play_sound("upgrade_buy")
  refresh_tree_objects(hut, ui)
  save_game_state(hut)
end

function on_enter_upgrades()
  local hut = find_hut()
  local ui = find_tree_ui()
  if hut == nil or ui == nil then
    return
  end
  sync_levels_from_world()
  ensure_tree_objects(hut, ui)
end

function click_tree_node(node)
  if node == nil or not node.node_visible then
    return
  end
  local hut = find_hut()
  local ui = find_tree_ui()
  if hut == nil or ui == nil then
    return
  end
  sync_levels_from_world()
  local idx = math.floor((node.node_id or 0) + 0.5)
  if TREE_NODES[idx] == nil or not is_node_visible(idx) then
    return
  end
  local current = math.floor((ui.sel_index or 1) + 0.5)
  if current == idx then
    try_buy_node(idx)
  else
    ui.sel_index = idx
    refresh_tree_objects(hut, ui)
  end
end

function buy_selected_upgrade()
  local ui = find_tree_ui()
  if ui == nil then
    return
  end
  local idx = math.floor((ui.sel_index or 1) + 0.5)
  try_buy_node(idx)
end

function restart_run()
  local hut = find_hut()
  if hut == nil then
    return
  end
  sync_levels_from_world()
  clear_battlefield()
  hut.hut_collapsing = false
  hut.run_over = false
  hut.run_lost = false
  hut.run_won = false
  hut.run_fang_won = false
  hut.new_record = false
  hut.paused = false
  hut.time_scale = 1
  hut.collapse_time = 0
  hut.defeat_anim_time = 0
  hut.regen_accum = 0
  hut.fire_timer = 0
  hut.fire_tick = 0
  hut.stakes_stun_timer = 0
  hut.run_coins = 0
  hut.run_wolves = 0
  hut.display_run_coins = 0
  hut.display_run_wolves = 0
  hut.anim_frame = 0
  hut.max_hp = effective_hut_max_hp()
  hut.hp = hut.max_hp
  sync_hut_hp_band(hut)
  set_hut_parts_visible(true)
  reset_bear_trap()
  sync_hut_visuals(hut)
  reset_cauldron()
  set_music("game")
  start_wave(hut, hut.level, 1)
end

local function apply_saved_state(hut, data)
  for i = 1, #TREE_NODES do
    upgrade_levels[TREE_NODES[i].key] = 0
  end
  if type(data.upgrades) == "table" then
    for i = 1, #TREE_NODES do
      local def = TREE_NODES[i]
      upgrade_levels[def.key] = clamp_saved_int(data.upgrades[def.key], 0, def.max_level, 0)
    end
    for i = 1, #TREE_NODES do
      local def = TREE_NODES[i]
      if def.parent > 0 and upg(TREE_NODES[def.parent].key) < 1 then
        upgrade_levels[def.key] = 0
      end
    end
  end
  hut.level = clamp_saved_int(data.level, 1, 99, 1)
  hut.highest_cleared_level = clamp_saved_int(data.highest_cleared_level, 0, 99, 0)
  hut.coins = clamp_saved_int(data.coins, 0, nil, 0)
  hut.fangs = clamp_saved_int(data.fangs, 0, 99, 0)
  hut.best_score = clamp_saved_int(data.best_score, 0, nil, 0)
  hut.runs_finished = clamp_saved_int(data.runs_finished, 0, nil, 0)
  ensure_tree_objects(hut, find_tree_ui())
  hut.max_hp = effective_hut_max_hp()
  hut.hp = hut.max_hp
  sync_hut_hp_band(hut)
  reset_bear_trap()
  sync_hut_visuals(hut)
  reset_cauldron()
  start_wave(hut, hut.level, 1)
end

function on_enter_game()
  local hut = find_hut()
  if hut == nil then
    return
  end
  if hut.reset_save then
    hut.reset_save = false
    hut.save_loaded = true
    clear_progress()
    for i = 1, #TREE_NODES do
      upgrade_levels[TREE_NODES[i].key] = 0
    end
    hut.level = 1
    hut.highest_cleared_level = 0
    hut.coins = 0
    hut.fangs = 0
    hut.best_score = 0
    hut.runs_finished = 0
    hut.max_hp = effective_hut_max_hp()
    hut.hp = hut.max_hp
    sync_hut_hp_band(hut)
    reset_bear_trap()
    sync_hut_visuals(hut)
    reset_cauldron()
    start_wave(hut, 1, 1)
    return
  end
  if not hut.save_loaded then
    hut.save_loaded = true
    local data = load_progress()
    if data ~= nil then
      if type(data) == "table" and data.v == 1 then
        apply_saved_state(hut, data)
        return
      end
      clear_progress()
    end
  end
  sync_levels_from_world()
  if hut.run_over then
    restart_run()
  elseif hut.hut_collapsing then
    sync_hut_visuals(hut)
    set_music(nil)
  else
    sync_hut_visuals(hut)
  end
end

function on_enter_game_settings()
  local hut = find_hut()
  if hut ~= nil and (hut.run_over or hut.hut_collapsing) then
    set_music(nil)
  end
end

function tick_hut(hut)
  if hut.level < 1 then
    sync_levels_from_world()
    reset_bear_trap()
    sync_hut_visuals(hut)
    start_wave(hut, 1, 1)
  end

  if hut.run_over then
    set_music(nil)
    tick_defeat_countup(hut)
    return
  end

  if hut.hut_collapsing then
    set_music(nil)
    hut.collapse_time = hut.collapse_time + DT
    local frame = math.floor(hut.collapse_time * HUT_COLLAPSE_FPS)
    if frame >= HUT_COLLAPSE_FRAMES then
      frame = HUT_COLLAPSE_FRAMES - 1
    end
    hut.anim_frame = frame

    if hut.collapse_time >= HUT_COLLAPSE_DUR + HUT_RUINS_HOLD_SEC then
      finish_run(hut)
    end
    return
  end

  if hut.hp <= 0 then
    start_hut_collapse(hut)
    return
  end

  if (hut.stakes_stun_timer or 0) > 0 then
    hut.stakes_stun_timer = math.max(0, hut.stakes_stun_timer - DT)
  end

  if (hut.fire_timer or 0) > 0 then
    if hut.wave_pause > 0 then
      hut.fire_timer = 0
      hut.fire_tick = 0
      TIER2.clear_wall_fires()
    else
      hut.fire_timer = math.max(0, hut.fire_timer - DT)
      hut.fire_tick = (hut.fire_tick or 0) + DT
      if hut.fire_tick >= TIER2.wall_fire_tick then
        hut.fire_tick = hut.fire_tick - TIER2.wall_fire_tick
        hut.hp = math.max(0, hut.hp - TIER2.wall_fire_tick_dmg)
        sync_hut_hp_band(hut)
        if hut.hp <= 0 then
          start_hut_collapse(hut)
          return
        end
      end
      if hut.fire_timer <= 0 then
        hut.fire_tick = 0
        TIER2.clear_wall_fires()
      end
    end
  end

  local battle_regen = upg("h6_battle_repair")
  if battle_regen > 0 and hut.hp < hut.max_hp then
    hut.regen_accum = (hut.regen_accum or 0) + battle_regen * 2.0 * DT
    if hut.regen_accum >= 1.0 then
      local heal = math.floor(hut.regen_accum)
      hut.regen_accum = hut.regen_accum - heal
      hut.hp = math.min(hut.max_hp, hut.hp + heal)
    end
  end
  sync_hut_hp_band(hut)

  if hut.wave_pause > 0 then
    hut.wave_pause = hut.wave_pause - DT
    if hut.wave_pause <= 0 then
      if hut.wave < hut.waves_total then
        local repair_lvl = upg("h2_wave_repair")
        if repair_lvl > 0 and hut.hp < hut.max_hp then
          local heal = math.floor(hut.max_hp * 0.15 * repair_lvl + 0.5)
          hut.hp = math.min(hut.max_hp, hut.hp + heal)
          sync_hut_hp_band(hut)
        end
        start_wave(hut, hut.level, hut.wave + 1)
      else
        finish_level_victory(hut)
      end
    end
    return
  end

  if hut.wave_remaining > 0 then
    hut.spawn_timer = hut.spawn_timer - DT
    if hut.spawn_timer <= 0 then
      local wolves = find({ has = { "wolf" } })
      if #wolves < MAX_WOLVES then
        local is_brute = should_spawn_brute(hut)
        spawn_wolf(hut, is_brute)
        hut.wave_remaining = hut.wave_remaining - 1
        if is_brute then
          hut.wave_brutes_remaining = math.max(0, math.floor((hut.wave_brutes_remaining or 0) + 0.5) - 1)
        end
        if hut.wave_remaining == 0 and math.floor((hut.wave_boss_remaining or 0) + 0.5) > 0 then
          hut.spawn_timer = 1.6
        else
          hut.spawn_timer = wave_spawn_interval(hut.level, hut.wave)
        end
      else
        hut.spawn_timer = 0.25
      end
    end
    return
  end

  local boss_rem = math.floor((hut.wave_boss_remaining or 0) + 0.5)
  if boss_rem > 0 then
    hut.spawn_timer = hut.spawn_timer - DT
    if hut.spawn_timer <= 0 then
      local wolves = find({ has = { "wolf" } })
      if #wolves < MAX_WOLVES then
        spawn_boss(hut)
        hut.wave_boss_remaining = boss_rem - 1
        hut.spawn_timer = 0.8
      else
        hut.spawn_timer = 0.25
      end
    end
    return
  end

  local live = find({ has = { "wolf" } })
  if #live == 0 then
    if hut.wave < hut.waves_total then
      hut.wave_pause = WAVE_PAUSE_SEC
    else
      hut.wave_pause = LEVEL_PAUSE_SEC
    end
  end
end

local function apply_boss_wind_hit(boss, hut, dmg_amount)
  if hut == nil or hut.hut_collapsing then
    return
  end
  hut.hp = math.max(0, hut.hp - dmg_amount)
  spawn_wind_straw(hut)
  sync_hut_hp_band(hut)
  if hut.hp <= 0 then
    start_hut_collapse(hut)
  end
end

local function tick_boss(boss, hut)
  if hut ~= nil and hut.hut_collapsing then
    if boss.hit_flash > 0 then
      boss.hit_flash = 0
      boss.opacity = 1
    end
    boss.show_bar = false
    boss.image = "boss_inhale"
    boss.anim_time = 0
    boss.anim_frame = 0
    return
  end

  if boss.hit_flash > 0 then
    boss.hit_flash = boss.hit_flash - DT
    if boss.hit_flash <= 0 then
      boss.hit_flash = 0
      boss.opacity = 1
    else
      boss.opacity = 0.62
    end
  end

  local state = boss.boss_state or "walk"
  if (boss.trap_hold_timer or 0) > 0 then
    if state == "scald" then
      boss.trap_hold_timer = 0
    else
      boss.trap_hold_timer = math.max(0, boss.trap_hold_timer - DT)
      return
    end
  end

  if state == "" or state == "walk" then
    local dx = boss.target_x - boss.position.x
    local dy = boss.target_y - boss.position.y
    local dist = math.sqrt(dx * dx + dy * dy)
    local step = boss.speed * DT
    if dist <= step + 0.08 then
      boss.position.x = boss.target_x
      boss.position.y = boss.target_y
      boss.boss_state = "inhale"
      boss.attacking = true
      boss.image = "boss_inhale"
      boss.anim_time = 0
      boss.anim_frame = 0
      boss.strike_done = 0
      play_sound("boss_inhale")
    else
      boss.position.x = boss.position.x + (dx / dist) * step
      boss.position.y = boss.position.y + (dy / dist) * step
      local cycle = BOSS_WALK_FRAMES / BOSS_WALK_FPS
      boss.anim_time = (boss.anim_time + DT) % cycle
      boss.anim_frame = math.floor(boss.anim_time * BOSS_WALK_FPS) % BOSS_WALK_FRAMES
    end
    return
  end

  if state == "inhale" then
    local dur = BOSS_INHALE_FRAMES / BOSS_INHALE_FPS
    boss.anim_time = boss.anim_time + DT
    if boss.anim_time >= dur then
      boss.boss_state = "blow"
      boss.attacking = true
      boss.image = "boss_blow"
      boss.anim_time = 0
      boss.anim_frame = 0
      boss.strike_done = 0
      play_sound("boss_blow")
    else
      local frame = math.floor(boss.anim_time * BOSS_INHALE_FPS)
      boss.anim_frame = math.min(BOSS_INHALE_FRAMES - 1, frame)
    end
    return
  end

  if state == "blow" then
    local dur = BOSS_BLOW_FRAMES / BOSS_BLOW_FPS
    boss.anim_time = boss.anim_time + DT
    if boss.anim_time >= dur then
      if boss.position.x > boss.target_x + 0.15 or math.abs(boss.position.y - boss.target_y) > 0.15 then
        boss.boss_state = "walk"
        boss.attacking = false
        boss.image = "boss_walk"
      else
        boss.boss_state = "inhale"
        boss.attacking = true
        boss.image = "boss_inhale"
        play_sound("boss_inhale")
      end
      boss.anim_time = 0
      boss.anim_frame = 0
      boss.strike_done = 0
      return
    end
    local frame = math.min(BOSS_BLOW_FRAMES - 1, math.floor(boss.anim_time * BOSS_BLOW_FPS))
    boss.anim_frame = frame
    local total_dmg = (boss.damage ~= nil and boss.damage > 0) and boss.damage or (WOLF_BASE_DAMAGE * 3)
    local first_half = math.floor(total_dmg / 2 + 0.5)
    if frame >= BOSS_BLOW_STRIKE_A and boss.strike_done == 0 then
      boss.strike_done = 1
      apply_boss_wind_hit(boss, hut, first_half)
    elseif frame >= BOSS_BLOW_STRIKE_B and boss.strike_done == 1 then
      boss.strike_done = 2
      apply_boss_wind_hit(boss, hut, math.max(1, total_dmg - first_half))
    end
    return
  end

  if state == "scald" then
    local dur = BOSS_SCALD_FRAMES / BOSS_SCALD_FPS
    boss.anim_time = boss.anim_time + DT
    if boss.anim_time >= dur then
      boss.boss_state = "walk"
      boss.attacking = false
      boss.image = "boss_walk"
      boss.anim_time = 0
      boss.anim_frame = 0
      boss.strike_done = 0
      return
    end
    local frame = math.min(BOSS_SCALD_FRAMES - 1, math.floor(boss.anim_time * BOSS_SCALD_FPS))
    boss.anim_frame = frame
    if frame >= BOSS_SCALD_HOP_START and frame < BOSS_SCALD_HOP_END then
      boss.position.x = math.min(BOSS_MAX_X, boss.position.x + BOSS_SCALD_HOP_SPEED * DT)
    end
  end
end

function tick_wolf(wolf)
  if wolf.hp <= 0 then
    kill_wolf(wolf)
    return
  end

  local hut = find_hut()
  if wolf.wolf_boss then
    tick_boss(wolf, hut)
    return
  end

  local run_frames, run_fps = TIER2.wolf_run_spec(wolf)
  local attack_frames, attack_fps, strike_frame, attack_img = TIER2.wolf_attack_spec(wolf)
  if hut ~= nil and hut.hut_collapsing then
    if wolf.hit_flash > 0 then
      wolf.hit_flash = 0
      wolf.opacity = 1
    end
    wolf.show_bar = false
    if wolf.attacking then
      if wolf.position.x > wolf.target_x then
        wolf.position.x = math.max(wolf.target_x, wolf.position.x - WOLF_RECOIL_RECOVER_SPEED * DT)
      end
      if wolf.anim_frame > 0 then
        local cycle = attack_frames / attack_fps
        local next_t = wolf.anim_time + DT
        if next_t >= cycle then
          wolf.anim_time = 0
          wolf.anim_frame = 0
        else
          wolf.anim_time = next_t
          wolf.anim_frame = math.floor(wolf.anim_time * attack_fps) % attack_frames
        end
      end
    else
      wolf.image = attack_img
      wolf.anim_time = 0
      wolf.anim_frame = 0
    end
    return
  end

  if wolf.hit_flash > 0 then
    wolf.hit_flash = wolf.hit_flash - DT
    if wolf.hit_flash <= 0 then
      wolf.hit_flash = 0
      wolf.opacity = 1
    else
      wolf.opacity = 0.62
    end
  end

  if (wolf.trap_hold_timer or 0) > 0 then
    wolf.trap_hold_timer = math.max(0, wolf.trap_hold_timer - DT)
    return
  end

  if not wolf.attacking then
    local dx = wolf.target_x - wolf.position.x
    local dy = wolf.target_y - wolf.position.y
    local dist = math.sqrt(dx * dx + dy * dy)
    local step = wolf.speed * DT

    if dist <= step + 0.08 then
      wolf.position.x = wolf.target_x
      wolf.position.y = wolf.target_y
      wolf.attacking = true
      wolf.image = attack_img
      wolf.anim_time = 0
      wolf.anim_frame = 0
      wolf.strike_done = 0
    else
      wolf.position.x = wolf.position.x + (dx / dist) * step
      wolf.position.y = wolf.position.y + (dy / dist) * step

      local cycle = run_frames / run_fps
      wolf.anim_time = (wolf.anim_time + DT) % cycle
      wolf.anim_frame = math.floor(wolf.anim_time * run_fps) % run_frames
    end
  else
    if wolf.position.x > wolf.target_x then
      wolf.position.x = math.max(wolf.target_x, wolf.position.x - WOLF_RECOIL_RECOVER_SPEED * DT)
    end

    local cycle = attack_frames / attack_fps
    local next_t = wolf.anim_time + DT
    if next_t >= cycle then
      next_t = next_t - cycle
      wolf.strike_done = 0
    end
    wolf.anim_time = next_t
    local frame = math.floor(wolf.anim_time * attack_fps) % attack_frames
    wolf.anim_frame = frame

    if frame >= strike_frame and wolf.strike_done == 0 then
      wolf.strike_done = 1
      if hut ~= nil and not hut.hut_collapsing then
        local wolf_dmg = (wolf.damage ~= nil and wolf.damage > 0) and wolf.damage or WOLF_BASE_DAMAGE
        local first_ram = wolf.wolf_rammer and wolf.ram_charged == true
        if first_ram then
          wolf.ram_charged = false
          wolf_dmg = math.floor(wolf_dmg * TIER2.rammer_first_hit_mult + 0.5)
          hut.stakes_stun_timer = math.max(hut.stakes_stun_timer or 0, TIER2.rammer_stakes_stun_sec)
          local trap = find_bear_trap()
          if trap ~= nil and upg("t2_trap") > 0 and (trap.trap_state or "open") == "open" and (trap.trap_hold_wolf_id or 0) == 0 then
            trap.trap_armed = false
            trap.trap_state = "closing"
            trap.trap_bite_done = 1
            trap.trap_hold_wolf_id = 0
            trap.anim_time = 0
            trap.anim_frame = 1
            play_sound("trap_snap")
          end
        end
        local spikes = upg("h4_door_spikes")
        wolf_dmg = math.floor(wolf_dmg * (1 - spikes * 0.1) + 0.5)
        hut.hp = math.max(0, hut.hp - wolf_dmg)
        spawn_splinters(wolf)
        if first_ram then
          spawn_splinters(wolf)
        end
        if wolf.wolf_torch and not wolf.torch_doused and hut.hp > 0 then
          TIER2.ignite_hut_wall(hut)
        end
        sync_hut_hp_band(hut)
        if wolf.wolf_brute or wolf.wolf_rammer then
          play_sound("hut_hit_heavy")
        elseif wolf.wolf_torch and not wolf.torch_doused then
          play_sound("hut_hit_fire")
        else
          play_sound("hut_hit")
        end
        if spikes > 0 and wolf.hp > 0 then
          wolf.hp = wolf.hp - DEFENSE.spike_damage[spikes]
          wolf.show_bar = true
          wolf.hit_flash = 0.10
          if wolf.hp <= 0 then
            kill_wolf(wolf)
          end
        end
        if hut.hp <= 0 then
          start_hut_collapse(hut)
        end
      end
    end
  end
end

function tick_wolf_dying(wolf)
  local death_frames, death_fps = TIER2.wolf_death_spec(wolf)
  wolf.anim_time = wolf.anim_time + DT
  local frame = math.floor(wolf.anim_time * death_fps)
  if frame >= death_frames - 1 then
    wolf.anim_frame = death_frames - 1
    wolf.wolf_dying = false
    wolf.wolf_corpse = true
    wolf.layer = LAYER_CORPSE
    return
  end
  if frame >= 9 then
    wolf.layer = LAYER_CORPSE
  end
  wolf.anim_frame = frame
end

function tick_wolf_shadow(shadow)
  local owner = find_shadow_owner(shadow.owner_id)
  if owner == nil then
    delete(shadow)
    return
  end
  local boss = owner.wolf_boss == true
  local brute = owner.wolf_brute == true
  local w0 = boss and 2.70 or (brute and 2.25 or 1.65)
  local w1 = boss and 4.10 or (brute and 3.30 or 2.40)
  local h0 = boss and 0.84 or (brute and 0.72 or 0.54)
  local h1 = boss and 0.92 or (brute and 0.78 or 0.56)
  local ox0 = boss and -0.70 or (brute and -0.45 or -0.18)
  local ox1 = boss and -0.35 or (brute and -0.35 or -0.42)
  local oy0 = boss and 0.48 or 0.45
  local oy1 = boss and 0.48 or 0.46
  local op0 = boss and 0.68 or 0.65
  local death_frames = TIER2.wolf_death_spec(owner)
  if owner.wolf_dying then
    local t = math.min(1, math.max(0, owner.anim_frame / (death_frames - 1)))
    shadow.size.x = w0 + (w1 - w0) * t
    shadow.size.y = h0 + (h1 - h0) * t
    shadow.position.x = owner.position.x + ox0 + (ox1 - ox0) * t
    shadow.position.y = owner.position.y + oy0 + (oy1 - oy0) * t
    shadow.opacity = op0 - (op0 - 0.50) * t
    return
  end
  if owner.wolf_corpse then
    shadow.size.x = w1
    shadow.size.y = h1
    shadow.position.x = owner.position.x + ox1
    shadow.position.y = owner.position.y + oy1
    shadow.opacity = 0.50
    shadow.wolf_shadow = false
    shadow.corpse_shadow = true
    return
  end
  shadow.size.x = w0
  shadow.size.y = h0
  shadow.position.x = owner.position.x + ox0
  shadow.position.y = owner.position.y + oy0
end

local function wolf_aim_y(w)
  if w.wolf_boss then
    return w.position.y - 1.55
  elseif w.wolf_brute then
    return w.position.y - 1.10
  end
  return w.position.y - 0.55
end

local function spawn_crit_popup(cx, cy)
  create({
    name = "крит",
    position = { cx - 1.1, cy - 0.32 },
    size = { 2.2, 0.64 },
    layer = LAYER_POPUP,
    crit_popup = true,
    vy = -1.65,
    life = 0,
    life_max = 0.62,
  })
end

local function launch_stone(target_wolf, sx, sy, bounces, dmg_override, is_bounce, is_crit, is_down, is_arrow, pierce_left, pierced_a, pierced_b)
  local ox = sx or LAUNCH_X
  local oy = sy or LAUNCH_Y
  local tx = 22.0
  local ty = 9.5
  local wid = 0
  if target_wolf ~= nil then
    tx = target_wolf.position.x + 0.55
    ty = wolf_aim_y(target_wolf)
    wid = target_wolf.wolf_id
  end
  local dx = tx - ox
  local dy = ty - oy
  local dist = math.sqrt(dx * dx + dy * dy)
  local down_flag = is_down == true
  local arrow_flag = is_arrow == true
  local speed = arrow_flag and DEFENSE.arrow_speed or STONE_SPEED
  local min_dur = arrow_flag and ((is_bounce or down_flag) and 0.09 or 0.14) or ((is_bounce or down_flag) and 0.14 or 0.20)
  local dur = math.max(min_dur, dist / speed)
  local initial_bounces = bounces
  if initial_bounces == nil then
    initial_bounces = (not arrow_flag and upg("p1_4_bounce") > 0) and 1 or 0
  end
  local stone_dmg = dmg_override or (arrow_flag and DEFENSE.weapon_damage() or effective_stone_damage())
  local crit_flag = is_crit == true
  local sz = arrow_flag
    and (crit_flag and DEFENSE.arrow_crit_size or DEFENSE.arrow_size)
    or (crit_flag and (STONE_SIZE * 1.35) or STONE_SIZE)
  local arc_h = arrow_flag
    and (down_flag and 0.08 or (is_bounce and 0.06 or (0.42 + math.abs(dx) * 0.02)))
    or (down_flag and math.min(0.18, math.max(0.04, math.abs(dx) * 0.04)) or (0.75 + math.abs(dx) * 0.045))
  local start_frame = arrow_flag and DEFENSE.arrow_frame(dx, dy, arc_h, 0) or 0

  create({
    name = arrow_flag and "стрела" or "камень",
    position = { ox - sz / 2, oy - sz / 2 },
    size = { sz, sz },
    image = arrow_flag and "arrow" or "stone",
    layer = LAYER_STONE,
    stone = true,
    is_arrow = arrow_flag,
    is_bounce = is_bounce == true,
    is_down_shot = down_flag,
    is_crit = crit_flag,
    anim_frame = start_frame,
    damage = stone_dmg,
    target_wolf_id = wid,
    bounces_left = arrow_flag and 0 or initial_bounces,
    pierce_left = arrow_flag and math.max(0, math.floor((pierce_left or 0) + 0.5)) or 0,
    pierced_a = math.max(0, math.floor((pierced_a or 0) + 0.5)),
    pierced_b = math.max(0, math.floor((pierced_b or 0) + 0.5)),
    start_x = ox,
    start_y = oy,
    target_x = tx,
    target_y = ty,
    flight_t = 0,
    flight_dur = dur,
  })
end

function DEFENSE.find_pierce_target(origin_x, origin_y, hit_id, pa, pb)
  local wolves = find({ has = { "wolf" } })
  local best = nil
  local best_score = 1e9
  for i = 1, #wolves do
    local w = wolves[i]
    local wid = math.floor((w.wolf_id or 0) + 0.5)
    if w.hp > 0 and wid ~= hit_id and wid ~= pa and wid ~= pb and w.position.x < 35.5 then
      local wx = w.position.x + 0.55
      local wy = wolf_aim_y(w)
      local dx = wx - origin_x
      local dy = math.abs(wy - origin_y)
      if dx >= -0.8 and dx <= DEFENSE.arrow_pierce_range and dy <= DEFENSE.arrow_pierce_dy then
        local score = math.max(0, dx) + dy * 1.4
        if score < best_score then
          best_score = score
          best = w
        end
      end
    end
  end
  return best
end

local function find_bounce_target(origin_x, origin_y, exclude_id, max_range)
  local wolves = find({ has = { "wolf" } })
  local best = nil
  local best_d2 = max_range * max_range
  for i = 1, #wolves do
    local w = wolves[i]
    if w.hp > 0 and w.wolf_id ~= exclude_id and w.position.x < 35.5 then
      local dx = (w.position.x + 0.55) - origin_x
      local dy = (w.position.y - 0.55) - origin_y
      local d2 = dx * dx + dy * dy
      if d2 <= best_d2 then
        best_d2 = d2
        best = w
      end
    end
  end
  return best
end

local function launch_pig_volley(pig, primary_target)
  pig.shot_count = math.floor((pig.shot_count or 0) + 0.5) + 1
  local has_bow = upg("p1_5_bow") > 0
  local crit_lvl = math.min(#DEFENSE.crit_every, math.max(0, math.floor(upg("p1_3_crit") + 0.5)))
  local is_crit = crit_lvl > 0 and (pig.shot_count % DEFENSE.crit_every[crit_lvl] == 0)
  local base_dmg = DEFENSE.weapon_damage()
  local primary_dmg = is_crit and (base_dmg * 2) or base_dmg
  local down_stance = (pig.pig_stance == "down")
  local sx = has_bow
    and (down_stance and DEFENSE.bow_down_launch_x or DEFENSE.bow_far_launch_x)
    or (down_stance and DEFENSE.pig_down_launch_x or LAUNCH_X)
  local sy = has_bow
    and (down_stance and DEFENSE.bow_down_launch_y or DEFENSE.bow_far_launch_y)
    or (down_stance and DEFENSE.pig_down_launch_y or LAUNCH_Y)
  local primary_down = down_stance and primary_target ~= nil and not primary_target.wolf_boss and (primary_target.attacking or primary_target.position.x <= DEFENSE.pig_close_max_x + 1.0)
  local pierce_n = has_bow and math.max(0, math.floor(upg("p1_7_pierce") + 0.5)) or 0
  launch_stone(primary_target, sx, sy, nil, primary_dmg, false, is_crit, primary_down, has_bow, pierce_n, 0, 0)
  if not has_bow then
    return
  end
  local extra_count = math.min(2, math.max(0, math.floor(upg("p1_8_multi") + 0.5)))
  if extra_count <= 0 then
    return
  end
  local dmg_map = incoming_damage_by_wolf()
  local primary_id = primary_target ~= nil and primary_target.wolf_id or 0
  local wolves = find({ has = { "wolf" } })
  local extras = {}
  for i = 1, #wolves do
    local w = wolves[i]
    if w.wolf_id ~= primary_id and w.position.x < 35.2 and needs_more_hits(w, dmg_map) then
      extras[#extras + 1] = w
    end
  end
  table.sort(extras, function(a, b)
    return wolf_target_better(a, b, dmg_map)
  end)
  for i = 1, math.min(extra_count, #extras) do
    local extra_down = down_stance and not extras[i].wolf_boss and (extras[i].attacking or extras[i].position.x <= DEFENSE.pig_close_max_x + 1.0)
    launch_stone(extras[i], sx, sy, 0, base_dmg, false, false, extra_down, true, pierce_n, 0, 0)
  end
end

function tick_pig(pig)
  local hut = find_hut()
  if hut ~= nil and (hut.hut_collapsing or hut.run_over) then
    return
  end

  local has_bow = upg("p1_5_bow") > 0
  local img_up = has_bow and "pig_bow_shoot" or "pig_shoot"
  local img_lean = has_bow and "pig_bow_lean" or "pig_lean"
  local img_down = has_bow and "pig_bow_shoot_down" or "pig_shoot_down"
  local layer_up = has_bow and DEFENSE.pig_layer_down or DEFENSE.pig_layer_up
  local lean_frames = has_bow and DEFENSE.bow_lean_frames or DEFENSE.pig_lean_frames
  local lean_base_fps = has_bow and DEFENSE.bow_lean_fps or DEFENSE.pig_lean_fps

  local stance = pig.pig_stance or "up"
  if stance == "" then
    stance = "up"
    pig.pig_stance = "up"
  end

  if stance == "leaning_down" then
    local lean_fps = lean_base_fps * (1 + upg("p1_2_band") * 0.18)
    local total = lean_frames / lean_fps
    pig.image = img_lean
    pig.layer = DEFENSE.pig_layer_down
    pig.anim_time = (pig.anim_time or 0) + DT
    if pig.anim_time >= total then
      pig.pig_stance = "down"
      pig.image = img_down
      pig.anim_time = -1
      pig.anim_frame = 0
      pig.shoot_cooldown = 0
      return
    end
    pig.anim_frame = math.min(lean_frames - 1, math.floor(pig.anim_time * lean_fps))
    return
  end

  if stance == "standing_up" then
    local lean_fps = lean_base_fps * (1 + upg("p1_2_band") * 0.18)
    local total = lean_frames / lean_fps
    pig.image = img_lean
    pig.layer = DEFENSE.pig_layer_down
    pig.anim_time = (pig.anim_time or 0) + DT
    if pig.anim_time >= total then
      pig.pig_stance = "up"
      pig.image = img_up
      pig.layer = layer_up
      pig.anim_time = -1
      pig.anim_frame = 0
      pig.shoot_cooldown = 0
      return
    end
    local step = math.min(lean_frames - 1, math.floor(pig.anim_time * lean_fps))
    pig.anim_frame = (lean_frames - 1) - step
    return
  end

  local is_down = (stance == "down")
  if pig.anim_time < 0 then
    pig.anim_frame = 0
    pig.image = is_down and img_down or img_up
    pig.layer = is_down and DEFENSE.pig_layer_down or layer_up
    if pig.shoot_cooldown > 0 then
      pig.shoot_cooldown = pig.shoot_cooldown - DT
      return
    end
    local target = pick_pig_target(pig)
    if target == nil then
      if is_down then
        pig.pig_stance = "standing_up"
        pig.image = img_lean
        pig.layer = DEFENSE.pig_layer_down
        pig.anim_time = 0
        pig.anim_frame = lean_frames - 1
      end
      return
    end
    local want_down = not target.wolf_boss and (target.attacking or target.position.x <= DEFENSE.pig_close_max_x)
    if want_down and not is_down then
      pig.pig_stance = "leaning_down"
      pig.image = img_lean
      pig.layer = DEFENSE.pig_layer_down
      pig.anim_time = 0
      pig.anim_frame = 0
      pig.target_wolf_id = target.wolf_id
      return
    elseif not want_down and is_down then
      pig.pig_stance = "standing_up"
      pig.image = img_lean
      pig.layer = DEFENSE.pig_layer_down
      pig.anim_time = 0
      pig.anim_frame = lean_frames - 1
      pig.target_wolf_id = target.wolf_id
      return
    end
    pig.anim_time = 0
    pig.stretch_played = 0
    pig.shot_fired = 0
    pig.target_wolf_id = target.wolf_id
    pig.anim_frame = 0
    return
  end

  pig.image = is_down and img_down or img_up
  pig.layer = is_down and DEFENSE.pig_layer_down or layer_up
  local frames = has_bow
    and (is_down and DEFENSE.bow_down_frames or DEFENSE.bow_far_frames)
    or (is_down and DEFENSE.pig_down_frames or PIG_SHOOT_FRAMES)
  local shoot_fps = effective_pig_shoot_fps() * (frames / PIG_SHOOT_FRAMES)
  local stretch_f = has_bow
    and (is_down and DEFENSE.bow_down_stretch_frame or DEFENSE.bow_far_stretch_frame)
    or (is_down and DEFENSE.pig_down_stretch_frame or PIG_STRETCH_FRAME)
  local release_f = has_bow
    and (is_down and DEFENSE.bow_down_release_frame or DEFENSE.bow_far_release_frame)
    or (is_down and DEFENSE.pig_down_release_frame or PIG_RELEASE_FRAME)
  local total = frames / shoot_fps
  pig.anim_time = pig.anim_time + DT
  if pig.anim_time >= total then
    pig.anim_time = -1
    pig.anim_frame = 0
    pig.shoot_cooldown = effective_pig_cooldown()
    return
  end

  local frame = math.floor(pig.anim_time * shoot_fps)
  if frame >= frames then
    frame = frames - 1
  end
  pig.anim_frame = frame

  if frame >= stretch_f and pig.stretch_played == 0 then
    pig.stretch_played = 1
    if pick_pig_target(pig) ~= nil then
      play_sound(has_bow and "bow_draw" or "slingshot_stretch")
    end
  end

  if frame >= release_f and pig.shot_fired == 0 then
    pig.shot_fired = 1
    local target = pick_pig_target(pig)
    if target ~= nil then
      pig.target_wolf_id = target.wolf_id
      launch_pig_volley(pig, target)
      play_sound(has_bow and "bow_shoot" or "slingshot_shoot")
    end
  end
end

function tick_stone(st)
  local target = find_wolf_by_id(st.target_wolf_id)
  if target ~= nil then
    st.target_x = target.position.x + 0.55
    st.target_y = wolf_aim_y(target)
  end

  st.flight_t = st.flight_t + DT
  local u = st.flight_t / st.flight_dur
  if u >= 1 then
    local hut = find_hut()
    local collapsing = hut ~= nil and (hut.hut_collapsing or hut.run_over)
    if not collapsing and target ~= nil and target.hp > 0 then
      local raw_dmg = (st.damage ~= nil and st.damage > 0) and st.damage or (st.is_arrow and DEFENSE.weapon_damage() or effective_stone_damage())
      local bypass_armor = (st.is_crit == true) or (st.is_arrow == true and upg("p1_7_pierce") > 0)
      local dmg = raw_dmg * TIER2.armor_damage_mult(target, bypass_armor)
      target.hp = target.hp - dmg
      target.show_bar = true
      if st.is_crit then
        target.hit_flash = 0.18
        play_sound("crit_hit")
        spawn_crit_popup(st.target_x, st.target_y - 0.55)
      else
        target.hit_flash = 0.12
        play_sound("wolf_hit")
      end
      if not st.is_bounce and (target.trap_hold_timer or 0) <= 0 then
        local push_mult = 1.0
        if target.wolf_boss then
          push_mult = 0.0
        elseif target.wolf_brute then
          push_mult = 0.5
        end
        if push_mult > 0 then
          local delta_x = target.attacking and 0.08 or 0.22
          local next_x = target.position.x + delta_x * push_mult
          if target.wolf_boss then
            next_x = math.min(BOSS_MAX_X, next_x)
          end
          target.position.x = next_x
        end
      end
      local bounces = math.floor((st.bounces_left or 0) + 0.5)
      local pleft = math.floor((st.pierce_left or 0) + 0.5)
      local pa = math.floor((st.pierced_a or 0) + 0.5)
      local pb = math.floor((st.pierced_b or 0) + 0.5)
      local hit_id = math.floor((target.wolf_id or 0) + 0.5)
      local hit_x = st.target_x
      local hit_y = st.target_y
      if target.hp <= 0 then
        kill_wolf(target)
      end
      if st.is_arrow then
        if pleft > 0 then
          local next_w = DEFENSE.find_pierce_target(hit_x, hit_y, hit_id, pa, pb)
          if next_w ~= nil then
            local next_pa = pa > 0 and pa or hit_id
            local next_pb = (pa > 0 and pb == 0) and hit_id or pb
            launch_stone(next_w, hit_x, hit_y, 0, DEFENSE.weapon_damage(), true, false, false, true, pleft - 1, next_pa, next_pb)
          end
        end
      elseif bounces > 0 then
        local bounce_lvl = upg("p1_4_bounce")
        if bounce_lvl > 0 then
          local idx = math.min(#BOUNCE_DAMAGE_MULT, bounce_lvl)
          local next_w = find_bounce_target(hit_x, hit_y, hit_id, BOUNCE_MAX_RANGE[idx])
          if next_w ~= nil then
            local bounce_dmg = effective_stone_damage() * BOUNCE_DAMAGE_MULT[idx]
            launch_stone(next_w, hit_x, hit_y, 0, bounce_dmg, true)
          end
        end
      end
    end
    delete(st)
    return
  end

  local x = st.start_x + (st.target_x - st.start_x) * u
  local y = st.start_y + (st.target_y - st.start_y) * u
  local dist = math.abs(st.target_x - st.start_x)
  local arc_h = st.is_arrow
    and (st.is_down_shot and 0.08 or (st.is_bounce and 0.06 or (0.42 + dist * 0.02)))
    or (st.is_down_shot and math.min(0.18, math.max(0.04, dist * 0.04)) or (0.75 + dist * 0.045))
  local arc = 4 * u * (1 - u) * arc_h
  local sz = st.size.x > 0 and st.size.x or STONE_SIZE
  st.position.x = x - sz / 2
  st.position.y = y - arc - sz / 2
  if st.is_arrow then
    st.anim_frame = DEFENSE.arrow_frame(st.target_x - st.start_x, st.target_y - st.start_y, arc_h, u)
  end
end

local function spawn_steam_puff(cx, cy, base_size, rise_speed, life_max, start_opacity)
  local active = find({ has = { "steam_puff" } })
  if #active >= MAX_STEAM then
    return
  end
  local sz = base_size * (0.86 + fx_rand() * 0.28)
  local w0 = sz * 0.86
  local h0 = sz * 0.82
  local vx = 0.14 + (fx_rand() - 0.42) * 0.48
  local vy = -rise_speed * (0.88 + fx_rand() * 0.26)
  create({
    name = "пар",
    position = { cx - w0 / 2, cy - h0 / 2 },
    size = { w0, h0 },
    image = "steam_puff",
    opacity = start_opacity * 0.35,
    layer = LAYER_STEAM,
    steam_puff = true,
    vx = vx,
    vy = vy,
    life = 0,
    life_max = life_max,
    start_size_x = sz,
    start_size_y = sz,
    hit_flash = start_opacity,
    anim_frame = 0,
  })
end

local function spawn_water_drop(cx, cy, vx, vy, sz, ground_y, life_max)
  local active = find({ has = { "water_drop" } })
  if #active >= MAX_DROPS then
    return
  end
  local spin_mag = 14.0 + fx_rand() * 12.0
  local spin = (fx_rand() < 0.5) and spin_mag or -spin_mag
  local start_frame = math.floor(fx_rand() * DROP_FRAMES) % DROP_FRAMES
  create({
    name = "капля",
    position = { cx - sz / 2, cy - sz / 2 },
    size = { sz, sz },
    image = "water_drop",
    opacity = 1,
    layer = LAYER_DROP,
    water_drop = true,
    vx = vx,
    vy = vy,
    spin = spin,
    life = 0,
    life_max = life_max,
    ground_y = ground_y,
    anim_time = start_frame,
    anim_frame = start_frame,
  })
end

local function spawn_bonus_popup(cx, cy, coins)
  create({
    name = "бонус",
    position = { cx - 1.6, cy - 0.36 },
    size = { 3.2, 0.72 },
    layer = LAYER_POPUP,
    bonus_popup = true,
    bonus_coins = coins,
    vy = -1.35,
    life = 0,
    life_max = 1.15,
  })
end

local function apply_cauldron_hit(cauldron)
  local hut = find_hut()
  if hut ~= nil and (hut.fire_timer or 0) > 0 then
    hut.fire_timer = 0
    hut.fire_tick = 0
    TIER2.clear_wall_fires()
    for i = 1, #TIER2.wall_fire_spots do
      local s = TIER2.wall_fire_spots[i]
      spawn_steam_puff(s.x, s.y - 0.15, 0.92, 1.55, 0.85, 0.90)
    end
  end
  local wolves = find({ has = { "wolf" } })
  local hit_wolves = {}
  local base_sum = 0
  local splash_lvl = upg("k3_splash")
  local siege_lvl = upg("k6_siege_cauldron")
  local max_x = CAULDRON_HIT_MAX_X + splash_lvl * 1.2 + siege_lvl * 1.6
  local min_y = CAULDRON_HIT_MIN_Y - splash_lvl * 0.5 - siege_lvl * 0.6
  local max_y = CAULDRON_HIT_MAX_Y + splash_lvl * 0.6 + siege_lvl * 0.8

  for i = 1, #wolves do
    local w = wolves[i]
    if w.hp > 0
      and w.position.x <= max_x
      and w.position.y >= min_y
      and w.position.y <= max_y
    then
      hit_wolves[#hit_wolves + 1] = w
      base_sum = base_sum + (w.reward or WOLF_BASE_REWARD)
    end
  end

  local hit_count = #hit_wolves
  local kill_count = 0
  local sum_x = 0
  local sum_y = 0
  local dmg = effective_cauldron_damage()
  for i = 1, hit_count do
    local w = hit_wolves[i]
    local boss_interrupt = w.wolf_boss and (w.boss_state == "inhale" or (w.boss_state == "blow" and (w.strike_done or 0) < 2))
    local hit_dmg = boss_interrupt and math.floor(dmg * 1.5 + 0.5) or dmg
    sum_x = sum_x + w.position.x + 0.65
    sum_y = sum_y + w.position.y - 1.1
    w.hp = w.hp - hit_dmg
    w.show_bar = true
    w.hit_flash = 0.22
    spawn_steam_puff(w.position.x + 0.6, w.position.y - 0.5, 0.85, 1.35, 0.78, 0.85)
    if w.wolf_torch and not w.torch_doused then
      w.torch_doused = true
      spawn_steam_puff(w.position.x - 0.15, w.position.y - 1.35, 0.72, 1.45, 0.75, 0.90)
    end
    if boss_interrupt then
      spawn_steam_puff(w.position.x + 0.6, w.position.y - 1.9, 1.15, 1.65, 0.92, 0.95)
    end
    if w.hp <= 0 then
      kill_wolf(w)
      kill_count = kill_count + 1
    elseif boss_interrupt then
      w.trap_hold_timer = 0
      w.boss_state = "scald"
      w.image = "boss_scald"
      w.attacking = false
      w.anim_time = 0
      w.anim_frame = 0
      w.strike_done = 0
    elseif w.wolf_boss then
      if (w.trap_hold_timer or 0) <= 0 and (w.boss_state == "walk" or w.boss_state == "") then
        w.position.x = math.min(BOSS_MAX_X, w.position.x + 0.45)
      end
    elseif (w.trap_hold_timer or 0) <= 0 then
      if w.attacking then
        w.position.x = w.position.x + 0.55
      else
        w.position.x = w.position.x + 0.75
      end
    end
  end

  if cauldron ~= nil and kill_count > 0 then
    local heat_lvl = upg("k5_crowd_heat")
    if heat_lvl > 0 then
      cauldron.cauldron_cd_max = math.max(0.6, effective_cauldron_cooldown() - kill_count * 0.75 * heat_lvl)
    end
  end

  if hit_count >= 2 and hut ~= nil then
    local rate = 0.5 + upg("e2_wall_rush") * 0.25
    local extra_coins = math.floor(base_sum * rate * (hit_count - 1) + 0.5)
    if extra_coins > 0 then
      award_coins(hut, extra_coins)
      spawn_bonus_popup(sum_x / hit_count, sum_y / hit_count - 0.5, extra_coins)
    end
  end

  for _ = 1, 12 do
    local dx = (fx_rand() - 0.5) * 3.6
    local sx = CAULDRON_SPLASH_X + dx * 0.55
    local sy = CAULDRON_SPLASH_Y - 0.2 + (fx_rand() - 0.5) * 0.4
    local vx = dx * 1.45 + (fx_rand() - 0.5) * 1.4
    local vy = -(3.2 + fx_rand() * 3.8)
    local sz = 0.28 + fx_rand() * 0.20
    local gy = CAULDRON_SPLASH_Y + 0.35 + (fx_rand() - 0.5) * 0.65
    spawn_water_drop(sx, sy, vx, vy, sz, gy, 0.42 + fx_rand() * 0.22)
  end

  for _ = 1, 5 do
    local sx = CAULDRON_SPLASH_X + (fx_rand() - 0.5) * 3.2
    local sy = CAULDRON_SPLASH_Y - 0.25 + (fx_rand() - 0.5) * 0.65
    spawn_steam_puff(sx, sy, 0.88, 1.4, 0.88 + fx_rand() * 0.25, 0.78)
  end
end

function use_cauldron()
  local hut = find_hut()
  if hut ~= nil and (hut.paused or hut.time_scale <= 0 or hut.hut_collapsing or hut.run_over) then
    return
  end
  local c = find_cauldron()
  if c == nil or not c.cauldron_ready then
    return
  end
  c.cauldron_ready = false
  c.cauldron_pouring = true
  c.cauldron_cooling = false
  c.pour_time = 0
  c.pour_hit_done = 0
  c.anim_frame = 0
  c.image = "cauldron_pour"
  set_cauldron_fx_visibility(0, 0, false)
end

function tick_cauldron(c)
  local hut = find_hut()
  if hut ~= nil and (hut.hut_collapsing or hut.run_over) then
    return
  end

  local boil = find_cauldron_boil()
  local steam = find_cauldron_steam()

  if c.cauldron_pouring then
    if c.pour_time == 0 then
      play_sound("cauldron_pour")
    end
    if boil ~= nil and boil.opacity ~= 0 then
      boil.opacity = 0
    end
    if steam ~= nil and steam.opacity ~= 0 then
      steam.opacity = 0
    end
    c.pour_time = c.pour_time + DT

    local frame = math.floor(c.pour_time * CAULDRON_POUR_FPS)
    if frame >= CAULDRON_POUR_FRAMES then
      frame = CAULDRON_POUR_FRAMES - 1
    end
    c.anim_frame = frame

    if c.pour_time >= CAULDRON_IMPACT_TIME and c.pour_hit_done == 0 then
      c.pour_hit_done = 1
      c.cauldron_cd_max = effective_cauldron_cooldown()
      apply_cauldron_hit(c)
    end

    if c.pour_time >= CAULDRON_POUR_DUR then
      local cd_next = c.cauldron_cd_max > 0 and c.cauldron_cd_max or effective_cauldron_cooldown()
      c.cauldron_pouring = false
      c.cauldron_cooling = true
      c.image = "cauldron_empty"
      c.anim_frame = 0
      c.cauldron_cd = cd_next
      c.cauldron_cd_max = cd_next
      c.cauldron_cd_sec = math.ceil(cd_next)
      c.cauldron_charge = 0
      c.steam_timer = 0.5
      if boil ~= nil then
        boil.image = "cauldron_fill"
        boil.anim_frame = 0
        boil.anim_time = 0
        boil.opacity = 1
      end
    end
    return
  end

  if c.cauldron_cooling then
    local cd_max = c.cauldron_cd_max > 0 and c.cauldron_cd_max or CAULDRON_COOLDOWN
    c.cauldron_cd = math.max(0, c.cauldron_cd - DT)
    c.cauldron_cd_sec = math.max(1, math.ceil(c.cauldron_cd))
    c.cauldron_charge = cd_max - c.cauldron_cd

    if c.cauldron_cd <= 0 then
      c.cauldron_cooling = false
      c.cauldron_ready = true
      c.cauldron_cd_sec = 0
      c.cauldron_charge = cd_max
      c.image = "cauldron_boiling"
      if boil ~= nil then
        boil.image = "cauldron_boil"
        boil.opacity = 1
        boil.anim_time = 0
        boil.anim_frame = 0
      end
      if steam ~= nil then
        steam.opacity = CAULDRON_STEAM_OPACITY
        advance_loop_anim(steam, CAULDRON_STEAM_FRAMES, CAULDRON_STEAM_FPS)
      end
      c.steam_timer = 0.25
      c.boil_sound_timer = 0
      for _ = 1, 3 do
        spawn_steam_puff(
          CAULDRON_RIM_X + (fx_rand() - 0.5) * 0.85,
          CAULDRON_RIM_Y - 0.25,
          0.74,
          1.15,
          1.15,
          0.86
        )
      end
    else
      local progress = math.max(0, math.min(1, 1 - c.cauldron_cd / cd_max))
      local fill_frame = math.min(CAULDRON_FILL_FRAMES - 1, math.floor(progress * CAULDRON_FILL_FRAMES))
      if boil ~= nil then
        boil.image = "cauldron_fill"
        if boil.opacity ~= 1 then
          boil.opacity = 1
        end
        boil.anim_frame = fill_frame
      end

      if c.cauldron_cd <= CAULDRON_WARMUP_SEC then
        local warm = 1 - c.cauldron_cd / CAULDRON_WARMUP_SEC
        if steam ~= nil then
          steam.opacity = warm * 0.58
          advance_loop_anim(steam, CAULDRON_STEAM_FRAMES, CAULDRON_STEAM_FPS * 0.75)
        end

        c.steam_timer = c.steam_timer - DT
        if c.steam_timer <= 0 then
          c.steam_timer = 0.56
          spawn_steam_puff(
            CAULDRON_PUFF_X + (fx_rand() - 0.5) * 0.65,
            CAULDRON_PUFF_Y + 0.35,
            0.56,
            0.95,
            1.05,
            0.58
          )
        end
      elseif steam ~= nil and steam.opacity ~= 0 then
        steam.opacity = 0
      end
    end
    return
  end

  if c.cauldron_ready then
    if boil ~= nil then
      boil.image = "cauldron_boil"
      if boil.opacity ~= 1 then
        boil.opacity = 1
      end
      advance_loop_anim(boil, CAULDRON_BOIL_FRAMES, CAULDRON_BOIL_FPS)
    end
    if steam ~= nil then
      if steam.opacity ~= CAULDRON_STEAM_OPACITY then
        steam.opacity = CAULDRON_STEAM_OPACITY
      end
      advance_loop_anim(steam, CAULDRON_STEAM_FRAMES, CAULDRON_STEAM_FPS)
    end

    c.steam_timer = c.steam_timer - DT
    if c.steam_timer <= 0 then
      c.steam_timer = 0.44 + fx_rand() * 0.26
      spawn_steam_puff(
        CAULDRON_PUFF_X + (fx_rand() - 0.5) * 0.72,
        CAULDRON_PUFF_Y + (fx_rand() - 0.5) * 0.24,
        0.68,
        0.92,
        1.30 + fx_rand() * 0.36,
        0.84
      )
    end

    c.boil_sound_timer = c.boil_sound_timer - DT
    if c.boil_sound_timer <= 0 then
      c.boil_sound_timer = CAULDRON_BOIL_SOUND_INTERVAL
      play_sound("cauldron_boil")
    end
  end
end

function tick_steam_puff(p)
  p.life = p.life + DT
  if p.life >= p.life_max then
    delete(p)
    return
  end
  local u = p.life / p.life_max
  local frame = math.floor(u * STEAM_PUFF_FRAMES)
  if frame >= STEAM_PUFF_FRAMES then
    frame = STEAM_PUFF_FRAMES - 1
  end
  p.anim_frame = frame

  local prev_cx = p.position.x + p.size.x / 2
  local prev_cy = p.position.y + p.size.y / 2
  local sway = math.sin(p.life * 3.8 + p.start_size_x * 11) * 0.32
  local breeze = 0.34 * u
  local rise_damp = 1 - 0.36 * u
  local nx = prev_cx + (p.vx + breeze + sway) * DT
  local ny = prev_cy + p.vy * rise_damp * DT
  local eased = 1 - (1 - u) * (1 - u)
  local scale_x = 0.86 + 0.52 * eased
  local scale_y = 0.82 + 0.58 * eased
  local nw = p.start_size_x * scale_x
  local nh = p.start_size_y * scale_y
  p.size.x = nw
  p.size.y = nh
  p.position.x = nx - nw / 2
  p.position.y = ny - nh / 2

  local base_op = p.hit_flash > 0 and p.hit_flash or 0.84
  if u < 0.14 then
    p.opacity = base_op * (0.35 + 0.65 * (u / 0.14))
  elseif u > 0.78 then
    p.opacity = base_op * math.max(0, 1 - (u - 0.78) / 0.22)
  else
    p.opacity = base_op
  end
end

function tick_water_drop(d)
  d.life = d.life + DT
  if d.life >= d.life_max then
    delete(d)
    return
  end
  d.vy = d.vy + DROP_GRAVITY * DT
  d.position.x = d.position.x + d.vx * DT
  d.position.y = d.position.y + d.vy * DT

  local bottom = d.position.y + d.size.y
  if bottom >= d.ground_y and d.vy > 0 then
    d.position.y = d.ground_y - d.size.y
    d.vy = -d.vy * 0.24
    d.vx = d.vx * 0.55
    if math.abs(d.vy) < 1.2 then
      d.vy = 0
      d.vx = 0
    end
  end

  d.anim_time = d.anim_time + d.spin * DT
  d.anim_frame = ((math.floor(d.anim_time) % DROP_FRAMES) + DROP_FRAMES) % DROP_FRAMES

  local rem = d.life_max - d.life
  if rem < 0.14 then
    d.opacity = math.max(0, rem / 0.14)
  end
end

function tick_bonus_popup(b)
  b.life = b.life + DT
  if b.life >= b.life_max then
    delete(b)
    return
  end
  b.position.y = b.position.y + b.vy * DT
  b.vy = b.vy * 0.94
end

function tick_crit_popup(p)
  p.life = p.life + DT
  if p.life >= p.life_max then
    delete(p)
    return
  end
  p.position.y = p.position.y + p.vy * DT
  p.vy = p.vy * 0.92
end

function tick_wall_fire(f)
  local hut = find_hut()
  if hut == nil or hut.hut_collapsing or hut.run_over or (hut.fire_timer or 0) <= 0 then
    delete(f)
    return
  end
  advance_loop_anim(f, TIER2.wall_fire_frames, TIER2.wall_fire_fps)
  if hut.fire_timer < 0.45 then
    f.opacity = math.max(0.15, hut.fire_timer / 0.45)
  elseif f.opacity ~= 1 then
    f.opacity = 1
  end
end

function tick_stakes(stakes)
  local hut = find_hut()
  if hut == nil or hut.hut_collapsing or hut.run_over then
    return
  end
  local lvl = math.min(#DEFENSE.stake_damage, math.max(0, math.floor(upg("t1_stakes") + 0.5)))
  if lvl <= 0 then
    if stakes.opacity ~= 0 then
      stakes.opacity = 0
    end
    return
  end
  local img = DEFENSE.stake_images[lvl]
  if stakes.image ~= img then
    stakes.image = img
  end
  if (hut.stakes_stun_timer or 0) > 0 then
    if stakes.opacity ~= 0.42 then
      stakes.opacity = 0.42
    end
    return
  end
  if stakes.opacity ~= 1 then
    stakes.opacity = 1
  end

  stakes.stake_sound_cd = math.max(0, (stakes.stake_sound_cd or 0) - DT)
  local dmg = DEFENSE.stake_damage[lvl]
  local wolves = find({ has = { "wolf" } })
  for i = 1, #wolves do
    local w = wolves[i]
    if w.hp > 0 and not w.wolf_boss then
      local cd = math.max(0, (w.stake_cd or 0) - DT)
      local in_stakes = w.attacking or w.position.x <= w.target_x + DEFENSE.stake_range_extra
      if in_stakes and cd <= 0 then
        w.stake_cd = DEFENSE.stake_interval
        w.hp = w.hp - dmg * TIER2.armor_damage_mult(w, false)
        w.show_bar = true
        w.hit_flash = 0.12
        if stakes.stake_sound_cd <= 0 then
          stakes.stake_sound_cd = DEFENSE.stake_sound_interval
          play_sound("wolf_hit")
        end
        if w.hp <= 0 then
          kill_wolf(w)
        end
      else
        w.stake_cd = cd
      end
    end
  end
end

local function trap_target_priority(w)
  if w.wolf_boss then
    return 3
  elseif w.wolf_brute then
    return 2
  end
  return 1
end

function tick_bear_trap(trap)
  local hut = find_hut()
  if hut == nil or hut.hut_collapsing or hut.run_over then
    return
  end
  local trap_front = find({ has = { "bear_trap_front" } })[1]
  local lvl = math.min(#DEFENSE.trap_damage, math.max(0, math.floor(upg("t2_trap") + 0.5)))
  if lvl <= 0 then
    if trap.opacity ~= 0 then
      trap.opacity = 0
    end
    if trap_front ~= nil and trap_front.opacity ~= 0 then
      trap_front.opacity = 0
    end
    return
  end
  local back_sheet = DEFENSE.trap_back_images[lvl]
  if trap.image ~= back_sheet then
    trap.image = back_sheet
  end
  if trap.opacity ~= 1 then
    trap.opacity = 1
  end
  trap.layer = DEFENSE.trap_layer_back

  local st = trap.trap_state or "open"
  if st == "" then
    st = "open"
    trap.trap_state = "open"
  end

  if st == "closing" then
    trap.trap_armed = false
    trap.anim_time = (trap.anim_time or 0) + DT
    local steps = DEFENSE.trap_frames - 1
    local ratio = trap.anim_time / DEFENSE.trap_close_dur
    local frame = math.min(DEFENSE.trap_frames - 1, 1 + math.floor(ratio * steps))
    trap.anim_frame = frame

    local hold_id = math.floor((trap.trap_hold_wolf_id or 0) + 0.5)
    local held = hold_id > 0 and find_wolf_by_id(hold_id) or nil
    if frame >= DEFENSE.trap_impact_frame and (trap.trap_bite_done or 0) == 0 then
      trap.trap_bite_done = 1
      play_sound("trap_snap")
      if held ~= nil and held.hp > 0 then
        held.hp = held.hp - DEFENSE.trap_damage[lvl]
        held.show_bar = true
        held.hit_flash = 0.20
        if held.hp <= 0 then
          kill_wolf(held)
          held = nil
        end
      end
    end

    if trap.anim_time >= DEFENSE.trap_close_dur then
      trap.anim_frame = DEFENSE.trap_frames - 1
      trap.anim_time = 0
      if held ~= nil and held.hp > 0 and (held.trap_hold_timer or 0) > 0 and not (held.wolf_boss and held.boss_state == "scald") then
        trap.trap_state = "closed"
      else
        trap.trap_hold_wolf_id = 0
        trap.trap_state = "cooldown"
        trap.trap_cd = DEFENSE.trap_rearm_cd[lvl]
      end
    end
  elseif st == "closed" then
    trap.trap_armed = false
    trap.anim_frame = DEFENSE.trap_frames - 1
    local hold_id = math.floor((trap.trap_hold_wolf_id or 0) + 0.5)
    local held = hold_id > 0 and find_wolf_by_id(hold_id) or nil
    if held == nil or (held.trap_hold_timer or 0) <= 0 or (held.wolf_boss and held.boss_state == "scald") then
      trap.trap_hold_wolf_id = 0
      trap.trap_state = "cooldown"
      trap.trap_cd = DEFENSE.trap_rearm_cd[lvl]
    end
  elseif st == "cooldown" then
    trap.trap_armed = false
    trap.anim_frame = DEFENSE.trap_frames - 1
    trap.trap_cd = math.max(0, (trap.trap_cd or 0) - DT)
    if trap.trap_cd <= 0 then
      trap.trap_state = "opening"
      trap.anim_time = 0
      trap.anim_frame = DEFENSE.trap_frames - 2
    end
  elseif st == "opening" then
    trap.trap_armed = false
    trap.anim_time = (trap.anim_time or 0) + DT
    local steps = DEFENSE.trap_frames - 1
    local ratio = trap.anim_time / DEFENSE.trap_open_dur
    local step = math.min(steps - 1, math.floor(ratio * steps))
    trap.anim_frame = math.max(0, (DEFENSE.trap_frames - 2) - step)
    if trap.anim_time >= DEFENSE.trap_open_dur then
      trap.trap_state = "open"
      trap.anim_frame = 0
      trap.anim_time = 0
      trap.trap_armed = true
      trap.trap_cd = DEFENSE.trap_arm_settle
    end
  else
    trap.anim_frame = 0
    trap.trap_armed = true
    if (trap.trap_cd or 0) > 0 then
      trap.trap_cd = math.max(0, trap.trap_cd - DT)
    else
      local wolves = find({ has = { "wolf" } })
      local best = nil
      local best_prio = 0
      for i = 1, #wolves do
        local w = wolves[i]
        if w.hp > 0
          and (w.trap_hold_timer or 0) <= 0
          and not (w.wolf_boss and w.boss_state == "scald")
        then
          local ox = w.wolf_boss and DEFENSE.trap_boss_paw_offset_x or DEFENSE.trap_paw_offset_x
          local oy = w.wolf_boss and DEFENSE.trap_boss_paw_offset_y or DEFENSE.trap_paw_offset_y
          local paw_x = w.position.x + ox
          local paw_y = w.position.y + oy
          if paw_x >= DEFENSE.trap_paw_min_x
            and paw_x <= DEFENSE.trap_paw_max_x
            and paw_y >= DEFENSE.trap_paw_min_y
            and paw_y <= DEFENSE.trap_paw_max_y
          then
            local prio = trap_target_priority(w)
            if best == nil or prio > best_prio or (prio == best_prio and w.position.x < best.position.x) then
              best = w
              best_prio = prio
            end
          end
        end
      end

      if best ~= nil then
        trap.trap_armed = false
        trap.trap_state = "closing"
        trap.trap_bite_done = 0
        trap.anim_time = 0
        trap.anim_frame = 1

        local hold_dur = (best.wolf_boss and DEFENSE.trap_boss_hold_dur[lvl] or DEFENSE.trap_hold_dur[lvl]) + DEFENSE.trap_close_dur
        best.trap_hold_timer = hold_dur
        trap.trap_hold_wolf_id = best.wolf_id
        if not best.wolf_boss then
          local paw_x = best.position.x + DEFENSE.trap_paw_offset_x
          local paw_y = best.position.y + DEFENSE.trap_paw_offset_y
          local clamped_paw_x = math.max(DEFENSE.trap_clamp_paw_min_x, math.min(DEFENSE.trap_clamp_paw_max_x, paw_x))
          local clamped_paw_y = math.max(DEFENSE.trap_clamp_paw_min_y, math.min(DEFENSE.trap_clamp_paw_max_y, paw_y))
          best.position.x = clamped_paw_x - DEFENSE.trap_paw_offset_x
          best.position.y = clamped_paw_y - DEFENSE.trap_paw_offset_y
        end
      end
    end
  end

  if trap_front ~= nil then
    local front_sheet = DEFENSE.trap_front_images[lvl]
    if trap_front.image ~= front_sheet then
      trap_front.image = front_sheet
    end
    trap_front.anim_frame = trap.anim_frame
    trap_front.layer = DEFENSE.trap_layer_front
    if trap_front.opacity ~= 1 then
      trap_front.opacity = 1
    end
  end
end
