from lupa import LuaRuntime

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute('''
OldKraken = {
    name = "OldKraken",
    version = "0.5.10-alpha.1",
    L = function(s) return s end,
}

local nowTs = 1700000000
function _G.GetServerTime() return nowTs end
function _G._setTime(t) nowTs = t end
function _G.date(fmt, ts) return string.format("%s:%d", fmt, ts or nowTs) end

local inGuild = true
local guildName = "Old Kraken"
local realmName = "Forever"
function _G.IsInGuild() return inGuild end
function _G.GetGuildInfo() return guildName end
function _G.GetRealmName() return realmName end
function _G._setGuild(g, r, status)
    if status ~= nil then inGuild = status end
    if g ~= nil then guildName = g end
    if r ~= nil then realmName = r end
end

_G._sentAddonMessages = 0
function _G.SendAddonMessage() _G._sentAddonMessages = _G._sentAddonMessages + 1 end

local queryCalls = 0
function _G.QueryGuildEventLog() queryCalls = queryCalls + 1 end
function _G._getQueryCalls() return queryCalls end

local mockEvents = {}
function _G._setMockEvents(ev) mockEvents = ev or {} end
function _G.GetNumGuildEvents() return #mockEvents end
function _G.GetGuildEventInfo(i)
    local e = mockEvents[i]
    if not e then return nil end
    return e[1], e[2], e[3], e[4], e[5], e[6], e[7], e[8]
end

_G._registeredFrames = {}
function _G.CreateFrame(kind, name, parent, template)
    local f = { _kind = kind, _name = name, _scripts = {}, _events = {}, _shown = false }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:SetScript(ev, fn) self._scripts[ev] = fn end
    function f:SetSize() end
    function f:SetPoint() end
    function f:SetFrameStrata() end
    function f:EnableMouse() end
    function f:SetMovable() end
    function f:RegisterForDrag() end
    function f:SetText(t) self._text = t end
    function f:GetText() return self._text or "" end
    function f:SetAutoFocus() end
    function f:ClearFocus() end
    function f:SetWidth() end
    function f:SetJustifyH() end
    function f:SetTextColor() end
    function f:Show() self._shown = true end
    function f:Hide() self._shown = false end
    function f:SetShown(v) self._shown = not not v end
    function f:IsShown() return self._shown end
    function f:CreateFontString()
        local fs = {}
        function fs:SetPoint() end
        function fs:SetWidth() end
        function fs:SetJustifyH() end
        function fs:SetTextColor() end
        function fs:SetText(t) self._text = t end
        function fs:SetShown(v) self._shown = not not v end
        return fs
    end
    table.insert(_G._registeredFrames, f)
    if name then _G[name] = f end
    return f
end
UIParent = CreateFrame("Frame", "UIParent")
UISpecialFrames = {}
function _G.FauxScrollFrame_Update() end
function _G.FauxScrollFrame_GetOffset() return 0 end
function _G.FauxScrollFrame_OnVerticalScroll() end
''')

with open("Database.lua", "r", encoding="utf-8") as f:
    lua.execute(f.read())
lua.execute('''
OldKrakenDB = nil
OldKraken.Database:Initialize()
''')

with open("GuildRosterHistory.lua", "r", encoding="utf-8") as f:
    lua.execute(f.read())

