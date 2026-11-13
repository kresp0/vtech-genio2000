-- Drives the text editor in headless MAME and models what MAME lacks: the Super Memoria cartridge (32 KiB of
-- SRAM read and written through taps on 8000-BFFF) and swapping cartridges while the program runs. Taken from
-- examples/supermem-test/tests/drive.lua (same author), with typing and SRAM pokes added.
-- env: SM_SCRIPT, SM_DIR, SM_BAUD (57600), SM_A14 = bit0 | bit1 (selector bit that picks the SRAM half),
--      SM_FAULT = none | nowr | stuck | a13, SM_INIT = fmt | blank | <file of 32768 bytes>
-- Script lines: wait <s> | press <field>[+<field>] | type <text> (letters, digits, space, | = INTRO) | poke <hex off> <hex byte>
--               | hold <field> <s> | expectoff 0|1 | cart rom|none|sm | expect <row> <text> | waitfor <row> <text> <s>
--               | snap | screen | sram <file> | quit
-- Copyright (C) 2026 Santiago Crespo
-- SPDX-License-Identifier: 0BSD
local machine = manager.machine
local cpu = machine.devices[":maincpu"]
local prg, ios = cpu.spaces["program"], cpu.spaces["io"]
local dir = os.getenv("SM_DIR") or "."
local a14 = os.getenv("SM_A14") or "bit0"
local fault = os.getenv("SM_FAULT") or "none"
local bt = 1 / tonumber(os.getenv("SM_BAUD") or "57600")
local log = io.open(dir .. "/drive.log", "w")
log:setvbuf("line")
local ser = io.open(dir .. "/serial.txt", "wb")
local function now() return machine.time:as_double() end

-- ---------------------------------------------------------------- the Super Memoria
local sram = {}
local init = os.getenv("SM_INIT") or "fmt"
if init == "fmt" or init == "blank" then
  local x = 12345
  for i = 0, 0x7FFF do
    x = (x * 1103515245 + 12345) & 0x7FFFFFFF
    sram[i] = init == "blank" and 0 or (x >> 16) & 0xFF
  end
  if init == "fmt" then
    sram[0], sram[1], sram[2], sram[6], sram[7] = 0x55, 0xAA, 0xEE, 0xBB, 0x46
  end
else
  local f = assert(io.open(init, "rb"))
  local s = f:read("a")
  f:close()
  for i = 0, 0x7FFF do sram[i] = s:byte(i + 1) end
end
local function save_sram(path)
  local f = io.open(path, "wb")
  for i = 0, 0x7FFF do f:write(string.char(sram[i])) end
  f:close()
end
save_sram(dir .. "/sram_before.bin")

local cart, p03, nwrites = "rom", 0x80, 0
local function index(addr)
  local off = addr - 0x8000
  if fault == "a13" then off = off & ~0x2000 end       -- A13 not connected: the two 8 KiB halves alias
  local half = (a14 == "bit1") and ((p03 >> 1) & 1) or (p03 & 1)
  return half * 0x4000 + off
end

taps = {}   -- global: a collected tap makes MAME crash
taps[1] = ios:install_write_tap(0x03, 0x03, "page", function(offset, data, mask)
  p03 = data
  return data
end)
local offreq = 0
taps[5] = ios:install_write_tap(0x12, 0x12, "sys", function(offset, data, mask)
  if data & 1 == 1 then offreq = offreq + 1 end
  return data
end)
taps[2] = prg:install_read_tap(0x8000, 0xBFFF, "smread", function(offset, data, mask)
  if p03 & 0x80 == 0 or cart == "rom" then return data end
  if cart == "none" then return 0xFF end
  local i = index(offset)
  local v = sram[i]
  if fault == "stuck" and i == 0x1234 then v = v | 0x08 end
  return v
end)
taps[3] = prg:install_write_tap(0x8000, 0xBFFF, "smwrite", function(offset, data, mask)
  if p03 & 0x80 ~= 0 and cart == "sm" and fault ~= "nowr" then
    sram[index(offset)] = data & 0xFF
    nwrites = nwrites + 1
  end
  return data
end)

