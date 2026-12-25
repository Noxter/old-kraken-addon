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
                    if k == 'SetText' then return function(_, txt) self._text = txt end end
                    if k == 'GetText' then return function() return self._text end end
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
            assert(OldKraken.events.READY == nil, 'must not subscribe to nonexistent READY event')
            assert(type(OldKraken.events.INITIALIZED) == 'function', 'must subscribe to INITIALIZED')
            OldKraken.events.INITIALIZED()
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

            local widget = _createdFrames[3]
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
            local selfFrame = _createdFrames[2]
            assert(selfFrame ~= nil, 'selfCastFrame must be created')
            -- eventFrame skips player when selfCastFrame is active (no double processing)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'player', nil, 29166)
            assert(rc:GetActiveTimers()['Leader:innervate'] == nil, 'eventFrame must skip player when selfCastFrame handles it')
            selfFrame._scripts.OnEvent(selfFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'player', nil, 29166)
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


def test_talent_filtering():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local specs = {
                DiscPriest = { name = 'Discipline', points = '31/20/0' },
                ShadowPriest = { name = 'Shadow', points = '13/0/38' },
                RestoShaman = { name = 'Restoration', points = '0/11/40' },
                HybridShaman = { name = 'Elemental', points = '35/0/16' },
                EleShaman = { name = 'Elemental', points = '31/5/15' },
                BalanceDruid = { name = 'Balance', points = '31/0/20' },
                FuryWar = { name = 'Fury', points = '17/34/0' },
                ProtWar = { name = 'Protection', points = '11/5/35' },
            }
            OldKraken.Communication = {
                GetRosterSpec = function(_, name) return specs[name] end,
            }
            local knownSelf = { [10060] = false }
            IsPlayerSpell = function(id) return knownSelf[id] == true end

            local roster = {
                { 'SelfPriest', 'PRIEST' },
                { 'DiscPriest', 'PRIEST' },
                { 'ShadowPriest', 'PRIEST' },
                { 'MysteryPriest', 'PRIEST' },
                { 'RestoShaman', 'SHAMAN' },
                { 'HybridShaman', 'SHAMAN' },
                { 'EleShaman', 'SHAMAN' },
                { 'BalanceDruid', 'DRUID' },
                { 'FuryWar', 'WARRIOR' },
                { 'ProtWar', 'WARRIOR' },
                { 'LockOne', 'WARLOCK' },
            }
            _inRaid = true
            _groupMembers = #roster
            UnitName = function(u)
                if u == 'player' then return 'SelfPriest' end
                local i = tonumber(tostring(u):match('^raid(%d+)$'))
                return i and roster[i] and roster[i][1] or nil
            end
            UnitClass = function(u)
                if u == 'player' then return 'Priest', 'PRIEST' end
                local i = tonumber(tostring(u):match('^raid(%d+)$'))
                local cf = i and roster[i] and roster[i][2] or nil
                return cf, cf
            end
            GetRaidRosterInfo = function(i)
                local m = roster[i]
                if not m then return nil end
                return m[1], 0, 1, 60, m[2], m[2]
            end

            OldKraken.events.INITIALIZED()
            rc:Show()
            local widget = _createdFrames[3]
            assert(widget and widget:IsShown(), 'widget shown')
            rc:ToggleLayout() -- columns mode

            local function collectShownNames()
                local out = {}
                for _, f in ipairs(_createdFrames) do
                    if type(f.nameLbl) == 'table' and type(f.nameLbl.GetText) == 'function' and f.IsShown and f:IsShown() then
                        local n = f.nameLbl:GetText()
                        if n and n ~= '' then
                            out[n] = (out[n] or 0) + 1
                        end
                    end
                end
                return out
            end

            local shown = collectShownNames()
            assert(shown.SelfPriest == nil, 'Shadow player must not show Power Infusion')
            assert(shown.ShadowPriest == nil, 'ShadowPriest (13/0/38) must not show Power Infusion')
            assert(shown.MysteryPriest == nil, 'Unknown Priest must not show Power Infusion before cast')
            assert(shown.DiscPriest == 1, 'DiscPriest (31/20/0) must show Power Infusion')
            assert(shown.RestoShaman == 1, 'RestoShaman (0/11/40) must show Mana Tide')
            assert(shown.HybridShaman == 1, 'HybridShaman (35/0/16) must show Mana Tide on Forever (16pt)')
            assert(shown.EleShaman == nil, 'EleShaman (31/5/15) must not show Mana Tide (below 16pt)')
            assert(shown.BalanceDruid == 3, 'BalanceDruid always shows baseline Rebirth + Innervate + Tranquility')
            assert(shown.FuryWar == 2, 'FuryWar (17/34/0) shows SW + CS, not Last Stand')
            assert(shown.ProtWar == 3, 'ProtWar (11/5/35) shows SW + LS + CS')
            assert(shown.LockOne == 1, 'Warlock always shows baseline Soulstone')

            -- Casting a talent spell confirms it for MysteryPriest
            assert(rc:RecordCast('raid4', 10060, 'MysteryPriest', 'PRIEST') == true, 'PI cast recorded')
            shown = collectShownNames()
            assert(shown.MysteryPriest == 1, 'MysteryPriest now tracked after real cast')

            -- ROSTER_ADDON_CHANGED refreshes when ShadowPriest respecs to Disc
            specs.ShadowPriest = { name = 'Discipline', points = '31/20/0' }
            OldKraken.events.ROSTER_ADDON_CHANGED()
            shown = collectShownNames()
            assert(shown.ShadowPriest == 1, 'Respecced Disc priest appears after ROSTER_ADDON_CHANGED')

            -- Confirmed talent key is invalidated when a player changes spec and loses the talent (without calling Reset)
            specs.MysteryPriest = { name = 'Discipline', points = '31/20/0' }
            OldKraken.events.ROSTER_ADDON_CHANGED() -- establishes baseline spec points
            _now = 1000 -- expire the earlier PI timer so only confirmedTalentKeys/spec decides visibility
            specs.MysteryPriest = { name = 'Shadow', points = '13/0/38' }
            OldKraken.events.ROSTER_ADDON_CHANGED() -- respec invalidates confirmedTalentKeys for MysteryPriest
            shown = collectShownNames()
            assert(shown.MysteryPriest == nil, 'Respecced MysteryPriest must not keep stale PI confirmation')
            return true
        end)()
    """)
    assert res is True


def test_secret_values_ignored():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local secretMarker = 999999
            issecretvalue = function(v) return v == secretMarker or v == 'secret_unit' end
            OldKraken.events.INITIALIZED()
            rc:Show()
            local evFrame = _createdFrames[1]
            assert(rc:RecordCast('raid3', secretMarker, 'ShamanOne', 'SHAMAN') == false, 'secret spellId must be ignored safely')
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'raid3', nil, secretMarker)
            evFrame._scripts.OnEvent(evFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'secret_unit', nil, 16190)
            assert(next(rc:GetActiveTimers()) == nil, 'no timers created from secret values')
            return true
        end)()
    """)
    assert res is True


