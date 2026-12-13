from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_runtime(local_version='0.5.4'):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._local_version = local_version
    lua.execute('''
        local listeners = {}
        local chatPrints = {}
        local inCombat = false
        local inGuild = true
        frames = {}

        OldKraken = {
            name = 'OldKraken',
            version = _local_version,
            UIStyle = {
                Colors = {
                    brandGold = {0.88, 0.69, 0.32, 1},
                    mutedText = {0.6, 0.6, 0.6},
                    white = {1, 1, 1},
                    window = {0.025, 0.035, 0.055},
                    panel = {0.055, 0.07, 0.095},
                    panelEdge = {0.2, 0.25, 0.3},
                },
                Font = function() end,
                Window = function() end,
                Panel = function() end,
                Button = function(b, text) if text and b.SetText then b:SetText(text) end end,
                Input = function(editBox, options)
                    assert(type(editBox) == 'table' and (options == nil or type(options) == 'table'), 'UIStyle.Input expects (editBox, options)')
                end,
                EmblemPath = function() return 'Interface\\\\AddOns\\\\OldKraken\\\\Media\\\\OldKrakenEmblem.tga' end,
                ApplySelection = function() end,
            },
        }
        function OldKraken:On(event, fn)
            listeners[event] = listeners[event] or {}
            listeners[event][#listeners[event] + 1] = fn
        end
        function OldKraken:Fire(event, ...)
            for _, fn in ipairs(listeners[event] or {}) do fn(...) end
        end
        function OldKraken:Print(msg) chatPrints[#chatPrints + 1] = msg end
        function OldKraken:PrintError(msg) chatPrints[#chatPrints + 1] = msg end
        function OldKraken.GetGuildDisplayName() return 'Old Kraken' end

        function GetChatPrints() return chatPrints end
        function ClearChatPrints() chatPrints = {} end
        function SetCombat(v) inCombat = v end
        function InCombatLockdown() return inCombat end
        function IsInGuild() return inGuild end
        function GetGuildInfo() return 'Old Kraken' end
        function GetRealmName() return 'Forever' end
        function UnitName() return 'Tester', 'Player' end
        function GetServerTime() return 1700000000 end
        function GetTime() return 100 end
        function ReloadUI() end
        function IsControlKeyDown() return false end

        C_AddOns = { GetAddOnMetadata = function() return _local_version end }
        C_ChatInfo = { RegisterAddonMessagePrefix = function() return true end }
        C_Timer = { NewTicker = function() end }
        UIParent = {}
        UISpecialFrames = {}
        StaticPopupDialogs = {}
        OldKrakenDB = {}

        local function makeObj()
            local o = { shown = false, enabled = true, text = '', scripts = {}, events = {} }
            local mt = {
                __index = function(t, k)
                    if k == 'Show' then return function(s) s.shown = true end
                    elseif k == 'Hide' then return function(s) s.shown = false end
                    elseif k == 'SetShown' then return function(s, v) s.shown = v and true or false end
                    elseif k == 'IsShown' then return function(s) return s.shown == true end
                    elseif k == 'SetText' then return function(s, v) s.text = v end
                    elseif k == 'GetText' then return function(s) return s.text end
                    elseif k == 'SetEnabled' then return function(s, v) s.enabled = v and true or false end
                    elseif k == 'RegisterEvent' then return function(s, ev) s.events[ev] = true end
                    elseif k == 'SetScript' then return function(s, name, fn) s.scripts[name] = fn end
                    elseif k == 'HookScript' then return function(s, name, fn) s.scripts[name] = fn end
                    elseif k == 'GetFontString' then return function() return makeObj() end
                    elseif k == 'CreateFontString' then return function() return makeObj() end
                    elseif k == 'CreateTexture' then return function() return makeObj() end
                    elseif k == 'GetFrameLevel' then return function() return 1 end
                    else
                        local fn = function() return makeObj() end
                        t[k] = fn
                        return fn
                    end
                end
            }
            return setmetatable(o, mt)
        end

        function CreateFrame(_, name)
            local f = makeObj()
            if name then _G[name] = f end
            frames[#frames + 1] = f
            return f
        end
    ''')
    for name in ('Database.lua', 'Locale.lua', 'UIHub.lua', 'Communication.lua'):
        lua.execute((ROOT / name).read_text(encoding='utf-8'))
    lua.execute('''
        -- Historical Gate behavior is configured explicitly by each test. The
        -- production release defaults are covered by the dedicated statics test.
        OldKraken.Communication.COMPATIBILITY_GATE_ENABLED = false
        OldKraken.Communication.GATE_RECEIVER_ENABLED = true
        OldKraken.Communication.GATE_PUBLISHER_ENABLED = false
        OldKraken.Communication.MIN_SUPPORTED_VERSION = nil
        OldKraken.Database.Initialize()
        OldKraken.InitializeLocale(OldKraken.DB)
        OldKraken:Fire('INITIALIZED', OldKraken.DB)
    ''')
    return lua


