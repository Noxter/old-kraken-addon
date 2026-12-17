import runpy
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parent.parent


def test_lfg_board_model_and_ui():
    lua = runpy.run_path(str(ROOT / 'tests/test_ui_smoke.py'))['lua']
    lua.execute(r"""
    local Finder = OldKraken.GroupFinder
    local ui = OldKrakenGroupFinderFrame

    local sent = {}
    local origSend = Finder.send
    Finder.send = function(kind, payload, target)
        sent[#sent + 1] = { kind = kind, payload = payload, target = target }
        return true
    end

    -- 1. PublishLfg validation: rejects empty roles, empty dungeons, and raid 'ubrs'; accepts 'lbrs'
    local ok, err = Finder:PublishLfg({'lbrs'}, {tank = false, healer = false, dps = false})
    assert(not ok and err == 'roles')
    ok, err = Finder:PublishLfg({}, {tank = true})
    assert(not ok and err == 'dungeons')
    ok, err = Finder:PublishLfg({'ubrs'}, {tank = true})
    assert(not ok and err == 'dungeons', 'ubrs raid must be rejected')

    ok, card = Finder:PublishLfg({'lbrs', 'strat-live'}, {tank = true, healer = true}, 60, 'PALADIN')
    assert(ok and type(card) == 'table' and card.rev >= 1)
    assert(sent[#sent].kind == 'LFGPUB')

    -- 2. ReceiveLfg: owner-authoritative & tombstone anti-resurrection
    assert(not Finder:ReceiveLfg('Spoofer', Finder._pack({'Peer', '1', '60', 'MAGE', 'D', 'lbrs'})))
    assert(Finder:ReceiveLfg('Peer', Finder._pack({'Peer', '1', '60', 'MAGE', 'D', 'lbrs'})))
    assert(Finder.lfgCards['Peer'] and Finder.lfgCards['Peer'].level == 60)
    assert(not Finder:ReceiveLfg('Peer', Finder._pack({'Peer', '1', '59', 'MAGE', 'D', 'brd'})))
    assert(Finder:ReceiveLfgCancel('Peer', Finder._pack({'Peer', '2'})))
    assert(Finder.lfgCards['Peer'] == nil)
    assert(not Finder:ReceiveLfg('Peer', Finder._pack({'Peer', '2', '60', 'MAGE', 'D', 'lbrs'})))

    -- 3. OnQuery / SyncStep only broadcasts own LFG card, never remote cards
    assert(Finder:ReceiveLfg('OtherPeer', Finder._pack({'OtherPeer', '1', '58', 'WARRIOR', 'T', 'brd'})))
    local beforeSyncCount = #sent
    Finder:OnQuery()
    while next(Finder.syncPending) or (Finder.lfgSyncPending and next(Finder.lfgSyncPending)) or next(Finder.decisionSync) do
        assert(Finder:SyncStep())
    end
    local lfgSyncSent = 0
    for i = beforeSyncCount + 1, #sent do
        if sent[i].kind == 'LFGSYNC' then
            lfgSyncSent = lfgSyncSent + 1
            local f = Finder._unpackFields(sent[i].payload, 6)
            assert(f[1] == Finder.identity, 'SyncStep must only send own LFG card')
        end
    end
    assert(lfgSyncSent == 1)

    -- 4. UI Tab order: 'lfg' is 1st in SegmentedTabs
    assert(ui.tabs[1].key == 'lfg', 'Шукають групу must be first tab')
    assert(ui.tabs[2].key == 'all')
    ui.tabBar.tabs.lfg.scripts.OnClick()
    assert(ui.lfgView:IsShown())
    assert(ui.lfgEditButton:IsShown() and not ui.lfgOpenButton:IsShown())

    -- 5. Modal opens for edit
    ui.openLfgModal()
    assert(ui.lfgModal:IsShown())
    ui.lfgModal:Hide()

    -- 6. Offline removal: immediate delete when confirmed offline
    function GetNumGuildMembers() return 1 end
    function GetGuildRosterInfo(i)
        if i == 1 then return 'OtherPeer', 'Member', 3, 58, 'Warrior', 'Tanaris', '', '', false end
    end
    OldKraken.listeners.GROUP_FINDER_CHANGED()
    assert(Finder.lfgCards['OtherPeer'] == nil, 'Offline peer LFG card must be deleted immediately')

    -- 7. Whisper invite priority: own active group dungeon -> filter -> candidate's dungeon
    -- Also verify creating a group automatically closes own active LFG card with 1 notice
    assert(Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'PALADIN'))
    assert(Finder.lfgCards[Finder.identity] ~= nil)
    local createNotices = {}
    local origPrint = OldKraken.Print
    OldKraken.Print = function(_, msg) createNotices[#createNotices + 1] = msg end
    assert(Finder:ReceiveLfg('TargetGuy', Finder._pack({'TargetGuy', '1', '60', 'PRIEST', 'H', 'scholo,lbrs'})))
    local whisperedTo, openedChat
    function ChatFrame_SendTell(target) whisperedTo = target end
    function ChatEdit_GetActiveWindow()
        return { SetText = function(_, msg) openedChat = msg end }
    end
    local okGrp = Finder:Create('BRD run', 'dungeon', '', 5, 52, 60, 'tank', 'brd')
    assert(okGrp)
    assert(Finder.lfgCards[Finder.identity] == nil, 'Creating a group must close own active LFG card')
    assert(#createNotices == 1 and createNotices[1]:find('створили власну групу', 1, true))
    OldKraken.Print = origPrint
    ui.tabBar.tabs.lfg.scripts.OnClick()
    local invited = false
    for _, row in ipairs(ui.lfgRows or {}) do
        if type(row.card) == 'table' and row.card.owner == 'TargetGuy' and row.inviteBtn then
            row.inviteBtn.scripts.OnClick()
            invited = true
        end
    end
    assert(invited and whisperedTo == 'TargetGuy' and openedChat and openedChat:find('Привіт!') and openedChat:find('Глибини Чорної гори', 1, true),
        'Invite whisper did not use own group dungeon: ' .. tostring(openedChat))

    Finder.send = origSend
    print('LFG Board (§57) UI & model tests passed')
    """)


