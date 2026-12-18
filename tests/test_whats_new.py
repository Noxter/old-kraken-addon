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
        version = '0.5.14',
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
    OldKraken.GroupFinder = { Show = function(self, requestedTab) groupFinderRequestedTab = requestedTab end }
    OldKraken.GuildStatics = { ShowFreeAgents = function() freeAgentsShowCalls = (freeAgentsShowCalls or 0) + 1 end }
    discordCanEdit = false
    OldKraken.Communication = { CanEditGuildDiscord = function() return discordCanEdit end }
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
    assert(wn:CanOpenTab('groups') == true)
    assert(wn:CanOpenTab('settings') == false, 'Discord settings shortcut must be hidden from non-GM members')
    discordCanEdit = true
    assert(wn:CanOpenTab('settings') == true)
    discordCanEdit = false
    assert(wn:CanOpenTab('freeAgents') == true)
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
    assert(OldKraken.DB.settings.whatsNewSeenVersion == OldKraken.version)
    assert(wn:ShouldAutoShow() == false)
    assert(wn:CheckAutoShow() == false)

    -- 4. Force show (/okr new) still opens after version was marked seen and raises the frame
    local prevRaise = OldKrakenWhatsNewFrame.raiseCalls or 0
    assert(wn:Show(true) == true)
    assert(OldKrakenWhatsNewFrame:IsShown() == true)
    assert(OldKrakenWhatsNewFrame.raiseCalls == prevRaise + 1, 'Show() must raise OldKrakenWhatsNewFrame')

    -- 5. Card content, 3x1 geometry, and transitions to the matching UIHub pages
    local expected = {
        {
            title = 'Резервісти понад 40 учасників',
            desc = 'Тепер у статик можна додавати резервістів понад старий ліміт у 40 записів — зокрема й для рейдів на 40 місць.',
            enTitle = 'Reserves beyond 40 members',
            enDesc = 'Statics can now hold reserve members beyond the old 40-entry cap, including for 40-player raids.',
            tab = 'statics',
        },
        {
            title = 'Масова зміна рангів',
            desc = 'Інструмент для ГМа й офіцерів: змінюйте ранги одразу для групи персонажів із фільтрами за мейнами, твінками та поточним рангом.',
            enTitle = 'Bulk Rank Changes',
            enDesc = 'GM and officer tool: change ranks for a group of characters at once, filtering by mains, alts, and current rank.',
            tab = 'roster',
        },
        {
            title = 'Фільтр неактивності в ростері',
            desc = 'Фільтруйте та сортуйте ростер за часом останнього входу, щоб швидко знаходити неактивних учасників.',
            enTitle = 'Roster Inactivity Filter',
            enDesc = 'Filter and sort the roster by last login time to quickly find inactive members.',
            tab = 'roster',
        },
        {
            title = 'Дошка пошуку груп',
            desc = 'Публікуйте власні заявки та знаходьте гільдійні групи за активністю, роллю й категорією.',
            enTitle = 'Guild Group Finder Board',
            enDesc = 'Post your own listings and find guild groups by activity, role, and category.',
            tab = 'groups',
            showOpenButton = true,
        },
        {
            title = 'Рівень предметів у заявках',
            desc = 'Рівень предметів тепер видно у вітрині вільних агентів; дані передаються окремо, зі збереженням сумісності старих клієнтів.',
            enTitle = 'Item Level in Applications',
            enDesc = 'Item level is now visible in the Free Agents showcase; data is sent separately to preserve compatibility with older clients.',
            tab = 'freeAgents',
            showOpenButton = true,
        },
        {
            title = 'Посилання Discord гільдії',
            desc = 'ГМ може налаштувати посилання Discord у налаштуваннях, щоб учасники бачили кнопку переходу.',
            enTitle = 'Guild Discord Link',
            enDesc = 'The Guild Master can configure a Discord link in Settings so members can see a link button.',
            tab = 'settings',
            showOpenButton = true,
        },
    }
    local cards = wn:GetCards()
    assert(#cards == 6 and #expected == 6, '0.5.18 must retain three 0.5.17 cards and add three new cards')
    local stale = {
        'Зміна рангів учасників', 'Керування резервом статика',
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

    -- Three cards must fit the existing 3-column grid with dynamic single-row height.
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
    assert(#openButtons == 2, 'non-GM members must not see the GM-only Discord settings shortcut')
    for i, card in ipairs(cards) do
        if card.showOpenButton then
            assert(card.tab == expected[i].tab, 'wrong destination for new card ' .. i)
        end
    end
    openButtons[1].scripts.OnClick()
    assert(groupFinderRequestedTab == 'lfg', 'LFG card must open the Looking for Group screen')
    openButtons[2].scripts.OnClick()
    assert(freeAgentsShowCalls == 1, 'item-level card must open the Free Agents showcase')

    -- GM-only Discord shortcut appears only for the Guild Master.
    discordCanEdit = true
    wn:Show(true)
    local gmOpenButtons = {}
    for _, f in ipairs(_G.createdFrames) do
        if f.text == 'Відкрити' then gmOpenButtons[#gmOpenButtons + 1] = f end
    end
    assert(#gmOpenButtons == 3, 'GM must see the Discord settings shortcut')
    gmOpenButtons[3].scripts.OnClick()
    assert(shownPages[#shownPages] == 'settings', 'GM Discord card must open Settings')

    -- Manual close and /okr new still work after MarkSeen().
    OldKrakenWhatsNewFrame:Hide()
    assert(not OldKrakenWhatsNewFrame:IsShown())
    assert(OldKraken.DB.settings.whatsNewSeenVersion == OldKraken.version)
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
