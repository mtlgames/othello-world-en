-- Debug warp for Othello World (SNES, LoROM): from a cold boot, intercept the first
-- JSR $84E7 inside $00:CFF0 (after hardware, SPC700 audio, DMA, OAM and font init),
-- seed WRAM, and redirect its RTS to the target screen's Bank $00 entry point.
--
-- Usage:
--   emu.py build/othello_world_en.sfc --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='world_map'" --frames 400 --sheet
--   scene_states.py regen tools/debug/scenes.tsv --rom build/othello_world_en.sfc --warp tools/debug/warp.lua --out work/states --jobs 4
-- Options (--var NAME=1):
--   GOD=1  : freeze player match timers and keep at least 1 hint available
--   FAST=1 : skip typewriter delays ($00:9266, $00:EA8B) for faster tours

local function peek(a) return emu.read(a, emu.memType.snesMemory) end
local function poke(a, v) emu.write(a, v & 0xFF, emu.memType.snesMemory) end
local function peek16(a) return peek(a) | (peek(a + 1) << 8) end
local function poke16(a, v)
  poke(a, v & 0xFF)
  poke(a + 1, (v >> 8) & 0xFF)
end

local function encode_en_char(ch)
  local b = string.byte(ch)
  if b >= 0x41 and b <= 0x5A then return 0x51 + (b - 0x41) end -- A-Z
  if b >= 0x30 and b <= 0x39 then return 0x6B + (b - 0x30) end -- 0-9
  if b >= 0x61 and b <= 0x7A then return 0x01 + (b - 0x61) end -- a-z
  if b == 0x20 then return 0x80 end
  return 0x51
end