def test_lfg_cancel_queue_failure_and_retry():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    OldKraken = { name = 'OldKraken', Translate = function(t) return t end }
    GetTime = function() return 1000 end
    GetServerTime = function() return 1700000000 end
    UnitGetAvailableRoles = function() return true, true, true end
    """)
    lua.execute((ROOT / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua.execute(r"""
    local Finder = OldKraken.GroupFinder
    local sent = {}
    local allowSend = true
    Finder:Initialize('Hero', function(kind, payload, target)
        if not allowSend then return false end
        sent[#sent + 1] = { kind = kind, payload = payload, target = target }
        return true
    end)

    -- 1. CancelLfg when queue is full retains lfgCancelPending and retries in SyncStep
    local ok, card = Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'WARRIOR')
    assert(ok and card.rev == 1)
    allowSend = false
    local cancelled = Finder:CancelLfg('manual')
    assert(cancelled == true)
    assert(Finder.lfgCards['Hero'] == nil)
    assert(Finder.lfgTombstones['Hero'] and Finder.lfgTombstones['Hero'].rev == 2)
    assert(Finder.lfgCancelPending == 2)
    assert(Finder:SyncStep() == false, 'SyncStep must return false while LFGCAN send fails')
    assert(Finder.lfgCancelPending == 2)

    allowSend = true
    assert(Finder:SyncStep() == true, 'SyncStep must retry LFGCAN and succeed when queue recovers')
    assert(Finder.lfgCancelPending == nil)
    assert(#sent == 2 and sent[2].kind == 'LFGCAN')
    local f = Finder._unpackFields(sent[2].payload, 2)
    assert(f[1] == 'Hero' and tonumber(f[2]) == 2)

    -- Subsequent SyncStep must not resend LFGCAN
    assert(Finder:SyncStep() == true)
    assert(#sent == 2)

    -- 2. Re-publishing after a failed CancelLfg clears stale lfgCancelPending
    ok, card = Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'WARRIOR')
    assert(ok and card.rev == 3)
    allowSend = false
    assert(Finder:CancelLfg('manual') == true)
    assert(Finder.lfgCancelPending == 4)
    allowSend = true
    ok, card = Finder:PublishLfg({'brd'}, {tank = true}, 60, 'WARRIOR')
    assert(ok and card.rev == 5)
    assert(Finder.lfgCancelPending == nil)
    assert(Finder:SyncStep() == true)
    assert(sent[#sent].kind == 'LFGPUB', 'Stale LFGCAN must not be sent after re-publish')
    print('LFG Board (§57) cancel retry tests passed')
    """)


def test_lfg_board_integration_lifecycle():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    local listeners = {}
    local sentProto = {}
    local printed = {}
    OldKraken = {
        name = 'OldKraken',
        version = '0.5.18-alpha.1',
        DB = {
            schemaVersion = 7,
            settings = { groupFinderNotifications = true },
            groupFinder = {},
        },
        Translate = function(t) return t end,
        On = function(_, ev, fn) listeners[ev] = fn end,
        Fire = function(_, ev, ...) if listeners[ev] then listeners[ev](...) end end,
        Print = function(_, msg) printed[#printed + 1] = msg end,
        PrintError = function(_, msg) printed[#printed + 1] = msg end,
    }
    OldKraken.Database = { GetRealmScope = function() return 'Forever' end }
    OldKraken.ActivityCatalog = {
        dungeon = { { value = 'lbrs', label = 'Нижній пік Чорної гори (LBRS)', min = 55, max = 60 } },
        raid = { { value = 'ubrs', label = 'Верхній пік Чорної гори (UBRS)', min = 58, max = 60 } },
    }
    OldKraken.Communication = {
        handlers = {},
        RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
        SendProtocol = function(self, kind, payload, target)
            sentProto[#sentProto + 1] = { kind = kind, payload = payload, target = target }
            return true
        end,
    }
    C_Timer = { After = function(_, fn) end, NewTicker = function(_, fn) return { Cancel = function() end } end }
    C_GuildInfo = { GuildRoster = function() end }
    GetTime = function() return 1000 end
    GetServerTime = function() return 1700000000 end
    GetRealmName = function() return 'Forever' end
    GetGuildInfo = function() return 'OldKrakenGuild' end
    UnitName = function(u) if u == 'player' then return 'Hero' end end
    UnitLevel = function() return 60 end
    UnitClass = function() return 'Warrior', 'WARRIOR' end
    IsInGroup = function() return false end
    IsInRaid = function() return false end
    GetNumGroupMembers = function() return 0 end
    local integFrame
    CreateFrame = function()
        local f = { scripts = {}, events = {} }
        function f:RegisterEvent(ev)
            self.events[ev] = true
            if ev == 'PLAYER_ENTERING_WORLD' then integFrame = f end
        end
        function f:SetScript(k, fn) self.scripts[k] = fn end
        return f
    end
    _G._getIntegFrame = function() return integFrame end
    _G._testSent = sentProto
    _G._testPrinted = printed
    _G._allowSend = true
    OldKraken.Communication.SendProtocol = function(self, kind, payload, target)
        if not _G._allowSend then return false, 'queue full' end
        sentProto[#sentProto + 1] = { kind = kind, payload = payload, target = target }
        return true
    end
    """)
    for fname in ('GroupFinder.lua', 'GroupFinderIntegration.lua'):
        lua.execute((ROOT / fname).read_text(encoding='utf-8'))

    lua.execute(r"""
    local Finder = OldKraken.GroupFinder
    local integFrame
    -- Capture the integration frame by hooking Connect
    assert(Finder:Connect())
    assert(Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'WARRIOR'))
    assert(Finder.lfgCards['Hero'] ~= nil)

    -- 1. /reload (isInitialLogin=false, isReloadingUi=true) keeps active LFG silently
    local integFrame = _G._getIntegFrame()
    assert(integFrame and type(integFrame.scripts.OnEvent) == 'function')
    local beforeReloadSent = #_testSent
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', false, true)
    assert(Finder.lfgCards['Hero'] ~= nil, '/reload must keep active LFG card')
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(type(saved) == 'table' and type(saved.lfg) == 'table' and saved.lfg.dungeons[1] == 'lbrs')
    assert(#_testSent == beforeReloadSent, '/reload must not send LFGCAN')

    -- 2. Group join cancels LFG once with single chat notice
    function IsInGroup() return true end
    function GetNumGroupMembers() return 2 end
    function UnitName(u) if u == 'player' then return 'Hero' elseif u == 'party1' then return 'Mate' end end
    Finder:SyncPartyNow()
    assert(Finder.lfgCards['Hero'] == nil)
    assert(saved.lfg == nil)
    assert(#_testPrinted == 1 and _testPrinted[1]:find('Вашу заявку на пошук групи знято', 1, true))
    assert(_testSent[#_testSent].kind == 'LFGCAN')
    -- Repeat SyncPartyNow must not print duplicate notice
    Finder:SyncPartyNow()
    assert(#_testPrinted == 1)

    print('LFG Board (§57) integration lifecycle tests passed')
    """)


def test_lfg_initial_login_cleanup_broadcast_and_peer_tombstone():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    local listeners = {}
    local sentProto = {}
    OldKraken = {
        name = 'OldKraken',
        version = '0.5.18-alpha.1',
        DB = {
            schemaVersion = 7,
            settings = { groupFinderNotifications = true },
            groupFinder = {
                ['Forever\001OldKrakenGuild\001Hero'] = {
                    lfg = {
                        owner = 'Hero',
                        level = 60,
                        classFile = 'WARRIOR',
                        roles = { tank = true, healer = false, dps = false },
                        dungeons = { 'lbrs' },
                        rev = 3,
                        updatedAt = 1699999900,
                    },
                },
            },
        },
        Translate = function(t) return t end,
        On = function(_, ev, fn) listeners[ev] = fn end,
        Fire = function(_, ev, ...) if listeners[ev] then listeners[ev](...) end end,
        Print = function() end,
        PrintError = function() end,
    }
    OldKraken.Database = { GetRealmScope = function() return 'Forever' end }
    OldKraken.ActivityCatalog = {
        dungeon = { { value = 'lbrs', label = 'Нижній пік Чорної гори (LBRS)', min = 55, max = 60 } },
    }
    _G._allowSend = false
    OldKraken.Communication = {
        handlers = {},
        RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
        SendProtocol = function(self, kind, payload, target)
            if not _G._allowSend then return false, 'transport unavailable' end
            sentProto[#sentProto + 1] = { kind = kind, payload = payload, target = target }
            return true
        end,
    }
    C_Timer = { After = function(_, fn) end, NewTicker = function(_, fn) return { Cancel = function() end } end }
    C_GuildInfo = { GuildRoster = function() end }
    GetTime = function() return 1000 end
    GetServerTime = function() return 1700000000 end
    GetRealmName = function() return 'Forever' end
    GetGuildInfo = function() return 'OldKrakenGuild' end
    UnitName = function(u) if u == 'player' then return 'Hero' end end
    UnitLevel = function() return 60 end
    UnitClass = function() return 'Warrior', 'WARRIOR' end
    IsInGroup = function() return false end
    IsInRaid = function() return false end
    GetNumGroupMembers = function() return 0 end
    local integFrame
    CreateFrame = function()
        local f = { scripts = {}, events = {} }
        function f:RegisterEvent(ev)
            self.events[ev] = true
            if ev == 'PLAYER_ENTERING_WORLD' then integFrame = f end
        end
        function f:SetScript(k, fn) self.scripts[k] = fn end
        return f
    end
    _G._getIntegFrame = function() return integFrame end
    _G._testSent = sentProto
    """)
    for fname in ('GroupFinder.lua', 'GroupFinderIntegration.lua'):
        lua.execute((ROOT / fname).read_text(encoding='utf-8'))

    lua.execute(r"""
    local Finder = OldKraken.GroupFinder
    local integFrame = _G._getIntegFrame()
    assert(integFrame and type(integFrame.scripts.OnEvent) == 'function')

    -- Initial login when transport is initially unavailable
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)
    assert(Finder.lfgCards['Hero'] == nil, 'Initial login must clear restored LFG card locally')
    assert(Finder.lfgTombstones['Hero'] and Finder.lfgTombstones['Hero'].rev == 4)
    assert(Finder.lfgCancelPending == 4, 'Failed LFGCAN on login must queue retry via lfgCancelPending')
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfg == nil and saved.lfgTombstone and saved.lfgTombstone.rev == 4)
    assert(#_testSent == 0)

    -- Transport recovers: SyncStep delivers LFGCAN
    _G._allowSend = true
    assert(Finder:SyncStep() == true)
    assert(Finder.lfgCancelPending == nil)
    assert(#_testSent == 1 and _testSent[1].kind == 'LFGCAN')
    local fields = Finder._unpackFields(_testSent[1].payload, 2)
    assert(fields[1] == 'Hero' and tonumber(fields[2]) == 4)

    -- Peer side: receives LFGCAN, removes stale card, rejects stale LFGPUB/LFGSYNC replay
    local peerLua = Finder
    assert(peerLua:ReceiveLfg('PeerHero', peerLua._pack({'PeerHero', '3', '60', 'WARRIOR', 'T', 'lbrs'})))
    assert(peerLua.lfgCards['PeerHero'] ~= nil)
    -- Non-owner cannot cancel
    assert(not peerLua:ReceiveLfgCancel('Spoofer', peerLua._pack({'PeerHero', '4'})))
    assert(peerLua.lfgCards['PeerHero'] ~= nil)
    -- Owner LFGCAN removes card and blocks stale resurrection
    assert(peerLua:ReceiveLfgCancel('PeerHero', peerLua._pack({'PeerHero', '4'})))
    assert(peerLua.lfgCards['PeerHero'] == nil)
    assert(not peerLua:ReceiveLfg('PeerHero', peerLua._pack({'PeerHero', '3', '60', 'WARRIOR', 'T', 'lbrs'})))
    assert(not peerLua:ReceiveLfg('PeerHero', peerLua._pack({'PeerHero', '4', '60', 'WARRIOR', 'T', 'lbrs'})))
    assert(peerLua.lfgCards['PeerHero'] == nil)

    print('LFG Board (§57) initial login cleanup & peer anti-resurrection tests passed')
    """)


def _make_lfg_integration_runtime(saved_db_json, allow_send=False):
    import json
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    local listeners = {}
    local sentProto = {}
    local printed = {}
    OldKraken = {
        name = 'OldKraken',
        version = '0.5.18-alpha.1',
        DB = {
            schemaVersion = 7,
            settings = { groupFinderNotifications = true },
            groupFinder = {},
        },
        Translate = function(t) return t end,
        On = function(_, ev, fn) listeners[ev] = fn end,
        Fire = function(_, ev, ...) if listeners[ev] then listeners[ev](...) end end,
        Print = function(_, msg) printed[#printed + 1] = msg end,
        PrintError = function() end,
    }
    OldKraken.Database = { GetRealmScope = function() return 'Forever' end }
    OldKraken.ActivityCatalog = {
        dungeon = { { value = 'lbrs', label = 'Нижній пік Чорної гори (LBRS)', min = 55, max = 60 } },
    }
    _G._allowSend = false
    OldKraken.Communication = {
        handlers = {},
        RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
        SendProtocol = function(self, kind, payload, target)
            if not _G._allowSend then return false, 'transport unavailable' end
            sentProto[#sentProto + 1] = { kind = kind, payload = payload, target = target }
            return true
        end,
    }
    C_Timer = { After = function(_, fn) end, NewTicker = function(_, fn) return { Cancel = function() end } end }
    C_GuildInfo = { GuildRoster = function() end }
    GetTime = function() return 1000 end
    GetServerTime = function() return 1700000000 end
    GetRealmName = function() return 'Forever' end
    GetGuildInfo = function() return 'OldKrakenGuild' end
    UnitName = function(u) if u == 'player' then return 'Hero' end end
    UnitLevel = function() return 60 end
    UnitClass = function() return 'Warrior', 'WARRIOR' end
    IsInGroup = function() return false end
    IsInRaid = function() return false end
    GetNumGroupMembers = function() return 0 end
    local integFrame
    CreateFrame = function()
        local f = { scripts = {}, events = {} }
        function f:RegisterEvent(ev)
            self.events[ev] = true
            if ev == 'PLAYER_ENTERING_WORLD' then integFrame = f end
        end
        function f:SetScript(k, fn) self.scripts[k] = fn end
        return f
    end
    _G._getIntegFrame = function() return integFrame end
    _G._testSent = sentProto
    _G._testPrinted = printed
    """)
    lua.globals()._G._allowSend = allow_send
    # Populate SavedVariables from JSON snapshot to simulate true process restart
    saved_gf = json.loads(saved_db_json)
    lua.execute("local data = ...; OldKraken.DB.groupFinder = data", lua.table_from({}))
    def to_lua(val):
        if isinstance(val, dict):
            t = lua.table()
            for k, v in val.items():
                t[k] = to_lua(v)
            return t
        elif isinstance(val, list):
            t = lua.table()
            for i, v in enumerate(val, 1):
                t[i] = to_lua(v)
            return t
        return val
    lua.globals().OldKraken.DB.groupFinder = to_lua(saved_gf)
    for fname in ('GroupFinder.lua', 'GroupFinderIntegration.lua'):
        lua.execute((ROOT / fname).read_text(encoding='utf-8'))
    return lua


def _export_gf_db(lua):
    import json
    def to_py(val):
        if hasattr(val, 'keys'):
            keys = list(val.keys())
            if keys and all(isinstance(k, int) for k in keys) and keys == list(range(1, len(keys) + 1)):
                return [to_py(val[k]) for k in keys]
            return {k: to_py(val[k]) for k in keys}
        return val
    return json.dumps(to_py(lua.globals().OldKraken.DB.groupFinder))


def test_lfg_durable_cancel_pending_across_restart():
    import json
    # Boot 1: publish LFG, then cancel while queue is saturated/unavailable
    boot1 = _make_lfg_integration_runtime(json.dumps({}), allow_send=True)
    boot1.execute(r"""
    local Finder = OldKraken.GroupFinder
    assert(Finder:Connect())
    assert(Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'WARRIOR'))
    assert(Finder.lfgCards['Hero'] ~= nil)

    _G._allowSend = false
    assert(Finder:CancelLfg() == true)
    assert(Finder.lfgCards['Hero'] == nil)
    assert(Finder.lfgTombstones['Hero'] and Finder.lfgTombstones['Hero'].rev == 2)
    assert(Finder.lfgCancelPending == 2)

    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfg == nil)
    assert(saved.lfgTombstone and saved.lfgTombstone.rev == 2)
    assert(saved.lfgCancelPending == 2, 'lfgCancelPending must be persisted in SavedVariables')
    """)
    persisted_after_boot1 = _export_gf_db(boot1)

    # Boot 2: fresh LuaRuntime from SavedVariables; initial login while queue still down, then recovery
    boot2 = _make_lfg_integration_runtime(persisted_after_boot1, allow_send=False)
    boot2.execute(r"""
    local Finder = OldKraken.GroupFinder
    OldKraken:Fire('INITIALIZED')
    local integFrame = _G._getIntegFrame()
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)

    assert(Finder.lfgCards['Hero'] == nil)
    assert(Finder.lfgTombstones['Hero'] and Finder.lfgTombstones['Hero'].rev == 2)
    assert(Finder.lfgCancelPending == 2, 'lfgCancelPending must be restored after restart')
    assert(#_testSent == 0)

    -- Queue recovers: SyncStep enqueues LFGCAN and clears durable pending state
    _G._allowSend = true
    assert(Finder:SyncStep() == true)
    assert(Finder.lfgCancelPending == nil)
    assert(#_testSent == 1 and _testSent[1].kind == 'LFGCAN')
    local fields = Finder._unpackFields(_testSent[1].payload, 2)
    assert(fields[1] == 'Hero' and tonumber(fields[2]) == 2)

    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfgCancelPending == nil, 'Durable pending must be cleared after successful enqueue')
    """)
    persisted_after_boot2 = _export_gf_db(boot2)

    # Boot 3: next normal login must NOT re-broadcast LFGCAN
    boot3 = _make_lfg_integration_runtime(persisted_after_boot2, allow_send=True)
    boot3.execute(r"""
    local Finder = OldKraken.GroupFinder
    OldKraken:Fire('INITIALIZED')
    local integFrame = _G._getIntegFrame()
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)
    assert(Finder.lfgCancelPending == nil)
    assert(Finder:SyncStep() == true)
    assert(#_testSent == 0, 'Normal login after successful LFGCAN enqueue must not re-broadcast')
    """)

    # Offline cancel must NOT persist lfgCancelPending or retry after restart
    boot_offline = _make_lfg_integration_runtime(json.dumps({}), allow_send=True)
    boot_offline.execute(r"""
    local Finder = OldKraken.GroupFinder
    assert(Finder:Connect())
    assert(Finder:PublishLfg({'lbrs'}, {tank = true}, 60, 'WARRIOR'))
    assert(Finder:CancelLfg('offline') == true)
    assert(Finder.lfgCancelPending == nil)
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfgCancelPending == nil)
    """)
    boot_offline2 = _make_lfg_integration_runtime(_export_gf_db(boot_offline), allow_send=True)
    boot_offline2.execute(r"""
    local Finder = OldKraken.GroupFinder
    OldKraken:Fire('INITIALIZED')
    local integFrame = _G._getIntegFrame()
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)
    assert(Finder.lfgCancelPending == nil)
    assert(Finder:SyncStep() == true)
    assert(#_testSent == 0)
    """)

    # Initial login cleanup fails to enqueue LFGCAN -> restart -> queue recovers -> clears durable pending
    init_fail_db = json.dumps({
        'Forever\001OldKrakenGuild\001Hero': {
            'lfg': {
                'owner': 'Hero',
                'level': 60,
                'classFile': 'WARRIOR',
                'roles': {'tank': True, 'healer': False, 'dps': False},
                'dungeons': ['lbrs'],
                'rev': 5,
                'updatedAt': 1699999900,
            }
        }
    })
    boot_init1 = _make_lfg_integration_runtime(init_fail_db, allow_send=False)
    boot_init1.execute(r"""
    local Finder = OldKraken.GroupFinder
    local integFrame = _G._getIntegFrame()
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)
    assert(Finder.lfgCards['Hero'] == nil)
    assert(Finder.lfgTombstones['Hero'] and Finder.lfgTombstones['Hero'].rev == 6)
    assert(Finder.lfgCancelPending == 6)
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfg == nil and saved.lfgCancelPending == 6)
    """)
    boot_init2 = _make_lfg_integration_runtime(_export_gf_db(boot_init1), allow_send=False)
    boot_init2.execute(r"""
    local Finder = OldKraken.GroupFinder
    OldKraken:Fire('INITIALIZED')
    local integFrame = _G._getIntegFrame()
    integFrame.scripts.OnEvent(integFrame, 'PLAYER_ENTERING_WORLD', true, false)
    assert(Finder.lfgCancelPending == 6)
    assert(#_testSent == 0)
    _G._allowSend = true
    assert(Finder:SyncStep() == true)
    assert(Finder.lfgCancelPending == nil)
    assert(#_testSent == 1 and _testSent[1].kind == 'LFGCAN')
    local fields = Finder._unpackFields(_testSent[1].payload, 2)
    assert(fields[1] == 'Hero' and tonumber(fields[2]) == 6)
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(saved.lfgCancelPending == nil)
    """)

    print('LFG Board (§57) durable cancel pending across restart tests passed')


if __name__ == '__main__':
    test_lfg_board_model_and_ui()
    test_lfg_cancel_queue_failure_and_retry()
    test_lfg_board_integration_lifecycle()
    test_lfg_initial_login_cleanup_broadcast_and_peer_tombstone()
    test_lfg_durable_cancel_pending_across_restart()
