from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
LOCALE = (ROOT / 'Locale.lua').read_text(encoding='utf-8')
ROSTER = (ROOT / 'GuildRoster.lua').read_text(encoding='utf-8')


def setup_env(lang='ukUA'):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._lang = lang
    lua.execute('''
        frames = {}
        listeners = {}
        dropdownItems = {}
        uninviteCalls = {}
        macroExecutions = {}
        canGuildRemoveVal = true
        canGuildPromoteVal = true
        canGuildDemoteVal = true
        guildRankNames = { 'GM', 'Officer', 'Alt', 'Member', 'Rank 4', 'Rank 5', 'Rank 6', 'Initiate' }
        inCombatLockdown = false
        useGuildUninvite = true
        function InCombatLockdown() return inCombatLockdown end
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Officer One', 'Officer', 1, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' },
            { 'Alt Two', 'Alt', 2, 60, 'Маг', 'Dalaran', '', '', true, nil, 'MAGE' },
            { 'Member Three', 'Member', 3, 60, 'Жрець', 'Ironforge', '', '', true, nil, 'PRIEST' },
            { 'Member Seven', 'Initiate', 7, 20, 'Розбійник', 'Elwynn', '', '', false, nil, 'ROGUE' },
            { 'SyncAlt A', 'Member', 3, 60, 'Мисливець', 'Stormwind', '', '', true, nil, 'HUNTER' },
            { 'SyncAlt B', 'Member', 4, 60, 'Друїд', 'Stormwind', '', '', false, nil, 'DRUID' },
            { 'SyncAlt Protected', 'Officer', 1, 60, 'Шаман', 'Orgrimmar', '', '', true, nil, 'SHAMAN' },
        }
        altGroups = {
            ['Member Three'] = {
                main = 'Member Three',
                members = { 'Member Three', 'SyncAlt A', 'SyncAlt B', 'SyncAlt Protected', 'MissingAlt' },
            },
        }
        function UnitName(unit)
            if unit == 'player' then return 'Self', 'Player' end
            return 'Self'
        end
        function GetRealmName() return 'Evermoon' end
        function IsInGuild() return true end
        function GetNumGuildMembers() return #rosterMembers end
        function GetGuildRosterInfo(i)
            local m = rosterMembers[i]
            if not m then return nil end
            return unpack(m, 1, 11)
        end
        function GetGuildRosterLastOnline() return 0, 0, 1, 2 end
        function GetServerTime() return 1700000000 end
        function CanGuildRemove() return canGuildRemoveVal end
        function CanGuildPromote() return canGuildPromoteVal end
        function CanGuildDemote() return canGuildDemoteVal end
        function GuildControlGetNumRanks() return #guildRankNames end
        function GuildControlGetRankName(index) return guildRankNames[index] end
        function GuildUninvite(name)
            uninviteCalls[#uninviteCalls + 1] = name
        end
        C_GuildInfo = { GuildRoster = function() end }
        RAID_CLASS_COLORS = {
            MAGE = { r = 0.25, g = 0.78, b = 0.92 },
            WARRIOR = { r = 0.78, g = 0.61, b = 0.43 },
            PALADIN = { r = 0.96, g = 0.55, b = 0.73 },
            PRIEST = { r = 1.0, g = 1.0, b = 1.0 },
            ROGUE = { r = 1.0, g = 0.96, b = 0.41 },
            HUNTER = { r = 0.67, g = 0.83, b = 0.45 },
            DRUID = { r = 1.0, g = 0.49, b = 0.04 },
            SHAMAN = { r = 0.0, g = 0.44, b = 0.87 },
        }
        UIDropDownMenu_SetWidth = function() end
        UIDropDownMenu_SetText = function() end
        UIDropDownMenu_JustifyText = function() end
        UIDropDownMenu_Initialize = function(f, fn) f._init = fn end
        UIDropDownMenu_CreateInfo = function() return {} end
        UIDropDownMenu_AddButton = function(item) dropdownItems[#dropdownItems + 1] = item end
        function ToggleDropDownMenu(_, _, f)
            dropdownItems = {}
            if f._init then f._init(f, 1) end
        end
        function CloseDropDownMenus() end
        UISpecialFrames = {}
        SlashCmdList = {}

        local function makeFrame(kind, name, parent, template)
            local f = setmetatable({
                kind = kind, name = name, parent = parent, template = template,
                shown = true, enabled = true, alpha = 1, level = 1,
                scripts = {}, events = {}, children = {}, attributes = {}, vscroll = 0,
            }, { __index = function(_, k) if type(k) == 'string' and k:match('^%u') then return function() end end end })
            function f:SetAttribute(k, v)
                assert(not inCombatLockdown, 'SetAttribute must not be called during InCombatLockdown')
                self.attributes[k] = v
            end
            function f:GetAttribute(k) return self.attributes[k] end
            function f:SetSize(w, h) self.w = w; self.h = h end
            function f:SetWidth(w) self.w = w end
            function f:SetHeight(h) self.h = h end
            function f:GetWidth() return self.w or 800 end
            function f:GetHeight() return self.h or 440 end
            function f:SetPoint() end
            function f:ClearAllPoints() end
            function f:SetAllPoints() end
            function f:SetFrameStrata() end
            function f:SetFrameLevel(l) self.level = l end
            function f:GetFrameLevel() return self.level or 1 end
            function f:EnableMouse() end
            function f:RegisterForClicks(...) self.clicks = {...} end
            function f:RegisterEvent(ev) self.events[ev] = true end
            function f:SetScript(k, fn) self.scripts[k] = fn end
            function f:GetScript(k) return self.scripts[k] end
            function f:SetText(t) self.text = t end
            function f:GetText() return self.text or '' end
            function f:SetTextColor(r, g, b) self.color = {r, g, b} end
            function f:SetJustifyH() end
            function f:SetWordWrap() end
            function f:SetAutoFocus() end
            function f:SetTextInsets() end
            function f:SetMaxLetters() end
            function f:SetScrollChild() end
            function f:Enable() self.enabled = true end
            function f:Disable() self.enabled = false end
            function f:SetAlpha(a) self.alpha = a end
            function f:Show() self.shown = true end
            function f:Hide()
                local wasShown = self.shown
                self.shown = false
                if wasShown and self.scripts.OnHide then self.scripts.OnHide(self) end
            end
            function f:SetShown(v)
                if v == true then self:Show() else self:Hide() end
            end
            function f:IsShown() return self.shown end
            function f:IsVisible() return self.shown end
            function f:SetVerticalScroll(v) self.vscroll = v end
            function f:GetVerticalScroll() return self.vscroll end
            function f:SetHighlightTexture() end
            function f:SetTexture(tex) self.texture = tex end
            function f:SetColorTexture() end
            function f:CreateTexture() return makeFrame('Texture', nil, self) end
            function f:CreateFontString() return makeFrame('FontString', nil, self) end
            if kind == 'Frame' and name then
                f.TitleText = makeFrame('FontString', nil, f)
            end
            return f
        end

        function CreateFrame(kind, name, parent, template)
            local f = makeFrame(kind, name, parent, template)
            if name then _G[name] = f end
            frames[#frames + 1] = f
            return f
        end

        function clickSecureButton(btn, mouseButton)
            assert(btn:GetAttribute('useOnKeyDown') == false, 'secure action must run on registered LeftButtonUp event')
            assert(btn.scripts.OnClick == nil, 'SecureActionButton OnClick must not be overwritten')
            if btn.scripts.PreClick then
                btn.scripts.PreClick(btn, mouseButton or 'LeftButton', false)
            end
            local actType = btn:GetAttribute('type')
            local macro = btn:GetAttribute('macrotext')
            if actType == 'macro' and type(macro) == 'string' then
                macroExecutions[#macroExecutions + 1] = macro
                if macro:sub(1, 9) == '/gremove ' then
                    GuildUninvite(macro:sub(10))
                else
                    for line in macro:gmatch('[^\\n]+') do
                        local command, targetName = line:match('^/(%a+) (.+)$')
                        if command == 'gpromote' or command == 'gdemote' then
                            for _, member in ipairs(rosterMembers) do
                                if member[1] == targetName then
                                    member[3] = member[3] + (command == 'gpromote' and -1 or 1)
                                    member[2] = guildRankNames[member[3] + 1]
                                end
                            end
                        end
                    end
                end
            end
            if btn.scripts.PostClick then
                btn.scripts.PostClick(btn, mouseButton or 'LeftButton', false)
            end
        end

        OldKraken = {
            DB = { settings = { language = _lang, roster = { search = '', status = 'all', class = 'ALL', sort = 'name', ascending = true } } },
            UIStyle = {
                Colors = { brandGold = {0.88,0.69,0.32}, mutedText = {0.63,0.67,0.73}, text = {0.93,0.94,0.96}, divider = {0.2,0.2,0.2,0.8}, sel = {0.1,0.14,0.3,1} },
                Window = function() end,
                Button = function(btn, variant) if btn then btn._variant = variant end end,
                Input = function() end,
                Dropdown = function() end,
                Panel = function() end,
                Font = function() end,
                Chip = function(parent, text)
                    local c = makeFrame('Button', nil, parent)
                    c.label = c:CreateFontString()
                    function c:SetLabel(v) self.label:SetText(v or '') end
                    c:SetLabel(text)
                    return c
                end,
            },
            GuildRosterAlts = {
                GetMemberGroup = function(_, name)
                    return altGroups[name]
                end,
            },
            Communication = {
                RequestRosterPresence = function() end,
            },
            On = function(_, ev, fn) listeners[ev] = fn end,
            Fire = function(_, ev, ...) if listeners[ev] then listeners[ev](...) end end,
            Print = function() end,
            PrintError = function() end,
            InvitePlayer = function() end,
        }
    ''')
    lua.execute(LOCALE)
    lua.execute('OldKraken.InitializeLocale(OldKraken.DB)')
    lua.execute(ROSTER)
    return lua