local function write_default_name()
  -- Copy the ROM's own default name from $00:828E..$00:8291 (works on both JP and EN builds)
  for i = 0, 3 do poke(0x7E0B3F + i, peek(0x00828E + i)) end
  poke(0x7E0B43, 0x00)
  if PLAYER_NAME and #PLAYER_NAME > 0 then
    local n = math.min(#PLAYER_NAME, 4)
    for i = 1, n do poke(0x7E0B3E + i, encode_en_char(PLAYER_NAME:sub(i, i))) end
    for i = n + 1, 5 do poke(0x7E0B3E + i, 0x00) end
  end
end

local function clear_defeated()
  for i = 0, 19 do poke(0x7E0B23 + i, 0) end
end

local function set_no_timelimit()
  poke(0x7E00AF, 0xFF)
  poke(0x7E00B2, 0xFF)
  poke(0x7E00AD, 0x00)
  poke(0x7E00AE, 0x00)
  poke(0x7E00B0, 0x00)
  poke(0x7E00B1, 0x00)
end

local function set_short_timelimit()
  -- 0 min, 0 sec, 2 ticks left for player (Black) -> triggers TIMEUP! quickly
  poke(0x7E00AF, 0x00)
  poke(0x7E00AE, 0x00)
  poke(0x7E00AD, 0x02)
  poke(0x7E00B2, 0x05)
  poke(0x7E00B1, 0x00)
  poke(0x7E00B0, 0x01)
end

local function fill_board(black_count, white_count)
  -- 64-byte Othello board at $01BA..$01F9 (0=empty, 1=black, 2=white)
  for i = 0, 63 do
    local v = 0
    if i < black_count then v = 1
    elseif i < black_count + white_count then v = 2 end
    poke(0x7E01BA + i, v)
  end
end

local function fill_board_draw_4()
  -- 2 black at top-left, 2 white at bottom-right (non-adjacent -> 0 legal moves for both, fast 4-stone tally!)
  for i = 0, 63 do poke(0x7E01BA + i, 0) end
  poke(0x7E01BA + 0, 1)
  poke(0x7E01BA + 1, 1)
  poke(0x7E01BA + 62, 2)
  poke(0x7E01BA + 63, 2)
end

local function fill_board_black_pass()
  -- White at (0,0), Black at (1,0), Empty at (2,0), White everywhere else:
  -- Black has 0 legal moves; White can play (2,0) to flip (1,0) -> BLACK PASS!
  for i = 0, 63 do poke(0x7E01BA + i, 2) end
  poke(0x7E01BA + 0, 2)
  poke(0x7E01BA + 1, 1)
  poke(0x7E01BA + 2, 0)
end

local function fill_board_white_pass()
  -- Black everywhere except (1,0)=W, (2,0)=empty, (1,1)=W, (2,1)=empty.
  -- Black plays (2,0) flipping (1,0); then White has 0 legal moves while Black still has (2,1) -> WHITE PASS!
  for i = 0, 63 do poke(0x7E01BA + i, 1) end
  poke(0x7E01BA + 1, 2)
  poke(0x7E01BA + 2, 0)
  poke(0x7E01BA + 9, 2)
  poke(0x7E01BA + 10, 0)
end

-- Helper: inject a one-shot button bit into $68 (A=$80) or $69 (Start=$10, Select=$20)
-- at a specific PC, count times.
local function inject_button(pc, addr, mask, count, cond)
  local left = count or 1
  L.on_exec(pc, pc, function()
    if left <= 0 then return end
    if cond and not cond() then return end
    poke(addr, peek(addr) | mask)
    left = left - 1
  end)
end

-- Helper: fast-skip the long intro spiral ($DEF3) straight into forest BG ($E0AB) -> rabbit setup ($E358)
local function hook_skip_intro_spiral()
  local skipped_spiral, skipped_a1, skipped_a2, skipped_a3 = false, false, false, false
  L.on_exec(0x00DFA0, 0x00DFA0, function()
    if not skipped_spiral then
      poke(0x7E01B9, 3)
      skipped_spiral = true
    end
  end)
  L.on_exec(0x00DFDF, 0x00DFDF, function()
    if not skipped_a1 then
      local s = emu.getState()
      emu.setState({ ["cpu.ps"] = s["cpu.ps"] | 1 })
      skipped_a1 = true
    end
  end)
  L.on_exec(0x00E04C, 0x00E04C, function()
    if not skipped_a2 then
      local s = emu.getState()
      emu.setState({ ["cpu.ps"] = s["cpu.ps"] | 1 })
      skipped_a2 = true
    end
  end)
  L.on_exec(0x00E17D, 0x00E17D, function()
    if not skipped_a3 then
      local s = emu.getState()
      emu.setState({ ["cpu.ps"] = s["cpu.ps"] | 1 })
      skipped_a3 = true
    end
  end)
end

-- PROJECT 2: per scene definition:
--   entry : Bank $00 PC to jump to on first $00:84F3 RTS from $00:CFF0 (nil = natural boot)
--   wram  : table of { [addr] = val } written before jumping
--   init  : optional function() run at warp time (sets defaults, installs scene-specific hooks)
local SCENES = {
  -- 1. Boot & Title
  boot_logo = {
    entry = nil,
  },
  title = {
    entry = 0xCD85,
  },
  title_menu = {
    entry = 0xCD85,
    init = function()
      inject_button(0x00CDA0, 0x7E0069, 0x10, 1) -- press Start on title idle
    end,
  },

  -- 2. Opening story crawl (attract mode)
  opening_crawl = {
    entry = 0xD1D3,
  },

  -- 3. Intro cutscene & Rabbit setup menus (5 BG2 screens)
  intro_spiral = {
    entry = 0xDEF3,
  },
  rabbit_intro_q1 = {
    entry = 0xCE8A,
    init = function()
      hook_skip_intro_spiral()
    end,
  },
  rabbit_intro_color = {
    entry = 0xCE8A,
    init = function()
      hook_skip_intro_spiral()
      inject_button(0x00E482, 0x7E0068, 0x80, 1) -- confirm Q1 -> color menu
    end,
  },
  rabbit_intro_timelimit = {
    entry = 0xCE8A,
    init = function()
      hook_skip_intro_spiral()
      inject_button(0x00E482, 0x7E0068, 0x80, 1)
      inject_button(0x00E4E6, 0x7E0068, 0x80, 1) -- confirm color -> time limit menu
    end,
  },
  rabbit_intro_limit_min = {
    entry = 0xCE8A,
    init = function()
      hook_skip_intro_spiral()
      inject_button(0x00E482, 0x7E0068, 0x80, 1)
      inject_button(0x00E4E6, 0x7E0068, 0x80, 1)
      -- $D7=0 is "あり" (Yes) -> enters 5/10/20 min submenu ($E5AE)
      inject_button(0x00E55C, 0x7E0068, 0x80, 1)
    end,
  },
  rabbit_intro_help = {
    entry = 0xCE8A,
    init = function()
      hook_skip_intro_spiral()
      inject_button(0x00E482, 0x7E0068, 0x80, 1)
      inject_button(0x00E4E6, 0x7E0068, 0x80, 1)
      -- $D7=2 is "解説" (Explanation) -> enters help screen ($E58B)
      local done = false
      L.on_exec(0x00E55C, 0x00E55C, function()
        if not done then
          poke(0x7E00D7, 2)
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          done = true
        end
      end)
    end,
  },

  -- 4. Name & Password Entry
  name_entry_prompt = {
    entry = 0xCECD,
  },
  name_entry = {
    entry = 0xCECD,
    init = function()
      -- Dismiss the blue prompt bubble ($DA0A) -> opens live name keyboard ($DA24)
      inject_button(0x00DA0A, 0x7E0068, 0x80, 1)
    end,
  },
  name_entry_en = {
    entry = 0xCECD,
    init = function()
      inject_button(0x00DA0A, 0x7E0068, 0x80, 1)
      -- Ensure Page 2 (English A-Z, 0-9): press Select only if not already on Page 2
      inject_button(0x00DA86, 0x7E0069, 0x20, 2, function() return peek(0x7E00D7) ~= 2 end)
    end,
  },
  password_entry_prompt = {
    entry = 0xCECD,
    init = function()
      inject_button(0x00DA0A, 0x7E0068, 0x80, 1) -- dismiss name prompt
      local done = false
      L.on_exec(0x00DA7D, 0x00DA7D, function()
        if not done then
          poke(0x7E0B44, 0x01) -- non-empty char so $DB24 exits cleanly
          poke(0x7E0069, peek(0x7E0069) | 0x10) -- Start confirms name -> shows password prompt bubble ($D9AC)
          done = true
        end
      end)
    end,
  },
  password_entry = {
    entry = 0xCECD,
    init = function()
      inject_button(0x00DA0A, 0x7E0068, 0x80, 2) -- dismiss name prompt & password prompt
      local done = false
      L.on_exec(0x00DA7D, 0x00DA7D, function()
        if not done then
          poke(0x7E0B44, 0x01)
          poke(0x7E0069, peek(0x7E0069) | 0x10)
          done = true
        end
      end)
    end,
  },
  password_wrong = {
    entry = 0xCECD,
    init = function()
      inject_button(0x00DA0A, 0x7E0068, 0x80, 2) -- dismiss name & password prompts
      local left = 2
      L.on_exec(0x00DA7D, 0x00DA7D, function()
        if left > 0 then
          poke(0x7E0B44, 0x01) -- 'あ' is a valid non-empty name & an invalid password -> triggers $D990!
          poke(0x7E0069, peek(0x7E0069) | 0x10)
          left = left - 1
        end
      end)
    end,
  },

  -- 5. World Map & Opponent Select + Pre-Match Submenus
  world_map = {
    entry = 0xBCAD,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1 },
  },
  opp_select_w1 = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
  },
  opp_select_w2 = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 2, [0x7E002D] = 0 },
  },
  opp_select_w3 = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 3, [0x7E002D] = 0 },
  },
  opp_select_w4 = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 4, [0x7E002D] = 0 },
  },
  opp_intro = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1) -- select opponent -> intro ($C4B2)
    end,
  },
  opp_confirm = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1)
      inject_button(0x00C502, 0x7E0068, 0x80, 20) -- page through intro -> confirm ($C522)
    end,
  },
  opp_color = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1)
      inject_button(0x00C502, 0x7E0068, 0x80, 20)
      inject_button(0x00C587, 0x7E0068, 0x80, 1) -- Yes -> color choice ($C5A0)
    end,
  },
  opp_timelimit = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1)
      inject_button(0x00C502, 0x7E0068, 0x80, 20)
      inject_button(0x00C587, 0x7E0068, 0x80, 1)
      inject_button(0x00C605, 0x7E0068, 0x80, 1) -- Black -> time limit ($C61E)
    end,
  },
  opp_timelimit_min = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 1, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1)
      inject_button(0x00C502, 0x7E0068, 0x80, 20)
      inject_button(0x00C587, 0x7E0068, 0x80, 1)
      inject_button(0x00C605, 0x7E0068, 0x80, 1)
      local done = false
      L.on_exec(0x00C683, 0x00C683, function()
        if not done then
          poke(0x7E00AD, 1) -- あり (Yes) -> 5/10/20/CANCEL
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          done = true
        end
      end)
    end,
  },
  opp_timelimit_w4 = {
    entry = 0xC150,
    wram = { [0x7E0B37] = 5, [0x7E002C] = 4, [0x7E002D] = 0 },
    init = function()
      inject_button(0x00C2C5, 0x7E0068, 0x80, 1)
      inject_button(0x00C502, 0x7E0068, 0x80, 20)
      inject_button(0x00C587, 0x7E0068, 0x80, 1)
      inject_button(0x00C605, 0x7E0068, 0x80, 1)
      local done = false
      L.on_exec(0x00C683, 0x00C683, function()
        if not done then
          poke(0x7E00AD, 1) -- あり (Yes) -> 10/20/40/CANCEL (World 4)
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          done = true
        end
      end)
    end,
  },

  -- 6. Matches (all 6 worlds + 2P)
  match_rabbit = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
    end,
  },
  match_w1 = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function() set_no_timelimit() end,
  },
  match_w2 = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 2, [0x7E002D] = 0, [0x7E00A5] = 1, [0x7E000C] = 4, [0x7E00AA] = 0 },
    init = function() set_no_timelimit() end,
  },
  match_w3 = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 3, [0x7E002D] = 0, [0x7E00A5] = 2, [0x7E000C] = 3, [0x7E00AA] = 0 },
    init = function() set_no_timelimit() end,
  },
  match_w4 = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 4, [0x7E002D] = 0, [0x7E00A5] = 3, [0x7E000C] = 0, [0x7E00AA] = 0 },
    init = function() set_no_timelimit() end,
  },
  match_tamenori = {
    entry = 0x8232,
    wram = { [0x7E00AA] = 0 },
  },

  -- 7. Match Flow Events (hints, pass, tutorial, win, lose, draw, timeup)
  match_hint = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      inject_button(0x008DBF, 0x7E0069, 0x10, 1) -- press Start -> hint ($8E31)
    end,
  },
  match_no_hints = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 0, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      inject_button(0x008DBF, 0x7E0069, 0x10, 1) -- press Start with 0 hints -> $8EB4
    end,
  },
  match_pass = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board_black_pass()
          done = true
        end
      end)
    end,
  },
  match_pass_white = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 1 },
    init = function()
      set_no_timelimit()
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board_white_pass()
          done = true
        end
      end)
    end,
  },
  match_win = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board(4, 0) -- 4 black, 0 white -> 0 legal moves for both, fast 4-stone tally
          done = true
        end
      end)
      -- Advance past the pre-tally PUSH A BUTTON ($8A87) so we land on "<name> WINS!"
      inject_button(0x008C8B, 0x7E0068, 0x80, 1)
    end,
  },
  match_lose = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board(0, 4) -- 0 black, 4 white -> 0 legal moves for both, fast 4-stone tally
          done = true
        end
      end)
      inject_button(0x008C8B, 0x7E0068, 0x80, 1)
    end,
  },
  match_draw = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_no_timelimit()
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board_draw_4()
          done = true
        end
      end)
      inject_button(0x008C8B, 0x7E0068, 0x80, 1)
    end,
  },
  match_timeup = {
    entry = 0x81CE,
    wram = { [0x7E002C] = 1, [0x7E002D] = 0, [0x7E00A5] = 0, [0x7E000C] = 5, [0x7E00AA] = 0 },
    init = function()
      set_short_timelimit()
    end,
  },
  match_rabbit_tutorial = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
      local done = false
      L.on_exec(0x008DC8, 0x008DC8, function()
        if not done then
          -- Legal opening move for Black: (3, 2); set move counter to 9 so it hits 10 ($0A) -> $89C6
          poke(0x7E00A7, 3)
          poke(0x7E00A8, 2)
          poke(0x7E0B5D, 9)
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          done = true
        end
      end)
    end,
  },
  match_rabbit_tutorial_full = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
      local done = false
      L.on_exec(0x008DC8, 0x008DC8, function()
        if not done then
          poke(0x7E00A7, 3)
          poke(0x7E00A8, 2)
          poke(0x7E0B5D, 9)
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          done = true
        end
      end)
      -- Page 1 ("One moment, please.") waits at $8C8B; pages 2..6 ($8A41 loop) wait at $8508!
      local page = 0
      local pending = false
      local wait = 0
      local function handle_wait()
        if not pending and page < 6 then
          pending = true
          wait = 4
        elseif pending and wait == 0 then
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          pending = false
        end
      end
      L.on_exec(0x008C8B, 0x008C8B, handle_wait)
      L.on_exec(0x008508, 0x008508, handle_wait)
      L.on_frame(function()
        if pending and wait > 0 then
          wait = wait - 1
          if wait == 0 then
            page = page + 1
            L.shot(string.format("tut_p%02d.png", page))
          end
        end
      end)
    end,
  },
  match_rabbit_win = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board(4, 0)
          done = true
        end
      end)
      inject_button(0x008C8B, 0x7E0068, 0x80, 1) -- past pre-tally pause -> Rabbit win speech ($89FA)
    end,
  },
  match_rabbit_win_full = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board(4, 0)
          done = true
        end
      end)
      local count = 0
      local pending = false
      local wait = 0
      local function handle_wait()
        if count == 0 then
          -- Skip pre-tally pause immediately
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          count = 1
          return
        end
        if not pending and count <= 3 then
          pending = true
          wait = 4
        elseif pending and wait == 0 then
          poke(0x7E0068, peek(0x7E0068) | 0x80)
          pending = false
          count = count + 1
        end
      end
      L.on_exec(0x008C8B, 0x008C8B, handle_wait)
      L.on_exec(0x008508, 0x008508, handle_wait)
      L.on_frame(function()
        if pending and wait > 0 then
          wait = wait - 1
          if wait == 0 then
            L.shot(string.format("win_p%02d.png", count))
          end
        end
      end)
    end,
  },
  match_rabbit_lose = {
    entry = 0x825F,
    init = function()
      set_no_timelimit()
      poke(0x7E00AA, 0)
      local done = false
      L.on_exec(0x008B3A, 0x008B3A, function()
        if not done then
          fill_board(0, 4)
          done = true
        end
      end)
      inject_button(0x008C8B, 0x7E0068, 0x80, 1) -- past pre-tally pause -> Rabbit lose speech ($8A31)
    end,
  },

  -- 8. 2-Player Mode
  two_player_notice = {
    entry = 0xCF4E,
  },
  two_player_match = {
    entry = 0xCF51,
  },

  -- 9. World Clear, Passwords & Realm Transitions
  world_clear_rabbit = {
    entry = 0xF8B3,
    wram = { [0x7E002C] = 1 },
  },
  password_reveal_0 = {
    entry = 0xEB34,
    init = function()
      if PW_LEVEL then
        local done = false
        L.on_exec(0x00EB7C, 0x00EB7C, function()
          if not done then
            emu.setState({ ["cpu.a"] = PW_LEVEL })
            done = true
          end
        end)
      end
    end,
  },
  password_reveal_1 = {
    entry = 0xEB34,
    init = function()
      local done = false
      L.on_exec(0x00EB7C, 0x00EB7C, function()
        if not done then emu.setState({ ["cpu.a"] = 1 }); done = true end
      end)
    end,
  },
  password_reveal_2 = {
    entry = 0xEB34,
    init = function()
      local done = false
      L.on_exec(0x00EB7C, 0x00EB7C, function()
        if not done then emu.setState({ ["cpu.a"] = 2 }); done = true end
      end)
    end,
  },
  password_reveal_3 = {
    entry = 0xEB34,
    init = function()
      local done = false
      L.on_exec(0x00EB7C, 0x00EB7C, function()
        if not done then emu.setState({ ["cpu.a"] = 3 }); done = true end
      end)
    end,
  },
  password_reveal_4 = {
    entry = 0xEB34,
    init = function()
      local done = false
      L.on_exec(0x00EB7C, 0x00EB7C, function()
        if not done then emu.setState({ ["cpu.a"] = 4 }); done = true end
      end)
    end,
  },
  keyboard_select_check = {
    entry = 0xCECD,
    init = function()
      inject_button(0x00DA0A, 0x7E0068, 0x80, 1)
      local pressed = 0
      L.on_exec(0x00DA86, 0x00DA86, function()
        if pressed < 3 then
          poke(0x7E0069, peek(0x7E0069) | 0x20) -- press SELECT 3 times
          pressed = pressed + 1
        end
      end)
      L.on_exec(0x00DA9F, 0x00DA9F, function()
        if pressed > 0 and pressed <= 3 then
          L.log(string.format("SELECT_CHECK press=%d D7=%d", pressed, peek(0x7E00D7)))
          if pressed == 3 then pressed = 4 end
        end
      end)
    end,
  },
  stress_pw_all = {
    entry = 0xCECD,
    init = function()
      -- Test submitting all 6 English passwords + 20-char wrong password through $00:D941 (vwf_check_password)
      -- Order: wrong (20 W's -> $CF=0, loops back to password entry), then each valid password -> log $CF!
      local cases = {
        { name = "WRONG20", text = "WWWWWWWWWWWWWWWWWWWW", expect = 0 },
        { name = "PW1", text = "OTHELLOWORLD", expect = 1 },
        { name = "PW2", text = "BEYONDRAINBOW", expect = 2 },
        { name = "PW3", text = "BABELTOWER", expect = 3 },
        { name = "PW4", text = "BEYONDTHUNDER", expect = 4 },
        { name = "PW5", text = "BEYONDLIGHT", expect = 5 },
        { name = "PW6", text = "LONGLIVEMARX", expect = 6 },
      }
      local idx = 0
      local submitted_name = false
      inject_button(0x00DA0A, 0x7E0068, 0x80, 20) -- auto-dismiss prompt bubbles
      L.on_exec(0x00DA7D, 0x00DA7D, function()
        if not submitted_name then
          -- First entry is player name (1 char 'A')
          poke(0x7E0B44, encode_en_char("A"))
          poke(0x7E0B45, 0x00)
          poke(0x7E0069, peek(0x7E0069) | 0x10)
          submitted_name = true
          return
        end
        if idx < #cases then
          idx = idx + 1
          local c = cases[idx]
          for i = 0, 20 do poke(0x7E0B44 + i, 0x00) end
          for i = 1, #c.text do poke(0x7E0B43 + i, encode_en_char(c.text:sub(i, i))) end
          poke(0x7E0069, peek(0x7E0069) | 0x10)
        end
      end)
      -- Hook $00:D945 (RTS of $00:D941 hook) to check $CF and keep looping for remaining test cases
      L.on_exec(0x00D945, 0x00D945, function()
        if idx >= 1 and idx <= #cases then
          local c = cases[idx]
          local got = peek(0x7E00CF)
          L.log(string.format("PW_CHECK %s got=%d expect=%d %s", c.name, got, c.expect, got == c.expect and "OK" or "FAIL"))
          if idx < #cases then
            -- Force mismatch after logging so the game stays on password entry for the next test case!
            poke(0x7E00CF, 0)
          end
        end
      end)
    end,
  },
  trans_w1_w2 = {
    entry = 0xEC80,
    wram = { [0x7E002C] = 1 },
  },
  trans_w2_w3 = {
    entry = 0xF1B1,
    wram = { [0x7E002C] = 2 },
  },
  trans_w3_w4 = {
    entry = 0xF2D5,
    wram = { [0x7E002C] = 3 },
  },

  -- 10. Sanctuary (crawl, orb choice, Level 4 password, gate)
  sanctuary_crawl = {
    entry = 0xF5F1,
    wram = { [0x7E0004] = 0 },
  },
  sanctuary_orb_choice = {
    entry = 0xF5F1,
    wram = { [0x7E0004] = 0 },
    init = function()
      -- Let all 88 rows of the Sanctuary crawl scroll through (so the orb choice text is drawn into VRAM)
      -- while running at 2x speed by skipping the second WaitVBlank at $F691.
      L.on_exec(0x00F691, 0x00F691, function()
        poke(0x7E003A, 1)
      end)
    end,
  },
  sanctuary_password_4 = {
    entry = 0xF5F1,
    wram = { [0x7E0004] = 0 },
    init = function()
      local done_scroll = false
      L.on_exec(0x00F68E, 0x00F68E, function()
        if not done_scroll then
          poke(0x7E00DC, 1)
          done_scroll = true
        end
      end)
      inject_button(0x00F550, 0x7E0068, 0x80, 1) -- choose Black Orb -> animation -> Level 4 password ($EA60)
      L.on_exec(0x00F6C5, 0x00F6C5, function()
        emu.setState({ ["cpu.x"] = 1 }) -- shorten the 21-step animation wait
      end)
    end,
  },

  -- 11. Ending & Staff Credits
  ending_crawl = {
    entry = 0xD2E7,
  },
  ending_credits = {
    entry = 0xD2E7,
    init = function()
      -- Shorten ending crawl ($D2EF) to 1 row so it transitions cleanly into staff credits ($D3B3)
      local done = false
      L.on_exec(0x00D367, 0x00D367, function()
        if not done then
          poke(0x7E0BE8, 1)
          done = true
        end
      end)
    end,
  },
}