# 1. Absent roster versions -> nil newest, hidden header indicator, no chat prints
lua = make_runtime('0.5.4')
lua.execute('''
    local comm = OldKraken.Communication
    local hub = OldKraken.UIHub
    hub:ShowPage('settings')
    assert(comm:GetNewestKnownVersion() == nil)
    assert(not hub.versionButton:IsShown(), 'Header indicator must be hidden when no versions are known')
    assert(#GetChatPrints() == 0)
''')

# 2. Stable ignores prerelease (alpha/beta/rc) and unknown/invalid versions
lua.execute('''
    local comm = OldKraken.Communication
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5-alpha.1', 'GUILD', 'Alpha-Player')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5-beta.2', 'GUILD', 'Beta-Player')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5-rc.1', 'GUILD', 'Rc-Player')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^unknown', 'GUILD', 'Bad-Player')
    assert(comm:GetNewestKnownVersion() == nil, 'Stable local version must ignore prereleases and invalid versions')
    assert(not OldKraken.UIHub.versionButton:IsShown())
    assert(#GetChatPrints() == 0)
''')

# 3. Newer stable (including numeric 0.5.10 > 0.5.5) triggers 1 chat print and shows indicator
lua.execute('''
    local comm = OldKraken.Communication
    local hub = OldKraken.UIHub
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5', 'GUILD', 'PeerA')
    assert(comm:GetNewestKnownVersion() == '0.5.5')
    assert(#GetChatPrints() == 1, 'First newer version in session must notify once')
    assert(hub.versionButton:IsShown(), 'Header indicator must show when newer stable version is known')

    -- Repeated presence for same version does not duplicate chat print
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5', 'GUILD', 'PeerB')
    assert(#GetChatPrints() == 1)

    -- Numeric comparison: 0.5.10 > 0.5.5
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.10', 'GUILD', 'PeerC')
    assert(comm:GetNewestKnownVersion() == '0.5.10')
    assert(#GetChatPrints() == 2, 'Higher version in same session may notify once')
''')

# 4. /reload (isInitialLogin=false, isReloadingUi=true) does NOT re-notify;
#    new login (isInitialLogin=true, isReloadingUi=false) DOES notify again!
lua.execute('''
    ClearChatPrints()
    for _, f in ipairs(frames) do
        if f.events.PLAYER_ENTERING_WORLD and f.scripts.OnEvent then
            f.scripts.OnEvent(f, 'PLAYER_ENTERING_WORLD', false, true)
        end
    end
    assert(#GetChatPrints() == 0, '/reload must NOT repeat version chat notification')

    for _, f in ipairs(frames) do
        if f.events.PLAYER_ENTERING_WORLD and f.scripts.OnEvent then
            f.scripts.OnEvent(f, 'PLAYER_ENTERING_WORLD', true, false)
        end
    end
    assert(#GetChatPrints() == 1, 'New login session must notify again until updated')
''')