-- ---------------------------------------------------------------- serial receiver (8N1)
local tr, lvl = {{0, true}}, true            -- transitions of the line {time, high}
taps[4] = ios:install_write_tap(0x10, 0x10, "data0", function(offset, data, mask)
  local high = (data & 1) == 0
  if high ~= lvl then
    lvl = high
    tr[#tr + 1] = {now(), high}
  end
  return data
end)
local function find(t)
  local lo, hi = 1, #tr
  while lo < hi do
    local m = (lo + hi + 1) // 2
    if tr[m][1] <= t then lo = m else hi = m - 1 end
  end
  return lo
end
local function level(t) return tr[find(t)][2] end
local search, nbytes, nfe = 0, 0, 0
local function decode()
  local t = now()
  while true do
    local i = find(search) + 1
    while tr[i] and tr[i][2] do i = i + 1 end
    if not tr[i] then break end
    local t0 = tr[i][1]
    if t < t0 + 10 * bt then break end
    if level(t0 + 0.5 * bt) then
      search = t0                             -- glitch, not a start bit
    else
      local b = 0
      for k = 0, 7 do if level(t0 + (1.5 + k) * bt) then b = b | (1 << k) end end
      if not level(t0 + 9.5 * bt) then nfe = nfe + 1 end
      ser:write(string.char(b))
      nbytes = nbytes + 1
      search = t0 + 9.5 * bt
    end
  end
  ser:flush()
end

-- ---------------------------------------------------------------- screen (HD44780 DDRAM, gl4000 map)
local ddram
for tag, dev in pairs(machine.devices) do
  if string.find(tag, "hd44780") then
    for name, idx in pairs(dev.items) do if string.find(name, "m_ddram") then ddram = emu.item(idx) end end
  end
end
local map4 = {0,1,2,3,8,9,10,11,12,13,14,15,24,25,26,27,28,29,30,31,
  64,65,66,67,72,73,74,75,76,77,78,79,88,89,90,91,92,93,94,95,
  4,5,6,7,16,17,18,19,20,21,22,23,32,33,34,35,36,37,38,39,
  68,69,70,71,80,81,82,83,84,85,86,87,96,97,98,99,100,101,102,103}
local function row(r)
  local s = ""
  for c = 0, 19 do
    local v = ddram:read(map4[r * 20 + c + 1])
    s = s .. ((v >= 0x20 and v < 0x7F) and string.char(v) or "?")
  end
  return (string.gsub(s, "%s+$", ""))
end
local function screen()
  for r = 0, 3 do log:write(string.format("  |%-20s|\n", row(r))) end
end

-- ---------------------------------------------------------------- script
local fields = {}
for _, port in pairs(machine.ioport.ports) do
  for name, f in pairs(port.fields) do fields[name] = f end
end
local lines = {}
for l in io.lines(os.getenv("SM_SCRIPT")) do
  if not string.match(l, "^%s*#") and string.match(l, "%S") then lines[#lines + 1] = l end
end
local pc, until_t, release, waiting = 1, 0, {}, nil
local npass, nfail = 0, 0
local function result(ok, what)
  if ok then npass = npass + 1 else nfail = nfail + 1 end
  log:write(string.format("%s %s\n", ok and "PASS" or "FAIL", what))
  if not ok then screen() end
end
local function finish()
  decode()
  save_sram(dir .. "/sram_after.bin")
  log:write(string.format("serial bytes=%d framing_errors=%d sram_writes=%d\n", nbytes, nfe, nwrites))
  log:write(string.format("RESULT pass=%d fail=%d\n", npass, nfail))
  log:flush()
  machine:exit()
end

local function step()
  local t = now()
  for i = #release, 1, -1 do
    if t >= release[i][1] then release[i][2]:set_value(0); table.remove(release, i) end
  end
  decode()
  if waiting then
    if row(waiting.r) == waiting.text then
      result(true, string.format("waitfor %d '%s' (%.1f s)", waiting.r, waiting.text, t - waiting.from))
      waiting = nil
    elseif t > waiting.limit then
      result(false, string.format("waitfor %d '%s'", waiting.r, waiting.text))
      waiting = nil
    end
    return
  end
  if t < until_t then return end
  while pc <= #lines do
    local l = lines[pc]
    pc = pc + 1
    local cmd, arg = string.match(l, "^(%S+)%s*(.*)$")
    if cmd == "wait" then
      until_t = t + tonumber(arg)
      return
    elseif cmd == "press" then
      for f in string.gmatch(arg, "[^+]+") do
        fields[f]:set_value(1)
        release[#release + 1] = {t + 0.15, fields[f]}
      end
      until_t = t + 0.3
      return
    elseif cmd == "type" then
      for i = #arg, 1, -1 do
        local c = string.sub(arg, i, i)
        local f = c == " " and "ESPACIO" or c == "|" and "INTRO" or string.upper(c)
        table.insert(lines, pc, "press " .. f)
      end
    elseif cmd == "poke" then
      local o, v = string.match(arg, "^(%x+) (%x+)$")
      sram[tonumber(o, 16)] = tonumber(v, 16)
    elseif cmd == "hold" then
      local f, s = string.match(arg, "^(.-) (%S+)$")
      fields[f]:set_value(1)
      release[#release + 1] = {t + tonumber(s), fields[f]}
      until_t = t + tonumber(s) + 0.2
      return
    elseif cmd == "expectoff" then
      result((offreq > 0) == (arg == "1"), "power-off requests: " .. offreq)
    elseif cmd == "cart" then
      cart = arg
      log:write(string.format("cart %s at %.2f\n", arg, t))
    elseif cmd == "expect" then
      local r, text = string.match(arg, "^(%d)%s?(.*)$")
      result(row(tonumber(r)) == text, string.format("expect %s '%s'", r, text))
    elseif cmd == "waitfor" then
      local r, text, s = string.match(arg, "^(%d) (.-) (%S+)$")
      waiting = {r = tonumber(r), text = text, from = t, limit = t + tonumber(s)}
      return
    elseif cmd == "snap" then
      machine.video:snapshot()
    elseif cmd == "screen" then
      screen()
    elseif cmd == "sram" then
      save_sram(dir .. "/" .. arg)
    elseif cmd == "quit" then
      finish()
      return
    end
  end
end

log:write(string.format("drive ready: A14=%s fault=%s init=%s\n", a14, fault, init))
emu.register_frame_done(step)
