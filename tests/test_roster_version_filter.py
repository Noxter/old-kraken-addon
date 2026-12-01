from pathlib import Path
from lupa.lua51 import LuaRuntime

p = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

setup = """
OldKraken = {
    version = '0.5.11-alpha.1',
    DB = {settings = {roster = {search='', status='all', class='ALL', sort='name', ascending=true}}},
    UIStyle = {
        Colors = {brandGold={0.88,0.69,0.32,1}, mutedText={0.63,0.67,0.73}, divider={0.20,0.23,0.29,0.85}, zebra={1,1,1,0.035}, success={0.41,0.86,0.55,1}, warning={1,0.76,0.42,1}, info={0.40,0.70,1,1}, neutral={0.63,0.67,0.73,1}},
        Window=function() end, Button=function() end, Dropdown=function() end, Panel=function() end, Input=function() end, Font=function() end,
        Chip=function(parent, text) local c=CreateFrame('Button', nil, parent); c.label=c:CreateFontString(); c.SetLabel=function(self,v) self.label:SetText(v or '') end; c:SetLabel(text); return c end,
        PillBadge=function(parent, text, kind) local p=CreateFrame('Frame', nil, parent); p.label=p:CreateFontString(); p.SetKind=function(self,k) self.kind=k end; p.SetLabel=function(self,v) self.label:SetText(v or '') end; p:SetKind(kind); p:SetLabel(text); return p end,
    },
}
UISpecialFrames = {}
SlashCmdList = {}
UIParent = {}
dropdownTexts = {}
function UIDropDownMenu_SetText(frame, text) dropdownTexts[frame] = text end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_JustifyText() end
function UIDropDownMenu_CreateInfo() return {} end
menuItems = {}
function UIDropDownMenu_AddButton(info) menuItems[#menuItems + 1] = info end
function UIDropDownMenu_Initialize(frame, callback) frame.initialize = callback end
function print() end
function IsInGuild() return true end
local members = {
    {'Alice', 'Member', 1, 60, 'Warrior', 'Stormwind', nil, nil, true, '', 'WARRIOR'},
    {'Bob', 'Member', 1, 60, 'Mage', 'Ironforge', nil, nil, true, '', 'MAGE'},
    {'Carol', 'Member', 1, 60, 'Priest', 'Darnassus', nil, nil, true, '', 'PRIEST'},
    {'Dave', 'Member', 1, 60, 'Rogue', 'Orgrimmar', nil, nil, false, '', 'ROGUE'},
    {'Eve', 'Member', 1, 60, 'Hunter', 'Thunder Bluff', nil, nil, false, '', 'HUNTER'},
    {'Frank', 'Member', 1, 60, 'Druid', 'Moonglade', nil, nil, false, '', 'DRUID'},
}
function GetNumGuildMembers() return #members end
function GetGuildRosterInfo(index) return unpack(members[index]) end
function UnitName() return 'Alice' end

local methods = {}
function methods:SetText(value) self.text = value end
function methods:GetText() return self.text or '' end
function methods:SetSize(width, height) self.width, self.height = width, height end
function methods:SetEnabled(value) self.enabled = value end
function methods:SetTextColor(...) self.textColor = {...} end
function methods:SetJustifyH(value) self.justifyH = value end
function methods:SetScript(name, callback) self.scripts[name] = callback end
function methods:Show() self.shown = true end
function methods:Hide() self.shown = false end
function methods:SetShown(value) self.shown = value end
function methods:IsShown() return self.shown == true end
function methods:CreateFontString() return CreateFrame() end
function methods:CreateTexture() return CreateFrame() end
local meta = {__index=function(_, key)
    if key == 'TitleText' or key == 'CloseButton' then return nil end
    return methods[key] or function() end
end}
createdFrames = {}
function CreateFrame(kind, name, parent, template)
    local frame = setmetatable({scripts = {}, parent = parent, kind = kind, template = template}, meta)
    if name then _G[name] = frame end
    createdFrames[#createdFrames + 1] = frame
    return frame
end
"""

