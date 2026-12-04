local DT = 1 / 60

local WOLF_RUN_FRAMES = 15
local WOLF_RUN_FPS = 15
local WOLF_ATTACK_FRAMES = 14
local WOLF_ATTACK_FPS = 14
local WOLF_STRIKE_FRAME = 6
local WOLF_DAMAGE = 5
local WOLF_MAX_HP = 3
local MAX_WOLVES = 10

local PIG_SHOOT_FRAMES = 16
local PIG_SHOOT_FPS = 15
local PIG_RELEASE_FRAME = 12
local PIG_COOLDOWN = 0.22
local LAUNCH_X = 7.89
local LAUNCH_Y = 6.00

local STONE_SIZE = 0.42
local STONE_SPEED = 24.0
local STONE_DAMAGE = 1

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

local function find_closest_wolf()
  local wolves = find({ has = { "wolf" } })
  local best = nil
  local best_x = 1e9
  for i = 1, #wolves do
    local w = wolves[i]
    if w.hp > 0 and w.position.x < 29.2 and w.position.x < best_x then
      best_x = w.position.x
      best = w
    end
  end
  return best
end

local function spawn_wolf(hut)
  local id = hut.next_id
  hut.next_id = id + 1

  local start_x = 30.8
  local start_y = 6.5 + math.random() * 8.8
  local along = math.random()
  local target_x = 6.95 + along * 1.55 + (math.random() - 0.5) * 0.25
  local target_y = 10.15 - along * 1.15 + (math.random() - 0.5) * 0.35
  local spd = 3.4 + math.random() * 0.9
  local phase = math.random() * (WOLF_RUN_FRAMES / WOLF_RUN_FPS)

  create({
    name = "волк",
    position = { start_x, start_y },
    size = { 1.3, 0.8 },
    image = "wolf_run",
    layer = 43,
    wolf = true,
    wolf_id = id,
    hp = WOLF_MAX_HP,
    max_hp = WOLF_MAX_HP,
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

function tick_hut(hut)
  if hut.shake_time > 0 then
    hut.shake_time = hut.shake_time - DT
    local dx = 0
    if hut.shake_time > 0 then
      dx = math.sin(hut.shake_time * 95) * 0.085
    else
      hut.shake_time = 0
    end
    hut.position.x = hut.base_x + dx
    local pigs = find({ has = { "pig" } })
    for i = 1, #pigs do
      pigs[i].position.x = pigs[i].base_x + dx
    end
    local sills = find({ has = { "sill" } })
    for i = 1, #sills do
      sills[i].position.x = sills[i].base_x + dx
    end
  end

  if hut.hp <= 0 then
    hut.hp = hut.max_hp
  end
  sync_hut_hp_band(hut)

  hut.spawn_timer = hut.spawn_timer - DT
  if hut.spawn_timer <= 0 then
    local wolves = find({ has = { "wolf" } })
    if #wolves < MAX_WOLVES then
      spawn_wolf(hut)
    end
    hut.spawn_timer = 1.45 + math.random() * 0.95
  end
end

function tick_wolf(wolf)
  if wolf.hp <= 0 then
    delete(wolf)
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

    if dist <= step + 0.12 then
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
        hut.shake_time = 0.16
        sync_hut_hp_band(hut)
      end
    end
  end
end

function tick_wolf_shadow(shadow)
  local owner = find_wolf_by_id(shadow.owner_id)
  if owner == nil then
    delete(shadow)
    return
  end
  shadow.position.x = owner.position.x - 0.18
  shadow.position.y = owner.position.y + 0.45
end

local function launch_stone(target_wolf)
  local tx = 16.0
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
    local target = find_closest_wolf()
    if target ~= nil then
      pig.anim_time = 0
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

  if frame >= PIG_RELEASE_FRAME and pig.shot_fired == 0 then
    pig.shot_fired = 1
    local target = find_wolf_by_id(pig.target_wolf_id)
    if target == nil then
      target = find_closest_wolf()
    end
    launch_stone(target)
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
      if target.attacking then
        target.position.x = target.position.x + 0.08
      else
        target.position.x = target.position.x + 0.22
      end
      if target.hp <= 0 then
        delete(target)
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
