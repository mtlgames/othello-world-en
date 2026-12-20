-- String viewer for Othello World (SNES): boots cold into the real text box and cycles
-- through any range of in-match dialogue variants (Bank $1C, 1,207 entries), opponent intros
-- ($00:C476, 20 entries / 360 lines), or explicit 24-bit string addresses.
-- Logs "TEXT <6-hex-addr>" for textcover.py and shoots each rendered box after NMI DMA settles.
--
-- Usage:
--   # In-match dialogue variants 0..19 (default MODE='match'):
--   emu.py build/othello_world_en.sfc --out work/qa/view_m --script tools/debug/viewer.lua --var "MODE='match'" --var START_ID=0 --var END_ID=19 --frames 2000
--   # Opponent pre-match intros 0..19 (all pages):
--   emu.py build/othello_world_en.sfc --out work/qa/view_i --script tools/debug/viewer.lua --var "MODE='intro'" --var START_ID=0 --var END_ID=19 --frames 4000
--   # Arbitrary 24-bit SNES string addresses in the match box:
--   emu.py build/othello_world_en.sfc --out work/qa/view_a --script tools/debug/viewer.lua --var "MODE='addr'" --var "ADDRS='1C8012,1C84D7'" --frames 1000

local function peek(a) return emu.read(a, emu.memType.snesMemory) end
local function poke(a, v) emu.write(a, v & 0xFF, emu.memType.snesMemory) end
local function peek16(a) return peek(a) | (peek(a + 1) << 8) end
local function poke16(a, v)
  poke(a, v & 0xFF)
  poke(a + 1, (v >> 8) & 0xFF)
end
local function peek24(a) return peek(a) | (peek(a + 1) << 8) | (peek(a + 2) << 16) end

local mode = MODE or "match"
local start_id = START_ID or 0
local end_id = END_ID

-- Walk the ROM's own $1C:8000 3-level pointer table so relocated builds work automatically.
local function load_match_table()
  local list = {}
  local opp_counts = { [0] = 1, [1] = 5, [2] = 5, [3] = 5, [4] = 5, [5] = 1 }
  for w = 0, 5 do
    local l1 = peek24(0x1C8000 + w * 3)
    local bank = (l1 >> 16) & 0xFF
    local base = l1 & 0xFFFF
    for o = 0, opp_counts[w] - 1 do
      for c = 0, 11 do
        local l2_off = peek16((bank << 16) | ((base + o * 24 + c * 2) & 0xFFFF))
        local l2_addr = (bank << 16) | l2_off
        local cnt = peek(l2_addr)
        for v = 0, cnt - 1 do
          local str_off = peek16((bank << 16) | ((l2_off + 1 + v * 2) & 0xFFFF))
          list[#list + 1] = {
            id = #list,
            world = w, opp = o, cat = c, var = v,
            addr = (bank << 16) | str_off,
          }
        end
      end
    end
  end
  return list
end

