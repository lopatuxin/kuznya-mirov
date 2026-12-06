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

local LAYER_CORPSE = 43
local LAYER_WOLF = 44
local LAYER_SPLINTER = 45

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

local function sync_hut_hp_band(hut)
  local ratio = hut.max_hp > 0 and (hut.hp / hut.max_hp) or 0
  hut.hp_high = ratio > 0.55
  hut.hp_mid = ratio > 0.25 and ratio <= 0.55
  hut.hp_low = ratio <= 0.25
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
    end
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
  local tags = { "wolf", "wolf_dying", "wolf_corpse", "wolf_shadow", "corpse_shadow", "stone", "splinter" }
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
  if hut == nil then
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

function tick_hut(hut)
  if hut.level < 1 then
    start_wave(hut, 1, 1)
  end

  if hut.hp <= 0 then
    clear_battlefield()
    hut.hp = hut.max_hp
    sync_hut_hp_band(hut)
    start_wave(hut, hut.level, 1)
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
      local hut = find_hut()
      if hut ~= nil then
        hut.hp = math.max(0, hut.hp - WOLF_DAMAGE)
        spawn_splinters(wolf)
        sync_hut_hp_band(hut)
        play_sound("hut_hit")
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
    layer = 50,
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
    if target ~= nil and target.hp > 0 then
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