lua.execute('''
local H = OldKraken.GuildRosterHistory
assert(H ~= nil, "GuildRosterHistory module must load")

local eventFrame
for i = #_G._registeredFrames, 1, -1 do
    if _G._registeredFrames[i]._events and _G._registeredFrames[i]._events["GUILD_EVENT_LOG_UPDATE"] then
        eventFrame = _G._registeredFrames[i]
        break
    end
end
assert(eventFrame ~= nil, "eventFrame must register GUILD_EVENT_LOG_UPDATE")

-- Unsolicited GUILD_EVENT_LOG_UPDATE when requestState == idle must be ignored
_setMockEvents({{"join", "Ghost", nil, nil, 0, 0, 0, nil}})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 0, "Unsolicited GUILD_EVENT_LOG_UPDATE must be ignored when no request is pending")

-- 1. Timestamp calculation & precision
local tsNil, precNil = H:ComputeEventTime(1700000000, 0, 0, 0, nil)
assert(tsNil == nil and precNil == "detection", "< 1h event must have approxTs == nil and precision == detection")

local tsZero, precZero = H:ComputeEventTime(1700000000, 0, 0, 0, 0)
assert(tsZero == nil and precZero == "detection", "0,0,0,0 must have approxTs == nil and precision == detection")

local tsHour, precHour = H:ComputeEventTime(1700000000, 0, 0, 2, 3)
assert(precHour == "hour" and tsHour == 1700000000 - ((2 * 24 + 3) * 3600), "2d 3h must compute hour-precision approxTs")

-- 2. Initial snapshot + re-query with same log -> no duplicates
_setTime(1700000000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "Kaelen", "Bladegale", nil, 0, 0, 2, 0},
    {"join", "Адриан", "Хорс", nil, 0, 0, 0, nil},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
local entries = H:GetEntries()
assert(#entries == 2, "Initial log must store 2 entries, got " .. #entries)
assert(entries[1].timePrecision == "hour" and entries[1].approxTs ~= nil)
assert(entries[2].timePrecision == "detection" and entries[2].approxTs == nil and entries[2].seenAt == 1700000000)

_setTime(1700000060)
assert(H:RequestLog() == true)
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 2, "Re-processing identical log must not duplicate entries")

-- 3. Relative age shift (+2h) -> 0 duplicates
_setTime(1700000000 + 7200)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "Kaelen", "Bladegale", nil, 0, 0, 2, 2},
    {"join", "Адриан", "Хорс", nil, 0, 0, 0, 2},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 2, "Relative age shift (+2h) must not duplicate existing entries")

-- 4. Two identical events within 2 hours (both preserved)
_setTime(1700000000 + 7500)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "Kaelen", "Bladegale", nil, 0, 0, 2, 2},
    {"join", "Адриан", "Хорс", nil, 0, 0, 0, 2},
    {"join", "Адриан", "Хорс", nil, 0, 0, 0, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 3, "Two identical events in same window must both be kept, got " .. #H:GetEntries())

-- 5. Ambiguous alignment test: overlapA == overlapB == 1 with differing append/prepend slices -> conservative keep of all currSnap
_setGuild("AmbigGuild", "Forever", true)
_setTime(1700000000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "Alpha", nil, nil, 0, 0, 0, 0},
    {"join", "Beta", nil, nil, 0, 0, 0, 0},
    {"join", "Gamma", nil, nil, 0, 0, 0, 0},
    {"join", "Alpha", nil, nil, 0, 0, 0, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 4)
_setTime(1700000120)
assert(H:RequestLog() == true)
-- Equal overlapA=1 (trailing Alpha) and overlapB=1 (leading Alpha), differing slices ([Delta,Epsilon,Alpha] vs [Epsilon,Delta,Alpha])
_setMockEvents({
    {"join", "Alpha", nil, nil, 0, 0, 0, 0},
    {"quit", "Delta", nil, nil, 0, 0, 0, 0},
    {"quit", "Epsilon", nil, nil, 0, 0, 0, 0},
    {"join", "Alpha", nil, nil, 0, 0, 0, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
local ambigEntries = H:GetEntries()
assert(#ambigEntries == 8, "Ambiguous equal overlap with differing slices must conservatively add all 4 currSnap entries, got " .. #ambigEntries)
assert(ambigEntries[5].player1 == "Alpha" and ambigEntries[6].player1 == "Delta" and ambigEntries[7].player1 == "Epsilon" and ambigEntries[8].player1 == "Alpha", "Ambiguous fallback must preserve exact currSnap order")

-- 6. Guild change between QueryGuildEventLog() and GUILD_EVENT_LOG_UPDATE (stale response rejected)
_setGuild("GuildA", "Forever", true)
_setTime(1700010000)
assert(H:RequestLog() == true)
local st, pScope = H:GetRequestState()
assert(st == "pending" and pScope == "Forever\001GuildA")
_setGuild("GuildB", "Forever", true)
_setMockEvents({{"join", "FromGuildA", nil, nil, 0, 0, 0, nil}})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 0, "Stale GUILD_EVENT_LOG_UPDATE after guild change must NOT write into GuildB")
local stAfter = H:GetRequestState()
assert(stAfter == "stale", "Request state must become stale on scope mismatch")

-- 7. No guild during GUILD_EVENT_LOG_UPDATE -> ignored cleanly
_setGuild("GuildA", "Forever", true)
_setTime(1700010100)
assert(H:RequestLog() == true)
_setGuild(nil, "Forever", false)
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(H:GetRequestState() == "stale", "Leaving guild before response must mark request stale")

-- 8. Throttle: 60s cooldown, clock rollback protection, invalid time guard
_setGuild("ThrottleGuild", "Forever", true)
_setTime(1700020000)
local qBefore = _getQueryCalls()
assert(H:RequestLog() == true and _getQueryCalls() == qBefore + 1)
local ok2, r2 = H:RequestLog()
assert(ok2 == false and r2 == "throttled")
-- Clock rollback: now < lastQueryAt must NOT permanently lock out queries
_setTime(1700019000)
assert(H:RequestLog() == true and _getQueryCalls() == qBefore + 2, "Clock rollback must reset throttle rather than lock out")
-- Invalid time (0 / nil): RequestLog must fail cleanly
_setTime(0)
local okNoTime, rNoTime = H:RequestLog()
assert(okNoTime == false and rNoTime == "no_time", "Invalid time must block RequestLog cleanly")

-- 9. 500-entry cap (trims oldest by stored order even when approxTs == nil)
_setGuild("CapGuild", "Forever", true)
_setTime(1700030000)
assert(H:RequestLog() == true)
local bigBatch = {}
for i = 1, 520 do
    bigBatch[i] = {"join", "Player" .. i, nil, nil, 0, 0, 0, nil}
end
_setMockEvents(bigBatch)
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
local capped = H:GetEntries()
assert(#capped == 500, "History must be capped at 500 entries, got " .. #capped)
assert(capped[1].player1 == "Player21" and capped[500].player1 == "Player520")

-- 10. UI creation, Escape registration, and empty/populated render
_setGuild("UIGuild", "Forever", true)
_setTime(1700040000)
H:Show()
assert(_G["OldKrakenRosterHistoryFrame"] ~= nil and _G["OldKrakenRosterHistoryFrame"]:IsShown(), "History:Show() must create and show UI frame")
local inSpecial = false
for _, n in ipairs(UISpecialFrames) do
    if n == "OldKrakenRosterHistoryFrame" then inSpecial = true end
end
assert(inSpecial, "OldKrakenRosterHistoryFrame must be registered in UISpecialFrames for Escape")

-- 11. Zero GUILD addon traffic
assert(_G._sentAddonMessages == 0, "GuildRosterHistory must never send GUILD addon messages")

-- 12. Heuristic alignment edge cases:
-- 12a. Same-length snapshots (6 entries) with 1 changed entry must NOT return "none" (must not silently drop)
_setGuild("SameLen1", "Forever", true)
_setTime(1700060000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "P1", nil, nil, 0, 0, 1, 0},
    {"join", "P2", nil, nil, 0, 0, 1, 0},
    {"join", "P3", nil, nil, 0, 0, 1, 0},
    {"join", "P4", nil, nil, 0, 0, 1, 0},
    {"join", "P5", nil, nil, 0, 0, 1, 0},
    {"join", "P6", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 6)

_setTime(1700060120)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "P1", nil, nil, 0, 0, 1, 0},
    {"join", "P2_CHANGED", nil, nil, 0, 0, 1, 0},
    {"join", "P3", nil, nil, 0, 0, 1, 0},
    {"join", "P4", nil, nil, 0, 0, 1, 0},
    {"join", "P5", nil, nil, 0, 0, 1, 0},
    {"join", "P6", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() > 6, "Same-length snapshot with 1 changed entry must NOT be skipped as none")

-- 12b. 6-element shift with only 4 matches (66.7% < 80%): heuristic must NOT treat it as a clean 1-item shift
_setGuild("Thresh6", "Forever", true)
_setTime(1700061000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "A1", nil, nil, 0, 0, 1, 0},
    {"join", "A2", nil, nil, 0, 0, 1, 0},
    {"join", "A3", nil, nil, 0, 0, 1, 0},
    {"join", "A4", nil, nil, 0, 0, 1, 0},
    {"join", "A5", nil, nil, 0, 0, 1, 0},
    {"join", "A6", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
_setTime(1700061120)
assert(H:RequestLog() == true)
-- Shift by 1: 4 matches (A1,A2,A3,A4) and 2 mismatches out of 6 -> 4/6 < 80%, falls back conservatively
_setMockEvents({
    {"join", "NEW", nil, nil, 0, 0, 0, 0},
    {"join", "A1", nil, nil, 0, 0, 1, 0},
    {"join", "A2", nil, nil, 0, 0, 1, 0},
    {"join", "A3", nil, nil, 0, 0, 1, 0},
    {"join", "A4", nil, nil, 0, 0, 1, 0},
    {"join", "X5", nil, nil, 0, 0, 1, 0},
    {"join", "X6", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 13, "4/6 (66.7%) must not pass 80% threshold; conservative fallback adds currSnap")

-- 12c. True prepend on large log (6 entries, 1 new at front, 1 mid-log quirk -> 5/5+0 or 5/6 >= 80%): adds only 1 new entry
_setGuild("TruePrepend", "Forever", true)
_setTime(1700062000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "B1", nil, nil, 0, 0, 1, 0},
    {"join", "B2", nil, nil, 0, 0, 1, 0},
    {"join", "B3", nil, nil, 0, 0, 1, 0},
    {"join", "B4", nil, nil, 0, 0, 1, 0},
    {"join", "B5", nil, nil, 0, 0, 1, 0},
    {"join", "B6", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
_setTime(1700062120)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "B0_NEW", nil, nil, 0, 0, 0, 0},
    {"join", "B1", nil, nil, 0, 0, 1, 0},
    {"join", "B2", nil, nil, 0, 0, 1, 0},
    {"join", "B3", nil, nil, 0, 0, 1, 0},
    {"join", "B4_QUIRK", nil, nil, 0, 0, 1, 0},
    {"join", "B5", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() == 7 and H:GetEntries()[7].player1 == "B0_NEW", "Prepend with 4/5 (80%) and 3-run must add only B0_NEW, got " .. #H:GetEntries())

-- 12d. Tied alignments (prepend vs append with equal matches) -> conservative fallback
_setGuild("TiedAlign", "Forever", true)
_setTime(1700063000)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
_setTime(1700063120)
assert(H:RequestLog() == true)
_setMockEvents({
    {"join", "X1", nil, nil, 0, 0, 0, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Same", nil, nil, 0, 0, 1, 0},
    {"join", "Y1", nil, nil, 0, 0, 0, 0},
})
eventFrame._scripts.OnEvent(eventFrame, "GUILD_EVENT_LOG_UPDATE")
assert(#H:GetEntries() > 5, "Tied prepend/append alignments must not arbitrarily pick one and drop entries")

-- 13. Leaving and rejoining the same guild without reload must reset lastSeenScopeKey and auto-query
_setGuild("RejoinGuild", "Forever", true)
_setTime(1700070000)
local qRejoinBefore = _getQueryCalls()
eventFrame._scripts.OnEvent(eventFrame, "GUILD_ROSTER_UPDATE")
assert(_getQueryCalls() == qRejoinBefore + 1, "Initial GUILD_ROSTER_UPDATE in RejoinGuild must query")
-- Leave guild
_setGuild(nil, "Forever", false)
eventFrame._scripts.OnEvent(eventFrame, "GUILD_ROSTER_UPDATE")
-- Rejoin same guild after cooldown
_setGuild("RejoinGuild", "Forever", true)
_setTime(1700070120)
eventFrame._scripts.OnEvent(eventFrame, "GUILD_ROSTER_UPDATE")
assert(_getQueryCalls() == qRejoinBefore + 2, "Rejoining the same guild after leaving must auto-query")
''')