lua.execute(setup)
lua.execute((p / 'Locale.lua').read_text(encoding='utf-8'))
lua.execute((p / 'GuildRoster.lua').read_text(encoding='utf-8'))
lua.execute("""
local versions = {
    Alice = '0.5.10',
    Bob = '0.5.10',
    Carol = '0.5.9',
    Dave = '0.5.5',
    Eve = '0.5.4',
}
local function parseVer(v)
    local a, b, c = tostring(v or ''):match('^(%d+)%.(%d+)%.(%d+)')
    return (tonumber(a) or 0) * 10000 + (tonumber(b) or 0) * 100 + (tonumber(c) or 0)
end
OldKraken.Communication = {
    RequestRosterPresence = function() end,
    HasRosterAddon = function(_, name) return versions[name] ~= nil end,
    GetRosterVersion = function(_, name) return versions[name] end,
    GetLocalVersion = function() return '0.5.11-alpha.1' end,
    CompareVersions = function(_, a, b)
        local pa, pb = parseVer(a), parseVer(b)
        if pa > pb then return 1 elseif pa < pb then return -1 end
        return 0
    end,
}

OldKraken.GuildRoster:Load()
menuItems = {}
OldKrakenRosterAddonFilter.initialize(nil, 1)
assert(#menuItems == 7, 'Expected 3 base items + 4 version items, got ' .. #menuItems)
assert(menuItems[1].value == 'all')
assert(menuItems[2].value == 'yes')
assert(menuItems[3].value == 'unknown')
assert(menuItems[4].text == '0.5.10 (2)' and menuItems[4].value == 'ver:0.5.10')
assert(menuItems[5].text == '0.5.9 (1)' and menuItems[5].value == 'ver:0.5.9')
assert(menuItems[6].text == '0.5.5 (1)' and menuItems[6].value == 'ver:0.5.5')
assert(menuItems[7].text == '0.5.4 (1)' and menuItems[7].value == 'ver:0.5.4')

menuItems[4].func()
assert(OldKrakenRosterFrame.shownChip.label.text == 'Показано 2')
assert(OldKrakenRosterFrame.summaryText.text:find('версія: 0.5.10', 1, true))
assert(dropdownTexts[OldKrakenRosterAddonFilter] == 'Версія: 0.5.10')

menuItems[7].func()
assert(OldKrakenRosterFrame.shownChip.label.text == 'Показано 1')
assert(OldKrakenRosterFrame.summaryText.text:find('версія: 0.5.4', 1, true))

OldKrakenRosterResetButton.scripts.OnClick()
assert(OldKrakenRosterFrame.shownChip.label.text == 'Показано 6')
assert(dropdownTexts[OldKrakenRosterAddonFilter] == 'Аддон: усі')

-- Edge case: mixed valid and unparseable versions (including lexicographic cycle trap 0.5.10 / 0.5.9 / 0.5.2x)
-- Valid versions must always sort before unparseable ones, with strict weak ordering.
versions.Alice = '0.5.10'
versions.Bob = '0.5.9'
versions.Carol = '0.5.2x'
versions.Dave = 'dev-build'
versions.Eve = nil
versions.Frank = nil
OldKraken.Communication.CompareVersions = function(_, a, b)
    local pa, pb = parseVer(a), parseVer(b)
    local va = tostring(a):match('^%d+%.%d+%.%d+$') ~= nil
    local vb = tostring(b):match('^%d+%.%d+%.%d+$') ~= nil
    if not va or not vb then return nil end
    if pa > pb then return 1 elseif pa < pb then return -1 end
    return 0
end
menuItems = {}
OldKrakenRosterAddonFilter.initialize(nil, 1)
assert(#menuItems == 7, 'Expected 3 base + 4 version items')
assert(menuItems[4].value == 'ver:0.5.10', 'got ' .. tostring(menuItems[4].value))
assert(menuItems[5].value == 'ver:0.5.9', 'got ' .. tostring(menuItems[5].value))
assert(menuItems[6].value == 'ver:dev-build', 'got ' .. tostring(menuItems[6].value))
assert(menuItems[7].value == 'ver:0.5.2x', 'got ' .. tostring(menuItems[7].value))

-- Release build (non-alpha) must hide version filter entries
OldKraken.version = '0.5.11'
menuItems = {}
OldKrakenRosterAddonFilter.initialize(nil, 1)
assert(#menuItems == 3, 'Expected only 3 base items in non-alpha build, got ' .. tostring(#menuItems))
""")
