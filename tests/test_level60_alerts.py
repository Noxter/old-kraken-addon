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
RAID_CLASS_COLORS = RAID_CLASS_COLORS or {}
RAID_CLASS_COLORS.WARRIOR = {r = 0.78, g = 0.61, b = 0.43}
RAID_CLASS_COLORS.MAGE = {r = 0.25, g = 0.78, b = 0.92}

local guildName = 'Old Kraken'
local members = {
    {'AlreadySixty-Forever', 'Member', 3, 60, 'Warrior', 'Stormwind', '', '', true, 0, 'WARRIOR'},
    {'DingHero-Forever', 'Member', 3, 59, 'Mage', 'Ironforge', '', '', true, 0, 'MAGE'},
    {'MutedHero-Forever', 'Member', 3, 59, 'Warrior', 'Ironforge', '', '', true, 0, 'WARRIOR'},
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

-- 2) Transition 59 -> 60 prints once with emblem, short name, class color, and gold 60
members[2][4] = 60
-- Newcomer joining already at 60 must not announce
members[4] = {'NewSixty-Forever', 'Member', 3, 60, 'Warrior', 'Stormwind', '', '', true, 0, 'WARRIOR'}
OldKraken.GuildRoster:Load()
assert(#prints == 1, 'expected 1 ding message, got ' .. tostring(#prints))
assert(prints[1]:find('OldKrakenEmblem.tga', 1, true) or prints[1]:find('Emblem', 1, true), 'emblem texture expected: ' .. prints[1])
assert(prints[1]:find('Вітаємо!', 1, true), 'congratulations prefix expected: ' .. prints[1])
assert(prints[1]:find('DingHero', 1, true) and not prints[1]:find('DingHero-Forever', 1, true), 'short name expected: ' .. prints[1])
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
    {'DingHero-Forever', 'Member', 3, 59, 'Mage', 'Ironforge', '', '', true, 0, 'MAGE'},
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
