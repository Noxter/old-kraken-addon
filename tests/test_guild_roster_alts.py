from pathlib import Path
from lupa.lua51 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

lua.execute('''
OldKraken = {
    name = 'OldKraken',
    version = '0.5.11-alpha.1',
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

local currentPlayer = 'AltLow'
local currentSurname = nil
local currentLevel = 25
local currentClass = 'MAGE'
local currentGuild = 'OldKrakenGuild'
local currentTime = 1000
local sentMessages = {}

function CreateFrame()
    local f = { _scripts = {}, _events = {} }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:SetScript(name, fn) self._scripts[name] = fn end
    function f:SetPoint() end
    function f:SetSize() end
    function f:Hide() end
    function f:Show() end
    return f
end

function UnitName(u) if u == 'player' then return currentPlayer, currentSurname end end
function UnitLevel(u) if u == 'player' then return currentLevel end end
function UnitClass(u) if u == 'player' then return 'Mage', currentClass end end
function GetGuildInfo(u) if u == 'player' then return currentGuild end end
function IsInGuild() return currentGuild ~= nil and currentGuild ~= '' end
function GetNumGuildMembers() return 2 end
function GetGuildRosterInfo(i)
    if i == 1 then return 'AltLow-Forever', nil, nil, 25, nil, nil, nil, nil, true, nil, 'MAGE' end
    if i == 2 then return 'Inquirer-Forever', nil, nil, 60, nil, nil, nil, nil, true, nil, 'WARRIOR' end
end
function GetRealmName() return '' end
function GetNormalizedRealmName() return '' end
function GetCVar() return '' end
function GetTime() return currentTime end
function GetServerTime() return 1700000000 + currentTime end
function time() return 1700000000 + currentTime end
C_Timer = { After = function(_, fn) fn() end }
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function(prefix, msg, channel, target)
        table.insert(sentMessages, { prefix = prefix, msg = msg, channel = channel, target = target })
        return true
    end,
}

function _setPlayer(name, lvl, cls, surname)
    currentPlayer = name
    currentSurname = surname
    currentLevel = lvl
    currentClass = cls
end
function _advanceTime(sec) currentTime = currentTime + sec end
function _sentMessages() return sentMessages end
function _clearSentMessages() sentMessages = {} end
''')

lua.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua.execute('''
function OldKraken.Database:GetRealmScope()
    return _G._realmScopeOverride ~= nil and _G._realmScopeOverride or 'Forever'
end
''')
lua.execute((root / 'Communication.lua').read_text(encoding='utf-8'))
lua.execute((root / 'GuildRosterAlts.lua').read_text(encoding='utf-8'))

