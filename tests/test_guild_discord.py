from pathlib import Path
from lupa.lua51 import LuaRuntime


root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

lua.execute('''
OldKraken = {
    name = 'OldKraken',
    version = '0.5.18-alpha.1',
    listeners = {},
    UIStyle = {
        Colors = {
            brandGold = {0.88, 0.69, 0.32, 1},
            panelEdge = {0.33, 0.26, 0.14, 0.68},
            button = {0.08, 0.095, 0.125, 1},
            buttonEdge = {0.20, 0.23, 0.29, 0.85},
            sel = {0.102, 0.141, 0.302, 1},
            selEdge = {0.478, 0.541, 0.980, 1},
            white = {1, 1, 1, 1},
            text = {0.93, 0.94, 0.96},
            mutedText = {0.63, 0.67, 0.73},
        },
        EmblemPath = function() return 'OldKrakenEmblem.tga' end,
        Window = function() end,
        Panel = function() end,
        Button = function() end,
        Dropdown = function() end,
        Input = function() end,
        Font = function() end,
    },
}
function OldKraken:On(name, fn)
    self.listeners[name] = self.listeners[name] or {}
    table.insert(self.listeners[name], fn)
end
function OldKraken:Fire(name, ...)
    for _, fn in ipairs(self.listeners[name] or {}) do
        fn(...)
    end
end
function OldKraken.GetLanguage() return 'ukUA' end
function OldKraken.Translate(t) return t end

local nowTime = 100
local serverNow = 1700000000
function GetTime() return nowTime end
function GetServerTime() return serverNow end
function IsInGuild() return true end
function GetGuildInfo(unit) if unit == 'player' then return 'Old Kraken' end end
function GetRealmName() return 'Forever' end
local currentPlayer = 'Noxter'
function UnitName(unit) if unit == 'player' then return currentPlayer, nil end end

local roster = {
    { name = 'Noxter', rankIndex = 0 },
    { name = 'OfficerBob', rankIndex = 1 },
    { name = 'CustomOfficer', rankIndex = 4 },
    { name = 'MemberJoe', rankIndex = 5 },
}
local officerNoteByPlayer = { CustomOfficer = true }
function CanEditOfficerNote() return officerNoteByPlayer[currentPlayer] == true end
function IsGuildLeader() return currentPlayer == 'Noxter' end
function CanEditGuildInfo() return false end
function CanGuildPromote() return false end
function CanGuildRemove() return false end
function GetNumGuildMembers() return #roster end
function GetGuildRosterInfo(i)
    local r = roster[i]
    if not r then return nil end
    return r.name, 'Rank', r.rankIndex, 60, 'Warrior', 'Stormwind', '', '', true, 0, 'WARRIOR'
end

sentAddons = {}
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function(prefix, msg, channel, target)
        table.insert(sentAddons, { prefix = prefix, msg = msg, channel = channel, target = target })
        return true
    end,
}

UIParent = {}
UISpecialFrames = {}
local methods = {}
function methods:SetSize(w, h) self.width, self.height = w, h end
function methods:SetPoint(...) self.point = {...} end
function methods:SetWidth(v) self.width = v end
function methods:SetJustifyH(v) self.justifyH = v end
function methods:ClearAllPoints() self.point = nil end
function methods:SetText(v) self.text = v end
function methods:GetText() return self.text or '' end
function methods:SetEnabled(v) self.enabled = v end
function methods:RegisterEvent(name) self.events[name] = true end
function methods:UnregisterEvent(name) self.events[name] = nil end
function methods:SetTextColor(...) self.textColor = {...} end
function methods:SetColorTexture(...) self.color = {...} end
function methods:SetTexture(v) self.texture = v end
function methods:SetShown(v) if v then self:Show() else self:Hide() end end
function methods:Show()
    self.shown = true
    if self.scripts.OnShow then self.scripts.OnShow(self) end
end
function methods:Hide()
    self.shown = false
    if self.scripts.OnHide then self.scripts.OnHide(self) end
end
function methods:IsShown() return self.shown == true end
function methods:SetScript(name, cb) self.scripts[name] = cb end
function methods:HookScript(name, cb)
    self.hooks[name] = self.hooks[name] or {}
    table.insert(self.hooks[name], cb)
end
function methods:CreateFontString() return CreateFrame() end
function methods:CreateTexture() return CreateFrame() end
local meta = {__index = function(_, k)
    if k == 'TitleText' or k == 'CloseButton' then return nil end
    return methods[k] or function() end
end}
function CreateFrame(_, name, parent)
    local f = setmetatable({scripts = {}, hooks = {}, events = {}, parent = parent, shown = false}, meta)
    if name then _G[name] = f end
    if name == 'OldKrakenHubFrame' then f.TitleText = CreateFrame() end
    return f
end

function _G_setPlayer(name) currentPlayer = name end
function _G_advanceTime(dt) nowTime = nowTime + dt; serverNow = serverNow + dt end
''')

lua.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
lua.execute((root / 'Communication.lua').read_text(encoding='utf-8'))