def test_rank_matrix_and_native_gate():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        local function setMyRank(rank)
            rosterMembers[1][3] = rank
            R:Load()
        end

        -- Rank 0 (GM): can kick 1..7, not self, not rank 0
        setMyRank(0)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 0 }))
        assert(not R:CanKickMember({ name = 'Other GM', rankIndex = 0 }))
        for r = 1, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'GM should kick rank ' .. r)
        end

        -- Rank 1: can kick 2..7, not 0, 1, self
        setMyRank(1)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 1 }))
        assert(not R:CanKickMember({ name = 'GM', rankIndex = 0 }))
        assert(not R:CanKickMember({ name = 'Peer', rankIndex = 1 }))
        for r = 2, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 1 should kick rank ' .. r)
        end

        -- Rank 2: can kick 3..7, not 0, 1, 2, self
        setMyRank(2)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 2 }))
        for r = 0, 2 do
            assert(not R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 2 must not kick rank ' .. r)
        end
        for r = 3, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 2 should kick rank ' .. r)
        end

        -- Ranks 3..7: can kick nobody
        for myR = 3, 7 do
            setMyRank(myR)
            for tR = 0, 7 do
                assert(not R:CanKickMember({ name = 'Target ' .. tR, rankIndex = tR }), 'Rank ' .. myR .. ' must not kick ' .. tR)
            end
        end

        -- Native CanGuildRemove gate: only boolean true allows
        setMyRank(0)
        for _, badVal in ipairs({ false, nil, 1, 0, 'true' }) do
            canGuildRemoveVal = badVal
            assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }))
        end
        local origCanRemove = CanGuildRemove
        CanGuildRemove = nil
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }))
        CanGuildRemove = origCanRemove
        canGuildRemoveVal = true

        -- Invalid member objects
        assert(not R:CanKickMember(nil))
        assert(not R:CanKickMember({}))
        assert(not R:CanKickMember({ name = '', rankIndex = 3 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = nil }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = -1 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 8 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 1.5 }))
    ''')


def test_unknown_rank_in_load():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Unknown/invalid rankIndex in GetGuildRosterInfo must NOT become 0
        rosterMembers[1][3] = nil
        rosterMembers[2][3] = 'invalid'
        rosterMembers[3][3] = 9
        R:Load()
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }), 'unknown myRankIndex must deny')

        -- Valid myRank = 0, but target loaded with nil rankIndex must remain nil and deny
        rosterMembers[1][3] = 0
        R:Load()
        local rf
        for _, f in ipairs(frames) do if f.profilePanel then rf = f; break end end
        local officerRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Officer One' then officerRow = f; break end
        end
        assert(officerRow ~= nil and officerRow.member.rankIndex == nil, 'invalid rankIndex must not coerce to 0')
        assert(not R:CanKickMember(officerRow.member))
    ''')