# 5. Clicking header indicator opens non-modal CurseForge box with exact URL
lua.execute('''
    local hub = OldKraken.UIHub
    hub.versionButton.scripts.OnClick(hub.versionButton)
    assert(hub.updateBox and hub.updateBox:IsShown(), 'Update link box must open on click')
    assert(hub.updateBox.input:GetText() == 'https://www.curseforge.com/wow/addons/old-kraken')
''')

# 6. Independent settings toggles disable indicator and chat notifications separately
lua.execute('''
    local settings = OldKraken.DB.settings
    settings.versionIndicator = false
    OldKraken:Fire('VERSION_SETTING_CHANGED')
    assert(not OldKraken.UIHub.versionButton:IsShown(), 'Disabling indicator must hide header button')

    settings.versionChatNotifications = false
    ClearChatPrints()
    for _, f in ipairs(frames) do
        if f.events.PLAYER_ENTERING_WORLD and f.scripts.OnEvent then
            f.scripts.OnEvent(f, 'PLAYER_ENTERING_WORLD', true, false)
        end
    end
    assert(#GetChatPrints() == 0, 'Disabling chat notifications must suppress login notice')
''')

# 7. Local prerelease version ignores older stable (0.5.4) and notifies on newer stable (0.5.5)
lua_pre = make_runtime('0.5.5-alpha.1')
lua_pre.execute('''
    local comm = OldKraken.Communication
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.4', 'GUILD', 'OlderStable')
    assert(comm:GetNewestKnownVersion() == nil, 'Prerelease 0.5.5-alpha.1 must not treat 0.5.4 as newer')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5', 'GUILD', 'NewStable')
    assert(comm:GetNewestKnownVersion() == '0.5.5', '0.5.5 stable is newer than 0.5.5-alpha.1')
''')

# 8. Combat lockdown defers chat notification until PLAYER_REGEN_ENABLED
lua_combat = make_runtime('0.5.4')
lua_combat.execute('''
    SetCombat(true)
    local comm = OldKraken.Communication
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.5', 'GUILD', 'PeerA')
    assert(#GetChatPrints() == 0, 'Must not print chat notice during combat')
    SetCombat(false)
    for _, f in ipairs(frames) do
        if f.events.PLAYER_REGEN_ENABLED and f.scripts.OnEvent then
            f.scripts.OnEvent(f, 'PLAYER_REGEN_ENABLED')
        end
    end
    assert(#GetChatPrints() == 1, 'Deferred chat notice must fire after leaving combat')
''')