lua.execute('''
OldKrakenDB = {}
OldKraken.Database.Initialize()
local comm = OldKraken.Communication
local alts = OldKraken.GuildRosterAlts
assert(type(alts) == 'table', 'GuildRosterAlts module missing')

comm.ready = true
comm.presenceGuild = 'OldKrakenGuild'
comm:RecordRosterPresence('Inquirer-Forever', '0.5.11-alpha.1')
comm:RecordRosterPresence('TargetMain-Forever', '0.5.11-alpha.1')
comm:RecordRosterPresence('KnownAlt-Forever', '0.5.11-alpha.1')
comm:RecordRosterPresence('BadGuy-Forever', '0.5.11-alpha.1')
comm:RecordRosterPresence('OldPeer-Forever', '0.5.7')

-- 1. Auto-collection and auto-main (highest level)
assert(alts:Connect())
local chars, mainName, isExplicit = alts:GetOwnCharacters()
assert(#chars == 1 and mainName == 'AltLow' and isExplicit == false)

_setPlayer('MainHigh', 60, 'WARRIOR')
_advanceTime(20)
alts:RecordLocalCharacter()
chars, mainName, isExplicit = alts:GetOwnCharacters()
assert(#chars == 2 and mainName == 'MainHigh' and isExplicit == false, 'higher-level char must become auto-main')

-- 2. Explicit SetMain locks main even if another char is higher level
assert(alts:SetMain('AltLow'))
chars, mainName, isExplicit = alts:GetOwnCharacters()
assert(mainName == 'AltLow' and isExplicit == true)
_setPlayer('EvenHigher', 60, 'PRIEST')
alts:RecordLocalCharacter()
_, mainName, isExplicit = alts:GetOwnCharacters()
assert(mainName == 'AltLow' and isExplicit == true, 'explicit main must not be overridden by auto-pick')

-- Helper to deliver real GF2 wire frames through Communication:OnAddonMessage
local seqId = 100
local function encodeHex(s)
    return (s:gsub('.', function(c) return string.format('%02X', string.byte(c)) end))
end
local function deliverViaComm(kind, payload, sender, channel)
    seqId = seqId + 1
    local wire = string.format('GF2^%s^1700000000-1-%d^1^1^%s', kind, seqId, encodeHex(payload))
    comm:OnAddonMessage('OLDKRKN', wire, channel or 'GUILD', sender)
end

-- 3. Anti-spoofing through real Communication -> GRALT contract
deliverViaComm('GRALT', 'TargetMain^1000^1^TargetMain,BadGuy', 'BadGuy-Forever', 'GUILD')
assert(alts:GetMemberGroup('TargetMain') == nil, 'non-main stranger must not create group')

-- 4. Authoritative main via WHISPER GRALT; verified alt updates seq; stale seq ignored
deliverViaComm('GRALT', 'TargetMain^1000^1^TargetMain,KnownAlt', 'TargetMain-Forever', 'WHISPER')
local g = alts:GetMemberGroup('KnownAlt')
assert(g and g.main == 'TargetMain' and #g.members == 2, 'authoritative main via WHISPER GRALT must create group')

deliverViaComm('GRALT', 'TargetMain^1000^1^TargetMain', 'TargetMain-Forever', 'GUILD')
g = alts:GetMemberGroup('TargetMain')
assert(#g.members == 2, 'stale seq must be ignored')

deliverViaComm('GRALT', 'TargetMain^1000^2^TargetMain,KnownAlt,NewAlt', 'KnownAlt-Forever', 'GUILD')
g = alts:GetMemberGroup('NewAlt')
assert(g and g.main == 'TargetMain' and #g.members == 3, 'verified alt must be allowed to update seq')

-- 5. Ownership transfer A -> B (epoch 1005): stale A with higher seq (999) at old epoch (1000) MUST NOT restore A
deliverViaComm('GRALT', 'KnownAlt^1005^1^KnownAlt,TargetMain,NewAlt', 'KnownAlt-Forever', 'GUILD')
g = alts:GetMemberGroup('TargetMain')
assert(g and g.main == 'KnownAlt', 'reassigned main must replace old group')

deliverViaComm('GRALT', 'TargetMain^1000^999^TargetMain,KnownAlt', 'TargetMain-Forever', 'GUILD')
g = alts:GetMemberGroup('TargetMain')
assert(g and g.main == 'KnownAlt', 'old owner with higher local seq at older epoch must NOT restore old group')

-- Legitimate transfer back B -> A at higher epoch (1006) MUST succeed
deliverViaComm('GRALT', 'TargetMain^1006^1^TargetMain,KnownAlt,NewAlt', 'TargetMain-Forever', 'GUILD')
g = alts:GetMemberGroup('KnownAlt')
assert(g and g.main == 'TargetMain', 'new owner can legitimately transfer ownership back at higher epoch')

-- Simultaneous main change tie-breaker (same epoch 1010, seq 1): deterministic in BOTH arrival orders
deliverViaComm('GRALT', 'ZetaMain^1010^1^ZetaMain,AlphaMain', 'ZetaMain-Forever', 'GUILD')
deliverViaComm('GRALT', 'AlphaMain^1010^1^AlphaMain,ZetaMain', 'AlphaMain-Forever', 'GUILD')
g = alts:GetMemberGroup('AlphaMain')
assert(g and g.main == 'ZetaMain', 'order 1 (Zeta->Alpha) must converge to ZetaMain')

-- Reverse arrival order in a clean bucket (Alpha->Zeta)
local bkt = OldKraken.DB.roster.altLinks['Forever\001OldKrakenGuild']
bkt.groups['ZetaMain'], bkt.owners['ZetaMain'], bkt.owners['AlphaMain'] = nil, nil, nil
deliverViaComm('GRALT', 'AlphaMain^1010^1^AlphaMain,ZetaMain', 'AlphaMain-Forever', 'GUILD')
deliverViaComm('GRALT', 'ZetaMain^1010^1^ZetaMain,AlphaMain', 'ZetaMain-Forever', 'GUILD')
g = alts:GetMemberGroup('AlphaMain')
assert(g and g.main == 'ZetaMain', 'order 2 (Alpha->Zeta) must also converge to ZetaMain')

-- Future epoch skew (> 86400s ahead) must be rejected
deliverViaComm('GRALT', string.format('FutureMain^%d^1^FutureMain,FutureAlt', GetServerTime() + 900000), 'FutureMain-Forever', 'GUILD')
assert(alts:GetMemberGroup('FutureMain') == nil, 'unreasonably high future epoch must be rejected')

-- Explicit local main must NOT be overwritten AND its local group/owners must stay intact
assert(alts:SetMain('AltLow'))
deliverViaComm('GRALT', string.format('MainHigh^%d^1^MainHigh,AltLow', GetServerTime() + 50), 'MainHigh-Forever', 'GUILD')
local _, curMain, curExplicit = alts:GetOwnCharacters()
assert(curMain == 'AltLow' and curExplicit == true, 'remote GRALT must not overwrite explicit local main')
assert(bkt.groups['AltLow'] ~= nil and bkt.owners['AltLow'].main == 'AltLow' and bkt.owners['MainHigh'].main == 'AltLow',
    'explicit local group and owners must remain intact after rejected remote GRALT')

-- Newer remote group overrides stale local cache when mainExplicit == false; RecordLocalCharacter() must NOT restore stale state
assert(alts:SetMain('MainHigh'))
bkt.own.mainExplicit = false
local remoteEpoch = GetServerTime() + 200
deliverViaComm('GRALT', string.format('RemoteOverride^%d^1^RemoteOverride,MainHigh', remoteEpoch), 'RemoteOverride-Forever', 'GUILD')
assert(bkt.groups['RemoteOverride'] ~= nil and bkt.owners['MainHigh'].main == 'RemoteOverride')
-- Force stale local own.epoch < remoteEpoch and simulate RecordLocalCharacter() when local group is missing
bkt.own.epoch = remoteEpoch - 100
bkt.own.seq = 1
bkt.groups['MainHigh'] = nil
alts:RecordLocalCharacter()
assert(bkt.groups['RemoteOverride'] ~= nil and bkt.owners['MainHigh'].main == 'RemoteOverride',
    'RecordLocalCharacter must NOT overwrite newer remote ownership with stale local state')

-- Boundary future epoch (now + 86400) on independent receiver (clock 60s behind)
local boundaryEpoch = (GetServerTime() - 60) + 86400
_G._boundaryEpoch = boundaryEpoch
deliverViaComm('GRALT', string.format('BoundaryMain^%d^1^BoundaryMain,MainHigh', boundaryEpoch), 'BoundaryMain-Forever', 'GUILD')
assert(bkt.groups['BoundaryMain'] ~= nil)
_clearSentMessages()
comm.queue = {}
assert(alts:SetMain('MainHigh'))
assert(bkt.own.epoch == boundaryEpoch and bkt.own.seq == 2,
    'SetMain after boundary epoch must preserve epoch and increment seq')
_advanceTime(1)
comm:Pump()
local bsent = _sentMessages()
assert(#bsent == 1 and bsent[1].channel == 'GUILD')
_G._boundaryBroadcastWire = bsent[1].msg

-- Level change of existing char without changing Main must still update local members order at equal (epoch, seq)
assert(alts:SetMain('MainHigh'))
_setPlayer('MidAlt', 40, 'PRIEST')
alts:RecordLocalCharacter()
local preEpoch, preSeq = bkt.own.epoch, bkt.own.seq
_setPlayer('AltLow', 55, 'MAGE')
alts:RecordLocalCharacter()
assert(bkt.own.epoch == preEpoch and bkt.own.seq == preSeq, 'level-up without main change keeps epoch/seq')
assert(bkt.groups['MainHigh'].members[3] == 'AltLow' and bkt.groups['MainHigh'].members[4] == 'MidAlt',
    'local sync must update members order at equal (epoch, seq)')

-- Saved own.epoch > now + MAX_FUTURE_EPOCH_SKEW must fail closed without partial state or broadcast
local savedEpoch, savedSeq, savedExplicit = bkt.own.epoch, bkt.own.seq, bkt.own.mainExplicit
bkt.own.epoch = GetServerTime() + 90000
_clearSentMessages()
comm.queue = {}
assert(alts:SetMain('AltLow') == false, 'SetMain must fail closed when stored epoch exceeds MAX_FUTURE_EPOCH_SKEW')
assert(bkt.own.main == 'MainHigh' and bkt.own.mainExplicit == savedExplicit and bkt.groups['MainHigh'] ~= nil)
assert(#comm.queue == 0 and #_sentMessages() == 0, 'failed SetMain must not enqueue or send any message')

-- maxSeq == 999999999999 at >= now + MAX_LOCAL_EPOCH_SKEW must fail closed without overflow
bkt.own.epoch = boundaryEpoch
bkt.own.seq = 999999999999
bkt.owners['MainHigh'].seq = 999999999999
assert(alts:SetMain('AltLow') == false, 'SetMain must fail closed when seq would exceed 999999999999')
assert(bkt.own.main == 'MainHigh' and bkt.groups['MainHigh'] ~= nil)
assert(#comm.queue == 0 and #_sentMessages() == 0)
bkt.owners['MainHigh'].seq = savedSeq

bkt.own.epoch, bkt.own.seq, bkt.own.mainExplicit = savedEpoch, savedSeq, savedExplicit

-- Local SetMain('MainHigh') cleans up conflicting remote group containing MainHigh
bkt.own.mainExplicit = false
deliverViaComm('GRALT', string.format('RemoteC^%d^5^RemoteC,MainHigh,RemoteD', GetServerTime() + 86400), 'RemoteC-Forever', 'GUILD')
assert(bkt.groups['RemoteC'] ~= nil and bkt.owners['RemoteD'] ~= nil)
assert(alts:SetMain('MainHigh'))
assert(bkt.groups['RemoteC'] == nil and bkt.owners['RemoteC'] == nil and bkt.owners['RemoteD'] == nil,
    'local SetMain must remove conflicting remote group and its owners')
assert(alts:SetMain('AltLow'))

-- 6. MAX_GROUPS (500) eviction preserves active groups and cleans evicted owners
for i = 1, 505 do
    local m = 'GroupM' .. tostring(i)
    local a = 'GroupA' .. tostring(i)
    _advanceTime(1)
    deliverViaComm('GRALT', string.format('%s^2000^1^%s,%s', m, m, a), m .. '-Forever', 'GUILD')
end
local bucket = OldKraken.DB.roster.altLinks['Forever\001OldKrakenGuild']
local gc = 0
for _ in pairs(bucket.groups) do gc = gc + 1 end
assert(gc <= 500, 'groups cache must stay bounded at MAX_GROUPS=500')
assert(bucket.groups['GroupM1'] == nil and bucket.owners['GroupM1'] == nil, 'evicted group owners must be cleaned')
assert(bucket.groups['GroupM505'] ~= nil, 'newest group must remain active')

-- 7. Strict CSV & MAX_ALTS (>20) rejection
local over20 = { 'StrictMain' }
for i = 1, 20 do over20[#over20 + 1] = 'Alt' .. tostring(i) end
deliverViaComm('GRALT', 'StrictMain^3000^1^' .. table.concat(over20, ','), 'StrictMain-Forever', 'GUILD')
assert(alts:GetMemberGroup('StrictMain') == nil, '21-member payload must be rejected, not silently truncated')

deliverViaComm('GRALT', 'StrictMain^3000^1^StrictMain,AltOne,', 'StrictMain-Forever', 'GUILD')
assert(alts:GetMemberGroup('StrictMain') == nil, 'trailing comma CSV must be rejected')
deliverViaComm('GRALT', 'StrictMain^3000^1^StrictMain,,AltOne', 'StrictMain-Forever', 'GUILD')
assert(alts:GetMemberGroup('StrictMain') == nil, 'empty element CSV must be rejected')
deliverViaComm('GRALT', 'StrictMain^3000^1^StrictMain,AltOne,AltOne', 'StrictMain-Forever', 'GUILD')
assert(alts:GetMemberGroup('StrictMain') == nil, 'duplicate member CSV must be rejected')

-- 8. Roster filtering removes characters who left guild
local rosterLookup = { GroupM505 = { name = 'GroupM505' }, GroupA505 = { name = 'GroupA505' } }
g = alts:GetMemberGroup('GroupM505', rosterLookup)
assert(g and #g.members == 2)
assert(alts:GetMemberGroup('GroupM505', { GroupM505 = { name = 'GroupM505' } }) == nil)

-- 9. Directed GRALT reply: WHISPER only, NEVER GUILD fallback for unknown/incompatible version
_setPlayer('AltLow', 25, 'MAGE')
_clearSentMessages()
comm.queue = {}
_advanceTime(10)

-- Compatible peer -> WHISPER
deliverViaComm('GRALTQ', '', 'Inquirer-Forever', 'GUILD')
-- Second distinct peer within 5s -> ALSO gets WHISPER (per-sender cooldown!)
deliverViaComm('GRALTQ', '', 'TargetMain-Forever', 'GUILD')
-- Repeat from Inquirer within 5s -> throttled
deliverViaComm('GRALTQ', '', 'Inquirer-Forever', 'GUILD')
-- Unknown version peer -> NO send (no GUILD fallback)
deliverViaComm('GRALTQ', '', 'UnknownPeer-Forever', 'GUILD')
-- Incompatible version peer (0.5.7) -> NO send (no GUILD fallback)
deliverViaComm('GRALTQ', '', 'OldPeer-Forever', 'GUILD')

_advanceTime(1)
comm:Pump()
_advanceTime(1)
comm:Pump()
local sent = _sentMessages()
assert(#sent == 2, 'expected exactly 2 WHISPER replies for 2 distinct compatible peers, got ' .. tostring(#sent))
assert(sent[1].channel == 'WHISPER' and sent[1].target == 'Inquirer-Forever')
assert(sent[2].channel == 'WHISPER' and sent[2].target == 'TargetMain-Forever')

-- Other unicast protocol (WRGET) still keeps its GUILD fallback when target version is unknown
_clearSentMessages()
assert(comm:SendProtocol('WRGET', 'test', 'UnknownPeer-Forever'))
_advanceTime(1)
comm:Pump()
sent = _sentMessages()
assert(#sent == 1 and sent[1].channel == 'GUILD', 'WRGET fallback behavior must remain untouched')

-- Per-sender query cache bound (MAX_QUERY_CACHE=128) & TTL (60s) verified via observable replies
_advanceTime(65)
comm.queue = {}
_clearSentMessages()
for i = 1, 130 do
    local p = 'PeerQ' .. tostring(i) .. '-Forever'
    comm:RecordRosterPresence(p, '0.5.11-alpha.1')
    _advanceTime(0.01)
    comm.queue = {}
    deliverViaComm('GRALTQ', '', p, 'GUILD')
end
comm.queue = {}
_clearSentMessages()
-- PeerQ1 was evicted when cache hit 128, so re-querying PeerQ1 within 5s gets a reply
deliverViaComm('GRALTQ', '', 'PeerQ1-Forever', 'GUILD')
-- PeerQ130 is still in cache (<5s), so re-querying PeerQ130 is throttled
deliverViaComm('GRALTQ', '', 'PeerQ130-Forever', 'GUILD')
_advanceTime(1)
comm:Pump()
local qsent = _sentMessages()
assert(#qsent == 1 and qsent[1].target == 'PeerQ1-Forever', 'oldest entry must be evicted at MAX_QUERY_CACHE=128 while recent entry stays throttled')

-- After TTL (60s) expires, PeerQ130 gets a reply again
_advanceTime(61)
comm.queue = {}
_clearSentMessages()
deliverViaComm('GRALTQ', '', 'PeerQ130-Forever', 'GUILD')
_advanceTime(1)
comm:Pump()
qsent = _sentMessages()
assert(#qsent == 1 and qsent[1].target == 'PeerQ130-Forever', 'expired TTL entry must allow reply again')
comm.queue = {}
_clearSentMessages()

-- 10. Backpressure: force bypasses cooldown, NEVER bypasses queue backpressure (#queue > 8)
comm.queue = {}
for i = 1, 9 do comm.queue[i] = { message = 'dummy' } end
assert(alts:BroadcastOwnAlts(true) == false, 'force=true must NOT bypass queue backpressure')
assert(#comm.queue == 9, 'backed-up queue must not grow on forced BroadcastOwnAlts')
comm.queue = {}

-- 11. Undefined realm scope must NOT fall back to Forever
_G._realmScopeOverride = false
function OldKraken.Database:GetRealmScope() return nil end
_setPlayer('NoScopeChar', 10, 'ROGUE')
assert(alts:RecordLocalCharacter() == false, 'undefined realm scope must not record into Forever')
assert(OldKraken.DB.roster.altLinks['Forever\001OldKrakenGuild'].own.chars['NoScopeChar'] == nil)
''')