-- PROJECT 4: opt-in cheats
local function cheats()
  if GOD then
    if peek(0x7E00AF) ~= 0xFF and peek(0x7E00AF) < 5 then poke(0x7E00AF, 5) end
    if peek(0x7E000C) == 0 and peek(0x7E002C) < 4 then poke(0x7E000C, 1) end
  end
end

if FAST then
  -- Skip typewriter delays in match dialogue ($9266) and password reveal ($EA8B)
  L.on_exec(0x009268, 0x009268, function() emu.setState({ ["cpu.x"] = 1 }) end)
  L.on_exec(0x00EA8D, 0x00EA8D, function() emu.setState({ ["cpu.x"] = 1 }) end)
end

local warped = SCENE == nil or SCENE == ""
local cfg = nil
if not warped then
  cfg = SCENES[SCENE]
  if not cfg then error("warp.lua: no scene " .. tostring(SCENE)) end
end

-- PROJECT 1 & 3: hook first $00:84F3 (RTS of $84E7) called from $00:CFF0 (return addr $CFF2)
L.on_exec(0x0084F3, 0x0084F3, function()
  if warped then return end
  local sp = emu.getState()["cpu.sp"]
  if peek16(0x7E0000 + sp + 1) ~= 0xCFF2 then return end
  write_default_name()
  clear_defeated()
  if cfg.wram then
    for a, v in pairs(cfg.wram) do poke(a, v) end
  end
  if WORLD_OVERRIDE then poke(0x7E002C, WORLD_OVERRIDE) end
  if OPP_OVERRIDE then poke(0x7E002D, OPP_OVERRIDE) end
  if HINT_COUNT then poke(0x7E000C, HINT_COUNT) end
  if cfg.init then cfg.init() end
  if cfg.entry then
    poke16(0x7E0000 + sp + 1, cfg.entry - 1)
  end
  warped = true
  L.log("WARP " .. SCENE .. " frame " .. L.frame)
end)

local last
L.on_frame(function(n)
  cheats()
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