def test_ui_entry_points_and_english_locale():
    lua = setup_env(lang='enUS')
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local rf
        for _, f in ipairs(frames) do if f.profilePanel then rf = f; break end end
        local p = rf.profilePanel
        assert(p.kickButton._variant == 'danger')
        assert(p.kickButton.text == 'Remove from guild')

        -- Right-click menu for kickable member (rank 3 when myRank = 0)
        local targetRow, selfRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' then
                if f.member.name == 'Member Three' then targetRow = f end
                if f.member.name == 'Self Player' then selfRow = f end
            end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        local hasKick = false
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            if item.text == 'Remove from guild' and item.danger and item.dividerBefore then hasKick = true end
        end
        assert(hasKick, 'kick menu item must be visible for kickable member')
        assert(OldKrakenRosterMemberMenu.divider:IsShown(), 'divider must be shown before kick item')

        -- Self has no kick menu item and profile kickButton is hidden/disabled
        selfRow.scripts.OnClick(selfRow, 'RightButton')
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            assert(item.text ~= 'Remove from guild', 'self must not have kick menu item')
        end
        assert(not OldKrakenRosterMemberMenu.divider:IsShown(), 'divider must be hidden when kick item is absent')
        selfRow.scripts.OnClick(selfRow, 'LeftButton')
        assert(not p.kickButton:IsShown() and not p.kickButton.enabled)

        -- Kickable target profile shows danger kickButton
        p.backButton.scripts.OnClick(p.backButton)
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(p.kickButton:IsShown() and p.kickButton.enabled)

        -- Native CanGuildRemove = false hides both menu item and profile button
        canGuildRemoveVal = false
        p.backButton.scripts.OnClick(p.backButton)
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            assert(item.text ~= 'Remove from guild')
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(not p.kickButton:IsShown() and not p.kickButton.enabled)
    ''')


def test_sequential_alt_confirmation_and_cancel():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Set myRank = 1 so SyncAlt Protected (rank 1) is NOT kickable, while Member Three (3), SyncAlt A (3), SyncAlt B (4) ARE kickable
        rosterMembers[1][3] = 1
        R:Show()

        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        local kickItem
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            if item.text == 'Вигнати з гільдії' then kickItem = item; break end
        end
        assert(kickItem ~= nil)
        kickItem.func()

        local dlg = OldKrakenKickMemberFrame
        assert(dlg ~= nil and dlg:IsShown())
        assert(dlg.promptText.text:find('Member Three', 1, true))
        -- Only SyncAlt A and SyncAlt B should be shown; SyncAlt Protected (rank 1) and MissingAlt must be excluded
        assert(dlg.altChecks[1]:IsShown() and dlg.altChecks[1].altName == 'SyncAlt A' and not dlg.altChecks[1]:GetChecked())
        assert(dlg.altChecks[2]:IsShown() and dlg.altChecks[2].altName == 'SyncAlt B' and not dlg.altChecks[2]:GetChecked())
        assert(not dlg.altChecks[3] or not dlg.altChecks[3]:IsShown())

        -- Select both SyncAlt A and SyncAlt B
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        dlg.altChecks[2].scripts.OnClick(dlg.altChecks[2])
        assert(dlg.altChecks[1]:GetChecked() and dlg.altChecks[2]:GetChecked())

        -- Confirm #1: kicks ONLY Member Three, opens separate dialog for SyncAlt A
        assert(type(dlg.confirmButton.template) == 'string' and dlg.confirmButton.template:find('SecureActionButtonTemplate', 1, true))
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Member Three')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt A', 1, true))

        -- Confirm #2: kicks ONLY SyncAlt A, opens separate dialog for SyncAlt B
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 2 and uninviteCalls[2] == 'SyncAlt A')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt B', 1, true))

        -- Cancel on SyncAlt B: does NOT kick SyncAlt B and closes dialog
        dlg.cancelButton.scripts.OnClick(dlg.cancelButton)
        assert(#uninviteCalls == 2)
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(not dlg:IsShown())
    ''')


