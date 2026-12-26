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
    ownsStatic = true
    openedRotationId = nil
    OldKraken.GuildStatics = {
        ShowFreeAgents = function() freeAgentsShowCalls = (freeAgentsShowCalls or 0) + 1 end,
        GetPlayerIdentity = function() return 'Leader' end,
        ListStatics = function()
            if ownsStatic then return { { id = 'st_rl_1', rl = 'Leader' } } end
            return { { id = 'st_other', rl = 'OtherRL' } }
        end,
        OpenRotation = function(self, staticId)
            openedRotationId = staticId
            OldKraken.UIHub:ShowPage('statics')
        end,
    }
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

    -- 5. Card content, 2x2 geometry, and transitions to the matching UIHub pages
    local expected = {
        {
            title = 'Ротація у звичайних подіях',
            desc = 'Тепер розставляти склад по босах можна не лише в Статиках, а й у звичайних подіях календаря. Ролі зручно обирати прямо з меню, а /okr rot одразу відкриє потрібний склад.',
            enTitle = 'Rotation in Regular Events',
            enDesc = 'You can now build boss lineups for regular calendar events too, not just Statics. Pick roles right from the menu, and /okr rot jumps straight to the right lineup.',
            showOpenButton = false,
        },
        {
            title = 'Спільні кулдауни рейду',
            desc = 'Трекер тепер бачить, хто з рейду щойно натиснув сейв, і враховує відповідні таланти, а для твого персонажа показує точний час відновлення.',
            enTitle = 'Shared Raid Cooldowns',
            enDesc = 'The tracker now sees who just popped a cooldown and takes relevant talents into account, showing the exact recharge time for your own spells.',
            showOpenButton = false,
        },
        {
            title = 'Зручніший трекер КД',
            desc = 'Сховай зайві здібності у «Фільтрі КД» — налаштування діє лише для тебе. У вигляді на 3 колонки порожні ховаються автоматично.',
            enTitle = 'Cleaner CD Tracker',
            enDesc = "Hide spells you don't need in CD Filter — it only affects your screen. In the 3-column view, empty ones hide automatically.",
            showOpenButton = false,
        },
        {
            title = 'Кнопка «+ Із статика»',
            desc = 'Додав гравця в статик після створення події? Тисни «+ Із статика», і він зможе записатися. Поточні записи та відмови не змінюються.',
            enTitle = '+ From static Button',
            enDesc = 'Added a player to your static after creating the event? Hit + From static so they can sign up. Existing signups and rejections stay untouched.',
            showOpenButton = false,
        },
        {
            title = 'Швидша Майстерня',
            desc = 'Прибрано зайві фонові перерахунки при роботі з рецептами й предметами — відкриття та прокрутка списків стали плавнішими.',
            enTitle = 'Faster Workshop',
            enDesc = 'Cut unnecessary background recalculations for recipes and items — opening and scrolling lists now feel smoother.',
            showOpenButton = false,
        },
        {
            title = 'Охайніший «Огляд»',
            desc = 'Порожні картки на стартовій сторінці більше не займають місце, а в гільд-чаті уточнено підказку про онлайн-історію.',
            enTitle = 'Cleaner Overview',
            enDesc = 'Empty cards on the start page no longer take up space, and guild chat now clarifies that it shows online history.',
            showOpenButton = false,
        },
    }
    local cards = wn:GetCards()
    assert(#cards == 6 and #expected == 6, '0.5.22 must show the six 0.5.22 cards')
    local stale = {
        'Склад рейду по босах', 'Закриті рейди для статика', 'Налаштування та виправлення',
        'Огляд гільдії', 'Статистика гільдії', 'Нагадування про події', 'Сезонне оформлення',
        'Дошка пошуку груп', 'Рівень предметів (ilvl)', 'Посилання на Discord гільдії',
        'Резервісти понад 40 учасників', 'Масова зміна рангів', 'Фільтр неактивності в ростері',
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

    -- Four cards must fit the symmetric 2x2 grid.
    assert(OldKrakenWhatsNewFrame.w == 970 and OldKrakenWhatsNewFrame.h == 508, 'unexpected WhatsNew window size: ' .. tostring(OldKrakenWhatsNewFrame.w) .. 'x' .. tostring(OldKrakenWhatsNewFrame.h))
    local panels = {}
    for _, child in ipairs(OldKrakenWhatsNewFrame.children) do
        if child.w == 300 and child.h == 168 then panels[#panels + 1] = child end
    end
    assert(#panels == 6, 'all six cards must be created at 300x168')

    local openButtons = {}
    for _, f in ipairs(_G.createdFrames) do
        if f.text == 'Відкрити' then openButtons[#openButtons + 1] = f end
    end
    assert(#openButtons == 0, '0.5.22 cards should not show an open button')

    -- Rotation shortcut is hidden when player does not lead a static.
    ownsStatic = false
    assert(wn:CanOpenTab('rotation') == false, 'non-RL must not see the rotation planner shortcut')
    ownsStatic = true
    assert(wn:CanOpenTab('rotation') == true, 'RL with static must see the rotation planner shortcut')

    -- Roster management shortcut is hidden without rank permission.
    canManageRoster = false
    assert(wn:CanOpenTab('roster') == false, 'members without roster management must not open the roster shortcut')
    canManageRoster = true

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