# 9. Dormant Compatibility Gate: disabled by default, enabled < / == / > threshold, invalid local, ShowPage/Toggle, ShowUpdateLink, OKP^
lua_gate = make_runtime('0.5.4')
lua_gate.execute('''
    local comm, hub = OldKraken.Communication, OldKraken.UIHub
    assert(comm.COMPATIBILITY_GATE_ENABLED == false, 'Gate must be disabled by default')
    assert(comm.MIN_SUPPORTED_VERSION == nil, 'MIN_SUPPORTED_VERSION must be nil by default')
    local state0 = comm:GetCompatibilityGateState()
    assert(state0.blocked == false and state0.localVersion == '0.5.4' and state0.minVersion == nil)

    local settingsFrame = hub:ShowPage('settings')
    assert(settingsFrame and settingsFrame:IsShown(), 'Settings page must show when gate is disabled')
    assert(hub.gateOverlay and not hub.gateOverlay:IsShown(), 'Gate overlay must stay hidden when disabled')

    -- Enable gate with minVersion = '0.6.0' -> 0.5.4 < 0.6.0 must block UI
    comm.COMPATIBILITY_GATE_ENABLED = true
    comm.MIN_SUPPORTED_VERSION = '0.6.0'
    local stateBlocked = comm:GetCompatibilityGateState()
    assert(stateBlocked.blocked == true and stateBlocked.minVersion == '0.6.0')

    -- Repeat ShowPage('settings') after blocking must hide previously opened page and show gateOverlay
    hub:ShowPage('settings')
    assert(not settingsFrame:IsShown(), 'Previously shown page must be hidden when blocked')
    assert(hub.gateOverlay:IsShown(), 'Gate overlay must be shown when blocked')
    assert(hub.gateOverlay.versionsText:GetText():find('0.5.4', 1, true), 'Versions text must include local version')
    assert(hub.gateOverlay.versionsText:GetText():find('0.6.0', 1, true), 'Versions text must include min version')

    -- Register a second page and ensure ShowPage & Toggle cannot bypass gate
    local customPageCreated = false
    hub:RegisterPage('custom', 'Custom', '06', function()
        customPageCreated = true
        return CreateFrame('Frame')
    end)
    hub:ShowPage('custom')
    assert(not customPageCreated and hub.gateOverlay:IsShown(), 'Blocked ShowPage must not create/show new page')
    hub:Toggle('custom')
    assert(not hub.frame:IsShown(), 'Toggle on shown blocked frame hides frame')
    hub:Toggle('settings')
    assert(hub.frame:IsShown() and not settingsFrame:IsShown() and hub.gateOverlay:IsShown(), 'Toggle reopen must stay blocked')

    -- Update button opens existing ShowUpdateLink with CurseForge URL
    hub.gateOverlay.updateButton.scripts.OnClick(hub.gateOverlay.updateButton)
    assert(hub.updateBox and hub.updateBox:IsShown(), 'Gate update button must open updateBox')
    assert(hub.updateBox.input:GetText() == 'https://www.curseforge.com/wow/addons/old-kraken')

    -- OKP^ presence/version exchange still works while UI gate is active
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.6.0', 'GUILD', 'NewPeer')
    assert(comm:HasRosterAddon('NewPeer') and comm:GetRosterVersion('NewPeer') == '0.6.0', 'OKP^HERE^ must still work when gate is blocked')

    -- Dynamic re-check when gate is disabled again -> ShowPage hides overlay and restores UI
    comm.COMPATIBILITY_GATE_ENABLED = false
    hub:ShowPage('settings')
    assert(not hub.gateOverlay:IsShown() and settingsFrame:IsShown(), 'Re-disabling gate must restore normal UI')
''')

for local_ver, expected_blocked in (('0.6.0', False), ('0.6.1', False), ('unknown', False), ('invalid-ver', False)):
    lua_case = make_runtime(local_ver)
    lua_case.globals()._expected_blocked = expected_blocked
    lua_case.execute('''
        local comm, hub = OldKraken.Communication, OldKraken.UIHub
        comm.COMPATIBILITY_GATE_ENABLED = true
        comm.MIN_SUPPORTED_VERSION = '0.6.0'
        local st = comm:GetCompatibilityGateState()
        assert(st.blocked == _expected_blocked, 'Unexpected gate state for ' .. tostring(_local_version))
        local page = hub:ShowPage('settings')
        assert(page and page:IsShown() and not hub.gateOverlay:IsShown(), 'Allowed/invalid version must open settings without overlay')
    ''')

# 10. Alpha threshold and nil/invalid MIN_SUPPORTED_VERSION fail-open checks
lua_alpha_gate = make_runtime('0.5.8-alpha.1')
lua_alpha_gate.execute('''
    local comm, hub = OldKraken.Communication, OldKraken.UIHub
    comm.COMPATIBILITY_GATE_ENABLED = true
    comm.MIN_SUPPORTED_VERSION = nil
    assert(comm:GetCompatibilityGateState().blocked == false, 'nil MIN_SUPPORTED_VERSION must not block')
    comm.MIN_SUPPORTED_VERSION = '0.6'
    assert(comm:GetCompatibilityGateState().blocked == false, 'Invalid MIN_SUPPORTED_VERSION must not block')
    comm.MIN_SUPPORTED_VERSION = '0.5.8-alpha.2'
    assert(comm:GetCompatibilityGateState().blocked == true, '0.5.8-alpha.1 < 0.5.8-alpha.2 must block')
    hub:ShowPage('settings')
    assert(hub.gateOverlay:IsShown(), 'Gate overlay must show for alpha threshold')
''')