# 12. Reload persistence with saved lastSnapshot + /okr roster history command check
lua.execute('''
_setGuild("ReloadGuild", "Forever", true)
_setTime(1700050000)
assert(OldKraken.GuildRosterHistory:RequestLog() == true)
_setMockEvents({
    {"join", "PersistedPlayer", nil, nil, 0, 0, 1, 0},
})
local ef
for i = #_G._registeredFrames, 1, -1 do
    if _G._registeredFrames[i]._events and _G._registeredFrames[i]._events["GUILD_EVENT_LOG_UPDATE"] then
        ef = _G._registeredFrames[i]
        break
    end
end
ef._scripts.OnEvent(ef, "GUILD_EVENT_LOG_UPDATE")
assert(#OldKraken.GuildRosterHistory:GetEntries() == 1)
''')

# Simulate reload by re-loading GuildRosterHistory.lua against existing OldKrakenDB
with open("GuildRosterHistory.lua", "r", encoding="utf-8") as f:
    lua.execute(f.read())

lua.execute('''
_setTime(1700050120)
assert(OldKraken.GuildRosterHistory:RequestLog() == true)
local ef2
for i = #_G._registeredFrames, 1, -1 do
    if _G._registeredFrames[i]._events and _G._registeredFrames[i]._events["GUILD_EVENT_LOG_UPDATE"] then
        ef2 = _G._registeredFrames[i]
        break
    end
end
ef2._scripts.OnEvent(ef2, "GUILD_EVENT_LOG_UPDATE")
assert(#OldKraken.GuildRosterHistory:GetEntries() == 1, "Reload with saved lastSnapshot must not duplicate existing entry")

-- 12d. Same-length snapshot with isolated age-drift quirk and transient empty update must not duplicate recent events
local H2 = OldKraken.GuildRosterHistory
_setGuild("SameLenAgeDrift", "Forever", true)
_setTime(1700070000)
assert(H2:RequestLog() == true)
_setMockEvents({
    {"join", "O1", nil, nil, 0, 0, 30, 23},
    {"join", "O2", nil, nil, 0, 0, 10, 0},
    {"join", "O3", nil, nil, 0, 0, 5, 0},
    {"join", "O4", nil, nil, 0, 0, 2, 0},
    {"quit", "Steff Ops", nil, "Новачок", 0, 0, 0, 0},
})
ef2._scripts.OnEvent(ef2, "GUILD_EVENT_LOG_UPDATE")
assert(#H2:GetEntries() == 5)

-- Transient empty log update must not wipe lastSnapshot
_setTime(1700070300)
assert(H2:RequestLog() == true)
_setMockEvents({})
ef2._scripts.OnEvent(ef2, "GUILD_EVENT_LOG_UPDATE")
assert(#H2:GetEntries() == 5)

-- Next update with 30d->1m boundary drift on O1 (743h -> 720h) must not duplicate Steff Ops quit
_setTime(1700071200)
assert(H2:RequestLog() == true)
_setMockEvents({
    {"join", "O1", nil, nil, 0, 1, 0, 0},
    {"join", "O2", nil, nil, 0, 0, 10, 0},
    {"join", "O3", nil, nil, 0, 0, 5, 0},
    {"join", "O4", nil, nil, 0, 0, 2, 0},
    {"quit", "Steff Ops", nil, "Новачок", 0, 0, 0, 0},
})
ef2._scripts.OnEvent(ef2, "GUILD_EVENT_LOG_UPDATE")
assert(#H2:GetEntries() == 5, "Isolated age drift and transient empty update must not duplicate entries")
''')

