local DT = 1 / 60

local WOLF_RUN_FRAMES = 15
local WOLF_RUN_FPS = 15
local WOLF_ATTACK_FRAMES = 14
local WOLF_ATTACK_FPS = 14
local WOLF_DEATH_FRAMES = 16
local WOLF_DEATH_FPS = 18
local WOLF_STRIKE_FRAME = 6
local WOLF_DAMAGE = 5
local WOLF_MAX_HP = 3
local WOLF_BASE_REWARD = 5
local WOLF_REWARD_PER_LEVEL = 2
local MAX_WOLVES = 10
local WAVES_PER_LEVEL = 5
local WAVE_PAUSE_SEC = 2.0
local LEVEL_PAUSE_SEC = 2.6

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
local CAULDRON_BOIL_SOUND_INTERVAL = 0.95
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

local SPLINTER_FRAMES = 12
local SPLINTER_GRAVITY = 19.5
local SPLINTER_FADE_TIME = 0.24
local MAX_SPLINTERS = 40
local WOLF_RECOIL_RECOVER_SPEED = 0.65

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
  c.opacity = 1
  c.cauldron_ready = true
  c.cauldron_pouring = false
  c.cauldron_cooling = false
  c.cauldron_cd = 0
  c.cauldron_cd_max = CAULDRON_COOLDOWN
  c.cauldron_cd_sec = 0
  c.cauldron_charge = CAULDRON_COOLDOWN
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

local function set_hut_parts_visible(visible)
  local pig = find_pig()
  if pig ~= nil then
    pig.opacity = visible and 1 or 0
    pig.anim_time = -1
    pig.anim_frame = 0
    pig.stretch_played = 0
    pig.shot_fired = 0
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

local function start_hut_collapse(hut)
  if hut == nil or hut.hut_collapsing then
    return
  end
  hut.hut_collapsing = true
  hut.collapse_time = 0
  hut.anim_frame = 0
  hut.image = "straw_hut_collapse"
  hut.hp = 0
  sync_hut_hp_band(hut)
  set_hut_parts_visible(false)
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

local function kill_wolf(wolf)
  if wolf == nil or not wolf.wolf then
    return
  end
  local hut = find_hut()
  if hut ~= nil then
    local reward = wolf.reward or WOLF_BASE_REWARD
    if reward > 0 then
      hut.coins = hut.coins + reward
      hut.run_coins = hut.run_coins + reward
    end
    hut.run_wolves = hut.run_wolves + 1
  end
  wolf.wolf = false
  wolf.attacking = false
  wolf.show_bar = false
  wolf.wolf_dying = true
  wolf.image = "wolf_death"
  wolf.anim_frame = 0
  wolf.anim_time = 0
  wolf.hit_flash = 0
  wolf.opacity = 1
  wolf.layer = LAYER_WOLF
end

local function incoming_damage_by_wolf()
  local stones = find({ has = { "stone" } })
  local dmg = {}
  for i = 1, #stones do
    local wid = stones[i].target_wolf_id
    if wid ~= nil and wid > 0 then
      local key = math.floor(wid + 0.5)
      dmg[key] = (dmg[key] or 0) + STONE_DAMAGE
    end
  end
  return dmg
end

local function needs_more_hits(wolf, dmg_map)
  if wolf == nil or wolf.hp <= 0 then
    return false
  end
  local key = math.floor(wolf.wolf_id + 0.5)
  return wolf.hp - (dmg_map[key] or 0) > 0
end

local function find_closest_wolf(dmg_map)
  local wolves = find({ has = { "wolf" } })
  local best = nil
  local best_x = 1e9
  for i = 1, #wolves do
    local w = wolves[i]
    if w.position.x < 35.2 and w.position.x < best_x and needs_more_hits(w, dmg_map) then
      best_x = w.position.x
      best = w
    end
  end
  return best
end