# 11. Hotfix version 0.5.10.1 is stable: older 0.5.10 is ignored, newer 0.5.11 is detected
lua_hotfix = make_runtime('0.5.10.1')
lua_hotfix.execute('''
    local comm = OldKraken.Communication
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.10', 'GUILD', 'OlderStable')
    assert(comm:GetNewestKnownVersion() == nil, '0.5.10 must not be newer than 0.5.10.1')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.11', 'GUILD', 'NewerStable')
    assert(comm:GetNewestKnownVersion() == '0.5.11', '0.5.11 must be newer than 0.5.10.1')
''')

# 12a. Standby mode (0.5.12): COMPATIBILITY_GATE_ENABLED = false never blocks any local version string (0.5.8..0.5.12)
for standby_ver in ('0.5.8', '0.5.9', '0.5.10', '0.5.10.1', '0.5.11', '0.5.12'):
    lua_standby = make_runtime(standby_ver)
    lua_standby.execute('''
        local comm, hub = OldKraken.Communication, OldKraken.UIHub
        assert(comm.COMPATIBILITY_GATE_ENABLED == false)
        assert(comm.MIN_SUPPORTED_VERSION == nil)

        local rosterCalls = 0
        local roster = {
            { name = 'Member-Forever', rank = 2 },
            { name = 'Officer-Forever', rank = 1 },
            { name = 'Leader-Forever', rank = 0 },
        }
        function GetNumGuildMembers() return #roster end
        function GetGuildRosterInfo(i)
            rosterCalls = rosterCalls + 1
            local r = roster[i]
            if not r then return nil end
            return r.name, 'Rank', r.rank
        end

        -- 0.5.12 must not broadcast OKP^GATE^
        comm.queue = {}
        comm:OnAddonMessage(comm.PREFIX, 'OKP^QUERY', 'GUILD', 'Member-Forever')
        for _, item in ipairs(comm.queue) do
            assert(not (type(item.message) == 'string' and item.message:sub(1, 9) == 'OKP^GATE^'), 'Standby mode must not send OKP^GATE^')
        end

        -- Pre-existing stored policy in SavedVariables must not block
        OldKraken.DB.settings.compatibilityGates = {
            ['Forever\\001Old Kraken'] = { minVersion = '0.5.13', sender = 'Leader-Forever', senderRank = 0, senderVersion = '0.5.13', updatedAt = GetServerTime() }
        }
        assert(not comm:GetCompatibilityGateState().blocked, 'Pre-existing stored policy must not block in standby mode')
        assert(rosterCalls == 0, 'Standby GetCompatibilityGateState must not scan Guild Roster')

        -- Valid OKP^GATE^ from officer and GM must not block UI in standby mode
        local page = hub:ShowPage('settings')
        assert(page:IsShown() and not hub.gateOverlay:IsShown())
        comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.13', 'GUILD', 'Officer-Forever')
        comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'GUILD', 'Officer-Forever')
        comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Leader-Forever')
        comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.14', 'GUILD', 'Leader-Forever')
        assert(not comm:GetCompatibilityGateState().blocked, 'Valid OKP^GATE^ from officer/GM must not block in standby mode')
        assert(page:IsShown() and not hub.gateOverlay:IsShown())

        -- Simulate /reload (re-initialize DB + re-open Hub) with stored policy -> still unblocked
        OldKraken.Database.Initialize()
        assert(not comm:GetCompatibilityGateState().blocked, 'Reload with stored policy must not block in standby mode')

        -- Temporary unavailable Guild Roster, author demotion, and author removal -> still unblocked
        function GetNumGuildMembers() return 0 end
        assert(not comm:GetCompatibilityGateState().blocked)
        function GetNumGuildMembers() return #roster end
        roster[3].rank = 2
        assert(not comm:GetCompatibilityGateState().blocked)
        table.remove(roster, 3)
        assert(not comm:GetCompatibilityGateState().blocked)
    ''')