# 13. Embedded journal path uses the real CreateEmbedded()/Show() integration:
# the callback registered by GuildRoster.lua's showHistoryTab() is the one invoked.
lua.execute('''
_setGuild("EmbeddedGuild", "Forever", true)
_setTime(1700050200)
local shownPage = nil
local showHistoryCalls = 0
OldKraken.UIHub = { ShowPage = function(_, key) shownPage = key end }

local host = CreateFrame("Frame", "OldKrakenRosterHost", UIParent)
host.historyPanel = CreateFrame("Frame", nil, host)
local panelShown = false
local function showHistoryTab()
    showHistoryCalls = showHistoryCalls + 1
    host.historyPanel._shown = true
    panelShown = true
    OldKraken.GuildRosterHistory:RequestLog()
    OldKraken.GuildRosterHistory:RenderUI()
end

local standalone = _G["OldKrakenRosterHistoryFrame"]
local standaloneShowCalls = 0
if standalone then
    local originalShow = standalone.Show
    function standalone:Show() standaloneShowCalls = standaloneShowCalls + 1; originalShow(self) end
end

local embedded = OldKraken.GuildRosterHistory:CreateEmbedded(host, showHistoryTab)
assert(embedded ~= nil and _G["OldKrakenRosterHistoryEmbedded"] == embedded,
    "CreateEmbedded() must create the embedded history panel")
OldKraken.GuildRosterHistory:Show()
assert(shownPage == "roster", "embedded History:Show() must route to the UIHub roster page")
assert(showHistoryCalls == 1 and panelShown,
    "embedded History:Show() must invoke the callback registered by CreateEmbedded()")
assert(standaloneShowCalls == 0, "embedded History:Show() must not open the standalone history window")

-- 15. I5: Scrollbar sync on mouse wheel and OnVerticalScroll
local scroll = _G["OldKrakenRosterHistoryScroll"]
assert(scroll ~= nil, "OldKrakenRosterHistoryScroll must exist")
local sbVal = 0
local fauxOffset = 0
_G.FauxScrollFrame_GetOffset = function() return fauxOffset end
_G.FauxScrollFrame_SetOffset = function(_, v) fauxOffset = v end
_G.FauxScrollFrame_OnVerticalScroll = function(self, offset, rowH, fn)
    fauxOffset = math.floor((offset or 0) / rowH + 0.5)
    if fn then fn() end
end
local sb = CreateFrame("Slider", "OldKrakenRosterHistoryScrollScrollBar", scroll)
function sb:GetValue() return sbVal end
function sb:SetValue(v)
    sbVal = v
    if scroll._scripts.OnVerticalScroll then scroll._scripts.OnVerticalScroll(scroll, v) end
end
scroll.ScrollBar = sb
-- Populate > 11 entries so maxOffset > 0
local many = {}
for i = 1, 25 do many[i] = {"join", "Player" .. i, nil, nil, 0, 0, i, 0} end
_setMockEvents(many)
local evFrame
for i = #_G._registeredFrames, 1, -1 do
    if _G._registeredFrames[i]._events and _G._registeredFrames[i]._events["GUILD_EVENT_LOG_UPDATE"] then
        evFrame = _G._registeredFrames[i]
        break
    end
end
OldKraken.GuildRosterHistory:RequestLog()
evFrame._scripts.OnEvent(evFrame, "GUILD_EVENT_LOG_UPDATE")
OldKraken.GuildRosterHistory:RenderUI()
scroll._scripts.OnMouseWheel(scroll, -1)
assert(fauxOffset == 3, "I5: wheel down must advance offset to 3")
assert(sbVal == 3 * 40, "I5: ScrollBar:SetValue must sync to 3 * ROW_HEIGHT")
scroll._scripts.OnMouseWheel(scroll, 1)
assert(fauxOffset == 0 and sbVal == 0, "I5: wheel up must clamp to 0 and sync ScrollBar")
sb:SetValue(5 * 40)
assert(fauxOffset == 5, "I5: ScrollBar drag must update fauxOffset to 5")
''')

# 14. Slash command /okr roster history dispatch via GuildRoster.lua
lua.execute('''
SlashCmdList = {}
OldKraken.UIHub = { RegisterPage = function() end }
OldKraken.UIStyle = {
    Colors = {},
    Window = function() end,
    Button = function() end,
    Dropdown = function() end,
    Panel = function() end,
    Input = function() end,
}
function _G.UIDropDownMenu_SetText() end
function _G.UIDropDownMenu_SetWidth() end
function _G.UIDropDownMenu_JustifyText() end
function _G.UIDropDownMenu_Initialize() end
function _G.GetNumGuildMembers() return 0 end
''')
with open("GuildRoster.lua", "r", encoding="utf-8") as f:
    lua.execute(f.read())
lua.execute('''
local showCalled = false
OldKraken.GuildRosterHistory = { Show = function() showCalled = true end }
SlashCmdList["OLDKRAKEN"]("roster history")
assert(showCalled == true, "/okr roster history must invoke OldKraken.GuildRosterHistory:Show()")
''')

print("GuildRosterHistory checks passed")
