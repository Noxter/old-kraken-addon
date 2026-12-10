from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute('''
    local createdFrames = {}
    UISpecialFrames = {}
    UIParent = {}
    inCombat = false
    markSeenCalls = 0
    historyShowCalls = 0
    historyActivatedCalls = 0
    local embeddedShowFn = nil
    raiseCalls = 0
    hubCreated = 0
    rosterTabState = 'roster'
    canManageRoster = true
    rosterShowListCalls = 0
    profileOpen = false
    timerCallbacks = {}
    C_Timer = {
        After = function(delay, fn)
            timerCallbacks[#timerCallbacks + 1] = { delay = delay, fn = fn }
        end,
    }
    function InCombatLockdown() return inCombat end
    function tinsert(t, v) table.insert(t, v) end
    function tremove(t, i) return table.remove(t, i) end
    local function makeWidget()
        local w = { shown = false, scripts = {}, children = {} }
        function w:SetSize(x, y) self.w, self.h = x, y end
        function w:SetWidth(x) self.w = x end
        function w:SetPoint(...) self.point = {...} end
        function w:EnableMouse() end
        function w:SetMovable() end
        function w:RegisterForDrag() end
        function w:SetScript(ev, fn) self.scripts[ev] = fn end
        function w:HookScript(ev, fn)
            self.hooks = self.hooks or {}
            self.hooks[ev] = self.hooks[ev] or {}
            table.insert(self.hooks[ev], fn)
        end
        function w:RegisterEvent(ev) self.registered = self.registered or {}; self.registered[ev] = true end
        function w:Show() self.shown = true end
        function w:Hide()
            self.shown = false
            if self.scripts.OnHide then self.scripts.OnHide(self) end
            if self.hooks and self.hooks.OnHide then
                for _, fn in ipairs(self.hooks.OnHide) do fn(self) end
            end
        end
        function w:IsShown() return self.shown end
        function w:IsVisible() return self.shown end
        function w:SetText(t) self.text = t end
        function w:GetText() return self.text end
        function w:SetTextColor(...) end
        function w:SetJustifyH() end
        function w:SetJustifyV() end
        function w:SetWordWrap() end
        function w:SetTexture(p) self.texture = p end
        function w:Raise() self.raiseCalls = (self.raiseCalls or 0) + 1 end
        function w:CreateFontString()
            local fs = makeWidget()
            w.children[#w.children + 1] = fs
            return fs
        end
        function w:CreateTexture()
            local tex = makeWidget()
            w.children[#w.children + 1] = tex
            return tex
        end
        return w
    end
    function CreateFrame(_, name, parent)
        local f = makeWidget()
        if name then _G[name] = f end
        createdFrames[#createdFrames + 1] = f
        return f
    end
    shownPages = {}
    function CloseWindows()
        local found
        for _, name in pairs(UISpecialFrames) do
            local f = _G[name]
            if f and f:IsVisible() then
                f:Hide()
                found = true
            end
        end
        return found
    end
    function activateHistoryTab()
        historyActivatedCalls = historyActivatedCalls + 1
        rosterTabState = 'history'
    end
    OldKraken = {
        version = '0.5.14-alpha.1',
        DB = { settings = { language = 'ukUA' } },
        UIStyle = {
            Colors = {
                brandGold = { 0.88, 0.69, 0.32 },
                mutedText = { 0.68, 0.74, 0.82 },
            },
            EmblemPath = function() return 'Interface\\\\AddOns\\\\OldKraken\\\\Media\\\\OldKrakenEmblem.tga' end,
            Window = function(f) f.windowStyled = true end,
            Panel = function() return nil end,
            PanelFrame = function(parent)
                local p = makeWidget()
                parent.children[#parent.children + 1] = p
                return p
            end,
            Font = function(fs, size, bold) fs.fontSize, fs.fontBold = size, bold end,
            Button = function(b, variant) b.variant = variant end,
        },
        UIHub = {
            frame = nil,
            ShowPage = function(self, key)
                shownPages[#shownPages + 1] = key
                if not self.frame then
                    self.frame = makeWidget()
                    _G['OldKrakenHubFrame'] = self.frame
                    function self.frame:Raise() raiseCalls = raiseCalls + 1 end
                    tinsert(UISpecialFrames, 'OldKrakenHubFrame')
                    hubCreated = hubCreated + 1
                end
                self.frame:Show()
            end,
        },
        GuildRoster = {
            CanManageRoster = function() return canManageRoster end,
            ShowList = function()
                rosterShowListCalls = rosterShowListCalls + 1
                profileOpen = false
                OldKraken.UIHub:ShowPage('roster')
            end,
        },
        GuildRosterHistory = {
            CreateEmbedded = function(_, _, onShowHistory) embeddedShowFn = onShowHistory end,
            Show = function()
                historyShowCalls = historyShowCalls + 1
                OldKraken.UIHub:ShowPage('roster')
                if embeddedShowFn then embeddedShowFn() end
            end,
        },
    }
    OldKraken.GuildRosterHistory:CreateEmbedded(nil, activateHistoryTab)
    _G.createdFrames = createdFrames
''')
lua.execute((ROOT / 'Locale.lua').read_text(encoding='utf-8'))
lua.execute((ROOT / 'WhatsNew.lua').read_text(encoding='utf-8'))

