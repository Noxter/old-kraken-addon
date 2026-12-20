from test_roster_kick import setup_env


def main():
    lua = setup_env()
    lua.execute(
        r"""
local prints = {}
OldKraken.Print = function(_, msg) table.insert(prints, msg) end
OldKraken.DB = OldKraken.DB or {settings = {}}
OldKraken.DB.settings = OldKraken.DB.settings or {}
OldKraken.DB.settings.guildLevel60Alerts = true
OldKraken.UIStyle = OldKraken.UIStyle or {}
local customEmblem = 'Interface\\AddOns\\OldKraken\\Media\\CustomEmblemTest.tga'
OldKraken.UIStyle.EmblemPath = function() return customEmblem end
RAID_CLASS_COLORS = RAID_CLASS_COLORS or {}
RAID_CLASS_COLORS.WARRIOR = {r = 0.78, g = 0.61, b = 0.43}
RAID_CLASS_COLORS.MAGE = {r = 0.25, g = 0.78, b = 0.92}
local expectedMageHex = string.format('|cff%02x%02x%02x', math.floor(0.25 * 255), math.floor(0.78 * 255), math.floor(0.92 * 255))

local guildName = 'Old Kraken'
local members = {
    {'Already Sixty-Forever', 'Member', 3, 60, 'Warrior', 'Stormwind', '', '', true, 0, 'WARRIOR'},
    {'Ding Hero-Forever', 'Member', 3, 59, 'Mage', 'Ironforge', '', '', true, 0, 'MAGE'},
    {'Muted Hero-Forever', 'Member', 3, 59, 'Warrior', 'Ironforge', '', '', true, 0, 'WARRIOR'},
}
GetGuildInfo = function() return guildName end
GetNumGuildMembers = function() return #members end
GetGuildRosterInfo = function(i)
    local m = members[i]
    if not m then return nil end
    return m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], m[11]
end

-- 1) First scan: existing 60 must not spam
OldKraken.GuildRoster:Load()
assert(#prints == 0, 'initial scan must not announce existing 60s')

-- 2) Transition 59 -> 60 prints once with EmblemPath(), two-word name (no realm), class color, and gold 60
members[2][4] = 60
-- Newcomer joining already at 60 must not announce
members[4] = {'New Sixty-Forever', 'Member', 3, 60, 'Warrior', 'Stormwind', '', '', true, 0, 'WARRIOR'}
OldKraken.GuildRoster:Load()
assert(#prints == 1, 'expected 1 ding message, got ' .. tostring(#prints))
assert(prints[1]:find(customEmblem, 1, true), 'custom EmblemPath() expected: ' .. prints[1])
assert(prints[1]:find('Вітаємо!', 1, true), 'congratulations prefix expected: ' .. prints[1])
assert(prints[1]:find(expectedMageHex .. 'Ding Hero|r', 1, true), 'class-colored two-word name expected: ' .. prints[1])
assert(not prints[1]:find('Ding Hero-Forever', 1, true), 'realm suffix must be stripped: ' .. prints[1])
assert(prints[1]:find('|cffe0b05260|r', 1, true), 'gold 60 expected: ' .. prints[1])

-- 3) Repeated scan must not duplicate
OldKraken.GuildRoster:Load()
assert(#prints == 1, 'duplicate ding message must not fire')

-- 4) Disabled setting suppresses message
OldKraken.DB.settings.guildLevel60Alerts = false
members[3][4] = 60
OldKraken.GuildRoster:Load()
assert(#prints == 1, 'disabled setting must suppress ding message')

-- 5) Guild change resets seenLevels and notifiedLevel60
OldKraken.DB.settings.guildLevel60Alerts = true
guildName = 'Other Guild'
members = {
    {'Ding Hero-Forever', 'Member', 3, 59, 'Mage', 'Ironforge', '', '', true, 0, 'MAGE'},
}
OldKraken.GuildRoster:Load()
assert(#prints == 1, 'guild switch first scan must not fire')
members[1][4] = 60
OldKraken.GuildRoster:Load()
assert(#prints == 2, 'transition in new guild must fire after reset')
"""
    )
    print('PASS: test_level60_alerts.py')


if __name__ == '__main__':
    main()
