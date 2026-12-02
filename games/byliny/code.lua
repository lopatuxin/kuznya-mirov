local catalog = tables.encounters
local base_health = 100
local bag_capacity = 6
local pickup_reach = 2.2
local sweep_cost = 35
local sweep_reach = 2.9
local sweep_half_arc = math.rad(105)
local dash_steps = 12
local dash_speed = 16
local run_speed = 10

local run

local function center(object)
  local position, size = object.position, object.size
  return position.x + size.x / 2, position.y + size.y / 2
end

local function length(x, y)
  return math.sqrt(x * x + y * y)
end

local function take_request(hero, key)
  local requested = hero[key]
  if requested then
    hero[key] = false
  end
  return requested
end

local function notice(hero, text, duration)
  hero.status_text = text
  run.notice_until = run.step + (duration or 210)
end

local function flash(x, y, radius, height, color, lifetime)
  create({
    position = { x - radius, y - radius }, size = { radius * 2, radius * 2 },
    shape = "cylinder", height = height, color = color, lifetime = lifetime, run_object = true,
  })
end

local function trace_arc(x, y, radius, start, span, count, segment)
  for index = 0, count - 1 do
    local angle = start + span * index / count
    create(segment, {
      position = {
        x + radius * math.cos(angle) - segment.size[1] / 2,
        y + radius * math.sin(angle) - segment.size[2] / 2,
      },
      rotation = math.deg(angle) + 90,
      run_object = true,
    })
  end
end

local function refresh_gear(hero)
  local weapon, armor = catalog.items[run.gear.weapon.id], catalog.items[run.gear.armor.id]
  local weapon_power, armor_power = run.gear.weapon.power, run.gear.armor.power
  run.damage = 17 + run.strength + weapon.damage + weapon_power
  run.sweep_damage = 23 + run.strength + weapon.sweep + weapon_power
  run.protection = armor.armor
  hero.max_health = base_health + run.vitality + armor.health + 2 * armor_power
  hero.health = math.min(hero.health, hero.max_health)
  hero.gear_text = weapon.title .. " · " .. armor.title
end

local function refresh_skills(hero)
  if run.skill_points > 0 then
    hero.skill_text = string.format("Очки %d · 1 Урон · 2 Здоровье", run.skill_points)
  else
    hero.skill_text = string.format("Силушка +%d · Здоровье +%d", run.strength, run.vitality)
  end
end

local function begin_run(hero)
  local entrance = { x = hero.position.x, y = hero.position.y, z = hero.position.z }
  local normal_speed = hero.walk_speed
  if run then
    local objects = find({ has = { "run_object" } })
    for index = 1, #objects do
      delete(objects[index])
    end
    entrance = run.entrance
    normal_speed = run.normal_speed
    hero.position = entrance
    hero.walk_to = nil
  end

  run = {
    entrance = entrance, normal_speed = normal_speed, step = 0,
    wave = 1, active = false, remaining = 0, attackers = 0, actors = {},
    look_x = 0, look_y = -1, light_ready = 0, swing_at = 0, sweep_ready = 0,
    dash_ready = 0, dash_until = 0, notice_until = 0,
    gear = { weapon = { id = "club", power = 0 }, armor = { id = "coat", power = 0 } },
    bag = {}, selection = 1,
    skill_points = 0, strength = 0, vitality = 0,
  }
  hero.fighter = true
  hero.walk_speed = run_speed
  hero.run_speed = run_speed
  hero.hero_dead = false
  hero.run_won = false
  hero.bag_open = false
  hero.health = base_health
  hero.level = 1
  hero.xp = 0
  hero.xp_goal = 24
  hero.rage = sweep_cost
  hero.max_rage = 100
  hero.potions = 2
  local first_wave = catalog.waves[1]
  hero.stage_text = first_wave and first_wave.route or "Заросший тракт · Рельеф"
  hero.loot_text = ""
  refresh_skills(hero)
  refresh_gear(hero)
  notice(hero, first_wave and "Идите по тракту · Shift — шаг" or "Заросший тракт · Рельеф · Shift — шаг")
end

