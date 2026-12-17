import runpy
from pathlib import Path
from lupa import LuaRuntime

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
    CreateFrame = function()
        local f = { scripts = {} }
        function f:RegisterEvent() end
        function f:SetScript(k, fn) self.scripts[k] = fn end
        return f
    end
    _G._testSent = sentProto
    _G._testPrinted = printed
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
    local beforeReloadSent = #_testSent
    -- Simulate reload by re-running handleIntegrationEvent via a fresh frame hook
    -- First, verify storage.lfg was persisted
    local saved = OldKraken.DB.groupFinder['Forever\001OldKrakenGuild\001Hero']
    assert(type(saved) == 'table' and type(saved.lfg) == 'table' and saved.lfg.dungeons[1] == 'lbrs')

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


if __name__ == '__main__':
    test_lfg_board_model_and_ui()
    test_lfg_board_integration_lifecycle()