# 12b. Active mode (future release, COMPATIBILITY_GATE_ENABLED = true): auth, conflicts, guild scope, TTL, auto-clear, fail-safe
lua_remote_gate = make_runtime('0.5.12')
lua_remote_gate.execute('''
    local comm, hub = OldKraken.Communication, OldKraken.UIHub
    comm.COMPATIBILITY_GATE_ENABLED = true
    local now = 1700000000
    local guildName = 'Old Kraken'
    local roster = {
        { name = 'Member-Forever', rank = 2 },
        { name = 'Officer-Forever', rank = 1 },
        { name = 'Leader-Forever', rank = 0 },
    }
    function GetServerTime() return now end
    function GetGuildInfo() return guildName end
    function GetNumGuildMembers() return #roster end
    function GetGuildRosterInfo(i)
        local r = roster[i]
        if not r then return nil end
        return r.name, 'Rank', r.rank
    end

    -- Sending is disabled in 0.5.12: OKP^QUERY replies with OKP^HERE^ only, no OKP^GATE^
    comm.queue = {}
    comm:OnAddonMessage(comm.PREFIX, 'OKP^QUERY', 'GUILD', 'Member-Forever')
    local queuedGate = false
    for _, item in ipairs(comm.queue) do
        if type(item.message) == 'string' and item.message:sub(1, 9) == 'OKP^GATE^' then queuedGate = true end
    end
    assert(not queuedGate, '0.5.12 must not send OKP^GATE^')

    -- Fail-safe rejections: missing presence, mismatched presence, WHISPER channel, rank > 1, alpha sender, prerelease minVer, older/equal sender, minVer > senderVer, malformed
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'GUILD', 'Officer-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Gate without OKP^HERE^ presence must be rejected')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.12', 'GUILD', 'Officer-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'GUILD', 'Officer-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Gate with mismatched presence version must be rejected')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.13', 'GUILD', 'Officer-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'WHISPER', 'Officer-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Gate via WHISPER must be rejected')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.13', 'GUILD', 'Member-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'GUILD', 'Member-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Rank 2 member must not trigger gate')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.13-alpha.1', 'GUILD', 'Leader-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13-alpha.1^0.5.13', 'GUILD', 'Leader-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Alpha sender must not trigger gate')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.13', 'GUILD', 'Leader-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13-alpha.1', 'GUILD', 'Leader-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Prerelease minVersion must be rejected')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.12^0.5.12', 'GUILD', 'Leader-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Equal sender version must not trigger gate')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.14', 'GUILD', 'Leader-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'minVer > senderVer must be rejected')

    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^bad', 'GUILD', 'Leader-Forever')
    assert(not comm:GetCompatibilityGateState().blocked, 'Malformed OKP^GATE^ must not block')

    -- Open Hub page BEFORE gate arrives -> valid OKP^GATE^ blocks already-open UI immediately without navigation
    local page = hub:ShowPage('settings')
    assert(page:IsShown() and not hub.gateOverlay:IsShown(), 'Settings page must be open before gate arrives')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.13^0.5.13', 'GUILD', 'Officer-Forever')
    local st = comm:GetCompatibilityGateState()
    assert(st.blocked == true and st.minVersion == '0.5.13', 'Valid officer OKP^GATE^ must block 0.5.12')
    assert(not page:IsShown() and hub.gateOverlay:IsShown(), 'Already-open UIHub page must be blocked immediately')
    assert(OldKraken.DB.settings.compatibilityGates['Forever\\001Old Kraken'].minVersion == '0.5.13')

    -- Conflict resolution & GM priority:
    -- 1. Officer upgrades officer policy 0.5.13 -> 0.5.14 (higher wins within same authority), then GM lowers officer policy 0.5.14 -> 0.5.13
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Officer-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.14', 'GUILD', 'Officer-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.14')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Leader-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.13', 'GUILD', 'Leader-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.13', 'GM must be able to lower an officer-set policy')
    -- 2. Officer cannot override GM policy
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.14', 'GUILD', 'Officer-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.13', 'Officer must not override GM policy')
    -- 3. Same GM can raise and then lower their own policy
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.14', 'GUILD', 'Leader-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.14', 'Same GM must raise own policy')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.13', 'GUILD', 'Leader-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.13', 'Same GM must lower own policy')

    -- Author rank loss & GM succession:
    -- 1. When Leader-Forever loses GM rank (demoted to rank 1), stored GM policy clears fail-open
    roster[3].rank = 1
    assert(not comm:GetCompatibilityGateState().blocked, 'Demoted GM policy must clear fail-open')
    -- 2. New GM (Leader2-Forever, rank 0) sets and lowers policy
    roster[#roster + 1] = { name = 'Leader2-Forever', rank = 0 }
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Leader2-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.14', 'GUILD', 'Leader2-Forever')
    assert(comm:GetCompatibilityGateState().minVersion == '0.5.14', 'New GM must set policy')
    -- 3. Officer loses guild membership -> officer policy clears fail-open
    roster[4].rank = 1
    assert(not comm:GetCompatibilityGateState().blocked)
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.13', 'GUILD', 'Officer-Forever')
    assert(comm:GetCompatibilityGateState().blocked and comm:GetCompatibilityGateState().minVersion == '0.5.13')
    table.remove(roster, 2) -- remove Officer-Forever from guild roster
    assert(not comm:GetCompatibilityGateState().blocked, 'Removed author policy must clear fail-open')
    -- Restore Officer-Forever and Leader-Forever for remaining tests
    roster = {
        { name = 'Member-Forever', rank = 2 },
        { name = 'Officer-Forever', rank = 1 },
        { name = 'Leader-Forever', rank = 0 },
    }
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Leader-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.13', 'GUILD', 'Leader-Forever')
    assert(comm:GetCompatibilityGateState().blocked)

    -- Guild scope isolation
    guildName = 'Other Guild'
    assert(not comm:GetCompatibilityGateState().blocked, 'Gate policy must be scoped to guild')
    guildName = 'Old Kraken'
    assert(comm:GetCompatibilityGateState().blocked, 'Returning to gated guild restores block')

    -- TTL expiry (14 days) clears stale policy
    now = now + 14 * 86400 + 1
    assert(not comm:GetCompatibilityGateState().blocked, 'Expired policy must unblock UI')
    assert(OldKraken.DB.settings.compatibilityGates['Forever\\001Old Kraken'] == nil, 'Expired policy must be cleared')

    -- Auto-clear on upgrade
    comm:OnAddonMessage(comm.PREFIX, 'OKP^HERE^0.5.14', 'GUILD', 'Leader-Forever')
    comm:OnAddonMessage(comm.PREFIX, 'OKP^GATE^0.5.14^0.5.13', 'GUILD', 'Leader-Forever')
    assert(comm:GetCompatibilityGateState().blocked)
    OldKraken.version = '0.5.13'
    local _origMeta = GetAddOnMetadata
    local _origCAddOns = C_AddOns and C_AddOns.GetAddOnMetadata
    GetAddOnMetadata = function() return '0.5.13' end
    if C_AddOns then C_AddOns.GetAddOnMetadata = function() return '0.5.13' end end
    assert(not comm:GetCompatibilityGateState().blocked, 'Upgraded client must auto-unblock')
    assert(OldKraken.DB.settings.compatibilityGates['Forever\\001Old Kraken'] == nil, 'Upgraded client must clear stored policy')
    GetAddOnMetadata = _origMeta
    if C_AddOns then C_AddOns.GetAddOnMetadata = _origCAddOns end
''')