local function pick_pig_target(pig)
  local dmg_map = incoming_damage_by_wolf()
  local current = find_wolf_by_id(pig.target_wolf_id)
  if needs_more_hits(current, dmg_map) then
    return current
  end
  return find_closest_wolf(dmg_map)
end

local function wave_wolf_count(level, wave)
  return 2 + wave + (level - 1) * 2
end

local function wave_wolf_hp(level)
  return WOLF_MAX_HP + math.floor((level - 1) / 2)
end

local function wave_wolf_reward(level)
  return WOLF_BASE_REWARD + (level - 1) * WOLF_REWARD_PER_LEVEL
end

local function wave_spawn_interval(level, wave)
  local base = math.max(0.65, 2.15 - (wave - 1) * 0.14 - (level - 1) * 0.10)
  return base * (0.85 + math.random() * 0.30)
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
    "bonus_popup",
  }
  for t = 1, #tags do
    local list = find({ has = { tags[t] } })
    for i = 1, #list do
      delete(list[i])
    end
  end
end

local function start_wave(hut, level, wave)
  hut.level = level
  hut.wave = wave
  hut.waves_total = WAVES_PER_LEVEL
  hut.wave_remaining = wave_wolf_count(level, wave)
  hut.wave_pause = 0
  hut.spawn_timer = 0.35
end

local function spawn_wolf(hut)
  local id = hut.next_id
  hut.next_id = id + 1
  local max_hp = wave_wolf_hp(hut.level)
  local reward = wave_wolf_reward(hut.level)

  local start_x = 36.8
  local start_y = 6.5 + math.random() * 8.8
  local along = math.random()
  local wall_x = 11.70 + along * 2.25
  local wall_y = 9.63 - along * 0.80
  local depth = math.random() * 0.22
  local target_x = wall_x + 0.40 + depth * 0.75
  local target_y = wall_y - 0.66 + depth * 0.65
  local spd = 3.4 + math.random() * 0.9
  local phase = math.random() * (WOLF_RUN_FRAMES / WOLF_RUN_FPS)

  create({
    name = "волк",
    position = { start_x, start_y },
    size = { 1.3, 0.8 },
    image = "wolf_run",
    layer = LAYER_WOLF,
    wolf = true,
    wolf_id = id,
    hp = max_hp,
    max_hp = max_hp,
    reward = reward,
    speed = spd,
    target_x = target_x,
    target_y = target_y,
    anim_frame = 0,
    anim_time = phase,
    hit_flash = 0,
    strike_done = 0,
  })

  create({
    name = "тень_волка",
    position = { start_x - 0.2, start_y + 0.45 },
    size = { 1.65, 0.54 },
    image = "cauldron_shadow",
    opacity = 0.65,
    layer = 20,
    wolf_shadow = true,
    owner_id = id,
  })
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

local function finish_run(hut)
  local run_score = math.floor(hut.level + 0.5) * 100 + math.floor(hut.wave + 0.5)
  local prev_best = math.floor(hut.best_score + 0.5)
  local finished = math.floor(hut.runs_finished + 0.5)
  local is_record = finished > 0 and run_score > prev_best
  if run_score > prev_best then
    hut.best_score = run_score
  end
  hut.runs_finished = finished + 1
  hut.new_record = is_record
  hut.run_over = true
  hut.defeat_anim_time = 0
  hut.display_run_coins = 0
  hut.display_run_wolves = 0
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

function restart_run()
  local hut = find_hut()
  if hut == nil then
    return
  end
  clear_battlefield()
  hut.hut_collapsing = false
  hut.run_over = false
  hut.new_record = false
  hut.paused = false
  hut.time_scale = 1
  hut.collapse_time = 0
  hut.defeat_anim_time = 0
  hut.run_coins = 0
  hut.run_wolves = 0
  hut.display_run_coins = 0
  hut.display_run_wolves = 0
  hut.anim_frame = 0
  hut.image = "straw_hut"
  hut.hp = hut.max_hp
  sync_hut_hp_band(hut)
  set_hut_parts_visible(true)
  reset_cauldron()
  start_wave(hut, hut.level, 1)
