from pathlib import Path
from lupa.lua51 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

lua.execute('''
local createdFrames = {}
OldKraken = {
    name = 'OldKraken',
    version = '0.5.15-alpha.1',
    _events = {},
}
function OldKraken:On(ev, fn)
    self._events[ev] = self._events[ev] or {}
    table.insert(self._events[ev], fn)
end
function OldKraken:Fire(ev, ...)
    for _, fn in ipairs(self._events[ev] or {}) do fn(...) end
end
function OldKraken:Print() end
function OldKraken:PrintError() end
function OldKraken.Translate(s) return s end

local currentPlayer = 'MainChar'
local currentGuild = 'OldKrakenGuild'
local currentRealm = 'Forever'
local currentTime = 1700000000
local inGuild = true

function CreateFrame()
    local f = { _scripts = {}, _events = {} }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:SetScript(name, fn) self._scripts[name] = fn end
    function f:Hide() end
    function f:Show() end
    createdFrames[#createdFrames + 1] = f
    return f
end
function _getCreatedFrames() return createdFrames end

function UnitName(u) if u == 'player' then return currentPlayer, nil end end
function UnitLevel(u) if u == 'player' then return 60 end end
function UnitClass(u) if u == 'player' then return 'Warrior', 'WARRIOR' end end
function GetGuildInfo(u) if u == 'player' and inGuild then return currentGuild end end
function IsInGuild() return inGuild end
function GetRealmName() return '' end
function GetNormalizedRealmName() return '' end
function GetCVar() return '' end
function GetServerTime() return currentTime end
function GetTime() return currentTime end
function time() return currentTime end
function date(fmt, ts) return os.date(fmt, ts) end
C_Timer = { After = function(_, fn) fn() end }
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function() return true end,
}

function _setScope(guild, realm, isIn)
    currentGuild = guild
    currentRealm = realm
    if isIn ~= nil then inGuild = isIn end
end
function _setTime(ts) currentTime = ts end
''')

lua.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua.execute('''
function OldKraken.Database:GetRealmScope()
    return _G._realmOverride or 'Forever'
end
''')
lua.execute((root / 'Communication.lua').read_text(encoding='utf-8'))
lua.execute((root / 'GuildRosterAlts.lua').read_text(encoding='utf-8'))
lua.execute((root / 'GuildRosterObservations.lua').read_text(encoding='utf-8'))