lua.execute('''
    local wn = OldKraken.WhatsNew
    local originalMarkSeen = wn.MarkSeen
    function wn:MarkSeen()
        markSeenCalls = markSeenCalls + 1
        return originalMarkSeen(self)
    end
    assert(wn ~= nil)
    assert(#wn:GetCards() == 6)
    assert(wn:CanOpenTab('roster') == true)
    assert(wn:CanOpenTab('statics') == true)
    canManageRoster = false
    assert(wn:CanOpenTab('roster') == false, 'roster shortcut must be hidden without rank permission')
    canManageRoster = true

    -- 1. PLAYER_ENTERING_WORLD schedules C_Timer.After(1.5), combat defers it, PLAYER_REGEN_ENABLED opens once, late timer does not reopen
    local evFrame = _G.createdFrames[1]
    assert(evFrame.registered.PLAYER_ENTERING_WORLD == true)
    assert(evFrame.registered.PLAYER_REGEN_ENABLED == true)
    inCombat = true
    assert(wn:ShouldAutoShow() == false)
    evFrame.scripts.OnEvent(evFrame, 'PLAYER_ENTERING_WORLD')
    assert(#timerCallbacks == 1 and timerCallbacks[1].delay == 1.5, 'must schedule C_Timer.After(1.5) on PLAYER_ENTERING_WORLD')
    timerCallbacks[1].fn()
    assert(OldKrakenWhatsNewFrame == nil, 'timer callback during combat must not open frame')
    inCombat = false
    assert(wn:ShouldAutoShow() == true)

    -- 2. PLAYER_REGEN_ENABLED auto-shows once combat ends for unseen version; late timer callback does not reopen
    evFrame.scripts.OnEvent(evFrame, 'PLAYER_REGEN_ENABLED')
    assert(OldKrakenWhatsNewFrame ~= nil and OldKrakenWhatsNewFrame:IsShown())
    assert(OldKrakenWhatsNewFrame.windowStyled == true)
    OldKrakenWhatsNewFrame:Hide()
    evFrame.scripts.OnEvent(evFrame, 'PLAYER_ENTERING_WORLD')
    assert(#timerCallbacks == 1, 'must not schedule a second timer after sessionChecked')
    timerCallbacks[#timerCallbacks].fn()
    assert(not OldKrakenWhatsNewFrame:IsShown(), 'late timer callback after seen must not reopen')

    -- 3. Second auto-check in same session does nothing
    OldKrakenWhatsNewFrame:Hide()
    assert(OldKraken.DB.settings.whatsNewSeenVersion == '0.5.14-alpha.1')
    assert(wn:ShouldAutoShow() == false)
    assert(wn:CheckAutoShow() == false)

    -- 4. Force show (/okr new) still opens after version was marked seen and raises the frame
    local prevRaise = OldKrakenWhatsNewFrame.raiseCalls or 0
    assert(wn:Show(true) == true)
    assert(OldKrakenWhatsNewFrame:IsShown() == true)
    assert(OldKrakenWhatsNewFrame.raiseCalls == prevRaise + 1, 'Show() must raise OldKrakenWhatsNewFrame')

    -- 5. Card content, 3x2 geometry, and transitions to the matching UIHub pages
    local expected = {
        {
            title = 'Керування ростером',
            desc = 'Вигнання учасників із гільдії за правами рангу та окремим підтвердженням для синхронізованих альтів.',
            enTitle = 'Guild Roster Management',
            enDesc = 'Kick guild members by rank permissions with a separate confirmation for synced alts.',
            tab = 'roster',
        },
        {
            title = 'Надійніша синхронізація статиків',
            desc = 'Власник може відновити відсутній статик із кешу учасника; релейні копії позначаються як неперевірені.',
            enTitle = 'More Reliable Static Sync',
            enDesc = 'Owners can recover a missing static from a member cache; relayed copies are marked unverified.',
            tab = 'statics',
        },
        {
            title = 'Заявки, коли РЛ офлайн',
            desc = 'Заявка зберігається локально й автоматично надсилається, щойно обидва онлайн.',
            enTitle = 'Applications While the RL Is Offline',
            enDesc = 'Applications are saved locally and sent automatically as soon as both players are online.',
            tab = 'statics',
        },
        {
            title = 'Масове запрошення основного складу',
            desc = 'РЛ може одним кліком розіслати інвайти в групу чи рейд усім онлайн-учасникам основного складу, які ще не з вами. Резерв не запрошується.',
            enTitle = 'Mass Invite Main Roster',
            enDesc = 'The RL can send party or raid invites in one click to all online main-roster members who are not with you yet. Reserves are not invited.',
            tab = 'statics',
        },
        {
            title = 'Перевірка вхідних повідомлень',
            desc = 'Аддон відсіює невідомі типи мережевих повідомлень і перевіряє версію відправника під час синхронізації альтів.',
            enTitle = 'Inbound Message Validation',
            enDesc = 'The addon filters out unknown network message types and verifies the sender version during alt synchronization.',
        },
        {
            title = 'Group Finder, історія та UI',
            desc = 'Очищення застарілих деталей груп і дублів історії, узгоджені рамки UI та прев’ю картки статика.',
            enTitle = 'Group Finder, History & UI',
            enDesc = 'Clear stale group details and duplicate history, unify UI borders, and preview static cards.',
        },
    }
    local cards = wn:GetCards()
    assert(#cards == 6 and #expected == 6, 'release must show exactly six 0.5.14 cards')
    local stale = {
        'Статики гільдії', 'Пошук груп і подій', 'Майстерня: ціни й замовлення',
        'Чат гільдії та посилання', 'Переклад посилань у чаті', 'Швидкодія й стабільність UI',
    }
    for i, card in ipairs(cards) do
        assert(card.title == expected[i].title, 'unexpected card title at ' .. i)
        assert(card.desc == expected[i].desc, 'unexpected card description at ' .. i)
        for _, old in ipairs(stale) do
            assert(not string.find(card.title, old, 1, true), 'stale title: ' .. old)
            assert(not string.find(card.desc, old, 1, true), 'stale description: ' .. old)
        end
    end

    -- Six cards must fit the existing 3-column grid without changing frame geometry.
    assert(OldKrakenWhatsNewFrame.w == 880 and OldKrakenWhatsNewFrame.h == 476, 'unexpected WhatsNew window size')
    local panels = {}
    for _, child in ipairs(OldKrakenWhatsNewFrame.children) do
        if child.w == 270 and child.h == 152 then panels[#panels + 1] = child end
    end
    assert(#panels == 6, 'all six cards must be created at 270x152')

    local openButtons = {}
    for _, f in ipairs(_G.createdFrames) do
        if f.text == 'Відкрити' then openButtons[#openButtons + 1] = f end
    end
    local expectedTabs = { 'roster', 'statics' }
    assert(#openButtons == #expectedTabs, 'roster (when permitted) and statics cards should have an Open button')

    local function click(btn)
        assert(btn.scripts.OnClick ~= nil)
        if not OldKrakenWhatsNewFrame:IsShown() then assert(wn:Show(true) == true) end
        local beforeSeen, beforePages = markSeenCalls, #shownPages
        btn.scripts.OnClick(btn)
        assert(markSeenCalls == beforeSeen + 1, 'Open must call MarkSeen()')
        assert(#shownPages > beforePages, 'Open must route to a UIHub page')
        assert(OldKrakenWhatsNewFrame:IsShown(), 'Open must keep the overview visible')
        return beforePages + 1
    end

    local function specialCount(name)
        local n = 0
        for _, entry in ipairs(UISpecialFrames) do
            if entry == name then n = n + 1 end
        end
        return n
    end

    local function tick()
        local ready = {}
        for i = #timerCallbacks, 1, -1 do
            if timerCallbacks[i].delay == 0 then
                local fn = table.remove(timerCallbacks, i).fn
                ready[#ready + 1] = fn
            end
        end
        for _, fn in ipairs(ready) do fn() end
    end

    local function assertOverviewSuspended()
        assert(specialCount('OldKrakenWhatsNewFrame') == 0,
            'overview must leave UISpecialFrames while UIHub is open')
        assert(specialCount('OldKrakenHubFrame') == 1,
            'UIHub must stay registered exactly once')
    end

    -- Card 1 (Roster) Open button invokes ShowList() and creates UIHub on first use.
    assert(OldKraken.UIHub.frame == nil, 'first-open scenario must start without UIHub')
    markSeenCalls = 0
    profileOpen = true
    local firstPage = click(openButtons[1])
    assert(rosterShowListCalls == 1, 'roster shortcut must invoke ShowList()')
    assert(profileOpen == false, 'roster shortcut must reset the selected roster profile')
    assert(shownPages[firstPage] == expectedTabs[1], 'first Open button must open the Roster page')
    assert(historyShowCalls == 0, 'roster card must not invoke GuildRosterHistory:Show()')
    assert(hubCreated == 1, 'ShowPage must create UIHub on the first transition')
    assert(raiseCalls == 1, 'UIHub must be raised above the overview')
    assertOverviewSuspended()

    -- Card 2 (Statics) Open button opens Statics without touching roster navigation.
    profileOpen = true
    local secondPage = click(openButtons[2])
    assert(rosterShowListCalls == 1, 'statics shortcut must not invoke roster navigation')
    assert(profileOpen == true, 'statics shortcut must not alter the selected roster profile')
    assert(shownPages[secondPage] == expectedTabs[2], 'second Open button must open the Statics page')
    assertOverviewSuspended()

    -- Repeated transitions do not create duplicate cards or registrations.
    for _, idx in ipairs({ 1, 2, 1 }) do click(openButtons[idx]); assertOverviewSuspended() end
    local openCount = 0
    for _, f in ipairs(_G.createdFrames) do
        if f.text == 'Відкрити' then openCount = openCount + 1 end
    end
    assert(openCount == #expectedTabs, 'repeated transitions must not create duplicate cards')

    -- 1.12.1 CloseWindows() hides every visible UISpecialFrames entry: only UIHub must close.
    assert(CloseWindows() == true)
    assert(not OldKraken.UIHub.frame:IsShown(), 'Escape-like CloseWindows must close UIHub')
    assert(OldKrakenWhatsNewFrame:IsShown(), 'overview must survive Escape while UIHub was open')
    assert(specialCount('OldKrakenWhatsNewFrame') == 0, 'overview must stay excluded during the same pass')
    tick()
    assert(specialCount('OldKrakenWhatsNewFrame') == 1, 'overview registration must be restored after UIHub closes')
    assert(CloseWindows() == true)
    assert(not OldKrakenWhatsNewFrame:IsShown(), 'a later Escape must close the restored overview')

    -- Pre-existing UIHub: reopening the overview and clicking another card keeps the same window.
    OldKraken.UIHub:ShowPage('chat')
    assert(wn:Show(true) == true and OldKrakenWhatsNewFrame:IsShown())
    assert(specialCount('OldKrakenWhatsNewFrame') == 1)
    local pageIndex = click(openButtons[1])
    assert(shownPages[pageIndex] == expectedTabs[1])
    assert(hubCreated == 1, 'a pre-existing UIHub must not be recreated')
    assertOverviewSuspended()
    assert(CloseWindows() == true)
    assert(OldKrakenWhatsNewFrame:IsShown())
    tick()
    assert(specialCount('OldKrakenWhatsNewFrame') == 1)

    -- Without C_Timer there must be no synchronous restore inside OnHide.
    local savedTimer = C_Timer
    C_Timer = nil
    assert(wn:Show(true) == true and OldKrakenWhatsNewFrame:IsShown())
    local noTimerPage = click(openButtons[1])
    assert(shownPages[noTimerPage] == expectedTabs[1])
    assertOverviewSuspended()
    assert(CloseWindows() == true)
    assert(not OldKraken.UIHub.frame:IsShown())
    assert(OldKrakenWhatsNewFrame:IsShown(), 'overview must survive CloseWindows without C_Timer')
    assert(specialCount('OldKrakenWhatsNewFrame') == 0,
        'without C_Timer OnHide must not restore synchronously during CloseWindows')
    assert(wn:Show(true) == true, 'Show() must restore registration without C_Timer')
    assert(specialCount('OldKrakenWhatsNewFrame') == 1)
    assert(OldKrakenWhatsNewFrame:IsShown())
    C_Timer = savedTimer

    -- Manual close and /okr new still work after MarkSeen().
    OldKrakenWhatsNewFrame:Hide()
    assert(not OldKrakenWhatsNewFrame:IsShown())
    assert(OldKraken.DB.settings.whatsNewSeenVersion == '0.5.14-alpha.1')
    assert(wn:ShouldAutoShow() == false)
    assert(wn:Show(true) == true and OldKrakenWhatsNewFrame:IsShown())

    -- 6. Nil DB guard
    local savedDB = OldKraken.DB
    OldKraken.DB = nil
    assert(wn:ShouldAutoShow() == false)
    assert(wn:MarkSeen() == false)
    OldKraken.DB = savedDB

    -- 7. Exact English translations exist for all card titles & descriptions
    OldKraken.DB.settings.language = 'enUS'
    OldKraken.InitializeLocale(OldKraken.DB)
    for i, card in ipairs(wn:GetCards()) do
        assert(OldKraken.Translate(card.title) == expected[i].enTitle, 'wrong EN title: ' .. card.title)
        assert(OldKraken.Translate(card.desc) == expected[i].enDesc, 'wrong EN desc: ' .. card.desc)
    end
    assert(OldKraken.Translate('Що нового') == "What's New")
    assert(OldKraken.Translate('Зрозуміло') == 'Got it')
''')

print('WhatsNew checks passed')