def test_r6_stale_member_and_empty_roster_fail_closed():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Officer One' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        assert(dlg:IsShown())

        -- Remove Officer One from rosterMembers and reload -> Confirm must NOT call GuildUninvite
        table.remove(rosterMembers, 2)
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0, 'missing target from rosterData must deny GuildUninvite')
        assert(not dlg:IsShown())

        -- Empty rosterData -> Confirm must NOT call GuildUninvite
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Alt Two', 'Alt', 2, 60, 'Маг', 'Dalaran', '', '', true, nil, 'MAGE' },
        }
        R:Load()
        local altRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Alt Two' then altRow = f; break end
        end
        altRow.scripts.OnClick(altRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(OldKrakenKickMemberFrame:IsShown())
        rosterMembers = {}
        R:Load()
        clickSecureButton(OldKrakenKickMemberFrame.confirmButton)
        assert(#uninviteCalls == 0, 'empty rosterData must deny GuildUninvite')
        assert(not OldKrakenKickMemberFrame:IsShown())
    ''')


def test_r7_primary_permission_loss_aborts_without_alt_dialog():
    # Case 1: primary loses CanGuildRemove -> false after opening first dialog
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        canGuildRemoveVal = false
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0, 'must not call GuildUninvite when CanGuildRemove becomes false')
        assert(not dlg:IsShown(), 'must close dialog and not open alt dialog')
    ''')

    # Case 2: CanGuildRemove becomes nil
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        canGuildRemoveVal = nil
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0)
        assert(not dlg:IsShown())
    ''')

    # Case 3: primary disappears from rosterData while alts are checked
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        table.remove(rosterMembers, 4) -- remove Member Three
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0)
        assert(not dlg:IsShown())
    ''')

    # Case 4: alt loses permission after primary succeeds -> must NOT kick alt or advance to next alt
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        dlg.altChecks[2].scripts.OnClick(dlg.altChecks[2])

        -- Confirm primary
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Member Three')
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt A', 1, true))

        -- SyncAlt A promoted to rank 0 -> loses permission
        rosterMembers[6][3] = 0
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1, 'must not call GuildUninvite for alt that lost permission')
        assert(not dlg:IsShown(), 'must close dialog without advancing to SyncAlt B')
    ''')


def test_secure_button_two_word_names_and_guards():
    assert 'GuildUninvite(' not in ROSTER, 'GuildRoster.lua must not call protected GuildUninvite() directly'

    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Hok Mon', 'Member', 3, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' },
            { 'Test Alt', 'Member', 4, 60, 'Маг', 'Dalaran', '', '', true, nil, 'MAGE' },
        }
        altGroups['Hok Mon'] = {
            main = 'Hok Mon',
            members = { 'Hok Mon', 'Test Alt' },
        }
        R:Show()

        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Hok Mon' then targetRow = f; break end
        end
        assert(targetRow ~= nil)
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()

        local dlg = OldKrakenKickMemberFrame
        assert(dlg:IsShown())
        assert(dlg.confirmButton.template == 'UIPanelButtonTemplate, SecureActionButtonTemplate')
        assert(dlg.confirmButton.scripts.OnClick == nil)
        assert(dlg.altChecks[1]:IsShown() and dlg.altChecks[1].altName == 'Test Alt')
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])

        -- Confirm #1: full two-word primary name preserved in /gremove macrotext
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1 and macroExecutions[1] == '/gremove Hok Mon')
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Hok Mon')
        assert(dlg:IsShown() and dlg.promptText.text:find('Test Alt', 1, true))

        -- Confirm #2: full two-word alt name preserved in /gremove macrotext
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2 and macroExecutions[2] == '/gremove Test Alt')
        assert(#uninviteCalls == 2 and uninviteCalls[2] == 'Test Alt')
        assert(not dlg:IsShown())

        -- Combat lockdown must not call SetAttribute and must not kick
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(dlg:IsShown())
        inCombatLockdown = true
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2)
        assert(not dlg:IsShown())
        inCombatLockdown = false

        -- Over-length name (> 248 bytes) must fail closed without truncation
        local longName = string.rep('A', 249)
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { longName, 'Member', 3, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' },
        }
        R:Show()
        local longRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == longName then longRow = f; break end
        end
        assert(longRow ~= nil)
        longRow.scripts.OnClick(longRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(dlg:IsShown())
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2)
        assert(not dlg:IsShown())
    ''')


