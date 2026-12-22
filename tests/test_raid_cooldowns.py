import pathlib
import lupa.lua51 as lupa

ROOT = pathlib.Path(__file__).resolve().parents[1]


def make_env():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        _now = 100
        GetTime = function() return _now end
        OldKraken = {
            DB = { settings = {} },
            events = {},
            On = function(self, name, fn) self.events[name] = fn end,
            Translate = function(t) return t end,
            UIStyle = { Colors = { brandGold = {0.88, 0.69, 0.32}, panelEdge = {0.16, 0.21, 0.29, 1} } },
        }
        local spells = {
            [20484] = { name = 'Rebirth', iconID = 136080 },
            [20748] = { name = 'Rebirth', iconID = 136080 }, -- higher rank sharing name
            [871]   = { name = 'Shield Wall', iconID = 132362 },
            [29166] = { name = 'Innervate', iconID = 136048 },
            [3045]  = { name = 'Rapid Fire', iconID = 132208 }, -- untracked
        }
        C_Spell = {
            GetSpellInfo = function(id) return spells[id] end
        }
        UnitName = function(u) return u == 'player' and 'Leader' or u end
        UnitClass = function(u) return 'Druid', 'DRUID' end
        IsInRaid = function() return false end
        IsInGroup = function() return false end
        GetNumGroupMembers = function() return 0 end
    """)
    lua.execute((ROOT / "RaidCooldowns.lua").read_text(encoding="utf-8"))
    return lua


def test_toc_and_rules():
    toc = (ROOT / "OldKraken.toc").read_text(encoding="utf-8")
    src = (ROOT / "RaidCooldowns.lua").read_text(encoding="utf-8")
    roster = (ROOT / "GuildRoster.lua").read_text(encoding="utf-8")
    locale = (ROOT / "Locale.lua").read_text(encoding="utf-8")

    assert "RaidCooldowns.lua" in toc, "RaidCooldowns.lua must be listed in OldKraken.toc"
    assert (ROOT / "RaidCooldowns.lua").exists(), "RaidCooldowns.lua must exist"
    assert "CombatLogGetCurrentEventInfo" not in src, "must not call removed CombatLogGetCurrentEventInfo"
    assert "UnitGroupRolesAssigned" not in src, "must not use UnitGroupRolesAssigned"
    for marker in ("TODO", "FIXME", "XXX", "HACK"):
        assert marker not in src, f"forbidden marker {marker} found"
    assert "command == 'cd' or command == 'cooldowns'" in roster, "/okr cd must be wired"
    assert "command == 'cd test'" in roster, "/okr cd test must be wired"
    assert "command == 'cd reset'" in roster, "/okr cd reset must be wired"
    assert '["Кулдауни рейду"] = "Raid Cooldowns"' in locale
    assert '["Немає активних КД"] = "No active cooldowns"' in locale
    assert '["Готово"] = "Ready"' in locale
    assert '["На КД"] = "On CD"' in locale
    hub = (ROOT / "UIHub.lua").read_text(encoding="utf-8")
    assert "raidCooldownsButton" in hub, "Settings must expose Raid Cooldowns toggle"
    assert "GameTooltip:AddLine(p.name, r, g, bl)" in src, "tooltip must list ready players one per line"


def test_record_cast_base_and_alt_rank():
    lua = make_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            assert(#rc:GetSpellDefs() >= 10, 'must define core raid cooldowns')

            -- Untracked spell ignored
            assert(rc:RecordCast('player', 3045) == false, 'Rapid Fire must be ignored')
            assert(next(rc:GetActiveTimers()) == nil, 'no active timers after untracked spell')

            -- Base spellID
            assert(rc:RecordCast('raid1', 871, 'TankOne', 'WARRIOR') == true, 'Shield Wall tracked')
            local t = rc:GetActiveTimers()['TankOne:shield_wall']
            assert(t and t.classFile == 'WARRIOR' and t.expiresAt == 1900, 'Shield Wall 1800s timer')

            -- Alternate rank matched by localized spell name
            assert(rc:RecordCast('raid2', 20748, 'DruidOne', 'DRUID') == true, 'Rebirth rank 5 tracked by name')
            local r = rc:GetActiveTimers()['DruidOne:rebirth']
            assert(r and r.classFile == 'DRUID' and r.expiresAt == 1900, 'Rebirth 1800s timer')

            -- Layout & Lock & Enabled toggles
            assert(rc:IsEnabled() == false, 'default must be opt-in disabled')
            assert(rc:SetEnabled(true) == true and rc:IsEnabled() == true, 'SetEnabled(true)')
            assert(rc:SetEnabled(false) == true and rc:IsEnabled() == false, 'SetEnabled(false)')
            assert(rc:IsLocked() == false, 'default unlocked')
            assert(rc:ToggleLock() == true and rc:IsLocked() == true, 'ToggleLock -> locked')
            assert(rc:ToggleLock() == false and rc:IsLocked() == false, 'ToggleLock -> unlocked')
            assert(rc:ToggleLayout() == 'columns', 'ToggleLayout -> columns')
            assert(rc:ToggleLayout() == 'compact', 'ToggleLayout -> compact')

            -- Scale clamping & reset
            assert(rc:GetScale() == 1, 'default scale 1')
            assert(rc:SetScale(2.5) == 1.35, 'scale clamps high to 1.35')
            assert(rc:SetScale(0.2) == 0.75, 'scale clamps low to 0.75')
            assert(rc:SetScale(0.9) == 0.9, 'valid scale applied')

            -- Reset clears all active timers and restores scale
            rc:Reset()
            assert(next(rc:GetActiveTimers()) == nil, 'Reset must clear active timers')
            assert(rc:GetScale() == 1, 'Reset must restore scale to 1')
            return true
        end)()
    """)
    assert res is True


if __name__ == "__main__":
    test_toc_and_rules()
    test_record_cast_base_and_alt_rank()
    print("RaidCooldowns MVP checks passed")
