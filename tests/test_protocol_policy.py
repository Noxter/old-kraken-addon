from pathlib import Path
from lupa.lua51 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

lua.execute('''
OldKraken = {
    name = 'OldKraken',
    version = '0.5.14-alpha.1',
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

local currentTime = 1000
function CreateFrame()
    local f = { _events = {}, _scripts = {} }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:SetScript(name, fn) self._scripts[name] = fn end
    return f
end
function UnitName(u) if u == 'player' then return 'SelfPlayer', nil end end
function GetGuildInfo(u) if u == 'player' then return 'OldKrakenGuild' end end
function IsInGuild() return true end
function GetRealmName() return 'Forever' end
function GetNormalizedRealmName() return 'Forever' end
function GetCVar() return '' end
function GetTime() return currentTime end
function GetServerTime() return 1700000000 + currentTime end
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function() return true end,
}
''')

lua.execute((root / 'Communication.lua').read_text(encoding='utf-8'))

lua.execute('''
local comm = OldKraken.Communication
comm.ready = true
comm.presenceGuild = 'OldKrakenGuild'

local function encodeHex(s)
    return (s:gsub('.', function(c) return string.format('%02X', string.byte(c)) end))
end

local rosterChangedEvents = 0
OldKraken:On('ROSTER_ADDON_CHANGED', function()
    rosterChangedEvents = rosterChangedEvents + 1
end)

local graltCalls = {}
assert(comm:RegisterHandler('GRALT', function(sender, id, payload)
    graltCalls[#graltCalls + 1] = { sender = sender, id = id, payload = payload }
end))

-- 1. Fail-closed GF2 inbound: unknown GF2 kind on GUILD
local unknownMsg1 = 'GF2^UNKNOWNKIND^1700000000-1-1^1^1^41'
local unknownMsg2 = 'GF2^123^1700000000-1-2^1^1^41'
local unknownMulti1 = 'GF2^UNKNOWNKIND^1700000000-1-3^1^2^' .. string.rep('41', 80)
local unknownMulti2 = 'GF2^UNKNOWNKIND^1700000000-1-3^2^2^41'

local invalidBefore = comm.stats.invalid
local receivedBefore = comm.stats.received
local eventsBefore = rosterChangedEvents

comm:OnAddonMessage('OLDKRKN', unknownMsg1, 'GUILD', 'UnknownSender-Forever')
comm:OnAddonMessage('OLDKRKN', unknownMsg2, 'GUILD', 'MalformedSender-Forever')
comm:OnAddonMessage('OLDKRKN', unknownMulti1, 'GUILD', 'MultiUnknown-Forever')
comm:OnAddonMessage('OLDKRKN', unknownMulti2, 'GUILD', 'MultiUnknown-Forever')

assert(not comm:HasRosterAddon('UnknownSender-Forever'), 'unknown GF2 kind must not record sender in rosterPresence')
assert(not comm:HasRosterAddon('MalformedSender-Forever'), 'malformed GF2 kind must not record sender in rosterPresence')
assert(not comm:HasRosterAddon('MultiUnknown-Forever'), 'unknown multipart GF2 must not record sender in rosterPresence')
assert(rosterChangedEvents == eventsBefore, 'unknown GF2 kind must not fire ROSTER_ADDON_CHANGED')
assert(comm.stats.received == receivedBefore, 'unknown GF2 kind must not increment stats.received')
assert(comm.stats.invalid == invalidBefore + 4, 'unknown GF2 kind must preserve stats.invalid counter')

local inv = comm.traffic.byKind.INVALID
assert(inv and inv.rxFrags == 4 and inv.rxDropped == 4, 'unknown GF2 kind must record INVALID rxFrags and rxDropped')
assert(inv.rxBytes == #unknownMsg1 + #unknownMsg2 + #unknownMulti1 + #unknownMulti2, 'INVALID rxBytes must match dropped frames')

-- Verify seenSenders was not poisoned for UnknownSender-Forever:
-- a subsequent valid control message must still record presence and fire ROSTER_ADDON_CHANGED.
comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.14-alpha.1', 'GUILD', 'UnknownSender-Forever')
assert(comm:HasRosterAddon('UnknownSender-Forever'), 'valid control message after rejected GF2 must record presence')
assert(rosterChangedEvents == eventsBefore + 2, 'valid control message must fire ROSTER_ADDON_CHANGED')

-- Invalid sender with unknown GF2 kind on GUILD must drop silently without INVALID stats
comm:OnAddonMessage('OLDKRKN', unknownMsg1, 'GUILD', '')
comm:OnAddonMessage('OLDKRKN', unknownMsg1, 'GUILD', string.rep('A', 129))
assert(comm.stats.invalid == invalidBefore + 4, 'invalid sender must not increment stats.invalid')

-- Unknown GF2 kind on WHISPER must also fail closed without recording presence
comm:OnAddonMessage('OLDKRKN', unknownMsg1, 'WHISPER', 'WhisperStranger-Forever')
assert(not comm:HasRosterAddon('WhisperStranger-Forever'), 'unknown GF2 on WHISPER must not record presence')

-- 2. GRALT WHISPER inbound vs legacy GUILD broadcast
local graltPayload = 'PeerMain^1000^1^PeerMain,PeerAlt'
local function sendGralt(channel, sender, seq)
    local wire = string.format('GF2^GRALT^1700000000-2-%d^1^1^%s', seq, encodeHex(graltPayload))
    comm:OnAddonMessage('OLDKRKN', wire, channel, sender)
end

-- 2a. Unknown sender (not in rosterPresence) via WHISPER -> rejected
sendGralt('WHISPER', 'NoPresencePeer-Forever', 1)
assert(#graltCalls == 0, 'GRALT WHISPER from sender without presence must be rejected')

-- 2b. Presence-only sender (unknown version) via WHISPER -> rejected
comm:RecordRosterPresence('NoVersionPeer-Forever')
assert(comm:HasRosterAddon('NoVersionPeer-Forever') and comm:GetRosterVersion('NoVersionPeer-Forever') == nil)
sendGralt('WHISPER', 'NoVersionPeer-Forever', 2)
assert(#graltCalls == 0, 'GRALT WHISPER from unknown-version sender must be rejected')

-- 2c. Outdated/stale version sender (< WHISPER_MIN_VERSION 0.5.8-alpha.2) via WHISPER -> rejected
comm:RecordRosterPresence('OldPeer-Forever', '0.5.7')
comm:RecordRosterPresence('OldAlphaPeer-Forever', '0.5.8-alpha.1')
sendGralt('WHISPER', 'OldPeer-Forever', 3)
sendGralt('WHISPER', 'OldAlphaPeer-Forever', 4)
assert(#graltCalls == 0, 'GRALT WHISPER from outdated sender must be rejected')

-- 2d. Compatible version sender (>= 0.5.8-alpha.2) via WHISPER -> accepted
comm:RecordRosterPresence('MinCompatPeer-Forever', '0.5.8-alpha.2')
comm:RecordRosterPresence('ModernPeer-Forever', '0.5.14-alpha.1')
sendGralt('WHISPER', 'MinCompatPeer-Forever', 5)
sendGralt('WHISPER', 'ModernPeer-Forever', 6)
assert(#graltCalls == 2, 'GRALT WHISPER from compatible senders must be accepted')
assert(graltCalls[1].sender == 'MinCompatPeer-Forever' and graltCalls[1].payload == graltPayload)
assert(graltCalls[2].sender == 'ModernPeer-Forever' and graltCalls[2].payload == graltPayload)

-- 2e. Legacy-compatible GUILD broadcast remains allowed for unknown/old versions
sendGralt('GUILD', 'LegacyBroadcastNew-Forever', 7)
sendGralt('GUILD', 'NoVersionPeer-Forever', 8)
sendGralt('GUILD', 'OldPeer-Forever', 9)
assert(#graltCalls == 5, 'GRALT GUILD broadcast must remain allowed for unknown and legacy versions')
''')

print('Protocol policy checks passed')