if __name__ == '__main__':
    test_rank_matrix_and_native_gate()
    test_unknown_rank_in_load()
    test_ui_entry_points_and_english_locale()
    test_sequential_alt_confirmation_and_cancel()
    test_r6_stale_member_and_empty_roster_fail_closed()
    test_r7_primary_permission_loss_aborts_without_alt_dialog()
    test_secure_button_two_word_names_and_guards()
    print('Roster kick policy and confirmation checks passed')
)
                        if command == 'gpromote' or command == 'gdemote' then
                            for _, member in ipairs(rosterMembers) do
                                if member[1] == targetName then
                                    member[3] = member[3] + (command == 'gpromote' and -1 or 1)
                                    member[2] = guildRankNames[member[3] + 1]
                                end
                            end
                        end
                    end
                end
            end
            if btn.scripts.PostClick then
                btn.scripts.PostClick(btn, mouseButton or 'LeftButton', false)
            end
        end

        OldKraken = {
            DB = { settings = { language = _lang, roster = { search = '', status = 'all', class = 'ALL', sort = 'name', ascending = true } } },
            UIStyle = {
                Colors = { brandGold = {0.88,0.69,0.32}, mutedText = {0.63,0.67,0.73}, text = {0.93,0.94,0.96}, divider = {0.2,0.2,0.2,0.8}, sel = {0.1,0.14,0.3,1} },
                Window = function() end,
                Button = function(btn, variant) if btn then btn._variant = variant end end,
                Input = function() end,
                Dropdown = function() end,
                Panel = function() end,
                Font = function() end,
                Chip = function(parent, text)
                    local c = makeFrame('Button', nil, parent)
                    c.label = c:CreateFontString()
                    function c:SetLabel(v) self.label:SetText(v or '') end
                    c:SetLabel(text)
                    return c
                end,
            },
            GuildRosterAlts = {
                GetMemberGroup = function(_, name)
                    return altGroups[name]
                end,
            },
            Communication = {
                RequestRosterPresence = function() end,
            },
            On = function(_, ev, fn) listeners[ev] = fn end,
            Fire = function(_, ev, ...) if listeners[ev] then listeners[ev](...) end end,
            Print = function() end,
            PrintError = function() end,
            InvitePlayer = function() end,
        }
    ''')
    lua.execute(LOCALE)
    lua.execute('OldKraken.InitializeLocale(OldKraken.DB)')
    lua.execute(ROSTER)
    return lua


def test_rank_matrix_and_native_gate():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        local function setMyRank(rank)
            rosterMembers[1][3] = rank
            R:Load()
        end

        -- Rank 0 (GM): can kick 1..7, not self, not rank 0
        setMyRank(0)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 0 }))
        assert(not R:CanKickMember({ name = 'Other GM', rankIndex = 0 }))
        for r = 1, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'GM should kick rank ' .. r)
        end

        -- Rank 1: can kick 2..7, not 0, 1, self
        setMyRank(1)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 1 }))
        assert(not R:CanKickMember({ name = 'GM', rankIndex = 0 }))
        assert(not R:CanKickMember({ name = 'Peer', rankIndex = 1 }))
        for r = 2, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 1 should kick rank ' .. r)
        end

        -- Rank 2: can kick 3..7, not 0, 1, 2, self
        setMyRank(2)
        assert(not R:CanKickMember({ name = 'Self Player', rankIndex = 2 }))
        for r = 0, 2 do
            assert(not R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 2 must not kick rank ' .. r)
        end
        for r = 3, 7 do
            assert(R:CanKickMember({ name = 'Target ' .. r, rankIndex = r }), 'Rank 2 should kick rank ' .. r)
        end

        -- Ranks 3..7: can kick nobody
        for myR = 3, 7 do
            setMyRank(myR)
            for tR = 0, 7 do
                assert(not R:CanKickMember({ name = 'Target ' .. tR, rankIndex = tR }), 'Rank ' .. myR .. ' must not kick ' .. tR)
            end
        end

        -- Native CanGuildRemove gate: only boolean true allows
        setMyRank(0)
        for _, badVal in ipairs({ false, nil, 1, 0, 'true' }) do
            canGuildRemoveVal = badVal
            assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }))
        end
        local origCanRemove = CanGuildRemove
        CanGuildRemove = nil
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }))
        CanGuildRemove = origCanRemove
        canGuildRemoveVal = true

        -- Invalid member objects
        assert(not R:CanKickMember(nil))
        assert(not R:CanKickMember({}))
        assert(not R:CanKickMember({ name = '', rankIndex = 3 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = nil }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = -1 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 8 }))
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 1.5 }))
    ''')