# 13. Gate publisher retries on roster availability and is throttled; only GM/officer may publish.
lua_publisher = make_runtime('0.5.15')
lua_publisher.execute('''
    local comm = OldKraken.Communication
    comm.GATE_PUBLISHER_ENABLED = true
    comm.COMPATIBILITY_GATE_ENABLED = true
    comm.MIN_SUPPORTED_VERSION = '0.5.15'
    local roster = {}
    function GetNumGuildMembers() return #roster end
    function GetGuildRosterInfo(i)
        local member = roster[i]
        if not member then return nil end
        return member.name, 'Rank', member.rank
    end

    local eventFrame
    for _, frame in ipairs(frames) do
        if frame.events.PLAYER_LOGIN and frame.events.GUILD_ROSTER_UPDATE then
            eventFrame = frame
            break
        end
    end
    assert(eventFrame and eventFrame.scripts.OnEvent, 'Communication event frame must be registered')

    -- Login happens before the guild roster is available: do not publish prematurely.
    eventFrame.scripts.OnEvent(eventFrame, 'PLAYER_LOGIN')
    local function gateCount()
        local count = 0
        for _, item in ipairs(comm.queue) do
            if type(item.message) == 'string' and item.message:sub(1, 9) == 'OKP^GATE^' then
                count = count + 1
                assert(item.message == 'OKP^GATE^0.5.15^0.5.15')
            end
        end
        return count
    end
    assert(gateCount() == 0, 'Publisher must wait until the local guild rank is available')

    -- The subsequent roster event provides the missing authorization context.
    roster = {{name = 'Tester Player-Forever', rank = 1}}
    eventFrame.scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
    assert(gateCount() == 1, 'Authorized officer must publish the gate after roster update')
    local hereIndex, gateIndex
    for i, item in ipairs(comm.queue) do
        if item.message == 'OKP^HERE^0.5.15' then hereIndex = i end
        if item.message == 'OKP^GATE^0.5.15^0.5.15' then gateIndex = i end
    end
    assert(hereIndex and gateIndex and hereIndex < gateIndex,
        'Publisher must queue its version presence before the gate policy')

    -- Repeated roster notifications inside the cooldown must not flood GUILD.
    eventFrame.scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
    assert(gateCount() == 1, 'Gate publisher cooldown must suppress duplicate broadcasts')

    -- A regular member cannot publish, even when force bypasses the cooldown.
    roster[1].rank = 2
    comm.lastGatePublish = nil
    assert(comm:PublishCompatibilityGate(true) == false, 'Rank 2 member must not publish a gate')
    assert(gateCount() == 1, 'Unauthorized publisher must not queue a gate')
''')