# 12. Independent receiver LuaRuntime with clock 60s behind accepts boundary broadcast from Client 1
wire_msg = lua.globals()._boundaryBroadcastWire
assert isinstance(wire_msg, str) and wire_msg.startswith('GF2^GRALT^')

lua2 = LuaRuntime(unpack_returned_tuples=True)
lua2.execute('''
OldKraken = { name = 'OldKraken', version = '0.5.11-alpha.1', _events = {} }
function OldKraken:On() end
function OldKraken:Fire() end
function OldKraken:Print() end
function OldKraken:PrintError() end
function OldKraken.Translate(s) return s end
function CreateFrame()
    return { RegisterEvent = function() end, SetScript = function() end, SetPoint = function() end, SetSize = function() end, Hide = function() end, Show = function() end }
end
function UnitName(u) if u == 'player' then return 'PeerObserver', 'Forever' end end
function UnitLevel() return 60 end
function UnitClass() return 'Warrior', 'WARRIOR' end
function GetGuildInfo() return 'OldKrakenGuild' end
function IsInGuild() return true end
function GetNumGuildMembers() return 1 end
function GetGuildRosterInfo() return 'PeerObserver-Forever', nil, nil, 60, nil, nil, nil, nil, true, nil, 'WARRIOR' end
function GetRealmName() return '' end
function GetNormalizedRealmName() return '' end
function GetCVar() return '' end
local peerTime = 1020 - 60 -- 60s behind Client 1 at that moment
function GetTime() return peerTime end
function GetServerTime() return 1700000000 + peerTime end
function time() return 1700000000 + peerTime end
C_Timer = { After = function(_, fn) fn() end }
C_ChatInfo = { RegisterAddonMessagePrefix = function() return true end, SendAddonMessage = function() return true end }
''')
lua2.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua2.execute("function OldKraken.Database:GetRealmScope() return 'Forever' end")
lua2.execute((root / 'Communication.lua').read_text(encoding='utf-8'))
lua2.execute((root / 'GuildRosterAlts.lua').read_text(encoding='utf-8'))
lua2.globals()._wireFromClient1 = wire_msg
lua2.globals()._boundaryEpoch = lua.globals()._boundaryEpoch
lua2.execute('''
OldKrakenDB = {}
OldKraken.Database.Initialize()
local comm2 = OldKraken.Communication
local alts2 = OldKraken.GuildRosterAlts
comm2.ready = true
comm2.presenceGuild = 'OldKrakenGuild'
assert(alts2:Connect())
local b2 = OldKraken.DB.roster.altLinks['Forever\001OldKrakenGuild']
local hex = function(s) return (s:gsub('.', function(c) return string.format('%02X', string.byte(c)) end)) end
local setupWire = 'GF2^GRALT^1700000000-2-1^1^1^' .. hex(string.format('BoundaryMain^%d^1^BoundaryMain,MainHigh', _boundaryEpoch))
comm2:OnAddonMessage('OLDKRKN', setupWire, 'GUILD', 'BoundaryMain-Forever')
assert(b2.groups['BoundaryMain'] ~= nil)

comm2:OnAddonMessage('OLDKRKN', _wireFromClient1, 'GUILD', 'MainHigh-Forever')
assert(b2.groups['MainHigh'] ~= nil and b2.groups['BoundaryMain'] == nil,
    'independent receiver with 60s slower clock must accept SetMain broadcast after boundary epoch and remove old group')
''')