def test_unknown_rank_in_load():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Unknown/invalid rankIndex in GetGuildRosterInfo must NOT become 0
        rosterMembers[1][3] = nil
        rosterMembers[2][3] = 'invalid'
        rosterMembers[3][3] = 9
        R:Load()
        assert(not R:CanKickMember({ name = 'Member Three', rankIndex = 3 }), 'unknown myRankIndex must deny')

        -- Valid myRank = 0, but target loaded with nil rankIndex must remain nil and deny
        rosterMembers[1][3] = 0
        R:Load()
        local rf
        for _, f in ipairs(frames) do if f.profilePanel then rf = f; break end end
        local officerRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Officer One' then officerRow = f; break end
        end
        assert(officerRow ~= nil and officerRow.member.rankIndex == nil, 'invalid rankIndex must not coerce to 0')
        assert(not R:CanKickMember(officerRow.member))
    ''')


def test_ui_entry_points_and_english_locale():
    lua = setup_env(lang='enUS')
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local rf
        for _, f in ipairs(frames) do if f.profilePanel then rf = f; break end end
        local p = rf.profilePanel
        assert(p.kickButton._variant == 'danger')
        assert(p.kickButton.text == 'Remove from guild')

        -- Right-click menu for kickable member (rank 3 when myRank = 0)
        local targetRow, selfRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' then
                if f.member.name == 'Member Three' then targetRow = f end
                if f.member.name == 'Self Player' then selfRow = f end
            end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        local hasKick = false
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            if item.text == 'Remove from guild' and item.danger and item.dividerBefore then hasKick = true end
        end
        assert(hasKick, 'kick menu item must be visible for kickable member')
        assert(OldKrakenRosterMemberMenu.divider:IsShown(), 'divider must be shown before kick item')

        -- Self has no kick menu item and profile kickButton is hidden/disabled
        selfRow.scripts.OnClick(selfRow, 'RightButton')
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            assert(item.text ~= 'Remove from guild', 'self must not have kick menu item')
        end
        assert(not OldKrakenRosterMemberMenu.divider:IsShown(), 'divider must be hidden when kick item is absent')
        selfRow.scripts.OnClick(selfRow, 'LeftButton')
        assert(not p.kickButton:IsShown() and not p.kickButton.enabled)

        -- Kickable target profile shows danger kickButton
        p.backButton.scripts.OnClick(p.backButton)
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(p.kickButton:IsShown() and p.kickButton.enabled)

        -- Native CanGuildRemove = false hides both menu item and profile button
        canGuildRemoveVal = false
        p.backButton.scripts.OnClick(p.backButton)
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            assert(item.text ~= 'Remove from guild')
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(not p.kickButton:IsShown() and not p.kickButton.enabled)
    ''')