# The publisher also sends immediately when the guild roster is already available at login.
lua_publisher_ready = make_runtime('0.5.15')
lua_publisher_ready.execute('''
    local comm = OldKraken.Communication
    comm.GATE_PUBLISHER_ENABLED = true
    comm.COMPATIBILITY_GATE_ENABLED = true
    comm.MIN_SUPPORTED_VERSION = '0.5.15'
    function GetNumGuildMembers() return 1 end
    function GetGuildRosterInfo(i)
        if i == 1 then return 'Tester Player-Forever', 'Rank', 0 end
    end
    local eventFrame
    for _, frame in ipairs(frames) do
        if frame.events.PLAYER_LOGIN and frame.scripts.OnEvent then eventFrame = frame; break end
    end
    assert(eventFrame, 'Communication login event frame must exist')
    eventFrame.scripts.OnEvent(eventFrame, 'PLAYER_LOGIN')
    local count = 0
    for _, item in ipairs(comm.queue) do
        if type(item.message) == 'string' and item.message:sub(1, 9) == 'OKP^GATE^' then count = count + 1 end
    end
    assert(count == 1, 'Authorized GM must publish the gate during login when roster is ready')
    local hereIndex, gateIndex
    for i, item in ipairs(comm.queue) do
        if item.message == 'OKP^HERE^0.5.15' then hereIndex = i end
        if item.message == 'OKP^GATE^0.5.15^0.5.15' then gateIndex = i end
    end
    assert(hereIndex and gateIndex and hereIndex < gateIndex,
        'Login publisher must queue version presence before the gate policy')
''')
print('Version awareness checks passed')