end

function on_enter_game()
  local hut = find_hut()
  if hut ~= nil and hut.run_over then
    restart_run()
  end
end

function tick_hut(hut)
  if hut.level < 1 then
    start_wave(hut, 1, 1)
  end

  if hut.run_over then
    tick_defeat_countup(hut)
    return
  end

  if hut.hut_collapsing then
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
  sync_hut_hp_band(hut)

  if hut.wave_pause > 0 then
    hut.wave_pause = hut.wave_pause - DT
    if hut.wave_pause <= 0 then
      if hut.wave < hut.waves_total then
        start_wave(hut, hut.level, hut.wave + 1)
      else
        clear_battlefield()
        reset_cauldron()
        hut.hp = hut.max_hp
        sync_hut_hp_band(hut)
        start_wave(hut, hut.level + 1, 1)
      end
    end
    return
  end

  if hut.wave_remaining > 0 then
    hut.spawn_timer = hut.spawn_timer - DT
    if hut.spawn_timer <= 0 then
      local wolves = find({ has = { "wolf" } })
      if #wolves < MAX_WOLVES then
        spawn_wolf(hut)
        hut.wave_remaining = hut.wave_remaining - 1
        hut.spawn_timer = wave_spawn_interval(hut.level, hut.wave)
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

function tick_wolf(wolf)
  if wolf.hp <= 0 then
    kill_wolf(wolf)
    return
  end

  local hut = find_hut()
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
        local cycle = WOLF_ATTACK_FRAMES / WOLF_ATTACK_FPS
        local next_t = wolf.anim_time + DT
        if next_t >= cycle then
          wolf.anim_time = 0
          wolf.anim_frame = 0
        else
          wolf.anim_time = next_t
          wolf.anim_frame = math.floor(wolf.anim_time * WOLF_ATTACK_FPS) % WOLF_ATTACK_FRAMES
        end
      end
    else
      wolf.image = "wolf_attack"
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

  if not wolf.attacking then
    local dx = wolf.target_x - wolf.position.x
    local dy = wolf.target_y - wolf.position.y
    local dist = math.sqrt(dx * dx + dy * dy)
    local step = wolf.speed * DT

    if dist <= step + 0.08 then
      wolf.position.x = wolf.target_x
      wolf.position.y = wolf.target_y
      wolf.attacking = true
      wolf.image = "wolf_attack"
      wolf.anim_time = 0
      wolf.anim_frame = 0
      wolf.strike_done = 0
    else
      wolf.position.x = wolf.position.x + (dx / dist) * step
      wolf.position.y = wolf.position.y + (dy / dist) * step

      local cycle = WOLF_RUN_FRAMES / WOLF_RUN_FPS
      wolf.anim_time = (wolf.anim_time + DT) % cycle
      wolf.anim_frame = math.floor(wolf.anim_time * WOLF_RUN_FPS) % WOLF_RUN_FRAMES
    end
  else
    if wolf.position.x > wolf.target_x then
      wolf.position.x = math.max(wolf.target_x, wolf.position.x - WOLF_RECOIL_RECOVER_SPEED * DT)
    end

    local cycle = WOLF_ATTACK_FRAMES / WOLF_ATTACK_FPS
    local next_t = wolf.anim_time + DT
    if next_t >= cycle then
      next_t = next_t - cycle
      wolf.strike_done = 0
    end
    wolf.anim_time = next_t
    local frame = math.floor(wolf.anim_time * WOLF_ATTACK_FPS) % WOLF_ATTACK_FRAMES
    wolf.anim_frame = frame

    if frame >= WOLF_STRIKE_FRAME and wolf.strike_done == 0 then
      wolf.strike_done = 1
      if hut ~= nil and not hut.hut_collapsing then
        hut.hp = math.max(0, hut.hp - WOLF_DAMAGE)
        spawn_splinters(wolf)
        sync_hut_hp_band(hut)
        play_sound("hut_hit")
        if hut.hp <= 0 then
          start_hut_collapse(hut)
        end
      end
    end
  end