lua.execute('''
OldKraken.Database.Initialize()
local comm = OldKraken.Communication
comm.ready = true

-- 1. URL normalization
local u1, err1 = comm.NormalizeDiscordURL('  discord.gg/oldkraken  ')
assert(not err1 and u1 == 'https://discord.gg/oldkraken')
local u2, err2 = comm.NormalizeDiscordURL('https://discord.com/invite/abc123')
assert(not err2 and u2 == 'https://discord.com/invite/abc123')
local u3, err3 = comm.NormalizeDiscordURL('')
assert(not err3 and u3 == '')
local u4, err4 = comm.NormalizeDiscordURL('https://example.com/invite')
assert(not u4 and err4 == 'invalid_url')
local u5, err5 = comm.NormalizeDiscordURL('https://discord.gg/bad link')
assert(not u5 and err5 == 'invalid_url')

-- 2. Rank authorization: only the guild leader (rank 0) may edit Discord settings
_G_setPlayer('Noxter')
assert(comm:CanEditGuildDiscord() == true)
assert(comm:SetGuildDiscordConfig(true, 'discord.gg/test', true) == true)
_G_setPlayer('OfficerBob')
assert(comm:CanEditGuildDiscord() == false)
assert(comm:SetGuildDiscordConfig(true, 'discord.gg/test', true) == false)
_G_setPlayer('CustomOfficer')
assert(comm:CanEditGuildDiscord() == false)
assert(comm:SetGuildDiscordConfig(true, 'discord.gg/test', true) == false)
_G_setPlayer('MemberJoe')
assert(comm:CanEditGuildDiscord() == false)
assert(comm:SetGuildDiscordConfig(true, 'discord.gg/test', true) == false)

-- 3. Visibility logic: enabled + non-empty URL
_G_setPlayer('Noxter')
local okSet, entry = comm:SetGuildDiscordConfig(true, '', true)
assert(okSet and entry.url == '' and comm:IsGuildDiscordVisible() == false)

okSet, entry = comm:SetGuildDiscordConfig(true, 'discord.gg/kraken', true)
assert(okSet and entry.url == 'https://discord.gg/kraken' and comm:IsGuildDiscordVisible() == true)

-- Hide while preserving URL
okSet, entry = comm:SetGuildDiscordConfig(false, 'https://discord.gg/kraken', true)
assert(okSet and entry.url == 'https://discord.gg/kraken' and comm:IsGuildDiscordVisible() == false)

-- Re-enable
okSet, entry = comm:SetGuildDiscordConfig(true, 'https://discord.gg/kraken', true)
assert(okSet and comm:IsGuildDiscordVisible() == true)

-- 4. UIHub sidebar button & copy modal
OldKraken:Fire('INITIALIZED')
local hub = OldKraken.UIHub
hub:ShowPage('settings')
assert(hub.discordButton:IsShown() == true)
hub.discordButton.scripts.OnClick(hub.discordButton)
assert(hub.updateBox:IsShown() == true)
assert(hub.updateBox.input:GetText() == 'https://discord.gg/kraken')

-- 5. Inbound GCFG: outsider, ordinary officer, and custom officer are ignored; only GM is accepted
local discordChanges = 0
OldKraken:On('GUILD_DISCORD_CHANGED', function() discordChanges = discordChanges + 1 end)

_G_advanceTime(5)
comm.handlers.GCFG('Outsider', 'id-1', '1\\031' .. tostring(GetServerTime() + 100) .. '\\031https://discord.gg/fake')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/kraken')
comm.handlers.GCFG('OfficerBob', 'id-2', '1\\031' .. tostring(GetServerTime() + 100) .. '\\031https://discord.gg/officer')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/kraken')
comm.handlers.GCFG('CustomOfficer', 'id-3', '1\\031' .. tostring(GetServerTime() + 100) .. '\\031https://discord.gg/custom')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/kraken')

comm.handlers.GCFG('Noxter', 'id-4', '1\\031' .. tostring(GetServerTime() + 100) .. '\\031https://discord.gg/official')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/official')
assert(discordChanges >= 1)

-- Stale update is ignored
comm.handlers.GCFG('Noxter', 'id-5', '0\\031' .. tostring(GetServerTime() + 50) .. '\\031https://discord.gg/stale')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/official')

-- End-to-end GF2^GCFG frame via OnAddonMessage (regression for 3-arg handler signature)
local rawFramePayload = '1\\031' .. tostring(GetServerTime() + 200) .. '\\031https://discord.gg/viaframe'
local hex = (rawFramePayload:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end))
comm:OnAddonMessage(comm.PREFIX, 'GF2^GCFG^999-1-1^1^1^' .. hex, 'GUILD', 'Noxter')
assert(comm:GetGuildDiscordConfig().url == 'https://discord.gg/viaframe')

-- 6. GCFGQ reply only by GM
local beforeQueue = #comm.queue
_G_setPlayer('OfficerBob')
comm.handlers.GCFGQ('Someone')
assert(#comm.queue == beforeQueue)
_G_setPlayer('MemberJoe')
comm.handlers.GCFGQ('Someone')
assert(#comm.queue == beforeQueue)

_G_setPlayer('Noxter')
comm.handlers.GCFGQ('Someone')
assert(#comm.queue > beforeQueue)
''')

print('Guild Discord checks passed')