lua.execute('''
-- 13. WoW Forever two-part character names (same first name, different surname) must not collide
function OldKraken.Database:GetRealmScope() return 'Forever' end
function GetGuildInfo() return 'HokGuild' end
local alts = OldKraken.GuildRosterAlts
_setPlayer('Hok', 23, 'SHAMAN', 'Moon')
alts:RecordLocalCharacter()
_setPlayer('Hok', 56, 'WARLOCK', 'Mon')
alts:RecordLocalCharacter()
local hokGroup = alts:GetMemberGroup('Hok Moon')
assert(hokGroup and hokGroup.main == 'Hok Mon' and #hokGroup.members >= 2,
    'two-part names sharing first name (Hok Mon / Hok Moon) must stay distinct')
local hasMoon, hasMon = false, false
for i = 1, #hokGroup.members do
    if hokGroup.members[i] == 'Hok Moon' then hasMoon = true end
    if hokGroup.members[i] == 'Hok Mon' then hasMon = true end
end
assert(hasMoon and hasMon, 'both Hok Mon and Hok Moon must appear in group')

-- Remote GRALT from full name 'Hok Mon-Forever' is accepted on receiver, while 'Hok-Forever' cannot spoof it
local comm = OldKraken.Communication
local hex = function(s) return (s:gsub('.', function(c) return string.format('%02X', string.byte(c)) end)) end
local ep = GetServerTime() + 10
local validWire = 'GF2^GRALT^1700000000-3-1^1^1^' .. hex(string.format('Hok Mon^%d^1^Hok Mon,Hok Moon', ep))
local spoofWire = 'GF2^GRALT^1700000000-3-2^1^1^' .. hex(string.format('Hok Mon^%d^2^Hok Mon,Hok', ep))
-- Deliver into lua2 (independent receiver in Forever\001OldKrakenGuild)
_G._hokValidWire = validWire
_G._hokSpoofWire = spoofWire
''')