lua.execute('''
-- 1. Migration v6 -> v7 preserves existing altLinks and history
OldKrakenDB = {
    schemaVersion = 6,
    roster = {
        history = { ['Forever\\001OldKrakenGuild'] = { entries = { { eventType = 'join', p1 = 'LegacyUser' } } } },
        altLinks = {
            ['Forever\\001OldKrakenGuild'] = {
                own = { epoch = 1, seq = 1, mainExplicit = true, main = 'MainChar', chars = { MainChar = true, AltChar = true } },
                groups = {},
                owners = {},
            },
        },
    },
}
local db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7)
assert(type(db.roster.observations) == 'table')
assert(db.roster.history['Forever\\001OldKrakenGuild'].entries[1].p1 == 'LegacyUser')
assert(db.roster.altLinks['Forever\\001OldKrakenGuild'].own.main == 'MainChar')

local Obs = OldKraken.GuildRosterObservations
assert(Obs ~= nil)

-- 2. Reject incomplete / partial snapshots before any write
local ok, reason = Obs:RecordSnapshot({ isComplete = false, expectedTotal = 1, members = { { name = 'MainChar', isOnline = true } } })
assert(ok == false and reason == 'incomplete_snapshot')
assert(Obs:GetMetadata() == nil)

ok, reason = Obs:RecordSnapshot({ isComplete = true, expectedTotal = 3, members = { { name = 'MainChar', isOnline = true } } })
assert(ok == false and reason == 'incomplete_snapshot')
assert(Obs:GetMetadata() == nil)

ok, reason = Obs:RecordSnapshot({ isComplete = true, members = {} })
assert(ok == false and reason == 'empty_or_invalid_snapshot')

ok, reason = Obs:RecordSnapshot({ isComplete = true, expectedTotal = 2, members = { { name = 'MainChar' }, { name = '' } } })
assert(ok == false and reason == 'incomplete_snapshot')
assert(Obs:GetPresence('MainChar') == nil)

-- Duplicate character names must never be accepted as a complete roster.
ok, reason = Obs:RecordSnapshot({
    isComplete = true,
    expectedTotal = 2,
    members = {
        { name = 'DuplicateChar', isOnline = true },
        { name = 'DuplicateChar-Forever', isOnline = false },
    },
})
assert(ok == false and reason == 'duplicate_member')
assert(Obs:GetPresence('DuplicateChar') == nil)
assert(Obs:GetMetadata() == nil)

-- 3. Record complete snapshot on Day 1 (2023-11-14 UTC, ts = 1700000000)
_setTime(1700000000)
local snap1 = {
    isComplete = true,
    expectedTotal = 3,
    members = {
        { name = 'MainChar-Forever', isOnline = true, classFile = 'WARRIOR', level = 60, rankIndex = 0, zone = 'Orgrimmar' },
        { name = 'AltChar', isOnline = false, classFile = 'MAGE', level = 35, rankIndex = 3, zone = 'Undercity' },
        { name = 'SoloMember', isOnline = true, classFile = 'PRIEST', level = 0, rankIndex = 4, zone = '' },
    },
}
local res
ok, res = Obs:RecordSnapshot(snap1)
assert(ok == true and res.dailyCreated == true and res.memberCount == 3)
local day1 = res.dayKey
assert(day1 == os.date('!%Y-%m-%d', 1700000000))

local meta = Obs:GetMetadata()
assert(meta.schemaVersion == 1 and meta.startedAt == 1700000000)

-- Check local presence timestamps
local pMain = Obs:GetPresence('MainChar')
assert(pMain and pMain.firstSeenAt == 1700000000 and pMain.lastSeenAt == 1700000000)
local pAlt = Obs:GetPresence('AltChar')
assert(pAlt and pAlt.firstSeenAt == 1700000000 and pAlt.lastSeenAt == 1700000000)

-- Check daily aggregate fields & namelessness
local agg1 = Obs:GetDailyAggregate(day1)
assert(agg1 ~= nil)
assert(agg1.total == 3 and agg1.online == 2)
assert(agg1.classes.WARRIOR == 1 and agg1.classes.MAGE == 1 and agg1.classes.PRIEST == 1)
assert(agg1.races == nil) -- race was not present; must not fabricate
assert(agg1.levels[60] == 1 and agg1.levels[35] == 1 and agg1.levels[0] == nil) -- level 0 is unknown, not counted
assert(agg1.ranks[0] == 1 and agg1.ranks[3] == 1 and agg1.ranks[4] == 1)
assert(agg1.onlineZones.Orgrimmar == 1 and agg1.onlineZones.Undercity == nil) -- offline member zone excluded
assert(agg1.mainAlt.linkedMembers == 2 and agg1.mainAlt.mains == 1 and agg1.mainAlt.alts == 1 and agg1.mainAlt.unlinked == 1 and agg1.mainAlt.linkedGroups == 1)

-- Verify no character names appear anywhere inside the daily aggregate
local function assertNoNames(tbl, forbidden)
    for k, v in pairs(tbl) do
        if type(k) == 'string' then
            for _, name in ipairs(forbidden) do
                assert(not string.find(k, name, 1, true), 'found name in key: ' .. k)
            end
        end
        if type(v) == 'string' then
            for _, name in ipairs(forbidden) do
                assert(not string.find(v, name, 1, true), 'found name in value: ' .. v)
            end
        elseif type(v) == 'table' then
            assertNoNames(v, forbidden)
        end
    end
end
assertNoNames(agg1, { 'MainChar', 'AltChar', 'SoloMember' })

-- 4. Same-day refresh updates lastSeenAt, preserves firstSeenAt, does NOT overwrite daily aggregate,
--    and does NOT delete presence of a member absent from the later snapshot
_setTime(1700003600) -- still same UTC day
local snap2 = {
    isComplete = true,
    expectedTotal = 2,
    members = {
        { name = 'MainChar', isOnline = false, classFile = 'WARRIOR', level = 60, rankIndex = 0 },
        { name = 'NewMember', isOnline = true, classFile = 'ROGUE', race = 'Undead', level = 12, rankIndex = 5, zone = 'Tirisfal Glades' },
    },
}
ok, res = Obs:RecordSnapshot(snap2)
assert(ok == true and res.dailyCreated == false and res.dayKey == day1)

pMain = Obs:GetPresence('MainChar')
assert(pMain.firstSeenAt == 1700000000 and pMain.lastSeenAt == 1700003600)
pAlt = Obs:GetPresence('AltChar')
assert(pAlt and pAlt.firstSeenAt == 1700000000 and pAlt.lastSeenAt == 1700000000) -- preserved even though absent in snap2
local pNew = Obs:GetPresence('NewMember')
assert(pNew and pNew.firstSeenAt == 1700003600 and pNew.lastSeenAt == 1700003600)

-- Daily aggregate for day1 must remain unchanged (still total == 3, no ROGUE)
agg1 = Obs:GetDailyAggregate(day1)
assert(agg1.total == 3 and agg1.online == 2 and agg1.classes.ROGUE == nil)

-- 5. Next UTC day creates a new daily aggregate
_setTime(1700000000 + 86400)
ok, res = Obs:RecordSnapshot(snap2)
assert(ok == true and res.dailyCreated == true and res.dayKey ~= day1)
local agg2 = Obs:GetDailyAggregate(res.dayKey)
assert(agg2.total == 2 and agg2.online == 1 and agg2.races.Undead == 1 and agg2.onlineZones['Tirisfal Glades'] == 1)

-- 6. Scope isolation (different guild has separate bucket)
_setScope('OtherGuild', 'Forever', true)
assert(Obs:GetMetadata() == nil)
assert(Obs:GetPresence('MainChar') == nil)
_setScope('OldKrakenGuild', 'Forever', true)
assert(Obs:GetPresence('MainChar') ~= nil)

-- 7. Bounded retention (presence count cap + age pruning, daily count cap)
local limits = Obs:GetLimits()
assert(limits.maxPresenceEntries == 1500 and limits.maxDailyEntries == 365)

local bucket = Obs:GetBucket(false)
-- Inject 1505 presence entries with deterministic timestamps
for i = 1, 1505 do
    bucket.presence['SyntheticChar' .. i] = { firstSeenAt = 1700000000 + i, lastSeenAt = 1700000000 + i }
end
-- Inject 1 stale entry > 365 days old
bucket.presence['VeryOldChar'] = { firstSeenAt = 1600000000, lastSeenAt = 1600000000 }
-- Inject 370 daily entries
for i = 1, 370 do
    local d = os.date('!%Y-%m-%d', 1650000000 + i * 86400)
    bucket.daily[d] = { date = d, recordedAt = 1650000000 + i * 86400, total = 1, online = 0 }
end
local prunedP, prunedD = Obs:Prune(1700000000 + 86400)
assert(prunedP > 0 and prunedD > 0)
assert(bucket.presence['VeryOldChar'] == nil)

local pCount = 0
for _ in pairs(bucket.presence) do pCount = pCount + 1 end
assert(pCount <= limits.maxPresenceEntries)

local dCount = 0
for _ in pairs(bucket.daily) do dCount = dCount + 1 end
assert(dCount <= limits.maxDailyEntries)

-- 8. Malformed SavedVariables protection without touching history/altLinks
bucket.presence['CorruptStr'] = 'bad'
bucket.presence[123] = { firstSeenAt = 1, lastSeenAt = 1 }
bucket.daily['CorruptDay'] = 'bad'
bucket.startedAt = 'bad'
ok, res = Obs:RecordSnapshot({ isComplete = true, expectedTotal = 1, members = { { name = 'MainChar', isOnline = true } } })
assert(ok == true)
assert(type(bucket.startedAt) == 'number' and bucket.startedAt > 0)
assert(bucket.presence['CorruptStr'] == nil and bucket.presence[123] == nil)
assert(bucket.daily['CorruptDay'] == nil)
assert(db.roster.history['Forever\\001OldKrakenGuild'].entries[1].p1 == 'LegacyUser')
assert(db.roster.altLinks['Forever\\001OldKrakenGuild'].own.main == 'MainChar')


-- 9. Login collector requests once, waits for two identical complete reads,
--    records only the stable snapshot, and stops scanning afterwards.
_setScope('CollectorGuild', 'Forever', true)
local mockRows = {
    { 'CollectorMain', 'Guild Master', 0, 60, 'Warrior', 'Stormwind', nil, nil, true, nil, 'WARRIOR' },
    { 'CollectorAlt', 'Member', 3, 35, 'Mage', 'Ironforge', nil, nil, false, nil, 'MAGE' },
}
local rosterReadCount = 0
local rosterRequestCount = 0
local mockTotal = 2
function GetNumGuildMembers() return mockTotal end
function GetGuildRosterInfo(index)
    rosterReadCount = rosterReadCount + 1
    local row = mockRows[index]
    if not row then return nil end
    return unpack(row)
end
C_GuildInfo = {
    GuildRoster = function() rosterRequestCount = rosterRequestCount + 1 end,
}
local collectorFrame
for _, frame in ipairs(_getCreatedFrames()) do
    if frame._events.GUILD_ROSTER_UPDATE and frame._events.PLAYER_LOGIN then
        collectorFrame = frame
    end
end
assert(collectorFrame ~= nil)
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_LOGIN')
assert(rosterRequestCount == 1)
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_LOGIN')
assert(rosterRequestCount == 1) -- no second request while already pending
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
assert(Obs:GetPresence('CollectorMain') == nil) -- one sample is not enough
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
assert(Obs:GetPresence('CollectorMain') ~= nil)
assert(Obs:GetPresence('CollectorAlt') ~= nil)
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == 1) -- same guild must not start a second collection
local readsAfterCapture = rosterReadCount
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', true)
assert(rosterReadCount == readsAfterCapture) -- idle events are ignored after completion

-- 10. Incomplete login streams get at most one retry and a hard sample bound.
_setScope('RetryCollectorGuild', 'Forever', true)
mockTotal = 2
mockRows = { { 'OnlyOne', 'Member', 3, 60, 'Warrior', 'Stormwind', nil, nil, true, nil, 'WARRIOR' } }
local beforeRetryRequests = rosterRequestCount
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == beforeRetryRequests + 1)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', true)
assert(rosterRequestCount == beforeRetryRequests + 2) -- one bounded retry
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', true)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', true)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', true)
assert(rosterRequestCount == beforeRetryRequests + 2)
assert(Obs:GetMetadata() == nil) -- partial roster never persisted


-- 11. PLAYER_LOGIN may precede guild-name resolution; keep the single request
--     pending and adopt the scope when PLAYER_GUILD_UPDATE resolves it.
_setScope(nil, 'Forever', true)
local beforeLateScopeRequests = rosterRequestCount
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_LOGIN')
assert(rosterRequestCount == beforeLateScopeRequests + 1)
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == beforeLateScopeRequests + 1)
_setScope('LateScopeGuild', 'Forever', true)
mockTotal = 2
mockRows = {
    { 'LateMain', 'Guild Master', 0, 60, 'Warrior', 'Stormwind', nil, nil, true, nil, 'WARRIOR' },
    { 'LateAlt', 'Member', 3, 35, 'Mage', 'Ironforge', nil, nil, false, nil, 'MAGE' },
}
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == beforeLateScopeRequests + 1)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
assert(Obs:GetPresence('LateMain') ~= nil)
assert(Obs:GetPresence('LateAlt') ~= nil)


-- 12. A mid-session guild update can also precede guild-name resolution.
_setScope(nil, 'Forever', true)
local beforeGuildUpdateLateRequests = rosterRequestCount
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == beforeGuildUpdateLateRequests + 1)
_setScope('GuildUpdateLateScope', 'Forever', true)
mockRows = {
    { 'UpdateLateMain', 'Guild Master', 0, 60, 'Warrior', 'Stormwind', nil, nil, true, nil, 'WARRIOR' },
    { 'UpdateLateAlt', 'Member', 3, 35, 'Mage', 'Ironforge', nil, nil, false, nil, 'MAGE' },
}
collectorFrame._scripts.OnEvent(collectorFrame, 'PLAYER_GUILD_UPDATE', 'player')
assert(rosterRequestCount == beforeGuildUpdateLateRequests + 1)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
collectorFrame._scripts.OnEvent(collectorFrame, 'GUILD_ROSTER_UPDATE', false)
assert(Obs:GetPresence('UpdateLateMain') ~= nil)
assert(Obs:GetPresence('UpdateLateAlt') ~= nil)

''')

print('GuildRosterObservations checks passed')