def test_sequential_alt_confirmation_and_cancel():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Set myRank = 1 so SyncAlt Protected (rank 1) is NOT kickable, while Member Three (3), SyncAlt A (3), SyncAlt B (4) ARE kickable
        rosterMembers[1][3] = 1
        R:Show()

        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        local kickItem
        for _, item in ipairs(OldKrakenRosterMemberMenu.items) do
            if item.text == 'Вигнати з гільдії' then kickItem = item; break end
        end
        assert(kickItem ~= nil)
        kickItem.func()

        local dlg = OldKrakenKickMemberFrame
        assert(dlg ~= nil and dlg:IsShown())
        assert(dlg.promptText.text:find('Member Three', 1, true))
        -- Only SyncAlt A and SyncAlt B should be shown; SyncAlt Protected (rank 1) and MissingAlt must be excluded
        assert(dlg.altChecks[1]:IsShown() and dlg.altChecks[1].altName == 'SyncAlt A' and not dlg.altChecks[1]:GetChecked())
        assert(dlg.altChecks[2]:IsShown() and dlg.altChecks[2].altName == 'SyncAlt B' and not dlg.altChecks[2]:GetChecked())
        assert(not dlg.altChecks[3] or not dlg.altChecks[3]:IsShown())

        -- Select both SyncAlt A and SyncAlt B
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        dlg.altChecks[2].scripts.OnClick(dlg.altChecks[2])
        assert(dlg.altChecks[1]:GetChecked() and dlg.altChecks[2]:GetChecked())

        -- Confirm #1: kicks ONLY Member Three, opens separate dialog for SyncAlt A
        assert(type(dlg.confirmButton.template) == 'string' and dlg.confirmButton.template:find('SecureActionButtonTemplate', 1, true))
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Member Three')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt A', 1, true))

        -- Confirm #2: kicks ONLY SyncAlt A, opens separate dialog for SyncAlt B
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 2 and uninviteCalls[2] == 'SyncAlt A')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt B', 1, true))

        -- Cancel on SyncAlt B: does NOT kick SyncAlt B and closes dialog
        dlg.cancelButton.scripts.OnClick(dlg.cancelButton)
        assert(#uninviteCalls == 2)
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(not dlg:IsShown())
    ''')


def test_r6_stale_member_and_empty_roster_fail_closed():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Officer One' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        assert(dlg:IsShown())

        -- Remove Officer One from rosterMembers and reload -> Confirm must NOT call GuildUninvite
        table.remove(rosterMembers, 2)
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0, 'missing target from rosterData must deny GuildUninvite')
        assert(not dlg:IsShown())

        -- Empty rosterData -> Confirm must NOT call GuildUninvite
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Alt Two', 'Alt', 2, 60, 'Маг', 'Dalaran', '', '', true, nil, 'MAGE' },
        }
        R:Load()
        local altRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Alt Two' then altRow = f; break end
        end
        altRow.scripts.OnClick(altRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(OldKrakenKickMemberFrame:IsShown())
        rosterMembers = {}
        R:Load()
        clickSecureButton(OldKrakenKickMemberFrame.confirmButton)
        assert(#uninviteCalls == 0, 'empty rosterData must deny GuildUninvite')
        assert(not OldKrakenKickMemberFrame:IsShown())
    ''')


def test_r7_primary_permission_loss_aborts_without_alt_dialog():
    # Case 1: primary loses CanGuildRemove -> false after opening first dialog
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        canGuildRemoveVal = false
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0, 'must not call GuildUninvite when CanGuildRemove becomes false')
        assert(not dlg:IsShown(), 'must close dialog and not open alt dialog')
    ''')

    # Case 2: CanGuildRemove becomes nil
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        canGuildRemoveVal = nil
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0)
        assert(not dlg:IsShown())
    ''')

    # Case 3: primary disappears from rosterData while alts are checked
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        table.remove(rosterMembers, 4) -- remove Member Three
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 0)
        assert(not dlg:IsShown())
    ''')

    # Case 4: alt loses permission after primary succeeds -> must NOT kick alt or advance to next alt
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        local dlg = OldKrakenKickMemberFrame
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])
        dlg.altChecks[2].scripts.OnClick(dlg.altChecks[2])

        -- Confirm primary
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Member Three')
        assert(dlg:IsShown() and dlg.promptText.text:find('SyncAlt A', 1, true))

        -- SyncAlt A promoted to rank 0 -> loses permission
        rosterMembers[6][3] = 0
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#uninviteCalls == 1, 'must not call GuildUninvite for alt that lost permission')
        assert(not dlg:IsShown(), 'must close dialog without advancing to SyncAlt B')
    ''')