local function gain_xp(hero, amount)
  hero.xp = hero.xp + amount
  while hero.xp >= hero.xp_goal do
    hero.xp = hero.xp - hero.xp_goal
    hero.xp_goal = hero.xp_goal + 27
    hero.level = hero.level + 1
    hero.health = math.min(hero.max_health, hero.health + 12)
    run.skill_points = run.skill_points + 1
    refresh_skills(hero)
    notice(hero, string.format("Уровень %d · получено очко", math.floor(hero.level)))
  end
end

local function nearest_loot(x, y)
  local drops = find({ has = { "loot" } })
  local nearest, reach = nil, pickup_reach
  for index = 1, #drops do
    local drop = drops[index]
    local dx, dy = center(drop)
    local distance = length(dx - x, dy - y)
    if distance <= reach then
      nearest, reach = drop, distance
    end
  end
  return nearest
end

local function update_equipment(hero, x, y)
  local take = take_request(hero, "loot_request")
  local first = take_request(hero, "first_request")
  local second = take_request(hero, "second_request")
  if take_request(hero, "bag_request") then
    hero.bag_open = not hero.bag_open
  end

  local drop
  if take or not hero.bag_open then
    drop = nearest_loot(x, y)
  end
  if take then
    if not drop then
      notice(hero, "Подойдите к трофею")
    elseif #run.bag < bag_capacity then
      local id = drop.loot_id
      run.bag[#run.bag + 1] = { id = id, power = math.floor(drop.loot_power) }
      run.selection = #run.bag
      delete(drop)
      drop = nil
      notice(hero, catalog.items[id].title .. " в сумке · I")
    else
      notice(hero, "Сумка полна")
    end
  end

  local text = ""
  if hero.bag_open then
    local count = #run.bag
    if count == 0 then
      text = "Сумка пуста"
    else
      if second then
        run.selection = run.selection % count + 1
      end
      local entry = run.bag[run.selection]
      local item = catalog.items[entry.id]
      if first then
        run.gear[item.slot] = entry
        refresh_gear(hero)
        notice(hero, "Экипировано · " .. item.title)
      end
      local stats
      if item.slot == "weapon" then
        stats = string.format("Удар +%d · взмах +%d", item.damage + entry.power, item.sweep + entry.power)
      else
        stats = string.format("Здоровье +%d · броня +%d", item.health + 2 * entry.power, item.armor)
      end
      local equipped = run.gear[item.slot] == entry and " · Надето" or ""
      text = string.format("%d/%d · %s · %s · %s%s", run.selection, count, item.title, item.rarity, stats, equipped)
    end
  else
    if (first or second) and run.skill_points > 0 then
      run.skill_points = run.skill_points - 1
      if first then
        run.strength = run.strength + 4
        notice(hero, "Силушка выросла на 4")
      else
        run.vitality = run.vitality + 16
        hero.health = hero.health + 16
        notice(hero, "Здоровье выросло на 16")
      end
      refresh_gear(hero)
      refresh_skills(hero)
    end
    if drop then
      text = "E · " .. drop.title .. " · " .. catalog.items[drop.loot_id].rarity
    end
  end
  if hero.loot_text ~= text then
    hero.loot_text = text
  end
end

local function use_potion(hero, x, y)
  if hero.potions == 0 then
    notice(hero, "Зелья закончились")
  elseif hero.health >= hero.max_health then
    notice(hero, "Здоровье полное")
  else
    hero.potions = hero.potions - 1
    hero.health = math.min(hero.max_health, hero.health + 44)
    flash(x, y, 0.72, 0.13, "#82ba7f", 0.28)
    notice(hero, "Зелье восстановило здоровье")
  end
end

local function update_wave(hero, y)
  if run.active then
    if run.remaining > 0 then
      return
    end
    run.active = false
    run.wave = run.wave + 1
    local next_wave = catalog.waves[run.wave]
    if next_wave then
      hero.stage_text = next_wave.route
      hero.potions = math.min(3, hero.potions + 1)
      hero.rage = math.min(hero.max_rage, hero.rage + 25)
    else
      local gates = find({ has = { "bridge_gate" } })
      for index = 1, #gates do
        delete(gates[index])
      end
      hero.run_won = true
      hero.stage_text = "Победа · Калинов мост открыт"
      notice(hero, "Чудо-юдо повержен. Можно перейти Смородину")
    end
    return
  end

  local wave = catalog.waves[run.wave]
  if not wave or y > wave.trigger_y then
    return
  end
  run.active = true
  run.remaining = #wave.spawns
  hero.stage_text = wave.title
  for index, spawn in ipairs(wave.spawns) do
    local kind = catalog.foes[spawn.foe]
    local name = string.format("enemy_%d_%d", run.wave, index)
    local size = kind.size
    run.actors[name] = {
      kind = kind, loot = spawn.loot, ready_at = run.step + 5 + 6 * index,
      strike_at = 0, hit_until = 0, rooted_until = 0, tint = kind.color, flank = index % 3 - 1,
    }
    create({
      name = name, title = kind.title, fighter = true, enemy = true, boss = kind.boss,
      position = { spawn.x - size / 2, spawn.y - size / 2 }, size = { size, size },
      shape = "capsule", height = kind.height, color = kind.color, walk_speed = kind.speed,
      health = kind.health, max_health = kind.health, run_object = true,
      on_click = { { "clicked", true } },
    })
  end
end

local function hit_enemy(hero, enemy, damage)
  local actor = run.actors[enemy.name]
  enemy.health = math.max(0, enemy.health - damage)
  local x, y = center(enemy)
  flash(x, y, 0.5 + enemy.size.x / 2, 0.09, "#f4c783", 0.15)
  if enemy.health > 0 then
    actor.hit_until = run.step + 8
    return
  end

  enemy.walk_to = nil
  if run.target == enemy.name then
    run.target = nil
    run.swing_at = 0
  end
  run.actors[enemy.name] = nil
  run.remaining = run.remaining - 1
  if actor.strike_at > 0 then
    run.attackers = run.attackers - 1
  end
  if enemy.boss then
    local warnings = find({ has = { "telegraph" } })
    for index = 1, #warnings do
      delete(warnings[index])
    end
  end
  if actor.loot then
    local item = catalog.items[actor.loot]
    create({
      name = "drop_" .. enemy.name, loot = true, loot_id = actor.loot,
      loot_power = math.random(0, 2), title = item.title,
      position = { x - 0.24, y - 0.24 }, size = { 0.48, 0.48 }, rotation = 45,
      shape = "box", height = 0.5, color = item.color, run_object = true,
    })
  end
  delete(enemy)
  gain_xp(hero, actor.kind.xp)
end

local function aim(x, y)
  local markers = find({ has = { "aim_marker" } })
  local marker = markers[1]
  if marker then
    local mx, my = center(marker)
    local dx, dy = mx - x, my - y
    local distance = length(dx, dy)
    if distance > 0.08 then
      return dx / distance, dy / distance
    end
  end
  return run.look_x, run.look_y
end

local function focus_target(enemies, moving)
  local target, clicked
  for index = 1, #enemies do
    local enemy = enemies[index]
    if enemy.name == run.target then
      target = enemy
    end
    if enemy.clicked then
      clicked = enemy
      enemy.clicked = false
    end
  end
  if moving and clicked ~= target then
    if target then
      target.targeted = false
    end
    target = clicked
    run.target = target and target.name
    run.swing_at = 0
    if target then
      target.targeted = true
    end
  end
  return target
end

local function sweep(hero, enemies, x, y)
  local dx, dy = aim(x, y)
  local angle = math.atan(dy, dx)
  local arc_cosine = math.cos(sweep_half_arc)
  hero.walk_to = nil
  hero.rage = hero.rage - sweep_cost
  run.swing_at = 0
  run.light_ready = math.max(run.light_ready, run.step + 19)
  run.sweep_ready = run.step + 59
  trace_arc(x, y, sweep_reach, angle - sweep_half_arc, sweep_half_arc * 2, 13, {
    size = { 0.55, 0.21 }, shape = "box", height = 0.11,
    color = "#fff29b", lifetime = 0.24, wide_swing = true,
  })
  local hits = 0
  for index = 1, #enemies do
    local enemy = enemies[index]
    local ex, ey = center(enemy)
    local ox, oy = ex - x, ey - y
    local distance = length(ox, oy)
    if distance <= sweep_reach + enemy.size.x / 2 and ox * dx + oy * dy >= distance * arc_cosine then
      hit_enemy(hero, enemy, run.sweep_damage)
      hits = hits + 1
    end
  end
  hero.rage = math.min(hero.max_rage, hero.rage + math.min(14, 3 * hits))
end

local function dash(hero, target, x, y)
  if target then
    target.targeted = false
  end
  local dx, dy = aim(x, y)
  local distance = dash_speed * dash_steps / 60
  run.target = nil
  run.swing_at = 0
  run.dash_point = { x = x + dx * distance, y = y + dy * distance }
  run.dash_until = run.step + dash_steps
  run.dash_ready = run.step + 55
  hero.walk_speed = dash_speed
  hero.walk_to = run.dash_point
  flash(x, y, 0.68, 0.07, "#bfac85", 0.14)
end

local function move_and_attack(hero, enemies, x, y)
  local walking = take_request(hero, "move_request")
  local wants_dash = take_request(hero, "dash_request")
  local wants_sweep = take_request(hero, "sweep_request")
  local target = focus_target(enemies, walking)

  if run.step < run.dash_until then
    hero.walk_to = run.dash_point
    return
  end
  if run.dash_point then
    run.dash_point = nil
    if not walking then
      hero.walk_to = nil
    end
  end
  hero.walk_speed = hero.run_held and run.normal_speed or run_speed
  if wants_dash and run.step >= run.dash_ready then
    dash(hero, target, x, y)
    return
  end
  if wants_sweep then
    if hero.rage < sweep_cost then
      notice(hero, "Мало ярости · наберите её обычными ударами")
    elseif run.step >= run.sweep_ready then
      sweep(hero, enemies, x, y)
      return
    end
  end
  if not target then
    if walking and hero.walk_to then
      local destination = hero.walk_to
      flash(destination.x, destination.y, 0.27, 0.07, "#c9b37b", 0.26)
    end
    return
  end

  local ex, ey = center(target)
  local dx, dy = ex - x, ey - y
  local distance = length(dx, dy)
  local range = 1.08 + target.size.x / 2
  if distance > range then
    hero.walk_to = { x = ex, y = ey }
    run.swing_at = 0
    return
  end
  hero.walk_to = nil
  if run.swing_at == 0 then
    if run.step >= run.light_ready then
      run.swing_at = run.step + 7
      run.light_ready = run.step + 30
    end
  elseif run.step >= run.swing_at then
    run.swing_at = 0
    local angle = math.atan(dy, dx)
    trace_arc(x, y, 0.95, angle - 0.55, 1.1, 4, {
      size = { 0.33, 0.13 }, shape = "box", height = 0.18, color = "#ffe5a4", lifetime = 0.15,
    })
    hero.rage = math.min(hero.max_rage, hero.rage + 19)
    hit_enemy(hero, target, run.damage)
  end
end

local function fall(hero, enemies)
  hero.hero_dead = true
  hero.walk_to = nil
  hero.bag_open = false
  hero.loot_text = ""
  hero.stage_text = "Вы пали"
  hero.status_text = "R · начать поход заново"
  for index = 1, #enemies do
    enemies[index].walk_to = nil
  end
end

local function separate(crowd, index)
  local member = crowd[index]
  local push_x, push_y = 0, 0
  for other_index, other in ipairs(crowd) do
    if other_index ~= index then
      local dx, dy = member.x - other.x, member.y - other.y
      local distance = length(dx, dy)
      local overlap = member.radius + other.radius + 0.23 - distance
      if overlap > 0 then
        if distance > 0.001 then
          push_x = push_x + dx * overlap / distance
          push_y = push_y + dy * overlap / distance
        else
          push_x = push_x + (index < other_index and -overlap or overlap)
        end
      end
    end
  end
  return push_x, push_y
end

local function act_enemy(hero, crowd, index, x, y)
  local member = crowd[index]
  local enemy, ex, ey = member.enemy, member.x, member.y
  local actor = run.actors[enemy.name]
  local kind = actor.kind
  local distance = length(x - ex, y - ey)

  if actor.strike_at > 0 then
    if run.step >= actor.strike_at then
      actor.strike_at = 0
      run.attackers = run.attackers - 1
      actor.ready_at = run.step + kind.recovery
      actor.rooted_until = run.step + (kind.boss and 28 or 11)
      enemy.winding_up = false
      if kind.boss then
        trace_arc(ex, ey, kind.reach, 0, math.pi * 2, 20, {
          size = { 0.75, 0.30 }, shape = "box", height = 0.12, color = "#ec6847", lifetime = 0.23,
        })
      end
      if distance <= kind.reach then
        hero.health = math.max(0, hero.health - math.max(1, kind.damage - run.protection))
        flash(x, y, 0.85, 0.1, "#eb6448", 0.18)
      end
    end
  else
    local push_x, push_y = 0, 0
    if not kind.boss then
      push_x, push_y = separate(crowd, index)
    end
    local separation = length(push_x, push_y)
    local in_reach = distance <= kind.reach - 0.12
    if in_reach and separation <= 0.18 then
      enemy.walk_to = nil
      if run.step >= actor.ready_at and run.attackers < 3 then
        actor.strike_at = run.step + kind.windup
        run.attackers = run.attackers + 1
        enemy.winding_up = true
        if kind.boss then
          trace_arc(ex, ey, kind.reach, 0, math.pi * 2, 20, {
            size = { 0.72, 0.21 }, shape = "box", height = 0.09, color = "#f6a150",
            lifetime = kind.windup / 60, telegraph = true,
          })
          notice(hero, "Чудо-юдо замахнулось · выйдите из круга", kind.windup)
        end
      end
    elseif run.step >= actor.rooted_until then
      local dx, dy = (x - ex) / math.max(distance, 0.001), (y - ey) / math.max(distance, 0.001)
      if separation > 0.04 then
        local forward = in_reach and 0 or 0.68
        local side = in_reach and 0 or actor.flank * 0.32
        local push = math.min(3, 1.4 / separation)
        enemy.walk_to = {
          x = ex + dx * forward + dy * side + push_x * push,
          y = ey + dy * forward - dx * side + push_y * push,
        }
      else
        local offset = kind.boss and 0 or actor.flank * 0.67
        enemy.walk_to = { x = x + dy * offset, y = y - dx * offset }
      end
    end
  end

  local tint = kind.color
  if actor.hit_until > run.step then
    tint = "#f8cb85"
  elseif enemy.winding_up then
    tint = "#db793d"
  elseif enemy.targeted then
    tint = "#bb7657"
  end
  if tint ~= actor.tint then
    actor.tint = tint
    enemy.color = tint
  end
end

function byliny_step(hero)
  if not run then
    begin_run(hero)
  end
  local restart = take_request(hero, "restart_request")
  if hero.hero_dead then
    hero.walk_to = nil
    take_request(hero, "move_request")
    take_request(hero, "sweep_request")
    take_request(hero, "dash_request")
    take_request(hero, "potion_request")
    take_request(hero, "loot_request")
    take_request(hero, "bag_request")
    take_request(hero, "first_request")
    take_request(hero, "second_request")
    if restart then
      begin_run(hero)
    end
    return
  end

  run.step = run.step + 1
  if run.step == run.notice_until then
    hero.status_text = ""
  end
  local x, y = center(hero)
  if run.last_x then
    local dx, dy = x - run.last_x, y - run.last_y
    local distance = length(dx, dy)
    if distance > 0.001 then
      run.look_x, run.look_y = dx / distance, dy / distance
    end
  end
  run.last_x, run.last_y = x, y

  if take_request(hero, "potion_request") then
    use_potion(hero, x, y)
  end
  update_equipment(hero, x, y)
  local enemies = find({ has = { "enemy" } })
  move_and_attack(hero, enemies, x, y)
  local crowd = {}
  for index = 1, #enemies do
    local enemy = enemies[index]
    if enemy.health > 0 then
      local ex, ey = center(enemy)
      crowd[#crowd + 1] = { enemy = enemy, x = ex, y = ey, radius = enemy.size.x / 2 }
    end
  end
  for index = 1, #crowd do
    act_enemy(hero, crowd, index, x, y)
    if hero.health == 0 then
      fall(hero, enemies)
      return
    end
  end
  update_wave(hero, y)
end