local function load_intro_table()
  local list = {}
  for i = 0, 19 do
    list[#list + 1] = { id = i, addr = peek24(0x00C476 + i * 3) }
  end
  return list
end

local function parse_addrs(s)
  local list = {}
  for tok in tostring(s or ""):gmatch("[^,%s]+") do
    local a = tonumber(tok, 16)
    if a then list[#list + 1] = { id = #list, addr = a } end
  end
  return list
end

local function write_default_name()
  local name = { 0x01, 0x15, 0x10, 0x00, 0x00 }
  for i = 1, #name do poke(0x7E0B3F + i - 1, name[i]) end
end

local warped = false

if mode == "match" or mode == "addr" then
  local items = (mode == "addr") and parse_addrs(ADDRS) or load_match_table()
  if #items == 0 then error("viewer.lua: empty item list for mode=" .. mode) end
  if mode == "addr" then
    start_id = 0
    end_id = #items - 1
  else
    end_id = end_id or math.min(start_id + 19, #items - 1)
    if end_id >= #items then end_id = #items - 1 end
  end
  L.log(string.format("VIEWER mode=%s count=%d range=%d..%d", mode, #items, start_id, end_id))

  local cur = start_id
  local pending_shot = nil   -- { id = N, wait = frames }
  local finished = false

  -- Warp straight into a match ($81CE) on the first $00:84F3 RTS from $00:CFF0
  L.on_exec(0x0084F3, 0x0084F3, function()
    if warped then return end
    local sp = emu.getState()["cpu.sp"]
    if peek16(0x7E0000 + sp + 1) ~= 0xCFF2 then return end
    write_default_name()
    poke(0x7E002C, WORLD or 1)
    poke(0x7E002D, OPP or 0)
    poke(0x7E00A5, 0)
    poke(0x7E000C, 5)
    poke(0x7E00AA, 0)
    poke(0x7E00AF, 0xFF)
    poke(0x7E00B2, 0xFF)
    poke16(0x7E0000 + sp + 1, 0x81CE - 1)
    warped = true
    L.log("VIEWER_WARP match frame " .. L.frame)
  end)

  -- Skip typewriter delay ($9266): return immediately by replacing callback $CD/$CE with $B9CA (RTS)
  L.on_exec(0x009256, 0x009256, function()
    poke16(0x7E00CD, 0xB9CA)
  end)

  -- When in player turn idle check ($8E0A, runs every frame), trigger $91F9 as soon as no shot is pending
  L.on_exec(0x008E0A, 0x008E0A, function()
    if finished or pending_shot then return end
    if cur <= end_id then
      poke(0x7E01B9, 7)
    end
  end)

  -- Inject the current item's 24-bit pointer into $C5/$C6/$C7 right before $9244
  L.on_exec(0x009244, 0x009244, function()
    if finished or cur > end_id then return end
    local it = items[cur + 1]
    local a = it.addr
    poke(0x7E00C5, a & 0xFF)
    poke(0x7E00C6, (a >> 8) & 0xFF)
    poke(0x7E00C7, (a >> 16) & 0xFF)
    L.log(string.format("TEXT %06X", a))
  end)

  -- Also log line 2's address when $9299 calls $B9CB (in 'match' mode; in 'addr' mode skip line 2)
  L.on_exec(0x009299, 0x009299, function()
    if finished then return end
    if mode == "addr" then
      -- Point line 2 at a NUL byte ($00:8291 is the NUL after default name) so only line 1 draws
      poke(0x7E00C5, 0x91)
      poke(0x7E00C6, 0x82)
      poke(0x7E00C7, 0x00)
    else
      local a = peek(0x7E00C5) | (peek(0x7E00C6) << 8) | (peek(0x7E00C7) << 16)
      L.log(string.format("TEXT %06X", a))
    end
  end)

  -- When $91F9 finishes ($9265 RTS), wait 2 frames for NMI VRAM DMA + PPU render, then shoot
  L.on_exec(0x009265, 0x009265, function()
    if finished or cur > end_id then return end
    pending_shot = { id = cur, wait = 2 }
    cur = cur + 1
  end)

  L.on_frame(function(n)
    if pending_shot then
      pending_shot.wait = pending_shot.wait - 1
      if pending_shot.wait <= 0 then
        local prefix = (mode == "addr") and "a" or "m"
        L.shot(string.format("%s%04d.png", prefix, pending_shot.id))
        pending_shot = nil
        if cur > end_id and not finished then
          finished = true
          L.log("VIEWER_DONE frame " .. n)
          L.stop()
        end
      end
    end
  end)

elseif mode == "intro" then
  local items = load_intro_table()
  end_id = end_id or (#items - 1)
  if end_id >= #items then end_id = #items - 1 end
  L.log(string.format("VIEWER mode=intro count=%d range=%d..%d", #items, start_id, end_id))

  local cur = start_id
  local page = 1
  local wait_frames = 0
  local hold_end = false
  local ready_advance = false
  local finished = false

  -- Warp into opponent select ($C150) and auto-select opponent 0 -> enters $C399 -> $C4B2
  L.on_exec(0x0084F3, 0x0084F3, function()
    if warped then return end
    local sp = emu.getState()["cpu.sp"]
    if peek16(0x7E0000 + sp + 1) ~= 0xCFF2 then return end
    write_default_name()
    poke(0x7E0B37, 5)
    poke(0x7E002C, 1)
    poke(0x7E002D, 0)
    poke16(0x7E0000 + sp + 1, 0xC150 - 1)
    warped = true
    L.log("VIEWER_WARP intro frame " .. L.frame)
  end)

  local picked = false
  L.on_exec(0x00C2C5, 0x00C2C5, function()
    if not picked then
      poke(0x7E0068, peek(0x7E0068) | 0x80)
      picked = true
    end
  end)

  -- Override $C5/$C6/$C7 at $C4CE with start_id's pointer
  L.on_exec(0x00C4CE, 0x00C4CE, function()
    local a = items[cur + 1].addr
    poke(0x7E00C5, a & 0xFF)
    poke(0x7E00C6, (a >> 8) & 0xFF)
    poke(0x7E00C7, (a >> 16) & 0xFF)
    page = 1
  end)

  -- Log every intro line drawn at $C4E9 (JSR $B9CB)
  L.on_exec(0x00C4E9, 0x00C4E9, function()
    if finished then return end
    local a = peek(0x7E00C5) | (peek(0x7E00C6) << 8) | (peek(0x7E00C7) << 16)
    L.log(string.format("TEXT %06X", a))
  end)

  -- At $C4EE (after LDA [$C5] at end of a line): if A == 0, this intro just finished its last page!
  -- Force it through $C4FA (wait for A) so we can shoot the last page after 2 frames, then either
  -- load the next intro (if cur < end_id) or stop.
  L.on_exec(0x00C4EE, 0x00C4EE, function()
    if finished then return end
    local s = emu.getState()
    if (s["cpu.a"] & 0xFF) == 0 then
      hold_end = true
      poke(0x7E00C4, 0xBF) -- ADC #$0C -> $CB -> enters $C4FA (wait) -> $C50E (clear) -> $C4D2
      emu.setState({ ["cpu.a"] = 1, ["cpu.ps"] = s["cpu.ps"] & (~0x02) }) -- clear Z flag so BEQ $C4F7 is not taken
    end
  end)

  -- At $C4FA entry: start 2-frame settle before shooting current page
  L.on_exec(0x00C4FA, 0x00C4FA, function()
    if finished then return end
    if wait_frames == 0 and not ready_advance then
      wait_frames = 2
    end
  end)

  -- At $C502 (button check inside $C4FA): inject A once the page has been shot
  L.on_exec(0x00C502, 0x00C502, function()
    if ready_advance then
      poke(0x7E0068, peek(0x7E0068) | 0x80)
      ready_advance = false
    end
  end)

  -- Right after $C50E clears the box ($C4DE): if we finished an intro, load the next one
  L.on_exec(0x00C4DE, 0x00C4DE, function()
    if hold_end and not finished then
      hold_end = false
      cur = cur + 1
      if cur > end_id then
        finished = true
        L.log("VIEWER_DONE frame " .. L.frame)
        L.stop()
      else
        local a = items[cur + 1].addr
        poke(0x7E00C5, a & 0xFF)
        poke(0x7E00C6, (a >> 8) & 0xFF)
        poke(0x7E00C7, (a >> 16) & 0xFF)
        page = 1
      end
    end
  end)

  L.on_frame(function(n)
    if wait_frames > 0 then
      wait_frames = wait_frames - 1
      if wait_frames == 0 then
        L.shot(string.format("i%02d_p%02d.png", cur, page))
        page = page + 1
        ready_advance = true
      end
    end
  end)

else
  error("viewer.lua: unknown MODE=" .. tostring(mode) .. " (want match, intro, or addr)")
end