end

function tick_wolf_dying(wolf)
  wolf.anim_time = wolf.anim_time + DT
  local frame = math.floor(wolf.anim_time * WOLF_DEATH_FPS)
  if frame >= WOLF_DEATH_FRAMES - 1 then
    wolf.anim_frame = WOLF_DEATH_FRAMES - 1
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
  if owner.wolf_dying then
    local t = math.min(1, math.max(0, owner.anim_frame / (WOLF_DEATH_FRAMES - 1)))
    local sw = 1.65 + (2.40 - 1.65) * t
    local sh = 0.54 + (0.56 - 0.54) * t
    shadow.size.x = sw
    shadow.size.y = sh
    shadow.position.x = owner.position.x - 0.18 - 0.24 * t
    shadow.position.y = owner.position.y + 0.45 + 0.01 * t
    shadow.opacity = 0.65 - 0.15 * t
    return
  end
  if owner.wolf_corpse then
    shadow.size.x = 2.40
    shadow.size.y = 0.56
    shadow.position.x = owner.position.x - 0.42
    shadow.position.y = owner.position.y + 0.46
    shadow.opacity = 0.50
    shadow.wolf_shadow = false
    shadow.corpse_shadow = true
    return
  end
  shadow.position.x = owner.position.x - 0.18
  shadow.position.y = owner.position.y + 0.45
end

local function launch_stone(target_wolf)
  local tx = 22.0
  local ty = 9.5
  local wid = 0
  if target_wolf ~= nil then
    tx = target_wolf.position.x + 0.55
    ty = target_wolf.position.y - 0.55
    wid = target_wolf.wolf_id
  end
  local dx = tx - LAUNCH_X
  local dy = ty - LAUNCH_Y
  local dist = math.sqrt(dx * dx + dy * dy)
  local dur = math.max(0.20, dist / STONE_SPEED)

  create({
    name = "камень",
    position = { LAUNCH_X - STONE_SIZE / 2, LAUNCH_Y - STONE_SIZE / 2 },
    size = { STONE_SIZE, STONE_SIZE },
    image = "stone",
    layer = LAYER_STONE,
    stone = true,
    target_wolf_id = wid,
    start_x = LAUNCH_X,
    start_y = LAUNCH_Y,
    target_x = tx,
    target_y = ty,
    flight_t = 0,
    flight_dur = dur,
  })
end

function tick_pig(pig)
  local hut = find_hut()
  if hut ~= nil and hut.hut_collapsing then
    return
  end

  if pig.anim_time < 0 then
    pig.anim_frame = 0
    if pig.shoot_cooldown > 0 then
      pig.shoot_cooldown = pig.shoot_cooldown - DT
      return
    end
    local target = pick_pig_target(pig)
    if target ~= nil then
      pig.anim_time = 0
      pig.stretch_played = 0
      pig.shot_fired = 0
      pig.target_wolf_id = target.wolf_id
      pig.anim_frame = 0
    end
    return
  end

  local total = PIG_SHOOT_FRAMES / PIG_SHOOT_FPS
  pig.anim_time = pig.anim_time + DT
  if pig.anim_time >= total then
    pig.anim_time = -1
    pig.anim_frame = 0
    pig.shoot_cooldown = PIG_COOLDOWN
    return
  end

  local frame = math.floor(pig.anim_time * PIG_SHOOT_FPS)
  if frame >= PIG_SHOOT_FRAMES then
    frame = PIG_SHOOT_FRAMES - 1
  end
  pig.anim_frame = frame

  if frame >= PIG_STRETCH_FRAME and pig.stretch_played == 0 then
    pig.stretch_played = 1
    if pick_pig_target(pig) ~= nil then
      play_sound("slingshot_stretch")
    end
  end

  if frame >= PIG_RELEASE_FRAME and pig.shot_fired == 0 then
    pig.shot_fired = 1
    local target = pick_pig_target(pig)
    if target ~= nil then
      pig.target_wolf_id = target.wolf_id
      launch_stone(target)
      play_sound("slingshot_shoot")
    end
  end