def test_secure_button_two_word_names_and_guards():
    assert 'GuildUninvite(' not in ROSTER, 'GuildRoster.lua must not call protected GuildUninvite() directly'

    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Hok Mon', 'Member', 3, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' },
            { 'Test Alt', 'Member', 4, 60, 'Маг', 'Dalaran', '', '', true, nil, 'MAGE' },
        }
        altGroups['Hok Mon'] = {
            main = 'Hok Mon',
            members = { 'Hok Mon', 'Test Alt' },
        }
        R:Show()

        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Hok Mon' then targetRow = f; break end
        end
        assert(targetRow ~= nil)
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()

        local dlg = OldKrakenKickMemberFrame
        assert(dlg:IsShown())
        assert(dlg.confirmButton.template == 'UIPanelButtonTemplate, SecureActionButtonTemplate')
        assert(dlg.confirmButton.scripts.OnClick == nil)
        assert(dlg.altChecks[1]:IsShown() and dlg.altChecks[1].altName == 'Test Alt')
        dlg.altChecks[1].scripts.OnClick(dlg.altChecks[1])

        -- Confirm #1: full two-word primary name preserved in /gremove macrotext
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1 and macroExecutions[1] == '/gremove Hok Mon')
        assert(#uninviteCalls == 1 and uninviteCalls[1] == 'Hok Mon')
        assert(dlg:IsShown() and dlg.promptText.text:find('Test Alt', 1, true))

        -- Confirm #2: full two-word alt name preserved in /gremove macrotext
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2 and macroExecutions[2] == '/gremove Test Alt')
        assert(#uninviteCalls == 2 and uninviteCalls[2] == 'Test Alt')
        assert(not dlg:IsShown())

        -- Combat lockdown must not call SetAttribute and must not kick
        targetRow.scripts.OnClick(targetRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(dlg:IsShown())
        inCombatLockdown = true
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2)
        assert(not dlg:IsShown())
        inCombatLockdown = false

        -- Over-length name (> 248 bytes) must fail closed without truncation
        local longName = string.rep('A', 249)
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { longName, 'Member', 3, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' },
        }
        R:Show()
        local longRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == longName then longRow = f; break end
        end
        assert(longRow ~= nil)
        longRow.scripts.OnClick(longRow, 'RightButton')
        OldKrakenRosterMemberMenu.buttons[#OldKrakenRosterMemberMenu.items].scripts.OnClick()
        assert(dlg:IsShown())
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2)
        assert(not dlg:IsShown())
    ''')


if __name__ == '__main__':
    test_rank_matrix_and_native_gate()
    test_unknown_rank_in_load()
    test_ui_entry_points_and_english_locale()
    test_sequential_alt_confirmation_and_cancel()
    test_r6_stale_member_and_empty_roster_fail_closed()
    test_r7_primary_permission_loss_aborts_without_alt_dialog()
    test_secure_button_two_word_names_and_guards()
    print('Roster kick policy and confirmation checks passed')


def test_single_member_rank_change_multi_step_promote_and_demote():
    lua = setup_env(lang='enUS')
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local profile
        for _, f in ipairs(frames) do if f.profilePanel then profile = f.profilePanel; break end end
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        assert(targetRow ~= nil)
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(profile.rankButton:IsShown() and profile.rankButton.enabled)
        assert(profile.rankButton.text == 'Change Rank')

        -- Rank 3 -> rank 1 requires two /gpromote commands in one secure macro.
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        assert(dlg and dlg:IsShown())
        assert(dlg.promptText.text == 'Current rank: Member')
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local promoteOption
        for _, item in ipairs(dropdownItems) do
            if item.value == 1 then promoteOption = item; break end
        end
        assert(promoteOption ~= nil)
        promoteOption.func()
        assert(dlg.confirmButton.enabled)
        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gpromote Member Three\\n/gpromote Member Three')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(not dlg:IsShown())
        R:Load()
        local changed
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then changed = f.member; break end
        end
        assert(changed and changed.rankIndex == 1, 'two promote commands must move rank 3 to rank 1')

        -- Rank 1 -> rank 3 requires two /gdemote commands.
        profile.rankButton.scripts.OnClick(profile.rankButton)
        assert(dlg:IsShown())
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local demoteOption
        for _, item in ipairs(dropdownItems) do
            if item.value == 3 then demoteOption = item; break end
        end
        assert(demoteOption ~= nil)
        demoteOption.func()
        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gdemote Member Three\\n/gdemote Member Three')
        R:Load()
        changed = nil
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then changed = f.member; break end
        end
        assert(changed and changed.rankIndex == 3, 'two demote commands must move rank 1 to rank 3')
    ''')


def test_rank_change_respects_native_permissions_and_rank_boundaries():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local target = {name = 'Member Three', rankIndex = 3}
        assert(R:CanChangeMemberRank(target, 1))
        assert(R:CanChangeMemberRank(target, 5))
        assert(not R:CanChangeMemberRank(target, 3))
        assert(not R:CanChangeMemberRank({name = 'Self Player', rankIndex = 3}, 1))
        assert(not R:CanChangeMemberRank(target, 0), 'rank 0 is not reachable by a rank 0 player')
        assert(not R:CanChangeMemberRank({name = 'Officer One', rankIndex = 1}, 2), 'cannot change a member at or above own rank')

        canGuildPromoteVal = false
        assert(not R:CanChangeMemberRank(target, 1))
        canGuildPromoteVal = true
        canGuildDemoteVal = false
        assert(not R:CanChangeMemberRank(target, 5))

        -- Losing native permission after opening the dialog must abort before a macro is armed.
        canGuildDemoteVal = true
        local profile
        for _, f in ipairs(frames) do if f.profilePanel then profile = f.profilePanel; break end end
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do if item.value == 5 then option = item; break end end
        assert(option ~= nil)
        option.func()
        canGuildDemoteVal = false
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 0, 'permission loss must prevent macro execution')
        assert(not dlg:IsShown())
    ''')


def test_rank_change_macro_byte_limit_and_stale_member_abort():
    lua = setup_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Show()
        local profile
        for _, f in ipairs(frames) do if f.profilePanel then profile = f.profilePanel; break end end
        local targetRow
        for _, f in ipairs(frames) do
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f; break end
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do if item.value == 7 then option = item; break end end
        assert(option ~= nil)
        option.func()

        -- If the target disappears after opening, the secure macro must not be armed.
        for i = #rosterMembers, 1, -1 do
            if rosterMembers[i][1] == 'Member Three' then table.remove(rosterMembers, i) end
        end
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 0)
        assert(not dlg:IsShown())
    ''')