lua2.globals()._hokValidWire = lua.globals()._hokValidWire
lua2.globals()._hokSpoofWire = lua.globals()._hokSpoofWire
lua2.execute('''
local comm2 = OldKraken.Communication
local alts2 = OldKraken.GuildRosterAlts
comm2:OnAddonMessage('OLDKRKN', _hokValidWire, 'GUILD', 'Hok Mon-Forever')
local rg = alts2:GetMemberGroup('Hok Moon')
assert(rg and rg.main == 'Hok Mon' and #rg.members == 2, 'receiver must accept GRALT from full name Hok Mon')
comm2:OnAddonMessage('OLDKRKN', _hokSpoofWire, 'GUILD', 'Hok-Forever')
rg = alts2:GetMemberGroup('Hok')
assert(rg == nil, 'unverified short-name sender Hok must not spoof into Hok Mon group')
''')

# 14. Startup retry: backpressure recovery, newer version after prior broadcast, max 6 retries, and scope isolation
lua3 = LuaRuntime(unpack_returned_tuples=True)
lua3.execute('''
OldKraken = { name = 'OldKraken', version = '0.5.11-alpha.1', _events = {} }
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

local frames = {}
function CreateFrame()
    local f = { _scripts = {}, _events = {} }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:SetScript(name, fn) self._scripts[name] = fn end
    function f:SetPoint() end
    function f:SetSize() end
    function f:Hide() end
    function f:Show() end
    table.insert(frames, f)
    return f
end

local pName, pLvl, pCls, gName, tNow = 'RetryMain', 40, 'MAGE', 'RetryGuildA', 1000
function UnitName(u) if u == 'player' then return pName, nil end end
function UnitLevel() return pLvl end
function UnitClass() return 'Mage', pCls end
function GetGuildInfo() return gName end
function IsInGuild() return true end
function GetNumGuildMembers() return 1 end
function GetGuildRosterInfo() return pName .. '-Forever', nil, nil, pLvl, nil, nil, nil, nil, true, nil, pCls end
function GetRealmName() return '' end
function GetNormalizedRealmName() return '' end
function GetCVar() return '' end
function GetTime() return tNow end
function GetServerTime() return 1700000000 + tNow end
function time() return 1700000000 + tNow end

local timers = {}
C_Timer = { After = function(d, fn) table.insert(timers, { d = d, fn = fn }) end }
local sent3 = {}
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function(p, m, ch, tg)
        table.insert(sent3, { channel = ch, msg = m })
        return true
    end,
}

function _setRPlayer(n, l, c, g) pName, pLvl, pCls, gName = n, l, c, g end
function _advanceRTime(s) tNow = tNow + s end
function _getTimers() return timers end
function _clearTimers() timers = {} end
function _getFrames() return frames end
function _getSent3() return sent3 end
function _clearSent3() sent3 = {} end
''')
lua3.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua3.execute("function OldKraken.Database:GetRealmScope() return 'Forever' end")
lua3.execute((root / 'Communication.lua').read_text(encoding='utf-8'))
lua3.execute((root / 'GuildRosterAlts.lua').read_text(encoding='utf-8'))
lua3.execute('''
OldKrakenDB = {}
OldKraken.Database.Initialize()
local comm3 = OldKraken.Communication
local alts3 = OldKraken.GuildRosterAlts
comm3.ready = true
comm3.presenceGuild = 'RetryGuildA'

-- Busy queue (> 8) defers initial broadcast & query and schedules retry
for i = 1, 9 do comm3.queue[i] = { message = 'busy' } end
assert(alts3:Connect())
assert(#_getTimers() == 1)
_getTimers()[1].fn() -- initial 2s Connect timer runs while queue is busy -> schedules 4s retry
assert(#_getTimers() == 2 and _getTimers()[2].d == 4, 'busy queue must schedule 4s retry')

-- Clear queue -> retry sends GRALT and GRALTQ, and schedules no further retries
comm3.queue = {}
_advanceRTime(5)
_getTimers()[2].fn()
assert(#_getTimers() == 2, 'successful sync must not schedule extra retries')
assert(#comm3.queue == 2, 'GRALT and GRALTQ must both enqueue once queue clears')

-- Prior broadcast succeeded, now newer version (new alt) fails due to backpressure -> MUST schedule retry
comm3.queue = {}
for i = 1, 9 do comm3.queue[i] = { message = 'busy' } end
_setRPlayer('RetryAlt', 20, 'ROGUE', 'RetryGuildA')
_advanceRTime(5)
local altEventFrame = _getFrames()[#_getFrames()]
altEventFrame._scripts.OnEvent(altEventFrame, 'GUILD_ROSTER_UPDATE')
assert(#_getTimers() == 3 and _getTimers()[3].d == 4,
    'newer own version after prior successful broadcast must still schedule retry on backpressure')
comm3.queue = {}
_advanceRTime(5)
_getTimers()[3].fn()
assert(#comm3.queue == 1, 'retry must send updated GRALT for newer version')

-- Exhaust MAX_SYNC_RETRIES (6) in RetryGuildA, then verify RetryGuildB still gets its own retries
comm3.queue = {}
for i = 1, 9 do comm3.queue[i] = { message = 'busy' } end
_setRPlayer('RetryAlt2', 30, 'PRIEST', 'RetryGuildA')
local beforeExhaust = #_getTimers()
altEventFrame._scripts.OnEvent(altEventFrame, 'GUILD_ROSTER_UPDATE')
for r = 1, 6 do
    assert(#_getTimers() == beforeExhaust + r, 'retry #' .. r .. ' should be scheduled')
    _getTimers()[#_getTimers()].fn()
end
assert(#_getTimers() == beforeExhaust + 6, 'must stop scheduling after MAX_SYNC_RETRIES=6')

-- Switch to RetryGuildB -> independent retry counter works
_setRPlayer('RetryMain', 40, 'MAGE', 'RetryGuildB')
comm3.presenceGuild = 'RetryGuildB'
local beforeB = #_getTimers()
altEventFrame._scripts.OnEvent(altEventFrame, 'GUILD_ROSTER_UPDATE')
assert(#_getTimers() == beforeB + 1, 'new scopeKey must have its own retry budget')
comm3.queue = {}
_advanceRTime(5)
_getTimers()[#_getTimers()].fn()
assert(#comm3.queue == 2, 'RetryGuildB sync must succeed once queue clears')
''')

print('GuildRosterAlts checks passed')