end

function tick_stone(st)
  local target = find_wolf_by_id(st.target_wolf_id)
  if target ~= nil then
    st.target_x = target.position.x + 0.55
    st.target_y = target.position.y - 0.55
  end

  st.flight_t = st.flight_t + DT
  local u = st.flight_t / st.flight_dur
  if u >= 1 then
    local hut = find_hut()
    local collapsing = hut ~= nil and hut.hut_collapsing
    if not collapsing and target ~= nil and target.hp > 0 then
      target.hp = target.hp - STONE_DAMAGE
      target.show_bar = true
      target.hit_flash = 0.12
      play_sound("wolf_hit")
      if target.attacking then
        target.position.x = target.position.x + 0.08
      else
        target.position.x = target.position.x + 0.22
      end
      if target.hp <= 0 then
        kill_wolf(target)
      end
    end
    delete(st)
    return
  end

  local x = st.start_x + (st.target_x - st.start_x) * u
  local y = st.start_y + (st.target_y - st.start_y) * u
  local dist = math.abs(st.target_x - st.start_x)
  local arc = 4 * u * (1 - u) * (0.75 + dist * 0.045)
  st.position.x = x - STONE_SIZE / 2
  st.position.y = y - arc - STONE_SIZE / 2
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

local function apply_cauldron_hit()
  local hut = find_hut()
  local wolves = find({ has = { "wolf" } })
  local hit_wolves = {}
  local base_sum = 0

  for i = 1, #wolves do
    local w = wolves[i]
    if w.hp > 0
      and w.position.x <= CAULDRON_HIT_MAX_X
      and w.position.y >= CAULDRON_HIT_MIN_Y
      and w.position.y <= CAULDRON_HIT_MAX_Y
    then
      hit_wolves[#hit_wolves + 1] = w
      base_sum = base_sum + (w.reward or WOLF_BASE_REWARD)
    end
  end

  local hit_count = #hit_wolves
  local sum_x = 0
  local sum_y = 0
  for i = 1, hit_count do
    local w = hit_wolves[i]
    sum_x = sum_x + w.position.x + 0.65
    sum_y = sum_y + w.position.y - 1.1
    w.hp = w.hp - CAULDRON_DAMAGE
    w.show_bar = true
    w.hit_flash = 0.22
    spawn_steam_puff(w.position.x + 0.6, w.position.y - 0.5, 0.85, 1.35, 0.78, 0.85)
    if w.hp <= 0 then
      kill_wolf(w)
    else
      if w.attacking then
        w.position.x = w.position.x + 0.55
      else
        w.position.x = w.position.x + 0.75
      end
    end
  end

  if hit_count >= 2 and hut ~= nil then
    local extra_coins = math.floor(base_sum * 0.5 * (hit_count - 1) + 0.5)
    if extra_coins > 0 then
      hut.coins = hut.coins + extra_coins
      hut.run_coins = hut.run_coins + extra_coins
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
  if hut ~= nil and hut.hut_collapsing then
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
      apply_cauldron_hit()
    end

    if c.pour_time >= CAULDRON_POUR_DUR then
      c.cauldron_pouring = false
      c.cauldron_cooling = true
      c.image = "cauldron_empty"
      c.anim_frame = 0
      c.cauldron_cd = CAULDRON_COOLDOWN
      c.cauldron_cd_max = CAULDRON_COOLDOWN
      c.cauldron_cd_sec = math.ceil(CAULDRON_COOLDOWN)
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
