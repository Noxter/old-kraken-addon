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


def make_event_env():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        _now = 100
        _inRaid = false
        _groupMembers = 0
        _createdFrames = {}
        _globalFrameNames = {}
        GetTime = function() return _now end
        IsInRaid = function() return _inRaid end
        IsInGroup = function() return _inRaid or _groupMembers > 1 end
        GetNumGroupMembers = function() return _groupMembers end
        GetRaidRosterInfo = function(i)
            if i == 1 then return 'TankOne', 0, 1, 60, 'Warrior', 'WARRIOR' end
            if i == 20 then return 'DruidTwenty', 0, 4, 60, 'Druid', 'DRUID' end
            return 'Raid' .. i, 0, 1, 60, 'Warrior', 'WARRIOR'
        end
        UnitName = function(u)
            if u == 'player' then return 'Leader' end
            if u == 'raid1' then return 'TankOne' end
            if u == 'raid20' then return 'DruidTwenty' end
            if u == 'party4' then return 'PartyDruid' end
            return u
        end
        UnitClass = function(u)
            if u == 'raid1' then return 'Warrior', 'WARRIOR' end
            return 'Druid', 'DRUID'
        end
        local spells = {
            [20484] = { name = 'Rebirth', iconID = 136080 },
            [871]   = { name = 'Shield Wall', iconID = 132362 },
            [29166] = { name = 'Innervate', iconID = 136048 },
        }
        C_Spell = { GetSpellInfo = function(id) return spells[id] end }
        UIParent = {}
        local function makeDummy()
            local d = { _shown = true, _scripts = {} }
            local mt = {
                __index = function(self, k)
                    if k == 'IsShown' then return function() return self._shown end end
                    if k == 'Show' then return function() self._shown = true end end
                    if k == 'Hide' then
                        return function()
                            self._shown = false
                            if self._scripts.OnHide then self._scripts.OnHide(self) end
                        end
                    end
                    if k == 'SetScript' then
                        return function(_, name, fn) self._scripts[name] = fn end
                    end
                    if k == 'GetScript' then
                        return function(_, name) return self._scripts[name] end
                    end
                    if k == 'CreateFontString' or k == 'CreateTexture' or k == 'CreateFrame' then
                        return function() return makeDummy() end
                    end
                    if k == 'GetPoint' then return function() return 'TOPRIGHT', nil, 'TOPRIGHT', -260, -180 end end
                    if k == 'GetStringWidth' then return function() return 40 end end
                    if k == 'GetWidth' then return function() return 180 end end
                    return function() end
                end
            }
            return setmetatable(d, mt)
        end
        CreateFrame = function(_, name)
            if name ~= nil then _globalFrameNames[#_globalFrameNames + 1] = name end
            local f = {
                _shown = false,
                _events = {},
                _unitEvents = {},
                _scripts = {},
                RegisterEvent = function(self, ev) self._events[ev] = true end,
                UnregisterEvent = function(self, ev)
                    self._events[ev] = nil
                    self._unitEvents[ev] = nil
                end,
                RegisterUnitEvent = function(self, ev, u1, u2)
                    -- Mirror WoW API: replaces previous unit filter list for the event
                    self._unitEvents[ev] = { u1, u2 }
                    self._events[ev] = nil
                end,
                SetScript = function(self, script, fn) self._scripts[script] = fn end,
                GetScript = function(self, script) return self._scripts[script] end,
                Show = function(self) self._shown = true end,
                Hide = function(self)
                    self._shown = false
                    if self._scripts.OnHide then self._scripts.OnHide(self) end
                end,
                IsShown = function(self) return self._shown end,
                CreateFontString = function() return makeDummy() end,
                CreateTexture = function() return makeDummy() end,
                GetPoint = function() return 'TOPRIGHT', nil, 'TOPRIGHT', -260, -180 end,
                GetStringWidth = function() return 40 end,
                GetWidth = function() return 180 end,
            }
            setmetatable(f, { __index = function() return function() end end })
            _createdFrames[#_createdFrames + 1] = f
            return f
        end
        OldKraken = {
            DB = { settings = {} },
            events = {},
            On = function(self, name, fn) self.events[name] = fn end,
            Translate = function(t) return t end,
            UIStyle = { Colors = { brandGold = {0.88, 0.69, 0.32}, panelEdge = {0.16, 0.21, 0.29, 1} } },
        }
    """)
    lua.execute((ROOT / "RaidCooldowns.lua").read_text(encoding="utf-8"))
    return lua


def test_event_registration_and_preview_lifecycle():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            rc:Initialize()
            local evFrame = _createdFrames[1]
            assert(evFrame ~= nil, 'eventFrame must be created')

            -- Disabled by default: UNIT_SPELLCAST_SUCCEEDED must NOT be registered
            assert(evFrame._events.UNIT_SPELLCAST_SUCCEEDED == nil, 'must stay unregistered while disabled')
            assert(evFrame._unitEvents.UNIT_SPELLCAST_SUCCEEDED == nil, 'must not use RegisterUnitEvent overwrite loop')

            -- Sample preview must NOT mutate cfg.enabled or register live cast tracking
            assert(rc:ShowSample('20') == true, 'ShowSample(20) ok')
            assert(rc:IsEnabled() == false, 'ShowSample must not persist cfg.enabled = true')
            assert(rc._sampleShown == true, '_sampleShown set during preview')
            assert(#_globalFrameNames == 0, 'must not create named global frame')
            assert(evFrame._events.UNIT_SPELLCAST_SUCCEEDED == nil, 'preview must not register live casts')

            local widget = _createdFrames[2]
            assert(widget and widget:IsShown(), 'preview widget shown')
            assert(widget:GetScript('OnUpdate') ~= nil, 'OnUpdate active while sample timers tick')

            -- Live cast during preview must be ignored
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid20', nil, 20484)
            assert(rc:GetActiveTimers()['DruidTwenty:rebirth'] == nil, 'live cast ignored during sample')

            -- Entering a real raid while preview is open clears demo timers and hides (still disabled)
            _inRaid = true
            _groupMembers = 20
            evFrame._scripts.OnEvent(evFrame, 'GROUP_ROSTER_UPDATE')
            assert(rc._sampleShown == false, 'preview flag cleared on real raid')
            assert(next(rc:GetActiveTimers()) == nil, 'demo timers cleared on real raid')
            assert(not widget:IsShown(), 'widget hides when disabled after leaving preview')
            assert(widget:GetScript('OnUpdate') == nil, 'OnUpdate cleared on hide')

            -- Enable tracking in real raid: uses RegisterEvent (not RegisterUnitEvent)
            assert(rc:Show() == true, 'Show() ok')
            assert(rc:IsEnabled() == true, 'cfg.enabled is now true')
            assert(evFrame._events.UNIT_SPELLCAST_SUCCEEDED == true, 'RegisterEvent used for all units')
            assert(evFrame._unitEvents.UNIT_SPELLCAST_SUCCEEDED == nil, 'RegisterUnitEvent must not be used')

            -- Verify multiple units tracked simultaneously + non-group units ignored
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'player', nil, 29166)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid1', nil, 871)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid20', nil, 20484)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'party4', nil, 29166)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'target', nil, 871)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid1target', nil, 871)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid41', nil, 871)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'nameplate1', nil, 871)

            local t = rc:GetActiveTimers()
            assert(t['Leader:innervate'] ~= nil, 'player tracked')
            assert(t['TankOne:shield_wall'] ~= nil, 'raid1 tracked')
            assert(t['DruidTwenty:rebirth'] ~= nil, 'raid20 tracked')
            assert(t['PartyDruid:innervate'] ~= nil, 'party4 tracked')
            assert(t['target:shield_wall'] == nil, 'target ignored')
            assert(t['raid1target:shield_wall'] == nil, 'raid1target ignored')
            assert(t['raid41:shield_wall'] == nil, 'raid41 ignored')
            assert(t['nameplate1:shield_wall'] == nil, 'nameplate1 ignored')

            -- Hide unregisters cast event and clears OnUpdate
            assert(rc:Hide() == true, 'Hide() ok')
            assert(evFrame._events.UNIT_SPELLCAST_SUCCEEDED == nil, 'Hide unregisters UNIT_SPELLCAST_SUCCEEDED')
            assert(widget:GetScript('OnUpdate') == nil, 'OnHide clears OnUpdate')
            return true
        end)()
    """)
    assert res is True


def test_toc_and_rules():
    toc = (ROOT / "OldKraken.toc").read_text(encoding="utf-8")
    src = (ROOT / "RaidCooldowns.lua").read_text(encoding="utf-8")
    roster = (ROOT / "GuildRoster.lua").read_text(encoding="utf-8")
    locale = (ROOT / "Locale.lua").read_text(encoding="utf-8")

    assert "RaidCooldowns.lua" in toc, "RaidCooldowns.lua must be listed in OldKraken.toc"
    assert (ROOT / "RaidCooldowns.lua").exists(), "RaidCooldowns.lua must exist"
    assert "CombatLogGetCurrentEventInfo" not in src, "must not call removed CombatLogGetCurrentEventInfo"
    assert "UnitGroupRolesAssigned" not in src, "must not use UnitGroupRolesAssigned"
    assert "OldKrakenRaidCooldownsFrame" not in src, "must not create global frame name"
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
    test_event_registration_and_preview_lifecycle()
    print("RaidCooldowns MVP checks passed")