def test_rcd_sync():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local sent = {}
            local allowSend = true
            OldKraken.Communication = {
                SendProtocol = function(_, kind, payload)
                    if not allowSend then return false, 'transport unavailable' end
                    sent[#sent + 1] = { kind = kind, payload = payload }
                    return true
                end,
            }
            -- Solo cast must NOT broadcast
            _inRaid = false
            _isInGroup = false
            assert(rc:RecordCast('player', 29166) == true, 'solo player cast recorded')
            assert(#sent == 0, 'solo cast must not send RCD')

            -- In raid: broadcasts RCD once (1s dedup)
            _inRaid = true
            _isInGroup = true
            _groupMembers = 3
            GetRaidRosterInfo = function(i)
                if i == 1 then return 'Leader', 2, 1, 60, 'Druid', 'DRUID' end
                if i == 2 then return 'TankOne', 0, 1, 60, 'Warrior', 'WARRIOR' end
                if i == 3 then return 'ShamanThree', 0, 4, 60, 'Shaman', 'SHAMAN' end
                return nil
            end
            _now = 200
            assert(rc:RecordCast('player', 29166) == true, 'raid player cast recorded')
            assert(rc:RecordCast('player', 29166) == true, 'duplicate player cast within 1s')
            assert(#sent == 1, 'must dedup RCD within 1s')
            assert(sent[1].kind == 'RCD' and sent[1].payload == 'innervate^360', 'valid RCD payload')

            -- Receiving valid RCD from raid3 starts timer even if raid3 spellId was secret
            assert(rc:ReceiveSync('ShamanThree-Realm', nil, 'mana_tide^300') == true, 'valid remote RCD accepted')
            local st = rc:GetActiveTimers()['ShamanThree:mana_tide']
            assert(st and st.classFile == 'SHAMAN' and st.cd == 300 and st.expiresAt == 500, 'remote Mana Tide tracked')

            -- Semantic inbound dedup: replayed RCD within 2s must not push expiresAt
            _now = 201
            assert(rc:ReceiveSync('ShamanThree-Realm', nil, 'mana_tide^300') == false, 'duplicate RCD within 2s rejected')
            assert(rc:GetActiveTimers()['ShamanThree:mana_tide'].expiresAt == 500, 'expiresAt must remain unchanged')

            -- Out-of-range cd must be strictly rejected (not replaced with default)
            _now = 210
            assert(rc:ReceiveSync('ShamanThree', nil, 'mana_tide^5') == false, 'cd < 10 rejected')
            assert(rc:ReceiveSync('ShamanThree', nil, 'mana_tide^99999') == false, 'cd > 7200 rejected')
            assert(rc:ReceiveSync('ShamanThree', nil, 'mana_tide^abc') == false, 'non-numeric cd rejected')

            -- Receiving invalid/malformed/unknown RCD rejected safely
            assert(rc:ReceiveSync('ShamanThree', nil, 'unknown_spell^300') == false, 'unknown spellKey rejected')
            assert(rc:ReceiveSync('ShamanThree', nil, 'badpayload') == false, 'malformed payload rejected')
            assert(rc:ReceiveSync('', nil, 'mana_tide^300') == false, 'empty sender rejected')
            -- Sender not present in current raid/party roster must be rejected strictly
            assert(rc:ReceiveSync('Stranger-Realm', nil, 'mana_tide^300') == false, 'unknown sender outside roster rejected')
            assert(rc:GetActiveTimers()['Stranger:mana_tide'] == nil, 'no timer created for unknown sender')
            return true
        end)()
    """)
    assert res is True


def test_filter_popup_and_toggle():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local sent = {}
            local allowSend = true
            OldKraken.Communication = {
                SendProtocol = function(_, kind, payload)
                    if not allowSend then return false, 'transport unavailable' end
                    sent[#sent + 1] = { kind = kind, payload = payload }
                    return true
                end,
            }
            _inRaid = true
            _isInGroup = true
            _groupMembers = 2
            GetRaidRosterInfo = function(i)
                if i == 1 then return 'DruidOne', 2, 1, 60, 'Druid', 'DRUID' end
                if i == 2 then return 'LockOne', 0, 1, 60, 'Warlock', 'WARLOCK' end
                return nil
            end
            UnitName = function(u)
                if u == 'player' then return 'DruidOne' end
                return nil
            end
            UnitClass = function(u)
                if u == 'player' then return 'Druid', 'DRUID' end
                return nil
            end

            OldKraken.events.INITIALIZED()
            rc:Show()
            assert(rc:IsSpellTracked('innervate') == true, 'default tracked')
            assert(rc:SetSpellTracked('innervate', false) == true, 'disable innervate')
            assert(rc:IsSpellTracked('innervate') == false, 'innervate now disabled')
            assert(rc:SetSpellTracked('unknown_key', false) == false, 'unknown key rejected')

            -- Even when locally hidden, player cast STILL records and broadcasts RCD to raid
            assert(rc:RecordCast('player', 29166) == true, 'hidden player cast still recorded')
            assert(rc:GetActiveTimers()['DruidOne:innervate'] ~= nil, 'timer preserved while hidden')
            assert(#sent == 1 and sent[1].kind == 'RCD' and sent[1].payload == 'innervate^360', 'RCD still broadcast')

            -- SetAllSpellsTracked(false/true)
            assert(rc:SetAllSpellsTracked(false) == true, 'disable all')
            assert(rc:IsSpellTracked('soulstone') == false, 'soulstone disabled')
            assert(rc:SetAllSpellsTracked(true) == true, 'enable all')
            assert(rc:IsSpellTracked('innervate') == true and rc:IsSpellTracked('soulstone') == true, 'all re-enabled')

            -- Filter popup lifecycle
            local beforePop = #_createdFrames
            assert(rc:ToggleFilter() == true, 'open filter popup')
            local pop = _createdFrames[beforePop + 1]
            assert(pop and pop:IsShown(), 'filter popup shown')
            assert(rc:ToggleFilter() == true, 'close filter popup')
            assert(not pop:IsShown(), 'filter popup hidden')
            assert(rc:ShowFilter() == true and pop:IsShown(), 're-open filter popup')
            assert(rc:Hide() == true and not pop:IsShown(), 'hiding widget closes filter popup')
            return true
        end)()
    """)
    assert res is True


def test_real_cooldown_duration():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local sent = {}
            local allowSend = true
            OldKraken.Communication = {
                SendProtocol = function(_, kind, payload)
                    if not allowSend then return false, 'transport unavailable' end
                    sent[#sent + 1] = { kind = kind, payload = payload }
                    return true
                end,
            }
            _inRaid = true
            _isInGroup = true
            _groupMembers = 1
            _now = 100
            local cdInfo = { duration = 180 } -- e.g., Forever Last Stand 3m instead of Classic 8m
            C_Spell.GetSpellCooldown = function(id)
                if id == 12975 then return cdInfo end
                return nil
            end
            assert(rc:RecordCast('player', 12975) == true, 'Last Stand recorded')
            local t = rc:GetActiveTimers()['Leader:last_stand']
            assert(t and t.cd == 180 and t.expiresAt == 280, 'uses real 180s cooldown duration')
            assert(#sent == 1 and sent[1].payload == 'last_stand^180', 'broadcasts real 180s cooldown')

            -- Deferred C_Timer.After path: initial cast reads GCD (1.5s -> fallback), 0.05s later reads real 240s
            local timers = {}
            C_Timer = { After = function(_, fn) timers[#timers + 1] = fn end }
            cdInfo = { duration = 1.5 }
            _now = 200
            assert(rc:RecordCast('player', 12975) == true, 'deferred Last Stand recorded')
            cdInfo = { duration = 240 }
            assert(#timers == 1, 'schedules 0.05s cooldown read')
            timers[1]()
            t = rc:GetActiveTimers()['Leader:last_stand']
            assert(t and t.cd == 240 and t.expiresAt == 440, 'updates local timer to real 240s cooldown')
            assert(#sent == 2 and sent[2].payload == 'last_stand^240', 'broadcasts real 240s cooldown')

            -- Secret duration falls back cleanly to def.cd
            local secretDur = 555
            issecretvalue = function(v) return v == secretDur end
            cdInfo = { duration = secretDur }
            C_Timer = nil
            _now = 300
            assert(rc:RecordCast('player', 12975) == true, 'secret duration cast recorded')
            t = rc:GetActiveTimers()['Leader:last_stand']
            assert(t and t.cd == 480 and t.expiresAt == 780, 'secret duration falls back to def.cd')

            -- Stale deferred callback must NOT overwrite a newer timer entry for the same key
            issecretvalue = nil
            local staleTimers = {}
            C_Timer = { After = function(_, fn) staleTimers[#staleTimers + 1] = fn end }
            cdInfo = { duration = 180 }
            _now = 400
            assert(rc:RecordCast('player', 12975) == true, 'first cast schedules deferred read')
            local firstCb = staleTimers[1]
            local sentBefore = #sent
            _now = 405
            cdInfo = { duration = 300 }
            assert(rc:RecordCast('player', 12975) == true, 'replacement cast creates new timer entry')
            firstCb() -- stale callback from first cast must be ignored
            t = rc:GetActiveTimers()['Leader:last_stand']
            assert(t and t.cd == 300 and t.expiresAt == 705, 'stale callback must not overwrite newer timer')
            assert(#sent == sentBefore, 'stale callback must not broadcast')
            return true
        end)()
    """)
    assert res is True


def test_rcdk_exact_talents():
    lua = make_event_env()
    res = lua.eval("""
        (function()
            local rc = OldKraken.RaidCooldowns
            local sent = {}
            local allowSend = true
            OldKraken.Communication = {
                SendProtocol = function(_, kind, payload)
                    if not allowSend then return false, 'transport unavailable' end
                    sent[#sent + 1] = { kind = kind, payload = payload }
                    return true
                end,
                GetRosterSpec = function(_, name)
                    if name == 'DiscNoPI' then return { name = 'Discipline', points = '31/20/0' } end
                    if name == 'DiscWithPI' then return { name = 'Discipline', points = '31/20/0' } end
                    return nil
                end,
            }
            local knownSelf = { [12975] = true, [16190] = false, [10060] = false }
            IsPlayerSpell = function(id) return knownSelf[id] == true end
            local roster = {
                { 'ProtSelf', 'WARRIOR' },
                { 'DiscNoPI', 'PRIEST' },
                { 'DiscWithPI', 'PRIEST' },
            }
            _inRaid = true
            _isInGroup = true
            _groupMembers = #roster
            _now = 100
            UnitName = function(u)
                if u == 'player' then return 'ProtSelf' end
                local i = tonumber(tostring(u):match('^raid(%d+)$'))
                return i and roster[i] and roster[i][1] or nil
            end
            UnitClass = function(u)
                if u == 'player' then return 'Warrior', 'WARRIOR' end
                local i = tonumber(tostring(u):match('^raid(%d+)$'))
                local cf = i and roster[i] and roster[i][2] or nil
                return cf, cf
            end
            GetRaidRosterInfo = function(i)
                local m = roster[i]
                if not m then return nil end
                return m[1], 0, 1, 60, m[2], m[2]
            end

            OldKraken.events.INITIALIZED()
            -- Reset throttle state and test failed initial send -> immediate retry succeeds
            rc:Reset()
            sent = {}
            allowSend = false
            _now = 100
            OldKraken.events.ROSTER_ADDON_CHANGED()
            assert(#sent == 0, 'failed send must not consume throttle window')
            allowSend = true
            _now = 102
            OldKraken.events.ROSTER_ADDON_CHANGED()
            assert(#sent == 1 and sent[1].kind == 'RCDK' and sent[1].payload == 'last_stand', 'retries and broadcasts exact known talent CDs after failed send')
            -- Same payload within 10s AFTER a successful send is throttled
            _now = 105
            OldKraken.events.ROSTER_ADDON_CHANGED()
            assert(#sent == 1, 'identical RCDK throttled within 10s')

            rc:Show()
            rc:ToggleLayout() -- columns
            local function collectShownNames()
                local out = {}
                for _, f in ipairs(_createdFrames) do
                    if type(f.nameLbl) == 'table' and type(f.nameLbl.GetText) == 'function' and f.IsShown and f:IsShown() then
                        local n = f.nameLbl:GetText()
                        if n and n ~= '' then out[n] = (out[n] or 0) + 1 end
                    end
                end
                return out
            end

            -- Before RCDK: heuristic shows PI for both DiscNoPI and DiscWithPI
            local shown = collectShownNames()
            assert(shown.DiscNoPI == 1 and shown.DiscWithPI == 1, 'fallback heuristic before RCDK')

            -- Exact RCDK beats points heuristic
            assert(rc:ReceiveKnownSync('DiscNoPI-Realm', nil, '-') == true, 'RCDK none accepted')
            assert(rc:ReceiveKnownSync('DiscWithPI-Realm', nil, 'power_infusion') == true, 'RCDK PI accepted')
            shown = collectShownNames()
            assert(shown.DiscNoPI == nil, 'exact RCDK hides PI even with 31 Disc points')
            assert(shown.DiscWithPI == 1, 'exact RCDK shows PI when actually learned')

            -- Validation: reject unknown sender, baseline spell, malformed key
            assert(rc:ReceiveKnownSync('Stranger-Realm', nil, 'power_infusion') == false, 'unknown sender rejected')
            assert(rc:ReceiveKnownSync('DiscNoPI', nil, 'innervate') == false, 'non-talent key rejected')
            assert(rc:ReceiveKnownSync('DiscNoPI', nil, 'bad_key') == false, 'unknown key rejected')
            return true
        end)()
    """)
    assert res is True


if __name__ == "__main__":
    test_toc_and_rules()
    test_record_cast_base_and_alt_rank()
    test_event_registration_and_preview_lifecycle()
    test_talent_filtering()
    test_secret_values_ignored()
    test_rcd_sync()
    test_filter_popup_and_toggle()
    test_real_cooldown_duration()
    test_rcdk_exact_talents()
    print("RaidCooldowns MVP checks passed")
